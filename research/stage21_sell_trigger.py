# -*- coding: utf-8 -*-
"""21단계. 매도 확인 조건 재설계 — "15일 연속"의 대안 (MA leg 매도 트리거만 교체) -> STAGE21_SELL_TRIGGER.md
고정: MA200 · 매수 확인 15일 · HY leg(126일 저점 +1.0%p, 5/20일) 불변 · SPY 1997~ · QQQ 1999~ · QLD 2006~ · 전 기간 / 2011-09~ · 비용 0 / 0.1%
트리거 T0 현행 15일 연속 · T1 깊이 X% · T2 15일 OR T1 · T3 속도(N일 수익률 ≤ −X%, 200일선 아래) · T4 15일 OR T3 최선 · T5 최근 M일 중 N일 아래 · T6 기울기(MA200 하락이면 확인 d일)
축은 한 번에 하나 · 모양 판독 · 최선이 격자 끝이면 한 칸 확장."""
import datetime as dt
import json
import math
import time
from bisect import bisect_left, bisect_right
from collections import deque
from mahy_lib import *

T_START = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1), 'QLD': D(2006, 6, 21)}
W2011 = D(2011, 9, 1)
SYMS = ['SPY', 'QQQ', 'QLD']
JUDGE = ['SPY', 'QQQ']
WINS = [('전 기간', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS = [('2000-03', D(2000, 3, 1), D(2000, 12, 31)), ('2007-10', D(2007, 10, 1), D(2008, 6, 30)), ('2011-07', D(2011, 7, 1), D(2011, 10, 31)),
          ('2018-10', D(2018, 10, 1), D(2018, 12, 31)), ('2020-02', D(2020, 2, 1), D(2020, 4, 30)), ('2022-01', D(2022, 1, 1), D(2022, 6, 30)),
          ('2025-02', D(2025, 2, 1), D(2025, 5, 31))]
WHIP = (D(2000, 3, 1), D(2002, 12, 31))
RESET_WIN = (D(2022, 1, 1), D(2022, 3, 31))
PAIN_THR = (3, 5, 8)
MA_CACHE, CACHE = {}, {}


def lab(rule):
    t, p, q = rule
    return {'T0': lambda: 'T0 현행 15일 연속', 'T1': lambda: f"T1 깊이 X={p}", 'T2': lambda: f"T2 15일 OR 깊이 X={p}",
            'T3': lambda: f"T3 속도 N={p},X={q}", 'T4': lambda: f"T4 15일 OR 속도 N={p},X={q}",
            'T5': lambda: f"T5 비연속 M={p},N={q}", 'T6': lambda: f"T6 기울기 L={p},d={q}"}[t]()


def ma_state(idx_key, rule):
    """-> dict date -> (state, first_below_date). 매수 복귀(15일 연속 위) 불변, 진입만 트리거별."""
    key = (idx_key, rule)
    if key in MA_CACHE:
        return MA_CACHE[key]
    typ, p, q = rule
    idx_dates, idx_close = sig[idx_key]
    ma = rolling_mean(idx_close, MA_PERIOD)
    state, sb, sa, first_below = False, 0, 0, None
    win = deque()
    out = {}
    for i, (d, c, m) in enumerate(zip(idx_dates, idx_close, ma)):
        if m is None:
            continue
        below = c < m
        if below:
            sb, sa = sb + 1, 0
        else:
            sa, sb = sa + 1, 0
        if sa >= MA_CONFIRM:
            first_below = None
        if below and first_below is None:
            first_below = d
        if state:
            if sa >= MA_CONFIRM:
                state = False
                win.clear()
        else:
            if typ == 'T0':
                trig = sb >= MA_CONFIRM
            elif typ == 'T1':
                trig = c <= m * (1 - p / 100.0)
            elif typ == 'T2':
                trig = sb >= MA_CONFIRM or c <= m * (1 - p / 100.0)
            elif typ in ('T3', 'T4'):
                spd = below and i >= p and (c / idx_close[i - p] - 1) <= -q / 100.0
                trig = spd or (typ == 'T4' and sb >= MA_CONFIRM)
            elif typ == 'T5':
                win.append(below)
                if len(win) > p:
                    win.popleft()
                trig = sum(win) >= q
            elif typ == 'T6':
                down = i >= p and ma[i - p] is not None and m < ma[i - p]
                trig = sb >= (q if down else MA_CONFIRM)
            if trig:
                state = True
        out[d] = (state, first_below)
    MA_CACHE[key] = out
    return out


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def dca_worst(dates, eq, N):
    n = len(dates)
    me = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    pref = [0.0]
    for i in me:
        pref.append(pref[-1] + 1.0 / eq[i])
    j, worst = 0, 9.0
    for i in range(n):
        try:
            target = dates[i].replace(year=dates[i].year + N)
        except ValueError:
            target = dates[i].replace(year=dates[i].year + N, day=28)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        a, b = bisect_right(me, i), bisect_right(me, j)
        if b > a:
            worst = min(worst, eq[j] * (pref[b] - pref[a]) / (b - a))
    return worst


def run(sym, rule, start=None):
    start = start or FULL[sym]
    key = (sym, rule, start)
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    st = ma_state(SIGNAL_INDEX[sym], rule)
    ma_def = ffill_lookup({d: v[0] for d, v in st.items()}, ds, False)
    fb = ffill_lookup({d: v[1] for d, v in st.items()}, ds, None)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    eps, peak = [], adj[0]
    pk = []
    for a in adj:
        peak = max(peak, a)
        pk.append(peak)
    buy_idx = [pos[b[0]] for b in buys]
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0 = pos[sl[0]]
        i1 = pos[b[0]] if b else len(ds) - 1
        lb = max([j for j in buy_idx if j < i0], default=0)
        local_pk = max(adj[lb:i0 + 1])
        s = i0 - 1
        ma_flip = ma_def[s] and not (s >= 1 and ma_def[s - 1])
        hy_flip = hy_def[s] and not (s >= 1 and hy_def[s - 1])
        leg = 'MA+HY' if (ma_flip and hy_flip) else ('MA' if ma_flip else ('HY' if hy_flip else 'MA'))
        fbd = fb[s] if ma_flip else None
        days = (i0 - bisect_left(ds, fbd)) if fbd is not None else None
        eps.append({'i0': i0, 'i1': i1, 'open': b is None, 'sell': ds[i0], 'buy': ds[i1], 'cost': adj[i1] / adj[i0] - 1,
                    'tag': regime_tag(ds[i0], ds[i1]), 'dd': adj[i0] / local_pk - 1, 'dd_all': adj[i0] / pk[i0] - 1, 'leg': leg, 'first_below': fbd, 'days': days})
    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    ma_sells = [e for e in eps if e['leg'] != 'HY']
    dds = sorted(e['dd'] for e in ma_sells)
    dys = sorted(e['days'] for e in ma_sells if e['days'] is not None)
    med = lambda v: (v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2) if v else None
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'mc': metrics(ds, eqc), 'eps': eps, 'n_def': n_round_trips(tr),
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0,
         'pain_n': len(ma_sells), 'pain_med': med(dds), 'pain_worst': (dds[0] if dds else None), 'days_med': med(dys)}
    CACHE[key] = r
    return r


def shape(cs):
    rng = max(cs) - min(cs)
    if rng <= 0.05 + 1e-9:
        return '고원'
    inc = all(cs[i + 1] >= cs[i] for i in range(len(cs) - 1))
    dec = all(cs[i + 1] <= cs[i] for i in range(len(cs) - 1))
    if inc or dec:
        return '단조(' + ('값이 클수록 좋음' if inc else '값이 작을수록 좋음') + ')'
    imax = cs.index(max(cs))
    nb = [cs[j] for j in (imax - 1, imax + 1) if 0 <= j < len(cs)]
    if nb and all(max(cs) - v >= 0.05 - 1e-9 for v in nb):
        return '봉우리'
    return '혼합'


def avgc(rule):
    return sum(run(s, rule)['m']['calmar'] for s in JUDGE) / len(JUDGE)


T0 = ('T0', None, None)
BASE = {s: run(s, T0) for s in SYMS}
BASE11 = {s: run(s, T0, W2011) for s in SYMS}

# ---- 표본 검증 (돌리기 전 동치 확인)
chk = []
for name, rule in (('T5 M=15,N=15', ('T5', 15, 15)), ('T6 d=15 (L=20)', ('T6', 20, 15)), ('T2 X=99', ('T2', 99, None)), ('T4 X=99 (N=10)', ('T4', 10, 99))):
    same = all(run(s, rule)['tr'] == BASE[s]['tr'] for s in SYMS)
    chk.append(f"{name} == T0: {'일치' if same else '**불일치**'}")
    for s in SYMS:
        CACHE.pop((s, rule, FULL[s]), None)
print('표본 검증:', ' · '.join(chk))

# ---- 축 정의 · 진행
AXES = []          # (title, type, rules(list), shapes dict, note)
ALL_RULES = []     # 판정 대상(측정 순)
PLATEAU_ONLY = []  # 고원 확인 전용(T4 인접)


def add_rules(rules):
    for r in rules:
        if r not in ALL_RULES:
            ALL_RULES.append(r)


def axis(title, make, vals, ext_lo, ext_hi, note=''):
    """vals 순서대로 룰 생성, 최선(SPY·QQQ Calmar 평균, 전 기간) 이 끝이면 ext 로 한 칸 확장(1회)."""
    vals = list(vals)
    rules = [make(v) for v in vals]
    best = max(range(len(rules)), key=lambda i: avgc(rules[i]))
    ext = ''
    if best == 0 and ext_lo is not None:
        vals = [ext_lo] + vals
        ext = f"최선이 격자 아래 끝 → {ext_lo} 확장"
    elif best == len(rules) - 1 and ext_hi is not None:
        vals = vals + [ext_hi]
        ext = f"최선이 격자 위 끝 → {ext_hi} 확장"
    rules = [make(v) for v in vals]
    add_rules(rules)
    shapes = {s: shape([run(s, r)['m']['calmar'] for r in rules]) for s in JUDGE}
    best = max(range(len(rules)), key=lambda i: avgc(rules[i]))
    AXES.append({'title': title, 'rules': rules, 'vals': vals, 'shapes': shapes, 'best': rules[best], 'ext': ext, 'note': note})
    return rules[best], vals


# T1
b1, v1 = axis('T1 깊이 X (종가 ≤ MA200×(1−X%))', lambda x: ('T1', x, None), (3, 5, 8, 12), 2, 16)
# T2
b2, v2 = axis('T2 혼합A = 15일 연속 OR 깊이 X', lambda x: ('T2', x, None), (3, 5, 8, 12), 2, 16, '확장값 2/16 은 T1 과 동일(제가 정한 것)')
# T3
b3n, v3n = axis('T3 속도 1축 N (X=8 고정)', lambda n: ('T3', n, 8), (5, 10, 20), 3, 40)
N_BEST = b3n[1]
b3x, v3x = axis(f"T3 속도 2축 X (N={N_BEST} 최선 고정)", lambda x: ('T3', N_BEST, x), (5, 8, 12), 3, 16, '확장값 3/16 제가 정한 것')
X_BEST = b3x[2]
# 인접 4점
NV = sorted(v3n)
XV = sorted(v3x)
adj_pts = []
for j in (NV.index(N_BEST) - 1, NV.index(N_BEST) + 1):
    if 0 <= j < len(NV):
        adj_pts.append(('T3', NV[j], X_BEST))
for j in (XV.index(X_BEST) - 1, XV.index(X_BEST) + 1):
    if 0 <= j < len(XV):
        adj_pts.append(('T3', N_BEST, XV[j]))
add_rules(adj_pts)
T3_BEST = ('T3', N_BEST, X_BEST)
# T4
T4_BEST = ('T4', N_BEST, X_BEST)
add_rules([T4_BEST])
T4_ADJ = [('T4', n, x) for _, n, x in adj_pts]
for r in T4_ADJ:
    PLATEAU_ONLY.append(r)
# T5
b5m, v5m = axis('T5 비연속 1축 M (N=15 고정)', lambda m: ('T5', m, 15), (18, 20, 25, 30), 15, 40)
M_BEST = b5m[1]
b5n, v5n = axis(f"T5 비연속 2축 N (M={M_BEST} 최선 고정)", lambda n: ('T5', M_BEST, n), (10, 12, 15), 8, 18 if M_BEST >= 18 else None, '확장값 8/18 제가 정한 것(N ≤ M)')
# T6
b6l, v6l = axis('T6 기울기 1축 L (d=5 고정)', lambda l: ('T6', l, 5), (10, 20, 60), 5, 120)
L_BEST = b6l[1]
b6d, v6d = axis(f"T6 기울기 2축 d (L={L_BEST} 최선 고정)", lambda d: ('T6', L_BEST, d), (5, 8), 3, 10, '확장값 3/10 제가 정한 것(d=15 는 T0)')

RULES = [T0] + ALL_RULES
for s in SYMS:
    for r in RULES + PLATEAU_ONLY:
        run(s, r)
        run(s, r, W2011)
print(f"룰 {len(ALL_RULES)}개 + 고원 확인용 {len(PLATEAU_ONLY)}개 · {time.time()-T_START:.1f}초")


def neighbors(rule):
    """같은 유형 · 측정된 점 중 파라미터 하나만 인접 값으로 다른 점."""
    typ, p, q = rule
    pool = [r for r in ALL_RULES + PLATEAU_ONLY if r[0] == typ and r != rule]
    out = []
    pv = sorted({r[1] for r in pool + [rule] if r[2] == q})
    qv = sorted({r[2] for r in pool + [rule] if r[1] == p})
    for r in pool:
        if r[2] == q and abs(pv.index(r[1]) - pv.index(p)) == 1:
            out.append(r)
        elif r[1] == p and q is not None and abs(qv.index(r[2]) - qv.index(q)) == 1:
            out.append(r)
    return out


def pass1(rule):
    return all(run(s, rule)['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in JUDGE)


def passB1(rule):
    return all(abs(run(s, rule)['m']['calmar'] - BASE[s]['m']['calmar']) <= 0.02 + 1e-9 for s in JUDGE)


# ---------------------------------------------------------------- 보고서
sp = BASE['SPY']['m']
qq = BASE['QQQ']['m']
L = ['# 21단계. 매도 확인 조건 재설계 — "15일 연속"의 대안 (MA leg 매도 트리거만 교체)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = MA200 · 매수 확인 15일 · HY leg 불변 · 체결 신호 다음 거래일 종가 · 이자 0 · 비용 0 / 왕복 0.1%", '',
     '## 돌리기 전에 정한 것 (정의가 애매한 곳)', '',
     '1. **공통**: 트리거는 MA leg 방어 상태가 아닐 때만 평가, 방어 중엔 "200일선 위 15거래일 연속" 으로만 복귀(현행과 동일). HY leg 는 그대로 OR 결합. 신호 지수 = SPY→^GSPC, QQQ·QLD→^NDX.',
     '2. **T1 깊이**: 당일 종가 ≤ MA200×(1−X%) 인 그날 매도 신호(연속 일수 무관). 복귀 뒤 다시 깊이 조건이면 즉시 재매도 가능.',
     '3. **T3 속도**: 당일 종가 < MA200 AND (당일 종가 ÷ N거래일 전 종가 − 1) ≤ −X%. 신호 지수 종가 기준.',
     '4. **T5 비연속**: 최근 M거래일 중 200일선 아래 마감 ≥ N일. 창은 **매수 복귀 시점에 비움**(복귀 전 날들은 세지 않음 — 안 비우면 M>15 에서 복귀 직후 창에 남은 아래 날짜로 곧바로 재매도됨). 방어 중엔 창에 쌓지 않음. 2축 확장값 8/18(N ≤ M).',
     '5. **T6 기울기**: 매일 "MA200(t) < MA200(t−L)" 를 다시 보고 그날의 확인 임계(d 또는 15)를 적용. 연속 아래 카운트는 리셋하지 않음 → 확인 중 기울기가 꺾이면 그날 바로 d 와 비교(카운트 ≥ d 면 즉시 매도), 다시 펴지면 15 로 돌아감. 2축 확장값 3/10(d=15 는 T0 와 동일).',
     '6. **최선·확장**: 축의 최선 = SPY·QQQ Calmar 평균(전 기간) 최대. 최선이 격자 끝이면 명세 확장값으로 한 칸(1회). 명세에 없는 확장값(T2 X 2/16 · T3 X 3/16 · T5 N 8/18 · T6 d 3/10)은 제가 정한 것.',
     '7. **고통 지표**: "MA leg 매도 체결" = 방어 진입 체결 중 신호일에 MA leg 가 켜진 것(HY 와 같은 날이면 포함). 낙폭 = 체결일 수정종가 ÷ **직전 재매수 체결일 이후 최고가**(처음 보유면 구간 시작 이후) − 1 — 전 기간 최고가 기준이면 QQQ 2004·2006 매도가 2000년 거품 고점 탓에 −70% 로 찍혀 "이번 하락의 깊이" 를 못 보여 줌(T0 건별 표에 전고점 기준 병기). 소요일 = "직전 15일 연속 위 상태가 끝난 뒤 첫 200일선 아래 마감일" → 체결일 거래일 수.',
     '8. **③ 고원**: 인접점 = 같은 유형에서 파라미터 하나만 인접 격자값으로 다른 측정점(1~4개). 인접점의 절반 이상이 ① 이면 O. T4 는 단일 룰이라 **T3 인접 4점을 T4 로 바꾼 것(고원 확인 전용, 후보 판정 대상 아님)** 을 인접점으로 씀(제가 정한 것). B안의 ③ 은 인접점이 "B 의 Calmar 조건(T0 ±0.02)" 을 절반 이상 만족하는지로 봄(③′, 제가 정한 것) — 글자 그대로 ③(① 기준)도 표에 병기.',
     '9. **B안 ④**: 비용 0.1% Calmar 가 T0(비용) ±0.02 이내(SPY·QQQ). ⑤ 적립 N=7 최악 ≥ T0 는 SPY·QQQ 둘 다(QLD 는 참고). ①②④⑤ 는 전 기간, 2011-09~ 는 참고 표.',
     '10. **사건 창**: 2000-03~12 · 2007-10~08-06 · 2011-07~10 · 2018-10~12 · 2020-02~04 · 2022-01~06 · 2025-02~05 — 창 안 첫 방어 진입(어느 leg 든) 을 그 사건의 매도로 봄. 창이 열릴 때 이미 방어 중이면 "창 전부터 방어(매도일)" 로 표기. 휩소 = 2000-03-01~2002-12-31 매도(어느 leg 든) 건수.',
     '', f"표본 검증(동치): {' · '.join(chk)}", '',
     f"**T0 현행**: SPY {sp['cagr']*100:.2f}% / {sp['mdd']*100:.1f}% / Calmar {sp['calmar']:.2f} · QQQ {qq['cagr']*100:.2f}% / {qq['mdd']*100:.1f}% / {qq['calmar']:.2f} · QLD {BASE['QLD']['m']['cagr']*100:.2f}% / {BASE['QLD']['m']['mdd']*100:.1f}% / {BASE['QLD']['m']['calmar']:.2f}", '']

# 1. 성적표
HEAD = '| 룰 | SPY CAGR / MDD / Calmar / 매매 / 침수 / 방어 | QQQ | QLD | 비용 0.1% Calmar SPY / QQQ / QLD |\n|---|---|---|---|---|'
for wname, smap in WINS:
    L += [f"## 1. 성적표 × {wname}", '', HEAD]
    for r in RULES:
        cells = []
        for s in SYMS:
            x = run(s, r, smap[s])
            m = x['m']
            cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(x['tr'])} / {m['uw_years']:.1f}년 / {x['n_def']}")
        L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(cells) + ' | ' + ' / '.join(f"{run(s, r, smap[s])['mc']['calmar']:.2f}" for s in SYMS) + ' |')
    L.append('')
L += ['### 고원 확인 전용 — T4 를 T3 인접 4점으로 바꾼 것 (전 기간 · 후보 판정 대상 아님)', '', HEAD]
for r in PLATEAU_ONLY:
    cells = []
    for s in SYMS:
        x = run(s, r)
        m = x['m']
        cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(x['tr'])} / {m['uw_years']:.1f}년 / {x['n_def']}")
    L.append(f"| {lab(r)} | " + ' | '.join(cells) + ' | ' + ' / '.join(f"{run(s, r)['mc']['calmar']:.2f}" for s in SYMS) + ' |')
L.append('')

# 2. 고통 지표
fmt = lambda v, pct=True: '—' if v is None else (f"{v*100:.1f}%" if pct else f"{v:.0f}일")
L += ['## 2. 고통 지표 — MA leg 매도 체결일의 고점 대비 낙폭 중앙값 / 최악 · 200일선 첫 이탈 → 체결 소요일 중앙값 (전 기간)', '',
      '| 룰 | SPY MA매도 수 | 낙폭 중앙 / 최악 | 소요일 중앙 | QQQ MA매도 수 | 낙폭 중앙 / 최악 | 소요일 중앙 | QLD MA매도 수 | 낙폭 중앙 / 최악 | 소요일 중앙 | SPY·QQQ 중앙 개선 %p vs T0 |', '|---|---|---|---|---|---|---|---|---|---|---|']
for r in RULES:
    cells = []
    for s in SYMS:
        x = run(s, r)
        cells.append(f"{x['pain_n']} | {fmt(x['pain_med'])} / {fmt(x['pain_worst'])} | {fmt(x['days_med'], False)}")
    imp = ' / '.join(f"{(run(s, r)['pain_med'] - BASE[s]['pain_med'])*100:+.1f}" if run(s, r)['pain_med'] is not None else '—' for s in JUDGE)
    L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(cells) + f" | {imp} |")
L.append('')
L += ['### T0 의 MA leg 매도 건별 (전 기간) — 체결일 · 고점 대비(직전 재매수 이후 / 전 기간 최고가) · 첫 이탈일 · 소요일 · 되사기 비용', '', '| 자산 | 체결일 | 고점 대비 | 전고점 대비(참고) | 첫 이탈 | 소요일 | leg | 재매수 | 비용 | 구간 |', '|---|---|---|---|---|---|---|---|---|---|']
for s in SYMS:
    for e in BASE[s]['eps']:
        if e['leg'] != 'HY':
            L.append(f"| {s} | {e['sell']} | {e['dd']*100:.1f}% | {e['dd_all']*100:.1f}% | {e['first_below']} | {e['days']} | {e['leg']} | {'(보유 중)' if e['open'] else e['buy']} | {e['cost']*100:+.1f}% | {e['tag']} |")
L.append('')

# 3. 사건표
L += ['## 3. 사건표 — 창 안 첫 방어 진입: 체결일 (고점 대비 %) leg · T0 대비 앞당긴 거래일 / 덜 맞은 %p', '']
for s in SYMS:
    L += [f"### {s}", '', '| 룰 | ' + ' | '.join(n for n, _, _ in EVENTS) + ' |', '|---|' + '---|' * len(EVENTS)]
    for r in RULES:
        cells = []
        x = run(s, r)
        for ename, a, b in EVENTS:
            if b < FULL[s]:
                cells.append('—')
                continue
            e = next((e for e in x['eps'] if a <= e['sell'] <= b), None)
            be = next((e for e in BASE[s]['eps'] if a <= e['sell'] <= b), None)
            if e is None:
                pre = next((e for e in x['eps'] if e['sell'] < a <= e['buy']), None)
                cells.append(f"창 전부터 방어({pre['sell']} 매도, {pre['dd']*100:.1f}%)" if pre else '매도 없음')
                continue
            txt = f"{e['sell']} ({e['dd']*100:.1f}%) {e['leg']}"
            if r != T0 and be is not None:
                txt += f" · {be['i0']-e['i0']:+d}일 / {(e['dd']-be['dd'])*100:+.1f}%p"
            cells.append(txt)
        L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(cells) + ' |')
    L.append('')
# T5 리셋 횟수 · T6 꺾인 날
L += ['### T5 병기 — 2022-01~03 신호 지수의 T0 연속 카운트 리셋 횟수(아래 → 위 마감 전환) · T6 병기 — 사건별 MA200 이 꺾인 첫날(MA200(t) < MA200(t−L), 창 시작 45일 전부터 탐색)', '']
for idx_key in ('^GSPC', '^NDX'):
    idx_dates, idx_close = sig[idx_key]
    ma = rolling_mean(idx_close, MA_PERIOD)
    resets, prev_below = 0, False
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None or not (RESET_WIN[0] <= d <= RESET_WIN[1]):
            prev_below = (c < m) if m is not None else prev_below
            continue
        below = c < m
        if prev_below and not below:
            resets += 1
        prev_below = below
    L.append(f"- **{idx_key}** 2022-01-01~03-31 리셋 {resets}회")
    L += ['', f"| {idx_key} 사건 | " + ' | '.join(f"L={l}" for l in v6l) + ' |', '|---|' + '---|' * len(v6l)]
    for ename, a, b in EVENTS:
        cells = []
        for l in v6l:
            found = None
            for i, d in enumerate(idx_dates):
                if d < a - dt.timedelta(days=45) or ma[i] is None or i < l or ma[i - l] is None:
                    continue
                if d > b:
                    break
                if ma[i] < ma[i - l]:
                    found = d
                    break
            cells.append(str(found) if found else '꺾이지 않음')
        L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
    L.append('')

# 4. 휩소
L += ['## 4. 2000~2002 휩소 — 2000-03-01~2002-12-31 과 겹치는 방어 에피소드(어느 leg 든, 창 전 매도 포함) 수 · 사이클당 평균 되사기 비용(+ = 비싸게 되삼) · 복리 합계', '', '| 룰 | SPY 사이클 | 평균 비용 | 복리 합 | QQQ 사이클 | 평균 비용 | 복리 합 |', '|---|---|---|---|---|---|---|']
for r in RULES:
    cells = []
    for s in JUDGE:
        ep = [e for e in run(s, r)['eps'] if e['sell'] <= WHIP[1] and e['buy'] >= WHIP[0] and not e['open']]
        avg = sum(e['cost'] for e in ep) / len(ep) if ep else 0.0
        comp = math.exp(sum(math.log(1 + e['cost']) for e in ep)) - 1 if ep else 0.0
        cells.append(f"{len(ep)} | {avg*100:+.1f}% | {comp*100:+.1f}%")
    L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(cells) + ' |')
L.append('')

# 5. 허위 경보
L += [f"## 5. 강세장 허위 경보 — 건수 / 복리 비용 · 신규(T0 {BASE['SPY']['bull_n']}+{BASE['QQQ']['bull_n']}건과 겹치지 않는 에피소드) (전 기간)", '', '| 룰 | SPY | 신규 | QQQ | 신규 | QLD | 신규 |', '|---|---|---|---|---|---|---|']
NEW = {}
for r in RULES:
    cells = []
    for s in SYMS:
        x = run(s, r)
        new = [e for e in x['eps'] if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in BASE[s]['eps'])]
        NEW[(s, r)] = new
        cells.append(f"{x['bull_n']} / {x['bull_cost']*100:+.0f}% | {len(new)}")
    L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(cells) + ' |')
L += ['', '### 신규 허위 경보 목록 (SPY · QQQ) — 매도일 · 고점 대비 · leg · 재매수일 · 되사기 비용', '', '| 룰 | 자산 | 매도일 | 고점 대비 | leg | 재매수일 | 비용 |', '|---|---|---|---|---|---|---|']
for r in RULES[1:]:
    for s in JUDGE:
        for e in NEW[(s, r)]:
            L.append(f"| {lab(r)} | {s} | {e['sell']} | {e['dd']*100:.1f}% | {e['leg']} | {e['buy']} | {e['cost']*100:+.1f}% |")
L.append('')

# 6. 적립
DCA = {(s, r): {N: dca_worst(run(s, r)['dates'], run(s, r)['eq'], N) for N in (3, 7)} for s in SYMS for r in RULES}
L += ['## 6. 적립 롤링 최악 (매월 말 100 적립, N년 뒤 평가 ÷ 원금, 매 거래일 시작 · 전 기간) — N=3 / N=7', '', '| 룰 | SPY N=3 / 7 | QQQ N=3 / 7 | QLD N=3 / 7 |', '|---|---|---|---|']
for r in RULES:
    L.append(f"| {'**' + lab(r) + '**' if r == T0 else lab(r)} | " + ' | '.join(f"{DCA[(s, r)][3]:.3f} / {DCA[(s, r)][7]:.3f}" for s in SYMS) + ' |')
L.append('')

# 7. 축별 모양
L += ['## 7. 축별 모양 판정 (전 기간 Calmar, SPY · QQQ)', '']
for ax in AXES:
    for s in JUDGE:
        seq = ' → '.join(f"{v}: {run(s, r)['m']['calmar']:.2f}" for v, r in zip(ax['vals'], ax['rules']))
        L.append(f"- **{ax['title']}** {s}: {seq} → **{ax['shapes'][s]}**" + (f" · {ax['ext']}" if ax['ext'] and s == 'SPY' else '') + (f" · {ax['note']}" if ax['note'] and s == 'SPY' else ''))
    L.append(f"  - 축 최선(SPY·QQQ 평균) = {lab(ax['best'])}")
L += ['', f"T3 최선 조합 = N={N_BEST}, X={X_BEST} · 인접 4점 = {', '.join(lab(r) for r in adj_pts)} · T5 최선 M={M_BEST} · T6 최선 L={L_BEST}", '']

# 채택 판정
base_dca = {s: DCA[(s, T0)] for s in JUDGE}
L += ['## 채택 기준 판정 (사전 등록 · 전 기간 · SPY·QQQ)', '',
      'A안: ① Calmar > T0 ② MDD ≤ T0×1.2 ③ 인접점 절반 이상 ① ④ 비용 0.1% ① 유지 ⑤ 적립 N=7 최악 ≥ T0. B안: Calmar T0 ±0.02 AND 고통(낙폭 중앙) 5%p 이상 개선(3·8 병기) AND ②③′④′⑤.', '',
      '| 룰 | SPY / QQQ Calmar | 고통 개선 SPY / QQQ %p | ① | ② | ③ (인접 n, ① 충족 n) | ④ | ⑤ N=7 (SPY / QQQ) | **A** | B-Calmar | B-고통 3/5/8 | ③′ | ④′ | **B(5%p)** |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
CANDS_A, CANDS_B, B_FLIP = [], [], []
JUDGE_ROWS = {}
for r in ALL_RULES:
    rs = {s: run(s, r) for s in JUDGE}
    p1 = pass1(r)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE)
    nb = neighbors(r)
    n1 = sum(1 for q in nb if pass1(q))
    p3 = bool(nb) and n1 * 2 >= len(nb)
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in JUDGE)
    p5 = all(DCA[(s, r)][7] >= base_dca[s][7] - 1e-9 for s in JUDGE)
    okA = p1 and p2 and p3 and p4 and p5
    imp = {s: ((rs[s]['pain_med'] - BASE[s]['pain_med']) * 100 if rs[s]['pain_med'] is not None else -99) for s in JUDGE}
    bc = passB1(r)
    bp = {t: all(imp[s] >= t - 1e-9 for s in JUDGE) for t in PAIN_THR}
    nb1 = sum(1 for q in nb if passB1(q))
    p3b = bool(nb) and nb1 * 2 >= len(nb)
    p4b = all(abs(rs[s]['mc']['calmar'] - BASE[s]['mc']['calmar']) <= 0.02 + 1e-9 for s in JUDGE)
    okB = {t: bc and bp[t] and p2 and p3b and p4b and p5 for t in PAIN_THR}
    if okA:
        CANDS_A.append(lab(r))
    if okB[5]:
        CANDS_B.append(lab(r))
    if okB[3] != okB[5] or okB[8] != okB[5]:
        B_FLIP.append((lab(r), okB))
    JUDGE_ROWS[r] = {'A': okA, 'B': okB, 'p': (p1, p2, p3, p4, p5), 'imp': imp}
    O = lambda b: 'O' if b else 'X'
    L.append(f"| {lab(r)} | {rs['SPY']['m']['calmar']:.2f} / {rs['QQQ']['m']['calmar']:.2f} | {imp['SPY']:+.1f} / {imp['QQQ']:+.1f} | {O(p1)} | {O(p2)} | {O(p3)} ({len(nb)}, {n1}) | {O(p4)} | {O(p5)} ({DCA[('SPY', r)][7]:.3f} / {DCA[('QQQ', r)][7]:.3f}) | {'**후보**' if okA else '—'} | {O(bc)} | {'/'.join(O(bp[t]) for t in PAIN_THR)} | {O(p3b)} | {O(p4b)} | {'**후보**' if okB[5] else '—'}{'' if not (okB[3] != okB[5] or okB[8] != okB[5]) else ' (3·8 에서 다름)'} |")
L.append(f"| **T0 현행** | {sp['calmar']:.2f} / {qq['calmar']:.2f} | 기준 ({BASE['SPY']['pain_med']*100:.1f}% / {BASE['QQQ']['pain_med']*100:.1f}%) | 기준 | 기준 | | 기준 ({BASE['SPY']['mc']['calmar']:.2f} / {BASE['QQQ']['mc']['calmar']:.2f}) | 기준 ({base_dca['SPY'][7]:.3f} / {base_dca['QQQ'][7]:.3f}) | | | | | | |")
L += ['', f"A안 후보: {CANDS_A if CANDS_A else '없음'} · B안(5%p) 후보: {CANDS_B if CANDS_B else '없음'}" + (f" · 3·8%p 에서 결론 바뀌는 룰: {[b[0] for b in B_FLIP]}" if B_FLIP else ' · 3·8%p 에서도 결론 같음'), '',
      '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE21_SELL_TRIGGER.md', L)
json.dump({'rules': [lab(r) for r in RULES], 'axes': [{'title': a['title'], 'vals': a['vals'], 'shapes': a['shapes'], 'best': lab(a['best']), 'ext': a['ext']} for a in AXES],
           'cands_A': CANDS_A, 'cands_B': CANDS_B, 'b_flip': [b[0] for b in B_FLIP],
           'judge': {lab(r): {'A': v['A'], 'B': {str(k): x for k, x in v['B'].items()}, 'p': v['p'], 'imp': v['imp']} for r, v in JUDGE_ROWS.items()},
           'check': chk}, open(__import__('mahy_lib').BASE / 'stage21_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f"총 {time.time()-T_START:.1f}초")
