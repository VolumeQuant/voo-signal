# -*- coding: utf-8 -*-
"""68단계. 멀티팩터 투표로 지수 타이밍 재기 — 측정만 · 룰 숫자 · 봇 변경 없음.
축 5개: 가격(지금 200일선 다리) · 신용(지금 HY 다리) · 경기(필라델피아 연준 제조업지수[ISM 대체] · OECD 선행지수 전년비 · 삼의 법칙)
        · 물가(근원 CPI 전년비 · 3개월 연율 > 전년비) · 금리(정책금리 m개월 전보다 높음 · 10년-3개월 금리차 역전 뒤 복귀 m개월 안).
자료 시점: 월간 지표 = ALFRED 빈티지(발표일 · 그때 알려진 값) → 발표일 다음 거래일부터. ALFRED 빈티지가 없는 앞 기간은 가장 이른 빈티지의 값(수정치) + 발표일 추정(표시).
0단계: 지표마다 거친 격자 3칸의 단독 신호 품질(큰 하락 3번 · 헛경보 · 켜진 비율) → 고원 가운데 값 고정(없으면 '신호 약함' → 투표에서 뺌).
투표: A 축별 1표 · B 가격 · 신용 2표 · C 지표별 1표 · D 지금 룰 AND (경기 · 물가 · 금리 중 1개 이상). 해제 n = 5 · 10 · 20 (D 는 지금 룰 해제).
엔진 = eng_defaults.eng_d(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2) · 세후 부트스트랩 블록 252 · 1,000경로 · 61단계 E0 ~ E4 풀 · 같은 시드.
부트스트랩 경로의 가격 · 신용 다리는 경로 위에서 다시 계산, 거시 축은 블록의 원래 날짜 상태를 그대로 따라감.
사용: py -3.11 -B s68_multifactor_vote.py [--sample] [--workers N] [--eda]"""
import sys
import csv
import math
import random
import json as _json
import datetime as dt
from bisect import bisect_right
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_states_arr
from s34_lib import CUR7, HYLAG, cal

D68 = DATA / 's68'
EK = ['E0', 'E1', 'E2', 'E3', 'E4']
STALE = 200                                         # 월간 지표: 마지막 관측월이 이보다 오래되면(일) 자료 없음으로 봄


def add_months(d, m):
    y, mo = divmod(d.year * 12 + d.month - 1 + m, 12)
    return D(y, mo + 1, min(d.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo]))


def pd_(s):
    return D(int(s[:4]), int(s[5:7]), int(s[8:10]))


# ================================================================ 자료 읽기
def load_alfred(s):
    V = {}
    with open(D68 / f'alfred_{s}.csv', encoding='utf-8') as f:
        next(f)
        for ln in f:
            o, v, x = ln.strip().split(',')
            V.setdefault(v, []).append((pd_(o), float(x)))
    return {pd_(v): sorted(h) for v, h in V.items()}


def load_fred(s):
    out = []
    with open(D68 / f'fred_{s}.csv', encoding='utf-8') as f:
        next(f)
        for ln in f:
            d_, x = ln.strip().split(',')
            if x not in ('', '.'):
                out.append((pd_(d_), float(x)))
    return out


def monthly_events(s, fn, pre_lag):
    """[(발표일, 관측월, 값, 수정치 여부)] — ALFRED 빈티지마다 그때 알려진 이력으로 fn 계산. 첫 빈티지 전은 첫 빈티지 이력 + 발표일 추정(관측월 1일 + pre_lag 일)."""
    A = load_alfred(s)
    vs = sorted(A)
    ev = []
    h0 = A[vs[0]]
    for i in range(len(h0)):
        rel = h0[i][0] + dt.timedelta(days=pre_lag)
        if rel >= vs[0]:
            break
        x = fn(h0[:i + 1])
        if x is not None:
            ev.append((rel, h0[i][0], x, True))
    for v in vs:
        x = fn(A[v])
        if x is not None:
            ev.append((v, A[v][-1][0], x, False))
    return ev


def f_last(h):
    return h[-1][1]


def f_yoy(h):
    if len(h) < 13 or h[-13][0] != add_months(h[-1][0], -12):
        return None
    return (h[-1][1] / h[-13][1] - 1) * 100


def f_ann3(h):
    if len(h) < 13:
        return None
    return ((h[-1][1] / h[-4][1]) ** 4 - 1) * 100


def f_accel(h):
    a, y = f_ann3(h), f_yoy(h)
    return None if a is None or y is None else a - y        # > 0 이면 빨간불(문턱 없음)


def f_sahm(h):
    if len(h) < 16:
        return None
    u = [x for _, x in h]
    a3 = [sum(u[i - 2:i + 1]) / 3 for i in range(2, len(u))]
    return a3[-1] - min(a3[-13:-1])


def daily_from_events(ev):
    """DS 날마다 (값, 수정치 여부) — 발표일 다음 거래일부터. 관측월이 STALE 일보다 오래되면 None."""
    eff = []
    for rel, om, x, rv in ev:
        k = bisect_right(DS, rel)                       # 발표일보다 뒤인 첫 거래일
        if k < N:
            eff.append((k, om, x, rv))
    eff.sort(key=lambda z: z[0])
    out, j, cur = [None] * N, 0, None
    for t in range(N):
        while j < len(eff) and eff[j][0] <= t:
            cur = eff[j]
            j += 1
        if cur is not None and (DS[t] - cur[1]).days <= STALE:
            out[t] = (cur[2], cur[3])
    return out


def daily_lag1(series):
    """일간 자료: 그날 값은 다음 거래일부터 씀(DS[t] 보다 앞선 마지막 관측)."""
    ds_ = [d for d, _ in series]
    out = [None] * N
    for t in range(N):
        k = bisect_right(ds_, DS[t] - dt.timedelta(days=1))
        if k > 0:
            out[t] = series[k - 1]
    return out


# ================================================================ 지표
def build_indicators():
    ph = daily_from_events(monthly_events('GACDFSA066MSFRBPHI', f_last, 17))
    cli = daily_from_events(monthly_events('USALOLITOAASTSAM', f_yoy, 45))
    sahm = daily_from_events(monthly_events('UNRATE', f_sahm, 34))
    core = daily_from_events(monthly_events('CPILFESL', f_yoy, 45))
    acc = daily_from_events(monthly_events('CPILFESL', f_accel, 45))
    tgt = load_fred('DFEDTAR') + load_fred('DFEDTARU')
    tl = daily_lag1(tgt)
    td = [d for d, _ in tgt]

    def tgt_at(d):
        k = bisect_right(td, d)
        return tgt[k - 1][1] if k > 0 else None
    sp = load_fred('T10Y3M')
    unv = [sp[i][0] for i in range(1, len(sp)) if sp[i][1] > 0 and sp[i - 1][1] < 0]     # 역전(<0) 다음 0 위로 돌아온 날
    unv_eff = []
    for d in unv:                                    # 다음 거래일부터(자료 시작 전 날짜는 그 다음 날)
        k = bisect_right(DS, d)
        if k == 0:
            unv_eff.append(d + dt.timedelta(days=1))
        elif k < N:
            unv_eff.append(DS[k])

    def mk_m(arr, red):
        return lambda th: [None if a is None else red(a[0], th) for a in arr]

    def hike(m):
        out = [None] * N
        for t in range(N):
            if tl[t] is None:
                continue
            p = tgt_at(add_months(DS[t], -m) - dt.timedelta(days=1))
            out[t] = None if p is None else tl[t][1] > p + 1e-9
        return out

    def curve(m):
        out = [None] * N
        for t in range(N):
            k = bisect_right(unv_eff, DS[t])
            out[t] = k > 0 and DS[t] < add_months(unv_eff[k - 1], m)
        return out
    rev = {'pmi': [a[1] if a else None for a in ph], 'cli': [a[1] if a else None for a in cli], 'sahm': [a[1] if a else None for a in sahm],
           'core': [a[1] if a else None for a in core], 'accel': [a[1] if a else None for a in acc]}
    IND = {
        'pmi': dict(ax='경기', name='㉠ 제조업지수 < 문턱 (ISM 대신 필라델피아 연준 · 대체)', grid=[-8, 0, 8], fn=mk_m(ph, lambda v, th: v < th), raw=ph, unit=''),
        'cli': dict(ax='경기', name='㉡ OECD 선행지수(미국) 전년비 < 문턱', grid=[-1, 0, 1], fn=mk_m(cli, lambda v, th: v < th), raw=cli, unit='%'),
        'sahm': dict(ax='경기', name='㉢ 삼의 법칙(실업률 3개월 평균 − 직전 12개월 최저) ≥ 문턱', grid=[0.3, 0.5, 0.7], fn=mk_m(sahm, lambda v, th: v >= th - 1e-9), raw=sahm, unit='%p'),
        'core': dict(ax='물가', name='㉠ 근원 CPI 전년비 ≥ 문턱', grid=[2.5, 3.0, 3.5], fn=mk_m(core, lambda v, th: v >= th), raw=core, unit='%'),
        'accel': dict(ax='물가', name='㉡ 근원 CPI 3개월 연율 > 전년비 (문턱 없음)', grid=[None], fn=mk_m(acc, lambda v, th: v > 0), raw=acc, unit=''),
        'hike': dict(ax='금리', name='㉠ 정책금리 > m개월 전 (인상 국면)', grid=[6, 12, 18], fn=hike, raw=None, unit='개월'),
        'curve': dict(ax='금리', name='㉡ 10년-3개월 금리차 역전 뒤 0 위 복귀 m개월 안', grid=[6, 12, 18], fn=curve, raw=None, unit='개월'),
    }
    return IND, rev, unv


# ================================================================ 실제 날짜: 가격 · 신용 다리 · 나스닥100
CQ = cal('QQQ')
MA_R0 = CQ.ma(CUR7['S'], CUR7['B'], 200)
HY_R0 = CQ.hy(CUR7['win'], CUR7['margin'], CUR7['lag'], CUR7['ne'], CUR7['nx'])
MA_R = [bool(ii >= 0 and MA_R0[ii]) for ii in CQ.ii]
HY_R = [bool(hi >= 0 and HY_R0[hi]) for hi in CQ.hi]
EXP_R = CQ.exp(CUR7)
NDX = R['QQQ'].close
PEAKM = [(2000, 3), (2007, 10), (2021, 11)]
PEAKS = []
for y_, m_ in PEAKM:
    ks = [k for k in range(N) if DS[k].year == y_ and DS[k].month == m_]
    PEAKS.append(max(ks, key=lambda k: NDX[k]))
CRASH = [(D(2000, 3, 1), D(2002, 10, 31)), (D(2007, 10, 1), D(2009, 3, 31)), (D(2021, 11, 1), D(2022, 10, 31))]


def spells(st):
    """켜진 구간 [(시작, 끝)] — None 은 꺼짐으로."""
    out, s0 = [], None
    for t, v in enumerate(st):
        if v and s0 is None:
            s0 = t
        elif not v and s0 is not None:
            out.append((s0, t - 1))
            s0 = None
    if s0 is not None:
        out.append((s0, len(st) - 1))
    return out


def quality(st):
    """단독 신호 품질: 켜진 비율(자료 있는 날 중) · 켜짐 횟수 · 헛경보(켜진 뒤 252거래일 안에 나스닥100 −15% 안 빠짐) · 큰 하락 3번 고점 대비 켜진 시점(개월)."""
    av = [t for t in range(N) if st[t] is not None]
    on = sum(1 for t in av if st[t]) / len(av) if av else 0.0
    sp = spells(st)
    fa = 0
    for s0, _ in sp:
        lo = max(0, s0 - 252)
        pk, worst = max(NDX[lo:s0 + 1]), 0.0
        for t in range(s0 + 1, min(N, s0 + 253)):
            pk = max(pk, NDX[t])
            worst = min(worst, NDX[t] / pk - 1)
        if worst > -0.15 and s0 + 252 < N:
            fa += 1
    tm, caught = [], 0
    for p in PEAKS:                                  # 시점 = 고점 −6개월 ~ +12개월과 겹치는 첫 켜짐 구간의 시작(더 앞에서 시작했으면 음수가 큼)
        a, b = bisect_right(DS, add_months(DS[p], -6)) - 1, bisect_right(DS, add_months(DS[p], 12)) - 1
        c3 = bisect_right(DS, add_months(DS[p], 3)) - 1
        f = next(((s0, s1) for s0, s1 in sp if s1 >= a and s0 <= b), None)
        tm.append(None if f is None else (DS[f[0]] - DS[p]).days / 30.44)
        caught += any(st[t] for t in range(max(a, 0), c3 + 1))      # 잡음 = 고점 −6개월 ~ +3개월 안에 하루라도 켜짐
    return {'on': on, 'n': len(sp), 'fa': fa, 'tm': tm, 'caught': caught}


def pick(rows, grid):
    """고원 가운데: 이웃 칸과 비슷(잡은 큰 하락 수 같음 · 헛경보 차 ≤ max(2, 30%) · 켜진 비율 차 ≤ 10%p)한 쌍이 하나라도 있으면 가운데 칸. 가운데 칸이 큰 하락을 하나도 못 잡으면 신호 약함."""
    if len(grid) == 1:
        return grid[0], '문턱 없음 — 격자 없이 그대로 씀'

    def sim(a, b):
        ra, rb = rows[a], rows[b]
        return ra['caught'] == rb['caught'] and abs(ra['fa'] - rb['fa']) <= max(2, 0.3 * max(ra['fa'], rb['fa'])) and abs(ra['on'] - rb['on']) <= 0.10 + 1e-12
    pairs = [sim(grid[0], grid[1]), sim(grid[1], grid[2])]
    if not any(pairs):
        return None, '고원 없음(이웃 칸끼리 결과가 다름)'
    mid = grid[1]
    if rows[mid]['caught'] == 0:
        return None, '고원은 있으나 가운데 칸이 큰 하락 3번을 하나도 제때 못 잡음'
    return mid, '고원 ' + ('세 칸' if all(pairs) else ('왼쪽 두 칸' if pairs[0] else '오른쪽 두 칸')) + ' → 가운데'


# ================================================================ 투표
AXES = ['가격', '신용', '경기', '물가', '금리']
MAC = ['경기', '물가', '금리']


def axis_states(ind_st, keep):
    """거시 축 날마다 True/False/None — 축 안의 (남은) 지표 중 자료 있는 것의 절반 이상이 빨간불이면 빨간불."""
    out = {}
    for ax in MAC:
        ks = [k for k in keep if IND[k]['ax'] == ax]
        arr = []
        for t in range(len(ind_st[ks[0]]) if ks else 0):
            av = [ind_st[k][t] for k in ks if ind_st[k][t] is not None]
            arr.append(None if not av else sum(av) >= len(av) / 2 - 1e-9)
        out[ax] = arr if ks else None
    return out


def vote_def(ma, hy, axs, inds, meth, k, n):
    """방어 상태(True = 방어) 날마다. meth A/B/C: 빨간불 수 ≥ k 면 방어 · 해제 = k 아래인 날 n일 연속. D: 지금 룰 AND (거시 축 1개 이상 · 방어 중엔 유지)."""
    T = len(ma)
    out = [False] * T
    if meth == 'D':
        d = False
        for t in range(T):
            rule = ma[t] or hy[t]
            mac = any(axs[a] is not None and axs[a][t] for a in MAC)
            d = rule and (d or mac)
            out[t] = d
        return out
    d, below = False, 0
    for t in range(T):
        if meth == 'A':
            c = ma[t] + hy[t] + sum(1 for a in MAC if axs[a] is not None and axs[a][t])
        elif meth == 'B':
            c = 2 * ma[t] + 2 * hy[t] + sum(1 for a in MAC if axs[a] is not None and axs[a][t])
        else:
            c = ma[t] + hy[t] + sum(1 for s_ in inds if s_[t])
        if not d:
            if c >= k:
                d, below = True, 0
        else:
            below = below + 1 if c < k else 0
            if below >= n:
                d, below = False, 0
        out[t] = d
    return out


def cells_list(nmac_ind, nmac_ax=3):
    """k 격자 = 방식별로 가능한 값 전부: A 1 ~ (2 + 남은 거시 축) · B 1 ~ (4 + 남은 거시 축) · C 1 ~ (2 + 남은 거시 지표)."""
    C = [('rule', 0, 0)]
    for k in range(1, 3 + nmac_ax):
        for n in (5, 10, 20):
            C.append(('A', k, n))
    for k in range(1, 5 + nmac_ax):
        for n in (5, 10, 20):
            C.append(('B', k, n))
    for k in range(1, 3 + nmac_ind):
        for n in (5, 10, 20):
            C.append(('C', k, n))
    C.append(('D', 0, 0))
    return C


def cell_def(c, ma, hy, axs, inds):
    if c[0] == 'rule':
        return [a or b for a, b in zip(ma, hy)]
    return vote_def(ma, hy, axs, inds, *c)


# ================================================================ 부트스트랩
_PP = {}
G = {}


def init_worker(g):
    G.update(g)


def path_idx(js, Lb):
    out = [0]
    for j in js:
        out.extend(range(j + 1, j + Lb + 1))
        if len(out) >= NP:
            break
    return out[:NP]


def path_setup(e, pid):
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, c2]
    ma = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
    h_ = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ix = path_idx(js, BLOCK)
    axs = {a: (None if G['AX'][a] is None else [G['AX'][a][i] for i in ix]) for a in MAC}
    inds = [[bool(G['IS'][k][i]) if G['IS'][k][i] is not None else False for i in ix] for k in G['KEEP']]
    return P, ci, f2, kr, ma, h_, axs, inds, close, hy


def run_eng(P, ci, f2, kr, hs):
    x = eng_d(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, w=1.0, ev_t=E33, track=True)
    return x['at'], x['mdd']


def shift_ex(dfn):
    ex = [0.0 if v else 1.0 for v in dfn]
    return [ex[0]] + ex[:-1]


def task(arg):
    e, pid = arg
    P, ci, f2, kr, ma, h_, axs, inds, close, hy = path_setup(e, pid)
    out, cache = {}, {}
    for c in G['CELLS']:
        dfn = cell_def(c, ma, h_, axs, inds)
        hs = shift_ex(dfn)
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            sells = sum(1 for a, b in zip(ev, ev[1:]) if a == 1.0 and b == 0.0)
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev), sells)
        out[c] = cache[hk]
    if c and pid < 20:
        out['chk'] = int(shift_ex(cell_def(('rule', 0, 0), ma, h_, axs, inds)) != path_signals(close, hy))
    return (e, pid), out


def rand_task(arg):
    """같은 방어 횟수 · 같은 평균 길이로 아무 날에나 방어한 가짜 조건 100개(경로마다)."""
    e, pid, c = arg
    P, ci, f2, kr, ma, h_, axs, inds, close, hy = path_setup(e, pid)
    hs = shift_ex(cell_def(c, ma, h_, axs, inds))
    W0, W1 = K0, len(hs)
    sp = spells([v == 0.0 for v in hs[W0:W1]])
    nsp = len(sp)
    L = round(sum(b - a + 1 for a, b in sp) / nsp) if nsp else 0
    W = W1 - W0
    if nsp * L > W:
        L = W // max(nsp, 1)
    out = []
    for r in range(100):
        rng = random.Random(SEED + 6800 + 100003 * pid + r)
        free = W - nsp * L
        cuts = sorted(rng.randint(0, free) for _ in range(nsp))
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


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=4))
    init_worker(g)
    return dict(fn(j) for j in jobs)


# ================================================================ 실제 날짜 성적(1999 ~ · 나스닥100 2배 · 세전 · 적립 없음)
C2R = synth(ADJ, RATE, 2)


def real_stats(dfn):
    ex = [0.0 if v else 1.0 for v in dfn]
    eq, tr = simulate(DS, C2R, ex, COST, CASH_D)
    sells = [(d, p) for d, a, b, p in tr if b == 0.0]
    buys = [(d, p) for d, a, b, p in tr if b == 1.0]
    fa = 0
    for d, p in sells:
        nb = next((q_ for dd, q_ in buys if dd > d), None)
        if nb is not None and nb > p:
            fa += 1
    dd = []
    for a, b in CRASH:
        i0, i1 = bisect_right(DS, a - dt.timedelta(days=1)), bisect_right(DS, b) - 1
        pk, w = eq[i0], 0.0
        for t in range(i0, i1 + 1):
            pk = max(pk, eq[t])
            w = min(w, eq[t] / pk - 1)
        dd.append(w)
    yrs = (DS[-1] - DS[0]).days / 365.25
    return {'def': sum(dfn) / N, 'sells': len(sells), 'fa': fa, 'dd': dd, 'cagr': eq[-1] ** (1 / yrs) - 1}


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    IND, REV, UNV = build_indicators()
    # ---------------------------------------------------------------- 0단계
    Z = {}
    for k, I in IND.items():
        rows = {}
        for th in I['grid']:
            rows[th] = quality(I['fn'](th))
        sel, why = pick(rows, I['grid'])
        Z[k] = {'rows': rows, 'sel': sel, 'why': why, 'weak': sel is None and I['grid'] != [None]}
        print('0단계', k, {str(t): (round(r['on'], 2), r['n'], r['fa'], [None if m is None else round(m, 1) for m in r['tm']], r['caught']) for t, r in rows.items()}, '→', sel, why)
    KEEP = [k for k in IND if not Z[k]['weak']]
    IS = {k: IND[k]['fn'](Z[k]['sel']) for k in KEEP}
    AXR = axis_states(IS, KEEP)
    rule_q = quality(EXP_R and [v == 0.0 for v in EXP_R])
    print('지금 룰 단독 품질', rule_q)
    if '--eda' in sys.argv:
        for k in IND:
            ev = [(DS[t], REV[k][t]) for t in range(N)] if k in REV else []
            nrev = sum(1 for _, r in ev if r)
            if ev:
                print(k, '수정치 날', nrev, '첫 처음발표 날', next((d for d, r in ev if r is False), None))
        sys.exit(0)
    CELLS = cells_list(len(KEEP), sum(1 for a in MAC if AXR[a] is not None))
    # ---------------------------------------------------------------- 실제 날짜
    assert [a or b for a, b in zip(MA_R, HY_R)] == [v == 0.0 for v in EXP_R]
    IS_list = [[bool(v) if v is not None else False for v in IS[k]] for k in KEEP]
    RS = {c: real_stats(cell_def(c, MA_R, HY_R, AXR, IS_list)) for c in CELLS}
    print('실제 날짜', len(RS), elapsed())
    g = {'AX': AXR, 'IS': IS, 'KEEP': KEEP, 'CELLS': CELLS}
    blocks()
    BR = runjobs(nw, task, [(e, i) for e in EK for i in range(NB)], g)
    print('부트스트랩', len(BR), elapsed())

    def agg(e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5),
                'defr': sum(z[2] for z in rs) / NB, 'sells': sum(z[3] for z in rs) / NB}
    AG = {(e, c): agg(e, c) for e in EK for c in CELLS}
    RULE = CELLS[0]
    base = {e: AG[(e, RULE)] for e in EK}
    TEST = [{'what': '경로 신호: 지금 룰 칸 = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0},
            {'what': '실제 날짜: 가격 다리 OR 신용 다리 = cal(QQQ).exp(지금 룰) 다른 날 수', 'got': 0.0, 'exp': 0.0, 'tol': 0}]
    if not SAMPLE:
        j65 = _json.load(open(BASE_DIR / 'STAGE65_wife_general.json', encoding='utf-8'))
        g65 = j65['G'].get('E0|d65') or next(v for k, v in j65['G'].items() if 'd65' in k)
        TEST.append({'what': 'E0 지금 룰 도달 = 65단계 새 기본값(d65)', 'got': base['E0']['succ'], 'exp': g65['succ'], 'tol': 1e-12})
        TEST.append({'what': 'E0 지금 룰 원금손실 = 65단계 새 기본값(d65)', 'got': base['E0']['below'], 'exp': g65['below'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    # ---------------------------------------------------------------- 판정(재기 전에 고정한 기준)
    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12
    VC = [c for c in CELLS if c != RULE]
    NS = [5, 10, 20]

    def neigh(c):
        m, k, n = c
        out = [(m, k + d, n) for d in (-1, 1)] + [(m, k, NS[j]) for j in (NS.index(n) - 1, NS.index(n) + 1) if 0 <= j < 3]
        return [x for x in out if x in CELLS]

    def best_of(cs):
        ok = [c for c in cs if AG[('E0', c)]['below'] <= base['E0']['below'] + 1e-12]
        return max(ok, key=lambda c: (AG[('E0', c)]['succ'], -AG[('E0', c)]['below'])) if ok else min(cs, key=lambda c: (AG[('E0', c)]['below'], -AG[('E0', c)]['succ']))
    MB = {m: best_of([c for c in VC if c[0] == m]) for m in 'ABCD'}
    J = {}
    for c in VC:
        j1 = AG[('E0', c)]['succ'] >= base['E0']['succ'] + 0.02 - 1e-12 and AG[('E0', c)]['below'] <= base['E0']['below'] + 1e-12
        n2 = sum(better(e, c) for e in EK[1:])
        if c[0] == 'D':
            j3, why3 = None, 'D 는 따로(①②④만)'
        else:
            others = [m for m in 'ABC' if m != c[0]]
            nb = neigh(c)
            j3 = all(better('E0', MB[m]) for m in others) and all(better('E0', x) for x in nb)
            why3 = '다른 방식 최고 칸 ' + ' · '.join(f"{m}{MB[m][1]}/{MB[m][2]} {'O' if better('E0', MB[m]) else 'X'}" for m in others) + ' · 이웃 ' + ' '.join(f"k{x[1]}n{x[2]}{'O' if better('E0', x) else 'X'}" for x in nb)
        J[c] = {'j1': j1, 'n2': n2, 'j2': n2 >= 3, 'j3': j3, 'why3': why3}
    BEST = best_of(VC)
    CAND = [c for c in VC if J[c]['j1'] and J[c]['j2'] and J[c]['j3'] is not False]
    RJ = [c for c in dict.fromkeys(CAND + [BEST])]
    RR = runjobs(nw, rand_task, [('E0', i, c) for c in RJ for i in range(NB)], g)
    for c in RJ:
        rs = [[RR[('E0', i, c)][r] for i in range(NB)] for r in range(100)]
        rsucc = [sum(1 for z in col if z >= NEED35) / NB for col in rs]
        me = AG[('E0', c)]['succ']
        J[c]['rand'] = {'pct': sum(1 for v in rsucc if v < me - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
        J[c]['j4'] = J[c]['rand']['pct'] >= 0.95 - 1e-12
    print('무작위 비교', len(RJ), elapsed())
    PASS = [c for c in CAND if J[c].get('j4')]

    # ---------------------------------------------------------------- 원인(8절) — 축마다 · 거시 축은 0단계 가운데 값으로(빠진 지표도 참고로)
    MID = {k: (Z[k]['sel'] if Z[k]['sel'] is not None else IND[k]['grid'][len(IND[k]['grid']) // 2]) for k in IND}
    ISM = {k: IND[k]['fn'](MID[k]) for k in IND}
    AXM = axis_states(ISM, list(IND))
    AXST = {'가격': MA_R, '신용': HY_R, **{a: (AXR[a] if AXR[a] is not None else AXM[a]) for a in MAC}}   # 투표에 쓴 축 그대로 · 빠진 축만 가운데 값
    AXQ = {a: quality(AXST[a]) for a in AXES}
    CAUSE = {}
    for a in AXES:
        st = AXST[a]
        cs = []
        for (ca, cb), p in zip(CRASH, PEAKS):
            i6, i3 = bisect_right(DS, add_months(DS[p], -6)) - 1, bisect_right(DS, add_months(DS[p], 3)) - 1
            ie = bisect_right(DS, cb) - 1
            if any(st[t] for t in range(i6, i3 + 1)):
                cs.append('제때')
            elif any(st[t] for t in range(i3 + 1, ie + 1)):
                f = next(t for t in range(i3 + 1, ie + 1) if st[t])
                cs.append(f"㉮ 늦게({(DS[f] - DS[p]).days / 30.44:+.0f}개월)")
            else:
                cs.append('㉰ 안 켜짐')
        tags = sorted(set(x[0] for x in cs if x[0] in '㉮㉰'))
        if AXQ[a]['fa'] > rule_q['fa']:
            tags.append('㉯')
        CAUSE[a] = {'crash': cs, 'fa': AXQ[a]['fa'], 'tags': sorted(set(tags))}

    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    cn = lambda c: '지금 룰' if c[0] == 'rule' else ('D 거르기형' if c[0] == 'D' else f"{c[0]} k={c[1]} n={c[2]}")
    b0, x0 = base['E0'], AG[('E0', BEST)]
    l1 = f"1) 2차 후보: **{'있음 — ' + ' · '.join(cn(c) for c in PASS) if PASS else '없음'}** (넷 다 통과 {len(PASS)}칸 / 투표 칸 {len(VC)}개 · ①②③ 통과 {len(CAND)}칸)."
    l2 = (f"2) 가장 나은 칸 {cn(BEST)} vs 지금 룰 (E0): 도달 {pc(x0['succ'])} vs {pc(b0['succ'])} ({pp(x0['succ'] - b0['succ'])}) · 원금손실 {pc(x0['below'])} vs {pc(b0['below'])} ({pp(x0['below'] - b0['below'])})"
          f" · 7년 중 낙폭 중앙 {x0['mdd50']*100:.0f}% vs {b0['mdd50']*100:.0f}%.")
    l3 = f"3) 헛경보(재매수가 > 매도가, 1999~ 실제 날짜 2배): {cn(BEST)} {RS[BEST]['fa']}번 / 매도 {RS[BEST]['sells']}번 vs 지금 룰 {RS[RULE]['fa']}번 / 매도 {RS[RULE]['sells']}번 ({RS[BEST]['fa'] - RS[RULE]['fa']:+d}번)."
    L_ = ['# 68단계. 멀티팩터 투표로 지수 타이밍 재기 (측정만)', '', f"**{l1}**  ", f"**{l2}**  ", f"**{l3}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 E0 ~ E4 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**"
          + (' · **표본 실행**' if SAMPLE else ''), '',
          '엔진 = `eng_defaults.eng_d`(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2 · ISA 방어 현금 원화). 비교 기준 = 지금 룰(2배 + 8월 룰) 그대로.', '']
    # 0단계
    L_ += ['## 0단계. 지표별 문턱 (단독 신호 품질 · 1999-04 ~ 실제 날짜)', '',
           '칸 = 켜진 비율 · 켜짐 횟수 · 헛경보(켜진 뒤 12개월 안 나스닥100 −15% 안 빠짐) · 큰 하락 2000-03 / 2007-10 / 2021-11 고점 대비 켜진 시점(개월, − = 앞) · 제때 잡은 수(고점 −6 ~ +3개월 안)', '',
           '| 축 · 지표 | 격자 | 고른 값 |', '|---|---|---|']
    fm = lambda m: '안 켜짐' if m is None else f"{m:+.0f}"
    for k, I in IND.items():
        cells = []
        for th in I['grid']:
            r = Z[k]['rows'][th]
            cells.append(f"**{'—' if th is None else f'{th:g}' + I['unit']}**: {r['on']*100:.0f}% · {r['n']}번 · 헛 {r['fa']} · {'/'.join(fm(m) for m in r['tm'])} · {r['caught']}/3")
        sel = Z[k]['sel']
        L_.append(f"| {I['ax']} {I['name']} | {'<br>'.join(cells)} | {('**신호 약함** — ' if Z[k]['weak'] else ('' if sel is None else f'**{sel:g}' + I['unit'] + '** — ')) + Z[k]['why']} |")
    L_.append(f"| (참고) 지금 룰 방어 | — | {rule_q['on']*100:.0f}% · {rule_q['n']}번 · 헛 {rule_q['fa']} · {'/'.join(fm(m) for m in rule_q['tm'])} · {rule_q['caught']}/3 |")
    nrv = {k: sum(1 for t in range(N) if REV[k][t]) for k in REV}
    L_ += ['', f"- 투표에 남은 지표: {', '.join(IND[k]['ax'] + ' ' + IND[k]['name'].split(' ')[0] for k in KEEP)}. 축: " + ' · '.join(f"{a} {'(지표 없음 → 투표에서 빠짐)' if AXR[a] is None else str(sum(1 for k in KEEP if IND[k]['ax'] == a)) + '개'}" for a in MAC),
           f"- 자료 시점: 처음 발표값(ALFRED) — 실업률 · 근원 CPI 는 1999 ~ 전부. **수정치**(ALFRED 빈티지 없음 · 발표일 추정): 제조업지수 2015-04 전({nrv['pmi']}거래일 · 매달 1일 + 17일), OECD 선행지수 2018-07 전({nrv['cli']}거래일 · 매달 1일 + 45일). 정책금리 · 금리차는 수정 없는 일간 자료 · 다음 거래일부터.",
           '- ISM 제조업 PMI 원자료는 FRED 에 없어(2016 삭제) 필라델피아 연준 제조업지수(현재 활동 확산지수)로 대체. 격자 −8 · 0 · +8 은 PMI 48 · 50 · 52 를 옮긴 제 값(PMI ≈ 50 + 0.25 × 필라델피아).', '']
    # 연표
    L_ += ['## 축별 빨간불 연표 (1999 ~ 2026 · 달마다 · ■ = 그 달 거래일 절반 이상 빨간불 · · = 아님 · 빈칸 = 자료 없음 · ▼ = 큰 하락 구간)', '',
           '거시 축은 0단계 고른 값(빠진 지표는 가운데 값 · 참고)으로 그림. 경기 축은 투표에서 빠졌지만 참고로 그림.', '', '```', '연도  큰하락        가격          신용          경기          물가          금리          지금룰방어']
    REDM = {}
    for a in AXES + ['룰']:
        st = [a_ or b_ for a_, b_ in zip(MA_R, HY_R)] if a == '룰' else AXST[a]
        mm = {}
        for t in range(N):
            mm.setdefault((DS[t].year, DS[t].month), []).append(st[t])
        REDM[a] = mm
    for y in range(DS[0].year, DS[-1].year + 1):
        row = [str(y)]
        cr_ = ''.join('▼' if any(ca <= D(y, m, 15) <= cb for ca, cb in CRASH) else '·' for m in range(1, 13))
        row.append(cr_)
        for a in AXES + ['룰']:
            s_ = ''
            for m in range(1, 13):
                v = REDM[a].get((y, m))
                if v is None or all(x is None for x in v):
                    s_ += ' '
                else:
                    vv = [x for x in v if x is not None]
                    s_ += '■' if sum(vv) >= len(vv) / 2 else '·'
            row.append(s_)
        L_.append('  '.join(row))
    L_ += ['```', '']
    # 투표 결과
    L_ += ['## 투표 결과 — 부트스트랩 (칸 = 도달 · 원금손실 · E0 은 7년 중 낙폭 중앙도)', '',
           '| 칸 | E0 원래 | E1 닷컴 | E2 금융위기 | E3 코로나 | E4 금리인상 | ① E0 +2%p · 손실 같거나 낮음 | ② E1~E4 같은 방향 | ③ 방식 · 이웃 |', '|---|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a0 = AG[('E0', c)]
        row = f"| {cn(c)} | {pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}% | " + ' | '.join(f"{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}" for e in EK[1:])
        if c == RULE:
            row = f"| **{cn(c)}** | **{pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}%** | " + ' | '.join(f"**{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}**" for e in EK[1:]) + ' | 기준 | 기준 | 기준 |'
        else:
            j = J[c]
            row += f" | {'O' if j['j1'] else 'X'} ({pp(a0['succ'] - b0['succ'])} · {pp(a0['below'] - b0['below'])}) | {'O' if j['j2'] else 'X'} ({j['n2']}/4) | {'—' if j['j3'] is None else ('O' if j['j3'] else 'X')} |"
        L_.append(row)
    L_ += ['', '## 투표 결과 — 실제 날짜 1999-04 ~ (나스닥100 2배 · 세전 · 적립 없음 · 체결 다음 날 · 매매비용 0.1%)', '',
           '| 칸 | 방어 기간 | 매도 횟수 | 헛경보(재매수가 > 매도가) | 큰 하락 계좌 낙폭 2000-03~2002-10 / 2007-10~2009-03 / 2021-11~2022-10 | 연복리 | 부트스트랩 7년 방어 비율 · 매도(E0 평균) |', '|---|---|---|---|---|---|---|']
    for c in CELLS:
        r = RS[c]
        L_.append(f"| {'**' + cn(c) + '**' if c == RULE else cn(c)} | {r['def']*100:.0f}% | {r['sells']} | {r['fa']} | {' / '.join(f'{x*100:.0f}%' for x in r['dd'])} | {r['cagr']*100:.1f}% | {AG[('E0', c)]['defr']*100:.0f}% · {AG[('E0', c)]['sells']:.1f} |")
    L_ += ['', '## 판정 (재기 전에 고정한 기준 · 넷 다 통과해야 2차 후보)', '',
           f"- ①②③ 통과: {', '.join(cn(c) for c in CAND) if CAND else '없음'}.",
           f"- 방식별 최고 칸(E0 원금손실이 지금 룰 이하인 칸 중 도달 최고): " + ' · '.join(f"{m} = {cn(MB[m])} ({pc(AG[('E0', MB[m])]['succ'])} · {pc(AG[('E0', MB[m])]['below'])})" for m in 'ABCD'), '']
    L_ += ['| 칸 | ① | ② | ③ | ④ 무작위 100개 중 순위 | 2차 후보 |', '|---|---|---|---|---|---|']
    for c in RJ:
        j = J[c]
        L_.append(f"| {cn(c)}{' (가장 나은 칸)' if c == BEST else ''} | {'O' if j['j1'] else 'X'} | {'O' if j['j2'] else 'X'} ({j['n2']}/4) | {'—' if j['j3'] is None else ('O' if j['j3'] else 'X')} ({j['why3']}) | {'O' if j['j4'] else 'X'} (가짜보다 높은 비율 {j['rand']['pct']*100:.0f}% · 가짜 도달 중앙 {pc(j['rand']['med'])} · 상위 5% 선 {pc(j['rand']['p95'])}) | {'**예**' if c in PASS else '아니오'} |")
    L_ += ['', '## 원인 (8절 · 2차 후보가 없을 때 · 축마다)', '']
    if PASS:
        L_ += ['2차 후보가 있어 원인 판정은 하지 않음.', '']
    else:
        L_ += [f"기준: 큰 하락 고점 −6 ~ +3개월 안에 켜지면 제때 · 그 뒤 하락 구간 안에 켜지면 ㉮ 늦게 · 끝까지 안 켜지면 ㉰ · 헛경보(0단계 정의)가 지금 룰({rule_q['fa']}번)보다 많으면 ㉯.", '',
               '| 축 | 2000-03 | 2007-10 | 2021-11 | 헛경보 | 판정 | 손잡이(2차 시도 때 하나만) |', '|---|---|---|---|---|---|---|']
        knob = {'㉮': '발표 지연 · 문턱', '㉯': '문턱 · 해제 일수', '㉰': '지표 교체 후보(보고만)'}
        for a in AXES:
            cz = CAUSE[a]
            tg = ' · '.join(cz['tags']) if cz['tags'] else '해당 없음'
            note = ' (지금 룰 다리)' if a in ('가격', '신용') else (' (투표에서 빠진 축 · 가운데 값 참고)' if AXR.get(a) is None else '')
            L_.append(f"| {a}{note} | {' | '.join(cz['crash'])} | {cz['fa']} | {tg} | {' / '.join(knob[t] for t in cz['tags']) if cz['tags'] else '—'} |")
        L_ += ['', '2차 시도는 사용자 승인 뒤에 함(지시 8절). 고칠 손잡이 · 이유 · 합격 기준은 승인 받으면 이 문서에 먼저 적고 시작.', '']
    L_ += ['## 제가 정한 것', '',
           '1. **고원** = 이웃 칸과 "잡은 큰 하락 수 같음 · 헛경보 차이 ≤ max(2번, 30%) · 켜진 비율 차이 ≤ 10%p". 3칸 격자라 이웃 쌍이 하나라도 비슷하면 가운데 칸을 고름. 가운데 칸이 큰 하락을 하나도 제때 못 잡으면 신호 약함으로 봄.',
           '2. **헛경보(0단계)** = 켜짐이 시작된 날부터 252거래일 안에 나스닥100이 (켜지기 252거래일 전부터의) 고점 대비 −15%까지 안 빠진 경우. 끝에서 252거래일 안쪽에 켜진 것은 세지 않음. **제때** = 고점 −6개월 ~ +3개월 안에 하루라도 켜짐.',
           '3. **헛경보(투표 결과)** = 지시 6절 그대로: 실제 날짜 2배 계좌에서 매도 체결가보다 다음 재매수 체결가가 높았던 경우.',
           '4. **정책금리** = 연준 목표금리(2008-12-15까지 목표치 · 그 뒤 상단). 실효금리는 월말 출렁임이 있어 안 씀. **금리차 복귀** = 하루라도 0 밑이던 다음 날 0 위로 올라선 날마다 m개월 창을 새로 염.',
           '5. **삼의 법칙** = 실업률 3개월 평균 − 직전 12개월의 3개월 평균 최저(표준 정의). 월간 지표는 관측월이 200일보다 오래되면 자료 없음.',
           '6. **축 판정**: 자료 있는 지표 중 절반 이상 빨간불(2개 중 1개도 빨간불). 축의 지표가 모두 신호 약함이면 그 축은 투표에서 빠짐(A 는 남은 축 수로 k 격자 · B 는 남은 표 합 · C 는 남은 지표 + 가격 · 신용 다리).',
           '7. **③ 같은 방향** = E0 에서 도달이 지금 룰보다 높고 원금손실은 같거나 낮음. 다른 두 방식은 각자 최고 칸으로 봄, 이웃은 k±1 · n 한 칸 옆 모두. **②** 도 같은 정의(E1~E4 넷 중 셋 이상).',
           '8. **무작위 비교**: 경로마다 그 칸의 방어 구간 수 · 평균 길이를 재고(적립 시작일부터), 같은 수 · 같은 길이의 방어를 아무 날에나 겹치지 않게 놓은 가짜 100개. 그 칸 도달이 가짜 100개 중 95개보다 높으면 통과. ①~③ 통과 칸과 가장 나은 칸만 잼.',
           '9. **가장 나은 칸** = E0 원금손실이 지금 룰 이하인 칸 중 도달 최고(없으면 원금손실 최저).',
           '10. **부트스트랩 거시 상태**: 경로는 252일 블록을 이어 붙이므로, 거시 축은 블록 원래 날짜의 상태를 그대로 따라감(가격 · 신용 다리는 경로 위에서 다시 계산 · 61 · 62단계와 같음).', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE68_sample.md' if SAMPLE else 'STAGE68_multifactor_vote.md'), L_)
    ck = lambda c: f"{c[0]}|{c[1]}|{c[2]}"
    _json.dump({'summary': [l1, l2, l3], 'pass': [ck(c) for c in PASS], 'cand': [ck(c) for c in CAND], 'best': ck(BEST),
                'stage0': {k: {'sel': Z[k]['sel'], 'weak': Z[k]['weak'], 'why': Z[k]['why'], 'rows': {str(t): r for t, r in Z[k]['rows'].items()}} for k in IND},
                'rule_quality': rule_q, 'keep': KEEP, 'boot': {f"{e}|{ck(c)}": v for (e, c), v in AG.items()}, 'real': {ck(c): v for c, v in RS.items()},
                'judge': {ck(c): v for c, v in J.items()}, 'cause': CAUSE, 'test': TEST},
               open(BASE_DIR / ('STAGE68_sample.json' if SAMPLE else 'STAGE68_multifactor_vote.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(l1)
    print(l2)
    print(l3)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print('끝', elapsed())
