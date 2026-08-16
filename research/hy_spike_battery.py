# -*- coding: utf-8 -*-
"""Q13: HY 속도 leg 검증 배터리 — k1 +10~15% 능선이 진짜인가.
[1] 정의 변형: 상대(k1/k5, 10/12.5/15%) x 절대(5일 +0.3/0.5%p) x 확인(1/2일)
[2] 절단 안정성: 전체 / ~2019 / ~2024 / 전반97-11 / 후반12-26
[3] 사건 귀속: k1+15%가 추가/조기화한 방어 구간 전수 — 각 구간의 회피수익
[4] 1일 지연 하 성능 (실전 조건)
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1990-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, spx, irx = px('SPY'), px('^GSPC'), px('^IRX')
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

cal = spy.index
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
r = spy.pct_change().fillna(0.0)
cash = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252).values
MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HY0 = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
BASE = MA | HY0

def stats_between(sig, a, b, lag=1):
    msk = np.asarray((cal >= a) & (cal <= b))
    rr = np.where(sig.shift(lag).fillna(False).astype(bool).values, cash, r.values)[msk]
    eq = np.cumprod(1 + rr)
    yrs = len(rr) / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

def spike(kind, k, thr, cf):
    if kind == 'rel':
        raw = ((hy / hy.shift(k) - 1) >= thr).fillna(False)
    else:
        raw = ((hy - hy.shift(k)) >= thr).fillna(False)
    return A(hysteresis(raw, cf, 20))

CELLS = [('rel k1+10% cf1', spike('rel', 1, 0.10, 1)), ('rel k1+12.5% cf1', spike('rel', 1, 0.125, 1)),
         ('rel k1+15% cf1', spike('rel', 1, 0.15, 1)), ('rel k5+15% cf1', spike('rel', 5, 0.15, 1)),
         ('rel k1+15% cf2', spike('rel', 1, 0.15, 2)), ('abs 5d+0.3%p cf1', spike('abs', 5, 0.30, 1)),
         ('abs 5d+0.5%p cf1', spike('abs', 5, 0.50, 1))]

CUTS = [('전체 97-26', '1997-07-01', '2026-12-31'), ('~2019', '1997-07-01', '2019-12-31'),
        ('~2024', '1997-07-01', '2024-12-31'), ('전반 97-11', '1997-07-01', '2011-12-31'),
        ('후반 12-26', '2012-01-01', '2026-12-31')]

print("[1][2] 정의 x 절단 — Calmar (현행OR / 기준=현행)")
hdr = f"{'셀':<18}" + ''.join(f"{cn.split()[0]:>10}" for cn, _, _ in CUTS)
print(hdr)
row = f"{'현행(기준)':<18}"
for cn, a, b in CUTS:
    _, _, cl = stats_between(BASE, a, b)
    row += f"{cl:>10.2f}"
print(row)
for nm, S in CELLS:
    row = f"{nm:<18}"
    for cn, a, b in CUTS:
        _, _, cl = stats_between(BASE | S, a, b)
        row += f"{cl:>10.2f}"
    print(row)

print("\nMDD (전체 97-26): 현행 vs 셀별")
_, d0, _ = stats_between(BASE, '1997-07-01', '2026-12-31')
line = f"현행 {d0:.1f}% | "
for nm, S in CELLS:
    _, d1, _ = stats_between(BASE | S, '1997-07-01', '2026-12-31')
    line += f"{nm.split()[1] if 'rel' in nm else nm.split()[1]}:{d1:.1f}% "
print(line)

# [3] 사건 귀속: k1+15% cf1 이 현행 대비 바꾼 방어일들의 구간 전수
print("\n[3] rel k1+15% cf1 — 현행에 없던 방어일 구간 전수 (구간, SPY 수익 = 회피한 손익)")
S = CELLS[2][1]
add = (BASE | S) & ~BASE
add_l = add.shift(1).fillna(False).astype(bool)
d = add_l.astype(int).diff().fillna(0)
starts = list(cal[d == 1]); ends = list(cal[d == -1])
tot = 0.0
for st in starts:
    en = next((e for e in ends if e > st), cal[-1])
    seg = r[(cal >= st) & (cal < en)]
    ret = ((1 + seg).prod() - 1) * 100
    tot += ret
    print(f"  {st.date()} ~ {en.date()} ({len(seg)}일): 시장 {ret:+.1f}% -> 회피 {'이득' if ret < 0 else '비용'}")
print(f"  합계(방어로 피한 시장수익 총합): {tot:+.1f}% (음수일수록 leg 기여)")
