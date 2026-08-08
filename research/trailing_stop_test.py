# -*- coding: utf-8 -*-
"""트레일링 스탑 검증 (SPY 29.1년): 252일 롤링 고점 대비 -X% 매도 / -Y% 회복 재매수.
단독 4변형 + MA+HY 결합. 비교 기준 = MA+HY."""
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

dd = (spx / spx.rolling(252, min_periods=1).max() - 1).reindex(idx, method='ffill').values

def ts_leg(trig, rel):
    state = False
    out = np.empty(len(idx), dtype=bool)
    for i, v in enumerate(dd):
        if not state and v <= -trig: state = True
        elif state and v >= -rel: state = False
        out[i] = state
    return out

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]

BLOCKS = [('닷컴', '1997-07-01', '2003-12-31'), ('GFC', '2004-01-01', '2009-12-31'),
          ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
          ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07')]
bmasks = [np.asarray((dates >= a) & (dates <= b)) for _, a, b in BLOCKS]

def run(sig_full, name):
    sig = np.concatenate(([False], sig_full[:-1]))[mask]
    r = np.where(sig, cash[mask], ret[mask])
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    mbc = 1e9
    for bm in bmasks:
        rb = r[bm]; eb = np.cumprod(1 + rb)
        bc = eb[-1] ** (252/len(rb)) - 1
        bmdd = (eb / np.maximum.accumulate(eb) - 1).min()
        mbc = min(mbc, bc / max(abs(bmdd), 0.05))
    flips = int(np.sum(sig[1:] & ~sig[:-1]))
    print(f"{name:<30}{cagr*100:>6.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>6.2f}{mbc:>7.2f}{flips:>6}회")

print(f"{'전략':<30}{'CAGR':>7}{'MDD':>7}{'Cal':>6}{'minBlk':>7}{'매도':>6}")
run(MA | HY1, '기준: MA+HY')
for t, r_ in ((0.10, 0.05), (0.15, 0.08), (0.20, 0.10), (0.25, 0.12)):
    run(ts_leg(t, r_), f"TS 단독 -{int(t*100)}%/재진입 -{int(r_*100)}%")
for t, r_ in ((0.15, 0.08), (0.20, 0.10)):
    run(MA | HY1 | ts_leg(t, r_), f"MA+HY + TS{int(t*100)}")

# TS15 에피소드 (왜 이런 성적인지)
sigf = ts_leg(0.15, 0.08)
sig = pd.Series(np.concatenate(([False], sigf[:-1]))[mask], index=dates)
sw = sig.astype(int).diff().fillna(0)
starts, ends = dates[sw == 1], list(dates[sw == -1])
rets = pd.Series(ret[mask], index=dates)
print(f"\n[TS -15%/-8% 단독] 에피소드 {len(starts)}회")
for st in starts:
    en = next((e for e in ends if e > st), None)
    seg = rets.loc[st:en] if en is not None else rets.loc[st:]
    print(f"  {st.date()} ~ {en.date() if en is not None else '진행중'} ({len(seg):>4}일) 그동안 SPY {((1+seg).prod()-1)*100:>+6.1f}%")
