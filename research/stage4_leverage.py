# -*- coding: utf-8 -*-
"""4단계. 레버리지 — 3단계 생존 룰(없으면 기존 룰)을 QLD·TQQQ 에 적용 -> STAGE4_LEVERAGE.md"""
import datetime as dt
import json
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
s1 = json.load(open(BASE / 'stage1_result.json'))
s3 = json.load(open(BASE / 'stage3_result.json'))
RB = s1['rebalance']
if s3['survivors']:
    sv = s3['survivors'][0]
    FN = {'hy_retrace': exposure_hy_retrace, 'ma_gap': exposure_ma_gap}[sv['fn']]
    KW = {sv['param']: sv['value']}
    RULE = f"3단계 생존 룰 {sv['fn']} {sv['param']}={sv['value']}"
else:
    FN, KW, RULE = exposure_baseline, {}, '기존 룰(3단계 생존 룰 없음)'

L = ['# 4단계. 레버리지 (QLD 2배 · TQQQ 3배)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 적용 룰 = **{RULE}** · 신호 지수 ^NDX · 포트폴리오 리밸런스 = {RB or '없음'} (1단계 README 재현에서 가장 가까웠던 방식)", '']

PER = [('2006-06-21 ~ (QLD 상장)', D(2006, 6, 21), ['QQQ', 'QLD']),
       ('2010-02-11 ~ (TQQQ 상장)', D(2010, 2, 11), ['QQQ', 'QLD', 'TQQQ']),
       ('2011-09-01 ~ (4종 공통)', D(2011, 9, 1), ['QQQ', 'QLD', 'TQQQ'])]
L += ['## 1. 룰 적용 결과', '', 'TQQQ 는 2010-02 상장이라 2006~ 구간은 없음(합성 레버리지는 과제 범위 밖이라 만들지 않음).', '']
res = {}
for title, st, syms in PER:
    L += [f"### {title}", '', TABLE_HEAD]
    for sym in syms:
        s = sig_for(sig, sym)
        _, bh, bm = buy_hold(A[sym], st)
        d, e, eq, tr, m = run_rule(A[sym], s, hd, hv, st, exposure_fn=FN, **KW)
        _, _, _, _, mc = run_rule(A[sym], s, hd, hv, st, exposure_fn=FN, cost_rt=0.001, **KW)
        L.append(fmt_row(f"{sym} B&H", bm, []))
        L.append(fmt_row(f"{sym} 룰", m, tr, mc))
        res[(st, sym)] = (d['dates'], eq, bh, m, bm)
    L.append('')

# ---- 2. 폭락 구간별 낙폭
FAST = [('빠른 폭락 2011-07~09', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 폭락 2018-10~12', D(2018, 10, 1), D(2018, 12, 31)),
        ('빠른 폭락 2020-02~04', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 폭락 2025-02~04', D(2025, 2, 1), D(2025, 4, 30))]
SLOW = [('느린 약세장 2008 GFC', D(2007, 10, 1), D(2009, 3, 31)), ('느린 약세장 2022', D(2022, 1, 1), D(2022, 12, 31))]
L += ['## 2. 구간별 실제 낙폭 — 룰 적용 후 (괄호 = B&H). 구간 안 최대낙폭, 구간 이전 러닝피크 포함', '',
      '2006-06-21~ 시계열(QQQ·QLD) 과 2010-02-11~ 시계열(TQQQ) 사용.', '',
      '| 구간 | QQQ 룰 (B&H) | QLD 룰 (B&H) | TQQQ 룰 (B&H) | QLD/QQQ 낙폭 배율 | TQQQ/QQQ 낙폭 배율 |', '|---|---|---|---|---|---|']
for name, a, b in FAST + SLOW:
    cells, mdds = [], {}
    for sym, st in [('QQQ', D(2006, 6, 21)), ('QLD', D(2006, 6, 21)), ('TQQQ', D(2010, 2, 11))]:
        ds, eq, bh, _, _ = res[(st, sym)]
        w = window_stats(ds, eq, a, b)
        wb = window_stats(ds, bh, a, b)
        if w is None or a < ds[0]:
            cells.append('—')
            mdds[sym] = None
        else:
            cells.append(f"{w['mdd']*100:.1f}% ({wb['mdd']*100:.1f}%)")
            mdds[sym] = w['mdd']
    ratio = lambda x: f"{mdds[x]/mdds['QQQ']:.1f}x" if (mdds.get(x) is not None and mdds.get('QQQ')) else '—'
    L.append(f"| {name} | {cells[0]} | {cells[1]} | {cells[2]} | {ratio('QLD')} | {ratio('TQQQ')} |")
L.append('')

# ---- 3. 결론 (수치 자동)
L += ['## 3. 결론 — "룰 적용 시 MDD 20% 이내 유지되는가"', '']
for sym in ['QLD', 'TQQQ']:
    for title, st, syms in PER:
        if sym not in syms:
            continue
        m = res[(st, sym)][3]
        L.append(f"- {sym} {title}: 전 기간 MDD {m['mdd']*100:.1f}% → **{'된다' if m['mdd'] >= -0.20 else '안 된다'}** (CAGR {m['cagr']*100:.2f}% · Calmar {m['calmar']:.2f} · 최장침수 {m['uw_years']:.1f}년)")
L.append('')

# ---- 4. 70/30 포트폴리오 — QQQM 슬리브를 QLD 로
L += ['## 4. 70/30 포트폴리오 — QQQM(QQQ) 슬리브를 QLD 로 바꾸면', '',
      '| 기간 | 포트폴리오 | CAGR | MDD | Calmar | 최장침수 | 왕복0.1% CAGR / MDD |', '|---|---|---|---|---|---|---|']
for title, st, legs_list in [('2011-09-01 ~', D(2011, 9, 1), [[('VOO', 0.7), ('QQQ', 0.3)], [('VOO', 0.7), ('QLD', 0.3)], [('VOO', 0.7), ('TQQQ', 0.3)]]),
                             ('2006-06-21 ~ (SPY 대리)', D(2006, 6, 21), [[('SPY', 0.7), ('QQQ', 0.3)], [('SPY', 0.7), ('QLD', 0.3)]])]:
    for legs in legs_list:
        name = ' + '.join(f"{s} {int(w*100)}%" for s, w in legs)
        _, eq, tr, m = build_portfolio(A, sig, hd, hv, legs, st, exposure_fn=FN, rebalance=RB, **KW)
        _, _, _, mc = build_portfolio(A, sig, hd, hv, legs, st, exposure_fn=FN, rebalance=RB, cost_rt=0.001, **KW)
        _, _, _, mb = build_portfolio(A, sig, hd, hv, legs, st, exposure_fn=exposure_always, rebalance=RB)
        L.append(f"| {title} | {name} 룰 | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {m['uw_years']:.1f}년 | {mc['cagr']*100:.2f}% / {mc['mdd']*100:.1f}% |")
        L.append(f"| {title} | {name} B&H | {mb['cagr']*100:.2f}% | {mb['mdd']*100:.1f}% | {mb['calmar']:.2f} | {mb['uw_years']:.1f}년 | — |")
L.append('')
write_md(BASE / 'STAGE4_LEVERAGE.md', L)
