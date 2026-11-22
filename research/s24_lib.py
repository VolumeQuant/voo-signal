# -*- coding: utf-8 -*-
"""24단계 공용 라이브러리 — 룰 인터페이스 · 평가(비용 0/0.1% · 전 기간/2011~ · 적립 7년) · 채택 기준 ①~⑥ · 22단계 C 경로 재현 · 축/모양 · 보고서.
룰 = dict(name, ma=fn(close, aux)->방어상태 list[bool] (지수 달력), hy=fn(hy, aux)->list[bool] (HY 달력), expo=fn(ma_def, hy_def, ctx)->list[float] (자산 달력)).
기본값은 현행 룰(MA200 · 15/15 · HY 126/1.0/5/20 · 20일 전 비교). 체결 = 신호 다음 날 종가(mahy_lib.simulate)."""
import csv
import datetime as dt
import io
import json
import math
import random
import subprocess
import sys
import time
from bisect import bisect_right
from collections import deque
from pathlib import Path
from mahy_lib import *
from mahy_lib import _read_csv, _write_csv

D = dt.date
START = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1)}
W2011 = D(2011, 9, 1)
IDX = {'SPY': '^GSPC', 'QQQ': '^NDX'}
SYMS = ['SPY', 'QQQ']
CUR = dict(ma=200, S=15, B=15, win=126, margin=1.0, ne=5, nx=20, lag=20)
COST = 0.001
SEED, BLOCK, YEARS, HY_FLOOR = 20261110, 252, 27, 1.0
K0, K1 = BLOCK, BLOCK + YEARS * 252
N_BOOT = 1000
KS, PS = (1.1, 1.2, 1.3), (0.20, 0.30, 0.40)
SAMPLE = '--sample' in sys.argv
T_START = time.time()
A_, hd, hv, sig = load_all()
pc = lambda v: f"{v*100:.1f}%"
pc2 = lambda v: f"{v*100:.2f}%"
OX = lambda b: '—' if b is None else ('O' if b else 'X')


def elapsed():
    return f"{time.time()-T_START:.0f}초"


# ---------------------------------------------------------------- 기본 함수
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


def rmax(vals, n):
    return [None if x is None else -x for x in rmin([-v for v in vals], n)]


def ema(vals, n):
    out, a, s = [None] * len(vals), 2.0 / (n + 1), None
    for i, v in enumerate(vals):
        if i < n - 1:
            continue
        if s is None:
            s = sum(vals[i - n + 1:i + 1]) / n
        else:
            s = a * v + (1 - a) * s
        out[i] = s
    return out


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


def ma_states_arr(close, ma=200, S=15, B=15, line=None, price=None):
    """지수 달력 위 MA 방어 상태. line = 직접 준 기준선(없으면 SMA ma), price = 비교 가격(없으면 종가)."""
    m = line if line is not None else rolling_mean(close, ma)
    p = price if price is not None else close
    below = [(c < mm) if (mm is not None and c is not None) else False for c, mm in zip(p, m)]
    st = confirm_asym(below, S, B)
    return [s if (mm is not None) else False for s, mm in zip(st, m)]


def hy_raw_arr(vals, win=126, margin=1.0, lag=20):
    tr = rmin(vals, win)
    return [False if (tr[i] is None or i < lag) else ((v - tr[i]) >= margin and v > vals[i - lag]) for i, v in enumerate(vals)]


def hy_states_arr(vals, win=126, margin=1.0, ne=5, nx=20, lag=20):
    return confirm_asym(hy_raw_arr(vals, win, margin, lag), ne, nx)


def default_ma(close, aux):
    return ma_states_arr(close, CUR['ma'], CUR['S'], CUR['B'])


def default_hy(vals, aux):
    return hy_states_arr(vals, CUR['win'], CUR['margin'], CUR['ne'], CUR['nx'], CUR['lag'])


def default_expo(ma_def, hy_def, ctx):
    return [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]


def make_rule(name, ma=None, hy=None, expo=None, **meta):
    return dict(name=name, ma=ma or default_ma, hy=hy or default_hy, expo=expo or default_expo, meta=meta)


CURRENT_RULE = make_rule('현행')


# ---------------------------------------------------------------- FRED
def fred_series(fid):
    """FRED 공개 CSV → data/fred_<id>.csv 캐시 -> (dates, vals). 실패 시 (None, None)."""
    f = DATA / f'fred_{fid}.csv'
    if f.exists():
        _, rows = _read_csv(f)
        return [D.fromisoformat(r[0]) for r in rows], [float(r[1]) for r in rows]
    try:
        curl = 'curl.exe' if sys.platform == 'win32' else 'curl'
        p = subprocess.run([curl, '-s', '-m', '120', f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}'], capture_output=True, text=True, timeout=150)
        if p.returncode != 0 or not p.stdout.startswith('observation_date'):
            return None, None
        out = []
        for r in csv.reader(io.StringIO(p.stdout)):
            if r[0] == 'observation_date' or r[1] in ('', '.'):
                continue
            out.append((D.fromisoformat(r[0]), float(r[1])))
        _write_csv(f, ['date', 'value'], [(d.isoformat(), f"{v:.4f}") for d, v in out])
        return [d for d, _ in out], [v for _, v in out]
    except Exception as e:  # noqa
        print('WARN FRED', fid, e)
        return None, None


DGS_D, DGS_V = None, None


def dgs10():
    global DGS_D, DGS_V
    if DGS_D is None:
        DGS_D, DGS_V = fred_series('DGS10')
        if DGS_D is None:
            d, c, _ = fetch_yahoo('^TNX')
            DGS_D, DGS_V = d, c
    return DGS_D, DGS_V


# ---------------------------------------------------------------- 실제 데이터
class Real:
    def __init__(self, sym):
        self.sym = sym
        self.ds, self.adj = A_[sym].slice(START[sym])
        self.idx_d, self.idx_c = sig[IDX[sym]]
        self.i11 = next(i for i, d in enumerate(self.ds) if d >= W2011)
        self.month_end = [i for i in range(len(self.ds) - 1) if self.ds[i].month != self.ds[i + 1].month]
        self.close = ffill_lookup(dict(zip(self.idx_d, self.idx_c)), self.ds, None)
        gd, gc = sig['^GSPC']
        self.spx = ffill_lookup(dict(zip(gd, gc)), self.ds, None)
        self.hy = ffill_lookup(dict(zip(hd, hv)), self.ds, None)
        self._aux_idx = None

    def aux_idx(self):
        """지수 달력 위 보조 시계열(spx · dgs)."""
        if self._aux_idx is None:
            gd, gc = sig['^GSPC']
            a = {'dates': self.idx_d, 'spx': ffill_lookup(dict(zip(gd, gc)), self.idx_d, None)}
            dd, dv = dgs10()
            a['dgs'] = ffill_lookup(dict(zip(dd, dv)), self.idx_d, None) if dd else None
            self._aux_idx = a
        return self._aux_idx


R = {s: Real(s) for s in SYMS}


def dca_rolling(ds, eq, N, month_end):
    """10단계 방식: 시작일 뒤 매월 말 100 적립, N년 뒤 평가 ÷ 원금. -> list(ratio)."""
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


def strip(m):
    return {k: v for k, v in m.items() if k not in ('uw_span',)}


def exposure_real(sym, rule):
    r = R[sym]
    ma_def = ffill_lookup(dict(zip(r.idx_d, rule['ma'](r.idx_c, r.aux_idx()))), r.ds, False)
    hy_def = ffill_lookup(dict(zip(hd, rule['hy'](hv, {'dates': hd}))), r.ds, False)
    ctx = dict(sym=sym, ds=r.ds, adj=r.adj, close=r.close, spx=r.spx, hy=r.hy, ma_def=ma_def, hy_def=hy_def, real=True)
    return rule['expo'](ma_def, hy_def, ctx), ctx


def run_sym(sym, rule, cash_daily=None):
    r = R[sym]
    exp, ctx = exposure_real(sym, rule)
    eq0, tr0 = simulate(r.ds, r.adj, exp, 0.0, cash_daily)
    eq1, _ = simulate(r.ds, r.adj, exp, COST, cash_daily)
    i11 = r.i11
    out = {'full0': metrics(r.ds, eq0), 'full1': metrics(r.ds, eq1),
           'late0': metrics(r.ds[i11:], [v / eq0[i11] for v in eq0[i11:]]), 'late1': metrics(r.ds[i11:], [v / eq1[i11] for v in eq1[i11:]]),
           'n_tr': len(tr0), 'n_def': n_round_trips(tr0), 'exp': exp, 'eq0': eq0, 'eq1': eq1, 'tr': tr0, 'ctx': ctx}
    d7 = dca_rolling(r.ds, eq0, 7, r.month_end)
    out['dca7'] = (min(d7), q(d7, 0.5), q(d7, 0.1))        # 최악 · 중앙 · 하위 10%
    return out


def evaluate(rule, cash=None):
    return {s: run_sym(s, rule, cash[s] if cash else None) for s in SYMS}


_CUR = None


def current():
    global _CUR
    if _CUR is None:
        _CUR = evaluate(CURRENT_RULE)
    return _CUR


# ---------------------------------------------------------------- 22단계 C 경로 재현
PI = {}


def path_inputs(sym):
    if sym in PI:
        return PI[sym]
    r = R[sym]
    ds = r.ds
    ra = [r.adj[i] / r.adj[i - 1] - 1 for i in range(1, len(ds))]
    ri = [r.close[i] / r.close[i - 1] - 1 for i in range(1, len(ds))]
    dh = [r.hy[i] - r.hy[i - 1] for i in range(1, len(ds))]
    rs = [r.spx[i] / r.spx[i - 1] - 1 for i in range(1, len(ds))]
    dd, dv = dgs10()
    g = ffill_lookup(dict(zip(dd, dv)), ds, None) if dd else None
    dg = [g[i] - g[i - 1] for i in range(1, len(ds))] if g else None
    PI[sym] = (ra, ri, dh, rs, dg, r.close[0], r.hy[0], r.spx[0], g[0] if g else None)
    return PI[sym]


BLOCKS = None


def blocks():
    """22단계 C 와 같은 난수 순서(SPY 1,000 → QQQ 1,000)로 블록 시작점 생성."""
    global BLOCKS
    if BLOCKS is None:
        rng = random.Random(SEED + 1)
        nblk = YEARS + 1
        BLOCKS = {}
        for s in SYMS:
            n = len(path_inputs(s)[0])
            BLOCKS[s] = [[rng.randrange(0, n - BLOCK + 1) for _ in range(nblk)] for _ in range(1000)]
    return BLOCKS


def build_path(sym, js):
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = path_inputs(sym)
    adj, close, hy, spx, dgs = [1.0], [c0], [h0], [s0], [g0] if g0 is not None else None
    for j in js:
        for k in range(j, j + BLOCK):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            spx.append(spx[-1] * (1 + rs[k]))
            if dgs is not None:
                dgs.append(max(dgs[-1] + dg[k], 0.3))
    return adj, close, hy, spx, dgs


BDATES = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(K1 + BLOCK + 5)]


def path_metrics(rule, adj, close, hy, spx, dgs):
    aux = {'spx': spx, 'dgs': dgs, 'dates': None}
    ma_def = rule['ma'](close, aux)
    hy_def = rule['hy'](hy, aux)
    ctx = dict(sym=None, ds=None, adj=adj, close=close, spx=spx, hy=hy, ma_def=ma_def, hy_def=hy_def, real=False)
    exp = rule['expo'](ma_def, hy_def, ctx)
    eq, _ = simulate(BDATES[:len(adj)], adj, exp)
    return metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]])


_CUR_BOOT = None


def cur_boot():
    """현행 룰 경로별 Calmar (캐시 data/s24_boot_cur.json)."""
    global _CUR_BOOT
    if _CUR_BOOT is not None:
        return _CUR_BOOT
    f = DATA / 's24_boot_cur.json'
    if f.exists() and not SAMPLE:
        _CUR_BOOT = json.load(open(f, encoding='utf-8'))
        return _CUR_BOOT
    n = 5 if SAMPLE else N_BOOT
    out = {}
    for s in SYMS:
        rows = []
        for js in blocks()[s][:n]:
            m = path_metrics(CURRENT_RULE, *build_path(s, js))
            rows.append([m['calmar'], m['mdd'], m['cagr']])
        out[s] = rows
    if not SAMPLE:
        json.dump(out, open(f, 'w', encoding='utf-8'))
    _CUR_BOOT = out
    return out


def boot_eval(rule, syms=SYMS):
    """⑥: 같은 경로에서 룰 Calmar < 현행 Calmar 인 비율 + 분포. -> {sym: {...}}"""
    cb = cur_boot()
    n = 5 if SAMPLE else N_BOOT
    out = {}
    for s in syms:
        cal, mdd, cagr = [], [], []
        for js in blocks()[s][:n]:
            m = path_metrics(rule, *build_path(s, js))
            cal.append(m['calmar']); mdd.append(m['mdd']); cagr.append(m['cagr'])
        out[s] = {'lose': sum(1 for a, b in zip(cal, cb[s]) if a < b[0]) / n, 'calmar_med': q(cal, .5), 'mdd_med': q(mdd, .5), 'mdd_p10': q(mdd, .1), 'cagr_med': q(cagr, .5), 'n': n}
    return out


# ---------------------------------------------------------------- 채택 기준
def judge(res, p3, boot=None, cur=None, syms=SYMS):
    """res = evaluate() 결과. p3 = 고원 여부(None = 파라미터 없음 → 통과). boot = boot_eval() 결과(None = 미측정)."""
    cur = cur or current()
    j = {}
    j['p1'] = all(res[s]['full0']['calmar'] > cur[s]['full0']['calmar'] for s in syms)
    j['p2'] = {k: all(res[s]['full0']['mdd'] >= cur[s]['full0']['mdd'] * k for s in syms) for k in KS}
    j['p3'] = True if p3 is None else p3
    j['p3_na'] = p3 is None
    j['p4'] = all(res[s]['full1']['calmar'] > cur[s]['full1']['calmar'] for s in syms)
    j['p5'] = all(res[s]['dca7'][0] >= cur[s]['dca7'][0] for s in syms)
    j['p6'] = {p: all(boot[s]['lose'] <= p for s in syms) for p in PS} if boot else None
    j['boot'] = {s: boot[s]['lose'] for s in syms} if boot else None
    core = j['p1'] and j['p3'] and j['p4'] and j['p5']
    fails = [n for n, ok in (('①', j['p1']), ('③', j['p3']), ('④', j['p4']), ('⑤', j['p5'])) if not ok]
    if not core:
        j['verdict'] = '기각'; j['fails'] = fails + ([] if j['p2'][1.2] else ['②'])
    elif not j['p2'][1.3]:
        j['verdict'] = '기각'; j['fails'] = ['②']
    elif boot is None:
        j['verdict'] = '⑥ 미측정'; j['fails'] = []
    else:
        grid = {(k, p): j['p2'][k] and j['p6'][p] for k in KS for p in PS}
        if all(grid.values()):
            j['verdict'] = '후보'; j['fails'] = []
        elif any(grid.values()):
            j['verdict'] = '경계'
            j['fails'] = ([] if j['p2'][1.2] else ['② k=1.2']) + ([] if j['p6'][0.30] else ['⑥ p=30%'])
            j['boundary'] = '통과 조합: ' + ', '.join(f"k={k} p={int(p*100)}%" for (k, p), ok in grid.items() if ok)
        else:
            j['verdict'] = '기각'; j['fails'] = (['②'] if not j['p2'][1.2] else []) + (['⑥'] if not j['p6'][0.30] else [])
    return j


def need_boot(j):
    """①③④⑤ 통과 + ② k=1.3 통과면 ⑥ 측정."""
    return j['p1'] and j['p3'] and j['p4'] and j['p5'] and j['p2'][1.3]


def shape(cal):
    if max(cal) - min(cal) <= 0.05:
        return '고원'
    if all(b >= a for a, b in zip(cal, cal[1:])):
        return '단조↑'
    if all(b <= a for a, b in zip(cal, cal[1:])):
        return '단조↓'
    k = max(range(len(cal)), key=lambda i: cal[i])
    return '봉우리' if 0 < k < len(cal) - 1 else '혼합'


# ---------------------------------------------------------------- 단계 객체
class Stage:
    def __init__(self, code, title, decided):
        self.code, self.title, self.decided = code, title, decided
        self.res, self.rules, self.order, self.axes, self.J, self.boot, self.notes = {}, {}, [], [], {}, {}, []
        self.extra = []      # 추가 md 줄
        self.extra_json = {}
        self.cur = current()

    def add(self, rule, cash=None):
        nm = rule['name']
        if nm not in self.res:
            self.res[nm] = evaluate(rule, cash)
            self.rules[nm] = rule
            self.order.append(nm)
        return nm

    def score(self, nm):
        return sum(self.res[nm][s]['full0']['calmar'] for s in SYMS) / len(SYMS)

    def axis(self, title, make, grid, step=None, ext=True):
        """한 축: grid 값 → 룰. 최선(SPY·QQQ Calmar 평균, 비용 0)이 끝이면 격자 간격만큼 한 칸 확장. -> (names, vals)"""
        vals = list(grid)
        names = [self.add(make(v)) for v in vals]
        note = ''
        if ext and len(vals) >= 2:
            cal = [self.score(n) for n in names]
            k = max(range(len(cal)), key=lambda i: cal[i])
            if k == 0:
                v = vals[0] - (step or (vals[1] - vals[0]))
                if v > 0:
                    vals.insert(0, v); names.insert(0, self.add(make(v))); note = f"아래 확장 {v:g}"
                else:
                    note = '아래 확장 불가(0 이하)'
            elif k == len(cal) - 1:
                v = vals[-1] + (step or (vals[-1] - vals[-2]))
                vals.append(v); names.append(self.add(make(v))); note = f"위 확장 {v:g}"
        cal = [self.score(n) for n in names]
        self.axes.append({'title': title, 'names': names, 'vals': vals, 'shape': shape(cal), 'note': note, 'cal': cal})
        best = names[max(range(len(cal)), key=lambda i: cal[i])]
        return names, vals, best

    def plateau(self, nm, neighbors):
        """③: 이웃 중 절반 이상 ① 충족. neighbors = 이름 목록(이미 add 된 것만 셈)."""
        nb = [x for x in neighbors if x in self.res]
        if not nb:
            return None, '이웃 없음'
        ok = sum(1 for x in nb if all(self.res[x][s]['full0']['calmar'] > self.cur[s]['full0']['calmar'] for s in SYMS))
        return ok * 2 >= len(nb), f"{ok}/{len(nb)}"

    def judge_all(self, neighbor_fn, boot_names=()):
        """neighbor_fn(name) -> 이웃 이름 목록 또는 None(파라미터 없음). ⑥ 은 need_boot 인 룰 + boot_names."""
        self.p3txt = {}
        for nm in self.order:
            nb = neighbor_fn(nm)
            p3, txt = (None, '—') if nb is None else self.plateau(nm, nb)
            self.p3txt[nm] = txt
            self.J[nm] = judge(self.res[nm], p3)
        todo = [nm for nm in self.order if need_boot(self.J[nm]) or nm in boot_names]
        for nm in todo:
            t0 = time.time()
            self.boot[nm] = boot_eval(self.rules[nm])
            nb = neighbor_fn(nm)
            p3 = None if nb is None else self.plateau(nm, nb)[0]
            self.J[nm] = judge(self.res[nm], p3, self.boot[nm])
            print(f"  ⑥ {nm}: " + ' · '.join(f"{s} {self.boot[nm][s]['lose']*100:.0f}%" for s in SYMS) + f" ({time.time()-t0:.0f}초)")
        self.cands = [nm for nm in self.order if self.J[nm]['verdict'] == '후보']
        self.borders = [nm for nm in self.order if self.J[nm]['verdict'] == '경계']

    # ---- 보고
    def header(self):
        c = self.cur
        L = [f"# {self.code}. {self.title}", '',
             f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {R['SPY'].ds[-1]} · 현행 룰(MA200 · 15/15 · HY 126/1.0/5/20) · SPY 1997-07~ · QQQ 1999-04~ · 2011-09~ 병기 · 체결 다음 날 종가 · 비용 0 / 0.1% · 이자 0 · 룰 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
             '## 돌리기 전에 정한 것', '']
        L += [f"{i}. {d}" for i, d in enumerate(self.decided, 1)]
        L += ['', f"공통 채택 기준(사전 등록): ① Calmar > 현행(SPY · QQQ 둘 다, 비용 0) ② MDD ≤ 현행×k(판정 1.2 · 1.1/1.3 병기) ③ 고원(인접점 절반 이상 ①) ④ 비용 0.1% 에서 ① 유지 ⑤ 적립 7년 최악 ≥ 현행(10단계 방식) ⑥ 22단계 C 경로(252일 · 1,000개, 같은 seed)에서 현행보다 Calmar 낮은 비율 ≤ p(판정 30% · 20/40% 병기). ⑥ 은 ①③④⑤ 와 ②(k=1.3) 통과 룰만 측정. 전부 충족 → 후보 · (k, p) 민감도에서 바뀌면 경계 · 아니면 기각.", '',
             f"현행 재현: SPY {pc2(c['SPY']['full0']['cagr'])} / {pc(c['SPY']['full0']['mdd'])} / Calmar {c['SPY']['full0']['calmar']:.2f} (비용 0.1% {c['SPY']['full1']['calmar']:.2f} · 적립 7년 최악 {c['SPY']['dca7'][0]:.3f}) · QQQ {pc2(c['QQQ']['full0']['cagr'])} / {pc(c['QQQ']['full0']['mdd'])} / {c['QQQ']['full0']['calmar']:.2f} (0.1% {c['QQQ']['full1']['calmar']:.2f} · 적립 {c['QQQ']['dca7'][0]:.3f})", '']
        return L

    def table(self, names=None, title='성적표'):
        names = names or self.order
        L = [f"## {title}", '']
        for key, lab in (('full', '전 기간'), ('late', '2011-09~ (참고)')):
            L += [f"### {lab}", '', '| 룰 | SPY CAGR / MDD / Calmar | SPY 0.1% Calmar | SPY 매매(방어) | SPY 적립7 최악/중앙 | QQQ CAGR / MDD / Calmar | QQQ 0.1% Calmar | QQQ 매매(방어) | QQQ 적립7 최악/중앙 |', '|---|---|---|---|---|---|---|---|---|']
            for nm in ['현행'] + [n for n in names if n != '현행']:
                r = self.res.get(nm, self.cur if nm == '현행' else None)
                if r is None:
                    continue
                cells = []
                for s in SYMS:
                    m0, m1 = r[s][key + '0'], r[s][key + '1']
                    cells.append(f"{pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.2f}** | {m1['calmar']:.2f} | {r[s]['n_tr']} ({r[s]['n_def']}) | {r[s]['dca7'][0]:.3f} / {r[s]['dca7'][1]:.2f}")
                L.append(f"| {nm} | " + ' | '.join(cells) + ' |')
            L.append('')
        return L

    def axes_table(self):
        L = ['## 축별 모양 (SPY · QQQ Calmar 평균, 비용 0)', '', '| 축 | 값 → Calmar 평균 | 모양 | 확장 |', '|---|---|---|---|']
        for a in self.axes:
            L.append(f"| {a['title']} | " + ' · '.join(f"{v:g}→{c:.3f}" for v, c in zip(a['vals'], a['cal'])) + f" | {a['shape']} | {a['note'] or '—'} |")
        return L + ['']

    def judge_table(self, names=None):
        names = names or self.order
        L = ['## 채택 기준 판정', '', '| 룰 | ① | ② k=1.1 / 1.2 / 1.3 | ③ | ④ | ⑤ | ⑥ SPY / QQQ (p=20/30/40) | 판정 | 떨어진 항목 |', '|---|---|---|---|---|---|---|---|---|']
        for nm in names:
            j = self.J[nm]
            p6 = '미측정' if j['p6'] is None else (' / '.join(pc(j['boot'][s]) for s in SYMS) + ' (' + '/'.join(OX(j['p6'][p]) for p in PS) + ')')
            p3 = ('— (파라미터 없음)' if j['p3_na'] else f"{OX(j['p3'])} ({self.p3txt.get(nm, '')})")
            v = j['verdict']
            L.append(f"| {nm} | {OX(j['p1'])} | {'/'.join(OX(j['p2'][k]) for k in KS)} | {p3} | {OX(j['p4'])} | {OX(j['p5'])} | {p6} | {'**' + v + '**' if v in ('후보', '경계') else v} | {' '.join(j.get('fails', [])) + (' · ' + j['boundary'] if 'boundary' in j else '')} |")
        L += ['', f"**후보 {len(self.cands)}개**" + (': ' + ', '.join(self.cands) if self.cands else '') + (f" · 경계 {len(self.borders)}개: " + ', '.join(self.borders) if self.borders else ''), '']
        return L

    def write(self, md_name, json_name, body_lines, conclusion):
        L = self.header() + ['## 결론', ''] + conclusion + [''] + body_lines + ['', f"실행 {elapsed()}", '']
        write_md(BASE / md_name, L)
        out = {'stage': self.code, 'title': self.title, 'rules': {}, 'axes': [{k: v for k, v in a.items()} for a in self.axes], 'cands': self.cands, 'borders': self.borders, 'extra': self.extra_json}
        for nm in self.order:
            r = self.res[nm]
            out['rules'][nm] = {'meta': self.rules[nm].get('meta', {}), 'judge': {k: v for k, v in self.J.get(nm, {}).items() if k != 'boot'} if nm in self.J else None, 'boot': self.boot.get(nm),
                                **{f"{s}_{k}": strip(r[s][k]) for s in SYMS for k in ('full0', 'full1', 'late0', 'late1')},
                                **{f"{s}_dca7": r[s]['dca7'] for s in SYMS}, **{f"{s}_ntr": r[s]['n_tr'] for s in SYMS}}
        out['current'] = {f"{s}_{k}": strip(self.cur[s][k]) for s in SYMS for k in ('full0', 'full1', 'late0')} | {f"{s}_dca7": self.cur[s]['dca7'] for s in SYMS}
        json.dump(out, open(BASE / json_name, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)


def neighbors_of(meta, grids, namer, fixed=()):
    """meta 의 파라미터 하나씩 격자 인접값으로 바꾼 이름 목록(③ 용). grids = {param: [values incl. extension]}."""
    out = []
    for p, g in grids.items():
        if p not in meta or p in fixed or meta[p] not in g:
            continue
        g = sorted(g)
        i = g.index(meta[p])
        for j in (i - 1, i + 1):
            if 0 <= j < len(g):
                m2 = dict(meta)
                m2[p] = g[j]
                out.append(namer(m2))
    return out


def reentries(ds, exp, close):
    """방어 → 복귀(노출 <1 → 1) 사건: (복귀 신호일, 방어 중 지수 최저 대비 상승률, 방어 시작일)."""
    out = []
    for a, b in episodes(exp):
        if b >= len(exp):
            continue
        lo = min(c for c in close[a:b] if c is not None)
        out.append((ds[b], close[b] / lo - 1, ds[a]))
    return out


# ---------------------------------------------------------------- 사건 도우미
def episodes(exp):
    """노출 < 1 인 구간 [(i_start, i_end_exclusive)] (신호일 기준)."""
    out, i, n = [], 0, len(exp)
    while i < n:
        if exp[i] < 1.0:
            j = i
            while j < n and exp[j] < 1.0:
                j += 1
            out.append((i, j)); i = j
        else:
            i += 1
    return out


def sell_events(ds, exp, d0, d1):
    """창 [d0, d1] 안에서 시작한 방어 진입(어느 leg 든) 건수."""
    return sum(1 for a, b in episodes(exp) if d0 <= ds[a] <= d1)


# ---------------------------------------------------------------- 23b 방식 ④a · ④c (후보 전용)
def sim_skip(adj, exp, skip):
    """날 집합 skip 의 수익을 양쪽에서 제거한 평가 곡선(비용 0, 체결 다음 날)."""
    eq, held = [1.0], exp[0]
    for k in range(1, len(adj)):
        v = eq[-1]
        if k not in skip:
            v *= 1 + held * (adj[k] / adj[k - 1] - 1)
        held = exp[k - 1]
        eq.append(v)
    return eq


def event_exclusion(sym, exp_rule, exp_cur):
    """④a: 룰과 현행의 노출이 다른 구간 중 기여(로그수익 차) 상위 3개를 하나씩 · 전부 제거 → 룰 vs 현행 Calmar."""
    r = R[sym]
    adj, ds = r.adj, r.ds
    diff = [k for k in range(1, len(ds)) if exp_rule[k - 1] != exp_cur[k - 1]]
    eps, cur_ep = [], []
    for k in diff:
        if cur_ep and k == cur_ep[-1] + 1:
            cur_ep.append(k)
        else:
            if cur_ep:
                eps.append(cur_ep)
            cur_ep = [k]
    if cur_ep:
        eps.append(cur_ep)
    contrib = []
    for ep in eps:
        c = sum(math.log(1 + exp_rule[k - 1] * (adj[k] / adj[k - 1] - 1)) - math.log(1 + exp_cur[k - 1] * (adj[k] / adj[k - 1] - 1)) for k in ep)
        contrib.append((c, ep))
    contrib.sort(key=lambda x: -x[0])
    top = contrib[:3]
    rows = []
    for label, eps_ in [(f"{ds[ep[0]]} 구간 제외({c*100:+.1f}%p)", [ep]) for c, ep in top] + [('상위 3 전부 제외', [ep for _, ep in top])]:
        skip = set(k for ep in eps_ for k in ep)
        keep = [i for i in range(len(ds)) if i not in skip]
        e_r, e_c = sim_skip(adj, exp_rule, skip), sim_skip(adj, exp_cur, skip)
        m_r = metrics([ds[i] for i in keep], [e_r[i] for i in keep])
        m_c = metrics([ds[i] for i in keep], [e_c[i] for i in keep])
        rows.append({'label': label, 'ndays': len(skip), 'rule': strip(m_r), 'cur': strip(m_c), 'ok': m_r['calmar'] > m_c['calmar']})
    return rows, len(eps)


def wf_oos(sym, eqs, cur_eq, train_y=8, test_y=2):
    """④c: 전 기간 곡선 dict(name->eq) 중 학습창 Calmar 최선을 검증창에 적용, OOS 연결 vs 현행."""
    r = R[sym]
    ds = r.ds

    def sl(eq, a, b):
        i0 = next(i for i, d in enumerate(ds) if d >= a)
        i1 = next((i for i, d in enumerate(ds) if d >= b), len(ds))
        return metrics(ds[i0:i1], [v / eq[i0] for v in eq[i0:i1]]), i0, i1
    folds, rs, rc, od = [], [], [], []
    a = START[sym]
    while True:
        tr1 = add_years(a, train_y)
        te1 = min(add_years(tr1, test_y), ds[-1] + dt.timedelta(days=1))
        if (te1 - tr1).days < 365:
            break
        sel = max(eqs, key=lambda nm: sl(eqs[nm], a, tr1)[0]['calmar'])
        ms, i0, i1 = sl(eqs[sel], tr1, te1)
        mc, _, _ = sl(cur_eq, tr1, te1)
        folds.append({'train': (a, tr1), 'test': (tr1, te1), 'sel': sel, 'sel_c': ms['calmar'], 'cur_c': mc['calmar']})
        rs += [eqs[sel][k] / eqs[sel][k - 1] - 1 for k in range(i0 + 1, i1)]
        rc += [cur_eq[k] / cur_eq[k - 1] - 1 for k in range(i0 + 1, i1)]
        od += ds[i0 + 1:i1]
        a = add_years(a, test_y)
    es, ec = [1.0], [1.0]
    for x in rs:
        es.append(es[-1] * (1 + x))
    for x in rc:
        ec.append(ec[-1] * (1 + x))
    dd = [od[0] - dt.timedelta(days=1)] + od
    return {'folds': folds, 'oos_sel': strip(metrics(dd, es)), 'oos_cur': strip(metrics(dd, ec)), 'span': (od[0], od[-1])}
