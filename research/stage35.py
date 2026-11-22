# -*- coding: utf-8 -*-
"""35단계. 고정 비율 + 리밸런싱 + 적립("오래 · 건드리지 않기") vs 현행 룰 — 같은 잣대 비교표 -> STAGE35_ALLOC_VS_RULE.md · STAGE35_result.json
배분 = 주식 s% + 채권(IEF / TLT / 달러 발행어음 = DTB3 − 0.4%p) · 리밸런싱(월 · 분기 · 연 · ±5%p 밴드 · 하락 때만). 룰 = 현행(HY d=1) QQQ 100% + 방어 중 현금.
룰 변경 없음 · 비교만. 사용: py -3.11 -B stage35.py [--sample]"""
from s34_lib import *
from s34_lib import bisect_left
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB

C02 = D(2002, 7, 30)
SS = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
RB_COST = COST                                   # 리밸런싱으로 움직인 몫에 왕복 0.1%
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
eok = lambda v: f"{v/1e8:.2f}억"

# ---------------------------------------------------------------- 자료 (자산 거래일)
DATA_ = {}
for sym in SYMS:
    r = R[sym]
    ds = r.ds
    bonds = {}
    for b in ('IEF', 'TLT'):
        d_, c_, a_ = fetch_yahoo(b)
        bonds[b] = ffill_lookup(dict(zip(d_, a_)), ds, None)
    dd_, dv_ = fred_series('DTB3')
    rate = ffill_lookup(dict(zip(dd_, dv_)), ds, 0.0)
    cash_d = [max(0.0, x - 0.4) / 100 / 252 for x in rate]
    ci = [1.0]
    for k in range(1, len(ds)):
        ci.append(ci[-1] * (1 + cash_d[k]))
    bonds['발행어음'] = ci
    DATA_[sym] = {'ds': ds, 'P': r.adj, 'bonds': bonds, 'cash_d': cash_d, 'exp': cal(sym).exp(CUR7)}


def schedules(ds):
    me = [i for i in range(len(ds) - 1) if ds[i].month != ds[i + 1].month]
    return {'월말': set(me), '분기말': {i for i in me if ds[i].month in (3, 6, 9, 12)}, '연말': {i for i in me if ds[i].month == 12}}


SCH = {s: schedules(DATA_[s]['ds']) for s in SYMS}


def sim_alloc(P, B, s, timing, sched, i0, i1, contrib=None, down_only=False, band=0.05, log=None, init=1.0):
    """두 자산 단위 보유. 처음 i0 종가에 init 을 s : 1−s 로(적립이 있으면 init=0). 적립금은 들어오는 날 s : 1−s.
    timing ∈ {'월말','분기말','연말'}(그날 종가) 또는 '밴드'(종가 비중이 s±band 밖 → 다음 거래일 종가). 움직인 몫 × 0.1% 비용.
    -> (곡선 list(i0..i1), 리밸런싱 횟수)"""
    xs = init * s / P[i0]
    xb = init * (1 - s) / B[i0] if s < 1 else 0.0
    eq, n_rb, pend = [xs * P[i0] + xb * B[i0]], 0, False
    for t in range(i0 + 1, i1 + 1):
        if contrib and t in contrib:
            a = contrib[t]
            xs += a * s / P[t]
            if s < 1:
                xb += a * (1 - s) / B[t]
        vs, vb = xs * P[t], xb * B[t]
        V = vs + vb
        do = False
        if s < 1 and V > 0:
            w = vs / V
            if timing == '밴드':
                if pend:
                    do = True
                    pend = False
                elif (w < s - band) or (w > s + band and not down_only):
                    pend = True
            elif t in sched:
                do = True
            if do and down_only and w >= s:
                do = False
            if do:
                moved = abs(s * V - vs)
                if moved > 1e-12:
                    V -= moved * RB_COST
                    if log is not None:
                        log.append((t, (s * V - vs), w))
                    xs, xb = s * V / P[t], (1 - s) * V / B[t]
                    n_rb += 1
        eq.append(xs * P[t] + xb * B[t])
    return eq, n_rb


def rule_curve(sym, i0, i1=None, cash=False):
    d = DATA_[sym]
    i1 = i1 if i1 is not None else len(d['ds']) - 1
    return simulate(d['ds'][i0:i1 + 1], d['P'][i0:i1 + 1], d['exp'][i0:i1 + 1], COST, d['cash_d'][i0:i1 + 1] if cash else None)[0]


def mets(ds, eq):
    m = metrics(ds, eq)
    return strip(m)


# ================================================================ 0-7 사전 확인
dq = DATA_['QQQ']
DS, P = dq['ds'], dq['P']
N = len(DS)
I02 = bisect_left(DS, C02)
I11 = bisect_left(DS, W2011)
chk = {}
eq100, _ = sim_alloc(P, dq['bonds']['IEF'], 1.0, '연말', SCH['QQQ']['연말'], I02, N - 1)
chk['s100_vs_bh'] = max(abs(a / b - 1) for a, b in zip(eq100, [P[k] / P[I02] for k in range(I02, N)]))
r99 = rule_curve('QQQ', 0)
chk['rule_1999'] = mets(DS, r99)
me_ = month_ends(DS[I02:])
cm_ = contrib_map(DS[I02:], me_)
w7_ = win_ends(DS[I02:], 7)
dca_bh = dca_roll(DS[I02:], [P[k] for k in range(I02, N)], w7_, me_, cm_)
print('0-7', chk['s100_vs_bh'], chk['rule_1999']['cagr'], chk['rule_1999']['mdd'], elapsed())

# ================================================================ 격자 (QQQ 판정 · SPY 참고) — 일시금 1 · 2002-07-30 시작
RES = {}


def run(sym, s, bond, timing, down=False, start=I02):
    key = (sym, s, bond, timing, down, start)
    if key not in RES:
        d = DATA_[sym]
        st = start if sym == 'QQQ' else bisect_left(d['ds'], DS[start])
        eq, nrb = sim_alloc(d['P'], d['bonds'][bond], s, timing, SCH[sym].get(timing, set()), st, len(d['ds']) - 1, down_only=down)
        ds = d['ds'][st:]
        i11 = bisect_left(ds, W2011)
        RES[key] = {'eq': eq, 'm': mets(ds, eq), 'm11': mets(ds[i11:], [v / eq[i11] for v in eq[i11:]]), 'nrb': nrb, 'yrs': (ds[-1] - ds[0]).days / 365.25}
    return RES[key]


cal_ = lambda sym, *a, **k: run(sym, *a, **k)['m']['calmar']
LOG = []
# 1축
ax1 = list(SS)
best_s = max(ax1, key=lambda s: cal_('QQQ', s, 'IEF', '연말'))
if best_s == ax1[0]:
    ax1.insert(0, round(ax1[0] - 0.1, 2))
    best_s = max(ax1, key=lambda s: cal_('QQQ', s, 'IEF', '연말'))
    LOG.append(f"1축 최선이 50% 끝 → 40% 확장")
SH1 = shape([cal_('QQQ', s, 'IEF', '연말') for s in ax1])
# 2축
S2 = best_s if best_s < 1.0 else 0.8
SKIP2 = best_s == 1.0
BONDS = ['IEF', 'TLT', '발행어음']
best_b = max(BONDS, key=lambda b: cal_('QQQ', S2, b, '연말'))
# 3축
TIMS = ['월말', '분기말', '연말', '밴드']
best_t = max(TIMS, key=lambda t: cal_('QQQ', S2, best_b, t))
# 4축(참고) 하락 때만
run('QQQ', S2, best_b, best_t, True)
for sym in SYMS:
    for s in ax1:
        run(sym, s, 'IEF', '연말')
    for b in BONDS:
        run(sym, S2, b, '연말')
    for t in TIMS:
        run(sym, S2, best_b, t)
    run(sym, S2, best_b, best_t, True)
BEST = (S2, best_b, best_t)
print('격자 완료', elapsed(), 'best s', best_s, 'bond', best_b, 'timing', best_t)

# ================================================================ 비교 행 (QQQ · 2002-07~)
ROWS = [('배분 최선', (S2, best_b, best_t)), ('s=100 (그냥 놔두기)', (1.0, best_b, best_t)), ('s=50', (0.5, best_b, best_t))]
RULE = {'룰(현금 이자 0)': rule_curve('QQQ', I02), '룰(현금 = 달러 발행어음, 참고)': rule_curve('QQQ', I02, cash=True)}
CUR = {nm: run('QQQ', *cfg)['eq'] for nm, cfg in ROWS}
CUR.update(RULE)
DS02 = DS[I02:]


def uw_episodes(eq, thr=-0.20):
    pk, n_ep, days, inside = eq[0], 0, 0, False
    for v in eq:
        pk = max(pk, v)
        dd = v / pk - 1
        if dd < thr:
            days += 1
            if not inside:
                n_ep += 1
                inside = True
        elif dd >= 0:
            inside = False
    return n_ep, days


def mdd_date(eq):
    pk, pkd, m, md, mp = eq[0], DS02[0], 0.0, None, None
    for d, v in zip(DS02, eq):
        if v > pk:
            pk, pkd = v, d
        x = v / pk - 1
        if x < m:
            m, md, mp = x, d, pkd
    return m, mp, md


YRS = sorted({d.year for d in DS02})


def yearly(eq):
    out = {}
    for y in YRS:
        ks = [k for k, d in enumerate(DS02) if d.year == y]
        k0 = ks[0] - 1 if ks[0] > 0 else 0
        out[y] = eq[ks[-1]] / eq[k0] - 1
    return out


EASY = {}
for nm, eq in CUR.items():
    m = mets(DS02, eq)
    n_ep, days = uw_episodes(eq)
    EASY[nm] = {'m': m, 'mdd': mdd_date(eq), 'uw': m['uw_years'], 'ep20': n_ep, 'days20': days, 'yearly': yearly(eq)}
for nm in EASY:
    EASY[nm]['behind'] = sum(1 for y in YRS if EASY[nm]['yearly'][y] < EASY['s=100 (그냥 놔두기)']['yearly'][y] - 1e-9)
TR = {nm: run('QQQ', *cfg)['nrb'] / run('QQQ', *cfg)['yrs'] for nm, cfg in ROWS}
rule_tr = sum(1 for a, b in zip(dq['exp'][I02:], dq['exp'][I02 + 1:]) if a != b) / ((DS[-1] - DS[I02]).days / 365.25)

# ================================================================ 2-2 적립 7년 롤링 (2002-07~ · 2011~ 병기)
WIN = {}


def alloc_dca(cfg, i_lo):
    s, b, t = cfg
    B = dq['bonds'][b]
    ds = DS[i_lo:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ws = win_ends(ds, 7)
    if SAMPLE:
        ws = ws[::50]
    out = []
    for i, j in ws:
        a, bb = bisect_right(me, i), bisect_right(me, j)
        if bb <= a:
            continue
        cd = {i_lo + me[x]: cm[me[x]] for x in range(a, bb)}
        eq, _ = sim_alloc(P, B, s, t, SCH['QQQ'].get(t, set()), i_lo + i, i_lo + j, contrib=cd, init=0.0)
        prin = sum(cd.values())
        out.append((eq[-1] / prin, ds[i], ds[j], prin))
    return out


def rule_dca(eq, i_lo):
    ds = DS[i_lo:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ws = win_ends(ds, 7)
    if SAMPLE:
        ws = ws[::50]
    ws = [w for w in ws if bisect_right(me, w[1]) > bisect_right(me, w[0])]
    r = dca_roll(ds, eq, ws, me, cm)
    pr = []
    for i, j in ws:
        a, bb = bisect_right(me, i), bisect_right(me, j)
        pr.append(sum(cm[me[x]] for x in range(a, bb)))
    return [(x, ds[i], ds[j], p_) for x, (i, j), p_ in zip(r, ws, pr)]


for pn, i_lo in (('2002-07~', I02), ('2011-09~', I11)):
    WIN[pn] = {}
    for nm, cfg in ROWS:
        WIN[pn][nm] = alloc_dca(cfg, i_lo)
    for nm in RULE:
        WIN[pn][nm] = rule_dca(rule_curve('QQQ', i_lo, cash=('발행어음' in nm)), i_lo)
# 0-7: s=100 적립 = B&H 적립
s100w = WIN['2002-07~']['s=100 (그냥 놔두기)']
chk['s100_dca_vs_bh'] = max(abs(a[0] - b) for a, b in zip(s100w, dca_bh if not SAMPLE else dca_bh[::50])) if len(s100w) == len(dca_bh if not SAMPLE else dca_bh[::50]) else None


def wstats(rows):
    xs = sorted(rows, key=lambda r_: r_[0])
    n = len(xs)
    return {'worst': xs[0], 'p10': xs[round((n - 1) * 0.1)][0], 'med': xs[round((n - 1) * 0.5)][0], 'p90': xs[round((n - 1) * 0.9)][0], 'n': n}


WST = {pn: {nm: wstats(v) for nm, v in WIN[pn].items()} for pn in WIN}
print('적립 완료', elapsed())

# ================================================================ 2-3 부트스트랩 (2002-08~ 블록만 · 252일 · 1,000 경로 · 27년)
NB = 5 if SAMPLE else N_BOOT
idx_c = cal('QQQ').idx_c
NDXc = R['QQQ'].close
HYa = R['QQQ'].hy
Bb = dq['bonds'][best_b]
lo = I02 + 1
ra = [P[k] / P[k - 1] - 1 for k in range(lo, N)]
ri = [NDXc[k] / NDXc[k - 1] - 1 for k in range(lo, N)]
dh = [HYa[k] - HYa[k - 1] for k in range(lo, N)]
rb = [Bb[k] / Bb[k - 1] - 1 for k in range(lo, N)]
rng = random.Random(SEED + 35)
nret = len(ra)
BME_ = month_ends(BDATES[:K1 + 1])
BCM_ = contrib_map(BDATES[:K1 + 1], BME_)
BSCH = schedules(BDATES[:K1 + 1])
k7 = next(k for k in range(K0, K1) if BDATES[k] >= add_years(BDATES[K0], 7))
cd7 = {m: BCM_[m] for m in BME_ if K0 < m <= k7}
BOOT = []
t0 = time.time()
for pi_ in range(NB):
    js = [rng.randrange(0, nret - BLOCK + 1) for _ in range(YEARS + 1)]
    adj, close, hy, bo = [1.0], [NDXc[I02]], [HYa[I02]], [1.0]
    for j in js:
        for k in range(j, j + BLOCK):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            bo.append(bo[-1] * (1 + rb[k]))
    e_rule = path_sleeve_eq(adj, close, hy, CUR7)[1]
    eqr = simulate(BDATES[:len(adj)], adj, e_rule, COST)[0]
    row = {'rule': metrics(BDATES[K0:K1], [v / eqr[K0] for v in eqr[K0:K1]])['calmar']}
    # 7년 적립 끝 자산(경로 첫 7년)
    pr = sum(cd7.values())
    m_r = sum(cd7[m] * eqr[k7] / eqr[m] for m in cd7)
    row['rule7'] = m_r / pr
    for nm, (s, b, t) in ROWS:
        bser = bo if b == best_b else None
        if bser is None:
            continue
        eqa, _ = sim_alloc(adj, bser, s, t, BSCH.get(t, set()), K0, K1 - 1)
        row[nm] = metrics(BDATES[K0:K1], eqa)['calmar']
        eqd, _ = sim_alloc(adj, bser, s, t, BSCH.get(t, set()), K0, k7, contrib=cd7, init=0.0)
        row[nm + '7'] = eqd[-1] / pr
    BOOT.append(row)
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {'rule': {'cal': (q([r_['rule'] for r_ in BOOT], .1), q([r_['rule'] for r_ in BOOT], .5)), 'end7': (q([r_['rule7'] for r_ in BOOT], .1), q([r_['rule7'] for r_ in BOOT], .5))}}
for nm, _ in ROWS:
    if nm in BOOT[0]:
        BS[nm] = {'cal': (q([r_[nm] for r_ in BOOT], .1), q([r_[nm] for r_ in BOOT], .5)), 'end7': (q([r_[nm + '7'] for r_ in BOOT], .1), q([r_[nm + '7'] for r_ in BOOT], .5)),
                  'lose7': sum(1 for r_ in BOOT if r_[nm + '7'] < r_['rule7']) / NB, 'lose_cal': sum(1 for r_ in BOOT if r_[nm] < r_['rule']) / NB}
print('부트스트랩 완료', elapsed())

# ================================================================ 2-4 세후 7년 (원화)
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
LIST = {'IEF': (D(2018, 8, 30), 'TIGER 미국채10년선물(305080)'), 'TLT': (D(2024, 3, 12), 'ACE 미국30년국채액티브(476760)'), '발행어음': (D(1900, 1, 1), '원화 발행어음(달러 발행어음 × 환율로 근사)')}


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def split_isa(dates, contribs):
    isa, ovs, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = dates[t].year
        room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room
            used[y] = used.get(y, 0.0) + room
            cum += room
        if a - room > 0:
            ovs[t] = ovs.get(t, 0.0) + (a - room)
    return isa, ovs


fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c_) for d, c_ in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c_ for _, c_ in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
FX = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, DS, None)
PK = [p_ * f_ if f_ else None for p_, f_ in zip(P, FX)]


def bond_krw2(b, isa):
    ser = dq['bonds'][b]
    cash = dq['bonds']['발행어음']
    lst = LIST[b][0]
    out = []
    for k in range(N):
        if FX[k] is None:
            out.append(None)
            continue
        if isa and DS[k] < lst:
            out.append(cash[k] * FX[k])
        else:
            out.append(ser[k] * FX[k])
    if isa:                                      # 상장일에 이음매 맞춤(수익률만 이어 붙임)
        ks = next((k for k in range(N) if DS[k] >= lst and FX[k] is not None), None)
        if ks and ks > 0 and out[ks - 1]:
            seam = (cash[ks - 1] * FX[ks - 1]) / (ser[ks - 1] * FX[ks - 1])
            for k in range(ks, N):
                out[k] = out[k] * seam if out[k] is not None else None
    return out


def acct(dates_i, px_s, px_b, s, t, sched, cdict, i, k, may_end, taxed, log_moves=False):
    """한 계좌 두 자산(평균단가). 리밸런싱 매도 실현이익 → (해외) 연 합산 − 250만 → 22% → 다음 해 5월 말 납부 · 7년 말 청산. ISA = 계좌 안 비과세, 끝에 순이익 − 비과세 → 9.9%."""
    us = ub = cs = cb = 0.0        # 단위 · 취득원가 합
    prin = 0.0
    gains = {}
    pend = False
    for tt in range(i + 1, k + 1):
        a = cdict.get(tt, 0.0)
        if a:
            us += a * s / px_s[tt]
            cs += a * s
            if s < 1:
                ub += a * (1 - s) / px_b[tt]
                cb += a * (1 - s)
            prin += a
        vs, vb = us * px_s[tt], ub * px_b[tt]
        V = vs + vb
        do = False
        if s < 1 and V > 0:
            w = vs / V
            if t == '밴드':
                if pend:
                    do, pend = True, False
                elif abs(w - s) > 0.05:
                    pend = True
            elif tt in sched:
                do = True
        if do:
            tgt = s * V
            moved = abs(tgt - vs)
            if moved > 1:
                fee = moved * RB_COST
                if vs > tgt:                       # 주식 일부 매도
                    sell_u = (vs - tgt) / px_s[tt]
                    g = (vs - tgt) - cs * sell_u / us
                    cs *= 1 - sell_u / us
                    us -= sell_u
                    ub += ((vs - tgt) - fee) / px_b[tt]
                    cb += (vs - tgt) - fee
                else:                              # 채권 일부 매도
                    sell_u = (tgt - vs) / px_b[tt]
                    g = (tgt - vs) - cb * sell_u / ub
                    cb *= 1 - sell_u / ub
                    ub -= sell_u
                    us += ((tgt - vs) - fee) / px_s[tt]
                    cs += (tgt - vs) - fee
                if taxed:
                    y = dates_i[tt].year
                    gains[y] = gains.get(y, 0.0) + g
        if taxed and tt in may_end:
            g_ = gains.pop(dates_i[tt].year - 1, None)
            if g_ is not None and g_ > DEDUCT:
                T = (g_ - DEDUCT) * TAX_RATE
                V = us * px_s[tt] + ub * px_b[tt]
                f_ = max(0.0, 1 - T / V)
                us, ub, cs, cb = us * f_, ub * f_, cs * f_, cb * f_
    total = us * px_s[k] + ub * px_b[k]
    if not taxed:
        return total - isa_tax(total - prin)
    gl = dict(gains)
    y = dates_i[k].year
    gl[y] = gl.get(y, 0.0) + (total - cs - cb)
    return total - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


def rule_acct(px, held, cdict, i, k, may_end, taxed, cash_ser=None):
    """20단계 엔진(층 하나): 룰 매도 체결 때 실현 · 해외 22% · ISA 9.9%."""
    V = Bc = C = prin = 0.0
    gains = {}
    for tt in range(i + 1, k + 1):
        if held[tt - 1] == 1 and V > 0:
            V *= px[tt] / px[tt - 1]
        if cash_ser is not None and C > 0:
            C *= cash_ser[tt] / cash_ser[tt - 1]
        if held[tt] != held[tt - 1]:
            if held[tt] == 0:
                gains[DS[tt].year] = gains.get(DS[tt].year, 0.0) + (V - Bc)
                C += V
                V = Bc = 0.0
            else:
                V = Bc = C
                C = 0.0
        a = cdict.get(tt, 0.0)
        if a:
            if held[tt] == 1:
                V += a
                Bc += a
            else:
                C += a
            prin += a
        if taxed and tt in may_end:
            g_ = gains.pop(DS[tt].year - 1, None)
            if g_ is not None and g_ > DEDUCT:
                T = (g_ - DEDUCT) * TAX_RATE
                if C >= T:
                    C -= T
                elif V > 0:
                    rem = T - C
                    C = 0.0
                    Bc *= max(0.0, 1 - rem / V)
                    V = max(0.0, V - rem)
    total = V + C
    if not taxed:
        return total - isa_tax(total - prin)
    gl = dict(gains)
    if held[k] == 1:
        gl[DS[k].year] = gl.get(DS[k].year, 0.0) + (V - Bc)
    return total - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


HELD = [dq['exp'][0]] + dq['exp'][:-1]
HELD = [int(x) for x in HELD]
TAX = {}
CASHK = [c_ * f_ if f_ else None for c_, f_ in zip(dq['bonds']['발행어음'], FX)]
BK_I = bond_krw2(best_b, True)
BK_O = bond_krw2(best_b, False)
for pn, st in (('2004-01~', D(2004, 1, 1)), ('2011-09~', W2011)):
    i_lo = bisect_left(DS, st)
    me = [m for m in range(i_lo, N - 1) if DS[m].month != DS[m + 1].month]
    feb = [m for m in me if DS[m].month == 2]
    may = set(m for m in me if DS[m].month == 5)
    rows, j = [], i_lo
    step = 40 if SAMPLE else 1
    for i in range(i_lo, N, step):
        target = add_years(DS[i], 7)
        while j < N and DS[j] < target:
            j += 1
        if j >= N:
            break
        k = j
        cd = {}
        for m in me[bisect_right(me, i):bisect_right(me, k)]:
            cd[m] = cd.get(m, 0.0) + MONTHLY
        for m in feb[bisect_right(feb, i):bisect_right(feb, k)]:
            cd[m] = cd.get(m, 0.0) + FEB
        isa_c, ov_c = split_isa(DS, sorted(cd.items()))
        me_ = set(m for m in may if i < m <= k)
        r_ = {'start': DS[i]}
        r_['rule'] = rule_acct(PK, HELD, isa_c, i, k, me_, False) + rule_acct(PK, HELD, ov_c, i, k, me_, True)
        r_['rule_c'] = rule_acct(PK, HELD, isa_c, i, k, me_, False, CASHK) + rule_acct(PK, HELD, ov_c, i, k, me_, True, CASHK)
        for nm, (s, b, t) in ROWS:
            sc = SCH['QQQ'].get(t, set())
            r_[nm] = acct(DS, PK, BK_I, s, t, sc, isa_c, i, k, me_, False) + acct(DS, PK, BK_O, s, t, sc, ov_c, i, k, me_, True)
        rows.append(r_)
    TAX[pn] = {'n': len(rows)}
    for key in ['rule', 'rule_c'] + [nm for nm, _ in ROWS]:
        xs = sorted(r_[key] for r_ in rows)
        n = len(xs)
        TAX[pn][key] = (xs[0], xs[round((n - 1) * 0.1)], xs[round((n - 1) * 0.5)], xs[round((n - 1) * 0.9)])
        if key not in ('rule', 'rule_c'):
            TAX[pn][key + '|lose'] = sum(1 for r_ in rows if r_[key] < r_['rule']) / n
print('세후 완료', elapsed())

# ================================================================ 2-7 사건별 (2002-07-30 부터 월 300만 + 2월 3,300만 적립한 한 줄기 계좌)
me_all = month_ends(DS02)
cd_all = {I02 + m: (MONTHLY + (FEB if DS02[m].month == 2 else 0.0)) for m in me_all}
LOGB = []
eqB, _ = sim_alloc(P, dq['bonds'][best_b], S2, best_t, SCH['QQQ'].get(best_t, set()), I02, N - 1, contrib=cd_all, init=0.0, log=LOGB)
QRAW = ffill_lookup(dict(zip(A_['QQQ'].dates, A_['QQQ'].close)), DS, None)
EVW = [('2008', D(2007, 10, 1), D(2009, 12, 31)), ('2020', D(2020, 1, 1), D(2020, 12, 31)), ('2022', D(2022, 1, 1), D(2023, 6, 30))]
EV = {}
for nm, a, b in EVW:
    rows = []
    for t, amt, w in LOGB:
        if a <= DS[t] <= b:
            t1 = min(N - 1, t + 252)
            rows.append({'date': DS[t], 'w': w, 'amt': amt, 'px': QRAW[t], 'r1y': P[t1] / P[t] - 1 if amt > 0 else None})
    EV[nm] = rows
RULE_EV = [('2008', D(2007, 10, 26), D(2009, 6, 9)), ('2020', D(2020, 3, 5), D(2020, 5, 13)), ('2022', D(2022, 3, 4), D(2023, 2, 22))]
REV = {}
for nm, s_, b_ in RULE_EV:
    i_s, i_b = DS.index(s_), DS.index(b_)
    seg = P[i_s:i_b + 1]
    REV[nm] = {'sell': s_, 'sell_px': QRAW[i_s], 'buy': b_, 'buy_px': QRAW[i_b], 'low': min(seg) / P[i_s] - 1, 'x': P[i_b] / P[i_s] - 1}

# ================================================================ 보고서
nmB = '배분 최선'
nm1, nm5, nmR, nmRc = 's=100 (그냥 놔두기)', 's=50', '룰(현금 이자 0)', '룰(현금 = 달러 발행어음, 참고)'
cfg_txt = lambda c: f"s={int(c[0]*100)}% · {c[1]} · {c[2]}"
L = ['# 35단계. 고정 비율 + 리밸런싱 + 적립 vs 현행 룰 — 같은 잣대 비교표', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · **룰 변경 없음 · 비교만** · 배분 최선 = **{cfg_txt(BEST)}**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '> 지시문이 "3. 판정 (사전 등록," 에서 잘려 판정 기준이 없음 → 이 문서는 0~2절(정의 · 격자 · 비교표)까지. 판정은 기준을 받은 뒤 붙임.', '',
     '## 정의 (지시문 0-1 ~ 0-7)', '',
     '- 0-1 배분 = 주식 s% + 채권 (100−s)%, 적립금도 s : (100−s). s=100 = 나스닥 그냥 놔두기. 0-2 리밸런싱 = 정한 때 비율을 s 로 되돌림(s=100 은 없음).',
     '- 0-3 주식 QQQ(판정) · SPY(참고), 채권 IEF · TLT · 달러 발행어음(DTB3 − 0.4%p). 공통 구간 2002-07-30~(IEF · TLT 상장), 2011-09~ 병기, 1999-04~ 는 s=100 과 룰만 참고.',
     '- 0-4 리밸런싱으로 움직인 몫 × 왕복 0.1%, 적립은 비용 0. 0-5 룰 = 현행 룰 QQQ 100% + 방어 중 현금, 적립 같음(월 300만 + 2월 3,300만). **29단계는 하지 않았으므로 "29단계 방어 자산 행"은 없음.** 0-6 HY d=1 · 다음 거래일 종가 · 기존 세후 엔진 · 부트스트랩. 0-7 사전 확인 아래.', '',
     '## 제가 정한 것', '',
     '1. **격자 "최선"** = QQQ 2002-07-30~ 일시금(1 넣고 끝까지) Calmar(비용 반영). 1축 s → 2축 채권(그 s) → 3축 시점(그 s · 채권) 순서. 4축(하락 때만)은 참고라 최선 선택에 안 씀.',
     '2. **달러 발행어음** = DTB3 − 0.4%p, **0 아래면 0**(2009~15 · 2020~21 초저금리 때 음수 이자는 없다고 봄). 일 이자 = 연율 ÷ 252.',
     '3. **룰의 현금** = 지시문대로 이자 0 이 주 행(32단계와 같은 정의). 배분의 채권은 이자를 받으므로 공정 비교용으로 "룰 현금 = 달러 발행어음" 행을 참고로 붙임.',
     '4. **2002-07-30 시작의 편향**: 이날 룰은 2000-04 부터 방어 중(현금)이라 2003-04-03 에야 삼 — 2002-10 바닥 직전에 시작하는 배분 · B&H 에 유리한 출발점. 1999-04~ 참고행으로 그 차이를 같이 보임.',
     '5. **연말 리밸런싱** = 그해 마지막 거래일 종가(달력 시점은 미리 정해진 날이라 그날 종가 체결). **밴드** = 종가 비중이 s ± 5%p 밖이면 다음 거래일 종가. 월말 · 분기말도 그날 종가.',
     '6. **2-1 · 2-5 · 2-6 은 일시금 곡선**(지금까지의 MDD −18.4% 와 같은 잣대), 2-2 · 2-3 · 2-4 · 2-7 은 적립.',
     '7. **부트스트랩**: 채권 수익률이 2002-07 부터라 22단계 C 경로를 그대로 쓸 수 없음 → **2002-08~ 일별 수익률(QQQ · ^NDX · HY · 최선 채권)만으로 252일 블록을 같은 날짜끼리 묶어 다시 뽑음**(1,000 경로 · 예열 1년 + 27년 · seed 고정). 7년 끝 자산 = 경로 첫 7년 적립. 22단계 숫자와 직접 비교 안 됨.',
     '8. **세후**: 20단계 B 모형(ISA 연 4,000만 · 누적 2억 먼저 · 초과 해외, 7년 말 청산). ISA = TIGER 133690 ≈ QQQ × 환율 + 국내 상장 미국채 ETF ≈ 그 채권 × 환율(상장일 전은 달러 발행어음 × 환율, 상장일부터 수익률을 이어 붙임). 해외 = QQQM ≈ QQQ × 환율 + 그 채권 × 환율, **리밸런싱 매도마다 평균단가로 실현이익** → 연 합산 − 250만 → 22% → 다음 해 5월 말. 분배금 세금은 지금까지처럼 없음(수정종가). 환율 자료가 2003-12~ 라 세후 구간은 2004-01~ · 2011-09~.',
     f"9. 국내 상장 미국채 ETF: IEF ↔ **TIGER 미국채10년선물(305080, 상장 2018-08-30)** · TLT ↔ **ACE 미국30년국채액티브(476760, 2024-03-12, 환노출)** · 발행어음 ↔ 원화 발행어음. 이번 최선 채권 = **{best_b}** → {LIST[best_b][1]}.", '',
     '## 0-7 사전 확인', '',
     f"- s=100 · 리밸런싱 없음 일시금 = QQQ B&H: 최대 오차 {chk['s100_vs_bh']:.1e} · 적립 7년 = B&H 적립(10단계 dca_roll): " + ('최대 오차 ' + f"{chk['s100_dca_vs_bh']:.1e}" if chk['s100_dca_vs_bh'] is not None else '창 수 불일치(표본)') + '.',
     f"- 룰 1999-04-01~ 일시금(비용 0.1%): CAGR {pc2(chk['rule_1999']['cagr'])} · MDD {pc(chk['rule_1999']['mdd'])} · Calmar {chk['rule_1999']['calmar']:.3f} — 32단계 13.22% · −18.4% · 0.72(32단계는 04-05 종가에 첫 매수, 여기는 04-01 부터 보유로 시작 — 그 사이 QQQ +3.6% 와 기간 차이로 CAGR +0.15%p. 04-05 이후 매매 · 곡선은 같음: 끝 배수 {r99[-1]/r99[1]:.2f}배 = 32단계 30.79배 ÷ 매수 비용).", '',
     '## 1. 격자 (QQQ 판정 · SPY 참고 · 일시금 2002-07-30~ · 비용 반영)', '']
for sym in SYMS:
    L += [f"### {sym}", '', '| 축 | 설정 | CAGR / MDD / Calmar | 2011~ Calmar | 최장 침수 | 리밸런싱(회/년) |', '|---|---|---|---|---|---|']
    def line(ax, s, b, t, down=False):
        r_ = run(sym, s, b, t, down)
        m = r_['m']
        L.append(f"| {ax} | s={int(s*100)}% · {b} · {t}{' · 하락 때만' if down else ''} | {pc2(m['cagr'])} / {pc(m['mdd'])} / **{m['calmar']:.3f}** | {r_['m11']['calmar']:.3f} | {m['uw_years']:.1f}년 | {r_['nrb']/r_['yrs']:.1f} |")
    for s in ax1:
        line('1 비중', s, 'IEF', '연말')
    for b in BONDS:
        line('2 채권' + (' (s=100 최선 → s=80 참고)' if SKIP2 else ''), S2, b, '연말')
    for t in TIMS:
        line('3 시점', S2, best_b, t)
    line('4 참고', S2, best_b, best_t, True)
    L.append('')
AXT = ' → '.join(format(cal_('QQQ', s, 'IEF', '연말'), '.3f') for s in ax1)
L += [f"모양(QQQ Calmar): 1축 s {AXT} = **{SH1}** · 2축 " + ' / '.join(f"{b} {cal_('QQQ', S2, b, '연말'):.3f}" for b in BONDS) + ' · 3축 ' + ' / '.join(f"{t} {cal_('QQQ', S2, best_b, t):.3f}" for t in TIMS) + (' · ' + ' · '.join(LOG) if LOG else ''), '']

L += ['## 2-1. 성적 비교 (QQQ · 일시금)', '', '| 행 | 2002-07~ CAGR / MDD / Calmar | 최장 침수 | 2011-09~ CAGR / MDD / Calmar |', '|---|---|---|---|']
for nm, eq in CUR.items():
    m = mets(DS02, eq)
    i11 = bisect_left(DS02, W2011)
    m11 = mets(DS02[i11:], [v / eq[i11] for v in eq[i11:]])
    L.append(f"| {nm} | {pc2(m['cagr'])} / {pc(m['mdd'])} / **{m['calmar']:.3f}** | {m['uw_years']:.1f}년 | {pc2(m11['cagr'])} / {pc(m11['mdd'])} / {m11['calmar']:.3f} |")
m99b = mets(DS, [P[k] / P[0] for k in range(N)])
L += [f"| 참고 1999-04~ s=100 | {pc2(m99b['cagr'])} / {pc(m99b['mdd'])} / {m99b['calmar']:.3f} | {m99b['uw_years']:.1f}년 | |",
      f"| 참고 1999-04~ 룰 | {pc2(chk['rule_1999']['cagr'])} / {pc(chk['rule_1999']['mdd'])} / {chk['rule_1999']['calmar']:.3f} | {chk['rule_1999']['uw_years']:.1f}년 | |", '',
      '## 2-2. 적립 7년 롤링 (월 300만 + 2월 3,300만 · 끝 자산 ÷ 원금)', '', '| 구간 | 행 | 창 수 | 최악(시작 ~ 끝 · 금액) | 하위 10% | 중앙 | 상위 10% |', '|---|---|---|---|---|---|---|']
for pn in WST:
    for nm, v in WST[pn].items():
        w_ = v['worst']
        L.append(f"| {pn} | {nm} | {v['n']} | **{w_[0]:.3f}** ({w_[1]} ~ {w_[2]} · {eok(w_[0]*w_[3])} / 원금 {eok(w_[3])}) | {v['p10']:.3f} | {v['med']:.3f} | {v['p90']:.3f} |")
L += ['', f"## 2-3. 부트스트랩 ({NB}경로 · 2002-08~ 블록 · 27년)", '', '| 행 | Calmar 하위 10% / 중앙 | 7년 적립 끝 자산(원금 배수) 하위 10% / 중앙 | 룰보다 끝 자산 낮은 경로 | 룰보다 Calmar 낮은 경로 |', '|---|---|---|---|---|',
      f"| 룰 | {BS['rule']['cal'][0]:.3f} / {BS['rule']['cal'][1]:.3f} | {BS['rule']['end7'][0]:.3f} / {BS['rule']['end7'][1]:.3f} | — | — |"]
for nm, _ in ROWS:
    if nm in BS:
        b_ = BS[nm]
        L.append(f"| {nm} | {b_['cal'][0]:.3f} / {b_['cal'][1]:.3f} | {b_['end7'][0]:.3f} / {b_['end7'][1]:.3f} | **{b_['lose7']*100:.1f}%** | {b_['lose_cal']*100:.1f}% |")
L += ['', '## 2-4. 세후 7년 (원화 · 억 · 최악 / 하위 10% / 중앙 / 상위 10%)', '', f"ISA 채권 = {LIST[best_b][1]}(상장 {LIST[best_b][0] if best_b != '발행어음' else '—'} 전은 달러 발행어음 × 환율) · 해외 = QQQM + {best_b}.", '', '| 구간 | 행 | 값 | 룰보다 못한 창 |', '|---|---|---|---|']
for pn, v in TAX.items():
    L.append(f"| {pn} ({v['n']}창) | 룰(현금 이자 0) | " + ' / '.join(f"{x/1e8:.2f}" for x in v['rule']) + ' | — |')
    L.append(f"| {pn} | 룰(현금 = 달러 발행어음, 참고 · 이자 비과세 · 환노출) | " + ' / '.join(f"{x/1e8:.2f}" for x in v['rule_c']) + ' | — |')
    for nm, _ in ROWS:
        L.append(f"| {pn} | {nm} | " + ' / '.join(f"{x/1e8:.2f}" for x in v[nm]) + f" | {v[nm + '|lose']*100:.0f}% |")
L += ['', '## 2-5. 지키기 쉬움 (QQQ · 일시금 2002-07~)', '', '| 행 | a. 매매(회/년) · 사람이 판단할 일 | b. 최악 낙폭(고점 → 저점) | c. 고점 회복 최장 | d. −20% 아래: 횟수 · 날수 합 | e. s=100 에 뒤진 해 |', '|---|---|---|---|---|---|']
for nm in CUR:
    e_ = EASY[nm]
    if nm in TR:
        cfg = dict(ROWS)[nm]
        judge = '없음(달력)' if cfg[2] != '밴드' else '매일 비중 확인'
        a_txt = f"리밸런싱 {TR[nm]:.1f} · 적립 12 · 판단 {judge}" if cfg[0] < 1 else '적립 12 · 판단 없음'
    else:
        a_txt = f"매매 {rule_tr:.1f} · 매일 신호 확인"
    mdd_ = e_['mdd']
    L.append(f"| {nm} | {a_txt} | **{pc(mdd_[0])}** ({mdd_[1]} → {mdd_[2]}) | {e_['uw']:.1f}년 | {e_['ep20']}회 · {e_['days20']}일 | {e_['behind']}/{len(YRS)} |")
L += ['', '## 2-6. 연도별 수익률 (QQQ · 일시금)', '', '| 연도 | 룰 | 배분 최선 | s=100 | s=50 | 룰 − 배분 최선 | 룰 − s=100 |', '|---|---|---|---|---|---|---|']
for y in YRS:
    g = lambda nm: EASY[nm]['yearly'][y]
    L.append(f"| {y}{' (부분)' if y in (YRS[0], YRS[-1]) else ''} | {fp(g(nmR))} | {fp(g(nmB))} | {fp(g(nm1))} | {fp(g(nm5))} | {(g(nmR)-g(nmB))*100:+.1f}%p | {(g(nmR)-g(nm1))*100:+.1f}%p |")
L += ['', f"## 2-7. 사건별 — 배분 최선({cfg_txt(BEST)})의 저점 부근 리밸런싱 vs 룰", '', '배분 = 2002-07-30 부터 월 300만 + 2월 3,300만 적립한 한 줄기 계좌. + 금액 = 채권 팔아 주식 산 금액.', '']
for nm, a, b in EVW:
    L += [f"**{nm}** — 룰: {REV[nm]['sell']} 매도 {REV[nm]['sell_px']:.2f} → {REV[nm]['buy']} 재매수 {REV[nm]['buy_px']:.2f} (매도가 대비 {fp(REV[nm]['x'])}, 방어 중 QQQ 최저 {fp(REV[nm]['low'])})", '',
          '| 리밸런싱 날짜 | 직전 주식 비중 | 주식 매수(+) / 매도(−) 금액 | QQQ 종가 | 산 몫의 1년 뒤 QQQ 수익 |', '|---|---|---|---|---|']
    for r_ in EV[nm]:
        L.append(f"| {r_['date']} | {r_['w']*100:.1f}% | {r_['amt']/1e4:+,.0f}만 | {r_['px']:.2f} | {fp(r_['r1y'])} |")
    if not EV[nm]:
        L.append('| (리밸런싱 없음) | | | | |')
    L.append('')
L += [f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE35_sample.md' if SAMPLE else 'STAGE35_ALLOC_VS_RULE.md'), L)
if not SAMPLE:
    json.dump({'best': BEST, 'grid': {f"{k[0]}|{k[1]}|{k[2]}|{k[3]}|{k[4]}": {'m': v['m'], 'm11': v['m11'], 'nrb_per_y': v['nrb'] / v['yrs']} for k, v in RES.items()}, 'check': chk,
               'dca7': {pn: {nm: {'worst': v['worst'], 'p10': v['p10'], 'med': v['med'], 'p90': v['p90'], 'n': v['n']} for nm, v in WST[pn].items()} for pn in WST},
               'boot': BS, 'tax': TAX, 'easy': {nm: {k: v for k, v in e_.items() if k != 'yearly'} | {'yearly': {str(y): x for y, x in e_['yearly'].items()}} for nm, e_ in EASY.items()},
               'events_alloc': EV, 'events_rule': REV}, open(BASE / 'STAGE35_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
