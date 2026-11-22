# -*- coding: utf-8 -*-
"""13단계. HY 두 단계 — 약한 신용 경보로 MA 매도 확인일수 단축 -> STAGE13_HY_TWO_TIER.md
약한 경보 = HY − 126일 저점 ≥ W (지속·상승 조건 없음). 그 상태에서 MA200 아래 연속 d_w 일이면 매도(평소 15). 매수 15 · 강한 단계(+1.0/5일/해제 20) 불변.
1축 W {0.25,0.5,0.75} (d_w=5) · 2축 d_w {1,5,8,12} (W=1축 최선) · 참조 W=1.0,d_w=5.
자산 SPY(1997~)·QQQ(1999~)·QLD(2006~), 2011~ 병기. ⑤ 적립 롤링 N=3·7 최악 비율(10단계 방식)."""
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
HY_RISE = {d: (v[2] - v[3]) for d, v in HS.items() if v[3] is not None}   # hy − 126일 저점
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS = [('2022-01~03', D(2022, 1, 1), D(2022, 3, 31)), ('2018-10~12', D(2018, 10, 1), D(2018, 12, 31)), ('2025-02~04', D(2025, 2, 1), D(2025, 4, 30)),
          ('2000-03~', D(2000, 3, 1), D(2000, 12, 31)), ('2007-10~', D(2007, 10, 1), D(2008, 6, 30))]
CACHE, MA_CACHE = {}, {}


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def ma_state(sym, W, dw):
    """index 날짜별 MA leg 방어 상태. W=None → 현행(항상 15)."""
    idx_key = 'SPY' if sym == 'SPY' else 'QQQ'
    key = (idx_key, W, dw)
    if key in MA_CACHE:
        return MA_CACHE[key]
    idx_dates, idx_close = sig_for(sig, idx_key)
    ma = rolling_mean(idx_close, MA_PERIOD)
    dsi = [d for d, m in zip(idx_dates, ma) if m is not None]
    weak = ffill_lookup({d: (r >= W) for d, r in HY_RISE.items()}, dsi, False) if W is not None else [False] * len(dsi)
    state, sb, sa = False, 0, 0
    out, wk = {}, {}
    i = 0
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
        out[d] = state
        wk[d] = weak[i]
        i += 1
    MA_CACHE[key] = (out, wk)
    return MA_CACHE[key]


def run(sym, W, dw, start=None):
    start = start or FULL[sym]
    key = (sym, W, dw, start)
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    st, wk = ma_state(sym, W, dw)
    ma_def = ffill_lookup(st, ds, False)
    weak = ffill_lookup(wk, ds, False)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    eps = []
    rise_map = ffill_lookup(HY_RISE, ds, 0.0)
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0 = pos[sl[0]]
        i1 = pos[b[0]] if b else len(ds) - 1
        peak = max(adj[:i0 + 1])
        eps.append({'i0': i0, 'i1': i1, 'open': b is None, 'sell': ds[i0], 'buy': ds[i1], 'cost': adj[i1] / adj[i0] - 1,
                    'tag': regime_tag(ds[i0], ds[i1]), 'dd_at_sell': adj[i0] / peak - 1, 'hy_rise': rise_map[i0 - 1], 'weak': weak[i0 - 1]})
    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    # 약한 상태 일수 · 실제 하락 비율
    n_weak = sum(1 for w in weak if w)
    in_bear = sum(1 for d, w in zip(ds, weak) if w and any(a <= d <= b for _, a, b in SLOW + FAST))
    fwd_down = 0
    for k, w in enumerate(weak):
        if w and k + 63 < len(ds) and adj[k + 63] / adj[k] - 1 <= -0.10:
            fwd_down += 1
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'mc': metrics(ds, eqc), 'eps': eps,
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0,
         'n_weak': n_weak, 'weak_bear': in_bear, 'weak_fwd': fwd_down}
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


CUR = (None, 15)
BASE = {sym: run(sym, *CUR) for sym in SYMS}
HEAD = ('| 룰 | SPY CAGR / MDD / Calmar / 매매 / 침수 | QQQ CAGR / MDD / Calmar / 매매 / 침수 | QLD CAGR / MDD / Calmar / 매매 / 침수 | 비용 0.1% Calmar SPY / QQQ / QLD |\n'
        '|---|---|---|---|---|')


def row(label, W, dw, start_map, mark=False):
    cells, costs = [], []
    for sym in SYMS:
        r = run(sym, W, dw, start_map[sym])
        m = r['m']
        cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / {m['calmar']:.2f} / {len(r['tr'])} / {m['uw_years']:.1f}년")
        costs.append(f"{r['mc']['calmar']:.2f}")
    return f"| {'**' + label + '**' if mark else label} | " + ' | '.join(cells) + ' | ' + ' / '.join(costs) + ' |'


WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
L = ['# 13단계. HY 두 단계 — 약한 신용 경보로 MA 매도 확인일수 단축', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = MA200 · 매수 15 · 강한 단계(+1.0 / 5일 / 해제 20) 불변 · 체결 다음 날 종가 · 이자 0 · 비용 0(0.1% 병기)", '',
     '정의: 약한 경보 상태 = 그날 HY − 126일 저점 ≥ W (지속·상승 조건 없음, HY 공표일 기준 ffill). 상태 중엔 MA200 아래 연속일수 d_w 에서 매도, 아니면 15. 상태가 풀리면 다시 15. 매수 15 불변. 강한 단계는 그대로 전량 매도.',
     '판독 7단계 규칙(고원/단조/봉우리/혼합). 채택: ① Calmar > 현행 SPY·QQQ ② MDD ≤ 현행 × 1.2 ③ 고원(두 구간·SPY·QQQ) ④ 비용 0.1% 반영 ① ⑤ 적립 롤링 N=3·7 최악 비율 ≥ 현행(SPY·QQQ 전 기간). QLD 는 참고.',
     '사건 표: 매도일 = 사건 창 시작 45일 전 ~ 끝 90일 후 사이 첫 매도 체결, 고점 대비 % = 그때 자산 수정종가 / 직전 고점 − 1.', '']

# ---- 1축
W_vals = [0.25, 0.5, 0.75]
rules1 = [(W, 5) for W in W_vals]
SH1 = {}
for wname, smap in WINS:
    L += [f"## 1축 W (d_w=5) × {wname}", '', HEAD, row('현행 (W 없음, 15)', None, 15, smap, True)]
    for W, dw in rules1:
        L.append(row(f"W={W}, d_w={dw}", W, dw, smap))
    L.append(row('참조 W=1.0, d_w=5', 1.0, 5, smap))
    L.append('')
    for sym in SYMS:
        cs = [run(sym, W, dw, smap[sym])['m']['calmar'] for W, dw in rules1]
        s = shape(cs)
        SH1[(wname, sym)] = (s, W_vals[cs.index(max(cs))])
        L.append(f"- {sym} {wname}: {' → '.join(f'W={W}: {c:.2f}' for W, c in zip(W_vals, cs))} → **{s}** (최선 W={W_vals[cs.index(max(cs))]}) · 현행 {BASE[sym]['m']['calmar'] if smap[sym] == FULL[sym] else run(sym, None, 15, smap[sym])['m']['calmar']:.2f}")
    L.append('')
ref_same = all(abs(run(s, 1.0, 5)['m']['cagr'] - BASE[s]['m']['cagr']) < 1e-9 for s in SYMS)
L.append(f"참조행 W=1.0, d_w=5 이 현행과 {'동일' if ref_same else '**동일하지 않음**'}: " + ' · '.join(f"{s} Calmar {run(s, 1.0, 5)['m']['calmar']:.2f} vs 현행 {BASE[s]['m']['calmar']:.2f}" for s in SYMS) + ' (강한 단계는 "20일 전보다 높음" 조건이 있어 +1.0 이상이지만 정체인 날에 약한 단계가 먼저 MA 를 5일로 줄임).')
L.append('')
best_W = max(W_vals, key=lambda W: (run('SPY', W, 5)['m']['calmar'] + run('QQQ', W, 5)['m']['calmar']) / 2)
# ---- 2축
dw_vals = [1, 5, 8, 12]
rules2 = [(best_W, dw) for dw in dw_vals]
SH2 = {}
for wname, smap in WINS:
    L += [f"## 2축 d_w (W={best_W} = 1축 최선, 양자산 평균 Calmar) × {wname}", '', HEAD, row('현행 (W 없음, 15)', None, 15, smap, True)]
    for W, dw in rules2:
        L.append(row(f"W={W}, d_w={dw}", W, dw, smap))
    L.append('')
    for sym in SYMS:
        cs = [run(sym, W, dw, smap[sym])['m']['calmar'] for W, dw in rules2]
        s = shape(cs)
        SH2[(wname, sym)] = (s, dw_vals[cs.index(max(cs))])
        L.append(f"- {sym} {wname}: {' → '.join(f'd_w={dw}: {c:.2f}' for dw, c in zip(dw_vals, cs))} → **{s}** (최선 d_w={dw_vals[cs.index(max(cs))]})")
    L.append('')

ALL_RULES = [(None, 15, '현행')] + [(W, 5, f"W={W},d5") for W in W_vals] + [(best_W, dw, f"W={best_W},d{dw}") for dw in dw_vals if dw != 5] + [(1.0, 5, '참조 W=1.0,d5')]

# ---- 사건 표
L += ['## 사건 표 — 매도일 · 매도가(고점 대비 %) · 현행 대비 앞당긴 거래일 / 덜 맞은 %p', '']
for sym in SYMS:
    L += [f"### {sym}", '', '| 사건 | ' + ' | '.join(lab for _, _, lab in ALL_RULES) + ' |', '|---|' + '---|' * len(ALL_RULES)]
    for ename, a, b in EVENTS:
        if a < FULL[sym]:
            continue
        cells = []
        base_r = BASE[sym]
        base_e = next((e for e in base_r['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
        for W, dw, lab in ALL_RULES:
            r = run(sym, W, dw)
            e = next((e for e in r['eps'] if a - dt.timedelta(days=45) <= e['sell'] <= b + dt.timedelta(days=90)), None)
            if e is None:
                cells.append('매도 없음')
            else:
                txt = f"{e['sell']} ({e['dd_at_sell']*100:.1f}%)"
                if base_e is not None and lab != '현행':
                    txt += f" · {base_e['i0'] - e['i0']:+d}일 / {(e['dd_at_sell'] - base_e['dd_at_sell'])*100:+.1f}%p"
                cells.append(txt)
        L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
    L.append('')

# ---- 허위 경보 표
L += ['## 강세장 허위 경보 — 건수 · 비용 · 새로 생긴 건 (전 기간)', '', '| 룰 | SPY 건수 / 비용 | 신규(SPY) | QQQ 건수 / 비용 | 신규(QQQ) | QLD 건수 / 비용 |', '|---|---|---|---|---|---|']
NEW = {}
for W, dw, lab in ALL_RULES:
    cells = []
    for sym in SYMS:
        r = run(sym, W, dw)
        base_eps = [e for e in BASE[sym]['eps'] if e['tag'] == '강세장']
        new = [e for e in r['eps'] if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in BASE[sym]['eps'])]
        NEW[(sym, lab)] = new
        cells.append(f"{r['bull_n']} / {r['bull_cost']*100:+.0f}%")
        if sym != 'QLD':
            cells.append(str(len(new)))
    L.append(f"| {lab} | " + ' | '.join(cells) + ' |')
L.append('')
L += ['### 새로 생긴 허위 경보 목록 (SPY · QQQ, 전 기간) — 매도일 · 당시 HY 상승폭(−126일 저점) · 약한 상태 · 되사기 비용', '', '| 룰 | 자산 | 매도일 | 재매수일 | HY 상승폭 | 약한 상태 | 비용 |', '|---|---|---|---|---|---|---|']
for W, dw, lab in ALL_RULES[1:]:
    for sym in JUDGE:
        for e in NEW[(sym, lab)]:
            L.append(f"| {lab} | {sym} | {e['sell']} | {e['buy']} | +{e['hy_rise']:.2f}%p | {'Y' if e['weak'] else 'N'} | {e['cost']*100:+.1f}% |")
L.append('')
# ---- 약한 상태 일수
L += ['## 약한 경보 상태 일수와 실제 하락 비율 (전 기간, 자산 거래일 기준)', '', '| W | 자산 | 약한 상태 일수 (전체 대비) | 2단계 하락 구간(느린+빠른) 안 비율 | 이후 63거래일 −10% 이하 비율 |', '|---|---|---|---|---|']
for W in W_vals + [1.0]:
    for sym in JUDGE:
        r = run(sym, W, 5)
        n = r['n_weak']
        L.append(f"| {W} | {sym} | {n} ({n/len(r['dates'])*100:.0f}%) | {r['weak_bear']/n*100 if n else 0:.0f}% | {r['weak_fwd']/n*100 if n else 0:.0f}% |")
L.append('')

# ---- 채택 판정
L += ['## 채택 기준 판정', '', '| 룰 | SPY Calmar | QQQ Calmar | ① | ② | ③ 고원 | ④ | ⑤ 적립 N=3·7 최악 (SPY / QQQ) | 결과 |', '|---|---|---|---|---|---|---|---|---|']
base_dca = {s: {N: dca_worst(BASE[s]['dates'], BASE[s]['eq'], N) for N in (3, 7)} for s in JUDGE}
cands = []
for W, dw, lab in ALL_RULES[1:]:
    rs = {s: run(s, W, dw) for s in JUDGE}
    p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in JUDGE)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE)
    sh = SH1 if dw == 5 and W in W_vals else SH2
    p3 = all(sh[(w, s)][0] == '고원' for w, _ in WINS for s in JUDGE) if (W, dw) != (1.0, 5) else False
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in JUDGE)
    dca = {s: {N: dca_worst(rs[s]['dates'], rs[s]['eq'], N) for N in (3, 7)} for s in JUDGE}
    p5 = all(dca[s][N] >= base_dca[s][N] - 1e-9 for s in JUDGE for N in (3, 7))
    ok = p1 and p2 and p3 and p4 and p5
    if ok:
        cands.append(lab)
    dca_txt = ' / '.join(f"{dca[s][3]:.2f}·{dca[s][7]:.2f}" for s in JUDGE)
    L.append(f"| {lab} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} | {'O' if p4 else 'X'} | {'O' if p5 else 'X'} ({dca_txt}) | {'**후보**' if ok else '—'} |")
L.append(f"| 현행 | {BASE['SPY']['m']['calmar']:.2f} | {BASE['QQQ']['m']['calmar']:.2f} | 기준 | 기준 | 기준 | 기준 | 기준 ({' / '.join(f'{base_dca[s][3]:.2f}·{base_dca[s][7]:.2f}' for s in JUDGE)}) | |")
L += ['', f"후보: {cands if cands else '없음'}", '', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE13_HY_TWO_TIER.md', L)
json.dump({'best_W': best_W, 'candidates': cands}, open(__import__('mahy_lib').BASE / 'stage13_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
