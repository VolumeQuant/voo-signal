# -*- coding: utf-8 -*-
"""26-A. 방어 중 적립 계속 — 방어 중 들어오는 적립금(월 300만 · 2월 말 3,300만)은 그날 QQQ 매수, 보유분은 룰대로 현금 -> STAGE26A_DCA_IN_DEFENSE.md / stage26a_result.json
사용: py -3.11 -B stage26a_dca_in_defense.py [--sample]"""
from s25_lib import *

STAR = {D(2000, 4, 4), D(2007, 10, 24), D(2011, 6, 21), D(2015, 8, 12), D(2020, 3, 3), D(2022, 3, 3), D(2025, 3, 26)}
won = lambda v: f"{v/1e4:+,.0f}만"
eok = lambda v: f"{v/1e8:.2f}억"

# ---------------------------------------------------------------- 1. 롤링 · 3. 경로 MDD
ROLL, PATHMDD, WORSTWIN = {}, {}, {}
for pk, start in PERIODS:
    i0 = pidx(start)
    ds, adj = DS[i0:], ADJ[i0:]
    exp = EXP_CUR[i0:]
    pos = [exp[0]] + exp[:-1]
    eq, _ = simulate(ds, adj, exp, 0.0)
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ROLL[pk] = {}
    for N in (7, 20):
        w = win_ends(ds, N)
        w = [x for x in w if bisect_right(me, x[1]) > bisect_right(me, x[0])]
        c = dca_roll(ds, eq, w, me, cm)
        a = dca_roll_A(ds, adj, eq, pos, w, me, cm)
        if not c:
            ROLL[pk][N] = None
            continue
        kc, ka = min(range(len(c)), key=lambda k: c[k]), min(range(len(a)), key=lambda k: a[k])
        ROLL[pk][N] = {'n': len(c), 'cur': stats4(c), 'A': stats4(a), 'lose': sum(1 for x, y in zip(a, c) if x < y) / len(c),
                       'diff': stats4([x - y for x, y in zip(a, c)]),
                       'cur_worst_win': (str(ds[w[kc][0]]), str(ds[w[kc][1]])), 'A_worst_win': (str(ds[w[ka][0]]), str(ds[w[ka][1]])), 'cur_at_A_worst': c[ka]}
    n = len(ds)
    Vc, PR = acc_path(ds, adj, pos, cm, 0, n - 1, False)
    Va, _ = acc_path(ds, adj, pos, cm, 0, n - 1, True)
    mc, ma = flow_mdd(ds, Vc, PR, 0), flow_mdd(ds, Va, PR, 0)
    PATHMDD[pk] = {'cur': mc, 'A': ma, 'final_cur': Vc[-1], 'final_A': Va[-1], 'prin': PR[-1]}
    if pk == PKEYS[0]:
        V99c, V99a, PR99 = Vc, Va, PR
print('롤링 · 경로 완료', elapsed())
for pk in PKEYS:
    r = ROLL[pk][7]
    print(f"  {pk} 7년: 현행 {r['cur'][0]:.3f}/{r['cur'][1]:.3f}/{r['cur'][2]:.3f} · A {r['A'][0]:.3f}/{r['A'][1]:.3f}/{r['A'][2]:.3f} · MDD {PATHMDD[pk]['cur'][0]*100:.1f}% vs {PATHMDD[pk]['A'][0]*100:.1f}%")

# ---------------------------------------------------------------- 2. 사건별
ME_ALL = month_ends(DS)
CM_ALL = contrib_map(DS, ME_ALL)
EVT = []
for a, b in EPIS:
    x = b + 1 if b + 1 < N_ALL else None               # 복귀 체결일
    ms = [m for m in ME_ALL if a + 1 <= m <= min(b, N_ALL - 1)]
    tot = sum(CM_ALL[m] for m in ms)
    r = {'sig0': DS[a], 'sell': DS[a + 1], 'ret': DS[x] if x else None, 'days': (x if x else N_ALL - 1) - (a + 1), 'n': len(ms), 'tot': tot, 'star': DS[a] in STAR}
    if x and tot:
        v = sum(CM_ALL[m] * ADJ[x] / ADJ[m] for m in ms)
        r['pl_ret'], r['pl_ret_w'] = v / tot - 1, v - tot
        r['port_cur_ret'] = V99c[x]                     # 1999-04 부터 적립한 현행 포트 평가액(복귀 체결일)
        r['pp'] = (v - tot) / V99c[x]
        y = x + 252
        if y < N_ALL:
            va, vc = sum(CM_ALL[m] * ADJ[y] / ADJ[m] for m in ms), tot * ADJ[y] / ADJ[x]
            r['pl12_A'], r['pl12_cur'], r['d12_w'] = va / tot - 1, vc / tot - 1, va - vc
    EVT.append(r)

# ---------------------------------------------------------------- 4. 부트스트랩 (적립 7년 롤링, 경로마다 최악 · 중앙)
NB = 5 if SAMPLE else N_BOOT
BW = win_ends(BDATES, 7, K0, K1)
BW = [x for x in BW if bisect_right(BME, x[1]) > bisect_right(BME, x[0])]
BROWS = []
t0 = time.time()
for pi_, js in enumerate(blocks()[SYM][:NB]):
    adj, close, hy, vix = build_path_x(js)
    dfn = path_signals(close, hy)
    exp = [0.0 if d else 1.0 for d in dfn]
    pos = [exp[0]] + exp[:-1]
    eq, _ = simulate(BDATES[:len(adj)], adj, exp)
    c = dca_roll(BDATES, eq, BW, BME, BCM)
    a = dca_roll_A(BDATES[:len(adj)], adj, eq, pos, BW, BME, BCM)
    BROWS.append((min(c), q(c, .5), min(a), q(a, .5), q(c, .1), q(a, .1), sum(1 for x, y in zip(a, c) if x < y) / len(c)))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {'n': NB, 'worse_worst': sum(1 for r in BROWS if r[2] < r[0]) / NB, 'worse_med': sum(1 for r in BROWS if r[3] < r[1]) / NB, 'worse_p10': sum(1 for r in BROWS if r[5] < r[4]) / NB,
      'cur_worst': stats4([r[0] for r in BROWS]), 'A_worst': stats4([r[2] for r in BROWS]), 'cur_med': stats4([r[1] for r in BROWS]), 'A_med': stats4([r[3] for r in BROWS]),
      'dworst': stats4([r[2] - r[0] for r in BROWS]), 'dmed': stats4([r[3] - r[1] for r in BROWS]), 'win_lose_med': q([r[6] for r in BROWS], .5)}
print('부트스트랩 완료', elapsed(), f"A 최악 < 현행 최악 {BS['worse_worst']*100:.1f}%")

# ---------------------------------------------------------------- 5. 세후 7년 (20단계 B 모형 · 23c QQQM 판 그대로 + A안)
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


def sim_overseas(dates, adj, held, i, k, cdict, trade_idx, may_end, plan_a):
    """23c sim_overseas + A안(방어 중 적립금 즉시 매수 → VA · BA, 복귀 때 본체와 합침). -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(trade_idx) | set(may_end) | {k})
    V = C = B = VA = BA = prin = paid = 0.0
    tp, hold, gains = i, held[i] == 1, {}
    for t in ev:
        if t > tp:
            g = adj[t] / adj[tp]
            if hold and V > 0:
                V *= g
            if VA > 0:
                VA *= g
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0:
                y = dates[t].year
                gains[y] = gains.get(y, 0.0) + (V - B)
                C += V
                V = B = 0.0
                hold = False
            else:
                V, B = C + VA, C + BA
                C = VA = BA = 0.0
                hold = True
        a = cdict.get(t, 0.0)
        if a:
            if hold:
                V += a; B += a
            elif plan_a:
                VA += a; BA += a
            else:
                C += a
            prin += a
        if t in may_end:
            g = gains.pop(dates[t].year - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                if C >= T:
                    C -= T
                else:
                    rem, C = T - C, 0.0
                    if V > 0:
                        B *= max(0.0, 1 - rem / V)
                        V = max(0.0, V - rem)
                    elif VA > 0:
                        BA *= max(0.0, 1 - rem / VA)
                        VA = max(0.0, VA - rem)
    total = V + C + VA
    gl = dict(gains)
    y = dates[k].year
    if hold:
        gl[y] = gl.get(y, 0.0) + (V - B)
    if VA > 0:
        gl[y] = gl.get(y, 0.0) + (VA - BA)
    owed = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gl.values())
    return total - owed, paid + owed, prin


def sim_isa(dates, p1, held, i, k, cdict, change_idx, plan_a):
    """ISA 1배(국내 1배 ETF ≈ QQQ×환율). 계좌 안 매매 비과세. 7년 말 순이익 − 비과세 → 9.9%. -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(change_idx) | {k})
    V = C = VA = prin = 0.0
    tp, m = i, held[i]
    for t in ev:
        if t > tp:
            g = p1[t] / p1[tp]
            if m > 0 and V > 0:
                V *= g
            if VA > 0:
                VA *= g
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0:
                C += V; V = 0.0
            else:
                V = C + VA; C = VA = 0.0
            m = held[t]
        a = cdict.get(t, 0.0)
        if a:
            if m > 0:
                V += a
            elif plan_a:
                VA += a
            else:
                C += a
            prin += a
    total = V + C + VA
    tx = isa_tax(total - prin)
    return total - tx, tx, prin


fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD = A_['QLD'].dates
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
qpos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
QQQ_KRW = [A_['QQQ'].adj[qpos[d]] * f for d, f in zip(QD, FXC)]
QIDX = {d: i for i, d in enumerate(QD)}
MS = ma_states(*sig['^NDX'])
HS_ = hy_states(hd, hv)


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


TAX = {}
for pk, start in TAX_PERIODS:
    i0 = QIDX[next(d for d in QD if d >= start)]
    dates, P1 = QD[i0:], QQQ_KRW[i0:]
    n = len(dates)
    ma_def = ffill_lookup({d: v[1] for d, v in MS.items()}, dates, False)
    hy_def = ffill_lookup({d: v[1] for d, v in HS_.items()}, dates, False)
    exp01 = [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]
    held = [exp01[0]] + exp01[:-1]
    trade_idx = [t for t in range(1, n) if held[t] != held[t - 1]]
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
        tr = trade_idx[bisect_right(trade_idx, i):bisect_right(trade_idx, k)]
        me_ = [m for m in may_end if i < m <= k]
        isa_c, ov_c = split_isa(dates, sorted(cd.items()), ISA_YEAR, ISA_CAP)
        r = {'start': dates[i], 'end': dates[k], 'prin': sum(cd.values())}
        for key, pa in (('B', False), ('A', True)):
            ov = sim_overseas(dates, P1, held, i, k, ov_c, tr, me_, pa) if ov_c else (0.0, 0.0, 0.0)
            ia = sim_isa(dates, P1, held, i, k, isa_c, tr, pa)
            r[key], r[key + 'tax'] = ia[0] + ov[0], ia[1] + ov[1]
        W.append(r)
    nwin = len(W)
    pb, pa_ = pick(W, 'B'), pick(W, 'A')
    dd = sorted(r['A'] - r['B'] for r in W)
    TAX[pk] = {'nwin': nwin, 'B': {k: (v['B'], v['B'] / v['prin'], str(v['start'])) for k, v in pb.items()}, 'A': {k: (v['A'], v['A'] / v['prin'], str(v['start'])) for k, v in pa_.items()},
               'same': (dd[0], dd[round((nwin - 1) * 0.1)], dd[nwin // 2], dd[-1]), 'neg': sum(1 for x in dd if x < 0) / nwin,
               'tax_med': (sorted(r['Btax'] for r in W)[nwin // 2], sorted(r['Atax'] for r in W)[nwin // 2])}
    print(f"  세후 {pk}: 기준 최악/중앙 {eok(pb['최악']['B'])}/{eok(pb['중앙값']['B'])} · A {eok(pa_['최악']['A'])}/{eok(pa_['중앙값']['A'])} · 못한 창 {TAX[pk]['neg']*100:.0f}%")
print('세후 완료', elapsed())

# ---------------------------------------------------------------- 판정
J = {'p1': {pk: ROLL[pk][7]['A'][0] >= ROLL[pk][7]['cur'][0] for pk in PKEYS}, 'p2': {pk: ROLL[pk][7]['A'][1] >= ROLL[pk][7]['cur'][1] for pk in PKEYS},
     'p3': {pk: ROLL[pk][7]['A'][2] > ROLL[pk][7]['cur'][2] for pk in PKEYS}, 'p4': {p: BS['worse_worst'] <= p for p in PS},
     'p5': {pk: PATHMDD[pk]['A'][0] >= PATHMDD[pk]['cur'][0] * 1.1 for pk in PKEYS}}
FAILS = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('⑤', 'p5')) if not all(J[k].values())] + ([] if J['p4'][0.30] else ['④'])
FAILS = sorted(FAILS, key='①②③④⑤'.index)
VERDICT = '후보' if not FAILS else '기각'
print('판정', VERDICT, FAILS)

# ---------------------------------------------------------------- 보고서
L = ['# 26-A. 방어 중 적립 계속 — 크기를 제한한 공포 매수("얼마나")', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY, 신호 ^NDX) · 자산 QQQ 수정종가 · 구간 1999-04-01~ / 2006-06-21~ / 2011-09-01~ · 비용 0 · 현금 이자 0 · **룰 변경 없음(보고만)**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '현행: 방어 중 적립금은 현금에 쌓고 룰 복귀 때 보유분과 함께 일괄 매수. **A안: 방어 중에도 적립금은 들어오는 날 종가에 QQQ 매수(1배), 보유분은 룰대로 현금. 룰 복귀 때 보유 현금만 매수. 방어 중 산 몫엔 그 방어 기간의 매도 신호를 적용하지 않음.**', '',
     '## 제가 정한 것', '',
     '1. **적립일** = 매월 마지막 거래일 종가 300만, 2월 마지막 거래일엔 +3,300만(합 3,600만). "방어 중" = 그날 종가 기준 보유분이 현금인 날(매도 체결일 ~ 복귀 체결 전날). 매도 신호일과 체결일 사이에 낀 월말은 아직 보유 중이라 현행과 같음.',
     '2. **A안 적립분의 그 뒤**: 룰 복귀 체결일부터 보유분과 한 덩어리 → 다음 방어 땐 같이 매도(현행과 동일). 즉 차이는 "방어 기간 동안 적립금이 현금이냐 QQQ 냐" 하나.',
     '3. **롤링** = 10단계 방식(매 거래일 시작, 시작 뒤 월말부터 적립, N년 뒤 첫 거래일 평가액 ÷ 원금), 금액 가중(300만 · 3,600만). 7년 · 20년. 구간마다 그 구간 안에서 시작한 창만. 20년 창은 1999~ 구간과 2006~ 구간 일부만 있음(2011~ 없음).',
     '4. **적립 경로 MDD** = 구간 시작일부터 끝까지 한 줄기로 적립했을 때, **평가액 ÷ (직전 최고 평가액 + 그 뒤 넣은 원금) − 1 의 최소**(새로 넣은 돈은 손실이 아니므로 기준선에 더함). 참고로 "원금 대비 최대 손실(평가액 ÷ 누적 원금 − 1 의 최소)" 병기. 판정 ⑤ 는 앞의 것.',
     '5. **부트스트랩** = 22단계 C 경로(252일 블록 · 1,000개 · 같은 seed · QQQ), 경로마다 예열 252일 뒤 27년 안에서 7년 롤링(달력은 합성 날짜, 월말 · 2월 말 규칙 동일) → 경로별 최악 · 중앙. ④ = "A안 최악 < 현행 최악" 경로 비율 ≤ 30%(20/40% 병기).',
     '6. **세후 7년** = 20단계 B 모형의 QQQM 판(23c 기준 시나리오와 같은 코드): ISA 연 4,000만 · 누적 2억 먼저(국내 1배 ≈ QQQ × 환율), 초과분 해외 QQQM(22% · 공제 250만 · 다음 해 5월 말 납부), 7년 말 청산, 실제 환율 경로. 환율 자료가 2003-12~ 이고 모형이 2006-06-21~ 로 만들어져 있어 **1999~ 구간 세후는 없음**. A안에서 방어 중 산 해외 몫은 취득가에 더해 다음 매도 때 과세.',
     '7. **사건표**는 현행 룰 QQQ 의 방어 20건 전부(★ = 지시문에 적힌 7건). "복귀 후 12개월" = 복귀 체결일 + 252거래일. "전체 포트 기여 %p" = 방어 중 적립분의 복귀일 평가손익 ÷ 1999-04 부터 같은 적립을 해 온 현행 포트의 복귀일 평가액(초기 사건일수록 포트가 작아 %p 가 크게 나옴).', '',
     '판정 기준(사전 등록): ① 적립 7년 최악 ≥ 현행 ② 하위 10% ≥ 현행 ③ 중앙 > 현행 — 세 구간 모두 ④ 부트스트랩 "A안 최악 < 현행 최악" 경로 ≤ 30% ⑤ 적립 경로 MDD ≤ 현행 × 1.1. 전부 충족 → 후보.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 판정', '', '| 기준 | 1999-04~ | 2006-06~ | 2011-09~ | 통과 |', '|---|---|---|---|---|']
for lab, k, f in (('① 7년 최악 ≥ 현행', 'p1', lambda pk: f"{ROLL[pk][7]['A'][0]:.3f} vs {ROLL[pk][7]['cur'][0]:.3f}"), ('② 7년 하위 10% ≥ 현행', 'p2', lambda pk: f"{ROLL[pk][7]['A'][1]:.3f} vs {ROLL[pk][7]['cur'][1]:.3f}"),
                  ('③ 7년 중앙 > 현행', 'p3', lambda pk: f"{ROLL[pk][7]['A'][2]:.3f} vs {ROLL[pk][7]['cur'][2]:.3f}"), ('⑤ 경로 MDD ≤ 현행×1.1', 'p5', lambda pk: f"{pc(PATHMDD[pk]['A'][0])} vs {pc(PATHMDD[pk]['cur'][0])}")):
    L.append(f"| {lab} (A안 vs 현행) | " + ' | '.join(f"{f(pk)} {OX(J[k][pk])}" for pk in PKEYS) + f" | {OX(all(J[k].values()))} |")
L += [f"| ④ 부트스트랩 A안 최악 < 현행 최악 | 경로 {BS['worse_worst']*100:.1f}% (p=20/30/40: " + '/'.join(OX(J['p4'][p]) for p in PS) + f") | | | {OX(J['p4'][0.30])} |", '',
      f"**판정: {VERDICT}**" + (f" — 떨어진 항목 {' '.join(FAILS)}" if FAILS else ''), '']

L += ['## 1. 적립 롤링 7년 · 20년 (평가액 ÷ 원금)', '', '| 구간 | 기간 | 창 수 | 현행 최악 / 10% / 중앙 / 최선 | A안 최악 / 10% / 중앙 / 최선 | 차이(최악 / 10% / 중앙) | A안 < 현행 창 비율 | 같은 창 차이 최소 / 중앙 / 최대 | 최악 창(현행 · A안) |', '|---|---|---|---|---|---|---|---|---|']
for pk in PKEYS:
    for N in (7, 20):
        r = ROLL[pk][N]
        if r is None:
            L.append(f"| {pk} | {N}년 | 0 | 창 없음 | | | | | |")
            continue
        c, a = r['cur'], r['A']
        L.append(f"| {pk} | {N}년 | {r['n']} | {c[0]:.3f} / {c[1]:.3f} / {c[2]:.3f} / {c[3]:.2f} | **{a[0]:.3f}** / {a[1]:.3f} / {a[2]:.3f} / {a[3]:.2f} | {a[0]-c[0]:+.3f} / {a[1]-c[1]:+.3f} / {a[2]-c[2]:+.3f} | {r['lose']*100:.0f}% | {r['diff'][0]:+.3f} / {r['diff'][2]:+.3f} / {r['diff'][3]:+.3f} | {r['cur_worst_win'][0]}~{r['cur_worst_win'][1]} · {r['A_worst_win'][0]}~{r['A_worst_win'][1]} (그 창 현행 {r['cur_at_A_worst']:.3f}) |")
L.append('')

L += ['## 2. 사건별 — 방어 중 적립분의 손익 (★ = 지시문 7건)', '', '| 매도 체결 ~ 복귀 체결 | 방어 일수(거래일) | 방어 중 적립(회 · 총액) | 복귀일 그 몫 손익(% · 원) | 복귀 후 12개월 그 몫 손익: A안 / 현행(복귀일 일괄 매수) | 12개월 뒤 A안 − 현행(원) | 복귀일 전체 포트 기여(%p) |', '|---|---|---|---|---|---|---|']
for r in EVT:
    nm = ('★ ' if r['star'] else '') + f"{r['sell']} ~ {r['ret'] or '진행 중'}"
    if not r['tot']:
        L.append(f"| {nm} | {r['days']} | 0회 | — | — | — | — |")
        continue
    p12 = f"{r['pl12_A']*100:+.1f}% / {r['pl12_cur']*100:+.1f}%" if 'pl12_A' in r else '12개월 미경과'
    d12 = won(r['d12_w']) if 'd12_w' in r else '—'
    L.append(f"| {nm} | {r['days']} | {r['n']}회 · {r['tot']/1e4:,.0f}만 | **{r['pl_ret']*100:+.1f}%** · {won(r['pl_ret_w'])} | {p12} | {d12} | {r['pp']*100:+.1f} |")
tot_ret = sum(r.get('pl_ret_w', 0.0) for r in EVT)
L += ['', f"합계: 방어 20건 중 적립이 낀 {sum(1 for r in EVT if r['tot'])}건, 방어 중 적립 총 {sum(r['tot'] for r in EVT)/1e8:.2f}억, 복귀일 손익 합 {won(tot_ret)} (플러스 {sum(1 for r in EVT if r.get('pl_ret_w', 0) > 0)}건 · 마이너스 {sum(1 for r in EVT if r.get('pl_ret_w', 0) < 0)}건).", '']

L += ['## 3. 적립 경로 MDD (구간 시작부터 한 줄기 적립)', '', '| 구간 | 현행 MDD(날짜) | A안 MDD(날짜) | 현행×1.1 | 참고: 원금 대비 최대 손실 현행 / A안 | 끝 평가액 현행 / A안 (원금) |', '|---|---|---|---|---|---|']
for pk in PKEYS:
    p = PATHMDD[pk]
    c, a = p['cur'], p['A']
    L.append(f"| {pk} | {pc(c[0])} ({c[1]}) | **{pc(a[0])}** ({a[1]}) | {pc(c[0]*1.1)} | {pc(c[2])} ({c[3]}) / {pc(a[2])} ({a[3]}) | {eok(p['final_cur'])} / {eok(p['final_A'])} ({eok(p['prin'])}) |")
L.append('')

L += [f"## 4. 부트스트랩 (22단계 C 경로 · {NB}개 · 경로마다 7년 롤링)", '', '| 항목 | 현행 | A안 | A안 − 현행(같은 경로) |', '|---|---|---|---|',
      f"| 경로별 7년 최악: 최소 / 하위 10% / 중앙 / 최대 | {' / '.join(f'{x:.3f}' for x in BS['cur_worst'])} | {' / '.join(f'{x:.3f}' for x in BS['A_worst'])} | {' / '.join(f'{x:+.3f}' for x in BS['dworst'])} |",
      f"| 경로별 7년 중앙: 최소 / 하위 10% / 중앙 / 최대 | {' / '.join(f'{x:.3f}' for x in BS['cur_med'])} | {' / '.join(f'{x:.3f}' for x in BS['A_med'])} | {' / '.join(f'{x:+.3f}' for x in BS['dmed'])} |", '',
      f"- **A안 최악 < 현행 최악인 경로: {BS['worse_worst']*100:.1f}%** · A안 하위 10% < 현행: {BS['worse_p10']*100:.1f}% · A안 중앙 < 현행 중앙: {BS['worse_med']*100:.1f}% · 한 경로 안에서 A안이 지는 창 비율(중앙): {BS['win_lose_med']*100:.0f}%", '']

L += ['## 5. 세후 7년 (20단계 엔진 · ISA 4,000만/년 → 해외 QQQM · 원화 · 청산 가정)', '', '| 구간 | 창 수 | 현행 최악 / 하위 10% / 중앙 / 최선 (억 · 배율) | A안 최악 / 하위 10% / 중앙 / 최선 | 같은 창 A안 − 현행: 최소 / 하위 10% / 중앙 / 최대 (억) | A안이 못한 창 | 세금 중앙 현행 / A안 (억) |', '|---|---|---|---|---|---|---|',
      '| 1999-04~ | — | 환율 · 모형 자료 없음 | | | | |']
for pk, _ in TAX_PERIODS:
    t = TAX[pk]
    cell = lambda key: ' / '.join(f"{t[key][k][0]/1e8:.2f} ({t[key][k][1]:.2f}배)" for k in ('최악', '하위 10%', '중앙값', '최선'))
    L.append(f"| {pk} | {t['nwin']} | {cell('B')} | {cell('A')} | {' / '.join(f'{x/1e8:+.2f}' for x in t['same'])} | {t['neg']*100:.0f}% | {t['tax_med'][0]/1e8:.2f} / {t['tax_med'][1]/1e8:.2f} |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE26A_sample.md' if SAMPLE else 'STAGE26A_DCA_IN_DEFENSE.md'), L)
if not SAMPLE:
    json.dump({'stage': '26-A', 'verdict': VERDICT, 'fails': FAILS, 'judge': J, 'roll': ROLL, 'path_mdd': PATHMDD, 'events': EVT, 'boot': BS, 'tax': TAX}, open(BASE / 'stage26a_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
