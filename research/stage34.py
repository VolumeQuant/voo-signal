# -*- coding: utf-8 -*-
"""34단계. 앙상블 — 같은 룰을 숫자(7개)만 k 배로 N 벌 돌려 자금 N 등분(리밸런싱 없음) -> STAGE34_ENSEMBLE.md · STAGE34_result.json · STAGE34_exposure.csv
1축 N=3 K3={0.7,1,1.3} · 2축(조건부) · 3축(조건부) · 워크포워드(판정 1순위) · 32단계 형식 아픔 비교 · 적립 7년 · 부트스트랩 · 세후 7년 · 실행 가능성 · 채택 기준 ①~⑧.
룰 변경 없음 · 보고만. 사용: py -3.11 -B stage34.py [--sample]"""
import itertools
from s34_lib import *
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY as MONTHLY_, FEB as FEB_

K3 = (0.7, 1.0, 1.3)
WIDTHS = {'K3′ (0.5 · 1 · 1.5)': (0.5, 1.0, 1.5), 'K3 (0.7 · 1 · 1.3)': K3, 'K3″ (0.85 · 1 · 1.15)': (0.85, 1.0, 1.15)}
MAIN = 'QQQ'
PER = [('전 기간', None), ('2011-09~', W2011)]
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
SINGLE = dict(CUR7)


def sub_metrics(ds, eq, start):
    i0 = bisect_left(ds, start) if start else 0
    return strip(metrics(ds[i0:], [v / eq[i0] for v in eq[i0:]]))


def n_trades(exp):
    return sum(1 for a, b in zip(exp, exp[1:]) if a != b)


def config_perf(sym, ks):
    c = cal(sym)
    ps = sleeves(SINGLE, ks)
    e0 = ens_eq([c.eq(p) for p in ps])
    e1 = ens_eq([c.eq(p, COST) for p in ps])
    out = {'ks': ks, 'params': [key7(p) for p in ps], 'trades': sum(n_trades(c.exp(p)) for p in ps), 'eq0': e0}
    for pn, st in PER:
        out[pn] = {'m0': sub_metrics(c.ds, e0, st), 'm1': sub_metrics(c.ds, e1, st)}
    out['sleeves'] = [{'k': k, 'p': key7(p), 'm0': sub_metrics(c.ds, c.eq(p), None), 'trades': n_trades(c.exp(p))} for k, p in zip(ks, ps)]
    return out


# ================================================================ 1축
PERF = {s: {'single': config_perf(s, (1.0,)), 'K3': config_perf(s, K3)} for s in SYMS}
YEARS_ = {s: (cal(s).ds[-1] - cal(s).ds[0]).days / 365.25 for s in SYMS}
d_main = PERF[MAIN]['K3']['전 기간']['m0']['calmar'] - PERF[MAIN]['single']['전 기간']['m0']['calmar']
AX2_RUN = d_main >= -0.03
print(f"1축 {MAIN} K3 − 단일 Calmar {d_main:+.3f} → 2축 {'실행' if AX2_RUN else '미실행'}", elapsed())
AX2, AX3 = {}, {}
if AX2_RUN:
    for nm, ks in WIDTHS.items():
        AX2[nm] = {s: config_perf(s, ks) for s in SYMS}

# ================================================================ 2. 워크포워드 (학습 8년 → 검증 2년, 2년 전진)
GRID_AX = {}
for key, v in CUR7.items():
    if key in DAYS:
        GRID_AX[key] = sorted({max(2, int(round(v * k))) for k in K3})
    else:
        GRID_AX[key] = [round(v * k, 4) for k in K3]
GRID7 = [dict(zip(GRID_AX, vals)) for vals in itertools.product(*GRID_AX.values())]
GRID22 = [dict(CUR7, P=P, S=cf, B=cf, margin=mg) for P in (150, 200, 250) for cf in (10, 15, 20) for mg in (0.75, 1.0, 1.25)]
if SAMPLE:
    GRID7 = GRID7[::97]


def folds(sym):
    ds = cal(sym).ds
    out, a = [], START[sym]
    while True:
        b = add_years(a, 8)
        c_ = min(add_years(b, 2), ds[-1] + dt.timedelta(days=1))
        if (c_ - b).days < 365:
            break
        out.append((a, b, c_))
        a = add_years(a, 2)
    return out


def train_best(sym, grid, fl):
    """조합마다 전 기간 곡선 1번 → 각 창 학습 Calmar(바닥 1%) → 창별 최선. 곡선은 저장하지 않음."""
    c = cal(sym)
    best = [(-9e9, None)] * len(fl)
    for p in grid:
        m = c.ma(p['S'], p['B'], p.get('P', 200))
        h = c.hy(p['win'], p['margin'], p['lag'], p['ne'], p['nx'])
        exp = [0.0 if ((ii >= 0 and m[ii]) or (hi >= 0 and h[hi])) else 1.0 for ii, hi in zip(c.ii, c.hi)]
        eq = simulate(c.ds, c.adj, exp)[0]
        for j, (a, b, _) in enumerate(fl):
            mm, _, _ = win_metrics(c.ds, eq, a, b)
            if mm['calmar_f'] > best[j][0]:
                best[j] = (mm['calmar_f'], p)
    return best


def test_cal(sym, ps, a, b):
    c = cal(sym)
    i0, i1 = bisect_left(c.ds, a), bisect_left(c.ds, b)
    e = ens_eq([c.eq(p) for p in ps], i0)[:i1 - i0]
    m = metrics(c.ds[i0:i1], e)
    return m['cagr'] / max(abs(m['mdd']), 0.01), m, e


WF = {}
for sym in SYMS:
    fl = folds(sym)
    for gname, grid in (('7축 3^7', GRID7), ('22단계 27조합', GRID22)):
        t0 = time.time()
        best = train_best(sym, grid, fl)
        rows = []
        oos = {'single': [], 'ens': [], 'fix1': [], 'fixK3': []}
        for (a, b, c_), (tc, p) in zip(fl, best):
            s1, ms1, e_s1 = test_cal(sym, [p], b, c_)
            se, mse, e_se = test_cal(sym, sleeves(p, K3), b, c_)
            f1, mf1, e_f1 = test_cal(sym, [SINGLE], b, c_)
            fk, mfk, e_fk = test_cal(sym, sleeves(SINGLE, K3), b, c_)
            rows.append({'train': (a, b), 'test': (b, c_), 'sel': key7(p), 'train_c': tc, 'single': s1, 'ens': se, 'fix1': f1, 'fixK3': fk,
                         'single_mdd': ms1['mdd'], 'ens_mdd': mse['mdd'], 'ens_sleeves': [key7(x) for x in sleeves(p, K3)]})
            for k_, e_ in (('single', e_s1), ('ens', e_se), ('fix1', e_f1), ('fixK3', e_fk)):
                oos[k_].extend(e_[i] / e_[i - 1] - 1 for i in range(1, len(e_)))
        oosm = {}
        c = cal(sym)
        i_first = bisect_left(c.ds, fl[0][1])
        dd_ = c.ds[i_first - 1:i_first - 1 + len(oos['single']) + 1]
        for k_, rr in oos.items():
            eqo = [1.0]
            for x in rr:
                eqo.append(eqo[-1] * (1 + x))
            oosm[k_] = strip(metrics(dd_[:len(eqo)], eqo))
        WF[(sym, gname)] = {'rows': rows, 'oos': oosm}
        print(f"  WF {sym} {gname}: {len(grid)}조합 · {len(fl)}창 · {time.time()-t0:.0f}초 · 평균 단일 {sum(r['single'] for r in rows)/len(rows):.3f} 앙상블 {sum(r['ens'] for r in rows)/len(rows):.3f}")

# ================================================================ 3. 아픔 비교 (QQQ · K3)
c = cal(MAIN)
DS, ADJ = c.ds, c.adj
N = len(DS)
PS = sleeves(SINGLE, K3)
EXPS = [c.exp(p) for p in PS]
EQS = [c.eq(p) for p in PS]
EXP1 = c.exp(SINGLE)
EQ1 = c.eq(SINGLE)
ENS = ens_eq(EQS)
HELDS = [[e[0]] + e[:-1] for e in EXPS]                 # t 종가 뒤 보유(체결 반영)
HELD1 = [EXP1[0]] + EXP1[:-1]
VAL = [[eq_[i] / eq_[0] / 3 for i in range(N)] for eq_ in EQS]
WINDOWS = [('2018-08 ~ 2019-06', D(2018, 8, 1), D(2019, 6, 30)), ('2020-02 ~ 2020-08', D(2020, 2, 1), D(2020, 8, 31)), ('2021-12 ~ 2023-03', D(2021, 12, 1), D(2023, 3, 31)), ('2025-02 ~ 2025-07', D(2025, 2, 1), D(2025, 7, 31))]
QRAW = ffill_lookup(dict(zip(A_['QQQ'].dates, A_['QQQ'].close)), DS, None)
EXPO_ROWS = []
for wn, a, b in WINDOWS:
    for i in range(bisect_left(DS, a), bisect_right(DS, b)):
        cnt = sum(h[i] for h in HELDS)
        vw = sum(VAL[j][i] for j in range(3) if HELDS[j][i]) / sum(VAL[j][i] for j in range(3))
        EXPO_ROWS.append({'win': wn, 'date': DS[i], 'single': HELD1[i], 'cnt': cnt, 'vw': vw, 'qqq': QRAW[i], 'sleeves': [h[i] for h in HELDS]})
with open(BASE / 'STAGE34_exposure.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['구간', '날짜(장 마감 뒤 보유)', '단일 노출(%)', '앙상블 보유 벌 수 비율(%)', '앙상블 금액 노출(%)', '벌 0.7', '벌 1.0', '벌 1.3', 'QQQ 종가'])
    for r_ in EXPO_ROWS:
        w.writerow([r_['win'], r_['date'], int(r_['single'] * 100), round(r_['cnt'] / 3 * 100), round(r_['vw'] * 100, 1)] + [int(x) for x in r_['sleeves']] + [f"{r_['qqq']:.2f}"])


def dd_info(eq, a=None, b=None):
    i0 = bisect_left(DS, a) if a else 0
    i1 = bisect_right(DS, b) if b else N
    pk, pkd, m, md, mp = 0.0, None, 0.0, None, None
    for i in range(0, i1):
        if eq[i] > pk:
            pk, pkd = eq[i], DS[i]
        if i >= i0:
            x = eq[i] / pk - 1
            if x < m:
                m, md, mp = x, DS[i], pkd
    return m, mp, md


MDD = {'single': dd_info(EQ1), 'ens': dd_info(ENS), 'w2018_s': dd_info(EQ1, D(2018, 8, 1), D(2019, 6, 30)), 'w2018_e': dd_info(ENS, D(2018, 8, 1), D(2019, 6, 30)),
       'w2022_s': dd_info(EQ1, D(2021, 12, 1), D(2023, 3, 31)), 'w2022_e': dd_info(ENS, D(2021, 12, 1), D(2023, 3, 31))}
EP1 = episodes(EXP1)
EPS = [episodes(e) for e in EXPS]


def ep_exec(a, b):
    return min(a + 1, N - 1), (min(b + 1, N - 1) if b < N else None)


# 3-3 늦은 복귀 5건
LATE = []
for target in (D(2003, 4, 3), D(2009, 6, 9), D(2019, 4, 1), D(2020, 5, 13), D(2025, 6, 3)):
    a0, b0 = next((a, b) for a, b in EP1 if b + 1 < N and DS[b + 1] == target)
    s0, r0 = ep_exec(a0, b0)
    ov = []
    for j in range(3):
        cand = [(a, b) for a, b in EPS[j] if a <= b0 and b >= a0 and b + 1 < N]          # 단일 방어 구간과 겹치는 방어만
        ov.append(cand)
    lo_a = min([s0] + [ep_exec(*x)[0] for cc in ov for x in cc])
    lo_b = max([r0] + [ep_exec(*x)[1] for cc in ov for x in cc])
    seg = ADJ[lo_a:lo_b + 1]
    low, lowd = min(seg), DS[lo_a + seg.index(min(seg))]
    sl = []
    for j in range(3):
        if not ov[j]:
            sl.append({'k': K3[j], 'buy': None, 'from_low': None, 'w': 0.0, 'note': '이 구간 안 팔음(계속 보유)'})
            continue
        a, b = max(ov[j], key=lambda x: x[1])
        _, rb = ep_exec(a, b)
        sl.append({'k': K3[j], 'buy': DS[rb], 'from_low': ADJ[rb] / low - 1, 'w': VAL[j][rb], 'n_ep': len(ov[j]), 'sell': DS[ep_exec(*min(ov[j]))[0]]})
    bought = sorted([x for x in sl if x['buy']], key=lambda x: x['buy'])
    wsum = sum(x['w'] for x in bought)
    LATE.append({'single_buy': DS[r0], 'single_from_low': ADJ[r0] / low - 1, 'low': lowd, 'sleeves': sl, 'steps': [(x['buy'], x['from_low'], x['k']) for x in bought],
                 'wavg': sum(x['w'] * x['from_low'] for x in bought) / wsum if wsum else None})


# 3-4 · 3-5 벌별 매도 판정
def sells_of(exp):
    out = []
    eps_ = episodes(exp)
    for a, b in eps_:
        s_, r_ = ep_exec(a, b)
        if b + 1 >= N:
            out.append({'sell': DS[s_], 'i_s': s_, 'i_b': None, 'judge': '보류'})
            continue
        x = ADJ[r_] / ADJ[s_] - 1
        seg = ADJ[s_:r_ + 1]
        out.append({'sell': DS[s_], 'i_s': s_, 'i_b': r_, 'buy': DS[r_], 'x': x, 'judge': '잘 팔음' if x <= -0.03 else ('헛팔음' if x >= 0.03 else '본전'), 'low': min(seg) / ADJ[s_] - 1})
    return out


SL1 = sells_of(EXP1)
SLS = [sells_of(e) for e in EXPS]
FAKE = {'single': [s_ for s_ in SL1 if s_['judge'] == '헛팔음'], 'sleeves': [[s_ for s_ in L_ if s_['judge'] == '헛팔음'] for L_ in SLS]}
FAKE['single_cost'] = sum(s_['x'] for s_ in FAKE['single'])
FAKE['sleeve_cost'] = [sum(s_['x'] for s_ in g) for g in FAKE['sleeves']]
FAKE['wcost'] = sum(x / 3 for x in FAKE['sleeve_cost'])
JUD = {'single': {j: sum(1 for s_ in SL1 if s_['judge'] == j) for j in ('잘 팔음', '본전', '헛팔음')}, 'sleeves': [{j: sum(1 for s_ in L_ if s_['judge'] == j) for j in ('잘 팔음', '본전', '헛팔음')} for L_ in SLS]}
GOOD = []
for s_ in [x for x in SL1 if x['judge'] == '잘 팔음']:
    rows = []
    for j in range(3):
        cand = [x for x in SLS[j] if x['i_b'] is not None and x['i_s'] <= s_['i_b'] and x['i_b'] >= s_['i_s']]
        if not cand:
            rows.append({'k': K3[j], 'sell': None, 'low': 0.0, 'x': 0.0, 'w': VAL[j][s_['i_s']]})
            continue
        x = max(cand, key=lambda z: -z['low'])
        rows.append({'k': K3[j], 'sell': x['sell'], 'buy': x['buy'], 'low': x['low'], 'x': x['x'], 'w': VAL[j][x['i_s']], 'n': len(cand)})
    ws = sum(r_['w'] for r_ in rows)
    GOOD.append({'sell': s_['sell'], 'buy': s_['buy'], 'low': s_['low'], 'x': s_['x'], 'rows': rows, 'wlow': sum(r_['w'] * r_['low'] for r_ in rows) / ws, 'wx': sum(r_['w'] * r_['x'] for r_ in rows) / ws})
P8 = sum(g['wlow'] for g in GOOD) / sum(g['low'] for g in GOOD)
P8x = sum(g['wx'] for g in GOOD) / sum(g['x'] for g in GOOD)
print('아픔 비교 완료', elapsed())

# ================================================================ 4. 적립 7년 (월 300만 + 2월 3,300만, 10단계 방식)
DCA = {}
for pn, st in (('1999-04~', START[MAIN]), ('2006-06~', D(2006, 6, 21)), ('2011-09~', W2011)):
    i0 = bisect_left(DS, st)
    ds = DS[i0:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    w7 = win_ends(ds, 7)
    s1 = dca_roll(ds, EQ1[i0:], w7, me, cm)
    per = [dca_roll(ds, e[i0:], w7, me, cm) for e in EQS]
    ens = [sum(x) / 3 for x in zip(*per)]
    DCA[pn] = {'single': stats4(s1), 'ens': stats4(ens), 'lose': sum(1 for a, b in zip(ens, s1) if a < b) / len(s1), 'n': len(s1)}

# ================================================================ 부트스트랩 (22단계 C · 1,000 경로 · QQQ)
NB = 5 if SAMPLE else N_BOOT
BR = []
t0 = time.time()
for pi_, js in enumerate(blocks()[MAIN][:NB]):
    adj, close, hy, spx, dgs = build_path(MAIN, js)
    e1, _ = path_sleeve_eq(adj, close, hy, SINGLE)
    es = [path_sleeve_eq(adj, close, hy, p)[0] for p in PS]
    m1 = metrics(BDATES[K0:K1], [v / e1[K0] for v in e1[K0:K1]])
    ee = [sum(e[i] / e[K0] for e in es) / 3 for i in range(K0, K1)]
    me_ = metrics(BDATES[K0:K1], ee)
    BR.append((m1['calmar'], me_['calmar'], m1['mdd'], me_['mdd']))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {'n': NB, 'lose': sum(1 for a, b, _, _ in BR if b < a) / NB, 'single_cal': (q([x[0] for x in BR], .1), q([x[0] for x in BR], .5)), 'ens_cal': (q([x[1] for x in BR], .1), q([x[1] for x in BR], .5)),
      'single_mdd': (q([x[2] for x in BR], .1), q([x[2] for x in BR], .5)), 'ens_mdd': (q([x[3] for x in BR], .1), q([x[3] for x in BR], .5)), 'dcal_med': q([b - a for a, b, _, _ in BR], .5)}
print('부트스트랩 완료', elapsed(), f"앙상블이 낮은 경로 {BS['lose']*100:.1f}%")

# ================================================================ 세후 7년 (20단계 B 모형 · ISA 1배(133690 ≈ QQQ×환율) → 해외 QQQM · 벌마다 1/N)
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


def sim_multi(dates, px, helds, i, k, cdict, chg, may_end, taxed):
    """벌 여럿(같은 계좌) — 적립금은 벌마다 1/N, 벌별 보유/현금. 해외 = 매도 실현이익 연 합산(전 벌) − 250만 → 22% → 다음 해 5월 말(벌 현금에서 비례 차감) · 7년 말 청산. ISA = 7년 말 순이익 합 − 비과세 → 9.9%."""
    n = len(helds)
    ev = sorted(set(cdict) | set(chg) | (set(may_end) if taxed else set()) | {k})
    V, B, C = [0.0] * n, [0.0] * n, [0.0] * n
    prin = paid = 0.0
    gains = {}
    tp = i
    for t in ev:
        if t > tp:
            g = px[t] / px[tp]
            for s in range(n):
                if helds[s][tp] == 1 and V[s] > 0:
                    V[s] *= g
        tp = t
        for s in range(n):
            h = helds[s]
            if h[t] != h[t - 1]:
                if h[t] == 0:
                    y = dates[t].year
                    gains[y] = gains.get(y, 0.0) + (V[s] - B[s])
                    C[s] += V[s]
                    V[s] = B[s] = 0.0
                else:
                    V[s] = B[s] = C[s]
                    C[s] = 0.0
        a = cdict.get(t, 0.0)
        if a:
            for s in range(n):
                if helds[s][t] == 1:
                    V[s] += a / n
                    B[s] += a / n
                else:
                    C[s] += a / n
            prin += a
        if taxed and t in may_end:
            g_ = gains.pop(dates[t].year - 1, None)
            if g_ is not None and g_ > DEDUCT:
                T = (g_ - DEDUCT) * TAX_RATE
                paid += T
                tc = sum(C)
                if tc >= T:
                    C = [x * (1 - T / tc) for x in C]
                else:
                    rem = T - tc
                    C = [0.0] * n
                    tv = sum(V)
                    if tv > 0:
                        f_ = max(0.0, 1 - rem / tv)
                        V = [x * f_ for x in V]
                        B = [x * f_ for x in B]
    total = sum(V) + sum(C)
    if not taxed:
        tx = isa_tax(total - prin)
        return total - tx, tx, prin
    gl = dict(gains)
    y = dates[k].year
    for s in range(n):
        if helds[s][k] == 1:
            gl[y] = gl.get(y, 0.0) + (V[s] - B[s])
    owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
    return total - owed, paid + owed, prin


fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c_) for d, c_ in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c_ for _, c_ in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD = A_['QLD'].dates
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
qpos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
QQQ_KRW = [A_['QQQ'].adj[qpos[d]] * f_ for d, f_ in zip(QD, FXC)]
DPOS = {d: i for i, d in enumerate(DS)}


def pick(rows, key):
    s_ = sorted(rows, key=lambda r_: r_[key])
    n = len(s_)
    return {'최악': s_[0][key], '하위 10%': s_[round((n - 1) * 0.10)][key], '중앙값': s_[round((n - 1) * 0.50)][key], '최선': s_[-1][key]}


TAX = {}
for pn, st in (('2006-06~', D(2006, 6, 21)), ('2011-09~', W2011)):
    i0 = next(i for i, d in enumerate(QD) if d >= st)
    dates, P1 = QD[i0:], QQQ_KRW[i0:]
    n = len(dates)
    jj = [DPOS[d] for d in dates]
    H1 = [[int(HELD1[j]) for j in jj]]
    HE = [[int(h[j]) for j in jj] for h in HELDS]
    CH1 = [t for t in range(1, n) if H1[0][t] != H1[0][t - 1]]
    CHE = sorted({t for h in HE for t in range(1, n) if h[t] != h[t - 1]})
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    feb_end = [i for i in month_end if dates[i].month == 2]
    may_end = set(i for i in month_end if dates[i].month == 5)
    W_, j = [], 0
    for i in range(0, n, 25 if SAMPLE else 1):
        target = add_years(dates[i], 7)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        k = j
        cd = {}
        for m in month_end[bisect_right(month_end, i):bisect_right(month_end, k)]:
            cd[m] = cd.get(m, 0.0) + MONTHLY_
        for m in feb_end[bisect_right(feb_end, i):bisect_right(feb_end, k)]:
            cd[m] = cd.get(m, 0.0) + FEB_
        me_ = [m for m in may_end if i < m <= k]
        isa_c, ov_c = split_isa(dates, sorted(cd.items()))
        r_ = {'start': dates[i]}
        for key, hs, ch in (('single', H1, CH1), ('ens', HE, CHE)):
            c_ = ch[bisect_right(ch, i):bisect_right(ch, k)]
            a1 = sim_multi(dates, P1, hs, i, k, isa_c, c_, me_, False)
            a2 = sim_multi(dates, P1, hs, i, k, ov_c, c_, me_, True) if ov_c else (0.0, 0.0, 0.0)
            r_[key] = a1[0] + a2[0]
        W_.append(r_)
    dd = sorted(r_['ens'] - r_['single'] for r_ in W_)
    TAX[pn] = {'n': len(W_), 'single': pick(W_, 'single'), 'ens': pick(W_, 'ens'), 'same': (dd[0], dd[round((len(dd) - 1) * 0.1)], dd[len(dd) // 2], dd[-1]), 'neg': sum(1 for x in dd if x < 0) / len(dd)}
print('세후 완료', elapsed())

# ================================================================ 판정
wf = WF[(MAIN, '7축 3^7')]['rows']
mean_s = sum(r_['single'] for r_ in wf) / len(wf)
mean_e = sum(r_['ens'] for r_ in wf) / len(wf)
worst_s, worst_e = min(r_['single'] for r_ in wf), min(r_['ens'] for r_ in wf)
cs_, ce_ = PERF[MAIN]['single']['전 기간']['m0'], PERF[MAIN]['K3']['전 기간']['m0']
J = {'p1': mean_e > mean_s, 'p2': worst_e >= worst_s - 0.02, 'p3': ce_['calmar'] >= cs_['calmar'] - 0.05, 'p4': ce_['mdd'] >= cs_['mdd'] * 1.1,
     'p5': None, 'p6': DCA['1999-04~']['ens'][1] >= DCA['1999-04~']['single'][1] - 0.02, 'p7': BS['lose'] <= 0.40, 'p8': P8 >= 0.80}
if AX2_RUN:
    cal_w = [AX2[nm][MAIN]['전 기간']['m0']['calmar'] for nm in ('K3″ (0.85 · 1 · 1.15)', 'K3 (0.7 · 1 · 1.3)', 'K3′ (0.5 · 1 · 1.5)')]
    J['p5'] = shape(cal_w) in ('고원', '단조↑', '단조↓')
FAILS = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4'), ('⑤', 'p5'), ('⑥', 'p6'), ('⑦', 'p7'), ('⑧', 'p8')) if not J[k]]
if not J['p1'] or not J['p8']:
    VERDICT = '기각'
elif J['p1'] and J['p2'] and J['p5'] and J['p8']:
    VERDICT = '채택 권고' if not FAILS else '후보'
else:
    VERDICT = '기각'
print('판정', VERDICT, FAILS)

# ================================================================ 보고서
pk_ = lambda s, nm, pn, m='m0': PERF[s][nm][pn][m]
L = ['# 34단계. 앙상블 — 같은 룰을 숫자만 다르게 N 벌 돌려 자금 N 등분', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 신호 구조 · 자산 변경 없음 · **룰 변경 없음 · 보고만**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 정의 (지시문 0-1 ~ 0-6)', '',
     '- 0-1 벌 = 현행 룰과 구조가 같고 숫자만 다른 독립 신호기. 자기 몫 자금만 관리, 벌끼리 자금 이동 없음(리밸런싱 없음).',
     '- 0-2 숫자 7개 = ① MA 매도 연속일 S ② HY 저점 창 ③ HY 임계(%p) ④ HY 비교 간격 ⑤ HY 연속일 ⑥ MA 복귀 연속일 B ⑦ HY 해제 연속일. 현행 15 / 126 / 1.0 / 20 / 5 / 15 / 20.',
     '- 0-3 배율 k = 7개를 한꺼번에 k 배(일수 반올림 · 최소 2, 임계도 k 배). K3 벌: ' + ' / '.join(f"k={k}: {key7(p)[:7]}" for k, p in zip(K3, PS)) + '.',
     '- 0-4 앙상블 계좌 = 벌 계좌 합. 0-5 비용 = 벌마다 자기 거래에 왕복 0.1%. 0-6 HY d=1 · 다음 거래일 종가 · 신호 ^NDX(QQQ) / ^GSPC(SPY) · QQQ 1999-04~(판정) · SPY 1997-07~(참고) · 2011-09~ 병기.', '',
     '## 제가 정한 것', '',
     '1. **반올림** = 파이썬 round(.5 는 짝수 쪽). 지시문 0-3 의 k=0.7 예시(15→10 · 5→4)와 맞추려면 이 방식만 맞음. 그 결과 k=1.3 의 HY 연속일은 6.5 → **6**(2020 예시의 "7"과 다름).',
     '2. **MA 기간 200 은 7개에 없으므로 고정.** 단일 = 현행 숫자(k=1) · HY d=1 — 31 · 32단계와 같은 곡선(QQQ 13.45% / −18.4% / 0.733).',
     '3. **판정은 QQQ**(실제 투자 자산 QQQM 의 신호 지수 ^NDX). SPY 는 모든 표에 참고로 병기. 2축 진행 조건("1축 앙상블 Calmar ≥ 단일 −0.03")도 QQQ 전 기간 비용 0 Calmar 로 봄.',
     '4. **워크포워드 단일의 학습 격자**: 지시문의 "24단계 격자"는 7개 숫자를 함께 흔든 격자가 없음(22단계 워크포워드 격자는 MA 기간 · 확인일 · HY 마진 3축 27조합, 24단계는 축마다 따로). 그래서 **7개 각각 현행 × {0.7, 1.0, 1.3} 의 공동 격자 3^7 = 2,187조합**으로 정함(판정용). 22단계 27조합 격자로도 같은 표를 참고로 만듦. 학습 기준 = 학습 8년 Calmar(비용 0). 창 = 자료 시작부터 학습 8년 → 검증 2년, 2년 전진, 마지막 검증창은 1년 이상일 때만.',
     '5. **워크포워드 앙상블** = 그 창 학습 최적 숫자를 가운데(k=1) 두고 K3. 검증 창 시작일에 벌마다 1/3 로 새로 나눠 시작(숫자가 바뀌므로). 곡선은 전 기간 시뮬레이션에서 잘라 씀(창 시작 때 상태는 앞에서 이어짐 — 22단계와 같음).',
     '6. **창별 Calmar** 분모 MDD 는 절댓값 1% 를 바닥으로(2년 내내 현금이면 MDD 0 → 무한대 방지). 학습 · 검증 모두 같음.',
     '7. **"노출"** 은 두 가지로 적음: 보유 중인 벌 수 비율(0 / 33 / 67 / 100%)과 금액 기준 비율(벌 계좌 크기가 달라져 33% 와 다를 수 있음).',
     '8. **3-3 늦은 복귀**: 32단계 늦게 삼 5건의 단일 방어 구간과 겹치는 벌별 방어 중 마지막 복귀를 그 벌의 복귀로 봄. 저점 = 단일 · 세 벌의 방어 구간을 모두 덮는 기간의 QQQ 최저. 자금가중 = 복귀 시점 벌 계좌 크기로 가중.',
     '9. **3-5 · ⑧ "피한 낙폭"** = 32단계와 같은 정의(매도가 → 방어 중 QQQ 최저). 벌마다 단일의 잘 팔음 방어 구간과 겹치는 방어 중 가장 깊은 것을 씀. 자금가중 = 매도 시점 벌 계좌 크기. ⑧ 은 3건 합 기준 비율. 참고로 "매도가 → 재매수가" 기준도 병기.',
     '10. **적립 7년** = 10단계 방식, 월 300만 + 2월 말 3,300만을 벌마다 1/3 씩(방어 중 벌의 몫은 현금 → 그 벌 복귀 때 매수). 앙상블 비율 = 창마다 세 벌 비율의 평균.',
     '11. **세후 7년** = 20단계 B 모형(ISA 연 4,000만 · 누적 2억 → 해외 QQQM, ISA 1배 = TIGER 133690 ≈ QQQ × 환율, 23c 기준과 같은 근사). 벌 셋이 같은 계좌 안에서 1/3 씩 — 해외 양도세는 세 벌 실현이익을 연 합산해 250만 공제 1번. 환율 자료 · 모형이 2006-06~ 이라 1999~ 세후 없음.',
     '12. **⑤ 는 2축(폭 모양)이 있어야 판정 가능**: 1축 조건 미달로 2축을 지시대로 돌리지 않으면 ⑤ 는 "미측정 = 미충족"으로 봄.', '',
     '채택 기준(사전 등록): ① 워크포워드 검증 Calmar 평균 > 단일 ② 검증 최악 창 ≥ 단일 −0.02 ③ 전체 Calmar ≥ 단일 −0.05 ④ MDD ≤ 단일 × 1.1 ⑤ 2축 폭에 대해 단조 또는 고원 ⑥ 적립 7년 하위 10% ≥ 단일 −0.02 ⑦ 부트스트랩 단일보다 Calmar 낮은 경로 ≤ 40% ⑧ 잘 팔음 3건 자금가중 회피 낙폭 ≥ 단일의 80%. ①②⑤⑧ → 후보, 전부 → 채택 권고, ① 또는 ⑧ 실패 → 기각.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 5. 판정 (QQQ)', '', '| 기준 | 값 (앙상블 K3 vs 단일) | 충족 |', '|---|---|---|',
     f"| ① 워크포워드 검증 Calmar 평균 | {mean_e:.3f} vs {mean_s:.3f} | {OX(J['p1'])} |",
     f"| ② 검증 최악 창 | {worst_e:.3f} vs {worst_s:.3f}(한도 {worst_s-0.02:.3f}) | {OX(J['p2'])} |",
     f"| ③ 전체 Calmar ≥ 단일 −0.05 | {ce_['calmar']:.3f} vs {cs_['calmar']:.3f}(한도 {cs_['calmar']-0.05:.3f}) | {OX(J['p3'])} |",
     f"| ④ MDD ≤ 단일 × 1.1 | {pc(ce_['mdd'])} vs {pc(cs_['mdd'])}(한도 {pc(cs_['mdd']*1.1)}) | {OX(J['p4'])} |",
     f"| ⑤ 2축 폭 모양 | {'1축 조건 미달로 2축 미실행 → 미측정' if J['p5'] is None else shape(cal_w)} | {OX(J['p5']) if J['p5'] is not None else '미충족(미측정)'} |",
     f"| ⑥ 적립 7년 하위 10% ≥ 단일 −0.02 | {DCA['1999-04~']['ens'][1]:.3f} vs {DCA['1999-04~']['single'][1]:.3f} | {OX(J['p6'])} |",
     f"| ⑦ 부트스트랩 단일보다 Calmar 낮은 경로 ≤ 40% | {BS['lose']*100:.1f}% | {OX(J['p7'])} |",
     f"| ⑧ 잘 팔음 3건 자금가중 회피 낙폭 ≥ 단일의 80% | {P8*100:.0f}% (참고: 매도가 → 재매수가 기준 {P8x*100:.0f}%) | {OX(J['p8'])} |", '',
     f"**판정: {VERDICT}**" + (f" — 떨어진 항목 {' '.join(FAILS)}" if FAILS else ''), '']

L += ['## 1. 1축 성적 — N=3 · K3 = {0.7, 1.0, 1.3} (리밸런싱 없음)', '']
for s in SYMS:
    L += [f"### {s}{' (판정)' if s == MAIN else ' (참고)'}", '', '| 구성 | 전 기간 CAGR / MDD / Calmar | 0.1% Calmar | 2011~ CAGR / MDD / Calmar | 최장 침수 | 거래 횟수(연) |', '|---|---|---|---|---|---|']
    for nm in ('single', 'K3'):
        p_ = PERF[s][nm]
        m0, m1, l0 = p_['전 기간']['m0'], p_['전 기간']['m1'], p_['2011-09~']['m0']
        L.append(f"| {'단일(k=1)' if nm == 'single' else '앙상블 K3'} | {pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.3f}** | {m1['calmar']:.3f} | {pc2(l0['cagr'])} / {pc(l0['mdd'])} / {l0['calmar']:.3f} | {m0['uw_years']:.1f}년 | {p_['trades']}({p_['trades']/YEARS_[s]:.1f}) |")
    for sv in PERF[s]['K3']['sleeves']:
        L.append(f"| └ 벌 k={sv['k']} {sv['p'][:7]} | {pc2(sv['m0']['cagr'])} / {pc(sv['m0']['mdd'])} / {sv['m0']['calmar']:.3f} | | | {sv['m0']['uw_years']:.1f}년 | {sv['trades']} |")
    L.append('')
L += [f"**2축 진행 조건**: QQQ 앙상블 K3 − 단일 Calmar = **{d_main:+.3f}** " + ('≥ −0.03 → 2축 · 3축 실행' if AX2_RUN else '< −0.03 → **2축 · 3축 미실행**(지시문 조건). ⑤ 미측정.'), '']
if AX2_RUN:
    L += ['## 1-2. 2축 폭', '']   # (조건 충족 때만 — 이번엔 해당 없음)

L += ['## 2. 워크포워드 — 학습 8년 → 검증 2년 (판정 1순위)', '']
for sym in SYMS:
    for gname in ('7축 3^7', '22단계 27조합'):
        rows = WF[(sym, gname)]['rows']
        oo = WF[(sym, gname)]['oos']
        tag = '판정' if (sym == MAIN and gname == '7축 3^7') else '참고'
        L += [f"### {sym} · 단일 학습 격자 {gname} ({tag})", '', '| 학습 | 검증 | 학습 최적 숫자(S · win · 임계 · lag · ne · B · nx · MA) | 단일 검증 Calmar | 앙상블 검증 Calmar | 차이 | 참고: 현행 고정 / K3 고정 |', '|---|---|---|---|---|---|---|']
        for r_ in rows:
            L.append(f"| {r_['train'][0]} ~ {r_['train'][1]} | {r_['test'][0]} ~ {r_['test'][1]} | {r_['sel']} | {r_['single']:.3f} | {r_['ens']:.3f} | **{r_['ens']-r_['single']:+.3f}** | {r_['fix1']:.3f} / {r_['fixK3']:.3f} |")
        ms_ = sum(r_['single'] for r_ in rows) / len(rows)
        me__ = sum(r_['ens'] for r_ in rows) / len(rows)
        L += [f"| **평균** | | | **{ms_:.3f}** | **{me__:.3f}** | **{me__-ms_:+.3f}** | {sum(r_['fix1'] for r_ in rows)/len(rows):.3f} / {sum(r_['fixK3'] for r_ in rows)/len(rows):.3f} |",
              f"| 최악 창 | | | {min(r_['single'] for r_ in rows):.3f} | {min(r_['ens'] for r_ in rows):.3f} | | {min(r_['fix1'] for r_ in rows):.3f} / {min(r_['fixK3'] for r_ in rows):.3f} |",
              f"| 앙상블이 이긴 창 | | | | {sum(1 for r_ in rows if r_['ens'] > r_['single'])}/{len(rows)} | | |",
              f"| 검증 창 이어 붙인 OOS Calmar | | | {oo['single']['calmar']:.3f} | {oo['ens']['calmar']:.3f} | | {oo['fix1']['calmar']:.3f} / {oo['fixK3']['calmar']:.3f} |", '']

L += ['## 3. 아픔 비교 (QQQ · K3 vs 단일) — 32단계 형식', '', '### 3-1. 노출 비율 (일별 전체는 `STAGE34_exposure.csv` · 여기는 바뀐 날만)', '']
for wn, a, b in WINDOWS:
    rr = [r_ for r_ in EXPO_ROWS if r_['win'] == wn]
    L += [f"**{wn}**", '', '| 날짜(장 마감 뒤 보유) | 단일 | 앙상블 벌 수 | 앙상블 금액 | 벌 0.7 / 1.0 / 1.3 | QQQ 종가 |', '|---|---|---|---|---|---|']
    prev = None
    for idx, r_ in enumerate(rr):
        key_ = (r_['single'], tuple(r_['sleeves']))
        if idx == 0 or key_ != prev or idx == len(rr) - 1:
            L.append(f"| {r_['date']} | {int(r_['single']*100)}% | {round(r_['cnt']/3*100)}% | {r_['vw']*100:.0f}% | {' / '.join(str(int(x)) for x in r_['sleeves'])} | {r_['qqq']:.2f} |")
        prev = key_
    L.append('')
L += ['### 3-2. 계좌 최대 낙폭', '', '| 구간 | 단일 (고점 → 저점) | 앙상블 (고점 → 저점) |', '|---|---|---|',
      f"| 전 기간 | **{pc(MDD['single'][0])}** ({MDD['single'][1]} → {MDD['single'][2]}) | **{pc(MDD['ens'][0])}** ({MDD['ens'][1]} → {MDD['ens'][2]}) |",
      f"| 2018-08 ~ 2019-06 | {pc(MDD['w2018_s'][0])} ({MDD['w2018_s'][1]} → {MDD['w2018_s'][2]}) | {pc(MDD['w2018_e'][0])} ({MDD['w2018_e'][1]} → {MDD['w2018_e'][2]}) |",
      f"| 2021-12 ~ 2023-03 | {pc(MDD['w2022_s'][0])} ({MDD['w2022_s'][1]} → {MDD['w2022_s'][2]}) | {pc(MDD['w2022_e'][0])} ({MDD['w2022_e'][1]} → {MDD['w2022_e'][2]}) |", '',
      '### 3-3. 늦은 복귀 5건 — 저점 대비 몇 % 에서 다시 샀나', '', '| 단일 복귀 | 저점(날짜) 기준 | 단일 100% 복귀 | 앙상블 33% 시점 | 67% 시점 | 100% 시점 | 앙상블 자금가중 평균 |', '|---|---|---|---|---|---|---|']
for x in LATE:
    st_ = x['steps'] + [None] * (3 - len(x['steps']))
    cells = [('—' if s is None else f"{s[0]} {fp(s[1])} (k={s[2]})") for s in st_]
    nots = [s_ for s_ in x['sleeves'] if not s_['buy']]
    nt = (' · ' + ', '.join('k=' + str(s_['k']) + ' ' + s_['note'] for s_ in nots)) if nots else ''
    L.append(f"| {x['single_buy']} | {x['low']} | {fp(x['single_from_low'])} | " + ' | '.join(cells) + f" | **{fp(x['wavg'])}**{nt} |")
L += ['', '### 3-4. 헛팔음 비용', '', '| 계좌 | 잘 팔음 / 본전 / 헛팔음 | 헛팔음 비용 합(재매수가/매도가 − 1) |', '|---|---|---|',
      f"| 단일 | {JUD['single']['잘 팔음']} / {JUD['single']['본전']} / {JUD['single']['헛팔음']} | +{FAKE['single_cost']*100:.0f}%p |"]
for j in range(3):
    jj_ = JUD['sleeves'][j]
    L.append(f"| 벌 k={K3[j]} | {jj_['잘 팔음']} / {jj_['본전']} / {jj_['헛팔음']} | +{FAKE['sleeve_cost'][j]*100:.0f}%p |")
L += [f"| **앙상블(자금 1/3 가중)** | 합 {sum(JUD['sleeves'][j]['헛팔음'] for j in range(3))}건(벌 단위) | **+{FAKE['wcost']*100:.0f}%p** |", '',
      '### 3-5. 잘 팔음 3건 — 피한 낙폭 (핵심 대가)', '', '| 단일 매도 → 재매수 | 단일 피한 낙폭 / 재매수가 | 벌 0.7 | 벌 1.0 | 벌 1.3 | 앙상블 자금가중 피한 낙폭 / 재매수가 |', '|---|---|---|---|---|---|']
for g in GOOD:
    cells = [('안 팔음 0' if r_['sell'] is None else f"{r_['sell']} → {r_['buy']}: {fp(r_['low'])} / {fp(r_['x'])}") for r_ in g['rows']]
    L.append(f"| {g['sell']} → {g['buy']} | {fp(g['low'])} / {fp(g['x'])} | " + ' | '.join(cells) + f" | **{fp(g['wlow'])}** / {fp(g['wx'])} |")
L += ['', f"3건 합: 단일 피한 낙폭 {sum(g['low'] for g in GOOD)*100:.0f}%p vs 앙상블 {sum(g['wlow'] for g in GOOD)*100:.0f}%p → **{P8*100:.0f}%** (매도가 → 재매수가 기준 {P8x*100:.0f}%).", '',
      '## 4. 기존 검증 재사용', '', '### 적립 7년 (월 300만 + 2월 3,300만 · 벌마다 1/3 · QQQ)', '', '| 구간 | 창 수 | 단일 최악 / 하위 10% / 중앙 | 앙상블 최악 / 하위 10% / 중앙 | 앙상블이 못한 창 |', '|---|---|---|---|---|']
for pn, v in DCA.items():
    L.append(f"| {pn} | {v['n']} | {v['single'][0]:.3f} / {v['single'][1]:.3f} / {v['single'][2]:.3f} | {v['ens'][0]:.3f} / **{v['ens'][1]:.3f}** / {v['ens'][2]:.3f} | {v['lose']*100:.0f}% |")
L += ['', f"### 부트스트랩 (22단계 C · {BS['n']}경로 · QQQ · 27년)", '', '| | Calmar 하위 10% / 중앙 | MDD 하위 10% / 중앙 |', '|---|---|---|',
      f"| 단일 | {BS['single_cal'][0]:.3f} / {BS['single_cal'][1]:.3f} | {pc(BS['single_mdd'][0])} / {pc(BS['single_mdd'][1])} |",
      f"| 앙상블 K3 | {BS['ens_cal'][0]:.3f} / {BS['ens_cal'][1]:.3f} | {pc(BS['ens_mdd'][0])} / {pc(BS['ens_mdd'][1])} |", '',
      f"단일보다 Calmar 낮은 경로 **{BS['lose']*100:.1f}%** · 같은 경로 차이 중앙 {BS['dcal_med']:+.3f}.", '',
      '### 세후 7년 (20단계 B 모형 · ISA 1배 → 해외 QQQM · 원화 · 억)', '', '| 구간 | 창 수 | 단일 최악 / 하위 10% / 중앙 / 최선 | 앙상블 최악 / 하위 10% / 중앙 / 최선 | 같은 창 차이 최소 / 하위 10% / 중앙 / 최대 | 앙상블이 못한 창 |', '|---|---|---|---|---|---|']
for pn, v in TAX.items():
    f4 = lambda d_: ' / '.join(f"{d_[k_]/1e8:.2f}" for k_ in ('최악', '하위 10%', '중앙값', '최선'))
    L.append(f"| {pn} | {v['n']} | {f4(v['single'])} | {f4(v['ens'])} | {' / '.join(f'{x/1e8:+.2f}' for x in v['same'])} | {v['neg']*100:.0f}% |")
tr1, trE = PERF[MAIN]['single']['trades'], PERF[MAIN]['K3']['trades']
L += ['', '### 실행 가능성', '',
      f"- 거래 횟수: 단일 {tr1}회({tr1/YEARS_[MAIN]:.1f}회/년) → 앙상블 {trE}회(벌 단위 주문, {trE/YEARS_[MAIN]:.1f}회/년) = **{trE/tr1:.1f}배**. 한 번에 사고파는 금액은 계좌의 1/3.",
      '- 주문 단위: ISA · 해외 두 계좌 각각 1/3 단위(ISA 몫 1,000만이면 333만). 월 적립도 벌별로 나눠 "방어 중인 벌 몫은 현금" 을 따로 관리해야 함 → 계좌 안에 벌 3개의 원장(보유 수량 · 현금)을 손으로 따로 적어야 함.',
      '- 봇: 벌별 상태 3줄 + 합산 노출 % 를 보내야 함(지금은 1줄).', '', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE34_sample.md' if SAMPLE else 'STAGE34_ENSEMBLE.md'), L)
if not SAMPLE:
    json.dump({'verdict': VERDICT, 'fails': FAILS, 'judge': J, 'ax2_run': AX2_RUN, 'd_main': d_main, 'perf': {s: {nm: {k_: v for k_, v in PERF[s][nm].items() if k_ != 'eq0'} for nm in PERF[s]} for s in SYMS},
               'wf': {f"{k[0]}|{k[1]}": v for k, v in WF.items()}, 'mdd': MDD, 'late': LATE, 'fake': {k_: v for k_, v in FAKE.items() if k_ not in ('single', 'sleeves')}, 'judgements': JUD, 'good': GOOD, 'p8': P8, 'p8x': P8x,
               'dca': DCA, 'boot': BS, 'tax': TAX}, open(BASE / 'STAGE34_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
