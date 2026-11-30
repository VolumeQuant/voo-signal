# -*- coding: utf-8 -*-
"""61단계 2절 — 6단계(조기 복귀 + 손절: 1라운드 112룰 · 2라운드 게이트 54룰) 판정을 E1~E4 로 다시. 원래 정의 · 격자 · 기준 그대로.
① Calmar > 기존 룰(SPY · QQQ 둘 다) ② MDD ≤ 기존 × 1.2 ③ 인접점 절반 이상 ① ④ 교차 양쪽 상위 10 — 각 룰의 거치식 곡선(SPY 1997-07~ · QQQ 1999-04~)을 사건 날만 빼고 이어 붙여 다시 셈(신호는 원래 날짜).
사용: py -3.11 -B s61p_6.py"""
import json as _json
import datetime as _d
from mahy_lib import *
from early_lib import prep, run_rule
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61_part2_util import add_rows, classify

A_, hd, hv, sig = load_all()
D = _d.date
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']
# 1라운드
A1, B1, C1, D1 = ['R10', 'R20', 'GC10/50', 'GC20/200'], [1, 2, 4], ['+5%', '+15%', '재신호'], ['없음', '반등저점', '-5%', '-15%']
R1 = [(a, 1, None, d) for a in A1 for d in D1] + [(a, b, c, d) for a in A1 for b in (2, 4) for c in C1 for d in D1]
# 2라운드
A2, B2, D2, E2_ = ['R20', 'GC20/200'], [4, 6, 8], ['-2%', '-3%', '-5%'], ['없음', '4개월', '2개월']
E_M = {'없음': None, '4개월': 4, '2개월': 2}
R2 = [(a, b, d, e) for a in A2 for b in B2 for d in D2 for e in E2_]


def nb1(r):
    a, b, c, d = r
    out = []
    ia = A1.index(a)
    out += [(A1[j], b, c, d) for j in (ia - 1, ia + 1) if 0 <= j < len(A1)]
    ib = B1.index(b)
    for j in (ib - 1, ib + 1):
        if 0 <= j < len(B1):
            nb = B1[j]
            if nb == 1:
                out.append((a, 1, None, d))
            elif b == 1:
                out += [(a, nb, cc, d) for cc in C1]
            else:
                out.append((a, nb, c, d))
    if c is not None:
        ic = C1.index(c)
        out += [(a, b, C1[j], d) for j in (ic - 1, ic + 1) if 0 <= j < len(C1)]
    idd = D1.index(d)
    out += [(a, b, c, D1[j]) for j in (idd - 1, idd + 1) if 0 <= j < len(D1)]
    return out


def nb2(r):
    a, b, d, e = r
    out = [(A2[1 - A2.index(a)], b, d, e)]
    for ax, i, vals in ((1, B2.index(b), B2), (2, D2.index(d), D2), (3, E2_.index(e), E2_)):
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                q_ = list(r)
                q_[ax] = vals[j]
                out.append(tuple(q_))
    return out


def sp_m(ds, eq, e):
    _, a, b = EVS[e]
    ks = [k for k in range(len(ds)) if a is None or not (a <= ds[k] <= b)]
    vd, sh, c = [], 0, [1.0]
    for n_, k in enumerate(ks):
        if n_ and ks[n_ - 1] != k - 1:
            sh += (ds[k - 1] - ds[ks[n_ - 1]]).days
        vd.append(ds[k] - _d.timedelta(days=sh))
        if n_:
            c.append(c[-1] * eq[k] / eq[k - 1])
    m = metrics(vd, c)
    return {'calmar': m['calmar'], 'mdd': m['mdd']}


def judge(EQ, BEQ, rules, nbf, DS_, e):
    M = {(s, r): sp_m(DS_[s], EQ[(s, r)], e) for s, _ in ASSETS for r in rules}
    B = {s: sp_m(DS_[s], BEQ[s], e) for s, _ in ASSETS}
    c1 = lambda r: all(M[(s, r)]['calmar'] > B[s]['calmar'] + 1e-12 for s, _ in ASSETS)
    c2 = lambda r: all(M[(s, r)]['mdd'] >= B[s]['mdd'] * 1.2 - 1e-12 for s, _ in ASSETS)
    top = {s: sorted(rules, key=lambda r: -M[(s, r)]['calmar'])[:10] for s, _ in ASSETS}
    both = [r for r in rules if r in top['SPY'] and r in top['QQQ']]
    cands, n1 = [], 0
    for r in rules:
        nb = nbf(r)
        k1 = sum(1 for q_ in nb if c1(q_))
        n1 += c1(r)
        if c1(r) and c2(r) and k1 * 2 >= len(nb) and r in both:
            cands.append(r)
    return cands, n1, B


if __name__ == '__main__':
    DS_, BEQ, EQ = {}, {}, {}
    for s, start in ASSETS:
        daily = prep(A_, sig, hd, hv, s, start)
        DS_[s] = daily['dates']
        BEQ[s] = simulate(daily['dates'], daily['adj'], [0.0 if b else 1.0 for b in daily['base_def']])[0]
        for r in R1:
            EQ[(s, ('R1',) + r)] = run_rule(daily, r)['eq']
        for r in R2:
            a, b, d, e = r
            EQ[(s, ('R2',) + r)] = run_rule(daily, (a, b, '+15%', d), gate_months=E_M[e])['eq']
    print('곡선', len(EQ))
    rn = lambda r: ' · '.join(str(x) for x in r if x is not None)
    OUT = {}
    for e in E5:
        c1_, n11, B = judge({(s, r[1:]): EQ[(s, r)] for s, r in EQ if r[0] == 'R1'}, BEQ, R1, nb1, DS_, e)
        c2_, n12, _ = judge({(s, r[1:]): EQ[(s, r)] for s, r in EQ if r[0] == 'R2'}, BEQ, R2, nb2, DS_, e)
        OUT[e] = {'R1': [rn(r) for r in c1_], 'R1_n1': n11, 'R2': [rn(r) for r in c2_], 'R2_n1': n12, 'base': {s: B[s]['calmar'] for s in B}}
        print(e, OUT[e])
    TEST = [{'what': 'E0 1라운드 후보 = 6단계(없음)', 'got': str(OUT['E0']['R1']), 'exp': '[]'},
            {'what': 'E0 2라운드 후보 = 6단계 2개', 'got': str(OUT['E0']['R2']), 'exp': str(['R20 · 4 · -2% · 4개월', 'R20 · 4 · -3% · 4개월'])},
            {'what': 'E0 2라운드 ① 충족 룰 수 = 30', 'got': OUT['E0']['R2_n1'], 'exp': 30}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    E4S = E5[1:]
    f1 = lambda e: ('후보 ' + ' / '.join(OUT[e]['R1'])) if OUT[e]['R1'] else '후보 0'
    f2 = lambda e: ('형식 후보 ' + ' / '.join(OUT[e]['R2'])) if OUT[e]['R2'] else '형식 후보 0'
    rows = [('6', '조기 복귀 + 손절 1라운드 112룰', '후보 0', {e: f"{f1(e)} (① 충족 {OUT[e]['R1_n1']}/112)" for e in E4S}, classify(f1('E0'), {e: f1(e) for e in E4S})),
            ('6', '2라운드 게이트 54룰(R20 · GC20/200 × 분할 · 손절 · 게이트)', '형식 후보 2개(R20 · 4분할 · 손절 −2 · −3% · 게이트 4개월) = 2020 한 번 효과 → 기각',
             {e: f"{f2(e)} (① 충족 {OUT[e]['R2_n1']}/54)" for e in E4S}, classify(f2('E0'), {e: f2(e) for e in E4S}))]
    notes = ['6: SPY(1997-07~) · QQQ(1999-04~) 거치식 곡선을 사건 날만 빼고 이어 붙여 ①②④ 를 다시 셈(③ 은 이웃의 ①). 2라운드 원래 결론은 "형식 후보 2개지만 2020 한 번의 조기 진입 효과라 기각" — 분류는 형식 후보 목록이 같은지로 셈.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_6.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
