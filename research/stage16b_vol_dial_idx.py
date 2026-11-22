# -*- coding: utf-8 -*-
"""16b. 변동성 다이얼 — 지수별 σ_target 으로 재측정 -> STAGE16B_VOL_DIAL_IDX.md
16단계 코드 재사용. N=20 고정. σ_target: ^GSPC {12,16,20}% · ^NDX {20,25,30}% (슬리브별 독립). 경계 단조↑면 지수별 한 점 확장(^GSPC 24 / ^NDX 35).
⑥ = 룰이 보유 상태인 날의 평균 비중 ≥ 80%. ① 은 "SPY·QQQ·QLD 셋 다" 와 "QLD 만" 따로."""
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
BAND = 0.05
N_FIX = 20
ST = {'^GSPC': [12, 16, 20], '^NDX': [20, 25, 30]}
EXT = {'^GSPC': 24, '^NDX': 35}
POS = ['낮음', '중간', '높음']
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
    key = (idx, N)
    if key in SIG_CACHE:
        return SIG_CACHE[key]
    ds, cl = sig[idx]
    rets = [cl[i] / cl[i - 1] - 1 for i in range(1, len(cl))]
    out, s, s2 = {}, 0.0, 0.0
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


def run(sym, st, start=None, cost=0.0):
    """st=None 이면 현행(w≡1). N 은 20 고정."""
    start = start or FULL[sym]
    key = (sym, st, start, cost)
    if key in CACHE:
        return CACHE[key]
    idx = SIGNAL_INDEX[sym]
    daily = build_daily(A_[sym], sig[idx][0], sig[idx][1], hd, hv, start)
    ds, adj = daily['dates'], daily['adj']
    base = exposure_baseline(daily['ma_def'], daily['hy_def'])
    if st is None:
        target, sg, exp = base, [None] * len(ds), list(base)
    else:
        sg = ffill_lookup(sigma_map(idx, N_FIX), ds, None)
        target = [0.0 if b == 0.0 else (min(1.0, st / 100.0 / s) if s and s > 0 else 1.0) for b, s in zip(base, sg)]
        exp, cur = [], target[0]
        for b, t in zip(base, target):
            if b == 0.0:
                cur = 0.0
            elif cur == 0.0 or abs(t - cur) >= BAND - 1e-12:
                cur = t
            exp.append(cur)
    eq, tr = simulate(ds, adj, exp, cost_rt=cost)
    hold = [k for k, b in enumerate(base) if b > 0]
    dec = {'느린 약세장': 0.0, '빠른 폭락': 0.0, '강세장': 0.0}
    for k in range(1, len(ds)):
        dec[regime_of(ds[k])] += math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
    eps, in_def, i0 = [], False, None
    for k in range(1, len(ds)):
        d_prev = base[k - 1] == 0.0
        if d_prev and not in_def:
            in_def, i0 = True, k
        elif not d_prev and in_def:
            eps.append({'i0': i0, 'i1': k, 'sell': ds[i0], 'buy': ds[k], 'cost': adj[k] / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[k]), 'open': False})
            in_def = False
    if in_def:
        eps.append({'i0': i0, 'i1': len(ds) - 1, 'sell': ds[i0], 'buy': ds[-1], 'cost': adj[-1] / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[-1]), 'open': True})
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'exp': exp, 'target': target, 'sigma': sg, 'base': base,
         'avg_w': sum(exp) / len(exp), 'avg_w_hold': sum(exp[k] for k in hold) / len(hold), 'dec': dec, 'eps': eps}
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


def excess_window(r, a, b):
    ds, eq, adj = r['dates'], r['eq'], r['adj']
    return sum(math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1]) for k in range(1, len(ds)) if a <= ds[k] <= b) * 100


def sts(sym):
    return ST[SIGNAL_INDEX[sym]]


WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
CUR = {s: run(s, None) for s in SYMS}

# ---- 확장 판정(먼저 계산): 슬리브별 σ 축이 어느 구간에서든 단조↑(상단 경계 최선)면 그 지수에 한 점 추가
EXTENDED = {}
for idx in ST:
    syms_of = [s for s in SYMS if SIGNAL_INDEX[s] == idx]
    why = []
    for s in syms_of:
        for wn, smap in WINS:
            cs = [run(s, st_, smap[s])['m']['calmar'] for st_ in ST[idx]]
            if shape(cs) == '단조↑':
                why.append(f"{s} {wn[:4]} {shape(cs)}")
    if why:
        EXTENDED[idx] = why
        ST[idx] = ST[idx] + [EXT[idx]]
NROW = max(len(v) for v in ST.values())
ROWLAB = POS + ['확장']

L = ['# 16b. 변동성 다이얼 — 지수별 σ_target 재측정 (N=20 고정)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 16단계 코드 그대로(w = min(1, σ_t/σ_20), σ_20 = 자기 지수 20거래일 일간수익률 표본표준편차 × √252, 보유 상태에서만, 5%p 밴드, 조절분 현금 이자 0, QLD 는 ^NDX σ 의 같은 w) · 비용 0 / 0.1%", '',
     f"σ_target: **^GSPC(SPY) {{12, 16, 20}}%** · **^NDX(QQQ·QLD) {{20, 25, 30}}%**. 슬리브별 독립 측정. 표의 행은 자리(낮음 / 중간 / 높음)로 묶고 각 칸에 그 슬리브의 σ_t 를 적음 — \"셋 다\" 판정은 같은 자리 조합(SPY 12 + NDX 20 / 16 + 25 / 20 + 30), 제가 정한 것. 확장 규칙: 슬리브 σ 축이 어느 구간에서든 단조↑(상단 경계 최선)면 그 지수에 한 점 추가(^GSPC 24 / ^NDX 35). 단조↓(하단 경계)는 확장점이 주어지지 않아 기록만.", '',
     '확장 실행: ' + (' · '.join(f"{idx} → {EXT[idx]}% 추가 (근거 {', '.join(w)})" for idx, w in EXTENDED.items()) if EXTENDED else '없음(단조↑ 없음)'), '',
     '평균비중 = 룰이 보유 상태인 날의 평균 w(⑥ 기준, 현행 100%) · 괄호 = 전 기간 평균. 매매 = 비중이 바뀐 체결 횟수. 판독(7단계): 고원 ≤0.05 · 단조 · 봉우리 · 혼합(=봉우리 취급).', '']


def cell(s, st_, smap, cost=0.0):
    r = run(s, st_, smap[s], cost)
    m = r['m']
    return f"σ{st_}: {m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(r['tr'])} / {m['uw_years']:.1f}년 / {r['avg_w_hold']*100:.0f}% ({r['avg_w']*100:.0f}%)"


HEAD = '| 자리 | SPY (σ_t) CAGR / MDD / Calmar / 매매 / 침수 / 평균비중 | QQQ | QLD | 비용 0.1% Calmar SPY / QQQ / QLD |\n|---|---|---|---|---|'
for wname, smap in WINS:
    L += [f"## 성적 × {wname}", '', HEAD]
    cells = []
    for s in SYMS:
        m = CUR[s]['m'] if smap[s] == FULL[s] else run(s, None, smap[s])['m']
        r = run(s, None, smap[s])
        cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(r['tr'])} / {m['uw_years']:.1f}년 / 100% ({r['avg_w']*100:.0f}%)")
    L.append('| **현행 (w≡1)** | ' + ' | '.join(cells) + ' | ' + ' / '.join(f"{run(s, None, smap[s], 0.001)['m']['calmar']:.2f}" for s in SYMS) + ' |')
    for k in range(NROW):
        cells, costs = [], []
        for s in SYMS:
            lst = sts(s)
            if k < len(lst):
                cells.append(cell(s, lst[k], smap))
                costs.append(f"{run(s, lst[k], smap[s], 0.001)['m']['calmar']:.2f}")
            else:
                cells.append('—')
                costs.append('—')
        L.append(f"| {ROWLAB[k]} | " + ' | '.join(cells) + ' | ' + ' / '.join(costs) + ' |')
    L.append('')
L += ['σ 축 판독 (Calmar, 비용 0): ' + ' · '.join(
    f"{s} {wn[:4]} σ{sts(s)} [" + ', '.join(f"{run(s, st_, smap[s])['m']['calmar']:.2f}" for st_ in sts(s)) + f"] {shape([run(s, st_, smap[s])['m']['calmar'] for st_ in sts(s)])}"
    for s in SYMS for wn, smap in WINS), '']
BEST = {s: max(sts(s), key=lambda st_: run(s, st_)['m']['calmar']) for s in SYMS}
L += ['슬리브별 최선 σ_t(전 기간 Calmar): ' + ' · '.join(f"{s} {BEST[s]}%" for s in SYMS), '']

# ---- 2단계 분해
L += ['## 2단계 분해 — 구간별 초과수익 (전 기간, log %p vs B&H)', '', '| 자리 | SPY 느린 / 빠른 / 강세장 | QQQ | QLD |', '|---|---|---|---|']
L.append('| 현행 | ' + ' | '.join(' / '.join(f"{CUR[s]['dec'][k]*100:+.0f}" for k in ('느린 약세장', '빠른 폭락', '강세장')) for s in SYMS) + ' |')
for k in range(NROW):
    cells = []
    for s in SYMS:
        lst = sts(s)
        cells.append((f"σ{lst[k]}: " + ' / '.join(f"{run(s, lst[k])['dec'][kk]*100:+.0f}" for kk in ('느린 약세장', '빠른 폭락', '강세장'))) if k < len(lst) else '—')
    L.append(f"| {ROWLAB[k]} | " + ' | '.join(cells) + ' |')
L.append('')
PRE, POST = 20, 20
L += [f"### 가짜 경보 22건(SPY 10 · QQQ 12) 창(매도 체결 {PRE}일 전 ~ 재매수 체결 {POST}일 후)의 (ln 룰 − ln B&H) 합 — 현행 대비 변화 %p (+ = 비용 감소)", '', '| 자산 | 현행 창 초과 합계 | ' + ' | '.join(f"σ {p}" for p in ROWLAB[:NROW]) + ' |', '|---|---|' + '---|' * NROW]
EPC = {}
for s in ('SPY', 'QQQ'):
    bulls = [e for e in CUR[s]['eps'] if e['tag'] == '강세장' and not e['open']]
    ds = CUR[s]['dates']
    tot0 = sum(excess_window(CUR[s], ds[max(0, e['i0'] - PRE)], ds[min(len(ds) - 1, e['i1'] + POST)]) for e in bulls)
    cells = []
    for k in range(NROW):
        lst = sts(s)
        if k < len(lst):
            t = sum(excess_window(run(s, lst[k]), ds[max(0, e['i0'] - PRE)], ds[min(len(ds) - 1, e['i1'] + POST)]) for e in bulls)
            EPC[(s, lst[k])] = t - tot0
            cells.append(f"σ{lst[k]}: {t:+.1f} ({t-tot0:+.1f})")
        else:
            cells.append('—')
    L.append(f"| {s} ({len(bulls)}건) | {tot0:+.1f} | " + ' | '.join(cells) + ' |')
L.append('')

# ---- 급락 초입 날짜표 (슬리브별 최선 σ)
TBL = {'SPY': 16, 'QQQ': 25}  # 날짜표용 = 중간 자리(최선 σ 는 QQQ 35 = w≡1 이라 표가 비어 보임). 모든 σ 의 매도 전날 비중은 아래 표.
L += [f"## 급락 초입 날짜표 — 중간 자리 σ_t (SPY {TBL['SPY']}% · QQQ {TBL['QQQ']}%) · σ_20 · 목표 w · 그날 보유 비중", '', '보유 비중 = 그날 종가에 체결된 비중(전날 신호). ★ = 현행 매도 체결일. 슬리브별 최선 σ(SPY 12 · QQQ 35)가 아니라 중간 자리를 쓴 이유: QQQ 35% 는 w≡1 이라 표가 현행과 같음. 모든 σ 의 매도 전날 비중은 아래 요약표.', '']
for ename, a, b in ONSET:
    L += [f"### {ename}", '', f"| 날짜 | ^GSPC σ | SPY 목표 w (σt {TBL['SPY']}) | SPY 보유 | 현행 SPY | ^NDX σ | QQQ 목표 w (σt {TBL['QQQ']}) | QQQ 보유 | 현행 QQQ |", '|---|---|---|---|---|---|---|---|---|']
    rows = {}
    for s in ('SPY', 'QQQ'):
        r = run(s, TBL[s])
        for k, d in enumerate(r['dates']):
            if a <= d <= b:
                star = '★' if (k >= 1 and r['base'][k - 1] == 0.0 and (k < 2 or r['base'][k - 2] > 0.0)) else ''
                rows.setdefault(d, {})[s] = (r['sigma'][k], r['target'][k], r['exp'][k - 1] if k else r['exp'][0], r['base'][k - 1] if k else r['base'][0], star)
    for d in sorted(rows):
        c = []
        for s in ('SPY', 'QQQ'):
            v = rows[d].get(s)
            c.append(f"{v[0]*100:.0f}% | {v[1]:.2f} | {v[2]:.2f} | {int(v[3])}{v[4]}" if v else ' | | | ')
        L.append(f"| {d} | " + ' | '.join(c) + ' |')
    summ = []
    for s in ('SPY', 'QQQ'):
        r = run(s, TBL[s])
        k_sell = next((k for k, d in enumerate(r['dates']) if a - dt.timedelta(days=5) <= d <= b + dt.timedelta(days=60) and k >= 2 and r['base'][k - 1] == 0.0 and r['base'][k - 2] > 0.0), None)
        if k_sell is None:
            summ.append(f"{s}: 현행 매도 없음")
        else:
            k0 = next(k for k, d in enumerate(r['dates']) if d >= a)
            summ.append(f"{s}: 현행 매도 체결 {r['dates'][k_sell]}, 그 전날 보유 비중 {r['exp'][k_sell-2]:.2f}, 구간 시작일 {r['exp'][k0-1]:.2f}, 구간 중 최저 {min(r['exp'][k0-1:k_sell-1]) if k_sell-1 > k0-1 else r['exp'][k0-1]:.2f}")
    L += ['', '요약: ' + ' · '.join(summ), '']
# 모든 σ 의 매도 전날 비중 한 표
L += ['### 모든 σ_t — 현행 매도 체결 전날 보유 비중', '', '| 사건 | ' + ' | '.join(f"SPY σ{st_}" for st_ in sts('SPY')) + ' | ' + ' | '.join(f"QQQ σ{st_}" for st_ in sts('QQQ')) + ' |', '|---|' + '---|' * (len(sts('SPY')) + len(sts('QQQ')))]
for ename, a, b in ONSET:
    cells = []
    for s in ('SPY', 'QQQ'):
        for st_ in sts(s):
            r = run(s, st_)
            k_sell = next((k for k, d in enumerate(r['dates']) if a - dt.timedelta(days=5) <= d <= b + dt.timedelta(days=60) and k >= 2 and r['base'][k - 1] == 0.0 and r['base'][k - 2] > 0.0), None)
            cells.append(f"{r['exp'][k_sell-2]:.2f}" if k_sell else '—')
    L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
L.append('')

# ---- 반등 구간 비용
L += ['## 반등 구간 비용 — w<1 로 놓친 수익 (ln 다이얼 − ln 현행, %p; 음수 = 놓침) · 괄호 = 보유일 평균 w', '', '| 자리 | ' + ' | '.join(f"{s} {en}" for en in [e[0] for e in REBOUND] for s in SYMS) + ' |', '|---|' + '---|' * (len(REBOUND) * len(SYMS))]
for k in range(NROW):
    cells = []
    for ename, a, b in REBOUND:
        for s in SYMS:
            lst = sts(s)
            if k >= len(lst):
                cells.append('—')
                continue
            r, r0 = run(s, lst[k]), CUR[s]
            v = sum(math.log(r['eq'][kk] / r['eq'][kk - 1]) - math.log(r0['eq'][kk] / r0['eq'][kk - 1]) for kk in range(1, len(r['dates'])) if a <= r['dates'][kk] <= b)
            hold = [kk for kk in range(len(r['dates'])) if a <= r['dates'][kk] <= b and r['base'][kk] > 0]
            aw = (sum(r['exp'][kk] for kk in hold) / len(hold)) if hold else None
            cells.append(f"σ{lst[k]}: {v*100:+.1f} ({aw:.2f})" if aw is not None else f"σ{lst[k]}: {v*100:+.1f} (방어 중)")
    L.append(f"| {ROWLAB[k]} | " + ' | '.join(cells) + ' |')
L.append('')

# ---- 채택
L += ['## 채택 기준 판정', '', '① Calmar > 현행(두 구간) — **셋 다** = SPY·QQQ·QLD 같은 자리 조합 / **QLD 만** · ② MDD ≤ 1.2× 현행 · ③ 고원 = 같은 축 이웃 σ 와 Calmar 차 ≤0.05(두 구간) · ④ ① 을 비용 0.1% 로 · ⑤ 적립 N=3·7 최악 비율 ≥ 현행 · ⑥ 보유일 평균 w ≥ 80%. 슬리브 표 = 각 슬리브 자기 기준, 조합 표 = 판정 대상 슬리브 전부 충족해야 O.', '',
      '### 슬리브별', '', '| 슬리브 | σ_t | Calmar 전 / 2011~ (현행) | ① 자기 | ② | ③ | ④ | ⑤ N=3·7 최악 (현행) | ⑥ 평균 w | 전부 |', '|---|---|---|---|---|---|---|---|---|---|']
base_dca = {s: {n: dca_worst(CUR[s]['dates'], CUR[s]['eq'], n) for n in (3, 7)} for s in SYMS}
SL = {}
for s in SYMS:
    lst = sts(s)
    for i, st_ in enumerate(lst):
        ok = {}
        ok['1'] = all(run(s, st_, smap[s])['m']['calmar'] > run(s, None, smap[s])['m']['calmar'] + 1e-12 for _, smap in WINS)
        ok['2'] = all(run(s, st_, smap[s])['m']['mdd'] >= run(s, None, smap[s])['m']['mdd'] * 1.2 - 1e-12 for _, smap in WINS)
        nb = [lst[j] for j in (i - 1, i + 1) if 0 <= j < len(lst)]
        ok['3'] = all(abs(run(s, st_, smap[s])['m']['calmar'] - run(s, n_, smap[s])['m']['calmar']) <= 0.05 for _, smap in WINS for n_ in nb)
        ok['4'] = all(run(s, st_, smap[s], 0.001)['m']['calmar'] > run(s, None, smap[s], 0.001)['m']['calmar'] + 1e-12 for _, smap in WINS)
        dca = {n: dca_worst(run(s, st_)['dates'], run(s, st_)['eq'], n) for n in (3, 7)}
        ok['5'] = all(dca[n] >= base_dca[s][n] - 1e-9 for n in (3, 7))
        ok['6'] = run(s, st_)['avg_w_hold'] >= 0.80
        SL[(s, st_)] = {'ok': ok, 'dca': dca}
        L.append(f"| {s} | {st_}% | {run(s, st_)['m']['calmar']:.2f} / {run(s, st_, W2011)['m']['calmar']:.2f} ({CUR[s]['m']['calmar']:.2f} / {run(s, None, W2011)['m']['calmar']:.2f}) | "
                 + ' | '.join('O' if ok[k] else 'X' for k in ('1', '2', '3', '4')) + f" | {'O' if ok['5'] else 'X'} {dca[3]:.3f}·{dca[7]:.3f} ({base_dca[s][3]:.3f}·{base_dca[s][7]:.3f}) | {'O' if ok['6'] else 'X'} {run(s, st_)['avg_w_hold']*100:.0f}% | {'**O**' if all(ok.values()) else 'X'} |")
L += ['', '### 조합(같은 자리) — ① 셋 다 / ① QLD 만', '', '| 자리 | SPY σ / NDX σ | ① 셋 다 | ②~⑥ 셋 다 | **판정 셋 다** | ① QLD 만 | ②~⑥ QLD | **판정 QLD 만** | ① SPY·QQQ(16단계 기준) |', '|---|---|---|---|---|---|---|---|---|']
COMBO = []
for k in range(NROW):
    sp = sts('SPY')[k] if k < len(sts('SPY')) else None
    nd = sts('QQQ')[k] if k < len(sts('QQQ')) else None
    if sp is None and nd is None:
        continue
    def okset(syms, key):
        vals = []
        for s in syms:
            st_ = sp if s == 'SPY' else nd
            if st_ is None:
                return None
            vals.append(SL[(s, st_)]['ok'][key])
        return all(vals)
    def rest(syms):
        v = [okset(syms, kk) for kk in ('2', '3', '4', '5', '6')]
        return None if any(x is None for x in v) else all(v)
    a3, r3 = okset(SYMS, '1'), rest(SYMS)
    aq, rq = okset(['QLD'], '1'), rest(['QLD'])
    a2 = okset(['SPY', 'QQQ'], '1')
    f = lambda x: '—' if x is None else ('O' if x else 'X')
    v3 = '—' if a3 is None else ('**후보**' if (a3 and r3) else '현행 유지')
    vq = '—' if aq is None else ('**후보**' if (aq and rq) else '현행 유지')
    COMBO.append((ROWLAB[k], sp, nd, v3, vq))
    L.append(f"| {ROWLAB[k]} | {sp if sp is not None else '—'} / {nd if nd is not None else '—'} | {f(a3)} | {f(r3)} | {v3} | {f(aq)} | {f(rq)} | {vq} | {f(a2)} |")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(Path(__file__).resolve().parent / 'STAGE16B_VOL_DIAL_IDX.md', L)
out = {'st': ST, 'extended': EXTENDED, 'best': BEST,
       'sleeve': {f"{s} σ{st_}": {'ok': SL[(s, st_)]['ok'], 'dca': SL[(s, st_)]['dca'], 'calmar_full': run(s, st_)['m']['calmar'], 'calmar_2011': run(s, st_, W2011)['m']['calmar'],
                                  'mdd_full': run(s, st_)['m']['mdd'], 'avg_w_hold': run(s, st_)['avg_w_hold'], 'trades': len(run(s, st_)['tr']), 'ep22': EPC.get((s, st_))} for s in SYMS for st_ in sts(s)},
       'combo': COMBO}
with open(Path(__file__).resolve().parent / 'stage16b_result.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('done', ST, EXTENDED, BEST, COMBO)
