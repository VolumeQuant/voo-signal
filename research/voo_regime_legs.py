# -*- coding: utf-8 -*-
"""leg별 분해: MA200만 / VIX만 / HY만 / MA+VIX / 전체(현행). 현금 T-bill 기준."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

def fetch_close(t):
    df = yf.download(t, start='1990-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

voo, spx, vix, irx = fetch_close('VOO'), fetch_close('^GSPC'), fetch_close('^VIX'), fetch_close('^IRX')
hy = pd.read_parquet(r'C:\dev\claude code\eps-momentum-us\data_cache\hy_spread.parquet')['hy_spread'].dropna()

def confirm_sym(raw, n):
    state, sd, sb, out = False, 0, 0, []
    for d in raw.values:
        sd, sb = (sd+1, 0) if d else (0, sb+1)
        if not state and sd >= n: state = True
        elif state and sb >= n: state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

def confirm_asym(raw, ne, nx):
    state, sd, sb, out = False, 0, 0, []
    for d in raw.values:
        sd = sd+1 if d else 0
        sb = 0 if d else sb+1
        if not state and sd >= ne: state = True
        elif state and sb >= nx: state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

ma_def = confirm_sym((spx < spx.rolling(200).mean()).dropna(), 15)
vix_def = confirm_sym((vix > 36.0), 2)
hy_def = confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20)

idx = voo.index
def align(s): return s.reindex(idx, method='ffill').fillna(False).astype(bool)
MA, VX, HYD = align(ma_def), align(vix_def), align(hy_def)
ret = voo.pct_change().fillna(0.0)
cash_d = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252)

def run(defense, name):
    sig = defense.shift(1).fillna(False).astype(bool)
    r = pd.Series(np.where(sig, cash_d, ret), index=idx)
    eq = (1+r).cumprod()
    yrs = (idx[-1]-idx[0]).days/365.25
    cagr = eq.iloc[-1]**(1/yrs)-1
    mdd = (eq/eq.cummax()-1).min()
    ent = int((sig & ~sig.shift(1).fillna(False).astype(bool)).sum())
    pct = sig.mean()*100
    print(f"{name:<18}{(eq.iloc[-1]-1)*100:>9.1f}%{cagr*100:>7.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>7.2f}{pct:>7.1f}%{ent:>5}")

print(f"{'전략':<18}{'누적':>10}{'CAGR':>8}{'MDD':>8}{'Calmar':>7}{'현금%':>8}{'진입':>5}")
run(pd.Series(False, index=idx), 'VOO 매수후보유')
run(MA, 'MA200만')
run(VX, 'VIX만')
run(HYD, 'HY-OAS만')
run(MA | VX, 'MA200+VIX')
run(MA | VX | HYD, '전체(현행)')
