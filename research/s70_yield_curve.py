# -*- coding: utf-8 -*-
"""70단계. 장단기 금리차를 지금 룰의 세 번째 다리(OR)로 재기 — 측정만 · 룰 숫자 · 봇 변경 없음.
자료: FRED 일간 T10Y2Y · T10Y3M(수정 없음) · 그날 값은 다음 거래일부터.
후보(각각 지금 룰에 OR, 두 금리차 모두):
  ① 역전 자체: 금리차 < 0 이 d거래일 연속이면 방어 · 조건이 n일 연속 꺼지면 해제. d = 5 10 20 40 60 · n = 5 10 15 20
  ② 역전 후 복귀: 0 밑에서 0 위로 돌아온 날(다음 거래일)부터 m개월 방어 · m개월 지나면 해제. m = 3 6 9 12 18
  ③ 급격한 가팔라짐: 금리차 − 60거래일 전 금리차 ≥ +x%p 면 방어 · n일 연속 꺼지면 해제. x = 0.5 0.75 1.0 1.25 · n = 5 10 15 20
엔진 · 판 · 잴 것 · 합격 기준 = 68단계와 같음(eng_d · 블록 252 · 1,000경로 · 같은 시드 · E0 ~ E4 · 무작위 가짜 100개).
부트스트랩 경로: 가격 · 신용 다리는 경로 위에서 다시 계산, 금리차 다리는 블록 원래 날짜의 상태를 따라감(68단계 거시 축과 같음).
사용: py -3.11 -B s70_yield_curve.py [--sample] [--workers N]"""
import sys
import random
import json as _json
import datetime as dt
from bisect import bisect_right
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_states_arr
from mahy_lib import confirm_asym
from s34_lib import CUR7, HYLAG
from s68_multifactor_vote import (load_fred, daily_lag1, add_months, spells, quality, real_stats, PEAKS, CRASH, NDX, MA_R, HY_R, EXP_R, run_eng, shift_ex, path_idx, C2R)

EK = ['E0', 'E1', 'E2', 'E3', 'E4']
SPN = {'2Y': ('T10Y2Y', '10년-2년'), '3M': ('T10Y3M', '10년-3개월')}
DG, NG, MG, XG = [5, 10, 20, 40, 60], [5, 10, 15, 20], [3, 6, 9, 12, 18], [0.5, 0.75, 1.0, 1.25]
FAM = {'I': '① 역전 자체', 'U': '② 역전 후 복귀', 'S': '③ 급격한 가팔라짐'}


# ================================================================ 금리차 상태(실제 날짜)
def spread_states():
    ST = {}
    for sk, (sid, _) in SPN.items():
        ser = load_fred(sid)
        lag = daily_lag1(ser)
        val = [None if x is None else x[1] for x in lag]
        neg = [v is not None and v < 0 for v in val]
        for d in DG:
            for n in NG:
                ST[('I', sk, d, n)] = confirm_asym(neg, d, n)
        unv = [ser[i][0] for i in range(1, len(ser)) if ser[i][1] > 0 and ser[i - 1][1] < 0]
        eff = []
        for d_ in unv:
            k = bisect_right(DS, d_)
            if k == 0:
                eff.append(d_ + dt.timedelta(days=1))
            elif k < N:
                eff.append(DS[k])
        for m in MG:
            out = []
            for t in range(N):
                k = bisect_right(eff, DS[t])
                out.append(k > 0 and DS[t] < add_months(eff[k - 1], m))
            ST[('U', sk, m)] = out
        for x in XG:
            raw = [t >= 60 and val[t] is not None and val[t - 60] is not None and val[t] - val[t - 60] >= x - 1e-9 for t in range(N)]
            for n in NG:
                ST[('S', sk, x, n)] = confirm_asym(raw, 1, n)
    return ST


CELLS = [('rule',)] + [('I', sk, d, n) for sk in SPN for d in DG for n in NG] + [('U', sk, m) for sk in SPN for m in MG] + [('S', sk, x, n) for sk in SPN for x in XG for n in NG]
G = {}


def init_worker(g):
    G.update(g)


def cell_def(c, ma, hy, st):
    rule = [a or b for a, b in zip(ma, hy)]
    if c[0] == 'rule':
        return rule
    return [r or bool(s) for r, s in zip(rule, st[c])]


_PP = {}


def path_setup(e, pid):
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)]
    ma = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
    h_ = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ix = path_idx(js, BLOCK)
    st = {c: [G['ST'][c][i] for i in ix] for c in CELLS if c[0] != 'rule'}
    return P, ci, f2, kr, ma, h_, st, close, hy


def task(arg):
    e, pid = arg
    P, ci, f2, kr, ma, h_, st, close, hy = path_setup(e, pid)
    out, cache = {}, {}
    for c in CELLS:
        hs = shift_ex(cell_def(c, ma, h_, st))
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev),)
        out[c] = cache[hk]
    if pid < 20:
        out['chk'] = int(shift_ex(cell_def(('rule',), ma, h_, st)) != path_signals(close, hy))
    return (e, pid), out


def rand_task(arg):
    e, pid, c = arg
    P, ci, f2, kr, ma, h_, st, close, hy = path_setup(e, pid)
    hs = shift_ex(cell_def(c, ma, h_, st))
    W0, W1 = K0, len(hs)
    sp = spells([v == 0.0 for v in hs[W0:W1]])
    nsp = len(sp)
    L = round(sum(b - a + 1 for a, b in sp) / nsp) if nsp else 0
    W = W1 - W0
    if nsp * L > W:
        L = W // max(nsp, 1)
    out = []
    for r in range(100):
        rng = random.Random(SEED + 7000 + 100003 * pid + r)
        cuts = sorted(rng.randint(0, W - nsp * L) for _ in range(nsp))
        x = [1.0] * W1
        pos, prev = W0, 0
        for cu in cuts:
            pos += cu - prev
            prev = cu
            for t in range(pos, min(W1, pos + L)):
                x[t] = 0.0
            pos += L
        x[:W0] = hs[:W0]
        out.append(run_eng(P, ci, f2, kr, x)[0])
    return (e, pid, c), out


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=4))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def neigh(c):
    out = []
    if c[0] == 'I':
        dims = [(2, DG), (3, NG)]
    elif c[0] == 'U':
        dims = [(2, MG)]
    else:
        dims = [(2, XG), (3, NG)]
    for pos, grid in dims:
        i = grid.index(c[pos])
        for j in (i - 1, i + 1):
            if 0 <= j < len(grid):
                x = list(c)
                x[pos] = grid[j]
                out.append(tuple(x))
    return out


I23 = (bisect_right(DS, D(2022, 12, 31)), bisect_right(DS, D(2024, 12, 31)) - 1)


def ret_2324(dfn):
    eq, _ = simulate(DS, C2R, [0.0 if v else 1.0 for v in dfn], COST, CASH_D)
    return eq[I23[1]] / eq[I23[0]] - 1, sum(dfn[I23[0]:I23[1] + 1]) / (I23[1] - I23[0] + 1)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    ST = spread_states()
    RS = {}
    for c in CELLS:
        dfn = cell_def(c, MA_R, HY_R, ST)
        RS[c] = real_stats(dfn)
        RS[c]['r2324'], RS[c]['d2324'] = ret_2324(dfn)
    print('실제 날짜', elapsed())
    g = {'ST': ST}
    blocks()
    BR = runjobs(nw, task, [(e, i) for e in EK for i in range(NB)], g)
    print('부트스트랩', len(BR), elapsed())

    def agg(e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5), 'defr': sum(z[2] for z in rs) / NB}
    AG = {(e, c): agg(e, c) for e in EK for c in CELLS}
    RULE = CELLS[0]
    base = {e: AG[(e, RULE)] for e in EK}
    TEST = [{'what': '경로 신호: 지금 룰 칸 = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0},
            {'what': '실제 날짜: 지금 룰 칸 = cal(QQQ).exp 다른 날 수', 'got': float(sum(1 for a, b in zip(cell_def(RULE, MA_R, HY_R, ST), EXP_R) if a != (b == 0.0))), 'exp': 0.0, 'tol': 0}]
    s2y = ST[('I', '2Y', 5, 5)]
    k0 = DS.index(D(2022, 7, 6)) if D(2022, 7, 6) in DS else None
    first = next((DS[t] for t in range(N) if s2y[t] and DS[t].year == 2022), None)
    TEST.append({'what': '예시: T10Y2Y 2022-07-06 처음 0 아래 · d=5 → 방어 상태 첫날(다음 날 체결)', 'got': str(first), 'exp': '2022-07-13', 'tol': 0})
    if not SAMPLE:
        g65 = _json.load(open(BASE_DIR / 'STAGE65_wife_general.json', encoding='utf-8'))['G']['E0|2|d65']
        TEST.append({'what': 'E0 지금 룰 도달 + 원금손실 = 65단계 d65', 'got': base['E0']['succ'] + base['E0']['below'], 'exp': g65['succ'] + g65['below'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12
    J = {}
    for c in CELLS[1:]:
        J[c] = {'j1': AG[('E0', c)]['succ'] >= base['E0']['succ'] + 0.02 - 1e-12 and AG[('E0', c)]['below'] <= base['E0']['below'] + 1e-12,
                'n2': sum(better(e, c) for e in EK[1:]), 'j3': all(better('E0', x) for x in neigh(c))}
        J[c]['j2'] = J[c]['n2'] >= 3
    CAND = [c for c in CELLS[1:] if J[c]['j1'] and J[c]['j2'] and J[c]['j3']]
    RR = runjobs(nw, rand_task, [('E0', i, c) for c in CAND for i in range(NB)], g) if CAND else {}
    for c in CAND:
        rsucc = [sum(1 for i in range(NB) if RR[('E0', i, c)][r] >= NEED35) / NB for r in range(100)]
        J[c]['rand'] = {'pct': sum(1 for v in rsucc if v < AG[('E0', c)]['succ'] - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
        J[c]['j4'] = J[c]['rand']['pct'] >= 0.95 - 1e-12
    PASS = [c for c in CAND if J[c].get('j4')]
    print('무작위', len(CAND), elapsed())

    # ---------------------------------------------------------------- 후보(가족 × 금리차)별 최고 칸 · 원인
    rule_q = quality([a or b for a, b in zip(MA_R, HY_R)])
    BEST, CAUSE = {}, {}
    for f in FAM:
        for sk in SPN:
            cs = [c for c in CELLS[1:] if c[0] == f and c[1] == sk]
            bc = max(cs, key=lambda c: (AG[('E0', c)]['succ'] - max(0.0, AG[('E0', c)]['below'] - base['E0']['below']), -AG[('E0', c)]['below']))
            BEST[(f, sk)] = bc
            add = ST[bc]
            qa = quality(add)
            cz = []
            for (ca, cb), p in zip(CRASH, PEAKS):
                i6, i3, ie = bisect_right(DS, add_months(DS[p], -6)) - 1, bisect_right(DS, add_months(DS[p], 3)) - 1, bisect_right(DS, cb) - 1
                if any(add[t] for t in range(i6, i3 + 1)):
                    cz.append('제때')
                elif any(add[t] for t in range(i3 + 1, ie + 1)):
                    f_ = next(t for t in range(i3 + 1, ie + 1) if add[t])
                    cz.append(f"㉮ 늦게({(DS[f_] - DS[p]).days / 30.44:+.0f}개월)")
                else:
                    cz.append('㉰ 안 켜짐')
            tags = sorted(set(x[0] for x in cz if x[0] in '㉮㉰') | ({'㉯'} if qa['fa'] > rule_q['fa'] else set()))
            CAUSE[(f, sk)] = {'crash': cz, 'fa': qa['fa'], 'n': qa['n'], 'on': qa['on'], 'tags': tags}

    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"

    def cn(c):
        if c[0] == 'rule':
            return '지금 룰'
        s_ = SPN[c[1]][1]
        if c[0] == 'I':
            return f"① {s_} d={c[2]} n={c[3]}"
        if c[0] == 'U':
            return f"② {s_} m={c[2]}"
        return f"③ {s_} x={c[2]:g} n={c[3]}"
    b0 = base['E0']
    top = []
    for f in FAM:
        for sk in SPN:
            ps = [c for c in PASS if c[0] == f and c[1] == sk]
            bc = BEST[(f, sk)]
            a0 = AG[('E0', bc)]
            if ps:
                top.append(f"{FAM[f]} · {SPN[sk][1]}: **2차 후보** — {' · '.join(cn(c) for c in ps)}")
            else:
                j = J[bc]
                fails = [n_ for k, n_ in (('j1', '①'), ('j2', '②'), ('j3', '③')) if not j[k]] + ([] if bc not in CAND else (['④'] if not j.get('j4') else []))
                top.append(f"{FAM[f]} · {SPN[sk][1]}: **기각** — 가장 나은 칸 {cn(bc)} E0 도달 {pc(a0['succ'])} · 원금손실 {pc(a0['below'])} ({pp(a0['succ'] - b0['succ'])} · {pp(a0['below'] - b0['below'])}) · 못 넘은 기준 {' '.join(fails)} · 2023~24 2배 계좌 {RS[bc]['r2324']*100:+.0f}% (지금 룰 {RS[RULE]['r2324']*100:+.0f}%)")
    L_ = ['# 70단계. 장단기 금리차를 지금 룰의 세 번째 다리로 재기 (측정만)', ''] + [f"**{x}**  " for x in top] + ['',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 E0 ~ E4 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          f"엔진 = `eng_defaults.eng_d`(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2 · ISA 방어 현금 원화). 비교 기준 = 지금 룰 E0 {pc(b0['succ'])} · {pc(b0['below'])}. ①~③ 통과 칸 {len(CAND)}개 · 넷 다 통과 {len(PASS)}개.", '',
          '가장 나은 칸 = 그 후보 · 금리차 안에서 E0 (도달 − 원금손실 증가분)이 가장 큰 칸.', '',
          '## 1. 전 칸 — 부트스트랩 + 실제 날짜', '',
          '칸 = 도달 · 원금손실 (E0 은 7년 중 낙폭 중앙도). 실제 = 1999-04 ~ 나스닥100 2배 · 세전 · 적립 없음 · 체결 다음 날 · 매매비용 0.1%.', '',
          '| 칸 | E0 | E1 | E2 | E3 | E4 | ① | ② | ③ 이웃 | 방어 비율(부트 · 실제) | 헛경보 · 매도 | 큰 하락 2000 / 2008 / 2022 | 2023~24 2배 계좌(방어 비율) |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a0, r = AG[('E0', c)], RS[c]
        row = f"| {'**지금 룰**' if c == RULE else cn(c)} | {pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}% | " + ' | '.join(f"{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}" for e in EK[1:])
        if c == RULE:
            row += ' | 기준 | | |'
        else:
            j = J[c]
            row += f" | {'O' if j['j1'] else 'X'} {pp(a0['succ'] - b0['succ'])} · {pp(a0['below'] - b0['below'])} | {'O' if j['j2'] else 'X'} {j['n2']}/4 | {'O' if j['j3'] else 'X'} |"
        row += f" {a0['defr']*100:.0f}% · {r['def']*100:.0f}% | {r['fa']} · {r['sells']} | {' / '.join(f'{x*100:.0f}%' for x in r['dd'])} | {r['r2324']*100:+.0f}% ({r['d2324']*100:.0f}%) |"
        L_.append(row)
    L_ += ['', '## 2. 판정 (재기 전에 고정 · 넷 다 통과해야 2차 후보)', '']
    if CAND:
        L_ += ['| 칸 | ① | ② | ③ | ④ 무작위 100개 | 결과 |', '|---|---|---|---|---|---|']
        for c in CAND:
            j = J[c]
            L_.append(f"| {cn(c)} | O | O ({j['n2']}/4) | O | {'O' if j['j4'] else 'X'} (가짜보다 높은 비율 {j['rand']['pct']*100:.0f}% · 가짜 중앙 {pc(j['rand']['med'])} · 상위 5% 선 {pc(j['rand']['p95'])}) | {'**2차 후보**' if c in PASS else '기각'} |")
    else:
        L_.append('①~③ 을 모두 통과한 칸이 없어 무작위 비교는 하지 않음.')
    L_ += ['', '## 3. 2023~2024 (역전 중 나스닥 상승) 방어 때문에 놓친 수익 — 후보 · 금리차별 가장 나은 칸', '',
           f"지금 룰: 2배 계좌 {RS[RULE]['r2324']*100:+.0f}% · 그 2년 방어 비율 {RS[RULE]['d2324']*100:.0f}%", '',
           '| 후보 | 칸 | 2배 계좌 2023~24 | 지금 룰 대비 | 그 2년 방어 비율 |', '|---|---|---|---|---|']
    for (f, sk), bc in BEST.items():
        r = RS[bc]
        L_.append(f"| {FAM[f]} · {SPN[sk][1]} | {cn(bc)} | {r['r2324']*100:+.0f}% | {(r['r2324'] - RS[RULE]['r2324'])*100:+.0f}%p | {r['d2324']*100:.0f}% |")
    L_ += ['', '## 4. 원인 (68단계 8절 방식 · 가장 나은 칸의 금리차 다리 단독)', '',
           f"기준: 큰 하락 고점 −6 ~ +3개월 안에 켜지면 제때 · 그 뒤 하락 구간 안이면 ㉮ 늦게 · 끝까지 안 켜지면 ㉰ · 헛경보(켜진 뒤 12개월 안 나스닥100 −15% 안 빠짐)가 지금 룰({rule_q['fa']}번)보다 많으면 ㉯.", '',
           '| 후보 | 칸 | 2000-03 | 2007-10 | 2021-11 | 켜짐 · 켜진 비율 | 헛경보 | 판정 |', '|---|---|---|---|---|---|---|---|']
    for (f, sk), cz in CAUSE.items():
        L_.append(f"| {FAM[f]} · {SPN[sk][1]} | {cn(BEST[(f, sk)])} | {' | '.join(cz['crash'])} | {cz['n']}번 · {cz['on']*100:.0f}% | {cz['fa']} | **{' · '.join(cz['tags']) or '해당 없음'}** |")
    L_ += ['', '2차 시도는 사용자 승인 뒤에 함.', '', '## 제가 정한 것', '',
           '1. **그날 값은 다음 거래일부터**: 거래일 t 에는 t 보다 앞선 마지막 FRED 관측을 씀. 연속일은 거래일로 셈(FRED 휴일은 앞 값 유지). 상태는 그날 종가 판정 → 다음 날 체결(지금 룰과 같음). 예시: T10Y2Y 2022-07-06 처음 0 아래 → d=5 면 2022-07-13 상태 켜짐(시험 표).',
           '2. **② 복귀일** = 하루라도 0 밑이던 다음 관측이 0 위로 올라선 날. 그날마다 m개월 창을 새로 엶(68단계와 같음).',
           '3. **③** = 오늘 값 − 60거래일 전 값 ≥ x 인 날을 조건 켜짐으로 보고 바로 방어, n일 연속 꺼지면 해제.',
           '4. **이웃** = 같은 후보 · 같은 금리차에서 격자 한 칸 옆(d · n · m · x 각각 ±1칸) 모두. **같은 방향** = E0 도달이 지금 룰보다 높고 원금손실 같거나 낮음.',
           '5. **2023~24 놓친 수익** = 실제 날짜 2배 계좌의 2022-12-30 종가 ~ 2024-12-31 종가 수익률(세전 · 적립 없음).',
           '6. 헛경보 · 큰 하락 낙폭 · 무작위 비교 정의는 68단계 그대로.', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE70_sample.md' if SAMPLE else 'STAGE70_yield_curve.md'), L_)
    ck = lambda c: '|'.join(str(x) for x in c)
    if not SAMPLE:
        _json.dump({'summary': top, 'pass': [ck(c) for c in PASS], 'cand': [ck(c) for c in CAND], 'best': {f"{f}|{sk}": ck(c) for (f, sk), c in BEST.items()},
                    'boot': {f"{e}|{ck(c)}": v for (e, c), v in AG.items()}, 'real': {ck(c): v for c, v in RS.items()},
                    'judge': {ck(c): v for c, v in J.items()}, 'cause': {f"{f}|{sk}": v for (f, sk), v in CAUSE.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE70_yield_curve.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for x in top:
        print(x)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print('끝', elapsed())
