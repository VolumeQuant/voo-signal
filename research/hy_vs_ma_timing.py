# -*- coding: utf-8 -*-
"""Q10: HY leg가 MA200/15보다 먼저(또는 단독으로) 잡은 실제 사례.
1997~: HY 발동 에피소드별로 MA(SPX) 발동일과 대조, 각 시점의 SPX 고점대비 낙폭."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1990-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spx = px('^GSPC')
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

MA = hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15)
HYS = hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20)

cal = spx.index[spx.index >= '1997-07-01']
ma_d = MA.reindex(cal, method='ffill').fillna(False).astype(bool)
hy_d = HYS.reindex(cal, method='ffill').fillna(False).astype(bool)
pk = spx.cummax().reindex(cal, method='ffill')

def episodes(s):
    d = s.astype(int).diff().fillna(s.iloc[0].astype(int) if hasattr(s.iloc[0], 'astype') else int(s.iloc[0]))
    starts = list(s.index[d == 1]); ends = list(s.index[d == -1])
    return starts, ends

hs, he = episodes(hy_d)
ms, me = episodes(ma_d)

print("HY 발동 에피소드별 — MA200/15와 발화 시차 및 그 시점의 SPX 고점대비:")
print(f"{'HY 발동일':<12}{'HY시점 낙폭':>10} | {'가장 가까운 MA 발동일':<14}{'시차':>8}{'MA시점 낙폭':>10}")
for h0 in hs:
    off_h = (spx.asof(h0) / pk.asof(h0) - 1) * 100
    # h0 전후 1년 내 가장 가까운 MA 발동
    cands = [m0 for m0 in ms if abs((m0 - h0).days) < 400]
    if cands:
        m0 = min(cands, key=lambda x: abs((x - h0).days))
        off_m = (spx.asof(m0) / pk.asof(m0) - 1) * 100
        lag = (m0 - h0).days
        tag = f"{m0.date()}"
        print(f"{str(h0.date()):<12}{off_h:>9.1f}% | {tag:<14}{lag:>+6}일{off_m:>9.1f}%")
    else:
        print(f"{str(h0.date()):<12}{off_h:>9.1f}% | {'MA 발동 없음(±400일)':<14}{'':>8}{'—':>10}")
