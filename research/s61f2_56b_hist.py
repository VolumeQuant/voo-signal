# -*- coding: utf-8 -*-
"""61단계 2절 — 56b E1 판 보류 칸(부트스트랩 기준 a · c · d · e 통과)의 실제 자료 기준을 이어 붙인 자료로 다시.
a 셋째 조건 = 7년 적립 최악 ≥ A 의 90%(QQQ 1999~ 에서 E1 날을 빼고 이은 곡선 · 39단계 창 · 세전) · b = (가) ^IXIC · (다) ^GSPC 시대 굴리기에서 4개 시대 중 3개 이상 나음(E1 날을 빼고 이음).
신호 · 낙폭 상태는 원래 날짜 값 그대로(61단계 1절과 같은 방식). 사용: py -3.11 -B s61f2_56b_hist.py"""
import json as _json
from multiprocessing import Pool
import s56b_valley as V
from s61_leave_one_out import EV, splice_idx, splice_curve, windows_on, BASE_DIR, elapsed, q, D
from s56_state_sizing import ERAS

_, A1, B1 = EV['E1']
CELLS = None


def sp_idx(ds):
    return [i for i, d in enumerate(ds) if not (A1 <= d <= B1)]


def roll_sp(arg):
    key, c = arg
    S, on, _ = V.idx_set(key)
    keep = sp_idx(S['ds'])
    P, CA = splice_curve(S['c'], keep), splice_curve(S['ci'], keep)
    on_, dd_ = [on[i] for i in keep], [S['dd'][i] for i in keep]
    ds_ = [S['ds'][i] for i in keep]
    mons = []
    for i, d in enumerate(ds_):
        if not mons or (mons[-1][0], mons[-1][1]) != (d.year, d.month):
            mons.append([d.year, d.month, i, i])
        else:
            mons[-1][3] = i
    mons = mons[:-1]
    out = []
    for s in range(0, len(mons) - V.NMON7 + 1):
        ms = mons[s:s + V.NMON7]
        t0, t1 = ms[0][2], ms[-1][3]
        sc = {m[3]: 1.0 for m in ms}
        v, rho = V.sim_p(P, CA, on_, dd_, sc, t0, t1, c[0], c[1], c[2])
        ws = [1 - rho] * len(P) if c[2] == 'R3' else [(1 - rho) * h for h in on_]
        v0 = V.comp_p(P, CA, ws, sc, t0, t1)
        out.append((ds_[t0], v, v0))
    return arg, out


if __name__ == '__main__':
    j = _json.load(open(BASE_DIR / 'STAGE61_part2_56b.json', encoding='utf-8'))
    cand = j['res']['E1']['cand']
    CN2C = {V.CN(c): c for c in V.CELLS3}
    cells = [CN2C[k] for k in cand]
    TEST = []
    # ---- a 셋째: 7년 적립 최악 (QQQ 1999~ · E1 날 빼고 이음)
    keep = splice_idx('E1')
    wins = windows_on(keep)
    C1s, CIs = splice_curve(V.C1H, keep), splice_curve(V.CIH, keep)
    HSs = [V.HS_H[k] for k in keep]
    DDI = V.ddser(V.IDX_C)
    DDs = [DDI[V.II[k]] for k in keep]
    H7 = {}
    for key in [('A',)] + cells:
        x, pm, r_ = (0.0, 'P1', 'R1') if key == ('A',) else key
        ends = [V.sim_p(C1s, CIs, HSs, DDs, dict(w['sch']), w['i0'], w['e'], x, pm, r_)[0] for w in wins]
        H7[key] = min(ends)
    j61 = _json.load(open(BASE_DIR / 'STAGE61_leave_one_out.json', encoding='utf-8'))
    TEST.append({'what': 'E1 이어 붙임 A 7년 적립 최악 = 61단계 1절 1배 + 룰(원)', 'got': H7[('A',)], 'exp': j61['dca7']['E1|R1']['worst'], 'tol': 1.0})
    print('7년 적립', elapsed())
    # ---- b: 시대 굴리기
    args = [(k, c) for k in ('가', '다') for c in cells] + [(k, (0.0, 'P1', 'R1')) for k in ('가', '다')]
    with Pool(10) as pool:
        RR = dict(pool.map(roll_sp, args, chunksize=1))
    for k in ('가', '다'):
        TEST.append({'what': f"({k}) 이어 붙인 굴리기: x=0·R1 = 같은 현금 0% 최대 비율 차", 'got': max(abs(v / v0 - 1) for _, v, v0 in RR[(k, (0.0, 'P1', 'R1'))]), 'exp': 0.0, 'tol': 1e-9})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-9
    assert all(t['ok'] for t in TEST), TEST
    OUT = {}
    for c in cells:
        jd = j['res']['E1']['jud'][V.CN(c)]
        wr = H7[c] / H7[('A',)]
        aA = jd['aA_pre'] and wr >= 0.90 - 1e-12
        a_ok = aA or jd['aL']
        bk = {}
        for k in ('가', '다'):
            n4 = 0
            for en, a, b_ in ERAS:
                xs = [v / v0 - 1 for d, v, v0 in RR[(k, c)] if a <= d <= b_]
                if xs and sum(xs) / len(xs) > 0:
                    n4 += 1
            bk[k] = n4
        b_ok = all(v >= 3 for v in bk.values())
        OUT[V.CN(c)] = {'wr': wr, 'aA': aA, 'aL': jd['aL'], 'a': a_ok, 'b': bk, 'b_ok': b_ok, 'pass': a_ok and b_ok and jd['c_ok'] and jd['d_ok'] and jd['e_ok'],
                        'dA': jd['dA'], 'dB': jd['dB'], 'dL': jd['dL']}
        print(V.CN(c), OUT[V.CN(c)])
    PASS = [k for k, v in OUT.items() if v['pass']]
    j['res']['E1']['hist'] = OUT
    j['res']['E1']['hist_test'] = TEST
    _json.dump(j, open(BASE_DIR / 'STAGE61_part2_56b.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    # ---- md 줄 고치기
    pp = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    p = BASE_DIR / 'STAGE61_leave_one_out.md'
    s = p.read_text(encoding='utf-8')
    old_cell = [ln for ln in s.split('\n') if ln.startswith('| 56b |')][0]
    parts = old_cell.split(' | ')
    best = max(OUT, key=lambda k: OUT[k]['dA'])
    b0 = OUT[best]
    e1 = (f"채택 후보 {' · '.join(PASS)}" if PASS else
          f"18칸 전부 탈락 (부트스트랩 기준을 넘은 R3 5칸이 실제 자료 기준에서 걸림 — 예 {best}: 도달 {pp(b0['dA'])} · 원금손실 {pp(b0['dB'])} · 7년 적립 최악 A 의 {b0['wr']*100:.0f}% · 시대 (가) {b0['b']['가']}/4 · (다) {b0['b']['다']}/4)")
    parts[3] = e1
    from s61_part2_util import classify
    gk = {'E1': '18칸 전부 탈락' if not PASS else '채택 후보', 'E2': '18칸 전부 탈락', 'E3': '18칸 전부 탈락', 'E4': '18칸 전부 탈락'}
    parts[-1] = f"**{classify('18칸 전부 탈락', gk)}** |"
    new_cell = ' | '.join(parts)
    s = s.replace(old_cell, new_cell)
    note_old = [ln for ln in s.split('\n') if ln.startswith('- 56b: 판정 a 의 셋째')][0]
    det = ' / '.join(f"{k}: a {'O' if v['a'] else 'X'}(도달 {pp(v['dA'])} · 원금손실 {pp(v['dB'])} · 적립 최악 {v['wr']*100:.0f}% · 선 대비 {pp(v['dL'])}) · b {'O' if v['b_ok'] else 'X'}({v['b']['가']}/4 · {v['b']['다']}/4)" for k, v in OUT.items())
    s = s.replace(note_old, '- 56b: 판정 a 의 셋째 조건(7년 적립 최악 ≥ A 의 90%)과 b(지수 시대 굴리기)는 실제 자료라, 나머지 기준을 모두 통과한 칸이 있을 때만 다시 잼. '
                  'E2 ~ E4 는 그런 칸 없음. E1(닷컴 뺀) 판은 룰 없는 R3 5칸이 부트스트랩 기준을 넘어, E1 날을 빼고 이은 실제 자료(QQQ 1999~ 7년 적립 · ^IXIC · ^GSPC 시대 굴리기 · 신호 · 낙폭은 원래 날짜 값)로 다시 잼 → ' + det + '.')
    from s61_part2_util import refresh
    s = refresh(s, None)
    p.write_text(s, encoding='utf-8')
    print(new_cell)
    print(f"총 {elapsed()}")
