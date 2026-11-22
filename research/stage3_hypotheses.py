# -*- coding: utf-8 -*-
"""3단계. 보완 가설 검증 — (a) HY 되돌림 조기복귀 X∈{20,30,40,50}, (b) MA 괴리 분할복귀 Y∈{15,20,25,30}
-> STAGE3_HYPOTHESES.md, stage3_result.json"""
import datetime as dt
import json
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
WIN = {'2000': (D(2000, 1, 1), D(2003, 12, 31)), '2008': (D(2007, 1, 1), D(2009, 12, 31)), '2022': (D(2022, 1, 1), D(2023, 12, 31))}
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
GRID = [('(a) HY 되돌림', 'hy_retrace', 'X', [20, 30, 40, 50]), ('(b) MA 괴리 분할', 'ma_gap', 'Y', [15, 20, 25, 30])]
FN = {'hy_retrace': exposure_hy_retrace, 'ma_gap': exposure_ma_gap}

L = ['# 3단계. 보완 가설 검증 — "공포에 산다" 를 룰로', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자산 SPY(1997-07~) · QQQ(1999-04~) · 데이터 끝 {A['SPY'].dates[-1]}", '',
     '규칙 정의 (제가 정한 세부 해석 — 보고서에 명시):',
     '- (a) 방어 중 HY-OAS 가 **방어 기간 중 고점 × (1 − X/100) 이하**로 내려오면 가격 무관 전량 복귀. 복귀 뒤엔 기존 복귀조건(MA·HY 모두 해제)이 자연 충족될 때까지 보유 유지(같은 방어 안에서 재매도 없음). 그 뒤는 평소 룰.',
     '- (b) 방어 중 **지수 종가 ≤ MA200 × (1 − Y/100)** 이면 50% 복귀(래치, 되팔지 않음). 기존 복귀조건 충족 시 나머지 50%.',
     '- 2000·2008·2022 MDD = 각각 2000-01~2003-12 · 2007-01~2009-12 · 2022-01~2023-12 창 안의 최대낙폭(창 이전 러닝피크 포함) · 손실 기여 = 그 창의 전략 수익률.',
     '- 채택 기준: ① 전 기간 Calmar > 기존 룰 ② 2000·2008 MDD 가 기존 룰보다 나빠지지 않음 ③ 인접 격자점 중 하나 이상이 ①② 충족(고원). **SPY·QQQ 둘 다** ①②③ 이어야 채택.', '']

HEAD = ('| 룰 | CAGR | MDD | Calmar | 매매수(방어) | 최장침수 | 2000 MDD / 수익 | 2008 MDD / 수익 | 2022 MDD / 수익 | ① | ② | ③ | 왕복0.1% CAGR/MDD |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|')
verdict = {}  # (fn, val) -> {sym: (p1,p2,p3)}
for sym, start in ASSETS:
    s = sig_for(sig, sym)
    base_d, base_e, base_eq, base_tr, bm = run_rule(A[sym], s, hd, hv, start)
    _, _, _, _, bmc = run_rule(A[sym], s, hd, hv, start, cost_rt=0.001)
    bw = {k: window_stats(base_d['dates'], base_eq, *v) for k, v in WIN.items()}
    L += [f"## {sym} {start} ~", '', HEAD]

    def row(name, m, tr, w, mc, flags=('', '', '')):
        uw = f"{m['uw_years']:.1f}년" + ('(진행중)' if m['uw_ongoing'] else '')
        wtxt = ' | '.join(f"{w[k]['mdd']*100:.1f}% / {w[k]['ret']*100:+.1f}%" for k in ['2000', '2008', '2022'])
        return (f"| {name} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(tr)} ({n_round_trips(tr)}) | {uw} | {wtxt} | "
                f"{flags[0]} | {flags[1]} | {flags[2]} | {mc['cagr']*100:.2f}% / {mc['mdd']*100:.1f}% |")

    L.append(row('기존 룰(기준)', bm, base_tr, bw, bmc, ('기준', '기준', '기준')))
    for gname, fn, pname, vals in GRID:
        res = []
        for v in vals:
            _, _, eq, tr, m = run_rule(A[sym], s, hd, hv, start, exposure_fn=FN[fn], **{pname: v})
            _, _, _, _, mc = run_rule(A[sym], s, hd, hv, start, exposure_fn=FN[fn], cost_rt=0.001, **{pname: v})
            w = {k: window_stats(base_d['dates'], eq, *wv) for k, wv in WIN.items()}
            p1 = m['calmar'] > bm['calmar']
            p2 = (w['2000']['mdd'] >= bw['2000']['mdd'] - 1e-9) and (w['2008']['mdd'] >= bw['2008']['mdd'] - 1e-9)
            res.append((v, m, tr, w, mc, p1, p2))
        for i, (v, m, tr, w, mc, p1, p2) in enumerate(res):
            nb = [res[j] for j in (i - 1, i + 1) if 0 <= j < len(res)]
            p3 = any(r[5] and r[6] for r in nb)
            verdict.setdefault((fn, v), {})[sym] = (p1, p2, p3)
            fl = tuple('O' if p else 'X' for p in (p1, p2, p3))
            L.append(row(f"{gname} {pname}={v}", m, tr, w, mc, fl))
    L.append('')

# ---- 판정
L += ['## 판정', '', '| 가설 | 격자점 | SPY ①②③ | QQQ ①②③ | 결과 |', '|---|---|---|---|---|']
survivors = []
for gname, fn, pname, vals in GRID:
    for v in vals:
        vs = verdict[(fn, v)]
        ok = all(all(vs[sym]) for sym, _ in ASSETS)
        txt = lambda t: ''.join('O' if p else 'X' for p in t)
        L.append(f"| {gname} | {pname}={v} | {txt(vs['SPY'])} | {txt(vs['QQQ'])} | {'**채택 후보**' if ok else '기각'} |")
        if ok:
            survivors.append({'fn': fn, 'param': pname, 'value': v})
L.append('')
if survivors:
    L.append(f"살아남은 격자점: {survivors}. 4단계는 이 중 첫 번째를 사용.")
else:
    L.append('**살아남은 격자점 없음 → (a)·(b) 모두 기각.** 4단계는 기존 룰로 진행.')
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(BASE / 'STAGE3_HYPOTHESES.md', L)
json.dump({'survivors': survivors}, open(BASE / 'stage3_result.json', 'w'), indent=1)
