# -*- coding: utf-8 -*-
"""57단계. 영상 전략(2배 + 현금 사다리) vs 그냥 고정 배율 — 측정만. 봇 · 룰 변경 없음.
본: V = 적립금 (1−x) 2배 · x 예비(달러 발행어음) · 2배 고점 대비 −10/−20/−30% 에 남은 예비의 10/20/30% · 신고가면 계단 처음으로. x = 20/25/30/40%.
추가 1: x 10~40% × (y, z) 직선 풀기 5쌍 + 영상 계단 × 상품 1배 · 2배 × 룰 없음 · 8월 룰.
추가 2: 1985~ 합성 2배 워크포워드(15년 고르기 → 5년 적용). 추가 3: 매일 사기 vs 매달 사기. 추가 4: 일시금 2,000만을 예비로 시작.
엔진 = 45 · 46단계 세후 엔진(run)을 버킷 4개(ISA 1배 · ISA 2배 · 해외 1배 · 해외 2배) + 계좌별 예비 현금으로 늘린 eng. x = 0 이면 run 과 같음(시험).
사용: py -3.11 -B s57_video_ladder.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s50_tqqq_dip import *
from s50_tqqq_dip import bisect_left, bisect_right

XS = [0.10, 0.20, 0.30, 0.40]
XV = [0.20, 0.25, 0.30, 0.40]
PAIRS = [(-0.10, -0.30), (-0.10, -0.50), (-0.20, -0.40), (-0.20, -0.60), (-0.30, -0.50)]
LADS = PAIRS + ['V']
VERS = ['N', 'R']
VNAME = {'N': '룰 없음', 'R': '8월 룰'}
KS_ = [0.40, 0.30, 0.20, 0.10]
FEE2 = 0.0095
INF = float('inf')
LBS2 = [252, 504]
PN = {(-0.10, -0.30): (0, 0), (-0.10, -0.50): (0, 2), (-0.20, -0.40): (1, 1), (-0.20, -0.60): (1, 3), (-0.30, -0.50): (2, 2)}
PADJ = {PAIRS[0]: [PAIRS[1], PAIRS[2]], PAIRS[1]: [PAIRS[0], PAIRS[2], PAIRS[3]], PAIRS[2]: [PAIRS[0], PAIRS[1], PAIRS[3], PAIRS[4]],
        PAIRS[3]: [PAIRS[1], PAIRS[2], PAIRS[4]], PAIRS[4]: [PAIRS[2], PAIRS[3]]}


def lname(l):
    return '영상 계단' if l == 'V' else f"{int(round(l[0]*100))}~{int(round(l[1]*100))}%"


def cname(c):
    """c = (상품 1|2, 판 N|R, x, 사다리)"""
    return f"{c[0]}배 · {lname(c[3])} · x={int(round(c[2]*100))}% · {VNAME[c[1]]}"


# ================================================================ 사다리
def lad_s(lad, m):
    """에피소드 안 최저 낙폭 m(≤0) → 예비 중 풀린 몫(누적). 영상: 10% · 28% · 49.6%(남은 예비의 10 · 20 · 30%). 직선: y 에서 0 → z 에서 1."""
    if lad == 'V':
        return 0.496 if m <= -0.30 else 0.28 if m <= -0.20 else 0.10 if m <= -0.10 else 0.0
    y, z = lad
    if m > y:
        return 0.0
    return min(1.0, (y - m) / (y - z))


def ddser(c):
    pk, out = 0.0, []
    for v in c:
        pk = max(pk, v)
        out.append(v / pk - 1)
    return out


# ================================================================ 엔진
def eng(Pb, CA, hsb, FX, YR, MAY, sched, t0, t1, w=0.0, x=0.0, lad=None, ddl=None, lp=1, lumpres=False, steer=None, ev_t=None, end_fx=None,
        isa=None, track=False, log=None):
    """두 계좌(0 ISA · 1 해외) × 두 벌(0 1배 · 1 2배) = 버킷 b = 2·계좌 + 벌. 버킷마다 가격 Pb[b] · 신호 hsb[b](t 종가 뒤 보유 1 / 현금 0).
    달러 단위로 들고 원화로 적립 · 세금 · 평가(FX None 이면 1). 적립: ISA 2,000만(누적 2억) 먼저 · 나머지 해외 → 계좌마다 x 는 예비 현금 R, 나머지는 2배 w · 1배 1−w
    (steer 날이면 그 계좌 2배 비중이 w 에 가깝도록 새 돈만 나눔). 예비는 사다리(lad)로 벌 lp 에: 낙폭 ddl[t−1] 의 에피소드 최저 → lad_s 목표 → 늘어난 만큼
    '남은 예비의 (s'−s)/(1−s)' 를 t 종가에 삼(신고가 ddl ≥ 0 이면 처음으로). 8월 룰 판에선 해외 lp 버킷이 보유일 때만 풂(못 푼 계단은 표시가 남아 보유 복귀 날 풂).
    lumpres = t0 일시금 전부 예비. 해외 매도 실현이익 → 다음 해 5월 22%(해외 현금 → 예비 → 주식 순). 평가 = 세후(해외 미실현 · 미납 세금 · ISA 9.9% 뺌)."""
    ISAY, ISAC = isa or (ISA_YEAR, ISA_CAP)
    V = [0.0, 0.0, 0.0, 0.0]
    C = [0.0, 0.0, 0.0, 0.0]
    B = [0.0, 0.0, 0.0, 0.0]
    R = [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = pf = 0.0
    m = s = 0.0
    peak = pp_ = 0.0
    mdd = 0.0
    n20 = nd = 0
    rsum = 0.0
    lsA = lsS = 0.0
    nl = 0
    lmin, lmax = INF, -INF
    res = None
    hl = hsb[2 + lp]
    for t in range(t0, t1 + 1):
        fx = FX[t] if FX else 1.0
        y = YR[t]
        if t > t0:
            rc = CA[t] / CA[t - 1]
            for b in range(4):
                hb = hsb[b]
                h0 = hb[t - 1]
                if h0:
                    if V[b]:
                        V[b] *= Pb[b][t] / Pb[b][t - 1]
                elif C[b]:
                    C[b] *= rc
                if hb[t] != h0:
                    if h0:
                        if V[b]:
                            pr = V[b] * (1 - SIDE)
                            if b >= 2:
                                gains[y] = gains.get(y, 0.0) + pr * fx - B[b]
                            C[b] += pr
                            V[b] = B[b] = 0.0
                    elif C[b]:
                        v = C[b] * (1 - SIDE)
                        V[b] += v
                        B[b] += v * fx
                        C[b] = 0.0
            R[0] *= rc
            R[1] *= rc
            if lad is not None:
                d = ddl[t - 1]
                if d >= 0:
                    m = s = 0.0
                elif d < m:
                    m = d
                if hl[t] and s < 1.0:
                    sn = lad_s(lad, m)
                    if sn > s + 1e-12:
                        f = 1.0 if sn >= 1.0 else (sn - s) / (1 - s)
                        tot_b = 0.0
                        for a in (0, 1):
                            amt = R[a] * f
                            if amt > 0:
                                R[a] -= amt
                                v = amt * (1 - SIDE)
                                bb = 2 * a + lp
                                V[bb] += v
                                B[bb] += v * fx
                                tot_b += amt
                        if log is not None:
                            log.append((t, tot_b, sn))
                        s = sn
        a_ = sched.get(t)
        if a_:
            room = max(0.0, min(a_, ISAY - used.get(y, 0.0), ISAC - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for acc, amt in ((0, room), (1, a_ - room)):
                if not amt:
                    continue
                if lumpres and t == t0:
                    R[acc] += amt / fx
                    continue
                if x:
                    r_ = amt * x
                    R[acc] += r_ / fx
                    amt -= r_
                if steer is not None and t in steer:
                    v1 = (V[2 * acc] + C[2 * acc]) * fx
                    v2 = (V[2 * acc + 1] + C[2 * acc + 1]) * fx
                    a2 = min(amt, max(0.0, w * (v1 + v2 + amt) - v2))
                else:
                    a2 = amt * w
                for p_, am in ((0, amt - a2), (1, a2)):
                    if am:
                        bb = 2 * acc + p_
                        if hsb[bb][t]:
                            V[bb] += am / fx
                            B[bb] += am
                        else:
                            C[bb] += am / fx
            pf += a_
        if t in MAY and t > t0:
            g = gains.pop(y - 1, None)
            if g is not None and g > DEDUCT:
                T_ = (g - DEDUCT) * TAX_RATE
                pf -= T_
                cs = (C[2] + C[3] + R[1]) * fx
                if cs >= T_:
                    if cs:
                        f = 1 - T_ / cs
                        C[2] *= f; C[3] *= f; R[1] *= f
                else:
                    rem = T_ - cs
                    C[2] = C[3] = R[1] = 0.0
                    vs = (V[2] + V[3]) * fx
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        V[2] *= f; V[3] *= f; B[2] *= f; B[3] *= f
        if track:
            vsum = V[0] + V[1] + V[2] + V[3]
            tot = (vsum + C[0] + C[1] + C[2] + C[3] + R[0] + R[1]) * fx
            if tot > 0:
                ref = peak + (pf - pp_)
                if tot >= ref:
                    peak, pp_ = tot, pf
                else:
                    dd_ = tot / ref - 1
                    if dd_ < mdd:
                        mdd = dd_
                    if dd_ <= -0.20:
                        n20 += 1
                nd += 1
                rsum += (R[0] + R[1]) * fx / tot
                if hsb[3][t] and vsum > 0:
                    lv = V[0] + V[2] + 2 * (V[1] + V[3])
                    lS = lv / vsum
                    lsS += lS
                    lsA += lv * fx / tot
                    nl += 1
                    if lS < lmin:
                        lmin = lS
                    if lS > lmax:
                        lmax = lS
        if t == ev_t:
            fe = end_fx if end_fx is not None else fx
            va = [(V[2 * a] + V[2 * a + 1] + C[2 * a] + C[2 * a + 1] + R[a]) * fe for a in (0, 1)]
            gl = dict(gains)
            gl[y] = gl.get(y, 0.0) + (V[2] + V[3]) * fe - B[2] - B[3]
            owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
            ti = isa_tax(va[0] - prin_i)
            res = {'at': va[0] + va[1] - owed - ti, 'pre': va[0] + va[1], 'stk': (V[0] + V[1] + V[2] + V[3]) * fe}
    if res is None:
        res = {}
    if track:
        res.update({'mdd': mdd, 'f20': n20 / nd if nd else 0.0, 'rho': rsum / nd if nd else 0.0, 'levA': lsA / nl if nl else 0.0,
                    'levS': lsS / nl if nl else 0.0, 'lmin': lmin if nl else None, 'lmax': lmax if nl else None})
    return res


# ================================================================ 칸 정의
GRID = [(p, v, x, l) for p in (1, 2) for v in VERS for x in XS for l in LADS]
MAINV = [(2, v, x, 'V') for v in VERS for x in XV]
CELLS = GRID + [c for c in MAINV if c not in GRID]
FIX = [('F', v, w) for v in VERS for w in WS_]
KASH = [('K', v, c) for v in VERS for c in KS_]
EXTRA = [('D', v, k) for v in VERS for k in ('V25', 'F15')] + [('LR', v, p) for v in VERS for p in (1, 2)]


def cell_args(c):
    """-> (w, x, lad, lp, lumpres)"""
    if c[0] == 'F':
        return c[2], 0.0, None, 1, False
    if c[0] == 'K':
        return 0.0, c[2], None, 0, False
    if c[0] == 'LR':
        return float(c[2] - 1), 0.0, 'V', c[2] - 1, True
    p, v, x, l = c
    return float(p - 1), x, l, p - 1, False


def ver(c):
    return c[1]


# ================================================================ 부트스트랩 경로
NPB = NP
PRIN = PRIN40


def daily_sched():
    a = contrib_amounts(1.0, range(84))
    out = {K0: LUMP0}
    prev = K0
    for k in range(84):
        days = list(range(prev + 1, BM[k] + 1))
        for t in days:
            out[t] = out.get(t, 0.0) + a[k] / len(days)
        prev = BM[k]
    return out


SCD = daily_sched()


def boot_task(arg):
    Lb, pid = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    one = [1] * NP
    HSV = {'N': [one] * 4, 'R': [hs] * 4}
    Pb = [c1, c2, c1, c2]
    DDP = {0: ddser(c1), 1: ddser(c2)}
    out = {}

    def go(c, sched=SC40):
        w, x, l, lp, lr = cell_args(c)
        r = eng(Pb, ci, HSV[ver(c)], None, YRB, MAYB, sched, K0, E33, w=w, x=x, lad=l, ddl=DDP[lp], lp=lp, lumpres=lr, ev_t=E33, track=True)
        return (r['at'], r['levA'], r['rho'], r['mdd'], r['f20'])

    for c in FIX + KASH + CELLS:
        out[c] = go(c)
    chk = None
    if Lb == BLOCK:
        out[('D', 'N', 'V25')] = go((2, 'N', 0.25, 'V'), SCD)
        out[('D', 'R', 'V25')] = go((2, 'R', 0.25, 'V'), SCD)
        out[('D', 'N', 'F15')] = go(('F', 'N', 0.5), SCD)
        out[('D', 'R', 'F15')] = go(('F', 'R', 0.5), SCD)
        for v in VERS:
            for p in (1, 2):
                out[('LR', v, p)] = go(('LR', v, p))
        if pid < (5 if SAMPLE else 20):
            chk = []
            for w in WS_:
                r1 = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, evals=[E33], dd_end=E33)
                r2 = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, gmode='bh', evals=[E33])
                chk.append((abs(r1['ev'][E33][0] - out[('F', 'R', w)][0]), abs(r2['ev'][E33][0] - out[('F', 'N', w)][0]), abs(r1['mdd'] - out[('F', 'R', w)][3])))
    return (Lb, pid), out, chk


# ================================================================ 실제 자료 7년 적립(세전 · 39단계 창 · QQQ 1999~)
_TI = [0.0] + [2 * R_IDX[k] - (RATE_I[k] + 0.6) / 100 / 252 - FEE2 / 252 for k in range(1, NI)]
T2 = cum(_TI)                                                          # 1985-10~ 합성 2배(37단계 식 · 1999-04 전은 ^NDX 가격지수)
DD1I, DD2I = ddser(Q1), ddser(T2)
assert all(IX[II[t]] == DS[t] for t in range(N)), 'QQQ 달력 → 지수 달력 어긋남'
DDH = {0: [DD1I[i] for i in II], 1: [DD2I[i] for i in II]}
ONEH = [1] * N
HSH = {'N': [ONEH] * 4, 'R': [HS_H] * 4}
PBH = [C1H, C2H, C1H, C2H]
WINS_ = WINS[::20] if SAMPLE else WINS
NOISA = (INF, INF)


def hist_task(c):
    w, x, l, lp, lr = cell_args(c)
    ends = []
    for wd in WINS_:
        r = eng(PBH, CIH, HSH[ver(c)], None, YRH, set(), dict(wd['sch']), wd['i0'], wd['e'], w=w, x=x, lad=l, ddl=DDH[lp], lp=lp, ev_t=wd['e'], isa=NOISA)
        ends.append(r['pre'])
    return c, ends


# ================================================================ 사건별 장부 (1985~ 합성 2배 · 영상 계단 · x = 25%)
STEPS = [(-0.10, 0.10), (-0.20, 0.18), (-0.30, 0.216)]               # 예비(시작 = 1) 중 각 계단에 넣는 몫 · 남는 몫 0.504


def episodes2(c, th=-0.10):
    pk, pk_i, cur, ev = c[0], 0, None, []
    for i, v in enumerate(c):
        if v >= pk:
            if cur:
                cur['end'] = i
                ev.append(cur)
                cur = None
            pk, pk_i = v, i
            continue
        d = v / pk - 1
        if cur is None and d <= th:
            cur = {'peak': pk_i, 'h': [None, None, None], 'trough': i, 'mdd': d, 'end': None}
        if cur:
            if d < cur['mdd']:
                cur['mdd'], cur['trough'] = d, i
            for k, (t_, _) in enumerate(STEPS):
                if cur['h'][k] is None and d <= t_:
                    cur['h'][k] = i
    if cur:
        ev.append(cur)
    return ev


def ledger2(P, Pc, ci, on, ds, f=0.25, H=756):
    """에피소드 = P(2배 상품) 가 고점 대비 −10% 닿은 뒤 그 고점을 넘을 때까지. 기다림 시작 계좌 = 100, 예비 f.
    계단 k: 닿은 다음 날부터 on 인 첫날 종가(에피소드 끝 전) 에 예비 몫 STEPS[k] 를 넣음. 남은 0.504 는 신고가까지 현금.
    기다린 비용 = 각 몫이 시작부터 넣은 날(못 넣은 몫은 신고가 날)까지 현금이라 Pc(비교 상품: 룰 없음 = 2배 · 룰 = 2배+룰) 대비 덜 번 것.
    얻은 이득 = 넣은 몫이 그 뒤 3년 Pc 로 번 것 − 그대로 현금이었으면 번 것."""
    n = len(P)
    rows, t0 = [], 0
    for e in episodes2(P):
        te = e['end'] if e['end'] is not None else n - 1
        cost = gain = 0.0
        put = []
        short = False
        used = 0.0
        for k, (th, sh) in enumerate(STEPS):
            hk = e['h'][k]
            dk = None
            if hk is not None:
                j = hk + 1
                while j <= te and j < n and not on[j]:
                    j += 1
                if j <= te and j < n:
                    dk = j
            if dk is not None:
                used += sh
                cost += f * sh * (ci[dk] / ci[t0] - Pc[dk] / Pc[t0])
                h = min(n - 1, dk + H)
                short = short or dk + H > n - 1
                gain += f * sh * ci[dk] / ci[t0] * (Pc[h] / Pc[dk] - ci[h] / ci[dk])
                put.append((k, dk))
        cost += f * (1 - used) * (ci[te] / ci[t0] - Pc[te] / Pc[t0])
        rows.append({'peak': str(ds[e['peak']]), 'trough': str(ds[e['trough']]), 'end': str(ds[e['end']]) if e['end'] is not None else '회복 전', 'mdd': e['mdd'],
                     'put': [(int(STEPS[k][0] * 100), str(ds[d])) for k, d in put], 'gain': gain * 100, 'cost': cost * 100, 'net': (gain + cost) * 100,
                     'short': short, 'wait_from': str(ds[t0])})
        t0 = te
    return rows


def led_sum(rows):
    return {'n': len(rows), 'gain': sum(r['gain'] for r in rows), 'cost': sum(r['cost'] for r in rows), 'net': sum(r['net'] for r in rows),
            'pos': sum(1 for r in rows if r['net'] > 0)}


CI_I = cum(CASH_I)
ONI = [1] + EXI[:-1]
T2R = simulate(IX, T2, EXI, COST, CASH_I)[0]


# ================================================================ 추가 2 워크포워드 (1985~ 합성 2배 · 세전 · 한 계좌)
MONI = []
for _i, _d in enumerate(IX):
    if not MONI or (MONI[-1][0], MONI[-1][1]) != (_d.year, _d.month):
        MONI.append([_d.year, _d.month, _i, _i])
    else:
        MONI[-1][3] = _i
MONI = MONI[:-1]
YRI = [d.year for d in IX]
PBI = [Q1, T2, Q1, T2]
HSI = {'N': [[1] * NI] * 4, 'R': [ONI] * 4}
WFY = [1986, 1991, 1996, 2001, 2006]
NW5 = 60


def comp_p(P, CA, wser, sched, t0, t1):
    """같은 현금을 그냥 든 것: t 종가 목표 비중 wser[t] 를 t+1 수익에 · 날마다 비중 유지 · 비중 바뀐 만큼 한쪽 0.05%. 적립 = sched. (56b 와 같음)"""
    A = sched.get(t0, 0.0)
    w = wser[t0]
    for t in range(t0 + 1, t1 + 1):
        A *= 1 + w * (P[t] / P[t - 1] - 1) + (1 - w) * (CA[t] / CA[t - 1] - 1)
        w1 = wser[t]
        if w1 != w:
            A *= 1 - SIDE * abs(w1 - w)
            w = w1
        A += sched.get(t, 0.0)
    return A


def wf_one(c, s):
    """시작 월 s 부터 60개월 · 매달 말 1. -> (칸 끝 금액 / 같은 평균 현금 비중을 그냥 든 2배 − 1)"""
    ms = MONI[s:s + NW5]
    t0, t1 = ms[0][2], ms[-1][3]
    sc = {mm[3]: 1.0 for mm in ms}
    p, v, x, l = c
    r = eng(PBI, CI_I, HSI[v], None, YRI, set(), sc, t0, t1, w=1.0, x=x, lad=l, ddl=DD2I, lp=1, ev_t=t1, isa=NOISA, track=True)
    rho = r['rho']
    hs_ = HSI[v][0]
    ws = [(1 - rho) * h for h in hs_]
    v0 = comp_p(T2, CI_I, ws, sc, t0, t1)
    return r['pre'] / v0 - 1


def wf_task(arg):
    c, ss = arg
    return c, {s: wf_one(c, s) for s in ss}


def mon_idx(y, mth=1):
    return next(i for i, mm in enumerate(MONI) if (mm[0], mm[1]) >= (y, mth))


# ================================================================ 판정 도움
def interp(pts, xq):
    """pts = [(원금손실, 도달)] 고정 선. -> (도달, 연장 여부). 범위 밖은 가까운 두 점으로 직선 연장(0~1 자름)."""
    pts = sorted(pts)
    ext = xq < pts[0][0] - 1e-12 or xq > pts[-1][0] + 1e-12
    return interp_line(pts, xq), ext


sgn = lambda v: (v > 0) - (v < 0)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 손 시험: 사다리
    lg = []
    tp = [1.0, 1.0, 0.89, 0.79, 0.69, 0.69, 0.69]
    tdd = ddser(tp)
    eng([tp] * 4, [1.0] * 7, [[1] * 7] * 4, None, [2027] * 7, set(), {0: 3e8}, 0, 6, w=1.0, x=1.0, lad='V', ddl=tdd, lp=1, ev_t=6, isa=NOISA, log=lg)
    TEST.append({'what': '영상 계단 손 예시(예비 3억: −10% → 0.3억 · −20% → 0.54억 · −30% → 0.648억, 억)', 'got': ' · '.join(f"{a/1e8:.3f}" for _, a, _ in lg), 'exp': '0.300 · 0.540 · 0.648'})
    lg = []
    tp2 = [1.0, 1.0, 0.9, 0.8, 0.8, 0.69, 0.69]
    eng([tp2] * 4, [1.0] * 7, [[1] * 7] * 4, None, [2027] * 7, set(), {0: 1e8}, 0, 6, w=1.0, x=1.0, lad=(-0.10, -0.30), ddl=ddser(tp2), lp=1, ev_t=6, isa=NOISA, log=lg)
    TEST.append({'what': '직선 풀기 손 예시(예비 1억 · y −10 · z −30: −10% → 0 · −20% → 절반 0.5억 · −30% → 나머지 0.5억, 억)', 'got': ' · '.join(f"{a/1e8:.3f}" for _, a, _ in lg), 'exp': '0.500 · 0.500'})
    lg = []
    tp3 = [1.0, 0.85, 0.85, 0.75, 0.75, 0.75, 0.75]
    eng([tp3] * 4, [1.0] * 7, [[1, 1, 0, 0, 0, 1, 1]] * 4, None, [2027] * 7, set(), {0: 3e8}, 0, 6, w=1.0, x=1.0, lad='V', ddl=ddser(tp3), lp=1, ev_t=6, isa=NOISA, log=lg)
    TEST.append({'what': '룰 판: 방어 중 닿은 계단은 보유 복귀 날(색인 5) 한꺼번에 풂(−10 · −20 → 누적 28%)', 'got': ' · '.join(f"{t}:{a/1e8:.3f}" for t, a, _ in lg), 'exp': '5:0.840'})
    print('손 시험', elapsed())
    # ---------------------------------------------------------------- 부트스트랩
    blocks()
    jobs = [(Lb, i) for Lb in LBS2 for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BRL = pool.map(boot_task, jobs, chunksize=2)
    else:
        BRL = [boot_task(j) for j in jobs]
    print('부트스트랩', len(jobs), elapsed())
    BR, CHK = {}, []
    for k, out, chk in BRL:
        BR[k] = out
        if chk:
            CHK += chk
    TEST.append({'what': '엔진 x=0 · 8월 룰 = 45단계 run(w2 0~1) 경로별 세후 최대 차(원)', 'got': max(z[0] for z in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': '엔진 x=0 · 룰 없음 = 45단계 run 무지성(bh) 경로별 세후 최대 차(원)', 'got': max(z[1] for z in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': '엔진 돈 흐름 MDD = run(dd_end) MDD 최대 차', 'got': max(z[2] for z in CHK), 'exp': 0.0, 'tol': 1e-12})

    def agg(Lb, key):
        rs = [BR[(Lb, i)][key] for i in range(NB)]
        v = [r[0] for r in rs]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'p10': q(v, .1), 'p50': q(v, .5),
                'lev': sum(r[1] for r in rs) / NB, 'rho': sum(r[2] for r in rs) / NB, 'mdd50': q([r[3] for r in rs], .5), 'mdd10': q([r[3] for r in rs], .1),
                'f20': sum(r[4] for r in rs) / NB}

    BT = {}
    for Lb in LBS2:
        for key in FIX + KASH + CELLS + (EXTRA if Lb == BLOCK else []):
            BT[(Lb, key)] = agg(Lb, key)
    if not SAMPLE:
        j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
        for Lb in LBS2:
            for w in WS_:
                TEST.append({'what': f"고정 {1+w:g}배+룰 블록 {Lb} 도달 = 45단계", 'got': BT[(Lb, ('F', 'R', w))]['succ'], 'exp': j45['boot'][f"{Lb}|fix|{w}"]['succ_main3'], 'tol': 1e-12})
                TEST.append({'what': f"고정 {1+w:g}배+룰 블록 {Lb} 원금손실 = 45단계", 'got': BT[(Lb, ('F', 'R', w))]['below'], 'exp': j45['boot'][f"{Lb}|fix|{w}"]['below'], 'tol': 1e-12})

    def line(Lb, v):
        return [(BT[(Lb, ('K', v, c))]['below'], BT[(Lb, ('K', v, c))]['succ']) for c in KS_] + [(BT[(Lb, ('F', v, w))]['below'], BT[(Lb, ('F', v, w))]['succ']) for w in WS_]

    def dline(Lb, c):
        b = BT[(Lb, c)]
        la, ext = interp(line(Lb, ver(c)), b['below'])
        return b['succ'] - la, la, ext

    DL = {(Lb, c): dline(Lb, c) for Lb in LBS2 for c in CELLS}
    # ---------------------------------------------------------------- 실제 7년 적립
    hjobs = FIX + KASH + CELLS
    if nw > 1:
        with Pool(nw) as pool:
            HR = dict(pool.map(hist_task, hjobs, chunksize=2))
    else:
        HR = dict(hist_task(c) for c in hjobs)
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    TEST.append({'what': '7년 적립 엔진 x=0 · 1배+룰 = simulate + win_end 창마다 최대 차(원)', 'got': max(abs(a - win_end(eqA, wd)) for a, wd in zip(HR[('F', 'R', 0.0)], WINS_)), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': '7년 적립 엔진 x=0 · 2배+룰 = simulate + win_end 창마다 최대 차(원)', 'got': max(abs(a - win_end(eq2, wd)) for a, wd in zip(HR[('F', 'R', 1.0)], WINS_)), 'exp': 0.0, 'tol': 1.0})
    H7 = {c: {'worst': min(v), 'p50': q(v, .5)} for c, v in HR.items()}
    print('7년 적립', elapsed())
    # ---------------------------------------------------------------- 사건별 장부
    LEDN = ledger2(T2, T2, CI_I, [1] * NI, IX)
    LEDR = ledger2(T2, T2R, CI_I, ONI, IX)
    LSN, LSR = led_sum(LEDN), led_sum(LEDR)
    QLDA = read_adj('QLD.csv')
    iq = bisect_left(IX, min(QLDA))
    QL = [QLDA.get(d) for d in IX[iq:]]
    for k in range(1, len(QL)):
        if QL[k] is None:
            QL[k] = QL[k - 1]
    QCHK = {}
    for nm, P_ in (('QLD 실물', QL), ('합성 2배', T2[iq:])):
        rows = ledger2(P_, P_, CI_I[iq:], [1] * len(P_), IX[iq:])
        yrs = (IX[-1] - IX[iq]).days / 365.25
        QCHK[nm] = {**led_sum(rows), 'cagr': (P_[-1] / P_[0]) ** (1 / yrs) - 1, 'mdd': min(ddser(P_))}
    print('장부', elapsed())
    # ---------------------------------------------------------------- 추가 2 워크포워드
    WFC = [c for c in GRID if c[0] == 2 and c[3] != 'V']
    s_hi = len(MONI) - NW5
    WSTARTS = list(range(mon_idx(1986), s_hi + 1))
    if SAMPLE:
        WSTARTS = WSTARTS[::12]
    wjobs = [(c, WSTARTS) for c in WFC]
    if nw > 1:
        with Pool(nw) as pool:
            WR = dict(pool.map(wf_task, wjobs, chunksize=1))
    else:
        WR = dict(wf_task(j) for j in wjobs)
    TEST.append({'what': '워크포워드: x=0 은 비교(같은 현금 0%)와 같음 — 시작 1986-01 끝 금액 비율 − 1', 'got': wf_one((2, 'N', 0.0, PAIRS[0]), mon_idx(1986)), 'exp': 0.0, 'tol': 1e-9})
    WF = {}
    for v in VERS:
        rows = []
        for y0 in WFY:
            lo, hi = mon_idx(y0), mon_idx(y0 + 15) - NW5
            score = {}
            for c in WFC:
                if c[1] != v:
                    continue
                xs_ = [WR[c][s] for s in WSTARTS if lo <= s <= hi]
                score[c] = sum(xs_) / len(xs_) if xs_ else None
            pos = {c for c, sc in score.items() if sc is not None and sc > 0}
            plat = []
            for c in pos:
                xi = XS.index(c[2])
                nb = [(2, v, XS[j], c[3]) for j in (xi - 1, xi + 1) if 0 <= j < len(XS)] + [(2, v, c[2], p2) for p2 in PADJ[c[3]]]
                if all(n_ in pos for n_ in nb):
                    plat.append(c)
            pick = None
            if plat:
                co = lambda c: (XS.index(c[2]), PN[c[3]][0], PN[c[3]][1])
                cen = [sum(co(c)[i] for c in plat) / len(plat) for i in range(3)]
                pick = min(plat, key=lambda c: (sum((co(c)[i] - cen[i]) ** 2 for i in range(3)), c[2]))
            ts = mon_idx(y0 + 15)
            if ts + NW5 <= len(MONI):
                test = wf_one(pick, ts) if pick else 0.0
                tlab = f"{y0+15}~{y0+19}"
            else:
                test, tlab = None, f"{y0+15}~ (자료 부족)"
            best = max(score, key=lambda c: score[c] if score[c] is not None else -9)
            rows.append({'train': f"{y0}~{y0+14}", 'test': tlab, 'pick': cname(pick) if pick else 'x=0 (현금 없음 · 고원 없음)', 'n_plat': len(plat), 'n_pos': len(pos),
                         'res': test, 'best': cname(best), 'best_sc': score[best], 'best_test': wf_one(best, ts) if ts + NW5 <= len(MONI) else None,
                         'pick_sc': score[pick] if pick else None})
        WF[v] = rows
    print('워크포워드', elapsed())
    # ---------------------------------------------------------------- 판정
    def neigh_main(c):
        i = XV.index(c[2])
        return [(2, c[1], XV[j], 'V') for j in (i - 1, i + 1) if 0 <= j < len(XV)]

    def neigh_grid(c):
        i = XS.index(c[2])
        nb = [(c[0], c[1], XS[j], c[3]) for j in (i - 1, i + 1) if 0 <= j < len(XS)]
        if c[3] != 'V':
            nb += [(c[0], c[1], c[2], p2) for p2 in PADJ[c[3]]]
        return nb

    def judge(c, nbf):
        d0, la, ext = DL[(BLOCK, c)]
        d5 = DL[(504, c)][0]
        nb = {n_: DL[(BLOCK, n_)][0] for n_ in nbf(c)}
        a = d0 >= 0.05 - 1e-12
        b = all(sgn(v) == sgn(d0) for v in nb.values())
        cc = sgn(d5) == sgn(d0)
        return {'d': d0, 'line': la, 'ext': ext, 'd504': d5, 'nb': {cname(k): v for k, v in nb.items()}, 'a': a, 'b': b, 'c': cc, 'pass': a and b and cc}

    JM = {c: judge(c, neigh_main) for c in MAINV}
    JG = {c: judge(c, neigh_grid) for c in GRID}
    PM = [c for c in MAINV if JM[c]['pass']]
    PG = [c for c in GRID if JG[c]['pass']]
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    VERD = (f"채택 후보 있음 — {' · '.join(cname(c) for c in PM)}" if PM else '같은 위험이면 그냥 1.5배가 낫거나 같다 — 현금 사다리 불필요')
    VG = (f"채택 후보 {len(PG)}칸 — " + ' · '.join(cname(c) for c in PG)) if PG else f"{len(GRID)}칸 전부 탈락(+5%p · 고원 · 블록 504 를 다 넘은 칸 0) — 1배 · 2배 모두 현금 사다리 불필요"
    wfr = [r['res'] for v in VERS for r in WF[v] if r['res'] is not None]
    VW = ('워크포워드: ' + ' / '.join(f"{VNAME[v]} 고른 칸이 다음 5년에 같은 평균 배율 고정을 이긴 구간 {sum(1 for r in WF[v] if r['res'] is not None and r['res'] > 1e-12)}/{sum(1 for r in WF[v] if r['res'] is not None)}"
                                     f" (평균 {sum(r['res'] for r in WF[v] if r['res'] is not None)/max(1, sum(1 for r in WF[v] if r['res'] is not None))*100:+.1f}%)" for v in VERS))
    dd_ = {k: BT[(BLOCK, ('D',) + k)]['succ'] - BT[(BLOCK, (2, k[0], 0.25, 'V') if k[1] == 'V25' else ('F', k[0], 0.5))]['succ'] for k in [(v, s) for v in VERS for s in ('V25', 'F15')]}
    V3 = '매일 사기 − 매달 사기 도달: ' + ' · '.join(f"{'V x=25' if s == 'V25' else 'F1.5'} {VNAME[v]} {dd_[(v, s)]*100:+.1f}%p" for v in VERS for s in ('V25', 'F15'))
    dl_ = {(v, p): (BT[(BLOCK, ('LR', v, p))]['succ'] - BT[(BLOCK, ('F', v, float(p - 1)))]['succ'], BT[(BLOCK, ('LR', v, p))]['below'] - BT[(BLOCK, ('F', v, float(p - 1)))]['below']) for v in VERS for p in (1, 2)}
    V4 = '일시금 2,000만을 예비로 시작 − 바로 투자 도달: ' + ' · '.join(f"{p}배 {VNAME[v]} {dl_[(v, p)][0]*100:+.1f}%p" for p in (1, 2) for v in VERS)
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    ox = lambda b: 'O' if b else 'X'
    eok = lambda v: f"{v/1e8:.2f}억"
    A0 = BT[(BLOCK, ('F', 'R', 0.0))]
    F15 = BT[(BLOCK, ('F', 'R', 0.5))]
    vx = {v: BT[(BLOCK, (2, v, 0.25, 'V'))] for v in VERS}
    L = ['# 57단계. 영상 전략(2배 + 현금 사다리) vs 그냥 고정 배율', '',
         f"**판정: {VERD}**", '',
         f"- 추가 1 (x · y · z 격자 · 1배 · 2배 · 두 판): {VG}",
         f"- 추가 2 ({VW})",
         f"- 추가 3 ({V3})",
         f"- 추가 4 ({V4})", '',
         '**왜 (사건별 장부 · 1985~ 합성 2배 · 영상 계단 · x=25% · 금액 = 기다림 시작 계좌 100 기준)**', '',
         f"- 룰 없음: −10% 이상 빠진 사건 {LSN['n']}번 · 예비를 풀어 얻은 이득 합 {LSN['gain']:+.1f} · 예비를 들고 기다린 비용 합 {LSN['cost']:+.1f} → 순 {LSN['net']:+.1f} (플러스 사건 {LSN['pos']}/{LSN['n']}).",
         f"- 8월 룰: 사건 {LSR['n']}번 · 이득 {LSR['gain']:+.1f} · 비용 {LSR['cost']:+.1f} → 순 {LSR['net']:+.1f} (플러스 {LSR['pos']}/{LSR['n']}).",
         '<<WHY>>',
         f"- 세후 부트스트랩: V x=25% 룰 없음 실효 {vx['N']['lev']:.2f}배 · 도달 {pc_(vx['N']['succ'])} · 원금손실 {pc_(vx['N']['below'])} / 8월 룰 실효 {vx['R']['lev']:.2f}배 · 도달 {pc_(vx['R']['succ'])} · 원금손실 {pc_(vx['R']['below'])} — "
         f"F1.5(+룰) 도달 {pc_(F15['succ'])} · 원금손실 {pc_(F15['below'])}.", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로(45 · 46단계 같은 시드 · 블록 252 · 504) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 봇 · 룰 변경 없음**"
         + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 1. 비교표 (블록 252 · 2033년 말 세후)', '',
         '"선 대비" = 같은 판(룰 없음 / 8월 룰)의 고정 선(1배 + 현금 40 · 30 · 20 · 10% → 1배 → 1.25 → 1.5 → 1.75 → 2배, 적립금을 나눠 넣고 리밸런싱 없음)을 원금손실 순으로 이어 그 칸 원금손실 자리의 도달을 직선으로 읽은 값과의 차. (연장) = 선 범위 밖이라 가까운 두 점으로 연장.', '',
         '| 칸 | 실효 배율 | 도달 | 원금손실 | 하위 10% · 중앙 | 7년 적립 최악 · 중앙(실제 1999~ · 세전) | 같은 원금손실의 고정 선 대비 | 블록 504 선 대비 | 판정 |', '|---|---|---|---|---|---|---|---|---|']
    for v in VERS:
        for w in WS_:
            b = BT[(BLOCK, ('F', v, w))]
            h = H7[('F', v, w)]
            nm = {0.0: 'A 1배', 0.5: 'F1.5'}.get(w, f"F{1+w:g}")
            L.append(f"| {nm} {VNAME[v]} | {b['lev']:.2f}배 | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {eok(h['worst'])} · {eok(h['p50'])} | (선 위의 점) | — | — |")
        for c in [z for z in MAINV if z[1] == v]:
            b, j = BT[(BLOCK, c)], JM[c]
            h = H7[c]
            L.append(f"| **V x={int(round(c[2]*100))} {VNAME[v]}** | {b['lev']:.2f}배 | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {eok(h['worst'])} · {eok(h['p50'])} | "
                     f"{pp_(j['d'])}{' (연장)' if j['ext'] else ''} | {pp_(j['d504'])} | **{'채택 후보' if j['pass'] else '탈락'}** |")
    L += ['', '예: ' + ' / '.join(f"\"V x=25 {'룰' if v == 'R' else '룰 없음'} | 실효 {vx[v]['lev']:.2f}배 | 도달 {pc_(vx[v]['succ'])} | 원금손실 {pc_(vx[v]['below'])} | 같은 원금손실의 고정 선 대비 {pp_(JM[(2, v, 0.25, 'V')]['d'])}\"" for v in VERS), '',
          '고정 선 점 (블록 252 · 504):', '', '| 점 | 룰 없음 도달 · 원금손실 (252) | 8월 룰 도달 · 원금손실 (252) | 룰 없음 (504) | 8월 룰 (504) |', '|---|---|---|---|---|']
    for kk in [('K', c) for c in KS_] + [('F', w) for w in WS_]:
        nm = f"1배 + 현금 {int(kk[1]*100)}%" if kk[0] == 'K' else f"{1+kk[1]:g}배"
        cl = lambda Lb, v: f"{pc_(BT[(Lb, (kk[0], v, kk[1]))]['succ'])} · {pc_(BT[(Lb, (kk[0], v, kk[1]))]['below'])}"
        L.append(f"| {nm} | {cl(252, 'N')} | {cl(252, 'R')} | {cl(504, 'N')} | {cl(504, 'R')} |")
    L += ['', '사전 등록 판정 (본 V 칸): a 선 대비 +5%p 이상 · b 이웃 x(20 · 25 · 30 · 40 중 옆 칸) 같은 부호 · c 블록 504 같은 부호', '',
          '| 칸 | a | b 이웃 | c 504 | 판정 |', '|---|---|---|---|---|']
    for c in MAINV:
        j = JM[c]
        L.append(f"| V x={int(round(c[2]*100))} {VNAME[c[1]]} | {pp_(j['d'])} {ox(j['a'])} | " + ' · '.join(f"{k.split(' · ')[2]} {pp_(v)}" for k, v in j['nb'].items()) + f" {ox(j['b'])} | {pp_(j['d504'])} {ox(j['c'])} | **{'채택 후보' if j['pass'] else '탈락'}** |")
    L += ['', '## 2. 사건별 장부 (1985-10 ~ 합성 2배 · 영상 계단 · x = 25% · 룰 없음)', '',
          '에피소드 = 2배 상품이 고점 대비 −10% 닿은 뒤 그 고점을 다시 넘을 때까지. 금액 = 그 에피소드의 기다림 시작(직전 에피소드가 신고가로 끝난 날 · 첫 번째는 자료 첫날) 계좌 = 100 기준. '
          '예비 25 중 −10% 에 10% · −20% 에 18% · −30% 에 21.6% 를 넣고, 남은 50.4% 는 신고가까지 현금. 이득 = 넣은 날부터 3년 뒤 기준. x 를 바꾸면 모든 금액이 x 에 비례(25% 의 0.8배 = 20% 등).', '',
          '| 고점 → 바닥 (신고가 회복) | 최대 낙폭 | 넣은 날 | 풀어서 얻은 이득 | 기다린 비용 | 순손익 |', '|---|---|---|---|---|---|']
    for r in LEDN:
        put = ' · '.join(f"{a}%: {d}" for a, d in r['put']) or '—'
        L.append(f"| {r['peak']} → {r['trough']} ({r['end']}) | {sp_(r['mdd'])} | {put} | {r['gain']:+.2f}{' (3년 안 됨)' if r['short'] else ''} | {r['cost']:+.2f} | **{r['net']:+.2f}** |")
    L += [f"| **합계 {LSN['n']}건** | | | **{LSN['gain']:+.2f}** | **{LSN['cost']:+.2f}** | **{LSN['net']:+.2f}** |", '',
          f"8월 룰 판(비교 상품 = 2배 + 8월 룰 · 계단은 보유일에만 · 방어 중 닿으면 보유 복귀 날 · 그 전에 신고가면 못 풂): {LSR['n']}건 · 이득 {LSR['gain']:+.2f} · 비용 {LSR['cost']:+.2f} · **순 {LSR['net']:+.2f}** (플러스 {LSR['pos']}건).", '',
          '룰 판 사건별 (이득 · 비용 · 순):', '']
    L.append(' · '.join(f"{r['peak'][:7]} {r['gain']:+.1f}/{r['cost']:+.1f}/{r['net']:+.1f}" for r in LEDR))
    L += ['', f"**실물 QLD 확인** ({IX[iq]} 상장 ~ · 같은 장부 · 룰 없음 · 전고점은 상장 뒤부터):", '', '| 자료 | 에피소드 | 이득 | 비용 | 순 | CAGR | 최대 낙폭 |', '|---|---|---|---|---|---|---|']
    for nm, z in QCHK.items():
        L.append(f"| {nm} | {z['n']} | {z['gain']:+.2f} | {z['cost']:+.2f} | **{z['net']:+.2f}** | {pc_(z['cagr'])} | {sp_(z['mdd'])} |")
    L += ['', '## 3. 추가 1 — x · y · z 격자 (블록 252 · 선 대비는 같은 판 고정 선)', '',
          '(y, z) = 풀기 시작 낙폭 · 다 푸는 낙폭(그 사이 직선). 낙폭은 그 상품(1배 = QQQM 합성 · 2배 = 합성 2배) 고점 대비. 고원 = 그 칸과 x 옆 칸 · (y, z) 옆 칸이 모두 같은 부호. '
          '(y, z) 옆 칸: (−10,−30)–(−10,−50) · (−10,−30)–(−20,−40) · (−10,−50)–(−20,−40) · (−10,−50)–(−20,−60) · (−20,−40)–(−20,−60) · (−20,−40)–(−30,−50) · (−20,−60)–(−30,−50). 영상 계단 줄은 x 옆 칸만.', '']
    for p in (1, 2):
        for v in VERS:
            L += [f"### {p}배 · {VNAME[v]}", '', '| 사다리 \\ x | ' + ' | '.join(f"{int(x*100)}%" for x in XS) + ' |', '|---|' + '---|' * len(XS)]
            for l in LADS:
                cells_ = []
                for x in XS:
                    c = (p, v, x, l)
                    b, j = BT[(BLOCK, c)], JG[c]
                    cells_.append(f"{b['lev']:.2f}배 · {pc_(b['succ'])} · {pc_(b['below'])} · **{pp_(j['d'])}**{'(연장)' if j['ext'] else ''} · 504 {pp_(j['d504'])} · 고원 {ox(j['b'])}" + (' · **후보**' if j['pass'] else ''))
                L.append(f"| {lname(l)} | " + ' | '.join(cells_) + ' |')
            L.append('')
    L += ['칸 = 실효 배율 · 도달 · 원금손실 · **선 대비(252)** · 블록 504 선 대비 · 고원.', '',
          f"- 선 대비 +5%p 이상: {sum(1 for c in GRID if JG[c]['a'])}칸 / 그중 고원: {sum(1 for c in GRID if JG[c]['a'] and JG[c]['b'])} / 504 까지: {len(PG)}칸.",
          f"- 선 대비 플러스(크기 무관): {sum(1 for c in GRID if JG[c]['d'] > 0)}칸 / {len(GRID)}칸 · 가장 큰 칸 {cname(max(GRID, key=lambda c: JG[c]['d']))} {pp_(max(JG[c]['d'] for c in GRID))} · 가장 작은 칸 {cname(min(GRID, key=lambda c: JG[c]['d']))} {pp_(min(JG[c]['d'] for c in GRID))}.", '',
          '7년 적립 최악 · 중앙 (실제 1999~ · 세전 · 억):', '', '| 칸 | ' + ' | '.join(f"x={int(x*100)}%" for x in XS) + ' |', '|---|' + '---|' * len(XS)]
    for p in (1, 2):
        for v in VERS:
            for l in LADS:
                L.append(f"| {p}배 · {VNAME[v]} · {lname(l)} | " + ' | '.join(f"{H7[(p, v, x, l)]['worst']/1e8:.2f} · {H7[(p, v, x, l)]['p50']/1e8:.2f}" for x in XS) + ' |')
    L += ['', '고정 선 7년 적립 최악 · 중앙: ' + ' · '.join(f"{VNAME[v]} {1+w:g}배 {H7[('F', v, w)]['worst']/1e8:.2f} · {H7[('F', v, w)]['p50']/1e8:.2f}" for v in VERS for w in (0.0, 0.5, 1.0)), '',
          '## 4. 추가 2 — 워크포워드 (1985~ 합성 2배 · 세전 · 한 계좌 · 매달 말 1씩 60개월)', '',
          '고르기: 15년 학습 구간 안의 모든 5년 적립 창(매달 시작)에서 "칸 끝 금액 ÷ 같은 평균 현금 비중을 그냥 든 2배(날마다 비중 유지 · 룰 판은 보유일에만) − 1" 의 평균. '
          '그 값이 플러스인 칸 중 x · (y, z) 옆 칸도 모두 플러스인 칸 = 고원 → 고원의 가운데(좌표 평균에 가장 가까운 칸). 고원이 없으면 x=0(현금 없음 = 비교와 같음 → 0%). 적용: 다음 5년 첫 달부터 60개월 한 번.', '']
    for v in VERS:
        L += [f"**{VNAME[v]}**", '', '| 학습 → 다음 구간 | 고른 (x, y, z) | 다음 구간 최종금액, 같은 평균 배율 고정 대비 | 학습 플러스 칸 · 고원 칸 | (참고) 학습 1등 칸 · 그 칸의 다음 구간 |', '|---|---|---|---|---|']
        for r in WF[v]:
            ps_ = '' if r['pick_sc'] is None else f" (학습 {sp_(r['pick_sc'])})"
            L.append(f"| {r['train']} → {r['test']} | {r['pick']}{ps_} | **{sp_(r['res'])}** | {r['n_pos']} · {r['n_plat']} / {len(WFC)//2} | {r['best']} (학습 {sp_(r['best_sc'])}) · {sp_(r['best_test'])} |")
        L.append('')
    L += ['## 5. 추가 3 — 매일 사기 vs 매달 사기 (블록 252 · 같은 적립 총액 · 매달 몫을 그 달 거래일 수로 나눠 매일 · 첫 일시금은 같음)', '',
          '| 칸 | 매달 도달 · 원금손실 | 매일 도달 · 원금손실 | 차 |', '|---|---|---|---|']
    for v in VERS:
        for s_, base in (('V25', (2, v, 0.25, 'V')), ('F15', ('F', v, 0.5))):
            b0, b1 = BT[(BLOCK, base)], BT[(BLOCK, ('D', v, s_))]
            L.append(f"| {'V x=25' if s_ == 'V25' else 'F1.5'} {VNAME[v]} | {pc_(b0['succ'])} · {pc_(b0['below'])} | {pc_(b1['succ'])} · {pc_(b1['below'])} | 도달 {pp_(b1['succ'] - b0['succ'])} · 원금손실 {pp_(b1['below'] - b0['below'])} · 중앙 {(b1['p50'] - b0['p50'])/1e8:+.2f}억 |")
    L += ['', '## 6. 추가 4 — 일시금 2,000만을 예비 현금으로 시작 (매달 적립금은 전부 주식 · 예비는 영상 계단으로 · 블록 252)', '',
          '| 상품 · 판 | 바로 투자 도달 · 원금손실 · 중앙 | 예비로 시작 도달 · 원금손실 · 중앙 | 차 (도달 · 원금손실) |', '|---|---|---|---|']
    for p in (1, 2):
        for v in VERS:
            b0, b1 = BT[(BLOCK, ('F', v, float(p - 1)))], BT[(BLOCK, ('LR', v, p))]
            L.append(f"| {p}배 · {VNAME[v]} | {pc_(b0['succ'])} · {pc_(b0['below'])} · {eok(b0['p50'])} | {pc_(b1['succ'])} · {pc_(b1['below'])} · {eok(b1['p50'])} | {pp_(dl_[(v, p)][0])} · {pp_(dl_[(v, p)][1])} |")
    L += ['', '## 제가 정한 것', '',
          '1. **엔진** = 45 · 46단계 세후 엔진(run)을 버킷 4개(ISA · 해외 × 1배 · 2배) + 계좌별 예비 현금으로 늘림. 적립 · ISA 한도 · 세금(해외 22% 다음 해 5월 · ISA 9.9%) · 비용(한쪽 0.05%) · 방어 = 달러 발행어음(DTB3 − 0.4%p) 그대로. 예비 현금 이자도 같은 지수 · 이자 세금 없음. 해외 세금은 해외 룰 현금 → 예비 → 주식 순으로 냄.',
          '2. **예비는 적립 때마다 x 만큼 계속 쌓임**(계단을 다 풀었어도 · 지시대로 팔아서 채우지 않음). 계단은 2배(또는 1배) 상품의 **에피소드 최저 낙폭**으로 정함(전날 종가 낙폭 → 그날 종가 체결 · 신고가(낙폭 0) 에 처음으로). 풀 때는 "남은 예비 × (새 누적 몫 − 옛 누적 몫) ÷ (1 − 옛 누적 몫)" — 영상 계단은 남은 예비의 10 · 20 · 30%, 직선은 z 에서 남은 예비 전부.',
          '3. **8월 룰 판**: 방어면 1배 · 2배 모두 현금(예비는 원래 현금). 계단은 보유일에만 풂. 방어 중 닿은 계단은 표시가 남아 **보유로 돌아온 날** 한꺼번에 풂(그때 낙폭이 회복됐어도 · 그 전에 신고가면 처음으로).',
          '4. **실효 배율** = 보유일(룰 없음은 모든 날) 평균 (1배 금액 + 2 × 2배 금액) ÷ 계좌 전체(예비 현금 포함). 경로 평균.',
          '5. **고정 선** = 지시의 1 · 1.25 · 1.5 · 1.75 · 2배(45단계 방식)에 **1배 + 현금 40 · 30 · 20 · 10%**(적립금을 나눠 넣고 현금은 안 풂)를 아래쪽에 붙임 — 1배 사다리 칸은 원금손실이 1배보다 낮아 1~2배 선만으로는 읽을 자리가 없어서. 2배 V 칸은 대부분 1~2배 구간에서 읽힘.',
          '6. **이웃 칸** — 본 V: x 20 · 25 · 30 · 40 의 옆 칸. 격자: x 옆 칸 + (y, z) 옆 칸(위 3절 목록). 부호 = 선 대비 차의 부호. 판정 기준은 지시 그대로(+5%p · 이웃 같은 부호 · 블록 504 같은 부호).',
          f"7. **7년 적립** = 실제 1999-04~ QQQ 달력 39단계 창 {len(WINS_)}개 · 세전 한 계좌(세금 없음). 낙폭은 1985~ 합성(1배 = ^NDX → 1999-04 부터 QQQ 수정종가 · 2배 = 그 위 37단계 식) 고점 기준.",
          '8. **사건별 장부** = 56b 장부 방식을 계단 3개로. 1985-10 ~ 1999-03 은 ^NDX 가격지수(배당 없음)라 그 구간 2배가 조금 낮게 잡힘. 룰 판의 비교 상품 = 2배 + 8월 룰(방어 = 달러 발행어음).',
          '9. **워크포워드** 학습 구간 = 1986~2000 · 1991~2005 · 1996~2010 · 2001~2015 · 2006~2020(15년), 적용 = 다음 5년. 가운데 칸 = 고원 칸들의 (x 순번 · y 순번 · z 순번) 평균에 가장 가까운 칸(같으면 x 작은 칸). 영상 계단은 격자 좌표가 없어 후보에서 뺌.',
          '10. **매일 사기** = 그 달 적립금(2월 인센 포함)을 그 달 거래일 수로 나눠 매 거래일 종가에. 첫 일시금 2,000만은 두 판 모두 2027-01 첫날.',
          '11. **일시금 예비 시작** = 2027-01 일시금 2,000만(ISA 한도 안)을 계좌 예비로 두고 매달 적립금은 전부 그 상품에. 예비는 그 상품 낙폭 영상 계단. 비교 = 같은 상품 바로 투자(1배 = A · 2배 = 2배 고정).', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.6g}'} | {e_ if isinstance(e_, str) else f'{e_:.6g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE57_sample.md' if SAMPLE else 'STAGE57_video_ladder.md')
    write_md(OUT, L)
    if not SAMPLE:
        kj = lambda k: '|'.join(str(z) for z in (k if isinstance(k, tuple) else (k,)))
        _json.dump({'verdict': VERD, 'extra1': VG, 'extra2': VW, 'extra3': V3, 'extra4': V4, 'need': NEED35, 'prin': PRIN,
                    'boot': {f"{Lb}|{kj(c)}": v for (Lb, c), v in BT.items()}, 'judge_main': {cname(c): v for c, v in JM.items()},
                    'judge_grid': {cname(c): v for c, v in JG.items()}, 'dca7': {kj(c): v for c, v in H7.items()},
                    'ledger': {'N': LEDN, 'R': LEDR, 'sumN': LSN, 'sumR': LSR, 'qld_check': QCHK}, 'walkforward': WF, 'test': TEST},
                   open(BASE_DIR / 'STAGE57_video_ladder.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(VERD, '|', VG, '|', VW, '|', V3, '|', V4)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
