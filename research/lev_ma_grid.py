# -*- coding: utf-8 -*-
"""Q3b: 2x(SSO70/QLD30)에 맞는 방어선 탐색 — MA기간 x 확인일 격자 + 절단 안정성.
전제: 현행 = MA200/15(진입=해제) + HY 공용, 슬리브 분리. HY는 고정, MA만 격자.
두 슬리브 동일 규칙(1x 연구의 판단 규칙: 슬리브별 별도 튜닝 금지).
[1] 격자 16셀: 1999-04~ Calmar (SSO70/QLD30) + 에피소드 수 + 진입시 고점대비 중앙(첫 펀치)
[2] 같은 격자를 1x(현행 조합)에도 — "2x 전용 최적"인지 "그냥 그 셀이 좋은건지" 분리
[3] 절단 4종(전체/2025제외/전반~2012/후반2013~) Calmar 순위 안정성 (2x 격자)
[4] 상위 셀 vs 200/15: 7년 플랜 분포
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
hy = pd.read_csv(r'C:\dev\claude-code\voo-signal\hy_history.csv', parse_dates=['date']).set_index('date')['hy'].dropna()

def hysteresis(raw, n_on, n_off):
    on = off = 0; st = False; out = []
    for v in raw.values:
        on = on + 1 if v else 0
        off = 0 if v else off + 1
        if not st and on >= n_on: st = True
        elif st and off >= n_off: st = False
        out.append(st)
    return pd.Series(out, index=raw.index)

cal = spy.index.intersection(qqq.index)
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
rs = spy.pct_change().reindex(cal).fillna(0.0)
rq = qqq.pct_change().reindex(cal).fillna(0.0)
tb = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252)
cash = tb.values

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))

def lev(base, L, fee):
    return (L * base - (L - 1) * (tb + 0.005 / 252) - fee / 252).values

R = {'VOO': (rs - 0.0003 / 252).values, 'QQQM': (rq - 0.0015 / 252).values,
     'SSO': lev(rs, 2, 0.0089), 'QLD': lev(rq, 2, 0.0095)}

def sig_pair(ma, cf):
    s = (A(hysteresis((spx < spx.rolling(ma).mean()).dropna(), cf, cf)) | HY).shift(1).fillna(False).astype(bool).values
    n = (A(hysteresis((ndx < ndx.rolling(ma).mean()).dropna(), cf, cf)) | HY).shift(1).fillna(False).astype(bool).values
    return s, n

m = np.asarray(cal >= START)
dates = cal[m]

def stats(r, msk):
    eq = np.cumprod(1 + r[msk])
    yrs = msk.sum() / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

def episodes_and_punch(sig, src):
    sw = pd.Series(sig[m].astype(int), index=dates).diff().fillna(0)
    ent = dates[sw == 1]
    srcA = src.reindex(cal, method='ffill')
    pk = srcA.rolling(252, min_periods=1).max()
    offs = [srcA.asof(d) / pk.asof(d) - 1 for d in ent]
    return len(ent), (np.median(offs) * 100 if offs else 0)

MAS, CFS = (100, 150, 200, 250), (5, 10, 15, 20)
SIGS = {(ma, cf): sig_pair(ma, cf) for ma in MAS for cf in CFS}

def combo_ret(a, b, sS, sN):
    return np.where(sS, cash, R[a]) * 0.7 + np.where(sN, cash, R[b]) * 0.3

CUTS = {'전체': m,
        '25제외': m & np.asarray(cal <= '2024-12-31'),
        '전반': m & np.asarray(cal <= '2012-12-31'),
        '후반': np.asarray(cal >= '2013-01-01')}

print("[1] SSO70/QLD30 격자 — CAGR/MDD/Calmar | SPX슬리브 에피소드·첫펀치중앙")
print(f"{'MA':>4}" + ''.join(f"{f'확인{c}':>26}" for c in CFS))
grid2x = {}
for ma in MAS:
    row = f"{ma:>4}"
    for cf in CFS:
        sS, sN = SIGS[(ma, cf)]
        c, d, cl = stats(combo_ret('SSO', 'QLD', sS, sN), m)
        ne, pu = episodes_and_punch(sS, spx)
        grid2x[(ma, cf)] = cl
        row += f"{c:>7.1f}/{d:6.1f} {cl:>4.2f} {ne:>2}회{pu:>5.1f}%"
    print(row)

print("\n[2] 같은 격자 1x(VOO70/QQQM30) Calmar — 2x 전용성 확인")
print(f"{'MA':>4}" + ''.join(f"{f'확인{c}':>8}" for c in CFS))
for ma in MAS:
    row = f"{ma:>4}"
    for cf in CFS:
        sS, sN = SIGS[(ma, cf)]
        _, _, cl = stats(combo_ret('VOO', 'QQQM', sS, sN), m)
        row += f"{cl:>8.2f}"
    print(row)

print("\n[3] 2x 격자 절단 안정성 — 각 절단 Calmar 상위 3셀 + 현행(200/15) 순위")
for cn, msk in CUTS.items():
    vals = {}
    for k, (sS, sN) in SIGS.items():
        _, _, cl = stats(combo_ret('SSO', 'QLD', sS, sN), msk)
        vals[k] = cl
    rank = sorted(vals, key=vals.get, reverse=True)
    top3 = ', '.join(f"{ma}/{cf}({vals[(ma,cf)]:.2f})" for ma, cf in rank[:3])
    cur = rank.index((200, 15)) + 1
    print(f"  {cn:<6}: {top3} | 200/15 = {cur}위({vals[(200,15)]:.2f})")

print("\n[4] 7년 플랜 (3.2억+월583만) — 현행1x(200/15) vs 2x(200/15) vs 2x(절단상위 셀들)")
LUMP, MONTHLY, DAYS = 3.2, 0.7 / 12, int(252 * 7)
month_key = np.array([d.year * 12 + d.month for d in cal])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
cand = np.where(np.asarray(cal >= START))[0]
starts = [i for i in cand[::63] if i + DAYS < len(cal)]

def plan(rr):
    finals, mdds = [], []
    for i0 in starts:
        W, tw, pk, md = LUMP, 1.0, 1.0, 0.0
        for k in range(DAYS):
            i = i0 + k
            if is_ms[i]: W += MONTHLY
            r = rr[i]
            W *= 1 + r; tw *= 1 + r
            pk = max(pk, tw); md = min(md, tw / pk - 1)
        finals.append(W); mdds.append(md * 100)
    f = np.array(finals)
    return np.median(f), np.percentile(f, 10), f.min(), np.median(mdds), min(mdds)

rows = [('1x 200/15 (현행)', combo_ret('VOO', 'QQQM', *SIGS[(200, 15)])),
        ('2x 200/15', combo_ret('SSO', 'QLD', *SIGS[(200, 15)]))]
best_cells = sorted(grid2x, key=grid2x.get, reverse=True)[:3]
for ma, cf in best_cells:
    rows.append((f"2x {ma}/{cf}", combo_ret('SSO', 'QLD', *SIGS[(ma, cf)])))
print(f"{'전략':<18}{'중앙':>7}{'하위10%':>8}{'최악':>7}{'여정MDD중앙':>10}{'최악':>7}")
for nm, rr in rows:
    md_, p10, mn, jm, jw = plan(rr)
    print(f"{nm:<18}{md_:>6.1f}억{p10:>7.1f}억{mn:>6.1f}억{jm:>9.1f}%{jw:>6.1f}%")
