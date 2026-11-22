# -*- coding: utf-8 -*-
"""22단계. 과적합 검증 — 숫자가 아니라 구조가 버티는가 -> STAGE22_OVERFIT.md
A 워크포워드(학습 8년 → 검증 2년, 2년 전진; 격자 MA{150,200,250}×확인{10,15,20}×HY마진{0.75,1.0,1.25})
B 파라미터 교란(7개 ±30% 균등 500회, ±15%/±50% 각 200회)
C 블록 부트스트랩(지수·자산·HY 같은 날짜 252일 블록, 27년 경로 1,000개)
대상 현행 룰 vs B&H, SPY·QQQ. 사용: py -3.11 -B stage22_overfit.py [--sample]"""
import datetime as dt
import json
import math
import random
import sys
import time
from collections import deque
from mahy_lib import *

SAMPLE = '--sample' in sys.argv
T_START = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
START = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1)}
SYMS = ['SPY', 'QQQ']
IDX = {'SPY': '^GSPC', 'QQQ': '^NDX'}
CUR = dict(ma=200, S=15, B=15, win=126, margin=1.0, ne=5, nx=20)
LAG = 20
SEED = 20261110
GRID = [(ma, c, mg) for ma in (150, 200, 250) for c in (10, 15, 20) for mg in (0.75, 1.0, 1.25)]
TRAIN, TEST, STEP = 8, 2, 2
N_B = (10, 4, 4) if SAMPLE else (500, 200, 200)
N_C = (5, 3) if SAMPLE else (1000, 300)
BLOCK, YEARS = 252, 27
HY_FLOOR = 1.0


def rmin(vals, n):
    """O(n) 롤링 최소 (deque)."""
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


def hy_state_list(vals, win, margin, ne, nx, lag=LAG):
    tr = rmin(vals, win)
    raw = [False if (tr[i] is None or i < lag) else ((v - tr[i]) >= margin and v > vals[i - lag]) for i, v in enumerate(vals)]
    return confirm_asym(raw, ne, nx)


def ma_state_list(close, ma, S, B):
    m = rolling_mean(close, ma)
    below = [(c < mm) if mm is not None else False for c, mm in zip(close, m)]
    st = confirm_asym(below, S, B)
    return [s if mm is not None else False for s, mm in zip(st, m)]


def exposure_real(sym, p, start=None):
    """실제 데이터 · 원 룰과 같은 달력(지수 · HY 각자 달력 → 자산 날짜 ffill). -> (ds, adj, exp)"""
    start = start or START[sym]
    ds, adj = A_[sym].slice(start)
    idx_d, idx_c = sig[IDX[sym]]
    ms = ma_state_list(idx_c, p['ma'], p['S'], p['B'])
    hs = hy_state_list(hv, p['win'], p['margin'], p['ne'], p['nx'])
    ma_def = ffill_lookup(dict(zip(idx_d, ms)), ds, False)
    hy_def = ffill_lookup(dict(zip(hd, hs)), ds, False)
    return ds, adj, [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]


def slice_metrics(ds, eq, a, b):
    i0 = next(i for i, d in enumerate(ds) if d >= a)
    i1 = next((i for i, d in enumerate(ds) if d >= b), len(ds))
    sub = [v / eq[i0] for v in eq[i0:i1]]
    return metrics(ds[i0:i1], sub), i0, i1


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def q(vals, p):
    s = sorted(vals)
    k = (len(s) - 1) * p
    f, c = int(math.floor(k)), int(math.ceil(k))
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


def corr(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx > 0 and sy > 0 else float('nan')


# ---------------------------------------------------------------- 기준
BASE, BH = {}, {}
for s in SYMS:
    ds, adj, exp = exposure_real(s, CUR)
    eq, tr = simulate(ds, adj, exp)
    BASE[s] = {'ds': ds, 'adj': adj, 'eq': eq, 'm': metrics(ds, eq), 'tr': tr}
    _, bheq, bhm = buy_hold(A_[s], START[s])
    BH[s] = {'eq': bheq, 'm': bhm}
print('기준 재현:', ' · '.join(f"{s} 룰 {BASE[s]['m']['calmar']:.2f} / B&H {BH[s]['m']['calmar']:.2f}" for s in SYMS))

# ---------------------------------------------------------------- A 워크포워드
FULL_EQ = {}   # (sym, ma, c, mg) -> eq (전 기간, 한 번만)
for s in SYMS:
    for ma, c, mg in GRID:
        ds, adj, exp = exposure_real(s, dict(CUR, ma=ma, S=c, B=c, margin=mg))
        FULL_EQ[(s, ma, c, mg)], _ = simulate(ds, adj, exp)
print(f"A 격자 {len(GRID)}×2 완료 {time.time()-T_START:.1f}초")


def walk_forward(sym, train_y, test_y=TEST, step_y=STEP, min_test_y=1.0):
    ds = BASE[sym]['ds']
    end = ds[-1]
    folds = []
    k = 0
    while True:
        a = add_years(START[sym], step_y * k)
        b = add_years(a, train_y)
        c = min(add_years(b, test_y), end + dt.timedelta(days=1))
        if (c - b).days < 365 * min_test_y:
            break
        folds.append((a, b, c))
        k += 1
    rows = []
    oos_sel, oos_fix, oos_bh = [1.0], [1.0], [1.0]
    oos_dates = []
    for a, b, c in folds:
        best, best_c = None, -1e9
        for g in GRID:
            m, _, _ = slice_metrics(ds, FULL_EQ[(sym,) + g], a, b)
            if m['calmar'] > best_c:
                best, best_c = g, m['calmar']
        fix_train, _, _ = slice_metrics(ds, FULL_EQ[(sym, 200, 15, 1.0)], a, b)
        m_sel, i0, i1 = slice_metrics(ds, FULL_EQ[(sym,) + best], b, c)
        m_fix, _, _ = slice_metrics(ds, FULL_EQ[(sym, 200, 15, 1.0)], b, c)
        m_bh, _, _ = slice_metrics(ds, BH[sym]['eq'], b, c)
        rows.append({'train': (a, b), 'test': (b, c), 'sel': best, 'train_c': best_c, 'train_fix_c': fix_train['calmar'],
                     'test_sel': m_sel, 'test_fix': m_fix, 'test_bh': m_bh})
        e_sel, e_fix, e_bh = FULL_EQ[(sym,) + best], FULL_EQ[(sym, 200, 15, 1.0)], BH[sym]['eq']
        for i in range(i0, i1):
            if i == 0:
                continue
            oos_sel.append(oos_sel[-1] * e_sel[i] / e_sel[i - 1])
            oos_fix.append(oos_fix[-1] * e_fix[i] / e_fix[i - 1])
            oos_bh.append(oos_bh[-1] * e_bh[i] / e_bh[i - 1])
            oos_dates.append(ds[i])
    oos_dates = [ds[next(i for i, d in enumerate(ds) if d >= folds[0][1]) - 1]] + oos_dates
    oos = {'sel': metrics(oos_dates, oos_sel), 'fix': metrics(oos_dates, oos_fix), 'bh': metrics(oos_dates, oos_bh), 'span': (oos_dates[0], oos_dates[-1])}
    return rows, oos


WF = {s: walk_forward(s, TRAIN) for s in SYMS}
WF_SENS = {(s, ty): walk_forward(s, ty)[1] for s in SYMS for ty in (6, 10)}
print(f"A 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- B 파라미터 교란
rng = random.Random(SEED)
PNAMES = ['ma', 'S', 'B', 'win', 'margin', 'ne', 'nx']


def draw(pct):
    f = lambda v: v * (1 + rng.uniform(-pct, pct))
    p = {'ma': max(20, int(round(f(200)))), 'S': max(1, int(round(f(15)))), 'B': max(1, int(round(f(15)))),
         'win': max(10, int(round(f(126)))), 'margin': f(1.0), 'ne': max(1, int(round(f(5)))), 'nx': max(1, int(round(f(20))))}
    return p


def perturb(pct, n):
    rows = []
    for _ in range(n):
        p = draw(pct)
        hs = hy_state_list(hv, p['win'], p['margin'], p['ne'], p['nx'])
        hy_map = dict(zip(hd, hs))
        r = {'p': p}
        for s in SYMS:
            ds, adj = BASE[s]['ds'], BASE[s]['adj']
            idx_d, idx_c = sig[IDX[s]]
            ms = ma_state_list(idx_c, p['ma'], p['S'], p['B'])
            ma_def = ffill_lookup(dict(zip(idx_d, ms)), ds, False)
            hy_def = ffill_lookup(hy_map, ds, False)
            exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
            eq, tr = simulate(ds, adj, exp)
            r[s] = metrics(ds, eq)
            r[s]['n_tr'] = len(tr)
        rows.append(r)
    return rows


PB = {0.30: perturb(0.30, N_B[0]), 0.15: perturb(0.15, N_B[1]), 0.50: perturb(0.50, N_B[2])}
print(f"B 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- C 블록 부트스트랩
rng_c = random.Random(SEED + 1)


def path_inputs(sym):
    """자산 달력 기준 (자산 수익률, 지수 수익률, HY 변화) 배열 + 시작값."""
    ds, adj = BASE[sym]['ds'], BASE[sym]['adj']
    idx_d, idx_c = sig[IDX[sym]]
    ic = ffill_lookup(dict(zip(idx_d, idx_c)), ds, None)
    hy = ffill_lookup(dict(zip(hd, hv)), ds, None)
    ra = [adj[i] / adj[i - 1] - 1 for i in range(1, len(ds))]
    ri = [ic[i] / ic[i - 1] - 1 for i in range(1, len(ds))]
    dh = [hy[i] - hy[i - 1] for i in range(1, len(ds))]
    return ra, ri, dh, ic[0], hy[0]


PI = {s: path_inputs(s) for s in SYMS}


def boot_path(sym, block, nblocks, rng):
    ra, ri, dh, c0, h0 = PI[sym]
    n = len(ra)
    A, I, H = [], [], []
    for _ in range(nblocks):
        j = rng.randrange(0, n - block + 1)
        A += ra[j:j + block]
        I += ri[j:j + block]
        H += dh[j:j + block]
    adj, close, hy = [1.0], [c0], [h0]
    floor_hits = 0
    for a, i, h in zip(A, I, H):
        adj.append(adj[-1] * (1 + a))
        close.append(close[-1] * (1 + i))
        v = hy[-1] + h
        if v < HY_FLOOR:
            v, floor_hits = HY_FLOOR, floor_hits + 1
        hy.append(v)
    return adj, close, hy, floor_hits


def run_path(sym, block, rng, warm=BLOCK, years=YEARS):
    nblocks = math.ceil(years * 252 / block) + math.ceil(warm / block)
    adj, close, hy, fh = boot_path(sym, block, nblocks, rng)
    ms = ma_state_list(close, CUR['ma'], CUR['S'], CUR['B'])
    hs = hy_state_list(hy, CUR['win'], CUR['margin'], CUR['ne'], CUR['nx'])
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ms, hs)]
    n = len(adj)
    dates = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(n)]
    eq, tr = simulate(dates, adj, exp)
    k0 = warm
    k1 = min(n, warm + years * 252)
    sub = lambda v: [x / v[k0] for x in v[k0:k1]]
    out = {'rule': metrics(dates[k0:k1], sub(eq)), 'bh': metrics(dates[k0:k1], sub(adj)), 'n_tr': sum(1 for t in tr if t[0] >= dates[k0]),
           'floor': fh / n, 'hy_max': max(hy), 'hy_min': min(hy)}
    if sym == 'QQQ':
        adj2 = [1.0]
        for i in range(1, n):
            adj2.append(adj2[-1] * (1 + 2 * (adj[i] / adj[i - 1] - 1)))
        eq2, _ = simulate(dates, adj2, exp)
        out['rule2x'] = metrics(dates[k0:k1], sub(eq2))
        out['bh2x'] = metrics(dates[k0:k1], sub(adj2))
    return out


BOOT = {s: [run_path(s, BLOCK, rng_c) for _ in range(N_C[0])] for s in SYMS}
BOOT_SENS = {(s, bl): [run_path(s, bl, rng_c) for _ in range(N_C[1])] for s in SYMS for bl in (126, 504)}
# 원 데이터를 같은 기계(자산 달력)로 돌린 참조
REF = {}
for s in SYMS:
    ra, ri, dh, c0, h0 = PI[s]
    adj, close, hy = [1.0], [c0], [h0]
    for a, i, h in zip(ra, ri, dh):
        adj.append(adj[-1] * (1 + a)); close.append(close[-1] * (1 + i)); hy.append(hy[-1] + h)
    ms = ma_state_list(close, 200, 15, 15)
    hs = hy_state_list(hy, 126, 1.0, 5, 20)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ms, hs)]
    eq, _ = simulate(BASE[s]['ds'], adj, exp)
    REF[s] = metrics(BASE[s]['ds'], eq)
print(f"C 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- 보고서
pc = lambda v: f"{v*100:.1f}%"
L = ['# 22단계. 과적합 검증 — 숫자가 아니라 구조가 버티는가', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 현행 룰(MA200 · 15/15 · HY 126/1.0/5/20, 20일 전 비교 고정) · SPY 1997-07~ · QQQ 1999-04~ · 체결 다음 날 종가 · 이자 0 · 비용 0 · 룰 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 돌리기 전에 정한 것', '',
     '1. **A 폴드**: 자산 시작일부터 학습 8년 → 검증 2년, 2년씩 전진. 마지막 검증창은 데이터 끝까지(1년 이상이면 포함). 신호 상태는 전 기간 이력으로 계산한 뒤 창을 자르므로(워밍업 문제 없음) 창 시작 보유 상태 = 전날 신호. 학습창 최선 = 격자 27점 중 학습창 Calmar 최대. OOS 연결 = 각 검증창의 선택 룰 일간수익률을 이어 붙인 곡선. 민감도: 학습 6년 · 10년 병기(제가 정한 것).',
     '2. **B 7개 파라미터** = MA 기간 · 매도 확인 S · 매수 확인 B · HY 저점 창 · HY 마진 · HY 진입 지속 · HY 해제 지속(각각 ±p% 균등, 정수 반올림). "20일 전보다 높음" 의 20 은 고정(명세의 7개에 없음). 난수 seed 20261110. 민감도 = 파라미터 값과 Calmar 의 피어슨 상관.',
     f"3. **C 블록**: 자산 거래일 달력 위에 (자산 수익률, 신호 지수 수익률, HY 일간 변화) 를 같은 날짜로 묶어 252일 이동 블록 복원추출. 27년 = 27블록 + 앞에 워밍업 1블록(MA200 · HY 126일 창 채우기, 성적 계산에서 제외). HY 는 실제 시작값에서 변화를 누적하고 **바닥 {HY_FLOOR:.1f}%p** 에서 자름(음수 방지, 제가 정한 것 — 바닥에 닿은 날 비율 병기). 원 룰은 HY 자체 달력(채권 영업일)을 쓰므로 여기선 원 데이터를 같은 기계로 돌린 참조행을 둠. QLD 2배 환산 = QQQ 경로 일간 수익률 ×2(비용 · 금리 없음, 근사). 민감도: 블록 126 · 504일 각 300경로(제가 정한 것).",
     '4. **판정 문구**: "룰이 B&H 에 진다" = 같은 창/경로에서 룰 Calmar < B&H Calmar.', '',
     f"기준 재현(현행 룰 전 기간): SPY {BASE['SPY']['m']['cagr']*100:.2f}% / {BASE['SPY']['m']['mdd']*100:.1f}% / Calmar {BASE['SPY']['m']['calmar']:.2f} (B&H {BH['SPY']['m']['cagr']*100:.2f}% / {BH['SPY']['m']['mdd']*100:.1f}% / {BH['SPY']['m']['calmar']:.2f}) · QQQ {BASE['QQQ']['m']['cagr']*100:.2f}% / {BASE['QQQ']['m']['mdd']*100:.1f}% / {BASE['QQQ']['m']['calmar']:.2f} (B&H {BH['QQQ']['m']['cagr']*100:.2f}% / {BH['QQQ']['m']['mdd']*100:.1f}% / {BH['QQQ']['m']['calmar']:.2f})", '']

# A
L += ['## A. 워크포워드 (학습 8년 → 검증 2년)', '']
for s in SYMS:
    rows, oos = WF[s]
    L += [f"### {s} — 폴드 {len(rows)}개 · OOS {oos['span'][0]} ~ {oos['span'][1]}", '',
          '| 폴드 | 학습창 | 검증창 | 선택 (MA · 확인 · 마진) | 학습 Calmar 선택 / 고정 | 검증 Calmar 선택 / **고정** / B&H | 검증 CAGR 선택 / 고정 / B&H | 검증 MDD 선택 / 고정 / B&H |', '|---|---|---|---|---|---|---|---|']
    for k, r in enumerate(rows, 1):
        sel = r['sel']
        sel_txt = f"{sel[0]} · {sel[1]} · {sel[2]}" + (' (=현행)' if sel == (200, 15, 1.0) else '')
        L.append(f"| {k} | {r['train'][0]:%Y-%m} ~ {r['train'][1]:%Y-%m} | {r['test'][0]:%Y-%m} ~ {r['test'][1]:%Y-%m} | {sel_txt} | {r['train_c']:.2f} / {r['train_fix_c']:.2f} | "
                 f"{r['test_sel']['calmar']:.2f} / **{r['test_fix']['calmar']:.2f}** / {r['test_bh']['calmar']:.2f} | {pc(r['test_sel']['cagr'])} / {pc(r['test_fix']['cagr'])} / {pc(r['test_bh']['cagr'])} | {pc(r['test_sel']['mdd'])} / {pc(r['test_fix']['mdd'])} / {pc(r['test_bh']['mdd'])} |")
    n_same = sum(1 for r in rows if r['sel'] == (200, 15, 1.0))
    fix_beats_bh = sum(1 for r in rows if r['test_fix']['calmar'] > r['test_bh']['calmar'])
    sel_beats_fix = sum(1 for r in rows if r['test_sel']['calmar'] > r['test_fix']['calmar'] + 1e-9)
    L += ['', f"- 선택 = 현행인 폴드 {n_same}/{len(rows)} · 검증창에서 고정 > B&H {fix_beats_bh}/{len(rows)} · 재최적화 > 고정 {sel_beats_fix}/{len(rows)}",
          f"- **OOS 연결 성적(CAGR / MDD / Calmar)**: 재최적화 {pc(oos['sel']['cagr'])} / {pc(oos['sel']['mdd'])} / **{oos['sel']['calmar']:.2f}** · 고정 현행 {pc(oos['fix']['cagr'])} / {pc(oos['fix']['mdd'])} / **{oos['fix']['calmar']:.2f}** · B&H {pc(oos['bh']['cagr'])} / {pc(oos['bh']['mdd'])} / **{oos['bh']['calmar']:.2f}**", '']
L += ['### A 민감도 — 학습 기간 6 · 8 · 10년 (검증 2년 · 2년 전진) OOS 연결 Calmar: 재최적화 / 고정 / B&H', '', '| 자산 | 학습 6년 | 학습 8년 | 학습 10년 |', '|---|---|---|---|']
for s in SYMS:
    cells = []
    for ty in (6, 8, 10):
        o = WF[s][1] if ty == 8 else WF_SENS[(s, ty)]
        cells.append(f"{o['sel']['calmar']:.2f} / {o['fix']['calmar']:.2f} / {o['bh']['calmar']:.2f} ({o['span'][0]:%Y}~)")
    L.append(f"| {s} | " + ' | '.join(cells) + ' |')
L.append('')

# B
L += ['## B. 파라미터 교란 (전 기간 · 7개 독립 균등)', '']
BSTAT = {}
for pct in (0.30, 0.15, 0.50):
    rows = PB[pct]
    L += [f"### ±{int(pct*100)}% · {len(rows)}회", '', '| 자산 | 지표 | 현행 | 중앙 | 하위 10% | 최악 | Calmar < B&H 비율 | MDD > 30% 비율 | 매매수 중앙 |', '|---|---|---|---|---|---|---|---|---|']
    for s in SYMS:
        cs = [r[s]['calmar'] for r in rows]
        ms = [r[s]['mdd'] for r in rows]
        gs = [r[s]['cagr'] for r in rows]
        lose = sum(1 for c in cs if c < BH[s]['m']['calmar']) / len(cs)
        deep = sum(1 for m in ms if m < -0.30) / len(ms)
        BSTAT[(pct, s)] = {'lose': lose, 'deep': deep, 'med': q(cs, 0.5), 'p10': q(cs, 0.1), 'worst': min(cs)}
        L.append(f"| {s} | Calmar | {BASE[s]['m']['calmar']:.2f} | {q(cs, 0.5):.2f} | {q(cs, 0.1):.2f} | {min(cs):.2f} | **{lose*100:.1f}%** (B&H {BH[s]['m']['calmar']:.2f}) | **{deep*100:.1f}%** | {q([r[s]['n_tr'] for r in rows], 0.5):.0f} |")
        L.append(f"| {s} | MDD | {pc(BASE[s]['m']['mdd'])} | {pc(q(ms, 0.5))} | {pc(q(ms, 0.1))} | {pc(min(ms))} | | | |")
        L.append(f"| {s} | CAGR | {pc(BASE[s]['m']['cagr'])} | {pc(q(gs, 0.5))} | {pc(q(gs, 0.1))} | {pc(min(gs))} | | | |")
    L.append('')
L += ['### 파라미터별 Calmar 민감도 — 피어슨 상관(파라미터 값 ↔ Calmar), ±30% 500회 (괄호 ±50%)', '', '| 파라미터 | 현행 | ±30% 범위 | SPY | QQQ |', '|---|---|---|---|---|']
RANGE = {'ma': (140, 260), 'S': (11, 20), 'B': (11, 20), 'win': (88, 164), 'margin': (0.7, 1.3), 'ne': (4, 6), 'nx': (14, 26)}
for pn in PNAMES:
    cells = []
    for s in SYMS:
        c30 = corr([r['p'][pn] for r in PB[0.30]], [r[s]['calmar'] for r in PB[0.30]])
        c50 = corr([r['p'][pn] for r in PB[0.50]], [r[s]['calmar'] for r in PB[0.50]])
        cells.append(f"{c30:+.2f} ({c50:+.2f})")
    L.append(f"| {pn} | {CUR[pn]} | {RANGE[pn][0]}~{RANGE[pn][1]} | " + ' | '.join(cells) + ' |')
L.append('')
# 최악 10개
L += ['### ±30% 에서 Calmar 최악 10회 (QQQ 기준) — 어느 파라미터가 깨뜨리나', '', '| QQQ Calmar | SPY Calmar | MA | S | B | win | margin | ne | nx |', '|---|---|---|---|---|---|---|---|---|']
for r in sorted(PB[0.30], key=lambda r: r['QQQ']['calmar'])[:10]:
    p = r['p']
    L.append(f"| {r['QQQ']['calmar']:.2f} | {r['SPY']['calmar']:.2f} | {p['ma']} | {p['S']} | {p['B']} | {p['win']} | {p['margin']:.2f} | {p['ne']} | {p['nx']} |")
L.append('')

# C
L += ['## C. 블록 부트스트랩 (252일 블록 · 27년 경로 · 고정 룰 vs B&H)', '']
CSTAT = {}
for s in SYMS:
    rows = BOOT[s]
    diff = [r['rule']['calmar'] - r['bh']['calmar'] for r in rows]
    lose = sum(1 for d in diff if d < 0) / len(diff)
    rm = [r['rule']['mdd'] for r in rows]
    bm = [r['bh']['mdd'] for r in rows]
    rc = [r['rule']['calmar'] for r in rows]
    bc = [r['bh']['calmar'] for r in rows]
    CSTAT[s] = {'lose': lose, 'diff_med': q(diff, 0.5), 'diff_p10': q(diff, 0.1), 'rule_mdd_med': q(rm, 0.5), 'rule_mdd_p10': q(rm, 0.1), 'rule_mdd_worst': min(rm)}
    L += [f"### {s} — 경로 {len(rows)}개 · 참조(원 데이터, 같은 기계) 룰 Calmar {REF[s]['calmar']:.2f} / MDD {pc(REF[s]['mdd'])} (원 룰 {BASE[s]['m']['calmar']:.2f} / {pc(BASE[s]['m']['mdd'])})", '',
          '| 지표 | 중앙 | 하위 10% | 최악 | 상위 10% |', '|---|---|---|---|---|',
          f"| 룰 − B&H Calmar 차이 | {q(diff, 0.5):+.2f} | {q(diff, 0.1):+.2f} | {min(diff):+.2f} | {q(diff, 0.9):+.2f} |",
          f"| 룰 Calmar | {q(rc, 0.5):.2f} | {q(rc, 0.1):.2f} | {min(rc):.2f} | {q(rc, 0.9):.2f} |",
          f"| B&H Calmar | {q(bc, 0.5):.2f} | {q(bc, 0.1):.2f} | {min(bc):.2f} | {q(bc, 0.9):.2f} |",
          f"| 룰 MDD | {pc(q(rm, 0.5))} | {pc(q(rm, 0.1))} | {pc(min(rm))} | {pc(q(rm, 0.9))} |",
          f"| B&H MDD | {pc(q(bm, 0.5))} | {pc(q(bm, 0.1))} | {pc(min(bm))} | {pc(q(bm, 0.9))} |",
          f"| 룰 CAGR | {pc(q([r['rule']['cagr'] for r in rows], 0.5))} | {pc(q([r['rule']['cagr'] for r in rows], 0.1))} | {pc(min(r['rule']['cagr'] for r in rows))} | {pc(q([r['rule']['cagr'] for r in rows], 0.9))} |",
          f"| B&H CAGR | {pc(q([r['bh']['cagr'] for r in rows], 0.5))} | {pc(q([r['bh']['cagr'] for r in rows], 0.1))} | {pc(min(r['bh']['cagr'] for r in rows))} | {pc(q([r['bh']['cagr'] for r in rows], 0.9))} |"]
    if s == 'QQQ':
        r2 = [r['rule2x']['mdd'] for r in rows]
        b2 = [r['bh2x']['mdd'] for r in rows]
        c2 = [r['rule2x']['calmar'] for r in rows]
        L += [f"| **QLD 2배 환산 룰 MDD** | {pc(q(r2, 0.5))} | {pc(q(r2, 0.1))} | {pc(min(r2))} | {pc(q(r2, 0.9))} |",
              f"| 2배 환산 B&H MDD | {pc(q(b2, 0.5))} | {pc(q(b2, 0.1))} | {pc(min(b2))} | {pc(q(b2, 0.9))} |",
              f"| 2배 환산 룰 Calmar | {q(c2, 0.5):.2f} | {q(c2, 0.1):.2f} | {min(c2):.2f} | {q(c2, 0.9):.2f} |"]
        g2 = [r['rule2x']['cagr'] for r in rows]
        gb2 = [r['bh2x']['cagr'] for r in rows]
        L += [f"| **QLD 2배 환산 룰 CAGR** | {pc(q(g2, 0.5))} | {pc(q(g2, 0.1))} | {pc(min(g2))} | {pc(q(g2, 0.9))} |",
              f"| 2배 환산 B&H CAGR | {pc(q(gb2, 0.5))} | {pc(q(gb2, 0.1))} | {pc(min(gb2))} | {pc(q(gb2, 0.9))} |"]
        CSTAT[s]['cagr2x_med'], CSTAT[s]['cagr2x_p10'], CSTAT[s]['cagr2x_worst'] = q(g2, 0.5), q(g2, 0.1), min(g2)
        CSTAT[s]['mdd2x_med'] = q(r2, 0.5)
        CSTAT[s]['mdd2x_p10'] = q(r2, 0.1)
        CSTAT[s]['mdd2x_worst'] = min(r2)
        CSTAT[s]['mdd2x_over30'] = sum(1 for m in r2 if m < -0.30) / len(r2)
    CSTAT[s]['cagr_med'], CSTAT[s]['cagr_p10'], CSTAT[s]['cagr_worst'] = q([r['rule']['cagr'] for r in rows], 0.5), q([r['rule']['cagr'] for r in rows], 0.1), min(r['rule']['cagr'] for r in rows)
    L += ['', f"- **룰이 지는 비율(Calmar) {lose*100:.1f}%** · 룰 MDD > 30% 비율 {sum(1 for m in rm if m < -0.30)/len(rm)*100:.1f}% · 매매수 중앙 {q([r['n_tr'] for r in rows], 0.5):.0f} · HY 바닥 닿은 날 비율 중앙 {q([r['floor'] for r in rows], 0.5)*100:.2f}% (최대 {max(r['floor'] for r in rows)*100:.1f}%) · HY 경로 최고 중앙 {q([r['hy_max'] for r in rows], 0.5):.1f}", '']
L += ['### C 민감도 — 블록 길이 126 · 252 · 504일: 룰이 지는 비율 / 룰−B&H Calmar 차 중앙 / 룰 MDD 중앙', '', '| 자산 | 126일 (300) | 252일 (1000) | 504일 (300) |', '|---|---|---|---|']
for s in SYMS:
    cells = []
    for bl in (126, 252, 504):
        rows = BOOT[s] if bl == 252 else BOOT_SENS[(s, bl)]
        diff = [r['rule']['calmar'] - r['bh']['calmar'] for r in rows]
        cells.append(f"{sum(1 for d in diff if d < 0)/len(diff)*100:.1f}% / {q(diff, 0.5):+.2f} / {pc(q([r['rule']['mdd'] for r in rows], 0.5))}")
    L.append(f"| {s} | " + ' | '.join(cells) + ' |')
L.append('')

# 요약 숫자
L += ['## 결론용 숫자 모음', '',
      '| | SPY | QQQ |', '|---|---|---|',
      f"| A OOS Calmar 고정 / 재최적화 / B&H | {WF['SPY'][1]['fix']['calmar']:.2f} / {WF['SPY'][1]['sel']['calmar']:.2f} / {WF['SPY'][1]['bh']['calmar']:.2f} | {WF['QQQ'][1]['fix']['calmar']:.2f} / {WF['QQQ'][1]['sel']['calmar']:.2f} / {WF['QQQ'][1]['bh']['calmar']:.2f} |",
      f"| B ±30% Calmar < B&H 비율 (±15 / ±50) | {BSTAT[(0.30,'SPY')]['lose']*100:.1f}% ({BSTAT[(0.15,'SPY')]['lose']*100:.1f} / {BSTAT[(0.50,'SPY')]['lose']*100:.1f}) | {BSTAT[(0.30,'QQQ')]['lose']*100:.1f}% ({BSTAT[(0.15,'QQQ')]['lose']*100:.1f} / {BSTAT[(0.50,'QQQ')]['lose']*100:.1f}) |",
      f"| B ±30% MDD > 30% 비율 | {BSTAT[(0.30,'SPY')]['deep']*100:.1f}% | {BSTAT[(0.30,'QQQ')]['deep']*100:.1f}% |",
      f"| C 룰이 지는 비율 | {CSTAT['SPY']['lose']*100:.1f}% | {CSTAT['QQQ']['lose']*100:.1f}% |",
      f"| C 룰 MDD 중앙 / 하위 10% / 최악 | {pc(CSTAT['SPY']['rule_mdd_med'])} / {pc(CSTAT['SPY']['rule_mdd_p10'])} / {pc(CSTAT['SPY']['rule_mdd_worst'])} | {pc(CSTAT['QQQ']['rule_mdd_med'])} / {pc(CSTAT['QQQ']['rule_mdd_p10'])} / {pc(CSTAT['QQQ']['rule_mdd_worst'])} |",
      f"| C QLD 2배 환산 룰 MDD 중앙 / 하위 10% / 최악 | | {pc(CSTAT['QQQ']['mdd2x_med'])} / {pc(CSTAT['QQQ']['mdd2x_p10'])} / {pc(CSTAT['QQQ']['mdd2x_worst'])} |",
      f"| C 룰 CAGR 중앙 / 하위 10% / 최악 | {pc(CSTAT['SPY']['cagr_med'])} / {pc(CSTAT['SPY']['cagr_p10'])} / {pc(CSTAT['SPY']['cagr_worst'])} | {pc(CSTAT['QQQ']['cagr_med'])} / {pc(CSTAT['QQQ']['cagr_p10'])} / {pc(CSTAT['QQQ']['cagr_worst'])} |",
      f"| C QLD 2배 환산 룰 CAGR 중앙 / 하위 10% / 최악 | | {pc(CSTAT['QQQ']['cagr2x_med'])} / {pc(CSTAT['QQQ']['cagr2x_p10'])} / {pc(CSTAT['QQQ']['cagr2x_worst'])} |",
      '', '## 결론', '', '(표를 보고 작성)', '']
out = 'STAGE22_OVERFIT_SAMPLE.md' if SAMPLE else 'STAGE22_OVERFIT.md'
write_md(__import__('mahy_lib').BASE / out, L)
if not SAMPLE:
    json.dump({'wf': {s: {'oos': {k: v['calmar'] for k, v in WF[s][1].items() if k != 'span'}, 'folds': [[str(r['test'][0]), list(r['sel']), r['test_sel']['calmar'], r['test_fix']['calmar'], r['test_bh']['calmar']] for r in WF[s][0]]} for s in SYMS},
               'perturb': {f"{int(k*100)}_{s}": v for (k, s), v in BSTAT.items()}, 'boot': CSTAT},
              open(__import__('mahy_lib').BASE / 'stage22_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f"총 {time.time()-T_START:.1f}초")
