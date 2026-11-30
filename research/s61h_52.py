# -*- coding: utf-8 -*-
"""61단계 2절 — 52단계(가 = 49 공포탐욕 격자 보완 · 나 = A 위 TQQQ 갈아타기 결합 864칸) 판정을 E1~E4 로 다시. 원래 정의 · 격자 · 기준 · 고른 칸 규칙 그대로.
Calmar 는 각 칸의 거치식 곡선을 그 사건 날만 빼고 이어 붙여 계산(신호는 원래 날짜 · 1절과 같은 방식 · 연수 = 남은 날의 달력 일수 합).
나의 채택 = d(고원 1999~ · 2011~ 양쪽 + 한 사건 빼기 유지) 그리고 ((i) 또는 (ii)). d 가 미달이면 (i) · (ii) 와 무관하게 기각이라, d 가 통과한 판만 부트스트랩을 돌림.
사용: py -3.11 -B s61h_52.py"""
import sys
import json as _json
import itertools
import s52_combo as C
import s49_grid as G49
from s61_leave_one_out import EV, BASE_DIR, elapsed
from s61_part2_util import add_rows, classify

E4S = ['E1', 'E2', 'E3', 'E4']


def sp_mets(eq, i0, cal, e):
    _, a, b = EV[e]
    ks = [k for k in range(i0, len(cal)) if a is None or not (a <= cal[k] <= b)]
    out, days = [1.0], 0
    for k in ks[1:]:
        out.append(out[-1] * eq[k - i0] / eq[k - 1 - i0])
        days += (cal[k] - cal[k - 1]).days
    pk, mdd = out[0], 0.0
    for v in out:
        pk = max(pk, v)
        mdd = min(mdd, v / pk - 1)
    cagr = out[-1] ** (365.25 / days) - 1
    return cagr / abs(mdd) if mdd < 0 else None


if __name__ == '__main__':
    TEST = []
    j52 = _json.load(open(BASE_DIR / 'STAGE52_combo.json', encoding='utf-8'))
    # ================================================================ 가
    GA = {e: {} for e in ['E0'] + E4S}
    for pk in ('pub', 'apx'):
        P = G49.PERIODS[pk]
        i0 = P['i0']
        eqA, _ = G49.lump(G49.C1Q, G49.EXP_Q, i0)
        curves = {}
        for x in range(5, 51, 5):
            for y in range(45, 96, 5):
                if y <= x:
                    continue
                xa = x if pk == 'pub' else G49.map_x(x)[0]
                ya = y if pk == 'pub' else G49.map_y(y)[0]
                sig = G49.fg_state(P['fg'], xa, ya, i0)
                eq, tr, inv = G49.sim0(sig, i0)
                curves[(x, y)] = (eq, sum(1 for _, a, b in tr if b == 1))
        for e in GA:
            A_ = sp_mets(eqA, i0, G49.DS, e)
            cal = {k: (None if nb == 0 else sp_mets(eq, i0, G49.DS, e)) for k, (eq, nb) in curves.items()}
            okc = {k: v for k, v in cal.items() if v is not None}
            best = max(okc, key=okc.get)
            GA[e][pk] = {'A': A_, 'best': best, 'ratio': okc[best] / A_, 'near': [k for k, v in okc.items() if v >= 0.9 * A_]}
    TEST.append({'what': 'E0 가 근사 가장 나은 칸 · A 비율 = 52단계(x=25 · y=55 · 21%)', 'got': f"{GA['E0']['apx']['best']} {GA['E0']['apx']['ratio']*100:.0f}%", 'exp': '(25, 55) 21%'})
    TEST.append({'what': 'E0 가 공개본 가장 나은 칸 · A 비율 = 52단계(x=15 · y=95 · 62%)', 'got': f"{GA['E0']['pub']['best']} {GA['E0']['pub']['ratio']*100:.0f}%", 'exp': '(15, 95) 62%'})
    print('가', elapsed())
    # ================================================================ 나: 864칸 곡선(한 번) → 판마다 Calmar
    CELLS = [dict(zip(C.KEYS, vals)) for vals in itertools.product(*[C.LV[k] for k in C.KEYS])]
    CUR = {}
    for pk, P in C.P52.items():
        sigA = ['Q' if e else 'C' for e in C.EXI]
        CUR[(pk, 'A')] = C.sim3(sigA, P['i0'], P['Q'], P['T'], sigA[P['i0']])[0]
        for c in CELLS:
            CUR[(pk, tuple(c[k] for k in C.KEYS))] = C.run52(pk, c)[1]
    print('나 곡선', len(CELLS), elapsed())
    NA = {}
    for e in ['E0'] + E4S:
        GR = {pk: {ct: sp_mets(CUR[(pk, ct)], C.P52[pk]['i0'], C.IX, e) for ct in (tuple(c[k] for k in C.KEYS) for c in CELLS)} for pk in C.P52}
        thr = {pk: sp_mets(CUR[(pk, 'A')], C.P52[pk]['i0'], C.IX, e) for pk in C.P52}
        KEEP = {}
        for k in C.OFF:
            gains = []
            for pk in C.P52:
                rows = {}
                for lv in C.LV[k]:
                    cal = [v for ct, v in GR[pk].items() if ct[C.KEYS.index(k)] == lv and v is not None]
                    rows[lv] = sum(cal) / len(cal) if cal else None
                gains.append(max(rows[lv] - rows[C.OFF[k]] for lv in C.LV[k] if lv != C.OFF[k]))
            KEEP[k] = all(g >= 0.05 for g in gains)
        AX = {'d': C.LV['d'], 'r': C.LV['r']}
        for k in ('x', 'v', 'att', 'y'):
            if KEEP[k]:
                AX[k] = C.LV[k]
        PL = {}
        for pk in C.P52:
            cal = {}
            for ct, v in GR[pk].items():
                c = dict(zip(C.KEYS, ct))
                if all(c[k] == C.OFF[k] for k in C.OFF if k not in AX):
                    cal[tuple(c[k] for k in AX)] = v
            pl, nc, pick = C.plateau_nd(cal, AX, thr[pk])
            best = max((k for k in cal if cal[k] is not None), key=lambda k: cal[k])
            PL[pk] = {'pick': pick, 'best': best, 'n_plat': len(pl), 'n_ge_A': sum(1 for v in cal.values() if v is not None and v >= thr[pk]), 'A': thr[pk], 'bestcal': cal[best]}
        cd_plat = PL['p99']['pick'] is not None and PL['p11']['pick'] is not None
        NA[e] = {'keep': KEEP, 'axes': list(AX), 'PL': PL, 'cd_plat': cd_plat}
        print(e, '남은 축', list(AX), {pk: (v['pick'], v['n_plat'], v['n_ge_A']) for pk, v in PL.items()}, elapsed())
    TEST.append({'what': 'E0 나 남은 축 = 52단계', 'got': str(NA['E0']['axes']), 'exp': str(j52['axes'])})
    TEST.append({'what': 'E0 나 고원 1999~ · 2011~ 없음 = 52단계', 'got': str((NA['E0']['PL']['p99']['pick'], NA['E0']['PL']['p11']['pick'])), 'exp': str((None, None))})
    for t in TEST:
        t['ok'] = t['got'] == t['exp']
    print('시험', [(t['what'], t['got'], t['ok']) for t in TEST])
    assert all(t['ok'] for t in TEST)
    hold = [e for e in E4S if NA[e]['cd_plat']]
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    rows = []
    gk, gtxt = {}, {}
    for e in E4S:
        nr = [GA[e][pk] for pk in ('pub', 'apx')]
        gk[e] = '세분할 구역 없음' if not any(g['near'] for g in nr) else 'A 의 90% 이상 칸 있음'
        gtxt[e] = f"{gk[e]} (가장 나은 칸 A 의 {max(g['ratio'] for g in nr)*100:.0f}%)"
    rows.append(('52', '가 · 49 공포탐욕 격자 넓혀 보기', '세분할 구역 없음(A 의 62% 이하)', gtxt, classify('세분할 구역 없음', gk)))
    nk, ntxt = {}, {}
    for e in E4S:
        p = NA[e]['PL']
        if NA[e]['cd_plat']:
            nk[e] = '보류'
            ntxt[e] = '보류: 고원이 두 기간 모두 생김 — 한 사건 빼기 · (i) · (ii) 를 다시 재야 함'
        else:
            nk[e] = '기각'
            ntxt[e] = (f"기각 (d 미달: 고원 1999~ {'있음' if p['p99']['pick'] else '없음'} · 2011~ {'있음' if p['p11']['pick'] else '없음'} · "
                       f"A 이상 칸 {p['p99']['n_ge_A']} · {p['p11']['n_ge_A']} / 72)")
    rows.append(('52', '나 · A 위 TQQQ 갈아타기 결합 864칸', '기각', ntxt, classify('기각', nk) if not hold else '보류: ' + ' · '.join(hold)))
    notes = ['52: Calmar 는 각 칸의 거치식 곡선을 사건 날만 빼고 이어 붙여 다시 계산(신호 · 공포탐욕 · VIX 는 원래 날짜 값). 나 의 채택 조건 d(고원이 1999~ · 2011~ 양쪽)가 미달이면 (i) · (ii) 와 상관없이 기각이라, 부트스트랩 · 7년 적립은 d 가 통과한 판에서만 잼 — '
             + ('이번엔 E1 ~ E4 모두 d 미달.' if not hold else f"{' · '.join(hold)} 에서 d 의 고원이 생겨 보류.")
             + ' 남은 축(주효과 +0.05 기준)도 판마다 다시 고름: ' + ' / '.join(f"{e} {'·'.join(NA[e]['axes'])}" for e in E4S) + '.']
    add_rows(rows, notes)
    _json.dump({'ga': {e: {pk: {k: (str(v) if k == 'best' else v) for k, v in g.items() if k != 'near'} | {'n_near': len(g['near'])} for pk, g in GA[e].items()} for e in GA},
                'na': {e: {'keep': NA[e]['keep'], 'axes': NA[e]['axes'], 'cd_plat': NA[e]['cd_plat'],
                           'PL': {pk: {k: (str(v) if k in ('pick', 'best') else v) for k, v in pl.items()} for pk, pl in NA[e]['PL'].items()}} for e in NA},
                'test': TEST}, open(BASE_DIR / 'STAGE61_part2_52.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for r in rows:
        print(r)
    print(f"총 {elapsed()}")
