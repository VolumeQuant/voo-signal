# -*- coding: utf-8 -*-
"""74단계. 현금 비중 고정 + 리밸런싱(사용자 지시 2026-12-03 · 기준 NORTH_STAR.md). 연구만 · 실제 룰 변경 없음.
R0 = 2배 100% 계속 보유(적립금 바로 매수) 대 C(w, 주기) = 2배 w% + 현금(ISA 원화 · 일반 달러 이자) · 정해진 때 비율 다시 맞춤 · 적립금은 목표 비율대로.
w = 50(비교: 1배와 노출 같음) · 60 · 70 · 80 · 90 · 주기 = 매월(21거래일) · 매분기(63거래일) · 목표에서 ±5%p · ±10%p 벗어날 때. 비교: 1배 상품 100% 계속 보유.
지표: ① 2033 말 세전 평가액 ÷ R0(중앙값) ② 도달 · 원금손실 · 세후 중앙 ③ 낙폭 중앙 ④ 매매 연.
사용: py -3.11 -B s74_cash_rebal.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s72_framework_check import *
from s73b_shoulder_knee import get_js, path_js, path_days, I03, DSX, C2RX, CASHX, NX
from s73_partial_derisk import eng_fx, ED

WG = [50, 60, 70, 80, 90]
FG = ['M', 'Q', 'B5', 'B10']
FN = {'M': '매월', 'Q': '매분기', 'B5': '±5%p 벗어날 때', 'B10': '±10%p 벗어날 때'}
R0C, R1X = ('R0',), ('1x',)
YW = (E33 - K0) / 252


def run_w(P, ci, f2, kr, hs, w2=1.0):
    kc = ED.krw_cash(kr, f2)
    x = eng_fx(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=w2, ev_t=E33, track=True,
               CAB=[kc, kc, None, None], ACC=ED.acc_resolve(ED.ACC_DEFAULT, YRB, K0))
    return x['at'], x['mdd'], x['pre']


def hs_cash(px, cash, w, fq):
    """t 종가 뒤 2배 상품 목표 비중 · 다시 맞추는 날엔 아주 작은 값(1e-9)을 번갈아 더해 엔진이 비율을 다시 맞추게 함.
    ±%p 방식은 마지막으로 맞춘 날 뒤 2배 가격 · 현금 지수로 비율이 얼마나 흘렀는지 계산(적립금 효과는 빼고 근사) → 넘은 다음 날 맞춤."""
    T_ = len(px)
    out, eps, n = [], 0.0, 0
    f = w / 100
    t0 = 0
    pend = False
    for t in range(T_):
        reb = False
        if t > 0:
            if fq == 'M':
                reb = t % 21 == 0
            elif fq == 'Q':
                reb = t % 63 == 0
            else:
                if pend:
                    reb, pend = True, False
                a = f * px[t] / px[t0]
                b = (1 - f) * cash[t] / cash[t0]
                cur = a / (a + b)
                if abs(cur - f) >= (0.05 if fq == 'B5' else 0.10) - 1e-12 and not reb:
                    pend = True
        if reb:
            eps = 1e-9 if eps == 0.0 else 0.0
            t0 = t
            if K0 <= t <= E33:
                n += 1
        out.append(f + eps)
    return out, n


def cells_all():
    return [('C', w, fq) for w in WG for fq in FG]


G = {}


def init_worker(g):
    G.update(g)


def eval_path(P, ci, f2, kr):
    out = {}
    one = [1.0] * NP
    out[R0C] = run_w(P, ci, f2, kr, one) + (0,)
    out[R1X] = run_w(P, ci, f2, kr, one, 0.0) + (0,)
    for c in G['CELLS']:
        hs, n = hs_cash(P[3], ci, c[1], c[2])
        out[c] = run_w(P, ci, f2, kr, hs) + (n,)
    return out


def task(arg):
    e, pid = arg
    js = get_js(e, pid)
    P, ci, f2, kr, close, hy = path_js(js)
    return (e, pid), eval_path(P, ci, f2, kr)


def task_rs(arg):
    e, i, s = arg
    P, ci, f2, kr, close, hy = path_days(list(range(s, s + NP - 1)))
    return (e, i), eval_path(P, ci, f2, kr)


def task_w(arg):
    e, pid = arg
    js = get_js('W', pid)
    P, ci, f2, kr, close, hy = path_js(js)
    ix = path_idx(js, BLOCK)
    out = {R0C: run_w(P, ci, f2, kr, [1.0] * NP) + (0,)}
    for k, sched in G['OOS'].items():
        # 그해 고른 (w, 주기)를 그 경로 날에 적용: 날마다 실제 날짜의 (w, 주기) 를 따라감
        hs, eps, t0, f_prev, n = [], 0.0, 0, None, 0
        for t in range(NP):
            w, fq = sched[ix[t]] if ix[t] < len(sched) else sched[-1]
            f = w / 100
            reb = f != f_prev and f_prev is not None
            if not reb and t > 0:
                if fq == 'M':
                    reb = t % 21 == 0
                elif fq == 'Q':
                    reb = t % 63 == 0
                else:
                    a = f * P[3][t] / P[3][t0]
                    b = (1 - f) * ci[t] / ci[t0]
                    reb = abs(a / (a + b) - f) >= (0.05 if fq == 'B5' else 0.10) - 1e-12
            if reb:
                eps = 1e-9 if eps == 0.0 else 0.0
                t0 = t
                n += 1
            f_prev = f
            hs.append(f + eps)
        out[k] = run_w(P, ci, f2, kr, hs) + (n,)
    return (e, pid), out


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def agg(BR, e, keys, c):
    rs = [BR[(e, i)] for i in keys]
    z = [x[c] for x in rs]
    sh = [x[c][2] / x[R0C][2] for x in rs]
    return {'sh50': q(sh, .5), 'win0': sum(1 for s in sh if s > 1 + 1e-9) / len(sh), 'succ': sum(1 for v in z if v[0] >= NEED35) / len(z),
            'below': sum(1 for v in z if v[0] < PRIN) / len(z), 'med': q([v[0] for v in z], .5), 'mdd50': q([v[1] for v in z], .5), 'tr': sum(v[3] for v in z) / len(z) / YW}


def real_cash(w, fq):
    """실제 날짜(1999-04 ~) 2배 합성 w% + 현금 · 적립 없음 · 비용 0.1% 왕복 → 날마다 평가액."""
    f = w / 100
    V, C = f, 1 - f
    out = [1.0]
    for t in range(1, NX):
        V *= C2RX[t] / C2RX[t - 1]
        C *= 1 + CASHX[t]
        tot = V + C
        cur = V / tot
        reb = (fq == 'M' and t % 21 == 0) or (fq == 'Q' and t % 63 == 0) or (fq in ('B5', 'B10') and abs(cur - f) >= (0.05 if fq == 'B5' else 0.10))
        if reb:
            tr = abs(cur - f) * tot
            tot -= tr * COST / 2
            V, C = tot * f, tot * (1 - f)
        out.append(V + C)
    return out


def neighbors(c, cells):
    out = []
    i = WG.index(c[1])
    out += [('C', WG[j], c[2]) for j in (i - 1, i + 1) if 0 <= j < len(WG)]
    out.append(('C', c[1], {'M': 'Q', 'Q': 'M', 'B5': 'B10', 'B10': 'B5'}[c[2]]))
    return [x for x in out if x in cells]


def cname(c):
    if c == R0C:
        return 'R0 2배 100% 계속 보유'
    if c == R1X:
        return '1배 상품 100% 계속 보유'
    return f"2배 {c[1]}% + 현금 · {FN[c[2]]}"


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    CELLS = cells_all()
    hs_t, n_t = hs_cash([100, 100, 75, 75], [1, 1, 1, 1], 80, 'B5')
    TEST = [{'what': '손 예시 ±5%p: 80% 에서 2배 −25% → 비율 75% 로 내려감 → 다음 날 다시 맞춤(작은 값 바뀜)', 'got': [round(x, 3) for x in hs_t] + [hs_t[3] != hs_t[2]], 'exp': [0.8, 0.8, 0.8, 0.8, True]}]
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', [t['ok'] for t in TEST])
    EXP = ['E1', 'E0', 'X08', 'X22']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': CELLS})
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BR.update(runjobs(nw, task_rs, rsj, {'CELLS': CELLS}))
    AG = {(e, c): agg(BR, e, range(NRS if e.startswith('RS') else NB), c) for e in EXP + ['RS1', 'RS0'] for c in [R0C, R1X] + CELLS}
    print('부트스트랩', elapsed())
    # 워크포워드
    cutsY = list(range(2010, 2026))
    eq = {c: real_cash(c[1], c[2]) for c in CELLS}
    sched = [(100, 'M')] * NX
    pick = {}
    for y in cutsY:
        iT = bisect_right(DSX, D(y, 12, 31)) - 1
        b = max(CELLS, key=lambda c: eq[c][iT])
        pick[y + 1] = b
        i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
        for t in range(i0, i1 + 1):
            sched[t] = (b[1], b[2])
    BW = runjobs(nw, task_w, [('W', i) for i in range(NB)], {'OOS': {('wf',): sched}})
    AGW = {k: agg(BW, 'W', range(NB), k) for k in (R0C, ('wf',))}
    print('워크포워드', elapsed())

    def front(c, e='E1'):
        return AG[(e, c)]['sh50'] > 1 + 1e-9 and AG[(e, c)]['succ'] >= AG[(e, R0C)]['succ'] - 1e-12
    wf_ok = AGW[('wf',)]['sh50'] > 1 + 1e-9 and AGW[('wf',)]['succ'] >= AGW[R0C]['succ'] - 1e-12
    J = {}
    for c in CELLS:
        nb_ = neighbors(c, CELLS)
        J[c] = {'a': AG[('E1', c)]['sh50'] > 1 + 1e-9, 'b': AG[('E1', c)]['succ'] >= AG[('E1', R0C)]['succ'] - 1e-12, 'nb': all(front(x) for x in nb_),
                'x08': front(c, 'X08'), 'x22': front(c, 'X22'), 'wf': wf_ok, 'rs': AG[('RS1', c)]['win0'] >= 0.5 - 1e-12}
        J[c]['pass'] = all(J[c].values())
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: -AG[('E1', c)]['sh50'])
    best = PASS[0] if PASS else max(CELLS, key=lambda c: (front(c), AG[('E1', c)]['sh50']))
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    r0 = AG[('E1', R0C)]
    b = AG[('E1', best)]
    line0 = ('현금 비중 리밸런싱이 계속 보유보다 나음' if PASS else '현금 비중 리밸런싱이 계속 보유보다 못함')
    KN = {'a': '①', 'b': '②', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'wf': 'WF', 'rs': '150회'}
    L_ = ['# 74단계. 현금 비중 고정 + 리밸런싱', '',
          f"**{line0}** — 최선 칸 {cname(best)}: ① 평가액 {b['sh50']:.3f}배(R0 대비) · ② 도달 {pc(b['succ'])}% (R0 {pc(r0['succ'])}%) · 원금손실 {pc(b['below'])}% (R0 {pc(r0['below'])}%) · 세후 중앙 {eok(b['med'])} (R0 {eok(r0['med'])}) · ③ 낙폭 중앙 {b['mdd50']*100:.0f}% (R0 {r0['mdd50']*100:.0f}%)", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 엔진 eng_d(부부 ISA · 현금 이자: ISA 원화 · 일반 달러) · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 기준 NORTH_STAR.md · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '① = 2033 말 세전 평가액 ÷ 같은 경로 R0(현금이 섞여 주수 대신 평가액) 중앙값. 판정: ① > R0 · 도달 ≥ R0 · 이웃(w ±10 · 옆 주기: 매월 ↔ 매분기 · ±5 ↔ ±10) 모두 ①② · 2008 · 2022 빼기 ①② · 워크포워드 ①② · 시작 150회 R0 대비 승률 50% 이상.', '',
          '| 줄 | **① 평가액 ÷ R0** E1 (E0) | R0 대비 승률 | **도달** E1 (E0) | 원금손실 | 세후 중앙 | 낙폭 중앙 | 매매 연 | 판정 |', '|---|---|---|---|---|---|---|---|---|']
    for c in [R0C, R1X] + sorted(CELLS, key=lambda c: -AG[('E1', c)]['sh50']):
        a, z = AG[('E1', c)], AG[('E0', c)]
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join(KN[k] for k in KN if not j[k]))
        L_.append(f"| {cname(c)} | **{a['sh50']:.3f}** ({z['sh50']:.3f}) | {a['win0']*100:.0f}% | **{pc(a['succ'])}** ({pc(z['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% | {a['tr']:.1f} | {jd} |")
    L_ += ['', '## 착시 검사', '', '| 줄 | 2008 뺀 판 ① · 도달 (R0) | 2022 뺀 판 ① · 도달 (R0) | 시작 150회 R0 대비 승률 E1 · E0 | 시작 150회 도달 E1 (R0) |', '|---|---|---|---|---|']
    for c in sorted(CELLS, key=lambda c: -AG[('E1', c)]['sh50'])[:8]:
        g = lambda e: f"{AG[(e, c)]['sh50']:.3f} · {pc(AG[(e, c)]['succ'])} ({pc(AG[(e, R0C)]['succ'])})"
        L_.append(f"| {cname(c)} | {g('X08')} | {g('X22')} | {AG[('RS1', c)]['win0']*100:.0f}% · {AG[('RS0', c)]['win0']*100:.0f}% | {pc(AG[('RS1', c)]['succ'])} ({pc(AG[('RS1', R0C)]['succ'])}) |")
    w_ = AGW[('wf',)]
    prev, xs = None, []
    for y, c in pick.items():
        if c != prev:
            xs.append(f"{y} {cname(c)}")
            prev = c
    L_ += ['', f"### 워크포워드 (해마다 말 1999-04 ~ 실제 날짜 2배 + 현금 누적이 가장 큰 (w, 주기) → 다음 1년 · 2011 ~ 블록 부트스트랩): ① {w_['sh50']:.3f} · 도달 {pc(w_['succ'])}% (R0 {pc(AGW[R0C]['succ'])}%) → {'유지' if wf_ok else '안 됨'}", '',
           '- 고른 칸: ' + ' → '.join(xs), '',
           '## 제가 정한 것', '',
           '1. 매월 = 21거래일마다 · 매분기 = 63거래일마다(경로에 달력 없음). ±%p 방식은 마지막으로 맞춘 날 뒤 일반계좌 2배 가격 · 현금 지수로 흐른 비율을 계산해 넘은 다음 날 맞춤(적립금이 목표 비율로 들어가 비율을 되돌리는 효과는 빼고 근사 · ISA 원화 2배는 같은 날 같이 맞춤).',
           '2. 다시 맞출 때 사고파는 비용 = 엔진 그대로(한쪽 0.05%). 일반계좌에서 팔면 그 이익은 다음 해 5월 양도세(엔진 그대로).',
           '3. 1배 상품 100% = ISA 1배(133690 식 · 환노출) · 일반 1배(QQQM 식). 2배 50% + 현금 50% 는 칸 C(50, 주기)로 같이 잼.',
           '4. 워크포워드 고르는 잣대 = 실제 날짜 2배 합성 w% + 현금 누적(적립 없음 · 비용 0.1% 왕복).', '', '## 시험', '']
    for t in TEST:
        L_.append(f"- {t['what']}: {t['got']} (기대 {t['exp']}) {'O' if t['ok'] else 'X'}")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE74_sample.md' if SAMPLE else 'STAGE74_cash_rebal.md'), L_)
    if not SAMPLE:
        _json.dump({'line0': line0, 'best': cname(best), 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AG.items()}, 'judge': {cname(c): v for c, v in J.items()}, 'wf': {str(k): v for k, v in AGW.items()}},
                   open(BASE_DIR / 'STAGE74_cash_rebal.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line0, cname(best))
    print('끝', elapsed())
