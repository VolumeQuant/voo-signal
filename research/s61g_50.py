# -*- coding: utf-8 -*-
"""61단계 2절 — 50단계(TQQQ 폭락 매수 S1 · S2) 판정을 E1~E4 로 다시. 원래 정의 · 격자 · 기준 · 고른 칸 규칙 그대로.
d(고원): 1985~ 합성 · 2010~ 실물 격자의 거치식 곡선을 그 사건 날만 빼고 이어 붙여 Calmar(신호는 원래 날짜 · 1절과 같은 방식). 연수 = 남은 날의 달력 일수 합.
a · b: 사건 빼기 풀 세후 부트스트랩(블록 252). c: 1999~ 합성 7년 적립(50단계 방식 · 매 거래일 시작)을 이어 붙인 달력 위에서.
사용: py -3.11 -B s61g_50.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
import s50_tqqq_dip as T
from s61_leave_one_out import pool61, EV, splice_idx, splice_curve, windows_on, wend, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks, NEED35, q
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']


def sp_mets(eq, i0, e):
    _, a, b = EV[e]
    ks = [k for k in range(i0, T.NI) if a is None or not (a <= T.IX[k] <= b)]
    out, days = [1.0], 0
    for k in ks[1:]:
        out.append(out[-1] * eq[k - i0] / eq[k - 1 - i0])
        days += (T.IX[k] - T.IX[k - 1]).days
    pk, mdd = out[0], 0.0
    for v in out:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    yrs = days / 365.25
    cagr = out[-1] ** (1 / yrs) - 1
    return {'cagr': cagr, 'mdd': mdd, 'calmar': cagr / abs(mdd) if mdd < 0 else None}


def dca_sp(eq_ds, keep):
    """50단계(47단계 dca_windows)와 같은 적립: 매 거래일 시작 2,000만 + 월말 84번 · 7년 뒤 첫 거래일 평가 — 이어 붙인 달력 위(뺀 구간 일수만큼 뒤 날짜를 당긴 '이은 날짜'로 7년을 셈)."""
    import datetime as _d
    ds_k = [T.DS[k] for k in keep]
    vd, sh = [], 0
    for n_, k in enumerate(keep):
        if n_ and keep[n_ - 1] != k - 1:
            sh += (T.DS[k - 1] - T.DS[keep[n_ - 1]]).days
        vd.append(T.DS[k] - _d.timedelta(days=sh))
    c = splice_curve(eq_ds, keep)
    me = T.month_ends(ds_k)
    out = []
    for i, j in T.win_ends(vd, 7):
        a_, b_ = T.bisect_right(me, i), T.bisect_right(me, j)
        mes = me[a_:b_][:84]
        if len(mes) < 84:
            continue
        u = T.LUMP0 / c[i] + sum(x / c[m] for m, x in zip(mes, T.AMTS))
        out.append(u * c[j])
    return out


_PP = {}


def task(arg):
    e, pid, cells_ = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt = T.make_path(js, 252)
    cq, ct = T.synth(adj, rt, 1), T.synth3(adj, rt)
    ci = T.cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq = T.path_signals(close, hy)
    ex0 = hq[1:] + [hq[-1]]
    stA = ['Q' if h else 'C' for h in hq]
    out = {'A': T.run3(cq, ct, ci, stA, stA, T.YRB, T.MAYB, T.SC40, T.K0, T.E33)[0]}
    for key, d, r, S2 in cells_:
        sg = T.dip_state(ct, 0, 0, d, r, S2, ex0)
        st = [sg[0]] + sg[:-1]
        out[key] = T.run3(cq, ct, ci, st, st, T.YRB, T.MAYB, T.SC40, T.K0, T.E33)[0]
    return (e, pid), out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    j50 = _json.load(open(BASE_DIR / 'STAGE50_tqqq_dip.json', encoding='utf-8'))
    TEST = []
    # ---------------------------------------------------------------- 격자 곡선(한 번) → 판마다 이어 붙여 Calmar
    CURV = {}
    for pk in ('p85', 'p10'):
        P = T.PER[pk]
        eqA, _ = T.ref(pk)
        CURV[(pk, 'A')] = eqA
        for S2 in (False, True):
            for d in T.DGRID:
                for r in T.RGRID:
                    CURV[(pk, S2, d, r)] = T.cell(pk, d, r, S2)[1]
    print('격자 곡선', elapsed())
    PLAT, PICK = {}, {}
    for e in ['E0'] + E4S:
        for pk in ('p85', 'p10'):
            i0 = T.PER[pk]['i0']
            thr = sp_mets(CURV[(pk, 'A')], i0, e)['calmar']
            for S2 in (False, True):
                sk = 'S2' if S2 else 'S1'
                cal = {(d, r): sp_mets(CURV[(pk, S2, d, r)], i0, e)['calmar'] for d in T.DGRID for r in T.RGRID}
                pl, nc, pick = T.plateau2(cal, T.DGRID, T.RGRID, thr)
                okc = [k for k, v in cal.items() if v is not None]
                PLAT[(e, sk, pk)] = {'pick': pick, 'best': max(okc, key=lambda k: cal[k]), 'n_plat': len(pl), 'thr': thr, 'cal': cal}
        for sk in ('S1', 'S2'):
            p85, p10 = PLAT[(e, sk, 'p85')]['pick'], PLAT[(e, sk, 'p10')]['pick']
            PICK[(e, sk)] = p85 if p85 is not None else (p10 if p10 is not None else PLAT[(e, sk, 'p85')]['best'])
    for sk in ('S1', 'S2'):
        TEST.append({'what': f"E0 {sk} 고른 칸 = 50단계", 'got': str(PICK[('E0', sk)]), 'exp': str(tuple(j50['pick'][sk][0]))})
    g0 = j50['grid']
    k0 = next(iter(g0))
    print('고원', {k: (v['pick'], v['n_plat']) for k, v in PLAT.items() if k[0] != 'E0'}, elapsed())
    # ---------------------------------------------------------------- c: 7년 적립(이어 붙임)
    i99 = T.PER['p99']['i0']
    pos = {d: i for i, d in enumerate(T.IX)}
    to_ds = lambda eq: [eq[pos[d] - i99] for d in T.DS]
    eqA99, _ = T.ref('p99')
    DC = {}
    for e in ['E0'] + E4S:
        keep = splice_idx(e)
        wA = min(dca_sp(to_ds(eqA99), keep))
        DC[(e, 'A')] = wA
        for sk in ('S1', 'S2'):
            d, r = PICK[(e, sk)]
            eq = T.cell('p99', d, r, sk == 'S2')[1]
            DC[(e, sk)] = min(dca_sp(to_ds(eq), keep)) / wA
    if not SAMPLE:
        TEST.append({'what': 'E0 A 7년 적립 최악 = 50단계(원)', 'got': DC[('E0', 'A')], 'exp': j50['dca_A']['worst'], 'tol': 1.0})
        for sk in ('S1', 'S2'):
            TEST.append({'what': f"E0 {sk} c(적립 최악 ÷ A) = 50단계", 'got': round(DC[('E0', sk)], 3), 'exp': round(j50['step4'][sk]['dca']['worst'] / j50['dca_A']['worst'], 3)})
    print('7년 적립', elapsed())
    # ---------------------------------------------------------------- a · b: 부트스트랩
    blocks()
    jobs = [(e, i, [(sk, *PICK[(e, sk)], sk == 'S2') for sk in ('S1', 'S2')]) for e in E4S for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    print('시험', [(t['what'], t['got'], t['exp'], t['ok']) for t in TEST])
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    RES = {}
    for e in E4S:
        rs = [BR[(e, i)] for i in range(NB)]
        st = {k: {'succ': pr([r[k] for r in rs], lambda z: z >= NEED35), 'below': pr([r[k] for r in rs], lambda z: z < T.PRIN40)} for k in ('A', 'S1', 'S2')}
        for sk in ('S1', 'S2'):
            ds_, db_ = st[sk]['succ'] - st['A']['succ'], st[sk]['below'] - st['A']['below']
            cr = {'a': ds_ >= 0.05 - 1e-12, 'b': db_ <= 0.02 + 1e-12, 'c': DC[(e, sk)] >= 0.9 - 1e-12,
                  'd': PLAT[(e, sk, 'p85')]['pick'] is not None and PLAT[(e, sk, 'p10')]['pick'] is not None}
            fails = [k for k, v in cr.items() if not v]
            d, r = PICK[(e, sk)]
            RES[(e, sk)] = {'v': '기각' if fails else '채택 후보', 'crit': cr, 'ds': ds_, 'db': db_, 'c': DC[(e, sk)], 'pick': (d, r),
                            'txt': f"{'기각' if fails else '채택 후보'} (d={d} r={r:g} · a {ds_*100:+.1f}%p · b {db_*100:+.1f}%p · c {DC[(e, sk)]:.2f} · 고원 1985~ {'있음' if PLAT[(e, sk, 'p85')]['pick'] else '없음'} · 2010~ {'있음' if PLAT[(e, sk, 'p10')]['pick'] else '없음'}"
                                   + (f" → 미달 {', '.join(fails)})" if fails else ')')}
            print(e, sk, RES[(e, sk)]['txt'])
    rows = []
    for sk, nm in (('S1', 'TQQQ 폭락 매수 S1(룰 없음) 30칸'), ('S2', 'TQQQ 폭락 매수 S2(8월 룰 + 방어 중 발동) 30칸')):
        got = {e: RES[(e, sk)]['txt'] for e in E4S}
        rows.append(('50', nm, '기각', got, classify('기각', {e: RES[(e, sk)]['v'] for e in E4S})))
    notes = ['50: d(고원)는 1985~ 합성 · 2010~ 실물 격자의 거치식 곡선을 사건 날만 빼고 이어 붙인 Calmar 로 다시 찾음(신호는 원래 날짜). E1 · E2 는 2010~ 실물 구간과 안 겹쳐 그 격자는 원래 그대로. 고른 칸 규칙(1985~ 고원 가운데 → 2010~ 고원 가운데 → 1985~ 가장 나은 칸)도 그대로.']
    add_rows(rows, notes)
    _json.dump({'res': {f"{k[0]}|{k[1]}": v for k, v in RES.items()}, 'plat': {f"{k[0]}|{k[1]}|{k[2]}": {kk: vv for kk, vv in v.items() if kk != 'cal'} for k, v in PLAT.items()},
                'test': TEST}, open(BASE_DIR / 'STAGE61_part2_50.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
