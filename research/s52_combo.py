# -*- coding: utf-8 -*-
"""52단계. 가 = 49단계 격자 보완(넓힌 격자 · 상위 10칸 · 90% 이상이면 1 간격 재측정)
나 = A(QQQ + 8월 룰) 위에 TQQQ 갈아타기: 매수 ① 낙폭 ≥ d ② 공포탐욕 ≤ x ③ VIX ≥ v ④ 8월 룰 상관없음/공격만 · 매도 ⑤ TQQQ ≥ P × r ⑥ 공포탐욕 ≥ y ⑦ (공격만 판) 룰 방어면 현금.
체결 · 세금 · 적립 = 50단계(run3) · ISA 몫은 QQQ 유지(8월 룰). 측정만.
사용: py -3.11 -B s52_combo.py [--sample] [--workers N]"""
import sys
import itertools
import json as _json
from multiprocessing import Pool
from s50_tqqq_dip import *
from s50_tqqq_dip import bisect_left, bisect_right, _csv
import s49_grid as G49

# ================================================================ 공통 자료 (^NDX 달력 IX)
_V = {}
with open(DATA / '_VIX.csv', encoding='utf-8') as f:
    for r in _csv.DictReader(f):
        _V[D.fromisoformat(r['date'])] = float(r['close'])
VIX_I = ffill_lookup(_V, IX, None)
VIX_DS = ffill_lookup(_V, DS, None)
FGA_I = [G49.APX.get(d) for d in IX]
FGP_I = [G49.PUB.get(d) for d in IX]
I11 = bisect_left(IX, D(2011, 1, 3))
I99 = PER['p99']['i0']
P52 = {
    'p99': dict(name='1999-04~ (근사 공포탐욕 · 합성 TQQQ)', i0=I99, j0=0, Q=Q1, T=T3, fg=FGA_I, mx=lambda x: G49.map_x(x)[0], my=lambda y: G49.map_y(y)[0]),
    'p11': dict(name='2011-01~ (공개본 공포탐욕 · 실물 TQQQ)', i0=I11, j0=I10, Q=QR, T=TR, fg=FGP_I, mx=lambda x: x, my=lambda y: y),
}
LV = {'d': [40, 50, 60, 70], 'x': [10, 20, 30, None], 'v': [None, 30, 40], 'att': [False, True], 'r': [0.7, 0.85, 1.0], 'y': [70, 85, None]}
OFF = {'x': None, 'v': None, 'att': False, 'y': None}
KEYS = ['d', 'x', 'v', 'att', 'r', 'y']
SWNAME = {'d': '① TQQQ 낙폭 ≥ d', 'x': '② 공포탐욕 ≤ x', 'v': '③ VIX ≥ v', 'att': '④ 8월 룰 공격만', 'r': '⑤ TQQQ ≥ P × r', 'y': '⑥ 공포탐욕 ≥ y 조기 매도'}
SEG0, SEG1 = D(1999, 4, 1), D(2006, 6, 30)


def lvs(k, v):
    if v is None:
        return '없음'
    if k == 'att':
        return '공격만' if v else '상관없음'
    return f"{v:g}"


def c52_state(T, fg, vx, ex, i0, j0, c, xa, ya, ev=None):
    """t 종가 신호 'Q' · 'C' · 'T'. 무장: 발동 뒤 낙폭 < d 인 날 또는 8월 룰 재매수일(방어 → 공격)이 오면 다시 발동 가능."""
    n = len(T)
    sig = [None] * n
    mx = max(T[j0:i0 + 1])
    held = 'Q' if ex[i0] else 'C'
    armed, P = True, None
    dth = c['d'] / 100
    for t in range(i0, n):
        mx = max(mx, T[t])
        dd = 1 - T[t] / mx
        f = fg[t]
        if held == 'T':
            why = None
            if T[t] >= P * c['r']:
                why = 'P×r'
            elif ya is not None and f is not None and f >= ya:
                why = '탐욕'
            elif c['att'] and not ex[t]:
                why = '룰 방어'
            if why:
                held = 'Q' if ex[t] else 'C'
                armed = dd < dth
                if ev is not None:
                    ev[-1].update(x=t, why=why)
        else:
            held = 'Q' if ex[t] else 'C'
            if not armed and (dd < dth or (t > i0 and ex[t] and not ex[t - 1])):
                armed = True
            if (armed and dd >= dth and (xa is None or (f is not None and f <= xa)) and (c['v'] is None or (vx[t] is not None and vx[t] >= c['v']))
                    and (not c['att'] or ex[t])):
                held, P, armed = 'T', mx, False
                if ev is not None:
                    ev.append({'t': t, 'dd': dd, 'P': P, 'x': None, 'why': None, 'fg': f, 'vix': vx[t]})
        sig[t] = held
    return sig


def thr52(pk, c):
    P = P52[pk]
    return (None if c['x'] is None else P['mx'](c['x'])), (None if c['y'] is None else P['my'](c['y']))


def seg_mdd_i(eq, i0, a, b):
    ia, ib = max(i0, bisect_left(IX, a)), bisect_right(IX, b) - 1
    if ib <= ia:
        return None
    s = eq[ia - i0:ib - i0 + 1]
    pk_, m_ = s[0], 0.0
    for v in s:
        pk_ = max(pk_, v)
        m_ = min(m_, v / pk_ - 1)
    return m_


def run52(pk, c, ev=None, mask=None):
    P = P52[pk]
    xa, ya = thr52(pk, c)
    sig = c52_state(P['T'], P['fg'], VIX_I, EXI, P['i0'], P['j0'], c, xa, ya, ev)
    if mask is not None:
        sig = [('Q' if EXI[t] else 'C') if (mask[0] <= t <= mask[1] and s == 'T') else s for t, s in enumerate(sig)]
    eq, tsh = sim3(sig, P['i0'], P['Q'], P['T'], 'Q' if EXI[P['i0']] else 'C')
    m = mets(eq, P['i0'])
    m['seg'] = seg_mdd_i(eq, P['i0'], SEG0, SEG1)
    m['tshare'] = tsh
    m['ntrig'] = sum(1 for t in range(P['i0'] + 1, NI) if sig[t] == 'T' and sig[t - 1] != 'T')
    return m, eq, sig


def ckey(c):
    return '|'.join(f"{k}={lvs(k, c[k])}" for k in KEYS)


# ---------------------------------------------------------------- 고원 (남은 축 전부, 이웃 = 각 축 ±1 칸 안의 있는 칸)
def plateau_nd(cal, axes, thr):
    names = list(axes)
    idx = {k: {v: i for i, v in enumerate(axes[k])} for k in names}
    cells = list(cal)

    def nbrs(c):
        out = []
        for delta in itertools.product((-1, 0, 1), repeat=len(names)):
            if not any(delta):
                continue
            ok, nc = True, dict(c)
            for k, dl in zip(names, delta):
                j = idx[k][c[k]] + dl
                if j < 0 or j >= len(axes[k]):
                    ok = False
                    break
                nc[k] = axes[k][j]
            if ok:
                out.append(tuple(nc[k] for k in names))
        return out
    P = set()
    for ct in cells:
        c = dict(zip(names, ct))
        v = cal[ct]
        if v is None or v < thr:
            continue
        nb = [cal[n] for n in nbrs(c)]
        if all(x is not None and x >= thr and x >= 0.9 * v for x in nb):
            P.add(ct)
    comps, seen = [], set()
    for s in sorted(P, key=str):
        if s in seen:
            continue
        st, comp = [s], []
        seen.add(s)
        while st:
            u = st.pop()
            comp.append(u)
            for w in nbrs(dict(zip(names, u))):
                if w in P and w not in seen:
                    seen.add(w)
                    st.append(w)
        comps.append(comp)
    if not comps:
        return P, 0, None
    best = max(comps, key=lambda cp: (len(cp), sum(cal[u] for u in cp) / len(cp)))
    cen = [sum(idx[k][u[i]] for u in best) / len(best) for i, k in enumerate(names)]
    pick = min(best, key=lambda u: (sum((idx[k][u[i]] - cen[i]) ** 2 for i, k in enumerate(names)), -cal[u]))
    return P, len(comps), pick


# ---------------------------------------------------------------- 부트스트랩
def boot52(arg):
    pid, Lb, c, xa, ya = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    fgp = G49.path_fg(js, Lb)
    vxp = G49.path_fg(js, Lb, VIX_DS)
    cq, ct = synth(adj, rt, 1), synth3(adj, rt)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq = path_signals(close, hy)
    ex0 = hq[1:] + [hq[-1]]
    stA = ['Q' if h else 'C' for h in hq]
    a_ = run3(cq, ct, ci, stA, stA, YRB, MAYB, SC40, K0, E33, l24=L24B_)
    sg = c52_state(ct, fgp, vxp, ex0, 0, 0, c, xa, ya)
    st = [sg[0]] + sg[:-1]
    f_ = run3(cq, ct, ci, stA, st, YRB, MAYB, SC40, K0, E33, l24=L24B_)
    return (pid, Lb), {'A': a_, 'F': f_, 'endT': st[E33] == 'T', 'tsh': sum(1 for t in range(K0, E33 + 1) if st[t] == 'T') / (E33 - K0 + 1)}


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j47 = _json.load(open(BASE_DIR / 'STAGE47_allocation_h2h.json', encoding='utf-8'))
    j49 = _json.load(open(BASE_DIR / 'STAGE49_fear_greed.json', encoding='utf-8'))
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    # ================================================================ 가. 49단계 격자 보완
    GA = {}
    for pk in ('pub', 'apx'):
        P = G49.PERIODS[pk]
        Acal = j49['ref'][pk]['A']['calmar']

        def g49(x, y):
            xa = x if pk == 'pub' else G49.map_x(x)[0]
            ya = y if pk == 'pub' else G49.map_y(y)[0]
            sig = G49.fg_state(P['fg'], xa, ya, P['i0'])
            eq, tr, inv = G49.sim0(sig, P['i0'])
            m = G49.mets(eq, P['i0'])
            nb = sum(1 for _, a, b in tr if b == 1)
            if nb == 0:
                m['calmar'] = None
            m.update(nbuy=nb, inv=inv, xa=xa, ya=ya)
            return m
        if pk == 'apx':
            addt('49 격자 다시 계산 = 49단계 json (근사 x=25 · y=55 Calmar)', g49(25, 55)['calmar'], j49['grid']['apx']['25,55']['calmar'], 1e-12)
        wide = {(x, y): g49(x, y) for x in range(5, 51, 5) for y in range(45, 96, 5) if y > x}
        top = sorted([k for k in wide if wide[k]['calmar'] is not None], key=lambda k: -wide[k]['calmar'])[:10]
        near = [k for k in wide if wide[k]['calmar'] is not None and wide[k]['calmar'] >= 0.9 * Acal]
        fine = {}
        for (x0, y0) in near:
            for x in range(x0 - 4, x0 + 5):
                for y in range(y0 - 4, y0 + 5):
                    if 1 <= x < y <= 99 and (x, y) not in fine:
                        fine[(x, y)] = g49(x, y)
        GA[pk] = {'A': Acal, 'wide': wide, 'top': top, 'near': near, 'fine': fine,
                  'best_ratio': max(v['calmar'] for v in wide.values() if v['calmar'] is not None) / Acal}
    ga_line = ' · '.join(f"{G49.PERIODS[pk]['name']} 가장 나은 칸 x={GA[pk]['top'][0][0]} · y={GA[pk]['top'][0][1]} Calmar {GA[pk]['wide'][GA[pk]['top'][0]]['calmar']:.2f} = A {GA[pk]['A']:.2f} 의 {GA[pk]['best_ratio']*100:.0f}%" for pk in ('pub', 'apx'))
    if not any(GA[pk]['near'] for pk in GA):
        GA_LINE = f"가: 넓혀도 A 의 {max(GA[pk]['best_ratio'] for pk in GA)*100:.0f}% 이하 — 세분할 구역 없음 ({ga_line})"
    else:
        GA_LINE = f"가: A 의 90% 이상 칸 있음 → 1 간격 재측정 ({ga_line})"
    print(GA_LINE, elapsed())
    # ================================================================ 나. 결합 격자
    for pk in P52:
        sigA = ['Q' if e else 'C' for e in EXI]
    REFN = {}
    for pk, P in P52.items():
        sigA = ['Q' if e else 'C' for e in EXI]
        eqA, _ = sim3(sigA, P['i0'], P['Q'], P['T'], sigA[P['i0']])
        mA = mets(eqA, P['i0'])
        mA['seg'] = seg_mdd_i(eqA, P['i0'], SEG0, SEG1)
        REFN[pk] = {'A': mA, 'eq': eqA, 'from': str(IX[P['i0']])}
    addt('1999-04~ A Calmar = 47단계 A (1e-9)', REFN['p99']['A']['calmar'], j47['lump']['A']['calmar'], 1e-9)
    CELLS = [dict(zip(KEYS, vals)) for vals in itertools.product(*[LV[k] for k in KEYS])]
    GRID = {pk: {} for pk in P52}
    for pk in P52:
        for c in CELLS:
            m = run52(pk, c)[0]
            GRID[pk][tuple(c[k] for k in KEYS)] = m
    print('결합 격자', len(CELLS), elapsed())
    # (1) 주효과
    ME = {}
    for k in KEYS:
        ME[k] = {}
        for pk in P52:
            g = GRID[pk]
            rows = {}
            for lv in LV[k]:
                vals = [m for ct, m in g.items() if ct[KEYS.index(k)] == lv]
                cal = [m['calmar'] for m in vals if m['calmar'] is not None]
                rows[lv] = {'calmar': sum(cal) / len(cal) if cal else None, 'mdd': sum(m['mdd'] for m in vals) / len(vals),
                            'seg': (sum(m['seg'] for m in vals) / len(vals)) if pk == 'p99' else None, 'n': len(vals),
                            'tsh': sum(m['tshare'] for m in vals) / len(vals)}
            ME[k][pk] = rows
    KEEP = {}
    for k in OFF:
        gains = []
        for pk in P52:
            r0 = ME[k][pk][OFF[k]]['calmar']
            gains.append(max(ME[k][pk][lv]['calmar'] - r0 for lv in LV[k] if lv != OFF[k]))
        KEEP[k] = all(gg >= 0.05 for gg in gains)
    AX = {'d': LV['d'], 'r': LV['r']}
    for k in ('x', 'v', 'att', 'y'):
        if KEEP[k]:
            AX[k] = LV[k]
    # (2) 남은 축 고원
    def sub_cal(pk):
        out = {}
        for ct, m in GRID[pk].items():
            c = dict(zip(KEYS, ct))
            if all(c[k] == OFF[k] for k in OFF if k not in AX):
                out[tuple(c[k] for k in AX)] = m['calmar']
        return out
    PL = {}
    for pk in P52:
        cal = sub_cal(pk)
        pl, ncomp, pick = plateau_nd(cal, AX, REFN[pk]['A']['calmar'])
        best = max((k for k in cal if cal[k] is not None), key=lambda k: cal[k])
        PL[pk] = {'cal': cal, 'cells': pl, 'ncomp': ncomp, 'pick': pick, 'best': best, 'n_ge_A': sum(1 for v in cal.values() if v is not None and v >= REFN[pk]['A']['calmar'])}
    if PL['p99']['pick'] is not None:
        PICKT, PICK_WHY = PL['p99']['pick'], '1999~ 고원 가운데 칸'
    elif PL['p11']['pick'] is not None:
        PICKT, PICK_WHY = PL['p11']['pick'], '1999~ 고원 없음 → 2011~ 고원 가운데 칸(참고)'
    else:
        PICKT, PICK_WHY = PL['p99']['best'], '두 기간 모두 고원 없음 → 1999~ 가장 나은 칸(참고)'
    PC = dict(OFF)
    PC.update(dict(zip(AX, PICKT)))
    PC = {k: PC[k] for k in KEYS}
    # (4) 장부 · (5) 한 사건 빼기
    BOOK, ONE = {}, {}
    for pk, P in P52.items():
        ev = []
        m0, eq, sig = run52(pk, PC, ev)
        Qc, Tc = P['Q'], P['T']
        rows = []
        for e in ev:
            b = e['t'] + 1
            if b >= NI:
                continue
            xe = e['x'] + 1 if e['x'] is not None and e['x'] + 1 < NI else None
            end = xe if xe is not None else NI - 1
            rows.append({'sig': str(IX[e['t']]), 'buy': str(IX[b]), 'dd': e['dd'], 'fg': e['fg'], 'vix': e['vix'], 'rule': '공격' if EXI[e['t']] else '방어',
                         'more': min(Tc[b:end + 1]) / Tc[b] - 1, 'back': str(IX[xe]) if xe is not None else None, 'why': e['why'],
                         'yrs': (IX[end] - IX[b]).days / 365.25, 'vsq': (Tc[end] / Tc[b]) / (Qc[end] / Qc[b]) - 1, 'span': (e['t'], e['x'] if e['x'] is not None else NI - 1)})
        BOOK[pk] = rows
        thrA = REFN[pk]['A']['calmar']
        one = {'base': m0['calmar'], 'A': thrA}
        if rows:
            bi = max(rows, key=lambda r: r['vsq'])
            wi = min(rows, key=lambda r: r['vsq'])
            one['drop_best'] = (bi['buy'], run52(pk, PC, mask=bi['span'])[0]['calmar'])
            one['drop_worst'] = (wi['buy'], run52(pk, PC, mask=wi['span'])[0]['calmar'])
            one['keep'] = (m0['calmar'] or 0) >= thrA and (one['drop_best'][1] or 0) >= thrA and (one['drop_worst'][1] or 0) >= thrA
        else:
            one['keep'] = False
        ONE[pk] = one
    # (3) 세후 부트스트랩
    xa, ya = thr52('p99', PC)
    blocks()
    args = [(i, Lb, PC, xa, ya) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot52, args, chunksize=8))
    else:
        BR = dict(boot52(a) for a in args)
    print('부트스트랩', NB, elapsed())
    prf = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT = {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        BT[Lb] = {}
        for k in ('A', 'F'):
            ev_ = [r[k][0] for r in rs_]
            BT[Lb][k] = {'succ': prf(ev_, lambda z: z >= NEED35), 'below': prf(ev_, lambda z: z < PRIN40), 'p10': q(ev_, .1), 'p50': q(ev_, .5)}
        BT[Lb]['F']['endT50'] = prf(rs_, lambda r: r['endT'] and r['F'][3] <= -0.5)
        BT[Lb]['F']['tsh'] = sum(r['tsh'] for r in rs_) / len(rs_)
        BT[Lb]['pair'] = {'onlyF': prf(rs_, lambda r: r['F'][0] >= NEED35 > r['A'][0]), 'onlyA': prf(rs_, lambda r: r['A'][0] >= NEED35 > r['F'][0])}
    if not SAMPLE:
        addt('블록 252 A 세후 도달 = 45단계 22.4%', BT[BLOCK]['A']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('블록 252 A 원금손실 = 45단계 4.0%', BT[BLOCK]['A']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    # 7년 적립 (1999~ 실제 · 세전)
    _pos = {d: i for i, d in enumerate(IX)}
    to_ds = lambda eq: [eq[_pos[d] - I99] for d in DS]
    vA = [x for x, _ in dca_windows([to_ds(REFN['p99']['eq'])], (1.0,))]
    mF, eqF, _ = run52('p99', PC)
    vF = [x for x, _ in dca_windows([to_ds(eqF)], (1.0,))]
    DCA = {'A': {'worst': min(vA), 'p50': q(vA, .5)}, 'F': {'worst': min(vF), 'p50': q(vF, .5)}}
    # 판정
    FIX = [(j45['boot'][f'252|fix|{w}']['below'], j45['boot'][f'252|fix|{w}']['succ_main3']) for w in ('0.0', '0.5', '1.0')]
    b2 = BT[BLOCK]
    ds_, db_ = b2['F']['succ'] - b2['A']['succ'], b2['F']['below'] - b2['A']['below']
    ci_ = ds_ >= 0.05 - 1e-12 and db_ <= 0.02 + 1e-12 and DCA['F']['worst'] >= 0.9 * DCA['A']['worst']
    line_at = interp_line(FIX, b2['F']['below'])
    cii = b2['F']['succ'] - line_at >= 0.05 - 1e-12
    cd = PL['p99']['pick'] is not None and PL['p11']['pick'] is not None and ONE['p99']['keep'] and ONE['p11']['keep']
    OK = cd and (ci_ or cii)
    pstr = ' · '.join(f"{k}={lvs(k, PC[k])}" for k in KEYS)
    NA_LINE = (f"나: {'채택 후보' if OK else '기각'} — 고른 칸 {pstr}({PICK_WHY}) · d 고원 1999~ {'있음' if PL['p99']['pick'] is not None else '없음'} · 2011~ {'있음' if PL['p11']['pick'] is not None else '없음'} · "
               f"한 사건 빼기 {'유지' if ONE['p99']['keep'] and ONE['p11']['keep'] else '안 됨'} · (i) 도달 {pp_(ds_)} · 원금손실 {pp_(db_)} · 적립 최악 {DCA['F']['worst']/DCA['A']['worst']:.3f} → {'통과' if ci_ else '미달'} · "
               f"(ii) 같은 원금손실({pc_(b2['F']['below'])})의 고정 배율 선 도달 {pc_(line_at)} 대비 {pp_(b2['F']['succ'] - line_at)} → {'통과' if cii else '미달'}")
    # ================================================================ 보고서
    npass = sum(t['ok'] for t in TEST)
    L = ['# 52단계. 49단계 격자 보완 + A 위에 TQQQ 갈아타기 결합', '', f"**{GA_LINE}**  ", f"**{NA_LINE}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {IX[-1]} · 체결 다음 날 종가 · 왕복 0.1% · 현금 달러 발행어음 · 세후 = 50단계 run3(ISA 몫 QQQ + 8월 룰 유지) · 부트스트랩 {NB}경로 × 블록 252 · 504 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록(나): 채택 후보 = d(고원이 1999~ 와 2011~ 양쪽 + 한 사건 빼기에도 A 이상 유지) 그리고 (i) A 대비 도달 +5%p · 원금손실 +2%p 이내 · 7년 적립 최악 90% 이상 또는 (ii) 고정 배율 선(1 · 1.5 · 2배 + 8월 룰, 45단계) 대비 같은 원금손실에서 도달 +5%p. 보류 없음. 보고만: 1999-04~2006-06 MDD · 2033 말 TQQQ + −50% 이하.', '']
    # 주효과 표
    L += ['## 나 (1) 스위치별 주효과 — 같은 스위치 값을 가진 칸들의 평균', '',
          f"격자 {len(CELLS)}칸 × 두 기간. 평균 Calmar · 평균 MDD(1999~ 는 1999-04~2006-06 MDD 도). 남기는 기준(결과 보기 전 정함): 켠 값 중 가장 나은 값이 끈 값보다 평균 Calmar +0.05 이상, **두 기간 모두**. 못 넘으면 '없음' 으로 고정. ① d · ⑤ r 은 끄는 값이 없어 축으로 남김.", '',
          '| 스위치 | 값 | 1999~ 평균 Calmar (끈 값 대비) | 1999~ 평균 MDD · 1999-04~2006-06 MDD | 2011~ 평균 Calmar (끈 값 대비) | 2011~ 평균 MDD | 평균 TQQQ 보유 (1999~ · 2011~) | 결과 |', '|---|---|---|---|---|---|---|---|']
    for k in KEYS:
        for lv in LV[k]:
            a, b = ME[k]['p99'][lv], ME[k]['p11'][lv]
            if k in OFF:
                a0, b0 = ME[k]['p99'][OFF[k]]['calmar'], ME[k]['p11'][OFF[k]]['calmar']
                da = '' if lv == OFF[k] else f" ({a['calmar'] - a0:+.2f})"
                db = '' if lv == OFF[k] else f" ({b['calmar'] - b0:+.2f})"
                res = ('남김' if KEEP[k] else "'없음' 고정") if lv == LV[k][-1] or (k == 'x' and lv is None) else ''
            else:
                da = db = ''
                res = '축' if lv == LV[k][0] else ''
            L.append(f"| {SWNAME[k]} | {lvs(k, lv)} | {f2(a['calmar'])}{da} | {pc_(a['mdd'])} · {pc_(a['seg'])} | {f2(b['calmar'])}{db} | {pc_(b['mdd'])} | {pc_(a['tsh'])} · {pc_(b['tsh'])} | {res} |")
    L += ['', f"A: 1999~ Calmar {f2(REFN['p99']['A']['calmar'])} · MDD {pc_(REFN['p99']['A']['mdd'])} · 1999-04~2006-06 MDD {pc_(REFN['p99']['A']['seg'])} / 2011~ Calmar {f2(REFN['p11']['A']['calmar'])} · MDD {pc_(REFN['p11']['A']['mdd'])}", '',
          f"남은 축: {', '.join(SWNAME[k] for k in AX)}", '', '## 나 (2) 남은 축 열지도 · 고원 (Calmar · d 가로 · r 세로 · 굵게 = A 이상 · ▲ 고원 · ◎ 고른 칸)', '']
    others = [k for k in AX if k not in ('d', 'r')]
    for pk in P52:
        PLk = PL[pk]
        thr = REFN[pk]['A']['calmar']
        L += [f"### {P52[pk]['name']} — A Calmar {f2(thr)} · A 이상 칸 {PLk['n_ge_A']} / {len(PLk['cal'])} · 고원 칸 {len(PLk['cells'])} · " + ('고원 가운데 ' + ' · '.join(f"{k}={lvs(k, v)}" for k, v in zip(AX, PLk['pick'])) if PLk['pick'] else '**고원 없음**') +
              ' · 가장 나은 칸 ' + ' · '.join(f"{k}={lvs(k, v)}" for k, v in zip(AX, PLk['best'])) + f" (Calmar {f2(PLk['cal'][PLk['best']])})", '']
        for combo in itertools.product(*[AX[k] for k in others]):
            if others:
                L.append('**' + ' · '.join(f"{SWNAME[k]} = {lvs(k, v)}" for k, v in zip(others, combo)) + '**')
                L.append('')
            L += ['| r \\ d | ' + ' | '.join(f"{d}%" for d in AX['d']) + ' |', '|---|' + '---|' * len(AX['d'])]
            for r in AX['r']:
                row = []
                for d in AX['d']:
                    full = {'d': d, 'r': r}
                    full.update(dict(zip(others, combo)))
                    ct = tuple(full[k] for k in AX)
                    v = PLk['cal'][ct]
                    s = f2(v)
                    if v is not None and v >= thr:
                        s = f"**{s}**"
                    if ct in PLk['cells']:
                        s += ' ▲'
                    if ct == PLk['pick']:
                        s += ' ◎'
                    row.append(s)
                L.append(f"| **{r:g}** | " + ' | '.join(row) + ' |')
            L.append('')
    # (3) 세후
    L += [f"## 나 (3) 고른 칸 세후 — {pstr} ({PICK_WHY})", '',
          '| | 1999-04~ CAGR · MDD · Calmar | 1999-04~2006-06 MDD (보고만) | 2011~ Calmar | 7년 적립 최악 / 중앙 | 도달 | 원금손실 | 504일 블록 도달 · 원금손실 | 2033 말 TQQQ + −50% 이하 (보고만) | 2027~33 TQQQ 보유 |', '|---|---|---|---|---|---|---|---|---|---|']
    mA = REFN['p99']['A']
    m11 = run52('p11', PC)[0]
    L.append(f"| A 8월 룰 | {pc_(mA['cagr'])} · {pc_(mA['mdd'])} · {f2(mA['calmar'])} | {pc_(mA['seg'])} | {f2(REFN['p11']['A']['calmar'])} | {eok(DCA['A']['worst'])} / {eok(DCA['A']['p50'])} | **{pc_(b2['A']['succ'])}** | {pc_(b2['A']['below'])} | {pc_(BT[504]['A']['succ'])} · {pc_(BT[504]['A']['below'])} | — | — |")
    L.append(f"| 고른 칸 | {pc_(mF['cagr'])} · {pc_(mF['mdd'])} · {f2(mF['calmar'])} | {pc_(mF['seg'])} | {f2(m11['calmar'])} | {eok(DCA['F']['worst'])} / {eok(DCA['F']['p50'])} | **{pc_(b2['F']['succ'])}** | {pc_(b2['F']['below'])} | {pc_(BT[504]['F']['succ'])} · {pc_(BT[504]['F']['below'])} | {pc_(b2['F']['endT50'])} | {pc_(b2['F']['tsh'])} |")
    L += ['', f"- 고정 배율 선(45단계 블록 252, 원금손실 · 도달): " + ' · '.join(f"{nm} {pc_(b)} · {pc_(s)}" for nm, (b, s) in zip(('1배', '1.5배', '2배'), FIX)) + f" → 고른 칸 원금손실 {pc_(b2['F']['below'])} 에서 선 도달 {pc_(line_at)}.",
          f"- 같은 경로 짝: 고른 칸만 도달 {pc_(b2['pair']['onlyF'])} · A 만 도달 {pc_(b2['pair']['onlyA'])}.", '']
    # (4) 장부
    L += ['## 나 (4) 발동 장부 — 고른 칸', '']
    for pk in P52:
        rows = BOOK[pk]
        L += [f"### {P52[pk]['name']} — 발동 {len(rows)}회", '', '| 신호일 | 매수일 | 낙폭 | 공포탐욕 · VIX | 8월 룰 | 매수 뒤 추가 최대 낙폭 | 판 날 (이유) | QQQ 대비 |', '|---|---|---|---|---|---|---|---|']
        for r in rows:
            back = f"{r['back']} ({r['why']})" if r['back'] else f"미회복 · 현재까지 {r['yrs']:.1f}년"
            fgs = '—' if r['fg'] is None else f"{r['fg']:.0f}"
            vxs = '—' if r['vix'] is None else f"{r['vix']:.0f}"
            L.append(f"| {r['sig']} | {r['buy']} | −{r['dd']*100:.0f}% | {fgs} · {vxs} | {r['rule']} | {pc_(r['more'])} | {back} | {pp_(r['vsq']).replace('%p', '%')} |")
        L.append('')
    r00 = [r for r in BOOK['p99'] if '2000-01-01' <= r['sig'] <= '2002-12-31']
    eqA99 = REFN['p99']['eq']
    wa = lambda eq: eq[bisect_right(IX, D(2002, 12, 31)) - 1 - I99] / eq[bisect_left(IX, D(2000, 1, 1)) - 1 - I99] - 1
    L += [f"**2000~02 구간 (1999~ 기간)**: 이 칸의 발동 {len(r00)}회" + ('' if not r00 else ' — ' + ' / '.join(f"{r['sig']} 신호(낙폭 −{r['dd']*100:.0f}%, 8월 룰 {r['rule']}) → 추가 {pc_(r['more'])}, {r['back'] or '미회복'}" for r in r00)) +
          f". 2000-01 ~ 2002-12 수익: 고른 칸 {pc_(wa(eqF))} vs A {pc_(wa(eqA99))}.", '']
    # (5)
    L += ['## 나 (5) 한 사건 의존', '', '| 기간 | 고른 칸 Calmar | A | 가장 많이 번 발동 빼면 | 가장 많이 잃은 발동 빼면 | A 이상 유지 |', '|---|---|---|---|---|---|']
    for pk in P52:
        o = ONE[pk]
        db_s = f"{o['drop_best'][0]} 빼면 {f2(o['drop_best'][1])}" if 'drop_best' in o else '발동 없음'
        dw_s = f"{o['drop_worst'][0]} 빼면 {f2(o['drop_worst'][1])}" if 'drop_worst' in o else '발동 없음'
        L.append(f"| {P52[pk]['name']} | {f2(o['base'])} | {f2(o['A'])} | {db_s} | {dw_s} | {'예' if o['keep'] else '아니오'} |")
    L += ['', '"빼기" = 그 발동의 TQQQ 보유 구간을 8월 룰 상태(QQQ 또는 현금)로 바꿔 다시 계산.', '']
    # 가 상세
    L += ['## 가. 49단계 격자 보완', '', '### (1) 49단계 Calmar 열지도 72칸 숫자 (그대로)', '']
    for pk in ('pub', 'apx'):
        L += [f"**{G49.PERIODS[pk]['name']}** — A Calmar {GA[pk]['A']:.2f}", '', '| y \\ x | ' + ' | '.join(str(x) for x in G49.XS) + ' |', '|---|' + '---|' * len(G49.XS)]
        for y in G49.YS:
            L.append(f"| {y} | " + ' | '.join(f2(j49['grid'][pk][f'{x},{y}']['calmar']) for x in G49.XS) + ' |')
        L.append('')
    L += ['### (2) 넓힌 격자 x = 5~50 · y = 45~95 (5 간격, y > x)', '']
    for pk in ('pub', 'apx'):
        w = GA[pk]['wide']
        xs = list(range(5, 51, 5))
        L += [f"**{G49.PERIODS[pk]['name']}** — A Calmar {GA[pk]['A']:.2f} · 칸 {len(w)}", '', '| y \\ x | ' + ' | '.join(str(x) for x in xs) + ' |', '|---|' + '---|' * len(xs)]
        for y in range(45, 96, 5):
            L.append(f"| {y} | " + ' | '.join((f2(w[(x, y)]['calmar']) if (x, y) in w else '·') for x in xs) + ' |')
        L += ['', '### (3) 상위 10칸 — ' + G49.PERIODS[pk]['name'], '', '| 순위 | x · y | 쓴 문턱 | Calmar | A 대비 | CAGR · MDD | 매수 횟수 · 투자 비중 |', '|---|---|---|---|---|---|---|']
        for i, k in enumerate(GA[pk]['top'], 1):
            m = w[k]
            L.append(f"| {i} | {k[0]} · {k[1]} | {m['xa']:.2f} · {m['ya']:.2f} | {f2(m['calmar'])} | {m['calmar'] - GA[pk]['A']:+.2f} ({m['calmar']/GA[pk]['A']*100:.0f}%) | {pc_(m['cagr'])} · {pc_(m['mdd'])} | {m['nbuy']} · {pc_(m['inv'])} |")
        if GA[pk]['near']:
            fb = max(GA[pk]['fine'], key=lambda k: GA[pk]['fine'][k]['calmar'] or -9)
            L += ['', f"A 의 90% 이상 칸: {', '.join(f'x={a}·y={b}' for a, b in GA[pk]['near'])} → 1 간격 {len(GA[pk]['fine'])}칸 재측정, 가장 나은 칸 x={fb[0]} · y={fb[1]} Calmar {f2(GA[pk]['fine'][fb]['calmar'])} ({GA[pk]['fine'][fb]['calmar']/GA[pk]['A']*100:.0f}%)"]
        else:
            L += ['', f"넓혀도 A 의 {GA[pk]['best_ratio']*100:.0f}% 이하 — 세분할 구역 없음"]
        L.append('')
    L += ['## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **매수 조건은 켠 스위치 전부(AND)**. ④ 상관없음 = 8월 룰 방어 중 현금에서도 TQQQ 로(50단계 S2), TQQQ 보유 중 룰 무시. ④ 공격만 = 공격 상태 QQQ 에서만 사고 ⑦ 룰 방어면 현금.',
          '2. **다시 발동(무장)** = 발동 뒤 TQQQ 낙폭이 d 아래인 날이 오거나 **8월 룰 재매수일(방어 → 공격)** 이 오면 다시 발동 가능. 예 "2023-02 8월 룰 재매수일에 −63% → 그날 신호" 를 살리고, ⑥ 탐욕 매도 다음 날 바로 되사는 것을 막음.',
          '3. **전고점** = 50단계와 같음(1999~ 는 1985~ 합성 역사 포함 · 2011~ 은 2010-02 상장 뒤 실물). 그래서 1999~ 기간은 2000 고점 대비 낙폭이 오래 −70% 이상이라 ① d 가 2000년 뒤로는 거의 늘 충족됨 — 해석 주의.',
          '4. **주효과 남기는 기준** = 켠 값 중 가장 나은 값이 끈 값보다 평균 Calmar +0.05 이상, 두 기간 모두(결과 전에 정함).',
          '5. **고원 이웃** = 남은 축마다 ±1 칸 안의 있는 칸 전부(가장자리 칸도 후보 — 지시 "이웃 칸 전부"). 고른 칸 = 1999~ 고원 가장 큰 덩어리의 가운데(부트스트랩 자료 기간), 없으면 2011~, 둘 다 없으면 1999~ 가장 나은 칸을 참고로.',
          '6. **한 사건 빼기의 "순위 유지"** = 가장 많이 번 / 잃은 발동(QQQ 대비)을 각각 8월 룰 상태로 바꿔도 Calmar 가 A 이상(두 기간 모두).',
          '7. **부트스트랩 경로의 공포탐욕 · VIX** = 블록 원래 날짜의 근사 공포탐욕 · VIX 값을 그대로 붙임(49 · 25단계 방식). 고정 배율 선 = 45단계 json 1 · 1.5 · 2배 + 룰(블록 252) 사이 선형 보간.',
          '8. **가 (1)~(3)** 은 49단계 엔진 그대로(QQQ 달력 · 단독 매매 · 시작 현금). 넓힌 격자의 근사치 문턱도 같은 빈도로 맞춤.', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE52_sample.md' if SAMPLE else 'STAGE52_combo.md')
    write_md(OUT, L)
    _json.dump({'ga_line': GA_LINE, 'na_line': NA_LINE, 'ok': OK, 'pick': PC, 'pick_why': PICK_WHY, 'keep': KEEP, 'axes': list(AX),
                'ga': {pk: {'A': v['A'], 'top': v['top'], 'near': v['near'], 'best_ratio': v['best_ratio'], 'wide': {f"{a},{b}": m for (a, b), m in v['wide'].items()},
                            'fine': {f"{a},{b}": m for (a, b), m in v['fine'].items()}} for pk, v in GA.items()},
                'main_eff': {k: {pk: {lvs(k, lv): r for lv, r in v2.items()} for pk, v2 in v.items()} for k, v in ME.items()},
                'grid': {pk: {ckey(dict(zip(KEYS, ct))): m for ct, m in g.items()} for pk, g in GRID.items()},
                'plateau': {pk: {'n_cells': len(v['cells']), 'pick': v['pick'], 'best': v['best'], 'n_ge_A': v['n_ge_A']} for pk, v in PL.items()},
                'ref': {pk: v['A'] for pk, v in REFN.items()}, 'boot': {str(k): v for k, v in BT.items()}, 'dca': DCA, 'fix': FIX, 'line_at': line_at,
                'book': BOOK, 'one': ONE, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE52_sample.json' if SAMPLE else 'STAGE52_combo.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(GA_LINE)
    print(NA_LINE)
    print('KEEP', KEEP, {pk: (PL[pk]['pick'], PL[pk]['best'], PL[pk]['n_ge_A']) for pk in PL})
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
