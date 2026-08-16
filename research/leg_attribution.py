# -*- coding: utf-8 -*-
"""Q11: leg 귀속 분해 — MA만 / HY만 / MA|HY(현행). SPY 1997-07~, 신호 익일 체결.
블록별(닷컴/GFC/2022/COVID)로 누가 벌었는지."""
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
MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HYS = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))

m = np.asarray(cal >= '1997-07-01')
VAR = [('B&H', np.zeros(len(cal), bool)),
       ('MA만', MA.shift(1).fillna(False).astype(bool).values),
       ('HY만', HYS.shift(1).fillna(False).astype(bool).values),
       ('MA|HY (현행)', (MA | HYS).shift(1).fillna(False).astype(bool).values)]

def stats(rr):
    eq = np.cumprod(1 + rr)
    yrs = len(rr) / 252
    return (eq[-1] ** (1 / yrs) - 1) * 100, ((eq / np.maximum.accumulate(eq) - 1).min()) * 100

print(f"SPY 1997-07~{cal[-1].date()} ({m.sum()/252:.1f}년)")
print(f"{'변형':<14}{'CAGR':>7}{'MDD':>8}{'Calmar':>8}  방어일%")
for nm, sig in VAR:
    rr = np.where(sig, cash, r.values)[m]
    c, d = stats(rr)
    print(f"{nm:<14}{c:>6.2f}%{d:>7.1f}%{c/abs(d):>8.2f}  {sig[m].mean()*100:5.1f}%")

BLOCKS = [('닷컴 00-03', '2000-01-01', '2003-12-31'), ('GFC 07-09', '2007-01-01', '2009-12-31'),
          ('COVID 2020', '2020-01-01', '2020-12-31'), ('2022', '2022-01-01', '2022-12-31'),
          ('평시 10-19', '2010-01-01', '2019-12-31')]
print(f"\n블록별 CAGR/MDD")
print(f"{'블록':<12}" + ''.join(f"{nm:>16}" for nm, _ in VAR))
for bn, a, b in BLOCKS:
    bm = np.asarray((cal >= a) & (cal <= b))
    row = f"{bn:<12}"
    for nm, sig in VAR:
        rr = np.where(sig, cash, r.values)[bm]
        c, d = stats(rr)
        row += f"{c:>8.1f}/{d:6.1f}"
    print(row)
