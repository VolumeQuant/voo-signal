# -*- coding: utf-8 -*-
"""61단계 2절 — 43단계(매도 8월 룰 · 매수만 빠르게 6칸 × 1 · 2배) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 그대로.
채택 = 1배 · 2배 모두 a(도달 +5%p) · b(원금손실 +2%p 이하) · c(7년 적립 최악 90%) · d(앞구간 MDD) · e(격자 9칸 중 7칸 a).
a · b · e = 사건 빼기 풀 부트스트랩. d = E1 은 지시대로 뺌 · E2 ~ E4 는 앞구간(1999-04 ~ 2006-06) 밖이라 원래 값. c 는 나머지가 다 통과할 때만 잼.
사용: py -3.11 -B s61j_43.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
import s43_fast_reentry as M
from s61_leave_one_out import pool61, make_path, synth, cumidx, path_signals, run, YRB, MAYB, K0, BM, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']
_PP = {}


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
    Hp = M.prep_hy(hy)
    Pp = {ab: M.prep(close, None, *ab) for ab in M.PAIRS}
    sig = {'M0': hs0}
    for cell in M.CELLS6:
        buy, hm = cell.split('-')
        for ab, ns in M.GRIDC:
            tg = M.fr_state(Pp[ab], Hp, buy, hm, K0 - 1, ex0[K0 - 1], ns)
            sig[M.gkey(cell, ab, ns)] = [tg[0]] + tg[:-1]
    out = {}
    for key, hs in sig.items():
        for lv in M.LV:
            out[f"{key}|{lv}"] = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, evals=[e33])['ev'][e33][0]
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
    j43 = _json.load(open(BASE_DIR / 'STAGE43_fast_reentry.json', encoding='utf-8'))
    RES = {}
    for e in EE:
        BT = {}
        for key in BR[(e, 0)]:
            v = [BR[(e, i)][key] for i in range(NB)]
            BT[key] = {'succ': sum(1 for x in v if x >= M.NEED35) / NB, 'below': sum(1 for x in v if x < PRIN40) / NB}
        for c in M.CELLS6:
            for lv in M.LV:
                b0, b_ = BT[f"M0|{lv}"], BT[f"{M.mkey(c)}|{lv}"]
                da, db = b_['succ'] - b0['succ'], b_['below'] - b0['below']
                ne = sum(1 for ab, ns in M.GRIDC if BT[f"{M.gkey(c, ab, ns)}|{lv}"]['succ'] - b0['succ'] >= 0.05 - 1e-12)
                ok = {'a': da >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'e': ne >= 7}
                if e != 'E1':
                    ok['d'] = j43['judge'][f"{c}|{lv}"]['dm'] >= -0.05 - 1e-12
                RES[(e, c, lv)] = {'da': da, 'db': db, 'ne': ne, 'ok': ok}
            RES[(e, c)] = {'need_c': all(all(RES[(e, c, lv)]['ok'].values()) for lv in M.LV)}
    TEST = []
    if 'E0' in EE:
        for c in M.CELLS6:
            for lv in M.LV:
                TEST.append({'what': f"E0 {c} {lv}배 a(%p) · e = 43단계", 'got': (round(RES[('E0', c, lv)]['da'] * 100, 1), RES[('E0', c, lv)]['ne']),
                             'exp': (round(j43['judge'][f"{c}|{lv}"]['da'] * 100, 1), j43['judge'][f"{c}|{lv}"]['ne'])})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t for t in TEST if not t['ok']])
    for e in E4S:
        print(e, {(c, lv): (round(RES[(e, c, lv)]['da'] * 100, 1), round(RES[(e, c, lv)]['db'] * 100, 1), RES[(e, c, lv)]['ne']) for c in M.CELLS6 for lv in M.LV})
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    hold = [(e, c) for e in E4S for c in M.CELLS6 if RES[(e, c)]['need_c']]
    pp = lambda v: f"{v*100:+.1f}%p"
    got, gk = {}, {}
    for e in E4S:
        if any(RES[(e, c)]['need_c'] for c in M.CELLS6):
            gk[e] = '보류'
            got[e] = '보류: ' + ' · '.join(c for c in M.CELLS6 if RES[(e, c)]['need_c']) + ' 가 a · b · d · e 통과 — c 를 이어 붙인 자료로 재야 함'
            continue
        gk[e] = '기각'
        best = max(((c, lv) for c in M.CELLS6 for lv in M.LV), key=lambda k: RES[(e, *k)]['da'])
        r = RES[(e, *best)]
        fails = {c: ''.join(sorted(set(k for lv in M.LV for k, v in RES[(e, c, lv)]['ok'].items() if not v))) for c in M.CELLS6}
        got[e] = f"6칸 기각 (가장 나은 {best[0]} {best[1]}배 a {pp(r['da'])} · b {pp(r['db'])} · e {r['ne']}/9 · 탈락 " + ' '.join(f"{c}:{fails[c]}" for c in M.CELLS6) + ')'
    cls = classify('기각', gk) if not hold else '보류: ' + ' · '.join(sorted(set(e for e, _ in hold)))
    rows = [('43', '매도 8월 룰 · 매수만 빠르게 6칸(M1 · M2 · M3 × h1 · h0) × 1 · 2배', '기각', got, cls)]
    notes = ['43: d(앞구간 1999-04 ~ 2006-06 MDD)는 E1 에서 지시대로 뺐고 E2 ~ E4 는 원래 값(빼는 구간이 앞구간 밖). c(7년 적립 최악)는 나머지가 다 통과한 칸에서만 잼 — '
             + ('이번엔 그런 칸 없음.' if not hold else f"{hold} 보류.")]
    add_rows(rows, notes)
    _json.dump({'res': {'|'.join(map(str, k)): v for k, v in RES.items()}, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_43.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
