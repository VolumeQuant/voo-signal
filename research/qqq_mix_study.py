# -*- coding: utf-8 -*-
"""QQQM(나스닥100) 혼합 연구 — voo-signal MA+HY 방어신호 위에서
[0] 데이터·상관·중복 보유
[1] 전 기간(1999-04~) 혼합비 0/25/50/75/100%: B&H vs 방어신호
[2] 블록별 (닷컴/GFC/10-14/15-19/20-22/23-26)
[3] 워크포워드 반반 (99-12 vs 13-26)
[4] 롤링 5년 창: 낙폭·CAGR·손실확률
[5] 7년 적립 플랜 (3.2억+월583만): 최종자산 분포·원금미달·여정MDD
[6] 신호 소스: SPX MA200 vs NDX MA200 vs 슬리브 분리
QQQ 보수 차이(QQQM 0.15% vs VOO 0.03%)는 QQQ 슬리브에 연 -0.12%p 반영."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'
FEE_ADJ = 0.0012 / 252   # QQQ 슬리브 추가 보수 (QQQM 0.15% - VOO 0.03%)

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
hy = pd.read_csv(r'C:\dev\claude-code\voo-signal\hy_history.csv', parse_dates=['date']).set_index('date')['hy'].dropna()
print(f"[0] QQQ {qqq.index[0].date()}~{qqq.index[-1].date()} / NDX {ndx.index[0].date()}~")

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
rq = (qqq.pct_change().reindex(cal).fillna(0.0) - FEE_ADJ)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
m = cal >= START

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
MA_S = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
MA_N = A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))
SIG_S = (MA_S | HY)              # 현행 (S&P 기준)
SIG_N = (MA_N | HY)              # 나스닥 기준
SIG_B = (MA_S | MA_N | HY)       # 둘 다 OR

corr = rs[m].corr(rq[m])
print(f"    일간수익 상관 SPY-QQQ: {corr:.3f}")

def mix_ret(w, defense=None):
    base = w * rq + (1 - w) * rs
    if defense is None:
        return base[m]
    sig = defense.shift(1).fillna(False).astype(bool)
    return pd.Series(np.where(sig[m], cash[m], base[m]), index=cal[m])

def stats(r):
    eq = (1 + r).cumprod()
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / eq.cummax() - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

print(f"\n[1] 전 기간 {START}~{cal[-1].date()} ({(cal[-1]-cal[m][0]).days/365.25:.1f}년)")
print(f"{'QQQ비중':>7} | {'B&H CAGR':>9}{'MDD':>8} | {'방어 CAGR':>9}{'MDD':>8}{'Cal':>6}")
for w in (0, 0.25, 0.5, 0.75, 1.0):
    c1, d1, _ = stats(mix_ret(w))
    c2, d2, cal2 = stats(mix_ret(w, SIG_S))
    print(f"{w*100:6.0f}% | {c1:8.2f}%{d1:7.1f}% | {c2:8.2f}%{d2:7.1f}%{cal2:6.2f}")

print("\n[2] 블록별 방어전략 CAGR/MDD (QQQ비중별)")
BLOCKS = [('닷컴 99-03', '1999-04-01', '2003-12-31'), ('GFC 04-09', '2004-01-01', '2009-12-31'),
          ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
          ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07')]
print(f"{'블록':<12}" + ''.join(f"{f'{int(w*100)}%':>15}" for w in (0, 0.25, 0.5, 1.0)))
for nm, a, b in BLOCKS:
    row = f"{nm:<12}"
    for w in (0, 0.25, 0.5, 1.0):
        r = mix_ret(w, SIG_S).loc[a:b]
        eq = (1 + r).cumprod()
        c = (eq.iloc[-1] ** (252 / len(r)) - 1) * 100
        d = ((eq / eq.cummax() - 1).min()) * 100
        row += f"{c:7.1f}/{d:6.1f}"
    print(row)

print("\n[3] 워크포워드 반반 (방어전략)")
for nm, a, b in [('전반 99-12', START, '2012-12-31'), ('후반 13-26', '2013-01-01', str(cal[-1].date()))]:
    row = f"{nm:<12}"
    for w in (0, 0.25, 0.5, 1.0):
        r = mix_ret(w, SIG_S).loc[a:b]
        eq = (1 + r).cumprod()
        c = (eq.iloc[-1] ** (252 / len(r)) - 1) * 100
        d = ((eq / eq.cummax() - 1).min()) * 100
        row += f"{c:7.1f}/{d:6.1f}"
    print(row)

print("\n[4] 롤링 5년 창 (분기 스텝): 손실 창 수 / MDD 중앙 / CAGR 중앙·최악")
W, STEP = 1260, 63
r0 = mix_ret(0, SIG_S)
wins = [(s, s + W) for s in range(0, len(r0) - W + 1, STEP)]
print(f"창 {len(wins)}개  {'QQQ비중':>7} | {'손실창':>4} | {'MDD중앙':>8} | {'CAGR중앙':>8}{'최악':>7} | {'vs 0% 개선창':>10}")
base_c = None
for w in (0, 0.25, 0.5, 1.0):
    r = mix_ret(w, SIG_S).values
    neg, mdds, cags = 0, [], []
    for a, b in wins:
        eq = np.cumprod(1 + r[a:b])
        if eq[-1] < 1: neg += 1
        mdds.append((eq / np.maximum.accumulate(eq) - 1).min() * 100)
        cags.append((eq[-1] ** (252 / W) - 1) * 100)
    if base_c is None: base_c = cags
    beat = sum(1 for x, y in zip(cags, base_c) if x > y)
    print(f"{'':>8}{w*100:6.0f}% | {neg:>4} | {np.median(mdds):7.1f}% | {np.median(cags):7.1f}%{min(cags):6.1f}% | {beat}/{len(wins)}")

print("\n[5] 7년 적립 플랜 (3.2억 + 월583만, 시작점 분기 스텝)")
LUMP, MONTHLY, DAYS = 3.2, 0.7 / 12, int(252 * 7)
month_key = np.array([d.year * 12 + d.month for d in cal])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
cand = np.where(np.asarray(cal >= START))[0]
starts = [i for i in cand[::63] if i + DAYS < len(cal)]
total_in = LUMP + MONTHLY * 84
print(f"시작점 {len(starts)}개, 투입원금 {total_in:.1f}억")
print(f"{'QQQ비중':>7} | {'중앙':>6}{'하위10%':>8}{'최악':>6} | {'미달':>5} | {'여정MDD중앙':>9}{'최악':>7}")
sigS = SIG_S.shift(1).fillna(False).astype(bool).values
for w in (0, 0.25, 0.5, 0.75, 1.0):
    base = (w * rq + (1 - w) * rs).values
    finals, mdds = [], []
    for i0 in starts:
        Wv, tw, pk, md = LUMP, 1.0, 1.0, 0.0
        for k in range(DAYS):
            i = i0 + k
            if is_ms[i]: Wv += MONTHLY
            r = cash.iloc[i] if sigS[i] else base[i]
            Wv *= 1 + r; tw *= 1 + r
            pk = max(pk, tw); md = min(md, tw / pk - 1)
        finals.append(Wv); mdds.append(md * 100)
    f = np.array(finals)
    print(f"{w*100:6.0f}% | {np.median(f):5.1f}억{np.percentile(f,10):7.1f}억{f.min():5.1f}억 | {np.mean(f<total_in)*100:4.0f}% | {np.median(mdds):8.1f}%{min(mdds):6.1f}%")

print("\n[6] 신호 소스 비교 (QQQ 50% 고정, 방어전략)")
for nm, sig in [('SPX MA200 (현행)', SIG_S), ('NDX MA200', SIG_N), ('SPX|NDX 둘다', SIG_B)]:
    c, d, cl = stats(mix_ret(0.5, sig))
    print(f"    {nm:<18} CAGR {c:5.2f}%  MDD {d:6.1f}%  Cal {cl:.2f}")
# 슬리브 분리: VOO는 SPX신호, QQQ는 NDX신호
sigS_ = SIG_S.shift(1).fillna(False).astype(bool)[m]
sigN_ = SIG_N.shift(1).fillna(False).astype(bool)[m]
r_split = pd.Series(np.where(sigS_, cash[m], rs[m]) * 0.5 + np.where(sigN_, cash[m], rq[m]) * 0.5, index=cal[m])
c, d, cl = stats(r_split)
print(f"    {'슬리브 분리(각자 신호)':<18} CAGR {c:5.2f}%  MDD {d:6.1f}%  Cal {cl:.2f}")

print("\n[6b] QQQ 100% + 각 신호 (닷컴 방어력 확인)")
for nm, sig in [('SPX MA200 (현행)', SIG_S), ('NDX MA200', SIG_N), ('SPX|NDX 둘다', SIG_B)]:
    r = mix_ret(1.0, sig)
    c, d, cl = stats(r)
    rd = r.loc['1999-04-01':'2003-12-31']
    ed = (1 + rd).cumprod()
    print(f"    {nm:<18} 전체 {c:5.2f}%/{d:6.1f}%  닷컴블록 MDD {((ed/ed.cummax()-1).min())*100:6.1f}%")
