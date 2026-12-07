# -*- coding: utf-8 -*-
"""76단계(수정). 평소 1배, 나스닥이 많이 빠지면 2배로 단계적 전환(사용자 지시 2026-12-07 · 기준 NORTH_STAR.md). 연구만 · 실제 룰 변경 없음.
기준선 B1 = 1배 계속 보유 + 적립 · B2 = 2배 계속 보유 + 적립 · M = 고정 혼합(2배 m% · 매년 1월 비율 맞춤 · m = 후보의 7년 평균 2배 비중).
후보 30칸 = 시작 5(고점 대비 −15 · −20 · −25 · −30% / 200일선 아래 5일) × 상한 2(20 · 40%) × 되돌리기 3(r0 안 함 · r1 고점 회복 · r2 200일선 위 15일).
한 번에 전체 평가액의 5% 를 1배 → 2배(5%p 더 빠질 때마다 · 200일선형은 아래에 있는 동안 21거래일마다). 새 적립금은 늘 1배.
판정 경로 = 실제 날짜 시작 7년 적립(2003-01 ~ 매월) · 하락 하나씩 빼기(2008 · 2018 4분기 · 2020 · 2022) · 폭락 끼워 넣기(2008형 · 2022형 · 코로나형 · 닷컴형 × 1 ~ 7년 차). 부트스트랩은 참고.
판정(미리 정함): (1) ÷B1 중앙 > 1 · 도달 > B1 (2) ÷M 중앙 > 1 · 도달 ≥ M (3) 낙폭 중앙 > −30% · −30% 넘은 경로 비율 ≤ B1 + 10%p
 (4) 하락 하나씩 뺀 판 4개 모두 ÷B1 > 1 · ÷M > 1 · 도달 ≥ B1 · M (이웃) 각 축 한 칸 옆이 모두 ÷B1 > 1 · 도달 ≥ B1. 닷컴형은 판정에서 빼고 표로만.
사용: py -3.11 -B s76_dip_ladder_2x.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s72_framework_check import *
from s73b_shoulder_knee import get_js, path_js, path_days, I03
from s73_partial_derisk import ED, _SRC
from mahy_lib import rolling_mean

# ================================================================ 엔진: 1배 ↔ 2배 옮기기(SW) 를 받게 한 줄 추가
_S = _SRC
for _a, _b in (('log=None, CAB=None, ACC=None):', 'log=None, CAB=None, ACC=None, SW=None):'),
               ('            R[0] *= rc\n            R[1] *= rc\n', '            R[0] *= rc\n            R[1] *= rc\n            if SW is not None:\n                SW(t, V, B, gains, y, fx)\n')):
    assert _S.count(_a) == 1, _a
    _S = _S.replace(_a, _b)
_NS = dict(vars(ED._S57))
exec(compile(_S, 's76_eng', 'exec'), _NS)
eng76 = _NS['eng']

STEP = 0.05
DG = [15, 20, 25, 30]
CG = [20, 40]
RG = ['r0', 'r1', 'r2']
RN = {'r0': '안 되돌림', 'r1': '고점 회복 때', 'r2': '200일선 위 15일'}
B1, B2 = ('B1',), ('B2',)
CELLS = [('D', d, c, r) for d in DG for c in CG for r in RG] + [('MA', 5, c, r) for c in CG for r in RG]
FGMODE = '--fg' in sys.argv                            # 76단계 추가(2026-12-07): 시작 조건 = 공포탐욕 X 미만 · 날마다(d) 또는 이어지는 동안 10거래일마다(w)
XG, MG = [5, 10], ['d', 'w']
MN = {'d': '날마다', 'w': '2주마다'}
if FGMODE:
    CELLS = [('FG', x, c, r, m) for x in XG for m in MG for c in CG for r in RG]
OUT = 'fg_ladder_2x' if FGMODE else 'dip_ladder_2x'


def fg_series():
    """DS 날짜마다 공포탐욕: 2011-01-03 ~ 실제 CNN · 그 전 73단계 재구성(s73h · 1991 ~). 빈 날은 앞 값."""
    import csv
    rd_ = lambda f: {dt.date.fromisoformat(r[0]): float(r[1]) for r in list(csv.reader(open(f, encoding='utf-8')))[1:] if len(r) > 1 and r[1]}
    cnn, rc = rd_(DATA / 'fear_greed_cnn.csv'), rd_(DATA / 's73' / 'fg_recon.csv')
    out, last = [], None
    for d_ in DS:
        v = cnn.get(d_) if d_ >= D(2011, 1, 3) else rc.get(d_)
        last = v if v is not None else last
        out.append(last)
    return out


FGD = fg_series() if FGMODE else None
YW = (E33 - K0) / 252
ONE = [1.0] * NP
N_ = len(PI_Q[0])
WIN = {'08': (D(2007, 10, 1), D(2009, 3, 31)), '22': (D(2021, 11, 1), D(2022, 12, 31)), '20': (D(2020, 2, 1), D(2020, 3, 31)),
       'DOT': (D(2000, 3, 1), D(2002, 10, 31)), '18': (D(2018, 10, 1), D(2018, 12, 31))}
WN = {'08': '2008형', '22': '2022형', '20': '코로나형', 'DOT': '닷컴형', '18': '2018 4분기'}
INS = ['08', '22', '20', 'DOT']
XS_ = ['08', '18', '20', '22']
STARTS = []
for _y in range(2003, 2020):
    for _m in range(1, 13):
        _s = bisect_left(DS, D(_y, _m, 1)) - K0
        if _s >= 0 and _s + NP - 1 <= N_:
            STARTS.append((_y, _m, _s))


def wrange(k):
    a, b = WIN[k]
    return bisect_left(DS, a) - 1, bisect_right(DS, b) - 2      # 수익 날 색인(k → k + 1 날)의 처음 · 끝


def ks_of(key, pid):
    """경로의 수익 날 색인 목록. 경로 날 p 의 실제 날짜 = DS[ks[p − 1] + 1]."""
    s = STARTS[pid][2]
    if key == 'RS':
        return list(range(s, s + NP - 1))
    kind, w = key[0], key[1]
    lo, hi = wrange(w)
    if kind == 'X':
        ks = [k for k in range(s, min(N_, s + NP - 1 + hi - lo + 1)) if not lo <= k <= hi][:NP - 1]
        return ks if len(ks) == NP - 1 else None
    ks = list(range(s, s + NP - 1))
    p0 = K0 + (key[2] - 1) * 252
    cr_ = list(range(lo, hi + 1))[:len(ks) - p0]
    ks[p0:p0 + len(cr_)] = cr_
    return ks


def signals(close, ix=None):
    ma = rolling_mean(close, 200)
    dd, br, ar = [], [], []
    mx = -1.0
    b = a = 0
    for c, x in zip(close, ma):
        mx = max(mx, c)
        dd.append(c / mx - 1)
        if x is None:
            b = a = 0
        elif c < x:
            b, a = b + 1, 0
        else:
            b, a = 0, a + 1
        br.append(b)
        ar.append(a)
    return dd, br, ar, ([FGD[i] for i in ix] if FGMODE and ix is not None else None)


def events(dd, br, ar, fg, c, u0=K0, u1=E33):
    """신호 날 u(종가) → 체결 u + 1(종가). {체결 날: (늘리는 계단 수, 되돌림 여부)}.
    낙폭형: 계단 −D · −D−5 · … 마다 한 번(새 고점에서 다시 장전 · r2 되돌림 뒤엔 그 계단 위로 올라왔다가 다시 내려와야 발동)."""
    kind, d0, cap, r = c[:4]
    lv = [(d0 + 5 * j) / 100 for j in range((95 - d0) // 5 + 1)] if kind == 'D' else []
    st = [0] * len(lv)
    ev = {}
    run = 0
    for u in range(u0, u1):
        x = dd[u]
        hi_ = x >= 0
        rev = (r == 'r1' and hi_) or (r == 'r2' and ar[u] == 15)
        add = 0
        if kind == 'D':
            if hi_:
                st = [0] * len(lv)
            elif rev:
                st = [2 if x <= -L + 1e-12 else 0 for L in lv]
            for j, L in enumerate(lv):
                if st[j] == 2:
                    if x > -L + 1e-12:
                        st[j] = 0
                elif st[j] == 0 and x <= -L + 1e-12:
                    st[j] = 1
                    add += 1
        elif kind == 'FG':
            run = run + 1 if (fg[u] is not None and fg[u] < d0) else 0
            if run and (c[4] == 'd' or (run - 1) % 10 == 0):
                add = 1
        elif br[u] >= 5 and (br[u] - 5) % 21 == 0:
            add = 1
        if add or rev:
            ev[u + 1] = (add, rev)
    return ev


def move(V, B, gains, y, fx, acc, frm, to, amt):
    b0, b1 = 2 * acc + frm, 2 * acc + to
    if amt <= 0 or V[b0] <= 0:
        return
    qv = min(amt, V[b0])
    bp = B[b0] * qv / V[b0]
    pr = qv * (1 - SIDE)
    if acc == 1:
        gains[y] = gains.get(y, 0.0) + pr * fx - bp
    V[b0] -= qv
    B[b0] -= bp
    v = pr * (1 - SIDE)
    V[b1] += v
    B[b1] += v * fx


def mk_sw(P1, ev, cap, st):
    """후보: ISA 1배 먼저 · 모자라면 일반계좌 1배를 2배로. 전환 몫마다 그 뒤 원화 2배 상품 최저(전환가 대비)를 따라감."""
    lots = st['lots']
    op = []

    def sw(t, V, B, gains, y, fx):
        nonlocal op
        e = ev.get(t)
        if e:
            add, rev = e
            if rev and (V[1] > 0 or V[3] > 0):
                move(V, B, gains, y, fx, 0, 1, 0, V[1])
                move(V, B, gains, y, fx, 1, 1, 0, V[3])
                st['n'] += 1
                op = []
                if st['log'] is not None:
                    st['log'].append((t, 'rev', 0, 0.0))
            if add:
                tot = V[0] + V[1] + V[2] + V[3]
                amt = min(add * STEP * tot, cap * tot - V[1] - V[3])
                if amt > 1e-9 * tot and V[0] + V[2] > 0:
                    a0 = min(amt, V[0])
                    move(V, B, gains, y, fx, 0, 0, 1, a0)
                    move(V, B, gains, y, fx, 1, 0, 1, amt - a0)
                    st['n'] += 1
                    lot = [P1[t] * fx, 1.0, t]
                    op.append(lot)
                    lots.append(lot)
                    if st['log'] is not None:
                        st['log'].append((t, 'add', add, (V[1] + V[3]) / (V[0] + V[1] + V[2] + V[3])))
        tot = V[0] + V[1] + V[2] + V[3]
        if tot > 0:
            w = (V[1] + V[3]) / tot
            st['ws'] += w
            st['nd'] += 1
            if w > st['wx']:
                st['wx'] = w
        if op:
            px = P1[t] * fx
            for l in op:
                r_ = px / l[0]
                if r_ < l[1]:
                    l[1] = r_
    return sw


def mk_m(m, st):
    """고정 혼합: 해가 바뀌는 첫 거래일에 계좌마다 2배 비중을 m 으로."""
    def sw(t, V, B, gains, y, fx):
        if YRB[t] != YRB[t - 1]:
            did = False
            for a in (0, 1):
                ta = V[2 * a] + V[2 * a + 1]
                d_ = m * ta - V[2 * a + 1]
                if d_ > 1e-9 * ta:
                    move(V, B, gains, y, fx, a, 0, 1, d_)
                    did = True
                elif d_ < -1e-9 * ta:
                    move(V, B, gains, y, fx, a, 1, 0, -d_)
                    did = True
            st['n'] += did
        tot = V[0] + V[1] + V[2] + V[3]
        if tot > 0:
            w = (V[1] + V[3]) / tot
            st['ws'] += w
            st['nd'] += 1
            if w > st['wx']:
                st['wx'] = w
    return sw


def new_st(log=False):
    return {'n': 0, 'ws': 0.0, 'nd': 0, 'wx': 0.0, 'lots': [], 'log': [] if log else None}


def run76(P, ci, f2, kr, w, sw, st):
    kc = ED.krw_cash(kr, f2)
    x = eng76(P, ci, [ONE] * 4, f2, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, track=True,
              CAB=[kc, kc, None, None], ACC=ED.acc_resolve(ED.ACC_DEFAULT, YRB, K0), SW=sw)
    pain = min((l[1] for l in st['lots']), default=None)
    return (x['at'], x['mdd'], x['pre'], st['n'], st['ws'] / st['nd'] if st['nd'] else 0.0, st['wx'], None if pain is None else pain - 1)


def run_cell(P, ci, f2, kr, sg, c, log=False):
    st = new_st(log)
    if c == B1:
        return run76(P, ci, f2, kr, 0.0, None, st), st
    if c == B2:
        st['ws'], st['nd'], st['wx'] = 1.0, 1, 1.0
        return run76(P, ci, f2, kr, 1.0, None, st), st
    if c[0] == 'M':
        return run76(P, ci, f2, kr, c[1], mk_m(c[1], st), st), st
    return run76(P, ci, f2, kr, 0.0, mk_sw(P[1], events(*sg, c), c[2] / 100, st), st), st


def build(key, pid):
    if key in ('E1', 'E0'):
        js = get_js(key, pid)
        return path_js(js) + (path_idx(js, BLOCK),)
    ks = ks_of(key, pid)
    return None if ks is None else path_days(ks) + ([ks[0]] + [k + 1 for k in ks],)


G = {}


def init_worker(g):
    G.update(g)


def task(arg):
    key, pid = arg
    x = build(key, pid)
    if x is None:
        return arg, None
    P, ci, f2, kr, close, hy, ix = x
    sg = signals(close, ix)
    cells = [('M', m) for m in G['MS'][key]] if 'MS' in G else [B1, B2] + CELLS
    return arg, {c: run_cell(P, ci, f2, kr, sg, c)[0] for c in cells}


def runjobs(nw, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(task, jobs, chunksize=4))
    G.clear()
    init_worker(g)
    return dict(task(j) for j in jobs)


def agg(rows, c, cm=None):
    """rows = 경로마다 {칸: 결과}. cm = 이 칸의 대조 고정 혼합 칸."""
    z = [r[c] for r in rows]
    n = len(z)
    pains = [v[6] for v in z if v[6] is not None]
    out = {'n': n, 'rB1': q([r[c][2] / r[B1][2] for r in rows], .5), 'win': sum(1 for r in rows if r[c][2] > r[B1][2] * (1 + 1e-9)) / n,
           'succ': sum(1 for v in z if v[0] >= NEED35) / n, 'below': sum(1 for v in z if v[0] < PRIN) / n, 'med': q([v[0] for v in z], .5), 'pre': q([v[2] for v in z], .5),
           'mdd50': q([v[1] for v in z], .5), 'mddw': min(v[1] for v in z), 'o30': sum(1 for v in z if v[1] < -0.30) / n,
           'tr': sum(v[3] for v in z) / n / YW, 'w': sum(v[4] for v in z) / n, 'wx': q([v[5] for v in z], .5),
           'conv': len(pains) / n, 'pain50': q(pains, .5) if pains else None, 'painw': min(pains) if pains else None}
    if cm is not None:
        out['rM'] = q([r[c][2] / r[cm][2] for r in rows], .5)
        out['winM'] = sum(1 for r in rows if r[c][2] > r[cm][2] * (1 + 1e-9)) / n
    return out


def cname(c):
    if c == B1:
        return 'B1 1배 계속 보유'
    if c == B2:
        return 'B2 2배 계속 보유'
    if c[0] == 'M':
        return f"M 고정 혼합 2배 {c[1]*100:.0f}%"
    if c[0] == 'FG':
        return f"공포탐욕 {c[1]} 미만 {MN[c[4]]} · 상한 {c[2]}% · {RN[c[3]]}"
    return (f"고점 대비 −{c[1]}%" if c[0] == 'D' else '200일선 아래 5일') + f" · 상한 {c[2]}% · {RN[c[3]]}"


def neighbors(c):
    out = []
    t_ = c[4:]
    if c[0] == 'D':
        i = DG.index(c[1])
        out += [('D', DG[j], c[2], c[3]) for j in (i - 1, i + 1) if 0 <= j < len(DG)]
    if c[0] == 'FG':
        out += [('FG', XG[1 - XG.index(c[1])], c[2], c[3], c[4]), ('FG', c[1], c[2], c[3], MG[1 - MG.index(c[4])])]
    out.append((c[0], c[1], CG[1 - CG.index(c[2])], c[3]) + t_)
    out += [(c[0], c[1], c[2], r) + t_ for r in RG if r != c[3]]
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else 300
    PIDS = list(range(0, len(STARTS), 24 if SAMPLE else 1))
    blocks()
    # ---------------- 시험
    TEST = []
    dd_t = [0.0, -0.21, -0.26, -0.22, -0.31, 0.0, -0.2]
    ev_t = events(dd_t, [0] * 7, [0] * 7, None, ('D', 20, 40, 'r1'), 0, 7)
    TEST.append({'what': '손 예시 계단(D=20 · r1): 낙폭 0 · −21 · −26 · −22 · −31 · 0 · −20 → 다음 날 (계단 수, 되돌림)', 'got': sorted(ev_t.items()),
                 'exp': [(1, (0, True)), (2, (1, False)), (3, (1, False)), (5, (1, False)), (6, (0, True)), (7, (1, False))]})
    ev_t2 = events([-0.1] * 60, list(range(1, 61)), [0] * 60, None, ('MA', 5, 40, 'r0'), 0, 60)
    TEST.append({'what': '손 예시 200일선형: 아래 1 ~ 60일째 → 5일째 · 26일째 · 47일째 다음 날 5%씩', 'got': sorted(ev_t2), 'exp': [5, 26, 47]})
    fg_t = [50, 4, 4, 9, 4] + [4] * 10 + [50]
    ev_t3 = [sorted(events([-0.1] * 16, [0] * 16, [0] * 16, fg_t, ('FG', 5, 40, 'r0', m_), 0, 16)) for m_ in MG]
    TEST.append({'what': '손 예시 공포탐욕 5 미만(50 · 4 · 4 · 9 · 4 × 11 · 50): 날마다 = 미만인 날 다음 날 전부 · 2주마다 = 이어진 1 · 11일째 다음 날', 'got': ev_t3,
                 'exp': [[2, 3] + list(range(5, 16)), [2, 5, 15]]})
    x_ = build('RS', PIDS[len(PIDS) // 3])
    sg_ = signals(x_[4], x_[6])
    a_ = [run_cell(*x_[:4], sg_, c)[0] for c in (B1, ('M', 0.0), ('D', 95, 40, 'r1'), B2, ('M', 1.0))]
    from s74_cash_rebal import run_w
    o1, o2 = run_w(*x_[:4], ONE, 0.0), run_w(*x_[:4], ONE, 1.0)
    NC = len(CELLS)
    TEST.append({'what': 'B1 = 74단계 엔진 1배 100%(세후 · 낙폭 · 평가액 최대 차 원)', 'got': round(max(abs(a_[0][i] - o1[i]) for i in (0, 2)) + abs(a_[0][1] - o1[1]), 6), 'exp': 0.0})
    TEST.append({'what': 'B2 = 74단계 엔진 2배 100%', 'got': round(max(abs(a_[3][i] - o2[i]) for i in (0, 2)) + abs(a_[3][1] - o2[1]), 6), 'exp': 0.0})
    TEST.append({'what': 'M 0% = B1 · 발동 없는 후보(D=95) = B1 · M 100% = B2 (세후 최대 차 원)', 'got': round(abs(a_[1][0] - a_[0][0]) + abs(a_[2][0] - a_[0][0]) + abs(a_[4][0] - a_[3][0]), 6), 'exp': 0.0})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', [t['ok'] for t in TEST])
    # ---------------- 경로 판
    SETS = ['RS'] + [('X', w) for w in XS_] + [('I', w, k) for w in INS for k in range(1, 8)]
    jobs = [(key, pid) for key in SETS for pid in PIDS] + [(e, i) for e in ('E1', 'E0') for i in range(NB)]
    SETS += ['E1', 'E0']
    BR = runjobs(nw, jobs, {})
    print('1차', elapsed())
    ROWS = {key: [BR[j] for j in jobs if j[0] == key and BR[j] is not None] for key in SETS}
    KEEP = {key: [j for j in jobs if j[0] == key and BR[j] is not None] for key in SETS}
    MOF = {(key, c): round(sum(r[c][4] for r in ROWS[key]) / len(ROWS[key]), 2) for key in SETS for c in CELLS}
    MS = {key: sorted({MOF[(key, c)] for c in CELLS}) for key in SETS}
    BM = runjobs(nw, [j for key in SETS for j in KEEP[key]], {'MS': MS})
    for key in SETS:
        for j, r in zip(KEEP[key], ROWS[key]):
            r.update(BM[j])
    print('2차', elapsed())
    mc = lambda key, c: ('M', MOF[(key, c)])
    AG = {(key, c): agg(ROWS[key], c, mc(key, c)) for key in SETS for c in CELLS}
    AG.update({(key, c): agg(ROWS[key], c) for key in SETS for c in (B1, B2)})
    AGM = {(key, c): agg(ROWS[key], mc(key, c)) for key in SETS for c in CELLS}
    # ---------------- 판정
    def beatB1(key, c, strict=False):
        a, b = AG[(key, c)], AG[(key, B1)]
        return a['rB1'] > 1 + 1e-9 and (a['succ'] > b['succ'] + 1e-12 if strict else a['succ'] >= b['succ'] - 1e-12)

    def beatM(key, c):
        return AG[(key, c)]['rM'] > 1 + 1e-9 and AG[(key, c)]['succ'] >= AGM[(key, c)]['succ'] - 1e-12
    J = {}
    for c in CELLS:
        a = AG[('RS', c)]
        J[c] = {'j1': beatB1('RS', c, True), 'j2': beatM('RS', c), 'j3': a['mdd50'] > -0.30 and a['o30'] <= AG[('RS', B1)]['o30'] + 0.10 + 1e-12,
                'j4': all(beatB1(('X', w), c) and beatM(('X', w), c) for w in XS_), 'nb': all(beatB1('RS', x) for x in neighbors(c))}
        J[c]['pass'] = all(J[c].values())
    KN = {'j1': '(1) B1', 'j2': '(2) M', 'j3': '(3) −30%', 'j4': '(4) 하락 빼기', 'nb': '이웃'}
    PASS = sorted([c for c in CELLS if J[c]['pass']], key=lambda c: -AG[('RS', c)]['rB1'])
    RANK = sorted(CELLS, key=lambda c: (-J[c]['pass'], -J[c]['j3'], -AG[('RS', c)]['rB1']))
    best = RANK[0]
    top3 = RANK[:3]
    # ---------------- 참고: 앞 절반으로 고르고 뒤 절반에서 재기
    ia = [i for i, j in enumerate(KEEP['RS']) if STARTS[j[1]][0] <= 2010]
    ib = [i for i, j in enumerate(KEEP['RS']) if STARTS[j[1]][0] >= 2011]
    WF = None
    if ia and ib:
        ra, rb = [ROWS['RS'][i] for i in ia], [ROWS['RS'][i] for i in ib]
        wb = max(CELLS, key=lambda c: agg(ra, c)['rB1'])
        WF = (wb, agg(ra, wb, mc('RS', wb)), agg(rb, wb, mc('RS', wb)), agg(rb, B1), agg(rb, mc('RS', wb)))
    # ---------------- 발동 장부(최선 칸)
    def ledger(key, y, m):
        pid = next(i for i, s in enumerate(STARTS) if s[0] == y and s[1] == m)
        ks = ks_of(key, pid)
        P, ci, f2, kr, close, hy = path_days(ks)
        sg = signals(close, [ks[0]] + [k + 1 for k in ks])
        r, st = run_cell(P, ci, f2, kr, sg, best, log=True)
        pm = {l[2]: l[1] - 1 for l in st['lots']}
        rows = []
        for t, kind, n, w in st['log']:
            d_ = DS[ks[t - 1] + 1]
            rows.append(f"| {d_} | {'1배 → 2배 ' + str(n) + '계단' if kind == 'add' else '2배 전부 → 1배'} | {sg[0][t - 1]*100:.1f}%{f' · 공포탐욕 {sg[3][t - 1]:.0f}' if FGMODE and sg[3][t - 1] is not None else ''} | {w*100:.1f}% | {'' if kind != 'add' else f'{pm[t]*100:.1f}%'} |")
        return r, rows
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    pn = lambda v: '—' if v is None else f"{v*100:.0f}%"
    b, b1, b2, bm = AG[('RS', best)], AG[('RS', B1)], AG[('RS', B2)], AGM[('RS', best)]
    line0 = (f"{'공포탐욕 기반 2배 늘리기가' if FGMODE else '하락 시 단계적 2배 전환이'} 1배 계속 보유보다 {'나음' if PASS else '못함'} — {'' if FGMODE else '고정 혼합(M) '}{'M ' if FGMODE else ''}대비 타이밍 효과 {'있음' if PASS else '없음'}")
    if not PASS:
        nb1 = sum(1 for c in CELLS if J[c]['j1'])
        nm = sum(1 for c in CELLS if J[c]['j2'])
        line0 += f" (채택 칸 없음 · {NC}칸 중 B1 넘은 칸 {nb1} · M 넘은 칸 {nm} · −30% 한도 지킨 칸 {sum(1 for c in CELLS if J[c]['j3'])})"
    nR = len(ROWS['RS'])
    L_ = ['# 76단계 추가. 평소 1배, 공포탐욕이 X 미만이면 2배로 늘리기' if FGMODE else '# 76단계. 평소 1배, 많이 빠지면 2배로 단계적 전환', '', f"**{line0}**", '',
          f"최선 칸({'채택' if PASS else '참고 · 채택 아님'}) **{cname(best)}** · 실제 날짜 시작 {nR}회:", '',
          '| 줄 | ① 평가액 ÷ B1 (÷ M) | 도달 | 원금손실 | 세후 중앙 | ② 낙폭 중앙 · 최악 | −30% 넘은 경로 | ③ 전환한 2배 몫 최저(중앙 · 최악) | ⑤ 평균 2배 비중 · 교체 연 |', '|---|---|---|---|---|---|---|---|---|']

    def row(name, a, rm=None):
        return (f"| {name} | **{a['rB1']:.3f}**" + (f" ({rm:.3f})" if rm is not None else '') + f" | **{pc(a['succ'])}%** | {pc(a['below'])}% | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {pc(a['o30'])}% | "
                f"{pn(a['pain50'])} · {pn(a['painw'])} | {pc(a['w'])}% · {a['tr']:.1f} |")
    L_ += [row('B1 1배 계속 보유', b1), row('후보 ' + cname(best), b, b['rM']), row(cname(mc('RS', best)), bm), row('B2 2배 계속 보유', b2), '',
           f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 엔진 eng_d(부부 ISA 먼저 → 일반계좌 · 세후) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · 체결 = 신호 다음 날 종가 · 기준 NORTH_STAR.md · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
           '판정(미리 정함): (1) ÷B1 중앙 > 1 · 도달 > B1 (2) ÷M 중앙 > 1 · 도달 ≥ M (3) 낙폭 중앙이 −30% 보다 얕고 −30% 넘은 경로 비율 ≤ B1 + 10%p (4) 2008 · 2018 4분기 · 2020 · 2022 를 하나씩 뺀 판 모두 ÷B1 > 1 · ÷M > 1 · 도달 ≥ B1 · M (이웃) 각 축 한 칸 옆 모두 ÷B1 > 1 · 도달 ≥ B1. 닷컴형은 판정에서 빼고 표로만.', '',
           f'## 1. 전체 {NC}칸 (실제 날짜 시작 · ÷B1 큰 순)', '',
           '| 칸 | **① ÷B1** (÷M) | B1 대비 승률 · M 대비 | **도달** (M) | 원금손실 | 세후 중앙 | ② 낙폭 중앙 · 최악 | −30% 넘음 | ③ 2배 몫 최저 중앙 · 최악 | ⑤ 평균 2배 · 교체 연 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for c in [B1, B2] + sorted(CELLS, key=lambda c: -AG[('RS', c)]['rB1']):
        a = AG[('RS', c)]
        if c in (B1, B2):
            L_.append(f"| {cname(c)} | **{a['rB1']:.3f}** | {a['win']*100:.0f}% | **{pc(a['succ'])}** | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {pc(a['o30'])}% | — | {pc(a['w'])}% · {a['tr']:.1f} | |")
            continue
        j = J[c]
        jd = '**채택**' if j['pass'] else '× ' + ' · '.join(KN[k] for k in KN if not j[k])
        L_.append(f"| {cname(c)} | **{a['rB1']:.3f}** ({a['rM']:.3f}) | {a['win']*100:.0f}% · {a['winM']*100:.0f}% | **{pc(a['succ'])}** ({pc(AGM[('RS', c)]['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {pc(a['o30'])}% | "
                  f"{pn(a['pain50'])} · {pn(a['painw'])} | {pc(a['w'])}% · {a['tr']:.1f} | {jd} |")
    L_ += ['', '## 2. 축별 민감도 (그 축 값인 칸들의 평균)', '', '| 축 | 값 | ÷B1 | ÷M | 도달 | 낙폭 중앙 | −30% 넘음 | 평균 2배 비중 |', '|---|---|---|---|---|---|---|---|']
    AX_ = [('시작', sorted({(c[0], c[1]) for c in CELLS}, key=lambda v: (v[0] != 'D', v[1])), lambda c, v: (c[0], c[1]) == v), ('상한', CG, lambda c, v: c[2] == v), ('되돌리기', RG, lambda c, v: c[3] == v)]
    if FGMODE:
        AX_.append(('간격', MG, lambda c, v: c[4] == v))
    for an, vals, f in AX_:
        for v in vals:
            cs = [AG[('RS', c)] for c in CELLS if f(c, v)]
            av = lambda k: sum(x[k] for x in cs) / len(cs)
            vn = (f"고점 대비 −{v[1]}%" if v[0] == 'D' else f"공포탐욕 {v[1]} 미만" if v[0] == 'FG' else '200일선 아래 5일') if an == '시작' else (f"{v}%" if an == '상한' else MN[v] if an == '간격' else RN[v])
            L_.append(f"| {an} | {vn} | {av('rB1'):.3f} | {av('rM'):.3f} | {pc(av('succ'))}% | {av('mdd50')*100:.0f}% | {pc(av('o30'))}% | {pc(av('w'))}% |")
    L_ += ['', '## 3. 상위 3칸과 이웃', '', '| 칸 | ÷B1 (÷M) | 도달 (B1 · M) | 낙폭 중앙 · −30% 넘음 | 판정 |', '|---|---|---|---|---|']
    for c in top3:
        for x, tag in [(c, '**')] + [(n_, '') for n_ in neighbors(c)]:
            a = AG[('RS', x)]
            L_.append(f"| {tag}{'' if tag else '└ 이웃 '}{cname(x)}{tag} | {a['rB1']:.3f} ({a['rM']:.3f}) | {pc(a['succ'])} ({pc(b1['succ'])} · {pc(AGM[('RS', x)]['succ'])}) | {a['mdd50']*100:.0f}% · {pc(a['o30'])}% | {'채택' if J[x]['pass'] else '× ' + ' · '.join(KN[k] for k in KN if not J[x][k])} |")
    L_ += ['', '## 4. 착시 검사 — 하락 하나씩 빼기 (÷B1 · ÷M · 도달 (B1 · M))', '', '| 칸 | ' + ' | '.join(WN[w] + ' 뺌' for w in XS_) + ' |', '|---|' + '---|' * len(XS_)]
    for c in RANK[:8]:
        g = lambda w: f"{AG[(('X', w), c)]['rB1']:.3f} · {AG[(('X', w), c)]['rM']:.3f} · {pc(AG[(('X', w), c)]['succ'])} ({pc(AG[(('X', w), B1)]['succ'])} · {pc(AGM[(('X', w), c)]['succ'])})"
        L_.append(f"| {cname(c)} | " + ' | '.join(g(w) for w in XS_) + ' |')
    L_.append('')
    L_.append('- 뺀 판 경로 수: ' + ' · '.join(f"{WN[w]} {len(ROWS[('X', w)])}" for w in XS_) + ' (그 기간을 건너뛰고 뒤 날짜로 7년을 채움 · 자료가 모자란 늦은 시작은 빠짐)')
    L_ += ['', f"## 5. ④ 폭락 시점별 표 — 최선 칸 {cname(best)} (실제 날짜 시작 {nR}회 각각의 n년 차 첫날부터 그 폭락 경로로 바꿔 넣음)", '',
           '칸마다 도달 · 세전 평가액 중앙 · 낙폭 중앙. M = 그 판에서 후보의 평균 2배 비중과 같은 고정 혼합.', '',
           '| 폭락 | 시작 연차 | B1 | 후보 | M (2배 %) | B2 | 후보 ÷B1 · ÷M | 후보 −30% 넘음 (B1) | 후보 2배 몫 최저 중앙 · 최악 |', '|---|---|---|---|---|---|---|---|---|']
    for w in INS:
        for k in range(1, 8):
            key = ('I', w, k)
            g = lambda a: f"{pc(a['succ'])}% · {eok(a['pre'])} · {a['mdd50']*100:.0f}%"
            a = AG[(key, best)]
            L_.append(f"| {WN[w]} | {k}년 차 | {g(AG[(key, B1)])} | **{g(a)}** | {g(AGM[(key, best)])} ({MOF[(key, best)]*100:.0f}%) | {g(AG[(key, B2)])} | {a['rB1']:.3f} · {a['rM']:.3f} | {pc(a['o30'])}% ({pc(AG[(key, B1)]['o30'])}%) | {pn(a['pain50'])} · {pn(a['painw'])} |")
    L_ += ['', f'### 폭락형마다 {NC}칸 중 B1 · M 을 넘은 칸 수 (7개 연차 평균 ÷B1 > 1 · ÷M > 1)', '', f'| 폭락 | ÷B1 > 1 칸 | ÷M > 1 칸 | {NC}칸 ÷B1 범위 | {NC}칸 ÷M 범위 |', '|---|---|---|---|---|']
    for w in INS:
        r1 = {c: sum(AG[(('I', w, k), c)]['rB1'] for k in range(1, 8)) / 7 for c in CELLS}
        r2 = {c: sum(AG[(('I', w, k), c)]['rM'] for k in range(1, 8)) / 7 for c in CELLS}
        L_.append(f"| {WN[w]} | {sum(1 for v in r1.values() if v > 1)} | {sum(1 for v in r2.values() if v > 1)} | {min(r1.values()):.3f} ~ {max(r1.values()):.3f} | {min(r2.values()):.3f} ~ {max(r2.values()):.3f} |")
    L_ += ['', '## 6. 발동 장부 — 최선 칸 (전환한 2배 몫 최저 = 전환 날 원화 2배 상품 값 대비 그 뒤 되돌림 또는 7년 끝까지 최저)', '']
    for key, y, m, tt in (('RS', 2007, 1, '실제 2007-01 시작(2008 포함)'), ('RS', 2019, 1, '실제 2019-01 시작(2020 · 2022 포함)'), (('I', 'DOT', 2), 2012, 1, '닷컴형 2년 차 끼움(바탕 2012-01 시작)')):
        try:
            r, rows = ledger(key, y, m)
        except StopIteration:
            continue
        L_ += [f"**{tt}** — 세후 {eok(r[0])} · 낙폭 {r[1]*100:.0f}% · 평균 2배 비중 {pc(r[4])}%", '', '| 체결 날 | 한 일 | 신호 날 나스닥 고점 대비 | 뒤 2배 비중 | 전환한 2배 몫 최저 |', '|---|---|---|---|---|'] + (rows or ['| (발동 없음) | | | | |']) + ['']
    L_ += ['## 7. 참고', '']
    if WF:
        wb, wa, wo, wb1, wm = WF
        L_.append(f"- 워크포워드(참고): 2003 ~ 2010 시작에서 ÷B1 이 가장 큰 칸 = {cname(wb)}(÷B1 {wa['rB1']:.3f}) → 2011 ~ 시작에 적용: ÷B1 {wo['rB1']:.3f} · ÷M {wo['rM']:.3f} · 도달 {pc(wo['succ'])}% (B1 {pc(wb1['succ'])}% · M {pc(wm['succ'])}%). 창이 겹쳐 독립 아님.")
    for e in ('E1', 'E0'):
        a = AG[(e, best)]
        L_.append(f"- 부트스트랩 {e} {len(ROWS[e])}경로(참고 · 블록 252): 최선 칸 ÷B1 {a['rB1']:.3f} · ÷M {a['rM']:.3f} · 도달 {pc(a['succ'])}% (B1 {pc(AG[(e, B1)]['succ'])}% · M {pc(AGM[(e, best)]['succ'])}% · B2 {pc(AG[(e, B2)]['succ'])}%) · 낙폭 중앙 {a['mdd50']*100:.0f}% (B1 {AG[(e, B1)]['mdd50']*100:.0f}% · B2 {AG[(e, B2)]['mdd50']*100:.0f}%) · −30% 넘음 {pc(a['o30'])}% (B1 {pc(AG[(e, B1)]['o30'])}%) · {NC}칸 중 ÷B1 > 1 {sum(1 for c in CELLS if AG[(e, c)]['rB1'] > 1)} · ÷M > 1 {sum(1 for c in CELLS if AG[(e, c)]['rM'] > 1)}")
    L_ += ['', '## 상품 재구성 방법', '',
           f"- 1배(ISA 133690 식 · 일반 QQQM 식): QQQ 수정종가 일간 수익 + 연 {GROSS*100:.1f}% − 보수 연 {FEE[1]*100:.2f}% · 달러로 들고 그날 환율로 원화 평가(환노출).",
           f"- 일반계좌 2배(QLD 식): 2 × (QQQ 일간 수익 + 연 {GROSS*100:.1f}%) − (미국 단기금리 + 0.6%) ÷ 252 − 보수 연 {FEE[2]*100:.2f}%.",
           '- ISA 2배(418660 식): 하루 원화 수익 (1 + QQQ 수익) × (1 + 환율 변화) − 1 의 2배 − 같은 조달 · 보수(58단계 식 · 환율도 2배로 받음). 상장 전 기간도 같은 식.',
           '- 나스닥100 고점 · 200일선 = 경로 위 QQQ 종가(배당 뺀 가격).', '',
           '## 제가 정한 것', '',
           '1. 고점 = 경로 처음(적립 시작 252거래일 전)부터 그날까지 최고 종가. 실제 2003 ~ 2014 시작은 2000년 고점을 모르는 셈(59단계에서 2000 고점 기준이면 12년 내내 2배가 되는 문제를 봄).',
           '2. 계단은 한 하락 안에서 한 번씩 · 새 고점에서 다시 장전. r2 로 되돌린 뒤엔 그 계단 위로 올라왔다가 다시 내려와야 발동. 적립 첫날 이미 계단 아래면 그만큼 한꺼번에(예: −25% 에서 시작 · D=20 → 10%).',
           '3. 200일선형 "매월" = 21거래일마다. 200일선 위로 올라오면 멈추고 다음에 다시 아래 5일째부터.',
           '4. 전환 5% = 그날 전체 평가액(두 계좌 합)의 5% · 상한은 그날 2배 비중 기준(오른 뒤 상한을 넘어도 r0 는 안 줄임). ISA 1배를 먼저 바꾸고 모자라면 일반계좌 1배(이익에 22% · 연 250만 공제 · 다음 해 5월). 팔기 · 사기 각 0.05%.',
           '5. M: 계좌마다 2배 m% · 새 돈도 m% · 해가 바뀌는 첫 거래일에 맞춤(일반계좌는 세금 반영). m = 그 판(실제 시작 · 뺀 판 · 끼움 판 각각)에서 후보의 평균 2배 비중을 1%p 로 반올림.',
           '6. 폭락 끼워 넣기 = 실제 날짜 시작 경로의 n년 차 첫날부터 폭락 기간 길이만큼을 폭락 날들로 바꿈(뒤는 원래 경로 그대로 · 7년을 넘는 부분은 잘림 · 닷컴형 6 ~ 7년 차는 앞부분만). 2008형 2007-10 ~ 2009-03 · 2022형 2021-11 ~ 2022-12 · 코로나형 2020-02 ~ 03 · 닷컴형 2000-03 ~ 2002-10.',
           f"7. 실제 날짜 시작 = 2003-01 ~ {STARTS[-1][0]}-{STARTS[-1][1]:02d} 매월 첫 거래일(자료 끝 {DS[-1]} 까지 7년이 차는 시작만 · {len(STARTS)}회). 적립 일정 · 세금 달력은 2027 ~ 2033 그대로.",
           *(['9. (추가) 공포탐욕 = 2011-01-03 ~ 실제 CNN · 그 전 73단계 재구성(s73h · 구성요소 과거 분위 평균 · 실제 CNN 과 5 미만 날이 다 맞지는 않음). 신호 날 값이 X 미만이면 다음 날 종가에 5%. "2주마다" = X 미만이 이어진 1 · 11 · 21 … 번째 날(10거래일 간격 · 끊기면 다시 1번째). 그 밖의 규칙은 위와 같음.'] if FGMODE else []),
           '8. 최선 칸 = 채택 칸 중 ÷B1 최대 · 없으면 (3) −30% 한도를 지킨 칸 중 ÷B1 최대 · 그것도 없으면 ÷B1 최대.', '', '## 시험', '']
    for t in TEST:
        L_.append(f"- {t['what']}: {t['got']} (기대 {t['exp']}) {'O' if t['ok'] else 'X'}")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / (f"STAGE76_sample{'_fg' if FGMODE else ''}.md" if SAMPLE else f'STAGE76_{OUT}.md'), L_)
    if not SAMPLE:
        sk = lambda key: key if isinstance(key, str) else '_'.join(str(x) for x in key)
        _json.dump({'line0': line0, 'best': cname(best), 'pass': [cname(c) for c in PASS],
                    'agg': {f"{sk(key)}|{cname(c)}": v for (key, c), v in AG.items()}, 'aggM': {f"{sk(key)}|{cname(c)}": dict(v, m=MOF[(key, c)]) for (key, c), v in AGM.items()},
                    'judge': {cname(c): v for c, v in J.items()}}, open(BASE_DIR / f'STAGE76_{OUT}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line0, '|', cname(best))
    print('끝', elapsed())
