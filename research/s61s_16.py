# -*- coding: utf-8 -*-
"""61단계 2절 — 16단계(변동성 다이얼 SPY · QQQ) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage16_vol_dial.py 의 함수 부분을 그대로 실행).
①~⑤ 는 곡선(전 기간 · 2011-09~)을 사건 날만 빼고 이어 붙여(다이얼 · 룰 신호는 원래 날짜), ⑥ 평균 비중은 남은 보유일로 다시 셈. 1축 최선 N · 2축 최선 σ 도 판마다 같은 방식으로 다시 고름.
사용: py -3.11 -B s61s_16.py"""
import json as _json
import datetime as _d
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61_part2_util import add_rows, classify

src = open(BASE_DIR / 'stage16_vol_dial.py', encoding='utf-8').read()
G = {'__name__': 'stage16_funcs'}
exec(compile(src[:src.index('WINS = [(')], 'stage16_funcs', 'exec'), G)
run, NS, SIGS, JUDGE, SYMS, FULL, W2011, add_years = (G[k] for k in ('run', 'NS', 'SIGS', 'JUDGE', 'SYMS', 'FULL', 'W2011', 'add_years'))
metrics = G['metrics']
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']
WINS = [('전', FULL), ('2011', {s: W2011 for s in SYMS})]


def keep(ds, e):
    _, a, b = EVS[e]
    return [k for k in range(len(ds)) if a is None or not (a <= ds[k] <= b)]


def sp(ds, eq, e):
    ks = keep(ds, e)
    vd, sh, c = [], 0, [1.0]
    for n_, k in enumerate(ks):
        if n_ and ks[n_ - 1] != k - 1:
            sh += (ds[k - 1] - ds[ks[n_ - 1]]).days
        vd.append(ds[k] - _d.timedelta(days=sh))
        if n_:
            c.append(c[-1] * eq[k] / eq[k - 1])
    return [ds[k] for k in ks], vd, c


def dca_worst_sp(dk, vd, eq, N):
    from bisect import bisect_right as br
    n = len(dk)
    me = [i for i in range(n - 1) if dk[i].month != dk[i + 1].month]
    j, worst = 0, 9.0
    for i in range(n):
        target = add_years(vd[i], N)
        while j < n and vd[j] < target:
            j += 1
        if j >= n:
            break
        a, b = br(me, i), br(me, j)
        mes = me[a:b]
        if mes:
            worst = min(worst, sum(eq[j] / eq[m] for m in mes) / len(mes))
    return worst


if __name__ == '__main__':
    OUT = {}
    for e in E5:
        C = {}

        def M(s, N, st, start=None, cost=0.0):
            k = (s, N, st, start, cost)
            if k not in C:
                r = run(s, N, st, start, cost)
                dk, vd, c = sp(r['dates'], r['eq'], e)
                m = metrics(vd, c)
                C[k] = {'calmar': m['calmar'], 'mdd': m['mdd'], 'sp': (dk, vd, c)}
            return C[k]

        def awh(s, N, st):
            r = run(s, N, st)
            ks = keep(r['dates'], e)
            hold = [k for k in ks if r['base'][k] > 0]
            return sum(r['exp'][k] for k in hold) / len(hold)
        score1 = {N: sum(M(s, N, 16)['calmar'] for s in JUDGE) / 2 for N in NS}
        NB_ = max(NS, key=score1.get)
        score2 = {st: sum(M(s, NB_, st)['calmar'] for s in JUDGE) / 2 for st in SIGS}
        RULES = [(N, 16) for N in NS] + [(NB_, st) for st in SIGS if st != 16]
        bd = {s: {n: dca_worst_sp(*M(s, None, None)['sp'], n) for n in (3, 7)} for s in JUDGE}
        res = {}
        for N, st in RULES:
            ok = {}
            ok['1'] = all(M(s, N, st, smap[s])['calmar'] > M(s, None, None, smap[s])['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
            ok['2'] = all(M(s, N, st, smap[s])['mdd'] >= M(s, None, None, smap[s])['mdd'] * 1.2 - 1e-12 for s in JUDGE for _, smap in WINS)
            if st == 16:
                nb = [(n2, 16) for n2 in NS if n2 != N and abs(NS.index(n2) - NS.index(N)) == 1]
            else:
                nb = [(N, s2) for s2 in SIGS if s2 != st and abs(SIGS.index(s2) - SIGS.index(st)) == 1]
            if N == NB_ and st == 16:
                nb += [(N, s2) for s2 in SIGS if s2 != 16 and abs(SIGS.index(s2) - SIGS.index(16)) == 1]
            ok['3'] = all(abs(M(s, N, st, smap[s])['calmar'] - M(s, *n_, smap[s])['calmar']) <= 0.05 for s in JUDGE for _, smap in WINS for n_ in nb)
            ok['4'] = all(M(s, N, st, smap[s], 0.001)['calmar'] > M(s, None, None, smap[s], 0.001)['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
            ok['5'] = all(dca_worst_sp(*M(s, N, st)['sp'], n) >= bd[s][n] - 1e-9 for s in JUDGE for n in (3, 7))
            ok['6'] = all(awh(s, N, st) >= 0.80 for s in SYMS)
            res[f"N={N} σ={st}"] = {'ok': ok, 'all': all(ok.values())}
        OUT[e] = {'N_best': NB_, 'st_best': max(SIGS, key=score2.get), 'res': res, 'cands': [k for k, v in res.items() if v['all']]}
        print(e, NB_, {k: ''.join('O' if v['ok'][i] else 'X' for i in '123456') for k, v in res.items()})
    TEST = [{'what': 'E0 후보 = 16단계(없음)', 'got': str(OUT['E0']['cands']), 'exp': '[]'},
            {'what': 'E0 ① 통과 룰 = 16단계(0)', 'got': sum(1 for v in OUT['E0']['res'].values() if v['ok']['1']), 'exp': 0}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    E4S = E5[1:]
    f = lambda e: ('후보 ' + ' · '.join(OUT[e]['cands'])) if OUT[e]['cands'] else '후보 0'
    rows = [('16', '변동성 다이얼(N · σ_target 6룰 · SPY · QQQ)', '후보 0(현행 유지)',
             {e: f"{f(e)} (① 통과 {sum(1 for v in OUT[e]['res'].values() if v['ok']['1'])}/{len(OUT[e]['res'])} · 1축 최선 N={OUT[e]['N_best']})" for e in E4S}, classify('후보 0', {e: f(e) for e in E4S}))]
    notes = ['16: SPY(1997-07~) · QQQ(1999-04~) 곡선 · 2011-09~ 곡선을 사건 날만 빼고 이어 붙여 ①~⑤ 다시 셈 · ⑥ 은 남은 보유일 평균 비중. 1축 최선 N · 2축 최선 σ 도 판마다 다시 고름.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_16.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
