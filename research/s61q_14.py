# -*- coding: utf-8 -*-
"""61단계 2절 — 14단계(약한 HY + 20/200 데드크로스 → MA 매도 확인 단축 6룰) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage14_deathcross_hy.py 의 함수 부분을 그대로 실행).
①②④ Calmar · MDD · 비용 0.1% Calmar, ③ 고원(이웃 Calmar 차 ≤ 0.05 · 전 기간 · 2011-09~), ⑤ 적립 N=3 · 7 최악 — SPY · QQQ 곡선을 사건 날만 빼고 이어 붙여 다시 셈(신호는 원래 날짜).
사용: py -3.11 -B s61q_14.py"""
import json as _json
import datetime as _d
from bisect import bisect_right as _br
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61_part2_util import add_rows, classify

src = open(BASE_DIR / 'stage14_deathcross_hy.py', encoding='utf-8').read()
G = {'__name__': 'stage14_funcs'}
_head = src[:src.index('BASE = {s: run(')]
assert _head.count("'mc': metrics(ds, eqc),") == 1
exec(compile(_head.replace("'mc': metrics(ds, eqc),", "'mc': metrics(ds, eqc), 'eqc': eqc,"), 'stage14_funcs', 'exec'), G)   # 비용 곡선도 남김(④ 를 이어 붙여 다시 재려고)
run, RULES, JUDGE, FULL, W2011, add_years = G['run'], G['RULES'], G['JUDGE'], G['FULL'], G['W2011'], G['add_years']
metrics = G['metrics']
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']


def sp(ds, eq, e):
    _, a, b = EVS[e]
    ks = [k for k in range(len(ds)) if a is None or not (a <= ds[k] <= b)]
    vd, sh, c = [], 0, [1.0]
    for n_, k in enumerate(ks):
        if n_ and ks[n_ - 1] != k - 1:
            sh += (ds[k - 1] - ds[ks[n_ - 1]]).days
        vd.append(ds[k] - _d.timedelta(days=sh))
        if n_:
            c.append(c[-1] * eq[k] / eq[k - 1])
    return [ds[k] for k in ks], vd, c


def dca_worst_sp(dk, vd, eq, N):
    n = len(dk)
    me = [i for i in range(n - 1) if dk[i].month != dk[i + 1].month]
    j, worst = 0, 9.0
    for i in range(n):
        target = add_years(vd[i], N)
        while j < n and vd[j] < target:
            j += 1
        if j >= n:
            break
        a, b = _br(me, i), _br(me, j)
        mes = me[a:b]
        if mes:
            worst = min(worst, sum(eq[j] / eq[m] for m in mes) / len(mes))
    return worst


def neighbors(rule):
    mode, W, dw, _ = rule
    out = []
    for r in RULES:
        if r[0] != mode or r is rule:
            continue
        if mode == 'A' and ((r[1] == W) != (r[2] == dw)):
            out.append(r)
        if mode == 'B':
            out.append(r)
    return out


if __name__ == '__main__':
    OUT = {}
    for e in E5:
        cache = {}

        def M(s, rule, start=None):
            k = (s, rule[3], start)
            if k not in cache:
                r = run(s, rule[0], rule[1], rule[2], start)
                dk, vd, c = sp(r['dates'], r['eq'], e)
                m = metrics(vd, c)
                cache[k] = {'calmar': m['calmar'], 'mdd': m['mdd'], 'sp': (dk, vd, c)}
            return cache[k]

        def MC(s, rule):
            r = run(s, rule[0], rule[1], rule[2])
            dk, vd, c = sp(r['dates'], r['eqc'], e)
            return metrics(vd, c)['calmar']
        base = RULES[0]
        bd = {s: {N: dca_worst_sp(*M(s, base)['sp'], N) for N in (3, 7)} for s in JUDGE}
        res = {}
        for rule in RULES[1:]:
            mode, W, dw, lab = rule
            p1 = all(M(s, rule)['calmar'] > M(s, base)['calmar'] + 1e-12 for s in JUDGE)
            p2 = all(M(s, rule)['mdd'] >= M(s, base)['mdd'] * 1.2 - 1e-12 for s in JUDGE)
            nb = neighbors(rule)
            p3 = bool(nb) and all(abs(M(s, rule, st)['calmar'] - M(s, q_, st)['calmar']) <= 0.05 + 1e-9 for q_ in nb for s in JUDGE for st in (FULL[s], W2011))
            p4 = all(MC(s, rule) > MC(s, base) + 1e-12 for s in JUDGE)
            dca = {s: {N: dca_worst_sp(*M(s, rule)['sp'], N) for N in (3, 7)} for s in JUDGE}
            p5 = all(dca[s][N] >= bd[s][N] - 1e-9 for s in JUDGE for N in (3, 7))
            ok = p1 and p2 and p3 and p4 and p5 and mode in ('A', 'B')
            res[lab] = {'p': [p1, p2, p3, p4, p5], 'ok': ok, 'cal': {s: M(s, rule)['calmar'] for s in JUDGE}}
        OUT[e] = {'res': res, 'base': {s: M(s, base)['calmar'] for s in JUDGE}, 'cands': [k for k, v in res.items() if v['ok'] and not k.startswith('13b')]}
        print(e, OUT[e]['base'], {k: (''.join('O' if x else 'X' for x in v['p']), {s: round(c, 2) for s, c in v['cal'].items()}) for k, v in res.items()})
    TEST = [{'what': 'E0 현행 Calmar SPY · QQQ = 14단계 0.51 · 0.73', 'got': tuple(round(OUT['E0']['base'][s], 2) for s in JUDGE), 'exp': (0.51, 0.73)},
            {'what': 'E0 후보 = 14단계(없음)', 'got': str(OUT['E0']['cands']), 'exp': '[]'},
            {'what': 'E0 A W=0.75,d5 Calmar SPY · QQQ = 0.75 · 0.70', 'got': tuple(round(OUT['E0']['res']['A W=0.75,d5']['cal'][s], 2) for s in JUDGE), 'exp': (0.75, 0.70)}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    E4S = E5[1:]
    f = lambda e: ('후보 ' + ' · '.join(OUT[e]['cands'])) if OUT[e]['cands'] else '후보 0'
    det = lambda e: f"{f(e)} (① 통과 {sum(1 for k, v in OUT[e]['res'].items() if v['p'][0] and not k.startswith('13b'))}/6 · 현행 SPY {OUT[e]['base']['SPY']:.2f} · QQQ {OUT[e]['base']['QQQ']:.2f})"
    rows = [('14', '데드크로스(20/200) + 약한 HY 6룰', '후보 0(현행 유지)', {e: det(e) for e in E4S}, classify('후보 0', {e: f(e) for e in E4S}))]
    notes = ['14: SPY · QQQ 곡선을 사건 날만 빼고 이어 붙여 ①~⑤ 다시 셈. 원래 기각 이유 "SPY 0.75 지만 QQQ 0.70(2026-03 한 건)" — 2026-03 은 빼는 사건(E1 ~ E4)에 없음.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_14.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
