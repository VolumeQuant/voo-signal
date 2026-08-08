# -*- coding: utf-8 -*-
"""롤링 5년 창에서 floor(-12,42) 추가의 MDD 개선/악화 '크기' 분포 + 2025 방어의 최종자산 영향"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1997-07-01'
def px(t):
    c = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)['Close']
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
ret = spy.pct_change().fillna(0.0)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
m = cal >= START

MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
BASE = MA | HY
dd42 = (spx / spx.rolling(42).max() - 1).dropna()
F = A(hysteresis(dd42 <= -0.12, 1, 10))

def run(d):
    sig = d.shift(1).fillna(False).astype(bool)
    return pd.Series(np.where(sig[m], cash[m], ret[m]), index=cal[m])

r0, rF = run(BASE), run(BASE | F)
W, STEP = 1260, 63
rb, rf = r0.values, rF.values
wins = [(s, s + W) for s in range(0, len(rb) - W + 1, STEP)]
diffs = []
for a, b in wins:
    e1 = np.cumprod(1 + rb[a:b]); e2 = np.cumprod(1 + rf[a:b])
    m1 = (e1 / np.maximum.accumulate(e1) - 1).min(); m2 = (e2 / np.maximum.accumulate(e2) - 1).min()
    diffs.append((m2 - m1) * 100)
diffs = np.array(diffs)
imp = diffs[diffs > 1e-9]; wor = diffs[diffs < -1e-9]
print(f"개선 창 {len(imp)}개: 평균 {imp.mean():+.2f}%p, 최대 {imp.max():+.2f}%p")
print(f"악화 창 {len(wor)}개: 평균 {wor.mean():+.2f}%p, 최악 {wor.min():+.2f}%p")

# 2025 방어가 최종자산에 남긴 흉터: 2025-01-01 이후 두 전략과 B&H 누적
for a in ('2025-01-02', '2020-01-02'):
    b = r0.index[-1] if a.startswith('2025') else '2020-12-31'
    cum0 = ((1 + r0.loc[a:b]).prod() - 1) * 100
    cumF = ((1 + rF.loc[a:b]).prod() - 1) * 100
    cumB = ((1 + ret[m].loc[a:b]).prod() - 1) * 100
    print(f"{a[:4]} 구간 누적: B&H {cumB:+.1f}% / BASE {cum0:+.1f}% / +floor {cumF:+.1f}%")
