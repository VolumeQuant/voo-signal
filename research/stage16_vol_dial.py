# -*- coding: utf-8 -*-
"""16단계. 변동성 조절 — 현행 룰 위에 비중 다이얼 -> STAGE16_VOL_DIAL.md
w = min(1, σ_target / σ_N), σ_N = 자기 지수(^GSPC/^NDX) 최근 N 거래일 일간수익률 표준편차(표본, ddof=1) × √252.
룰이 보유 상태일 때만 적용, 방어면 w=0. 목표와 현재 비중 차 < 5%p 면 거래 안 함. 조절분은 현금(이자 0). QLD 도 ^NDX σ 의 같은 w.
격자: 1축 N {10,20,60} (σ_t=16%) → 2축 σ_t {12,16,20}% (N = 1축 최선). 비교열 현행(w≡1)."""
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
BAND = 0.05
NS = [10, 20, 60]
SIGS = [12, 16, 20]
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
ONSET = [('2020-02-19~03-04', D(2020, 2, 19), D(2020, 3, 4)), ('2025-02-19~04-10', D(2025, 2, 19), D(2025, 4, 10)),
         ('2018-10-01~11-26', D(2018, 10, 1), D(2018, 11, 26)), ('2022-01-03~03-11', D(2022, 1, 3), D(2022, 3, 11))]
REBOUND = [('2020-04~06', D(2020, 4, 1), D(2020, 6, 30)), ('2023-01~03', D(2023, 1, 1), D(2023, 3, 31))]
CACHE, SIG_CACHE = {}, {}


def regime_of(d):
    for name, a, b in SLOW:
        if a <= d <= b:
            return '느린 약세장'
    for name, a, b in FAST:
        if a <= d <= b:
            return '빠른 폭락'
    return '강세장'


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def sigma_map(idx, N):
    """지수 날짜 -> 연율 σ_N (ddof=1)."""
    key = (idx, N)
    if key in SIG_CACHE:
        return SIG_CACHE[key]
    ds, cl = sig[idx]
    rets = [cl[i] / cl[i - 1] - 1 for i in range(1, len(cl))]
    out = {}
    s, s2 = 0.0, 0.0
    for i, r in enumerate(rets):
        s += r
        s2 += r * r
        if i >= N:
            s -= rets[i - N]
            s2 -= rets[i - N] ** 2
        if i >= N - 1:
            var = (s2 - s * s / N) / (N - 1)
            out[ds[i + 1]] = math.sqrt(max(var, 0.0) * 252)
    SIG_CACHE[key] = out
    return out


def run(sym, N, st, start=None, cost=0.0):
    """N=None 이면 현행(w≡1)."""
    start = start or FULL[sym]
    key = (sym, N, st, start, cost)
    if key in CACHE:
        return CACHE[key]
    idx = SIGNAL_INDEX[sym]
    daily = build_daily(A_[sym], sig[idx][0], sig[idx][1], hd, hv, start)
    ds, adj = daily['dates'], daily['adj']
    base = exposure_baseline(daily['ma_def'], daily['hy_def'])
    if N is None:
        target = base
        sg = [None] * len(ds)
        exp = list(base)
    else:
        sg = ffill_lookup(sigma_map(idx, N), ds, None)
        target = [0.0 if b == 0.0 else (min(1.0, st / 100.0 / s) if s and s > 0 else 1.0) for b, s in zip(base, sg)]
        exp, cur = [], target[0]
        for b, t in zip(base, target):
            if b == 0.0:
                cur = 0.0
            elif cur == 0.0 or abs(t - cur) >= BAND - 1e-12:
                cur = t
            exp.append(cur)
    eq, tr = simulate(ds, adj, exp, cost_rt=cost)
    m = metrics(ds, eq)
    hold_days = [k for k, b in enumerate(base) if b > 0]
    avg_w = sum(exp) / len(exp)
    avg_w_hold = sum(exp[k] for k in hold_days) / len(hold_days)
    # 구간 분해
    dec = {'느린 약세장': 0.0, '빠른 폭락': 0.0, '강세장': 0.0}
    for k in range(1, len(ds)):
        dec[regime_of(ds[k])] += math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
    # 에피소드(현행과 동일한 매도/매수 날짜)
    pos = {d: i for i, d in enumerate(ds)}
    eps = []
    in_def, i0 = False, None
    for k in range(1, len(ds)):
        d_prev = base[k - 1] == 0.0          # k 종가 체결 상태
        if d_prev and not in_def:
            in_def, i0 = True, k
        elif not d_prev and in_def:
            eps.append({'i0': i0, 'i1': k, 'sell': ds[i0], 'buy': ds[k], 'cost': adj[k] / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[k]), 'open': False})
            in_def = False
    if in_def:
        eps.append({'i0': i0, 'i1': len(ds) - 1, 'sell': ds[i0], 'buy': ds[-1], 'cost': adj[-1] / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[-1]), 'open': True})
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': m, 'exp': exp, 'target': target, 'sigma': sg, 'base': base,
         'avg_w': avg_w, 'avg_w_hold': avg_w_hold, 'dec': dec, 'eps': eps, 'pos': pos, 'close': daily['close']}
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


def shape(cs):
    """7단계 판독: 고원 / 단조↑ / 단조↓ / 봉우리 / 혼합(=봉우리 취급)."""
    if max(cs) - min(cs) <= 0.05:
        return '고원'
    if all(cs[i + 1] >= cs[i] - 1e-9 for i in range(len(cs) - 1)):
        return '단조↑'
    if all(cs[i + 1] <= cs[i] + 1e-9 for i in range(len(cs) - 1)):
        return '단조↓'
    k = max(range(len(cs)), key=lambda i: cs[i])
    if 0 < k < len(cs) - 1 and cs[k] - cs[k - 1] >= 0.05 and cs[k] - cs[k + 1] >= 0.05:
        return '봉우리'
    return '혼합'


def lab(N, st):
    return '현행 (w≡1)' if N is None else f"N={N}, σt={st}%"


def excess_window(r, a, b):
    """구간 안 (ln 룰 − ln B&H) 합, %p."""
    ds, eq, adj = r['dates'], r['eq'], r['adj']
    return sum(math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1]) for k in range(1, len(ds)) if a <= ds[k] <= b) * 100


# ---------------------------------------------------------------- 1축
WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
CUR = {s: run(s, None, None) for s in SYMS}
HEAD = '| 룰 | SPY CAGR / MDD / Calmar / 매매 / 침수 / 평균비중 | QQQ | QLD | 비용 0.1% Calmar SPY / QQQ / QLD |\n|---|---|---|---|---|'


def perf_table(rules, title):
    out = []
    for wname, smap in WINS:
        out += [f"### {title} × {wname}", '', HEAD]
        for N, st in rules:
            cells = []
            for s in SYMS:
                r = run(s, N, st, smap[s])
                m = r['m']
                cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(r['tr'])} / {m['uw_years']:.1f}년 / {r['avg_w']*100:.0f}% ({r['avg_w_hold']*100:.0f}%)")
            costs = ' / '.join(f"{run(s, N, st, smap[s], 0.001)['m']['calmar']:.2f}" for s in SYMS)
            out.append(f"| {'**' + lab(N, st) + '**' if N is None else lab(N, st)} | " + ' | '.join(cells) + f" | {costs} |")
        out.append('')
    return out


L = ['# 16단계. 변동성 조절 — 현행 룰 위에 비중 다이얼', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 현행 룰(MA200 15/15 · HY 126·1.0·5/20) 매도·매수 날짜 불변 · 이자 0 · 비용 0 / 왕복 0.1% · 신호 종가 → 다음 거래일 종가 체결", '',
     f"w = min(1, σ_target / σ_N). σ_N = 자기 지수(SPY→^GSPC, QQQ·QLD→^NDX) 최근 N 거래일 단순 일간수익률의 표본표준편차(ddof=1) × √252. 보유 상태에서만 적용, 방어면 w=0. 목표−현재 비중 차 < {BAND*100:.0f}%p 면 거래 없음(방어 진입·복귀는 항상 체결). 조절분 현금(이자 0). QLD 는 ^NDX σ 의 같은 w. w>1 없음.", '',
     '평균비중 = 전 기간 보유 비중 평균(괄호 = 룰이 보유 상태인 날만). 매매 = 비중이 바뀐 체결 횟수(다이얼 조정 포함). 1축 최선 = SPY·QQQ Calmar 평균(전 기간, 비용 0) 최대 N. 판독(7단계): 고원 = max−min ≤0.05 · 단조 · 봉우리 = 양 이웃보다 ≥0.05 높음 · 혼합 = 봉우리 취급.', '',
     '## 1축 N {10, 20, 60}, σ_target = 16%', '']
AX1 = [(None, None)] + [(N, 16) for N in NS]
L += perf_table(AX1, '성적')
score1 = {N: sum(run(s, N, 16)['m']['calmar'] for s in JUDGE) / 2 for N in NS}
N_BEST = max(NS, key=score1.get)
per_asset_best1 = {s: max(NS, key=lambda N: run(s, N, 16)['m']['calmar']) for s in JUDGE}
L += [f"1축 판독 (Calmar, 비용 0): " + ' · '.join(
    f"{s} {wn[:4]} [" + ', '.join(f"{run(s, N, 16, smap[s])['m']['calmar']:.2f}" for N in NS) + f"] {shape([run(s, N, 16, smap[s])['m']['calmar'] for N in NS])}"
    for s in JUDGE for wn, smap in WINS), '',
    f"**1축 최선 N = {N_BEST}** (SPY·QQQ 평균 Calmar " + ', '.join(f"N={N}: {score1[N]:.3f}" for N in NS) + f"; 자산별 최선 SPY N={per_asset_best1['SPY']} · QQQ N={per_asset_best1['QQQ']})", '']

# ---------------------------------------------------------------- 2축
L += [f"## 2축 σ_target {{12, 16, 20}}%, N = {N_BEST}", '']
AX2 = [(None, None)] + [(N_BEST, st) for st in SIGS]
L += perf_table(AX2, '성적')
L += [f"2축 판독 (Calmar, 비용 0): " + ' · '.join(
    f"{s} {wn[:4]} [" + ', '.join(f"{run(s, N_BEST, st, smap[s])['m']['calmar']:.2f}" for st in SIGS) + f"] {shape([run(s, N_BEST, st, smap[s])['m']['calmar'] for st in SIGS])}"
    for s in JUDGE for wn, smap in WINS), '']
score2 = {st: sum(run(s, N_BEST, st)['m']['calmar'] for s in JUDGE) / 2 for st in SIGS}
ST_BEST = max(SIGS, key=score2.get)
L += [f"**2축 최선 σ_target = {ST_BEST}%** (SPY·QQQ 평균 Calmar " + ', '.join(f"{st}%: {score2[st]:.3f}" for st in SIGS) + ')', '']
RULES = [(None, None)] + [(N, 16) for N in NS] + [(N_BEST, st) for st in SIGS if st != 16]
BEST = (N_BEST, ST_BEST)

# ---------------------------------------------------------------- 2단계 분해
L += ['## 2단계 분해 — 구간별 초과수익 (전 기간, log %p vs B&H)', '', '| 룰 | SPY 느린 / 빠른 / 강세장 | QQQ 느린 / 빠른 / 강세장 | QLD 느린 / 빠른 / 강세장 |', '|---|---|---|---|']
for N, st in RULES:
    cells = []
    for s in SYMS:
        r = run(s, N, st)
        cells.append(' / '.join(f"{r['dec'][k]*100:+.0f}" for k in ('느린 약세장', '빠른 폭락', '강세장')))
    L.append(f"| {lab(N, st)} | " + ' | '.join(cells) + ' |')
L.append('')

# 가짜 경보 22건 창 비용
PRE, POST = 20, 20
L += [f"### 가짜 경보 22건(SPY 10 · QQQ 12) 창의 비용 — 현행 대비", '',
      f"매도·재매수 날짜가 현행과 같아 방어 구간 [매도 체결, 재매수 체결] 안에서는 두 룰 모두 비중 0 → 차이 0. 그래서 창을 **매도 체결 {PRE}거래일 전 ~ 재매수 체결 {POST}거래일 후**(제가 정한 값)로 잡고 그 창의 (ln 룰 − ln B&H) 합을 비교. 음수 = B&H 보다 뒤짐(비용). 다이얼 − 현행 이 + 면 비용 감소.", '']
EP_COST = {}
for s in JUDGE:
    bulls = [e for e in CUR[s]['eps'] if e['tag'] == '강세장' and not e['open']]
    L += [f"#### {s} — {len(bulls)}건", '', '| 매도 체결 | 재매수 체결 | 재매수/매도−1 | 현행 창 초과 | ' + ' | '.join(lab(N, st) for N, st in RULES[1:]) + ' |', '|---|---|---|---|' + '---|' * (len(RULES) - 1)]
    tot = {rule: 0.0 for rule in RULES}
    for e in bulls:
        ds = CUR[s]['dates']
        a, b = ds[max(0, e['i0'] - PRE)], ds[min(len(ds) - 1, e['i1'] + POST)]
        vals = {}
        for rule in RULES:
            vals[rule] = excess_window(run(s, *rule), a, b)
            tot[rule] += vals[rule]
        L.append(f"| {e['sell']} | {e['buy']} | {e['cost']*100:+.1f}% | {vals[RULES[0]]:+.1f} | " + ' | '.join(f"{vals[r]:+.1f} ({vals[r]-vals[RULES[0]]:+.1f})" for r in RULES[1:]) + ' |')
    L.append(f"| **합계** | | | {tot[RULES[0]]:+.1f} | " + ' | '.join(f"**{tot[r]:+.1f} ({tot[r]-tot[RULES[0]]:+.1f})**" for r in RULES[1:]) + ' |')
    L.append('')
    EP_COST[s] = tot

# ---------------------------------------------------------------- 급락 초입 날짜표
L += [f"## 급락 초입 날짜표 — 최선 룰 N={N_BEST}, σ_t={ST_BEST}% (σ_N · 목표 w · 그날 보유 비중)", '',
      '보유 비중 = 그날 종가에 체결된 비중(전날 신호). 현행 상태 = 그날 현행 룰 보유(1)/방어(0). ★ = 현행 매도 체결일.', '']
for ename, a, b in ONSET:
    L += [f"### {ename}", '', '| 날짜 | ^GSPC σ_N | SPY 목표 w | SPY 보유 | 현행 SPY | ^NDX σ_N | QQQ 목표 w | QQQ 보유 | 현행 QQQ |', '|---|---|---|---|---|---|---|---|---|']
    rs = {s: run(s, *BEST) for s in JUDGE}
    rows = {}
    for s in JUDGE:
        r = rs[s]
        for k, d in enumerate(r['dates']):
            if a <= d <= b:
                star = '★' if (k >= 1 and r['base'][k - 1] == 0.0 and (k < 2 or r['base'][k - 2] > 0.0)) else ''
                held = r['exp'][k - 1] if k >= 1 else r['exp'][0]
                cur = r['base'][k - 1] if k >= 1 else r['base'][0]
                rows.setdefault(d, {})[s] = (r['sigma'][k], r['target'][k], held, cur, star)
    for d in sorted(rows):
        c = []
        for s in JUDGE:
            v = rows[d].get(s)
            c.append(f"{v[0]*100:.0f}% | {v[1]:.2f} | {v[2]:.2f} | {int(v[3])}{v[4]}" if v else ' | | | ')
        L.append(f"| {d} | " + ' | '.join(c) + ' |')
    # 요약: 현행 매도 체결 전날 보유 비중
    summ = []
    for s in JUDGE:
        r = rs[s]
        k_sell = next((k for k, d in enumerate(r['dates']) if a - dt.timedelta(days=5) <= d <= b + dt.timedelta(days=60) and k >= 2 and r['base'][k - 1] == 0.0 and r['base'][k - 2] > 0.0), None)
        if k_sell is None:
            summ.append(f"{s}: 현행 매도 없음")
        else:
            k0 = next(k for k, d in enumerate(r['dates']) if d >= a)
            summ.append(f"{s}: 현행 매도 체결 {r['dates'][k_sell]}, 그 전날 보유 비중 {r['exp'][k_sell-2]:.2f}, 구간 시작일 비중 {r['exp'][k0-1]:.2f}, 구간 중 최저 {min(r['exp'][k0-1:k_sell-1]) if k_sell-1 > k0-1 else r['exp'][k0-1]:.2f}")
    L += ['', '요약: ' + ' · '.join(summ), '']

# ---------------------------------------------------------------- 반등 구간 비용
L += ['## 반등 구간 비용 — w<1 로 놓친 수익 (ln 다이얼 − ln 현행, %p; 음수 = 놓침)', '', '| 룰 | ' + ' | '.join(f"{s} {en}" for en in [e[0] for e in REBOUND] for s in SYMS) + ' |', '|---|' + '---|' * (len(REBOUND) * len(SYMS))]
for N, st in RULES[1:]:
    cells = []
    for ename, a, b in REBOUND:
        for s in SYMS:
            r, r0 = run(s, N, st), CUR[s]
            v = sum(math.log(r['eq'][k] / r['eq'][k - 1]) - math.log(r0['eq'][k] / r0['eq'][k - 1]) for k in range(1, len(r['dates'])) if a <= r['dates'][k] <= b)
            hold = [k for k in range(len(r['dates'])) if a <= r['dates'][k] <= b and r['base'][k] > 0]
            aw = (sum(r['exp'][k] for k in hold) / len(hold)) if hold else None
            cells.append(f"{v*100:+.1f} (보유일 {len(hold)}, 평균 w {aw:.2f})" if aw is not None else f"{v*100:+.1f} (방어 중)")
    L.append(f"| {lab(N, st)} | " + ' | '.join(cells) + ' |')
L.append('')

# ---------------------------------------------------------------- 채택
L += ['## 채택 기준 판정', '', '① Calmar > 현행 (SPY·QQQ, 두 구간) · ② MDD ≤ 1.2× 현행 · ③ 고원(같은 축 이웃과 Calmar 차 ≤0.05, SPY·QQQ·두 구간) · ④ ① 을 비용 0.1% 로 · ⑤ 적립 N=3·7 최악 비율 ≥ 현행 (SPY·QQQ) · ⑥ 평균 비중 ≥ 80% (룰이 보유 상태인 날의 평균 w, SPY·QQQ·QLD — 현행 = 100%. 전 기간 평균 비중은 현행도 64~69% 라 보유일 기준으로 둠, 제가 정한 값)', '',
      '| 룰 | SPY Calmar (전/2011~) | QQQ Calmar (전/2011~) | ① | ② | ③ | ④ | ⑤ N=3·7 최악 SPY / QQQ | ⑥ 평균 비중 SPY / QQQ / QLD | 결과 |', '|---|---|---|---|---|---|---|---|---|---|']
base_dca = {s: {n: dca_worst(CUR[s]['dates'], CUR[s]['eq'], n) for n in (3, 7)} for s in JUDGE}
L_base = f"| **현행** | {CUR['SPY']['m']['calmar']:.2f} / {run('SPY', None, None, W2011)['m']['calmar']:.2f} | {CUR['QQQ']['m']['calmar']:.2f} / {run('QQQ', None, None, W2011)['m']['calmar']:.2f} | | | | | " + ' / '.join(f"{base_dca[s][3]:.3f}·{base_dca[s][7]:.3f}" for s in JUDGE) + ' | 100 / 100 / 100 | 기준 |'
L.append(L_base)
RES = {}
for rule in RULES[1:]:
    N, st = rule
    ok = {}
    ok['1'] = all(run(s, N, st, smap[s])['m']['calmar'] > run(s, None, None, smap[s])['m']['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
    ok['2'] = all(run(s, N, st, smap[s])['m']['mdd'] >= run(s, None, None, smap[s])['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE for _, smap in WINS)
    if st == 16:
        nb = [(n2, 16) for n2 in NS if n2 != N and abs(NS.index(n2) - NS.index(N)) == 1]
    else:
        nb = [(N, s2) for s2 in SIGS if s2 != st and abs(SIGS.index(s2) - SIGS.index(st)) == 1]
    if N == N_BEST and st == 16:
        nb += [(N, s2) for s2 in SIGS if s2 != 16 and abs(SIGS.index(s2) - SIGS.index(16)) == 1]
    ok['3'] = all(abs(run(s, N, st, smap[s])['m']['calmar'] - run(s, *n_, smap[s])['m']['calmar']) <= 0.05 for s in JUDGE for _, smap in WINS for n_ in nb)
    ok['4'] = all(run(s, N, st, smap[s], 0.001)['m']['calmar'] > run(s, None, None, smap[s], 0.001)['m']['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
    dca = {s: {n: dca_worst(run(s, N, st)['dates'], run(s, N, st)['eq'], n) for n in (3, 7)} for s in JUDGE}
    ok['5'] = all(dca[s][n] >= base_dca[s][n] - 1e-9 for s in JUDGE for n in (3, 7))
    aw = {s: run(s, N, st)['avg_w_hold'] for s in SYMS}
    ok['6'] = all(v >= 0.80 for v in aw.values())
    verdict = '**후보**' if all(ok.values()) else '현행 유지'
    RES[rule] = {'ok': ok, 'dca': dca, 'aw': aw}
    L.append(f"| {lab(N, st)} | {run('SPY', N, st)['m']['calmar']:.2f} / {run('SPY', N, st, W2011)['m']['calmar']:.2f} | {run('QQQ', N, st)['m']['calmar']:.2f} / {run('QQQ', N, st, W2011)['m']['calmar']:.2f} | "
             + ' | '.join('O' if ok[k] else 'X' for k in ('1', '2', '3', '4')) + f" | {'O' if ok['5'] else 'X'} " + ' / '.join(f"{dca[s][3]:.3f}·{dca[s][7]:.3f}" for s in JUDGE)
             + f" | {'O' if ok['6'] else 'X'} " + ' / '.join(f"{aw[s]*100:.0f}" for s in SYMS) + f" | {verdict} |")
L.append('')

# 단조 확장 여부
mono = []
for s in JUDGE:
    for wn, smap in WINS:
        c1 = [run(s, N, 16, smap[s])['m']['calmar'] for N in NS]
        c2 = [run(s, N_BEST, st, smap[s])['m']['calmar'] for st in SIGS]
        mono.append(f"{s} {wn[:4]}: N축 {shape(c1)} (최선 N={NS[max(range(3), key=lambda i: c1[i])]}) · σ축 {shape(c2)} (최선 σ={SIGS[max(range(3), key=lambda i: c2[i])]}%)")
L += ['축별 모양 (단조 확장 판정용): ' + ' · '.join(mono), '']

L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(Path(__file__).resolve().parent / 'STAGE16_VOL_DIAL.md', L)
out = {'n_best': N_BEST, 'st_best': ST_BEST,
       'rules': {lab(N, st): {s: {w: {'calmar': run(s, N, st, smap[s])['m']['calmar'], 'cagr': run(s, N, st, smap[s])['m']['cagr'], 'mdd': run(s, N, st, smap[s])['m']['mdd'],
                                      'trades': len(run(s, N, st, smap[s])['tr']), 'avg_w': run(s, N, st, smap[s])['avg_w']} for w, smap in [('full', FULL), ('2011', {x: W2011 for x in SYMS})]} for s in SYMS}
                 for N, st in RULES},
       'judge': {lab(N, st): {'ok': RES[(N, st)]['ok'], 'dca': {s: RES[(N, st)]['dca'][s] for s in JUDGE}, 'avg_w': RES[(N, st)]['aw']} for N, st in RULES[1:]},
       'ep_cost_22': {s: {lab(N, st): v for (N, st), v in EP_COST[s].items()} for s in JUDGE}}
with open(Path(__file__).resolve().parent / 'stage16_result.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('done', N_BEST, ST_BEST)
