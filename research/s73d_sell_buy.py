# -*- coding: utf-8 -*-
"""73단계 [3] 재구성 — 매도 조건 × 재매수 조건 조합(사용자 설계). 연구만 · 실제 룰 변경 없음.
매도: S-a 지금 룰 · S-b 200일선 아래 k일(1 · 3 · 5 · 10 · 15) · S-c 어깨 −a%(25 · 30 · 35)
재매수: B-a 지금 룰 재매수 · B-b 무릎 바닥 +b%(10 · 15 · 20 · 25) · B-c VIX÷VIX3M > t(1.0 · 1.1 · 1.2 · 2006 ~) · B-d VXN(없으면 VIX) 과거 분위 ≥ p(90 · 95 · 99)
        · B-e CNN 공포탐욕 < X(5 · 10 · 15 · 20 · 25 · 2011 ~) · B-f AAII 못 받음(403) → 뺌. 공포 재매수는 안전장치 ① 바로 · ② 공포일 종가보다 높게 마감한 첫날.
공포 신호가 끝내 안 나오면(자료 없는 기간 포함) 지금 룰 재매수 조건에 다시 삼(제가 정한 것).
사용: py -3.11 -B s73d_sell_buy.py [--sample] [--workers N]"""
import sys
import csv
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s73b_shoulder_knee import (get_js, path_js, path_days, base_arrays, shiftf, share_ratio, run_g, pool_ex, real_spells, ma_cross, EPIS,
                                DSX, NDXX, C2RX, CASHX, AX, NX, I03, WIN08, WIN22, JDOT, DOTLEN, flat, S_MA, B_MA, simulate)
from s73c_dca_mood import exp_pct, rd, ffmap
from s72_framework_check import *
NE = CUR7['ne']

SELLS = [('a',)] + [('b', k) for k in (1, 3, 5, 10, 15)] + [('c', a) for a in (25, 30, 35)]
FEAR = {'c': [1.0, 1.1, 1.2], 'd': [90, 95, 99], 'e': [5, 10, 15, 20, 25]}
BUYS = [('a',)] + [('b', b) for b in (10, 15, 20, 25)] + [(k, v, s) for k in ('c', 'd', 'e') for v in FEAR[k] for s in (1, 2)]
YW = (E33 - K0) / 252


# ================================================================ 공포 지표(실제 날짜 DSX)
def fear_arrays():
    vix = rd(DATA / 's73' / '_VIX.csv')
    v3 = dict(rd(DATA / 's73' / '_VIX3M.csv'))
    vd = dict(vix)
    vt = ffmap(sorted(v3), [vd.get(d, None) and vd[d] / v3[d] for d in sorted(v3)], DSX)
    vt = [None if (x is None) else x for x in vt]
    # VXN 분위(2001 ~ · 1년 뒤부터), 그 전 VIX 분위
    vxn = rd(DATA / 's73' / '_VXN.csv')
    pn = ffmap([d for d, _ in vxn], exp_pct([v for _, v in vxn]), DSX)
    pv = ffmap([d for d, _ in vix], exp_pct([v for _, v in vix]), DSX)
    vp = [a if a is not None else b for a, b in zip(pn, pv)]
    fg = [(dt.date.fromisoformat(r[0]), float(r[1])) for r in list(csv.reader(open(DATA / 'fear_greed_cnn.csv', encoding='utf-8')))[1:] if r[1]]
    fgd = dict(fg)
    fgx = [fgd.get(d) for d in DSX]                      # 그날 값만(빈 날은 없음 — 끌어다 쓰지 않음)
    vtx = [None] * NX
    for i, d in enumerate(DSX):                          # VIX3M 도 그날 값 있는 날만
        if d in v3 and d in vd:
            vtx[i] = vd[d] / v3[d]
    return {'c': vtx, 'd': vp, 'e': fgx}


FA = fear_arrays()
FSTART = {'c': D(2006, 7, 17), 'd': D(2002, 1, 28), 'e': D(2011, 1, 3)}


def fear_on(kind, v, x):
    if x is None:
        return False
    if kind == 'c':
        return x > v + 1e-12
    if kind == 'd':
        return x >= v / 100 - 1e-12
    return x < v


# ================================================================ 결정
def decide2(A, F, sell, buy, stat=None):
    close, rule, ma200, h, brun, hrun = A['close'], A['rule'], A['ma200'], A['h'], A['brun'], A['hrun']
    T_ = len(close)
    out, ev = [], []
    f, head, ankle, e, ov, ab, ref, shead = 1.0, close[0], None, -10 ** 9, False, 0, None, None
    for t in range(T_):
        if f == 1.0:
            head = max(head, close[t])
            if sell[0] == 'a':
                if not rule[t]:
                    ov = False
                trig = (rule[t] and (min(brun[t], t - e) >= S_MA or min(hrun[t], t - e) >= NE)) if ov else rule[t]
            elif sell[0] == 'b':
                trig = min(brun[t], t - e) >= sell[1]
            else:
                trig = close[t] <= head * (1 - sell[1] / 100) + 1e-12
            if trig:
                f, ankle, ab, ref, shead = 0.0, close[t], 0, None, head
                ev.append(('S', t))
        else:
            ankle = min(ankle, close[t])
            if sell[0] == 'a':
                rba = not rule[t]
            else:
                ab = ab + 1 if (ma200[t] is not None and close[t] > ma200[t]) else 0
                rba = ab >= B_MA and not h[t]
            if buy[0] == 'a':
                rb = rba
            elif buy[0] == 'b':
                rb = close[t] >= ankle * (1 + buy[1] / 100) - 1e-12
            else:
                fo = fear_on(buy[0], buy[1], F[buy[0]][t])
                if buy[2] == 1:
                    rb = fo
                else:
                    rb = False
                    if fo:
                        ref = close[t]
                    elif ref is not None and close[t] > ref:
                        rb = True
                pure = len(buy) > 3 and buy[3] == 'P'
                if stat is not None and (rb or (rba and not pure)):
                    stat['fear' if rb else 'fb'] = stat.get('fear' if rb else 'fb', 0) + 1
                if not pure:
                    rb = rb or rba
            if rb:
                f, head, e = 1.0, close[t], t
                ov = sell[0] == 'a' and rule[t]
                ev.append(('B', t))
        out.append(f)
    # 반짝 반등 매수: 다시 산 뒤 매도 직전 머리를 회복하기 전에 또 판 것
    dcs = []
    for i in range(1, len(ev) - 1):
        if ev[i][0] == 'B' and ev[i + 1][0] == 'S':
            b_, s_ = ev[i][1], ev[i + 1][1]
            hd = max(close[:ev[i - 1][1] + 1])
            if max(close[b_:s_ + 1]) < hd:
                dcs.append((b_, s_))
    return out, dcs


def cells_all():
    return [(s, b) for s in SELLS for b in BUYS]


R1C = (('a',), ('a',))
R0C = ('R0',)


# ================================================================ 경로 평가
G = {}


def init_worker(g):
    G.update(g)


def path_fear(ix):
    return {k: [FA[k][i] if i < NX else None for i in ix] for k in FA}


def eval_path(P, ci, f2, kr, close, hy, ix, cells):
    A = base_arrays(close, hy)
    F = path_fear(ix)
    out, cache = {}, {}
    hs0 = [1.0] * len(close)
    for c in [R0C] + cells:
        if c == R0C:
            f, dcs = [1.0] * len(close), []
        else:
            f, dcs = decide2(A, F, c[0], c[1])
        hs = shiftf(f)
        hk = tuple(hs)
        if hk not in cache:
            cache[hk] = run_g(P, ci, f2, kr, hs)
        at, mdd, pre = cache[hk]
        w = hs[K0:E33 + 1]
        dw = [(x, y) for x, y in dcs if K0 <= x <= E33]
        out[c] = (at, mdd, pre, sum(1 for x, y in zip(w, w[1:]) if x != y) / YW, len(dw),
                  sum(P[3][min(y + 1, NP - 1)] / P[3][min(x + 1, NP - 1)] - 1 for x, y in dw))
    return out


_PL = {}


def js_of(e, pid):
    if e in ('P06', 'P11'):
        if e not in _PL:
            lo = bisect_left(DS, D(2006, 7, 17) if e == 'P06' else D(2011, 1, 3)) - 1
            _PL[e] = pool_ex(lo, [], 6 if e == 'P06' else 11)
        return _PL[e][pid]
    return get_js(e, pid)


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
        hs = shiftf([dec[i] for i in ix])
        at, mdd, pre = run_g(P, ci, f2, kr, hs)
        out[k] = (at, mdd, pre, 0, 0, 0.0)
    return (e, pid), out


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
            'tr': sum(v[3] for v in z) / len(z), 'dc': sum(v[4] for v in z) / len(z) / YW, 'dcl': sum(v[5] for v in z) / max(1, sum(v[4] for v in z))}


# ================================================================ 이름 · 이웃 · 워크포워드
def sname(s):
    return {'a': '지금 룰 매도', 'b': f"200일선 아래 {s[-1]}일", 'c': f"어깨 −{s[-1]}%"}[s[0]]


def bname(b):
    if b[0] == 'a':
        return '지금 룰 재매수'
    if b[0] == 'b':
        return f"무릎 +{b[1]}%"
    nm = {'c': f"VIX/VIX3M > {b[1]:g}", 'd': f"VXN·VIX 분위 ≥ {b[1]}%", 'e': f"공포탐욕 < {b[1]}"}[b[0]]
    return nm + (' ①' if b[2] == 1 else ' ②') + (' · 순수(되돌림 없음)' if len(b) > 3 else '')


def cname(c):
    if c == R0C:
        return 'R0 계속 보유'
    if c == R1C:
        return 'R1 지금 룰'
    return f"{sname(c[0])} × {bname(c[1])}"


def neighbors(c, cells):
    s, b = c
    out = []
    for grid, kind in ((SELLS, 's'), (BUYS, 'b')):
        cur = s if kind == 's' else b
        same = [x for x in grid if x[0] == cur[0] and (len(x) < 3 or x[2] == cur[2])]
        if len(cur) < 2:
            continue
        vals = sorted(x[1] for x in same)
        i = vals.index(cur[1])
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                nv = (cur[0], vals[j]) + cur[2:]
                out.append((nv, b) if kind == 's' else (s, nv))
    return [x for x in out if x in cells]


def fam(c):
    return (c[0][0], c[1][0], c[1][2] if len(c[1]) > 2 else 0)


def wf(cells):
    cutsY = list(range(2010, 2026))
    ci_ = {y: bisect_right(DSX, D(y, 12, 31)) - 1 for y in cutsY}
    dec = {c: decide2(AX, FA, c[0], c[1])[0] for c in cells}
    eq = {c: simulate(DSX, C2RX, dec[c], COST, CASHX)[0] for c in cells}
    fams = {}
    for c in cells:
        fams.setdefault(fam(c), []).append(c)
    OOS, PICK = {('fixed', 'R1'): dec[R1C]}, {}
    for fk, fc in fams.items():
        if len(fc) < 2:
            continue
        o = list(dec[R1C])
        PICK[fk] = {}
        for y in cutsY:
            best = max(fc, key=lambda c: eq[c][ci_[y]])
            PICK[fk][y + 1] = best
            i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
            o[i0:i1 + 1] = dec[best][i0:i1 + 1]
        OOS[('wf',) + fk] = o
    OOS[('fixed', 'R0')] = [1.0] * NX
    return OOS, PICK


def fam_name(k):
    return f"{ {'a': '지금 룰 매도', 'b': '200일선 k', 'c': '어깨 a'}[k[1]] } × { {'a': '지금 룰 재매수', 'b': '무릎 b', 'c': 'VIX/VIX3M t', 'd': 'VXN·VIX 분위 p', 'e': '공포탐욕 X'}[k[2]] }" + ('' if not k[3] else (' ①' if k[3] == 1 else ' ②'))


def real_events(c):
    f, dcs = decide2(AX, FA, c[0], c[1])
    hs = shiftf(f)
    ev = [(t - 1, hs[t - 1], hs[t]) for t in range(1, NX) if hs[t] != hs[t - 1]]
    return f, ev


def ind_at(t):
    v = FA['d'][t]
    return f"VXN·VIX 분위 {v*100:.0f}%" if v is not None else ''


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    CELLS = cells_all()
    print('칸', len(CELLS), elapsed())
    TEST = [{'what': '지금 룰 매도 × 지금 룰 재매수 = R1(실제 날짜 1999-04 ~ 2026-12-02 결정 다른 날 수)', 'got': float(sum(1 for x, r in zip(decide2(AX, FA, ('a',), ('a',))[0], AX['rule']) if x != (0.0 if r else 1.0))), 'exp': 0.0, 'tol': 0},
            {'what': '손 예시 안전장치 ②: 종가 100 → 90(어깨 −10% 매도) · 85 공포 · 84 · 86(> 85) 다음 날 재매수', 'got': ''.join(str(int(x)) for x in decide2({'close': [100, 90, 85, 84, 86, 88], 'rule': [False] * 6, 'ma200': [None] * 6, 'h': [False] * 6, 'brun': [0] * 6, 'hrun': [0] * 6},
                                                                                                                       {'e': [None, None, 3, None, None, None]}, ('c', 10), ('e', 5, 2))[0]), 'exp': '100011', 'tol': 0},
            {'what': '손 예시 안전장치 ①: 같은 경로 공포 날(85) 바로 재매수', 'got': ''.join(str(int(x)) for x in decide2({'close': [100, 90, 85, 84, 86, 88], 'rule': [False] * 6, 'ma200': [None] * 6, 'h': [False] * 6, 'brun': [0] * 6, 'hrun': [0] * 6},
                                                                                                                {'e': [None, None, 3, None, None, None]}, ('c', 10), ('e', 5, 1))[0]), 'exp': '101111', 'tol': 0}]
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', [t['ok'] for t in TEST])
    EXP = ['E1', 'E0', 'X08', 'X22', 'DOT', 'P06', 'P11']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': CELLS})
    print('부트스트랩', elapsed())
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BR.update(runjobs(nw, task_rs, rsj, {'CELLS': CELLS}))
    ALL = [R0C] + CELLS
    AGR = {}
    for e in EXP + ['RS1', 'RS0']:
        keys = range(NRS) if e.startswith('RS') else range(NB)
        for c in ALL:
            AGR[(e, c)] = agg(BR, e, keys, c, R0C, R1C)
    print('무작위 시작', elapsed())
    OOS, PICK = wf(CELLS)
    BW = runjobs(nw, task_w, [('W', i) for i in range(NB)], {'OOS': OOS})
    AGW = {k: agg(BW, 'W', range(NB), k, ('fixed', 'R0'), ('fixed', 'R1')) for k in OOS}
    print('워크포워드', elapsed())

    # ---------------------------------------------------------------- 판정
    def ok(c, e='E1'):
        a, b = AGR[(e, c)], AGR[(e, R1C)]
        return a['sh50'] > b['sh50'] + 1e-12 and a['succ'] >= b['succ'] - 0.01 - 1e-12
    J = {}
    for c in CELLS:
        if c == R1C:
            continue
        nb_ = neighbors(c, CELLS)
        wk = ('wf',) + fam(c)
        J[c] = {'a': AGR[('E1', c)]['sh50'] > AGR[('E1', R1C)]['sh50'] + 1e-12, 'b': AGR[('E1', c)]['succ'] >= AGR[('E1', R1C)]['succ'] - 0.01 - 1e-12,
                'dot': AGR[('DOT', c)]['below'] <= AGR[('DOT', R1C)]['below'] + 0.02 + 1e-12, 'nb': all(ok(x) for x in nb_),
                'x08': ok(c, 'X08'), 'x22': ok(c, 'X22'),
                'wf': (wk in AGW) and AGW[wk]['sh50'] > AGW[('fixed', 'R1')]['sh50'] + 1e-12 and AGW[wk]['succ'] >= AGW[('fixed', 'R1')]['succ'] - 0.01 - 1e-12,
                'rs': AGR[('RS1', c)]['win1'] >= 0.5 - 1e-12}
        if c[1][0] in ('c', 'e'):                                    # 자료 시작이 늦은 공포 재매수는 같은 기간 판에서도 ①②
            pe = 'P06' if c[1][0] == 'c' else 'P11'
            J[c]['per'] = ok(c, pe)
        J[c]['pass'] = all(v for k, v in J[c].items())
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: -AGR[('E1', c)]['sh50'])
    front = sorted([c for c in J if J[c]['a'] and J[c]['b']], key=lambda c: -AGR[('E1', c)]['sh50'])
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    line2 = ('지금 룰보다 나은 매매 조합 있음 — ' + ', '.join(cname(c) for c in PASS[:3])) if PASS else '지금 룰보다 나은 매매 조합 없음'
    KJ = ('a', 'b', 'dot', 'nb', 'x08', 'x22', 'wf', 'rs', 'per')
    KN = {'a': '①', 'b': '②', 'dot': '닷컴', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'wf': 'WF', 'rs': '150회', 'per': '같은기간'}

    def row(c, e='E1'):
        a, z, d = AGR[(e, c)], AGR[('E0', c)], AGR[('DOT', c)]
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join(KN[k] for k in KJ if k in j and not j[k]))
        return (f"| {cname(c)} | **{a['sh50']:.2f}** ({z['sh50']:.2f}) | {a['win1']*100:.0f}% | **{pc(a['succ'])}** ({pc(z['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {a['tr']:.1f} | "
                f"{a['dc']:.2f} · {a['dcl']*100:+.0f}% | {pc(d['succ'])} · {pc(d['below'])} | {jd} |")
    HDR = ['| 줄 | **① 주수 ÷ R0** (E0) | R1 대비 승률 | **도달** (E0) | 원금손실 | 세후 중앙 | 낙폭 중앙 · 최악 | 매매 연 | 반짝 반등 매수 연 · 평균 손실 | 닷컴 끼움 도달 · 원금손실 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|---|']
    L_ = ['# 73단계 [3] 재구성 — 매도 조건 × 재매수 조건 조합', '', f"**{line2}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 엔진 = eng_d(부부 ISA · 방어 현금 이자) · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 조합 {len(CELLS)}개 · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '자료: VIX/VIX3M 2006-07-17 ~ · VXN 2001-01-23 ~(분위는 1년 뒤부터 · 그 전 VIX 분위) · CNN 공포탐욕 2011-01-03 ~ 2026-11-09(공식 자료 · 구성요소 재현은 안 씀) · **AAII(B-f): 못 받음(aaii.com 403) → 뺌**. 부트스트랩 경로 날의 공포 지표 = 그 날이 온 실제 날짜 값(없으면 신호 없음).', '',
          '판정(사용자 사전 기준): ① > R1 · 도달 R1 −1%p 이내 · 닷컴 끼움 원금손실 R1 + 2%p 이내 · 이웃(매도 · 재매수 숫자 한 칸 옆) 모두 ①② · 2008 · 2022 뺀 판 ①② · 워크포워드(같은 매도 종류 × 같은 재매수 종류 × 같은 안전장치 안에서 숫자 다시 고름) ①② · 시작 150회 R1 대비 승률 50% 이상 · VIX3M · 공포탐욕 재매수는 같은 기간 판(2006 ~ · 2011 ~)에서도 ①②.', '',
          '## 비교표 (E1 · 괄호 E0) — R0 · R1 · 재매수 종류마다 E1 ① 상위 2 (①② 지킨 칸 먼저)', ''] + HDR
    L_.append(row(R0C))
    L_.append(row(R1C))
    for bk in ('a', 'b', 'c', 'd', 'e'):
        for sk in ('a', 'b', 'c'):
            cs = sorted([c for c in CELLS if c[1][0] == bk and c[0][0] == sk and c != R1C], key=lambda c: (not (J[c]['a'] and J[c]['b']), -AGR[('E1', c)]['sh50']))[:2]
            for c in cs:
                L_.append(row(c))
    L_ += ['', f"①② 를 지킨 조합 {len(front)} / {len(J)} · 그중 닷컴 끼움도 지킨 조합 {sum(1 for c in front if J[c]['dot'])} · 이웃도 {sum(1 for c in front if J[c]['dot'] and J[c]['nb'])} · 모두 통과 {len(PASS)}", '']
    if front:
        L_ += ['### ①② 를 지킨 조합 (E1 ① 순 · 상위 15)', ''] + HDR + [row(c) for c in front[:15]]
    # 같은 기간 판
    for pe, nm, kind in (('P06', '2006-07 ~ 판(VIX/VIX3M 재매수 같은 기간)', 'c'), ('P11', '2011-01 ~ 판(공포탐욕 재매수 같은 기간)', 'e')):
        L_ += ['', f"## 같은 기간 맞춤 — {nm}", '', '| 줄 | ① 주수 ÷ R0 | R1 대비 승률 | 도달 | 원금손실 | 낙폭 중앙 |', '|---|---|---|---|---|---|']
        for c in [R0C, R1C] + sorted([c for c in CELLS if c[1][0] == kind], key=lambda c: -AGR[(pe, c)]['sh50'])[:8]:
            a = AGR[(pe, c)]
            L_.append(f"| {cname(c)} | {a['sh50']:.2f} | {a['win1']*100:.0f}% | {pc(a['succ'])} | {pc(a['below'])} | {a['mdd50']*100:.0f}% |")
    # 워크포워드
    L_ += ['', '## 워크포워드 (해마다 말 1999-04 ~ 실제 날짜 2배 계좌 누적이 가장 큰 숫자를 골라 다음 1년 · 2011 ~ 블록 부트스트랩)', '', '| 묶음 | ① 주수 ÷ R0 | 도달 | 원금손실 |', '|---|---|---|---|']
    for k, v in AGW.items():
        L_.append(f"| {'지금 룰 고정' if k == ('fixed', 'R1') else ('계속 보유' if k == ('fixed', 'R0') else fam_name(k))} | {v['sh50']:.2f} | {pc(v['succ'])} | {pc(v['below'])} |")
    # 2008 상세 · 구간표
    SHOW = list(dict.fromkeys([R1C] + front[:4] + [sorted([c for c in CELLS if c[1][0] == k], key=lambda c: -AGR[('E1', c)]['sh50'])[0] for k in ('c', 'd', 'e')]))
    L_ += ['', '## 2008 상세 — 바닥(2009-03-09) 전에 몇 번 사고팔았나 (실제 날짜 · 결정 날 · 그날 나스닥100 · 공포 지표)', '']
    i0, i1 = bisect_left(DSX, D(2007, 10, 1)), bisect_left(DSX, D(2009, 3, 10))
    i2 = bisect_right(DSX, D(2009, 12, 31)) - 1
    for c in SHOW:
        f, ev = real_events(c)
        e8 = [x for x in ev if i0 <= x[0] <= i2]
        nb_ = sum(1 for x in e8 if x[0] < i1 and x[2] > x[1])
        ns_ = sum(1 for x in e8 if x[0] < i1 and x[2] < x[1])
        sp = [s for s in real_spells(f) if D(2007, 10, 1) <= s['d0'] <= D(2009, 12, 31)]
        m_ = 1.0
        for s in sp:
            m_ *= s['mult']
        L_.append(f"- **{cname(c)}**: 바닥 전 매도 {ns_}번 · 재매수 {nb_}번 · 2008 구간 주수 배율 **{m_:.2f}** — " + ' · '.join(f"{DSX[t]} {'팖' if b < a else '삼'}({NDXX[t]:,.0f} · {ind_at(t)})" for t, a, b in e8[:10]) + (' …' if len(e8) > 10 else ''))
    L_ += ['', '## 구간표 (실제 날짜 · 매도 = 머리 대비 · 재매수 = 머리 대비(발목 대비) · 주수 배율)', '']
    RSP = {c: real_spells(decide2(AX, FA, c[0], c[1])[0]) for c in SHOW}
    for nm, a, b in EPIS:
        L_ += [f"### {nm}", '']
        for c in SHOW:
            xs = [s for s in RSP[c] if a <= s['d0'] <= b]
            if not xs:
                L_.append(f"- {cname(c)}: 매도 없음")
                continue
            m_ = 1.0
            for s in xs:
                m_ *= s['mult']
            L_.append(f"- {cname(c)}: " + ' · '.join(f"{s['d0']} {s['sell']*100:.0f}% 매도 → " + (f"{s['d1']} {s['buyh']*100:+.0f}%(발목 +{s['buy']*100:.0f}%) 재매수" if s['d1'] else '방어 중') + f" ({s['mult']:.2f})" for s in xs[:6]) + (' …' if len(xs) > 6 else '') + f" → **{m_:.2f}**")
        L_.append('')
    L_ += ['## 제가 정한 것', '',
           '1. 공포 재매수(B-c ~ B-e)는 공포 신호가 끝내 안 나오면(자료 없는 기간 포함) 지금 룰 재매수 조건(매도 쪽이 지금 룰이면 룰 꺼짐 · 아니면 매도 뒤 200일선 위 15일 + HY 꺼짐)에 다시 삼. 안 그러면 자료 없는 경로에서 영영 못 삼.',
           '2. B-a 를 200일선 · 어깨 매도와 짝지으면 = 매도 뒤부터 센 200일선 위 15일 + HY 다리 꺼짐.',
           '3. 공포 지표로 다시 산 뒤: 매도 쪽이 지금 룰이고 룰이 아직 켜져 있으면 산 날 뒤로 매도 조건이 새로 차면 다시 팖(200일선 밑 15일 또는 HY 원조건 5일) · 200일선 k 는 산 날 뒤 아래 k일 · 어깨는 산 뒤 새 머리 대비 −a%.',
           '4. 안전장치 ② = 공포 날 종가 기준, 그 뒤 그 종가보다 높게 마감한 첫날(그 사이 새 공포 날이 오면 기준을 그 날로). 체결은 모두 다음 날.',
           '5. VXN 분위 = 그날까지 VXN 값 중 위치(1년 뒤부터) · 그 전(2002 이전)은 VIX 분위. 공포탐욕 · VIX3M 은 그날 값이 있는 날만(빈 날을 앞 값으로 채우지 않음).',
           '6. 같은 기간 판 P06 · P11 = 블록 시작이 2006-07 · 2011-01 이후인 풀(1,000경로). 나머지 판 · 닷컴 · 시작 150회는 [3] 과 같음.', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_sb.md' if SAMPLE else 'STAGE73_sell_buy.md'), L_)
    if not SAMPLE:
        _json.dump({'line2': line2, 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AGR.items()}, 'judge': {cname(c): v for c, v in J.items()},
                    'wf': {str(k): v for k, v in AGW.items()}, 'pass': [cname(c) for c in PASS], 'test': TEST},
                   open(BASE_DIR / 'STAGE73_sell_buy.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line2)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print('끝', elapsed())
