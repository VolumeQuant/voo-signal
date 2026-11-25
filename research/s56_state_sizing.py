# -*- coding: utf-8 -*-
"""56단계. 비중을 시장 상태에 맞추기 — 0층 고정 현금 · 1층 상태별 그 뒤 수익 · 2층 자료가 말하는 비중(기간 나눠 검증) · 3층(통과 변수만) 세후 엔진. 측정만.
0층 · 3층 엔진 = 44 · 45 · 46단계 세후 엔진(run) 을 비중(0~1) 용으로 옮긴 run_w. w ∈ {0, 1} 이면 run 과 같은 값(시험).
사용: py -3.11 -B s56_state_sizing.py [--sample] [--workers N]"""
import sys
import math
import json as _json
from multiprocessing import Pool
from s44_depth_sell import *
from s24_lib import _read_csv

END = DS[-1]
W0S = [1.0, 0.9, 0.8, 0.7, 0.6]
WS2 = [0.7, 0.8, 0.9]
HZ = [(21, '1개월'), (63, '3개월'), (252, '12개월'), (756, '36개월')]
ERAS = [('1971~85', D(1971, 1, 1), D(1985, 12, 31)), ('1986~99', D(1986, 1, 1), D(1999, 12, 31)),
        ('2000~12', D(2000, 1, 1), D(2012, 12, 31)), ('2013~26', D(2013, 1, 1), D(2026, 12, 31))]
VARS = ['D', 'G', 'L', 'T', 'TD']
LAB = {'D': ['0~−5%', '−5~−10%', '−10~−20%', '−20~−35%', '−35% 이하'],
       'G': ['+10% 이상', '+3~+10%', '−3~+3%', '−3~−10%', '−10% 이하'],
       'L': ['+30% 이상', '+10~+30%', '±10%', '−10~−30%', '−30% 이하'],
       'T': ['공격', '방어']}
LAB['TD'] = [f"{a} × {b}" for a in LAB['T'] for b in LAB['D']]
VNAME = {'D': 'D 낙폭(고점 대비)', 'G': 'G 200일선 거리', 'L': 'L 장기 추세선 대비', 'T': 'T 8월 룰 상태', 'TD': 'T×D'}
SETS = {'가': ('^IXIC', '_IXIC.csv', 15, 5), '나': ('^NDX', '_NDX.csv', 10, 3), '다': ('^GSPC', '_GSPC_1950.csv', 15, 5)}
SIDE2 = 0.0005
RHO_MIN = 0.8
PASS_FR = 0.70


def bD(x):
    return 0 if x > -0.05 else (1 if x > -0.10 else (2 if x > -0.20 else (3 if x > -0.35 else 4)))


def bG(x):
    return 0 if x >= 0.10 else (1 if x >= 0.03 else (2 if x > -0.03 else (3 if x > -0.10 else 4)))


def bL(x):
    return 0 if x >= 0.30 else (1 if x >= 0.10 else (2 if x > -0.10 else (3 if x > -0.30 else 4)))


def stats(xs):
    n = len(xs)
    if n == 0:
        return None
    m = sum(xs) / n
    s = sorted(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return {'n': n, 'mean': m, 'med': q(s, .5), 'sd': sd, 'loss': sum(1 for x in xs if x < 0) / n, 'worst': s[0]}


def ranks(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a, b):
    if len(a) < 2:
        return None
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    va = sum((x - ma) ** 2 for x in ra)
    vb = sum((x - mb) ** 2 for x in rb)
    if va == 0 or vb == 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(ra, rb)) / math.sqrt(va * vb)


# ================================================================ 측정용 자료 (가)(나)(다)
_tm_d, _tm_v = fred_series('TB3MS')
_d3, _v3 = fred_series('DTB3')
RMAP = dict(zip(_tm_d, _tm_v))
RMAP.update(dict(zip(_d3, _v3)))


def load_set(key):
    name, fname, trn, tst = SETS[key]
    _, rows = _read_csv(DATA / fname)
    ds = [D.fromisoformat(r[0]) for r in rows]
    cl = [float(r[1]) for r in rows]
    k = bisect_right(ds, END)
    ds, cl = ds[:k], cl[:k]
    n = len(ds)
    rate = ffill_lookup(RMAP, ds, 0.0)
    ci = cumidx([0.0] + [rate[i - 1] / 100 / 252 for i in range(1, n)])
    pk, dd = 0.0, []
    for x in cl:
        pk = max(pk, x)
        dd.append(x / pk - 1)
    L200 = rolling_mean(cl, 200)
    g = [None if L200[i] is None else cl[i] / L200[i] - 1 for i in range(n)]
    sx = sy = sxx = sxy = 0.0
    lt = []
    for i in range(n):
        x = (ds[i] - ds[0]).days / 365.25
        y = math.log(cl[i])
        sx += x; sy += y; sxx += x * x; sxy += x * y
        m_ = i + 1
        if x < 15 or m_ < 3:
            lt.append(None)
            continue
        b = (m_ * sxy - sx * sy) / (m_ * sxx - sx * sx)
        a = (sy - b * sx) / m_
        lt.append(math.exp(y - (a + b * x)) - 1)
    ma = ma_states_arr(cl, 200, 15, 15)
    T = [None if L200[i] is None else (1 if ma[i] else 0) for i in range(n)]
    st = {'D': [bD(x) for x in dd], 'G': [None if x is None else bG(x) for x in g], 'L': [None if x is None else bL(x) for x in lt], 'T': T}
    st['TD'] = [None if T[i] is None else T[i] * 5 + st['D'][i] for i in range(n)]
    fwd = {h: [cl[i + h] / cl[i] - 1 if i + h < n else None for i in range(n)] for h, _ in HZ}
    ex3 = [None if fwd[63][i] is None else fwd[63][i] - (ci[i + 63] / ci[i] - 1) for i in range(n)]
    return {'key': key, 'name': name, 'ds': ds, 'c': cl, 'ci': ci, 'st': st, 'fwd': fwd, 'ex3': ex3, 'trn': trn, 'tst': tst, 'dd': dd, 'g': g, 'lt': lt}


def layer1(S):
    ds, n = S['ds'], len(S['ds'])
    out = {}
    for v in VARS:
        nb = len(LAB[v])
        rows = []
        for b in range(nb):
            idx = [i for i in range(n) if S['st'][v][i] == b]
            r = {'days': len(idx)}
            for h, _ in HZ:
                r[h] = stats([S['fwd'][h][i] for i in idx if S['fwd'][h][i] is not None])
            rows.append(r)
        allidx = [i for i in range(n) if S['st'][v][i] is not None]
        tot = {'days': len(allidx)}
        for h, _ in HZ:
            tot[h] = stats([S['fwd'][h][i] for i in allidx if S['fwd'][h][i] is not None])
        era = {}
        for en, a, b_ in ERAS:
            if ds[0] > a + dt.timedelta(days=200) and en == '1971~85' and S['key'] != '다' and S['key'] != '가':
                continue
            if ds[0] > b_:
                continue
            ms = []
            for b in range(nb):
                xs = [S['fwd'][252][i] for i in range(n) if a <= ds[i] <= b_ and S['st'][v][i] == b and S['fwd'][252][i] is not None]
                ms.append((sum(xs) / len(xs), len(xs)) if len(xs) >= 63 else (None, len(xs)))
            era[en] = ms
        full = [rows[b][252]['mean'] if rows[b][252] else None for b in range(nb)]
        match = {}
        for en, ms in era.items():
            bins = [b for b in range(nb) if ms[b][0] is not None and full[b] is not None]
            if len(bins) < (2 if v == 'T' else 3):
                match[en] = (None, False, False)
                continue
            rho = spearman([ms[b][0] for b in bins], [full[b] for b in bins])
            strict = ranks([ms[b][0] for b in bins]) == ranks([full[b] for b in bins])
            match[en] = (rho, rho is not None and rho >= RHO_MIN - 1e-12, strict)
        out[v] = {'rows': rows, 'tot': tot, 'era': era, 'match': match, 'n_eras': len(era),
                  'n_match': sum(1 for x in match.values() if x[1]), 'n_strict': sum(1 for x in match.values() if x[2])}
    return out


# ================================================================ 2층
def make_weights(S, v, i_lo, i_hi, W):
    nb = len(LAB[v])
    m_, v_, n_ = [None] * nb, [None] * nb, [0] * nb
    for b in range(nb):
        xs = [S['ex3'][i] for i in range(i_lo, i_hi + 1) if S['st'][v][i] == b and i + 63 <= i_hi and S['ex3'][i] is not None]
        n_[b] = len(xs)
        if len(xs) >= 2:
            mu = sum(xs) / len(xs)
            var = sum((x - mu) ** 2 for x in xs) / (len(xs) - 1)
            m_[b], v_[b] = mu, var
    raw = [None if m_[b] is None or not v_[b] else m_[b] / v_[b] for b in range(nb)]
    tot = sum(n_[b] for b in range(nb) if raw[b] is not None)

    def avg(c):
        return sum(n_[b] * min(1.0, max(0.0, c * raw[b])) for b in range(nb) if raw[b] is not None) / tot

    short = False
    if tot == 0 or avg(1e9) < W - 1e-9:
        c = 1e9
        short = True
    else:
        lo, hi = 0.0, 1.0
        while avg(hi) < W:
            hi *= 2
        for _ in range(100):
            mid = (lo + hi) / 2
            if avg(mid) < W:
                lo = mid
            else:
                hi = mid
        c = hi
    w = [W if raw[b] is None else min(1.0, max(0.0, c * raw[b])) for b in range(nb)]
    return w, {'m': m_, 'v': v_, 'n': n_, 'short': short}


def acc_run(S, wf, i0, i1):
    """매달 말 1씩 적립(시험 구간 안), t 종가에 정한 비중을 t+1 수익에 적용, 비중 바뀐 만큼 한쪽 0.05%. -> (최종, 낙폭(TWR))"""
    c, ci, ds = S['c'], S['ci'], S['ds']
    A, U, pk, mdd = 0.0, 1.0, 1.0, 0.0
    w = wf(i0)
    for t in range(i0 + 1, i1 + 1):
        r = w * (c[t] / c[t - 1] - 1) + (1 - w) * (ci[t] / ci[t - 1] - 1)
        A *= 1 + r
        U *= 1 + r
        w1 = wf(t)
        if w1 != w:
            f = 1 - SIDE2 * abs(w1 - w)
            A *= f
            U *= f
            w = w1
        pk = max(pk, U)
        mdd = min(mdd, U / pk - 1)
        if t == i1 or ds[t + 1].month != ds[t].month:
            A += 1.0
    return A, mdd


def layer2(S):
    ds, n = S['ds'], len(S['ds'])
    trn, tst = S['trn'], S['tst']
    out = {}
    for v in VARS:
        first = next(i for i in range(n) if S['st'][v][i] is not None)
        y0 = ds[first].year
        rows = []
        y = y0
        while True:
            ta, tb = D(y, 1, 1), D(y + trn - 1, 12, 31)
            ea, eb = D(y + trn, 1, 1), D(y + trn + tst - 1, 12, 31)
            i_lo, i_hi = bisect_left(ds, ta), bisect_right(ds, tb) - 1
            j0, j1 = bisect_left(ds, ea), min(n - 1, bisect_right(ds, eb) - 1)
            if j0 >= n or (ds[j1] - ds[j0]).days < 365:
                break
            for W in WS2:
                wt, info = make_weights(S, v, i_lo, i_hi, W)
                stv = S['st'][v]
                A, m = acc_run(S, lambda t: W if stv[t] is None else wt[stv[t]], j0, j1)
                A1, m1 = acc_run(S, lambda t: W, j0, j1)
                A2, m2 = acc_run(S, lambda t: 1.0 if S['st']['T'][t] is None else 1.0 - S['st']['T'][t], j0, j1)
                A3, m3 = acc_run(S, lambda t: 1.0, j0, j1)
                rows.append({'W': W, 'train': f"{ds[i_lo].year}~{ds[i_hi].year}", 'test': f"{ds[j0]}~{ds[j1]}", 'tlab': f"{ds[j0].year}~{ds[j1].year % 100:02d}",
                             'w': wt, 'info': info, 'final': A, 'f1': A1, 'f2': A2, 'f3': A3, 'v1': A / A1 - 1, 'v2': A / A2 - 1, 'mdd': m, 'mdd1': m1, 'mdd2': m2, 'mdd3': m3})
            y += tst
        summ = {}
        for W in WS2:
            rs = [r for r in rows if r['W'] == W]
            mw = [sum(r['w'][b] for r in rs) / len(rs) for b in range(len(LAB[v]))]
            rho = [spearman(r['w'], mw) for r in rs]
            same = sum(1 for x in rho if x is not None and x >= RHO_MIN - 1e-12)
            summ[W] = {'n': len(rs), 'win1': sum(1 for r in rs if r['v1'] > 0), 'win2': sum(1 for r in rs if r['v2'] > 0),
                       'avg1': sum(r['v1'] for r in rs) / len(rs), 'avg2': sum(r['v2'] for r in rs) / len(rs), 'mw': mw, 'rho': rho, 'same': same,
                       'shape_ok': same >= PASS_FR * len(rs) - 1e-9, 'short': sum(1 for r in rs if r['info']['short'])}
            s_ = summ[W]
            s_['pass'] = s_['win1'] >= PASS_FR * s_['n'] - 1e-9 and s_['avg1'] > 0 and s_['shape_ok']
        out[v] = {'rows': rows, 'summ': summ}
    return out


# ================================================================ 0층 · 3층 엔진: 비중용 세후 run (44 · 45 · 46단계 run 을 비중으로)
def run_w(P, CA, wt, YR, MAY, sched, t0, t1, evals=(), dd_end=None):
    """ISA(0) · 해외(1) 두 계좌, 각 주식 V · 원가 B · 현금 C. wt[t] = t 종가 뒤 목표 주식 비중(이미 하루 늦춘 값).
    비중이 바뀐 날: 두 계좌 모두 목표로 사고팖. 적립일: 적립금을 목표 쪽으로 먼저 넣고(주식 몫은 비용 없이 · run 과 같음), 그래도 어긋나면 사고팖.
    해외 매도 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말 납부. 평가 = run 과 같은 세후."""
    V, B, C = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = paid = 0.0
    ev = {}
    evs = set(evals)
    peak = pp_ = pf = 0.0
    mdd = 0.0
    dde = dd_end if dd_end is not None else -1
    ntr = 0

    def reb(j, w, y):
        nonlocal ntr
        tgt = w * (V[j] + C[j])
        if V[j] > tgt + 1e-6:
            x = V[j] - tgt
            f = x / V[j]
            pr = x * (1 - SIDE)
            if j == 1:
                gains[y] = gains.get(y, 0.0) + pr - B[j] * f
            B[j] *= 1 - f
            V[j] -= x
            C[j] += pr
            ntr += 1
        elif V[j] < tgt - 1e-6 and C[j] > 1e-6:
            x = min(C[j], tgt - V[j])
            C[j] -= x
            V[j] += x * (1 - SIDE)
            B[j] += x * (1 - SIDE)
            ntr += 1

    for t in range(t0, t1 + 1):
        w1 = wt[t]
        y = YR[t]
        if t > t0:
            r1, rc = P[t] / P[t - 1], CA[t] / CA[t - 1]
            V[0] *= r1; V[1] *= r1; C[0] *= rc; C[1] *= rc
            if w1 != wt[t - 1]:
                reb(0, w1, y)
                reb(1, w1, y)
        a = sched.get(t)
        if a:
            room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for j, x in ((0, room), (1, a - room)):
                if x:
                    s_ = min(x, max(0.0, w1 * (V[j] + C[j] + x) - V[j]))
                    V[j] += s_; B[j] += s_; C[j] += x - s_
            reb(0, w1, y)
            reb(1, w1, y)
            pf += a
        if t in MAY and t > t0:
            g = gains.pop(y - 1, None)
            if g is not None and g > DEDUCT:
                T_ = (g - DEDUCT) * TAX_RATE
                paid += T_
                pf -= T_
                if C[1] >= T_:
                    C[1] -= T_
                else:
                    rem = T_ - C[1]
                    C[1] = 0.0
                    if V[1] > 0:
                        f = max(0.0, 1 - rem / V[1])
                        V[1] *= f; B[1] *= f
        if t <= dde:
            tot = V[0] + V[1] + C[0] + C[1]
            ref = peak + (pf - pp_)
            if tot >= ref:
                peak, pp_ = tot, pf
            else:
                mdd = min(mdd, tot / ref - 1)
        if t in evs:
            tot = V[0] + V[1] + C[0] + C[1]
            gl = dict(gains)
            gl[y] = gl.get(y, 0.0) + (V[1] - B[1])
            owed = sum(max(0.0, x - DEDUCT) * TAX_RATE for x in gl.values())
            ti = isa_tax(V[0] + C[0] - prin_i)
            ev[t] = (tot - owed - ti, paid + owed + ti)
    return {'ev': ev, 'mdd': mdd, 'ntr': ntr}


# ================================================================ 부트스트랩 (0층 · 3층)
def boot56(arg):
    pid, rules = arg
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    e33 = EVB[2033]
    n = e33 + 2
    adj, close, hy, rt = adj[:n], close[:n], hy[:n], rt[:n]
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    sc_ = sched_for(1.0, BM, K0)
    hs = path_signals(close, hy)
    out = {}
    r0 = run(c1, c1, ci, hs, YRB, MAYB, sc_, 0.0, K0, e33, evals=[e33], dd_end=e33)
    out['run'] = (r0['ev'][e33][0], r0['mdd'], 0)
    for w in W0S:
        r = run_w(c1, ci, [w * h for h in hs], YRB, MAYB, sc_, K0, e33, evals=[e33], dd_end=e33)
        out[f"F{int(w*100)}"] = (r['ev'][e33][0], r['mdd'], r['ntr'])
    return pid, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    j44 = _json.load(open(BASE_DIR / 'STAGE44_depth_sell.json', encoding='utf-8'))
    # ---------------------------------------------------------------- 0층 실제 자료
    L0 = {}
    for w in W0S:
        wt = [w * x for x in EXP]
        eq, tr = simulate(DS, C1H, wt, COST, CASH_D)
        m = metrics(DS, eq)
        di_ = {d: i for i, d in enumerate(DS)}
        sells, pk_ = [], 0.0
        sell_ix = {di_[d] for d, a_, b_, p_ in tr if b_ == 0}
        for i, v_ in enumerate(eq):
            pk_ = max(pk_, v_)
            if i in sell_ix:
                sells.append((i, v_ / pk_ - 1))
        WS = WINS[::20] if SAMPLE else WINS
        ends = [win_end(eq, wd) for wd in WS]
        L0[w] = {'final': eq[-1] * LUMP_, 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['cagr'] / abs(m['mdd']),
                 'sell_avg': sum(x for _, x in sells) / len(sells), 'sell_worst': min(x for _, x in sells), 'nsell': len(sells),
                 'worst_sell_date': str(DS[min(sells, key=lambda s: s[1])[0]]), 'dca_worst': min(ends), 'dca_p50': q(ends, .5),
                 'dca_worst_start': WS[min(range(len(ends)), key=lambda i: ends[i])]['start']}
    if j44:
        TEST.append({'what': '0층 100% 거치식 최종 = 44단계 S0×B0 1배(억)', 'got': L0[1.0]['final'] / 1e8, 'exp': j44['lump'][f"{REF}|1"]['final'] / 1e8, 'tol': 0.01})
        if not SAMPLE:
            TEST.append({'what': '0층 100% 7년 적립 최악 = 44단계(억)', 'got': L0[1.0]['dca_worst'] / 1e8, 'exp': j44['dca'][f"{REF}|1"]['worst'] / 1e8, 'tol': 0.01})
    print('0층 실제 완료', elapsed())
    # ---------------------------------------------------------------- 1층 · 2층
    SD = {k: load_set(k) for k in SETS}
    L1 = {k: layer1(S) for k, S in SD.items()}
    print('1층 완료', elapsed())
    L2 = {k: layer2(S) for k, S in SD.items()}
    print('2층 완료', elapsed())
    TEST.append({'what': '2층 시험: 비중표 평균(학습 날 수 가중) = W (가 · D · 첫 구간 · W 80%)', 'got': (lambda r: sum(n_ * w_ for n_, w_ in zip(r['info']['n'], r['w'])) / sum(r['info']['n']))(next(r for r in L2['가']['D']['rows'] if r['W'] == 0.8 and not r['info']['short'] and all(n_ >= 2 for n_ in r['info']['n']))), 'exp': 0.8, 'tol': 1e-6})
    # ---------------------------------------------------------------- 0층 부트스트랩
    blocks()
    args = [(i, None) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot56, args, chunksize=8))
    else:
        BR = dict(boot56(a) for a in args)
    print('부트스트랩', NB, elapsed())
    PRIN40 = LUMP0 + sum(contrib_amounts(1.0, range(84)))
    BT = {}
    for key in BR[0]:
        xs = [BR[i][key] for i in range(NB)]
        v = [x_[0] for x_ in xs]
        BT[key] = {'succ': sum(1 for x_ in v if x_ >= NEED35) / NB, 'below': sum(1 for x_ in v if x_ < PRIN40) / NB, 'p50': q(v, .5), 'mdd50': q([x_[1] for x_ in xs], .5), 'ntr': sum(x_[2] for x_ in xs) / NB}
    TEST.append({'what': '0층 F100(run_w) 경로별 세후 = run(8월 룰) 최대 차(원)', 'got': max(abs(BR[i]['F100'][0] - BR[i]['run'][0]) for i in range(NB)), 'exp': 0.0, 'tol': 1.0})
    if j44 and not SAMPLE:
        for f in ('succ', 'below'):
            TEST.append({'what': f"0층 F100 {f} = 44단계 S0×B0 1배", 'got': BT['F100'][f], 'exp': j44['boot'][f"{REF}|1"][f]})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    # ---------------------------------------------------------------- 판정
    cons = {v: [k for k in ('가', '다') if L1[k][v]['n_match'] >= 3] for v in VARS}
    l1_ok = [v for v in VARS if v != 'TD' and cons[v]]
    p2 = {(v, W): all(L2[k][v]['summ'][W]['pass'] for k in ('가', '다')) for v in VARS for W in WS2}
    l2_ok = [f"{v} W{int(W*100)}" for (v, W), ok in p2.items() if ok]
    if not l1_ok or not l2_ok:
        JLINE = (f"상태에 따라 비중을 바꿔서 얻을 것이 없음 — 분할·비중 조절 계열 종결 (1층 같은 순서 변수: {' · '.join(l1_ok) or '없음'} · 2층 통과: {' · '.join(l2_ok) or '없음'})")
    else:
        JLINE = f"3층으로 — 1층 {' · '.join(l1_ok)} · 2층 통과 {' · '.join(l2_ok)}"
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    L = ['# 56단계. 비중을 시장 상태에 맞추기', '', f"**판정: {JLINE}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {END} · 부트스트랩 {NB}경로 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 0층. 현금을 그냥 들고만 있으면 (8월 룰 + 공격 때 주식 비중 고정 · 나머지 발행어음)', '',
         '| 평소 현금 비중 | 매도 시점 계좌 낙폭 평균 · 최악(첫 타격) | 최대 낙폭 | 연 수익률 | Calmar | 도달 | 원금손실 | 7년 적립 최악 · 중앙 | 경로당 매매(사고팖) |', '|---|---|---|---|---|---|---|---|---|']
    for w in W0S:
        a, b_ = L0[w], BT[f"F{int(w*100)}"]
        L.append(f"| {int(round((1-w)*100))}% | {sp_(a['sell_avg'])} · {sp_(a['sell_worst'])} ({a['worst_sell_date']}) | {pc_(a['mdd'])} | {pc_(a['cagr'])} | {a['calmar']:.2f} | **{pc_(b_['succ'])}** | {pc_(b_['below'])} | {a['dca_worst']/1e8:.2f}억 · {a['dca_p50']/1e8:.2f}억 | {b_['ntr']:.0f} |")
    d_hit = (L0[0.6]['sell_worst'] - L0[1.0]['sell_worst']) / 4
    d_avg = (L0[0.6]['sell_avg'] - L0[1.0]['sell_avg']) / 4
    d_succ = (BT['F60']['succ'] - BT['F100']['succ']) / 4
    d_bel = (BT['F60']['below'] - BT['F100']['below']) / 4
    L += ['', f"**한 줄**: 현금을 10%p 늘릴 때마다 첫 타격(최악)은 {abs(d_hit)*100:.1f}%p · 평균 {abs(d_avg)*100:.1f}%p 줄고, 도달 확률은 {d_succ*100:+.1f}%p, 원금손실 확률은 {d_bel*100:+.1f}%p 변한다 (0 → 40% 다섯 칸 평균 기울기).", '',
          '- 매도 시점 낙폭 = 1999-04~ 실제 자료 1억 거치식에서 8월 룰 매도(HY 포함 · 모두) 체결일 계좌 값 ÷ 그때까지 최고 − 1. 최대 낙폭 · 연 수익률 · Calmar 도 같은 거치식. 도달 · 원금손실 = 세후 부트스트랩(9.58억 · 1000경로). 7년 적립 = 39단계 창.', '']
    for k, S in SD.items():
        L += [f"## 1층 ({k}) {S['name']} {S['ds'][0]} ~ {S['ds'][-1]} — 상태별 그 뒤 수익 (가격만 · 겹치는 날 그대로)", '',
              '칸 = 평균 / 중앙 / 표준편차 / 손실 확률 / 최악', '']
        for v in VARS:
            r1 = L1[k][v]
            L += [f"**{VNAME[v]}**", '', '| 구간 | 날 수 | 1개월 뒤 | 3개월 뒤 | 12개월 뒤 | 36개월 뒤 |', '|---|---|---|---|---|---|']
            cell = lambda s: '—' if s is None else f"{s['mean']*100:+.1f} / {s['med']*100:+.1f} / {s['sd']*100:.1f} / {s['loss']*100:.0f}% / {s['worst']*100:+.0f}"
            for b, lab in enumerate(LAB[v]):
                rr_ = r1['rows'][b]
                L.append(f"| {lab} | {rr_['days']:,} | " + ' | '.join(cell(rr_[h]) for h, _ in HZ) + ' |')
            L.append(f"| **전체** | {r1['tot']['days']:,} | " + ' | '.join(cell(r1['tot'][h]) for h, _ in HZ) + ' |')
            L += ['', f"시대별 12개월 뒤 평균(날 수) · 순서 맞음 = 그 시대 구간 순서와 전 기간 순서의 순위상관 ≥ {RHO_MIN}:", '',
                  '| 구간 | ' + ' | '.join(r1['era']) + ' |', '|---|' + '---|' * len(r1['era'])]
            for b, lab in enumerate(LAB[v]):
                L.append(f"| {lab} | " + ' | '.join('—' if ms[b][0] is None else f"{ms[b][0]*100:+.1f}% ({ms[b][1]:,})" for ms in r1['era'].values()) + ' |')
            L.append('| **순서 맞음 (순위상관 · 완전 같은 순서)** | ' + ' | '.join(('판단 불가' if x[0] is None else f"{'O' if x[1] else 'X'} ({x[0]:+.2f} · {'같음' if x[2] else '다름'})") for x in r1['match'].values()) + ' |')
            L += ['', f"→ {r1['n_eras']}개 시대 중 {r1['n_match']}개 순서 맞음(완전 같은 순서 {r1['n_strict']}개)", '']
    L += ['## 2층. 자료가 말하는 비중 — 비중 ∝ 3개월 초과수익 평균 ÷ 분산 · 0~100% · 평균 W', '',
          '### 요약 (변수 × W · 시험 구간 수 · ① 같은 평균 비중 W 고정을 이긴 구간 · ② 8월 룰(0/100)을 이긴 구간 · 평균 차이 · 비중표 모양 같은 구간)', '',
          '| 자료 | 변수 | W | 구간 | ① 이김 | ① 평균 차 | ② 이김 | ② 평균 차 | 모양 같음 | 통과 |', '|---|---|---|---|---|---|---|---|---|---|']
    for k in SETS:
        for v in VARS:
            for W in WS2:
                s_ = L2[k][v]['summ'][W]
                L.append(f"| ({k}) | {v} | {int(W*100)}% | {s_['n']} | {s_['win1']} | {s_['avg1']*100:+.1f}% | {s_['win2']} | {s_['avg2']*100:+.1f}% | {s_['same']}/{s_['n']} | {'O' if s_['pass'] else 'X'} |")
    L += ['', '통과 = 그 자료에서 ① 이긴 구간 70% 이상 · ① 평균 차 > 0 · 모양 같은 구간 70% 이상. 3층으로 가는 것은 (가) · (다) 모두 통과한 (변수, W): ' + (' · '.join(l2_ok) or '**없음**'), '',
          '### 비중표 모양 (변수별 · W 80% · 구간마다 만들어진 비중표의 평균과 그 구간 표의 순위상관)', '']
    for k in SETS:
        for v in VARS:
            s_ = L2[k][v]['summ'][0.8]
            L.append(f"- ({k}) {v} | 평균 비중표 " + ' / '.join(f"{lab}: {w*100:.0f}%" for lab, w in zip(LAB[v], s_['mw'])) +
                     f" | 구간별 순위상관 " + ' '.join('—' if x is None else f"{x:+.1f}" for x in s_['rho']))
    L += ['', '### 구간별 (모든 변수 · W)', '', '| 자료 | 구간(시험) | 변수 | W | 만들어진 비중표 | 다음 구간 최종금액 ① 대비 | ② 대비 | 낙폭 (①·②·③) |', '|---|---|---|---|---|---|---|---|']
    for k in SETS:
        for v in VARS:
            for r in L2[k][v]['rows']:
                L.append(f"| ({k}) | {r['tlab']} | {v} | {int(r['W']*100)}% | " + ' / '.join(f"{w*100:.0f}" for w in r['w']) + (' (모자람)' if r['info']['short'] else '') +
                         f" | {r['v1']*100:+.1f}% | {r['v2']*100:+.1f}% | {r['mdd']*100:.0f}% ({r['mdd1']*100:.0f} · {r['mdd2']*100:.0f} · {r['mdd3']*100:.0f}) |")
    L += ['', '비중표 칸 순서 = 1층 구간 순서(D: 0~−5 → −35 이하 · G: +10 이상 → −10 이하 · L: +30 이상 → −30 이하 · T: 공격 / 방어 · T×D: 공격 × D 5칸 → 방어 × D 5칸).', '']
    L += ['## 제가 정한 것', '',
          '1. **0층 엔진**: 45 · 46단계 세후 run 을 비중용(run_w)으로 옮김 — 비중이 바뀐 날(8월 룰 매도 · 매수) 목표로 사고팔고, 매달 적립일에 적립금을 목표 쪽으로 먼저 넣고 그래도 어긋나면 사고팖(주식이 오른 만큼 파는 몫은 해외 계좌 22% 과세). 100% 칸이 8월 룰 run 과 경로마다 같은 값(시험).',
          '2. **0층 실제 자료**(매도 시점 낙폭 · 최대 낙폭 · 연 수익률 · 7년 적립): QQQ 1배 · 발행어음 · 왕복 0.1% · 세전, 날마다 비중 유지(39 · 44단계 simulate 그대로 · 신호 바뀔 때만 비용), 7년 적립 = 39단계 창(win_end).',
          '3. **1층**: 가격만(배당 없음), 그날까지 자료로 상태(D 고점 = 자료 시작부터 최고 · G = SMA200 · L = 자료 시작부터 그날까지 로그 가격 ~ 시간 직선, 15년 차기 전엔 없음 · T = 200일선 15/15). 그 뒤 h 거래일(21 · 63 · 252 · 756) 수익, 날마다 겹치게 셈.',
          f"4. **\"같은 순서\"**: 그 시대 12개월 뒤 평균의 구간 순서와 그 자료 전 기간 순서의 순위상관(Spearman) ≥ {RHO_MIN}(5칸이면 이웃 한 쌍 뒤바뀜까지 허용). 시대 안 날 수 63일 미만 구간은 빼고, 남은 구간이 3개(T 는 2개) 미만이면 판단 불가 = 안 맞음. 완전히 같은 순서 수도 같이 적음. 1층 판정은 (가) 또는 (다)에서 4개 시대 중 3개 이상 맞으면 그 변수는 '같은 순서 있음'(T×D 는 표만).",
          '5. **2층 비중**: 학습 구간 날 중 3개월 뒤가 학습 구간 안에 있는 날만, 초과수익 = 3개월 가격 수익 − 같은 기간 현금(DTB3 · 1954 전 TB3MS) 수익, 분산 = 그 초과수익의 표본분산. 비례 상수는 학습 날 수 가중 평균 비중 = W 가 되게 이분법. 양수 구간을 다 100% 로 해도 W 에 못 미치면 그대로 둠("모자람" 표시). 학습에 없던 구간 · 상태 없는 날 = W.',
          '6. **2층 시험**: 다음 구간 매달 말 1씩 적립, t 종가 상태 → t+1 수익에 비중 적용(날마다 비중 유지), 비중 바뀐 만큼 한쪽 0.05%. ② 8월 룰 = 200일선 15/15 (HY 없음). 낙폭 = 시험 구간 시간가중 지수의 최대 낙폭. 시험 구간이 1년 미만이면 뺌(마지막 2026 조각).',
          f"7. **모양 같음**: 그 구간 비중표와 모든 구간 비중표 평균의 순위상관 ≥ {RHO_MIN}. 모든 칸이 같은 표는 0 으로 셈. 통과 = ① 이긴 구간 70% 이상 · 평균 차 > 0 · 모양 같은 구간 70% 이상, (가) · (다) 둘 다, W 마다 따로.",
          '', '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE56_sample.md' if SAMPLE else 'STAGE56_state_sizing.md')
    write_md(OUT, L)
    if not SAMPLE:
        l1j = {k: {v: {'rows': [{'days': r['days'], **{str(h): r[h] for h, _ in HZ}} for r in L1[k][v]['rows']], 'era': L1[k][v]['era'], 'match': L1[k][v]['match'],
                       'n_match': L1[k][v]['n_match']} for v in VARS} for k in SETS}
        l2j = {k: {v: {'summ': {str(W): s for W, s in L2[k][v]['summ'].items()}, 'rows': L2[k][v]['rows']} for v in VARS} for k in SETS}
        _json.dump({'judge_line': JLINE, 'l1_ok': l1_ok, 'l2_ok': l2_ok, 'layer0': {str(w): {**L0[w], **BT[f"F{int(w*100)}"]} for w in W0S}, 'layer1': l1j, 'layer2': l2j, 'test': TEST},
                   open(BASE_DIR / 'STAGE56_state_sizing.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JLINE)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
