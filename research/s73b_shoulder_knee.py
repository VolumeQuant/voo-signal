# -*- coding: utf-8 -*-
"""73단계(재설계) [3] 실행 가능한 룰 비교 · [4] 착시 검사 — 같은 엔진 · 같은 적립(부부 ISA · eng_d · 세후 · 현금 이자 포함). 연구만 · 실제 룰 변경 없음.
R0 계속 보유 · R1 지금 룰 · R2 어깨(머리 −a%) · 무릎(발목 +b%) · R3 매도 = 지금 룰 켜짐과 어깨 중 먼저 · 재매수 = 무릎 · R4 매도 = 어깨 · 재매수 = 지금 룰 조건
R5 어깨에서 절반 → 지금 룰 켜지면 나머지 → 무릎에서 전부 · R6 200일선 단순 교차 k일.
실험: E0 · E1 · E1 2008 뺌 · E1 2022 뺌 · E1 + 닷컴(2000-03 ~ 2003-03 경로) 한 번 끼워 넣기 · 워크포워드(2011 ~) · 실제 날짜 시작 무작위 150회.
사용: py -3.11 -B s73b_shoulder_knee.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s73_partial_derisk import (eng_fx, ED, base_arrays, shiftf, share_ratio, DSX, NDXX, HYX, C2RX, CASHX, AX, NX, spells_real, simulate)
from s72_framework_check import *

S_MA, B_MA = CUR7['S'], CUR7['B']
YW = (E33 - K0) / 252
AG = [25, 30, 35, 40]
BG = [5, 10, 15, 20, 25, 30]
KG = [1, 3, 5, 10, 15]
I03 = bisect_left(DS, D(2003, 1, 1))
JDOT = bisect_left(DS, D(2000, 3, 10))
WIN08 = (D(2007, 10, 1), D(2009, 6, 30))
WIN22 = (D(2021, 11, 1), D(2022, 12, 31))


def cells_all():
    """사용자 최종 지시(같은 날 3차): R0 · R1 · R2(a 30 · 35 × b 10 ~ 25 + 이웃 확인용 a 25 · 40 · b 5 · 30) · R6 k. R3 ~ R5 는 빠짐."""
    return [('R0',), ('R1',)] + [('R6', k) for k in KG] + [('R2', a, b) for a in AG for b in BG]


# ================================================================ 결정(t 종가에 정한 2배 상품 비중)
def decide(A, c):
    close, rule, ma200, h = A['close'], A['rule'], A['ma200'], A['h']
    T_ = len(close)
    m = c[0]
    if m == 'R0':
        return [1.0] * T_, []
    if m == 'R1':
        return [0.0 if r else 1.0 for r in rule], []
    if m == 'R6':
        k = c[1]
        out, f, bl, ab = [], 1.0, 0, 0
        for t in range(T_):
            below = ma200[t] is not None and close[t] < ma200[t]
            bl = bl + 1 if below else 0
            ab = 0 if (below or ma200[t] is None) else ab + 1
            if f == 1.0 and bl >= k:
                f = 0.0
            elif f == 0.0 and ab >= k:
                f = 1.0
            out.append(f)
        return out, []
    a = c[1]
    b = c[2] if len(c) > 2 else None
    out, f, head, ankle, ab = [], 1.0, close[0], None, 0
    shead, kb, dcs = None, None, []                   # 매도 직전 머리 · 마지막 무릎 매수 날 · 반짝 반등 [(무릎 매수, 다시 판 날)]
    for t in range(T_):
        onset = rule[t] and (t == 0 or not rule[t - 1])
        if f == 1.0:
            head = max(head, close[t])
            cut = None
            if close[t] <= head * (1 - a / 100) + 1e-12:
                cut = 0.5 if m == 'R5' else 0.0
            if m in ('R3', 'R5') and onset:
                cut = 0.0
            if cut is not None:
                if kb is not None and close[t] < shead:
                    dcs.append((kb, t))
                kb = None
                f, ankle, shead, ab = cut, close[t], head, 0
        elif f == 0.5:
            ankle = min(ankle, close[t])
            if onset or rule[t]:
                f = 0.0
            elif close[t] >= ankle * (1 + b / 100) - 1e-12:
                f, head, kb = 1.0, close[t], t
        else:
            ankle = min(ankle, close[t])
            if m == 'R4':
                ab = ab + 1 if (ma200[t] is not None and close[t] > ma200[t]) else 0
                if ab >= B_MA and not h[t]:
                    f, head = 1.0, close[t]
            elif close[t] >= ankle * (1 + b / 100) - 1e-12:
                f, head, kb = 1.0, close[t], t
        if kb is not None and f == 1.0 and close[t] >= shead:
            kb = None                                  # 이전 머리 회복 → 반짝 반등 아님
        out.append(f)
    return out, dcs


# ================================================================ 경로 · 엔진
def path_js(js):
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    return [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)], ci, f2, kr, close, hy


def path_days(ks):
    """make_path3 와 같은 식을 날 목록(수익 날 색인 k)으로 — 블록 대신 아무 날 순서나 이어 붙일 수 있게(닷컴 끼워 넣기 · 실제 날짜 이은 경로)."""
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = PI_Q
    adj, close, hy, rt, ck, f1, f2 = [1.0], [c0], [h0], [RATE[0]], [CDP[0]], [1.0], [1.0]
    for k in ks[:NP - 1]:
        adj.append(adj[-1] * (1 + ra[k]))
        close.append(close[-1] * (1 + ri[k]))
        hy.append(max(hy[-1] + dh[k], HY_FLOOR))
        f1.append(f1[-1] * (1 + RFX[k]))
        f2.append(f2[-1] * (1 + RFX[k] - MU))
        rt.append(rr[k])
        ck.append(cr[k])
    a1, a2 = f1[K0], f2[K0]
    f1 = [x / a1 * FX_NOW for x in f1]
    f2 = [x / a2 * FX_NOW for x in f2]
    kr = [ED.KRP[0]] + [ED.KRC[k] for k in ks[:NP - 1]]
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    return [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)], ci, f2, kr, close, hy


def flat(js):
    return [k for j in js for k in range(j, j + BLOCK)]


DOTLEN = 756                                           # 2000-03-10 부터 756 거래일(2003-03 · 바닥 2002-10 포함)


def run_g(P, ci, f2, kr, hs):
    kc = ED.krw_cash(kr, f2)
    x = eng_fx(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, track=True,
               CAB=[kc, kc, None, None], ACC=ED.acc_resolve(ED.ACC_DEFAULT, YRB, K0))
    return x['at'], x['mdd'], x['pre']


def pool_ex(lo_day, wins, tag):
    n = len(PI_Q[0])
    nblk = (NP + BLOCK - 1) // BLOCK + 1
    bad = [(bisect_left(DS, a), bisect_right(DS, b) - 1) for a, b in wins]
    starts = [j for j in range(lo_day, n - BLOCK + 1) if all(j + BLOCK <= ia - 1 or j >= ib for ia, ib in bad)]
    rng = random.Random(SEED + 7300 + tag)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


_POOL = {}


def get_js(e, pid):
    if e not in _POOL:
        if e in ('E0', 'E1'):
            _POOL[e] = p61(e)
        elif e == 'X08':
            _POOL[e] = pool_ex(I03 - 1, [WIN08], 8)
        elif e == 'X22':
            _POOL[e] = pool_ex(I03 - 1, [WIN22], 22)
        elif e == 'DOT':
            _POOL[e] = p61('E1')
        elif e == 'W':
            _POOL[e] = pool_oos('W')
    js = list(_POOL[e][pid])
    if e != 'DOT':
        return js
    ks = flat(js)
    p0 = random.Random(SEED + 7333 + pid).randint(K0, E33 - DOTLEN)     # 7년 창 안 아무 날(경로 날 p0 + 1 부터 닷컴)
    ks[p0:p0 + DOTLEN] = list(range(JDOT, JDOT + DOTLEN))
    return ks


G = {}


def init_worker(g):
    G.update(g)


def eval_cells(P, ci, f2, kr, A, cells, dec_of):
    out, cache = {}, {}
    for c in cells:
        f, dcs = dec_of(c)
        hs = shiftf(f)
        hk = tuple(hs)
        if hk not in cache:
            cache[hk] = run_g(P, ci, f2, kr, hs)
        at, mdd, pre = cache[hk]
        w = hs[K0:E33 + 1]
        tr = sum(1 for x, y in zip(w, w[1:]) if x != y) / YW
        dw = [(x, y) for x, y in dcs if K0 <= x <= E33]
        dl = sum(P[3][min(y + 1, NP - 1)] / P[3][min(x + 1, NP - 1)] - 1 for x, y in dw)
        out[c] = (at, mdd, pre, tr, len(dw), dl, share_ratio(hs, P[3], K0, E33))
    return out


def task(arg):
    e, pid = arg
    x = get_js(e, pid)
    P, ci, f2, kr, close, hy = path_days(x) if e == 'DOT' else path_js(x)
    A = base_arrays(close, hy)
    return (e, pid), eval_cells(P, ci, f2, kr, A, G['CELLS'], lambda c: decide(A, c))


def task_rs(arg):
    e, i, s = arg
    P, ci, f2, kr, close, hy = path_days(list(range(s, s + NP - 1)))
    A = base_arrays(close, hy)
    return (e, i), eval_cells(P, ci, f2, kr, A, G['CELLS'], lambda c: decide(A, c))


def task_w(arg):
    e, pid = arg
    js = get_js('W', pid)
    P, ci, f2, kr, close, hy = path_js(js)
    ix = path_idx(js, BLOCK)
    return (e, pid), eval_cells(P, ci, f2, kr, None, list(G['OOS']), lambda k: ([G['OOS'][k][i] for i in ix], []))


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def agg(BR, e, keys, c, r0, r1):
    rs = [BR[(e, i)] for i in keys]
    z = [x[c] for x in rs]
    sh = [x[c][2] / x[r0][2] for x in rs]
    return {'succ': sum(1 for v in z if v[0] >= NEED35) / len(z), 'below': sum(1 for v in z if v[0] < PRIN) / len(z), 'med': q([v[0] for v in z], .5),
            'mdd50': q([v[1] for v in z], .5), 'mddw': min(v[1] for v in z), 'sh50': q(sh, .5), 'win1': sum(1 for x in rs if x[c][2] > x[r1][2] + 1e-9) / len(z),
            'tr': sum(v[3] for v in z) / len(z), 'dc': sum(v[4] for v in z) / len(z) / YW, 'dcl': sum(v[5] for v in z) / max(1, sum(v[4] for v in z)),
            'px50': q([v[6] for v in z], .5)}


# ================================================================ 실제 날짜: 구간표 · 워크포워드
EPIS = [('2026', D(2026, 1, 1), DSX[-1]), ('2022', D(2021, 11, 1), D(2023, 12, 31)), ('2020', D(2020, 2, 1), D(2020, 12, 31)),
        ('2018 4분기', D(2018, 9, 1), D(2019, 6, 30)), ('2015~16', D(2015, 7, 1), D(2016, 12, 31)), ('2011', D(2011, 5, 1), D(2012, 3, 31)),
        ('2008 (E0)', D(2007, 10, 1), D(2009, 12, 31)), ('2000~02 (E0)', D(2000, 3, 1), D(2003, 6, 30))]


def real_spells(f):
    """방어 구간마다: 매도 결정 날 머리 대비 % · 다시 산 날 발목 대비 % · 주수 배율(2배 · 가격만)."""
    sp = spells_real(f)
    out = []
    last_full = 0
    for s in sp:
        t0 = s['t0'] - 1                                   # 결정 날
        head = max(NDXX[last_full:t0 + 1])
        t1 = s['t1'] - 1 if s['t1'] is not None else None
        ank = min(NDXX[t0:(t1 if t1 is not None else NX - 1) + 1])
        out.append({'d0': DSX[t0], 'd1': DSX[t1] if t1 is not None else None, 'sell': NDXX[t0] / head - 1,
                    'buy': (NDXX[t1] / ank - 1) if t1 is not None else None, 'buyh': (NDXX[t1] / head - 1) if t1 is not None else None,
                    'mult': s['mult'], 'minf': s['minf']})
        last_full = s['t1'] if s['t1'] is not None else NX - 1
    return out


def real_equity(f):
    eq, _ = simulate(DSX, C2RX, f, COST, CASHX)
    return eq


def wf(cells):
    cutsY = list(range(2010, 2026))
    ci_ = {y: bisect_right(DSX, D(y, 12, 31)) - 1 for y in cutsY}
    dec = {c: decide(AX, c)[0] for c in cells}
    eq = {c: real_equity(dec[c]) for c in cells}
    fams = {'R2': [c for c in cells if c[0] == 'R2'], 'R6': [c for c in cells if c[0] == 'R6']}
    OOS = {('fixed_R0',): dec[('R0',)], ('fixed_R1',): dec[('R1',)]}
    PICK = {}
    for fam, fc in fams.items():
        o = list(dec[('R1',)])
        PICK[fam] = {}
        for y in cutsY:
            best = max(fc, key=lambda c: eq[c][ci_[y]])
            PICK[fam][y + 1] = best
            i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
            o[i0:i1 + 1] = dec[best][i0:i1 + 1]
        OOS[('wf_' + fam,)] = o
    return OOS, PICK


def cname(c):
    m = c[0]
    if m == 'R0':
        return 'R0 계속 보유'
    if m == 'R1':
        return 'R1 지금 룰'
    if m == 'R6':
        return f"R6 200일선 교차 {c[1]}일"
    if m == 'R4':
        return f"R4 어깨 −{c[1]}% · 재매수 지금 룰 조건"
    nm = {'R2': 'R2 어깨·무릎', 'R3': 'R3 지금 룰|어깨 → 무릎', 'R5': 'R5 단계(절반 → 지금 룰 → 무릎)'}[m]
    return f"{nm} a{c[1]} b{c[2]}"


def neighbors(c, cells):
    if c[0] in ('R2', 'R3', 'R5'):
        out = [(c[0], c[1] + da, c[2] + db) for da in (-5, 0, 5) for db in (-5, 0, 5) if (da, db) != (0, 0)]
    elif c[0] == 'R4':
        out = [('R4', c[1] + d) for d in (-5, 5)]
    elif c[0] == 'R6':
        i = KG.index(c[1])
        out = [('R6', KG[j]) for j in (i - 1, i + 1) if 0 <= j < len(KG)]
    else:
        out = []
    return [x for x in out if x in cells]


def ma_cross(i0, i1):
    ma = AX['ma200']
    n_ = 0
    for t in range(max(i0, 1), i1 + 1):
        if ma[t] is None or ma[t - 1] is None:
            continue
        if (NDXX[t] < ma[t]) != (NDXX[t - 1] < ma[t - 1]):
            n_ += 1
    return n_


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    CELLS = cells_all()
    R0, R1 = ('R0',), ('R1',)
    REG = [c for c in CELLS if c[0] == 'R2' and c[1] in (30, 35) and 10 <= c[2] <= 25]
    print('칸', len(CELLS), elapsed())
    # 시험: 날 목록 경로 = 블록 경로
    js0 = get_js('E1', 0)
    a_ = path_js(js0)
    b_ = path_days(flat(js0))
    TEST = [{'what': '날 목록 경로 = 블록 경로(E1 경로 0 · 2배 가격 · 지수 · HY · 원화 금리)', 'got': max(abs(x - y) for u, v in ((a_[0][3], b_[0][3]), (a_[4], b_[4]), (a_[5], b_[5]), (a_[3], b_[3])) for x, y in zip(u, v)), 'exp': 0.0, 'tol': 1e-9},
            {'what': 'R1 결정 = 지금 룰 다리(실제 날짜 1999-04 ~ 2026-12-02)', 'got': float(sum(1 for x, r in zip(decide(AX, R1)[0], AX['rule']) if x != (0.0 if r else 1.0))), 'exp': 0.0, 'tol': 0},
            {'what': '손 예시 R6 k 1: 종가 100 · 90(200일선 95 아래) · 96(위) → 1 0 1', 'got': ''.join(str(int(x)) for x in decide({'close': [100, 90, 96], 'rule': [False] * 3, 'ma200': [95, 95, 95], 'h': [False] * 3}, ('R6', 1))[0]), 'exp': '101', 'tol': 0},
            {'what': '손 예시 R2 a 20 b 20: 100 → 80(머리 −20%) 매도 · 70 발목 · 84(+20%) 재매수', 'got': ''.join(str(int(x)) for x in decide({'close': [100, 80, 70, 84, 90], 'rule': [False] * 5, 'ma200': [None] * 5, 'h': [False] * 5}, ('R2', 20, 20))[0]), 'exp': '10011', 'tol': 0}]
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', [(t['what'][:16], t['ok']) for t in TEST])
    EXP = ['E1', 'E0', 'X08', 'X22', 'DOT']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': CELLS})
    print('부트스트랩', elapsed())
    AGR = {(e, c): agg(BR, e, range(NB), c, R0, R1) for e in EXP for c in CELLS}
    NPOS = len({random.Random(SEED + 7333 + pid).randint(K0, E33 - DOTLEN) for pid in range(NB)})
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BRS = runjobs(nw, task_rs, rsj, {'CELLS': CELLS})
    for e in ('RS1', 'RS0'):
        for c in CELLS:
            AGR[(e, c)] = agg(BRS, e, range(NRS), c, R0, R1)
    print('무작위 시작', elapsed())
    OOS, PICK = wf(CELLS)
    BW = runjobs(nw, task_w, [('W', i) for i in range(NB)], {'OOS': OOS})
    AGW = {k: agg(BW, 'W', range(NB), k, ('fixed_R0',), ('fixed_R1',)) for k in OOS}
    print('워크포워드', elapsed())

    # ---------------------------------------------------------------- 판정
    def ok_main(c, e='E1'):
        a, b = AGR[(e, c)], AGR[(e, R1)]
        return a['sh50'] > b['sh50'] + 1e-12 and a['succ'] >= b['succ'] - 0.01 - 1e-12
    J = {}
    for c in CELLS:
        if c in (R0, R1):
            continue
        nb_ = neighbors(c, CELLS)
        wk = ('wf_' + c[0],)
        J[c] = {'a': AGR[('E1', c)]['sh50'] > AGR[('E1', R1)]['sh50'] + 1e-12, 'b': AGR[('E1', c)]['succ'] >= AGR[('E1', R1)]['succ'] - 0.01 - 1e-12,
                'dot': AGR[('DOT', c)]['below'] <= AGR[('DOT', R1)]['below'] + 0.02 + 1e-12,
                'nb': bool(nb_) and all(ok_main(x) for x in nb_), 'x08': ok_main(c, 'X08'), 'x22': ok_main(c, 'X22'),
                'wf': AGW[wk]['sh50'] > AGW[('fixed_R1',)]['sh50'] + 1e-12 and AGW[wk]['succ'] >= AGW[('fixed_R1',)]['succ'] - 0.01 - 1e-12,
                'rs': AGR[('RS1', c)]['win1'] >= 0.5 - 1e-12}
        J[c]['pass'] = all(J[c][k] for k in ('a', 'b', 'dot', 'nb', 'x08', 'x22', 'wf', 'rs'))
    PASS = sorted([c for c in J if J[c]['pass'] and (c[0] == 'R6' or c in REG)], key=lambda c: -AGR[('E1', c)]['sh50'])
    best2 = max(REG, key=lambda c: AGR[('E1', c)]['sh50'])
    SHOWR = list(dict.fromkeys([R1, ('R6', 15), ('R6', 1), best2] + PASS[:2]))
    RSP = {c: real_spells(decide(AX, c)[0]) for c in SHOWR}
    # ---------------------------------------------------------------- 맨 앞 세 줄
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    b1, b0 = AGR[('E1', R1)], AGR[('E1', R0)]
    ds_, db_ = b1['succ'] - b0['succ'], b1['below'] - b0['below']
    if ds_ < 0 and db_ > 0:
        v1 = '지금 룰이 계속 보유보다 못함'
    elif ds_ >= 0 and db_ <= 0:
        v1 = '지금 룰이 계속 보유보다 나음'
    else:
        v1 = '지금 룰 대 계속 보유 = 섞임(' + ('도달은 낮고 원금손실은 낮음' if ds_ < 0 else '도달은 높고 원금손실도 높음') + ')'
    line1 = f"{v1} — E1: R0 도달 {pc(b0['succ'])}% · 원금손실 {pc(b0['below'])}% / R1 도달 {pc(b1['succ'])}% · 원금손실 {pc(b1['below'])}% · R1 주수 {b1['sh50']:.2f}배(R0 = 1)"
    line2 = ('지금 룰보다 나은 매매 방식 있음 — ' + ', '.join(cname(c) for c in PASS[:3])) if PASS else '지금 룰보다 나은 매매 방식 없음'
    L_ = ['# 73단계 [3] 무릎·어깨 / 200일선 단순 교차 / 계속 보유 정면 비교 · [4] 착시 검사', '', f"1) **{line1}**  ", f"2) **{line2}**  ", '3) 분위기 조절 투입 → `STAGE73_dca_mood.md` ([6] · 다음 단계)', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 같은 시드 · 엔진 = eng_d(부부 ISA · 2026-12 가입 · 방어 현금 이자: ISA 원화 · 일반 달러) · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 연구만 · 실제 룰 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
          '① 주수 = 2033 말 세전 평가액 ÷ 같은 경로 R0 세전 평가액의 중앙값(같은 날 같은 돈 · 끝 가격이 같으니 주수 비 · 방어 현금 이자 포함). R1 대비 승률 = 경로 중 R1 보다 많이 모은 비율.', '',
          '판정(사용자 사전 기준): ① > R1 · 도달 R1 −1%p 이내 · 닷컴 끼움 원금손실 R1 + 2%p 이내(제가 정한 "뚜렷이") · 이웃 모두 ①② · 2008 뺀 판 · 2022 뺀 판 ①② · 워크포워드 ①② · 실제 날짜 시작 150회 R1 대비 주수 승률 50% 이상.', '',
          '## [3] 비교표 (E1 · 괄호 E0)', '',
          '| 줄 | **① 주수 ÷ R0** (E0) | R1 대비 주수 승률 | **도달** (E0) | 원금손실 (E0) | 세후 중앙 | 낙폭 중앙 · 최악 | 매매 연 | 반짝 반등 매수 연 · 평균 손실 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|']

    def row(c):
        a, z = AGR[('E1', c)], AGR[('E0', c)]
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join({'a': '①', 'b': '②', 'dot': '닷컴', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'wf': 'WF', 'rs': '150회'}[k] for k in ('a', 'b', 'dot', 'nb', 'x08', 'x22', 'wf', 'rs') if not j[k]))
        return (f"| {cname(c)} | **{a['sh50']:.2f}** ({z['sh50']:.2f}) | {a['win1']*100:.0f}% | **{pc(a['succ'])}** ({pc(z['succ'])}) | {pc(a['below'])} ({pc(z['below'])}) | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {a['tr']:.1f} | "
                f"{a['dc']:.2f} · {a['dcl']*100:+.0f}% | {jd} |")
    for c in [R0, R1] + [c for c in CELLS if c[0] == 'R6'] + REG:
        L_.append(row(c))
    r15 = AGR[('E1', ('R6', 15))]
    L_ += ['', f"회사채(HY) 다리의 기여 = R1 − R6 15일(R1 에서 HY 를 뺀 것): E1 주수 {b1['sh50'] - r15['sh50']:+.2f} · 도달 {(b1['succ'] - r15['succ'])*100:+.1f}%p · 원금손실 {(b1['below'] - r15['below'])*100:+.1f}%p · 낙폭 중앙 {(b1['mdd50'] - r15['mdd50'])*100:+.1f}%p "
           f"· 닷컴 끼움 원금손실 {(AGR[('DOT', R1)]['below'] - AGR[('DOT', ('R6', 15))]['below'])*100:+.1f}%p", '',
           f"### R2 어깨·무릎 — ① 주수 ÷ R0 지도 (E1 · R1 = {b1['sh50']:.2f} · 굵게 = R1 보다 큼 · a30 ~ 35 × b10 ~ 25 가 본 칸, 바깥은 이웃 확인용)", '',
           '| a \\ b | ' + ' | '.join(f"{b}%" for b in BG) + ' |', '|---|' + '---|' * len(BG)]
    for a in AG:
        L_.append(f"| {a}% | " + ' | '.join((lambda v: f"**{v:.2f}**" if v > b1['sh50'] else f"{v:.2f}")(AGR[('E1', ('R2', a, b))]['sh50']) for b in BG) + ' |')
    # 닷컴
    L_ += ['', f"## 닷컴형 폭락 보험 (E1 경로 7년 창 안 무작위 날에 2000-03-10 부터 756거래일 실제 경로를 한 번 끼워 넣음 · 끼운 위치 {NPOS}곳)", '',
           '| 줄 | 끼움 도달 · 원금손실 · 세후 중앙 | 안 끼운 E1 도달 · 원금손실 | ① 주수 ÷ R0(끼움) | 낙폭 중앙 · 최악(끼움) |', '|---|---|---|---|---|']
    for c in [R0, R1] + [c for c in CELLS if c[0] == 'R6'] + REG:
        d, a = AGR[('DOT', c)], AGR[('E1', c)]
        L_.append(f"| {cname(c)} | {pc(d['succ'])}% · {pc(d['below'])}% · {eok(d['med'])} | {pc(a['succ'])}% · {pc(a['below'])}% | {d['sh50']:.2f} | {d['mdd50']*100:.0f}% · {d['mddw']*100:.0f}% |")
    # [4]
    L_ += ['', '## [4] 착시 검사', '',
           '| 줄 | E1 ① · 도달 | 2008 뺀 판 ① · 도달 (R1) | 2022 뺀 판 ① · 도달 (R1) | 시작 150회: R1 대비 주수 승률 E1 · E0 | 시작 150회 도달(E1): 이 줄 · R1 | 이웃 |', '|---|---|---|---|---|---|---|']
    for c in [c for c in CELLS if c[0] == 'R6'] + REG:
        a, x8, x2 = AGR[('E1', c)], AGR[('X08', c)], AGR[('X22', c)]
        L_.append(f"| {cname(c)} | {a['sh50']:.2f} · {pc(a['succ'])} | {x8['sh50']:.2f} · {pc(x8['succ'])} ({AGR[('X08', R1)]['sh50']:.2f} · {pc(AGR[('X08', R1)]['succ'])}) | {x2['sh50']:.2f} · {pc(x2['succ'])} ({AGR[('X22', R1)]['sh50']:.2f} · {pc(AGR[('X22', R1)]['succ'])}) | "
                  f"{AGR[('RS1', c)]['win1']*100:.0f}% · {AGR[('RS0', c)]['win1']*100:.0f}% | {pc(AGR[('RS1', c)]['succ'])} · {pc(AGR[('RS1', R1)]['succ'])} | {'O' if J[c]['nb'] else 'X'} |")
    L_ += ['', f"참고 R0 시작 150회(E1): R1 대비 주수 승률 {AGR[('RS1', R0)]['win1']*100:.0f}% · 도달 {pc(AGR[('RS1', R0)]['succ'])}% (R1 {pc(AGR[('RS1', R1)]['succ'])}%) · 원금손실 {pc(AGR[('RS1', R0)]['below'])}% (R1 {pc(AGR[('RS1', R1)]['below'])}%)", '',
           '### 워크포워드 (해마다 말에 1999-04 ~ 그해 말 실제 날짜 2배 계좌 누적(현금 이자 포함)이 가장 큰 칸을 골라 다음 1년 적용 · 2011-01 ~ 블록 부트스트랩)', '',
           '| 줄 | ① 주수 ÷ R0 | 도달 | 원금손실 | 낙폭 중앙 |', '|---|---|---|---|---|']
    for k, v in AGW.items():
        L_.append(f"| {k[0]} | {v['sh50']:.2f} | {pc(v['succ'])} | {pc(v['below'])} | {v['mdd50']*100:.0f}% |")
    L_ += ['']
    for fam, pk in PICK.items():
        prev, xs = None, []
        for y, c in pk.items():
            if c != prev:
                xs.append(f"{y} {cname(c)}")
                prev = c
        L_.append(f"- {fam}: " + ' → '.join(xs))
    # 구간표
    L_ += ['', '## 구간표 (실제 날짜 · 매도 = 머리(직전 전부 매수 뒤 최고) 대비 · 재매수 = 머리 대비(발목 대비) · 주수 배율 = 2배 가격만)', '']
    for nm, a, b in EPIS:
        i0, i1 = bisect_left(DSX, a), bisect_right(DSX, b) - 1
        L_ += [f"### {nm} ({a} ~ {min(b, DSX[-1])} · 200일선 위아래 교차 {ma_cross(i0, i1)}번)", '']
        for c in RSP:
            xs = [s for s in RSP[c] if a <= s['d0'] <= b]
            if not xs:
                L_.append(f"- {cname(c)}: 매도 없음 (배율 1.00)")
                continue
            m_ = 1.0
            for s in xs:
                m_ *= s['mult']
            L_.append(f"- {cname(c)}: " + ' · '.join(f"{s['d0']} 머리 {s['sell']*100:.0f}%에서 {'절반 ' if s['minf'] == 0.5 else ''}매도 → " + (f"{s['d1']} 머리 {s['buyh']*100:+.0f}%(발목 +{s['buy']*100:.0f}%)에서 재매수" if s['d1'] else '아직 방어 중') + f" ({s['mult']:.2f})" for s in xs) + f" → **{m_:.2f}**")
        L_.append('')
    L_ += ['## 제가 정한 것', '',
           '1. ① = 2033 말 세전 평가액 비(같은 경로 R0 대비 · 두 계좌 합 · 방어 현금 이자 포함 · 세금 전). 끝에 방어 중이면 현금을 그날 가격 주수로 본 것과 같음.',
           '2. R2 머리 = 마지막 매수 뒤 나스닥100 종가 최고 · 발목 = 매도 뒤 최저. 지금 룰은 안 봄(순수 어깨·무릎). 반짝 반등 매수 = 무릎에서 산 뒤 이전 머리를 회복하기 전에 다시 판 것 · 손실 = 다시 판 체결가 ÷ 무릎 체결가 − 1(2배).',
           '3. R6 = 200일선 아래 k일 연속 → 다음 날 매도 · 위 k일 연속 → 다음 날 매수(HY 없음). k 15 는 지금 룰의 200일선 다리(아래 15 · 위 15)와 같은 숫자.',
           f"4. 닷컴 끼워 넣기 = E1 경로의 7년 창 안 무작위 날(경로마다 고정 씨앗 · 서로 다른 위치 {NPOS}곳)에 2000-03-10 부터 756거래일 실제 수익 날을 그대로 끼움(지수 · HY · 금리 · 환율 같이). \"뚜렷이 나빠짐\" = 원금손실 R1 보다 2%p 넘게 높음.",
           '5. 한 주기 빼기 = 30% 넘는 E1 주기 둘(2008 · 2022)만: 2003 ~ 블록 중 2007-10 ~ 2009-06 · 2021-11 ~ 2022-12 수익 날이 든 블록 제외.',
           '6. 시작 150회 = 실제 날짜를 끊지 않고 이은 8년(앞 1년 신호 준비 + 7년 적립) · E1 은 적립 창이 2003 이후. 주수 승률 기준 50%. 도달 승률 = 150회 중 9.58억 도달 비율(이 줄 · R1 나란히).',
           '7. 워크포워드 = R2 · R6 각각 그 격자에서 고름. 잣대 = 1999-04 ~ 그해 말 실제 날짜 2배 계좌(세전 · 적립 없음 · 현금 이자 · 비용 0.1%) 누적.',
           '8. 이웃 = R2 a · b 각 ±5%p 8칸 · R6 바로 옆 k. 이웃이 R1 보다 ① 이 크고 도달 −1%p 이내여야 함.',
           '9. 구간표 200일선 교차 = 그 구간 안 나스닥100 종가가 200일선 위 ↔ 아래로 바뀐 날 수.', '', '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got'] if isinstance(t['got'], str) else round(t['got'], 9)} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample.md' if SAMPLE else 'STAGE73_shoulder_knee.md'), L_)
    if not SAMPLE:
        _json.dump({'line1': line1, 'line2': line2, 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AGR.items()}, 'judge': {cname(c): v for c, v in J.items()},
                    'wf': {k[0]: v for k, v in AGW.items()}, 'pick': {f: {y: cname(c) for y, c in v.items()} for f, v in PICK.items()}, 'npos': NPOS, 'test': TEST},
                   open(BASE_DIR / 'STAGE73_shoulder_knee.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line1)
    print(line2)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print('끝', elapsed())
