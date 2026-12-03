# -*- coding: utf-8 -*-
"""73단계 공포탐욕 계열 재검증(사용자 지시 2026-12-03 · 판정 기준 그대로). 연구만 · 실제 룰 변경 없음.
Q2 어깨(q · M) × 공포탐욕 < X 재매수(① 바로 · ② 신호일 종가보다 높게 마감한 첫날 · 공포가 끝내 안 오면 지금 룰 재매수 조건).
공포탐욕 = 2011-01-03 ~ 실제 CNN · 그 전 재구성(s73h_fg_recon.py · 1991-06 ~). HY = 봇 방식(R1 · 되돌림 조건 포함).
격자 q 0.4 · 0.5 · 0.6 · 0.7 × M 15 · 20 · 25 × X 3 · 5 · 7 · 10 × ① ②. 모든 칸에 E1 · E0 · 2008 · 2022 빼기 · 닷컴 끼움 · 2011 ~ 판 · 시작 150회 · 워크포워드.
사용: py -3.11 -B s73i_fg_body.py [--sample] [--workers N]"""
import sys
import csv
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s72_framework_check import *
from s73b_shoulder_knee import (get_js, path_js, path_days, base_arrays, shiftf, run_g, DSX, NDXX, C2RX, CASHX, AX, NX, I03, flat, simulate, EPIS)
from s73d_sell_buy import js_of
from s73f_hy_bot import path_bot, real_bot
from s73g_body import decideQ
from s24_lib import ma_states_arr

QG, MG, XG = [0.4, 0.5, 0.6, 0.7], [15, 20, 25], [3, 5, 7, 10]
P_ = CUR7


def fg_spliced():
    cnn = {dt.date.fromisoformat(r[0]): float(r[1]) for r in list(csv.reader(open(DATA / 'fear_greed_cnn.csv', encoding='utf-8')))[1:] if r[1]}
    rc = {dt.date.fromisoformat(r[0]): float(r[1]) for r in list(csv.reader(open(DATA / 's73' / 'fg_recon.csv', encoding='utf-8')))[1:] if r[1]}
    c0 = min(cnn)
    return [cnn.get(d) if d >= c0 else rc.get(d) for d in DSX]


FGX = fg_spliced()
FREAL = {'c': [None] * NX, 'd': [None] * NX, 'e': FGX}
HB, _, _ = real_bot()
AXB = dict(AX)
AXB['h'] = HB
AXB['rule'] = [a or b for a, b in zip(ma_states_arr(NDXX, 200, P_['S'], P_['B']), HB)]
R0C, R1C = ('R0',), ('R1',)


def cells_all():
    return [('Q2', q, M, ('f', 'e', X, s), False) for q in QG for M in MG for X in XG for s in (1, 2)]


def bot_A(close, hy, ks):
    A = base_arrays(close, hy)
    h, _, hn = path_bot(ks, hy[0])
    A['h'] = h
    A['rule'] = [a or b for a, b in zip(ma_states_arr(close, 200, P_['S'], P_['B']), h)]
    A['hrun'] = hn
    return A


G = {}


def init_worker(g):
    G.update(g)


def eval_path(P, ci, f2, kr, close, hy, ix, ks, cells):
    A = bot_A(close, hy, ks)
    F = {'c': [None] * len(close), 'd': [None] * len(close), 'e': [FGX[i] if i < NX else None for i in ix]}
    out, cache = {}, {}
    for c in [R0C, R1C] + cells:
        f = [1.0] * len(close) if c == R0C else ([0.0 if r else 1.0 for r in A['rule']] if c == R1C else decideQ(A, F, c))
        hs = shiftf(f)
        hk = tuple(hs)
        if hk not in cache:
            cache[hk] = run_g(P, ci, f2, kr, hs)
        w = hs[K0:E33 + 1]
        out[c] = cache[hk] + (sum(1 for x, y in zip(w, w[1:]) if x != y), sum(1 for x, y in zip(w, w[1:]) if y < x))
    return out


def task(arg):
    e, pid = arg
    x = js_of(e, pid)
    if e == 'DOT':
        P, ci, f2, kr, close, hy = path_days(x)
        ks, ix = x, [x[0]] + [k + 1 for k in x[:NP - 1]]
    else:
        P, ci, f2, kr, close, hy = path_js(x)
        ks, ix = flat(x), path_idx(x, BLOCK)
    return (e, pid), eval_path(P, ci, f2, kr, close, hy, ix, ks, G['CELLS'])


def task_rs(arg):
    e, i, s = arg
    ks = list(range(s, s + NP - 1))
    P, ci, f2, kr, close, hy = path_days(ks)
    return (e, i), eval_path(P, ci, f2, kr, close, hy, [s] + [k + 1 for k in ks], ks, G['CELLS'])


def task_w(arg):
    e, pid = arg
    js = get_js('W', pid)
    P, ci, f2, kr, close, hy = path_js(js)
    ix = path_idx(js, BLOCK)
    out = {}
    for k, dec in G['OOS'].items():
        out[k] = run_g(P, ci, f2, kr, shiftf([dec[i] for i in ix])) + (0, 0)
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
            'below': sum(1 for v in z if v[0] < PRIN) / len(z), 'med': q([v[0] for v in z], .5), 'mdd50': q([v[1] for v in z], .5),
            'tr': sum(v[3] for v in z) / len(z) / ((E33 - K0) / 252), 'nosell': sum(1 for v in z if v[4] == 0) / len(z)}


def cname(c):
    if c == R0C:
        return 'R0 계속 보유'
    if c == R1C:
        return 'R1 지금 룰(HY 봇 방식)'
    return f"어깨 q{c[1]:g} M{c[2]} × 공포탐욕<{c[3][2]}{'①' if c[3][3] == 1 else '②'}"


def neighbors(c, cells):
    out = []
    for i_, grid in ((1, QG), (2, MG)):
        j = grid.index(c[i_])
        for k in (j - 1, j + 1):
            if 0 <= k < len(grid):
                x = list(c)
                x[i_] = grid[k]
                out.append(tuple(x))
    j = XG.index(c[3][2])
    for k in (j - 1, j + 1):
        if 0 <= k < len(XG):
            out.append((c[0], c[1], c[2], ('f', 'e', XG[k], c[3][3]), c[4]))
    return [x for x in out if x in cells]


def wf(cells):
    cutsY = list(range(2010, 2026))
    ci_ = {y: bisect_right(DSX, D(y, 12, 31)) - 1 for y in cutsY}
    dec = {c: decideQ(AXB, FREAL, c) for c in cells}
    eqc = {c: simulate(DSX, C2RX, dec[c], COST, CASHX)[0] for c in cells}
    OOS, PICK = {('fixed', 'R0'): [1.0] * NX}, {}
    for sv in (1, 2):
        fc = [c for c in cells if c[3][3] == sv]
        o = [1.0] * NX
        PICK[sv] = {}
        for y in cutsY:
            best = max(fc, key=lambda c: eqc[c][ci_[y]])
            PICK[sv][y + 1] = best
            i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
            o[i0:i1 + 1] = dec[best][i0:i1 + 1]
        OOS[('wf', sv)] = o
    return OOS, PICK


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    CELLS = cells_all()
    EXP = ['E1', 'E0', 'X08', 'X22', 'DOT', 'P11']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': CELLS})
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BR.update(runjobs(nw, task_rs, rsj, {'CELLS': CELLS}))
    AG = {(e, c): agg(BR, e, range(NRS if e.startswith('RS') else NB), c) for e in EXP + ['RS1', 'RS0'] for c in [R0C, R1C] + CELLS}
    print('부트스트랩', elapsed())
    OOS, PICK = wf(CELLS)
    BW = runjobs(nw, task_w, [('W', i) for i in range(NB)], {'OOS': OOS})
    AGW = {k: agg(BW, 'W', range(NB), k, ('fixed', 'R0')) for k in OOS}
    print('워크포워드', elapsed())

    def front(c, e='E1'):
        return AG[(e, c)]['sh50'] > 1 + 1e-9 and AG[(e, c)]['succ'] >= AG[(e, R0C)]['succ'] - 1e-12
    J = {}
    for c in CELLS:
        nb_ = neighbors(c, CELLS)
        wk = ('wf', c[3][3])
        J[c] = {'a': AG[('E1', c)]['sh50'] > 1 + 1e-9, 'b': AG[('E1', c)]['succ'] >= AG[('E1', R0C)]['succ'] - 1e-12, 'nb': bool(nb_) and all(front(x) for x in nb_),
                'x08': front(c, 'X08'), 'x22': front(c, 'X22'), 'per': front(c, 'P11'),
                'wf': AGW[wk]['sh50'] > 1 + 1e-9 and AGW[wk]['succ'] >= AGW[('fixed', 'R0')]['succ'] - 1e-12, 'rs': AG[('RS1', c)]['win0'] >= 0.5 - 1e-12}
        J[c]['pass'] = all(J[c].values())
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: -AG[('E1', c)]['sh50'])
    FR = sorted([c for c in CELLS if front(c)], key=lambda c: -AG[('E1', c)]['sh50'])
    best = PASS[0] if PASS else (FR[0] if FR else max(CELLS, key=lambda c: AG[('E1', c)]['sh50']))
    pc = lambda v: f"{v*100:.1f}"
    r0 = AG[('E1', R0C)]
    line0 = ('재구성 포함 공포탐욕 조합이 계속 보유보다 주수를 더 모음 — 이웃 검사 통과' if PASS else
             ('재구성 포함 공포탐욕 조합이 계속 보유보다 주수를 더 모음 — 이웃 검사 탈락(기각)' if FR else '재구성 포함 공포탐욕 조합이 계속 보유보다 주수를 더 못 모음 — 기각'))
    KN = {'a': '①', 'b': '②', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'per': '2011~', 'wf': 'WF', 'rs': '150회'}

    def row(c):
        a, d, z = AG[('E1', c)], AG[('DOT', c)], AG[('E0', c)]
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join(KN[k] for k in KN if not j[k]))
        flag = ' (7년 매도 0번 경로 과반 = 보유와 같음)' if abs(a['sh50'] - 1) < 5e-4 and a['nosell'] >= 0.5 else ''
        return f"| {cname(c)} | **{a['sh50']:.3f}**{flag} ({z['sh50']:.2f}) | {pc(a['succ'])} ({pc(z['succ'])}) | {pc(a['below'])} | {pc(d['below'])} | {a['nosell']*100:.0f}% | {a['tr']:.1f} | {jd} |"
    HDR = ['| 줄 | 주수 ÷ R0 E1 (E0) | 도달 E1 (E0) | 원금손실 | 닷컴 끼움 원금손실 | 7년 매도 0번 경로 | 매매 연 | 판정 |', '|---|---|---|---|---|---|---|---|']
    L_ = ['# 73단계 공포탐욕 계열 재검증 (재구성 · 격자 넓힘 · HY 봇 방식)', '', f"**{line0}**", '',
          f"최선 {cname(best)}: 주수 {AG[('E1', best)]['sh50']:.3f}배 · 도달 {pc(AG[('E1', best)]['succ'])}% (R0 {pc(r0['succ'])}%) · 원금손실 {pc(AG[('E1', best)]['below'])}% · 닷컴 끼움 원금손실 {pc(AG[('DOT', best)]['below'])}% (R1 {pc(AG[('DOT', R1C)]['below'])}% · R0 {pc(AG[('DOT', R0C)]['below'])}%)", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 · 판정 판 E1 · 판정 기준 사전 등록 그대로(NORTH_STAR.md) · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          f"①② 지킨 칸 {len(FR)} / {len(CELLS)} · 모두 통과 {len(PASS)}", '', '## 전체 칸 (E1 주수 순)', ''] + HDR
    for c in [R0C, R1C] + sorted(CELLS, key=lambda c: -AG[('E1', c)]['sh50']):
        L_.append(row(c))
    L_ += ['', f"## 이웃 표 — {cname(best)} 과 그 이웃", ''] + HDR + [row(best)] + [row(x) for x in neighbors(best, CELLS)]
    for c in FR[:5]:
        if c == best:
            continue
        L_ += ['', f"### {cname(c)} 이웃", ''] + HDR + [row(c)] + [row(x) for x in neighbors(c, CELLS)]
    L_ += ['', '## 착시 검사 (①② 지킨 칸)', '', '| 줄 | 2008 뺀 판 주수 · 도달 (R0) | 2022 뺀 판 | 2011 ~ 판 | 시작 150회 R0 대비 승률 E1 · E0 |', '|---|---|---|---|---|']
    for c in FR[:12]:
        g = lambda e: f"{AG[(e, c)]['sh50']:.3f} · {pc(AG[(e, c)]['succ'])} ({pc(AG[(e, R0C)]['succ'])})"
        L_.append(f"| {cname(c)} | {g('X08')} | {g('X22')} | {g('P11')} | {AG[('RS1', c)]['win0']*100:.0f}% · {AG[('RS0', c)]['win0']*100:.0f}% |")
    L_ += ['', '### 워크포워드 (① · ② 버전 각각 q · M · X 를 해마다 다시 고름 · 2011 ~)', '', '| 묶음 | 주수 ÷ R0 | 도달 | 원금손실 |', '|---|---|---|---|']
    for k, v in AGW.items():
        L_.append(f"| {k} | {v['sh50']:.3f} | {pc(v['succ'])} | {pc(v['below'])} |")
    # 2008-10 ~ 2009-03 일별
    ev = []
    decideQ(AXB, FREAL, best, ev)
    evd = {}
    for e_ in ev:
        evd[e_['s']] = '매도 결정'
        if 'b' in e_:
            evd[e_['b']] = '재매수 결정(' + {'f': '공포', 'r': '지금 룰', 'k': '무릎'}[e_['how']] + ')'
    rc = {dt.date.fromisoformat(r[0]): r for r in list(csv.reader(open(DATA / 's73' / 'fg_recon.csv', encoding='utf-8')))[1:]}
    L_ += ['', f"## 2008-10 ~ 2009-03 재구성 공포탐욕 일별 (나스닥100 종가 · 최선 칸 {cname(best)} 의 결정)", '',
           '| 날짜 | 나스닥100 | 재구성 공포탐욕 | VIX 50일 · HY · 모멘텀 · 안전자산 · 풋콜 분위 | 결정 |', '|---|---|---|---|---|']
    for t in range(bisect_left(DSX, D(2008, 10, 1)), bisect_right(DSX, D(2009, 3, 31))):
        r = rc.get(DSX[t])
        L_.append(f"| {DSX[t]} | {NDXX[t]:,.0f} | {r[1] if r else ''} | {' · '.join(r[2:]) if r else ''} | {evd.get(t, '')} |")
    L_ += ['', '## 제가 정한 것', '',
           '1. 공포탐욕 = 2011-01-03 부터 실제 CNN(2026-11-09 까지) · 그 전은 재구성(지시대로 분위 평균 · 실제 CNN 눈금에 맞추는 보정은 안 함).',
           '2. 공포가 끝내 안 오면 지금 룰 재매수 조건(매도 뒤 200일선 위 15일 + HY 꺼짐 · HY 봇 방식)에 삼 — 앞 Q2 와 같음.',
           '3. 이웃 = q · M · X 각 한 칸 옆(이번 격자 안) · ① ② 는 이웃이 아니라 따로. "7년 매도 0번 경로" = 7년 창 안에 어깨 매도가 한 번도 없던 경로 비율 — 주수 1.000 칸에서 이 값이 50% 이상이면 "보유와 같음" 표시.',
           '4. 나머지(닷컴 끼움 · 2008 · 2022 빼기 · 2011 ~ 판 · 시작 150회 · 워크포워드)는 앞 단계와 같은 방식.', '', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_fg.md' if SAMPLE else 'STAGE73_fg_body.md'), L_)
    if not SAMPLE:
        _json.dump({'line0': line0, 'best': cname(best), 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AG.items()}, 'judge': {cname(c): v for c, v in J.items()},
                    'wf': {str(k): v for k, v in AGW.items()}, 'pick': {str(k): {y: cname(c) for y, c in v.items()} for k, v in PICK.items()}},
                   open(BASE_DIR / 'STAGE73_fg_body.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line0, cname(best))
    print('끝', elapsed())
