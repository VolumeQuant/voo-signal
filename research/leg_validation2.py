# -*- coding: utf-8 -*-
"""Step 3: 2차 정밀 변형 — 한 번에 하나씩.
C: 조기복귀를 VIX leg에만 (HY/MA 불변)  D: VIX 뒷북진입 거부(dd<-15%면 진입 안함)
C+D, 그리고 VIX 제거+MA+HY 비교. 블록별 + 에피소드 검증."""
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

# VIX leg 변형들 (SPX dd 기준: 252일 고점 대비)
dd252 = (spx / spx.rolling(252).max() - 1).reindex(idx, method='ffill').values
vix_raw = (vix > 36).reindex(idx, method='ffill').infer_objects(copy=False).fillna(False).astype(bool).values

def vix_state(entry_veto_dd=None):
    """VIX>36 2일 확인 진입 / 2일 확인 퇴출. entry_veto_dd: 진입 시점 dd가 이보다 깊으면 진입 거부."""
    state, sd, sb = False, 0, 0
    out = np.empty(len(idx), dtype=bool)
    for i, d in enumerate(vix_raw):
        sd = sd+1 if d else 0
        sb = 0 if d else sb+1
        if not state and sd >= 2:
            if entry_veto_dd is None or dd252[i] > entry_veto_dd:
                state = True
        elif state and sb >= 2:
            state = False
        out[i] = state
    return out

VX = vix_state()
VX_veto15 = vix_state(-0.15)

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]

BLOCKS = [('닷컴', '1997-07-01', '2003-12-31'), ('GFC', '2004-01-01', '2009-12-31'),
          ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
          ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07')]
bmasks = [np.asarray((dates >= a) & (dates <= b)) for _, a, b in BLOCKS]

def block_stats(r):
    out = []
    for bm in bmasks:
        rb = r[bm]
        eb = np.cumprod(1 + rb)
        out.append((eb[-1] ** (252/len(rb)) - 1, (eb / np.maximum.accumulate(eb) - 1).min()))
    return out

r_bh = ret[mask]
bh_blocks = block_stats(r_bh)

def run(sig_full, name, show_blocks=False):
    sig = np.concatenate(([False], sig_full[:-1]))[mask]
    r = np.where(sig, cash[mask], ret[mask])
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    bl = block_stats(r)
    wmdd = min(b[1] for b in bl)
    drag = min(b[0] - s[0] for b, s in zip(bl, bh_blocks))
    mbcal = min(b[0] / max(abs(b[1]), 0.05) for b in bl)
    print(f"{name:<30}{cagr*100:>6.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>6.2f}{wmdd*100:>8.1f}%{drag*100:>+8.1f}%p{mbcal:>7.2f}")
    return bl

print(f"{'전략':<30}{'CAGR':>7}{'MDD':>7}{'Cal':>6}{'최악블록MDD':>9}{'최악드래그':>9}{'minBlkCal':>8}")
run(MA | VX | HY1, '★현행 3개 OR')
run(MA | (VX & ~ABOVE5) | HY1, 'C: VIX만 가격회복 조기복귀')
run(MA | VX_veto15 | HY1, 'D: VIX 뒷북진입 거부(-15%)')
run(MA | (VX_veto15 & ~ABOVE5) | HY1, 'C+D')
run(MA | HY1, '참고: VIX 제거(MA+HY)')

print('\n===== 블록별 CAGR/MDD (승자 후보) =====')
hdr = ' | '.join(f"{n:>12}" for n, _, _ in BLOCKS)
print(f"{'':<22}{hdr}")
def prow(name, bl):
    print(f"{name:<22}" + ' | '.join(f"{c*100:>5.1f}/{m*100:>5.1f}" for c, m in bl))
prow('SPY', bh_blocks)
prow('현행', block_stats(np.where(np.concatenate(([False], (MA|VX|HY1)[:-1]))[mask], cash[mask], ret[mask])))
for nm, s in [('C', MA | (VX & ~ABOVE5) | HY1), ('C+D', MA | (VX_veto15 & ~ABOVE5) | HY1)]:
    prow(nm, block_stats(np.where(np.concatenate(([False], s[:-1]))[mask], cash[mask], ret[mask])))

# C+D 에피소드 비교 (현행 대비 뭐가 달라졌나)
print('\n===== C+D 에피소드 (현행과 차이) =====')
for nm, sigf in [('현행', MA | VX | HY1), ('C+D', MA | (VX_veto15 & ~ABOVE5) | HY1)]:
    sig = pd.Series(np.concatenate(([False], sigf[:-1]))[mask], index=dates)
    sw = sig.astype(int).diff().fillna(0)
    starts, ends = dates[sw == 1], list(dates[sw == -1])
    tot = int(sig.sum())
    print(f"\n[{nm}] 현금 {tot/len(sig)*100:.1f}%, 진입 {len(starts)}회")
    rets = pd.Series(ret[mask], index=dates)
    for st in starts:
        en = next((e for e in ends if e > st), None)
        seg = rets.loc[st:en] if en is not None else rets.loc[st:]
        print(f"  {st.date()} ~ {en.date() if en is not None else '진행중'} ({len(seg):>4}일) SPY {((1+seg).prod()-1)*100:>+6.1f}%")
