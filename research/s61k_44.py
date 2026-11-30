# -*- coding: utf-8 -*-
"""61단계 2절 — 44단계(깊이 기준 매도 + 싸면 빨리 사기 17칸 × 1 · 2배) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 그대로.
채택 = 1배 · 2배 모두 a(도달 +5%p) · b(원금손실 +2%p 이하) · c(7년 적립 최악 90%) · d(앞구간 MDD −5%p 이내) · e(이웃 칸 모두 a).
a · b · e = 사건 빼기 풀 부트스트랩. d = E1 은 지시대로 뺌 · E2 ~ E4 는 앞구간 밖이라 원래 값. c 는 나머지가 다 통과할 때만 잼.
사용: py -3.11 -B s61k_44.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
import s44_depth_sell as M
from s61_leave_one_out import pool61, make_path, synth, cumidx, path_signals, run, YRB, MAYB, K0, BM, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']
_PP = {}


def neigh(cell):
    sl, x, b = M.SPEC[cell]
    if sl == 'S':
        return []
    i = M.XS.index(x)
    return [f"{sl}{M.XS[j]}×{b}" for j in (i - 1, i + 1) if 0 <= j < len(M.XS)]


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    e33 = M.EVB[2033]
    adj, close, hy, rt = make_path(js, 252)
    c = {1: synth(adj, rt, 1), 2: synth(adj, rt, 2)}
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    sc = M.sched_for(1.0, BM, K0)
    hs0 = path_signals(close, hy)
    ex0 = hs0[1:] + [hs0[-1]]
    pp = M.prep(close, None, 5, 20)
    st = M.hy_states_arr(hy, M.CUR7['win'], M.CUR7['margin'], M.CUR7['ne'], M.CUR7['nx'], M.CUR7['lag'])
    I = {'c': close, 'L': M.rolling_mean(close, 200), 'brun': pp['brun'], 'arun': pp['arun'], 'gcx': pp['gcx'],
         'mst': M.ma_states_arr(close, 200, 15, 15), 'hst': [False] * M.HYLAG + st[:-M.HYLAG]}
    out = {}
    for cell in M.CELLS:
        sl, x, b = M.SPEC[cell]
        tg = M.ds_state(I, sl, x, b, K0 - 1, ex0[K0 - 1])
        hs = [tg[0]] + tg[:-1]
        for lv in M.LV:
            out[f"{cell}|{lv}"] = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, evals=[e33])['ev'][e33][0]
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    EE = (['E0'] if not SAMPLE else []) + E4S
    jobs = [(e, i) for e in EE for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())
    PRIN40 = M.LUMP0 + sum(M.contrib_amounts(1.0, range(84)))
    j44 = _json.load(open(BASE_DIR / 'STAGE44_depth_sell.json', encoding='utf-8'))
    C17 = [c for c in M.CELLS if c != M.REF]
    RES = {}
    for e in EE:
        BT = {}
        for key in BR[(e, 0)]:
            v = [BR[(e, i)][key] for i in range(NB)]
            BT[key] = {'succ': sum(1 for x in v if x >= M.NEED35) / NB, 'below': sum(1 for x in v if x < PRIN40) / NB}
        for lv in M.LV:
            r0 = BT[f"{M.REF}|{lv}"]
            da_ = {c: BT[f"{c}|{lv}"]['succ'] - r0['succ'] for c in M.CELLS}
            for c in C17:
                db = BT[f"{c}|{lv}"]['below'] - r0['below']
                ok = {'a': da_[c] >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'e': all(da_[n] >= 0.05 - 1e-12 for n in neigh(c))}
                if e != 'E1':
                    ok['d'] = j44['judge'][f"{c}|{lv}"]['dm'] >= -0.05 - 1e-12
                RES[(e, c, lv)] = {'da': da_[c], 'db': db, 'ok': ok}
        for c in C17:
            RES[(e, c)] = {'need_c': all(all(RES[(e, c, lv)]['ok'].values()) for lv in M.LV)}
    TEST = []
    if 'E0' in EE:
        for c in C17:
            for lv in M.LV:
                TEST.append({'what': f"E0 {c} {lv}배 a · b(%p) = 44단계", 'got': (round(RES[('E0', c, lv)]['da'] * 100, 1), round(RES[('E0', c, lv)]['db'] * 100, 1)),
                             'exp': (round(j44['judge'][f"{c}|{lv}"]['da'] * 100, 1), round(j44['judge'][f"{c}|{lv}"]['db'] * 100, 1))})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t for t in TEST if not t['ok']][:3])
    for e in E4S:
        best = max(((c, lv) for c in C17 for lv in M.LV), key=lambda k: RES[(e, *k)]['da'])
        print(e, '가장 나은', best, round(RES[(e, *best)]['da'] * 100, 1), round(RES[(e, *best)]['db'] * 100, 1), [c for c in C17 if RES[(e, c)]['need_c']])
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    hold = [(e, c) for e in E4S for c in C17 if RES[(e, c)]['need_c']]
    pp = lambda v: f"{v*100:+.1f}%p"
    got, gk = {}, {}
    for e in E4S:
        hc = [c for c in C17 if RES[(e, c)]['need_c']]
        if hc:
            gk[e] = '보류'
            got[e] = '보류: ' + ' · '.join(hc) + ' 가 a · b · d · e 통과 — c 를 이어 붙인 자료로 재야 함'
            continue
        gk[e] = '기각'
        best = max(((c, lv) for c in C17 for lv in M.LV), key=lambda k: RES[(e, *k)]['da'])
        r = RES[(e, *best)]
        n1 = sum(1 for c in C17 for lv in M.LV if all(RES[(e, c, lv)]['ok'].values()))
        got[e] = f"17칸 기각 (가장 나은 {best[0]} {best[1]}배 a {pp(r['da'])} · b {pp(r['db'])} · 한 배율만 a·b·d·e 통과 {n1}칸)"
    cls = classify('기각', gk) if not hold else '보류: ' + ' · '.join(sorted(set(e for e, _ in hold)))
    rows = [('44', '깊이 기준 매도 + 싸면 빨리 사기 17칸 × 1 · 2배', '기각', got, cls)]
    notes = ['44: d(앞구간 MDD)는 E1 에서 지시대로 뺐고 E2 ~ E4 는 원래 값. c(7년 적립 최악)는 1배 · 2배 모두 나머지를 다 통과한 칸에서만 잼 — ' + ('이번엔 그런 칸 없음.' if not hold else f"{hold} 보류.")]
    add_rows(rows, notes)
    _json.dump({'res': {'|'.join(map(str, k)): v for k, v in RES.items()}, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_44.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
