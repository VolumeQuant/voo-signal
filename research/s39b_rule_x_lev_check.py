# -*- coding: utf-8 -*-
"""39b단계. 룰 × 배수 — 결정 전 확인 (39단계 계산 재사용 · 룰 숫자 변경 없음) -> STAGE39B_RULE_X_LEVERAGE_CHECK.md · STAGE39B_result.json
1 ② · ④ 최악 확인 · 2 배수 격자 L ∈ {1, 1.25, 1.5, 1.75, 2}(매수마다 1배 : 2배 = (2−L) : (L−1), 리밸런싱 없음) · 3 부트스트랩 아픔
4 룰이 어긋나면(34단계 벌 k = 0.7 · 1.3) · 5 마지막 해 하루 −20% · 6 세후(20단계 모형 · ISA 연 2,000만).
사용: py -3.11 -B s39b_rule_x_lev_check.py [--sample]"""
import json as _json
from s34_lib import *
from s34_lib import bisect_left
from s24_lib import _read_csv
from s25_lib import month_ends

GOAL = 10.6e8
LUMP0, MON0, MON_STEP, INC0, INC7 = 2000e4, 320e4, 7e4, 3250e4, 4200e4
NM = 84
FEE = {1: 0.002, 2: 0.0095}
GROSS = 0.002
LS = [1.0, 1.25, 1.5, 1.75, 2.0]
KS = [1.0, 0.7, 1.3]
LT = [1.0, 1.5, 2.0]                               # 세후
SIDE = COST / 2
ISA_YEAR, ISA_CAP, TAX_RATE, DEDUCT, ISA_RATE, ISA_FREE = 2000e4, 2e8, 0.22, 250e4, 0.099, (200e4, 400e4)
SHOCK = 0.20
eok = lambda v: f"{v/1e8:.2f}"
pp = lambda v: f"{v*100:.1f}%"
Lnm = lambda L: f"L={L:g}"

r_ = R['QQQ']
DS, ADJ = r_.ds, r_.adj
N = len(DS)
dd_, dv_ = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)
CASH_D = [max(0.0, x - 0.4) / 100 / 252 for x in RATE]
CQ = cal('QQQ')
EXPK = {k: CQ.exp(scale(CUR7, k)) for k in KS}


def synth(adj, rate, L):
    out = [1.0]
    for k in range(1, len(adj)):
        x = L * (adj[k] / adj[k - 1] - 1 + GROSS / 252) - (L - 1) * (rate[k] + 0.6) / 100 / 252 - FEE[L] / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return out


def cumidx(daily):
    out = [1.0]
    for x in daily[1:]:
        out.append(out[-1] * (1 + x))
    return out


C1, C2 = synth(ADJ, RATE, 1), synth(ADJ, RATE, 2)
RC = {k: (simulate(DS, C1, EXPK[k], COST, CASH_D)[0], simulate(DS, C2, EXPK[k], COST, CASH_D)[0]) for k in KS}
CI = cumidx(CASH_D)


# ================================================================ 적립 일정 (39단계와 같음)
def schedule(first_lump_idx, month_end_idx, month_of):
    out = [(first_lump_idx, LUMP0)]
    nfeb = 0
    for k in range(NM):
        a = MON0 + MON_STEP * (k // 12)
        if month_of[k] == 2:
            a += INC0 + (INC7 - INC0) * nfeb / 6
            nfeb += 1
        out.append((month_end_idx[k], a))
    return out


MON = []
for i, d in enumerate(DS):
    if not MON or (MON[-1][0], MON[-1][1]) != (d.year, d.month):
        MON.append([d.year, d.month, i, i])
    else:
        MON[-1][3] = i
last = DS[-1]
nb = last + dt.timedelta(days=1)
while nb.weekday() >= 5:
    nb += dt.timedelta(days=1)
if (MON[-1][0], MON[-1][1]) == (last.year, last.month) and nb.month == last.month:
    MON = MON[:-1]
WINS = []
for s in range(len(MON) - NM + 1):
    ms = MON[s:s + NM]
    sch = schedule(ms[0][2], [m[3] for m in ms], [m[1] for m in ms])
    WINS.append({'s': s, 'start': f"{ms[0][0]}-{ms[0][1]:02d}", 'i0': ms[0][2], 'e': ms[-1][3], 'last24': MON[s + NM - 24][2], 'mid12': MON[s + NM - 6][2], 'sch': sch})
if SAMPLE:
    WINS = WINS[::20]
PRIN = sum(a for _, a in WINS[0]['sch'])


def end_val(cv, w):
    return sum(a * cv[w['e']] / cv[i] for i, a in w['sch'] if cv[i] > 0)


def daily_vals(cv, i0, e, sch):
    add = {}
    for i, a in sch:
        add[i] = add.get(i, 0.0) + a
    U, out, pr, P_ = 0.0, [], [], 0.0
    for t in range(i0, e + 1):
        if t in add:
            U += add[t] / cv[t] if cv[t] > 0 else 0.0
            P_ += add[t]
        out.append(U * cv[t])
        pr.append(P_)
    return out, pr


def flow_dd(V, PR, k24):
    """돈 흐름 반영 낙폭(39단계 정의). -> (창 MDD, 마지막 24개월 MDD, −50% 아래 날수)"""
    peak = pp_ = 0.0
    mdd = m24 = 0.0
    d50 = 0
    for k, (v, p) in enumerate(zip(V, PR)):
        ref = peak + (p - pp_)
        if v >= ref:
            peak, pp_ = v, p
            dd = 0.0
        else:
            dd = v / ref - 1
        if dd < mdd:
            mdd = dd
        if k >= k24 and dd < m24:
            m24 = dd
        if dd < -0.5:
            d50 += 1
    return mdd, m24, d50


def combo_stats(VA, VB, PR, k24, L):
    a, b = 2 - L, L - 1
    V = [a * x + b * y for x, y in zip(VA, VB)] if b else VA
    if not a:
        V = VB
    return V[-1], flow_dd(V, PR, k24)


def summarize(rows):
    end = [r[0] for r in rows]
    mdd = [r[1][0] for r in rows]
    h30 = [r[0] for r in rows if r[1][1] < -0.30]
    return {'n': len(end), 'worst': min(end), 'p10': q(end, .1), 'p25': q(end, .25), 'p50': q(end, .5), 'p75': q(end, .75),
            'goal': sum(1 for v in end if v >= GOAL) / len(end), 'below': sum(1 for v in end if v < PRIN) / len(end),
            'mdd_med': q(mdd, .5), 'mdd_p10': q(mdd, .1), 'mdd_min': min(mdd), 'dd30_24': len(h30) / len(end), 'dd30_24_med': q(h30, .5) if h30 else None,
            'd50_any': sum(1 for r in rows if r[1][2] > 0) / len(rows)}


# ================================================================ 2 · 4 역사: k × L
HIST = {}
HEND = {}
for k in KS:
    rows = {L: [] for L in LS}
    for w in WINS:
        VA, PR = daily_vals(RC[k][0], w['i0'], w['e'], w['sch'])
        VB, _ = daily_vals(RC[k][1], w['i0'], w['e'], w['sch'])
        k24 = w['last24'] - w['i0']
        for L in LS:
            rows[L].append(combo_stats(VA, VB, PR, k24, L))
    for L in LS:
        HIST[(k, L)] = summarize(rows[L])
        HEND[(k, L)] = [r[0] for r in rows[L]]
print('역사 완료', len(WINS), elapsed())

# ================================================================ 1 ② · ④ 최악 창
HS = {k: [EXPK[k][0]] + EXPK[k][:-1] for k in KS}   # hs[t] = t 종가 체결 뒤 보유(1) / 현금(0)
hs = HS[1.0]
W1 = []
for L, ln in ((1.0, '②'), (2.0, '④')):
    xs = HEND[(1.0, L)]
    j = min(range(len(xs)), key=lambda i: xs[i])
    w = WINS[j]
    tr = [(DS[t], '매수' if hs[t] else '매도') for t in range(w['i0'] + 1, w['e'] + 1) if hs[t] != hs[t - 1]]
    held = sum(1 for t in range(w['i0'] + 1, w['e'] + 1) if hs[t - 1]) / (w['e'] - w['i0'])
    held_y = {}
    for t in range(w['i0'] + 1, w['e'] + 1):
        y = DS[t].year
        a, b = held_y.get(y, (0, 0))
        held_y[y] = (a + (1 if hs[t - 1] else 0), b + 1)
    W1.append({'line': ln, 'start': w['start'], 'end': str(DS[w['e']]), 'v2': HEND[(1.0, 1.0)][j], 'v4': HEND[(1.0, 2.0)][j], 'held': held, 'trades': tr,
               'held_y': {y: a / b for y, (a, b) in held_y.items()}, 'start_state': '보유' if hs[w['i0']] else '현금(방어 중)'})

# ================================================================ 5 하루 −20% (역사)
SHK = {'mid': {L: [] for L in LS}, 'end': {L: [] for L in LS}, 'none': 0}
m_base = CQ.ma(CUR7['S'], CUR7['B'])
h_base = CQ.hy(CUR7['win'], CUR7['margin'], CUR7['lag'], CUR7['ne'], CUR7['nx'])
for w in WINS:
    for mode in ('mid', 'end'):
        if mode == 'mid':
            ts = next((t for t in range(w['mid12'], w['e'] + 1) if hs[t - 1] == 1), None)
        else:
            ts = w['e'] if hs[w['e'] - 1] == 1 else None
        if ts is None:
            for L in LS:
                SHK[mode][L].append(None)
            if mode == 'mid':
                SHK['none'] += 1
            continue
        ji = CQ.ii[ts]
        if CQ.ii[ts - 1] == ji:                    # 지수 휴장일 대비(그날 지수 거래 없음) — 다음 지수일부터
            ji += 1
        ic = CQ.idx_c[:ji] + [x * (1 - SHOCK) for x in CQ.idx_c[ji:]]
        mm = ma_states_arr(ic, 200, CUR7['S'], CUR7['B'])
        ex = [0.0 if ((ii >= 0 and mm[ii]) or (hi >= 0 and h_base[hi])) else 1.0 for ii, hi in zip(CQ.ii, CQ.hi)]
        adj = ADJ[:ts] + [x * (1 - SHOCK) for x in ADJ[ts:]]
        c1, c2 = synth(adj, RATE, 1), synth(adj, RATE, 2)
        r1, r2 = simulate(DS, c1, ex, COST, CASH_D)[0], simulate(DS, c2, ex, COST, CASH_D)[0]
        e1, e2 = end_val(r1, w), end_val(r2, w)
        for L in LS:
            SHK[mode][L].append((2 - L) * e1 + (L - 1) * e2)
SHOCKT = {}
for mode in ('mid', 'end'):
    for L in LS:
        v = [x if x is not None else b for x, b in zip(SHK[mode][L], HEND[(1.0, L)])]
        SHOCKT[(mode, L)] = {'p50': q(v, .5), 'p10': q(v, .1), 'goal': sum(1 for x in v if x >= GOAL) / len(v),
                             'd50': q(v, .5) - HIST[(1.0, L)]['p50'], 'd10': q(v, .1) - HIST[(1.0, L)]['p10'], 'dgoal': sum(1 for x in v if x >= GOAL) / len(v) - HIST[(1.0, L)]['goal']}
print('충격 완료', elapsed())


# ================================================================ 6 세후 엔진 (20단계 B 모형 · 두 상품 벌 · 리밸런싱 없음)
def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def run_tax(i0, e, sch, hs_, PI1, PI2, PO1, PO2, CAI, CAO, YR, MAY, L, tax=True):
    """ISA 몫 = (2−L) PI1 + (L−1) PI2 · 해외 몫 = (2−L) PO1 + (L−1) PO2. 룰대로 매매(한쪽 0.05%) · 방어 중 현금 지수(CAI · CAO).
    ISA 연 2,000만(달력 연도) 먼저, 나머지 해외. 해외: 매도 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말 납부(현금 먼저). 7년 끝 청산. ISA: 끝에 순이익 − 비과세 → 9.9%.
    -> (세후, 세전 평가액, 세금)"""
    w1, w2 = 2 - L, L - 1
    SL = [['i', w1, PI1, CAI], ['i', w2, PI2, CAI], ['o', w1, PO1, CAO], ['o', w2, PO2, CAO]]
    SL = [s for s in SL if s[1] > 0]
    V = [0.0] * len(SL)
    B = [0.0] * len(SL)
    C = [0.0] * len(SL)
    add = {}
    used = {}
    for t, a in sch:
        y = YR[t]
        room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0)))
        used[y] = used.get(y, 0.0) + room
        add.setdefault(t, [0.0, 0.0])
        add[t][0] += room
        add[t][1] += a - room
    gains, paid, prin_i = {}, 0.0, 0.0
    for t in range(i0, e + 1):
        if t > i0:
            h0 = hs_[t - 1]
            for j, (acc, wt, P, CA) in enumerate(SL):
                if h0:
                    V[j] *= P[t] / P[t - 1]
                else:
                    C[j] *= CA[t] / CA[t - 1]
            if hs_[t] != h0:
                for j, (acc, wt, P, CA) in enumerate(SL):
                    if hs_[t] == 0:
                        if acc == 'o':
                            gains[YR[t]] = gains.get(YR[t], 0.0) + V[j] * (1 - SIDE) - B[j]
                        C[j] += V[j] * (1 - SIDE)
                        V[j] = B[j] = 0.0
                    else:
                        V[j] = B[j] = C[j] * (1 - SIDE)
                        C[j] = 0.0
        if t in add:
            ai, ao = add[t]
            prin_i += ai
            for j, (acc, wt, P, CA) in enumerate(SL):
                a = wt * (ai if acc == 'i' else ao)
                if hs_[t]:
                    V[j] += a
                    B[j] += a
                else:
                    C[j] += a
        if tax and t in MAY and t > i0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                oj = [j for j, s in enumerate(SL) if s[0] == 'o']
                cs = sum(C[j] for j in oj)
                if cs >= T:
                    for j in oj:
                        C[j] -= T * C[j] / cs if cs else 0.0
                else:
                    rem = T - cs
                    for j in oj:
                        C[j] = 0.0
                    vs = sum(V[j] for j in oj)
                    for j in oj:
                        if vs > 0 and V[j] > 0:
                            f = max(0.0, 1 - rem / vs)
                            V[j] *= f
                            B[j] *= f
    pre = sum(V) + sum(C)
    if not tax:
        return pre, pre, 0.0
    for j, s in enumerate(SL):
        if s[0] == 'o':
            gains[YR[e]] = gains.get(YR[e], 0.0) + V[j] - B[j]
    owed = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gains.values())
    tot_i = sum(V[j] + C[j] for j, s in enumerate(SL) if s[0] == 'i')
    ti = isa_tax(tot_i - prin_i)
    return pre - owed - ti, pre, paid + owed + ti


# 역사 원화 경로(환율 2003-12~): ISA 1배 = TIGER 133690 ≈ QQQ × 환율 · ISA 2배 = 418660 ≈ 원화 총수익의 37단계 식 2배 · 해외 QQQM = QQQ × 환율 · QLD = 합성 2배 × 환율
fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
FX = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, DS, None)
IFX = next(i for i, (f, d) in enumerate(zip(FX, DS)) if f and d >= fxd[0][0])
FX = [f if i >= IFX else FX[IFX] for i, f in enumerate(FX)]
_, _cd = _read_csv(DATA / 'kr_cd91_monthly.csv')
CDM = {r[0]: float(r[1]) for r in _cd}
CDD = [max(0.0, CDM.get(f"{d.year}-{d.month:02d}", CDM[max(CDM)])) / 100 / 252 for d in DS]
KI = cumidx(CDD)
P1K = [c * f for c, f in zip(C1, FX)]
P2K_ISA = synth(P1K, RATE, 2)
P2K_OV = [c * f for c, f in zip(C2, FX)]
CAO_K = [c * f for c, f in zip(CI, FX)]
YRH = [d.year for d in DS]
MAYH = {i for i in range(N - 1) if DS[i].month == 5 and DS[i + 1].month == 6}
TW = [w for w in WINS if w['i0'] > IFX]
TAXH = {L: [run_tax(w['i0'], w['e'], w['sch'], hs, P1K, P2K_ISA, P1K, P2K_OV, KI, CAO_K, YRH, MAYH, L) for w in TW] for L in LT}
print('세후 역사 완료', len(TW), elapsed())

# ================================================================ 부트스트랩 (22단계 C · QQQ)
NB = 5 if SAMPLE else N_BOOT
BME_ = month_ends(BDATES[:K1 + 1])
mlist = [m for m in BME_ if m > K0][:NM]
BSCH = schedule(K0, mlist, [BDATES[m].month for m in mlist])
BEND = mlist[-1]
B24 = mlist[59] + 1 - K0
YRB = [d.year for d in BDATES]
MAYB = {i for i in range(len(BDATES) - 1) if BDATES[i].month == 5 and BDATES[i + 1].month == 6}
rr = [RATE[k] for k in range(1, N)]
BROWS = {(k, L): [] for k in KS for L in LS}
BTAX = {L: [] for L in LT}
BPRE = {L: [] for L in (1.0, 2.0)}
for js in blocks()['QQQ'][:NB]:
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    cd = [max(0.0, x - 0.4) / 100 / 252 for x in rt]
    ci = cumidx(cd)
    bd = BDATES[:len(adj)]
    for k in KS:
        p = scale(CUR7, k)
        m_ = ma_states_arr(close, 200, p['S'], p['B'])
        h_ = hy_states_arr(hy, p['win'], p['margin'], p['ne'], p['nx'], p['lag'])
        h_ = [False] * HYLAG + h_[:-HYLAG]
        ex = [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]
        r1, r2 = simulate(bd, c1, ex, COST, cd)[0], simulate(bd, c2, ex, COST, cd)[0]
        VA, PR = daily_vals(r1, K0, BEND, BSCH)
        VB, _ = daily_vals(r2, K0, BEND, BSCH)
        for L in LS:
            BROWS[(k, L)].append(combo_stats(VA, VB, PR, B24, L))
        if k == 1.0:
            hsb = [ex[0]] + ex[:-1]
            for L in LT:
                BTAX[L].append(run_tax(K0, BEND, BSCH, hsb, c1, c2, c1, c2, ci, ci, YRB, MAYB, L))
            for L in (1.0, 2.0):
                BPRE[L].append(run_tax(K0, BEND, BSCH, hsb, c1, c2, c1, c2, ci, ci, YRB, MAYB, L, tax=False)[0])
BOOT = {key: summarize(v) for key, v in BROWS.items()}
print('부트스트랩 완료', elapsed())


def tax_sum(rows):
    a = [r[0] for r in rows]
    b = [r[1] for r in rows]
    return {'n': len(a), 'worst': min(a), 'p10': q(a, .1), 'p50': q(a, .5), 'goal': sum(1 for x in a if x >= GOAL) / len(a), 'below': sum(1 for x in a if x < PRIN) / len(a),
            'pre_p10': q(b, .1), 'pre_p50': q(b, .5), 'pre_goal': sum(1 for x in b if x >= GOAL) / len(b), 'tax_med': q([r[2] for r in rows], .5)}


TH = {L: tax_sum(TAXH[L]) for L in LT}
TB = {L: tax_sum(BTAX[L]) for L in LT}

# ================================================================ 시험: L=1 · 2 = 39단계 ② · ④
TEST = []
j39 = _json.load(open(BASE / 'STAGE39_result.json', encoding='utf-8'))
for L, ln in ((1.0, '②'), (2.0, '④')):
    h, o = HIST[(1.0, L)], j39['hist'][ln]
    for key in ('worst', 'p10', 'p50', 'goal', 'below', 'mdd_med', 'dd30_24'):
        TEST.append({'what': f"역사 {Lnm(L)} {key} = 39단계 {ln}", 'got': h[key], 'exp': o[key]})
    if not SAMPLE:
        b, o = BOOT[(1.0, L)], j39['boot'][ln]
        for key in ('p10', 'p50', 'goal', 'below'):
            TEST.append({'what': f"부트 {Lnm(L)} {key} = 39단계 {ln}", 'got': b[key], 'exp': o[key]})
        bp = BPRE[L]
        TEST.append({'what': f"부트 세후 엔진(세금 끔) {Lnm(L)} 중앙 = 39단계 {ln}", 'got': q(bp, .5), 'exp': o['p50']})
        TEST.append({'what': f"부트 세후 엔진(세금 끔) {Lnm(L)} 하위 10% = 39단계 {ln}", 'got': q(bp, .1), 'exp': o['p10']})
for t in TEST:
    t['ok'] = abs(t['got'] - t['exp']) <= max(1e-9, abs(t['exp']) * 1e-9) + (1.0 if abs(t['exp']) > 1e3 else 0.0)
print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))

# ================================================================ 결론 한 줄 재료
bestL = max(LT, key=lambda L: TB[L]['goal'])
KL = {k: BOOT[(k, bestL)] for k in (0.7, 1.3)}
LINE = (f"세후 · 부트스트랩 기준 10.6억 도달은 L={bestL:g}가 {pp(TB[bestL]['goal'])}, 하위 10%는 L=1 대비 {(TB[bestL]['p10'] - TB[1.0]['p10'])/1e8:+.2f}억, "
        f"최대 낙폭 중앙 {pc(BOOT[(1.0, bestL)]['mdd_med'])}. 룰이 어긋난 경우(k=0.7 · 1.3) 도달 {pp(KL[0.7]['goal'])} · {pp(KL[1.3]['goal'])} · "
        f"하위 10% {eok(KL[0.7]['p10'])} · {eok(KL[1.3]['p10'])}억(세전, k=1 은 {pp(BOOT[(1.0, bestL)]['goal'])} · {eok(BOOT[(1.0, bestL)]['p10'])}억).")

# ================================================================ 보고서
L_ = ['# 39b단계. 룰 × 배수 — 결정 전 확인', '',
      f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · **룰 숫자 변경 없음 · 측정만** · 39단계 계산 재사용(같은 적립 · 같은 곡선)" + (' · **표본 실행**' if SAMPLE else ''), '',
      '## 결론', '', '(표를 보고 작성)', '',
      '## 결론 한 줄 (지시문 형식)', '', f"**{LINE}**", '',
      '## 제가 정한 것', '',
      '1. **L 섞기** = 39단계 ② 곡선(1배 + 룰)과 ④ 곡선(2배 + 룰)에 매수(일시금 · 적립)마다 (2−L) : (L−1) 로 나눠 넣고 리밸런싱 없음. 두 벌이 같은 룰로 같이 팔고 같이 사며, 방어 중 각 벌의 현금은 복귀 때 자기 상품으로 돌아감(벌마다 따로 — 복귀 때 비율을 다시 맞추지 않음). 그래서 끝 잔고는 (2−L)×② + (L−1)×④ 로 정확히 선형, 낙폭은 일별 합으로 다시 계산.',
      '2. **부트스트랩 낙폭(3)** = 39단계와 같은 돈 흐름 반영 낙폭, 경로 예열 1년 뒤 첫 7년 적립 창. "마지막 24개월" = 61번째 달 첫날 ~ 끝.',
      '3. **룰 k배(4)** = 34단계 scale(현행 7개 숫자 × k · 일수 반올림 · 최소 2) — k=0.7: S 10 · win 88 · margin 0.7 · lag 14 · ne 4 · B 10 · nx 14 / k=1.3: 20 · 164 · 1.3 · 26 · 6 · 20 · 26. 역사 · 부트스트랩 모두 같은 k 룰로 신호 다시 계산.',
      f"4. **하루 −20%(5)** = 역사 창마다 마지막 해 가운데(끝 6개월 전 첫날) 이후 첫 **보유일**에 지수 · QQQ 종가를 그날부터 영구히 20% 낮춤(2배는 그날 약 −40%). 그날 룰은 반응 못 하고, 그 뒤엔 낮아진 지수로 200일선 신호를 다시 계산(HY 는 그대로). 마지막 해 가운데 이후 보유일이 없는 창 {SHK['none']}개는 영향 없음. 참고로 **끝날 충격**(룰이 반응할 시간 0)도 같이.",
      '5. **세후(6)** = 20단계 B 모형: 달력 연도마다 ISA 2,000만(지시문) 먼저 · 나머지 해외, ISA 안 매매 비과세 · 끝에 순이익 − 비과세(200 · 400만, 20단계 부부 기준 그대로) → 9.9%, 해외는 룰 매도마다 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말 납부(현금에서 먼저), 7년 끝 청산 과세. 상품: ISA 1배 TIGER 133690 ≈ QQQ × 환율 · ISA 2배 418660 ≈ 원화 총수익에 37단계 2배 식(환노출 2배) · 해외 QQQM ≈ QQQ × 환율 · QLD ≈ 합성 2배 × 환율. 39단계와 맞추려고 **매매 비용 한쪽 0.05% · 방어 중 이자(해외 = 달러 발행어음 × 환율 · ISA = 원화 발행어음 CD91)를 넣음**(20단계 원판은 둘 다 0). 이자 세금 없음. 환율 자료가 2003-12~ 라 세후 역사 창은 2004-01~ 시작.',
      '6. **세후 부트스트랩** = 환율 경로가 없어 환율 고정(달러 수익률 그대로 원화로 봄) — 세금 규칙만 얹은 것. 세금을 끄면 39단계 ② · ④ 부트스트랩과 같아짐(시험).', '',
      '## 시험 — L=1 · 2 가 39단계 ② · ④ 와 같은가', '', f"{sum(t['ok'] for t in TEST)} / {len(TEST)} 일치" + ('' if all(t['ok'] for t in TEST) else ' — **불일치 있음**: ' + ', '.join(t['what'] for t in TEST if not t['ok'])), '']
L_ += ['## 1. ② · ④ 최악이 둘 다 6.51억인 이유', '', '| 줄 | 최악 창(시작 ~ 끝) | 시작 때 상태 | ② 끝 잔고 | ④ 끝 잔고 | 창 안 보유 일수 비중 | 창 안 매매(체결일) |', '|---|---|---|---|---|---|---|']
for w in W1:
    L_.append(f"| {w['line']} | {w['start']} ~ {w['end']} | {w['start_state']} | {eok(w['v2'])} | {eok(w['v4'])} | {pp(w['held'])} | " + ' · '.join(f"{d} {s}" for d, s in w['trades']) + ' |')
L_ += ['', '해마다 보유 일수 비중:', '']
for w in W1:
    L_.append(f"- {w['line']} 최악 창({w['start']}): " + ' · '.join(f"{y} {v*100:.0f}%" for y, v in sorted(w['held_y'].items())))
L_ += ['', '## 2. 배수 격자 — 룰을 얹은 채 L (단위 억 · 원금 ' + f"{PRIN/1e8:.2f}억)", '']
for src, D_ in (('역사 (1999-04~ 매월 시작 ' + f"{len(WINS)}창)", HIST), (f"부트스트랩 (22단계 C {NB}경로)", BOOT)):
    L_ += [f"### {src}", '', '| L | 최악 | 하위 10% | 하위 25% | 중앙 | 상위 25% | 10.6억 도달 | 원금 아래 | 창 안 최대 낙폭 중앙 · 하위 10% · 최악 |', '|---|---|---|---|---|---|---|---|---|']
    for L in LS:
        h = D_[(1.0, L)]
        L_.append(f"| {Lnm(L)} | {eok(h['worst'])} | **{eok(h['p10'])}** | {eok(h['p25'])} | {eok(h['p50'])} | {eok(h['p75'])} | **{pp(h['goal'])}** | {pp(h['below'])} | {pc(h['mdd_med'])} · {pc(h['mdd_p10'])} · {pc(h['mdd_min'])} |")
    L_.append('')
L_ += ['## 3. 부트스트랩 쪽 아픔', '', '| L | 창 안 최대 낙폭 중앙 | 하위 10% | 최악 | 마지막 24개월 −30% 넘게 빠진 경로 | 그 경로 끝 잔고 중앙(억) | −50% 아래 날이 있는 경로 |', '|---|---|---|---|---|---|---|']
for L in LS:
    h = BOOT[(1.0, L)]
    L_.append(f"| {Lnm(L)} | **{pc(h['mdd_med'])}** | {pc(h['mdd_p10'])} | {pc(h['mdd_min'])} | {pp(h['dd30_24'])} | {eok(h['dd30_24_med']) if h['dd30_24_med'] is not None else '—'} | {pp(h['d50_any'])} |")
L_ += ['', '## 4. 룰이 어긋나면 — 34단계 벌 k = 0.7 · 1.3 (세전)', '', '| L | 룰 | 역사 도달 · 하위 10% · 최대 낙폭 중앙 | 부트 도달 · 하위 10% · 최대 낙폭 중앙 |', '|---|---|---|---|']
for L in LS:
    for k in KS:
        h, b = HIST[(k, L)], BOOT[(k, L)]
        L_.append(f"| {Lnm(L)} | k={k:g}{' (현행)' if k == 1 else ''} | {pp(h['goal'])} · {eok(h['p10'])} · {pc(h['mdd_med'])} | {pp(b['goal'])} · {eok(b['p10'])} · {pc(b['mdd_med'])} |")
L_ += ['', '## 5. 마지막 해 하루 −20% (역사 · 세전)', '', '| L | 충격 없음 중앙 · 하위 10% · 도달 | 마지막 해 가운데 충격: 중앙 · 하위 10% · 도달 (차이) | 끝날 충격(참고): 중앙 · 하위 10% · 도달 (차이) |', '|---|---|---|---|']
for L in LS:
    h, a, e = HIST[(1.0, L)], SHOCKT[('mid', L)], SHOCKT[('end', L)]
    L_.append(f"| {Lnm(L)} | {eok(h['p50'])} · {eok(h['p10'])} · {pp(h['goal'])} | {eok(a['p50'])} · {eok(a['p10'])} · {pp(a['goal'])} ({a['d50']/1e8:+.2f} · {a['d10']/1e8:+.2f}억 · {a['dgoal']*100:+.1f}%p) | "
              f"{eok(e['p50'])} · {eok(e['p10'])} · {pp(e['goal'])} ({e['d50']/1e8:+.2f} · {e['d10']/1e8:+.2f}억 · {e['dgoal']*100:+.1f}%p) |")
L_ += ['', '## 6. 세후 7년 끝 잔고 (억)', '', '| L | 역사 2004-01~ (' + f"{len(TW)}창) 최악 · 하위 10% · 중앙 · 도달 · 원금 아래 | 역사 세전(같은 엔진) 하위 10% · 중앙 · 도달 | 부트 세후 최악 · 하위 10% · 중앙 · 도달 · 원금 아래 | 부트 세금 중앙 |", '|---|---|---|---|---|']
for L in LT:
    h, b = TH[L], TB[L]
    L_.append(f"| {Lnm(L)} | {eok(h['worst'])} · **{eok(h['p10'])}** · {eok(h['p50'])} · **{pp(h['goal'])}** · {pp(h['below'])} | {eok(h['pre_p10'])} · {eok(h['pre_p50'])} · {pp(h['pre_goal'])} | "
              f"{eok(b['worst'])} · **{eok(b['p10'])}** · {eok(b['p50'])} · **{pp(b['goal'])}** · {pp(b['below'])} | {eok(b['tax_med'])} |")
L_ += ['', '## 시험 상세', '', '| 대조 | 이번 | 39단계 | 일치 |', '|---|---|---|---|']
for t in TEST:
    L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
L_ += ['', f"실행 {elapsed()}", '']
OUT = BASE / ('STAGE39B_sample.md' if SAMPLE else 'STAGE39B_RULE_X_LEVERAGE_CHECK.md')
if OUT.exists():
    old = OUT.read_text(encoding='utf-8').split('\n')
    if '## 결론' in old and '## 결론 한 줄 (지시문 형식)' in old:
        keep = old[old.index('## 결론') + 1:old.index('## 결론 한 줄 (지시문 형식)')]
        a = L_.index('## 결론')
        L_ = L_[:a + 1] + keep + L_[L_.index('## 결론 한 줄 (지시문 형식)'):]
write_md(OUT, L_)
if not SAMPLE:
    _json.dump({'line': LINE, 'bestL': bestL, 'test': TEST, 'worst': W1, 'hist': {f"{k}|{L}": v for (k, L), v in HIST.items()}, 'boot': {f"{k}|{L}": v for (k, L), v in BOOT.items()},
                'shock': {f"{m}|{L}": v for (m, L), v in SHOCKT.items()}, 'tax_hist': TH, 'tax_boot': TB},
               open(BASE / 'STAGE39B_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(LINE)
print(f"총 {elapsed()}")
