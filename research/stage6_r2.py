# -*- coding: utf-8 -*-
"""6단계 2라운드. 조기 복귀 + 손절 + 경과기간 게이트 -> STAGE6_EARLY_STOP_R2.md
격자: A {R20, GC20/200} × B 분할 {4,6,8} × D 손절 {-2%,-3%,-5%} × E 게이트 {없음, 4개월, 2개월} = 54룰. C 간격 +15% 고정."""
import datetime as dt
import json
import math
import time
from mahy_lib import *
from early_lib import prep, episodes_baseline, run_rule, add_months

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
AX_A = ['R20', 'GC20/200']
AX_B = [4, 6, 8]
AX_D = ['-2%', '-3%', '-5%']
AX_E = ['없음', '4개월', '2개월']          # 인접 순서 = 제한 약 → 강
E_M = {'없음': None, '4개월': 4, '2개월': 2}
C_FIX = '+15%'
RULES = [(a, b, d, e) for a in AX_A for b in AX_B for d in AX_D for e in AX_E]
assert len(RULES) == 54
EVENTS = [('2011', D(2011, 7, 1), D(2011, 9, 30)), ('2018', D(2018, 10, 1), D(2018, 12, 31)), ('2020', D(2020, 2, 1), D(2020, 4, 30)),
          ('2001~2002', D(2000, 3, 1), D(2002, 12, 31)), ('2008', D(2007, 10, 1), D(2009, 3, 31))]
FAST = {'2011', '2018', '2020'}


def rname(r):
    a, b, d, e = r
    return f"{a} · {b}분할 · 손절 {d} · 게이트 {e}"


def run(daily, r, cost=0.0):
    a, b, d, e = r
    return run_rule(daily, (a, b, C_FIX, d), cost_rt=cost, gate_months=E_M[e])


def event_stats(d, x, w0, w1):
    """창과 겹치는 기존 룰 방어 에피소드 안의 조기 라운드: 건수 · 손절 수 · 실현(복리) · 끝까지 보유 · 첫 신호일"""
    ds, adj = d['daily']['dates'], d['daily']['adj']
    n, st, acc, hold, first = 0, 0, 1.0, None, None
    for i0, i1 in d['eps']:
        e1 = i1 if i1 else len(ds) - 1
        if not (ds[i0] <= w1 and ds[e1] >= w0):
            continue
        rs = [rd for rd in x['rounds'] if i0 <= rd['entry_k'] <= e1]
        for rd in rs:
            n += 1
            st += rd['reason'] == '손절'
            acc *= (1 + rd['pnl'])
            if first is None:
                first = rd['sig']
        if rs and i1 and hold is None:
            hold = adj[i1] / adj[rs[0]['entry_k']] - 1
    return {'n': n, 'stops': st, 'real': acc - 1, 'hold': hold, 'first': first}


# ---------------------------------------------------------------- 실행
DATA, RES = {}, {}
t1 = time.time()
for sym, start in ASSETS:
    daily = prep(A_, sig, hd, hv, sym, start)
    base_eq, base_tr = simulate(daily['dates'], daily['adj'], [0.0 if b else 1.0 for b in daily['base_def']])
    DATA[sym] = {'daily': daily, 'bm': metrics(daily['dates'], base_eq), 'base_tr': base_tr,
                 'bw': {k: window_stats(daily['dates'], base_eq, *v) for k, v in {'2000': (D(2000, 1, 1), D(2003, 12, 31)), '2008': (D(2007, 1, 1), D(2009, 12, 31)), '2022': (D(2022, 1, 1), D(2023, 12, 31))}.items()},
                 'eps': episodes_baseline(daily['base_def'])}
    for r in RULES:
        x = run(daily, r)
        x['mc'] = run(daily, r, cost=0.001)['m']
        x['ev'] = {nm: event_stats(DATA[sym], x, w0, w1) for nm, w0, w1 in EVENTS}
        RES[(sym, r)] = x
sim_sec = time.time() - t1
base_avg = (DATA['SPY']['bm']['calmar'] + DATA['QQQ']['bm']['calmar']) / 2

L = ['# 6단계 2라운드. 조기 복귀 + 손절 + 경과기간 게이트 (54룰)', '',
     '**⚠️ 인샘플: 1라운드와 같은 표본에서 격자를 좁혀 돌린다. 교차 검증(출력 4)만 아웃오브샘플 성격.**', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DATA['SPY']['daily']['dates'][-1]} · 시뮬레이션 {len(RULES)*2*2}회 {sim_sec:.1f}초 · 1라운드 코드·상태기계·출력 형식 그대로(`early_lib.py` 공유, 1라운드 재실행 결과 동일 확인)", '',
     '## 정의',
     '- 1라운드 정의 전부 동일(지수 종가 신호 · ETF 수정종가 체결 · 다음 날 종가 · 이자 0 · 비용 0 / 왕복 0.1% 병기 · 매도 룰 불변 · 조기 보유 중 재매도 = 손절만 · 재신호 정의 · 손절 = 분할 트리거 지수 종가 단순평균 대비).',
     f"- C 간격 **{C_FIX} 고정**(1라운드 민감도 0.05 로 둔감).",
     '- **E 게이트**: 조기 복귀 **첫 진입** 신호를 방어 시작(기존 룰 매도 체결일) 후 N개월(달력) 이내에만 허용. 지나면 그 방어 안에서 새 진입 없음(기존 복귀조건만). 이미 보유 중인 조기 포지션의 추가 분할·손절은 게이트와 무관하게 그대로. 손절 뒤 재진입도 게이트 안이어야 함.',
     '- 격자 인접(③): A 는 서로, B 4↔6↔8, D −2↔−3↔−5, E 없음↔4개월↔2개월(제한 약→강 순).',
     '- 경계 판정 규칙(출력 3): 축 값별 양자산 평균 Calmar 로 — 경계값이 직전 값보다 0.02 넘게 좋으면 **계속 좋아짐**(3라운드 격자 제안) · 경계값이 기존 룰 평균(0.62)과 0.02 이내면 **기존 룰에 수렴** · 그 외(경계값이 직전보다 나쁘거나 개선 ≤0.02)는 **꺾임**.', '']

# ---- 출력 1
HEAD1 = ('| 룰 | CAGR | MDD | Calmar | 매매수 | 최장침수 | 조기복귀 | 손절 | 핑퐁≤20일(≤5일) | 2000 MDD | 2008 MDD | 2022 MDD | 왕복0.1% CAGR / MDD / Calmar |\n'
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|')
L += ['## 출력 1 — 성적표 (격자 순서)', '']
for sym, _ in ASSETS:
    d = DATA[sym]
    bm, bw = d['bm'], d['bw']
    L += [f"### {sym}", '', HEAD1,
          f"| **기존 룰** | {bm['cagr']*100:.2f}% | {bm['mdd']*100:.1f}% | {bm['calmar']:.2f} | {len(d['base_tr'])} | {bm['uw_years']:.1f}년 | 0 | 0 | 0 | {bw['2000']['mdd']*100:.1f}% | {bw['2008']['mdd']*100:.1f}% | {bw['2022']['mdd']*100:.1f}% | — |"]
    for r in RULES:
        x = RES[(sym, r)]
        m, w, mc = x['m'], x['w'], x['mc']
        L.append(f"| {rname(r)} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(x['tr'])} | {m['uw_years']:.1f}년 | {x['early']} | {x['stops']} | {x['pp20']} ({x['pp5']}) | "
                 f"{w['2000']['mdd']*100:.1f}% | {w['2008']['mdd']*100:.1f}% | {w['2022']['mdd']*100:.1f}% | {mc['cagr']*100:.2f}% / {mc['mdd']*100:.1f}% / {mc['calmar']:.2f} |")
    L.append('')

# ---- 출력 2 민감도
L += ['## 출력 2 — 민감도 표 (축 값별 Calmar 평균 · 범위)', '', '| 축 | 값 | 룰 수 | SPY 평균 (범위) | QQQ 평균 (범위) | 양자산 평균 |', '|---|---|---|---|---|---|']
AXES = [('A 신호', 0, AX_A), ('B 분할', 1, AX_B), ('D 손절', 2, AX_D), ('E 게이트', 3, AX_E)]
sens = {}
for axname, idx, vals in AXES:
    for v in vals:
        rs = [r for r in RULES if r[idx] == v]
        cells = {}
        for sym, _ in ASSETS:
            cs = [RES[(sym, r)]['m']['calmar'] for r in rs]
            cells[sym] = (sum(cs) / len(cs), min(cs), max(cs))
        both = (cells['SPY'][0] + cells['QQQ'][0]) / 2
        sens.setdefault(axname, []).append((v, both, cells['SPY'][0], cells['QQQ'][0]))
        L.append(f"| {axname} | {v} | {len(rs)} | {cells['SPY'][0]:.2f} ({cells['SPY'][1]:.2f}~{cells['SPY'][2]:.2f}) | {cells['QQQ'][0]:.2f} ({cells['QQQ'][1]:.2f}~{cells['QQQ'][2]:.2f}) | {both:.2f} |")
L += ['', f"기준(기존 룰) Calmar: SPY {DATA['SPY']['bm']['calmar']:.2f} · QQQ {DATA['QQQ']['bm']['calmar']:.2f} · 평균 {base_avg:.2f}", '', '축별 양자산 평균의 최대−최소:']
for axname, vs in sens.items():
    rng = max(b for _, b, _, _ in vs) - min(b for _, b, _, _ in vs)
    order = ' > '.join(f"{v}({b:.2f})" for v, b, _, _ in sorted(vs, key=lambda t: -t[1]))
    L.append(f"- {axname}: {rng:.2f} — {order} → {'움직임' if rng >= 0.05 else '안 움직임'}")
L.append('')

# E 사건별 — (E, A) 집계
L += ['### E 게이트 — 사건별 조기 진입 발생과 손익 (게이트가 빠른 폭락 2011·2018·2020 과 느린 약세장 2001~2002·2008 을 갈랐는가)', '',
      '집계 단위 = 같은 (E, A) 의 9룰(B×D). 진입 = 그 사건과 겹치는 기존 룰 방어 에피소드 안에서 조기 진입이 1회 이상 있었던 룰 수. 실현 = 그 룰들의 라운드 복리 손익 평균. 끝까지 보유 = 첫 조기 진입가 → 기존 복귀가(룰 평균, 손절 없이 들고 있었다면).', '',
      '| 사건 | E | A | SPY 진입 룰/9 | SPY 평균 라운드(손절) | SPY 평균 실현 | SPY 끝까지 보유 | QQQ 진입 룰/9 | QQQ 평균 라운드(손절) | QQQ 평균 실현 | QQQ 끝까지 보유 |', '|---|---|---|---|---|---|---|---|---|---|---|']
for nm, _, _ in EVENTS:
    for e in AX_E:
        for a in AX_A:
            row = [nm, e, a]
            for sym, _ in ASSETS:
                xs = [RES[(sym, r)]['ev'][nm] for r in RULES if r[0] == a and r[3] == e]
                hit = [v for v in xs if v['n'] > 0]
                if not hit:
                    row += ['0', '—', '—', '—']
                else:
                    holds = [v['hold'] for v in hit if v['hold'] is not None]
                    row += [f"{len(hit)}", f"{sum(v['n'] for v in hit)/len(hit):.1f} ({sum(v['stops'] for v in hit)/len(hit):.1f})",
                            f"{sum(v['real'] for v in hit)/len(hit)*100:+.1f}%", f"{sum(holds)/len(holds)*100:+.1f}%" if holds else '—']
            L.append('| ' + ' | '.join(row) + ' |')
L.append('')
# 룰별 사건 표
L += ['### 룰별 사건 표 — 칸 = 라운드 수(손절) / 실현 손익. "—" = 조기 진입 없음', '',
      '| 룰 | ' + ' | '.join(f"SPY {nm}" for nm, _, _ in EVENTS) + ' | ' + ' | '.join(f"QQQ {nm}" for nm, _, _ in EVENTS) + ' |', '|---|' + '---|' * 10]
for r in RULES:
    cells = []
    for sym, _ in ASSETS:
        for nm, _, _ in EVENTS:
            v = RES[(sym, r)]['ev'][nm]
            cells.append('—' if v['n'] == 0 else f"{v['n']}({v['stops']}) / {v['real']*100:+.1f}%")
    L.append(f"| {rname(r)} | " + ' | '.join(cells) + ' |')
L.append('')
# 그룹 분리 요약
L += ['### 게이트 분리 요약 — 54룰 중 사건별 조기 진입이 있었던 룰 수 (E별 18룰)', '', '| E | ' + ' | '.join(f"SPY {nm}" for nm, _, _ in EVENTS) + ' | ' + ' | '.join(f"QQQ {nm}" for nm, _, _ in EVENTS) + ' |', '|---|' + '---|' * 10]
for e in AX_E:
    cells = []
    for sym, _ in ASSETS:
        for nm, _, _ in EVENTS:
            cells.append(str(sum(1 for r in RULES if r[3] == e and RES[(sym, r)]['ev'][nm]['n'] > 0)))
    L.append(f"| {e} | " + ' | '.join(cells) + ' |')
L.append('')

# ---- 출력 3 경계 판정
L += ['## 출력 3 — 경계 판정 (양자산 평균 Calmar · 괄호 SPY / QQQ)', '', '| 축 | 값 순서(1라운드 경계 → 확장) | 평균 Calmar | 판정 |', '|---|---|---|---|']
bound = {}
for axname, idx, vals, order in [('B 분할', 1, AX_B, [4, 6, 8]), ('D 손절', 2, AX_D, ['-5%', '-3%', '-2%']), ('E 게이트', 3, AX_E, ['없음', '4개월', '2개월'])]:
    ms = {v: next(t for t in sens[axname] if t[0] == v) for v in vals}
    seq = ' → '.join(f"{v} {ms[v][1]:.2f} ({ms[v][2]:.2f}/{ms[v][3]:.2f})" for v in order)
    last, prev = ms[order[-1]][1], ms[order[-2]][1]
    if abs(last - base_avg) <= 0.02:
        verdict = '기존 룰에 수렴'
    elif last - prev > 0.02:
        verdict = '계속 좋아짐'
    else:
        verdict = '꺾임' + ('(정체 ≤0.02)' if last >= prev else '')
    bound[axname] = (verdict, order[-1], last)
    L.append(f"| {axname} | {seq} | 경계 {order[-1]} = {last:.2f} | **{verdict}** |")
L += ['', 'A 신호는 범주형(2값)이라 경계 판정 없음. 1라운드 지시에 따라 더 느린 신호는 기존 복귀조건과 같아져 제외.', '']

# ---- 순위 · 교차
rank = {sym: sorted(RULES, key=lambda r: -RES[(sym, r)]['m']['calmar']) for sym, _ in ASSETS}
top10 = {sym: rank[sym][:10] for sym, _ in ASSETS}
avg_rank = sorted(RULES, key=lambda r: -(RES[('SPY', r)]['m']['calmar'] + RES[('QQQ', r)]['m']['calmar']) / 2)
both_top = [r for r in RULES if r in top10['SPY'] and r in top10['QQQ']]
L += ['## 출력 4-1 — 교차 검증', '']
for sym, other in (('SPY', 'QQQ'), ('QQQ', 'SPY')):
    L += [f"### {sym} Calmar 상위 10 → {other}", '', f"| 순위 | 룰 | {sym} Calmar / MDD | {other} Calmar / MDD | {other} 순위 |", '|---|---|---|---|---|']
    for i, r in enumerate(top10[sym], 1):
        a, b = RES[(sym, r)]['m'], RES[(other, r)]['m']
        L.append(f"| {i} | {rname(r)} | {a['calmar']:.2f} / {a['mdd']*100:.1f}% | {b['calmar']:.2f} / {b['mdd']*100:.1f}% | {rank[other].index(r)+1} |")
    L.append('')
L.append(f"양쪽 상위 10 교집합: {', '.join(rname(r) for r in both_top) if both_top else '**없음**'}")
L.append('')

# ---- 핑퐁
L += ['## 출력 4-2 — 핑퐁 집계 (손절 뒤 20거래일 안 재진입)', '',
      '| 자산 | 룰 수 | 손절 합계 | 핑퐁≤20일 | 핑퐁≤5일 | 핑퐁 라운드 손실(복리, 룰 평균) | 재진입가/손절가 −1 (룰 평균) | 핑퐁 최다 룰 |', '|---|---|---|---|---|---|---|---|']
for sym, _ in ASSETS:
    xs = [RES[(sym, r)] for r in RULES]
    worst = max(RULES, key=lambda r: RES[(sym, r)]['pp20'])
    L.append(f"| {sym} | {len(RULES)} | {sum(x['stops'] for x in xs)} | {sum(x['pp20'] for x in xs)} | {sum(x['pp5'] for x in xs)} | {sum(x['pp_cost'] for x in xs)/len(xs)*100:+.1f}% | {sum(x['pp_prem'] for x in xs)/len(xs)*100:+.1f}% | {rname(worst)} ({RES[(sym, worst)]['pp20']}건) |")
L.append('')

# ---- 장부
L += ['## 출력 4-3 — 2000~2002 · 2008 장부 (양자산 평균 Calmar 상위 10룰)', '',
      '손익 = 라운드 동안 전략 자산 변화(분할 비중 반영) · 매수가 = 분할 체결가(수정) 단순평균 · 에피소드 끝: 전략 실현 / 끝까지 보유 / 현금 0%', '']
for r in avg_rank[:10]:
    L += [f"### {rname(r)} — Calmar SPY {RES[('SPY', r)]['m']['calmar']:.2f} · QQQ {RES[('QQQ', r)]['m']['calmar']:.2f}", '']
    for sym, _ in ASSETS:
        d = DATA[sym]
        ds, adj = d['daily']['dates'], d['daily']['adj']
        x = RES[(sym, r)]
        for wname, w0, w1 in EVENTS[3:]:
            for i0, i1 in d['eps']:
                e1 = i1 if i1 else len(ds) - 1
                if not (ds[i0] <= w1 and ds[e1] >= w0):
                    continue
                rs = [rd for rd in x['rounds'] if i0 <= rd['entry_k'] <= e1]
                L += [f"**{sym} · {wname} · 방어 {ds[i0]} ~ {ds[e1]}** (기존 복귀가 {adj[e1]:.2f})", '', '| 신호일 | 분할 수 | 매수가(평균) | 종료일 | 종료사유 | 손익 |', '|---|---|---|---|---|---|']
                acc = 1.0
                for rd in rs:
                    acc *= (1 + rd['pnl'])
                    L.append(f"| {rd['sig']} | {rd['ntr']}/{r[1]} | {rd['avg_adj']:.2f} | {ds[rd['exit_k']]} | {rd['reason']} | {rd['pnl']*100:+.1f}% |")
                if rs:
                    L.append(f"| **합계** | {len(rs)}라운드 · 손절 {sum(1 for rd in rs if rd['reason']=='손절')} | | | | 전략 실현 **{(acc-1)*100:+.1f}%** / 끝까지 보유 {(adj[e1]/adj[rs[0]['entry_k']]-1)*100:+.1f}% / 현금 0% |")
                else:
                    L.append('| (조기 진입 없음 — 게이트 또는 신호 미발생) | | | | | 0% / — / 0% |')
                L.append('')


# ---- 채택 기준
def neighbors(r):
    a, b, d, e = r
    out = [(AX_A[1 - AX_A.index(a)], b, d, e)]
    for ax, i, vals in ((1, AX_B.index(b), AX_B), (2, AX_D.index(d), AX_D), (3, AX_E.index(e), AX_E)):
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                q = list(r)
                q[ax] = vals[j]
                out.append(tuple(q))
    return out


def c1(r):
    return all(RES[(s, r)]['m']['calmar'] > DATA[s]['bm']['calmar'] + 1e-12 for s, _ in ASSETS)


def c2(r):
    return all(RES[(s, r)]['m']['mdd'] >= DATA[s]['bm']['mdd'] * 1.2 - 1e-12 for s, _ in ASSETS)


L += ['## 채택 기준 판정', '', '① Calmar > 기존 룰(SPY·QQQ 둘 다) · ② MDD ≤ 기존 룰 × 1.2 · ③ 인접점 절반 이상 ① · ④ 교차 양쪽 상위 10', '',
      '| 룰 | SPY Calmar | QQQ Calmar | ① | ② | ③ | ④ | 결과 |', '|---|---|---|---|---|---|---|---|']
cands, n1 = [], 0
for r in RULES:
    p1, p2, p4 = c1(r), c2(r), r in both_top
    nb = neighbors(r)
    k1 = sum(1 for q in nb if c1(q))
    p3 = k1 * 2 >= len(nb)
    n1 += p1
    if p1 or p4 or r in avg_rank[:5]:
        ok = p1 and p2 and p3 and p4
        if ok:
            cands.append(r)
        L.append(f"| {rname(r)} | {RES[('SPY', r)]['m']['calmar']:.2f} | {RES[('QQQ', r)]['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} ({k1}/{len(nb)}) | {'O' if p4 else 'X'} | {'**후보**' if ok else '미충족'} |")
L += ['', f"① 충족 룰 수(54 중): {n1}. 표에는 ① 또는 ④ 충족 룰과 양자산 평균 상위 5 만 나열.", '']
if cands:
    final = '후보: ' + ', '.join(rname(r) for r in cands)
else:
    improving = [ax for ax, (v, _, _) in bound.items() if v == '계속 좋아짐']
    if improving:
        final = f"후보 없음 → **3라운드 필요** (계속 좋아지는 축: {', '.join(improving)})"
    else:
        final = '후보 없음 → 모든 축이 꺾이거나 수렴 → **수렴 확인·종료(기각)**'
L += [f"**{final}**", '', '## 결론', '', '(표를 보고 작성)', '']
write_md(BASE / 'STAGE6_EARLY_STOP_R2.md', L)
json.dump({'candidates': [rname(r) for r in cands], 'boundary': {k: v[0] for k, v in bound.items()}, 'final': final,
           'top10_spy': [rname(r) for r in top10['SPY']], 'top10_qqq': [rname(r) for r in top10['QQQ']], 'sim_sec': sim_sec},
          open(BASE / 'stage6_r2_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f"총 {time.time()-T0:.1f}초 · {final}")
