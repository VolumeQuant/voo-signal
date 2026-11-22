# -*- coding: utf-8 -*-
"""1단계 보조: v2 70/30 MDD 차이(−17.4 vs README −16.1) 와 SPY 1999-04 CAGR 차이(9.38 vs 9.91) 가 현금이자 때문인지 확인."""
import datetime as dt
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
cash_map = {d: max(c, 0) / 100 / 252 for d, c in zip(A['^IRX'].dates, A['^IRX'].close)}
s2, e2 = D(1999, 4, 1), D(2026, 8, 7)

# 포트폴리오에 현금이자 넣기 위해 슬리브를 직접 구성
legs = [('SPY', 0.7), ('QQQ', 0.3)]
dailies = [(sym, w, build_daily(A[sym], *sig_for(sig, sym), hd, hv, s2, e2)) for sym, w in legs]
common = sorted(set(dailies[0][2]['dates']) & set(dailies[1][2]['dates']))
cash = ffill_lookup(cash_map, common, 0.0)
series = []
for sym, w, d in dailies:
    pos = {dd: i for i, dd in enumerate(d['dates'])}
    idx = [pos[dd] for dd in common]
    exp = exposure_baseline(**d)
    series.append(([d['adj'][i] for i in idx], [exp[i] for i in idx]))
for rb in [None, 'monthly', 'annual']:
    for use_cash in [False, True]:
        vals = [0.7, 0.3]
        held = [s[1][0] for s in series]
        eq = [1.0]
        for k in range(1, len(common)):
            tot = 0.0
            for i, (adj, exp) in enumerate(series):
                r = adj[k] / adj[k - 1] - 1
                cr = cash[k] if use_cash else 0.0
                vals[i] *= (1 + held[i] * r + (1 - held[i]) * cr)
                if exp[k - 1] != held[i]:
                    held[i] = exp[k - 1]
                tot += vals[i]
            d0, d1 = common[k - 1], common[k]
            if (rb == 'monthly' and d1.month != d0.month) or (rb == 'annual' and d1.year != d0.year):
                vals = [tot * 0.7, tot * 0.3]
            eq.append(tot)
        m = metrics(common, eq)
        print(f"70/30 리밸런스 {str(rb or '없음'):8s} 이자 {'T-bill' if use_cash else '0     '}: CAGR {m['cagr']*100:.2f}% / MDD {m['mdd']*100:.1f}% / Calmar {m['calmar']:.2f} / 최장침수 {m['uw_years']:.1f}년   (README 11.34% / -16.1%)")
_, _, _, tr, m = run_rule(A['SPY'], sig_for(sig, 'SPY'), hd, hv, s2, e2, cash_daily_map=cash_map)
print(f"SPY 단독 1999-04~ + T-bill 이자: CAGR {m['cagr']*100:.2f}% / MDD {m['mdd']*100:.1f}%   (README 9.91% / -18.8%)")
