# -*- coding: utf-8 -*-
"""61단계 2절 첫 묶음 — 57단계(영상 사다리 본 8칸) · 59단계(S1 · S2 · S2 1년 고점판) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 그대로.
풀 = 61단계 1절과 같은 사건 빼기 풀. 59단계 기준 d(사건 블록 빼기)는 'E 와 그 사건을 함께 뺀' 풀(같은 구간이면 그 기준은 E 풀 그대로).
사용: py -3.11 -B s61b_part2_57_59.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s61_leave_one_out import *
from s61_leave_one_out import bisect_left, bisect_right
from s59b_s2_rolling import switch_sig_r

EVS = {'E1': (D(1999, 4, 1), D(2002, 12, 31)), 'E2': (D(2007, 10, 1), D(2009, 6, 30)), 'E3': (D(2020, 2, 1), D(2020, 6, 30)), 'E4': (D(2021, 11, 1), D(2022, 12, 31))}
XEV = {'x00': (D(2000, 1, 1), D(2003, 1, 1)), 'x08': (D(2007, 10, 1), D(2009, 4, 1)), 'x22': (D(2022, 1, 1), D(2023, 1, 1))}
E4S = list(EVS)


def pool_ex(ivs, Lb, seed):
    """ivs = [(a, b)] 날짜 구간(끝 포함). 블록 수익 날(j+1 ~ j+Lb)이 어느 구간과도 안 겹치는 시작점에서 무작위."""
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    rr = [(bisect_left(DS, a), bisect_right(DS, b) - 1) for a, b in ivs]
    starts = [j for j in range(0, n - Lb + 1) if all(j + Lb <= ia - 1 or j >= ib for ia, ib in rr)]
    rng = random.Random(seed)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


def get_pool(e, x, Lb):
    if x is None:
        return pool61(e, Lb)
    a, b = XEV[x]
    ivs = [EVS[e], (a, b - dt.timedelta(days=1))]
    return pool_ex(ivs, Lb, SEED + 800 + 10 * E4S.index(e) + sum(ord(c) for c in x) + Lb)


_PP = {}
C59 = [(s, d, r) for s in ('S1', 'S2', 'S2r') for d in DS_ for r in RS_]


def task(arg):
    e, x, Lb, pid, which = arg
    if (e, x, Lb) not in _PP:
        _PP[(e, x, Lb)] = get_pool(e, x, Lb)
    js = _PP[(e, x, Lb)][pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    one = [1] * NP
    out = {}
    if which == '57':
        HSV = {'N': [one] * 4, 'R': [hs] * 4}
        DDP = {0: ddser(c1), 1: ddser(c2)}
        for c in FIX + KASH + MAINV:
            w, xx, l, lp, lr = cell_args(c)
            out[c] = eng([c1, c2, c1, c2], ci, HSV[c[1]], None, YRB, MAYB, SC40, K0, E33, w=w, x=xx, lad=l, ddl=DDP[lp], lp=lp, lumpres=lr, ev_t=E33)['at']
    else:
        for w in WS_:
            out[('FR', w)] = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, evals=[E33])['ev'][E33][0]
        for c in C59:
            s, d, r = c
            sig = switch_sig_r(close, ex, d, r) if s == 'S2r' else switch_sig(close, ex, d, r, s == 'S2')
            h_, w_ = wt_rebuy(sig)
            if s == 'S1':
                h_ = one
            out[c] = run_sw(c1, c2, ci, h_, w_, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    jobs = [(e, None, Lb, i, '57') for e in E4S for Lb in (252, 504) for i in range(NB)]
    jobs += [(e, x, Lb, i, '59') for e in E4S for x, Lb in [(None, 252), (None, 504), ('x00', 252), ('x08', 252), ('x22', 252)] for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())

    def agg(e, x, Lb, which, key):
        v = [BR[(e, x, Lb, i, which)][key] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB}

    RES = {}
    for e in E4S:
        # ------------------------------------------------ 57 본 V 8칸
        bt = {(Lb, c): agg(e, None, Lb, '57', c) for Lb in (252, 504) for c in FIX + KASH + MAINV}

        def dl(Lb, c):
            pts = [(bt[(Lb, ('K', c[1], k))]['below'], bt[(Lb, ('K', c[1], k))]['succ']) for k in KS_] + [(bt[(Lb, ('F', c[1], w))]['below'], bt[(Lb, ('F', c[1], w))]['succ']) for w in WS_]
            return bt[(Lb, c)]['succ'] - interp(pts, bt[(Lb, c)]['below'])[0]

        j57 = {}
        for c in MAINV:
            i = XV.index(c[2])
            nb = [(2, c[1], XV[k], 'V') for k in (i - 1, i + 1) if 0 <= k < len(XV)]
            d0, d5 = dl(252, c), dl(504, c)
            ok = d0 >= 0.05 - 1e-12 and all(sgn(dl(252, n_)) == sgn(d0) for n_ in nb) and sgn(d5) == sgn(d0)
            j57[c] = {'d': d0, 'd504': d5, 'pass': ok}
        # ------------------------------------------------ 59
        bt9 = {(x, Lb, k): agg(e, x, Lb, '59', k) for x, Lb in [(None, 252), (None, 504), ('x00', 252), ('x08', 252), ('x22', 252)] for k in [('FR', w) for w in WS_] + C59}

        def dl9(x, Lb, c):
            pts = [(bt9[(x, Lb, ('FR', w))]['below'], bt9[(x, Lb, ('FR', w))]['succ']) for w in WS_]
            return bt9[(x, Lb, c)]['succ'] - interp(pts, bt9[(x, Lb, c)]['below'])[0]

        j59 = {}
        for c in C59:
            s, d, r = c
            i, j = DS_.index(d), RS_.index(r)
            nb = [(s, DS_[k], r) for k in (i - 1, i + 1) if 0 <= k < len(DS_)] + [(s, d, RS_[k]) for k in (j - 1, j + 1) if 0 <= k < len(RS_)]
            d0, d5 = dl9(None, 252, c), dl9(None, 504, c)
            ev = {x: dl9(x, 252, c) for x in XEV}
            ok = d0 >= 0.05 - 1e-12 and all(sgn(dl9(None, 252, n_)) == sgn(d0) for n_ in nb) and sgn(d5) == sgn(d0) and all(sgn(v) == sgn(d0) for v in ev.values())
            j59[c] = {'d': d0, 'd504': d5, 'ev': ev, 'pass': ok}
        RES[e] = {'57': j57, '59': j59}
    J = {}
    for e in E4S:
        p57 = [c for c, v in RES[e]['57'].items() if v['pass']]
        b57 = max(RES[e]['57'], key=lambda c: RES[e]['57'][c]['d'])
        J[('57', e)] = (f"채택 후보 {len(p57)}칸" if p57 else '기각', f"가장 나은 칸 V x={int(round(b57[2]*100))} {VNAME[b57[1]]} {RES[e]['57'][b57]['d']*100:+.1f}%p")
        for s in ('S1', 'S2', 'S2r'):
            cs = [c for c in C59 if c[0] == s]
            ps = [c for c in cs if RES[e]['59'][c]['pass']]
            b = max(cs, key=lambda c: RES[e]['59'][c]['d'])
            J[(s, e)] = ('채택 후보 ' + ' · '.join(f"d={c[1]} r={c[2]:g}" for c in ps) if ps else '기각', f"가장 나은 칸 d={b[1]} r={b[2]:g} {RES[e]['59'][b]['d']*100:+.1f}%p")
    out = {f"{k[0]}|{k[1]}": v for k, v in J.items()}
    if not SAMPLE:
        _json.dump({'judge': out, 'detail': {e: {'57': {cname(c): v for c, v in RES[e]['57'].items()}, '59': {f"{c[0]} d={c[1]} r={c[2]:g}": v for c, v in RES[e]['59'].items()}} for e in E4S}},
                   open(BASE_DIR / 'STAGE61_part2_57_59.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for k, v in J.items():
        print(k, v)
    print(f"총 {elapsed()}")
