# -*- coding: utf-8 -*-
"""23단계. 상태별 배수 전환 — 룰 신호 고정, 사고파는 물건만 바꿈 -> STAGE23_MULTIPLIER.md
현행 룰 신호(MA200 15/15 · HY 126/1.0/5/20) 그대로. 보유 때 배수 m ∈ {1(QQQ), 2(QLD 환산), 3(TQQQ 환산)} 을 상태로 결정, 방어 = 현금.
S0 고정 m / S1 복귀 후 T개월 m_hi / S2 피한 낙폭 D ≥ X% 면 m_hi / S3 200일선 거리 ±Y% / S4 고점 회복까지 m=2.
2배 · 3배 = QQQ 일간 수익률 ×2 · ×3 근사(비용 · 금리 없음 — 실제 QLD/TQQQ 보다 유리). 1999-04~ · 2011-09~ 병기. 비용 0.1%.
사용: py -3.11 -B stage23_multiplier.py [--sample]"""
import datetime as dt
import json
import math
import random
import sys
import time
from bisect import bisect_right
from collections import deque
from pathlib import Path
from mahy_lib import *

SAMPLE = '--sample' in sys.argv
T_START = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
START, W2011, START_SPY = D(1999, 4, 1), D(2011, 9, 1), D(1997, 7, 1)
COST = 0.001            # 왕복 0.1%
SEED = 20261110         # 22단계와 동일 → 같은 부트스트랩 경로 재현
N_C = 5 if SAMPLE else 1000
BLOCK, YEARS, HY_FLOOR, MONTH = 252, 27, 1.0, 21
GRID_T, GRID_X, GRID_Y = [6, 12, 24], [15, 25, 35], [5, 10, 20]
EXT_T, EXT_X, EXT_Y = (3, 36), (10, 45), (2.5, 30)
MHI = [2, 3]


# ---------------------------------------------------------------- 공통 (22단계 복사)
def rmin(vals, n):
    out = [None] * len(vals)
    dq = deque()
    for i, v in enumerate(vals):
        while dq and vals[dq[-1]] >= v:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - n:
            dq.popleft()
        if i >= n - 1:
            out[i] = vals[dq[0]]
    return out


def hy_state_list(vals, win=126, margin=1.0, ne=5, nx=20, lag=20):
    tr = rmin(vals, win)
    raw = [False if (tr[i] is None or i < lag) else ((v - tr[i]) >= margin and v > vals[i - lag]) for i, v in enumerate(vals)]
    return confirm_asym(raw, ne, nx)


def ma_state_list(close, ma=200, S=15, B=15):
    m = rolling_mean(close, ma)
    below = [(c < mm) if mm is not None else False for c, mm in zip(close, m)]
    st = confirm_asym(below, S, B)
    return [s if mm is not None else False for s, mm in zip(st, m)], m


def q(vals, p):
    s = sorted(vals)
    k = (len(s) - 1) * p
    f, c = int(math.floor(k)), int(math.ceil(k))
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


# ---------------------------------------------------------------- 입력
def real_inputs(start):
    """QQQ 달력 위 (dates, adj, exp01, 지수 종가, 지수 MA200)."""
    ds, adj = A_['QQQ'].slice(start)
    idx_d, idx_c = sig['^NDX']
    ms, ma200 = ma_state_list(idx_c)
    hs = hy_state_list(hv)
    ma_def = ffill_lookup(dict(zip(idx_d, ms)), ds, False)
    hy_def = ffill_lookup(dict(zip(hd, hs)), ds, False)
    close = ffill_lookup(dict(zip(idx_d, idx_c)), ds, None)
    ma = ffill_lookup(dict(zip(idx_d, ma200)), ds, None)
    return ds, adj, [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)], close, ma


# ---------------------------------------------------------------- 배수 상태기계
def overlay(exp01, close, ma, rule):
    """rule = dict(typ, m_hi, T, X, Y, m). 신호일 값(체결은 sim_m 에서 다음 날).
    S1/S2/S4 는 자료 시작 때 이미 보유 중이면(복귀 없음) m=1."""
    typ = rule['typ']
    out = []
    prev = None            # 전날 보유 여부 (None = 시작)
    since = None           # 복귀 신호일부터 지난 신호일 수
    sell_px = dmin = dlast = peak_before = None
    s4_done = True
    run_peak = -1e300
    T_days = rule.get('T', 0) * MONTH
    for e, c, m in zip(exp01, close, ma):
        if c is not None and c > run_peak:
            run_peak = c
        if e == 0:
            if prev != 0:
                sell_px = dmin = c
            elif c is not None and (dmin is None or c < dmin):
                dmin = c
            out.append(0)
            prev = 0
            continue
        if prev == 0:                       # 복귀 신호일
            since = 0
            dlast = (dmin / sell_px - 1) if (sell_px and dmin) else 0.0
            peak_before = run_peak
            s4_done = False
        elif prev == 1 and since is not None:
            since += 1
        if typ == 'S0':
            mv = rule['m']
        elif typ == 'S1':
            mv = rule['m_hi'] if (since is not None and since < T_days) else 1
        elif typ == 'S2':
            mv = rule['m_hi'] if (since is not None and since < T_days and dlast <= -rule['X'] / 100.0) else 1
        elif typ in ('S3', 'S3r'):
            above = (c is not None and m is not None and c >= m * (1 + rule['Y'] / 100.0))
            mv = (2 if above else 1) if typ == 'S3' else (1 if above else 2)
        elif typ == 'S4':
            if since is None:
                mv = 1
            else:
                if not s4_done and c is not None and c >= peak_before:
                    s4_done = True
                mv = 1 if s4_done else 2
        else:
            raise ValueError(typ)
        out.append(mv)
        prev = 1
    return out


def sim_m(adj, expm, cost=COST):
    """exposure 값 = 배수. 체결 다음 날 종가. 비용: 룰 매수/매도 각 cost/2, 배수 전환(둘 다 >0) cost.
    -> eq, n_switch, n_sell"""
    n = len(adj)
    eq = [1.0] * n
    held = expm[0]
    n_sw = n_sell = 0
    for k in range(1, n):
        eq[k] = eq[k - 1] * (1 + held * (adj[k] / adj[k - 1] - 1))
        tg = expm[k - 1]
        if tg != held:
            if held > 0 and tg > 0:
                eq[k] *= (1 - cost)
                n_sw += 1
            else:
                eq[k] *= (1 - cost / 2)
                if tg == 0:
                    n_sell += 1
            held = tg
    return eq, n_sw, n_sell


def avg_m(expm, i0=0):
    h = [v for v in expm[i0:] if v > 0]
    return sum(h) / len(h) if h else 0.0


def dca_rolling(ds, eq, N, month_end):
    """10단계 방식: 시작일 뒤 매월 말 100 적립, N년 뒤 평가 ÷ 원금. -> list of ratio (매 거래일 시작)."""
    n = len(ds)
    P = [0.0]
    for m in month_end:
        P.append(P[-1] + 1.0 / eq[m])
    out, j = [], 0
    for i in range(n):
        target = add_years(ds[i], N)
        while j < n and ds[j] < target:
            j += 1
        if j >= n:
            break
        a, b = bisect_right(month_end, i), bisect_right(month_end, j)
        if b > a:
            out.append(eq[j] * (P[b] - P[a]) / (b - a))
    return out


# ---------------------------------------------------------------- 실측 (1999~ · 2011~)
DS, ADJ, EXP01, CLOSE, MA = real_inputs(START)
I11 = next(i for i, d in enumerate(DS) if d >= W2011)
MONTH_END = [i for i in range(len(DS) - 1) if DS[i].month != DS[i + 1].month]
MONTH_END11 = [i for i in MONTH_END if i >= I11]


def run_rule_m(rule, cost=COST):
    expm = overlay(EXP01, CLOSE, MA, rule)
    eq, n_sw, n_sell = sim_m(ADJ, expm, cost)
    full = metrics(DS, eq)
    eq11 = [v / eq[I11] for v in eq[I11:]]
    late = metrics(DS[I11:], eq11)
    sw11 = sum(1 for k in range(I11, len(expm)) if expm[k] != expm[k - 1] and expm[k] > 0 and expm[k - 1] > 0)
    d7, d20 = dca_rolling(DS, eq, 7, MONTH_END), dca_rolling(DS, eq, 20, MONTH_END)
    d7b = dca_rolling(DS[I11:], eq11, 7, [i - I11 for i in MONTH_END11])
    return {'rule': rule, 'expm': expm, 'eq': eq, 'full': full, 'late': late, 'avg_m': avg_m(expm), 'avg_m11': avg_m(expm, I11),
            'n_sw': n_sw, 'n_sw11': sw11, 'n_sell': n_sell,
            'dca7': (min(d7), q(d7, 0.5), len(d7)), 'dca20': (min(d20), q(d20, 0.5), len(d20)), 'dca7_11': (min(d7b), q(d7b, 0.5), len(d7b))}


def name_of(r):
    t = r['typ']
    if t == 'S0':
        return f"S0 m={r['m']} 고정"
    if t == 'S1':
        return f"S1 T={r['T']} m_hi={r['m_hi']}"
    if t == 'S2':
        return f"S2 X={r['X']} m_hi={r['m_hi']} (T={r['T']})"
    if t == 'S3':
        return f"S3 Y={r['Y']:g} (이상→2)"
    if t == 'S3r':
        return f"S3역 Y={r['Y']:g} (미만→2)"
    return 'S4 고점 회복까지 2'


RES = {}        # name -> result
ORDER = []      # 보고 순서
AXES = []       # (축 제목, [names], 모양, 확장 메모)


def add(rule):
    nm = name_of(rule)
    if nm not in RES:
        RES[nm] = run_rule_m(rule)
        ORDER.append(nm)
    return nm


def shape(cal):
    if max(cal) - min(cal) <= 0.05:
        return '고원'
    if all(b >= a for a, b in zip(cal, cal[1:])):
        return '단조↑'
    if all(b <= a for a, b in zip(cal, cal[1:])):
        return '단조↓'
    k = max(range(len(cal)), key=lambda i: cal[i])
    return '봉우리' if 0 < k < len(cal) - 1 else '혼합'


def axis(title, make, vals, ext):
    """한 축: vals 격자 → 최선이 끝이면 그쪽으로 한 칸 확장. 모양은 확장 포함."""
    vals = list(vals)
    names = [add(make(v)) for v in vals]
    note = ''
    cal = [RES[n]['full']['calmar'] for n in names]
    k = max(range(len(cal)), key=lambda i: cal[i])
    if k == 0 and ext[0] is not None:
        vals.insert(0, ext[0]); names.insert(0, add(make(ext[0]))); note = f"아래로 확장 {ext[0]:g}"
    elif k == len(cal) - 1 and ext[1] is not None:
        vals.append(ext[1]); names.append(add(make(ext[1]))); note = f"위로 확장 {ext[1]:g}"
    cal = [RES[n]['full']['calmar'] for n in names]
    AXES.append((title, names, shape(cal), note, vals))
    return names, vals


# S0
for m in (1, 2, 3):
    add(dict(typ='S0', m=m))
BASE = RES['S0 m=1 고정']
CHECK0 = run_rule_m(dict(typ='S0', m=1), cost=0.0)['full']     # 21단계 T0 QQQ 재현용(비용 0)
# S1
T_BEST = {}
for mh in MHI:
    names, vals = axis(f"S1 T축 (m_hi={mh})", lambda T, mh=mh: dict(typ='S1', T=T, m_hi=mh), GRID_T, EXT_T)
    T_BEST[mh] = max(zip(vals, names), key=lambda vn: RES[vn[1]]['full']['calmar'])[0]
for T in GRID_T:
    AXES.append((f"S1 m_hi축 (T={T})", [name_of(dict(typ='S1', T=T, m_hi=mh)) for mh in MHI],
                 shape([RES[name_of(dict(typ='S1', T=T, m_hi=mh))]['full']['calmar'] for mh in MHI]), '', MHI))
# S2
for mh in MHI:
    axis(f"S2 X축 (m_hi={mh}, T={T_BEST[mh]})", lambda X, mh=mh: dict(typ='S2', X=X, m_hi=mh, T=T_BEST[mh]), GRID_X, EXT_X)
for X in GRID_X:
    ns = [name_of(dict(typ='S2', X=X, m_hi=mh, T=T_BEST[mh])) for mh in MHI]
    AXES.append((f"S2 m_hi축 (X={X})", ns, shape([RES[n]['full']['calmar'] for n in ns]), '', MHI))
# S3 · S3역
axis('S3 Y축 (이상→2)', lambda Y: dict(typ='S3', Y=Y), GRID_Y, EXT_Y)
axis('S3역 Y축 (미만→2)', lambda Y: dict(typ='S3r', Y=Y), GRID_Y, EXT_Y)
# S4
add(dict(typ='S4'))
print(f"실측 {len(ORDER)}룰 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- 같은 MDD 혼합 (m_eff 0.50~3.00)
MIX = []
for me in range(50, 301):
    m_eff = me / 100.0
    eq, _, _ = sim_m(ADJ, [m_eff if e else 0 for e in EXP01])
    mm = metrics(DS, eq)
    MIX.append((m_eff, mm['mdd'], mm['cagr']))


def mix_match(mdd):
    """룰 MDD 와 같은 MDD 를 내는 고정 m_eff 와 그 CAGR (선형 보간). -> (m_eff, cagr, 범위 표식)"""
    for i in range(1, len(MIX)):
        if MIX[i][1] <= mdd:
            a, b = MIX[i - 1], MIX[i]
            w = (mdd - a[1]) / (b[1] - a[1]) if b[1] != a[1] else 1.0
            m_eff = a[0] + (b[0] - a[0]) * w
            cagr = a[2] + (b[2] - a[2]) * w
            tag = '' if 1.0 <= m_eff <= 2.0 else ('참고: 현금 혼합(m<1)' if m_eff < 1.0 else '참고: m=2~3 혼합')
            return m_eff, cagr, tag
    return None, None, '범위 밖(m=3 보다 MDD 큼)'


# ---------------------------------------------------------------- 사건표 (보유 구간)
SEGS = []
t = 0
n = len(EXP01)
while t < n:
    if EXP01[t] == 1 and (t == 0 or EXP01[t - 1] == 0):
        u = t
        while u < n and EXP01[u] == 1:
            u += 1
        # 체결: 매수 = t+1 (신호일 t 다음날), 매도 = u+1 (매도 신호일 u 다음날) ; u == n 이면 진행 중
        b = min(t + 1, n - 1)
        s = min(u + 1, n - 1) if u < n else n - 1
        # 피한 낙폭: 직전 방어 구간(매도 신호일 종가 대비 최저)
        if t > 0:
            v = t - 1
            while v > 0 and EXP01[v - 1] == 0:
                v -= 1
            # 매도 신호일 = 방어 첫날 v (overlay 와 동일) · 최저는 방어일 v..t-1
            dmin = min(CLOSE[v:t]) if CLOSE[v] else None
            D_av = (dmin / CLOSE[v] - 1) if dmin else None
        else:
            D_av = None
        SEGS.append({'buy': DS[b], 'sell': DS[s] if u < n else None, 'days': s - b, 'ret': ADJ[s] / ADJ[b] - 1, 'D': D_av, 'b': b, 's': s, 't': t, 'start': t == 0})
        t = u
    else:
        t += 1

# ---------------------------------------------------------------- 판정 준비 (①②③⑤ — ④ 는 부트스트랩 뒤)
B_CAL, B_MDD = BASE['full']['calmar'], BASE['full']['mdd']
GRID_ALL = {'S1': GRID_T[:], 'S2': GRID_X[:], 'S3': GRID_Y[:], 'S3r': GRID_Y[:]}
for title, names, _, note, vals in AXES:
    typ = RES[names[0]]['rule']['typ']
    for v in vals:
        if v not in GRID_ALL.get(typ, []):
            GRID_ALL.setdefault(typ, []).append(v)
for k in GRID_ALL:
    GRID_ALL[k].sort()


def neighbors(rule):
    typ = rule['typ']
    out = []
    if typ in ('S1', 'S2'):
        key = 'T' if typ == 'S1' else 'X'
        g = GRID_ALL[typ]
        i = g.index(rule[key])
        for j in (i - 1, i + 1):
            if 0 <= j < len(g):
                r2 = dict(rule); r2[key] = g[j]
                if name_of(r2) in RES:
                    out.append(name_of(r2))
        for mh in MHI:
            if mh != rule['m_hi']:
                r2 = dict(rule); r2['m_hi'] = mh
                if typ == 'S2':
                    r2['T'] = T_BEST[mh]
                if name_of(r2) in RES:
                    out.append(name_of(r2))
    elif typ in ('S3', 'S3r'):
        g = GRID_ALL[typ]
        i = g.index(rule['Y'])
        for j in (i - 1, i + 1):
            if 0 <= j < len(g):
                r2 = dict(rule); r2['Y'] = g[j]
                if name_of(r2) in RES:
                    out.append(name_of(r2))
    return out


JUDGE = {}
for nm in ORDER:
    r = RES[nm]
    if r['rule']['typ'] == 'S0':
        continue
    f = r['full']
    p1 = f['calmar'] > B_CAL
    p2 = f['mdd'] >= B_MDD * 1.3
    nb = neighbors(r['rule'])
    if nb:
        ok = sum(1 for x in nb if RES[x]['full']['calmar'] > B_CAL)
        p3 = ok * 2 >= len(nb)
        p3txt = f"{'O' if p3 else 'X'} ({ok}/{len(nb)})"
    else:
        p3, p3txt = True, '— (파라미터 없음)'
    m_eff, mix_cagr, tag = mix_match(f['mdd'])
    p5 = (mix_cagr is not None and f['cagr'] > mix_cagr)
    JUDGE[nm] = {'p1': p1, 'p2': p2, 'p3': p3, 'p3txt': p3txt, 'p5': p5, 'mix': (m_eff, mix_cagr, tag), 'p4': None, 'p4v': None}

CAND_RULES = [nm for nm in ORDER if RES[nm]['rule']['typ'] != 'S0']
TOP3 = sorted(CAND_RULES, key=lambda nm: -RES[nm]['full']['calmar'])[:3]
PASS123 = [nm for nm in CAND_RULES if JUDGE[nm]['p1'] and JUDGE[nm]['p2'] and JUDGE[nm]['p3']]
BOOT_RULES = ['S0 m=1 고정', 'S0 m=2 고정', 'S0 m=3 고정'] + [nm for nm in TOP3 + PASS123 if nm not in ('S0 m=1 고정',)]
BOOT_RULES = list(dict.fromkeys(BOOT_RULES))
print('상위 3:', TOP3, '· ①②③ 통과:', PASS123)

# ---------------------------------------------------------------- 부트스트랩 (22단계 C 와 같은 경로)
def path_inputs(sym, start):
    ds, adj = A_[sym].slice(start)
    idx_d, idx_c = sig[SIGNAL_INDEX[sym]]
    ic = ffill_lookup(dict(zip(idx_d, idx_c)), ds, None)
    hy = ffill_lookup(dict(zip(hd, hv)), ds, None)
    ra = [adj[i] / adj[i - 1] - 1 for i in range(1, len(ds))]
    ri = [ic[i] / ic[i - 1] - 1 for i in range(1, len(ds))]
    dh = [hy[i] - hy[i - 1] for i in range(1, len(ds))]
    return ra, ri, dh, ic[0], hy[0]


PI = {'SPY': path_inputs('SPY', START_SPY), 'QQQ': path_inputs('QQQ', START)}
NBLK = math.ceil(YEARS * 252 / BLOCK) + math.ceil(BLOCK / BLOCK)
rng = random.Random(SEED + 1)
if not SAMPLE:   # 22단계는 SPY 1,000 경로를 먼저 뽑았음 → 같은 난수를 소모해 QQQ 경로를 그대로 재현
    n_spy = len(PI['SPY'][0])
    for _ in range(1000 * NBLK):
        rng.randrange(0, n_spy - BLOCK + 1)


def boot_path(rng):
    ra, ri, dh, c0, h0 = PI['QQQ']
    n = len(ra)
    Aa, Ii, Hh = [], [], []
    for _ in range(NBLK):
        j = rng.randrange(0, n - BLOCK + 1)
        Aa += ra[j:j + BLOCK]; Ii += ri[j:j + BLOCK]; Hh += dh[j:j + BLOCK]
    adj, close, hy = [1.0], [c0], [h0]
    for a, i, h in zip(Aa, Ii, Hh):
        adj.append(adj[-1] * (1 + a))
        close.append(close[-1] * (1 + i))
        hy.append(max(hy[-1] + h, HY_FLOOR))
    return adj, close, hy


K0, K1 = BLOCK, BLOCK + YEARS * 252
BDATES = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(K1 + BLOCK)]
BME = list(range(K0 + MONTH, K1 + 1, MONTH))       # 합성 월말 (21일)


def boot_dca(eq, N):
    """경로 안 N년 창: 시작 K0 + y*252 (y = 0..27-N), 21일마다 100 적립."""
    P = [0.0]
    for m in BME:
        P.append(P[-1] + 1.0 / eq[m])
    out = []
    for y in range(0, YEARS - N + 1):
        i, j = K0 + y * 252, K0 + y * 252 + N * 252
        a, b = bisect_right(BME, i), bisect_right(BME, j)
        out.append(eq[j] * (P[b] - P[a]) / (b - a))
    return out


BOOT = {nm: [] for nm in BOOT_RULES + ['검증 m=1 비용0']}
for pi in range(N_C):
    adj, close, hy = boot_path(rng)
    ms, ma = ma_state_list(close)
    hs = hy_state_list(hy)
    exp01 = [0 if (m or h) else 1 for m, h in zip(ms, hs)]
    for nm in BOOT_RULES + ['검증 m=1 비용0']:
        rule = RES[nm]['rule'] if nm in RES else dict(typ='S0', m=1)
        expm = overlay(exp01, close, ma, rule)
        eq, n_sw, _ = sim_m(adj, expm, 0.0 if nm == '검증 m=1 비용0' else COST)
        sub = [v / eq[K0] for v in eq[K0:K1]]
        mm = metrics(BDATES[K0:K1], sub)
        BOOT[nm].append({'cagr': mm['cagr'], 'mdd': mm['mdd'], 'calmar': mm['calmar'], 'avg_m': avg_m(expm, K0), 'n_sw': n_sw,
                         'dca7': boot_dca(eq, 7), 'dca20': boot_dca(eq, 20)})
    if pi % 100 == 99:
        print(f"  부트스트랩 {pi+1}/{N_C} {time.time()-T_START:.0f}초")
print(f"부트스트랩 완료 {time.time()-T_START:.1f}초")

BSTAT = {}
for nm, rows in BOOT.items():
    c = [r['cagr'] for r in rows]; m = [r['mdd'] for r in rows]; k = [r['calmar'] for r in rows]
    base_k = [r['calmar'] for r in BOOT['S0 m=1 고정']]
    d7 = [x for r in rows for x in r['dca7']]; d20 = [x for r in rows for x in r['dca20']]
    BSTAT[nm] = {'cagr': (q(c, 0.5), q(c, 0.1), min(c)), 'mdd': (q(m, 0.5), q(m, 0.1), min(m)), 'calmar_med': q(k, 0.5),
                 'lose': sum(1 for a, b in zip(k, base_k) if a < b) / len(k), 'mdd30': sum(1 for x in m if x < -0.30) / len(m),
                 'avg_m': q([r['avg_m'] for r in rows], 0.5), 'n_sw': q([r['n_sw'] for r in rows], 0.5),
                 'dca7': (min(d7), q(d7, 0.5), q(d7, 0.1)), 'dca20': (min(d20), q(d20, 0.5), q(d20, 0.1))}
for nm in JUDGE:
    if nm in BSTAT:
        JUDGE[nm]['p4v'] = BSTAT[nm]['lose']
        JUDGE[nm]['p4'] = BSTAT[nm]['lose'] <= 0.20

# ---------------------------------------------------------------- 보고서
pc = lambda v: f"{v*100:.1f}%"
pc2 = lambda v: f"{v*100:.2f}%"
OX = lambda b: 'O' if b else 'X'
L = ['# 23단계. 상태별 배수 전환 — 룰 신호 고정, 사고파는 물건만 바꿈', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호(MA200 15/15 · HY 126/1.0/5/20, 신호 ^NDX) 그대로 · 자산 QQQ 1999-04-01~ · 2011-09-01~ 병기 · 체결 다음 날 종가 · 이자 0 · 비용 왕복 0.1% · 룰 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
     '> **2배 · 3배는 환산값**: QQQ 일간 수익률 ×2 · ×3 (운용보수 · 차입금리 · 스왑비용 없음). 실제 QLD/TQQQ 보다 **유리한 근사**이며 2010 이전 TQQQ · 2006 이전 QLD 는 실제 가격이 없음. 아래 모든 2배 · 3배 숫자는 이 환산값.', '',
     '## 돌리기 전에 정한 것', '',
     '1. **신호**: 현행 룰의 보유/방어 신호를 전 기간 한 번 계산하고 고정. 2011-09~ 는 같은 곡선을 그 날부터 자른 것(상태 연속).',
     '2. **비용**: 룰 매수 · 매도 각 0.05%(왕복 0.1%, 이전 단계와 동일) · 배수 전환(m→m′, 둘 다 >0) 은 매도+매수 한 왕복 = 0.1%. 배수 전환도 신호 다음 날 종가 체결.',
     f"3. **T개월** = T×{MONTH} 거래일(복귀 신호일부터). **S2 의 T** = 같은 m_hi 의 S1 최선 T(1999~ Calmar). **피한 낙폭 D** = 방어 구간 지수(^NDX) 최저 종가 ÷ 매도 신호일 종가 − 1.",
     '4. **S3**: 매 보유일 종가 vs 200일선×(1+Y%) 로 그날 배수 결정(히스테리시스 없음 → 전환 잦을 수 있음, 횟수 그대로 보고). **S4**: 복귀 때 m=2, 지수 종가가 복귀 신호일까지의 최고 종가(직전 고점) 이상이 되면 m=1 로 내려가 다음 복귀까지 유지.',
     '5. **자료 시작(1999-04-01) 때 이미 보유 중**이면 복귀 사건이 없으므로 S1 · S2 · S4 는 m=1, S3 는 그날 거리로 결정.',
     f"6. **경계 확장**: T {GRID_T} → {EXT_T[0]} / {EXT_T[1]}, X {GRID_X} → {EXT_X[0]} / {EXT_X[1]}, Y {GRID_Y} → {EXT_Y[0]:g} / {EXT_Y[1]} (최선이 격자 끝이면 그쪽 한 칸). m_hi ∈ {{2, 3}} 는 확장 없음(4배 환산은 정의하지 않음).",
     '7. **모양**: 축 위 Calmar(1999~, 비용 0.1%) 가 범위 0.05 이하 = 고원 · 단조 · 봉우리(안쪽 최대) · 혼합. **③ 고원 판정** = 같은 유형에서 파라미터 하나만 한 칸 다른 이웃(T/X/Y 양옆 + m_hi 반대값) 중 절반 이상이 ① 충족. S4 는 파라미터가 없어 ③ 해당 없음(통과로 둠).',
     '8. **평균 배수** = 보유일(m>0) 평균 m. **전환 횟수** = 보유 중 배수 변경 건수(룰 매수 · 매도 제외, 룰 매도 횟수는 별도 열).',
     '9. **같은 MDD 혼합**: 보유 때 고정 m_eff(QQQ 와 2배 환산을 섞어 매일 유지한 것과 같음) 를 0.50~3.00 까지 0.01 간격으로 돌려 MDD 곡선을 만들고, 룰의 MDD 에 해당하는 m_eff 와 CAGR 을 선형 보간. 명세의 범위는 m 1~2 — 벗어나면 "참고" 표식(⑤ 는 그 값으로 판정).',
     '10. **사건표**: 보유 구간(복귀 체결일 → 매도 체결일) 전부. **실패(재이탈)** = 구간 QQQ(m=1) 수익 < 0. 구간 수익은 각 룰 평가액 곡선의 체결일 간 비율.',
     f"11. **부트스트랩**: 22단계 C 와 같은 기계 · 같은 seed({SEED}) 로 QQQ 252일 블록 27년 경로 {N_C}개(22단계가 SPY 를 먼저 뽑은 난수까지 그대로 소모해 **같은 경로**). 비용 0.1%. 대상 = S0 세 가지 + 1999~ Calmar 상위 3룰 + ①②③ 통과 룰. **④** = 같은 경로에서 룰 Calmar < m=1 고정 Calmar 인 경로 비율 ≤ 20%. 검증행 = m=1 비용 0 (22단계 C 룰 QQQ 와 같아야 함).",
     f"12. **적립**: 실측은 10단계 방식(시작일 뒤 매월 말 100 적립 · N년 뒤 평가 ÷ 원금 · 매 거래일 시작) 7년 · 20년 · 1999~ (20년 창은 시작 1999-04~{add_years(DS[-1], -20):%Y-%m}). 부트스트랩은 경로 안에서 1년 간격 시작(7년 창 21개 · 20년 창 8개/경로, 합성 월말 = 21일) 을 전 경로 합쳐 최악 / 중앙.",
     '13. **채택 기준 ①②⑤** 는 1999~ · 비용 0.1% 로 판정, 2011~ 는 참고.', '',
     f"**표본 검증**: S0 m=1 비용 0 = {pc2(CHECK0['cagr'])} / {pc(CHECK0['mdd'])} / Calmar {CHECK0['calmar']:.2f} (21단계 T0 QQQ 13.46% / −18.4% / 0.73 과 같아야 함) · "
     f"부트스트랩 검증행 m=1 비용 0: CAGR 중앙 {pc(BSTAT['검증 m=1 비용0']['cagr'][0])} / 하위 10% {pc(BSTAT['검증 m=1 비용0']['cagr'][1])} / 최악 {pc(BSTAT['검증 m=1 비용0']['cagr'][2])} · MDD {pc(BSTAT['검증 m=1 비용0']['mdd'][0])} / {pc(BSTAT['검증 m=1 비용0']['mdd'][1])} / {pc(BSTAT['검증 m=1 비용0']['mdd'][2])} (22단계 C 룰 QQQ 10.0 / 5.8 / 1.3% · −32.5 / −45.2 / −71.2% 와 같아야 함)", '']

# 1 성적표
for ptitle, key, swk, avk, d7k in (('1999-04-01~', 'full', 'n_sw', 'avg_m', 'dca7'), ('2011-09-01~ (참고)', 'late', 'n_sw11', 'avg_m11', 'dca7_11')):
    L += [f"## 1. 성적표 — {ptitle}", '',
          '| 룰 | CAGR | MDD | Calmar | 평균 배수 | 전환 횟수 | 룰 매도 | 최장침수 | 적립 7년 최악 / 중앙 | 적립 20년 최악 / 중앙 |' if key == 'full' else
          '| 룰 | CAGR | MDD | Calmar | 평균 배수 | 전환 횟수 | 최장침수 | 적립 7년 최악 / 중앙 |',
          '|---|---|---|---|---|---|---|---|---|---|' if key == 'full' else '|---|---|---|---|---|---|---|---|']
    for nm in ORDER:
        r = RES[nm]; f = r[key]
        uw = f"{f['uw_years']:.1f}년" + ('(진행중)' if f['uw_ongoing'] else '')
        bold = '**' if nm in TOP3 or nm == 'S0 m=1 고정' else ''
        if key == 'full':
            L.append(f"| {bold}{nm}{bold} | {pc2(f['cagr'])} | {pc(f['mdd'])} | {f['calmar']:.2f} | {r[avk]:.2f} | {r[swk]} | {r['n_sell']} | {uw} | {r['dca7'][0]:.2f} / {r['dca7'][1]:.2f} | {r['dca20'][0]:.2f} / {r['dca20'][1]:.2f} |")
        else:
            L.append(f"| {bold}{nm}{bold} | {pc2(f['cagr'])} | {pc(f['mdd'])} | {f['calmar']:.2f} | {r[avk]:.2f} | {r[swk]} | {uw} | {r[d7k][0]:.2f} / {r[d7k][1]:.2f} |")
    L.append('')
L += [f"적립 창 수(1999~): 7년 {BASE['dca7'][2]}개 · 20년 {BASE['dca20'][2]}개 · 2011~ 7년 {BASE['dca7_11'][2]}개. 굵게 = m=1 고정과 Calmar 상위 3룰.", '']

# 7 축별 모양 (성적표 바로 아래)
L += ['## 7. 축별 모양 (1999~ Calmar)', '', '| 축 | 격자값 → Calmar | 모양 | 확장 |', '|---|---|---|---|']
for title, names, shp, note, vals in AXES:
    L.append(f"| {title} | " + ' · '.join(f"{v:g}→{RES[n]['full']['calmar']:.2f}" for v, n in zip(vals, names)) + f" | {shp} | {note or '—'} |")
L.append('')

# 2 같은 MDD 혼합
L += ['## 2. 같은 MDD 비교 — 전환 룰 vs 고정 배수 혼합(1999~)', '',
      f"혼합 곡선(보유 때 고정 m_eff): " + ' · '.join(f"m={m:.2f} MDD {pc(d)} CAGR {pc(c)}" for m, d, c in MIX if abs(m * 100 - round(m * 100)) < 1e-9 and round(m * 100) % 25 == 0), '',
      '| 룰 | MDD | CAGR | 같은 MDD 의 고정 m_eff | 혼합 CAGR | 룰 − 혼합 | ⑤ |', '|---|---|---|---|---|---|---|']
for nm in ORDER:
    r = RES[nm]; f = r['full']
    m_eff, mc, tag = mix_match(f['mdd'])
    if r['rule']['typ'] == 'S0':
        L.append(f"| {nm} | {pc(f['mdd'])} | {pc2(f['cagr'])} | {m_eff:.2f}{(' ' + tag) if tag else ''} | {pc2(mc)} | {pc2(f['cagr']-mc)} | (기준) |" if mc is not None else f"| {nm} | {pc(f['mdd'])} | {pc2(f['cagr'])} | {tag} | — | — | — |")
    else:
        j = JUDGE[nm]
        L.append(f"| {nm} | {pc(f['mdd'])} | {pc2(f['cagr'])} | {m_eff:.2f}{(' ' + tag) if tag else ''} | {pc2(mc)} | {pc2(f['cagr']-mc)} | {OX(j['p5'])} |" if mc is not None else f"| {nm} | {pc(f['mdd'])} | {pc2(f['cagr'])} | {tag} | — | — | X |")
L.append('')

# 3 사건표
SHOW = ['S0 m=2 고정'] + [nm for nm in TOP3] + [nm for nm in ('S4 고점 회복까지 2',) if nm not in TOP3]
SHOW = list(dict.fromkeys(SHOW))
L += ['## 3. 사건표 — 보유 구간(복귀 체결일 → 매도 체결일) 전부 · 1999~', '',
      '각 룰 칸 = 진입 배수 → 구간 평균 배수 · 구간 수익(비용 포함). 실패 = QQQ 구간 수익 < 0. 피한 낙폭 = 직전 방어 구간 지수 최저 ÷ 매도 신호일 종가 − 1.', '',
      '| 복귀 체결 | 매도 체결 | 보유일 | 피한 낙폭 D | QQQ(m=1) 수익 | 실패 | ' + ' | '.join(SHOW) + ' |', '|---|---|---|---|---|---|' + '---|' * len(SHOW)]
for sg in SEGS:
    cells = []
    for nm in SHOW:
        r = RES[nm]
        em = r['expm'][sg['t']:sg['s']]
        held = [v for v in em if v > 0]
        cells.append(f"{em[0]} → {sum(held)/len(held):.2f} · {pc(r['eq'][sg['s']]/r['eq'][sg['b']]-1)}" if held else '—')
    L.append(f"| {sg['buy']}{' (자료 시작)' if sg['start'] else ''} | {sg['sell'] or '보유 중'} | {sg['days']} | {pc2(sg['D']) if sg['D'] is not None else '—'} | {pc(sg['ret'])} | {'**실패**' if sg['ret'] < 0 else ''} | " + ' | '.join(cells) + ' |')
fails = [sg for sg in SEGS if sg['ret'] < 0]
L += ['', f"- 보유 구간 {len(SEGS)}개 · 실패(재이탈) {len(fails)}개: " + ', '.join(f"{sg['buy']}({pc(sg['ret'])})" for sg in fails), '']

# 4 부트스트랩
L += [f"## 4. 부트스트랩 — 22단계 C 와 같은 QQQ 경로 {N_C}개 (252일 블록 · 27년 · 비용 0.1%)", '',
      '| 룰 | CAGR 중앙 / 하위 10% / 최악 | MDD 중앙 / 하위 10% / 최악 | Calmar 중앙 | MDD −30% 넘는 경로 | **m=1 고정보다 Calmar 낮은 경로(④)** | 평균 배수 중앙 | 전환 중앙 | 적립 7년 최악 / 하위 10% / 중앙 | 적립 20년 최악 / 하위 10% / 중앙 |', '|---|---|---|---|---|---|---|---|---|---|']
for nm in BOOT_RULES + ['검증 m=1 비용0']:
    b = BSTAT[nm]
    L.append(f"| {nm} | {pc(b['cagr'][0])} / {pc(b['cagr'][1])} / {pc(b['cagr'][2])} | {pc(b['mdd'][0])} / {pc(b['mdd'][1])} / {pc(b['mdd'][2])} | {b['calmar_med']:.2f} | {pc(b['mdd30'])} | "
             f"{'(기준)' if nm == 'S0 m=1 고정' else ('(검증행)' if nm.startswith('검증') else pc(b['lose']))} | {b['avg_m']:.2f} | {b['n_sw']:.0f} | {b['dca7'][0]:.2f} / {b['dca7'][2]:.2f} / {b['dca7'][1]:.2f} | {b['dca20'][0]:.2f} / {b['dca20'][2]:.2f} / {b['dca20'][1]:.2f} |")
L.append('')

# 5 적립 요약
L += ['## 5. 적립 7년 · 20년 최악 / 중앙 — 실측(1999~) 과 부트스트랩', '',
      '| 룰 | 실측 7년 최악 / 중앙 | 실측 20년 최악 / 중앙 | 부트 7년 최악 / 중앙 | 부트 20년 최악 / 중앙 |', '|---|---|---|---|---|']
for nm in BOOT_RULES:
    r, b = RES[nm], BSTAT[nm]
    L.append(f"| {nm} | {r['dca7'][0]:.2f} / {r['dca7'][1]:.2f} | {r['dca20'][0]:.2f} / {r['dca20'][1]:.2f} | {b['dca7'][0]:.2f} / {b['dca7'][1]:.2f} | {b['dca20'][0]:.2f} / {b['dca20'][1]:.2f} |")
L.append('')

# 판정
L += ['## 채택 기준 판정 (1999~ · 비용 0.1%)', '',
      f"기준 m=1 고정: Calmar {B_CAL:.2f} · MDD {pc(B_MDD)} (×1.3 = {pc(B_MDD*1.3)}). ① Calmar > m=1 ② MDD ≤ m=1×1.3 ③ 고원(이웃 절반 이상 ①) ④ 부트스트랩 m=1 보다 Calmar 낮은 경로 ≤ 20% ⑤ 같은 MDD 혼합보다 CAGR 높음.", '',
      '| 룰 | Calmar | MDD | ① | ② | ③ | ④ | ⑤ | 판정 |', '|---|---|---|---|---|---|---|---|---|']
CANDS = []
for nm in CAND_RULES:
    j = JUDGE[nm]; f = RES[nm]['full']
    p4 = '미측정' if j['p4'] is None else f"{OX(j['p4'])} ({pc(j['p4v'])})"
    allp = j['p1'] and j['p2'] and j['p3'] and (j['p4'] is True) and j['p5']
    if allp:
        CANDS.append(nm)
    L.append(f"| {nm} | {f['calmar']:.2f} | {pc(f['mdd'])} | {OX(j['p1'])} | {OX(j['p2'])} | {j['p3txt']} | {p4} | {OX(j['p5'])} | {'**후보**' if allp else '탈락'} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else ' → 현행 유지(룰 변경 없음)'), '']
# 유형별 떨어진 이유 (자동 집계)
L += ['### 유형별 떨어진 이유 (자동 집계 · 기준별 탈락 룰 수)', '', '| 유형 | 룰 수 | ① 탈락 | ② 탈락 | ③ 탈락 | ④ 탈락 | ⑤ 탈락 | 최선 Calmar |', '|---|---|---|---|---|---|---|---|']
for typ, label in (('S1', 'S1 복귀 후 기간'), ('S2', 'S2 피한 낙폭'), ('S3', 'S3 200일선 위'), ('S3r', 'S3역 200일선 아래'), ('S4', 'S4 고점 회복')):
    ns = [nm for nm in CAND_RULES if RES[nm]['rule']['typ'] == typ]
    if not ns:
        continue
    cnt = lambda k: sum(1 for nm in ns if JUDGE[nm][k] is False)
    best = max(ns, key=lambda nm: RES[nm]['full']['calmar'])
    L.append(f"| {label} | {len(ns)} | {cnt('p1')} | {cnt('p2')} | {cnt('p3')} | {cnt('p4')} (측정 {sum(1 for nm in ns if JUDGE[nm]['p4'] is not None)}) | {cnt('p5')} | {RES[best]['full']['calmar']:.2f} ({best}) |")
L += ['', f"실행 {time.time()-T_START:.0f}초", '']

BASE_DIR = Path(__file__).resolve().parent
write_md(BASE_DIR / 'STAGE23_MULTIPLIER.md', L)
json.dump({'rules': {nm: {'rule': RES[nm]['rule'], 'full': {k: v for k, v in RES[nm]['full'].items() if k != 'uw_span'}, 'late': {k: v for k, v in RES[nm]['late'].items() if k != 'uw_span'},
                          'avg_m': RES[nm]['avg_m'], 'n_sw': RES[nm]['n_sw'], 'n_sell': RES[nm]['n_sell'], 'dca7': RES[nm]['dca7'], 'dca20': RES[nm]['dca20'], 'judge': JUDGE.get(nm)} for nm in ORDER},
           'axes': [(t, n, s, no, v) for t, n, s, no, v in AXES], 'top3': TOP3, 'cands': CANDS, 'boot': BSTAT, 'check0': {k: v for k, v in CHECK0.items() if k != 'uw_span'},
           'segments': [{k: (str(v) if isinstance(v, dt.date) else v) for k, v in sg.items()} for sg in SEGS], 'mix': MIX},
          open(BASE_DIR / 'stage23_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"끝 {time.time()-T_START:.1f}초")
