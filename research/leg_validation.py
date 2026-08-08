# -*- coding: utf-8 -*-
"""Step 2: 단일 leg -> 2개 조합 -> 3개 조합 + EDA 기반 개선 2건(각 1변수씩).
SPY 29.1년, 6블록 분해로 '짧은 기간에도 동작하나' 검증."""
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
VX = align(pd.Series(confirm_asym((vix > 36).values, 2, 2), index=vix.index))
HY1 = align(pd.Series(confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False).values, 5, 20), index=hy.index))
HY06 = align(pd.Series(confirm_asym((((hy - hy.rolling(126).min()) >= 0.6) & (hy > hy.shift(20))).fillna(False).values, 5, 20), index=hy.index))
ABOVE5 = align(pd.Series((below.rolling(5).sum() == 0).fillna(False), index=below.index))  # 200일선 위 5일 연속

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]

BLOCKS = [('닷컴97-03', '1997-07-01', '2003-12-31'), ('GFC04-09', '2004-01-01', '2009-12-31'),
          ('강세10-14', '2010-01-01', '2014-12-31'), ('혼조15-19', '2015-01-01', '2019-12-31'),
          ('COVID·인플레20-22', '2020-01-01', '2022-12-31'), ('강세23-26', '2023-01-01', '2026-08-07')]
bmasks = [np.asarray((dates >= a) & (dates <= b)) for _, a, b in BLOCKS]

def block_stats(r):
    out = []
    for bm in bmasks:
        rb = r[bm]
        eb = np.cumprod(1 + rb)
        cagr = eb[-1] ** (252/len(rb)) - 1
        mdd = (eb / np.maximum.accumulate(eb) - 1).min()
        out.append((cagr, mdd))
    return out

r_bh = ret[mask]
bh_blocks = block_stats(r_bh)

def run(sig_full, name):
    sig = np.concatenate(([False], sig_full[:-1]))[mask]
    r = np.where(sig, cash[mask], ret[mask])
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    bl = block_stats(r)
    # 최악블록: SPY 대비 CAGR 열위 최대치(강세블록 드래그), 최악 블록 MDD
    drag = min(b[0] - s[0] for b, s in zip(bl, bh_blocks))
    wmdd = min(b[1] for b in bl)
    print(f"{name:<26}{cagr*100:>6.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>6.2f}{wmdd*100:>8.1f}%{drag*100:>+8.1f}%p")
    return bl

print(f"{'전략':<26}{'CAGR':>7}{'MDD':>7}{'Cal':>6}{'최악블록MDD':>9}{'최악드래그':>9}")
bh_eq = np.cumprod(1 + r_bh)
bh_cagr = bh_eq[-1] ** (365.25/(dates[-1]-dates[0]).days) - 1
bh_mdd = (bh_eq/np.maximum.accumulate(bh_eq)-1).min()
print(f"{'SPY 매수후보유':<26}{bh_cagr*100:>6.2f}%{bh_mdd*100:>7.1f}%{bh_cagr/abs(bh_mdd):>6.2f}{min(b[1] for b in bh_blocks)*100:>8.1f}%{'--':>9}")

res = {}
res['MA'] = run(MA, '① MA200 단독')
res['VX'] = run(VX, '② VIX36 단독')
res['HY'] = run(HY1, '③ HY-OAS 단독')
res['MA+VX'] = run(MA | VX, 'MA+VIX')
res['MA+HY'] = run(MA | HY1, 'MA+HY')
res['VX+HY'] = run(VX | HY1, 'VIX+HY')
res['ALL'] = run(MA | VX | HY1, '★현행 3개 OR')
res['ALL_hy06'] = run(MA | VX | HY06, '변형A: HY마진 0.6')
res['ALL_ov'] = run(MA | ((VX | HY1) & ~ABOVE5), '변형B: 가격회복시 조기복귀')
res['ALL_hy06_ov'] = run(MA | ((VX | HY06) & ~ABOVE5), '변형A+B')

print('\n===== 블록별 CAGR (전략 vs SPY) / 블록 MDD =====')
hdr = ' | '.join(f"{n[:9]:>13}" for n, _, _ in BLOCKS)
print(f"{'':<20}{hdr}")
def prow(name, bl):
    cells = ' | '.join(f"{c*100:>5.1f}/{m*100:>5.1f}" for c, m in bl)
    print(f"{name:<20}{cells}")
prow('SPY', bh_blocks)
prow('현행 3개 OR', res['ALL'])
prow('변형B(조기복귀)', res['ALL_ov'])
prow('변형A+B', res['ALL_hy06_ov'])
