# -*- coding: utf-8 -*-
"""Q12: HY 대안 트리거 실측 — 속도(급변) vs 레벨(절대치) vs 현행(저점상대+모멘텀).
SPY 1997-07~, 익일 체결. 각 트리거 단독 + (MA|현행HY)에 추가했을 때 한계기여.
속도: k일 상대변화 >= X% -> 즉시 방어(확인1), 해소 20일 연속 시 복귀.
레벨: HY >= L% (확인5/해제20).
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1990-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, spx, irx = px('SPY'), px('^GSPC'), px('^IRX')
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

cal = spy.index
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
r = spy.pct_change().fillna(0.0)
cash = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252).values
m = np.asarray(cal >= '1997-07-01')

MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HY0 = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
BASE = MA | HY0

def stats(sig):
    rr = np.where(sig.shift(1).fillna(False).astype(bool).values, cash, r.values)[m]
    eq = np.cumprod(1 + rr)
    yrs = len(rr) / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

def n_epi(sig):
    d = sig[m].astype(int).diff().fillna(0)
    return int((d == 1).sum())

c0, d0, cl0 = stats(BASE)
print(f"기준 현행 MA|HY: CAGR {c0:.2f}% MDD {d0:.1f}% Cal {cl0:.2f} (에피소드 {n_epi(BASE)}회)")

print(f"\n[1] 속도 트리거: k일 상대변화 >= X% (즉시발동/해소20일)")
print(f"{'k/X':<8} | {'단독 CAGR/MDD/Cal':>22} | {'현행에 추가(OR)':>22} | 추가 에피소드")
for k in (1, 5):
    for X in (0.04, 0.05, 0.07, 0.10, 0.15, 0.20):
        raw = ((hy / hy.shift(k) - 1) >= X).fillna(False)
        S = A(hysteresis(raw, 1, 20))
        c1, dd1, cl1 = stats(S)
        c2, dd2, cl2 = stats(BASE | S)
        print(f"k{k} +{X*100:.0f}%{'':<1} | {c1:>6.2f}/{dd1:6.1f}/{cl1:4.2f} | {c2:>6.2f}/{dd2:6.1f}/{cl2:4.2f} | {n_epi(BASE|S)-n_epi(BASE):+d}")

print(f"\n[2] 레벨 트리거: HY >= L% (확인5/해제20)")
for L in (4.0, 5.0, 6.0, 7.0):
    S = A(hysteresis((hy >= L).fillna(False), 5, 20))
    c1, dd1, cl1 = stats(S)
    c2, dd2, cl2 = stats(BASE | S)
    print(f"L={L:.0f}%   | 단독 {c1:>6.2f}/{dd1:6.1f}/{cl1:4.2f} | 현행OR {c2:>6.2f}/{dd2:6.1f}/{cl2:4.2f}")

# [3] 대표 사건에서 속도 트리거의 발화일 vs 현행 HY 발화일
print("\n[3] 발화 시점 대조 (속도 k5 +10% 기준)")
S = A(hysteresis(((hy / hy.shift(5) - 1) >= 0.10).fillna(False), 1, 20))
for nm, a, b in (('COVID', '2020-02-01', '2020-04-30'), ('2025관세', '2025-03-15', '2025-05-15'),
                 ('2018Q4', '2018-10-01', '2019-01-31'), ('GFC', '2007-06-01', '2008-12-31')):
    seg = (cal >= a) & (cal <= b)
    for tag, sig in (('현행HY', HY0), ('속도', S)):
        d = sig[seg].astype(int).diff().fillna(sig[seg].iloc[0])
        first = cal[seg][d == 1]
        t = str(first[0].date()) if len(first) else '발화없음'
        pkv = spx.reindex(cal, method='ffill').cummax()
        off = (spx.asof(first[0]) / pkv.asof(first[0]) - 1) * 100 if len(first) else 0
        print(f"  {nm:<8} {tag}: {t} ({off:.1f}%)" if len(first) else f"  {nm:<8} {tag}: 발화없음")
