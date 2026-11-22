# -*- coding: utf-8 -*-
"""45단계. 구조 실험 2개 — 실험 1 목표 닿으면 잠그기 · 실험 2 잔잔할 때만 2배 -> STAGE45_lock_and_vol.md · .json
엔진 · 비용 · 세금 · 적립 · 8월 룰은 44단계(= 40 · 40-추가) 그대로. 새로 만든 것: 잠금 날짜 고르기(secure · lock_k) · 1배↔2배 전환 계산기(run_sw) · 변동성 판정(vol_dec). 측정만.
사용: py -3.11 -B s45_lock_vol.py [--sample] [--workers N]"""
import sys
import math
import random
import json as _json
from multiprocessing import Pool
from s43_fast_reentry import *
from bisect import bisect_left, bisect_right, insort

MINE3 = 17e8 * 1.03 ** 7
N3 = 35e8 - MINE3 + COSTH - A0                    # 지시: 식의 상승률 5% → 3%
N5 = NEED35                                      # 스트레스 5% = 40-추가 식 그대로
N3A, N5A = NEED35 * 1.03 ** 7, NEED35 * 1.05 ** 7  # 참고 해석: 9.58억 자체가 해마다 오름
NM, NST = NEED35, N3                            # 보충: 본 N = 9.58억(내 집 5% 유지) · 스트레스 = 내 집 3% → 12.59억
NS = {'main': (NM, NST), 'lit': (N3, N5), 'alt': (N3A, N5A)}
NSNAME = {'main': '본(9.58억)', 'lit': '민감도 12.59억', 'alt': '민감도 11.78억'}
WS_ = [0.0, 0.25, 0.5, 0.75, 1.0]               # 고정 배율 1 · 1.25 · 1.5 · 1.75 · 2배(+룰)
KS = [1.00, 1.10]
PS = [50, 75]
LBS = [252, 504]
VWIN = 20
E33 = EVB[2033]
NP = E33 + 2
PRIN40 = LUMP0 + sum(contrib_amounts(1.0, range(84)))
PI_Q = path_inputs('QQQ')
SC40 = sched_for(1.0, BM, K0)


def lvname(w):
    return f"{1 + w:g}배"


# ================================================================ 경로 만들기 (블록 길이 Lb)
def blocks_L(Lb):
    if Lb == BLOCK:
        return blocks()['QQQ']
    rng = random.Random(SEED + 45)
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    return [[rng.randrange(0, n - Lb + 1) for _ in range(nblk)] for _ in range(1000)]


def make_path(js, Lb):
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = PI_Q
    adj, close, hy, rt = [1.0], [c0], [h0], [RATE[0]]
    for j in js:
        for k in range(j, j + Lb):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
        rt.extend(rr[j:j + Lb])
        if len(adj) >= NP:
            break
    return adj[:NP], close[:NP], hy[:NP], rt[:NP]


# ================================================================ 실험 1: 확보액 · 잠금
def secure(after_tax, t, rate_pct, fut, e):
    """t 월말 확보액 = 지금 세후 × 발행어음(그날 금리 고정)으로 e 까지 + 앞으로 넣을 적립금(색인 > t) 각각 e 까지."""
    g = 1 + max(0.0, rate_pct - 0.4) / 100 / 252
    return after_tax * g ** (e - t) + sum(a * g ** (e - i) for i, a in fut if i > t)


def sec_series(ev, mends, rates, sched, e):
    fut = sorted(sched.items())
    return [secure(ev[m][0], m, rates[m], fut, e) for m in mends]


def lock_k(sec, thr, kmax):
    return next((k for k in range(kmax + 1) if sec[k] >= thr), None)


def locked(hs, tl):
    return hs[:tl + 1] + [0] * (len(hs) - tl - 1)


# ================================================================ 실험 2: 1배↔2배 전환 계산기
def run_sw(P1, P2, CA, hs, wt, YR, MAY, sched, t0, t1, evals=()):
    """run() 과 같은 두 계좌(ISA · 해외) × 두 벌(1배 · 2배). wt[t] = t 종가 뒤 보유 벌(0 = 1배 · 1 = 2배). 보유 중 벌이 바뀌면 그날 종가에
    두 계좌 다 전량 교체(팔기 + 사기 각 0.05%, 해외는 실현이익 → 세금). 룰 매수 때는 그날 wt 벌로, 적립금도 보유 중이면 그 벌로."""
    V = [0.0, 0.0, 0.0, 0.0]
    B = [0.0, 0.0, 0.0, 0.0]
    C = [0.0, 0.0, 0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    ev = {}
    evs = set(evals)
    cur = wt[t0]
    nsw = 0
    for t in range(t0, t1 + 1):
        h1 = hs[t]
        w1 = wt[t]
        if t > t0:
            h0 = hs[t - 1]
            if h0:
                r1 = P1[t] / P1[t - 1]
                r2 = P2[t] / P2[t - 1]
                V[0] *= r1; V[2] *= r1; V[1] *= r2; V[3] *= r2
            else:
                rc = CA[t] / CA[t - 1]
                C[0] *= rc; C[1] *= rc; C[2] *= rc; C[3] *= rc
            y = YR[t]
            if h1 != h0:
                if h1 == 0:
                    for j in range(4):
                        if V[j]:
                            pr = V[j] * (1 - SIDE)
                            if j >= 2:
                                gains[y] = gains.get(y, 0.0) + pr - B[j]
                            C[j] += pr
                            V[j] = B[j] = 0.0
                else:
                    for a in (0, 2):
                        tot = C[a] + C[a + 1]
                        if tot:
                            d = a + w1
                            V[d] += tot * (1 - SIDE); B[d] += tot * (1 - SIDE)
                        C[a] = C[a + 1] = 0.0
                    cur = w1
            elif h1 and w1 != cur:
                for a in (0, 2):
                    s_, d = a + cur, a + w1
                    if V[s_]:
                        pr = V[s_] * (1 - SIDE)
                        if a == 2:
                            gains[y] = gains.get(y, 0.0) + pr - B[s_]
                        b = pr * (1 - SIDE)
                        V[d] += b; B[d] += b
                        V[s_] = B[s_] = 0.0
                cur = w1
                nsw += 1
            if not h1:
                cur = w1
        a_ = sched.get(t)
        if a_:
            y = YR[t]
            room = max(0.0, min(a_, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for j, x in ((0, room), (2, a_ - room)):
                if x:
                    if h1:
                        V[j + cur] += x; B[j + cur] += x
                    else:
                        C[j] += x
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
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
        if t in evs:
            tot = sum(V) + sum(C)
            gl = dict(gains)
            y = YR[t]
            gl[y] = gl.get(y, 0.0) + (V[2] - B[2]) + (V[3] - B[3])
            owed = sum(max(0.0, x - DEDUCT) * TAX_RATE for x in gl.values())
            ti = isa_tax(V[0] + V[1] + C[0] + C[1] - prin_i)
            ev[t] = (tot - owed - ti, owed + ti)
    return {'ev': ev, 'nsw': nsw}


def vol20(close):
    out = [None] * len(close)
    r = [None] + [close[i] / close[i - 1] - 1 for i in range(1, len(close))]
    for i in range(VWIN, len(close)):
        x = r[i - VWIN + 1:i + 1]
        m = sum(x) / VWIN
        out[i] = math.sqrt(sum((v - m) ** 2 for v in x) / (VWIN - 1)) * math.sqrt(252)
    return out


def vol_dec(vol, hold, mends, p):
    """월말 m 마다: vol[m] 이 '그날까지(그날 포함) 보유 날들의 vol 분포'의 p 분위 아래(그 분포에서 vol[m] 보다 작은 값의 비율 < p%)면 1(2배) 아니면 0.
    -> {m: (판정, vol, p 분위 값, 분포 크기)}"""
    srt = []
    out = {}
    i = 0
    for m in mends:
        while i <= m:
            if hold[i] and vol[i] is not None:
                insort(srt, vol[i])
            i += 1
        v = vol[m]
        if v is None or not srt:
            out[m] = (0, v, None, len(srt))
            continue
        rk = bisect_left(srt, v) / len(srt)
        qv = srt[min(len(srt) - 1, int(p / 100 * len(srt)))]
        out[m] = (1 if rk < p / 100 else 0, v, qv, len(srt))
    return out


def wt_from(dec, mends, n):
    """t 의 보유 벌 = t 보다 앞선 마지막 월말 판정(월말 m 판정 → m+1 종가부터)."""
    wt = [0] * n
    j = -1
    for t in range(n):
        while j + 1 < len(mends) and mends[j + 1] < t:
            j += 1
        wt[t] = dec[mends[j]][0] if j >= 0 else 0
    return wt


# ================================================================ 부트스트랩 한 경로
def boot_one(arg):
    pid, Lb = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    mends = BM[:84]
    out = {'fix': {}, 'sec': {}, 'lock': {}, 'vol': {}}
    for w in WS_:
        ev_ = [E33] + (mends if w in (0.0, 1.0) else [])
        r = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, evals=ev_)
        out['fix'][w] = r['ev'][E33][0]
        if w in (0.0, 1.0):
            sec = sec_series(r['ev'], mends[:83], rt, SC40, E33)
            out['sec'][w] = max(sec)
            cache = {}
            for nm, (n3, _) in NS.items():
                for k in KS:
                    kk = lock_k(sec, n3 * k, 82)
                    if kk is None:
                        out['lock'][(w, nm, k)] = (None, out['fix'][w])
                        continue
                    if kk not in cache:
                        cache[kk] = run(c1, c2, ci, locked(hs, mends[kk]), YRB, MAYB, SC40, w, K0, E33, evals=[E33])['ev'][E33][0]
                    out['lock'][(w, nm, k)] = (kk, cache[kk])
    vol = vol20(close)
    bme = [m for m in BME_ if m <= E33]
    for p in PS:
        dec = vol_dec(vol, ex, bme, p)
        wt = wt_from(dec, bme, NP)
        r = run_sw(c1, c2, ci, hs, wt, YRB, MAYB, SC40, K0, E33, evals=[E33])
        hd_ = [t for t in range(K0 + 1, E33 + 1) if hs[t]]
        out['vol'][p] = (r['ev'][E33][0], sum(wt[t] for t in hd_) / max(1, len(hd_)), r['nsw'])
    return (pid, Lb), out


# ================================================================ 실제 자료: 변동성 판정(지수 달력) · 거치식
IXD = R['QQQ'].idx_d
_m = CQ.ma(CUR7['S'], CUR7['B'])
_h = CQ.hy(CUR7['win'], CUR7['margin'], CUR7['lag'], CUR7['ne'], CUR7['nx'])
_hi = [bisect_right(hd, d) - 1 for d in IXD]
HOLD_IX = [not (_m[i] or (_hi[i] >= 0 and _h[_hi[i]])) for i in range(len(IXD))]
VOL_IX = vol20(IDX_C)
ME_IX = [i for i in range(len(IXD) - 1) if IXD[i].month != IXD[i + 1].month]


def wt_real(p):
    dec = vol_dec(VOL_IX, HOLD_IX, ME_IX, p)
    wt = []
    j = -1
    for t in range(N):
        while j + 1 < len(ME_IX) and IXD[ME_IX[j + 1]] < DS[t]:
            j += 1
        wt.append(dec[ME_IX[j]][0] if j >= 0 else 0)
    return wt, dec


def lump_var(exp, wt, i0=0, i1=None):
    """거치식: exp[k-1] → k 종가 체결(simulate 와 같음), 보유 배율 wt[k](k 종가 뒤). 룰 매매 한쪽 0.05% · 보유 중 배율 교체 팔기+사기 0.1%."""
    i1 = N - 1 if i1 is None else i1
    eq = [1.0]
    held, lev = exp[i0], wt[i0]
    side = COST / 2
    nsw = 0
    for k in range(i0 + 1, i1 + 1):
        cv = C2 if lev else C1
        r = cv[k] / cv[k - 1] - 1
        v = eq[-1] * (1 + held * r + (1 - held) * CASH_D[k])
        tg, tl = exp[k - 1], wt[k]
        if tg != held:
            v *= 1 - side
            held = tg
        elif held and tl != lev:
            v *= 1 - 2 * side
            nsw += 1
        lev = tl
        eq.append(v)
    return eq, nsw


def mix_curve(w):
    out = [1.0]
    for k in range(1, N):
        out.append(out[-1] * (1 + (1 - w) * (C1[k] / C1[k - 1] - 1) + w * (C2[k] / C2[k - 1] - 1)))
    return out


# ================================================================ 역사 7년 창(39단계 창 · 40 적립 s=1.0 · 세후)
def hist_lock(s0):
    ms = MON[s0:s0 + 84]
    mends = [m[3] for m in ms]
    i0, e = ms[0][2], ms[-1][3]
    sc = sched_for(1.0, mends, i0)
    out = {'start': f"{ms[0][0]}-{ms[0][1]:02d}"}
    for w in (0.0, 1.0):
        r = run(C1H, C2H, CIH, HS_H, YRH, MAYH, sc, w, i0, e, evals=[e] + mends)
        sec = sec_series(r['ev'], mends[:83], RATE, sc, e)
        out[w] = {'v': r['ev'][e][0], 'max_sec': max(sec)}
        for k in KS:
            kk = lock_k(sec, NM * k, 82)
            if kk is None:
                out[w][k] = None
            else:
                v2 = run(C1H, C2H, CIH, locked(HS_H, mends[kk]), YRH, MAYH, sc, w, i0, e, evals=[e])['ev'][e][0]
                out[w][k] = (kk, str(DS[mends[kk]]), v2)
    return out


def interp_line(pts, x):
    """pts = [(원금손실, 도달)] 고정 배율 선. x 에서 선형 보간(바깥이면 가장 가까운 두 점으로 선형 연장, 0~1 로 자름)."""
    pts = sorted(pts)
    if x <= pts[0][0]:
        a, b = pts[0], pts[1]
    elif x >= pts[-1][0]:
        a, b = pts[-2], pts[-1]
    else:
        i = next(i for i in range(1, len(pts)) if pts[i][0] >= x)
        a, b = pts[i - 1], pts[i]
    if b[0] == a[0]:
        y = (a[1] + b[1]) / 2
    else:
        y = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    return min(1.0, max(0.0, y))


def mlabel(k):
    return f"{2027 + k // 12}-{k % 12 + 1:02d}"


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    j44 = _json.load(open(BASE_DIR / 'STAGE44_depth_sell.json', encoding='utf-8')) if (BASE_DIR / 'STAGE44_depth_sell.json').exists() else None
    # ---------------------------------------------------------------- 시험: 손 예시
    g = 1 + (3.4 - 0.4) / 100 / 252
    TEST.append({'what': '확보액 손 예시(세후 8.2억 · 금리 3.4%(→3.0%) · 504거래일 · 적립 1억 252일 뒤 · 지난 적립 1억은 빼고)', 'got': secure(8.2e8, 10, 3.4, [(5, 1e8), (262, 1e8)], 514) / 1e8,
                 'exp': (8.2e8 * g ** 504 + 1e8 * g ** 252) / 1e8})
    tv = [None] * 25 + [0.10, 0.30, 0.20, 0.05, 0.40]
    th = [True] * 30
    d_ = vol_dec(tv, th, [27, 28, 29], 50)
    TEST.append({'what': '변동성 판정 손 예시(분포 0.10·0.30·0.20 → 0.20 은 아래 비율 1/3 < 50% → 2배 · 0.05 → 2배 · 0.40 → 1배)', 'got': ''.join(str(d_[m][0]) for m in (27, 28, 29)), 'exp': '110'})
    TEST.append({'what': '월말 판정 → 다음 날부터 적용 손 예시(월말 2 · 5, 판정 1 · 0)', 'got': ''.join(map(str, wt_from({2: (1,), 5: (0,)}, [2, 5], 8))), 'exp': '00011100'})
    # ---------------------------------------------------------------- 경로 · 계산기 일치
    js0 = blocks()['QQQ'][0]
    a0, c0_, h0_, _, _ = build_path('QQQ', js0)
    pa, pc, ph, prt = make_path(js0, 252)
    TEST.append({'what': '경로 만들기(252) = 22단계 C build_path 경로 0 종가 끝값', 'got': pc[-1], 'exp': c0_[NP - 1]})
    c1_, c2_ = synth(pa, prt, 1), synth(pa, prt, 2)
    ci_ = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in prt])
    hs_ = path_signals(pc, ph)
    for w in (0, 1):
        a_ = run(c1_, c2_, ci_, hs_, YRB, MAYB, SC40, float(w), K0, E33, evals=[E33])['ev'][E33][0]
        b_ = run_sw(c1_, c2_, ci_, hs_, [w] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        TEST.append({'what': f"전환 계산기 run_sw(늘 {w + 1}배) = run(w2={w}) 경로 0 세후(억)", 'got': b_ / 1e8, 'exp': a_ / 1e8})
    big = run(c1_, c2_, ci_, hs_, YRB, MAYB, SC40, 1.0, K0, E33, evals=[E33])['ev'][E33][0]
    TEST.append({'what': '잠금 없음(문턱 ∞) = 기본 2배 경로 0', 'got': (big if lock_k([0.0] * 83, float('inf'), 82) is None else -1) / 1e8, 'exp': big / 1e8})
    for lv in (1, 2):
        eqv, _ = lump_var(EXP, [lv - 1] * N)
        eqs = simulate(DS, CV[lv], EXP, COST, CASH_D)[0]
        TEST.append({'what': f"거치식 전환 계산기(늘 {lv}배) = simulate {lv}배 끝값", 'got': eqv[-1], 'exp': eqs[-1]})
    TEST.append({'what': '지수 달력 보유 표시 → QQQ 달력 = 8월 룰 EXP 일치 날 비율', 'got': sum(1 for t in range(N) if (1.0 if HOLD_IX[II[t]] else 0.0) == EXP[t]) / N, 'exp': 1.0})
    print('시험 준비', elapsed())
    # ---------------------------------------------------------------- 부트스트랩 (252 · 504)
    blocks()
    jobs = [(i, Lb) for Lb in LBS for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot_one, jobs, chunksize=8))
    else:
        BR = dict(boot_one(j) for j in jobs)
    print('부트스트랩', len(BR), elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT = {}
    for Lb in LBS:
        rs = [BR[(i, Lb)] for i in range(NB)]
        for w in WS_:
            v = [r['fix'][w] for r in rs]
            BT[(Lb, 'fix', w)] = {'v': v, 'below': pr(v, lambda x: x < PRIN40), 'p10': q(v, .1), 'p50': q(v, .5),
                                  **{f"succ_{nm}{s}": pr(v, lambda x, T=T: x >= T) for nm, (a, b) in NS.items() for s, T in (('3', a), ('5', b))}}
        for w in (0.0, 1.0):
            for nm, (n3, n5) in NS.items():
                v0 = [r['fix'][w] for r in rs]
                ms_ = [r['sec'][w] for r in rs]
                BT[(Lb, 'lost', w, nm)] = pr(list(zip(ms_, v0)), lambda x: x[0] >= n3 and x[1] < n3)
                for k in KS:
                    xs = [r['lock'][(w, nm, k)] for r in rs]
                    v = [x[1] for x in xs]
                    kk = sorted(x[0] for x in xs if x[0] is not None)
                    BT[(Lb, 'lock', w, nm, k)] = {'v': v, 'succ3': pr(v, lambda x: x >= n3), 'succ5': pr(v, lambda x: x >= n5), 'below': pr(v, lambda x: x < PRIN40),
                                                  'p10': q(v, .1), 'p50': q(v, .5), 'nlock': len(kk) / NB, 'kmed': kk[(len(kk) - 1) // 2] if kk else None}
        for p in PS:
            xs = [r['vol'][p] for r in rs]
            v = [x[0] for x in xs]
            BT[(Lb, 'vol', p)] = {'v': v, 'below': pr(v, lambda x: x < PRIN40), 'p10': q(v, .1), 'p50': q(v, .5), 'share2': sum(x[1] for x in xs) / NB, 'swpy': sum(x[2] for x in xs) / NB / 7,
                                  **{f"succ_{nm}3": pr(v, lambda x, T=a: x >= T) for nm, (a, b) in NS.items()}}
    if j44:
        for w, key in ((0.0, 'S0×B0|1'), (1.0, 'S0×B0|2')):
            TEST.append({'what': f"고정 {lvname(w)}+룰 need 9.58억 도달 = 44단계 S0×B0", 'got': pr(BT[(252, 'fix', w)]['v'], lambda x: x >= NEED35), 'exp': j44['boot'][key]['succ']})
            TEST.append({'what': f"고정 {lvname(w)}+룰 원금 손실 = 44단계 S0×B0", 'got': BT[(252, 'fix', w)]['below'], 'exp': j44['boot'][key]['below']})
    # ---------------------------------------------------------------- 실제 자료: 변동성 거치식 · 2020
    REAL = {}
    seg_ = lambda eq: {nm: seg_metrics(eq, a, b) for nm, a, b in SEG}
    for lv in (1, 2):
        eq = simulate(DS, CV[lv], EXP, COST, CASH_D)[0]
        m = metrics(DS, eq)
        REAL[f"fix{lv}"] = {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['cagr'] / abs(m['mdd']), 'final': eq[-1], 'seg': seg_(eq)}
    V20 = {}
    a_seg, b_seg = bisect_left(DS, SEG[0][1]), bisect_right(DS, SEG[0][2]) - 1
    for p in PS:
        wt, dec = wt_real(p)
        eq, nsw = lump_var(EXP, wt)
        m = metrics(DS, eq)
        hd_all = [t for t in range(1, N) if EXP[t - 1]]
        hd_f = [t for t in hd_all if a_seg <= t <= b_seg]
        avg_all = 1 + sum(wt[t] for t in hd_all) / len(hd_all)
        avg_f = 1 + sum(wt[t] for t in hd_f) / len(hd_f)
        eqm = simulate(DS, mix_curve(avg_f - 1), EXP, COST, CASH_D)[0]
        REAL[f"vol{p}"] = {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['cagr'] / abs(m['mdd']), 'final': eq[-1], 'seg': seg_(eq), 'nsw': nsw, 'swpy': nsw / m['years'],
                           'share2': avg_all - 1, 'avg_front': avg_f, 'fixfront': seg_(eqm)['앞'], 'fixfront_all': metrics(DS, eqm)}
        V20[p] = []
        for i in ME_IX:
            if D(2019, 12, 1) <= IXD[i] <= D(2020, 4, 30):
                t = bisect_right(DS, IXD[i]) - 1
                d0 = dec[i]
                V20[p].append({'date': str(IXD[i]), 'dec': d0[0], 'vol': d0[1], 'q': d0[2], 'rule': EXP[t]})
    print('실제 자료', elapsed())
    # ---------------------------------------------------------------- 역사 7년 창 잠금
    HW = list(range(len(MON) - 83))
    HW = HW[::40] if SAMPLE else HW
    if nw > 1:
        with Pool(nw) as pool:
            HL = pool.map(hist_lock, HW, chunksize=8)
    else:
        HL = [hist_lock(s) for s in HW]
    print('역사 창', len(HL), elapsed())
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= 1e-9 * max(1, abs(t['exp']))
    # ---------------------------------------------------------------- 판정 (사전 등록)
    def line(Lb, key):
        return [(BT[(Lb, 'fix', w)]['below'], BT[(Lb, 'fix', w)][key]) for w in WS_]

    J = {}
    for nm in NS:
        sk = f"succ_{nm}3"
        J1 = {}
        for k in KS:
            c = {}
            for Lb in LBS:
                L2 = BT[(Lb, 'lock', 1.0, nm, k)]
                c[Lb] = {'d1': L2['succ3'] - BT[(Lb, 'fix', 1.0)][sk],
                         'd3': L2['succ3'] - interp_line(line(Lb, sk), L2['below']), 'line': interp_line(line(Lb, sk), L2['below'])}
            c['d2'] = BT[(252, 'lock', 1.0, nm, 1.10)]['succ5'] - BT[(252, 'fix', 1.0)][f"succ_{nm}5"]
            ok = {'1': c[252]['d1'] >= 0.05 - 1e-12, '2': c['d2'] >= 0.03 - 1e-12, '3': c[252]['d3'] >= 0.05 - 1e-12, '4': (c[504]['d1'] > 0) == (c[252]['d1'] > 0)}
            c['ok'] = ok
            J1[k] = c
        if not any(J1[k]['ok']['1'] for k in KS):
            v1 = '기각. 잠금 계열 전부 폐기'
        elif any(all(J1[k]['ok'].values()) for k in KS):
            v1 = '채택(' + ' · '.join(f"k={k:.2f}" for k in KS if all(J1[k]['ok'].values())) + ')'
        elif any(J1[k]['ok']['1'] and J1[k]['ok']['3'] and J1[k]['ok']['4'] for k in KS):
            v1 = '집값이 가정대로일 때만 유효(' + ' · '.join(f"k={k:.2f}" for k in KS if J1[k]['ok']['1'] and J1[k]['ok']['3'] and J1[k]['ok']['4']) + ')'
        else:
            v1 = '기각(1번은 통과했으나 3 또는 4 미달 칸뿐)'
        J2 = {}
        for p in PS:
            c = {}
            for Lb in LBS:
                vb = BT[(Lb, 'vol', p)]
                ln_ = interp_line(line(Lb, sk), vb['below'])
                c[Lb] = {'d1': vb[sk] - ln_, 'line': ln_}
            c['dm'] = REAL[f"vol{p}"]['seg']['앞']['mdd'] - REAL[f"vol{p}"]['fixfront']['mdd']
            J2[p] = c
        sg = [(J2[p][252]['d1'] > 0) for p in PS]
        for p in PS:
            c = J2[p]
            c['ok'] = {'1': c[252]['d1'] >= 0.05 - 1e-12, '2': sg[0] == sg[1], '3': c['dm'] >= -0.05 - 1e-12, '4': (c[504]['d1'] > 0) == (c[252]['d1'] > 0)}
        pass2 = [p for p in PS if all(J2[p]['ok'].values())]
        v2 = ('채택(' + ' · '.join(f"p={p}" for p in pass2) + ')') if pass2 else '기각. 변동성 배율 계열(창·임계값 변형 포함) 영구 기각'
        J[nm] = {'e1': J1, 'v1': v1, 'e2': J2, 'v2': v2}
    JL1, JL2 = J['main']['v1'], J['main']['v2']
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    ox = lambda b: 'O' if b else 'X'
    L = ['# 45단계. 목표 닿으면 잠그기 + 잔잔할 때만 2배 — 마지막 구조 실험 2개', '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 부트스트랩 {NB}경로(같은 시드 · 같은 경로끼리 짝) · 역사 7년 창 {len(HL)}개 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 먼저 확인',
         '',
         '- **(가) 9.58억 식** (`s40b_target35.py` · `s42_ma200_gc.py` 의 NEED35): need = 2033 목표 집값 35억 − 내 집 17억 × **1.05^7** + 비용 1.5억 − 추가 대출 3억 = 35 − 23.92 + 1.5 − 3 = **9.58억**. '
         '→ **상승률이 이미 들어 있음: 연 5%(내 집에만)**. 목표 35억은 2033년 값으로 고정이라 상승률이 붙지 않음.',
         f"- **(나) 환율**: 엔진에 **없음**(40단계부터 '환율 고정' · 원화 금액 = 달러 수익률 그대로). 그래서 잠금 뒤 환율 빼기는 할 일이 없음.",
         f"- **(다) 블록**: 22단계 C 그대로 **고정 길이 252거래일**(평균이 아니라 늘 252 · 블록 {YEARS + 1}개 이어 붙임 · 시작점 무작위 · 1,000경로). (6) 긴 블록은 **504거래일 고정**(새 시드)으로 다시 돌림.",
         f"- **N = {NM/1e8:.2f}억 (사용자 확정 · 보충)**: 35억은 2033년에 낼 값(고정), 내 집 상승률은 40-추가 원래 가정 연 5% 유지 → 위 식 그대로. "
         f"집값 스트레스 = 내 집이 연 3% 만 올라 필요금액이 **{NST/1e8:.2f}억**(35 − 17 × 1.03^7({MINE3/1e8:.2f}) + 1.5 − 3)이 된 경우(잠금 판단은 {NM/1e8:.2f}억으로).",
         f"- 12.59억(내 집 3% 를 N 으로 · 스트레스 9.58억) · 11.78억(9.58 × 1.03^7 · 스트레스 {N5A/1e8:.2f}억) 결과는 맨 아래 **민감도** 절.",
         '',
         f"## 판정 (N = {NM/1e8:.2f}억)", '',
         f"- **실험 1 (잠그기): {JL1}**",
         f"- **실험 2 (잔잔할 때만 2배): {JL2}**", '',
         f"| 칸 | 잠금 없음 | k=1.00 | k=1.10 | 닿았다 잃음 | 잠긴 경로 k=1.00 / 1.10 | 잠금 시점 중앙값 k=1.00 / 1.10 |", '|---|---|---|---|---|---|---|']
    for w in (1.0, 0.0):
        x0, x1 = BT[(252, 'lock', w, 'main', 1.0)], BT[(252, 'lock', w, 'main', 1.1)]
        ml = lambda x: mlabel(x['kmed']) if x['kmed'] is not None else '—'
        L.append(f"| {lvname(w)}+룰 | {pc_(BT[(252, 'fix', w)]['succ_main3'])} | {pc_(x0['succ3'])} | {pc_(x1['succ3'])} | {pc_(BT[(252, 'lost', w, 'main')])} | {pc_(x0['nlock'])} / {pc_(x1['nlock'])} | {ml(x0)} / {ml(x1)} |")
    L += ['', '| 칸 | 도달 | 원금 손실 | 같은 원금 손실의 고정 배율 선 | 차 | 블록 504 차 | 앞구간 MDD − 같은 평균 배율 고정 |', '|---|---|---|---|---|---|---|']
    for p in PS:
        b, c = BT[(252, 'vol', p)], J['main']['e2'][p]
        L.append(f"| 잔잔할 때만 2배 p={p} | {pc_(b['succ_main3'])} | {pc_(b['below'])} | {pc_(c[252]['line'])} | {pp_(c[252]['d1'])} | {pp_(c[504]['d1'])} | {pp_(c['dm'])} |")
    L += ['', f"## 기준선 — 고정 배율 + 룰 (잠금 없음 · 세후 부트스트랩 · 원금 {PRIN40/1e8:.2f}억)", '',
          f"| 배율 | 블록 | 도달(N {NM/1e8:.2f}억) | 원금 손실 | 하위 10% | 중앙 | 도달(스트레스 {NST/1e8:.2f}억) | 민감도 11.78억 / {N5A/1e8:.2f}억 |", '|---|---|---|---|---|---|---|---|']
    for Lb in LBS:
        for w in WS_:
            b = BT[(Lb, 'fix', w)]
            L.append(f"| {lvname(w)}+룰 | {Lb} | **{pc_(b['succ_main3'])}** | {pc_(b['below'])} | {eok(b['p10'])} | {eok(b['p50'])} | {pc_(b['succ_main5'])} | {pc_(b['succ_alt3'])} / {pc_(b['succ_alt5'])} |")
    L += ['', '1.25 · 1.5 · 1.75배 = 40단계 M2 와 같은 방식(적립금을 1배 · 2배 벌에 0.75/0.25 · 0.5/0.5 · 0.25/0.75 로 나눠 넣고 리밸런싱 없음).', '',
          '=' * 3, '', '# 실험 1 — 목표 닿으면 잠그기', '',
          f"## (1)(2) 잠금 칸 (블록 252 · N = {NM/1e8:.2f}억)", '',
          '| 칸 | 도달 | 원금 손실 | 하위 10% | 중앙 | 잠긴 경로 | 잠금 시점 중앙 | 도달(스트레스 12.59억) |', '|---|---|---|---|---|---|---|---|']
    for w in (0.0, 1.0):
        b = BT[(252, 'fix', w)]
        L.append(f"| {lvname(w)}+룰 · 잠금 없음 | **{pc_(b['succ_main3'])}** | {pc_(b['below'])} | {eok(b['p10'])} | {eok(b['p50'])} | — | — | {pc_(b['succ_main5'])} |")
        for k in KS:
            x = BT[(252, 'lock', w, 'main', k)]
            L.append(f"| {lvname(w)}+룰 · k={k:.2f} | **{pc_(x['succ3'])}** | {pc_(x['below'])} | {eok(x['p10'])} | {eok(x['p50'])} | {pc_(x['nlock'])} | {mlabel(x['kmed']) if x['kmed'] is not None else '—'} | {pc_(x['succ5'])} |")
    L += ['', '예: ' + ' · '.join(f"\"{lvname(w)}+룰 k={k:.2f} | 잠긴 경로 {pc_(BT[(252, 'lock', w, 'main', k)]['nlock'])} | 잠금 시점 중앙값 {mlabel(BT[(252, 'lock', w, 'main', k)]['kmed']) if BT[(252, 'lock', w, 'main', k)]['kmed'] is not None else '—'}\"" for w in (1.0,) for k in KS), '',
          '## (3) 닿았다가 잃은 경로 (잠금 없음 · 월말 확보액 ≥ N 인 적이 있는데 2033년 말 세후 < N)', '']
    for w in (0.0, 1.0):
        L.append(f"- {lvname(w)}+룰 | 닿았다 잃음 **{pc_(BT[(252, 'lost', w, 'main')])}** (블록 504: {pc_(BT[(504, 'lost', w, 'main')])} · 민감도 12.59억: {pc_(BT[(252, 'lost', w, 'lit')])} · 11.78억: {pc_(BT[(252, 'lost', w, 'alt')])})")
    L += ['', f"## (4) 집값 스트레스 (잠금 판단은 N = {NM/1e8:.2f}억 · 실제 필요 = 내 집 3% 로 다시 계산한 {NST/1e8:.2f}억)", '',
          '| 칸 | 잠금 없음 | k=1.00 | k=1.10 | k=1.10 − 잠금 없음 |', '|---|---|---|---|---|']
    for w in (0.0, 1.0):
        b0 = BT[(252, 'fix', w)]['succ_main5']
        L.append(f"| {lvname(w)}+룰 | {pc_(b0)} | {pc_(BT[(252, 'lock', w, 'main', 1.0)]['succ5'])} | {pc_(BT[(252, 'lock', w, 'main', 1.1)]['succ5'])} | {pp_(BT[(252, 'lock', w, 'main', 1.1)]['succ5'] - b0)} |")
    L += ['', f"민감도 11.78억(판단 {N3A/1e8:.2f}억 · 실제 {N5A/1e8:.2f}억): " + ' · '.join(f"{lvname(w)} 잠금 없음 {pc_(BT[(252, 'fix', w)]['succ_alt5'])} / k=1.10 {pc_(BT[(252, 'lock', w, 'alt', 1.1)]['succ5'])}" for w in (0.0, 1.0)), '',
          '## (6) 긴 블록(504거래일) 다시', '',
          '| 칸 | 도달 | 원금 손실 | 하위 10% | 중앙 | 잠긴 경로 | 잠금 시점 중앙 |', '|---|---|---|---|---|---|---|']
    for w in (0.0, 1.0):
        b = BT[(504, 'fix', w)]
        L.append(f"| {lvname(w)}+룰 · 잠금 없음 | **{pc_(b['succ_main3'])}** | {pc_(b['below'])} | {eok(b['p10'])} | {eok(b['p50'])} | — | — |")
        for k in KS:
            x = BT[(504, 'lock', w, 'main', k)]
            L.append(f"| {lvname(w)}+룰 · k={k:.2f} | **{pc_(x['succ3'])}** | {pc_(x['below'])} | {eok(x['p10'])} | {eok(x['p50'])} | {pc_(x['nlock'])} | {mlabel(x['kmed']) if x['kmed'] is not None else '—'} |")
    L += ['', '## 실험 1 판정 칸 (2배+룰)', '',
          '| 해석 | k | 1. 도달 − 잠금 없음(≥ +5%p) | 2. 스트레스 k=1.10 − 잠금 없음(≥ +3%p) | 3. 도달 − 고정 배율 선(같은 원금 손실 · ≥ +5%p) | 4. 블록 504 에서 1번 부호 |', '|---|---|---|---|---|---|']
    for nm in NS:
        for k in KS:
            c = J[nm]['e1'][k]
            L.append(f"| {NSNAME[nm]} | {k:.2f} | {pp_(c[252]['d1'])} {ox(c['ok']['1'])} | {pp_(c['d2'])} {ox(c['ok']['2'])} | {pp_(c[252]['d3'])} (선 {pc_(c[252]['line'])}) {ox(c['ok']['3'])} | {pp_(c[504]['d1'])} {ox(c['ok']['4'])} |")
    L += ['', f"## (5) 실제 역사 7년 창 잠금 (39단계 창 {len(HL)}개 · 40단계 적립 s=1.0 · 세후 · N = {NM/1e8:.2f}억)", '',
          '| 칸 | 잠긴 창 | 잠금 없음 도달 창 | 잠금 도달 창 | 잠금 때문에 도달 → 미달 | 미달 → 도달 |', '|---|---|---|---|---|---|']
    for w in (0.0, 1.0):
        for k in KS:
            lk = [h for h in HL if h[w][k] is not None]
            r0 = sum(1 for h in HL if h[w]['v'] >= NM)
            r1 = sum(1 for h in HL if (h[w][k][2] if h[w][k] else h[w]['v']) >= NM)
            dn = sum(1 for h in HL if h[w][k] and h[w]['v'] >= NM > h[w][k][2])
            up = sum(1 for h in HL if h[w][k] and h[w]['v'] < NM <= h[w][k][2])
            L.append(f"| {lvname(w)}+룰 · k={k:.2f} | {len(lk)} | {r0} | {r1} | {dn} | {up} |")
    L += ['', '창별 잠금 날짜(잠긴 창만 · 시작월 → 잠금 결정 월말 · 잠금 없음 끝 / 잠금 끝 세후):', '']
    for w in (0.0, 1.0):
        for k in KS:
            lk = [h for h in HL if h[w][k] is not None]
            L.append(f"- **{lvname(w)}+룰 · k={k:.2f}** ({len(lk)}창): " + (' · '.join(f"{h['start']}→{h[w][k][1]}({h[w]['v']/1e8:.1f}/{h[w][k][2]/1e8:.1f})" for h in lk) if lk else '없음'))
    L += ['', '=' * 3, '', '# 실험 2 — 잔잔할 때만 2배 (8월 룰 보유 중 · 월말 ^NDX 20일 변동성 < 과거 보유 구간 분포 p 분위 → 다음 달 2배)', '',
          f"## 부트스트랩 (N = {NM/1e8:.2f}억)", '',
          '| 칸 | 블록 | 도달 | 원금 손실 | 하위 10% | 중앙 | 같은 원금 손실의 고정 배율 선 도달 | 차 | 2배였던 기간(보유일 중) | 연 전환 |', '|---|---|---|---|---|---|---|---|---|---|']
    for Lb in LBS:
        for p in PS:
            b = BT[(Lb, 'vol', p)]
            c = J['main']['e2'][p][Lb]
            L.append(f"| p={p} | {Lb} | **{pc_(b['succ_main3'])}** | {pc_(b['below'])} | {eok(b['p10'])} | {eok(b['p50'])} | {pc_(c['line'])} | {pp_(c['d1'])} | {pc_(b['share2'])} | {b['swpy']:.1f} |")
    L += ['', '## 거치식 1999-04 ~ (1억 · 왕복 0.1% · 현금 중 달러 발행어음 · 전환도 팔기+사기 0.1%)', '',
          '| 칸 | 1억 → | CAGR | MDD | Calmar | 앞구간(1999-04~2006-06) CAGR · MDD | 뒤구간 CAGR · MDD | 2배였던 기간(보유일 중) | 연 전환 |', '|---|---|---|---|---|---|---|---|---|']
    for key, nm_ in (('fix1', '1배+룰'), ('fix2', '2배+룰'), ('vol50', 'p=50'), ('vol75', 'p=75')):
        x = REAL[key]
        L.append(f"| {nm_} | {x['final']:.1f}억 | {pc_(x['cagr'])} | {pc_(x['mdd'])} | **{x['calmar']:.2f}** | {pc_(x['seg']['앞']['cagr'])} · {pc_(x['seg']['앞']['mdd'])} | {pc_(x['seg']['뒤']['cagr'])} · {pc_(x['seg']['뒤']['mdd'])} | "
                 + (f"{pc_(x['share2'])} | {x['swpy']:.1f} |" if key.startswith('vol') else '— | — |'))
    L += ['', '## 실험 2 판정 칸', '',
          '| 해석 | p | 1. 도달 − 고정 배율 선(≥ +5%p) | 2. p=50 · 75 부호 같음 | 3. 앞구간 MDD − 같은 평균 배율 고정(≥ −5%p) | 4. 블록 504 에서 1번 부호 |', '|---|---|---|---|---|---|']
    for nm in NS:
        for p in PS:
            c = J[nm]['e2'][p]
            x = REAL[f"vol{p}"]
            L.append(f"| {NSNAME[nm]} | {p} | {pp_(c[252]['d1'])} {ox(c['ok']['1'])} | {ox(c['ok']['2'])} | {pc_(x['seg']['앞']['mdd'])} vs 고정 {x['avg_front']:.2f}배 {pc_(x['fixfront']['mdd'])} = {pp_(c['dm'])} {ox(c['ok']['3'])} | {pp_(c[504]['d1'])} {ox(c['ok']['4'])} |")
    L += ['', '## 2020-02~03 배율 (월말 판정 → 다음 달)', '']
    for p in PS:
        for x in V20[p]:
            L.append(f"- p={p} | {x['date']} 판정: 20일 변동성 {pc_(x['vol'])} · 과거 보유 분포 {p}분위 {pc_(x['q'])} → 다음 달 **{'2배' if x['dec'] else '1배'}** · 그날 룰 {'보유' if x['rule'] else '현금'}")
    L += ['', '=' * 3, '', '# 민감도 (첫 실행의 N · 판정 기준 · 시드 같음)', '',
          f"- N = {N3/1e8:.2f}억(내 집 3% 를 N 으로 · 스트레스 {N5/1e8:.2f}억): 실험 1 {J['lit']['v1']} · 실험 2 {J['lit']['v2']}",
          f"- N = {N3A/1e8:.2f}억(9.58 × 1.03^7 · 스트레스 {N5A/1e8:.2f}억): 실험 1 {J['alt']['v1']} · 실험 2 {J['alt']['v2']}", '',
          '| N | 칸 | 잠금 없음 | k=1.00 | k=1.10 | 닿았다 잃음 | 잠긴 경로 k=1.00 / 1.10 | 잠금 시점 중앙값 k=1.00 / 1.10 | 스트레스: 잠금 없음 / k=1.10 | 블록 504: 잠금 없음 / k=1.00 / k=1.10 |', '|---|---|---|---|---|---|---|---|---|---|']
    for nm in ('lit', 'alt'):
        for w in (1.0, 0.0):
            x0, x1 = BT[(252, 'lock', w, nm, 1.0)], BT[(252, 'lock', w, nm, 1.1)]
            ml = lambda x: mlabel(x['kmed']) if x['kmed'] is not None else '—'
            L.append(f"| {NS[nm][0]/1e8:.2f}억 | {lvname(w)}+룰 | {pc_(BT[(252, 'fix', w)][f'succ_{nm}3'])} | {pc_(x0['succ3'])} | {pc_(x1['succ3'])} | {pc_(BT[(252, 'lost', w, nm)])} | {pc_(x0['nlock'])} / {pc_(x1['nlock'])} | {ml(x0)} / {ml(x1)} | "
                     f"{pc_(BT[(252, 'fix', w)][f'succ_{nm}5'])} / {pc_(x1['succ5'])} | {pc_(BT[(504, 'fix', w)][f'succ_{nm}3'])} / {pc_(BT[(504, 'lock', w, nm, 1.0)]['succ3'])} / {pc_(BT[(504, 'lock', w, nm, 1.1)]['succ3'])} |")
    L += ['', '| N | 칸 | 블록 | 도달 | 원금 손실 | 고정 배율 선 | 차 |', '|---|---|---|---|---|---|---|']
    for nm in ('lit', 'alt'):
        for Lb in LBS:
            for p in PS:
                b, c = BT[(Lb, 'vol', p)], J[nm]['e2'][p][Lb]
                L.append(f"| {NS[nm][0]/1e8:.2f}억 | p={p} | {Lb} | {pc_(b[f'succ_{nm}3'])} | {pc_(b['below'])} | {pc_(c['line'])} | {pp_(c['d1'])} |")
    L += ['', '판정 칸 세부는 위 실험 1 · 2 판정 칸 표의 "민감도" 줄.', '',
          '## 제가 정한 것', '',
          f"1. **N** — 보충 지시로 확정: N = {NM/1e8:.2f}억(35억 2033년 고정 · 내 집 5%), 스트레스 = 내 집 3% → {NST/1e8:.2f}억. 첫 실행(12.59억 · 11.78억)은 민감도 절로 내림. 정의 · 격자 · 판정 기준 · 시드는 첫 실행 그대로(바꾼 건 N 과 스트레스 N, (5) 역사 창 문턱도 9.58억).",
          '2. **확보액의 발행어음 수익률** = 엔진 방어자산(DTB3 − 0.4%p, 0 미만은 0)의 **그 월말 금리를 2033년 말까지 고정**(미래 금리 안 씀). 세후 잔고 = 엔진 평가식(해외 미실현 · 미납 세금 22% · ISA 9.9% 뺌), 매도 비용 0.05% 는 확보액에서 안 뺌. 앞으로 넣을 적립금 = 그 월말 다음 적립부터 2033-12 까지(40단계 s=1.0 · 2월 인센 포함).',
          '3. **잠금 검사** = 2027-01 ~ 2033-11 월말(2033-12 말은 이미 끝). 잠금 = 그 월말 결정 → 다음 거래일 종가 전량 매도, 이후 적립금 · 현금 모두 엔진 방어자산(지시: DTB3 대용 그대로), ISA 는 ISA 안 현금. 이미 룰이 현금이면 그대로 현금 고정.',
          '4. **고정 1.25 · 1.5 · 1.75배** = 40단계 M2 방식(적립금을 1배 · 2배 벌에 나눠 넣고 리밸런싱 없음). "고정 배율 선" = 1 · 1.25 · 1.5 · 1.75 · 2배 다섯 점(원금 손실, 도달)을 원금 손실 순으로 잇는 꺾은선, 선 밖이면 가까운 두 점으로 선형 연장(0~100% 로 자름).',
          '5. **실험 1 판정 범위** — 1 · 3 · 4 는 2배+룰의 k=1.00 · 1.10 칸마다, 2 는 지시대로 k=1.10 값 하나를 두 k 칸에 같이 씀. 채택 = 1~4 다 통과하는 k 가 하나라도. (5) 역사 창은 40단계 적립(s=1.0)으로 세후 계산(39단계 원금 5.67억 계산은 세전이라 N 과 비교가 안 맞음), 창 끝 = 84번째 월말.',
          '6. **변동성** = ^NDX 일간 수익 20개 표본표준편차 × √252. 분포 = 그날까지(그날 포함) 8월 룰 "보유" 날들의 20일 변동성 전부(확장창). 실제 자료는 ^NDX 지수 달력 1985~ 부터 쌓음(1996 이전 HY 없음 → MA 상태만), 부트스트랩은 그 경로 안에서만(시작 252일 준비 구간 포함). "p 분위 아래" = 분포에서 그 값보다 작은 비율 < p%.',
          '7. **판정은 매 월말 계산**(룰이 현금일 때도) → 다음 달에 룰이 다시 사면 그 판정 배율로 삼. 판정 → 다음 거래일 종가에 전환. 전환은 두 계좌 모두 전량(목표가 100% 1배 또는 100% 2배라 "ISA 먼저, 모자라면 해외"가 결국 둘 다 바꿈) · 해외 쪽은 실현이익 → 다음 해 5월 22% 세금.',
          '8. **실험 2 판정 3의 "같은 평균 배율 고정"** = 앞구간 보유일 중 평균 배율(1 + 2배 날 비율)로 1배 · 2배 일간 수익을 매일 섞은 곡선 + 같은 8월 룰. 판정 2 = 두 p 칸의 1번 차이 부호가 같음. 채택 = 1~4 다 통과하는 p 가 하나라도.',
          '9. **(6) 긴 블록** = 블록 길이 504 고정(지금 252 고정이라 "늘림" = 두 배), 시작점 난수는 새 시드(SEED + 45). 판정 4 = 블록 504 에서 1번 차이의 부호(양 · 음)가 252 와 같음.', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.6g}'} | {e_ if isinstance(e_, str) else f'{e_:.6g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE45_sample.md' if SAMPLE else 'STAGE45_lock_and_vol.md')
    write_md(OUT, L)
    if not SAMPLE:
        bt_ = {'|'.join(str(x) for x in k): {kk: vv for kk, vv in v.items() if kk != 'v'} if isinstance(v, dict) else v for k, v in BT.items()}
        jj = {nm: {'v1': J[nm]['v1'], 'v2': J[nm]['v2'], 'e1': {str(k): {str(a): b for a, b in c.items()} for k, c in J[nm]['e1'].items()},
                   'e2': {str(p): {str(a): b for a, b in c.items()} for p, c in J[nm]['e2'].items()}} for nm in J}
        _json.dump({'N': NM, 'N_stress': NST, 'N_lit': N3, 'N5_lit': N5, 'N_alt': N3A, 'N5_alt': N5A, 'prin': PRIN40, 'judge': jj, 'boot': bt_, 'real': REAL, 'v2020': V20,
                    'hist': [{'start': h['start'], **{lvname(w): {'v': h[w]['v'], 'max_sec': h[w]['max_sec'], **{f"k{k:.2f}": h[w][k] for k in KS}} for w in (0.0, 1.0)}} for h in HL], 'test': TEST},
                   open(BASE_DIR / 'STAGE45_lock_and_vol.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('실험1', JL1, '| 실험2', JL2, '| 참고', J['alt']['v1'], J['alt']['v2'])
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
