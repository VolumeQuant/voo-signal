# -*- coding: utf-8 -*-
"""61단계 2절 — 42단계(200일선 이탈 매도 + 골든크로스 매수 A · B안 × 1 · 2배) 판정을 E1~E4 풀로 다시. 원래 정의 · 격자 · 기준 그대로.
채택 = a(도달 +5%p) · b(원금손실 +2%p 이하) · c(7년 적립 최악 90% 이상) · d(격자 9칸 중 7칸 a) 모두. a · b · d 는 사건 빼기 풀 부트스트랩.
c 는 실제 자료라 a · b · d 가 모두 통과한 칸만 이어 붙인 자료로 잼(아니면 판정과 무관 → '계산 안 함').
사용: py -3.11 -B s61i_42.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
import s42_ma200_gc as M
from s61_leave_one_out import pool61, make_path, synth, cumidx, path_signals, run, YRB, MAYB, K0, BM, BASE_DIR, SAMPLE, N_BOOT, elapsed, blocks
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']
_PP = {}


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    e33 = M.EVB[2033]
    adj, close, hy, rt = make_path(js, 252)
    n = e33 + 2
    c = {1: synth(adj, rt, 1), 2: synth(adj, rt, 2)}
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    sc = M.sched_for(1.0, BM, K0)
    sig = {'aug': path_signals(close, hy)}
    for kind in ('A', 'B'):
        for P, ab in M.CELLS:
            tg = M.ab_state(close, kind, K0, P, ab[0], ab[1])
            sig[M.ckey(kind, P, ab)] = [tg[0]] + tg[:-1]
    out = {}
    for key, hs in sig.items():
        for lv in M.LV:
            out[f"{key}|{lv}"] = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, evals=[e33])['ev'][e33][0]
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    EE = (['E0'] if not SAMPLE else []) + E4S
    jobs = [(e, i) for e in EE for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())
    PRIN40 = M.LUMP0 + sum(M.contrib_amounts(1.0, range(84)))
    j42 = _json.load(open(BASE_DIR / 'STAGE42_ma200_gc.json', encoding='utf-8'))
    RES = {}
    for e in EE:
        BT = {}
        for key in BR[(e, 0)]:
            v = [BR[(e, i)][key] for i in range(NB)]
            BT[key] = {'succ': sum(1 for x in v if x >= M.NEED35) / NB, 'below': sum(1 for x in v if x < PRIN40) / NB}
        for lv in M.LV:
            base = BT[f"aug|{lv}"]
            for kind in ('A', 'B'):
                b_ = BT[f"{M.ckey(kind, *M.BASEC)}|{lv}"]
                da, db = b_['succ'] - base['succ'], b_['below'] - base['below']
                nd = sum(1 for P, ab in M.CELLS if BT[f"{M.ckey(kind, P, ab)}|{lv}"]['succ'] - base['succ'] >= 0.05 - 1e-12)
                ok = {'a': da >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'd': nd >= 7}
                RES[(e, lv, kind)] = {'da': da, 'db': db, 'nd': nd, 'ok': ok, 'need_c': all(ok.values())}
    TEST = []
    if 'E0' in EE:
        for lv in M.LV:
            for kind in ('A', 'B'):
                TEST.append({'what': f"E0 {lv}배 {kind}안 a 도달 차(%p) = 42단계", 'got': round(RES[('E0', lv, kind)]['da'] * 100, 1),
                             'exp': round(j42["judge"][f"{kind}|{lv}"]["da"] * 100, 1)})
    for t in TEST:
        t['ok'] = t['exp'] is None or t['got'] == t['exp']
    print('시험', [(t['what'], t['got'], t['exp'], t['ok']) for t in TEST])
    for e in E4S:
        print(e, {(lv, k): (round(RES[(e, lv, k)]['da'] * 100, 1), round(RES[(e, lv, k)]['db'] * 100, 1), RES[(e, lv, k)]['nd']) for lv in M.LV for k in ('A', 'B')})
    if SAMPLE:
        sys.exit()
    assert all(t['ok'] for t in TEST)
    hold = [(e, lv, k) for e in E4S for lv in M.LV for k in ('A', 'B') if RES[(e, lv, k)]['need_c']]
    pp = lambda v: f"{v*100:+.1f}%p"
    ox = lambda b: 'O' if b else 'X'
    rows = []
    for lv in M.LV:
        for kind in ('A', 'B'):
            got, gk = {}, {}
            for e in E4S:
                r = RES[(e, lv, kind)]
                if r['need_c']:
                    gk[e] = '보류'
                    got[e] = '보류: a · b · d 통과 — c(7년 적립 최악)를 이어 붙인 자료로 재야 함'
                else:
                    gk[e] = '기각'
                    got[e] = f"기각 (a {pp(r['da'])} {ox(r['ok']['a'])} · b {pp(r['db'])} {ox(r['ok']['b'])} · d {r['nd']}/9 {ox(r['ok']['d'])})"
            cls = classify('기각', gk) if '보류' not in gk.values() else '보류: ' + ' · '.join(e for e in E4S if gk[e] == '보류')
            rows.append(('42', f"200일선 이탈 매도 + 골든크로스 매수 {kind}안 {lv}배", '기각', got, cls))
    notes = ['42: 채택은 a · b · c · d 모두라, c(7년 적립 최악 · 실제 자료)는 a · b · d 가 통과한 칸에서만 잼 — ' + ('이번엔 그런 칸 없음(판정은 부트스트랩 기준만으로 정해짐).' if not hold else f"{hold} 보류.")]
    add_rows(rows, notes)
    _json.dump({'res': {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in RES.items()}, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_42.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
