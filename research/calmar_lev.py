# -*- coding: utf-8 -*-
"""레버리지 x 신호: Calmar 정리 — 29.1년 전체 + 7년 창(89개)별 Calmar 중앙/최악."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

START = '1997-07-01'

def fetch_close(t):
    df = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

spy, spx, irx = fetch_close('SPY'), fetch_close('^GSPC'), fetch_close('^IRX')
hy = pd.read_parquet(r'C:\dev\claude code\eps-momentum-us\data_cache\hy_spread.parquet')['hy_spread'].dropna()

def confirm_asym(raw_vals, ne, nx):
    state, sd, sb = False, 0, 0
    out = np.empty(len(raw_vals), dtype=bool)
    for i, d in enumerate(raw_vals):
        sd = sd+1 if d else 0
        sb = 0 if d else sb+1
        if not state and sd >= ne: state = True
        elif state and sb >= nx: state = False
        out[i] = state
    return out

idx = spy.index
def align(s):
    return s.reindex(idx, method='ffill').infer_objects(copy=False).fillna(False).astype(bool).values

ma200 = spx.rolling(200).mean()
below = (spx < ma200).dropna()
MA = align(pd.Series(confirm_asym(below.values, 15, 15), index=below.index))
HY1 = align(pd.Series(confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False).values, 5, 20), index=hy.index))
sig_lag = np.concatenate(([False], (MA | HY1)[:-1]))

ret = spy.pct_change().fillna(0.0)
tb = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252)
mask = np.asarray(idx >= START)
dates = idx[mask]

def lev_ret(L, fee=0.0091, spread=0.005):
    if L == 1: return ret.values
    return (L * ret - (L - 1) * (tb + spread / 252) - fee / 252).values

start_candidates = np.where(mask)[0]
DAYS = 252 * 7
starts = [i for i in start_candidates[::63] if i + DAYS < len(idx)]

print(f"{'전략':<12}{'29.1년 Calmar':>12}{'7년창 Calmar 중앙':>16}{'7년창 최악':>10}{'7년창 하위10%':>12}")
for L, nm in ((1, '1x'), (2, '2x'), (3, '3x')):
    lr = lev_ret(L)
    for use_sig, tag in ((False, f"{nm} 그냥"), (True, f"{nm}+신호")):
        rr = np.where(sig_lag, tb.values, lr) if use_sig else lr
        # 전체
        r = rr[mask]
        eq = np.cumprod(1 + r)
        yrs = (dates[-1] - dates[0]).days / 365.25
        cal_full = (eq[-1] ** (1/yrs) - 1) / abs((eq / np.maximum.accumulate(eq) - 1).min())
        # 7년 창별
        cals = []
        for i0 in starts:
            rw = rr[i0:i0+DAYS]
            ew = np.cumprod(1 + rw)
            cagr = ew[-1] ** (252/DAYS) - 1
            mdd = (ew / np.maximum.accumulate(ew) - 1).min()
            cals.append(cagr / max(abs(mdd), 0.03))
        cals = np.array(cals)
        print(f"{tag:<12}{cal_full:>12.2f}{np.median(cals):>16.2f}{cals.min():>10.2f}{np.percentile(cals,10):>12.2f}")
