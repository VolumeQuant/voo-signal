# -*- coding: utf-8 -*-
"""MA+HY(VIX 제거) 상세: 블록별 + 에피소드 + 2020/2025 진입가격. C변형과 최종 비교."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

START = '1997-07-01'

def fetch_close(t):
    df = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

spy, spx, vix, irx = fetch_close('SPY'), fetch_close('^GSPC'), fetch_close('^VIX'), fetch_close('^IRX')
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
ABOVE5 = align(pd.Series((below.rolling(5).sum() == 0).fillna(False), index=below.index))
VX = align(pd.Series(confirm_asym((vix > 36).values, 2, 2), index=vix.index))

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]
spx_a = spx.reindex(idx, method='ffill')
peak252 = spx_a.rolling(252, min_periods=1).max()

BLOCKS = [('닷컴', '1997-07-01', '2003-12-31'), ('GFC', '2004-01-01', '2009-12-31'),
          ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
          ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07')]
bmasks = [np.asarray((dates >= a) & (dates <= b)) for _, a, b in BLOCKS]

def episodes(sigf, name):
    sig = pd.Series(np.concatenate(([False], sigf[:-1]))[mask], index=dates)
    r = np.where(sig.values, cash[mask], ret[mask])
    bl = []
    for bm in bmasks:
        rb = r[bm]; eb = np.cumprod(1+rb)
        bl.append((eb[-1]**(252/len(rb))-1, (eb/np.maximum.accumulate(eb)-1).min()))
    print(f"\n[{name}] 블록 CAGR/MDD: " + ' | '.join(f"{n} {c*100:.1f}/{m*100:.1f}" for (n,_,_),(c,m) in zip(BLOCKS, bl)))
    sw = sig.astype(int).diff().fillna(0)
    starts, ends = dates[sw == 1], list(dates[sw == -1])
    rets = pd.Series(ret[mask], index=dates)
    for st in starts:
        en = next((e for e in ends if e > st), None)
        seg = rets.loc[st:en] if en is not None else rets.loc[st:]
        off = spx_a.asof(st)/peak252.asof(st)-1
        print(f"  {st.date()} ~ {en.date() if en is not None else '진행중'} ({len(seg):>4}일) 진입시 고점대비 {off*100:>6.1f}% | 그동안 SPY {((1+seg).prod()-1)*100:>+6.1f}%")

episodes(MA | HY1, 'MA+HY (VIX 제거)')
episodes(MA | ((VX | HY1) & ~np.zeros(len(idx), dtype=bool)) if False else (MA | (VX & ~ABOVE5) | HY1), 'C: 현행+VIX만 조기복귀')
