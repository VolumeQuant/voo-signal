# -*- coding: utf-8 -*-
"""QQQ 혼합 연구 4 (최종 정직성 검증) — 슬리브 분리 신호 기준
[I] 블록별 + 반반 WF + 2000-01 시작 (30%/50% 혼합)
[J] 잃어버린 10년 확대(2004-2014): NDX 헛방어 비용 실측 (SPX단일 vs 슬리브분리)
[K] 2025 이득 제거 감도: 2024-12까지 절단 시 MDD 순위 유지되나
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'
FEE_ADJ = 0.0012 / 252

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

cal = spy.index.intersection(qqq.index)
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
rs = spy.pct_change().reindex(cal).fillna(0.0)
rq = (qqq.pct_change().reindex(cal).fillna(0.0) - FEE_ADJ)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
MA_S = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
MA_N = A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))
sS = (MA_S | HY).shift(1).fillna(False).astype(bool)
sN = (MA_N | HY).shift(1).fillna(False).astype(bool)

def series_mix(w, split=True):
    if split:
        rr = w * np.where(sN, cash, rq) + (1 - w) * np.where(sS, cash, rs)
    else:
        rr = np.where(sS, cash, w * rq + (1 - w) * rs)
    return pd.Series(rr, index=cal)

def seg_stats(r, a, b):
    r = r.loc[a:b]
    eq = (1 + r).cumprod()
    c = (eq.iloc[-1] ** (252 / len(r)) - 1) * 100
    d = ((eq / eq.cummax() - 1).min()) * 100
    return c, d

print("[I] 슬리브 분리 신호 — 블록/반반/2000시작 (30%·50%·0% 비교)")
SEGS = [('닷컴 99-03', START, '2003-12-31'), ('GFC 04-09', '2004-01-01', '2009-12-31'),
        ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
        ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07'),
        ('전반 99-12', START, '2012-12-31'), ('후반 13-26', '2013-01-01', '2026-08-07'),
        ('2000정점~', '2000-01-03', '2026-08-07')]
r0 = series_mix(0.0); r3 = series_mix(0.3); r5 = series_mix(0.5)
print(f"{'구간':<12}{'QQQ 0%':>16}{'QQQ 30%':>16}{'QQQ 50%':>16}")
for nm, a, b in SEGS:
    row = f"{nm:<12}"
    for r in (r0, r3, r5):
        c, d = seg_stats(r, a, b)
        row += f"{c:8.1f}/{d:6.1f}"
    print(row)

print("\n[J] 잃어버린 10년 확대 (2004-01~2014-12, QQQ 50%): SPX단일 vs 슬리브분리")
for nm, split in [('SPX 단일신호', False), ('슬리브 분리', True)]:
    c, d = seg_stats(series_mix(0.5, split), '2004-01-01', '2014-12-31')
    print(f"    {nm:<10}: CAGR {c:5.2f}%  MDD {d:6.1f}%")

print("\n[K] 2025 절단 (표본 끝 2024-12-31) — MDD 순위 유지 확인")
for w in (0.0, 0.3, 0.5, 1.0):
    for nm, split in [('SPX단일', False), ('슬리브', True)]:
        r = series_mix(w, split).loc[:'2024-12-31']
        eq = (1 + r).cumprod()
        yrs = (r.index[-1] - r.index[0]).days / 365.25
        c = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
        d = ((eq / eq.cummax() - 1).min()) * 100
        print(f"    QQQ{w*100:3.0f}% {nm}: CAGR {c:5.2f}%  MDD {d:6.1f}%")
