# -*- coding: utf-8 -*-
"""40단계. "2033년 말 한강 신축 매수 → 이후 10년 은퇴자금" 확률표 (39b 계산 재사용 · 룰 숫자 변경 없음 · 측정만) -> STAGE40_HOME_GOAL.md · STAGE40_result.json
적립 2027-01 시작 · 2033년 말 평가(84개월) · 참고 2034~36 누적 · 입성 뒤 2034~2043.
방법 M1 1배+룰 · M2 1.5배+룰 · M3 2배+룰 · M4 1배 무지성 · M5 M2+내리막 · M6 M3+내리막 · M7 M2+즉시 내리막. 세후 = 20단계 B 모형(39b 와 같은 계산기).
사용: py -3.11 -B s40_home_goal.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s34_lib import *
from s34_lib import bisect_left
from s24_lib import _read_csv
from s25_lib import month_ends

FEE = {1: 0.002, 2: 0.0095}
GROSS = 0.002
SIDE = COST / 2
ISA_YEAR, ISA_CAP, TAX_RATE, DEDUCT, ISA_RATE, ISA_FREE = 2000e4, 2e8, 0.22, 250e4, 0.099, (200e4, 400e4)
LUMP0, MON0, MON_STEP, INC0, INC_STEP = 2000e4, 320e4, 7e4, 3250e4, 160e4
BUF_MON, BUF_FROM, BUF_TO = 300e4, 25, 83                 # 2029-02(25번째 달) ~ 2033-12(83)
COSTH = 1.5e8
SS = [1.0, 1.2, 1.4]
METH = {'M1': (0.0, None), 'M2': (0.5, None), 'M3': (1.0, None), 'M4': (0.0, 'bh'), 'M5': (0.5, 'sell'), 'M6': (1.0, 'sell'), 'M7': (0.5, 'now')}
MS_ = list(METH)
SHOCK_M = ['M1', 'M2', 'M3', 'M5', 'M6', 'M7']
E_M = ['M1', 'M2', 'M5']
YEARS_EVAL = [2033, 2034, 2035, 2036]
NMON = 204                                                # 2027-01 ~ 2043-12
G0, D0, A0 = 0.05, 9e8, 3e8
SHOCK = 0.20


def need(Y, D=D0, g=G0, A=A0):
    return D * (1 + g) ** (Y - 2026) + COSTH - A


def loan_pay(A, r=0.045, n=360):
    i = r / 12
    return A * i / (1 - (1 + i) ** -n)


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


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def contrib_amounts(s, months, pay=0.0):
    """월 k(0 = 2027-01) 적립액: 월 (320만 + 7만 × 해) × s − pay, 2월이면 + 인센 (3,250만 + 160만 × 해) × s."""
    out = []
    for k in months:
        y = k // 12
        a = (MON0 + MON_STEP * y) * s - pay
        if k % 12 == 1:
            a += (INC0 + INC_STEP * y) * s
        out.append(a)
    return out


def run(P1, P2, CA, hs, YR, MAY, sched, w2, t0, t1, glide=None, gmode=None, evals=(), dd_end=None, l24=None):
    """두 계좌(ISA · 해외) × 두 벌(1배 P1 · 2배 P2). 같은 룰(hs[t] = t 종가 뒤 보유 1 / 현금 0), 한쪽 0.05%, 방어 중 현금 지수 CA.
    적립 sched{t: 금액}: 달력 연도 ISA 2,000만(누적 2억) 먼저 · 나머지 해외. 벌 비중 = 2배 w2(glide 이후 0).
    gmode 'sell' = glide 이후 첫 룰 매도(또는 방어 중이면 첫 복귀) 때 2배 몫을 1배 몫으로 · 'now' = glide 날 종가에 교체 · 'bh' = 무지성(hs 무시, 항상 보유).
    해외: 매도 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말 납부. evals 시점 세후 = 평가액 − 해외 미납 · 미실현 세금 − ISA 9.9%.
    -> {'ev': {t: (세후, 그때까지 세금 합)}, 'mdd': 돈 흐름 반영 MDD(t0..dd_end), 'state': 끝 상태}"""
    V = [0.0, 0.0, 0.0, 0.0]                              # 0 ISA1 · 1 ISA2 · 2 해외1 · 3 해외2
    B = [0.0, 0.0, 0.0, 0.0]
    C = [0.0, 0.0, 0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = paid = 0.0
    dead = False
    bh = gmode == 'bh'
    ev = {}
    evs = set(evals)
    peak = pp_ = pf = 0.0
    mdd = m24 = 0.0
    dde = dd_end if dd_end is not None else -1
    l24_ = l24 if l24 is not None else 10 ** 9
    for t in range(t0, t1 + 1):
        h1 = 1 if bh else hs[t]
        if t > t0:
            h0 = 1 if bh else hs[t - 1]
            if h0:
                r1 = P1[t] / P1[t - 1]
                r2 = P2[t] / P2[t - 1]
                V[0] *= r1; V[2] *= r1; V[1] *= r2; V[3] *= r2
            else:
                rc = CA[t] / CA[t - 1]
                C[0] *= rc; C[1] *= rc; C[2] *= rc; C[3] *= rc
            if h1 != h0:
                if h1 == 0:
                    y = YR[t]
                    for j in range(4):
                        if V[j]:
                            pr = V[j] * (1 - SIDE)
                            if j >= 2:
                                gains[y] = gains.get(y, 0.0) + pr - B[j]
                            C[j] += pr
                            V[j] = B[j] = 0.0
                    if gmode == 'sell' and not dead and t >= glide:
                        C[0] += C[1]; C[2] += C[3]; C[1] = C[3] = 0.0
                        dead = True
                else:
                    if gmode == 'sell' and not dead and t >= glide:
                        C[0] += C[1]; C[2] += C[3]; C[1] = C[3] = 0.0
                        dead = True
                    for j in range(4):
                        if C[j]:
                            V[j] = B[j] = C[j] * (1 - SIDE)
                            C[j] = 0.0
        if gmode == 'now' and t == glide and not dead:
            if h1:
                y = YR[t]
                for j1, j2 in ((0, 1), (2, 3)):
                    if V[j2]:
                        pr = V[j2] * (1 - SIDE)
                        if j2 == 3:
                            gains[y] = gains.get(y, 0.0) + pr - B[j2]
                        b = pr * (1 - SIDE)
                        V[j1] += b; B[j1] += b
                        V[j2] = B[j2] = 0.0
            else:
                C[0] += C[1]; C[2] += C[3]; C[1] = C[3] = 0.0
            dead = True
        a = sched.get(t)
        if a:
            y = YR[t]
            room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            ao = a - room
            w = 0.0 if (dead or (glide is not None and t >= glide)) else w2
            parts = ((0, room * (1 - w)), (1, room * w), (2, ao * (1 - w)), (3, ao * w))
            for j, x in parts:
                if x:
                    if h1:
                        V[j] += x; B[j] += x
                    else:
                        C[j] += x
            pf += a
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                pf -= T
                cs = C[2] + C[3]
                if cs >= T:
                    if cs:
                        f = 1 - T / cs
                        C[2] *= f; C[3] *= f
                else:
                    rem = T - cs
                    C[2] = C[3] = 0.0
                    vs = V[2] + V[3]
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        V[2] *= f; V[3] *= f; B[2] *= f; B[3] *= f
        if t <= dde:
            tot = V[0] + V[1] + V[2] + V[3] + C[0] + C[1] + C[2] + C[3]
            ref = peak + (pf - pp_)
            if tot >= ref:
                peak, pp_ = tot, pf
            else:
                d = tot / ref - 1
                if d < mdd:
                    mdd = d
                if t >= l24_ and d < m24:
                    m24 = d
        if t in evs:
            tot = V[0] + V[1] + V[2] + V[3] + C[0] + C[1] + C[2] + C[3]
            gl = dict(gains)
            y = YR[t]
            gl[y] = gl.get(y, 0.0) + (V[2] - B[2]) + (V[3] - B[3])
            owed = sum(max(0.0, x - DEDUCT) * TAX_RATE for x in gl.values())
            ti = isa_tax(V[0] + V[1] + C[0] + C[1] - prin_i)
            ev[t] = (tot - owed - ti, paid + owed + ti)
    return {'ev': ev, 'mdd': mdd, 'm24': m24}


# ================================================================ 자료
r_ = R['QQQ']
DS, ADJ = r_.ds, r_.adj
N = len(DS)
dd_, dv_ = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)
CASH_D = [max(0.0, x - 0.4) / 100 / 252 for x in RATE]
_, _cd = _read_csv(DATA / 'kr_cd91_monthly.csv')
CDM = {r[0]: float(r[1]) for r in _cd}
CDP = [CDM.get(f"{d.year}-{d.month:02d}", CDM[max(CDM)]) for d in DS]          # % 연율
CQ = cal('QQQ')
EXP = CQ.exp(CUR7)
HS_H = [EXP[0]] + EXP[:-1]
C1H, C2H = synth(ADJ, RATE, 1), synth(ADJ, RATE, 2)
CIH = cumidx(CASH_D)
YRH = [d.year for d in DS]
MAYH = {i for i in range(N - 1) if DS[i].month == 5 and DS[i + 1].month == 6}
rr = [RATE[k] for k in range(1, N)]
cr = [CDP[k] for k in range(1, N)]
BME_ = month_ends(BDATES[:K1 + 1])
BM = [m for m in BME_ if m > K0][:NMON]                   # 경로 위 월말 색인, 0 = 2027-01
assert all(BDATES[BM[k]].month == k % 12 + 1 for k in range(NMON)), '경로 달력 월 어긋남'
YRB = [d.year for d in BDATES]
MAYB = {i for i in range(len(BDATES) - 1) if BDATES[i].month == 5 and BDATES[i + 1].month == 6}
EVB = {Y: BM[(Y - 2027) * 12 + 11] for Y in YEARS_EVAL + [2043]}
GLB = BM[59] + 1                                          # 2032-01 첫 거래일
SHB = BM[77] + 1                                          # 2033-07 첫 거래일(끝 6개월 전)


def buffer_val(cdp, mends, t_end, k_lo=BUF_FROM, k_hi=BUF_TO, extra_end=None):
    """배우자 버퍼: 월말 300만 원화 발행어음(CD91 − 0.2%p). -> (2033 말, extra_end 말(2034~ 추가 적립 없음 · 이자만))"""
    idx = cumidx([max(0.0, x - 0.2) / 100 / 252 for x in cdp])
    v = sum(BUF_MON * idx[t_end] / idx[mends[k]] for k in range(k_lo, k_hi + 1))
    v2 = v * idx[extra_end] / idx[t_end] if extra_end is not None else None
    return v, v2


def sched_for(s, mends, lump_t, k_hi=83, pay=0.0, k_lo=0, lump=LUMP0):
    a = contrib_amounts(s, range(k_lo, k_hi + 1), pay)
    out = {lump_t: lump} if lump else {}
    for k, x in zip(range(k_lo, k_hi + 1), a):
        out[mends[k]] = out.get(mends[k], 0.0) + x
    return out


def path_signals(close, hy):
    m_ = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
    h_ = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ex = [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]
    return [ex[0]] + ex[:-1]


def boot_path(pid):
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt, cdp = [RATE[0]], [CDP[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
        cdp.extend(cr[j:j + BLOCK])
    n = len(adj)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = path_signals(close, hy)
    out = {'main': {}, 'shock': {}, 'E': {}, 'test': {}}
    e33, e36 = EVB[2033], EVB[2036]
    for M in MS_:
        w2, gm = METH[M]
        for s in SS:
            sc = sched_for(s, BM, K0, k_hi=(2036 - 2027) * 12 + 11)
            r = run(c1, c2, ci, hs, YRB, MAYB, sc, w2, K0, e36, glide=GLB if gm in ('sell', 'now') else None, gmode=gm,
                    evals=[EVB[Y] for Y in YEARS_EVAL], dd_end=e33)
            out['main'][f"{M}|{s}"] = {'v': [r['ev'][EVB[Y]][0] for Y in YEARS_EVAL], 'tax': r['ev'][e33][1], 'mdd': r['mdd']}
    bv, bv43 = buffer_val(cdp, BM, e33, extra_end=EVB[2043])
    out['buf'] = (bv, bv43)
    # 4 하루 −20% (2033-07 이후 첫 보유일)
    ts = next((t for t in range(SHB, e33 + 1) if hs[t - 1] == 1), None)
    out['shock_day'] = ts
    if ts is not None:
        cl2 = close[:ts] + [x * (1 - SHOCK) for x in close[ts:]]
        ad2 = adj[:ts] + [x * (1 - SHOCK) for x in adj[ts:]]
        s1, s2 = synth(ad2, rt, 1), synth(ad2, rt, 2)
        hs2 = path_signals(cl2, hy)
    sc = sched_for(1.0, BM, K0)
    for M in SHOCK_M:
        w2, gm = METH[M]
        if ts is None:
            out['shock'][M] = out['main'][f"{M}|1.0"]['v'][0]
            continue
        r = run(s1, s2, ci, hs2, YRB, MAYB, sc, w2, K0, e33, glide=GLB if gm in ('sell', 'now') else None, gmode=gm, evals=[e33])
        out['shock'][M] = r['ev'][e33][0]
    # 5 입성 뒤 10년: 2033 말 세후에서 need 를 빼고(성공) 또는 그대로(실패) 다시 M1 · 이후 적립 − 추가 대출 상환
    pay = loan_pay(A0)
    e43 = EVB[2043]
    for M in E_M:
        v33 = out['main'][f"{M}|1.0"]['v'][0]
        ok = v33 >= need(2033)
        X = v33 - need(2033) if ok else v33
        sc2 = sched_for(1.0, BM, e33, k_lo=84, k_hi=NMON - 1, pay=pay if ok else 0.0, lump=X)
        r = run(c1, c2, ci, hs, YRB, MAYB, sc2, 0.0, e33, e43, evals=[e43])
        out['E'][M] = (ok, r['ev'][e43][0])
    # 시험: 39b 적립(인센 3,250 + i × 950/6 만)으로 M1 · M3 2033 말
    sc39 = {K0: LUMP0}
    nfeb = 0
    for k in range(84):
        a = MON0 + MON_STEP * (k // 12)
        if BDATES[BM[k]].month == 2:
            a += INC0 + (4200e4 - INC0) * nfeb / 6
            nfeb += 1
        sc39[BM[k]] = sc39.get(BM[k], 0.0) + a
    for M in ('M1', 'M3'):
        w2, gm = METH[M]
        out['test'][M] = run(c1, c2, ci, hs, YRB, MAYB, sc39, w2, K0, BM[83], evals=[BM[83]])['ev'][BM[83]][0]
    return out


# 역사 창(참고 · 환율 고정 · 2033 말만): 1999-04~ 매월 시작 84개월
MON = []
for i, d in enumerate(DS):
    if not MON or (MON[-1][0], MON[-1][1]) != (d.year, d.month):
        MON.append([d.year, d.month, i, i])
    else:
        MON[-1][3] = i
_l = DS[-1]
_nb = _l + dt.timedelta(days=1)
while _nb.weekday() >= 5:
    _nb += dt.timedelta(days=1)
if (MON[-1][0], MON[-1][1]) == (_l.year, _l.month) and _nb.month == _l.month:
    MON = MON[:-1]
HSTARTS = list(range(len(MON) - 84 + 1))


def hist_win(s0):
    """창 s0: 월 k 끝 = MON[s0+k][3]. 2월 인센 · 해 증가는 창 안 순서로(라벨 2027-01 = 시작월). 세금 · ISA 해는 실제 달력."""
    ms = MON[s0:s0 + 84]
    mends = [m[3] for m in ms]
    i0, e = ms[0][2], ms[-1][3]
    gl = ms[60][2]
    out = {}
    for M in MS_:
        w2, gm = METH[M]
        for s in SS:
            sc = sched_for(s, mends, i0)
            r = run(C1H, C2H, CIH, HS_H, YRH, MAYH, sc, w2, i0, e, glide=gl if gm in ('sell', 'now') else None, gmode=gm, evals=[e], dd_end=e)
            out[f"{M}|{s}"] = (r['ev'][e][0], r['mdd'])
    bv, _ = buffer_val(CDP, mends, e)
    out['buf'] = bv
    out['start'] = f"{ms[0][0]}-{ms[0][1]:02d}"
    return out


def task(x):
    kind, i = x
    return (kind, i, boot_path(i) if kind == 'b' else hist_win(i))


if __name__ == '__main__':
    NB = 5 if SAMPLE else N_BOOT
    HW = HSTARTS[::40] if SAMPLE else HSTARTS
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    jobs = [('b', i) for i in range(NB)] + [('h', i) for i in HW]
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            res = pool.map(task, jobs, chunksize=4)
    else:
        res = [task(j) for j in jobs]
    BOOT = [r for k, i, r in res if k == 'b']
    HIST = [r for k, i, r in res if k == 'h']
    print('계산 완료', len(BOOT), len(HIST), elapsed())
    _json.dump({'boot': BOOT, 'hist': HIST, 'nb': NB}, open(BASE / ('STAGE40_raw_sample.json' if SAMPLE else 'STAGE40_raw.json'), 'w', encoding='utf-8'), default=str)
    print(f"총 {elapsed()}")
