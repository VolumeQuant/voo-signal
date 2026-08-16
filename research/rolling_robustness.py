# -*- coding: utf-8 -*-
"""Q9: 조합별 롤링 견고성 — 5년/10년 창(분기 스텝), 1999-04~.
비교: 현행 VOO70/QQQM30 / SSO70/QQQM30 / VOO70/QLD30 / SSO70/QLD30 (전부 신호 포함).
창별 CAGR·MDD·Calmar → vs 현행 승률, 중앙, 최악, 손실창 수.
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
sigS = ((A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))) | HY).shift(1).fillna(False).astype(bool).values
sigN = ((A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))) | HY).shift(1).fillna(False).astype(bool).values

def lev(base, L, fee):
    return (L * base - (L - 1) * (tb + 0.005 / 252) - fee / 252).values

R = {'VOO': (rs - 0.0003 / 252).values, 'QQQM': (rq - 0.0015 / 252).values,
     'SSO': lev(rs, 2, 0.0089), 'QLD': lev(rq, 2, 0.0095)}
COMBOS = [('현행 V70/Q30', 'VOO', 'QQQM'), ('SSO70/QQQM30', 'SSO', 'QQQM'),
          ('VOO70/QLD30', 'VOO', 'QLD'), ('SSO70/QLD30', 'SSO', 'QLD')]
RET = {nm: np.where(sigS, cash, R[a]) * 0.7 + np.where(sigN, cash, R[b]) * 0.3 for nm, a, b in COMBOS}

i0 = int(np.searchsorted(cal, pd.Timestamp(START)))
N = len(cal)

def win_stats(r):
    eq = np.cumprod(1 + r)
    yrs = len(r) / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd) if mdd != 0 else np.nan

for YRS in (5, 10):
    W = 252 * YRS
    starts = list(range(i0, N - W + 1, 63))
    res = {nm: {'c': [], 'd': [], 'cl': []} for nm, _, _ in COMBOS}
    for s in starts:
        for nm, _, _ in COMBOS:
            c, d, cl = win_stats(RET[nm][s:s + W])
            res[nm]['c'].append(c); res[nm]['d'].append(d); res[nm]['cl'].append(cl)
    base = res['현행 V70/Q30']
    print(f"\n===== 롤링 {YRS}년 창 {len(starts)}개 (분기 스텝) =====")
    print(f"{'조합':<14} | {'CAGR중앙':>8}{'최악':>7} | {'MDD중앙':>8}{'최악':>7} | {'손실창':>4} | {'CAGR승':>6}{'MDD승':>6}{'Cal승':>6}")
    for nm, _, _ in COMBOS:
        r = res[nm]
        cw = np.mean(np.array(r['c']) > np.array(base['c'])) * 100
        dw = np.mean(np.array(r['d']) > np.array(base['d'])) * 100  # MDD 승 = 덜 깊음
        clw = np.mean(np.array(r['cl']) > np.array(base['cl'])) * 100
        neg = sum(1 for x in r['c'] if x < 0)
        tag = '' if nm != '현행 V70/Q30' else ' (기준)'
        print(f"{nm:<14} | {np.median(r['c']):>7.1f}%{min(r['c']):>6.1f}% | {np.median(r['d']):>7.1f}%{min(r['d']):>6.1f}% | {neg:>4} | "
              f"{cw:>5.0f}%{dw:>5.0f}%{clw:>5.0f}%{tag}")

# 10년 비중첩 블록도 (시대별)
print("\n===== 비중첩 시대 블록 (신호 포함 CAGR/MDD) =====")
BLOCKS = [('99-08', '1999-04-01', '2008-12-31'), ('09-18', '2009-01-01', '2018-12-31'),
          ('19-26', '2019-01-01', '2026-12-31')]
print(f"{'블록':<8}" + ''.join(f"{nm:>18}" for nm, _, _ in COMBOS))
for bn, a, b in BLOCKS:
    bm = np.asarray((cal >= a) & (cal <= b))
    row = f"{bn:<8}"
    for nm, _, _ in COMBOS:
        c, d, _ = win_stats(RET[nm][bm])
        row += f"{c:>9.1f}/{d:6.1f}  "
    print(row)
