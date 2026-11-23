# -*- coding: utf-8 -*-
"""49-B. 공포탐욕지수를 8월 룰 위에 얹기 — 8월 룰 매도는 늘 작동.
V1 탐욕에 미리 팔기(보유 중 지수 ≥ y → 매도, 다시 사기 = 8월 룰 공격 상태이고 지수 ≤ x)
V2 공포에 일찍 되사기(8월 룰 방어 중 지수 ≤ x → 매수, 그 뒤 200일선 아래 · HY 원조건 연속은 매수 체결일부터 다시 셈 — 43단계 방식)
V3 V1 + V2.  기간 = 공개본 2011~ · 근사 1999~(같은 빈도 문턱). 엔진 · 고원 · 세후 · 판정은 49단계 그대로. 측정만.
사용: py -3.11 -B s49b_fg_combo.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s49_grid import *
from s49_grid import GAP0, GAP1, WINS, MAPX, MAPY, PERIODS
from s43_fast_reentry import PQ, HQ, prep, prep_hy

VS = ['V1', 'V2', 'V3']
BRUN_Q = PQ[(5, 20)]['brun']
RRUN_Q = HQ[0]
NS_, NE_ = CUR7['S'], CUR7['ne']


def combo_state(V, fg, x, y, ex, brun, rrun, i0=0, ev=None):
    """t 종가 신호. 상태 H 보유 · E 일찍 되산 보유 · R 룰 현금 · G 탐욕 매도 현금. ex[t] = 8월 룰 신호(1 공격 · 0 방어)."""
    n = len(ex)
    out = [0] * n
    m = 'H' if ex[i0] else 'R'
    sx = -10 ** 9
    g1, g2 = V in ('V1', 'V3'), V in ('V2', 'V3')
    for t in range(i0, n):
        v = fg[t]
        if t > i0:
            p = m
            if m == 'H':
                if not ex[t]:
                    m = 'R'
                elif g1 and v is not None and v >= y:
                    m = 'G'
            elif m == 'E':
                if ex[t]:
                    m = 'H'
                    if g1 and v is not None and v >= y:
                        m = 'G'
                else:
                    k = t - sx + 1
                    if min(brun[t], k) >= NS_ or min(rrun[t], k) >= NE_:
                        m = 'R'
                    elif g1 and v is not None and v >= y:
                        m = 'G'
            elif m == 'R':
                if ex[t]:
                    m = 'H'
                elif g2 and v is not None and v <= x:
                    m = 'E'
                    sx = t + 1
            elif m == 'G':
                if ex[t] and v is not None and v <= x:
                    m = 'H'
            if ev is not None and m != p:
                ev.append((t, p, m))
        out[t] = 1 if m in ('H', 'E') else 0
    return out


def cell_runB(V, pk, x, y, ev=None, raw=False):
    P = PERIODS[pk]
    if raw:
        xa, ya = x, y
    else:
        xa, ya = P['mx'](x), (P['my'](y) if y is not None else 999.0)
    sig = combo_state(V, P['fg'], xa, ya, EXP_Q, BRUN_Q, RRUN_Q, P['i0'], ev)
    eq, tr, inv = sim0(sig, P['i0'], held0=sig[P['i0']])
    m = mets(eq, P['i0'])
    m.update(inv=inv, nbuy=sum(1 for _, a, b in tr if b == 1), nsell=sum(1 for _, a, b in tr if b == 0), xa=xa, ya=ya)
    return m, eq, tr, sig


def plateau1(cal, thr):
    """V2 한 줄(x 8칸): 양옆이 다 있는 칸 중 그 칸 + 양옆 ≥ thr, 양옆 ≥ 그 칸 × 0.9. 가장 긴 연속 덩어리의 가운데 칸."""
    P = []
    for i in range(1, len(XS) - 1):
        c, a, b = cal[XS[i]], cal[XS[i - 1]], cal[XS[i + 1]]
        if None in (c, a, b):
            continue
        if c >= thr and a >= thr and b >= thr and a >= 0.9 * c and b >= 0.9 * c:
            P.append(i)
    if not P:
        return [], None
    runs_, cur = [], [P[0]]
    for i in P[1:]:
        if i == cur[-1] + 1:
            cur.append(i)
        else:
            runs_.append(cur)
            cur = [i]
    runs_.append(cur)
    best = max(runs_, key=lambda r: (len(r), sum(cal[XS[i]] for i in r) / len(r)))
    mid = (best[0] + best[-1]) / 2
    i = min(best, key=lambda u: (abs(u - mid), -cal[XS[u]]))
    return [XS[i] for i in P], XS[i]


def boot49b(arg):
    pid, Lb, cells = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    fgp = path_fg(js, Lb)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq = path_signals(close, hy)
    ex0 = hq[1:] + [hq[-1]]
    brun = prep(close, None, 5, 20)['brun']
    rrun = prep_hy(hy)[0]
    out = {'A': run(c1, c1, ci, hq, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]}
    for V, xa, ya in cells:
        sg = combo_state(V, fgp, xa, ya, ex0, brun, rrun)
        hs = [sg[0]] + sg[:-1]
        out[V] = run(c1, c1, ci, hs, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]
        out[V + '_inv'] = sum(hs[K0:E33 + 1]) / (E33 - K0 + 1)
    if pid < 20:
        sg = combo_state('V3', fgp, -1.0, 999.0, ex0, brun, rrun)
        out['same'] = max(abs(a - b) for a, b in zip([sg[0]] + sg[:-1], hq))
    return (pid, Lb), out


J43 = [('M0 (8월 룰)', '14.1%', '-18.4%', '0.77', '22.4%', '4.0%'), ('M1-h1', '9.7%', '-43.4%', '0.22', '16.0%', '14.4%'), ('M1-h0', '8.5%', '-64.8%', '0.13', '17.2%', '23.1%'),
       ('M2-h1', '12.7%', '-35.5%', '0.36', '24.2%', '8.1%'), ('M2-h0', '11.6%', '-48.6%', '0.24', '23.1%', '12.3%'), ('M3-h1', '13.2%', '-29.6%', '0.45', '23.9%', '6.9%'),
       ('M3-h0', '10.4%', '-57.9%', '0.18', '17.0%', '14.2%')]


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j47 = _json.load(open(BASE_DIR / 'STAGE47_allocation_h2h.json', encoding='utf-8'))
    PKS = ('pub', 'apx')
    REF = {}
    for pk in PKS:
        i0 = PERIODS[pk]['i0']
        eqA, trA = lump(C1Q, EXP_Q, i0)
        REF[pk] = {'A': mets(eqA, i0), 'from': str(DS[i0]), 'to': str(DS[-1]), 'eq': eqA}
        for V in VS:
            m0, eq0, _, _ = cell_runB(V, pk, -1.0, 999.0, raw=True)
            addt(f"{V} {pk}: 지수 조건이 한 번도 안 걸리면 = A 거치 끝값 (상대 1e-12)", eq0[-1], eqA[-1], 1e-12 * eqA[-1])
    addt('근사 1999-04~ A Calmar = 47단계 A (1e-12)', REF['apx']['A']['calmar'], j47['lump']['A']['calmar'], 1e-12)
    GRID, PLAT = {}, {}
    for V in VS:
        for pk in PKS:
            thr = REF[pk]['A']['calmar']
            if V == 'V2':
                g = {x: cell_runB(V, pk, x, None)[0] for x in XS}
                cal = {x: v['calmar'] for x, v in g.items()}
                pl, pick = plateau1(cal, thr)
                best = max(XS, key=lambda x: cal[x] if cal[x] is not None else -9)
                PLAT[(V, pk)] = {'cells': pl, 'pick': pick, 'best': best, 'n_ge_A': sum(1 for x in XS if cal[x] is not None and cal[x] >= thr)}
            else:
                g = {(x, y): cell_runB(V, pk, x, y)[0] for x in XS for y in YS}
                cal = {k: v['calmar'] for k, v in g.items()}
                pl, comps, pick = plateau(cal, thr)
                okc = [k for k, v in cal.items() if v is not None]
                best = max(okc, key=lambda k: cal[k])
                PLAT[(V, pk)] = {'cells': sorted(pl), 'pick': pick, 'best': best, 'n_ge_A': sum(1 for k in okc if cal[k] >= thr), 'n_comps': len(comps)}
            GRID[(V, pk)] = g
    print('격자 완료', elapsed())
    PICK = {}
    for V in VS:
        pa, pp = PLAT[(V, 'apx')]['pick'], PLAT[(V, 'pub')]['pick']
        if pa is not None:
            PICK[V] = (pa, '근사 1999~ 고원 가운데 칸')
        elif pp is not None:
            PICK[V] = (pp, '근사 1999~ 고원 없음 → 공개본 2011~ 고원 가운데 칸(참고)')
        else:
            PICK[V] = (PLAT[(V, 'apx')]['best'], '두 기간 모두 고원 없음 → 근사 1999~ 가장 나은 칸(참고)')
    THR = {}
    for V in VS:
        c = PICK[V][0]
        THR[V] = (MAPX[c][0], 999.0) if V == 'V2' else (MAPX[c[0]][0], MAPY[c[1]][0])
    # 4단계 거치 · 적립 · 구간 · 장부
    eqA0 = REF['apx']['eq']
    STEP4, BOOK = {}, {}
    vA = [x for x, _ in dca_windows([eqA0], (1.0,))]
    DCA_A = {'worst': min(vA), 'p10': q(vA, .1), 'p50': q(vA, .5)}
    SEG_A = seg_mdd(eqA0, 0, D(1999, 4, 1), D(2006, 6, 30))
    WR_A = {nm: win_ret(eqA0, 0, a, b) for nm, a, b in WINS}
    for V in VS:
        c = PICK[V][0]
        x, y = (c, None) if V == 'V2' else c
        m, eq, tr, sig = cell_runB(V, 'apx', x, y)
        v = [z for z, _ in dca_windows([eq], (1.0,))]
        STEP4[V] = {'m': m, 'seg': seg_mdd(eq, 0, D(1999, 4, 1), D(2006, 6, 30)), 'wr': {nm: win_ret(eq, 0, a, b) for nm, a, b in WINS},
                    'dca': {'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5)}}
        for pk in PKS:
            ev = []
            cell_runB(V, pk, x, y, ev)
            fg = PERIODS[pk]['fg']
            rows = []
            for t, a, b in ev:
                if (a in ('H', 'E')) != (b in ('H', 'E')):
                    why = {('H', 'R'): '룰 매도', ('E', 'R'): '룰 매도(체결일부터 셈)', ('H', 'G'): '탐욕 매도', ('E', 'G'): '탐욕 매도',
                           ('R', 'H'): '룰 복귀', ('R', 'E'): '공포 되사기', ('G', 'H'): '공격 + 공포 되사기'}.get((a, b), f"{a}→{b}")
                    rows.append({'sig': str(DS[t]), 'exec': str(DS[t + 1]) if t + 1 < N else '—', 'why': why, 'fg': fg[t], 'rule': EXP_Q[t],
                                 'gap': pk == 'pub' and GAP0 <= DS[t] <= GAP1})
            BOOK[(V, pk)] = rows
    # 세후 부트스트랩
    blocks()
    cells = [(V, *THR[V]) for V in VS]
    args = [(i, Lb, cells) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot49b, args, chunksize=8))
    else:
        BR = dict(boot49b(a) for a in args)
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT, PAIR = {}, {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        BT[Lb] = {k: {'succ': pr([r[k] for r in rs_], lambda z: z >= NEED35), 'below': pr([r[k] for r in rs_], lambda z: z < PRIN40),
                      'p10': q([r[k] for r in rs_], .1), 'p50': q([r[k] for r in rs_], .5)} for k in ['A'] + VS}
        PAIR[Lb] = {V: {'d_succ': BT[Lb][V]['succ'] - BT[Lb]['A']['succ'], 'd_below': BT[Lb][V]['below'] - BT[Lb]['A']['below'],
                        'inv': sum(r[V + '_inv'] for r in rs_) / len(rs_)} for V in VS}
        zs = [r for r in rs_ if 'same' in r]
        addt(f"블록 {Lb}: 지수 조건 안 걸리는 V3 신호 = 8월 룰 신호 (경로 {len(zs)}개 · 다른 날 수)", max(r['same'] for r in zs), 0.0, 0.0)
    if not SAMPLE:
        addt('블록 252 A 세후 도달 = 45단계 22.4% (json)', BT[BLOCK]['A']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('블록 252 A 원금 손실 = 45단계 4.0% (json)', BT[BLOCK]['A']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    # 판정
    JUD = {}
    for V in VS:
        P2 = PAIR[BLOCK][V]
        ca = P2['d_succ'] >= 0.05 - 1e-12
        cb = P2['d_below'] <= 0.02 + 1e-12
        cc = STEP4[V]['dca']['worst'] >= 0.9 * DCA_A['worst']
        cd = PLAT[(V, 'pub')]['pick'] is not None and PLAT[(V, 'apx')]['pick'] is not None
        ok = ca and cb and cc and cd
        fails = [k for k, z in (('a', ca), ('b', cb), ('c', cc), ('d', cd)) if not z]
        c = PICK[V][0]
        cs = f"x={c}" if V == 'V2' else f"x={c[0]} · y={c[1]}"
        JUD[V] = {'ok': ok, 'crit': {'a': ca, 'b': cb, 'c': cc, 'd': cd},
                  'line': f"{V} {'채택 후보' if ok else '기각'} — 고른 칸 {cs}({PICK[V][1]}) · a {P2['d_succ']*100:+.1f}%p · b {P2['d_below']*100:+.1f}%p · c {STEP4[V]['dca']['worst']/DCA_A['worst']:.3f} · "
                          f"d 고원 공개본 {'있음' if PLAT[(V, 'pub')]['pick'] is not None else '없음'} · 근사 {'있음' if PLAT[(V, 'apx')]['pick'] is not None else '없음'}" + (f" → 미달 {', '.join(fails)}" if fails else '')}
    # 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    npass = sum(t['ok'] for t in TEST)
    NMV = {'V1': 'V1 탐욕에 미리 팔기', 'V2': 'V2 공포에 일찍 되사기', 'V3': 'V3 V1 + V2'}
    L = ['# 49-B. 공포탐욕지수를 8월 룰 위에 얹기 (V1 · V2 · V3)', '']
    for V in VS:
        L.append(f"**{JUD[V]['line']}**  ")
    L += ['', f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 49단계 판정 = 기각 → 이어서 진행 · 8월 룰 매도는 늘 작동 · 체결 다음 날 종가 · 왕복 0.1% · 현금 달러 발행어음 · 부트스트랩 {NB}경로 × 블록 252 · 504 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '사전 등록(A = 8월 룰 단독 대비, 모두 만족해야 "채택 후보"): a 도달 +5%p 이상 · b 원금손실 +2%p 넘게 나빠지지 않음 · c 7년 적립 최악 A 의 90% 이상 · d 고원이 공개본 2011~ 과 근사 1999~ 양쪽에 있음. e(1999-04~2006-06 MDD)는 보고만. 셋을 함께 시험하므로 d 와 a~c 를 모두 통과한 것만 채택 후보. 보류 없음.', '',
          '## 규칙', '',
          '- **V1**: 보유 중 지수 ≥ y → 다음 날 매도. 다시 사기 = 8월 룰 공격 상태이고 지수 ≤ x 인 날(그 사이 8월 룰이 방어로 바뀌어도 이 조건 그대로 — 지수와 상관없이 현금). 8월 룰이 판 경우는 8월 룰 복귀로 삼.',
          f"- **V2**: 8월 룰 방어로 현금일 때 지수 ≤ x → 다음 날 매수. 그 뒤 ^NDX 200일선 아래 연속 · HY 원조건 연속을 **매수 체결일부터** 다시 세어 {NS_}일 · {NE_}일이면 매도(43단계 h0 방식). 8월 룰이 공격으로 돌아오면 보통 보유. 한 방어 안에서 여러 번 되사기 가능.",
          '- **V3**: 둘 다. 일찍 되산 보유 중에도 지수 ≥ y 면 탐욕 매도.', '',
          '## 비교 기준 A (8월 룰 단독)', '', '| 기간 | CAGR | MDD | Calmar |', '|---|---|---|---|']
    for pk in PKS:
        a_ = REF[pk]['A']
        L.append(f"| {PERIODS[pk]['name']} ({REF[pk]['from']} ~ {REF[pk]['to']}) | {pc_(a_['cagr'])} | {pc_(a_['mdd'])} | {f2(a_['calmar'])} |")
    L += ['', '## 격자 · 고원 (▲ 고원 · ◎ 고른 칸 · 굵게 = A 이상)', '']
    for V in VS:
        L += [f"### {NMV[V]}", '']
        for pk in PKS:
            PL = PLAT[(V, pk)]
            g = GRID[(V, pk)]
            thr = REF[pk]['A']['calmar']
            L.append(f"**{PERIODS[pk]['name']}** — A Calmar {f2(thr)} · A 이상 칸 {PL['n_ge_A']} / {len(g)} · " + (f"고원 가운데 {PL['pick']}" if PL['pick'] is not None else '**고원 없음**') +
                     f" · 가장 나은 칸 {PL['best']} (Calmar {f2(g[PL['best']]['calmar'])} · CAGR {pc_(g[PL['best']]['cagr'])} · MDD {pc_(g[PL['best']]['mdd'])})")
            L.append('')
            if V == 'V2':
                L += ['| x | ' + ' | '.join(str(x) for x in XS) + ' |', '|---|' + '---|' * len(XS)]
                cells_ = []
                for x in XS:
                    c = g[x]['calmar']
                    s = f2(c)
                    if c is not None and c >= thr:
                        s = f"**{s}**"
                    if x in PL['cells']:
                        s += ' ▲'
                    if x == PL['pick']:
                        s += ' ◎'
                    cells_.append(s)
                L.append('| Calmar | ' + ' | '.join(cells_) + ' |')
                L.append('| CAGR · MDD | ' + ' | '.join(f"{pc_(g[x]['cagr'])} · {pc_(g[x]['mdd'])}" for x in XS) + ' |')
                L.append('| 투자 비중 · 매수/매도 | ' + ' | '.join(f"{pc_(g[x]['inv'])} · {g[x]['nbuy']}/{g[x]['nsell']}" for x in XS) + ' |')
            else:
                L += heat({k: v['calmar'] for k, v in g.items()}, thr, set(PL['cells']), PL['pick'])
                L += ['', '<details><summary>칸별 CAGR · MDD · Calmar · 투자 비중 · 매수/매도</summary>', '',
                      '| x | y | 쓴 문턱 | CAGR | MDD | Calmar | 투자 비중 | 매수 / 매도 |', '|---|---|---|---|---|---|---|---|']
                for x in XS:
                    for y in YS:
                        c = g[(x, y)]
                        L.append(f"| {x} | {y} | {c['xa']:.2f} · {c['ya']:.2f} | {pc_(c['cagr'])} | {pc_(c['mdd'])} | {f2(c['calmar'])} | {pc_(c['inv'])} | {c['nbuy']} / {c['nsell']} |")
                L += ['', '</details>']
            L.append('')
    L += ['## 고른 칸 — 우리 기준 (근사 1999~ 자료 · 46단계 세후 엔진)', '',
          '| | 고른 칸 (근사 문턱) | CAGR · MDD · Calmar | 1999-04~2006-06 MDD (보고만) | 2000~2002 · 2008 · 2022 수익 | 7년 적립 최악 / 하위10% / 중앙 | 도달 | 원금손실 | 504일 블록 도달 · 원금손실 | 2027~33 투자 비중 |',
          '|---|---|---|---|---|---|---|---|---|---|']
    mA = REF['apx']['A']
    L.append(f"| A 8월 룰 | — | {pc_(mA['cagr'])} · {pc_(mA['mdd'])} · {f2(mA['calmar'])} | {pc_(SEG_A)} | " + ' · '.join(pc_(WR_A[w]) for w, _, _ in WINS) +
             f" | {eok(DCA_A['worst'])} / {eok(DCA_A['p10'])} / {eok(DCA_A['p50'])} | **{pc_(BT[BLOCK]['A']['succ'])}** | {pc_(BT[BLOCK]['A']['below'])} | {pc_(BT[504]['A']['succ'])} · {pc_(BT[504]['A']['below'])} | — |")
    for V in VS:
        S4 = STEP4[V]
        c = PICK[V][0]
        cs = f"x={c} ({THR[V][0]:.2f})" if V == 'V2' else f"x={c[0]} · y={c[1]} ({THR[V][0]:.2f} · {THR[V][1]:.2f})"
        L.append(f"| {NMV[V]} | {cs} | {pc_(S4['m']['cagr'])} · {pc_(S4['m']['mdd'])} · {f2(S4['m']['calmar'])} | {pc_(S4['seg'])} | " + ' · '.join(pc_(S4['wr'][w]) for w, _, _ in WINS) +
                 f" | {eok(S4['dca']['worst'])} / {eok(S4['dca']['p10'])} / {eok(S4['dca']['p50'])} | **{pc_(BT[BLOCK][V]['succ'])}** | {pc_(BT[BLOCK][V]['below'])} | {pc_(BT[504][V]['succ'])} · {pc_(BT[504][V]['below'])} | {pc_(PAIR[BLOCK][V]['inv'])} |")
    L += ['', '## 판정 항목', '', '| | a 도달 차 (≥ +5%p) | b 원금손실 차 (≤ +2%p) | c 적립 최악 ÷ A (≥ 0.90) | d 고원 공개본 · 근사 | (보고만) 1999-04~2006-06 MDD − A | 판정 |', '|---|---|---|---|---|---|---|']
    for V in VS:
        P2, cr = PAIR[BLOCK][V], JUD[V]['crit']
        ok_ = lambda b: '통과' if b else '미달'
        L.append(f"| {V} | {pp_(P2['d_succ'])} {ok_(cr['a'])} | {pp_(P2['d_below'])} {ok_(cr['b'])} | {STEP4[V]['dca']['worst']/DCA_A['worst']:.3f} {ok_(cr['c'])} | "
                 f"{'있음' if PLAT[(V, 'pub')]['pick'] is not None else '없음'} · {'있음' if PLAT[(V, 'apx')]['pick'] is not None else '없음'} {ok_(cr['d'])} | {pp_(STEP4[V]['seg'] - SEG_A)} | **{'채택 후보' if JUD[V]['ok'] else '기각'}** |")
    L += ['', '## V2 옆에 43단계(빨리 되사기 · 기각) 숫자', '',
          '43단계 = 매도는 8월 룰, 매수만 빠르게(M1 골든크로스 · M2 GC+200일선 위 · M3 200일선 위 5일 × h1 HY 해소 유지 · h0 체결일부터 다시 셈). 1배 · 1999-04~ · 같은 세후 엔진.', '',
          '| 줄 | CAGR | MDD | Calmar | 도달 | 원금손실 |', '|---|---|---|---|---|---|']
    for r in J43:
        L.append('| 43 ' + ' | '.join(r) + ' |')
    S4 = STEP4['V2']
    L.append(f"| **49-B V2 x={PICK['V2'][0]}** | {pc_(S4['m']['cagr'])} | {pc_(S4['m']['mdd'])} | {f2(S4['m']['calmar'])} | {pc_(BT[BLOCK]['V2']['succ'])} | {pc_(BT[BLOCK]['V2']['below'])} |")
    L += ['', '## 장부 — 고른 칸 (8월 룰과 다르게 움직인 날만이 아니라 전체 매매)', '']
    for V in VS:
        for pk in PKS:
            rows = BOOK[(V, pk)]
            L += [f"<details><summary>{NMV[V]} · {PERIODS[pk]['name']} — 매매 {len(rows)}건</summary>", '', '| 신호일 | 체결일 | 이유 | 그날 지수 | 8월 룰 |', '|---|---|---|---|---|']
            for r in rows:
                fgs = '—' if r['fg'] is None else f"{r['fg']:.1f}"
                L.append(f"| {r['sig']}{' ※' if r['gap'] else ''} | {r['exec']} | {r['why']} | {fgs} | {'공격' if r['rule'] else '방어'} |")
            L += ['', '</details>', '']
    L += ['※ = 공식 값이 채움값인 2020-07-14 ~ 2021-01-29 의 신호(공개본 값).', '',
          '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **V1 다시 사기**: 탐욕 매도 뒤에는 8월 룰이 방어로 바뀌었다 공격으로 돌아와도 "공격 + 지수 ≤ x" 가 될 때까지 현금(예 문구 "지수와 상관없이 현금 유지" 를 끝까지 적용). 8월 룰이 판 경우는 8월 룰 복귀 그대로.',
          '2. **V2 매도 셈**: 200일선 아래 연속과 HY 원조건 연속을 둘 다 매수 체결일부터 다시 셈(43단계 h0). HY 상태(5일 켜짐 · 20일 해소)를 그대로 쓰면 HY 방어 중 되산 날 바로 다시 팔게 되므로. 한 방어 안 되사기 횟수 제한 없음.',
          '3. **V3 에서 탐욕 매도 현금 + 8월 룰 방어 + 지수 ≤ x** 인 날은 V1 규칙(공격일 때만 되사기)을 따라 현금.',
          '4. **V2 고원**(한 줄 8칸) = 양옆이 다 있는 칸(x 10~35) 중 그 칸 + 양옆 ≥ A, 양옆 ≥ 그 칸 × 0.9. 가장 긴 연속의 가운데.',
          '5. 나머지(같은 빈도 문턱 · 고원 · 고른 칸 순서 · 구간 수익 · 적립)는 49단계와 같음. 시작 상태 = 그날 8월 룰 상태.', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE49B_sample.md' if SAMPLE else 'STAGE49B_fg_combo.md')
    write_md(OUT, L)
    _json.dump({'judge': {V: JUD[V] for V in VS}, 'pick': {V: PICK[V] for V in VS}, 'thr': THR,
                'grid': {f"{V}|{pk}": {(str(k) if V == 'V2' else f"{k[0]},{k[1]}"): v for k, v in g.items()} for (V, pk), g in GRID.items()},
                'plateau': {f"{V}|{pk}": v for (V, pk), v in PLAT.items()}, 'ref': {pk: {k: v for k, v in r.items() if k != 'eq'} for pk, r in REF.items()},
                'step4': STEP4, 'dca_A': DCA_A, 'seg_A': SEG_A, 'wins_A': WR_A, 'boot': {str(k): v for k, v in BT.items()}, 'pair': {str(k): v for k, v in PAIR.items()},
                'book': {f"{V}|{pk}": v for (V, pk), v in BOOK.items()}, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE49B_sample.json' if SAMPLE else 'STAGE49B_fg_combo.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for V in VS:
        print(JUD[V]['line'])
    for k, v in PLAT.items():
        print(k, v['pick'], v['best'], v['n_ge_A'])
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
