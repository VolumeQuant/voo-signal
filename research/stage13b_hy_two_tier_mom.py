# -*- coding: utf-8 -*-
"""13단계-b. 약한 HY 단계에 '상승 중' 조건 추가 -> STAGE13B_HY_TWO_TIER_MOM.md
약한 경보 = (HY − 126일 저점 ≥ W) AND (HY > 20거래일 전 HY). 둘 중 하나 깨지면 즉시 해제. 나머지 13단계와 동일.
참조행 W=1.0, d_w=5 가 현행과 일치해야 함 — 불일치면 원인 보고 후 중단."""
import datetime as dt
import json
import math
import sys
from bisect import bisect_right
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1), 'QLD': D(2006, 6, 21)}
W2011 = D(2011, 9, 1)
SYMS = ['SPY', 'QQQ', 'QLD']
JUDGE = ['SPY', 'QQQ']
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
HY_RAW = {d: v[0] for d, v in HS.items()}
HY_RISE = {d: (v[2] - v[3]) for d, v in HS.items() if v[3] is not None}
HY_MOM = {d: (hv[i] > hv[i - HY_MOM_LAG]) for i, d in enumerate(hd) if i >= HY_MOM_LAG}
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS = [('2022-01~03', D(2022, 1, 1), D(2022, 3, 31)), ('2018-10~12', D(2018, 10, 1), D(2018, 12, 31)), ('2025-02~04', D(2025, 2, 1), D(2025, 4, 30)),
          ('2000-03~', D(2000, 3, 1), D(2000, 12, 31)), ('2007-10~', D(2007, 10, 1), D(2008, 6, 30))]
DECOMP = [('2000~2010', D(2000, 1, 1), D(2010, 12, 31)), ('2011~', D(2011, 1, 1), D(2030, 1, 1)), ('1997~1999', D(1997, 1, 1), D(1999, 12, 31))]
CACHE, MA_CACHE = {}, {}


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def weak_map(W, mom):
    if mom:
        return {d: (HY_RISE[d] >= W and HY_MOM.get(d, False)) for d in HY_RISE}
    return {d: (HY_RISE[d] >= W) for d in HY_RISE}


def ma_state(sym, W, dw, mom):
    idx_key = 'SPY' if sym == 'SPY' else 'QQQ'
    key = (idx_key, W, dw, mom)
    if key in MA_CACHE:
        return MA_CACHE[key]
    idx_dates, idx_close = sig_for(sig, idx_key)
    ma = rolling_mean(idx_close, MA_PERIOD)
    dsi = [d for d, m in zip(idx_dates, ma) if m is not None]
    weak = ffill_lookup(weak_map(W, mom), dsi, False) if W is not None else [False] * len(dsi)
    state, sb, sa, i = False, 0, 0, 0
    out, wk = {}, {}
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        if c < m:
            sb, sa = sb + 1, 0
        else:
            sa, sb = sa + 1, 0
        thr = dw if weak[i] else MA_CONFIRM
        if not state and sb >= thr:
            state = True
        elif state and sa >= MA_CONFIRM:
            state = False
        out[d], wk[d] = state, weak[i]
        i += 1
    MA_CACHE[key] = (out, wk)
    return MA_CACHE[key]


def run(sym, W, dw, mom=True, start=None):
    start = start or FULL[sym]
    key = (sym, W, dw, mom, start)
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    st, wk = ma_state(sym, W, dw, mom)
    ma_def = ffill_lookup(st, ds, False)
    weak = ffill_lookup(wk, ds, False)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    rise_map = ffill_lookup(HY_RISE, ds, 0.0)
    eps = []
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0 = pos[sl[0]]
        i1 = pos[b[0]] if b else len(ds) - 1
        eps.append({'i0': i0, 'i1': i1, 'open': b is None, 'sell': ds[i0], 'buy': ds[i1], 'cost': adj[i1] / adj[i0] - 1,
                    'tag': regime_tag(ds[i0], ds[i1]), 'dd_at_sell': adj[i0] / max(adj[:i0 + 1]) - 1, 'hy_rise': rise_map[i0 - 1], 'weak': weak[i0 - 1]})
    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    n_weak = sum(1 for w in weak if w)
    in_bear = sum(1 for d, w in zip(ds, weak) if w and any(a <= d <= b for _, a, b in SLOW + FAST))
    fwd_down = sum(1 for k, w in enumerate(weak) if w and k + 63 < len(ds) and adj[k + 63] / adj[k] - 1 <= -0.10)
    dec = {}
    for name, a, b in DECOMP:
        s = 0.0
        for k in range(1, len(ds)):
            if a <= ds[k] <= b:
                s += math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
        dec[name] = s
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'mc': metrics(ds, eqc), 'eps': eps,
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0,
         'n_weak': n_weak, 'weak_bear': in_bear, 'weak_fwd': fwd_down, 'dec': dec}
    CACHE[key] = r
    return r


def shape(cs):
    rng = max(cs) - min(cs)
    if rng <= 0.05 + 1e-9:
        return '고원'
    inc = all(cs[i + 1] >= cs[i] for i in range(len(cs) - 1))
    dec = all(cs[i + 1] <= cs[i] for i in range(len(cs) - 1))
    if inc or dec:
        return '단조(' + ('클수록 좋음' if inc else '작을수록 좋음') + ')'
    imax = cs.index(max(cs))
    nb = [cs[j] for j in (imax - 1, imax + 1) if 0 <= j < len(cs)]
    if nb and all(max(cs) - v >= 0.05 - 1e-9 for v in nb):
        return '봉우리'
    return '혼합(봉우리 취급)'


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def dca_worst(dates, eq, N):
    n = len(dates)
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    j, worst = 0, 9.0
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        a, b = bisect_right(month_end, i), bisect_right(month_end, j)
        mes = month_end[a:b]
        if mes:
            worst = min(worst, sum(eq[j] / eq[m] for m in mes) / len(mes))
    return worst


BASE = {sym: run(sym, None, 15) for sym in SYMS}
OUT = __import__('mahy_lib').BASE / 'STAGE13B_HY_TWO_TIER_MOM.md'
L = ['# 13단계-b. 약한 HY 단계에 "상승 중" 조건 추가 — 마지막 측정', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 변경점 = 약한 경보 상태 = (HY − 126일 저점 ≥ W) AND (HY > 20거래일 전 HY), 둘 중 하나 깨지면 즉시 해제. 그 외 13단계와 동일(MA200 · 매수 15 · 강한 단계 불변 · 이자 0 · 비용 0 / 0.1%).", '']

# ---- 참조행 일치 확인 (멈춤 조건)
ref_ok = True
diag = []
for sym in SYMS:
    r = run(sym, 1.0, 5)
    same = abs(r['m']['cagr'] - BASE[sym]['m']['cagr']) < 1e-9 and len(r['tr']) == len(BASE[sym]['tr'])
    ref_ok &= same
    # 차이 거래
    bt = {(t[0], round(t[2])) for t in BASE[sym]['tr']}
    rt = {(t[0], round(t[2])) for t in r['tr']}
    only_r = sorted(rt - bt)
    only_b = sorted(bt - rt)
    diag.append((sym, same, r['m'], only_r, only_b))
L += ['## 참조행 W=1.0 · d_w=5 vs 현행', '', '| 자산 | 참조 CAGR / MDD / Calmar / 매매수 | 현행 | 일치 |', '|---|---|---|---|']
for sym, same, m, only_r, only_b in diag:
    b = BASE[sym]['m']
    L.append(f"| {sym} | {m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / {m['calmar']:.2f} / {len(run(sym, 1.0, 5)['tr'])} | {b['cagr']*100:.2f}% / {b['mdd']*100:.1f}% / {b['calmar']:.2f} / {len(BASE[sym]['tr'])} | {'O' if same else '**X**'} |")
L.append('')
PROCEED = True   # 사용자 결정(2026-11-09): 불일치는 구조적 차이로 인정, 참조행 = "W=1.0 상한" 으로 표기하고 본 측정 진행
if not ref_ok:
    L += ['**참조행이 현행과 일치하지 않음 — 사용자 결정: 구조적 차이로 인정, 참조행은 "W=1.0 상한" 으로 읽음. 원인 진단:**', '']
    # 원인: 약한 상태(W=1.0·상승) 가 참인데 강한 상태기계가 아직 방어가 아닌 날 — raw 가 5일 연속에 못 미친 날
    for sym, same, m, only_r, only_b in diag:
        if same:
            continue
        ds = BASE[sym]['dates']
        st, wk = ma_state(sym, 1.0, 5, True)
        weak = ffill_lookup(wk, ds, False)
        hy_def = ffill_lookup(HY_MAP, ds, False)
        n_weak_not_strong = sum(1 for w, h in zip(weak, hy_def) if w and not h)
        L.append(f"- {sym}: 약한 상태(+1.0 & 상승) 참인데 강한 상태기계는 아직 방어 아님인 날 = {n_weak_not_strong}일. 참조에만 있는 거래 {len(only_r)}건: " + ', '.join(f"{d}→{int(v*100)}%" for d, v in only_r[:12]) + (' …' if len(only_r) > 12 else '') + f" · 현행에만 있는 거래 {len(only_b)}건: " + ', '.join(f"{d}→{int(v*100)}%" for d, v in only_b[:12]) + (' …' if len(only_b) > 12 else ''))
    L += ['', '해석: 강한 단계는 원조건(+1.0 & 상승)이 **5일 연속**이어야 전량 매도하지만, 약한 단계는 원조건이 참인 **첫날부터** MA 매도 확인을 5일로 줄인다. 따라서 (a) 원조건이 1~4일째인 날에 MA 가 이미 5일 이상 이탈해 있으면 약한 단계가 강한 단계보다 최대 4일 먼저 MA leg 를 팔고, (b) 원조건이 끊겼다 이어지는 날(5일 연속 미달)에는 강한 단계는 안 팔지만 약한 단계는 MA 5일로 판다. "지속일 조건 없음" 으로 정의된 약한 단계는 구조적으로 현행과 같아질 수 없다.', '']
    if not PROCEED:
        write_md(OUT, L)
        print('참조행 불일치 — 중단')
        sys.exit(0)

# ---- 일치 시 본 측정 (13단계와 나란히)
HEAD = ('| 룰 | SPY (13b) / (13) | QQQ (13b) / (13) | QLD (13b) / (13) | 비용 0.1% Calmar SPY / QQQ / QLD (13b) |\n|---|---|---|---|---|')


def cell(sym, W, dw, start):
    a = run(sym, W, dw, True, start)['m']
    b = run(sym, W, dw, False, start)['m'] if W is not None else a
    return f"{a['cagr']*100:.2f}% / {a['mdd']*100:.1f}% / **{a['calmar']:.2f}** ({b['calmar']:.2f})"


WINS = [('전 기간', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
W_vals = [0.25, 0.5, 0.75]
SH1, SH2 = {}, {}
for wname, smap in WINS:
    L += [f"## 1축 W (d_w=5) × {wname} — 셀 = CAGR / MDD / Calmar(13b) (괄호 = 13단계 상승 조건 없음)", '', HEAD]
    L.append('| **현행** | ' + ' | '.join(cell(s, None, 15, smap[s]) for s in SYMS) + ' | ' + ' / '.join(f"{run(s, None, 15, True, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    for W in W_vals + [1.0]:
        lab = f"W={W}, d_w=5" if W < 1.0 else 'W=1.0 상한, d_w=5'
        L.append(f"| {lab} | " + ' | '.join(cell(s, W, 5, smap[s]) for s in SYMS) + ' | ' + ' / '.join(f"{run(s, W, 5, True, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    L.append('')
    for sym in SYMS:
        cs = [run(sym, W, 5, True, smap[sym])['m']['calmar'] for W in W_vals]
        SH1[(wname, sym)] = (shape(cs), W_vals[cs.index(max(cs))])
        L.append(f"- {sym} {wname}: {' → '.join(f'W={W}: {c:.2f}' for W, c in zip(W_vals, cs))} → **{shape(cs)}** (최선 W={W_vals[cs.index(max(cs))]})")
    L.append('')
best_W = max(W_vals, key=lambda W: (run('SPY', W, 5)['m']['calmar'] + run('QQQ', W, 5)['m']['calmar']) / 2)
dw_vals = [1, 5, 8, 12]
for wname, smap in WINS:
    L += [f"## 2축 d_w (W={best_W}) × {wname}", '', HEAD]
    L.append('| **현행** | ' + ' | '.join(cell(s, None, 15, smap[s]) for s in SYMS) + ' | ' + ' / '.join(f"{run(s, None, 15, True, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    for dw in dw_vals:
        L.append(f"| W={best_W}, d_w={dw} | " + ' | '.join(cell(s, best_W, dw, smap[s]) for s in SYMS) + ' | ' + ' / '.join(f"{run(s, best_W, dw, True, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    L.append('')
    for sym in SYMS:
        cs = [run(sym, best_W, dw, True, smap[sym])['m']['calmar'] for dw in dw_vals]
        SH2[(wname, sym)] = (shape(cs), dw_vals[cs.index(max(cs))])
        L.append(f"- {sym} {wname}: {' → '.join(f'd_w={dw}: {c:.2f}' for dw, c in zip(dw_vals, cs))} → **{shape(cs)}** (최선 d_w={dw_vals[cs.index(max(cs))]})")
    L.append('')

ALL = [(None, 15, '현행')] + [(W, 5, f"W={W},d5") for W in W_vals] + [(best_W, dw, f"W={best_W},d{dw}") for dw in dw_vals if dw != 5]
# 구간 분해
L += ['## 구간 초과수익 분해 (log %p vs B&H) — 13b / (13) · 2000~2010 에서 QQQ 손실이 사라졌는가', '', '| 룰 | ' + ' | '.join(f"{s} {n}" for s in SYMS for n, _, _ in DECOMP[:2]) + ' |', '|---|' + '---|' * 6]
for W, dw, lab in ALL:
    cells = []
    for s in SYMS:
        a = run(s, W, dw, True)
        b = run(s, W, dw, False) if W is not None else a
        for n, _, _ in DECOMP[:2]:
            cells.append(f"{a['dec'][n]*100:+.0f} ({b['dec'][n]*100:+.0f})")
    L.append(f"| {lab} | " + ' | '.join(cells) + ' |')
L.append('')
# 사건 표
L += ['## 사건 표 — 매도일 (고점 대비 %) · 현행 대비 앞당긴 일 / 덜 맞은 %p — 13b (괄호 = 13단계 값)', '']
for sym in SYMS:
    L += [f"### {sym}", '', '| 사건 | ' + ' | '.join(lab for _, _, lab in ALL) + ' |', '|---|' + '---|' * len(ALL)]
    for ename, a, b in EVENTS:
        if a < FULL[sym]:
            continue
        base_e = next((e for e in BASE[sym]['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
        cells = []
        for W, dw, lab in ALL:
            r = run(sym, W, dw, True)
            e = next((e for e in r['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
            if e is None:
                cells.append('매도 없음')
                continue
            txt = f"{e['sell']} ({e['dd_at_sell']*100:.1f}%)"
            if base_e is not None and lab != '현행':
                txt += f" · {base_e['i0']-e['i0']:+d}일 / {(e['dd_at_sell']-base_e['dd_at_sell'])*100:+.1f}%p"
                r13 = run(sym, W, dw, False)
                e13 = next((x for x in r13['eps'] if a - dt.timedelta(days=45) <= x['sell'] <= b + dt.timedelta(days=90)), None)
                if e13:
                    txt += f" (13: {base_e['i0']-e13['i0']:+d}일 / {(e13['dd_at_sell']-base_e['dd_at_sell'])*100:+.1f}%p)"
            cells.append(txt)
        L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
    L.append('')
# 허위 경보
L += ['## 강세장 허위 경보 — 13b (괄호 = 13단계)', '', '| 룰 | SPY 건수 / 비용 | 신규 SPY | QQQ 건수 / 비용 | 신규 QQQ | QLD 건수 / 비용 |', '|---|---|---|---|---|---|']
NEW = {}
for W, dw, lab in ALL:
    cells = []
    for s in SYMS:
        a = run(s, W, dw, True)
        b = run(s, W, dw, False) if W is not None else a
        new = [e for e in a['eps'] if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in BASE[s]['eps'])]
        NEW[(s, lab)] = new
        cells.append(f"{a['bull_n']} / {a['bull_cost']*100:+.0f}% ({b['bull_n']} / {b['bull_cost']*100:+.0f}%)")
        if s != 'QLD':
            new13 = [e for e in b['eps'] if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in BASE[s]['eps'])] if W is not None else []
            cells.append(f"{len(new)} ({len(new13)})")
    L.append(f"| {lab} | " + ' | '.join(cells) + ' |')
L += ['', '### 새 허위 경보 목록 (13b) — 13단계 목록과 대조', '', '| 룰 | 자산 | 매도일 | 재매수일 | HY 상승폭 | 비용 | 13단계에도 있었나 |', '|---|---|---|---|---|---|---|']
for W, dw, lab in ALL[1:]:
    for s in JUDGE:
        new13 = run(s, W, dw, False)['eps']
        for e in NEW[(s, lab)]:
            was = any(abs((e['sell'] - x['sell']).days) <= 10 for x in new13 if x['tag'] == '강세장')
            L.append(f"| {lab} | {s} | {e['sell']} | {e['buy']} | +{e['hy_rise']:.2f}%p | {e['cost']*100:+.1f}% | {'Y' if was else '**신규**'} |")
L.append('')
# 약한 상태 일수
L += ['## 약한 경보 상태 일수 — 13b (괄호 = 13단계)', '', '| W | 자산 | 약한 상태 일수 (비율) | 하락 구간 안 비율 | 63일 뒤 −10% 이하 비율 |', '|---|---|---|---|---|']
for W in W_vals + [1.0]:
    for s in JUDGE:
        a, b = run(s, W, 5, True), run(s, W, 5, False)
        n, nb = a['n_weak'], b['n_weak']
        L.append(f"| {W} | {s} | {n} ({n/len(a['dates'])*100:.0f}%) ({nb}, {nb/len(b['dates'])*100:.0f}%) | {a['weak_bear']/n*100 if n else 0:.0f}% ({b['weak_bear']/nb*100 if nb else 0:.0f}%) | {a['weak_fwd']/n*100 if n else 0:.0f}% ({b['weak_fwd']/nb*100 if nb else 0:.0f}%) |")
L.append('')
# 채택
L += ['## 채택 기준 판정 (13b)', '', '| 룰 | SPY Calmar | QQQ Calmar | ① | ② | ③ 고원 | ④ | ⑤ 적립 N=3·7 최악 (SPY / QQQ) | 결과 |', '|---|---|---|---|---|---|---|---|---|']
base_dca = {s: {N: dca_worst(BASE[s]['dates'], BASE[s]['eq'], N) for N in (3, 7)} for s in JUDGE}
cands = []
for W, dw, lab in ALL[1:]:
    rs = {s: run(s, W, dw, True) for s in JUDGE}
    p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in JUDGE)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE)
    sh = SH1 if dw == 5 else SH2
    p3 = all(sh[(w, s)][0] == '고원' for w, _ in WINS for s in JUDGE)
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in JUDGE)
    dca = {s: {N: dca_worst(rs[s]['dates'], rs[s]['eq'], N) for N in (3, 7)} for s in JUDGE}
    p5 = all(dca[s][N] >= base_dca[s][N] - 1e-9 for s in JUDGE for N in (3, 7))
    ok = p1 and p2 and p3 and p4 and p5
    if ok:
        cands.append(lab)
    L.append(f"| {lab} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} | {'O' if p4 else 'X'} | {'O' if p5 else 'X'} ({' / '.join(f'{dca[s][3]:.2f}·{dca[s][7]:.2f}' for s in JUDGE)}) | {'**후보**' if ok else '—'} |")
L.append(f"| 현행 | {BASE['SPY']['m']['calmar']:.2f} | {BASE['QQQ']['m']['calmar']:.2f} | 기준 | 기준 | 기준 | 기준 | 기준 ({' / '.join(f'{base_dca[s][3]:.2f}·{base_dca[s][7]:.2f}' for s in JUDGE)}) | |")
L += ['', f"후보: {cands if cands else '없음'}", '', '## 결론', '', '(표를 보고 작성)', '']
write_md(OUT, L)
json.dump({'ref_ok': ref_ok, 'best_W': best_W, 'candidates': cands}, open(__import__('mahy_lib').BASE / 'stage13b_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
