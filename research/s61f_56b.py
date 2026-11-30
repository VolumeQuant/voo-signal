# -*- coding: utf-8 -*-
"""61단계 2절 — 56b(계곡 매수 18칸) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 그대로.
판정 = a · b · c · d · e 모두 만족해야 채택 후보. 부트스트랩 기준(a 의 도달 · 원금손실 · 선, c, d, e)은 사건 빼기 풀로 다시 잼.
a 의 A 기준 셋째 조건(7년 적립 최악 ≥ A 의 90%) · b(지수 시대 굴리기)는 실제 자료라, 그 칸이 나머지를 다 통과할 때만 따로 다시 잼(아니면 판정에 영향 없음 → '계산 안 함').
e(사건 블록 빼기)는 E 와 그 사건을 함께 뺀 풀(같은 구간이면 E 풀 그대로).
사용: py -3.11 -B s61f_56b.py [--sample] [--workers N]"""
import sys
import datetime as _dt
import json as _json
from multiprocessing import Pool
import s56b_valley as V
from s61_leave_one_out import pool61, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks, SEED, NEED35
from s61b_part2_57_59 import pool_ex, EVS
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']
PO = [(None, 252), (None, 504)] + [(x, 252) for x in V.EVX]


def get_pool(e, x, Lb):
    if x is None:
        return pool61(e, Lb)
    _, a, b = V.EVX[x]
    return pool_ex([EVS[e], (a, b - _dt.timedelta(days=1))], Lb, SEED + 900 + 10 * E4S.index(e) + sum(ord(c) for c in x) + Lb)


_PP = {}


def task(arg):
    e, x, Lb, pid = arg
    if (e, x, Lb) not in _PP:
        _PP[(e, x, Lb)] = get_pool(e, x, Lb)
    js = _PP[(e, x, Lb)][pid]
    adj, close, hy, rt = V.make_path(js, Lb)
    c1 = V.synth(adj, rt, 1)
    ci = V.cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = V.path_signals(close, hy)
    dd = V.ddser(close)
    a_ = (V.YRB, V.MAYB, V.SC40, V.K0, V.E33)
    out = {'A': V.run_v(c1, ci, hs, dd, *a_, 0.0, 'P1', 'R1', V.E33)[0], 'BH': V.run_v(c1, ci, hs, dd, *a_, 0.0, 'P1', 'R3', V.E33)[0]}
    for c in V.CELLS3:
        out[c] = V.run_v(c1, ci, hs, dd, *a_, c[0], c[1], c[2], V.E33)[0]
    for w in V.LINE_W:
        if w < 1:
            out[('LR', w)] = V.run_w(c1, ci, [w * h for h in hs], *a_, evals=[V.E33])['ev'][V.E33][0]
        out[('LN', w)] = V.run_w(c1, ci, [w] * V.NP, *a_, evals=[V.E33])['ev'][V.E33][0]
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    jobs = [(e, x, Lb, i) for e in E4S for x, Lb in PO for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())

    def agg(e, x, Lb, key):
        v = [BR[(e, x, Lb, i)][key] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < V.PRIN40) / NB}

    TEST = []
    RES = {}
    j61 = _json.load(open(BASE_DIR / 'STAGE61_leave_one_out.json', encoding='utf-8'))
    for e in E4S:
        BT = {}
        for x, Lb in PO:
            for key in ['A', 'BH'] + V.CELLS3 + [('LR', w) for w in V.LINE_W if w < 1] + [('LN', w) for w in V.LINE_W]:
                BT[(x, Lb, key)] = agg(e, x, Lb, key)
        if not SAMPLE:
            for key, k6 in (('A', 'R1'), ('BH', 'B1')):
                TEST.append({'what': f"{e} 계곡 엔진 {key} 도달 + 원금손실 = 61단계 1절 {k6}", 'got': BT[(None, 252, key)]['succ'] + BT[(None, 252, key)]['below'],
                             'exp': j61['boot'][f"{e}|252|{k6}"]['succ'] + j61['boot'][f"{e}|252|{k6}"]['below'], 'tol': 1e-12})

        def line_at(x, Lb, kind, below):
            pts = [((BT[(x, Lb, 'A')] if kind == 'LR' else BT[(x, Lb, ('LN', 1.0))]) if w == 1 else BT[(x, Lb, (kind, w))]) for w in V.LINE_W]
            for p0, p1 in zip(pts, pts[1:]):
                lo, hi = sorted((p0['below'], p1['below']))
                if lo - 1e-12 <= below <= hi + 1e-12:
                    if hi - lo < 1e-12:
                        return max(p0['succ'], p1['succ'])
                    t_ = (below - p0['below']) / (p1['below'] - p0['below'])
                    return p0['succ'] + t_ * (p1['succ'] - p0['succ'])
            return None

        JUD = {}
        for c in V.CELLS3:
            kind = 'LN' if c[2] == 'R3' else 'LR'
            m = BT[(None, 252, c)]
            A_ = BT[(None, 252, 'A')]
            dA, dB = m['succ'] - A_['succ'], m['below'] - A_['below']
            aA_pre = dA >= 0.05 - 1e-12 and dB <= 0.02 + 1e-12          # 셋째 조건(7년 적립 최악 비율)은 이 둘이 될 때만 필요
            la = line_at(None, 252, kind, m['below'])
            dL = None if la is None else m['succ'] - la
            aL = dL is not None and dL >= 0.05 - 1e-12
            br = 'A' if (aA_pre or not aL) else 'L'

            def metric(x, Lb, cc=c):
                mm = BT[(x, Lb, cc)]
                if br == 'A':
                    return mm['succ'] - BT[(x, Lb, 'A')]['succ']
                la_ = line_at(x, Lb, kind, mm['below'])
                return None if la_ is None else mm['succ'] - la_

            sg = lambda v: None if v is None else (v > 0) - (v < 0)
            m0 = metric(None, 252)
            nb_ = [(x2, c[1], c[2]) for x2 in V.XS3 if abs(x2 - c[0]) > 1e-9 and abs(x2 - c[0]) < 0.11] + [(c[0], 'P2' if c[1] == 'P1' else 'P1', c[2])]
            nbv = {V.CN(n_): metric(None, 252, n_) for n_ in nb_}
            c_ok = m0 is not None and all(v is not None and sg(v) == sg(m0) for v in nbv.values())
            d5 = metric(None, 504)
            d_ok = m0 is not None and d5 is not None and sg(d5) == sg(m0)
            ev_ = {V.EVX[t][0]: metric(t, 252) for t in V.EVX}
            e_ok = m0 is not None and all(v is not None and sg(v) == sg(m0) for v in ev_.values())
            need_hist = (aA_pre or aL) and c_ok and d_ok and e_ok           # 이때만 a 셋째 조건 · b 가 판정을 가름
            JUD[V.CN(c)] = {'dA': dA, 'dB': dB, 'aA_pre': aA_pre, 'dL': dL, 'aL': aL, 'm0': m0, 'c_ok': c_ok, 'd5': d5, 'd_ok': d_ok, 'ev': ev_, 'e_ok': e_ok, 'need_hist': need_hist,
                            'pass_wo_hist': need_hist}
        cand = [k for k, v in JUD.items() if v['need_hist']]
        best = max(JUD, key=lambda k: JUD[k]['dA'])
        RES[e] = {'jud': JUD, 'cand': cand, 'best': best, 'A': BT[(None, 252, 'A')]}
        print(e, '실제 자료 필요 칸', cand, '· A 대비 가장 나은 칸', best, f"{JUD[best]['dA']*100:+.1f}%p", f"원금손실 {JUD[best]['dB']*100:+.1f}%p")
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    pp = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    got, hold = {}, []
    for e in E4S:
        r = RES[e]
        j = r['jud'][r['best']]
        if r['cand']:
            got[e] = f"보류: {' · '.join(r['cand'])} 가 a(도달 · 원금손실 또는 선) · c · d · e 통과 — a 셋째(7년 적립 최악) · b(지수 시대) 를 이어 붙인 실제 자료로 다시 재야 함"
            hold.append(e)
        else:
            got[e] = f"18칸 전부 탈락 (A 대비 가장 나은 칸 {r['best']} 도달 {pp(j['dA'])} · 원금손실 {pp(j['dB'])})"
    gk = {e: ('18칸 전부 탈락' if not RES[e]['cand'] else '보류') for e in E4S}
    cls = classify('18칸 전부 탈락', gk) if not hold else '보류: ' + ' · '.join(hold) + ' 에서 실제 자료 기준이 판정을 가름(아래 줄)'
    rows = [('56b', '계곡 매수 18칸(R1 · R2 · R3 × P1 · P2 × 10 · 20 · 30%)', '18칸 전부 탈락', got, cls)]
    notes = ['56b: 판정 a 의 셋째 조건(7년 적립 최악 ≥ A 의 90%)과 b(지수 시대 굴리기)는 실제 자료라, 나머지 기준(a 의 도달 · 원금손실 또는 고정 현금 선 · c · d · e)을 모두 통과한 칸이 있을 때만 다시 잼. '
             + ('이번엔 그런 칸이 E1 ~ E4 모두 없어 판정은 부트스트랩 기준만으로 정해짐.' if not hold else f"{' · '.join(hold)} 에 그런 칸이 있어 보류.")]
    add_rows(rows, notes)
    _json.dump({'res': RES, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_56b.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
    print(f"총 {elapsed()}")
