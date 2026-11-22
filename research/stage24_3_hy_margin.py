# -*- coding: utf-8 -*-
"""24-3. HY 마진 안전 구간 -> STAGE24_3_HY_MARGIN.md
(i) 마진 {0.6..1.1}%p + 교란(나머지 6개 ±30% 200회) MDD>q 비율 / (ii) 비율 HY ≥ 저점×r / (iii) HY ≥ L일 평균 + m"""
from s24_lib import *

DEC = ['HY leg 진입 원시조건만 바꿈: (i) HY − 126일 저점 ≥ 마진 (ii) HY ≥ 126일 저점 × r (iii) HY ≥ HY 의 L일 단순평균 + m. 세 정의 모두 **"HY > 20일 전" 모멘텀 조건과 5/20일 확인은 현행 그대로**(보수적: 정의 하나만 바꿈). MA leg 불변.',
       '교란 = 22단계 B 방식: 마진(또는 r · L+m)은 고정하고 나머지 6개(MA 기간 · 매도 확인 · 매수 확인 · 저점 창 · 진입 지속 · 해제 지속)를 ±30% 균등 200회(정수 반올림, seed 20261110), 비용 0, "MDD > q" 비율을 q ∈ {25,30,35}% 로, SPY · QQQ 각각. (i) 전 격자와 (ii)(iii) 최선에 적용.',
       '추가 기준 "교란 MDD>30% 비율 ≤ 현행" = 마진 1.0 교란 비율 이하(SPY · QQQ 둘 다).',
       '강건성 질문: 각 정의에서 전 기간 최선과 2011-09~ 최선(Calmar 평균)이 같은 값이면 "일치".',
       '축: (i) 마진 0.6~1.1 (간격 0.1, 끝이면 0.1 확장) (ii) r {1.2,1.3,1.4,1.5} (iii) L {20,60,120}(+0.75) → m {0.5,0.75,1.0}(L 최선) → 인접 4점.']
S = Stage('24-3', 'HY 마진 안전 구간 — 절대 마진 · 비율 · 이동평균 정의', DEC)


def hy_abs(margin):
    return lambda v, a: hy_states_arr(v, 126, margin, 5, 20, 20)


def hy_ratio(r):
    def fn(v, a):
        tr = rmin(v, 126)
        raw = [False if (tr[i] is None or i < 20) else (x >= tr[i] * r and x > v[i - 20]) for i, x in enumerate(v)]
        return confirm_asym(raw, 5, 20)
    return fn


def hy_ma(Lw, m):
    def fn(v, a):
        mm = rolling_mean(v, Lw)
        raw = [False if (mm[i] is None or i < 20) else (x >= mm[i] + m and x > v[i - 20]) for i, x in enumerate(v)]
        return confirm_asym(raw, 5, 20)
    return fn


GR = {'margin': [0.6, 0.7, 0.8, 0.9, 1.0, 1.1], 'r': [1.2, 1.3, 1.4, 1.5], 'L': [20, 60, 120], 'm': [0.5, 0.75, 1.0]}
namer = lambda m: (f"(i) 마진 {m['margin']:.1f}" if 'margin' in m else (f"(ii) 비율 {m['r']:.1f}" if 'r' in m else f"(iii) L={m['L']} +{m['m']:.2f}"))
names_i, vals, _ = S.axis('(i) 마진', lambda v: make_rule(namer({'margin': v}), hy=hy_abs(v), margin=round(v, 2)), GR['margin'], step=0.1)
GR['margin'] = [round(v, 2) for v in vals]
names_ii, vals, _ = S.axis('(ii) 비율 r', lambda v: make_rule(namer({'r': v}), hy=hy_ratio(v), r=round(v, 2)), GR['r'], step=0.1)
GR['r'] = [round(v, 2) for v in vals]
names_L, vals, best = S.axis('(iii) L축 (+0.75)', lambda v: make_rule(namer({'L': v, 'm': 0.75}), hy=hy_ma(v, 0.75), L=v, m=0.75), GR['L'], step=40)
GR['L'] = vals
Lb = S.rules[best]['meta']['L']
names_m, vals, best = S.axis(f'(iii) m축 (L={Lb})', lambda v: make_rule(namer({'L': Lb, 'm': v}), hy=hy_ma(Lb, v), L=Lb, m=v), GR['m'], step=0.25)
GR['m'] = [round(v, 3) for v in vals]
mb = S.rules[best]['meta']['m']
for nm in neighbors_of({'L': Lb, 'm': mb}, {'L': GR['L'], 'm': GR['m']}, namer):
    Lv = int(nm.split('L=')[1].split()[0]); mv = float(nm.split('+')[1])
    S.add(make_rule(nm, hy=hy_ma(Lv, mv), L=Lv, m=mv))
print(f"룰 {len(S.order)}개 평가 {elapsed()}")


def neigh(nm):
    m = S.rules[nm]['meta']
    if 'margin' in m:
        return neighbors_of(m, {'margin': GR['margin']}, namer)
    if 'r' in m:
        return neighbors_of(m, {'r': GR['r']}, namer)
    return neighbors_of(m, {'L': GR['L'], 'm': GR['m']}, namer)


S.judge_all(neigh)

# ---------------------------------------------------------------- 교란
rng = random.Random(SEED)
N_P = 4 if SAMPLE else 200


def draw():
    f = lambda base: max(1, round(base * (1 + rng.uniform(-0.3, 0.3))))
    return dict(ma=f(200), S=f(15), B=f(15), win=f(126), ne=f(5), nx=f(20))


DRAWS = [draw() for _ in range(N_P)]


def perturb_rule(hy_builder, p):
    return make_rule('p', ma=lambda c, a: ma_states_arr(c, p['ma'], p['S'], p['B']), hy=hy_builder(p))


def perturb(hy_builder):
    out = {}
    for s in SYMS:
        mdds = []
        for p in DRAWS:
            exp, _ = exposure_real(s, perturb_rule(hy_builder, p))
            eq, _ = simulate(R[s].ds, R[s].adj, exp)
            mdds.append(metrics(R[s].ds, eq)['mdd'])
        out[s] = {q_: sum(1 for m in mdds if m < -q_ / 100) / len(mdds) for q_ in (25, 30, 35)} | {'med': q(mdds, .5)}
    return out


PERT = {}
for nm in names_i:
    mg = S.rules[nm]['meta']['margin']
    PERT[nm] = perturb(lambda p, mg=mg: (lambda v, a: hy_states_arr(v, p['win'], mg, p['ne'], p['nx'], 20)))
    print(f"  교란 {nm} {elapsed()}")
best_ii = max(names_ii, key=S.score)
rb = S.rules[best_ii]['meta']['r']
PERT[best_ii] = perturb(lambda p, rb=rb: (lambda v, a: confirm_asym([False if (tr is None or i < 20) else (x >= tr * rb and x > v[i - 20]) for i, (x, tr) in enumerate(zip(v, rmin(v, p['win'])))], p['ne'], p['nx'])))
best_iii = max([n for n in S.order if 'L' in S.rules[n]['meta']], key=S.score)
Lb2, mb2 = S.rules[best_iii]['meta']['L'], S.rules[best_iii]['meta']['m']
PERT[best_iii] = perturb(lambda p, Lb2=Lb2, mb2=mb2: (lambda v, a: confirm_asym([False if (mm is None or i < 20) else (x >= mm + mb2 and x > v[i - 20]) for i, (x, mm) in enumerate(zip(v, rolling_mean(v, Lb2)))], p['ne'], p['nx'])))
CURP = PERT['(i) 마진 1.0']
print(f"교란 완료 {elapsed()}")

# 강건성: 전 기간 vs 2011~ 최선
late_score = lambda nm: sum(S.res[nm][s]['late0']['calmar'] for s in SYMS) / 2
ROB = {}
for fam, ns in (('(i)', names_i), ('(ii)', names_ii), ('(iii)', [n for n in S.order if 'L' in S.rules[n]['meta']])):
    bf, bl = max(ns, key=S.score), max(ns, key=late_score)
    ROB[fam] = (bf, bl, bf == bl)

L = S.table() + S.axes_table()
L += ['## 교란(나머지 6개 ±30% · 200회) — MDD > q 비율 · 추가 기준 "MDD>30% ≤ 현행"', '', '| 룰 | SPY >25 / >30 / >35% | SPY MDD 중앙 | QQQ >25 / >30 / >35% | QQQ MDD 중앙 | ≤ 현행(30%) |', '|---|---|---|---|---|---|']
PASS_P = {}
for nm, pt in PERT.items():
    ok = all(pt[s][30] <= CURP[s][30] for s in SYMS)
    PASS_P[nm] = ok
    L.append(f"| {nm} | {pc(pt['SPY'][25])} / **{pc(pt['SPY'][30])}** / {pc(pt['SPY'][35])} | {pc(pt['SPY']['med'])} | {pc(pt['QQQ'][25])} / **{pc(pt['QQQ'][30])}** / {pc(pt['QQQ'][35])} | {pc(pt['QQQ']['med'])} | {OX(ok)} |")
L += ['', '## 강건성 — 전 기간 최선 vs 2011-09~ 최선 (Calmar 평균)', '', '| 정의 | 전 기간 최선 | 2011~ 최선 | 일치 |', '|---|---|---|---|']
for fam, (bf, bl, same) in ROB.items():
    L.append(f"| {fam} | {bf} ({S.score(bf):.3f}) | {bl} ({late_score(bl):.3f}) | {OX(same)} |")
L.append('')
# 판정에 교란 기준 반영
for nm in S.order:
    if nm in PASS_P and not PASS_P[nm]:
        j = S.J[nm]
        if j['verdict'] in ('후보', '경계'):
            j['verdict'] = '기각'; j['fails'] = j.get('fails', []) + ['교란 MDD>30%']
S.cands = [n for n in S.order if S.J[n]['verdict'] == '후보']
S.borders = [n for n in S.order if S.J[n]['verdict'] == '경계']
L += S.judge_table()
L += ['교란 기준은 측정한 룰((i) 전부 · (ii)(iii) 최선)에만 적용, 미측정 룰은 ①~⑥ 만.', '']
S.extra_json = {'perturb': {nm: {s: {str(k): v for k, v in pt[s].items()} for s in SYMS} for nm, pt in PERT.items()}, 'robust': {k: (a, b, c) for k, (a, b, c) in ROB.items()}}

cl = lambda nm: f"SPY {S.res[nm]['SPY']['full0']['calmar']:.3f} / QQQ {S.res[nm]['QQQ']['full0']['calmar']:.3f}"
m08, m09, m10, m11 = (f"(i) 마진 {v:.1f}" for v in (0.8, 0.9, 1.0, 1.1))
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('현행 마진 1.0 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- **1.0 이 절벽 끝인가**: 마진 축 Calmar 평균 " + ' · '.join(f"{v:g}→{c:.3f}" for v, c in zip(S.axes[0]['vals'], S.axes[0]['cal'])) + f" ({S.axes[0]['shape']}). 1.1 은 {cl(m11)} (현행 {cl(m10)}) — 1.0 바로 위에서 꺾이면 절벽.",
       f"- **0.8~0.9 가 더 안전한가**: 0.8 {cl(m08)} · 0.9 {cl(m09)}; 교란 MDD>30% QQQ 0.8 {pc(PERT[m08]['QQQ'][30])} · 0.9 {pc(PERT[m09]['QQQ'][30])} · 1.0 {pc(CURP['QQQ'][30])} · 1.1 {pc(PERT[m11]['QQQ'][30])} (SPY {pc(PERT[m08]['SPY'][30])} · {pc(PERT[m09]['SPY'][30])} · {pc(CURP['SPY'][30])} · {pc(PERT[m11]['SPY'][30])}).",
       f"- **비율 · 이동평균 정의의 강건성**: 전 기간 vs 2011~ 최선 일치 — (i) {OX(ROB['(i)'][2])} · (ii) {OX(ROB['(ii)'][2])} · (iii) {OX(ROB['(iii)'][2])}. (ii) 최선 {best_ii} {cl(best_ii)} 교란 QQQ>30% {pc(PERT[best_ii]['QQQ'][30])} · (iii) 최선 {best_iii} {cl(best_iii)} 교란 {pc(PERT[best_iii]['QQQ'][30])}.",
       '- 판정표 참조. 룰 변경 없음.']
S.write('STAGE24_3_HY_MARGIN.md', 'stage24_3_result.json', L, CON)
