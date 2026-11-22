# -*- coding: utf-8 -*-
"""36단계. 안 팔고, 모은 돈을 신호에 몰아넣기 vs 매달 넣기 -> STAGE36_SIGNAL_DCA.md · STAGE36_result.json
공통: QQQ 를 사면 절대 안 팜 · 월 300만 + 2월 말 3,300만 은 현금(달러 발행어음 = DTB3 − 0.4%p, 0 바닥)으로 쌓음.
V1 룰 매도 체결일에 현금 전액 · V2 룰 복귀 체결일에 전액 · V3 매도 때 절반 · 복귀 때 나머지 · V4 매도 체결가 −10/−20/−30% 지정가 1/3 씩 · 복귀 때 남은 현금 전액 · V2+24 = V2 + 24개월 투입 없으면 그냥 넣기(참고).
기준선 A = 매달 넣기(s=100) · B = 현행 룰 적립. 룰 변경 없음. 사용: py -3.11 -B s36_signal_dca.py [--sample]"""
from s34_lib import *
from s34_lib import bisect_left
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB, flow_mdd

SIDE = COST / 2                                   # 매수 한쪽 0.05%
VARS = ['V1', 'V2', 'V3', 'V4', 'V2+24']
LIMITS = (0.9, 0.8, 0.7)
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
eok = lambda v: f"{v/1e8:.2f}억"

r = R['QQQ']
DS, P = r.ds, r.adj
N = len(DS)
QRAW = ffill_lookup(dict(zip(A_['QQQ'].dates, A_['QQQ'].close)), DS, None)
dd_, dv_ = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)
CASH_D = [max(0.0, x - 0.4) / 100 / 252 for x in RATE]
CI = [1.0]
for k in range(1, N):
    CI.append(CI[-1] * (1 + CASH_D[k]))
EXP = cal('QQQ').exp(CUR7)
HELD = [EXP[0]] + EXP[:-1]


def sig_days(held):
    n = len(held)
    S = [k for k in range(1, n) if held[k - 1] == 1 and held[k] == 0]
    B = [k for k in range(1, n) if held[k - 1] == 0 and held[k] == 1]
    return S, B


def fills_for(S, B, px, n):
    """매도 체결일 k0 마다 −10/−20/−30% 지정가 체결일(종가 ≤ 지정가인 첫날, 다음 복귀 체결일 전) · 체결가 = 지정가."""
    out = {}
    for k0 in S:
        nb = next((b for b in B if b > k0), n)
        f = []
        for lv in LIMITS:
            lim = px[k0] * lv
            d = next((k for k in range(k0 + 1, min(nb, n)) if px[k] <= lim), None)
            f.append((d, lim))
        out[k0] = (f, nb)
    return out


def run_strategy(v, i, j, cd, px, ci, S, B, FL, lump=0.0, log=None, dates=None):
    """사건 단위 계산. cd = {일: 입금}. 현금은 ci 단위로 보관(이자). -> 끝 평가액(j 종가)."""
    U = 0.0
    cu = 0.0
    if lump:
        U = lump * (1 - SIDE) / px[i]
        if log is not None:
            log.append((i, lump, 'start'))
    Sset, Bset = set(S), set(B)
    pend = []                                  # V4: (체결일, 지정가, 금액)
    last_inv = dates[i] if dates else None
    ev = sorted(set(k for k in cd if i < k <= j) | set(k for k in S if i < k <= j) | set(k for k in B if i < k <= j)
                | (set(d for k0 in S if i < k0 <= j for d, _ in FL[k0][0] if d is not None and d <= j) if v == 'V4' else set()))

    def buy(t, amt, price=None, tag=''):
        nonlocal U, cu
        if amt <= 0:
            return
        U += amt * (1 - SIDE) / (price or px[t])
        cu -= amt / ci[t]
        if log is not None:
            log.append((t, amt, tag, price or px[t]))

    for t in ev:
        a = cd.get(t, 0.0)
        if a:
            cu += a / ci[t]
        cash = cu * ci[t]
        if v == 'A':
            buy(t, cash, tag='월')
        elif v == 'V1' and t in Sset:
            buy(t, cash, tag='매도 신호')
        elif v in ('V2', 'V2+24'):
            if t in Bset:
                buy(t, cash, tag='복귀 신호')
                last_inv = dates[t] if dates else None
            elif v == 'V2+24' and a and dates and last_inv and dates[t] >= add_years(last_inv, 2):
                buy(t, cash, tag='24개월')
                last_inv = dates[t]
        elif v == 'V3':
            if t in Sset:
                buy(t, cash / 2, tag='매도 신호 절반')
            elif t in Bset:
                buy(t, cash, tag='복귀 신호 나머지')
        elif v == 'V4':
            if t in Sset:
                tr = cash / 3
                pend = [(d, lim, tr) for d, lim in FL[t][0]]
            for d, lim, tr in list(pend):
                if d == t:
                    buy(t, min(tr, cu * ci[t]), lim, tag=f'지정가 {lim/px[[k for k in S if k <= t][-1]]*100-100:.0f}%')
                    pend.remove((d, lim, tr))
            if t in Bset:
                pend = []
                buy(t, cu * ci[t], tag='복귀 신호 잔액')
    return U * px[j] + cu * ci[j]


S_, B_ = sig_days(HELD)
FL_ = fills_for(S_, B_, P, N)

# ================================================================ 1-1 합산 계좌 (1999-04-01 1억 + 적립)
LUMP = 1e8
ME = month_ends(DS)
CM = {m: MONTHLY + (FEB if DS[m].month == 2 else 0.0) for m in ME}


def daily_account(v):
    """일별 평가(시간가중 지수 · 입금 반영 낙폭용)."""
    log = []
    vals = []
    U = LUMP * (1 - SIDE) / P[0] if v != 'B' else 0.0
    cu = 0.0
    pend = []
    last_inv = DS[0]
    held_prev = HELD[0]
    if v == 'B':                               # 룰: 보유 중이면 주식, 방어면 현금(발행어음), 매매 비용
        U = LUMP * (1 - SIDE) / P[0] if HELD[0] == 1 else 0.0
        cu = 0.0 if HELD[0] == 1 else LUMP / CI[0]
    flows = [0.0]
    vals.append(U * P[0] + cu * CI[0])
    Sset, Bset = set(S_), set(B_)
    for t in range(1, N):
        a = CM.get(t, 0.0)
        if v == 'B':
            if HELD[t] != HELD[t - 1]:
                if HELD[t] == 0:
                    cu += U * P[t] * (1 - SIDE) / CI[t]
                    U = 0.0
                else:
                    U += cu * CI[t] * (1 - SIDE) / P[t]
                    cu = 0.0
            if a:
                if HELD[t] == 1:
                    U += a * (1 - SIDE) / P[t]
                else:
                    cu += a / CI[t]
        else:
            if a:
                cu += a / CI[t]
            cash = cu * CI[t]

            def buy(amt, price=None, tag=''):
                nonlocal U, cu
                if amt <= 1e-6:
                    return
                U += amt * (1 - SIDE) / (price or P[t])
                cu -= amt / CI[t]
                log.append((t, amt, tag, price or P[t]))
            if v == 'A' and a:
                buy(cash, tag='월')
            elif v == 'V1' and t in Sset:
                buy(cash, tag='매도 신호')
            elif v in ('V2', 'V2+24'):
                if t in Bset:
                    buy(cash, tag='복귀 신호')
                    last_inv = DS[t]
                elif v == 'V2+24' and a and DS[t] >= add_years(last_inv, 2):
                    buy(cash, tag='24개월')
                    last_inv = DS[t]
            elif v == 'V3':
                if t in Sset:
                    buy(cash / 2, tag='매도 신호 절반')
                elif t in Bset:
                    buy(cash, tag='복귀 신호 나머지')
            elif v == 'V4':
                if t in Sset:
                    pend = [(d, lim, cash / 3, i_) for i_, (d, lim) in enumerate(FL_[t][0])]
                for d, lim, tr, i_ in list(pend):
                    if d == t:
                        buy(min(tr, cu * CI[t]), lim, tag=f'지정가 −{(i_+1)*10}%')
                        pend.remove((d, lim, tr, i_))
                if t in Bset:
                    pend = []
                    buy(cu * CI[t], tag='복귀 신호 잔액')
        vals.append(U * P[t] + cu * CI[t])
        flows.append(a)
    twr = [1.0]
    for t in range(1, N):
        twr.append(twr[-1] * ((vals[t] - flows[t]) / vals[t - 1]))
    return vals, flows, twr, log


ACC = {v: daily_account(v) for v in ['A', 'B'] + VARS}
PRIN = [LUMP]
for t in range(1, N):
    PRIN.append(PRIN[-1] + CM.get(t, 0.0))


def below20(eq):
    pk, n_ep, days, inside = eq[0], 0, 0, False
    for x in eq:
        pk = max(pk, x)
        d = x / pk - 1
        if d < -0.2:
            days += 1
            if not inside:
                n_ep, inside = n_ep + 1, True
        elif d >= 0:
            inside = False
    return n_ep, days


def mdd_date(eq, ds):
    pk, pkd, m, md, mp = eq[0], ds[0], 0.0, None, None
    for d, x in zip(ds, eq):
        if x > pk:
            pk, pkd = x, d
        y = x / pk - 1
        if y < m:
            m, md, mp = y, d, pkd
    return m, mp, md


PERF = {}
for v, (vals, flows, twr, log) in ACC.items():
    PERF[v] = {}
    for pn, st in (('1999-04~', DS[0]), ('2002-07~', D(2002, 7, 30)), ('2011-09~', W2011)):
        i0 = bisect_left(DS, st)
        tw = [x / twr[i0] for x in twr[i0:]]
        m = strip(metrics(DS[i0:], tw))
        PERF[v][pn] = {'m': m, 'mdd': mdd_date(tw, DS[i0:]), 'b20': below20(tw)}
    fm = flow_mdd(DS, vals, PRIN, 0)
    PERF[v]['flow_mdd'] = fm
    PERF[v]['end'] = vals[-1]
print('1-1 완료', elapsed())

# ================================================================ 1-2 적립 7년 롤링 (적립만 · 일시금 없음)
ROLL = {}
for pn, st in (('1999-04~', DS[0]), ('2002-07~', D(2002, 7, 30)), ('2011-09~', W2011)):
    i_lo = bisect_left(DS, st)
    ds = DS[i_lo:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ws = win_ends(ds, 7)
    ws = [w for w in ws if bisect_right(me, w[1]) > bisect_right(me, w[0])]
    if SAMPLE:
        ws = ws[::50]
    rows = {v: [] for v in ['A', 'B', 'B0'] + VARS}
    curB = simulate(ds, P[i_lo:], EXP[i_lo:], COST, CASH_D[i_lo:])[0]
    curB0 = simulate(ds, P[i_lo:], EXP[i_lo:], COST)[0]
    rB = dca_roll(ds, curB, ws, me, cm)
    rB0 = dca_roll(ds, curB0, ws, me, cm)
    for n_, (i, j) in enumerate(ws):
        a, b = bisect_right(me, i), bisect_right(me, j)
        cd = {i_lo + me[x]: cm[me[x]] for x in range(a, b)}
        prin = sum(cd.values())
        for v in ['A'] + VARS:
            val = run_strategy(v, i_lo + i, i_lo + j, cd, P, CI, S_, B_, FL_, dates=DS)
            rows[v].append((val / prin, ds[i], ds[j]))
        rows['B'].append((rB[n_], ds[i], ds[j]))
        rows['B0'].append((rB0[n_], ds[i], ds[j]))
    ROLL[pn] = rows
print('1-2 완료', elapsed())


def wst(rows):
    xs = sorted(rows, key=lambda x: x[0])
    n = len(xs)
    return {'worst': xs[0], 'p10': xs[round((n - 1) * .1)][0], 'med': xs[round((n - 1) * .5)][0], 'p90': xs[round((n - 1) * .9)][0], 'n': n}


RST = {pn: {v: wst(rr) for v, rr in ROLL[pn].items()} for pn in ROLL}
LOSE = {pn: {v: sum(1 for a, b in zip(ROLL[pn][v], ROLL[pn]['A']) if a[0] < b[0]) / len(ROLL[pn]['A']) for v in ROLL[pn]} for pn in ROLL}

# ================================================================ 1-3 부트스트랩 (22단계 C 경로 · 7년 적립 · 현금 이자도 같은 날 것)
NB = 5 if SAMPLE else N_BOOT
ra = [P[k] / P[k - 1] - 1 for k in range(1, N)]
rc = [CASH_D[k] for k in range(1, N)]
BME_ = month_ends(BDATES[:K1 + 1])
k7 = next(k for k in range(K0, K1) if BDATES[k] >= add_years(BDATES[K0], 7))
CD7 = {m: MONTHLY + (FEB if BDATES[m].month == 2 else 0.0) for m in BME_ if K0 < m <= k7}
PR7 = sum(CD7.values())
BOOT = []
t0 = time.time()
for pi_, js in enumerate(blocks()['QQQ'][:NB]):
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    ci = [1.0]
    for jb in js:
        for k in range(jb, jb + BLOCK):
            ci.append(ci[-1] * (1 + rc[k]))
    e_rule = path_sleeve_eq(adj, close, hy, CUR7)[1]
    held = [e_rule[0]] + e_rule[:-1]
    S, B = sig_days(held)
    FL = fills_for([k for k in S if K0 < k <= k7], B, adj, len(adj))
    row = {}
    for v in ['A'] + VARS:
        row[v] = run_strategy(v, K0, k7, CD7, adj, ci, S, B, FL, dates=BDATES) / PR7
    cash_d = [0.0] + [ci[k] / ci[k - 1] - 1 for k in range(1, len(ci))]
    eqr = simulate(BDATES[:len(adj)], adj, e_rule, COST, cash_d)[0]
    row['B'] = sum(CD7[m] * eqr[k7] / eqr[m] for m in CD7) / PR7
    BOOT.append(row)
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {v: {'p10': q([r_[v] for r_ in BOOT], .1), 'p50': q([r_[v] for r_ in BOOT], .5), 'lose': sum(1 for r_ in BOOT if r_[v] < r_['A']) / NB} for v in ['A', 'B'] + VARS}
print('1-3 완료', elapsed())

# ================================================================ 1-4 신호별 표 · 1-5 현금 대기 (1999-04 합산 계좌)
HL = {2000, 2007, 2008, 2020, 2022, 2025}


def pile_avg_monthly(t_last, t):
    """직전 투입(t_last) 뒤 ~ t 까지 들어온 적립금을 들어온 날 바로 샀다면 평균 매수가(종가, 금액 가중 조화평균)."""
    ms = [m for m in ME if t_last < m <= t]
    if not ms:
        return None
    amt = sum(CM[m] for m in ms)
    return amt / sum(CM[m] / QRAW[m] for m in ms)


SIG = {}
for v in ('V1', 'V2', 'V3', 'V4', 'V2+24'):
    log = ACC[v][3]
    rows, last = [], 0
    for t, amt, tag, px in log:
        lo_ = min(P[t + 1:min(N, t + 253)]) / px - 1 if t + 1 < N else None
        r1 = P[t + 252] / px - 1 if t + 252 < N else None
        r3 = P[t + 756] / px - 1 if t + 756 < N else None
        rows.append({'date': DS[t], 'amt': amt, 'tag': tag, 'px_raw': QRAW[t] * px / P[t], 'low1y': lo_, 'r1': r1, 'r3': r3, 'mavg': pile_avg_monthly(last, t), 'star': DS[t].year in HL})
        if not tag.startswith('지정가') or True:
            last = t if (tag.startswith('매도') or tag.startswith('복귀') or tag == '24개월' or tag.startswith('지정가')) else last
    SIG[v] = rows


def waiting(v):
    """FIFO: 적립금이 투입까지 기다린 개월(금액 가중) · 최대 현금 · 그 기간 QQQ 변화."""
    log = ACC[v][3]
    q_ = []
    waits, maxcash, maxinfo = [], 0.0, None
    li = 0
    vals = ACC[v][0]
    for t in range(1, N):
        if t in CM:
            q_.append([t, CM[t]])
        while li < len(log) and log[li][0] == t:
            need = log[li][1]
            while need > 1e-6 and q_:
                t0_, a0 = q_[0]
                u = min(a0, need)
                waits.append(((DS[t] - DS[t0_]).days / 30.44, u))
                q_[0][1] -= u
                need -= u
                if q_[0][1] <= 1e-6:
                    q_.pop(0)
            li += 1
        cash = sum(a for _, a in q_)
        if cash > maxcash:
            maxcash = cash
            maxinfo = (DS[q_[0][0]] if q_ else None, DS[t])
    avg = sum(w * u for w, u in waits) / sum(u for _, u in waits) if waits else 0.0
    mx = max(waits, key=lambda x: x[0])[0] if waits else 0.0
    # 최대 현금이 쌓인 구간의 투입일
    inv_day = None
    if maxinfo and maxinfo[0]:
        inv_day = next((DS[t] for t, *_ in log if DS[t] >= maxinfo[1]), None)
    qchg = None
    if maxinfo and maxinfo[0] and inv_day:
        a_, b_ = DS.index(maxinfo[0]), DS.index(inv_day)
        qchg = P[b_] / P[a_] - 1
    return {'avg_m': avg, 'max_m': mx, 'maxcash': maxcash, 'from': maxinfo[0] if maxinfo else None, 'to': inv_day, 'qchg': qchg}


WAIT = {v: waiting(v) for v in VARS}
print('1-4 · 1-5 완료', elapsed())

# ================================================================ 1-6 세후 7년 (ISA 133690 ≈ QQQ × 환율 · 해외 QQQM — 매수만, 해외는 평가만)
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)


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
vals_ = [c_ for _, c_ in fxd]
for i in range(1, len(vals_) - 1):
    if abs(vals_[i] / vals_[i - 1] - 1) > 0.03 and abs(vals_[i + 1] / vals_[i - 1] - 1) < 0.015:
        vals_[i] = (vals_[i - 1] + vals_[i + 1]) / 2
FX = ffill_lookup({d: v for (d, _), v in zip(fxd, vals_)}, DS, None)
PK = [p_ * f_ if f_ else None for p_, f_ in zip(P, FX)]
CK = [c_ * f_ if f_ else None for c_, f_ in zip(CI, FX)]


def rule_acct(px, cash_ser, cdict, i, k, may_end, taxed):
    V = Bc = C = prin = 0.0
    gains = {}
    for tt in range(i + 1, k + 1):
        if HELD[tt - 1] == 1 and V > 0:
            V *= px[tt] / px[tt - 1]
        if C > 0:
            C *= cash_ser[tt] / cash_ser[tt - 1]
        if HELD[tt] != HELD[tt - 1]:
            if HELD[tt] == 0:
                gains[DS[tt].year] = gains.get(DS[tt].year, 0.0) + (V - Bc)
                C += V
                V = Bc = 0.0
            else:
                V = Bc = C
                C = 0.0
        a = cdict.get(tt, 0.0)
        if a:
            if HELD[tt] == 1:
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
    if HELD[k] == 1:
        gl[DS[k].year] = gl.get(DS[k].year, 0.0) + (V - Bc)
    return total - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


FL_K = {k0: ([((d, lim / P[d] * PK[d]) if (d is not None and PK[d]) else (None, None)) for d, lim in f], nb) for k0, (f, nb) in FL_.items()}    # 체결일은 달러 기준, 체결가는 그날 환율로 원화
TAX = {}
for pn, st in (('2004-01~', D(2004, 1, 1)), ('2011-09~', W2011)):
    i_lo = bisect_left(DS, st)
    me = [m for m in range(i_lo, N - 1) if DS[m].month != DS[m + 1].month]
    feb = [m for m in me if DS[m].month == 2]
    may = set(m for m in me if DS[m].month == 5)
    rows, j = [], i_lo
    for i in range(i_lo, N, 40 if SAMPLE else 1):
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
        r_ = {}
        for v in ['A'] + VARS:
            vi = run_strategy(v, i, k, isa_c, PK, CK, S_, B_, FL_K, dates=DS)
            pi = sum(isa_c.values())
            vo = run_strategy(v, i, k, ov_c, PK, CK, S_, B_, FL_K, dates=DS) if ov_c else 0.0
            r_[v] = vi - isa_tax(vi - pi) + vo
        me_ = set(m for m in may if i < m <= k)
        r_['B'] = rule_acct(PK, CK, isa_c, i, k, me_, False) + (rule_acct(PK, CK, ov_c, i, k, me_, True) if ov_c else 0.0)
        rows.append(r_)
    TAX[pn] = {'n': len(rows)}
    for v in ['A', 'B'] + VARS:
        xs = sorted(r_[v] for r_ in rows)
        n = len(xs)
        TAX[pn][v] = (xs[0], xs[round((n - 1) * .1)], xs[round((n - 1) * .5)], xs[round((n - 1) * .9)])
        TAX[pn][v + '|lose'] = sum(1 for r_ in rows if r_[v] < r_['A']) / n
print('1-6 완료', elapsed())

# ================================================================ 판정
JUD = {}
for v in VARS:
    j1 = RST['1999-04~'][v]['med'] > RST['1999-04~']['A']['med']
    j2 = RST['1999-04~'][v]['p10'] > RST['1999-04~']['A']['p10']
    j3 = BS[v]['lose'] <= 0.40
    JUD[v] = {'q1': j1, 'q2': j2, 'q3': j3, 'q4': PERF[v]['1999-04~']['m']['mdd'], 'verdict': '신호 몰아넣기가 매달 넣기보다 낫다' if (j1 and j2 and j3) else '매달 넣기가 낫다'}
print('판정', {v: (x['q1'], x['q2'], x['q3'], x['verdict']) for v, x in JUD.items()})

# ================================================================ 보고서
NM = {'A': 'A 매달 넣기', 'B': 'B 룰 적립(현금 발행어음)', 'B0': 'B 룰 적립(현금 이자 0, 35단계 주 행)', 'V1': 'V1 매도 신호에 전액', 'V2': 'V2 복귀 신호에 전액', 'V3': 'V3 매도 절반 · 복귀 나머지', 'V4': 'V4 −10/−20/−30% 지정가 · 복귀 잔액', 'V2+24': 'V2+24 (참고: 24개월 투입 없으면 그냥)'}
L = ['# 36단계. "안 팔고, 모은 돈을 신호에 몰아넣기" vs 매달 넣기', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 신호 = 현행 룰(HY d=1) · **룰 변경 없음 · 적립 방식 비교만**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 정의 (지시문 0-1 ~ 0-7)', '',
     '- 0-1 공통: 산 QQQ 는 절대 안 팜. 적립(월 300만 + 2월 3,300만)은 현금으로 쌓고 이자 = 달러 발행어음(DTB3 − 0.4%p).',
     '- 0-2 V1: 룰 매도 신호 → 다음 거래일 종가에 쌓인 현금 전액. 0-3 V2: 룰 복귀 신호 → 전액. 0-4 V3: 매도 신호에 절반 · 복귀 신호에 나머지. 0-5 V4: 매도 신호 뒤 기준가 −10 / −20 / −30% 에 1/3 씩 지정가, 복귀 신호 때 미체결분 전액.',
     '- 0-6 기준선 A = 매달 넣기(s=100, 35단계) · B = 현행 룰 적립(32 · 35단계) · 참고 V2+24. 0-7 구간 1999-04~ 주 · 2002-07~ · 2011~ 병기 · 비용 0.1%.', '',
     '## 제가 정한 것', '',
     '1. **투입일** = 룰이 실제로 매매하는 날(신호 확정 다음 거래일) 종가. 예: 2022-03-03 매도 신호 → 2022-03-04 종가 투입(지시문 예시의 "03-04 신호 → 03-07"은 32단계 장부의 체결일을 신호일로 읽은 것 — 한 거래일 차이). 복귀도 2023-02-22 종가(룰 재매수 체결일).',
     '2. **비용 0.1%** = 왕복이므로 매수 한쪽 0.05% 를 모든 매수(A 의 매달 매수 · V 의 몰아넣기 · 룰 매매)에 똑같이. 안 파는 전략은 매도 비용 없음.',
     '3. **달러 발행어음** = DTB3 − 0.4%p, 0 아래면 0. 이자 세금 없음. 1-1 ~ 1-3 은 달러 기준(환율 무시) · 1-6 세후만 원화(현금도 달러라 환율에 노출).',
     '4. **V3 "나머지"** = 복귀 신호 때 그때까지의 현금 전부(매도 뒤 새로 들어온 적립 포함). **V4**: 기준가 = 매도 체결일 종가. 지정가는 종가가 지정가 이하인 첫날 **지정가로** 체결(장중 저가가 없어 보수적 — 장중에만 닿은 날은 못 산 것으로 봄). 1/3 = 매도 체결일 현금의 1/3 고정 금액. 복귀 체결일에 미체결 주문 취소하고 남은 현금(새 적립 포함) 전액.',
     '5. **V2+24(참고)** = V2 에 더해, 마지막 투입(복귀 신호 · 24개월 투입) 뒤 24개월이 지난 첫 적립일에 쌓인 현금 전액.',
     '6. **1-1 합산 계좌** = 1999-04-01 에 **1억**(32단계와 같은 금액)을 모두 QQQ(룰 B 는 그날 룰 상태대로) + 이후 적립. CAGR · MDD · Calmar · 최장 침수는 **입금 효과를 뺀 시간가중 지수**로(같은 날 입금을 수익으로 세지 않음). 돈 기준 낙폭(직전 최고 평가 + 그 뒤 입금 대비)도 병기.',
     '7. **1-2 롤링** = 10단계 방식(매 거래일 시작 · 7년) · **일시금 없이 적립만**(창 시작 때 현금 0 · 보유 0). 원금 대비 배수.',
     '8. **1-3 부트스트랩** = 22단계 C 경로(1999-04~ 블록 · 같은 seed) — 현금 이자도 블록 원래 날짜의 DTB3. 경로 첫 7년 적립.',
     '9. **1-4 "이후 저점까지"** = 투입일 뒤 252거래일 안 최저 종가 / 매수가 − 1. "같은 돈을 매달 넣었을 때" = 직전 투입 이후 들어온 적립금을 들어온 날(월말) 종가에 바로 샀다면의 평균 단가(금액 가중). 매수가는 Yahoo 종가 기준(V4 는 지정가를 종가 기준으로 환산).',
     '10. **1-5 대기** = 적립금이 들어와서 투입될 때까지 기간(먼저 들어온 돈부터, 금액 가중 평균) · 가장 많이 쌓였던 현금 · 그 돈이 쌓이기 시작한 날 ~ 투입일 QQQ 변화(1999-04 합산 계좌).',
     '11. **1-6 세후** = V4 지정가 체결일은 달러 QQQ 기준 그대로, 체결가는 그날 환율로 원화 환산(ISA 133690 의 원화 가격 기준 지정가와는 다를 수 있음). 20단계 B 모형 계좌 나누기(ISA 4,000만/년 · 2억 먼저, 초과 해외). ISA = 133690 ≈ QQQ × 환율, 7년 말 순이익 − 비과세 → 9.9%. 해외 = QQQM ≈ QQQ × 환율, **안 팔므로 7년 말 평가액 그대로(세금 0)**. 기준 A 도 같은 방식. B 는 20단계 엔진(매도 때 22%, 7년 말 청산 과세)이라 같은 잣대가 아님(참고).',
     '12. **판정 Q1 · Q2** 는 1999-04~ 롤링(2002 · 2011 병기), **Q3** 는 1-3 부트스트랩, **Q4** 는 1-1 시간가중 MDD.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 2. 판정 (사전 등록)', '', '| 변형 | Q1 7년 중앙 > A | Q2 7년 하위 10% > A | Q3 부트 A 보다 낮은 경로 ≤ 40% | Q4 최악 낙폭(시간가중) vs A | 판정 |', '|---|---|---|---|---|---|']
ra_ = RST['1999-04~']
for v in VARS:
    j = JUD[v]
    L.append(f"| {NM[v]} | {ra_[v]['med']:.3f} vs {ra_['A']['med']:.3f} {OX(j['q1'])} | {ra_[v]['p10']:.3f} vs {ra_['A']['p10']:.3f} {OX(j['q2'])} | {BS[v]['lose']*100:.1f}% {OX(j['q3'])} | {pc(j['q4'])} vs {pc(PERF['A']['1999-04~']['m']['mdd'])} | **{j['verdict']}** |")
L += ['', '## 1-1. 합산 계좌 성적 (1999-04-01 1억 + 적립 · 시간가중 지수)', '']
for pn in ('1999-04~', '2002-07~', '2011-09~'):
    L += [f"### {pn}", '', '| 계좌 | CAGR / MDD / Calmar | 최악 낙폭(고점 → 저점) | 최장 침수 | 고점 −20% 아래: 횟수 · 날수 |' + (' 끝 평가액 · 돈 기준 낙폭 |' if pn == '1999-04~' else ''), '|---|---|---|---|---|' + ('---|' if pn == '1999-04~' else '')]
    for v in ['A', 'B'] + VARS:
        p_ = PERF[v][pn]
        m = p_['m']
        extra = f" {eok(PERF[v]['end'])} · {pc(PERF[v]['flow_mdd'][0])}({PERF[v]['flow_mdd'][1]}) |" if pn == '1999-04~' else ''
        L.append(f"| {NM[v]} | {pc2(m['cagr'])} / {pc(m['mdd'])} / **{m['calmar']:.3f}** | {pc(p_['mdd'][0])} ({p_['mdd'][1]} → {p_['mdd'][2]}) | {m['uw_years']:.1f}년 | {p_['b20'][0]}회 · {p_['b20'][1]}일 |{extra}")
    L.append('')
L += [f"원금 합계(1999-04 ~ 끝): {eok(PRIN[-1])}.", '', '## 1-2. 적립 7년 롤링 (적립만 · 끝 자산 ÷ 원금)', '', '| 구간 | 계좌 | 창 수 | 최악(시작 ~ 끝) | 하위 10% | 중앙 | 상위 10% | A 보다 못한 창 |', '|---|---|---|---|---|---|---|---|']
for pn in RST:
    for v in ['A', 'B', 'B0'] + VARS:
        s_ = RST[pn][v]
        L.append(f"| {pn} | {NM[v]} | {s_['n']} | **{s_['worst'][0]:.3f}** ({s_['worst'][1]} ~ {s_['worst'][2]}) | {s_['p10']:.3f} | {s_['med']:.3f} | {s_['p90']:.3f} | {('—' if v == 'A' else f'{LOSE[pn][v]*100:.0f}%')} |")
L += ['', f"## 1-3. 부트스트랩 (22단계 C · {NB}경로 · 7년 적립 끝 자산 ÷ 원금)", '', '| 계좌 | 하위 10% | 중앙 | A 보다 낮은 경로 |', '|---|---|---|---|']
for v in ['A', 'B'] + VARS:
    L.append(f"| {NM[v]} | {BS[v]['p10']:.3f} | {BS[v]['p50']:.3f} | {'—' if v == 'A' else f'**{BS[v][chr(108)+chr(111)+chr(115)+chr(101)]*100:.1f}%**'} |")
L += ['', '## 1-4. 신호별 투입 표 (1999-04 합산 계좌 · ★ = 2000 · 2007 · 2008 · 2020 · 2022 · 2025)', '']
for v in ('V1', 'V2', 'V3', 'V4'):
    L += [f"### {NM[v]}", '', '| 투입일 | 사유 | 투입 금액 | 매수가(종가 기준) | 이후 1년 안 저점까지 | 1년 뒤 | 3년 뒤 | 같은 돈 매달 넣었을 때 평균 단가 |', '|---|---|---|---|---|---|---|---|']
    for x in SIG[v]:
        L.append(f"| {'★ ' if x['star'] else ''}{x['date']} | {x['tag']} | {x['amt']/1e4:,.0f}만 | {x['px_raw']:.2f} | {fp(x['low1y'])} | {fp(x['r1'])} | {fp(x['r3'])} | {('—' if x['mavg'] is None else f'{x[chr(109)+chr(97)+chr(118)+chr(103)]:.2f}')} |")
    L.append('')
L += ['## 1-5. 현금 대기 비용 (1999-04 합산 계좌)', '', '| 변형 | 적립금 평균 대기 | 가장 오래 기다린 돈 | 가장 많이 쌓인 현금(쌓이기 시작 → 투입) | 그동안 QQQ |', '|---|---|---|---|---|']
for v in VARS:
    w = WAIT[v]
    L.append(f"| {NM[v]} | {w['avg_m']:.1f}개월 | {w['max_m']:.0f}개월 | {eok(w['maxcash'])} ({w['from']} → {w['to']}) | {fp(w['qchg'])} |")
L += ['', '## 1-6. 세후 7년 (원화 · 억 · 최악 / 하위 10% / 중앙 / 상위 10%)', '', '| 구간 | 계좌 | 값 | A 보다 못한 창 |', '|---|---|---|---|']
for pn, d_ in TAX.items():
    for v in ['A', 'B'] + VARS:
        L.append(f"| {pn} ({d_['n']}창) | {NM[v]}{' (참고: 매도 과세 · 청산 과세)' if v == 'B' else ''} | " + ' / '.join(f"{x/1e8:.2f}" for x in d_[v]) + f" | {'—' if v == 'A' else f'{d_[v + chr(124) + chr(108)+chr(111)+chr(115)+chr(101)]*100:.0f}%'} |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE36_sample.md' if SAMPLE else 'STAGE36_SIGNAL_DCA.md'), L)
if not SAMPLE:
    json.dump({'judge': JUD, 'perf': PERF, 'roll': RST, 'lose_vs_A': LOSE, 'boot': BS, 'signals': SIG, 'waiting': WAIT, 'tax': TAX}, open(BASE / 'STAGE36_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
