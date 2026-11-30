# -*- coding: utf-8 -*-
"""61단계 2절 — 25단계(공포 매수 3배 전량 22룰) 판정을 E1~E4 로 다시. 원래 정의 · 격자 · 기준 그대로(stage25_fear_3x.py 의 식을 옮김 — 그 파일은 불러오면 전체가 돌아서).
세 구간(1999-04~ · 2006-06~ · 2011-09~) 성적은 각 룰의 거치식 곡선을 사건 날만 빼고 이어 붙여 계산(신호는 원래 날짜). CAGR 연수 · 7년 창 = 뺀 날만큼 당긴 '이은 날짜'.
⑥(부트스트랩 지는 비율)은 ①~⑤ 를 모두 통과한 룰이 있을 때만 필요 — 없으면 판정과 무관해 계산 안 함.
사용: py -3.11 -B s61l_25.py"""
import sys
import json as _json
import datetime as _d
from s25_lib import *
from s61_leave_one_out import EV as EVS, BASE_DIR
from s61_part2_util import add_rows, classify

TS, HS = [30, 35, 40], [5, 6, 7]
VARS = [('기본', False), ('V2', True)]
E5 = ['E0', 'E1', 'E2', 'E3', 'E4']


def trig_a(T, rsi=RSI, vix=VIX):
    return [(r is not None and v is not None and r < 30 and v >= T) for r, v in zip(rsi, vix)]


def trig_c1(T, H, rsi=RSI, vix=VIX, hy=HYV):
    return [(r is not None and v is not None and h is not None and r < 30 and v >= T and h < H) for r, v, h in zip(rsi, vix, hy)]


def trig_c2(T, rsi=RSI, vix=VIX, fall=HYFALL):
    return [(r is not None and v is not None and r < 30 and v >= T and f) for r, v, f in zip(rsi, vix, fall)]


def trig_b():
    return [(r is not None and f is not None and r < 30 and f < 10) for r, f in zip(RSI, FG)]


def spl(ds, eq, e):
    """이어 붙임: (남은 날 실제 날짜, 이은 날짜, 곡선)."""
    _, a, b = EVS[e]
    ks = [k for k in range(len(ds)) if a is None or not (a <= ds[k] <= b)]
    vd, sh = [], 0
    for n_, k in enumerate(ks):
        if n_ and ks[n_ - 1] != k - 1:
            sh += (ds[k - 1] - ds[ks[n_ - 1]]).days
        vd.append(ds[k] - _d.timedelta(days=sh))
    c = [1.0]
    for k in ks[1:]:
        c.append(c[-1] * eq[k] / eq[k - 1])
    return [ds[k] for k in ks], vd, c


def perf_e(trig, v2, athp, e):
    out = {}
    for pk, start in PERIODS:
        i0 = pidx(start)
        ds, adj, close = DS[i0:], ADJ[i0:], CLOSE[i0:]
        if trig is None:
            tgt = [0 if d else 1 for d in DEF[i0:]]
        else:
            tgt, _ = positions_fear(DEF[i0:], close, athp[i0:], trig[i0:], v2)
        e0, e1 = sim_pos(adj, close, tgt, 0.0), sim_pos(adj, close, tgt, COST)
        dk, vd, c0 = spl(ds, e0, e)
        _, _, c1 = spl(ds, e1, e)
        me = month_ends(dk)
        cm = contrib_map(dk, me)
        d7 = dca_roll(dk, c0, win_ends(vd, 7), me, cm)
        out[pk] = {'m0': strip(metrics(vd, c0)), 'm1': strip(metrics(vd, c1)), 'd7w': min(d7)}
    return out


def early_count(trig, v2, athp, e):
    """1999~2010 발동 수(사건 구간 안 발동은 뺌) · 전 기간 발동 수."""
    _, a, b = EVS[e]
    i0 = pidx(PERIODS[0][1])
    tgt, ev = positions_fear(DEF[i0:], CLOSE[i0:], athp[i0:], trig[i0:], v2)
    ds = DS[i0:]
    dd = [ds[t] for t, _, _ in ev if a is None or not (a <= ds[t] <= b)]
    return sum(1 for d in dd if d < D(2011, 1, 1)), len(dd)


if __name__ == '__main__':
    j25 = _json.load(open(BASE_DIR / 'stage25_result.json', encoding='utf-8'))
    OUT = {}
    for e in E5:
        CUR = perf_e(None, False, ATH52_PREV, e)
        RULES = []
        for vn, v2 in VARS:
            for T in TS:
                RULES.append((f"(a) VIX≥{T} {vn}", 'a', v2, trig_a(T), {'T': T, 'var': vn}))
        RES = {nm: perf_e(tr, v2, ATH52_PREV, e) for nm, kind, v2, tr, meta in RULES}
        avgcal = lambda nm: sum(RES[nm][pk]['m0']['calmar'] for pk in PKEYS) / len(PKEYS)
        BEST_T = {vn: max(TS, key=lambda T: (avgcal(f"(a) VIX≥{T} {vn}"), -T)) for vn, _ in VARS}
        for vn, v2 in VARS:
            T = BEST_T[vn]
            for H in HS:
                RULES.append((f"(c1) VIX≥{T} · HY<{H}% {vn}", 'c1', v2, trig_c1(T, H), {'T': T, 'H': H, 'var': vn}))
            RULES.append((f"(c2) VIX≥{T} · HY<20일 전 {vn}", 'c2', v2, trig_c2(T), {'T': T, 'var': vn}))
        if FG:
            for vn, v2 in VARS:
                RULES.append((f"(b) F&G<10 {vn}", 'b', v2, trig_b(), {'var': vn}))
        for vn, v2 in VARS:
            for T in TS:
                RULES.append((f"(a′) VIX≥{T} {vn}", 'a2', v2, trig_a(T), {'T': T, 'var': vn}))
        ATHP = {'a2': ATH_PREV}
        META = {}
        for nm, kind, v2, tr, meta in RULES:
            if nm not in RES:
                RES[nm] = perf_e(tr, v2, ATHP.get(kind, ATH52_PREV), e)
            META[nm] = (kind, v2, meta, tr)
        p1 = lambda nm, pk: RES[nm][pk]['m0']['calmar'] > CUR[pk]['m0']['calmar']

        def neighbors(nm):
            kind, v2, meta, _ = META[nm]
            vn = meta['var']
            if kind in ('a', 'a2'):
                i = TS.index(meta['T'])
                return [f"({'a' if kind == 'a' else 'a′'}) VIX≥{TS[j]} {vn}" for j in (i - 1, i + 1) if 0 <= j < len(TS)]
            if kind == 'c1':
                i = HS.index(meta['H'])
                return [f"(c1) VIX≥{meta['T']} · HY<{HS[j]}% {vn}" for j in (i - 1, i + 1) if 0 <= j < len(HS)]
            return None
        JUD = {}
        for nm in RES:
            kind, v2, meta, tr = META[nm]
            pks = PKEYS if kind != 'b' else ['2011-09~']
            j = {'p1': {pk: p1(nm, pk) for pk in pks}, 'p2': {pk: RES[nm][pk]['m0']['mdd'] >= CUR[pk]['m0']['mdd'] * 1.2 for pk in pks},
                 'p4': {pk: RES[nm][pk]['m1']['calmar'] > CUR[pk]['m1']['calmar'] for pk in pks}, 'p5': {pk: RES[nm][pk]['d7w'] >= CUR[pk]['d7w'] for pk in pks}}
            nb = neighbors(nm)
            j['p3'] = None if nb is None else sum(1 for x in nb if all(p1(x, pk) for pk in PKEYS)) * 2 >= len(nb)
            fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('④', 'p4'), ('⑤', 'p5')) if not all(j[k].values())]
            if j['p3'] is False:
                fails.append('③')
            fails = sorted(set(fails), key='①②③④⑤⑥'.index)
            early, nall = early_count(tr, v2, ATHP.get(kind, ATH52_PREV), e) if kind != 'b' else (0, 0)
            ok2011 = all(j[k]['2011-09~'] for k in ('p1', 'p2', 'p4', 'p5'))
            okold = all(j[k].get(pk, False) for k in ('p1', 'p2', 'p4', 'p5') for pk in PKEYS[:2])
            if kind == 'b':
                v = '기각 — 2011~ 자료뿐'
            elif kind in ('c1', 'c2') and early == 0:
                v = '표본 부족 — 기각'
            elif not fails:
                v = '⑥ 필요'
            elif ok2011 and not okold:
                v = 'V자 표본 효과 — 기각'
            else:
                v = '기각'
            j.update(verdict=v, fails=fails, early=early)
            JUD[nm] = j
        OUT[e] = {'best_T': BEST_T, 'jud': JUD, 'cur': {pk: CUR[pk]['m0']['calmar'] for pk in PKEYS}}
        print(e, BEST_T, {nm: (j['verdict'], ''.join(j['fails'])) for nm, j in JUD.items()}, elapsed())
    TEST = []
    for pk in PKEYS:
        TEST.append({'what': f"E0 현행 {pk} Calmar = 25단계", 'got': round(OUT['E0']['cur'][pk], 6), 'exp': round(j25['current'][pk]['m0']['calmar'], 6)})
    for nm, j in OUT['E0']['jud'].items():
        oj = j25['rules'][nm]['judge']
        ov = oj['verdict'].replace('기각 — 2011~ 자료뿐(1999~ · 2006~ 검증 불가)', '기각 — 2011~ 자료뿐').split(' · ')[0]
        gv = j['verdict']
        if gv == '⑥ 필요':
            gv = '후보' if '⑥' not in oj['fails'] else ov
        TEST.append({'what': f"E0 {nm} 판정 · ①~⑤ 탈락 = 25단계", 'got': (gv, ''.join(j['fails'])), 'exp': (ov, ''.join(f for f in oj['fails'] if f != '⑥'))})
    for t in TEST:
        t['ok'] = t['exp'] is None or t['got'] == t['exp']
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t for t in TEST if not t['ok']])
    assert all(t['ok'] for t in TEST)
    need6 = {e: [nm for nm, j in OUT[e]['jud'].items() if j['verdict'] == '⑥ 필요'] for e in E5[1:]}
    E4S = E5[1:]
    got, gk = {}, {}
    for e in E4S:
        J = OUT[e]['jud']
        if need6[e]:
            gk[e] = '보류'
            got[e] = '보류: ' + ' · '.join(need6[e]) + ' 가 ①~⑤ 통과 — ⑥(부트스트랩)을 사건 빼기 풀로 재야 함'
            continue
        gk[e] = '후보 0'
        nv = sum(1 for j in J.values() if j['verdict'].startswith('V자'))
        ns = sum(1 for j in J.values() if j['verdict'].startswith('표본'))
        p1all = [nm for nm, j in J.items() if all(j['p1'].values()) and j['verdict'] != '기각 — 2011~ 자료뿐']
        got[e] = f"22룰 후보 0 (표본 부족 {ns} · V자 표본 효과 {nv} · ① 세 구간 통과 {len(p1all)}룰)"
    cls = classify('후보 0', gk) if not any(need6.values()) else '보류: ' + ' · '.join(e for e in E4S if need6[e])
    rows = [('25', '공포 매수 3배 전량 22룰', '기각(22룰 후보 0)', got, cls)]
    notes = ['25: 세 구간 성적(①②④⑤)은 각 룰 곡선을 사건 날만 빼고 이어 붙여 다시 셈(E1 은 1999-04~ 구간이 2003-01 부터가 됨). ⑥(부트스트랩)은 ①~⑤ 를 다 넘은 룰이 있을 때만 필요 — '
             + ('이번엔 없음.' if not any(need6.values()) else f"{need6} 보류.") + ' (c) 표본 부족 = 사건 구간 밖 1999~2010 발동 0건.']
    add_rows(rows, notes)
    _json.dump({'out': OUT, 'test': TEST}, open(BASE_DIR / 'STAGE61_part2_25.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(rows)
    print(f"총 {elapsed()}")
