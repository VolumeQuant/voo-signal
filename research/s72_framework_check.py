# -*- coding: utf-8 -*-
"""72단계. 실험틀 점검 — 측정만 · 룰 숫자 · 봇 변경 없음.
A. 양성 대조: 미래를 엿보는 가짜 신호를 지금 룰에 OR 로 붙여 지금까지와 같은 기준(E1 · 이웃 칸 · 2008 · 2022 낙폭 · 무작위 비교)에 넣음.
   가짜1 = 나스닥100이 앞으로 20거래일 안에 오늘보다 −x 이상 빠질 날을 미리 알고, 그런 날의 L일 전부터 방어(x = 8 · 10 · 12% · L = 3 · 5 · 7, 가운데 10% · 5일)
   가짜2 · 3 = 가짜1 의 방어 구간마다 확률 60% · 40% 로만 제자리에 두고 나머지는 같은 길이로 아무 날에나 옮김(맞힐 확률을 일부러 낮춤).
B. 워크포워드: 2010 · 2015 · 2020 말까지 자료(1999-04 ~)만으로 숫자를 고르고 다음 5년(2011 ~ 15 · 2016 ~ 20 · 2021 ~ 26)에 적용 → 고른 뒤 구간만 이어 붙여 비교.
   지금 룰 다섯 숫자(200일선 밑 S · 위 B · HY margin · ne · nx) 거친 격자 · 69 ② 투매 뒤 재매수(y · z · w) · 70 ② 금리차 복귀(10y-2y · 10y-3m × m) · 62-b HY 해제(nx 5 ~ 30 1일 간격).
   고르는 잣대 = 그 시점까지 실제 날짜 나스닥100 2배 계좌(세전 · 적립 없음 · 다음 날 체결 · 비용 0.1%) Calmar(연복리 ÷ |최대 낙폭|).
사용: py -3.11 -B s72_framework_check.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_right, bisect_left
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_raw_arr, rolling_mean, rmin
from mahy_lib import confirm_asym
from s34_lib import CUR7, HYLAG
from s68_multifactor_vote import real_stats, run_eng, shift_ex, spells, path_idx, NDX, C2R
from s69_volume import feats, VOL, HYD, VRAT
from s70_yield_curve import spread_states

EKA = ['E0', 'E1']
XG, LG = [0.08, 0.10, 0.12], [3, 5, 7]
PG = {'F1': 1.0, 'F2': 0.6, 'F3': 0.4}
FN = {'F1': '가짜1 (다 맞힘)', 'F2': '가짜2 (60% 맞힘)', 'F3': '가짜3 (40% 맞힘)'}
ACELLS = [('rule',)] + [(f, x, L) for f in PG for x in XG for L in LG]


# ================================================================ A. 가짜 신호
def oracle(close, x, L, H=20):
    T = len(close)
    raw = [False] * T
    for t in range(T - 1):
        lo = min(close[t + 1:min(T, t + H + 1)])
        raw[t] = lo <= (1 - x) * close[t]
    out = [False] * T
    nxt = None
    for t in range(T - 1, -1, -1):                 # 앞으로 L일 안(오늘 포함)에 raw 날이 있으면 방어
        if raw[t]:
            nxt = t
        out[t] = nxt is not None and nxt - t <= L
    return out


def degrade(st, p, seed, lo=0):
    if p >= 1.0:
        return st
    rng = random.Random(seed)
    T = len(st)
    out = [False] * T
    for a, b in spells(st):
        if rng.random() < p:
            for t in range(a, b + 1):
                out[t] = True
        else:
            Ln = b - a + 1
            s0 = rng.randint(lo, max(lo, T - Ln))
            for t in range(s0, min(T, s0 + Ln)):
                out[t] = True
    return out


def legs_path(close, hy, p=None):
    p = p or CUR7
    m = ma_states_arr(close, 200, p['S'], p['B'])
    hr = hy_raw_arr(hy, p['win'], p['margin'], p['lag'])
    h = confirm_asym(hr, p['ne'], p['nx'])
    return m, [False] * HYLAG + h[:-HYLAG], [False] * HYLAG + hr[:-HYLAG]


def a_def(c, close, hy, seed):
    m, h, _ = legs_path(close, hy)
    rule = [a or b for a, b in zip(m, h)]
    if c[0] == 'rule':
        return rule
    f = degrade(oracle(close, c[1], c[2]), PG[c[0]], seed, lo=0)
    return [r or s for r, s in zip(rule, f)]


_PP = {}


def path_of(e, pid, pool_fn):
    key = (e, pool_fn.__name__)
    if key not in _PP:
        _PP[key] = pool_fn(e)
    js = _PP[key][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    return js, [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)], ci, f2, kr, close, hy


def p61(e):
    return pool61(e, 252)


def taskA(arg):
    e, pid = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, p61)
    out, cache = {}, {}
    for c in ACELLS:
        hs = shift_ex(a_def(c, close, hy, SEED + 7200 + 1009 * pid + XG.index(c[1]) * 31 + LG.index(c[2]) if c[0] != 'rule' else 0))
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev),)
        out[c] = cache[hk]
    return (e, pid), out


def randA(arg):
    e, pid, c = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, p61)
    hs = shift_ex(a_def(c, close, hy, SEED + 7200 + 1009 * pid + XG.index(c[1]) * 31 + LG.index(c[2])))
    W0, W1 = K0, len(hs)
    sp = spells([v == 0.0 for v in hs[W0:W1]])
    nsp = len(sp)
    L = round(sum(b - a + 1 for a, b in sp) / nsp) if nsp else 0
    W = W1 - W0
    if nsp * L > W:
        L = W // max(nsp, 1)
    out = []
    for r in range(100):
        rng = random.Random(SEED + 7250 + 100003 * pid + r)
        cuts = sorted(rng.randint(0, W - nsp * L) for _ in range(nsp))
        x = [1.0] * W1
        pos, prev = W0, 0
        for cu in cuts:
            pos += cu - prev
            prev = cu
            for t in range(pos, min(W1, pos + L)):
                x[t] = 0.0
            pos += L
        x[:W0] = hs[:W0]
        out.append(run_eng(P, ci, f2, kr, x)[0])
    return (e, pid, c), out


# ================================================================ C. 아깝게 떨어진 후보 보수 (STAGE72_C_prereg.md)
HG = [0.1, 0.2, 0.3, 0.5]
TG, SG = [0.5, 0.75, 1.0], [5, 10, 15]
CCELLS = [('rule',), ('C1', 0.0)] + [('C1', h) for h in HG] + [('C2', t, s_) for t in TG for s_ in SG]


def hy_level_exit(hy, p, t_, s_):
    """HY 다리: 켜짐 = 원조건 ne 일 연속(지금 그대로) · 해제 = HY < 126일 저점 + t 인 날 s 일 연속."""
    raw = hy_raw_arr(hy, p['win'], p['margin'], p['lag'])
    tr = rmin(hy, p['win'])
    ok = [tr[i] is not None and hy[i] < tr[i] + t_ for i in range(len(hy))]
    out, st, sd, sb = [], False, 0, 0
    for r, o in zip(raw, ok):
        sd = sd + 1 if r else 0
        sb = sb + 1 if o else 0
        if not st and sd >= p['ne']:
            st, sb = True, 0
        elif st and sb >= s_:
            st = False
        out.append(st)
    return [False] * HYLAG + out[:-HYLAG]


def cap_def_c1(m, h, brun, hrun, close, ret, vr, hy, hgap, y=3, z=2, w=10, S=15, ne=5):
    """69 ② 가운데 칸 + 투매일에 HY(하루 늦은 값)가 최근 20거래일 고점보다 hgap 이상 내려와 있어야 함."""
    T = len(m)
    hyl = [hy[0]] + hy[:-1]
    out = [False] * T
    ov, e, cap = False, None, None
    for t in range(T):
        rule = m[t] or h[t]
        if ov and (not rule or min(brun[t], t - e) >= S or min(hrun[t], t - e) >= ne):
            ov = False
        if ov:
            continue
        d = rule
        if d:
            if ret[t] <= -y / 100 and vr[t] is not None and vr[t] >= z and hyl[t] <= max(hyl[max(0, t - 19):t + 1]) - hgap + 1e-12:
                cap = t
            elif cap is not None and t - cap <= w and close[t] > close[cap]:
                ov, e, cap, d = True, t, None, False
        else:
            cap = None
        out[t] = d
    return out


def c_def(c, close, hy, vol, p=None):
    p = p or CUR7
    m, h, hr = legs_path(close, hy, p)
    if c[0] == 'rule':
        return [a or b for a, b in zip(m, h)]
    if c[0] == 'C2':
        h2 = hy_level_exit(hy, p, c[1], c[2])
        return [a or b for a, b in zip(m, h2)]
    F = feats(close, vol, hy)
    return cap_def_c1(m, h, F['brun'], runs(hr), close, F['ret'], F['vr'], hy, c[1], S=p['S'], ne=p['ne'])


def path_vol(js):
    v = [VOL[0]]
    for j in js:
        for k in range(j, j + BLOCK):
            v.append(v[-1] * VRAT[k])
        if len(v) >= NP:
            break
    return v[:NP]


def taskC(arg):
    e, pid = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, p61)
    vol = path_vol(js)
    out, cache = {}, {}
    for c in CCELLS:
        hs = shift_ex(c_def(c, close, hy, vol))
        hk = tuple(hs)
        if hk not in cache:
            cache[hk] = run_eng(P, ci, f2, kr, hs)
        out[c] = cache[hk]
    return (e, pid), out


def randC(arg):
    e, pid, c = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, p61)
    hs = shift_ex(c_def(c, close, hy, path_vol(js)))
    W0, W1 = K0, len(hs)
    sp = spells([v == 0.0 for v in hs[W0:W1]])
    nsp = len(sp)
    L = round(sum(b - a + 1 for a, b in sp) / nsp) if nsp else 0
    W = W1 - W0
    if nsp * L > W:
        L = W // max(nsp, 1)
    out = []
    for r in range(100):
        rng = random.Random(SEED + 7260 + 100003 * pid + r)
        cuts = sorted(rng.randint(0, W - nsp * L) for _ in range(nsp))
        x = [1.0] * W1
        pos, prev = W0, 0
        for cu in cuts:
            pos += cu - prev
            prev = cu
            for t in range(pos, min(W1, pos + L)):
                x[t] = 0.0
            pos += L
        x[:W0] = hs[:W0]
        out.append(run_eng(P, ci, f2, kr, x)[0])
    return (e, pid, c), out


# ================================================================ B. 워크포워드 (실제 날짜)
TRAIN_END = [D(2010, 12, 31), D(2015, 12, 31), D(2020, 12, 31)]
APPLY = [(D(2011, 1, 1), D(2015, 12, 31)), (D(2016, 1, 1), D(2020, 12, 31)), (D(2021, 1, 1), DS[-1])]
GS, GB, GM, GE, GX = [10, 15, 20], [10, 15, 20], [0.75, 1.0, 1.25], [3, 5, 8], [10, 20, 30]
GXF = list(range(5, 31))
_LEG = {}


def legs_real(p):
    k = (p['S'], p['B'], p['margin'], p['ne'], p['nx'])
    if k not in _LEG:
        _LEG[k] = legs_path(NDX, HYD, dict(CUR7, S=p['S'], B=p['B'], margin=p['margin'], ne=p['ne'], nx=p['nx']))
    return _LEG[k]


def calmar_to(dfn, iT):
    ex = [0.0 if v else 1.0 for v in dfn[:iT + 1]]
    eq, _ = simulate(DS[:iT + 1], C2R[:iT + 1], ex, COST, CASH_D[:iT + 1])
    yrs = (DS[iT] - DS[0]).days / 365.25
    pk, mdd = eq[0], 0.0
    for v in eq:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    return (eq[-1] ** (1 / yrs) - 1) / abs(mdd) if mdd < 0 else 0.0


def cap_def_p(m, h, brun, hrun, close, ret, vr, y, z, w, S, ne):
    T = len(m)
    out = [False] * T
    ov, e, cap = False, None, None
    for t in range(T):
        rule = m[t] or h[t]
        if ov and (not rule or min(brun[t], t - e) >= S or min(hrun[t], t - e) >= ne):
            ov = False
        if ov:
            continue
        d = rule
        if d:
            if ret[t] <= -y / 100 and vr[t] is not None and vr[t] >= z:
                cap = t
            elif cap is not None and t - cap <= w and close[t] > close[cap]:
                ov, e, cap, d = True, t, None, False
        else:
            cap = None
        out[t] = d
    return out


def runs(b):
    out, c = [], 0
    for x in b:
        c = c + 1 if x else 0
        out.append(c)
    return out


def wf():
    FR = feats(NDX, VOL, HYD)
    ma200 = rolling_mean(NDX, 200)
    brun = runs([m_ is not None and c < m_ for c, m_ in zip(NDX, ma200)])
    ST = spread_states()
    base_grid = [dict(S=s, B=b, margin=mg, ne=ne, nx=nx) for s in GS for b in GB for mg in GM for ne in GE for nx in GX]
    fine_grid = [dict(S=s, B=b, margin=mg, ne=ne, nx=nx) for s in GS for b in GB for mg in GM for ne in GE for nx in GXF]
    PICK, OOS = {}, {k: [None] * N for k in ('fixed', 'base', 'c69', 'c70', 'c62b', 'cC1', 'cC2')}
    fixed = [a or b for a, b in zip(*legs_real(CUR7)[:2])]
    for (a0, a1), iTd in zip(APPLY, TRAIN_END):
        iT = bisect_right(DS, iTd) - 1
        sc = {}
        for p in fine_grid:
            m, h, _ = legs_real(p)
            sc[tuple(p.values())] = calmar_to([x or y for x, y in zip(m, h)], iT)
        pb = max(base_grid, key=lambda p: sc[tuple(p.values())])
        pf = max(fine_grid, key=lambda p: sc[tuple(p.values())])
        m, h, hr = legs_real(pb)
        rule_b = [x or y for x, y in zip(m, h)]
        hrun = runs(hr)
        c69 = {}
        for y in [2, 3, 4]:
            for z in [1.5, 2, 3]:
                for w in [5, 10, 20]:
                    d_ = cap_def_p(m, h, brun, hrun, NDX, FR['ret'], FR['vr'], y, z, w, pb['S'], pb['ne'])
                    c69[(y, z, w)] = (calmar_to(d_, iT), d_)
        k69 = max(c69, key=lambda k: c69[k][0])
        c70 = {}
        for sk in ('2Y', '3M'):
            for mm in [3, 6, 9, 12, 18]:
                d_ = [r or bool(s) for r, s in zip(rule_b, ST[('U', sk, mm)])]
                c70[(sk, mm)] = (calmar_to(d_, iT), d_)
        k70 = max(c70, key=lambda k: c70[k][0])
        cC1, cC2 = {}, {}
        for hg in HG:
            d_ = cap_def_c1(m, h, brun, hrun, NDX, FR['ret'], FR['vr'], HYD, hg, S=pb['S'], ne=pb['ne'])
            cC1[hg] = (calmar_to(d_, iT), d_)
        for t_ in TG:
            for s_ in SG:
                h2 = hy_level_exit(HYD, dict(CUR7, **pb), t_, s_)
                d_ = [x or y for x, y in zip(m, h2)]
                cC2[(t_, s_)] = (calmar_to(d_, iT), d_)
        kC1 = max(cC1, key=lambda k: cC1[k][0])
        kC2 = max(cC2, key=lambda k: cC2[k][0])
        mf, hf, _ = legs_real(pf)
        i0, i1 = bisect_left(DS, a0), bisect_right(DS, a1) - 1
        for t in range(i0, i1 + 1):
            OOS['fixed'][t] = fixed[t]
            OOS['base'][t] = rule_b[t]
            OOS['c69'][t] = c69[k69][1][t]
            OOS['c70'][t] = c70[k70][1][t]
            OOS['c62b'][t] = mf[t] or hf[t]
            OOS['cC1'][t] = cC1[kC1][1][t]
            OOS['cC2'][t] = cC2[kC2][1][t]
        PICK[str(iTd)] = {'base': pb, 'base_cal': sc[tuple(pb.values())], 'cur_cal': sc[tuple(dict(S=15, B=15, margin=1.0, ne=5, nx=20).values())],
                          'c69': list(k69), 'c69_cal': c69[k69][0], 'c70': list(k70), 'c70_cal': c70[k70][0], 'c62b': pf, 'c62b_cal': sc[tuple(pf.values())], 'cC1': kC1, 'cC1_cal': cC1[kC1][0], 'cC2': list(kC2), 'cC2_cal': cC2[kC2][0]}
        print('워크포워드', iTd, PICK[str(iTd)], elapsed())
    return PICK, OOS


WFK = ['fixed', 'base', 'c69', 'c70', 'c62b', 'cC1', 'cC2']
WFN = {'fixed': '지금 룰 숫자 고정(비교용)', 'base': '지금 룰 · 숫자 다시 고름', 'c69': '69 ② 투매 뒤 재매수 · 다시 고름', 'c70': '70 ② 금리차 복귀 · 다시 고름', 'c62b': '62-b HY 해제 1일 간격 · 다시 고름', 'cC1': 'C1 투매 뒤 재매수 + HY 꺾임 · 다시 고름', 'cC2': 'C2 HY 해제 수준식 · 다시 고름'}
I11 = bisect_left(DS, D(2011, 1, 1))
G = {}


def init_worker(g):
    G.update(g)


def pool_oos(e):
    """2011-01 ~ 수익 날로만 된 블록 풀(블록 252 · 같은 개수)."""
    n = len(PI_Q[0])
    starts = [j for j in range(I11 - 1, n - 252 + 1)]
    nblk = (NP + 252 - 1) // 252 + 1
    rng = random.Random(SEED + 7210)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


def taskB(arg):
    e, pid = arg
    js, P, ci, f2, kr, close, hy = path_of(e, pid, pool_oos)
    ix = path_idx(js, BLOCK)
    out = {}
    m, h, _ = legs_path(close, hy)
    hs = shift_ex([a or b for a, b in zip(m, h)])
    out['path_rule'] = run_eng(P, ci, f2, kr, hs)
    for k in WFK:
        st = G['OOS'][k]
        hs = shift_ex([bool(st[i]) for i in ix])
        out[k] = run_eng(P, ci, f2, kr, hs)
    return (e, pid), out


def oos_stats(dfn):
    seg = list(range(I11, N))
    ex = [0.0 if dfn[t] else 1.0 for t in seg]
    eq, tr = simulate([DS[t] for t in seg], [C2R[t] for t in seg], ex, COST, [CASH_D[t] for t in seg])
    yrs = (DS[-1] - DS[I11]).days / 365.25
    pk, mdd = eq[0], 0.0
    for v in eq:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    i0, i1 = bisect_left(DS, D(2021, 11, 1)) - I11, bisect_right(DS, D(2022, 10, 31)) - 1 - I11
    pk, d22 = eq[i0], 0.0
    for t in range(i0, i1 + 1):
        pk = max(pk, eq[t])
        d22 = min(d22, eq[t] / pk - 1)
    return {'cagr': eq[-1] ** (1 / yrs) - 1, 'mdd': mdd, 'calmar': (eq[-1] ** (1 / yrs) - 1) / abs(mdd), 'd22': d22, 'sells': sum(1 for x in tr if x[2] == 0.0), 'def': sum(1 for t in seg if dfn[t]) / len(seg)}


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    # ---------------------------------------------------------------- A 실제 날짜
    RSA = {c: real_stats(a_def(c, NDX, HYD, SEED + 7200 + (XG.index(c[1]) * 31 + LG.index(c[2]) if c[0] != 'rule' else 0))) for c in ACELLS}
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            BA = dict(pool.map(taskA, [(e, i) for e in EKA for i in range(NB)], chunksize=4))
    else:
        BA = dict(taskA((e, i)) for e in EKA for i in range(NB))
    print('A 부트스트랩', elapsed())

    def agg(BR, e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5)}
    AGA = {(e, c): agg(BA, e, c) for e in EKA for c in ACELLS}
    bA = {e: AGA[(e, ACELLS[0])] for e in EKA}

    def betterA(c):
        return AGA[('E1', c)]['succ'] > bA['E1']['succ'] + 1e-12 and AGA[('E1', c)]['below'] <= bA['E1']['below'] + 1e-12

    def neighA(c):
        f, x, L = c
        i, j = XG.index(x), LG.index(L)
        return [(f, XG[a], LG[j]) for a in (i - 1, i + 1) if 0 <= a < 3] + [(f, XG[i], LG[b]) for b in (j - 1, j + 1) if 0 <= b < 3]
    JA = {}
    for c in ACELLS[1:]:
        JA[c] = {'j1': AGA[('E1', c)]['succ'] >= bA['E1']['succ'] + 0.02 - 1e-12 and AGA[('E1', c)]['below'] <= bA['E1']['below'] + 1e-12,
                 'j2': all(betterA(x) for x in neighA(c)),
                 'j3': all(RSA[c]['dd'][k] >= RSA[ACELLS[0]]['dd'][k] - 0.05 - 1e-12 for k in (1, 2))}
    CEN = [(f, 0.10, 5) for f in PG]
    if nw > 1:
        with Pool(nw) as pool:
            RA = dict(pool.map(randA, [('E1', i, c) for c in CEN for i in range(NB)], chunksize=4))
    else:
        RA = dict(randA(('E1', i, c)) for c in CEN for i in range(NB))
    for c in CEN:
        rsucc = [sum(1 for i in range(NB) if RA[('E1', i, c)][r] >= NEED35) / NB for r in range(100)]
        JA[c]['rand'] = {'pct': sum(1 for v in rsucc if v < AGA[('E1', c)]['succ'] - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
        JA[c]['j4'] = JA[c]['rand']['pct'] >= 0.95 - 1e-12
        JA[c]['pass'] = all(JA[c][k] for k in ('j1', 'j2', 'j3', 'j4'))
    print('A 무작위', elapsed())
    # ---------------------------------------------------------------- B
    PICK, OOS = wf()
    RSB = {k: oos_stats(OOS[k][:I11] and [bool(x) if x is not None else False for x in OOS[k]]) for k in WFK}
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=({'OOS': OOS},)) as pool:
            BB = dict(pool.map(taskB, [('W', i) for i in range(NB)], chunksize=4))
    else:
        init_worker({'OOS': OOS})
        BB = dict(taskB(('W', i)) for i in range(NB))
    AGB = {k: agg(BB, 'W', k) for k in WFK + ['path_rule']}
    bB = AGB['base']
    JB = {}
    for k in ('c69', 'c70', 'c62b', 'cC1', 'cC2'):
        JB[k] = {'j1': AGB[k]['succ'] >= bB['succ'] + 0.02 - 1e-12 and AGB[k]['below'] <= bB['below'] + 1e-12, 'j3': RSB[k]['d22'] >= RSB['base']['d22'] - 0.05 - 1e-12,
                 'cal': RSB[k]['calmar'] > RSB['base']['calmar']}
        JB[k]['pass'] = JB[k]['j1'] and JB[k]['j3']
    print('B', elapsed())
    # ---------------------------------------------------------------- C
    RSC = {c: real_stats(c_def(c, NDX, HYD, VOL)) for c in CCELLS}
    if nw > 1:
        with Pool(nw) as pool:
            BC = dict(pool.map(taskC, [(e, i) for e in EKA for i in range(NB)], chunksize=4))
    else:
        BC = dict(taskC((e, i)) for e in EKA for i in range(NB))
    AGC = {(e, c): agg(BC, e, c) for e in EKA for c in CCELLS}
    bC = {e: AGC[(e, CCELLS[0])] for e in EKA}

    def betterC(c):
        return AGC[('E1', c)]['succ'] > bC['E1']['succ'] + 1e-12 and AGC[('E1', c)]['below'] <= bC['E1']['below'] + 1e-12

    def neighC(c):
        if c[0] == 'C1':
            i = HG.index(c[1])
            return [('C1', HG[k]) for k in (i - 1, i + 1) if 0 <= k < len(HG)]
        i, j = TG.index(c[1]), SG.index(c[2])
        return [('C2', TG[a], c[2]) for a in (i - 1, i + 1) if 0 <= a < 3] + [('C2', c[1], SG[b]) for b in (j - 1, j + 1) if 0 <= b < 3]
    JC = {}
    for c in CCELLS[2:]:
        JC[c] = {'j1': AGC[('E1', c)]['succ'] >= bC['E1']['succ'] + 0.02 - 1e-12 and AGC[('E1', c)]['below'] <= bC['E1']['below'] + 1e-12,
                 'j2': all(betterC(x) for x in neighC(c)),
                 'j3': all(RSC[c]['dd'][k] >= RSC[CCELLS[0]]['dd'][k] - 0.05 - 1e-12 for k in (1, 2))}
    CANDC = [c for c in JC if JC[c]['j1'] and JC[c]['j2'] and JC[c]['j3']]
    if CANDC:
        if nw > 1:
            with Pool(nw) as pool:
                RC = dict(pool.map(randC, [('E1', i, c) for c in CANDC for i in range(NB)], chunksize=4))
        else:
            RC = dict(randC(('E1', i, c)) for c in CANDC for i in range(NB))
        for c in CANDC:
            rsucc = [sum(1 for i in range(NB) if RC[('E1', i, c)][r] >= NEED35) / NB for r in range(100)]
            JC[c]['rand'] = {'pct': sum(1 for v in rsucc if v < AGC[('E1', c)]['succ'] - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
            JC[c]['j4'] = JC[c]['rand']['pct'] >= 0.95 - 1e-12
    PASSC = [c for c in CANDC if JC[c].get('j4')]
    print('C', elapsed())
    TEST = [{'what': 'A: 가짜 신호 없는 칸(지금 룰) E1 = 62-b 지금 값(E1)', 'got': bA['E1']['succ'] + bA['E1']['below'],
             'exp': (lambda j: j['succ'] + j['below'])(_json.load(open(BASE_DIR / 'STAGE62b_reentry_fine.json', encoding='utf-8'))['boot']['E1|nx|20']) if not SAMPLE else bA['E1']['succ'] + bA['E1']['below'], 'tol': 1e-12},
            {'what': '손 예시 가짜1: 종가 100 × 25일 뒤 89 · x 10% · L 2 → 89 전날부터 거꾸로 20거래일(색인 5 ~ 24) + 그 2일 앞(색인 3 · 4) 방어', 'got': ''.join('1' if v else '0' for v in oracle([100] * 25 + [89], 0.10, 2)), 'exp': '000' + '1' * 22 + '0', 'tol': 0},
            {'what': 'B: 숫자 고정 지금 룰(날짜째 이어 붙임) − 경로 위 다시 계산 도달 차(블록 이음새 차이 · 참고)', 'got': AGB['fixed']['succ'] - AGB['path_rule']['succ'], 'exp': 0.0, 'tol': 0.03}]
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    passF = {f: JA[(f, 0.10, 5)]['pass'] for f in PG}
    if passF['F1'] and not passF['F3']:
        verdA = '틀은 정상 — 다 맞히는 가짜는 통과, 40% 가짜는 떨어짐'
    elif not passF['F1']:
        verdA = '틀이 너무 빡빡함 — 다 맞히는 가짜1 조차 떨어짐'
    else:
        verdA = '틀이 너무 느슨함 — 40% 가짜도 통과'
    lA = f"A: 틀이 좋은 신호를 통과시키는가 → {verdA} (가운데 칸 10% · 5일: " + ' · '.join(f"{FN[f]} {'통과' if passF[f] else '탈락'}" for f in PG) + ')'
    winB = [k for k in ('c69', 'c70', 'c62b') if JB[k]['pass']]
    lB = f"B: 공평한 비교에서 지금 룰보다 나은 후보가 있는가 → {'있음 — ' + ' · '.join(WFN[k] for k in winB) if winB else '없음'} (2011 ~ 2026 고른 뒤 구간 · 지금 룰도 숫자를 다시 고른 것과 비교)"
    cnc = lambda c: '지금 룰' if c[0] == 'rule' else ((f"C1 h={c[1]:g}" + (' (= 69 가운데 칸 · HY 조건 없음)' if c[1] == 0 else '')) if c[0] == 'C1' else f"C2 t={c[1]:g} s={c[2]}")
    lC = 'C: 보수(한 번) → ' + ' · '.join(
        (f"{nm} **{('통과 — ' + ' · '.join(cnc(c) for c in PASSC if c[0] == k)) if any(c[0] == k for c in PASSC) else '최종 기각'}**"
         + f" (워크포워드 {'나음' if JB['c' + k]['pass'] else '아님'})") for k, nm in (('C1', 'C1 투매 + HY 꺾임'), ('C2', 'C2 HY 해제 수준식')))
    L_ = ['# 72단계. 실험틀 점검 (측정만)', '', f"**{lA}**  ", f"**{lB}**  ", f"**{lC}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252 · 같은 시드 · N = {NEED35/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '## A. 양성 대조 (미래를 엿보는 가짜 신호 · 지금 룰에 OR · 판정 기준 판 E1)', '',
          '기준(지금까지와 같음): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② 이웃 칸(x · L 한 칸 옆) 모두 E1 같은 방향 ③ 2008 · 2022 실제 2배 계좌 낙폭 5%p 넘게 안 나빠짐 ④ 무작위 가짜 100개(E1) 중 상위 5%(가운데 칸만 잼).', '',
          f"지금 룰 E1 {pc(bA['E1']['succ'])} · {pc(bA['E1']['below'])} (참고 E0 {pc(bA['E0']['succ'])} · {pc(bA['E0']['below'])}) · 실제 2008 / 2022 낙폭 {RSA[ACELLS[0]]['dd'][1]*100:.0f}% / {RSA[ACELLS[0]]['dd'][2]*100:.0f}%", '',
          '| 칸 | **E1 도달 · 원금손실** (지금 대비) | 참고 E0 | 실제 방어 비율 · 매도 | 2008 / 2022 낙폭 | ① | ② | ③ | ④ |', '|---|---|---|---|---|---|---|---|---|']
    for c in ACELLS[1:]:
        a1, a0, r, j = AGA[('E1', c)], AGA[('E0', c)], RSA[c], JA[c]
        L_.append(f"| {FN[c[0]]} x={c[1]*100:.0f}% L={c[2]} | **{pc(a1['succ'])} · {pc(a1['below'])}** ({pp(a1['succ'] - bA['E1']['succ'])} · {pp(a1['below'] - bA['E1']['below'])}) | {pc(a0['succ'])} · {pc(a0['below'])} | {r['def']*100:.0f}% · {r['sells']} | {r['dd'][1]*100:.0f}% / {r['dd'][2]*100:.0f}% | "
                  f"{'O' if j['j1'] else 'X'} | {'O' if j['j2'] else 'X'} | {'O' if j['j3'] else 'X'} | " + (f"{'O' if j['j4'] else 'X'} ({j['rand']['pct']*100:.0f}% · 가짜 중앙 {pc(j['rand']['med'])} · 5% 선 {pc(j['rand']['p95'])})" if 'j4' in j else '') + ' |')
    L_ += ['', '## B. 워크포워드 (그 시점까지 자료로 숫자를 고르고 다음 5년에 적용)', '',
           '고르는 잣대 = 1999-04 ~ 그 시점 실제 날짜 나스닥100 2배 계좌 Calmar. 격자: 지금 룰 S · B 10 15 20 · margin 0.75 1.0 1.25 · ne 3 5 8 · nx 10 20 30 (243칸) · 62-b 는 nx 를 5 ~ 30 1일 간격(2,106칸) · 69 ② 는 그때 고른 지금 룰 숫자 위에 y · z · w 27칸 · 70 ② 는 10y-2y · 10y-3m × m 10칸.', '',
           '| 학습 끝 | 지금 룰 다시 고른 숫자 (Calmar · 지금 숫자 Calmar) | 69 ② 고른 값 | 70 ② 고른 값 | 62-b 고른 숫자 |', '|---|---|---|---|---|']
    for k, v in PICK.items():
        pb, pf = v['base'], v['c62b']
        L_.append(f"| {k} | S{pb['S']} B{pb['B']} m{pb['margin']:g} ne{pb['ne']} nx{pb['nx']} ({v['base_cal']:.2f} · {v['cur_cal']:.2f}) | y{v['c69'][0]} z{v['c69'][1]:g} w{v['c69'][2]} ({v['c69_cal']:.2f}) | {v['c70'][0]} m{v['c70'][1]} ({v['c70_cal']:.2f}) | S{pf['S']} B{pf['B']} m{pf['margin']:g} ne{pf['ne']} nx{pf['nx']} ({v['c62b_cal']:.2f}) |")
    L_ += ['', '### 고른 뒤 구간(2011-01 ~ 2026-11)만 이어 붙인 결과', '',
           '부트스트랩 = 2011-01 ~ 수익 날로만 된 블록 풀(블록 252 · 1,000경로) · 신호는 고른 뒤 구간의 실제 날짜 방어 상태를 블록째 따라감. 실제 = 2011-01 ~ 2배 계좌(세전 · 적립 없음).', '',
           '| 줄 | 부트 도달 · 원금손실 · 낙폭 중앙 | 실제 연복리 · 최대 낙폭 · Calmar | 실제 2022 낙폭 | 방어 비율 · 매도 | 판정(다시 고른 지금 룰 대비: 도달 +2%p · 원금손실 같거나 낮음 · 2022 낙폭 5%p 안) |', '|---|---|---|---|---|---|']
    for k in WFK:
        a, r = AGB[k], RSB[k]
        jd = '' if k not in JB else (f"{'**나음**' if JB[k]['pass'] else '아님'} ({pp(a['succ'] - bB['succ'])} · {pp(a['below'] - bB['below'])} · 2022 {'O' if JB[k]['j3'] else 'X'})")
        L_.append(f"| {'**' + WFN[k] + '**' if k == 'base' else WFN[k]} | {pc(a['succ'])} · {pc(a['below'])} · {a['mdd50']*100:.0f}% | {r['cagr']*100:.1f}% · {r['mdd']*100:.0f}% · {r['calmar']:.2f} | {r['d22']*100:.0f}% | {r['def']*100:.0f}% · {r['sells']} | {jd} |")
    L_ += ['', '## C. 아깝게 떨어진 후보 보수 (구조 하나 · 한 번만 · 사전 기록 `STAGE72_C_prereg.md`)', '',
           f"지금 룰 E1 {pc(bC['E1']['succ'])} · {pc(bC['E1']['below'])}. 판정 ① ~ ④ 는 A 와 같음(④ 는 ① ~ ③ 통과 칸만). 워크포워드 결과는 B 표의 C1 · C2 줄.", '',
           '| 칸 | **E1 도달 · 원금손실** (지금 대비) | 참고 E0 | 실제 방어 비율 · 매도 · 헛경보 | 2008 / 2022 낙폭 | ① | ② 이웃 | ③ | ④ |', '|---|---|---|---|---|---|---|---|---|']
    for c in CCELLS[1:]:
        a1, a0, r = AGC[('E1', c)], AGC[('E0', c)], RSC[c]
        j = JC.get(c)
        L_.append(f"| {cnc(c)} | **{pc(a1['succ'])} · {pc(a1['below'])}** ({pp(a1['succ'] - bC['E1']['succ'])} · {pp(a1['below'] - bC['E1']['below'])}) | {pc(a0['succ'])} · {pc(a0['below'])} | {r['def']*100:.0f}% · {r['sells']} · {r['fa']} | {r['dd'][1]*100:.0f}% / {r['dd'][2]*100:.0f}% | "
                  + ('참고 | | | |' if j is None else f"{'O' if j['j1'] else 'X'} | {'O' if j['j2'] else 'X'} | {'O' if j['j3'] else 'X'} | " + ((f"{'O' if j.get('j4') else 'X'} ({j['rand']['pct']*100:.0f}%)") if 'rand' in j else '—') + ' |'))
    L_ += ['', '## 제가 정한 것', '',
           '1. **가짜1** = 오늘 종가 대비 앞으로 20거래일 안 최저가 −x 이하인 날(미래를 앎), 그 날들의 L일 전부터 방어. 부트스트랩은 경로 위 미래로 계산.',
           '2. **가짜2 · 3** = 가짜1 의 방어 구간마다 확률 p 로 제자리, 나머지는 같은 길이로 아무 날에나 옮김(경로마다 고정 씨앗). 방어 횟수 · 길이는 같고 맞힌 비율만 낮아짐.',
           '3. **B 고르는 잣대** = Calmar(지금 룰 숫자를 처음 고를 때 7 ~ 9단계가 쓴 잣대). 학습 구간은 1999-04 부터(닷컴 포함 — 그 시점에 알 수 있던 자료 전부).',
           '4. **B 판정** = 다시 고른 지금 룰 줄 대비 부트 도달 +2%p 이상 · 원금손실 같거나 낮음 · 실제 2022 낙폭 5%p 안(2008 은 고른 뒤 구간에 없음). 이웃 칸 · 무작위 비교는 워크포워드에서 칸이 하나뿐이라 안 씀.',
           '5. **B 지금 룰 실제 날짜 다리**는 지수 · HY 를 거래일 달력에 맞춰 다시 계산(경로와 같은 함수 · 69단계와 같음).', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got'] if isinstance(t['got'], str) else round(t['got'], 6)} | {t['exp'] if isinstance(t['exp'], str) else round(t['exp'], 6)} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE72_sample.md' if SAMPLE else 'STAGE72_framework_check.md'), L_)
    if not SAMPLE:
        ck = lambda c: '|'.join(str(x) for x in c)
        _json.dump({'summary': [lA, lB, lC], 'C': {'boot': {f"{e}|{ck(c)}": v for (e, c), v in AGC.items()}, 'real': {ck(c): v for c, v in RSC.items()}, 'judge': {ck(c): v for c, v in JC.items()}, 'pass': [ck(c) for c in PASSC]}, 'A': {'boot': {f"{e}|{ck(c)}": v for (e, c), v in AGA.items()}, 'real': {ck(c): v for c, v in RSA.items()}, 'judge': {ck(c): v for c, v in JA.items()}},
                    'B': {'pick': PICK, 'boot': AGB, 'real': RSB, 'judge': JB}, 'test': TEST},
                   open(BASE_DIR / 'STAGE72_framework_check.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(lA)
    print(lB)
    print(lC)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print('끝', elapsed())
