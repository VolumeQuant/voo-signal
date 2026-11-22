# -*- coding: utf-8 -*-
"""26-B. 공포 극단 1회 레버리지 — 방어 중 RSI14 < 30 AND VIX ≥ 35 첫날 → 다음 날 보유 현금의 X% 를 2배(변형 3배) 환산 매수, 한 방어 1회, 룰 복귀 시 QQQ -> STAGE26B_FEAR_SIZED.md / stage26b_result.json
26-A 와 독립 가설(2026-11-11 사용자 지시로 "A 가 후보일 때만" 조건 삭제). 사용: py -3.11 -B stage26b_fear_sized.py [--sample]"""
from s25_lib import *

XS, MULTS, VT = [10, 20, 30], [2, 3], 35
TRIG = [(r is not None and v is not None and r < 30 and v >= VT) for r, v in zip(RSI, VIX)]
eok = lambda v: f"{v/1e8:.2f}억"
fp = lambda v: f"{v*100:+.1f}%"
NAME = lambda x, m: f"X={x}% · {m}배"
COMBOS = [(x, m) for m in MULTS for x in XS]


def codes(dfn, trig):
    """tgt[t] ∈ {0 현금, 1 QQQ, 2 현금 + 레버리지 몫}. -> (tgt, [(발동 신호일, 복귀 신호일|None)])"""
    tgt, ev, fired = [], [], False
    for t, d in enumerate(dfn):
        if not d:
            if fired and ev and ev[-1][1] is None:
                ev[-1] = (ev[-1][0], t)
            fired = False
            tgt.append(1)
        elif fired:
            tgt.append(2)
        elif t >= 1 and tgt[t - 1] == 0 and trig[t]:
            fired = True
            ev.append((t, None))
            tgt.append(2)
        else:
            tgt.append(0)
    return tgt, ev


def sim_b(adj, close, tgt, x, mult, cost=0.0):
    """체결 = 신호 다음 날 종가. 발동 체결일에 현금의 x 를 mult 배 환산(지수 일간 × mult, 비용 · 금리 0)으로, 나머지는 현금. 복귀 체결일에 전부 QQQ.
    비용 한쪽 cost/2: 현금→레버리지 1쪽 · 레버리지→QQQ 2쪽 · 현금↔QQQ 1쪽."""
    held = tgt[0]
    Q, C, Lv = (1.0, 0.0, 0.0) if held == 1 else (0.0, 1.0, 0.0)
    eq = [1.0]
    for k in range(1, len(adj)):
        if Q:
            Q *= adj[k] / adj[k - 1]
        if Lv:
            Lv *= max(0.0, 1 + mult * (close[k] / close[k - 1] - 1))
        new = tgt[k - 1]
        if new != held:
            if new == 0:
                C, Q = Q * (1 - cost / 2), 0.0
            elif new == 2:
                Lv, C = x * C * (1 - cost / 2), (1 - x) * C
            else:
                Q, C, Lv = C * (1 - cost / 2) + Lv * (1 - cost), 0.0, 0.0
            held = new
        eq.append(Q + C + Lv)
    return eq


def acc_path_b(ds, adj, close, held, cm, x, mult):
    """한 줄기 적립 경로(일별 · 비용 0). 방어 중 적립금은 현금(레버리지 대상 제외), 발동 때 보유 현금(적립분 제외)의 x 만 레버리지."""
    M = Ch = Cc = Lv = prin = 0.0
    V, PR = [0.0], [0.0]
    for t in range(1, len(ds)):
        if M:
            M *= adj[t] / adj[t - 1]
        if Lv:
            Lv *= max(0.0, 1 + mult * (close[t] / close[t - 1] - 1))
        if held[t] != held[t - 1]:
            if held[t] == 0:
                Ch, M = M, 0.0
            elif held[t] == 2:
                Lv = x * Ch
                Ch -= Lv
            else:
                M, Ch, Cc, Lv = Ch + Cc + Lv, 0.0, 0.0, 0.0
        a = cm.get(t, 0.0)
        if a:
            if held[t] == 1:
                M += a
            else:
                Cc += a
            prin += a
        V.append(M + Ch + Cc + Lv); PR.append(prin)
    return V, PR


# ---------------------------------------------------------------- 사건표 (전 기간)
TGT_ALL, EV_ALL = codes(DEF, TRIG)
EVT = []
for t, rb in EV_ALL:
    ent = t + 1
    x_ = N_ALL - 1 if rb is None else min(rb + 1, N_ALL - 1)
    p2, d2 = lev_path(CLOSE, ent, x_, 2)
    p3, d3 = lev_path(CLOSE, ent, x_, 3)
    a = next(a for a, b in EPIS if a < t < b)
    EVT.append({'date': DS[t], 'ent': DS[ent], 'rsi': RSI[t], 'vix': VIX[t], 'hy': HYV[t], 'sell': DS[a + 1], 'ret': DS[x_], 'open': rb is None, 'ndx': CLOSE[x_] / CLOSE[ent] - 1, 'pl2': p2, 'dd2': d2, 'pl3': p3, 'dd3': d3})
N_EV = len(EVT)
N_LATE = sum(1 for e in EVT if e['date'] >= D(2011, 1, 1))
N_EARLY = N_EV - N_LATE
print(f"발동 {N_EV}건 (2011~ {N_LATE} · 1999~2010 {N_EARLY})", elapsed())

# ---------------------------------------------------------------- 성적 · 적립 · 경로 MDD (구간마다 새로 시작)
CUR, RES = {}, {c: {} for c in COMBOS}
for pk, start in PERIODS:
    i0 = pidx(start)
    ds, adj, close = DS[i0:], ADJ[i0:], CLOSE[i0:]
    n = len(ds)
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    w7, w20 = win_ends(ds, 7), win_ends(ds, 20)
    ones = [1.0] * n
    tgt, ev = codes(DEF[i0:], TRIG[i0:])
    held = [tgt[0]] + tgt[:-1]
    pos1 = [1 if h == 1 else 0 for h in held]
    tgt0 = [0 if d else 1 for d in DEF[i0:]]
    held0 = [tgt0[0]] + tgt0[:-1]
    e0, e1 = sim_b(adj, close, tgt0, 0.0, 2), sim_b(adj, close, tgt0, 0.0, 2, COST)
    Vc, PR = acc_path_b(ds, adj, close, held0, cm, 0.0, 2)
    d20 = dca_roll(ds, e0, w20, me, cm)
    CUR[pk] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'd7': stats4(dca_roll(ds, e0, w7, me, cm)), 'd20': stats4(d20), 'n20': len(d20), 'mdd': flow_mdd(ds, Vc, PR, 0), 'final': Vc[-1]}
    for x, m in COMBOS:
        b0, b1 = sim_b(adj, close, tgt, x / 100, m), sim_b(adj, close, tgt, x / 100, m, COST)
        Vb, _ = acc_path_b(ds, adj, close, held, cm, x / 100, m)
        d7 = dca_roll_A(ds, ones, b0, pos1, w7, me, cm)
        d20 = dca_roll_A(ds, ones, b0, pos1, w20, me, cm)
        RES[(x, m)][pk] = {'m0': strip(metrics(ds, b0)), 'm1': strip(metrics(ds, b1)), 'd7': stats4(d7), 'd20': stats4(d20), 'n20': len(d20), 'mdd': flow_mdd(ds, Vb, PR, 0), 'final': Vb[-1], 'nev': len(ev)}
    # 검증: x=0 이면 현행과 같아야 함
    chk = dca_roll_A(ds, ones, e0, [1 if h == 1 else 0 for h in held0], w7, me, cm)
    assert abs(min(chk) - CUR[pk]['d7'][0]) < 1e-9
print('성적 완료', elapsed())
for c in COMBOS:
    print(f"  {NAME(*c)}: " + ' | '.join(f"{pk} {RES[c][pk]['m0']['cagr']*100:.2f}/{RES[c][pk]['m0']['mdd']*100:.1f}/{RES[c][pk]['m0']['calmar']:.3f} d7 {RES[c][pk]['d7'][0]:.3f}" for pk in PKEYS))
print('  현행: ' + ' | '.join(f"{pk} {CUR[pk]['m0']['cagr']*100:.2f}/{CUR[pk]['m0']['mdd']*100:.1f}/{CUR[pk]['m0']['calmar']:.3f} d7 {CUR[pk]['d7'][0]:.3f}" for pk in PKEYS))

# ---------------------------------------------------------------- 부트스트랩
NB = 5 if SAMPLE else N_BOOT
BW = win_ends(BDATES, 7, K0, K1)
BW = [w for w in BW if bisect_right(BME, w[1]) > bisect_right(BME, w[0])]
BR = {c: [] for c in COMBOS}
NEVB = []
t0 = time.time()
for pi_, js in enumerate(blocks()[SYM][:NB]):
    adj, close, hy, vix = build_path_x(js)
    n = len(adj)
    dfn = path_signals(close, hy)
    rsi = rsi_wilder(close)
    trig = [(r is not None and r < 30 and v >= VT) for r, v in zip(rsi, vix)]
    tgt, ev = codes(dfn, trig)
    held = [tgt[0]] + tgt[:-1]
    pos1 = [1 if h == 1 else 0 for h in held]
    e0 = sim_b(adj, close, [0 if d else 1 for d in dfn], 0.0, 2)
    c7 = dca_roll(BDATES, e0, BW, BME, BCM)
    mc = path_cal(e0)
    cw, cmed = min(c7), q(c7, .5)
    NEVB.append(sum(1 for a, _ in ev if K0 <= a < K1))
    ones = [1.0] * n
    for x, m in COMBOS:
        b0 = sim_b(adj, close, tgt, x / 100, m)
        d7 = dca_roll_A(BDATES[:n], ones, b0, pos1, BW, BME, BCM)
        mb = path_cal(b0)
        BR[(x, m)].append((min(d7) - cw, q(d7, .5) - cmed, mb['calmar'] - mc['calmar'], mb['mdd'], mc['mdd']))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {}
for c in COMBOS:
    r = BR[c]
    BS[c] = {'worse_worst': sum(1 for a in r if a[0] < 0) / NB, 'same_worst': sum(1 for a in r if a[0] == 0) / NB, 'worse_med': sum(1 for a in r if a[1] < 0) / NB, 'cal_lose': sum(1 for a in r if a[2] < 0) / NB,
             'dworst': stats4([a[0] for a in r]), 'dmed': stats4([a[1] for a in r]), 'mdd_med': q([a[3] for a in r], .5), 'mdd_p10': q([a[3] for a in r], .1), 'mdd_worst': min(a[3] for a in r)}
BCUR_MDD = (q([a[4] for a in BR[COMBOS[0]]], .5), q([a[4] for a in BR[COMBOS[0]]], .1), min(a[4] for a in BR[COMBOS[0]]))
print('부트스트랩 완료', elapsed(), ' · '.join(f"{NAME(*c)} {BS[c]['worse_worst']*100:.1f}%" for c in COMBOS))

# ---------------------------------------------------------------- 세후 7년 (2배만 · 20단계 B 모형 QQQM 판)
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
TAX_PERIODS = [('2006-06~', D(2006, 6, 21)), ('2011-09~', D(2011, 9, 1))]


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def split_isa(dates, contribs, year_cap, cum_cap):
    isa, ovs, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = dates[t].year
        room = max(0.0, min(a, year_cap - used.get(y, 0.0), cum_cap - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room
            used[y] = used.get(y, 0.0) + room
            cum += room
        if a - room > 0:
            ovs[t] = ovs.get(t, 0.0) + (a - room)
    return isa, ovs


def sim_acct(dates, P1, P2, hb, i, k, cdict, chg, may_end, x, taxed):
    """한 계좌. hb[t] ∈ {0,1,2} = t 종가 뒤 상태. taxed=True 해외(매도 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말), False ISA(7년 말 9.9%). -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(chg) | (set(may_end) if taxed else set()) | {k})
    V = B = Ch = Cc = Lv = LB = prin = paid = 0.0
    tp, code, gains = i, hb[i], {}
    for t in ev:
        if t > tp:
            if code == 1 and V > 0:
                V *= P1[t] / P1[tp]
            if Lv > 0:
                Lv *= P2[t] / P2[tp]
        tp = t
        if hb[t] != hb[t - 1]:
            new, y = hb[t], dates[t].year
            if new == 0:
                gains[y] = gains.get(y, 0.0) + (V - B)
                Ch += V
                V = B = 0.0
            elif new == 2:
                Lv = LB = x * Ch
                Ch -= Lv
            else:
                if LB > 0:
                    gains[y] = gains.get(y, 0.0) + (Lv - LB)
                V = B = Ch + Cc + Lv
                Ch = Cc = Lv = LB = 0.0
            code = new
        a = cdict.get(t, 0.0)
        if a:
            if code == 1:
                V += a; B += a
            else:
                Cc += a
            prin += a
        if taxed and t in may_end:
            g = gains.pop(dates[t].year - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                for nm in ('Cc', 'Ch'):
                    if T <= 0:
                        break
                    if nm == 'Cc':
                        u = min(Cc, T); Cc -= u
                    else:
                        u = min(Ch, T); Ch -= u
                    T -= u
                if T > 0 and V > 0:
                    B *= max(0.0, 1 - T / V); V = max(0.0, V - T); T = 0.0
                if T > 0 and Lv > 0:
                    LB *= max(0.0, 1 - T / Lv); Lv = max(0.0, Lv - T)
    total = V + Ch + Cc + Lv
    if not taxed:
        tx = isa_tax(total - prin)
        return total - tx, tx, prin
    gl = dict(gains)
    y = dates[k].year
    if code == 1:
        gl[y] = gl.get(y, 0.0) + (V - B)
    if Lv > 0 or LB > 0:
        gl[y] = gl.get(y, 0.0) + (Lv - LB)
    owed = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gl.values())
    return total - owed, paid + owed, prin


fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD, QADJ = A_['QLD'].dates, A_['QLD'].adj
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
ndx = ffill_lookup(dict(zip(A_['^NDX'].dates, A_['^NDX'].close)), QD, None)
qpos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
QQQ_KRW = [A_['QQQ'].adj[qpos[d]] * f for d, f in zip(QD, FXC)]
QLD_KRW = [a * f for a, f in zip(QADJ, FXC)]
ISA2 = [1.0]
for i in range(1, len(QD)):
    rn = ndx[i] / ndx[i - 1] - 1
    rnk = ndx[i] * FXC[i] / (ndx[i - 1] * FXC[i - 1]) - 1
    ISA2.append(ISA2[-1] * (1 + 2 * rnk + (QADJ[i] / QADJ[i - 1] - 1 - 2 * rn)))
QIDX = {d: i for i, d in enumerate(QD)}
DPOS = {d: i for i, d in enumerate(DS)}


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


TAX = {}
for pk, start in TAX_PERIODS:
    i0 = QIDX[next(d for d in QD if d >= start)]
    dates, P1, P2I, P2O = QD[i0:], QQQ_KRW[i0:], ISA2[i0:], QLD_KRW[i0:]
    n = len(dates)
    j0 = DPOS[dates[0]]
    assert DS[j0:j0 + n] == dates
    tgt, _ = codes(DEF[j0:], TRIG[j0:])
    hb = [tgt[0]] + tgt[:-1]
    hb0 = [1 if h == 1 else 0 for h in hb]
    chg = [t for t in range(1, n) if hb[t] != hb[t - 1]]
    chg0 = [t for t in range(1, n) if hb0[t] != hb0[t - 1]]
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    feb_end = [i for i in month_end if dates[i].month == 2]
    may_end = set(i for i in month_end if dates[i].month == 5)
    W, j = [], 0
    for i in range(0, n, 5 if SAMPLE else 1):
        target = add_years(dates[i], 7)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        k = j
        cd = {}
        for m in month_end[bisect_right(month_end, i):bisect_right(month_end, k)]:
            cd[m] = cd.get(m, 0.0) + MONTHLY
        for m in feb_end[bisect_right(feb_end, i):bisect_right(feb_end, k)]:
            cd[m] = cd.get(m, 0.0) + FEB
        me_ = [m for m in may_end if i < m <= k]
        isa_c, ov_c = split_isa(dates, sorted(cd.items()), ISA_YEAR, ISA_CAP)
        r = {'start': dates[i], 'prin': sum(cd.values())}
        for key, h, ch, x in [('B', hb0, chg0, 0.0)] + [(f'X{x}', hb, chg, x / 100) for x in XS]:
            c_ = ch[bisect_right(ch, i):bisect_right(ch, k)]
            ia = sim_acct(dates, P1, P2I, h, i, k, isa_c, c_, me_, x, False)
            ov = sim_acct(dates, P1, P2O, h, i, k, ov_c, c_, me_, x, True) if ov_c else (0.0, 0.0, 0.0)
            r[key] = ia[0] + ov[0]
        W.append(r)
    nwin = len(W)
    TAX[pk] = {'nwin': nwin, 'B': {k_: (v['B'], str(v['start'])) for k_, v in pick(W, 'B').items()}}
    for x in XS:
        key = f'X{x}'
        dd = sorted(r[key] - r['B'] for r in W)
        TAX[pk][key] = {'pick': {k_: (v[key], str(v['start'])) for k_, v in pick(W, key).items()}, 'same': (dd[0], dd[round((nwin - 1) * 0.1)], dd[nwin // 2], dd[-1]), 'neg': sum(1 for v in dd if v < 0) / nwin}
    print(f"  세후 {pk}: 기준 최악/중앙 {eok(TAX[pk]['B']['최악'][0])}/{eok(TAX[pk]['B']['중앙값'][0])} · X=20 {eok(TAX[pk]['X20']['pick']['최악'][0])}/{eok(TAX[pk]['X20']['pick']['중앙값'][0])} 못한 창 {TAX[pk]['X20']['neg']*100:.0f}%")
print('세후 완료', elapsed())

# ---------------------------------------------------------------- 판정
JUDGE = {}
for c in COMBOS:
    r = RES[c]
    j = {'p1': {pk: r[pk]['d7'][0] >= CUR[pk]['d7'][0] for pk in PKEYS}, 'p2': {pk: r[pk]['d7'][1] >= CUR[pk]['d7'][1] for pk in PKEYS}, 'p3': {pk: r[pk]['d7'][2] > CUR[pk]['d7'][2] for pk in PKEYS},
         'p4': {p: BS[c]['worse_worst'] <= p for p in PS}, 'p5': {pk: r[pk]['mdd'][0] >= CUR[pk]['mdd'][0] * 1.1 for pk in PKEYS},
         'p6': {pk: r[pk]['m0']['calmar'] > CUR[pk]['m0']['calmar'] for pk in PKEYS}, 'p7': N_EARLY >= 2}
    fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('⑤', 'p5'), ('⑥', 'p6')) if not all(j[k].values())] + ([] if j['p4'][0.30] else ['④']) + ([] if j['p7'] else ['⑦'])
    j['fails'] = sorted(fails, key='①②③④⑤⑥⑦'.index)
    j['verdict'] = '후보' if not fails else ('표본 부족 — 기각' if fails == ['⑦'] else '기각')
    JUDGE[c] = j
CANDS = [NAME(*c) for c in COMBOS if JUDGE[c]['verdict'] == '후보']
for c in COMBOS:
    print(f"  {NAME(*c)}: {JUDGE[c]['verdict']} {' '.join(JUDGE[c]['fails'])}")

# ---------------------------------------------------------------- 보고서
L = ['# 26-B. 공포 극단 1회 레버리지 — 현금의 X% 만 2배(변형 3배)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY, 신호 ^NDX) · 자산 QQQ · 구간 1999-04-01~ / 2006-06-21~ / 2011-09-01~ · 체결 신호 다음 거래일 종가 · 비용 0 / 왕복 0.1% · 이자 0 · **룰 변경 없음(보고만)** · 26-A 와 독립 실행(2026-11-11 사용자 지시로 \"A 가 후보일 때만\" 조건 삭제)" + (' · **표본 실행**' if SAMPLE else ''), '',
     '정의: 룰 방어 중 ^NDX RSI14 < 30 AND VIX ≥ 35 인 첫날 → 다음 날 보유 현금(보유분, 적립분 제외)의 X% 를 2배 환산(^NDX 일간 × 2)으로 매수. 한 방어당 1회, X 고정. 룰 복귀 시 그 몫을 QQQ 로 전환. 복귀 전 매도 조건 없음. X ∈ {10, 20, 30}. 변형 3배.', '',
     '## 제가 정한 것', '',
     '1. RSI14 = Wilder(첫 14일 단순평균 초기화). "방어 중" = 매도가 체결돼 보유분이 현금인 날(25단계와 같음). 발동 체결일 종가에 현금의 X% 매수, 나머지 (100−X)% 는 현금 0%.',
     '2. 2배 · 3배 환산 = ^NDX 가격지수 일간수익 × 배수 일 복리, 보수 · 금리 0(**실제 QLD · TQQQ 보다 유리**).',
     '3. 비용 0.1% = 한쪽 0.05%: 현금→레버리지 1쪽, 레버리지→QQQ 2쪽, 현금↔QQQ 1쪽.',
     '4. 적립(월 300만 + 2월 말 3,300만 · 10단계 방식): 방어 중 들어온 적립금은 현행처럼 현금에 두고 룰 복귀 때 일괄 매수 — 레버리지 대상이 아님(지시문 "적립분 제외"). 보유 중 들어온 적립금은 그날 QQQ.',
     '5. 적립 경로 MDD = 26-A 와 같은 정의(평가액 ÷ (직전 최고 평가액 + 그 뒤 넣은 원금) − 1 의 최소), 구간 시작부터 한 줄기.',
     '6. 부트스트랩 = 22단계 C 경로 + VIX(원본 날짜 수준), 경로마다 7년 롤링 최악. ④ = "26-B 최악 < 현행 최악" 경로 비율 ≤ 30%(20/40% 병기). 미발동 경로는 같음(= 낮지 않음)으로 셈. Calmar 지는 비율 · MDD 분포 병기.',
     '7. 세후 7년 = 20단계 B 모형 QQQM 판(2006-06~ · 2011-09~, 1999~ 는 환율 자료 없음). **2배만**: ISA 몫의 2배 = 23c 의 TIGER 2배 경로(c=0), 해외 몫의 2배 = 실제 QLD 수정종가 × 환율. 계좌마다 그 계좌 보유 현금의 X%. 해외는 복귀 때 레버리지 매도 손익을 그해 실현손익에 합산. 3배는 ISA 에 3배 상품이 없어 미측정.',
     '8. 판정 ①②③⑤⑥ 은 세 구간 모두. ⑥ Calmar 는 비용 0(0.1% 병기). 지시문 기준에 고원 항목은 없어 X 축 모양은 참고로만.', '',
     '기준(사전 등록): ① 적립 7년 최악 ≥ 현행 ② 하위 10% ≥ 현행 ③ 중앙 > 현행(세 구간) ④ 부트스트랩 최악 낮은 경로 ≤ 30% ⑤ 경로 MDD ≤ 현행×1.1 ⑥ Calmar > 현행 ⑦ 1999~2010 발동 ≥ 2건. 전부 충족 → 후보.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 판정', '', '| 룰 | ① 최악 1999 / 2006 / 2011 | ② 하위 10% | ③ 중앙 | ④ 부트 최악 낮은 경로 (p=20/30/40) | ⑤ 경로 MDD | ⑥ Calmar | ⑦ 1999~2010 발동 | 판정 | 떨어진 항목 |', '|---|---|---|---|---|---|---|---|---|---|']
for c in COMBOS:
    j = JUDGE[c]
    cell = lambda k: ' / '.join(OX(j[k][pk]) for pk in PKEYS)
    L.append(f"| {NAME(*c)} | {cell('p1')} | {cell('p2')} | {cell('p3')} | {BS[c]['worse_worst']*100:.1f}% ({'/'.join(OX(j['p4'][p]) for p in PS)}) | {cell('p5')} | {cell('p6')} | {N_EARLY}건 {OX(j['p7'])} | **{j['verdict']}** | {' '.join(j['fails'])} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else ''), '',
      f"## 1. 발동 사건표 — 사건 수: 전 기간 {N_EV}건 / 2011~ {N_LATE}건 / 1999~2010 {N_EARLY}건", '',
      '그 몫 손익 = 매수 체결일 종가 → 룰 복귀 체결일 종가(비용 0). 전체 기여 = X × 그 몫 손익(방어 중이라 포트 전부 현금 기준).', '',
      '| 발동일(신호) → 매수 | RSI | VIX | HY | 방어(매도 체결) | 복귀 체결 | 그 사이 ^NDX | 2배 몫 손익 / 최대낙폭 | 전체 기여 X=10 / 20 / 30 (2배, %p) | 3배 몫 손익 / 최대낙폭 | 전체 기여 X=10 / 20 / 30 (3배, %p) |', '|---|---|---|---|---|---|---|---|---|---|---|']
for e in EVT:
    L.append(f"| {e['date']} → {e['ent']} | {e['rsi']:.1f} | {e['vix']:.1f} | {e['hy']:.2f} | {e['sell']} | {e['ret']}{' (진행 중)' if e['open'] else ''} | {fp(e['ndx'])} | **{fp(e['pl2'])}** / {fp(e['dd2'])} | {e['pl2']*10:+.1f} / **{e['pl2']*20:+.1f}** / {e['pl2']*30:+.1f} | **{fp(e['pl3'])}** / {fp(e['dd3'])} | {e['pl3']*10:+.1f} / {e['pl3']*20:+.1f} / {e['pl3']*30:+.1f} |")
s2, s3 = sum(e['pl2'] for e in EVT), sum(e['pl3'] for e in EVT)
L += ['', f"단순 합(X=20): 2배 {s2*20:+.1f}%p · 3배 {s3*20:+.1f}%p / {N_EV}건 — 플러스 {sum(1 for e in EVT if e['pl2'] > 0)}건 · 마이너스 {sum(1 for e in EVT if e['pl2'] < 0)}건.", '',
      '## 2. 성적 vs 현행 (구간마다 새로 시작)', '']
for pk in PKEYS:
    L += [f"### {pk}", '', '| 룰 | CAGR / MDD / Calmar | 0.1%: CAGR / MDD / Calmar | 발동 수 | 적립 7년 최악 / 하위 10% / 중앙 / 최선 | 적립 20년 최악 / 중앙 (창 수) | 적립 경로 MDD(날짜) | 끝 평가액 |', '|---|---|---|---|---|---|---|---|']
    for nm, r in [('현행', CUR[pk])] + [(NAME(*c), RES[c][pk]) for c in COMBOS]:
        d20 = f"{r['d20'][0]:.3f} / {r['d20'][2]:.3f} ({r['n20']})" if r['d20'] else '창 없음'
        L.append(f"| {nm} | {pc2(r['m0']['cagr'])} / {pc(r['m0']['mdd'])} / **{r['m0']['calmar']:.3f}** | {pc2(r['m1']['cagr'])} / {pc(r['m1']['mdd'])} / {r['m1']['calmar']:.3f} | {r.get('nev', 0)} | {r['d7'][0]:.3f} / {r['d7'][1]:.3f} / {r['d7'][2]:.3f} / {r['d7'][3]:.2f} | {d20} | {pc(r['mdd'][0])} ({r['mdd'][1]}) | {eok(r['final'])} |")
    L.append('')
L += ['### X 축 모양 (Calmar, 비용 0)', '', '| 배수 | 구간 | 현행(X=0) → X=10 → 20 → 30 | 모양 |', '|---|---|---|---|']
AX = {}
for m in MULTS:
    for pk in PKEYS:
        cal = [CUR[pk]['m0']['calmar']] + [RES[(x, m)][pk]['m0']['calmar'] for x in XS]
        AX[f"{m}배 {pk}"] = (cal, shape(cal))
        L.append(f"| {m}배 | {pk} | " + ' → '.join(f"{v:.3f}" for v in cal) + f" | {shape(cal)} |")
L += ['', f"## 3. 부트스트랩 (22단계 C 경로 · {NB}개 · 27년) — 경로당 발동 평균 {sum(NEVB)/NB:.2f}건 · 발동한 경로 {sum(1 for v in NEVB if v)/NB*100:.0f}%", '',
      '| 룰 | **7년 최악이 현행보다 낮은 경로** | 같은 경로 | 7년 중앙이 낮은 경로 | 7년 최악 차이 최소 / 하위 10% / 중앙 / 최대 | Calmar 낮은 경로 | MDD 중앙 / 하위 10% / 최악 |', '|---|---|---|---|---|---|---|',
      f"| 현행 | — | — | — | — | — | {pc(BCUR_MDD[0])} / {pc(BCUR_MDD[1])} / {pc(BCUR_MDD[2])} |"]
for c in COMBOS:
    b = BS[c]
    L.append(f"| {NAME(*c)} | **{b['worse_worst']*100:.1f}%** | {b['same_worst']*100:.1f}% | {b['worse_med']*100:.1f}% | {' / '.join(f'{v:+.3f}' for v in b['dworst'])} | {b['cal_lose']*100:.1f}% | {pc(b['mdd_med'])} / {pc(b['mdd_p10'])} / {pc(b['mdd_worst'])} |")
L += ['', '## 4. 세후 7년 (20단계 엔진 · ISA 4,000만/년 → 해외 QQQM · 원화 · 2배만)', '', '| 구간 | 룰 | 최악 / 하위 10% / 중앙 / 최선 (억) | 같은 창 − 현행: 최소 / 하위 10% / 중앙 / 최대 (억) | 현행보다 못한 창 |', '|---|---|---|---|---|', '| 1999-04~ | — | 환율 · 모형 자료 없음 | | |']
for pk, _ in TAX_PERIODS:
    t = TAX[pk]
    L.append(f"| {pk} ({t['nwin']}창) | 현행 | " + ' / '.join(f"{t['B'][k_][0]/1e8:.2f}" for k_ in ('최악', '하위 10%', '중앙값', '최선')) + ' | — | — |')
    for x in XS:
        v = t[f'X{x}']
        L.append(f"| {pk} | X={x}% · 2배 | " + ' / '.join(f"{v['pick'][k_][0]/1e8:.2f}" for k_ in ('최악', '하위 10%', '중앙값', '최선')) + f" | {' / '.join(f'{z/1e8:+.2f}' for z in v['same'])} | {v['neg']*100:.0f}% |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE26B_sample.md' if SAMPLE else 'STAGE26B_FEAR_SIZED.md'), L)
if not SAMPLE:
    json.dump({'stage': '26-B', 'cands': CANDS, 'counts': (N_EV, N_LATE, N_EARLY), 'events': EVT, 'current': CUR, 'rules': {NAME(*c): {'x': c[0], 'mult': c[1], 'perf': RES[c], 'judge': JUDGE[c], 'boot': BS[c]} for c in COMBOS}, 'axis_X': AX, 'tax': TAX, 'n_boot': NB},
              open(BASE / 'stage26b_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()} · 후보 {len(CANDS)}")
