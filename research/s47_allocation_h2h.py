# -*- coding: utf-8 -*-
"""47단계. 보유 비율 맞대결 — A QQQM 100%(^NDX 신호) vs B VOO 50 + QQQM 50(v6 방식 · 슬리브별 신호 · HY 공용) vs C VOO 100%(^GSPC 신호, 참고)
-> STAGE47_allocation_h2h.md · STAGE47_allocation_h2h.json
엔진 · 비용 · 세금 · 적립 모형 = 46단계(= 45단계) 그대로, 방어 = 전부 달러 발행어음(46단계 ①).
새로 만든 것: 두 슬리브 세후 계산기(run2 · 45단계 run 을 슬리브 n 개로 늘린 것, n=1 이면 run 과 같음 — 시험) ·
경로에 SPY 수정종가 · ^GSPC 를 같은 날짜 블록으로 붙인 make_path2 · 실제 자료 7년 적립(5.67억 일정) 두 슬리브 채우기.
측정만 · 룰 숫자 변경 없음 · 봇 · 브리핑 손대지 않음.
사용: py -3.11 -B s47_allocation_h2h.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s45_lock_vol import *
from s25_lib import month_ends, win_ends

SPLIT = D(2006, 7, 1)
ISP = bisect_left(DS, SPLIT)
W_B = (0.5, 0.5)                                           # B 목표 비율 (QQQM, VOO)

# ================================================================ 실제 자료 (QQQ 달력)
_rs = R['SPY']
SPY_ADJ = ffill_lookup(dict(zip(_rs.ds, _rs.adj)), DS, None)
assert all(x is not None for x in SPY_ADJ), 'SPY 수정종가 빈 날'
_cs = cal('SPY')
_es = dict(zip(_rs.ds, _cs.exp(CUR7)))
EXP_S = [_es[d] for d in DS]                               # SPY 달력 신호(^GSPC 200일선 15일 + HY d=1) → QQQ 달력
EXP_Q = EXP                                                # ^NDX 200일선 15일 + HY d=1 (46단계와 같음)
C1Q = C1H                                                  # QQQ 1배 곡선(46단계 C1)
C1S = synth(SPY_ADJ, RATE, 1)
CD0 = [0.0] + [CIH[k] / CIH[k - 1] - 1 for k in range(1, N)]   # 달러 발행어음 일수익


def shift_left(e):
    return e[1:] + [e[-1]]


def lump(adj, exp, i0=0, cost=COST, cash=CD0):
    eq, tr = simulate(DS[i0:], adj[i0:], exp[i0:], cost, cash[i0:] if cash else None)
    return eq, tr


def combine(eqs, mode, ws=W_B, ds=DS):
    """슬리브 곡선(각자 현금 포함) → 포트 곡선. none = 리밸런싱 없음(처음 비율로 나눈 뒤 그대로) · daily = 매일 비율 맞춤 · monthly = 매월 말 비율 맞춤(비용 0)."""
    n = len(eqs[0])
    if mode == 'none':
        return [sum(w * e[t] / e[0] for w, e in zip(ws, eqs)) for t in range(n)]
    me = set(month_ends(ds)) if mode == 'monthly' else None
    out = [1.0]
    v = list(ws)
    for t in range(1, n):
        v = [x * e[t] / e[t - 1] for x, e in zip(v, eqs)]
        tot = sum(v)
        out.append(tot)
        if mode == 'daily' or t in me:
            v = [w * tot for w in ws]
    return out


def ledger(tr):
    """매도(→0) 마다 다음 매수(→1) 가격 ÷ 매도 가격 − 1: 좋은 ≤ −5% · 본전 ±5% · 가짜 ≥ +5% (43 · 44단계와 같은 셈)."""
    sells = [(d, p) for d, a, b, p in tr if b == 0]
    buys = [(d, p) for d, a, b, p in tr if b == 1]
    c = {'좋은': 0, '본전': 0, '가짜': 0, '진행 중': 0}
    rows = []
    for d, p in sells:
        nb = next(((bd, bp) for bd, bp in buys if bd > d), None)
        r = nb[1] / p - 1 if nb else None
        k = '진행 중' if r is None else ('좋은' if r <= -0.05 else ('가짜' if r >= 0.05 else '본전'))
        c[k] += 1
        rows.append((str(d), str(nb[0]) if nb else None, r, k))
    return {'n': len(sells), 'cnt': c, 'rows': rows}


# ================================================================ 적립 7년 (실제 자료 · 5.67억 일정)
AMTS = contrib_amounts(1.0, range(84))
ME = month_ends(DS)


def fill(vals, x, ws):
    """모자란 쪽 먼저: 넣은 뒤 목표(ws × 합)보다 모자란 만큼에 비례해 x 를 나눔. 팔지 않음."""
    tot = sum(vals) + x
    d = [max(0.0, w * tot - v) for w, v in zip(ws, vals)]
    s = sum(d)
    if s <= 0:
        return [w * x for w in ws]
    return [x * di / s for di in d]


def dca_windows(eqs, ws):
    """매 거래일 i 시작: i 종가 2,000만 + 그 뒤 월말 84번(45단계 금액 · s=1.0), 7년 뒤 첫 거래일 j 평가(세전). -> [(평가, 원금)]"""
    out = []
    for i, j in win_ends(DS, 7):
        a, b = bisect_right(ME, i), bisect_right(ME, j)
        mes = ME[a:b][:84]
        if len(mes) < 84:
            continue
        u = [0.0] * len(eqs)
        sch = [(i, LUMP0)] + list(zip(mes, AMTS))
        for t, x in sch:
            vals = [uu * e[t] for uu, e in zip(u, eqs)]
            for k, xx in enumerate(fill(vals, x, ws)):
                u[k] += xx / eqs[k][t]
        out.append((sum(uu * e[j] for uu, e in zip(u, eqs)), LUMP0 + sum(AMTS)))
    return out


# ================================================================ 세후 계산기 (슬리브 n 개)
def run2(Ps, CA, hss, ws, YR, MAY, sched, t0, t1, evals=()):
    """45단계 run(w2=0) 과 같은 두 계좌(ISA · 해외) × 슬리브 n 개. 슬리브마다 자기 신호 hss[s] · 자기 현금(방어 중 CA).
    적립: ISA 먼저(연 2,000만 · 누적 2억) · 나머지 해외, 슬리브 몫은 fill(모자란 쪽 먼저) 을 두 계좌에 같은 비율로. 리밸런싱 매도 없음.
    해외 매도 실현이익(슬리브 합산) 연 − 250만 → 22% → 다음 해 5월 말. 평가 = 평가액 − 해외 미납 · 미실현 세금 − ISA 9.9%."""
    n = len(Ps)
    V = [[0.0] * n for _ in range(2)]
    B = [[0.0] * n for _ in range(2)]
    C = [[0.0] * n for _ in range(2)]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    ev = {}
    evs = set(evals)
    for t in range(t0, t1 + 1):
        if t > t0:
            y = YR[t]
            rc = CA[t] / CA[t - 1]
            for s in range(n):
                h0, h1 = hss[s][t - 1], hss[s][t]
                if h0:
                    r = Ps[s][t] / Ps[s][t - 1]
                    V[0][s] *= r; V[1][s] *= r
                else:
                    C[0][s] *= rc; C[1][s] *= rc
                if h1 != h0:
                    if h1 == 0:
                        for a in (0, 1):
                            if V[a][s]:
                                pr = V[a][s] * (1 - SIDE)
                                if a == 1:
                                    gains[y] = gains.get(y, 0.0) + pr - B[a][s]
                                C[a][s] += pr
                                V[a][s] = B[a][s] = 0.0
                    else:
                        for a in (0, 1):
                            if C[a][s]:
                                V[a][s] = B[a][s] = C[a][s] * (1 - SIDE)
                                C[a][s] = 0.0
        x = sched.get(t)
        if x:
            y = YR[t]
            room = max(0.0, min(x, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            xo = x - room
            vals = [V[0][s] + V[1][s] + C[0][s] + C[1][s] for s in range(n)]
            for s, xs in enumerate(fill(vals, x, ws)):
                f = xs / x
                for a, amt in ((0, room * f), (1, xo * f)):
                    if amt:
                        if hss[s][t]:
                            V[a][s] += amt; B[a][s] += amt
                        else:
                            C[a][s] += amt
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                cs = sum(C[1])
                if cs >= T:
                    if cs:
                        f = 1 - T / cs
                        C[1] = [c * f for c in C[1]]
                else:
                    rem = T - cs
                    C[1] = [0.0] * n
                    vs = sum(V[1])
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        V[1] = [v * f for v in V[1]]
                        B[1] = [b * f for b in B[1]]
        if t in evs:
            tot = sum(V[0]) + sum(V[1]) + sum(C[0]) + sum(C[1])
            gl = dict(gains)
            y = YR[t]
            gl[y] = gl.get(y, 0.0) + sum(V[1][s] - B[1][s] for s in range(n))
            owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
            ti = isa_tax(sum(V[0]) + sum(C[0]) - prin_i)
            ev[t] = tot - owed - ti
    return ev


# ================================================================ 경로 (QQQ 풀 + 같은 날짜 SPY · ^GSPC)
RSA = [SPY_ADJ[k] / SPY_ADJ[k - 1] - 1 for k in range(1, N)]


def make_path2(js, Lb):
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = PI_Q
    adj, close, hy, rt, sadj, spx = [1.0], [c0], [h0], [RATE[0]], [1.0], [s0]
    for j in js:
        for k in range(j, j + Lb):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            sadj.append(sadj[-1] * (1 + RSA[k]))
            spx.append(spx[-1] * (1 + rs[k]))
        rt.extend(rr[j:j + Lb])
        if len(adj) >= NP:
            break
    return adj[:NP], close[:NP], hy[:NP], rt[:NP], sadj[:NP], spx[:NP]


def boot47(arg):
    pid, Lb = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt, sadj, spx = make_path2(js, Lb)
    cq, cs = synth(adj, rt, 1), synth(sadj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq, hs_ = path_signals(close, hy), path_signals(spx, hy)
    out = {'A': run(cq, cq, ci, hq, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0],
           'C': run(cs, cs, ci, hs_, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0],
           'B': run2([cq, cs], ci, [hq, hs_], W_B, YRB, MAYB, SC40, K0, E33, evals=[E33])[E33]}
    if pid < 20:
        out['A1'] = run2([cq], ci, [hq], (1.0,), YRB, MAYB, SC40, K0, E33, evals=[E33])[E33]
        out['C1'] = run2([cs], ci, [hs_], (1.0,), YRB, MAYB, SC40, K0, E33, evals=[E33])[E33]
        out['B10'] = run2([cq, cs], ci, [hq, hs_], (1.0, 0.0), YRB, MAYB, SC40, K0, E33, evals=[E33])[E33]
        if Lb == BLOCK:
            a0, c0_, h0_, r0 = make_path(js, Lb)
            out['same_path'] = max(abs(a0[k] - adj[k]) for k in range(NP)) + max(abs(c0_[k] - close[k]) for k in range(NP))
    return (pid, Lb), out


STEP1 = [
    '| 문서 | 비교한 구성 | 기간 | 지표 | 숫자 (QQQ 100 / 50:50) | 우리 기준(세후 도달, N=9.58억)으로 잰 것인가 |', '|---|---|---|---|---|---|',
    '| DECISION_5050 (근거 QQQ_MIX_STUDY 08-08) | QQQ 0 · 30 · 50 · 100%, 슬리브 분리 신호, 매일 비율 맞춤 근사 | 1999-04~ | CAGR · MDD · Calmar · 침수 · 2033 플랜 최악 | 14.45 / 12.27% · −19.6 / −15.0% · 0.74 / **0.82** · 3.4 / 2.9년 · 10.1 / 9.9억 | 아니오(Calmar · 세전 · 부트스트랩 없음) |',
    '| STAGE11C | SPY/QQQ 100/0 ~ 0/100 × d, 매월 비율 맞춤, 현금 이자 0 | 1999-04~ (d=15) | CAGR · MDD · Calmar · 7년 적립 최악 | 13.46 / 11.38% · −18.4 / −17.4% · **0.73** / 0.66 · 1.07 / 1.09 | 아니오(세전 · 이자 0 · 리밸런싱 매도 있음) |',
    '| STAGE10 | 룰 QQQ vs 룰 50/50 적립 롤링 | 2010-02~ · 2006-06~ | 7년 적립 최악 비율 | 1.39 / 1.37 · 1.30 / 1.31 | 아니오(세전 · 1999 없음) |',
    '| STAGE11B | 50/50 안 매도 방식 비교 | 1999-04~ | Calmar · MDD | QQQ 100 비교 없음 | 아니오 |',
    '| STAGE18 | SPY/QQQ 30/70 · 50/50 | 2006-06~ | Calmar · 적립 | QQQ 100 없음 | 아니오 |',
    '| STAGE19 · 19B | 룰 QLD · 룰 QQQ · 룰 VOO30/QLD70 · 룰 SPY | 2006~ / 1997~ | 7년 일시금 · 적립 | VOO+QQQ 50:50 없음 | 아니오 |',
    '| STAGE30 | 룰 QQQ 고정 vs 갈아타기 U1 {QQQ, SPY} | 2004-11~ | Calmar · 적립 · 부트 · 세후 | 0.697 vs 0.810(L=1) · 세후 중앙 −0.7~−1.0억 → 기각 | 아니오(고정 혼합 아님) |',
    '| STAGE35 | QQQ+룰 vs 주식 · 채권 · 현금 고정 비율 | 2002-07~ | Calmar · 적립 | SPY 참고만 | 아니오(VOO 혼합 아님) |',
    '| HANDOFF 11-11 · RESULTS 11-09 | "자산: QQQM 100%" | — | — | 50:50 대비 근거 없음(QLD 철회 사유만) | 아니오 |',
    '| 10/12 verify_4axes | — | — | — | **기록 없음**(C:\\dev\\invest 전체 · 커밋 기록에 없음) | — |',
    '', '**1단계 결론: 맞대결 측정 없음** → 2단계 측정.']


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j46 = _json.load(open(BASE_DIR / 'STAGE46_defense_asset.json', encoding='utf-8'))
    # ---------------------------------------------------------------- (1)(2) 거치식
    eqA, trA = lump(C1Q, EXP_Q)
    eqC, trC = lump(C1S, EXP_S)
    eqB = combine([eqA, eqC], 'none')
    CUR = {'A': eqA, 'B': eqB, 'C': eqC}
    LUMP = {}
    for k, eq in CUR.items():
        m = metrics(DS, eq)
        m1 = metrics(DS[:ISP + 1], eq[:ISP + 1])
        m2 = metrics(DS[ISP:], eq[ISP:])
        LUMP[k] = {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'uw': m['uw_years'], 'final': eq[-1],
                   's1': (m1['cagr'], m1['mdd']), 's2': (m2['cagr'], m2['mdd'])}
    addt('A 1999-04~ 거치 끝값 = 46단계 ① 1999-04~ 끝값 (상대 1e-9)', eqA[-1], j46['lump']['1|1999-04~']['final'], 1e-9 * eqA[-1])
    addt('A 1999-04~ 거치 CAGR = 46단계 ① 14.1% (1e-9)', LUMP['A']['cagr'], j46['lump']['1|1999-04~']['cagr'], 1e-9)
    LEDG = {'A': ledger(trA), 'C': ledger(trC)}
    # Calmar 순위 뒤집힘 설명: 같은 슬리브 곡선 · 가정만 바꿈
    FLIP = []
    for cash_nm, cash in (('발행어음(DTB3−0.4%p)', CD0), ('이자 0', None)):
        for tim_nm, sh in (('다음 날 종가 체결(우리)', False), ('하루 빠른 체결(9월 연구 방식)', True)):
            ea = lump(C1Q, shift_left(EXP_Q) if sh else EXP_Q, cash=cash)[0]
            ec = lump(C1S, shift_left(EXP_S) if sh else EXP_S, cash=cash)[0]
            ma = metrics(DS, ea)
            for mode in ('daily', 'monthly', 'none'):
                mb = metrics(DS, combine([ea, ec], mode))
                FLIP.append({'cash': cash_nm, 'timing': tim_nm, 'rebal': mode, 'A': (ma['cagr'], ma['mdd'], ma['calmar']),
                             'B': (mb['cagr'], mb['mdd'], mb['calmar'])})
    print('거치식 완료', elapsed())
    # ---------------------------------------------------------------- (3) 적립 7년 (실제 자료 · 세전)
    DCA = {}
    for k, eqs, ws in (('A', [eqA], (1.0,)), ('B', [eqA, eqC], W_B), ('C', [eqC], (1.0,))):
        res = dca_windows(eqs, ws)
        v = [x for x, _ in res]
        DCA[k] = {'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5), 'n': len(v), 'prin': res[0][1],
                  'worst_start': str(DS[[i for i, j in win_ends(DS, 7)][v.index(min(v))]]) if False else None}
    t10 = dca_windows([eqA, eqC], (1.0, 0.0))
    addt('B 적립 계산기에 비율 (1, 0) = A 적립 최악 (상대 1e-12)', min(x for x, _ in t10), DCA['A']['worst'], 1e-12 * DCA['A']['worst'])
    addt('적립 원금 = 45단계 원금 5.67억 (PRIN40 · 1원)', DCA['A']['prin'], PRIN40, 1.0)
    print('적립 완료', elapsed())
    # ---------------------------------------------------------------- (4)(5) 세후 부트스트랩
    blocks()
    args = [(i, Lb) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot47, args, chunksize=8))
    else:
        BR = dict(boot47(a) for a in args)
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT, PAIR = {}, {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        BT[Lb] = {k: {'succ': pr([r[k] for r in rs_], lambda x: x >= NEED35), 'below': pr([r[k] for r in rs_], lambda x: x < PRIN40),
                      'p10': q([r[k] for r in rs_], .1), 'p50': q([r[k] for r in rs_], .5)} for k in ('A', 'B', 'C')}
        PAIR[Lb] = {'d_succ': BT[Lb]['A']['succ'] - BT[Lb]['B']['succ'], 'd_below': BT[Lb]['A']['below'] - BT[Lb]['B']['below'],
                    'onlyA': pr(rs_, lambda r: r['A'] >= NEED35 > r['B']), 'onlyB': pr(rs_, lambda r: r['B'] >= NEED35 > r['A']),
                    'A_gt': pr(rs_, lambda r: r['A'] > r['B']), 'med_diff': q([r['A'] - r['B'] for r in rs_], .5)}
        zs = [r for r in rs_ if 'A1' in r]
        addt(f"블록 {Lb}: run2 슬리브 1개(QQQ) = 45단계 run (경로 {len(zs)}개 · 세후 최대 차 · 원)", max(abs(r['A1'] - r['A']) for r in zs), 0.0, 1e-3)
        addt(f"블록 {Lb}: run2 슬리브 1개(SPY) = 45단계 run (경로 {len(zs)}개 · 세후 최대 차 · 원)", max(abs(r['C1'] - r['C']) for r in zs), 0.0, 1e-3)
        addt(f"블록 {Lb}: run2 두 슬리브 비율 (1, 0) = A (경로 {len(zs)}개 · 세후 최대 차 · 원)", max(abs(r['B10'] - r['A']) for r in zs), 0.0, 1e-3)
        if Lb == BLOCK:
            addt('블록 252: make_path2 의 QQQ · ^NDX = 45단계 make_path (경로 20개 · 최대 차)', max(r['same_path'] for r in zs), 0.0, 1e-9)
    if not SAMPLE:
        addt('블록 252 A 세후 도달(9.58억) = 45단계 22.4% (json)', BT[BLOCK]['A']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('블록 252 A 원금 손실 = 45단계 4.0% (json)', BT[BLOCK]['A']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    # ---------------------------------------------------------------- 사전 등록 판정
    P2, P5 = PAIR[BLOCK], PAIR[504]
    ca = P2['d_succ'] >= 0.05 - 1e-12
    cb = P2['d_below'] <= 0.02 + 1e-12
    cc = DCA['A']['worst'] >= 0.9 * DCA['B']['worst']
    cd = (P5['d_succ'] > 0) == (P2['d_succ'] > 0) and P5['d_succ'] != 0
    OK = ca and cb and cc and cd
    JL = ('A 유지. 근거 확보' if OK else 'A의 근거 부족') + \
        f" — a 도달 차 {P2['d_succ']*100:+.1f}%p({'≥' if ca else '<'} +5%p) · b 원금손실 차 {P2['d_below']*100:+.1f}%p({'≤' if cb else '>'} +2%p) · " \
        f"c 적립 최악 A/B {DCA['A']['worst']/DCA['B']['worst']:.3f}({'≥' if cc else '<'} 0.90) · d 504일 블록 도달 차 {P5['d_succ']*100:+.1f}%p({'부호 유지' if cd else '부호 안 유지'})"
    # 뒤집힘 한 줄
    def fl(cash, tim, mode):
        return next(f for f in FLIP if f['cash'] == cash and f['timing'] == tim and f['rebal'] == mode)
    our = fl('발행어음(DTB3−0.4%p)', '다음 날 종가 체결(우리)', 'none')
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    NM = {'A': 'A QQQM 100%', 'B': 'B VOO 50 + QQQM 50', 'C': 'C VOO 100% (참고)'}
    npass = sum(t['ok'] for t in TEST)
    L = ['# 47단계. 보유 비율 맞대결 — QQQM 100% vs VOO 50 + QQQM 50', '',
         f"## 판정: **{JL}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 룰 = 8월 룰 고정 · 방어 = 전부 달러 발행어음 · 부트스트랩 {NB}경로 × 블록 252 · 504 · **측정만 · 봇 · 브리핑 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록(결과 보기 전 고정): 뒤집힌 쪽은 9/13 의 50:50 → 증명 책임은 A. A 가 B 대비 a 도달 확률 +5%p 이상 · b 원금손실 확률 +2%p 넘게 나빠지지 않음 · c 7년 적립 최악값 B 의 90% 이상 · d 504일 블록에서 a 의 부호 유지 — 모두 만족해야 "A 유지. 근거 확보", 하나라도 미달이면 "A의 근거 부족". 보류 판정 없음.', '',
         '## 1단계. 기록 확인', ''] + STEP1 + ['',
         '## 2단계. A · B · C 비교', '',
         '| 구성 | CAGR | MDD | Calmar | 매도(좋은/본전/가짜) | 1999-04~2006-06 CAGR · MDD | 2006-07~ CAGR · MDD | 적립 7년 최악 / 하위10% / 중앙 | 도달 | 원금손실 | 도달 · 원금손실 (504일 블록) |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
    for k in ('A', 'B', 'C'):
        x, d_ = LUMP[k], DCA[k]
        if k == 'B':
            la, lc = LEDG['A'], LEDG['C']
            sl = f"QQQM 몫 {la['n']}({la['cnt']['좋은']}/{la['cnt']['본전']}/{la['cnt']['가짜']}) + VOO 몫 {lc['n']}({lc['cnt']['좋은']}/{lc['cnt']['본전']}/{lc['cnt']['가짜']}) — 각 절반 매도"
        else:
            lg = LEDG[k]
            sl = f"{lg['n']}({lg['cnt']['좋은']}/{lg['cnt']['본전']}/{lg['cnt']['가짜']})" + (f" · 진행 중 {lg['cnt']['진행 중']}" if lg['cnt']['진행 중'] else '')
        L.append(f"| {NM[k]} | {pc_(x['cagr'])} | {pc_(x['mdd'])} | **{x['calmar']:.2f}** | {sl} | {pc_(x['s1'][0])} · {pc_(x['s1'][1])} | {pc_(x['s2'][0])} · {pc_(x['s2'][1])} | "
                 f"{eok(d_['worst'])} / {eok(d_['p10'])} / {eok(d_['p50'])} | **{pc_(BT[BLOCK][k]['succ'])}** | {pc_(BT[BLOCK][k]['below'])} | {pc_(BT[504][k]['succ'])} · {pc_(BT[504][k]['below'])} |")
    L += ['',
          '- 거치식 = 1억 · 1999-04-01 시작 · 왕복 0.1% · 방어 중 달러 발행어음 이자(46단계 ① 과 같은 곡선 — A 끝값 재현 시험). B = 시작일에 반반 나눈 뒤 **리밸런싱 없음**(각 슬리브는 자기 신호로 팔고 사며 판 돈은 그 슬리브 현금으로 남음).',
          f"- 구간 = 같은 곡선을 2006-07-01 에서 자름(앞 구간은 1999-04-01 ~ {DS[ISP]}).",
          f"- 적립 7년 = 실제 자료 매 거래일 시작 {DCA['A']['n']}창 · 45단계 일정(시작 2,000만 + 월말 84번, 원금 {eok(DCA['A']['prin'])}) · 세전 · 비용 반영 곡선. B 는 적립금을 모자란 쪽 먼저(팔지 않음).",
          f"- 도달 · 원금손실 = 45단계 세후 엔진(ISA · 해외 · 22% · 9.9% · 2033 말 · 9.58억 · 원금 {eok(PRIN40)}) · 표준 QQQ 풀(45단계와 같은 1,000경로 — A 22.4% · 4.0% 재현) 에 SPY 수정종가 · ^GSPC 를 **같은 날짜 블록**으로 붙여 A · B · C 를 같은 경로로 짝지음. 504일 블록 = 45단계 blocks_L(504) 시드.", '',
          '## 짝 비교 (같은 경로)', '',
          '| 항목 | 블록 252 | 블록 504 |', '|---|---|---|',
          f"| 도달 A → B (A − B) | {pc_(BT[BLOCK]['A']['succ'])} → {pc_(BT[BLOCK]['B']['succ'])} (**{pp_(P2['d_succ'])}**) | {pc_(BT[504]['A']['succ'])} → {pc_(BT[504]['B']['succ'])} (**{pp_(P5['d_succ'])}**) |",
          f"| 원금 손실 A · B (A − B) | {pc_(BT[BLOCK]['A']['below'])} · {pc_(BT[BLOCK]['B']['below'])} ({pp_(P2['d_below'])}) | {pc_(BT[504]['A']['below'])} · {pc_(BT[504]['B']['below'])} ({pp_(P5['d_below'])}) |",
          f"| A만 도달 / B만 도달 경로 | {pc_(P2['onlyA'])} / {pc_(P2['onlyB'])} | {pc_(P5['onlyA'])} / {pc_(P5['onlyB'])} |",
          f"| A 가 B 보다 세후 큰 경로 | {pc_(P2['A_gt'])} | {pc_(P5['A_gt'])} |",
          f"| 세후 차(A − B) 중앙 | {P2['med_diff']/1e4:,.0f}만 원 | {P5['med_diff']/1e4:,.0f}만 원 |",
          f"| 하위 10% A / B / C | {eok(BT[BLOCK]['A']['p10'])} / {eok(BT[BLOCK]['B']['p10'])} / {eok(BT[BLOCK]['C']['p10'])} | {eok(BT[504]['A']['p10'])} / {eok(BT[504]['B']['p10'])} / {eok(BT[504]['C']['p10'])} |",
          f"| 중앙 A / B / C | {eok(BT[BLOCK]['A']['p50'])} / {eok(BT[BLOCK]['B']['p50'])} / {eok(BT[BLOCK]['C']['p50'])} | {eok(BT[504]['A']['p50'])} / {eok(BT[504]['B']['p50'])} / {eok(BT[504]['C']['p50'])} |", '',
          '## 판정 항목', '',
          '| 항목 | 기준 | 값 | 결과 |', '|---|---|---|---|',
          f"| a 도달 확률 (블록 252, A − B) | ≥ +5%p | {pp_(P2['d_succ'])} | {'통과' if ca else '미달'} |",
          f"| b 원금손실 확률 (A − B) | ≤ +2%p | {pp_(P2['d_below'])} | {'통과' if cb else '미달'} |",
          f"| c 7년 적립 최악 A ÷ B | ≥ 0.90 | {DCA['A']['worst']/DCA['B']['worst']:.3f} ({eok(DCA['A']['worst'])} ÷ {eok(DCA['B']['worst'])}) | {'통과' if cc else '미달'} |",
          f"| d 504일 블록 도달 차 부호 | a 와 같은 부호 | {pp_(P5['d_succ'])} (252: {pp_(P2['d_succ'])}) | {'통과' if cd else '미달'} |", '',
          '## 9월 문서와 11단계의 Calmar 순위가 반대인 이유 (이번 엔진 · 같은 슬리브 곡선 · 가정만 바꿈)', '',
          'FLIPLINE', '',
          '| 현금 | 체결 | B 비율 맞춤 | A CAGR / MDD / Calmar | B CAGR / MDD / Calmar | Calmar 위 |', '|---|---|---|---|---|---|']
    for f in FLIP:
        a_, b_ = f['A'], f['B']
        L.append(f"| {f['cash']} | {f['timing']} | {dict(daily='매일', monthly='매월 말', none='없음')[f['rebal']]} | {pc_(a_[0])} / {pc_(a_[1])} / {a_[2]:.2f} | {pc_(b_[0])} / {pc_(b_[1])} / {b_[2]:.2f} | {'A' if a_[2] > b_[2] else 'B'} |")
    L += ['', '- 9월 연구(QQQ_MIX_STUDY) 가정 = 매일 비율 맞춤 · ^IRX 이자 · 하루 빠른 체결(신호 다음 날 수익부터) · HY 지연 0일 · 비용 0 · QQQ 보수 −0.12%p. 11단계(11C) = 매월 말 비율 맞춤 · 이자 0 · 다음 날 종가 체결 · 비용 0. 표는 그중 현금 · 체결 · 비율 맞춤 세 가지만 이번 엔진에서 바꿔 본 것(비용 0.1% · HY d=1 은 고정).', '',
          '## 정의', '',
          '- A = QQQ 1배(QQQM 대리) · 신호 ^NDX 200일선 아래 15일 · HY 126일 저점 +1.0%p 5일(20일 전 비교) · 복귀 15일 · 20일 · HY d=1 · 신호 다음 날 종가 체결 (v7 · 46단계 ① 과 같음).',
          '- B = QQQ 슬리브(A 신호) 50 + SPY 슬리브(VOO 대리 · ^GSPC 200일선 같은 숫자 + HY 공용) 50. 한쪽만 방어면 그 슬리브만 발행어음. 리밸런싱 매도 없음, 적립금은 모자란 쪽 먼저.',
          '- C = SPY 1배 · ^GSPC 신호 + HY (참고).', '',
          '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **VOO 대리 = SPY 수정종가**(VOO 2010-09 상장 · 11 · 19단계와 같음), QQQM 대리 = QQQ. 보수 차(QQQM 0.15% · VOO 0.03% vs QQQ 0.20% · SPY 0.09%)는 넣지 않음 — 두 쪽 다 실제보다 조금 낮게 잡힘.',
          '2. **거치식 B 는 리밸런싱 없음**(지시 "리밸런싱 매도 없음" 을 거치식에도 적용 → 27년 동안 비율이 흘러감). 매일 · 매월 맞춤 값은 뒤집힘 표에 같이 냄.',
          '3. **B 매도 횟수** = 슬리브별로 따로 셈(QQQM 몫 매도 = A 의 매도와 같은 날 · VOO 몫 매도 = C 의 매도와 같은 날). 판정(좋은/본전/가짜)은 그 슬리브 자산 가격.',
          '4. **적립 7년(3)** = 원금 5.67억(45단계 일정: 시작 2,000만 + 월 320만+7만×해 · 2월 인센) 을 실제 자료 매 거래일 시작 창에 넣음, 세전. 46단계(3) 의 300만 · 3,300만 일정과 금액이 달라 46단계 숫자와 직접 비교 안 됨 — 지시의 "원금 5.67억" 을 따름. B 의 적립금 나누기: 넣은 뒤 50:50 목표보다 모자란 만큼에 비례(한쪽만 모자라면 그쪽에 전부).',
          '5. **세후(4)(5)** = 45단계 run 을 슬리브 n 개로 늘린 run2. 적립금은 ISA 먼저 · 나머지 해외, 슬리브 몫은 두 계좌에 같은 비율. 해외 양도차익은 두 슬리브 합산 · 연 250만 공제. ISA 안에서도 두 슬리브(국내 상장 S&P500 · 나스닥100 ETF 가정) 같은 9.9% 모형. 환율 없음(45단계 그대로).',
          '6. **504일 블록** = 45단계 blocks_L(504)(시드 SEED+45) — 252일과 다른 경로. 판정 d 는 "504일에서도 A − B 의 부호가 252일과 같고 0 이 아님".',
          '7. **원금손실** = 2033 말 세후 < 원금 5.67억(45 · 46단계와 같음).', '',
          f"실행 {elapsed()}", '']
    order = [('발행어음(DTB3−0.4%p)', '다음 날 종가 체결(우리)', 'daily'), ('발행어음(DTB3−0.4%p)', '다음 날 종가 체결(우리)', 'monthly'), ('발행어음(DTB3−0.4%p)', '다음 날 종가 체결(우리)', 'none'),
             ('이자 0', '다음 날 종가 체결(우리)', 'monthly'), ('발행어음(DTB3−0.4%p)', '하루 빠른 체결(9월 연구 방식)', 'daily')]
    FL_SUM = {f"{c}|{t}|{m}": fl(c, t, m) for c, t, m in order}
    L = [x if x != 'FLIPLINE' else 'FLIPLINE_PENDING' for x in L]
    OUT = BASE_DIR / ('STAGE47_sample.md' if SAMPLE else 'STAGE47_allocation_h2h.md')
    write_md(OUT, L)
    _json.dump({'judge': JL, 'ok': OK, 'crit': {'a': ca, 'b': cb, 'c': cc, 'd': cd}, 'pair': {str(k): v for k, v in PAIR.items()},
                'boot': {str(k): v for k, v in BT.items()}, 'lump': LUMP, 'ledger': {k: {'n': v['n'], 'cnt': v['cnt'], 'rows': v['rows']} for k, v in LEDG.items()},
                'dca': DCA, 'flip': FLIP, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE47_sample.json' if SAMPLE else 'STAGE47_allocation_h2h.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JL)
    for f in FLIP:
        print(f['cash'], f['timing'], f['rebal'], 'A %.3f B %.3f' % (f['A'][2], f['B'][2]))
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
