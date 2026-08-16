# -*- coding: utf-8 -*-
"""Q8: GTT(성장-추세 타이밍) 아이디어를 현행 v2 위에 실측.
GTT 원리: 거시(실업률)가 나쁠 때만 추세방어 가동 → 평시 휩쏘 제거.
구현: rec = 실업률(1개월 발표지연 반영) > 12개월 평균. 방어 = (MA|HY) AND rec.
비교: 현행 (MA|HY) 상시 vs GTT 게이트 vs 참고(순수 B&H). 1999-04~, VOO70/QQQM30.
블록별(닷컴/GFC/COVID/2022/23-26)로 어디서 갈리는지 확인.
"""
import sys, io, subprocess
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
hy = pd.read_csv(r'C:\dev\claude-code\voo-signal\hy_history.csv', parse_dates=['date']).set_index('date')['hy'].dropna()

p = subprocess.run(['curl.exe', '-s', '-m', '60', 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE'],
                   capture_output=True, text=True)
un = pd.read_csv(io.StringIO(p.stdout))
un.columns = ['date', 'ur']
un['date'] = pd.to_datetime(un['date'])
un = un.set_index('date')['ur'].astype(float)
print(f"UNRATE {un.index[0].date()}~{un.index[-1].date()}, 최근 {un.iloc[-1]}%")

# rec 판정: t월 값은 t+1월 초 발표 → t+1월 중순부터 적용(보수적으로 발표+5영업일)
rec_m = (un > un.rolling(12).mean()).astype(bool)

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
rq = (qqq.pct_change().reindex(cal).fillna(0.0) - 0.0012 / 252)
tb = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252)
cash = tb.values

# rec 플래그를 일별로: 해당 월 값 발표시점(익월 10일)부터 반영
rec_pub = rec_m.copy()
rec_pub.index = rec_pub.index + pd.DateOffset(months=1, days=9)
rec_d = rec_pub.reindex(cal, method='ffill').fillna(False).astype(bool).values

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
MA_S = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
MA_N = A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))
sigS = (MA_S | HY).shift(1).fillna(False).astype(bool).values
sigN = (MA_N | HY).shift(1).fillna(False).astype(bool).values
sigS_gtt = sigS & rec_d
sigN_gtt = sigN & rec_d

m = np.asarray(cal >= '1999-04-01')
dates = cal[m]

def stats(r):
    eq = np.cumprod(1 + r)
    yrs = len(r) / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

def mix(sS, sN):
    return np.where(sS, cash, rs.values) * 0.7 + np.where(sN, cash, rq.values) * 0.3

VARIANTS = [('현행 (MA|HY) 상시', mix(sigS, sigN)),
            ('GTT: (MA|HY) AND 실업률악화', mix(sigS_gtt, sigN_gtt)),
            ('B&H 70/30', (0.7 * rs + 0.3 * rq).values)]
print(f"\n전기간 1999-04~ {'':<10}{'CAGR':>7}{'MDD':>8}{'Calmar':>7}")
for nm, r in VARIANTS:
    c, d, cl = stats(r[m])
    print(f"  {nm:<28}{c:>6.2f}%{d:>7.1f}%{cl:>7.2f}")

BLOCKS = [('닷컴 99-03', '1999-04-01', '2003-12-31'), ('GFC 07-09', '2007-01-01', '2009-12-31'),
          ('COVID 2020', '2020-01-01', '2020-12-31'), ('2022 약세', '2022-01-01', '2022-12-31'),
          ('23-26', '2023-01-01', '2026-12-31')]
print(f"\n블록별 CAGR/MDD")
print(f"{'블록':<12}{'현행':>16}{'GTT게이트':>16}{'B&H':>16}")
for bn, a, b in BLOCKS:
    bm = np.asarray((cal >= a) & (cal <= b))
    row = f"{bn:<12}"
    for nm, r in VARIANTS:
        eq = np.cumprod(1 + r[bm])
        c = (eq[-1] ** (252 / bm.sum()) - 1) * 100
        d = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
        row += f"{c:>8.1f}/{d:6.1f}"
    print(row)

# 휩쏘 절감 효과 확인: 방어일수와 헛방어(진입 후 지수가 더 오른 경우)
for nm, s in (('현행', sigS), ('GTT', sigS_gtt)):
    print(f"{nm}: SPX슬리브 방어일 비율 {s[m].mean()*100:.1f}%")
