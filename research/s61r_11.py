# -*- coding: utf-8 -*-
"""61단계 2절 — 11단계(분할매도 단독 SPY · QQQ) · 11b(50/50 포트 4룰) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(각 스크립트 함수 부분을 그대로 실행).
11: ① Calmar > 기존(SPY · QQQ) ② MDD ≤ 기존 × 1.2 ③ 축 모양 고원 ④ 비용 0.1% 에서 ① — 곡선을 사건 날만 빼고 이어 붙여 다시 셈. ③ 은 ①②④ 가 다 통과한 룰이 있을 때만 필요.
11b: 포트 Calmar > 기존 AND MDD ≤ 기존, 전 기간(1999-04~) · 2011-09~ 두 구간 — 포트 곡선을 이어 붙여 다시 셈. 11c 는 원래 판정 없음(표만)이라 뺌.
사용: py -3.11 -B s61r_11.py"""
import json as _json
import datetime as _d
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61_part2_util import add_rows, classify

E5 = ['E0', 'E1', 'E2', 'E3', 'E4']


def load(fname, stop, patch=None):
    src = open(BASE_DIR / fname, encoding='utf-8').read()
    head = src[:src.index(stop)]
    if patch:
        assert head.count(patch[0]) == 1
        head = head.replace(*patch)
    G = {'__name__': fname}
    exec(compile(head, fname, 'exec'), G)
    return G


S11 = load('stage11_partial_sell.py', 'BASE_ST = equal_stages(1)', ("'mc': metrics(ds, eqc),", "'mc': metrics(ds, eqc), 'eqc': eqc,"))
S11B = load('stage11b_portfolio.py', 'def dd_episodes(')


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
    m = S11['metrics'](vd, c)
    return {'calmar': m['calmar'], 'mdd': m['mdd']}


if __name__ == '__main__':
    run, eqst = S11['run'], S11['equal_stages']
    SYMS = ['SPY', 'QQQ']
    BASE_ST = eqst(1)
    rules = [eqst(K) for K in (2, 3, 5)] + [((d1, 0.5), (15, 0.5)) for d1 in (1, 3, 5, 8, 12)]
    OUT = {}
    for e in E5:
        M = lambda s, st, key='eq': sp_m(run(s, st)['dates'], run(s, st)[key], e)
        best_d1 = max((1, 3, 5, 8, 12), key=lambda d1: sum(M(s, ((d1, 0.5), (15, 0.5)))['calmar'] for s in SYMS))
        rs = rules + [((best_d1, w), (15, 1 - w)) for w in (0.25, 0.75)] + [((best_d1, 1.0),)]
        rs = list(dict.fromkeys(rs))
        b = {s: M(s, BASE_ST) for s in SYMS}
        bc = {s: M(s, BASE_ST, 'eqc') for s in SYMS}
        p124 = []
        n1 = 0
        for st in rs:
            m = {s: M(s, st) for s in SYMS}
            p1 = all(m[s]['calmar'] > b[s]['calmar'] + 1e-12 for s in SYMS)
            p2 = all(m[s]['mdd'] >= b[s]['mdd'] * 1.2 - 1e-12 for s in SYMS)
            p4 = all(M(s, st, 'eqc')['calmar'] > bc[s]['calmar'] + 1e-12 for s in SYMS)
            n1 += p1
            if p1 and p2 and p4:
                p124.append(str(st))
        # 11b
        R11B = {}
        for lab, stages in S11B['RULES']:
            R11B[lab] = {wn: (lambda c_e: sp_m(c_e[0], c_e[1], e))(S11B['port'](stages, start)[:2]) for wn, start in S11B['WINDOWS']}
        bl = S11B['RULES'][0][0]
        c11b = [lab for lab in R11B if lab != bl and all(R11B[lab][w]['calmar'] > R11B[bl][w]['calmar'] and R11B[lab][w]['mdd'] >= R11B[bl][w]['mdd'] for w in R11B[lab])]
        OUT[e] = {'n1': n1, 'nrules': len(rs), 'need3': p124, 'base': {s: b[s]['calmar'] for s in SYMS}, '11b': c11b,
                  '11b_cal': {lab: {w: round(v['calmar'], 3) for w, v in R11B[lab].items()} for lab in R11B}}
        print(e, OUT[e])
    TEST = [{'what': 'E0 11 ① 통과 룰 0', 'got': OUT['E0']['n1'], 'exp': 0},
            {'what': 'E0 11b 후보 = 11b 단계 3룰', 'got': str(OUT['E0']['11b']), 'exp': str(['K=2 d=8/15', 'K=3 d=5/10/15', 'd=8 전량'])}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    E4S = E5[1:]
    g11 = lambda e: '보류: ③(축 모양) 계산 필요' if OUT[e]['need3'] else '후보 0'
    g11b = lambda e: ('채택 후보 ' + ' · '.join(OUT[e]['11b'])) if OUT[e]['11b'] else '채택 후보 0'
    rows = [('11', '분할매도 단독(K · d_1 · 첫 비중 축)', '후보 0(현행 전량 유지)', {e: f"{g11(e)} (① SPY · QQQ 동시 통과 {OUT[e]['n1']}/{OUT[e]['nrules']}룰)" for e in E4S},
             classify('후보 0', {e: g11(e) for e in E4S}) if not any(OUT[e]['need3'] for e in E4S) else '보류'),
            ('11', '11b 50/50 포트 분할매도 3룰', '형식 채택 후보 3룰 → 단독 기각에 따라 기각(포트 후보는 SPY 2025 · 2022 두 사건)',
             {e: g11b(e) + ' (전 기간 · 2011~ Calmar: ' + ' / '.join(f"{lab} {v['전 기간 1999-04~']:.2f}·{v['2011-09~']:.2f}" for lab, v in OUT[e]['11b_cal'].items()) + ')' for e in E4S},
             classify(g11b('E0'), {e: g11b(e) for e in E4S}))]
    notes = ['11 · 11b: 곡선(11 = SPY 1997-07~ · QQQ 1999-04~ · 11b = 50/50 월간 리밸런스)을 사건 날만 빼고 이어 붙여 다시 셈. 11 의 ③(축 모양 고원)은 ①②④ 가 다 통과한 룰이 있을 때만 필요 — '
             + ('이번엔 없음.' if not any(OUT[e]['need3'] for e in E4S) else '있어 보류.') + ' 11c 는 원래 판정 없는 표라 뺌. 11b 원래 기각 이유 "SPY 2025 · 2022 두 사건" 중 2022 는 E4(2021-11 ~ 2022-12)로 뺌, 2025 는 빼는 사건에 없음.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_11.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
