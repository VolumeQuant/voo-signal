# -*- coding: utf-8 -*-
"""33단계. 분할 복귀 · 분할 이탈 · HY 저점 창 재정의 — 현행 룰 숫자 7개 그대로, 위에 얹는 변형 -> STAGE33_PARTIAL.md · STAGE33_result.json · STAGE33_exposure.csv
A 분할 복귀 p ∈ {25,50,75}% · B 분할 이탈 n ∈ {3,5,8} × q ∈ {25,50,75}%(n=5 로 q 먼저 → q 최선으로 n) · C = A×B(둘 다 ① 통과 때만) · D 직전 재매수일 이후 HY 최저.
룰 변경 없음 · 보고만. 사용: py -3.11 -B stage33.py [--sample]"""
import itertools
from s33_lib import *
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY as MONTHLY_, FEB as FEB_

MAIN = 'QQQ'
PER = [('전 기간', None), ('2011-09~', W2011)]
PS_, QS_, NS_ = (0.25, 0.5, 0.75), (0.25, 0.5, 0.75), (3, 5, 8)
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
fpp = lambda v: '—' if v is None else f"{v*100:+.1f}%p"


def sub_metrics(ds, eq, start):
    i0 = bisect_left(ds, start) if start else 0
    return strip(metrics(ds[i0:], [v / eq[i0] for v in eq[i0:]]))


def make_exp(sym, cfg, p=None):
    s = sig_real(sym, p)
    v = cfg['v']
    if v == 'single':
        return list(s.R)
    if v == 'A':
        return exp_A(s, cfg['p'])
    if v == 'B':
        return exp_B(s, cfg['n'], cfg['q'])
    if v == 'C':
        return exp_C(s, cfg['p'], cfg['n'], cfg['q'])
    if v == 'D':
        return exp_D_real(sym, p)


def name(cfg):
    v = cfg['v']
    return {'single': '단일(현행)', 'A': f"A p={int(cfg.get('p', 0)*100)}%", 'B': f"B n={cfg.get('n')} q={int(cfg.get('q', 0)*100)}%",
            'C': f"C p={int(cfg.get('p', 0)*100)}% · n={cfg.get('n')} q={int(cfg.get('q', 0)*100)}%", 'D': 'D 재매수 이후 HY 최저'}[v]


def perf(sym, cfg):
    c = cal(sym)
    e = make_exp(sym, cfg)
    q0, q1 = simulate(c.ds, c.adj, e, 0.0)[0], simulate(c.ds, c.adj, e, COST)[0]
    out = {'exp': e, 'eq0': q0, 'moves': sum(1 for a, b in zip(e, e[1:]) if a != b)}
    for pn, st in PER:
        out[pn] = {'m0': sub_metrics(c.ds, q0, st), 'm1': sub_metrics(c.ds, q1, st)}
    return out


SINGLE = {'v': 'single'}
RES = {}


def run(cfg):
    k = name(cfg)
    if k not in RES:
        RES[k] = {s: perf(s, cfg) for s in SYMS}
        RES[k]['cfg'] = cfg
    return k


run(SINGLE)
cal_ = lambda k, s=MAIN: RES[k][s]['전 기간']['m0']['calmar']
# ---- A
A_names = [run({'v': 'A', 'p': p}) for p in PS_]
A_best = max(A_names, key=cal_)
# ---- B: n=5 로 q → q 최선으로 n
Bq_names = [run({'v': 'B', 'n': 5, 'q': q}) for q in QS_]
Bq_best = max(Bq_names, key=cal_)
q_star = RES[Bq_best]['cfg']['q']
Bn_names = [run({'v': 'B', 'n': n, 'q': q_star}) for n in NS_]
B_best = max(Bn_names, key=cal_)
# ---- D
D_name = run({'v': 'D'})
CS = cal_(name(SINGLE))
P1OK = {k: cal_(k) >= CS - 0.03 for k in RES}
C_RUN = P1OK[A_best] and P1OK[B_best]
C_name = None
if C_RUN:
    C_name = run({'v': 'C', 'p': RES[A_best]['cfg']['p'], 'n': RES[B_best]['cfg']['n'], 'q': RES[B_best]['cfg']['q']})
BESTS = [('A', A_best), ('B', B_best)] + ([('C', C_name)] if C_RUN else []) + [('D', D_name)]
SH = {'A p': shape([cal_(k) for k in A_names]), 'B q(n=5)': shape([cal_(k) for k in Bq_names]), 'B n(q*)': shape([cal_(k) for k in Bn_names])}
print('성적 완료', elapsed(), 'A*', A_best, 'B*', B_best, 'C', C_RUN)

# ================================================================ 아픔 (QQQ)
c = cal(MAIN)
DS, ADJ = c.ds, c.adj
N = len(DS)
S0 = sig_real(MAIN)
R1 = S0.R
EP1 = episodes(R1)
QRAW = ffill_lookup(dict(zip(A_['QQQ'].dates, A_['QQQ'].close)), DS, None)


def held_of(e):
    return [e[0]] + e[:-1]


def dd_info(eq, a=None, b=None):
    i0 = bisect_left(DS, a) if a else 0
    i1 = bisect_right(DS, b) if b else N
    pk, pkd, m, md, mp = 0.0, None, 0.0, None, None
    for i in range(i1):
        if eq[i] > pk:
            pk, pkd = eq[i], DS[i]
        if i >= i0:
            x = eq[i] / pk - 1
            if x < m:
                m, md, mp = x, DS[i], pkd
    return m, mp, md


LATE_T = (D(2003, 4, 3), D(2009, 6, 9), D(2019, 4, 1), D(2020, 5, 13), D(2025, 6, 3))
GOOD_T = (D(2000, 4, 6), D(2007, 10, 26), D(2022, 3, 4))
EVL = []
for t in LATE_T:
    a0, b0 = next((a, b) for a, b in EP1 if b + 1 < N and DS[b + 1] == t)
    s0, r0 = a0 + 1, b0 + 1
    seg = ADJ[s0:r0 + 1]
    EVL.append((s0, r0, s0 + seg.index(min(seg)), min(seg)))
EVG = []
for t in GOOD_T:
    a0, b0 = next((a, b) for a, b in EP1 if DS[a + 1] == t)
    s0, r0 = a0 + 1, b0 + 1
    seg = ADJ[s0:r0 + 1]
    EVG.append((s0, r0, s0 + seg.index(min(seg))))


def pain(key):
    e = RES[key][MAIN]['exp']
    eq = RES[key][MAIN]['eq0']
    h = held_of(e)
    out = {'mdd': dd_info(eq), 'w2018': dd_info(eq, D(2018, 8, 1), D(2019, 6, 30)), 'w2022': dd_info(eq, D(2021, 12, 1), D(2023, 3, 31))}
    # 늦은 복귀 — 단일 방어 구간 안의 매수(LIFO 로 되돌림 제거)
    late = []
    for s0, r0, il, low in EVL:
        stack, rev = [], []
        for t in range(s0 + 1, min(N, r0 + 6)):
            dlt = h[t] - h[t - 1]
            if dlt > 1e-9:
                stack.append([t, dlt])
            elif dlt < -1e-9:
                need = -dlt
                while need > 1e-9 and stack:
                    tb, sz = stack[-1]
                    u = min(sz, need)
                    rev.append((DS[tb], DS[t], u, ADJ[t] / ADJ[tb] - 1))
                    stack[-1][1] -= u
                    need -= u
                    if stack[-1][1] <= 1e-9:
                        stack.pop()
        tot = sum(sz for _, sz in stack)
        late.append({'single': ADJ[r0] / low - 1, 'low': DS[il], 'steps': [(DS[tb], sz, ADJ[tb] / low - 1) for tb, sz in stack],
                     'wavg': (sum(sz * (ADJ[tb] / low - 1) for tb, sz in stack) / tot) if tot > 1e-9 else None, 'rev': rev})
    out['late'] = late
    # FIFO 짝: 판 몫 → 다음에 산 몫
    lots, pairs = [], []
    for t in range(1, N):
        dlt = h[t] - h[t - 1]
        if dlt < -1e-9:
            lots.append([t, -dlt])
        elif dlt > 1e-9:
            need = dlt
            while need > 1e-9 and lots:
                ts, sz = lots[0]
                u = min(sz, need)
                pairs.append((ts, t, u, ADJ[t] / ADJ[ts] - 1))
                lots[0][1] -= u
                need -= u
                if lots[0][1] <= 1e-9:
                    lots.pop(0)
    fake = [x for x in pairs if x[3] >= 0.03]
    out['fake_n'], out['fake_cost'] = len(fake), sum(u * x for _, _, u, x in fake)
    out['pairs_n'] = len(pairs)
    # 되돌림: R 이 그대로인 동안 움직였다가 되돌아온 몫
    Rk = R1 if not key.startswith('D') else e
    out['rev'] = reversals(e, Rk)
    # 잘 팔음 3건: 단일 매도일 → 방어 중 저점까지 QQQ 하락 중 계좌가 안 맞은 몫
    gl = []
    for s0, r0, il in EVG:
        rq = ADJ[il] / ADJ[s0] - 1
        rv_ = eq[il] / eq[s0] - 1
        gl.append({'sell': DS[s0], 'low': DS[il], 'rq': rq, 'rv': rv_, 'avoid': rv_ - rq})
    out['good'] = gl
    return out


def reversals(e, Rk):
    """A 형 = 방어(R=0) 중 부분 매수 → 다시 0 · B 형 = 보유(R=1) 중 부분 매도 → 다시 1. -> 목록(종류, 시작, 끝, 몫, 비용(+ = 손해, 거래비 포함))"""
    out = []
    i = 0
    while i < N:
        j = i
        while j + 1 < N and Rk[j + 1] == Rk[i]:
            j += 1
        h = held_of(e)
        t = i + 1
        while t <= j + 1 and t < N:
            if Rk[i] == 0.0 and h[t] > h[t - 1] + 1e-9 and h[t] < 1 - 1e-9:
                u = next((v for v in range(t + 1, min(N, j + 2)) if h[v] < h[t] - 1e-9), None)
                if u is not None:
                    sz = h[t] - h[u]
                    out.append(('A', DS[t], DS[u], sz, sz * (1 - ADJ[u] / ADJ[t]) + sz * COST))
                    t = u
            elif Rk[i] == 1.0 and h[t] < h[t - 1] - 1e-9 and h[t] > 1e-9:
                u = next((v for v in range(t + 1, min(N, j + 2)) if h[v] > h[t] + 1e-9), None)
                if u is not None:
                    sz = h[u] - h[t]
                    out.append(('B', DS[t], DS[u], sz, sz * (ADJ[u] / ADJ[t] - 1) + sz * COST))
                    t = u
            t += 1
        i = j + 1
    return out


PAIN = {k: pain(k) for k in [name(SINGLE)] + [b for _, b in BESTS]}
for k in PAIN:
    PAIN[k]['good_ratio'] = sum(g['avoid'] for g in PAIN[k]['good']) / sum(g['avoid'] for g in PAIN[name(SINGLE)]['good'])
    lw = [x['wavg'] for x in PAIN[k]['late'] if x['wavg'] is not None]
    PAIN[k]['late_avg'] = sum(lw) / len(lw) if lw else None
print('아픔 완료', elapsed())

# ---- 노출 일별 csv
WINDOWS = [('2018-08 ~ 2019-06', D(2018, 8, 1), D(2019, 6, 30)), ('2020-02 ~ 2020-08', D(2020, 2, 1), D(2020, 8, 31)), ('2021-12 ~ 2023-03', D(2021, 12, 1), D(2023, 3, 31)), ('2025-02 ~ 2025-07', D(2025, 2, 1), D(2025, 7, 31))]
EXK = [name(SINGLE)] + [b for _, b in BESTS]
HELD = {k: held_of(RES[k][MAIN]['exp']) for k in EXK}
with open(BASE / 'STAGE33_exposure.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['구간', '날짜(장 마감 뒤 보유)'] + [f"{k} 노출(%)" for k in EXK] + ['QQQ 종가'])
    for wn, a, b in WINDOWS:
        for i in range(bisect_left(DS, a), bisect_right(DS, b)):
            w.writerow([wn, DS[i]] + [round(HELD[k][i] * 100) for k in EXK] + [f"{QRAW[i]:.2f}"])

# ================================================================ 워크포워드 (34단계와 같은 창 · 단일 학습 격자 7개 × {0.7,1,1.3} 3^7)
K3_ = (0.7, 1.0, 1.3)
GRID_AX = {}
for key_, v in CUR7.items():
    GRID_AX[key_] = sorted({max(2, int(round(v * k))) for k in K3_}) if key_ in DAYS else [round(v * k, 4) for k in K3_]
GRID7 = [dict(zip(GRID_AX, vals)) for vals in itertools.product(*GRID_AX.values())]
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


def train_best(sym, fl):
    cc = cal(sym)
    best = [(-9e9, None)] * len(fl)
    for p in GRID7:
        m = cc.ma(p['S'], p['B'])
        h = cc.hy(p['win'], p['margin'], p['lag'], p['ne'], p['nx'])
        exp = [0.0 if ((ii >= 0 and m[ii]) or (hi >= 0 and h[hi])) else 1.0 for ii, hi in zip(cc.ii, cc.hi)]
        eq = simulate(cc.ds, cc.adj, exp)[0]
        for j, (a, b, _) in enumerate(fl):
            mm, _, _ = win_metrics(cc.ds, eq, a, b)
            if mm['calmar_f'] > best[j][0]:
                best[j] = (mm['calmar_f'], p)
    return best


def var_exp(sym, cfg, p):
    s = sig_real(sym, p)
    v = cfg['v']
    if v == 'single':
        return list(s.R)
    if v == 'A':
        return exp_A(s, cfg['p'])
    if v == 'B':
        return exp_B(s, cfg['n'], cfg['q'])
    if v == 'C':
        return exp_C(s, cfg['p'], cfg['n'], cfg['q'])
    return exp_D_real(sym, p)


WF = {}
for sym in SYMS:
    fl = folds(sym)
    best = train_best(sym, fl)
    cc = cal(sym)
    for k in [name(SINGLE)] + [b for _, b in BESTS]:
        cfg = RES[k]['cfg']
        rows = []
        cache = {}
        for (a, b, c_), (tc, p) in zip(fl, best):
            kk = key7(p)
            if kk not in cache:
                cache[kk] = simulate(cc.ds, cc.adj, var_exp(sym, cfg, p))[0]
            m, _, _ = win_metrics(cc.ds, cache[kk], b, c_)
            mf, _, _ = win_metrics(cc.ds, RES[k][sym]['eq0'], b, c_)
            rows.append({'test': (b, c_), 'sel': kk, 'cal': m['calmar_f'], 'fix': mf['calmar_f']})
        WF[(sym, k)] = rows
    print(f"  WF {sym} 완료", elapsed())

# ================================================================ 적립 7년 · 부트스트랩 · 세후
DCA = {}
for pn, st in (('1999-04~', START[MAIN]), ('2006-06~', D(2006, 6, 21)), ('2011-09~', W2011)):
    i0 = bisect_left(DS, st)
    ds = DS[i0:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    w7 = win_ends(ds, 7)
    base = dca_roll(ds, RES[name(SINGLE)][MAIN]['eq0'][i0:], w7, me, cm)
    DCA[pn] = {name(SINGLE): stats4(base)}
    for _, k in BESTS:
        x = dca_roll(ds, RES[k][MAIN]['eq0'][i0:], w7, me, cm)
        DCA[pn][k] = stats4(x)
        DCA[pn][k + '|lose'] = sum(1 for a, b in zip(x, base) if a < b) / len(base)

NB = 5 if SAMPLE else N_BOOT
BR = {k: [] for _, k in BESTS}
BR1 = []
t0 = time.time()
for pi_, js in enumerate(blocks()[MAIN][:NB]):
    adj, close, hy, spx, dgs = build_path(MAIN, js)
    sp = sig_path(close, hy)
    cal_path = lambda e: metrics(BDATES[K0:K1], [v / e[K0] for v in e[K0:K1]])
    m1 = cal_path(simulate(BDATES[:len(adj)], adj, sp.R)[0])
    BR1.append(m1)
    for tag, k in BESTS:
        cfg = RES[k]['cfg']
        if tag == 'A':
            e = exp_A(sp, cfg['p'])
        elif tag == 'B':
            e = exp_B(sp, cfg['n'], cfg['q'])
        elif tag == 'C':
            e = exp_C(sp, cfg['p'], cfg['n'], cfg['q'])
        else:
            e = exp_D_path(close, hy)
        BR[k].append(cal_path(simulate(BDATES[:len(adj)], adj, e)[0]))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {'single': {'cal': (q([m['calmar'] for m in BR1], .1), q([m['calmar'] for m in BR1], .5)), 'mdd': (q([m['mdd'] for m in BR1], .1), q([m['mdd'] for m in BR1], .5))}}
for _, k in BESTS:
    BS[k] = {'cal': (q([m['calmar'] for m in BR[k]], .1), q([m['calmar'] for m in BR[k]], .5)), 'mdd': (q([m['mdd'] for m in BR[k]], .1), q([m['mdd'] for m in BR[k]], .5)),
             'lose': sum(1 for a, b in zip(BR1, BR[k]) if b['calmar'] < a['calmar']) / NB, 'same': sum(1 for a, b in zip(BR1, BR[k]) if b['calmar'] == a['calmar']) / NB}
print('부트스트랩 완료', elapsed())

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


def sim_layers(dates, px, lay, i, k, cdict, chg, may_end, taxed):
    """층(무게 w, 보유 0/1) 여럿 = 한 계좌의 노출 비율. 적립금은 층 무게대로 나눠 그 층이 보유 중이면 매수 · 아니면 현금. 해외 양도세는 층 합산 연 실현이익."""
    n = len(lay)
    ws = [w_ for w_, _ in lay]
    hs = [h for _, h in lay]
    ev = sorted(set(cdict) | set(chg) | (set(may_end) if taxed else set()) | {k})
    V, B, C = [0.0] * n, [0.0] * n, [0.0] * n
    prin = 0.0
    gains = {}
    tp = i
    for t in ev:
        if t > tp:
            g = px[t] / px[tp]
            for s in range(n):
                if hs[s][tp] == 1 and V[s] > 0:
                    V[s] *= g
        tp = t
        for s in range(n):
            h = hs[s]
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
                if hs[s][t] == 1:
                    V[s] += a * ws[s]
                    B[s] += a * ws[s]
                else:
                    C[s] += a * ws[s]
            prin += a
        if taxed and t in may_end:
            g_ = gains.pop(dates[t].year - 1, None)
            if g_ is not None and g_ > DEDUCT:
                T = (g_ - DEDUCT) * TAX_RATE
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
        return total - isa_tax(total - prin)
    gl = dict(gains)
    y = dates[k].year
    for s in range(n):
        if hs[s][k] == 1:
            gl[y] = gl.get(y, 0.0) + (V[s] - B[s])
    return total - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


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
    s_ = sorted(r_[key] for r_ in rows)
    n = len(s_)
    return (s_[0], s_[round((n - 1) * 0.1)], s_[round((n - 1) * 0.5)], s_[-1])


TAX = {}
TK = [name(SINGLE)] + [b for _, b in BESTS]
for pn, st in (('2006-06~', D(2006, 6, 21)), ('2011-09~', W2011)):
    i0 = next(i for i, d in enumerate(QD) if d >= st)
    dates, P1 = QD[i0:], QQQ_KRW[i0:]
    n = len(dates)
    jj = [DPOS[d] for d in dates]
    LAY = {}
    for k in TK:
        hh = [HELD[k][j] for j in jj]
        lay = layers(hh)
        ch = sorted({t for _, h in lay for t in range(1, n) if h[t] != h[t - 1]})
        LAY[k] = (lay, ch)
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
        k_ = j
        cd = {}
        for m in month_end[bisect_right(month_end, i):bisect_right(month_end, k_)]:
            cd[m] = cd.get(m, 0.0) + MONTHLY_
        for m in feb_end[bisect_right(feb_end, i):bisect_right(feb_end, k_)]:
            cd[m] = cd.get(m, 0.0) + FEB_
        me_ = [m for m in may_end if i < m <= k_]
        isa_c, ov_c = split_isa(dates, sorted(cd.items()))
        r_ = {}
        for k in TK:
            lay, ch = LAY[k]
            c_ = ch[bisect_right(ch, i):bisect_right(ch, k_)]
            r_[k] = sim_layers(dates, P1, lay, i, k_, isa_c, c_, me_, False) + (sim_layers(dates, P1, lay, i, k_, ov_c, c_, me_, True) if ov_c else 0.0)
        W_.append(r_)
    TAX[pn] = {'n': len(W_), name(SINGLE): pick(W_, name(SINGLE))}
    for _, k in BESTS:
        dd = sorted(r_[k] - r_[name(SINGLE)] for r_ in W_)
        TAX[pn][k] = pick(W_, k)
        TAX[pn][k + '|same'] = (dd[0], dd[round((len(dd) - 1) * 0.1)], dd[len(dd) // 2], dd[-1])
        TAX[pn][k + '|neg'] = sum(1 for x in dd if x < 0) / len(dd)
print('세후 완료', elapsed())

# ================================================================ 판정
ks = name(SINGLE)
wfm = lambda k: sum(r_['cal'] for r_ in WF[(MAIN, k)]) / len(WF[(MAIN, k)])
JUD = {}
for tag, k in BESTS:
    j = {'p1': cal_(k) >= CS - 0.03, 'p2': wfm(k) >= wfm(ks), 'p3': RES[k][MAIN]['전 기간']['m0']['mdd'] >= RES[ks][MAIN]['전 기간']['m0']['mdd'] * 1.1,
         'p4': {'A': SH['A p'] in ('고원', '단조↑', '단조↓'), 'B': SH['B q(n=5)'] in ('고원', '단조↑', '단조↓') and SH['B n(q*)'] in ('고원', '단조↑', '단조↓')}.get(tag, True),
         'p5': DCA['1999-04~'][k][1] >= DCA['1999-04~'][ks][1] - 0.02, 'p6': BS[k]['lose'] <= 0.40, 'p7': PAIN[k]['good_ratio'] >= 0.80}
    if tag == 'A':
        j['p8'] = PAIN[k]['late_avg'] is not None and PAIN[ks]['late_avg'] - PAIN[k]['late_avg'] >= 0.05
    elif tag == 'B':
        j['p8'] = PAIN[k]['mdd'][0] - PAIN[ks]['mdd'][0] >= 0.03
    elif tag == 'C':
        j['p8'] = (PAIN[ks]['late_avg'] - PAIN[k]['late_avg'] >= 0.05) and (PAIN[k]['mdd'][0] - PAIN[ks]['mdd'][0] >= 0.03)
    else:
        j['p8'] = cal_(k) >= CS
    fails = [lab for lab, kk in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4'), ('⑤', 'p5'), ('⑥', 'p6'), ('⑦', 'p7'), ('⑧', 'p8')) if not j[kk]]
    if not j['p8']:
        v = '기각(아픔 안 줄음)'
    elif j['p1'] and j['p2'] and j['p3'] and j['p7']:
        v = '채택 권고' if not fails else '후보'
    else:
        v = '기각'
    j['fails'], j['verdict'] = fails, v
    JUD[k] = j
print('판정', {k: (v['verdict'], v['fails']) for k, v in JUD.items()})

# ================================================================ 보고서
mm = lambda k, s=MAIN, pn='전 기간', m='m0': RES[k][s][pn][m]
L = ['# 33단계. 분할 복귀 · 분할 이탈 · HY 저점 창 재정의 (룰 숫자 7개 변경 없음, 위에 얹는 변형)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · **룰 변경 없음 · 보고만**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 정의 (지시문 0-1 ~ 0-5)', '',
     '- 0-1 현행: 매도 = MA 15일 연속 OR HY 경보 → 100%. 매수 = MA 복귀 15일 AND HY 해제 20일 → 100%.',
     '- 0-2 부분 상태 = 노출 0 · 100% 외의 p%. 0-3 비용 왕복 0.1% 를 움직인 몫에만 · HY d=1 · 다음 거래일 종가 · 구간 · 지수 · 자산 32단계와 같음. 0-4 판정 자산 QQQ(SPY 참고).',
     '- 0-5 (D) 재매수일 이후 HY 관측이 20개 미만이면 현행 126일 창 사용.', '',
     '## 제가 정한 것', '',
     '1. **A "먼저 충족"** = 이번 방어에서 실제로 켜졌던 다리가 다시 충족된 경우만. MA 단독 방어에서 처음부터 꺼져 있던 HY 를 "충족"으로 치면 매도 다음 날 바로 p% 를 사게 되므로 제외(그 경우 MA 가 풀리는 날 = 룰 복귀일 → 바로 100%). 100% 는 현행 룰 복귀 조건 그대로.',
     '2. **A 되돌림**: MA = 종가가 200일선 아래 1일이라도 → 0%, 다시 들어가려면 아래 아님 15일 연속을 처음부터. HY = **경보 조건(126일 저점 + 1.0%p AND 20일 전보다 높음)이 1관측이라도 참**(5일 연속을 기다리지 않음 — MA 쪽 "1일이라도"와 맞춤) → 0%, 다시 들어가려면 거짓 20관측 연속을 처음부터.',
     '3. **B**: 보유 중 ^NDX 종가 < 200일선 n일 연속이면 q% 매도(노출 1−q), 15일 연속 또는 HY 경보 → 0%. 15일 전에 종가가 200일선 위(아래 아님)로 1일이라도 오면 q% 재매수(카운트 0 부터).',
     '4. **격자 최선** = QQQ 전 기간 Calmar(비용 0) 최고. B 는 n=5 에서 q 최선 → 그 q 로 n 최선. 확장 없음(지시문 "격자 외 값 금지").',
     f"5. **C** = A 최선 p × B 최선 (n, q) — A · B 각각 ① 통과 때만(이번 A 최선 {A_best} · B 최선 {B_best}: " + ('실행' if C_RUN else '**A 가 ① 미통과 → C 미실행**') + ').',
     '6. **D 재매수일** = 룰 노출 0 → 1 체결일. 그날 이후(그날 포함) HY 관측만으로 최저를 잡되, 그 관측이 20개 미만이거나 재매수일이 126 관측보다 오래되면 현행 126일 창. 상태가 재매수일에 되먹임되므로 날마다 순차 계산. 재매수일 제한을 끄면 단일과 같은 노출이 나오는 것을 확인함.',
     '7. **늦은 복귀 자금가중** = 32단계 늦게 삼 5건의 단일 방어 구간(매도 체결 ~ 재매수 체결 + 5일) 안 매수들. 되돌려 판 몫(LIFO)은 빼고 남은 매수를 몫 무게로 평균, 저점 = 32단계와 같은 그 방어 중 QQQ 최저.',
     '8. **헛팔음 비용** = 판 몫을 다음에 산 몫과 먼저 판 것부터 짝지음(FIFO), 짝마다 재매수가/매도가 − 1 ≥ +3% 면 헛팔음, 비용 = 몫 × 그 값의 합. 단일은 32단계와 같은 +102%p.',
     '9. **되돌림 비용** = A 형(방어 중 부분 매수 → 0) 몫 × (1 − 판 값/산 값) + 몫 × 0.1% / B 형(보유 중 부분 매도 → 재매수) 몫 × (재매수가/매도가 − 1) + 몫 × 0.1%. + 가 손해.',
     '10. **잘 팔음 3건 회피 낙폭(⑦)** = 단일 매도 체결일 → 그 방어 중 QQQ 저점일 사이, QQQ 하락률 − 계좌 수익률(= 계좌가 안 맞은 몫). 단일은 거의 QQQ 하락 전부. 변형 / 단일 비율(3건 합).',
     '11. **⑧ 판정값**: A = 늦은 복귀 5건 자금가중 평균(저점 대비)이 단일보다 5%p 이상 낮음 · B = 계좌 전 기간 MDD 가 단일보다 3%p 이상 얕음 · C = 둘 다 · D = 전 기간 Calmar ≥ 단일(2007-10-26 포함 구간).',
     '12. **워크포워드** = 34단계와 같은 창 · 같은 단일 학습 격자(7개 × {0.7, 1, 1.3} 3^7). 변형 = 그 창 학습 최적 숫자 위에 같은 변형(p · n · q 고정)을 얹어 검증. ② = 검증 Calmar 평균 ≥ 단일(재최적화) 평균. 창 Calmar 분모 MDD 바닥 1%.',
     '13. **세후** = 노출 비율을 층(무게 = 노출 단계 차이, 보유 0/1)으로 나눠 같은 계좌 안 여러 몫으로 계산(34단계 엔진 + 몫 무게). ISA 1배 = TIGER 133690 ≈ QQQ × 환율.', '',
     '채택 기준(사전 등록): ① 전체 Calmar ≥ 단일 −0.03 ② 워크포워드 검증 평균 ≥ 단일 ③ MDD ≤ 단일 × 1.1 ④ 격자 모양 단조 또는 고원 ⑤ 적립 하위 10% ≥ 단일 −0.02 ⑥ 부트스트랩 단일보다 낮은 경로 ≤ 40% ⑦ 잘 팔음 3건 회피 낙폭 ≥ 단일의 80% ⑧ 목적(A 늦은 복귀 5%p · B MDD 3%p · D Calmar ≥ 단일). ⑧ 미달 → 기각("아픔 안 줄음"), ⑧ + ①②③⑦ → 후보, 전부 → 채택 권고.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 판정 (QQQ)', '', '| 변형(최선) | ① 전체 Calmar | ② WF 평균 | ③ MDD | ④ 모양 | ⑤ 적립 하위 10% | ⑥ 부트 낮은 경로 | ⑦ 잘 팔음 회피 | ⑧ 목적 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|']
for tag, k in BESTS:
    j = JUD[k]
    p8txt = {'A': f"늦은 복귀 {fp(PAIN[k]['late_avg'])} vs {fp(PAIN[ks]['late_avg'])}", 'B': f"MDD {pc(PAIN[k]['mdd'][0])} vs {pc(PAIN[ks]['mdd'][0])}",
             'C': f"늦은 복귀 {fp(PAIN[k]['late_avg'])} · MDD {pc(PAIN[k]['mdd'][0])}", 'D': f"Calmar {cal_(k):.3f} vs {CS:.3f}"}[tag]
    shp = {'A': SH['A p'], 'B': f"q {SH['B q(n=5)']} · n {SH['B n(q*)']}"}.get(tag, '— (격자 없음)')
    L.append(f"| **{k}** | {cal_(k):.3f} vs {CS:.3f} {OX(j['p1'])} | {wfm(k):.3f} vs {wfm(ks):.3f} {OX(j['p2'])} | {pc(mm(k)['mdd'])} vs {pc(mm(ks)['mdd'])} {OX(j['p3'])} | {shp} {OX(j['p4'])} | {DCA['1999-04~'][k][1]:.3f} vs {DCA['1999-04~'][ks][1]:.3f} {OX(j['p5'])} | {BS[k]['lose']*100:.1f}% {OX(j['p6'])} | {PAIN[k]['good_ratio']*100:.0f}% {OX(j['p7'])} | {p8txt} {OX(j['p8'])} | **{j['verdict']}**{(' — ' + ' '.join(j['fails'])) if j['fails'] else ''} |")
if not C_RUN:
    L.append(f"| C (A × B) | A 최선 ① {OX(P1OK[A_best])} · B 최선 ① {OX(P1OK[B_best])} → **미실행** | | | | | | | | — |")
L += ['', '## 5-1. 성적표 (전 격자)', '']
for s in SYMS:
    L += [f"### {s}{' (판정)' if s == MAIN else ' (참고)'}", '', '| 변형 | 전 기간 CAGR / MDD / Calmar | 단일 대비 Calmar | 0.1% Calmar | 2011~ CAGR / MDD / Calmar | 최장 침수 | 노출 바뀐 횟수 |', '|---|---|---|---|---|---|---|']
    for k in RES:
        m0, m1, l0 = mm(k, s), mm(k, s, m='m1'), mm(k, s, '2011-09~')
        L.append(f"| {k}{' ★' if k in [b for _, b in BESTS] else ''} | {pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.3f}** | {m0['calmar']-mm(ks, s)['calmar']:+.3f} | {m1['calmar']:.3f} | {pc2(l0['cagr'])} / {pc(l0['mdd'])} / {l0['calmar']:.3f} | {m0['uw_years']:.1f}년 | {RES[k][s]['moves']} |")
    L.append('')
L += ['격자 모양(QQQ Calmar): ' + ' · '.join(f"{a}: {b}" for a, b in SH.items()) + f" (A p 25→50→75: {' → '.join(f'{cal_(k):.3f}' for k in A_names)} · B q 25→50→75 (n=5): {' → '.join(f'{cal_(k):.3f}' for k in Bq_names)} · B n 3→5→8 (q={int(q_star*100)}%): {' → '.join(f'{cal_(k):.3f}' for k in Bn_names)}).", '',
      '## 5-2. 아픔 표 (QQQ · 32단계 형식)', '', '| 항목 | ' + ' | '.join(PAIN) + ' |', '|---' * (len(PAIN) + 1) + '|']
row = lambda lab, f_: L.append(f"| {lab} | " + ' | '.join(f_(k) for k in PAIN) + ' |')
row('계좌 최대 낙폭(고점 → 저점)', lambda k: f"**{pc(PAIN[k]['mdd'][0])}** ({PAIN[k]['mdd'][1]} → {PAIN[k]['mdd'][2]})")
row('2018-08 ~ 2019-06 창', lambda k: f"{pc(PAIN[k]['w2018'][0])} ({PAIN[k]['w2018'][2]})")
row('2021-12 ~ 2023-03 창', lambda k: f"{pc(PAIN[k]['w2022'][0])} ({PAIN[k]['w2022'][2]})")
for idx, t in enumerate(LATE_T):
    row(f"늦은 복귀 {t:%Y-%m} (저점 대비, 자금가중)", lambda k, idx=idx: (fp(PAIN[k]['late'][idx]['wavg']) + ('' if len(PAIN[k]['late'][idx]['steps']) <= 1 else ' = ' + ' + '.join(f"{sz*100:.0f}% {d:%m-%d} {fp(x)}" for d, sz, x in PAIN[k]['late'][idx]['steps'])) + (f" · 되돌림 {len(PAIN[k]['late'][idx]['rev'])}회" if PAIN[k]['late'][idx]['rev'] else '')))
row('늦은 복귀 5건 평균', lambda k: f"**{fp(PAIN[k]['late_avg'])}**")
row('헛팔음(몫 짝) 건수 · 비용 합', lambda k: f"{PAIN[k]['fake_n']}건 · +{PAIN[k]['fake_cost']*100:.0f}%p")
row('되돌림 횟수 · 비용 합(+ = 손해)', lambda k: f"{len(PAIN[k]['rev'])}회 · {sum(x[4] for x in PAIN[k]['rev'])*100:+.1f}%p")
for idx, t in enumerate(GOOD_T):
    row(f"잘 팔음 {t:%Y-%m} 회피(QQQ 하락 − 계좌)", lambda k, idx=idx: f"{PAIN[k]['good'][idx]['avoid']*100:+.1f}%p (계좌 {fp(PAIN[k]['good'][idx]['rv'])} vs QQQ {fp(PAIN[k]['good'][idx]['rq'])})")
row('잘 팔음 3건 회피 / 단일', lambda k: f"**{PAIN[k]['good_ratio']*100:.0f}%**")
L.append('')
for tag, k in BESTS:
    rv = PAIN[k]['rev']
    if not rv:
        continue
    big = sorted(rv, key=lambda x: -x[4])[:8]
    L += [f"**{k} 되돌림 큰 순 {len(big)}건** (전체 {len(rv)}회): " + ' · '.join(f"{a:%Y-%m-%d}→{b:%m-%d} {u*100:.0f}% {x*100:+.1f}%p" for _, a, b, u, x in big), '']
L += ['## 5-3. 노출 일별 (전체는 `STAGE33_exposure.csv` · 여기는 바뀐 날만)', '']
for wn, a, b in WINDOWS:
    idxs = list(range(bisect_left(DS, a), bisect_right(DS, b)))
    L += [f"**{wn}**", '', '| 날짜(장 마감 뒤 보유) | ' + ' | '.join(EXK) + ' | QQQ 종가 |', '|---' * (len(EXK) + 2) + '|']
    prev = None
    for n_, i in enumerate(idxs):
        key_ = tuple(round(HELD[k][i], 4) for k in EXK)
        if n_ == 0 or key_ != prev or n_ == len(idxs) - 1:
            L.append(f"| {DS[i]} | " + ' | '.join(f"{HELD[k][i]*100:.0f}%" for k in EXK) + f" | {QRAW[i]:.2f} |")
        prev = key_
    L.append('')
L += ['## 5-4. 워크포워드 (34단계 창 · 단일 재최적화 vs 같은 숫자 위 변형)', '']
for sym in SYMS:
    ks_ = [ks] + [b for _, b in BESTS]
    L += [f"### {sym}{' (판정)' if sym == MAIN else ' (참고)'}", '', '| 검증 창 | 학습 최적 숫자 | ' + ' | '.join(ks_) + ' |', '|---|---' + '|---' * len(ks_) + '|']
    for i_, r0_ in enumerate(WF[(sym, ks)]):
        L.append(f"| {r0_['test'][0]} ~ {r0_['test'][1]} | {r0_['sel'][:7]} | " + ' | '.join(f"{WF[(sym, k)][i_]['cal']:.3f}" for k in ks_) + ' |')
    L += ['| **평균** | | ' + ' | '.join(f"**{sum(r_['cal'] for r_ in WF[(sym, k)])/len(WF[(sym, k)]):.3f}**" for k in ks_) + ' |',
          '| 최악 창 | | ' + ' | '.join(f"{min(r_['cal'] for r_ in WF[(sym, k)]):.3f}" for k in ks_) + ' |',
          '| 단일보다 나은 창 | | — | ' + ' | '.join(f"{sum(1 for a_, b_ in zip(WF[(sym, ks)], WF[(sym, k)]) if b_['cal'] > a_['cal'])}/{len(WF[(sym, k)])}" for k in ks_[1:]) + ' |', '']
L += ['## 5-5. 적립 7년 · 부트스트랩 · 세후 7년 (QQQ)', '', '### 적립 7년 (월 300만 + 2월 3,300만 · 10단계 방식) — 최악 / 하위 10% / 중앙', '', '| 구간 | ' + ' | '.join(TK) + ' |', '|---' * (len(TK) + 1) + '|']
for pn, v in DCA.items():
    L.append(f"| {pn} | " + ' | '.join(f"{v[k][0]:.3f} / **{v[k][1]:.3f}** / {v[k][2]:.3f}" + (f" (못한 창 {v[k + '|lose']*100:.0f}%)" if k != ks else '') for k in TK) + ' |')
L += ['', f"### 부트스트랩 (22단계 C · {NB}경로 · 27년)", '', '| | Calmar 하위 10% / 중앙 | MDD 하위 10% / 중앙 | 단일보다 Calmar 낮은 경로 |', '|---|---|---|---|',
      f"| {ks} | {BS['single']['cal'][0]:.3f} / {BS['single']['cal'][1]:.3f} | {pc(BS['single']['mdd'][0])} / {pc(BS['single']['mdd'][1])} | — |"]
for _, k in BESTS:
    L.append(f"| {k} | {BS[k]['cal'][0]:.3f} / {BS[k]['cal'][1]:.3f} | {pc(BS[k]['mdd'][0])} / {pc(BS[k]['mdd'][1])} | **{BS[k]['lose']*100:.1f}%** (같음 {BS[k]['same']*100:.1f}%) |")
L += ['', '### 세후 7년 (20단계 B 모형 · ISA 1배 → 해외 QQQM · 원화 · 억) — 최악 / 하위 10% / 중앙 / 최선', '', '| 구간 | 변형 | 값 | 같은 창 − 단일: 최소 / 하위 10% / 중앙 / 최대 | 단일보다 못한 창 |', '|---|---|---|---|---|']
for pn, v in TAX.items():
    L.append(f"| {pn} ({v['n']}창) | {ks} | " + ' / '.join(f"{x/1e8:.2f}" for x in v[ks]) + ' | — | — |')
    for _, k in BESTS:
        L.append(f"| {pn} | {k} | " + ' / '.join(f"{x/1e8:.2f}" for x in v[k]) + f" | {' / '.join(f'{x/1e8:+.2f}' for x in v[k + '|same'])} | {v[k + '|neg']*100:.0f}% |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE33_sample.md' if SAMPLE else 'STAGE33_PARTIAL.md'), L)
if not SAMPLE:
    json.dump({'judge': JUD, 'bests': BESTS, 'c_run': C_RUN, 'shape': SH, 'perf': {k: {s: {pn: RES[k][s][pn] for pn, _ in PER} | {'moves': RES[k][s]['moves']} for s in SYMS} | {'cfg': RES[k]['cfg']} for k in RES},
               'pain': PAIN, 'wf': {f"{a}|{b}": v for (a, b), v in WF.items()}, 'dca': DCA, 'boot': BS, 'tax': TAX}, open(BASE / 'STAGE33_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
