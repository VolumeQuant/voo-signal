# -*- coding: utf-8 -*-
"""61단계 2절 — 26-A(방어 중 적립 계속) 판정을 E1~E4 로 다시. 원래 정의 · 기준 그대로(stage26a_dca_in_defense.py 의 식).
①②③(7년 적립 최악 · 하위 10% · 중앙, 세 구간) · ⑤(적립 경로 MDD) = 사건 날만 빼고 이은 실제 자료(QQQ 수정종가 · 룰 상태는 원래 날짜) · 7년 창은 이은 날짜로.
④(부트스트랩 'A안 최악 < 현행 최악' 경로 ≤ 30%) = ①②③⑤ 가 모두 통과한 판만 사건 빼기 풀로 잼(아니면 판정과 무관).
사용: py -3.11 -B s61m_26a.py"""
import json as _json
import datetime as _d
from s25_lib import *
from s61_leave_one_out import EV as EVS, BASE_DIR, pool61
from s61_part2_util import add_rows, classify

E5 = ['E0', 'E1', 'E2', 'E3', 'E4']


def spl_idx(ds, e):
    _, a, b = EVS[e]
    ks = [k for k in range(len(ds)) if a is None or not (a <= ds[k] <= b)]
    vd, sh = [], 0
    for n_, k in enumerate(ks):
        if n_ and ks[n_ - 1] != k - 1:
            sh += (ds[k - 1] - ds[ks[n_ - 1]]).days
        vd.append(ds[k] - _d.timedelta(days=sh))
    return ks, vd


def spc(x, ks):
    c = [x[ks[0]]]
    for k in ks[1:]:
        c.append(c[-1] * x[k] / x[k - 1])
    return c


def boot4(e, nb):
    BW = win_ends(BDATES, 7, K0, K1)
    BW = [x for x in BW if bisect_right(BME, x[1]) > bisect_right(BME, x[0])]
    worse = 0
    for js in pool61(e, 252)[:nb]:
        adj, close, hy, vix = build_path_x(js)
        dfn = path_signals(close, hy)
        exp = [0.0 if d else 1.0 for d in dfn]
        pos = [exp[0]] + exp[:-1]
        eq, _ = simulate(BDATES[:len(adj)], adj, exp)
        c = dca_roll(BDATES, eq, BW, BME, BCM)
        a = dca_roll_A(BDATES[:len(adj)], adj, eq, pos, BW, BME, BCM)
        worse += min(a) < min(c)
    return worse / nb


if __name__ == '__main__':
    j26 = _json.load(open(BASE_DIR / 'stage26a_result.json', encoding='utf-8'))
    OUT = {}
    for e in E5:
        R7, PM = {}, {}
        for pk, start in PERIODS:
            i0 = pidx(start)
            ds0, adj0, exp0 = DS[i0:], ADJ[i0:], EXP_CUR[i0:]
            pos0 = [exp0[0]] + exp0[:-1]
            eq0, _ = simulate(ds0, adj0, exp0, 0.0)
            ks, vd = spl_idx(ds0, e)
            ds, adj, eq, pos = [ds0[k] for k in ks], spc(adj0, ks), spc(eq0, ks), [pos0[k] for k in ks]
            me = month_ends(ds)
            cm = contrib_map(ds, me)
            w = win_ends(vd, 7)
            w = [x for x in w if bisect_right(me, x[1]) > bisect_right(me, x[0])]
            c = dca_roll(ds, eq, w, me, cm)
            a = dca_roll_A(ds, adj, eq, pos, w, me, cm)
            R7[pk] = {'cur': stats4(c), 'A': stats4(a)}
            n = len(ds)
            Vc, PR = acc_path(ds, adj, pos, cm, 0, n - 1, False)
            Va, _ = acc_path(ds, adj, pos, cm, 0, n - 1, True)
            PM[pk] = {'cur': flow_mdd(ds, Vc, PR, 0)[0], 'A': flow_mdd(ds, Va, PR, 0)[0]}
        J = {'p1': {pk: R7[pk]['A'][0] >= R7[pk]['cur'][0] for pk in PKEYS}, 'p2': {pk: R7[pk]['A'][1] >= R7[pk]['cur'][1] for pk in PKEYS},
             'p3': {pk: R7[pk]['A'][2] > R7[pk]['cur'][2] for pk in PKEYS}, 'p5': {pk: PM[pk]['A'] >= PM[pk]['cur'] * 1.1 for pk in PKEYS}}
        fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('⑤', 'p5')) if not all(J[k].values())]
        OUT[e] = {'R7': R7, 'PM': PM, 'J': J, 'fails': fails}
        print(e, fails, {pk: (round(R7[pk]['A'][0], 3), round(R7[pk]['cur'][0], 3)) for pk in PKEYS}, elapsed())
    TEST = []
    for pk in PKEYS:
        TEST.append({'what': f"E0 {pk} 7년 최악 A · 현행 = 26-A", 'got': (round(OUT['E0']['R7'][pk]['A'][0], 6), round(OUT['E0']['R7'][pk]['cur'][0], 6)),
                     'exp': (round(j26['roll'][pk]['7']['A'][0], 6), round(j26['roll'][pk]['7']['cur'][0], 6)) if 'roll' in j26 else None})
    for t in TEST:
        t['ok'] = t['exp'] is None or t['got'] == t['exp']
    print('시험', TEST)
    assert all(t['ok'] for t in TEST)
    NB = 5 if SAMPLE else N_BOOT
    for e in E5[1:]:
        if not OUT[e]['fails']:
            OUT[e]['p4'] = boot4(e, NB)
            if OUT[e]['p4'] > 0.30:
                OUT[e]['fails'].append('④')
            print(e, '④', OUT[e]['p4'], elapsed())
    if SAMPLE:
        raise SystemExit
    got, gk = {}, {}
    for e in E5[1:]:
        f = OUT[e]['fails']
        gk[e] = '기각' if f else '후보'
        r = OUT[e]['R7']['1999-04~']
        got[e] = (f"{gk[e]} (탈락 {' '.join(f) if f else '없음'} · 1999~ 7년 최악 A {r['A'][0]:.3f} vs 현행 {r['cur'][0]:.3f}"
                  + (f" · ④ 지는 경로 {OUT[e]['p4']*100:.1f}%" if 'p4' in OUT[e] else '') + ')')
    rows = [('26', '26-A 방어 중 적립 계속', '기각(① ② ④ ⑤)', got, classify('기각', gk))]
    notes = ['26-A: ①②③⑤ 는 실제 자료를 사건 날만 빼고 이어 붙여 다시 셈(E1 은 1999-04~ 구간이 2003-01 부터). ④(부트스트랩)는 ①②③⑤ 가 다 통과한 판에서만 사건 빼기 풀로 잼'
             + (' — ' + ' · '.join(f"{e} {OUT[e]['p4']*100:.1f}%" for e in E5[1:] if 'p4' in OUT[e]) if any('p4' in OUT[e] for e in E5[1:]) else ' — 이번엔 그런 판 없음') + '.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_26a.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
    print(f"총 {elapsed()}")
