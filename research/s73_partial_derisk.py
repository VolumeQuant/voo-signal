# -*- coding: utf-8 -*-
"""[73단계 처음 설계 · 돌리지 않음 — 같은 날 재설계로 바뀜. 엔진(비중 f) · 실제 날짜 자료(~ 2026-12-02) · 지금 룰 계산은 s73a_cycles.py 가 가져다 씀.]
73단계. "손실 다 맞지 않기" — 나눠서 줄이기 · 무릎에서 다시 사기 (연구만 · 실제 룰 · 신호 · 메시지 변경 없음). 사전 기록 STAGE73_prereg.md.
매도 쪽: 지금 룰 · 후보 1 단계 축소(조기 신호 → 1배) · 후보 2 변동성 맞추기 · 기준선 단순 손절.  재매수 쪽(0배에서만): r1 지금 룰 · r2 최저 대비 +Y% · r3 50일선 위 n일 · r4 변동성 V% 아래로.
판정 맨 앞 = 주수 배율(판 가격 ÷ 다시 산 가격) · 그다음 낙폭. 엔진 = eng_d(부부 ISA · 세후)를 2배 상품 비중 f(0 ~ 1)를 받게 고친 것.
사용: py -3.11 -B s73_partial_derisk.py [--sample] [--workers N]"""
import sys
import csv
import math
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from multiprocessing import Pool
from s72_framework_check import *
import eng_defaults as ED
from mahy_lib import rolling_mean, simulate

EKA = ['E0', 'E1']
S_MA, B_MA, NE = CUR7['S'], CUR7['B'], CUR7['ne']
YW = (E33 - K0) / 252                                  # 7년 창(년)

# ================================================================ 엔진: 2배 상품 비중 f(0 ~ 1)
_SRC = ED._f2
_OLD1 = """                if h0:
                    if V[b]:
                        V[b] *= Pb[b][t] / Pb[b][t - 1]
                elif C[b]:
                    C[b] *= (CAB[b][t] / CAB[b][t - 1]) if (CAB and CAB[b]) else rc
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
"""
_NEW1 = """                if V[b]:
                    V[b] *= Pb[b][t] / Pb[b][t - 1]
                if C[b]:
                    C[b] *= (CAB[b][t] / CAB[b][t - 1]) if (CAB and CAB[b]) else rc
                if hb[t] != h0:
                    tg_ = (V[b] + C[b]) * hb[t]
                    if V[b] > tg_ + 1e-12:
                        q_ = V[b] - tg_
                        bp_ = B[b] * q_ / V[b]
                        pr = q_ * (1 - SIDE)
                        if b >= 2:
                            gains[y] = gains.get(y, 0.0) + pr * fx - bp_
                        C[b] += pr
                        if hb[t] == 0:
                            V[b] = B[b] = 0.0
                        else:
                            V[b] = tg_
                            B[b] -= bp_
                    elif tg_ > V[b] + 1e-12 and C[b]:
                        q_ = min(C[b], tg_ - V[b])
                        v = q_ * (1 - SIDE)
                        V[b] += v
                        B[b] += v * fx
                        C[b] = 0.0 if q_ >= C[b] else C[b] - q_
"""
_OLD2 = """                        if hsb[bb][t]:
                            V[bb] += am / fx
                            B[bb] += am
                        else:
                            C[bb] += am / fx
"""
_NEW2 = """                        f_ = hsb[bb][t]
                        if f_:
                            V[bb] += am * f_ / fx
                            B[bb] += am * f_
                        if f_ < 1:
                            C[bb] += am * (1 - f_) / fx
"""
for _a, _b in ((_OLD1, _NEW1), (_OLD2, _NEW2)):
    assert _SRC.count(_a) == 1, _a[:80]
    _SRC = _SRC.replace(_a, _b)
_NS = dict(vars(ED._S57))
exec(compile(_SRC, 's73_eng', 'exec'), _NS)
eng_fx = _NS['eng']


def run_f(P, ci, f2, kr, hs):
    kc = ED.krw_cash(kr, f2)
    x = eng_fx(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, track=True,
               CAB=[kc, kc, None, None], ACC=ED.acc_resolve(ED.ACC_DEFAULT, YRB, K0))
    return x['at'], x['mdd']


# ================================================================ 지표 · 신호
def rv20(close):
    lr = [0.0] + [math.log(close[k] / close[k - 1]) for k in range(1, len(close))]
    out = [None] * len(close)
    s1 = s2 = 0.0
    for t, x in enumerate(lr):
        s1 += x
        s2 += x * x
        if t >= 20:
            s1 -= lr[t - 20]
            s2 -= lr[t - 20] ** 2
        if t >= 20:
            var = (s2 - s1 * s1 / 20) / 19
            out[t] = math.sqrt(max(var, 0.0) * 252)
    return out


def base_arrays(close, hy):
    m, h, hr = legs_path(close, hy)
    ma200 = rolling_mean(close, 200)
    pk, mx = [], -1.0
    for c in close:
        mx = max(mx, c)
        pk.append(mx)
    return {'close': close, 'rule': [a or b for a, b in zip(m, h)], 'h': h, 'ma50': rolling_mean(close, 50), 'ma100': rolling_mean(close, 100),
            'ma200': ma200, 'pk': pk, 'rv': rv20(close), 'brun': runs([x is not None and c < x for c, x in zip(close, ma200)]), 'hrun': runs(hr)}


def early_raw(A, typ, p):
    c = A['close']
    if typ in ('a', 'b'):
        ma = A['ma50' if typ == 'a' else 'ma100']
        return [x is not None and v < x for v, x in zip(c, ma)]
    if typ == 'c':
        return [v <= k * (1 - p / 100) + 1e-12 for v, k in zip(c, A['pk'])]
    return [x is not None and x >= p / 100 - 1e-12 for x in A['rv']]


def early_state(raw, n, m):
    out, on, a, b = [], False, 0, 0
    for r in raw:
        a = a + 1 if r else 0
        b = 0 if r else b + 1
        if not on and a >= n:
            on = True
        elif on and b >= m:
            on = False
        out.append(on)
    return out


def expo(A, sell, knee, early=None):
    """하루 결정 f(t 종가에 정한 2배 상품 비중) · 반짝 반등 재매도 목록 [(무릎 매수 날, 재매도 날)]."""
    close, rule, ma50, rv, brun, hrun = A['close'], A['rule'], A['ma50'], A['rv'], A['brun'], A['hrun']
    T_ = len(close)
    out, dc = [0.0] * T_, []
    ov, e, zp, low, arun, seen, cur = False, None, False, 0.0, 0, False, 1.0
    kt = knee[0]
    kp = knee[1] if len(knee) > 1 else None
    sk = sell[0]
    for t in range(T_):
        r = rule[t]
        if not r:
            ov = False
        elif ov and (min(brun[t], t - e) >= S_MA or min(hrun[t], t - e) >= NE):
            ov = False
            dc.append((e, t))
        active = (not r) or ov
        if not active:
            if not zp:
                low, arun = close[t], 0
                seen = kt == 'r4' and rv[t] is not None and rv[t] >= kp / 100 - 1e-12
            elif kt != 'r1':
                low = min(low, close[t])
                arun = arun + 1 if (ma50[t] is not None and close[t] > ma50[t]) else 0
                if kt == 'r4' and rv[t] is not None and rv[t] >= kp / 100 - 1e-12:
                    seen = True
                hit = ((kt == 'r2' and close[t] >= low * (1 + kp / 100) - 1e-12) or (kt == 'r3' and arun >= kp)
                       or (kt == 'r4' and seen and rv[t] is not None and rv[t] < kp / 100))
                if hit:
                    ov, e, active = True, t, True
        if active:
            if sk == 'R':
                f = 1.0
            elif sk == 'E':
                f = 0.5 if early[t] else 1.0
            else:
                tgt = 1.0 if rv[t] is None else min(1.0, sell[1] / 100 / rv[t] / 2)
                if zp or t == 0:
                    cur = tgt
                elif sell[2] == 'W':
                    if t % 5 == 0:
                        cur = tgt
                elif sell[2] == 'M':
                    if t % 21 == 0:
                        cur = tgt
                elif abs(tgt - cur) >= 0.25 - 1e-12:
                    cur = tgt
                f = cur
        else:
            f = 0.0
        out[t] = f
        zp = not active
    return out, dc


def stop_expo(A, p2, X):
    close, rule, h, ma200 = A['close'], A['rule'], A['h'], A['ma200']
    out, st, pk, ab = [], False, None, 0
    for t in range(len(close)):
        if rule[t]:
            out.append(0.0)
            st, pk = False, None
            continue
        if st:
            ab = ab + 1 if (ma200[t] is not None and close[t] > ma200[t]) else 0
            if ab >= B_MA and not h[t]:
                st, pk = False, p2[t]
        if not st:
            pk = p2[t] if pk is None else max(pk, p2[t])
            if p2[t] <= pk * (1 - X / 100) + 1e-12:
                st, ab = True, 0
        out.append(0.0 if st else 1.0)
    return out


def shiftf(f):
    return [f[0]] + f[:-1]


def share_ratio(hs, p, t0, t1, cuts=None):
    """주수 배율(계좌 전체 · 가격만): hs[t] = t 종가 뒤 2배 상품 비중. 늘 들고 있을 때 대비 끝(또는 cuts 날마다) 주수 비."""
    S, K = hs[t0] / p[t0], 1 - hs[t0]
    res = {}
    cs = set(cuts or [])
    for t in range(t0 + 1, t1 + 1):
        if hs[t] != hs[t - 1]:
            v = S * p[t] + K
            S = v * hs[t] / p[t]
            K = v - S * p[t]
        if t in cs:
            res[t] = (S * p[t] + K) / (p[t] / p[t0])
    end = (S * p[t1] + K) / (p[t1] / p[t0])
    return (end, res) if cuts else end


def composite(P, hs):
    """1배 ETF 비교: f 0.5 인 날은 2배 상품 대신 1배 상품을 100% 든다 → 버킷 1 · 3 가격을 이어 붙임 + 보유 0/1."""
    out = [list(P[0]), [P[1][0]], list(P[2]), [P[3][0]]]
    for t in range(1, len(hs)):
        sw = 0.5 if hs[t - 1] == 0.5 else 1.0
        cost = (1 - 2 * ED._S57.SIDE) if (hs[t] != hs[t - 1] and hs[t] > 0 and hs[t - 1] > 0) else 1.0
        for b, (a2, a1) in ((1, (1, 0)), (3, (3, 2))):
            src = a1 if sw == 0.5 else a2
            out[b].append(out[b][-1] * P[src][t] / P[src][t - 1] * cost)
    return out, [1.0 if x > 0 else 0.0 for x in hs]


# ================================================================ 격자
EG = {'a': [1, 3, 5], 'b': [1, 3, 5], 'c': [8, 10, 12, 15], 'd': [20, 25, 30, 35]}
MG = [5, 10, 15]
VT, VR = [15, 20, 25, 30], ['W', 'M', 'D']
KN = [('r1',)] + [('r2', y) for y in (8, 10, 15, 20)] + [('r3', n) for n in (3, 5, 10)] + [('r4', v) for v in (25, 30)]
SL = [20, 25, 30]


def coarse_cells():
    sells = [('R',)] + [('E', t, p, m) for t in 'abcd' for p in EG[t] for m in MG] + [('V', T, r) for T in VT for r in VR]
    cells = [(s, k) for s in sells for k in KN]
    cells += [(('S', x), ('r1',)) for x in SL]
    cells += [(('X',) + s[1:], ('r1',)) for s in sells if s[0] == 'E']
    return cells


def cell_expo(A, c, p2, cache):
    s, k = c
    if s[0] == 'S':
        return stop_expo(A, p2, s[1]), []
    if s[0] in ('E', 'X'):
        ek = (s[1], s[2], s[3])
        if ek not in cache:
            cache[ek] = early_state(early_raw(A, s[1], s[2]), s[2] if s[1] in 'ab' else 1, s[3])
        return expo(A, ('E',) + s[1:], k, cache[ek])
    return expo(A, s, k)


# ================================================================ 부트스트랩
G = {}


def init_worker(g):
    G.update(g)


def task(arg):
    e, pid = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, p61)
    A = base_arrays(close, hy)
    out, ecache, rcache = {}, {}, {}
    for c in G['CELLS']:
        f, dc = cell_expo(A, c, P[3], ecache)
        hs = shiftf(f)
        if c[0][0] == 'X':
            Pc, hb = composite(P, hs)
            at, mdd = run_f(Pc, ci, f2, kr, hb)
            sh = None
        else:
            hk = tuple(hs)
            if hk not in rcache:
                rcache[hk] = run_f(P, ci, f2, kr, hs)
            at, mdd = rcache[hk]
            sh = share_ratio(hs, P[3], K0, E33)
        w = hs[K0:E33 + 1]
        tr = sum(1 for a, b in zip(w, w[1:]) if a != b) / YW
        dcw = [(a, b) for a, b in dc if K0 <= a <= E33]
        dl = sum(P[3][min(b + 1, NP - 1)] / P[3][min(a + 1, NP - 1)] - 1 for a, b in dcw)
        out[c] = (at, mdd, sh, tr, len(dcw), dl)
    return (e, pid), out


def taskW(arg):
    e, pid = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, pool_oos)
    ix = path_idx(js, BLOCK)
    out = {}
    for k, dec in G['OOS'].items():
        hs = shiftf([dec[i] for i in ix])
        w = hs[K0:E33 + 1]
        out[k] = run_f(P, ci, f2, kr, hs) + (share_ratio(hs, P[3], K0, E33), sum(1 for a, b in zip(w, w[1:]) if a != b) / YW, 0, 0.0)
    return (e, pid), out


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def agg(BR, e, c, nb):
    rs = [BR[(e, i)][c] for i in range(nb)]
    sh = [z[2] for z in rs if z[2] is not None]
    return {'succ': sum(1 for z in rs if z[0] >= NEED35) / nb, 'below': sum(1 for z in rs if z[0] < PRIN) / nb, 'med': q([z[0] for z in rs], .5),
            'mdd50': q([z[1] for z in rs], .5), 'mddw': min(z[1] for z in rs), 'sh50': q(sh, .5) if sh else None,
            'tr': sum(z[3] for z in rs) / nb, 'dc': sum(z[4] for z in rs) / nb / YW, 'dcl': (sum(z[5] for z in rs) / max(1, sum(z[4] for z in rs)))}


# ================================================================ 실제 날짜 자료(2026-12-02 까지 이어 붙임)
def load_ext():
    def rd(f):
        return [r for r in csv.reader(open(DATA / 's73' / f, encoding='utf-8'))][1:]
    ndx = {dt.date.fromisoformat(r[0]): float(r[1]) for r in rd('_NDX.csv')}
    qqq = {dt.date.fromisoformat(r[0]): float(r[2]) for r in rd('QQQ.csv')}
    hy = sorted((dt.date.fromisoformat(r[0]), float(r[1])) for r in rd('fred_BAMLH0A0HYM2.csv'))
    tb = sorted((dt.date.fromisoformat(r[0]), float(r[1])) for r in rd('fred_DTB3.csv'))
    assert abs(qqq[DS[-1]] / ADJ[-1] - 1) < 1e-6 and abs(ndx[DS[-1]] / NDX[-1] - 1) < 1e-6
    new = sorted(d for d in qqq if d > DS[-1] and d in ndx)

    def ff(series, d, last):
        i = bisect_right([x for x, _ in series], d) - 1
        return series[i][1] if i >= 0 else last
    ds = list(DS) + new
    adj = list(ADJ) + [qqq[d] for d in new]
    cl = list(NDX) + [ndx[d] for d in new]
    hyx = list(HYD) + [ff(hy, d, HYD[-1]) for d in new]
    rt = list(RATE) + [ff(tb, d, RATE[-1]) for d in new]
    k = [(dt.date.fromisoformat(r[0]), float(r[1])) for r in rd('krx_418660.csv')]
    return ds, adj, cl, hyx, rt, k


DSX, ADJX, NDXX, HYX, RATEX, K418 = load_ext()
NX = len(DSX)
C2RX = synth(ADJX, RATEX, 2)
CASHX = [max(0.0, x - 0.4) / 100 / 252 for x in RATEX]
AX = base_arrays(NDXX, HYX)
I11X = bisect_left(DSX, D(2011, 1, 1))
DOT = (D(1999, 4, 1), D(2002, 12, 31))


def real_dec(c):
    f, dc = cell_expo(AX, c, C2RX, {})
    return f, dc


rule_f_real = real_dec((('R',), ('r1',)))[0]


def spells_real(f, p=None, upto=None):
    """실제 날짜 방어 구간: 비중이 1 아래로 내려간 결정 날 ~ 다시 1 이 된 결정 날. 체결 = 다음 날 종가."""
    p = p or C2RX
    hs = shiftf(f)
    T_ = len(hs) if upto is None else upto
    out, cur = [], None
    for t in range(1, T_):
        if hs[t] != hs[t - 1]:
            if cur is None and hs[t] < 1:
                cur = {'t0': t, 'ev': []}
            if cur is not None:
                cur['ev'].append((t, hs[t - 1], hs[t]))
                if hs[t] == 1:
                    cur['t1'] = t
                    out.append(cur)
                    cur = None
    if cur is not None:
        cur['t1'] = None
        out.append(cur)
    for s in out:
        t0, t1 = s['t0'], s['t1'] if s['t1'] is not None else T_ - 1
        S, K = 1.0 / p[t0 - 1] * 1.0, 0.0                 # 구간 시작 전 날 비중 1 · 가치 1
        v0 = S * p[t0 - 1]
        for t, a, b in s['ev']:
            v = S * p[t] + K
            S = v * b / p[t]
            K = v - S * p[t]
        s['mult'] = (S * p[t1] + K) / (v0 / p[t0 - 1] * p[t1])
        s['minf'] = min(b for _, _, b in s['ev'])
        sells = [(t, a, b) for t, a, b in s['ev'] if b < a]
        buys = [(t, a, b) for t, a, b in s['ev'] if b > a]
        s['sells'], s['buys'] = sells, buys
        if s['minf'] == 0.5 and len(sells) == 1 and s['t1'] is not None:
            s['lot'] = p[sells[0][0]] / p[buys[-1][0]]
        elif s['minf'] == 0.0 and s['t1'] is not None and sells and buys:
            s['lot'] = None
        s['dot'] = DOT[0] <= DSX[t0] <= DOT[1]
    return out


def cum_mult(sp, e1=False):
    m = 1.0
    for s in sp:
        if e1 and s['dot']:
            continue
        m *= s['mult']
    return m


def real_eq(f, i0, i1, p=None, cash=None):
    p, cash = p or C2RX, cash or CASHX
    eq, _ = simulate(DSX[i0:i1 + 1], p[i0:i1 + 1], f[i0:i1 + 1], COST, cash[i0:i1 + 1])
    return eq


EPIS = [('2026 (이번)', D(2026, 1, 1), DSX[-1]), ('2022', D(2021, 11, 1), D(2023, 3, 31)), ('2020 코로나', D(2020, 2, 1), D(2020, 8, 31)),
        ('2018 4분기', D(2018, 9, 1), D(2019, 4, 30)), ('2008 (E0만)', D(2007, 10, 1), D(2009, 12, 31))]


def epi_stats(f, rule_f, a, b):
    i0, i1 = bisect_left(DSX, a), bisect_right(DSX, b) - 1
    eq, eqr = real_eq(f, i0, i1), real_eq(rule_f, i0, i1)
    pk, mdd = eq[0], 0.0
    for v in eq:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    hs = shiftf(f)
    c1 = next((t for t in range(i0, i1 + 1) if hs[t] < 1 and hs[t] > 0 and hs[t - 1] == 1), None)
    c0 = next((t for t in range(i0, i1 + 1) if hs[t] == 0 and hs[t - 1] > 0), None)
    dd = lambda t: NDXX[t] / AX['pk'][t] - 1
    tr = min(range(i0, i1 + 1), key=lambda t: NDXX[t])
    k2 = C2RX[i1] / C2RX[tr]
    ks = eq[i1 - i0] / eq[tr - i0]
    return {'mdd': mdd, 'c1': (DSX[c1], dd(c1)) if c1 else None, 'c0': (DSX[c0], dd(c0)) if c0 else None, 'vs_rule': eq[-1] / eqr[-1] - 1,
            'miss': ks / k2 - 1, 'trough': DSX[tr]}


def k418(f):
    """2026 418660 실제 종가: 한국 날 k 의 비중 = k 보다 앞선 마지막 미국 결정 날의 f (아침 신호 → 그날 한국장 종가 체결)."""
    kd, kc = [d for d, _ in K418], [c for _, c in K418]
    hsk = []
    for d in kd:
        i = bisect_left(DSX, d) - 1
        hsk.append(f[i])
    eq = [1.0]
    for j in range(1, len(kd)):
        r = kc[j] / kc[j - 1] - 1
        v = eq[-1] * (1 + hsk[j - 1] * r + (1 - hsk[j - 1]) * 0.025 / 252)
        if hsk[j] != hsk[j - 1]:
            v *= 1 - abs(hsk[j] - hsk[j - 1]) * COST / 2
        eq.append(v)
    pk, mdd = eq[0], 0.0
    for v in eq:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    kpk = max(kc)
    ev = []
    for j in range(1, len(kd)):
        if hsk[j] != hsk[j - 1]:
            ev.append((kd[j], hsk[j - 1], hsk[j], kc[j], kc[j] / max(kc[:j + 1]) - 1))
    # 418660 주수 배율(구간)
    S, K = hsk[0] / kc[0], 1 - hsk[0]
    for j in range(1, len(kd)):
        if hsk[j] != hsk[j - 1]:
            v = S * kc[j] + K
            S = v * hsk[j] / kc[j]
            K = v - S * kc[j]
    return {'mdd': mdd, 'ev': ev, 'peak': (kd[kc.index(kpk)], kpk), 'last': (kd[-1], kc[-1]), 'sh': (S * kc[-1] + K) / (kc[-1] / kc[0])}


def false_alarm(f, rule_f):
    """착각 비용: 1배(0.5)로만 내려갔다가 지금 룰이 한 번도 안 켜진 채 2배로 돌아온 구간 → 지금 룰 계좌 대비 손익."""
    sp = spells_real(f)
    res = []
    for s in sp:
        if s['minf'] != 0.5 or s['t1'] is None:
            continue
        a, b = s['t0'], s['t1']
        if any(rule_f[t] == 0.0 for t in range(a - 1, b + 1)):
            continue
        eq = real_eq(f, a - 1, b)
        eqr = real_eq(rule_f, a - 1, b)
        res.append((DSX[a], eq[-1] / eqr[-1] - 1, s['dot']))
    return res


# ================================================================ 워크포워드(실제 날짜 · 해마다 다시 고름)
FAM = {'E': '후보 1 단계 축소(+ 재매수 조합)', 'V': '후보 2 변동성 맞추기(+ 재매수 조합)', 'R': '재매수만 바꿈(매도 = 지금 룰)', 'S': '단순 손절'}


def wf(cells):
    cutsY = list(range(2010, 2026))
    cut_i = {y: bisect_right(DSX, D(y, 12, 31)) - 1 for y in cutsY}
    dec, shc = {}, {}
    for c in cells:
        if c[0][0] == 'X':
            continue
        f, _ = real_dec(c)
        dec[c] = f
        _, res = share_ratio(shiftf(f), C2RX, 0, NX - 1, cuts=list(cut_i.values()))
        shc[c] = res
    rule_c = (('R',), ('r1',))
    OOS, PICK = {'fixed': list(dec[rule_c])}, {}
    for fam in FAM:
        fc = [c for c in dec if c[0][0] == fam]
        o = list(dec[rule_c])
        PICK[fam] = {}
        for y in cutsY:
            best = max(fc, key=lambda c: shc[c][cut_i[y]])
            PICK[fam][y + 1] = best
            i0, i1 = bisect_left(DSX, D(y + 1, 1, 1)), bisect_right(DSX, D(y + 1, 12, 31)) - 1
            for t in range(i0, i1 + 1):
                o[t] = dec[best][t]
        OOS[fam] = o
    return OOS, PICK


def oos_real(f):
    i0 = I11X
    eq = real_eq(f, i0, NX - 1)
    yrs = (DSX[-1] - DSX[i0]).days / 365.25
    pk, mdd = eq[0], 0.0
    for v in eq:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    return {'cagr': eq[-1] ** (1 / yrs) - 1, 'mdd': mdd, 'sh': share_ratio(shiftf(f), C2RX, i0, NX - 1)}


# ================================================================ 이름 · 이웃
TN = {'a': '50일선 아래', 'b': '100일선 아래', 'c': '최고가 대비', 'd': '변동성'}
RN = {'W': '매주', 'M': '매월', 'D': '0.5배 차이'}


def kname(k):
    return {'r1': 'r1 지금 룰', 'r2': f"r2 최저 +{k[1]:g}%" if len(k) > 1 else '', 'r3': f"r3 50일선 위 {k[1] if len(k) > 1 else ''}일",
            'r4': f"r4 변동성 {k[1] if len(k) > 1 else ''}% 아래로"}[k[0]]


def cname(c):
    s, k = c
    if s[0] == 'R':
        a = '지금 룰'
    elif s[0] in ('E', 'X'):
        t, p, m = s[1:]
        a = (f"{TN[t]} {p}일" if t in 'ab' else (f"{TN[t]} −{p:g}%" if t == 'c' else f"{TN[t]} {p:g}%")) + f" · 복귀 {m}일" + (' · 1배 ETF' if s[0] == 'X' else '')
    elif s[0] == 'V':
        a = f"변동성 맞추기 T{s[1]:g}% · {RN[s[2]]}"
    else:
        a = f"손절 −{s[1]}%"
    return a + ('' if k[0] == 'r1' else ' + ' + kname(k))


def axes(c):
    """(고정 키, 축 이름, 값) 목록 — 이웃 찾기용."""
    s, k = c
    out = []
    if s[0] in ('E', 'X'):
        out += [('sp', s[2]), ('sm', s[3])]
    elif s[0] == 'V':
        out += [('vt', s[1])]
    elif s[0] == 'S':
        out += [('sx', s[1])]
    if len(k) > 1:
        out += [('kp', k[1])]
    return out


def with_axis(c, ax, v):
    s, k = c
    s, k = list(s), list(k)
    if ax == 'sp':
        s[2] = v
    elif ax == 'sm':
        s[3] = v
    elif ax == 'vt':
        s[1] = v
    elif ax == 'sx':
        s[1] = v
    elif ax == 'kp':
        k[1] = v
    return (tuple(s), tuple(k))


def neighbors(c, measured):
    out = []
    for ax, v in axes(c):
        vals = sorted({dict(axes(x))[ax] for x in measured if all(with_axis(x, ax, v) == c for _ in [0]) and ax in dict(axes(x))})
        i = vals.index(v)
        for j in (i - 1, i + 1):
            if 0 <= j < len(vals):
                out.append(with_axis(c, ax, vals[j]))
    return out


def refine(c):
    s, k = c
    out = []
    if s[0] == 'E':
        t, p, m = s[1:]
        dp = 1 if t in 'abc' else 2.5
        for pp_ in (p - dp, p + dp):
            if pp_ >= 1:
                out.append((('E', t, pp_ if t != 'd' else pp_, m), k))
        for mm in (m - 2, m + 2):
            if mm >= 1:
                out.append((('E', t, p, mm), k))
    if s[0] == 'V':
        for T in (s[1] - 2.5, s[1] + 2.5):
            out.append((('V', T, s[2]), k))
    if k[0] == 'r2':
        out += [(s, ('r2', k[1] + d)) for d in (-2, 2) if k[1] + d > 0]
    if k[0] == 'r3':
        out += [(s, ('r3', k[1] + d)) for d in (-1, 1) if k[1] + d >= 1]
    if k[0] == 'r4':
        out += [(s, ('r4', k[1] + d)) for d in (-2.5, 2.5)]
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    blocks()
    RULE = (('R',), ('r1',))
    CELLS = coarse_cells()
    print('칸', len(CELLS), elapsed())
    # ---------------------------------------------------------------- 시험
    TEST = []
    js, P, ci, f2, kr, close, hy = path_of('E1', 0, p61)
    m_, h_, _ = legs_path(close, hy)
    hs0 = shift_ex([a or b for a, b in zip(m_, h_)])
    a1, a2 = run_eng(P, ci, f2, kr, hs0), run_f(P, ci, f2, kr, hs0)
    TEST.append({'what': '고친 엔진 = 원래 엔진(지금 룰 · 0/1 비중 · E1 경로 0) 세후 끝값 · 낙폭 차', 'got': abs(a1[0] - a2[0]) / a1[0] + abs(a1[1] - a2[1]), 'exp': 0.0, 'tol': 1e-9})
    A0 = base_arrays(close, hy)
    TEST.append({'what': '지금 룰 + r1 결정 = 지금 룰(경로 0)', 'got': float(sum(1 for x, y in zip(expo(A0, ('R',), ('r1',))[0], [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]) if x != y)), 'exp': 0.0, 'tol': 0})
    TEST.append({'what': '손 예시 조기 신호: 원신호 1 1 1 0 0 1 0 0 0 · n 3 · m 2 → 켜짐', 'got': ''.join('1' if x else '0' for x in early_state([1, 1, 1, 0, 0, 1, 0, 0, 0], 3, 2)), 'exp': '001101100', 'tol': 0})
    TEST.append({'what': '손 예시 변동성 맞추기: T 20% · 변동성 25% → 노출 0.8배 = 2배 상품 0.4', 'got': min(1.0, 20 / 100 / 0.25 / 2), 'exp': 0.4, 'tol': 1e-12})
    TEST.append({'what': '손 예시 주수: 100 에 전부 팔고 80 에 다시 삼 → 1.25배', 'got': share_ratio([1.0, 0.0, 0.0, 1.0, 1.0], [100, 100, 90, 80, 80], 0, 4), 'exp': 1.25, 'tol': 1e-12})
    TEST.append({'what': '손 예시 주수: 100 에 절반 팔고 80 에 다시 삼 → 계좌 0.5 + 0.5 × 1.25 = 1.125배', 'got': share_ratio([1.0, 0.5, 0.5, 1.0, 1.0], [100, 100, 90, 80, 80], 0, 4), 'exp': 1.125, 'tol': 1e-12})
    Ah = {'close': [100, 95, 90, 92, 99.5, 100], 'rule': [True] * 6, 'ma50': [None] * 6, 'rv': [None] * 6, 'brun': [0] * 6, 'hrun': [0] * 6}
    TEST.append({'what': '손 예시 r2 Y 10%: 매도 날 100 · 최저 90 → 99 넘은 날(99.5) 다시 삼', 'got': ''.join('1' if x else '0' for x in expo(Ah, ('R',), ('r2', 10))[0]), 'exp': '000011', 'tol': 0})
    TEST.append({'what': '실제 날짜 이어 붙임: 기존 자료 구간 지금 룰 결정 = 기존 계산(1999-04 ~ 2026-11-06)', 'got': float(sum(1 for x, y in zip(AX['rule'][:N], [a or b for a, b in zip(*legs_path(NDX, HYD)[:2])]) if x != y)), 'exp': 0.0, 'tol': 0})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', [(t['what'][:20], t['ok']) for t in TEST])
    # ---------------------------------------------------------------- 부트스트랩 1차
    BR = runjobs(nw, task, [(e, i) for e in EKA for i in range(NB)], {'CELLS': CELLS})
    print('부트 1차', elapsed())
    AG = {(e, c): agg(BR, e, c, NB) for e in EKA for c in CELLS}
    base = {e: AG[(e, RULE)] for e in EKA}

    def front(c, e='E1'):
        a = AG[(e, c)]
        return a['sh50'] is not None and a['sh50'] > base[e]['sh50'] + 1e-12 and a['succ'] >= base[e]['succ'] - 0.01 - 1e-12

    def rank_key(c):
        a = AG[('E1', c)]
        return (front(c), a['sh50'] if a['sh50'] is not None else -1, a['succ'])
    # ---------------------------------------------------------------- 2차: 그룹마다 가장 나은 칸 둘레를 촘촘히
    GROUPS = {'E': '후보 1 단계 축소', 'V': '후보 2 변동성 맞추기', 'R': '재매수만 바꿈', 'S': '단순 손절', 'X': '후보 1 · 1배 ETF 100% (비교)'}
    best_sub = []
    for key in [('E', t) for t in 'abcd'] + [('V',), ('R',)]:
        cs = [c for c in CELLS if c[0][0] == key[0] and (len(key) == 1 or c[0][1] == key[1]) and not (key[0] == 'R' and c[1][0] == 'r1')]
        best_sub.append(max(cs, key=rank_key))
    FINE = sorted({x for c in best_sub for x in refine(c)} - set(CELLS), key=str)
    if FINE:
        BR2 = runjobs(nw, task, [(e, i) for e in EKA for i in range(NB)], {'CELLS': FINE})
        for k_, v in BR2.items():
            BR[k_].update(v)
        for e in EKA:
            for c in FINE:
                AG[(e, c)] = agg(BR, e, c, NB)
    ALL = CELLS + FINE
    print('부트 2차', len(FINE), elapsed())
    # ---------------------------------------------------------------- 워크포워드
    OOS, PICK = wf(ALL)
    BW = runjobs(nw, taskW, [('W', i) for i in range(NB)], {'OOS': OOS})
    AGW = {k: agg(BW, 'W', k, NB) for k in OOS}
    RW = {k: oos_real(v) for k, v in OOS.items()}
    WFP = {k: AGW[k]['sh50'] > AGW['fixed']['sh50'] + 1e-12 and AGW[k]['succ'] >= AGW['fixed']['succ'] - 0.01 - 1e-12 for k in FAM}
    print('워크포워드', elapsed())
    # ---------------------------------------------------------------- 판정
    J = {}
    for c in ALL:
        if c == RULE or c[0][0] == 'X':
            continue
        a = AG[('E1', c)]
        nb_ = [x for x in neighbors(c, ALL) if x in set(ALL)]
        J[c] = {'fa': front(c), 'j2': a['succ'] >= base['E1']['succ'] - 0.01 - 1e-12, 'ja': a['sh50'] > base['E1']['sh50'] + 1e-12,
                'j3': bool(nb_) and all(front(x) for x in nb_), 'nb': nb_, 'j4': WFP[c[0][0]], 'j5': a['tr'] <= 24 + 1e-12,
                'j1': a['mdd50'] >= base['E1']['mdd50'] + 0.05 - 1e-12}
        J[c]['pass'] = J[c]['fa'] and J[c]['j3'] and J[c]['j4'] and J[c]['j5']
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: (-AG[('E1', c)]['mdd50'] if False else 0, -AG[('E1', c)]['sh50']))
    PASS = sorted(PASS, key=lambda c: (not J[c]['j1'], -AG[('E1', c)]['sh50']))
    TOP = {g: sorted([c for c in ALL if c[0][0] == g and c != RULE], key=rank_key, reverse=True)[:3] for g in GROUPS}
    # ---------------------------------------------------------------- 실제 날짜 표
    rule_f = real_dec(RULE)[0]
    SHOW = [RULE] + [c for g in ('E', 'V', 'R', 'S') for c in TOP[g][:1]] + PASS[:1]
    SHOW = list(dict.fromkeys(SHOW))
    SP = {c: spells_real(real_dec(c)[0]) for c in SHOW}
    EPT = {c: {nm: epi_stats(real_dec(c)[0], rule_f, a, b) for nm, a, b in EPIS} for c in [RULE] + [x for g in ('E', 'V', 'R', 'S') for x in TOP[g]]}
    K4 = {c: k418(real_dec(c)[0]) for c in SHOW}
    FA = {c: false_alarm(real_dec(c)[0], rule_f) for c in TOP['E']}
    CUM = {c: (cum_mult(spells_real(real_dec(c)[0])), cum_mult(spells_real(real_dec(c)[0]), True)) for c in [RULE] + [x for g in ('E', 'V', 'R', 'S') for x in TOP[g]] + PASS}
    DCR = {c: real_dec(c)[1] for c in SHOW}
    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    sx = lambda v: '—' if v is None else f"{v:.2f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    b1 = base['E1']
    if PASS:
        best = PASS[0]
        line1 = f"지금 룰보다 나은 방식 있음 — {cname(best)} (주수 배율 E1 중앙 {sx(AG[('E1', best)]['sh50'])} vs {sx(b1['sh50'])} · 도달 {pc(AG[('E1', best)]['succ'])}% vs {pc(b1['succ'])}%)"
    else:
        line1 = '지금 룰보다 나은 방식 없음'
    L_ = ['# 73단계. "손실 다 맞지 않기" — 나눠서 줄이기 · 무릎에서 다시 사기 (연구만)', '', f"**{line1}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 부트스트랩 자료 끝 {DS[-1]} · 실제 날짜 표 자료 끝 {DSX[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252 · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 사전 기록 `STAGE73_prereg.md` · **실제 룰 · 신호 · 메시지 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '판정 순서(사전 기록): ⓐ 주수 배율 중앙값 > 지금 룰 · ② 도달 −1%p 이내 → ③ 이웃 칸도 ⓐ② → ④ 워크포워드 ⓐ② 유지 → ⑤ 매매 연 24번 이하 → (그다음) ① 낙폭 중앙값 5%p 이상 얕음.', '',
          f"지금 룰(E1): 도달 {pc(b1['succ'])}% · 원금손실 {pc(b1['below'])}% · 세후 중앙 {eok(b1['med'])} · 낙폭 중앙 {b1['mdd50']*100:.0f}% · 최악 {b1['mddw']*100:.0f}% · 주수 배율 중앙 {sx(b1['sh50'])} · 매매 연 {b1['tr']:.1f}번", '',
          '## 1. 한 표 — 후보별 상위 3개 + 지금 룰 + 단순 손절', '',
          '순위 = ⓐ② 통과 먼저, 그 안에서 주수 배율 중앙값. 주수 배율 = 늘 2배를 들고 있을 때 대비 7년 끝 주수(가격만 · 비용 · 이자 없음).', '',
          '| 줄 | **주수 배율 E1** (E0) | **도달 E1** (E0) | 원금손실 E1 | 세후 중앙 E1 | 낙폭 중앙 · 최악 E1 | 매매 연 | 반짝 반등 재매도 연 · 평균 손실 | ⓐ② | ③ 이웃 | ④ WF | ⑤ | ① 낙폭 5%p |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']

    def row(c, nm=None):
        a1, a0 = AG[('E1', c)], AG[('E0', c)]
        j = J.get(c)
        ox = lambda b: 'O' if b else 'X'
        jj = ' | | | | |' if j is None else f" {ox(j['fa'])} | {ox(j['j3'])} | {ox(j['j4'])} | {ox(j['j5'])} | {ox(j['j1'])} |"
        return (f"| {nm or cname(c)} | **{sx(a1['sh50'])}** ({sx(a0['sh50'])}) | **{pc(a1['succ'])}** ({pc(a0['succ'])}) | {pc(a1['below'])} | {eok(a1['med'])} | {a1['mdd50']*100:.0f}% · {a1['mddw']*100:.0f}% | {a1['tr']:.1f} | "
                f"{a1['dc']:.2f} · {a1['dcl']*100:+.0f}% |" + jj)
    L_.append(row(RULE, '**지금 룰**'))
    for g in ('E', 'V', 'R', 'X', 'S'):
        L_.append(f"| *{GROUPS[g]}* | | | | | | | | | | | | |")
        for c in (TOP[g] if g != 'S' else [c for c in ALL if c[0][0] == 'S']):
            L_.append(row(c))
    if PASS:
        L_ += ['', '### 맨 앞 기준(ⓐ②③④⑤)을 모두 지킨 조합', '']
        for c in PASS[:10]:
            L_.append(f"- {cname(c)} · 주수 {sx(AG[('E1', c)]['sh50'])} · 도달 {pc(AG[('E1', c)]['succ'])}% · 낙폭 중앙 {AG[('E1', c)]['mdd50']*100:.0f}% (① {'O' if J[c]['j1'] else 'X'})")
    nfa = sum(1 for c in J if J[c]['fa'])
    L_ += ['', f"ⓐ② 를 지킨 칸 {nfa} / {len(J)} · 그중 ③ 이웃도 지킨 칸 {sum(1 for c in J if J[c]['fa'] and J[c]['j3'])} · ⑤ 까지 {sum(1 for c in J if J[c]['fa'] and J[c]['j3'] and J[c]['j5'])} · 낙폭 ① 을 지킨 칸 {sum(1 for c in J if J[c]['j1'])} (그중 ② 도 {sum(1 for c in J if J[c]['j1'] and J[c]['j2'])})", '']
    # 워크포워드
    L_ += ['## 2. 워크포워드 (해마다 말에 그때까지 실제 자료의 주수 배율로 다시 고르고 다음 1년에 적용 · 2011-01 ~)', '',
           '| 줄 | 부트(2011 ~ 블록) 주수 배율 · 도달 · 원금손실 · 낙폭 중앙 | 실제 2011 ~ 주수 배율 · 연복리 · 최대 낙폭 | 판정(숫자 고정 지금 룰 대비 ⓐ②) |', '|---|---|---|---|']
    for k in ['fixed'] + list(FAM):
        a, r = AGW[k], RW[k]
        L_.append(f"| {'지금 룰(숫자 고정)' if k == 'fixed' else FAM[k]} | {sx(a['sh50'])} · {pc(a['succ'])}% · {pc(a['below'])}% · {a['mdd50']*100:.0f}% | {r['sh']:.2f} · {r['cagr']*100:.1f}% · {r['mdd']*100:.0f}% | {'' if k == 'fixed' else ('**유지**' if WFP[k] else '아님')} |")
    L_ += ['', '해마다 고른 칸(바뀐 해만):', '']
    for fam in FAM:
        prev, xs = None, []
        for y, c in PICK[fam].items():
            if c != prev:
                xs.append(f"{y} {cname(c)}")
                prev = c
        L_.append(f"- {FAM[fam]}: " + ' → '.join(xs))
    # 실제 날짜 주수 표
    L_ += ['', '## 3. 실제 날짜 방어 구간별 주수 배율 (2배 합성 가격 · 1999-04 ~ 2026-12-02 · 지금 룰 먼저)', '',
           '배율 = 그 구간 계좌 전체 주수 변화(판 가격 ÷ 다시 산 가격 · 절반만 줄였으면 0.5 + 0.5 × 몫 배율). 1 보다 크면 방어로 주수가 늘어남. 닷컴(1999-04 ~ 2002-12)에 시작한 구간은 E1 누적에서 뺌.', '']
    for c in SHOW:
        sp = SP[c]
        L_ += [f"### {cname(c)} — 누적 E0 {cum_mult(sp):.2f}배 · E1 {cum_mult(sp, True):.2f}배 · 구간 {len(sp)}개", '',
               '| 시작(첫 매도 결정) | 매도 · 나스닥100 고점 대비 | 다시 산 날 | 최저 비중 | 몫 배율 | **계좌 주수 배율** |', '|---|---|---|---|---|---|']
        for s in sp:
            sl = ' · '.join(f"{DSX[t]} {b:g}배→({NDXX[t]/AX['pk'][t]*100-100:.0f}%)" for t, a, b in s['sells'])
            by = ' · '.join(f"{DSX[t]}" for t, a, b in s['buys'] if b == 1.0) if s['t1'] is not None else '진행 중'
            L_.append(f"| {DSX[s['t0']]}{' (닷컴)' if s['dot'] else ''} | {sl} | {by} | {s['minf']:g} | {sx(s.get('lot'))} | **{s['mult']:.2f}** |")
        dcx = [(a, b) for a, b in DCR.get(c, [])]
        if dcx:
            L_.append('')
            L_.append(f"반짝 반등 재매도 {len(dcx)}번: " + ' · '.join(f"{DSX[a]} 삼 → {DSX[b]} 팖({C2RX[min(b+1, NX-1)]/C2RX[min(a+1, NX-1)]*100-100:+.0f}%)" for a, b in dcx[:12]) + (' …' if len(dcx) > 12 else ''))
        L_.append('')
    L_ += ['### 누적 주수 배율 비교 (실제 날짜)', '', '| 줄 | E0 누적 | E1 누적(닷컴 시작 구간 뺌) |', '|---|---|---|']
    for c, (m0, m1) in CUM.items():
        L_.append(f"| {cname(c)} | {m0:.2f} | {m1:.2f} |")
    # 하락 구간표
    L_ += ['', '## 4. 하락 구간표 (실제 날짜 · 2배 합성 · 세전 · 적립 없음 · 다음 날 체결)', '',
           '칸 = 구간 안 계좌 최대 낙폭 / 1배로 줄인 날(그날 나스닥100 고점 대비) / 0배 된 날 / 구간 끝 지금 룰 대비 / 구간 최저점 뒤 2배 보유 대비 놓친 폭.', '']
    for nm, a, b in EPIS:
        L_ += [f"### {nm} ({a} ~ {b})", '', '| 줄 | 최대 낙폭 | 1배 | 0배 | 끝 지금 룰 대비 | 바닥 뒤 놓친 폭 |', '|---|---|---|---|---|---|']
        for c in EPT:
            s = EPT[c][nm]
            f1 = '—' if not s['c1'] else f"{s['c1'][0]} ({s['c1'][1]*100:.0f}%)"
            f0 = '—' if not s['c0'] else f"{s['c0'][0]} ({s['c0'][1]*100:.0f}%)"
            L_.append(f"| {cname(c)} | {s['mdd']*100:.0f}% | {f1} | {f0} | {s['vs_rule']*100:+.1f}% | {s['miss']*100:+.1f}% |")
        L_.append('')
    L_ += ['### 2026 — 418660 실제 종가로', '', f"418660 2026 고점 {K4[RULE]['peak'][0]} {K4[RULE]['peak'][1]:,.0f}원 · 마지막 {K4[RULE]['last'][0]} {K4[RULE]['last'][1]:,.0f}원. 비중 = 그 한국 날 아침 신호(직전 미국 종가 결정) · 그날 종가 체결.", '',
           '| 줄 | 2026 계좌 최대 낙폭 | 비중 바뀐 날(418660 가격 · 고점 대비) | 2026 주수 배율(지금까지) |', '|---|---|---|---|']
    for c in SHOW:
        k = K4[c]
        ev = ' · '.join(f"{d} {a:g}→{b:g}배 {px:,.0f}원({dd*100:.0f}%)" for d, a, b, px, dd in k['ev'][:8]) or '—'
        L_.append(f"| {cname(c)} | {k['mdd']*100:.0f}% | {ev} | {k['sh']:.2f} |")
    # 착각 비용
    L_ += ['', '## 5. 착각 비용 (후보 1 · 1배로 줄였는데 지금 룰은 끝내 안 켜지고 2배로 돌아온 구간 · 실제 날짜 · 지금 룰 계좌 대비)', '',
           '| 줄 | E0 횟수 · 평균 · 합 | E1 횟수 · 평균 (닷컴 뺌) | 연 횟수(E0) |', '|---|---|---|---|']
    yrsX = (DSX[-1] - DSX[0]).days / 365.25
    for c, xs in FA.items():
        x0 = [v for _, v, _ in xs]
        x1 = [v for _, v, d in xs if not d]
        av = lambda z: (sum(z) / len(z)) if z else 0.0
        L_.append(f"| {cname(c)} | {len(x0)} · {av(x0)*100:+.1f}% · {sum(x0)*100:+.0f}% | {len(x1)} · {av(x1)*100:+.1f}% | {len(x0)/yrsX:.1f} |")
    L_ += ['', '## 제가 정한 것', '',
           '1. 노출 = 2배 상품 비중 f(1 = 2배 · 0.5 = 1배 · 0 = 방어). 두 계좌(ISA 418660 · 일반 QLD) 같은 비중 · 남는 몫은 각 계좌 방어 현금(ISA 원화 · 일반 달러). 엔진 = eng_d 를 f 를 받게 고친 것(시험 1).',
           '2. 조기 신호 n일 확인은 a · b 만 · c · d 는 그날 바로. 직전 최고가 = 자료 처음부터 나스닥100 종가 최고. 20일 실현변동성 = 하루 로그수익 20개 표본 표준편차 × √252.',
           '3. 변동성 맞추기 매주 = 5거래일마다 · 매월 = 21거래일마다(경로에 달력 없음) · 지금 룰이 켜지거나 풀리는 날은 바로.',
           '4. 무릎 재매수는 0배(지금 룰 방어 · 손절)에서만. 산 뒤 지금 룰이 아직 켜져 있으면 산 날 뒤로 매도 조건(200일선 밑 15일 · HY 원조건 5일)이 새로 차면 다시 팖(69단계 ② 와 같은 구조). r4 는 매도 뒤 변동성이 V 이상이었다가 아래로 내려온 날.',
           '5. 손절 = 보유 중 2배 상품 고점 대비 −X% 전량 매도 · 손절 뒤 200일선 위 15일 연속 + HY 다리 꺼짐에 다시 삼. 무릎 재매수와 조합하지 않음(기준선).',
           '6. 주수 배율 = 가격만(비용 · 현금 이자 · 적립 없음 — 사용자 정의 그대로). 부트스트랩은 7년 창 끝에 방어 중이면 끝 가격으로 셈. 부트스트랩 가격 = 일반계좌 2배(QLD 합성), 실제 날짜 = 2배 합성(2026 은 418660 실제 종가도).',
           '7. 워크포워드 고르는 잣대 = 1999-04 ~ 그해 말 실제 날짜 주수 배율(사용자가 정한 맨 앞 기준). 그룹(매도 쪽 종류)마다 그 그룹 칸 전체에서 고름. 판정 = 숫자 고정 지금 룰 대비 ⓐ② (2011 ~ 블록 풀 부트스트랩).',
           '8. 1배 ETF 100% 비교: 2배 ↔ 1배 바꿀 때 비용 0.1%만 · 일반계좌 양도세 실현 안 넣음(그만큼 유리) · 주수 배율은 상품이 달라 안 셈.',
           '9. 이웃 = 축 하나(조기 신호 숫자 · 복귀 일수 · T · 손절 % · 재매수 숫자)씩 잰 값 중 바로 옆 칸. 2차 촘촘한 칸은 그룹마다 가장 나은 칸 둘레만.',
           '10. 반짝 반등 재매도 손실 = 재매도 체결가 ÷ 무릎 매수 체결가 − 1(2배 상품).', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got'] if isinstance(t['got'], str) else round(t['got'], 9)} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample.md' if SAMPLE else 'STAGE73_partial_derisk.md'), L_)
    if not SAMPLE:
        ck = lambda c: cname(c)
        _json.dump({'line1': line1, 'boot': {f"{e}|{ck(c)}": v for (e, c), v in AG.items()}, 'judge': {ck(c): {k: v for k, v in j.items() if k != 'nb'} for c, j in J.items()},
                    'pass': [ck(c) for c in PASS], 'wf': {'boot': AGW, 'real': RW, 'pick': {f: {y: ck(c) for y, c in v.items()} for f, v in PICK.items()}, 'pass': WFP},
                    'cum': {ck(c): v for c, v in CUM.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE73_partial_derisk.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line1)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print('끝', elapsed())
