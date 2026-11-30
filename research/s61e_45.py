# -*- coding: utf-8 -*-
"""61단계 2절 — 45단계(목표 닿으면 잠그기 · 잔잔할 때만 2배) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 · N(9.58억 · 스트레스 12.59억) 그대로.
실험 2 판정 3(앞구간 1999-04 ~ 2006-06 MDD): E1 은 지시대로 뺌 · E2 ~ E4 는 빼는 구간이 앞구간 밖이라 원래 값 그대로(앞구간 · 그때까지의 변동성 분포가 안 바뀜).
사용: py -3.11 -B s61e_45.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
import s45_lock_vol as S
from s61_leave_one_out import pool61, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks, q
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']
_PP = {}


def task(arg):
    e, Lb, pid = arg
    if (e, Lb) not in _PP:
        _PP[(e, Lb)] = pool61(e, Lb)
    js = _PP[(e, Lb)][pid]
    adj, close, hy, rt = S.make_path(js, Lb)
    c1, c2 = S.synth(adj, rt, 1), S.synth(adj, rt, 2)
    ci = S.cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = S.path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    mends = S.BM[:84]
    out = {'fix': {}, 'sec': {}, 'lock': {}, 'vol': {}}
    for w in S.WS_:
        ev_ = [S.E33] + (mends if w == 1.0 else [])
        r = S.run(c1, c2, ci, hs, S.YRB, S.MAYB, S.SC40, w, S.K0, S.E33, evals=ev_)
        out['fix'][w] = r['ev'][S.E33][0]
        if w == 1.0:
            sec = S.sec_series(r['ev'], mends[:83], rt, S.SC40, S.E33)
            cache = {}
            for k in S.KS:
                kk = S.lock_k(sec, S.NM * k, 82)
                if kk is None:
                    out['lock'][k] = out['fix'][w]
                    continue
                if kk not in cache:
                    cache[kk] = S.run(c1, c2, ci, S.locked(hs, mends[kk]), S.YRB, S.MAYB, S.SC40, w, S.K0, S.E33, evals=[S.E33])['ev'][S.E33][0]
                out['lock'][k] = cache[kk]
    vol = S.vol20(close)
    bme = [m for m in S.BME_ if m <= S.E33]
    for p in S.PS:
        dec = S.vol_dec(vol, ex, bme, p)
        wt = S.wt_from(dec, bme, S.NP)
        out['vol'][p] = S.run_sw(c1, c2, ci, hs, wt, S.YRB, S.MAYB, S.SC40, S.K0, S.E33, evals=[S.E33])['ev'][S.E33][0]
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    EE = (['E0'] if not SAMPLE else []) + E4S
    jobs = [(e, Lb, i) for e in EE for Lb in S.LBS for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8')) if (BASE_DIR / 'STAGE45_lock_and_vol.json').exists() else None
    # 실험 2 판정 3 (원래 자료 · E2 ~ E4 공통)
    a_seg, b_seg = S.bisect_left(S.DS, S.SEG[0][1]), S.bisect_right(S.DS, S.SEG[0][2]) - 1
    DM = {}
    for p in S.PS:
        wt, dec = S.wt_real(p)
        eq, _ = S.lump_var(S.EXP, wt)
        hd_f = [t for t in range(1, S.N) if S.EXP[t - 1] and a_seg <= t <= b_seg]
        avg_f = 1 + sum(wt[t] for t in hd_f) / len(hd_f)
        eqm = S.simulate(S.DS, S.mix_curve(avg_f - 1), S.EXP, S.COST, S.CASH_D)[0]
        DM[p] = S.seg_metrics(eq, S.SEG[0][1], S.SEG[0][2])['mdd'] - S.seg_metrics(eqm, S.SEG[0][1], S.SEG[0][2])['mdd']
    RES, TEST = {}, []
    for e in EE:
        BT = {}
        for Lb in S.LBS:
            rs = [BR[(e, Lb, i)] for i in range(NB)]
            for w in S.WS_:
                v = [r['fix'][w] for r in rs]
                BT[(Lb, 'fix', w)] = {'below': pr(v, lambda x: x < S.PRIN40), 's3': pr(v, lambda x: x >= S.NM), 's5': pr(v, lambda x: x >= S.NST)}
            for k in S.KS:
                v = [r['lock'][k] for r in rs]
                BT[(Lb, 'lock', k)] = {'below': pr(v, lambda x: x < S.PRIN40), 's3': pr(v, lambda x: x >= S.NM), 's5': pr(v, lambda x: x >= S.NST)}
            for p in S.PS:
                v = [r['vol'][p] for r in rs]
                BT[(Lb, 'vol', p)] = {'below': pr(v, lambda x: x < S.PRIN40), 's3': pr(v, lambda x: x >= S.NM)}
        line = lambda Lb: [(BT[(Lb, 'fix', w)]['below'], BT[(Lb, 'fix', w)]['s3']) for w in S.WS_]
        J1 = {}
        for k in S.KS:
            c = {Lb: {'d1': BT[(Lb, 'lock', k)]['s3'] - BT[(Lb, 'fix', 1.0)]['s3'], 'd3': BT[(Lb, 'lock', k)]['s3'] - S.interp_line(line(Lb), BT[(Lb, 'lock', k)]['below'])} for Lb in S.LBS}
            c['d2'] = BT[(252, 'lock', 1.10)]['s5'] - BT[(252, 'fix', 1.0)]['s5']
            c['ok'] = {'1': c[252]['d1'] >= 0.05 - 1e-12, '2': c['d2'] >= 0.03 - 1e-12, '3': c[252]['d3'] >= 0.05 - 1e-12, '4': (c[504]['d1'] > 0) == (c[252]['d1'] > 0)}
            J1[k] = c
        if not any(J1[k]['ok']['1'] for k in S.KS):
            v1 = '기각. 잠금 계열 전부 폐기'
        elif any(all(J1[k]['ok'].values()) for k in S.KS):
            v1 = '채택(' + ' · '.join(f"k={k:.2f}" for k in S.KS if all(J1[k]['ok'].values())) + ')'
        elif any(J1[k]['ok']['1'] and J1[k]['ok']['3'] and J1[k]['ok']['4'] for k in S.KS):
            v1 = '집값이 가정대로일 때만 유효(' + ' · '.join(f"k={k:.2f}" for k in S.KS if J1[k]['ok']['1'] and J1[k]['ok']['3'] and J1[k]['ok']['4']) + ')'
        else:
            v1 = '기각(1번은 통과했으나 3 또는 4 미달 칸뿐)'
        J2 = {}
        for p in S.PS:
            J2[p] = {Lb: {'d1': BT[(Lb, 'vol', p)]['s3'] - S.interp_line(line(Lb), BT[(Lb, 'vol', p)]['below'])} for Lb in S.LBS}
        sg = [(J2[p][252]['d1'] > 0) for p in S.PS]
        for p in S.PS:
            c = J2[p]
            c['ok'] = {'1': c[252]['d1'] >= 0.05 - 1e-12, '2': sg[0] == sg[1], '4': (c[504]['d1'] > 0) == (c[252]['d1'] > 0)}
            if e != 'E1':
                c['ok']['3'] = DM[p] >= -0.05 - 1e-12
        pass2 = [p for p in S.PS if all(J2[p]['ok'].values())]
        v2 = ('채택(' + ' · '.join(f"p={p}" for p in pass2) + ')') if pass2 else '기각'
        RES[e] = {'v1': v1, 'v2': v2, 'J1': J1, 'J2': J2, 'BT': {f"{k}": v for k, v in BT.items()}}
        print(e, v1, '|', v2)
    if 'E0' in RES:
        TEST.append({'what': 'E0 다시 잰 실험 1 판정 = 45단계 원래', 'got': RES['E0']['v1'], 'exp': '집값이 가정대로일 때만 유효(k=1.10)'})
        TEST.append({'what': 'E0 다시 잰 실험 1 k=1.10 판정 1 차(%p) = 45단계 +6.6', 'got': round(RES['E0']['J1'][1.10][252]['d1'] * 100, 1), 'exp': 6.6})
        TEST.append({'what': 'E0 다시 잰 실험 2 p=75 선 대비(%p) = 45단계 −1.3', 'got': round(RES['E0']['J2'][75][252]['d1'] * 100, 1), 'exp': -1.3})
        TEST.append({'what': '실험 2 판정 3 p=50 앞구간 MDD 차(%p) = 45단계 −8.9', 'got': round(DM[50] * 100, 1), 'exp': -8.9})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', [(t['what'], t['got'], t['ok']) for t in TEST])
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    pp = lambda v: f"{v*100:+.1f}%p"

    def g1(e):
        c = RES[e]['J1'][1.10]
        return f"{RES[e]['v1']} (k=1.10: 1번 {pp(c[252]['d1'])} · 2번 {pp(c['d2'])} · 3번 {pp(c[252]['d3'])})"

    def g2(e):
        b = max(S.PS, key=lambda p: RES[e]['J2'][p][252]['d1'])
        return f"{RES[e]['v2']} (나은 칸 p={b} 선 대비 {pp(RES[e]['J2'][b][252]['d1'])})"

    o1, o2 = RES['E0']['v1'], RES['E0']['v2']
    rows = [('45', '실험 1 목표 닿으면 잠그기(k=1.00 · 1.10 · 2배+룰)', o1, {e: g1(e) for e in E4S}, classify(o1, {e: RES[e]['v1'] for e in E4S})),
            ('45', '실험 2 잔잔할 때만 2배(p=50 · 75)', '기각', {e: g2(e) for e in E4S}, classify('기각', {e: RES[e]['v2'] for e in E4S}))]
    notes = ['45 실험 2 판정 3(앞구간 1999-04 ~ 2006-06 MDD)은 E1 에서 지시대로 뺐고, E2 ~ E4 는 빼는 구간이 앞구간 밖이라 원래 값 그대로(p=50 ' + pp(DM[50]) + ' · p=75 ' + pp(DM[75]) + ' → 둘 다 X).']
    add_rows(rows, notes)
    _json.dump({'res': RES, 'dm': DM, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_45.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
