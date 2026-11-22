# -*- coding: utf-8 -*-
"""표본 검증: 데이터 수집 + SPY v1 재현 (README 10.33% / -18.8%, 방어 18회, B&H 9.60% / -55.2%)"""
import datetime as dt
from mahy_lib import *

syms = ['SPY', 'QQQ', 'QLD', 'TQQQ', 'VOO', '^GSPC', '^NDX', '^IRX']
A = {}
for s in syms:
    d, c, a = fetch_yahoo(s)
    A[s] = Asset(s, d, c, a)
    print(f"{s:6s} {d[0]} ~ {d[-1]}  n={len(d)}  last close={c[-1]:.2f} adj={a[-1]:.2f}")
hd, hv = fetch_hy()
print(f"HY     {hd[0]} ~ {hd[-1]}  n={len(hd)}  last={hv[-1]:.2f}")

spx = (A['^GSPC'].dates, A['^GSPC'].close)
start, end = dt.date(1997, 7, 1), dt.date(2026, 8, 7)
daily, exp, eq, tr, m = run_rule(A['SPY'], spx, hd, hv, start, end)
_, bh_eq, bm = buy_hold(A['SPY'], start, end)
print('\nSPY v1 재현 (현금이자 0):')
print(TABLE_HEAD)
print(fmt_row('B&H', bm, []))
print(fmt_row('기존 룰', m, tr))
# 현금이자 반영(^IRX)
irx = A['^IRX']
cash_map = {d: max(c, 0) / 100 / 252 for d, c in zip(irx.dates, irx.close)}
_, _, eq2, tr2, m2 = run_rule(A['SPY'], spx, hd, hv, start, end, cash_daily_map=cash_map)
print(fmt_row('기존 룰 + T-bill 이자(^IRX)', m2, tr2))
print('\n방어 에피소드 (매도일 / 재매수일):')
sells = [t for t in tr if t[2] < t[1]]
buys = [t for t in tr if t[2] > t[1]]
for s in sells:
    b = next((b for b in buys if b[0] > s[0]), None)
    print(f"  {s[0]} {s[3]:.2f} -> {b[0] if b else '진행중'} {b[3] if b else 0:.2f}")
