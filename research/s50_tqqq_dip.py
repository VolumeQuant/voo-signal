# -*- coding: utf-8 -*-
"""50단계. TQQQ 폭락 매수 — TQQQ 가 전고점 대비 d% 이상 빠지면 QQQ → TQQQ, TQQQ 종가 ≥ P × r 이면 TQQQ → QQQ. 측정만.
S1 = 규칙 그대로(8월 룰 없음) · S2 = QQQ 구간에 8월 룰(방어면 발행어음), TQQQ 매수 신호는 방어 중에도 발동, TQQQ 보유 중 룰 무시.
기간: (1) 1985~ 합성 (2) 1999-04~ 합성 (3) 2010-02~ 실물. 비교 A = QQQ + 8월 룰 · B = QQQ 보유. 세후 부트스트랩 = 46단계 엔진을 세 상태(QQQ · TQQQ · 현금)로 늘린 run3.
사용: py -3.11 -B s50_tqqq_dip.py [--sample] [--workers N]"""
import sys
import csv as _csv
import json as _json
from multiprocessing import Pool
from s47_allocation_h2h import *
from s47_allocation_h2h import bisect_left, bisect_right

DGRID = [30, 40, 50, 60, 70, 80]
RGRID = [0.5, 0.6, 0.7, 0.85, 1.0]
FEE3 = 0.0095
GROSS1 = 0.002

# ================================================================ 자료 (^NDX 달력 1985-10~)
IX = IXD
NI = len(IX)
_dd, _dv = fred_series('DTB3')
RATE_I = ffill_lookup(dict(zip(_dd, _dv)), IX, 0.0)
CASH_I = [0.0] + [max(0.0, RATE_I[k] - 0.4) / 100 / 252 for k in range(1, NI)]
_QA = dict(zip(DS, ADJ))
Q99 = D(1999, 4, 1)
R_IDX = [0.0]
for k in range(1, NI):
    d0, d1 = IX[k - 1], IX[k]
    if d0 >= Q99 and d0 in _QA and d1 in _QA:
        R_IDX.append(_QA[d1] / _QA[d0] - 1 + GROSS1 / 252)          # 1999-04~ : QQQ 수정종가 + 1배 보수 되돌림(37단계)
    else:
        R_IDX.append(IDX_C[k] / IDX_C[k - 1] - 1)                    # 1985-10 ~ 1999-03 : ^NDX 가격지수(배당 없음)


def cum(rs):
    out = [1.0]
    for x in rs[1:]:
        out.append(out[-1] * max(0.0, 1 + x))
    return out


Q1 = cum([0.0] + [R_IDX[k] - GROSS1 / 252 for k in range(1, NI)])
T3 = cum([0.0] + [3 * R_IDX[k] - 2 * (RATE_I[k] + 0.6) / 100 / 252 - FEE3 / 252 for k in range(1, NI)])
T3P = cum([0.0] + [3 * (IDX_C[k] / IDX_C[k - 1] - 1) - 2 * (RATE_I[k] + 0.6) / 100 / 252 - FEE3 / 252 for k in range(1, NI)])   # 참고: 가격지수판


def read_adj(name):
    with open(DATA / name, encoding='utf-8') as f:
        return {D.fromisoformat(r['date']): float(r['adj']) for r in _csv.DictReader(f) if r['adj'] not in ('', 'null')}


_TR = read_adj('TQQQ.csv')
I10 = bisect_left(IX, min(_TR))
TR = [None] * I10 + [_TR.get(d) for d in IX[I10:]]
QR = [None] * I10 + [_QA.get(d) for d in IX[I10:]]
assert all(v is not None for v in TR[I10:]) and all(v is not None for v in QR[I10:]), 'TQQQ · QQQ 실물 빈 날'

# 8월 룰 신호(^NDX 200일선 15일 · HY 126일 저점 +1.0%p 5일 · 복귀 15/20 · HY d=1) — ^NDX 달력
_m = ma_states_arr(IDX_C, 200, CUR7['S'], CUR7['B'])
_h = hy_states_arr(hv, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
_h = [False] * HYLAG + _h[:-HYLAG]
_hi = [bisect_right(hd, d) - 1 for d in IX]
EXI = [0 if (_m[i] or (_hi[i] >= 0 and _h[_hi[i]])) else 1 for i in range(NI)]

PER = {
    'p85': dict(name='(1) 1985~ 합성', i0=0, j0=0, Q=Q1, T=T3),
    'p99': dict(name='(2) 1999-04~ 합성', i0=bisect_left(IX, Q99), j0=0, Q=Q1, T=T3),
    'p10': dict(name='(3) 2010-02~ 실물', i0=I10, j0=I10, Q=QR, T=TR),
}


# ================================================================ 신호 · 거치식
def dip_state(T, i0, j0, d, r, S2, ex, ev=None):
    """t 종가 신호 'Q' · 'T' · 'C'. 전고점 = j0 ~ t 최고 종가. 무장(armed): 발동 뒤 낙폭이 d 아래로 돌아와야 다시 발동."""
    n = len(T)
    sig = [None] * n
    mx = max(T[j0:i0 + 1])
    held = 'Q' if (not S2 or ex[i0]) else 'C'
    armed, P = True, None
    dth = d / 100
    for t in range(i0, n):
        mx = max(mx, T[t])
        dd = 1 - T[t] / mx
        if held == 'T':
            if T[t] >= P * r:
                held = 'Q' if (not S2 or ex[t]) else 'C'
                armed = dd < dth
                if ev is not None:
                    ev[-1]['x'] = t
        else:
            if not armed and dd < dth:
                armed = True
            if armed and dd >= dth:
                held, P, armed = 'T', mx, False
                if ev is not None:
                    ev.append({'t': t, 'dd': dd, 'P': P, 'x': None})
            elif S2:
                held = 'Q' if ex[t] else 'C'
        sig[t] = held
    return sig


def sim3(sig, i0, Q, T, held0, cash=CASH_I, cost=COST):
    eq, held, nt = [1.0], held0, 0
    n = len(Q)
    for k in range(i0 + 1, n):
        g = Q[k] / Q[k - 1] - 1 if held == 'Q' else (T[k] / T[k - 1] - 1 if held == 'T' else cash[k])
        v = eq[-1] * (1 + g)
        nt += held == 'T'
        tgt = sig[k - 1]
        if tgt != held:
            v *= (1 - cost / 2) ** ((held != 'C') + (tgt != 'C'))
            held = tgt
        eq.append(v)
    return eq, nt / max(1, n - 1 - i0)


def mets(eq, i0):
    m = metrics(IX[i0:], eq)
    return {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'] if m['mdd'] < 0 else None}


def cell(pk, d, r, S2, ev=None):
    P = PER[pk]
    sig = dip_state(P['T'], P['i0'], P['j0'], d, r, S2, EXI, ev)
    eq, tsh = sim3(sig, P['i0'], P['Q'], P['T'], 'Q' if (not S2 or EXI[P['i0']]) else 'C')
    m = mets(eq, P['i0'])
    m.update(tshare=tsh, ntrig=sum(1 for t in range(P['i0'], NI) if sig[t] == 'T' and (t == P['i0'] or sig[t - 1] != 'T')))
    return m, eq, sig


def ref(pk):
    P = PER[pk]
    i0 = P['i0']
    sigA = ['Q' if e else 'C' for e in EXI]
    eqA, _ = sim3(sigA, i0, P['Q'], P['T'], sigA[i0])
    eqB, _ = sim3(['Q'] * NI, i0, P['Q'], P['T'], 'Q')
    return eqA, eqB


def plateau2(cal, XA, YA, thr):
    P = set()
    for i in range(1, len(XA) - 1):
        for j in range(1, len(YA) - 1):
            c = cal[(XA[i], YA[j])]
            nb = [cal[(XA[i + a], YA[j + b])] for a in (-1, 0, 1) for b in (-1, 0, 1) if (a, b) != (0, 0)]
            if c is None or any(v is None for v in nb):
                continue
            if c >= thr and all(v >= thr for v in nb) and all(v >= 0.9 * c for v in nb):
                P.add((i, j))
    comps, seen = [], set()
    for s in sorted(P):
        if s in seen:
            continue
        st, comp = [s], []
        seen.add(s)
        while st:
            u = st.pop()
            comp.append(u)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    w = (u[0] + a, u[1] + b)
                    if w in P and w not in seen:
                        seen.add(w)
                        st.append(w)
        comps.append(sorted(comp))
    if not comps:
        return set(), 0, None
    best = max(comps, key=lambda c: (len(c), sum(cal[(XA[i], YA[j])] for i, j in c) / len(c)))
    ci = sum(i for i, _ in best) / len(best)
    cj = sum(j for _, j in best) / len(best)
    i, j = min(best, key=lambda u: ((u[0] - ci) ** 2 + (u[1] - cj) ** 2, -cal[(XA[u[0]], YA[u[1]])]))
    return {(XA[i], YA[j]) for i, j in P}, len(comps), (XA[i], YA[j])


def heat2(cal, thr, plat, pick):
    L = ['| r \\ d | ' + ' | '.join(f"{d}%" for d in DGRID) + ' |', '|---|' + '---|' * len(DGRID)]
    for r in RGRID:
        row = []
        for d in DGRID:
            v = cal[(d, r)]
            s = '—' if v is None else f"{v:.2f}"
            if v is not None and v >= thr:
                s = f"**{s}**"
            if (d, r) in plat:
                s += ' ▲'
            if (d, r) == pick:
                s += ' ◎'
            row.append(s)
        L.append(f"| **{r:g}** | " + ' | '.join(row) + ' |')
    return L


# ================================================================ 세후 계산기 — 세 상태(QQQ · TQQQ · 현금) × 두 계좌
def run3(PQ, PT, CA, sti, sto, YR, MAY, sched, t0, t1, l24=None):
    """45단계 run(w2=0) 과 같은 셈을 계좌별 상태 'Q' · 'T' · 'C' 로. 갈아탈 때(Q↔T 포함) 해외 계좌는 실현이익 → 연 250만 공제 → 22% → 다음 해 5월 말.
    -> (2033 말 세후, 돈 흐름 반영 MDD, 마지막 24개월 MDD, 끝날 낙폭)"""
    PX = {'Q': PQ, 'T': PT}
    sts = (sti, sto)
    V, B, C = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    peak = pp_ = pf = 0.0
    mdd = m24 = dnow = 0.0
    l24_ = l24 if l24 is not None else 10 ** 9
    for t in range(t0, t1 + 1):
        if t > t0:
            rc = CA[t] / CA[t - 1]
            for a in (0, 1):
                h0, h1 = sts[a][t - 1], sts[a][t]
                if h0 == 'C':
                    C[a] *= rc
                else:
                    V[a] *= PX[h0][t] / PX[h0][t - 1]
                if h1 != h0:
                    if h0 != 'C':
                        if V[a]:
                            pr = V[a] * (1 - SIDE)
                            if a == 1:
                                y = YR[t]
                                gains[y] = gains.get(y, 0.0) + pr - B[a]
                            C[a] += pr
                        V[a] = B[a] = 0.0
                    if h1 != 'C' and C[a]:
                        V[a] = B[a] = C[a] * (1 - SIDE)
                        C[a] = 0.0
        x = sched.get(t)
        if x:
            y = YR[t]
            room = max(0.0, min(x, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for a, amt in ((0, room), (1, x - room)):
                if amt:
                    if sts[a][t] != 'C':
                        V[a] += amt
                        B[a] += amt
                    else:
                        C[a] += amt
            pf += x
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T_ = (g - DEDUCT) * TAX_RATE
                pf -= T_
                if C[1] >= T_:
                    if C[1]:
                        C[1] *= 1 - T_ / C[1]
                else:
                    rem = T_ - C[1]
                    C[1] = 0.0
                    if V[1] > 0:
                        f = max(0.0, 1 - rem / V[1])
                        V[1] *= f
                        B[1] *= f
        tot = V[0] + V[1] + C[0] + C[1]
        ref_ = peak + (pf - pp_)
        if tot >= ref_:
            peak, pp_ = tot, pf
            dnow = 0.0
        else:
            dnow = tot / ref_ - 1
            mdd = min(mdd, dnow)
            if t >= l24_:
                m24 = min(m24, dnow)
    tot = V[0] + V[1] + C[0] + C[1]
    gl = dict(gains)
    y = YR[t1]
    gl[y] = gl.get(y, 0.0) + (V[1] - B[1])
    owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
    ti = isa_tax(V[0] + C[0] - prin_i)
    return tot - owed - ti, mdd, m24, dnow


L24B_ = BM[59] + 1


def synth3(adj, rt):
    out = [1.0]
    for k in range(1, len(adj)):
        x = 3 * (adj[k] / adj[k - 1] - 1 + GROSS1 / 252) - 2 * (rt[k] + 0.6) / 100 / 252 - FEE3 / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return out


def boot50(arg):
    pid, Lb, cells_ = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    cq, ct = synth(adj, rt, 1), synth3(adj, rt)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq = path_signals(close, hy)
    ex0 = hq[1:] + [hq[-1]]
    stA = ['Q' if h else 'C' for h in hq]
    out = {}
    a_ = run3(cq, ct, ci, stA, stA, YRB, MAYB, SC40, K0, E33, l24=L24B_)
    out['A'] = a_
    for key, d, r, S2 in cells_:
        sg = dip_state(ct, 0, 0, d, r, S2, ex0)
        st = [sg[0]] + sg[:-1]
        sti = stA if S2 else ['Q'] * len(st)
        out[key] = run3(cq, ct, ci, st, st, YRB, MAYB, SC40, K0, E33, l24=L24B_) + (st[E33] == 'T', sum(1 for t in range(K0, E33 + 1) if st[t] == 'T') / (E33 - K0 + 1))
        out[key + 'i'] = run3(cq, ct, ci, sti, st, YRB, MAYB, SC40, K0, E33, l24=L24B_)
    if pid < 20:
        r0 = run(cq, cq, ci, hq, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33], dd_end=E33, l24=L24B_)
        out['chk'] = (abs(r0['ev'][E33][0] - a_[0]), abs(r0['mdd'] - a_[1]), abs(r0['m24'] - a_[2]))
    return (pid, Lb), out


J25 = [('25 현행(8월 룰)', '13.46%', '-18.4%', '0.73'), ('25 (a) VIX≥30 3배 기본', '5.98%', '-99.9%', '0.06'),
       ('25 (a) VIX≥35 3배 기본', '21.22%', '-96.1%', '0.22'), ('25 (a) VIX≥40 3배 기본', '18.78%', '-96.1%', '0.20')]


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j47 = _json.load(open(BASE_DIR / 'STAGE47_allocation_h2h.json', encoding='utf-8'))
    # ---------------------------------------------------------------- 시험: 신호 · 곡선
    _pos = {d: i for i, d in enumerate(IX)}
    addt('^NDX 달력 8월 룰 신호 = QQQ 달력 EXP(46 · 47단계) 다른 날 수', sum(1 for i, d in enumerate(DS) if EXI[_pos[d]] != EXP_Q[i]), 0, 0)
    eqA99, eqB99 = ref('p99')
    addt('1999-04~ A CAGR = 47단계 A (1e-9)', mets(eqA99, PER['p99']['i0'])['cagr'], j47['lump']['A']['cagr'], 1e-9)
    # ---------------------------------------------------------------- 합성 vs 실물
    def cagr_between(c, i, j):
        return (c[j] / c[i]) ** (365.25 / (IX[j] - IX[i]).days) - 1
    SYN = {'from': str(IX[I10]), 'to': str(IX[-1]),
           'tqqq_real': cagr_between(TR, I10, NI - 1), 'tqqq_syn': cagr_between(T3, I10, NI - 1), 'tqqq_synP': cagr_between(T3P, I10, NI - 1),
           'qqq_real': cagr_between(QR, I10, NI - 1), 'qqq_syn': cagr_between(Q1, I10, NI - 1), 'yearly': []}
    for y in range(IX[I10].year + 1, IX[-1].year + 1):
        a = bisect_left(IX, D(y, 1, 1)) - 1
        b = bisect_right(IX, D(y, 12, 31)) - 1
        if a < I10:
            continue
        SYN['yearly'].append((y, TR[b] / TR[a] - 1, T3[b] / T3[a] - 1))
    SYN['ok'] = abs(SYN['tqqq_syn'] - SYN['tqqq_real']) <= 0.01
    # ---------------------------------------------------------------- 격자
    REF, GRID, PLAT = {}, {}, {}
    for pk, P in PER.items():
        i0 = P['i0']
        eqA, eqB = ref(pk)
        REF[pk] = {'A': mets(eqA, i0), 'B': mets(eqB, i0), 'from': str(IX[i0]), 'to': str(IX[-1])}
        for S2 in (False, True):
            sk = 'S2' if S2 else 'S1'
            g = {(d, r): cell(pk, d, r, S2)[0] for d in DGRID for r in RGRID}
            cal = {k: v['calmar'] for k, v in g.items()}
            pl, ncomp, pick = plateau2(cal, DGRID, RGRID, REF[pk]['A']['calmar'])
            okc = [k for k, v in cal.items() if v is not None]
            best = max(okc, key=lambda k: cal[k])
            GRID[(sk, pk)] = g
            PLAT[(sk, pk)] = {'cells': sorted(pl), 'n_comps': ncomp, 'pick': pick, 'best': best, 'n_ge_A': sum(1 for k in okc if cal[k] >= REF[pk]['A']['calmar'])}
    print('격자 완료', elapsed())
    PICK = {}
    for sk in ('S1', 'S2'):
        p85, p10 = PLAT[(sk, 'p85')]['pick'], PLAT[(sk, 'p10')]['pick']
        if p85 is not None:
            PICK[sk] = (p85, '1985~ 합성 고원 가운데 칸')
        elif p10 is not None:
            PICK[sk] = (p10, '1985~ 고원 없음 → 2010~ 실물 고원 가운데 칸(참고)')
        else:
            PICK[sk] = (PLAT[(sk, 'p85')]['best'], '두 기간 모두 고원 없음 → 1985~ 합성 가장 나은 칸(참고)')
    # ---------------------------------------------------------------- 발동 장부 (1985~ 합성)
    def ledger(d, r):
        ev = []
        dip_state(T3, 0, 0, d, r, False, EXI, ev)
        rows = []
        for e in ev:
            b = e['t'] + 1
            if b >= NI:
                continue
            xe = e['x'] + 1 if e['x'] is not None and e['x'] + 1 < NI else None
            end = xe if xe is not None else NI - 1
            mn = min(T3[b:end + 1]) / T3[b] - 1
            yrs = (IX[end] - IX[b]).days / 365.25
            rows.append({'buy': str(IX[b]), 'dd': e['dd'], 'more': mn, 'back': str(IX[xe]) if xe is not None else None, 'yrs': yrs,
                         'vsq': (T3[end] / T3[b]) / (Q1[end] / Q1[b]) - 1, 'P_day': None})
        n80 = sum(1 for x in rows if x['more'] <= -0.80)
        n5 = sum(1 for x in rows if x['yrs'] > 5 and (x['back'] is None or x['yrs'] > 5))
        return rows, n80, n5
    LEDG = {(50, 1.0): ledger(50, 1.0)}
    for sk in ('S1', 'S2'):
        LEDG[PICK[sk][0]] = ledger(*PICK[sk][0])
    # ---------------------------------------------------------------- 고른 칸: 1999~ 합성 거치 · 구간 · 적립
    i99 = PER['p99']['i0']
    to_ds = lambda eq: [eq[_pos[d] - i99] for d in DS]
    STEP4 = {}
    vA = [x for x, _ in dca_windows([to_ds(eqA99)], (1.0,))]
    DCA_A = {'worst': min(vA), 'p10': q(vA, .1), 'p50': q(vA, .5)}
    addt('A 7년 적립 최악 = 47단계 A (상대 1e-9)', DCA_A['worst'], j47['dca']['A']['worst'], 1e-9 * DCA_A['worst'])

    def seg(eq, a, b):
        ia, ib = max(i99, bisect_left(IX, a)), bisect_right(IX, b) - 1
        s = eq[ia - i99:ib - i99 + 1]
        pk_, m_ = s[0], 0.0
        for v in s:
            pk_ = max(pk_, v)
            m_ = min(m_, v / pk_ - 1)
        return m_
    SEG_A = seg(eqA99, D(1999, 4, 1), D(2006, 6, 30))
    for sk in ('S1', 'S2'):
        d, r = PICK[sk][0]
        m, eq, sig = cell('p99', d, r, sk == 'S2')
        v = [x for x, _ in dca_windows([to_ds(eq)], (1.0,))]
        STEP4[sk] = {'m': m, 'seg': seg(eq, D(1999, 4, 1), D(2006, 6, 30)), 'dca': {'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5)}}
    # ---------------------------------------------------------------- 세후 부트스트랩 (1999~ 합성 풀)
    blocks()
    cells_ = [(sk, *PICK[sk][0], sk == 'S2') for sk in ('S1', 'S2')] + [('S1r', 50, 1.0, False), ('S2r', 50, 1.0, True)]
    for sk in ('S1r', 'S2r'):
        m, eq, sig = cell('p99', 50, 1.0, sk == 'S2r')
        v = [x for x, _ in dca_windows([to_ds(eq)], (1.0,))]
        STEP4[sk] = {'m': m, 'seg': seg(eq, D(1999, 4, 1), D(2006, 6, 30)), 'dca': {'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5)}}
    args = [(i, Lb, cells_) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot50, args, chunksize=8))
    else:
        BR = dict(boot50(a) for a in args)
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT = {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        BT[Lb] = {}
        for k in ('A', 'S1', 'S2', 'S1i', 'S2i', 'S1r', 'S2r', 'S1ri', 'S2ri'):
            ev_ = [r[k][0] for r in rs_]
            BT[Lb][k] = {'succ': pr(ev_, lambda z: z >= NEED35), 'below': pr(ev_, lambda z: z < PRIN40), 'p10': q(ev_, .1), 'p50': q(ev_, .5),
                         'l24_50': pr([r[k][2] for r in rs_], lambda z: z <= -0.5)}
            if k in ('S1', 'S2', 'S1r', 'S2r'):
                BT[Lb][k]['endT_50'] = pr(rs_, lambda r: r[k][4] and r[k][3] <= -0.5)
                BT[Lb][k]['endT'] = pr(rs_, lambda r: r[k][4])
                BT[Lb][k]['tshare'] = sum(r[k][5] for r in rs_) / len(rs_)
        zs = [r['chk'] for r in rs_ if 'chk' in r]
        addt(f"블록 {Lb}: run3(8월 룰 상태) = 45단계 run 세후 (경로 {len(zs)}개 · 최대 차 · 원)", max(z[0] for z in zs), 0.0, 1e-3)
        addt(f"블록 {Lb}: run3 MDD · 마지막 24개월 MDD = run (최대 차)", max(max(z[1], z[2]) for z in zs), 0.0, 1e-12)
    if not SAMPLE:
        addt('블록 252 A 세후 도달 = 45단계 22.4% (json)', BT[BLOCK]['A']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('블록 252 A 원금 손실 = 45단계 4.0% (json)', BT[BLOCK]['A']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    # ---------------------------------------------------------------- 판정
    JUD = {}
    for sk in ('S1', 'S2'):
        b2 = BT[BLOCK]
        ds_ = b2[sk]['succ'] - b2['A']['succ']
        db_ = b2[sk]['below'] - b2['A']['below']
        ca, cb = ds_ >= 0.05 - 1e-12, db_ <= 0.02 + 1e-12
        cc = STEP4[sk]['dca']['worst'] >= 0.9 * DCA_A['worst']
        cd = PLAT[(sk, 'p85')]['pick'] is not None and PLAT[(sk, 'p10')]['pick'] is not None
        ok = ca and cb and cc and cd
        fails = [k for k, z in (('a', ca), ('b', cb), ('c', cc), ('d', cd)) if not z]
        d, r = PICK[sk][0]
        JUD[sk] = {'ok': ok, 'crit': {'a': ca, 'b': cb, 'c': cc, 'd': cd}, 'd_succ': ds_, 'd_below': db_,
                   'line': f"{sk} {'채택 후보' if ok else '기각'} — 고른 칸 d={d}% · r={r:g}({PICK[sk][1]}) · a {ds_*100:+.1f}%p · b {db_*100:+.1f}%p · c {STEP4[sk]['dca']['worst']/DCA_A['worst']:.3f} · "
                           f"d 고원 1985~ {'있음' if PLAT[(sk, 'p85')]['pick'] is not None else '없음'} · 2010~ {'있음' if PLAT[(sk, 'p10')]['pick'] is not None else '없음'}" + (f" → 미달 {', '.join(fails)}" if fails else '')}
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    npass = sum(t['ok'] for t in TEST)
    L = ['# 50단계. TQQQ 폭락 매수 — 전고점 대비 d% 빠지면 QQQ → TQQQ, P × r 회복하면 QQQ 로', '',
         f"**{JUD['S1']['line']}**  ", f"**{JUD['S2']['line']}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {IX[-1]} · 체결 신호 다음 날 종가 · 왕복 0.1%(QQQ↔TQQQ 는 팔고 사서 두 번) · 현금 달러 발행어음 · 부트스트랩 {NB}경로 × 블록 252 · 504 · **측정만 · 봇 · 룰 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록(수정본, A = QQQ + 8월 룰 대비, 모두 만족해야 "채택 후보"): a 도달 +5%p 이상 · b 원금손실 +2%p 넘게 나빠지지 않음 · c 7년 적립 최악 A 의 90% 이상 · d 고원이 1985~ 합성과 2010~ 실물 양쪽에 있음. '
         '보고만: 1999-04~2006-06 MDD 차 · 발동 장부 요약 · 2033 말 TQQQ 보유 + −50% 이하 경로 비율. 보류 없음.', '',
         '## 합성 3배 vs 실물 TQQQ', '',
         f"합성 3배 일수익 = 3 × 지수 총수익 − 2 × (DTB3 + 0.6%p)/252 − 0.95%/252 (37단계 방식). 지수 총수익 = 1999-04~ QQQ 수정종가 + 0.2%/252, 그 전(1985-10 ~ 1999-03) ^NDX 가격지수(배당 자료 없음 — 그만큼 낮게 잡힘).", '',
         '| 항목 | 2010-02-11 ~ ' + SYN['to'] + ' CAGR |', '|---|---|',
         f"| 실물 TQQQ (수정종가) | {pc_(SYN['tqqq_real'])} |",
         f"| 합성 3배 (총수익판 — 이번에 씀) | {pc_(SYN['tqqq_syn'])} (차 {pp_(SYN['tqqq_syn'] - SYN['tqqq_real'])}) → **{'1%p 이내' if SYN['ok'] else '1%p 넘음'}** |",
         f"| 참고: 합성 3배 가격지수판 | {pc_(SYN['tqqq_synP'])} (차 {pp_(SYN['tqqq_synP'] - SYN['tqqq_real'])}) |",
         f"| 실물 QQQ / 합성 1배 | {pc_(SYN['qqq_real'])} / {pc_(SYN['qqq_syn'])} |", '',
         '<details><summary>연도별 실물 · 합성 TQQQ</summary>', '', '| 해 | 실물 | 합성 | 차 |', '|---|---|---|---|']
    for y, a, b in SYN['yearly']:
        L.append(f"| {y} | {pc_(a)} | {pc_(b)} | {pp_(b - a)} |")
    L += ['', '</details>', '', '## 비교 기준', '', '| 기간 | A CAGR · MDD · Calmar | B CAGR · MDD · Calmar |', '|---|---|---|']
    for pk, P in PER.items():
        a, b = REF[pk]['A'], REF[pk]['B']
        L.append(f"| {P['name']} ({REF[pk]['from']} ~ {REF[pk]['to']}) | {pc_(a['cagr'])} · {pc_(a['mdd'])} · **{f2(a['calmar'])}** | {pc_(b['cagr'])} · {pc_(b['mdd'])} · {f2(b['calmar'])} |")
    L += ['', '## 격자 · 고원 (Calmar · d 가로 · r 세로 · 굵게 = A 이상 · ▲ 고원 · ◎ 고른 칸)', '']
    for sk in ('S1', 'S2'):
        L += [f"### {sk} — {'규칙 그대로(8월 룰 없음)' if sk == 'S1' else 'QQQ 구간 8월 룰 + 방어 중에도 TQQQ 발동'}", '']
        for pk, P in PER.items():
            PL, g = PLAT[(sk, pk)], GRID[(sk, pk)]
            thr = REF[pk]['A']['calmar']
            L += [f"**{P['name']}** — A Calmar {f2(thr)} · A 이상 칸 {PL['n_ge_A']} / 30 · " + (f"고원 가운데 d={PL['pick'][0]} · r={PL['pick'][1]:g}" if PL['pick'] else '**고원 없음**') +
                  f" · 가장 나은 칸 d={PL['best'][0]} · r={PL['best'][1]:g} (Calmar {f2(g[PL['best']]['calmar'])} · CAGR {pc_(g[PL['best']]['cagr'])} · MDD {pc_(g[PL['best']]['mdd'])})", '']
            L += heat2({k: v['calmar'] for k, v in g.items()}, thr, set(PL['cells']), PL['pick'])
            L += ['', '<details><summary>칸별 CAGR · MDD · Calmar · TQQQ 보유 일수 · 발동 횟수</summary>', '',
                  '| d | r | CAGR | MDD | Calmar | TQQQ 보유 | 발동 |', '|---|---|---|---|---|---|---|']
            for d in DGRID:
                for r in RGRID:
                    c = g[(d, r)]
                    L.append(f"| {d}% | {r:g} | {pc_(c['cagr'])} | {pc_(c['mdd'])} | {f2(c['calmar'])} | {pc_(c['tshare'])} | {c['ntrig']} |")
            L += ['', '</details>', '']
    L += ['## 발동 장부 (1985~ 합성 · 같은 발동은 S1 · S2 공통)', '']
    for key, (rows, n80, n5) in LEDG.items():
        d, r = key
        tag = ' · '.join([f"{sk} 고른 칸" for sk in ('S1', 'S2') if PICK[sk][0] == key] + (['기준 d=50 · r=1.0'] if key == (50, 1.0) else []))
        L += [f"### d={d}% · r={r:g} ({tag}) — 발동 {len(rows)}회 중 추가 −80% 이상 {n80}회, 5년 내 미회복 {n5}회", '',
              '| 매수일 | 매수 시 낙폭 | 매수 뒤 추가 최대 낙폭 | QQQ 로 돌아온 날 | QQQ 만 들었을 때 대비 |', '|---|---|---|---|---|']
        for x in rows:
            back = x['back'] if x['back'] else f"미회복 · 현재까지 {x['yrs']:.1f}년"
            L.append(f"| {x['buy']} | −{x['dd']*100:.0f}% | {pc_(x['more'])} | {back} | {pp_(x['vsq']).replace('%p', '%')} |")
        L.append('')
    L += ['## 고른 칸 — 우리 기준 (1999~ 합성 · 세후 부트스트랩)', '',
          '| | 고른 칸 | CAGR · MDD · Calmar (1999-04~) | 1999-04~2006-06 MDD (보고만) | 7년 적립 최악 / 하위10% / 중앙 | 도달 | 원금손실 | 마지막 24개월 −50% | 2033 말 TQQQ + −50% 이하 (보고만) | 504일 블록 도달 · 원금손실 | ISA 는 QQQ 유지 시 도달 · 원금손실 |',
          '|---|---|---|---|---|---|---|---|---|---|---|']
    mA = REF['p99']['A']
    L.append(f"| A 8월 룰 | — | {pc_(mA['cagr'])} · {pc_(mA['mdd'])} · {f2(mA['calmar'])} | {pc_(SEG_A)} | {eok(DCA_A['worst'])} / {eok(DCA_A['p10'])} / {eok(DCA_A['p50'])} | **{pc_(BT[BLOCK]['A']['succ'])}** | {pc_(BT[BLOCK]['A']['below'])} | {pc_(BT[BLOCK]['A']['l24_50'])} | — | {pc_(BT[504]['A']['succ'])} · {pc_(BT[504]['A']['below'])} | — |")
    for sk in ('S1', 'S2'):
        S4, b2 = STEP4[sk], BT[BLOCK]
        d, r = PICK[sk][0]
        L.append(f"| {sk} | d={d}% · r={r:g} | {pc_(S4['m']['cagr'])} · {pc_(S4['m']['mdd'])} · {f2(S4['m']['calmar'])} | {pc_(S4['seg'])} | {eok(S4['dca']['worst'])} / {eok(S4['dca']['p10'])} / {eok(S4['dca']['p50'])} | "
                 f"**{pc_(b2[sk]['succ'])}** | {pc_(b2[sk]['below'])} | {pc_(b2[sk]['l24_50'])} | {pc_(b2[sk]['endT_50'])} (TQQQ 로 끝 {pc_(b2[sk]['endT'])}) | {pc_(BT[504][sk]['succ'])} · {pc_(BT[504][sk]['below'])} | {pc_(b2[sk + 'i']['succ'])} · {pc_(b2[sk + 'i']['below'])} |")
    L += ['', '## 보충 (11/23 지시) — 기준 칸 d=50% · r=1.0 세후 부트스트랩 (판정에는 안 씀)', '',
          '같은 1,000경로 · 같은 세후 엔진. "ISA 는 QQQ 유지" = 실제로 ISA 에서 3배를 살 수 없으므로 ISA 몫은 QQQ(S2 는 8월 룰)로 두고 해외 계좌만 갈아탐. 7년 적립 = 1999~ 합성 실제 경로(세전, 계좌 구분 없음).', '',
          '| | 도달 (ISA QQQ 유지) | 원금손실 (ISA QQQ 유지) | 도달 · 원금손실 (ISA 도 갈아탐) | 504일 블록 도달 · 원금손실 (ISA 도 갈아탐) | 7년 적립 최악 | 7년 적립 중앙 | 1999-04~ CAGR · MDD · Calmar |',
          '|---|---|---|---|---|---|---|---|',
          f"| A 8월 룰 | **{pc_(BT[BLOCK]['A']['succ'])}** | {pc_(BT[BLOCK]['A']['below'])} | {pc_(BT[BLOCK]['A']['succ'])} · {pc_(BT[BLOCK]['A']['below'])} | {pc_(BT[504]['A']['succ'])} · {pc_(BT[504]['A']['below'])} | {eok(DCA_A['worst'])} | {eok(DCA_A['p50'])} | {pc_(mA['cagr'])} · {pc_(mA['mdd'])} · {f2(mA['calmar'])} |"]
    for sk, nm in (('S1r', 'S1 d=50 · r=1.0'), ('S2r', 'S2 d=50 · r=1.0')):
        S4, b2 = STEP4[sk], BT[BLOCK]
        L.append(f"| {nm} | **{pc_(b2[sk + 'i']['succ'])}** | {pc_(b2[sk + 'i']['below'])} | {pc_(b2[sk]['succ'])} · {pc_(b2[sk]['below'])} | {pc_(BT[504][sk]['succ'])} · {pc_(BT[504][sk]['below'])} | "
                 f"{eok(S4['dca']['worst'])} | {eok(S4['dca']['p50'])} | {pc_(S4['m']['cagr'])} · {pc_(S4['m']['mdd'])} · {f2(S4['m']['calmar'])} |")
    L += ['', '## 판정 항목', '', '| | a 도달 차 (≥ +5%p) | b 원금손실 차 (≤ +2%p) | c 적립 최악 ÷ A (≥ 0.90) | d 고원 1985~ · 2010~ | (보고만) 1999-04~2006-06 MDD − A | 판정 |', '|---|---|---|---|---|---|---|']
    for sk in ('S1', 'S2'):
        J, ok_ = JUD[sk], (lambda b: '통과' if b else '미달')
        L.append(f"| {sk} | {pp_(J['d_succ'])} {ok_(J['crit']['a'])} | {pp_(J['d_below'])} {ok_(J['crit']['b'])} | {STEP4[sk]['dca']['worst']/DCA_A['worst']:.3f} {ok_(J['crit']['c'])} | "
                 f"{'있음' if PLAT[(sk, 'p85')]['pick'] is not None else '없음'} · {'있음' if PLAT[(sk, 'p10')]['pick'] is not None else '없음'} {ok_(J['crit']['d'])} | {pp_(STEP4[sk]['seg'] - SEG_A)} | **{'채택 후보' if J['ok'] else '기각'}** |")
    L += ['', '## S2 옆에 25단계(공포 때 3배 매수) 숫자', '',
          '25단계 = 8월 룰 방어 중 RSI14 < 30 + VIX 조건 → 3배 전량, ^NDX 전고점(252일) 회복 때 QQQ. 1999-04~ · 비용 0 · 이자 0 · 3배 = ^NDX 가격 × 3(보수 · 금리 0, 실제보다 유리).', '',
          '| 줄 | CAGR | MDD | Calmar |', '|---|---|---|---|']
    for row in J25:
        L.append('| ' + ' | '.join(row) + ' |')
    S4 = STEP4['S2']
    L.append(f"| **50 S2 d={PICK['S2'][0][0]}% · r={PICK['S2'][0][1]:g}** (왕복 0.1% · 발행어음 · 3배 보수 · 금리 반영) | {pc_(S4['m']['cagr'])} | {pc_(S4['m']['mdd'])} | {f2(S4['m']['calmar'])} |")
    L += ['', '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **1985-10 ~ 1999-03 지수 수익 = ^NDX 가격지수**(배당 자료 없음). 그 구간 합성 1배 · 3배는 배당만큼 낮게 잡힘. 1999-04~ 는 37단계와 같은 총수익판.',
          '2. **8월 룰의 HY 다리는 1997년(HY 자료 시작 1996-12-31 + 126일) 전에는 없음** — 1985~ 기간의 A 와 S2 는 그 전까지 200일선 다리만으로 움직임. 200일선은 1986-07 부터.',
          '3. **전고점** = 합성 기간은 1985-10 부터 그날까지 합성 TQQQ 최고 종가(1999-04~ 기간도 1985~ 역사 포함), 실물 기간은 2010-02-11 상장 뒤 실물 최고 종가.',
          '4. **다시 발동** = 발동 뒤 TQQQ 낙폭이 d 아래인 날(QQQ 로 되판 날 포함)이 한 번 있어야 다시 발동. 1 − r < d 인 칸은 글자 그대로와 같고, 1 − r ≥ d 인 6칸(d=30 · r 0.5~0.7, d=40 · r 0.5~0.6, d=50 · r 0.5)만 "P × r 에서 판 다음 날 다시 사는 것"을 막음. 이 6칸은 산 날 이미 TQQQ ≥ P × r 인 경우가 많아 하루 들고 바로 QQQ 로 돌아오는 칸(격자의 성질, 해석 주의). 시작일 낙폭이 d 이상이면 시작일에 발동.',
          '5. **격자 성적은 세전 · 거치식 1억**(왕복 0.1%, QQQ ↔ TQQQ 는 팔고 사서 두 번). 갈아탈 때 세금은 세후 부트스트랩(run3)에서 반영: 해외 계좌 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말.',
          '6. **ISA 몫도 같이 갈아탄다고 봄(주 계산)**. 실제로는 국내 상장 3배 나스닥 ETF 가 없어 ISA 에서 TQQQ 를 못 삼 → "ISA 는 QQQ 유지(S2 는 8월 룰)" 판을 같은 표에 참고로 둠.',
          '7. **고른 칸** = 1985~ 합성 고원 가운데 칸(판정 d 의 기간, 가장 긴 자료). 없으면 2010~ 실물 고원 가운데, 둘 다 없으면 1985~ 가장 나은 칸을 참고로 잼.',
          '8. **"2033 말 TQQQ 보유 + −50% 이하"** = 2033 말 상태가 TQQQ 이고 그날 계좌 낙폭(돈 흐름 반영 고점 대비)이 −50% 이하. **"마지막 24개월 −50%"** = 2032-01 ~ 2033-12 사이 같은 낙폭이 한 번이라도 −50% 이하.',
          '9. **발동 장부 "QQQ 대비"** = 매수 체결일 → QQQ 로 돌아온 체결일(미회복이면 자료 끝) 동안 합성 TQQQ 수익 ÷ 합성 QQQ 수익 − 1. "5년 내 미회복" = 매수 뒤 5년 넘게 돌아오지 못한 발동(아직 5년이 안 된 미회복은 세지 않음).',
          '10. **부트스트랩 경로의 전고점** = 경로 시작(예열 1년 포함)부터. 블록 풀은 1999-04~ QQQ(45 · 46 · 47단계와 같은 1,000경로).', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE50_sample.md' if SAMPLE else 'STAGE50_tqqq_dip.md')
    write_md(OUT, L)
    _json.dump({'judge': JUD, 'pick': PICK, 'syn': SYN, 'ref': REF, 'grid': {f"{sk}|{pk}": {f"{d},{r}": v for (d, r), v in g.items()} for (sk, pk), g in GRID.items()},
                'plateau': {f"{sk}|{pk}": v for (sk, pk), v in PLAT.items()}, 'ledger': {f"{d},{r}": {'rows': v[0], 'n80': v[1], 'n5': v[2]} for (d, r), v in LEDG.items()},
                'step4': STEP4, 'dca_A': DCA_A, 'seg_A': SEG_A, 'boot': {str(k): v for k, v in BT.items()}, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE50_sample.json' if SAMPLE else 'STAGE50_tqqq_dip.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for sk in ('S1', 'S2'):
        print(JUD[sk]['line'])
    for k, v in PLAT.items():
        print(k, v['pick'], v['best'], v['n_ge_A'])
    print('합성', SYN['tqqq_real'], SYN['tqqq_syn'])
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
