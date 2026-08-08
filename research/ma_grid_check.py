# -*- coding: utf-8 -*-
"""격자 '최고 셀'의 정체 확인: 150/20(VOO)·250/5(NDX)의 MDD 발생일과 2025-03~06 방어 여부"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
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

for etf, src, start, P, C, label in [
        (spy, spx, '1997-07-01', 150, 20, 'VOO 150/20 (격자 1위)'),
        (spy, spx, '1997-07-01', 200, 15, 'VOO 200/15 (현행)'),
        (qqq, ndx, '1999-04-01', 250, 5, 'NDX 250/5 (격자 1위)'),
        (qqq, ndx, '1999-04-01', 200, 15, 'NDX 200/15 (현행)')]:
    cal = etf.index
    ret = etf.pct_change().fillna(0.0)
    cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
    m = cal >= start
    A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
    HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
    MA = A(hysteresis((src < src.rolling(P).mean()).dropna(), C, C))
    sig = (MA | HY).shift(1).fillna(False).astype(bool)
    r = pd.Series(np.where(sig[m], cash[m], ret[m]), index=cal[m])
    eq = (1 + r).cumprod(); dd = eq / eq.cummax() - 1
    s25 = sig[m].loc['2025-02-01':'2025-07-01'].astype(int)
    sw = s25.diff().fillna(0)
    ep = [f"{d.date()}{'진입' if v > 0 else '복귀'}" for d, v in sw[sw != 0].items()]
    print(f"{label}: MDD {dd.min()*100:.1f}% @ {dd.idxmin().date()} | 2025-02~07 방어 전환: {ep if ep else '없음'}")
