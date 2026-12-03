# -*- coding: utf-8 -*-
"""73단계 2순위 재정의(사용자 확정 2026-12-03) — 사용자 정의 무릎 · 어깨: "가운데 몸통만 먹는다". 연구만 · 실제 룰 변경 없음. 기준 = research/NORTH_STAR.md.
발목 = 마지막 매도 이후 최저(매도 전엔 직전 10% 하락 주기 최저) · 머리 = 발목(또는 매수) 이후 최고.
어깨 매도 = 발목 → 머리 오른 폭의 q 를 돌려준 날 다음 날(머리가 발목 대비 M% 이상일 때만) · 무릎 재매수 = 머리 → 발목 빠진 폭의 p 를 되찾은 날 다음 날.
Q1 어깨 × 무릎 · Q2 어깨 × 공포 · Q3 어깨 × (무릎 또는 공포 먼저) · 안전망(어깨 전에 지금 룰이 켜지면 그때 매도).
1단계 = E1 부트스트랩에서 Q1 · Q2 전 칸 · Q3(Q2 상위 공포 신호 3개) · 2단계 = 상위 칸 착시 검사(E0 · 2008 · 2022 빼기 · 닷컴 끼움 · 같은 기간 · 워크포워드 · 시작 150회).
사용: py -3.11 -B s73g_body.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s72_framework_check import *
from s73b_shoulder_knee import (get_js, path_js, path_days, base_arrays, shiftf, run_g, pool_ex, EPIS, DSX, NDXX, C2RX, CASHX, AX, NX, I03, flat, simulate)
from s73d_sell_buy import FA, FEAR, fear_on, path_fear, js_of
from s73a_cycles import cycles

QG = [0.15, 0.2, 0.25, 0.33, 0.4, 0.5]
MG = [0, 10, 20, 30]
PG = [0.15, 0.2, 0.25, 0.33, 0.4, 0.5]
FB = [(k, v, s) for k in ('c', 'd', 'e') for v in FEAR[k] for s in (1, 2)]
B_MA = CUR7['B']
EPS = 1e-12


def decideQ(A, F, cell, ev=None):
    """cell = (Q, q, M, 재매수, 안전망) · 재매수: ('k', p) | ('f', 종류, 값, 안전) | ('kf', p, 종류, 값, 안전)."""
    Q, q_, M, b, net = cell
    close, rule, ma200, h = A['close'], A['rule'], A['ma200'], A['h']
    T_ = len(close)
    out = [0.0] * T_
    f, an, hd, pend = 1.0, close[0], close[0], None
    hs_, ank, ref, ab, why = None, None, None, 0, None
    for t in range(T_):
        c = close[t]
        if f == 1.0:
            if c < an:
                an, hd, pend = c, c, None
            elif c > hd:
                hd, pend = c, None
            elif pend is None:
                if c <= hd * 0.9 + EPS:
                    pend = c
            else:
                pend = min(pend, c)
                if c >= pend * 1.10 - EPS:                 # 어깨 없이 지난 10% 하락 주기 → 그 바닥이 새 발목
                    an, hd, pend = pend, c, None
            armed = hd > an and hd >= an * (1 + M / 100) - EPS
            sh = armed and c <= hd - q_ * (hd - an) + EPS
            sn = net and rule[t] and (t == 0 or not rule[t - 1]) and not sh
            if sh or sn:
                f, hs_, ank, ref, ab, why = 0.0, hd, c, None, 0, ('S' if sh else 'N')
                if ev is not None:
                    ev.append({'s': t, 'an': an, 'hd': hd, 'why': why})
        else:
            ank = min(ank, c)
            rb, how = False, None
            if b[0] in ('k', 'kf') and c >= ank + b[1] * (hs_ - ank) - EPS:
                rb, how = True, 'k'
            if not rb and b[0] in ('f', 'kf'):
                kind, v, safe = b[-3], b[-2], b[-1]
                fo = fear_on(kind, v, F[kind][t])
                if safe == 1 and fo:
                    rb, how = True, 'f'
                elif safe == 2:
                    if fo:
                        ref = c
                    elif ref is not None and c > ref:
                        rb, how = True, 'f'
            if not rb and b[0] == 'f':                     # 공포가 끝내 안 오면 지금 룰 재매수 조건(매도 뒤 200일선 위 15일 + HY 꺼짐)
                ab = ab + 1 if (ma200[t] is not None and c > ma200[t]) else 0
                if ab >= B_MA and not h[t]:
                    rb, how = True, 'r'
            if rb:
                if ev is not None:
                    ev[-1].update({'b': t, 'ank': ank, 'how': how})
                f, an, hd, pend = 1.0, ank, c, None
        out[t] = f
    return out


def q_cells():
    c = [('Q1', q, M, ('k', p), n) for q in QG for M in MG for p in PG for n in (False, True)]
    c += [('Q2', q, M, ('f',) + fb, False) for q in QG for M in MG for fb in FB]
    return c


def q3_cells(top_fear):
    return [('Q3', q, M, ('kf', p) + fb, n) for q in QG for M in MG for p in PG for fb in top_fear for n in (False,)]


R0C, R1C = ('R0',), ('R1',)
G = {}


def init_worker(g):
    G.update(g)


def eval_path(P, ci, f2, kr, close, hy, ix, cells):
    A = base_arrays(close, hy)
    F = path_fear(ix)
    out, cache = {}, {}
    for c in [R0C, R1C] + cells:
        if c == R0C:
            f = [1.0] * len(close)
        elif c == R1C:
            f = [0.0 if r else 1.0 for r in A['rule']]
        else:
            f = decideQ(A, F, c)
        hs = shiftf(f)
        hk = tuple(hs)
        if hk not in cache:
            cache[hk] = run_g(P, ci, f2, kr, hs)
        w = hs[K0:E33 + 1]
        out[c] = cache[hk] + (sum(1 for x, y in zip(w, w[1:]) if x != y) / ((E33 - K0) / 252),)
    return out


def task(arg):
    e, pid = arg
    x = js_of(e, pid)
    if e == 'DOT':
        P, ci, f2, kr, close, hy = path_days(x)
        ix = [x[0]] + [k + 1 for k in x[:NP - 1]]
    else:
        P, ci, f2, kr, close, hy = path_js(x)
        ix = path_idx(x, BLOCK)
    return (e, pid), eval_path(P, ci, f2, kr, close, hy, ix, G['CELLS'])


def task_rs(arg):
    e, i, s = arg
    ks = list(range(s, s + NP - 1))
    P, ci, f2, kr, close, hy = path_days(ks)
    return (e, i), eval_path(P, ci, f2, kr, close, hy, [s] + [k + 1 for k in ks], G['CELLS'])


def task_w(arg):
    e, pid = arg
    js = get_js('W', pid)
    P, ci, f2, kr, close, hy = path_js(js)
    ix = path_idx(js, BLOCK)
    out = {}
    for k, dec in G['OOS'].items():
        out[k] = run_g(P, ci, f2, kr, shiftf([dec[i] for i in ix])) + (0,)
    return (e, pid), out


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def agg(BR, e, keys, c, r0=R0C):
    rs = [BR[(e, i)] for i in keys]
    z = [x[c] for x in rs]
    sh = [x[c][2] / x[r0][2] for x in rs]
    return {'sh50': q(sh, .5), 'win0': sum(1 for s in sh if s > 1 + 1e-9) / len(sh), 'succ': sum(1 for v in z if v[0] >= NEED35) / len(z),
            'below': sum(1 for v in z if v[0] < PRIN) / len(z), 'med': q([v[0] for v in z], .5), 'mdd50': q([v[1] for v in z], .5), 'mddw': min(v[1] for v in z),
            'tr': sum(v[3] for v in z) / len(z)}


def bname(b):
    if b[0] == 'k':
        return f"무릎 p{b[1]:g}"
    fz = lambda kind, v, s: {'c': f"VIX/VIX3M>{v:g}", 'd': f"VIX·VXN 분위≥{v}", 'e': f"공포탐욕<{v}"}[kind] + ('①' if s == 1 else '②')
    if b[0] == 'f':
        return fz(*b[1:])
    return f"무릎 p{b[1]:g} 또는 " + fz(*b[2:])


def cname(c):
    if c == R0C:
        return 'R0 계속 보유'
    if c == R1C:
        return 'R1 지금 룰'
    return f"{c[0]} 어깨 q{c[1]:g} M{c[2]} × {bname(c[3])}" + (' · 안전망' if c[4] else '')


def axes(c):
    ax = {'q': (QG, c[1]), 'M': (MG, c[2])}
    b = c[3]
    if b[0] in ('k', 'kf'):
        ax['p'] = (PG, b[1])
    if b[0] in ('f', 'kf'):
        ax['v'] = (FEAR[b[-3]], b[-2])
    return ax


def with_ax(c, k, v):
    Q, q_, M, b, n = c
    if k == 'q':
        return (Q, v, M, b, n)
    if k == 'M':
        return (Q, q_, v, b, n)
    b = list(b)
    if k == 'p':
        b[1] = v
    else:
        b[-2] = v
    return (Q, q_, M, tuple(b), n)


def neighbors(c, cells):
    out = []
    for k, (grid, v) in axes(c).items():
        i = grid.index(v)
        for j in (i - 1, i + 1):
            if 0 <= j < len(grid):
                out.append(with_ax(c, k, grid[j]))
    return [x for x in out if x in cells]


def fam(c):
    b = c[3]
    return (c[0], c[4], b[0]) + ((b[-3], b[-1]) if b[0] in ('f', 'kf') else ())


def wf(cells, fams_keep):
    cutsY = list(range(2010, 2026))
    ci_ = {y: bisect_right(DSX, D(y, 12, 31)) - 1 for y in cutsY}
    fams = {}
    for c in cells:
        if fam(c) in fams_keep:
            fams.setdefault(fam(c), []).append(c)
    dec, eqc = {}, {}
    for fc in fams.values():
        for c in fc:
            dec[c] = decideQ(AX, FA, c)
            eqc[c] = simulate(DSX, C2RX, dec[c], COST, CASHX)[0]
    OOS, PICK = {('fixed', 'R0'): [1.0] * NX}, {}
    for fk, fc in fams.items():
        o = [1.0] * NX
        PICK[fk] = {}
        for y in cutsY:
            best = max(fc, key=lambda c: eqc[c][ci_[y]])
            PICK[fk][y + 1] = best
            i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
            o[i0:i1 + 1] = dec[best][i0:i1 + 1]
        OOS[('wf',) + fk] = o
    return OOS, PICK


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    # ---------------------------------------------------------------- 시험
    Ah = {'close': [100, 110, 120, 126, 120, 118, 110, 105, 104, 106, 108, 120], 'rule': [False] * 12, 'ma200': [None] * 12, 'h': [False] * 12}
    Ah['close'][0] = 100
    ev = []
    d_ = decideQ(Ah, {'c': [None] * 12, 'd': [None] * 12, 'e': [None] * 12}, ('Q1', 0.25, 0, ('k', 0.25), False), ev)
    TEST = [{'what': '손 예시: 발목 100 → 머리 126(오른 폭 26) · q 0.25 → 119.5 아래(118) 매도 · 발목 104 · 머리→발목 22 의 p 0.25 = 109.5 위(110 은 없고 120) 재매수',
             'got': ''.join(str(int(x)) for x in d_), 'exp': '111110000001', 'tol': 0}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', [t['ok'] for t in TEST], ''.join(str(int(x)) for x in d_))
    # ---------------------------------------------------------------- 1단계 E1
    C1 = q_cells()
    BR = runjobs(nw, task, [('E1', i) for i in range(NB)], {'CELLS': C1})
    AG = {('E1', c): agg(BR, 'E1', range(NB), c) for c in [R0C, R1C] + C1}
    print('1단계 Q1 · Q2', len(C1), elapsed())
    top_fear = []
    for c in sorted([c for c in C1 if c[0] == 'Q2'], key=lambda c: -AG[('E1', c)]['sh50']):
        if c[3][1:] not in top_fear:
            top_fear.append(c[3][1:])
        if len(top_fear) == 3:
            break
    C3 = q3_cells(top_fear)
    BR3 = runjobs(nw, task, [('E1', i) for i in range(NB)], {'CELLS': C3})
    for c in C3:
        AG[('E1', c)] = agg(BR3, 'E1', range(NB), c)
    ALL = C1 + C3
    print('1단계 Q3', len(C3), elapsed())
    r0 = AG[('E1', R0C)]

    def front(c, e='E1'):
        return AG[(e, c)]['sh50'] > 1 + 1e-9 and AG[(e, c)]['succ'] >= AG[(e, R0C)]['succ'] - 1e-12
    FR = [c for c in ALL if front(c)]
    TOP = []
    for Q in ('Q1', 'Q2', 'Q3'):
        TOP += sorted([c for c in ALL if c[0] == Q], key=lambda c: (not front(c), -AG[('E1', c)]['sh50']))[:12]
    # ---------------------------------------------------------------- 2단계
    EXP = ['E0', 'X08', 'X22', 'DOT', 'P06', 'P11']
    BR2 = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': TOP})
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BR2.update(runjobs(nw, task_rs, rsj, {'CELLS': TOP}))
    for e in EXP + ['RS1', 'RS0']:
        for c in [R0C, R1C] + TOP:
            AG[(e, c)] = agg(BR2, e, range(NRS if e.startswith('RS') else NB), c)
    print('2단계', elapsed())
    OOS, PICK = wf(ALL, {fam(c) for c in TOP})
    BW = runjobs(nw, task_w, [('W', i) for i in range(NB)], {'OOS': OOS})
    AGW = {k: agg(BW, 'W', range(NB), k, ('fixed', 'R0')) for k in OOS}
    print('워크포워드', elapsed())
    J = {}
    for c in TOP:
        nb_ = neighbors(c, ALL)
        wk = ('wf',) + fam(c)
        J[c] = {'a': AG[('E1', c)]['sh50'] > 1 + 1e-9, 'b': AG[('E1', c)]['succ'] >= r0['succ'] - 1e-12, 'nb': bool(nb_) and all(front(x) for x in nb_),
                'x08': front(c, 'X08'), 'x22': front(c, 'X22'),
                'wf': AGW[wk]['sh50'] > 1 + 1e-9 and AGW[wk]['succ'] >= AGW[('fixed', 'R0')]['succ'] - 1e-12, 'rs': AG[('RS1', c)]['win0'] >= 0.5 - 1e-12}
        kinds = {c[3][-3]} if c[3][0] in ('f', 'kf') else set()
        for kd, pe in (('c', 'P06'), ('e', 'P11')):
            if kd in kinds:
                J[c]['per'] = front(c, pe)
        J[c]['pass'] = all(J[c].values())
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: -AG[('E1', c)]['sh50'])
    best = PASS[0] if PASS else max(TOP, key=lambda c: (front(c), AG[('E1', c)]['sh50']))
    # ---------------------------------------------------------------- 실제 날짜: 얕은 조정 · 구간표
    def real_ev(c):
        ev = []
        decideQ(AX, FA, c, ev)
        return ev
    cy = [x for x in cycles(DSX, NDXX, C2RX) if DSX[x['p']] >= D(2003, 1, 1)]
    def shallow(c):
        ev = real_ev(c)
        n_, cheap = 0, 0
        for x in cy:
            if not (-0.20 < x['depth'] <= -0.10):
                continue
            end = x['end'] if x['end'] is not None else NX - 1
            for e_ in ev:
                if x['p'] <= e_['s'] <= end:
                    n_ += 1
                    if 'b' in e_ and C2RX[min(e_['b'] + 1, NX - 1)] < C2RX[min(e_['s'] + 1, NX - 1)]:
                        cheap += 1
        return n_, cheap, sum(1 for x in cy if -0.20 < x['depth'] <= -0.10)
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"

    def brk(c):
        x, xd = AG[('E1', c)]['succ'], AG[('DOT', c)]['succ']
        a, ad = r0['succ'], AG[('DOT', R0C)]['succ']
        if x >= a - 1e-12:
            return '0%'
        return '—' if xd <= ad else f"{(a - x) / ((a - x) + (xd - ad)) * 100:.0f}%"
    b_ = best
    line0 = ('사용자 정의 무릎·어깨가 계속 보유보다 주수를 더 모음' if PASS else '사용자 정의 무릎·어깨가 계속 보유보다 주수를 더 못 모음')
    L_ = ['# 73단계 2순위 재정의 — 사용자 정의 무릎·어깨 (가운데 몸통만 먹기)', '',
          f"**{line0}** — 최선 조합 {cname(b_)}: ① 주수 {AG[('E1', b_)]['sh50']:.2f}배(R0 대비) · ② 도달 {pc(AG[('E1', b_)]['succ'])}% (R0 {pc(r0['succ'])}%) · 원금손실 {pc(AG[('E1', b_)]['below'])}% · 세후 중앙 {eok(AG[('E1', b_)]['med'])} · "
          f"③ 닷컴 끼움 원금손실 {pc(AG[('DOT', b_)]['below'])}% (R1 {pc(AG[('DOT', R1C)]['below'])}% · R0 {pc(AG[('DOT', R0C)]['below'])}%) · 닷컴 손익분기 {brk(b_)}", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 · 엔진 eng_d(부부 ISA · 방어 현금 이자) · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 기준 NORTH_STAR.md · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '판정(사용자 확정): ① 주수 > R0 · 도달 ≥ R0 · 이웃(q · M · p · 공포 숫자 한 칸)이 모두 ①② · 2008 · 2022 빼도 ①② · 워크포워드 ①② · 시작 150회 R0 대비 승률 50% 이상(+ VIX3M · 공포탐욕은 같은 기간 판).', '',
          f"1단계(E1) 칸 {len(ALL)}개 중 ①② 지킨 칸 {len(FR)}개 · Q3 공포 신호 = Q2 상위 3: " + ', '.join(bname(('f',) + x) for x in top_fear), '',
          '## 비교표 (E1 · 괄호 E0) — Q 마다 1단계 상위 12', '',
          '| 줄 | **① 주수 ÷ R0** (E0) | R0 대비 승률 | **도달** (E0) | 원금손실 | 세후 중앙 | 닷컴 끼움 원금손실 · 손익분기 | 낙폭 중앙 · 최악 | 매매 연 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|']
    KN = {'a': '①', 'b': '②', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'wf': 'WF', 'rs': '150회', 'per': '같은기간'}
    for c in [R0C, R1C] + TOP:
        a = AG[('E1', c)]
        z = AG.get(('E0', c))
        d = AG.get(('DOT', c))
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join(KN[k] for k in KN if k in j and not j[k]))
        L_.append(f"| {cname(c)} | **{a['sh50']:.3f}** ({z['sh50']:.2f}) | {a['win0']*100:.0f}% | **{pc(a['succ'])}** ({pc(z['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {pc(d['below'])} · {brk(c) if c != R0C else ''} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {a['tr']:.1f} | {jd} |")
    # 지도
    L_ += ['', '## Q1 지도 — E1 ① 주수 ÷ R0 (안전망 없음 · M 별 · 행 q · 열 p · 굵게 = 1 초과)', '']
    for M in MG:
        L_ += [f"M = {M}%", '', '| q \\ p | ' + ' | '.join(f"{p:g}" for p in PG) + ' |', '|---|' + '---|' * len(PG)]
        for q_ in QG:
            L_.append(f"| {q_:g} | " + ' | '.join((lambda v: f"**{v:.3f}**" if v > 1 + 1e-9 else f"{v:.3f}")(AG[('E1', ('Q1', q_, M, ('k', p), False))]['sh50']) for p in PG) + ' |')
        L_.append('')
    # 얕은 조정
    L_ += ['## E1 얕은 조정(10 ~ 20%) — 어깨 매도가 몇 번 켜졌고 재매수가 판 값보다 쌌는가 (실제 날짜 2003 ~)', '', '| 줄 | 얕은 주기 수 | 그 안 어깨 매도 | 판 값보다 싸게 재매수 |', '|---|---|---|---|']
    for c in TOP[:6] + TOP[12:15] + TOP[24:27]:
        n_, ch, nc = shallow(c)
        L_.append(f"| {cname(c)} | {nc} | {n_} | {ch} |")
    # 구간표
    L_ += ['', f"## 구간표 — {cname(b_)} (실제 날짜 · 발목 → 머리 → 어깨 매도(머리 대비) → 다음 발목 → 재매수 → 주수 배율(2배 체결가))", '']
    ev = real_ev(b_)
    for nm, a0, a1 in EPIS:
        xs = [e_ for e_ in ev if a0 <= DSX[e_['s']] <= a1]
        if not xs:
            L_.append(f"- {nm}: 매도 없음")
            continue
        parts = []
        for e_ in xs:
            s, t1 = e_['s'], e_.get('b')
            mult = (C2RX[min(s + 1, NX - 1)] / C2RX[min(t1 + 1, NX - 1)]) if t1 is not None else (C2RX[min(s + 1, NX - 1)] / C2RX[-1])
            parts.append(f"발목 {e_['an']:,.0f} → 머리 {e_['hd']:,.0f} → {'어깨' if e_['why'] == 'S' else '안전망'} 매도 {DSX[s]} {NDXX[s]:,.0f}({NDXX[s]/e_['hd']*100-100:.0f}%) → "
                         + (f"발목 {e_['ank']:,.0f} → 재매수 {DSX[t1]} {NDXX[t1]:,.0f}({'무릎' if e_['how'] == 'k' else ('공포' if e_['how'] == 'f' else '룰')}) → **{mult:.2f}**" if t1 is not None else f"방어 중(지금 값으로 {mult:.2f})"))
        L_.append(f"- {nm}: " + ' / '.join(parts[:5]) + (' …' if len(parts) > 5 else ''))
    L_ += ['', '## 워크포워드 (같은 Q · 안전망 · 재매수 종류 안에서 q · M · p(· 공포 숫자)를 해마다 다시 고름 · 2011 ~)', '', '| 묶음 | ① 주수 ÷ R0 | 도달 | 원금손실 |', '|---|---|---|---|']
    for k, v in AGW.items():
        L_.append(f"| {k} | {v['sh50']:.3f} | {pc(v['succ'])} | {pc(v['below'])} |")
    L_ += ['', '## 제가 정한 것', '',
           '1. 매도 전 발목 = 경로 처음엔 첫날 종가에서 시작, 보유 중 머리 대비 10% 이상 빠졌다가 그 바닥에서 10% 되오르면(어깨가 안 켜진 하락 주기) 그 바닥이 새 발목 · 발목 아래로 빠지면 발목을 그 값으로(머리도 다시).',
           '2. 어깨는 머리 > 발목이고 머리 ≥ 발목 × (1 + M) 일 때만. 재매수 뒤 발목 = 매도 뒤 최저 · 머리 = 재매수 뒤 최고.',
           '3. Q2 공포 재매수는 공포 신호가 끝내 안 오면 지금 룰 재매수 조건(매도 뒤 200일선 위 15일 + HY 꺼짐)에 삼(앞 2순위와 같음). Q3 는 무릎이 있어 되돌림 없음.',
           '4. 안전망 = 보유 중 지금 룰이 꺼짐 → 켜짐으로 바뀐 날(어깨가 안 켜졌으면) 매도 · 재매수는 그 Q 의 규칙.',
           '5. 1단계는 E1 만으로 전 칸을 재고, 2단계 착시 검사는 Q 마다 1단계 상위 12칸만(이웃 판정은 1단계 E1 값으로). Q3 는 Q2 상위 공포 신호 3개 × q · M · p · 안전망 없음.',
           '6. 얕은 조정 = 실제 날짜 2003 ~ 의 10 ~ 20% 하락 주기(73 [1] 정의) 고점 ~ 끝 사이에 켜진 어깨 매도 · 싸게 = 재매수 체결가 < 매도 체결가(2배).', '', '## 시험', '']
    for t in TEST:
        L_.append(f"- {t['what']}: {t['got']} (기대 {t['exp']}) {'O' if t['ok'] else 'X'}")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_body.md' if SAMPLE else 'STAGE73_body.md'), L_)
    if not SAMPLE:
        _json.dump({'line0': line0, 'best': cname(b_), 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AG.items()}, 'judge': {cname(c): v for c, v in J.items()},
                    'pass': [cname(c) for c in PASS], 'wf': {str(k): v for k, v in AGW.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE73_body.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line0, cname(b_))
    print('끝', elapsed())
