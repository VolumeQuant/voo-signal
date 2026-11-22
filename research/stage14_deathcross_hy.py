# -*- coding: utf-8 -*-
"""14단계 본 측정. 약한 HY + 자기 지수 20/200 데드크로스 → MA 매도 확인 단축 -> STAGE14_DEATHCROSS_HY.md
A: (HY − 126일 저점 ≥ W AND HY > 20일 전) AND (SMA20 < SMA200, 자기 지수) → 매도 확인 d_w. 해제 = 어느 한쪽 깨지면.
B: (SMA20 < SMA200) 만 → d_w.  13b 상태기계 그대로(매수 15 · 강한 단계 불변).
격자 A: W {0.5,0.75} × d_w {1,5} · B: d_w {1,5}. 비교열 = 현행 · 13b 최선(W=0.75, d5, HY 만)."""
import datetime as dt
import json
import math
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
HY_RISE = {d: (v[2] - v[3]) for d, v in HS.items() if v[3] is not None}
HY_MOM = {d: (hv[i] > hv[i - HY_MOM_LAG]) for i, d in enumerate(hd) if i >= HY_MOM_LAG}
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS = [('2022-01~03', D(2022, 1, 1), D(2022, 3, 31)), ('2018-10~12', D(2018, 10, 1), D(2018, 12, 31)), ('2025-02~04', D(2025, 2, 1), D(2025, 4, 30)),
          ('2000-03~', D(2000, 3, 1), D(2000, 12, 31)), ('2007-10~', D(2007, 10, 1), D(2008, 6, 30))]
DECOMP = [('2000~2010', D(2000, 1, 1), D(2010, 12, 31)), ('2011~', D(2011, 1, 1), D(2030, 1, 1))]
# 룰 = (mode, W, dw): mode 'cur' 현행 / 'hy' 13b(HY 만) / 'A' / 'B'
RULES = [('cur', None, 15, '현행'), ('hy', 0.75, 5, '13b 최선 W=0.75,d5'),
         ('A', 0.5, 1, 'A W=0.5,d1'), ('A', 0.5, 5, 'A W=0.5,d5'), ('A', 0.75, 1, 'A W=0.75,d1'), ('A', 0.75, 5, 'A W=0.75,d5'),
         ('B', None, 1, 'B d1'), ('B', None, 5, 'B d5')]
CACHE, MA_CACHE = {}, {}


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def ma_state(sym, mode, W, dw):
    idx_key = 'SPY' if sym == 'SPY' else 'QQQ'
    key = (idx_key, mode, W, dw)
    if key in MA_CACHE:
        return MA_CACHE[key]
    idx_dates, idx_close = sig_for(sig, idx_key)
    ma = rolling_mean(idx_close, MA_PERIOD)
    ma20 = rolling_mean(idx_close, 20)
    dsi = [d for d, m in zip(idx_dates, ma) if m is not None]
    hy_weak = ffill_lookup({d: (HY_RISE[d] >= W and HY_MOM.get(d, False)) for d in HY_RISE}, dsi, False) if W is not None else None
    dead = {d: (a < b) for d, a, b in zip(idx_dates, ma20, ma) if a is not None and b is not None}
    cond = []
    for i, d in enumerate(dsi):
        if mode == 'cur':
            cond.append(False)
        elif mode == 'hy':
            cond.append(hy_weak[i])
        elif mode == 'A':
            cond.append(hy_weak[i] and dead.get(d, False))
        else:
            cond.append(dead.get(d, False))
    state, sb, sa, i = False, 0, 0, 0
    out, ck = {}, {}
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        if c < m:
            sb, sa = sb + 1, 0
        else:
            sa, sb = sa + 1, 0
        thr = dw if cond[i] else MA_CONFIRM
        if not state and sb >= thr:
            state = True
        elif state and sa >= MA_CONFIRM:
            state = False
        out[d], ck[d] = state, cond[i]
        i += 1
    MA_CACHE[key] = (out, ck)
    return MA_CACHE[key]


def run(sym, mode, W, dw, start=None):
    start = start or FULL[sym]
    key = (sym, mode, W, dw, start)
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    st, ck = ma_state(sym, mode, W, dw)
    ma_def = ffill_lookup(st, ds, False)
    cond = ffill_lookup(ck, ds, False)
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
                    'tag': regime_tag(ds[i0], ds[i1]), 'dd_at_sell': adj[i0] / max(adj[:i0 + 1]) - 1, 'hy_rise': rise_map[i0 - 1], 'cond': cond[i0 - 1]})
    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    n_on = sum(1 for c in cond if c)
    in_bear = sum(1 for d, c in zip(ds, cond) if c and any(a <= d <= b for _, a, b in SLOW + FAST))
    fwd_down = sum(1 for k, c in enumerate(cond) if c and k + 63 < len(ds) and adj[k + 63] / adj[k] - 1 <= -0.10)
    dec = {}
    for name, a, b in DECOMP:
        dec[name] = sum(math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1]) for k in range(1, len(ds)) if a <= ds[k] <= b)
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'mc': metrics(ds, eqc), 'eps': eps,
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0,
         'n_on': n_on, 'on_bear': in_bear, 'on_fwd': fwd_down, 'dec': dec}
    CACHE[key] = r
    return r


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


BASE = {s: run(s, 'cur', None, 15) for s in SYMS}
WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
L = ['# 14단계 본 측정. 약한 HY + 자기 지수 20/200 데드크로스 → MA 매도 확인 단축', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 13b 상태기계 그대로(MA200 · 매수 15 · 강한 단계 불변 · 이자 0 · 비용 0 / 0.1%)", '',
     '단축 조건: **A** = (HY − 126일 저점 ≥ W AND HY > 20거래일 전) AND (자기 지수 SMA20 < SMA200) · **B** = (자기 지수 SMA20 < SMA200) 만. 조건이 켜진 날 MA200 아래 연속 d_w 에서 매도(평소 15), 어느 한쪽 깨지면 즉시 15 로. 데드크로스 지수 = SPY→^GSPC, QQQ·QLD→^NDX.',
     '비교열 = 현행 · 13b 최선(W=0.75, d5, HY 만). 채택 ①~⑤ 13b 와 동일. ③ 고원 = 격자가 작아 "같은 축 이웃(A: W 다른 값 · d_w 다른 값, B: d_w 다른 값)과 Calmar 차 ≤0.05, 두 구간·SPY·QQQ 모두" 로 적용.', '']
HEAD = '| 룰 | SPY CAGR / MDD / Calmar / 매매 / 침수 | QQQ | QLD | 비용 0.1% Calmar SPY / QQQ / QLD |\n|---|---|---|---|---|'
for wname, smap in WINS:
    L += [f"## 성적 × {wname}", '', HEAD]
    for mode, W, dw, lab in RULES:
        cells = []
        for s in SYMS:
            r = run(s, mode, W, dw, smap[s])
            m = r['m']
            cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(r['tr'])} / {m['uw_years']:.1f}년")
        L.append(f"| {'**' + lab + '**' if mode == 'cur' else lab} | " + ' | '.join(cells) + ' | ' + ' / '.join(f"{run(s, mode, W, dw, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    L.append('')
# 분해
L += ['## 구간 초과수익 분해 (전 기간, log %p vs B&H)', '', '| 룰 | SPY 2000~2010 | SPY 2011~ | QQQ 2000~2010 | QQQ 2011~ | QLD 2000~2010 | QLD 2011~ |', '|---|---|---|---|---|---|---|']
for mode, W, dw, lab in RULES:
    cells = []
    for s in SYMS:
        r = run(s, mode, W, dw)
        cells += [f"{r['dec'][n]*100:+.0f}" for n, _, _ in DECOMP]
    L.append(f"| {lab} | " + ' | '.join(cells) + ' |')
L.append('')
# 사건 표
L += ['## 사건 표 — 매도일 (고점 대비 %) · 현행 대비 앞당긴 거래일 / 덜 맞은 %p', '']
for s in SYMS:
    L += [f"### {s}", '', '| 사건 | ' + ' | '.join(lab for _, _, _, lab in RULES) + ' |', '|---|' + '---|' * len(RULES)]
    for ename, a, b in EVENTS:
        if a < FULL[s]:
            continue
        base_e = next((e for e in BASE[s]['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
        cells = []
        for mode, W, dw, lab in RULES:
            r = run(s, mode, W, dw)
            e = next((e for e in r['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
            if e is None:
                cells.append('매도 없음')
                continue
            txt = f"{e['sell']} ({e['dd_at_sell']*100:.1f}%)"
            if base_e is not None and mode != 'cur':
                txt += f" · {base_e['i0']-e['i0']:+d}일 / {(e['dd_at_sell']-base_e['dd_at_sell'])*100:+.1f}%p"
            cells.append(txt)
        L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
    L.append('')
# 허위 경보
L += ['## 강세장 허위 경보 — 건수 / 비용 · 신규(현행 22건과 겹치지 않는 에피소드)', '', '| 룰 | SPY | 신규 SPY | QQQ | 신규 QQQ | QLD |', '|---|---|---|---|---|---|']
NEW = {}
for mode, W, dw, lab in RULES:
    cells = []
    for s in SYMS:
        r = run(s, mode, W, dw)
        new = [e for e in r['eps'] if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in BASE[s]['eps'])]
        NEW[(s, lab)] = new
        cells.append(f"{r['bull_n']} / {r['bull_cost']*100:+.0f}%")
        if s != 'QLD':
            cells.append(str(len(new)))
    L.append(f"| {lab} | " + ' | '.join(cells) + ' |')
L += ['', '### 신규 허위 경보 목록 (SPY · QQQ) — 13b 최선과 대조', '', '| 룰 | 자산 | 매도일 | 재매수일 | HY 상승폭 | 비용 | 13b 최선에도 있었나 |', '|---|---|---|---|---|---|---|']
for mode, W, dw, lab in RULES[1:]:
    for s in JUDGE:
        ref = NEW[(s, RULES[1][3])]
        for e in NEW[(s, lab)]:
            was = any(abs((e['sell'] - x['sell']).days) <= 10 for x in ref)
            L.append(f"| {lab} | {s} | {e['sell']} | {e['buy']} | +{e['hy_rise']:.2f}%p | {e['cost']*100:+.1f}% | {'Y' if was else '**신규**'} |")
L.append('')
# 조건 켜진 일수
L += ['## 단축 조건이 켜져 있던 일수와 실제 하락 비율 (전 기간, 자산 거래일)', '', '| 룰 | 자산 | 켜진 일수 (비율) | 2단계 하락 구간 안 비율 | 63일 뒤 −10% 이하 비율 |', '|---|---|---|---|---|']
for mode, W, dw, lab in RULES[1:]:
    if dw != 5 and mode != 'B':
        continue
    for s in JUDGE:
        r = run(s, mode, W, dw)
        n = r['n_on']
        L.append(f"| {lab} | {s} | {n} ({n/len(r['dates'])*100:.0f}%) | {r['on_bear']/n*100 if n else 0:.0f}% | {r['on_fwd']/n*100 if n else 0:.0f}% |")
L.append('')
# 채택
base_dca = {s: {N: dca_worst(BASE[s]['dates'], BASE[s]['eq'], N) for N in (3, 7)} for s in JUDGE}


def neighbors(rule):
    mode, W, dw, _ = rule
    out = []
    for r in RULES:
        if r[0] != mode or r is rule:
            continue
        if mode == 'A' and ((r[1] == W) != (r[2] == dw)):
            out.append(r)
        if mode == 'B':
            out.append(r)
    return out


L += ['## 채택 기준 판정', '', '| 룰 | SPY Calmar | QQQ Calmar | ① | ② | ③ 고원(이웃 ≤0.05) | ④ | ⑤ 적립 N=3·7 최악 (SPY / QQQ) | 결과 |', '|---|---|---|---|---|---|---|---|---|']
cands = []
for rule in RULES[1:]:
    mode, W, dw, lab = rule
    rs = {s: run(s, mode, W, dw) for s in JUDGE}
    p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in JUDGE)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE)
    nb = neighbors(rule)
    p3 = bool(nb) and all(abs(run(s, mode, W, dw, st)['m']['calmar'] - run(s, q[0], q[1], q[2], st)['m']['calmar']) <= 0.05 + 1e-9
                          for q in nb for s in JUDGE for _, smap in WINS for st in [smap[s]])
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in JUDGE)
    dca = {s: {N: dca_worst(rs[s]['dates'], rs[s]['eq'], N) for N in (3, 7)} for s in JUDGE}
    p5 = all(dca[s][N] >= base_dca[s][N] - 1e-9 for s in JUDGE for N in (3, 7))
    ok = p1 and p2 and p3 and p4 and p5 and mode in ('A', 'B')
    if ok:
        cands.append(lab)
    L.append(f"| {lab} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'}{'' if nb else '(이웃 없음)'} | {'O' if p4 else 'X'} | {'O' if p5 else 'X'} ({' / '.join(f'{dca[s][3]:.2f}·{dca[s][7]:.2f}' for s in JUDGE)}) | {'**후보**' if ok else '—'} |")
L.append(f"| 현행 | {BASE['SPY']['m']['calmar']:.2f} | {BASE['QQQ']['m']['calmar']:.2f} | 기준 | 기준 | 기준 | 기준 | 기준 ({' / '.join(f'{base_dca[s][3]:.2f}·{base_dca[s][7]:.2f}' for s in JUDGE)}) | |")
L += ['', f"후보: {cands if cands else '없음'}", '', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE14_DEATHCROSS_HY.md', L)
json.dump({'candidates': cands}, open(__import__('mahy_lib').BASE / 'stage14_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
