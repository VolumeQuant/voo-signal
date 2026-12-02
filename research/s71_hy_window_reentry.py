# -*- coding: utf-8 -*-
"""71단계. HY 숫자 두 개 + 재매수 방식 재기 — 측정만 · 룰 숫자 · 봇 변경 없음. 판정 기준 판 = E1(닷컴 제외 · 2026-12-02 사용자 결정).
A. HY 숫자(한 번에 하나): 기준 저점 기간 W = 42 63 84 105 126(지금) 168 210 252 · 비교 기간 L = 5 10 15 20(지금) 30 40 60
B. 재매수 방식(매도 그대로): R0 지금(켜진 다리 모두 꺼져야) · R1 처음 원인만(방어를 일으킨 다리만 꺼지면) · R2 하나만 꺼져도(켜진 다리 중 하나가 꺼지면)
엔진 = eng_defaults.eng_d(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2) · 세후 부트스트랩 블록 252 · 1,000경로 · 61단계 E0 ~ E4 풀 · 같은 시드.
변경 후보 기준(재기 전 고정 · 셋 다): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② A = 이웃 칸 모두 E1 같은 방향 · B = E2~E4 중 둘 이상 같은 방향
  ③ 실제 날짜 2배 계좌 2008 · 2022 큰 하락 낙폭이 지금보다 5%p 넘게 나빠지지 않음.
사용: py -3.11 -B s71_hy_window_reentry.py [--sample] [--workers N]"""
import sys
import json as _json
import datetime as dt
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_states_arr
from s34_lib import CUR7, HYLAG, cal
from s68_multifactor_vote import real_stats, run_eng, MA_R, HY_R, NDX

EK = ['E0', 'E1', 'E2', 'E3', 'E4']
AX = {'win': [42, 63, 84, 105, 126, 168, 210, 252], 'lag': [5, 10, 15, 20, 30, 40, 60]}
AXN = {'win': 'HY 기준 저점 기간 W', 'lag': 'HY 비교 기간 L'}
RN = {'R0': 'R0 지금(켜진 다리 모두 꺼져야)', 'R1': 'R1 처음 원인만', 'R2': 'R2 하나만 꺼져도'}
BASEC = ('R', 'R0')
CELLS = [BASEC] + [(ax, v) for ax in AX for v in AX[ax] if v != CUR7[ax]] + [('R', 'R1'), ('R', 'R2')]


def reentry(m, h, mode):
    """방어 상태(True = 방어). 들어감 = 켜진 다리(재매수 때 켜져 있어 무시한 다리는 한 번 꺼졌다 다시 켜져야 셈). 나옴 = R0 다리 모두 꺼짐 · R1 들어갈 때 켜진 다리 모두 꺼짐 · R2 방어 중 켜져 있던 다리 하나라도 꺼짐."""
    out, d, cause, ign = [], False, set(), set()
    prev = {'m': False, 'h': False}
    for a, b in zip(m, h):
        cur = {'m': a, 'h': b}
        ign = {l for l in ign if cur[l]}
        if not d:
            on = {l for l in cur if cur[l] and l not in ign}
            if on:
                d, cause = True, on
        else:
            if mode == 'R0':
                ex = not (a or b)
            elif mode == 'R1':
                ex = all(not cur[l] for l in cause)
            else:
                ex = any(prev[l] and not cur[l] for l in cur)
            if ex:
                d = False
                ign = {l for l in cur if cur[l]}
        prev = cur
        out.append(d)
    return out


def legs(close, hy, p):
    m_ = ma_states_arr(close, 200, p['S'], p['B'])
    h_ = hy_states_arr(hy, p['win'], p['margin'], p['ne'], p['nx'], p['lag'])
    return m_, [False] * HYLAG + h_[:-HYLAG]


def cell_def(c, close, hy):
    p = dict(CUR7)
    if c[0] != 'R':
        p[c[0]] = c[1]
    m_, h_ = legs(close, hy, p)
    return reentry(m_, h_, c[1] if c[0] == 'R' else 'R0')


def shift_ex(dfn):
    ex = [0.0 if v else 1.0 for v in dfn]
    return [ex[0]] + ex[:-1]


_PP = {}


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)]
    out, cache = {}, {}
    for c in CELLS:
        hs = shift_ex(cell_def(c, close, hy))
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev),)
        out[c] = cache[hk]
    if pid < 20:
        out['chk'] = int(shift_ex(cell_def(BASEC, close, hy)) != path_signals(close, hy))
    return (e, pid), out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    CQ = cal('QQQ')
    REAL = {}
    for c in CELLS:
        if c[0] == 'R':
            REAL[c] = reentry(MA_R, HY_R, c[1])
        else:
            REAL[c] = [x == 0.0 for x in CQ.exp(dict(CUR7, **{c[0]: c[1]}))]
    RS = {c: real_stats(REAL[c]) for c in CELLS}
    TEST = [{'what': '실제 날짜 R0 = cal(QQQ).exp 지금 룰 다른 날 수', 'got': float(sum(1 for a, b in zip(REAL[BASEC], CQ.exp(CUR7)) if a != (b == 0.0))), 'exp': 0.0, 'tol': 0}]
    T_m = [False, False, False, False, True, True, True, True, False, False]
    T_h = [False, True, True, True, True, True, False, False, False, False]
    TEST.append({'what': '손 예시(지시 예): HY 로 방어(색인 1) → 색인 4 200일선도 켜짐 → HY 색인 6 꺼짐 · 200일선 색인 8 꺼짐 — R0 / R1 / R2',
                 'got': ' / '.join(''.join('1' if x else '0' for x in reentry(T_m, T_h, r)) for r in ('R0', 'R1', 'R2')),
                 'exp': '0111111100 / 0111110000 / 0111110000', 'tol': 0})
    print('실제 날짜', elapsed())
    blocks()
    jobs = [(e, i) for e in EK for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(BR), elapsed())

    def agg(e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5), 'defr': sum(z[2] for z in rs) / NB}
    AG = {(e, c): agg(e, c) for e in EK for c in CELLS}
    base = {e: AG[(e, BASEC)] for e in EK}
    TEST.append({'what': '경로 신호: R0 = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0})
    if not SAMPLE:
        TEST.append({'what': 'E1 지금 룰 = 62-b 지금 값(E1)', 'got': base['E1']['succ'] + base['E1']['below'],
                     'exp': (lambda j: j['succ'] + j['below'])(_json.load(open(BASE_DIR / 'STAGE62b_reentry_fine.json', encoding='utf-8'))['boot']['E1|nx|20']), 'tol': 1e-12})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12

    def gc(ax, v):
        return BASEC if v == CUR7[ax] else (ax, v)
    dd0 = RS[BASEC]['dd']
    J = {}
    for c in CELLS[1:]:
        j1 = AG[('E1', c)]['succ'] >= base['E1']['succ'] + 0.02 - 1e-12 and AG[('E1', c)]['below'] <= base['E1']['below'] + 1e-12
        if c[0] == 'R':
            n2 = sum(better(e, c) for e in ('E2', 'E3', 'E4'))
            j2, w2 = n2 >= 2, f"{n2}/3"
        else:
            g_ = AX[c[0]]
            i = g_.index(c[1])
            nb = [gc(c[0], g_[k]) for k in (i - 1, i + 1) if 0 <= k < len(g_)]
            j2 = all(x != BASEC and better('E1', x) for x in nb)
            w2 = ' '.join(f"{g_[k]}{'O' if gc(c[0], g_[k]) != BASEC and better('E1', gc(c[0], g_[k])) else 'X'}" for k in (i - 1, i + 1) if 0 <= k < len(g_))
        j3 = all(RS[c]['dd'][k] >= dd0[k] - 0.05 - 1e-12 for k in (1, 2))
        J[c] = {'j1': j1, 'j2': j2, 'w2': w2, 'j3': j3}
    PA = [c for c in CELLS[1:] if c[0] != 'R' and all(J[c][k] for k in ('j1', 'j2', 'j3'))]
    PB = [c for c in CELLS[1:] if c[0] == 'R' and all(J[c][k] for k in ('j1', 'j2', 'j3'))]

    # ---------------------------------------------------------------- 실제 날짜 재매수일 차이
    def rebuys(dfn):
        return [t for t in range(1, N) if dfn[t - 1] and not dfn[t]]
    rb = {r: rebuys(REAL[('R', r)]) for r in RN}
    f60 = lambda t: (NDX[min(N - 1, t + 60)] / NDX[t] - 1) if t is not None else None
    DIFF = []
    for r in ('R1', 'R2'):
        for t in rb[r]:
            if t in rb['R0']:
                continue
            t0 = next((u for u in rb['R0'] if u > t), None)
            sold = next((u for u in range(t + 1, N) if REAL[('R', r)][u]), None)
            DIFF.append({'mode': r, 'd': str(DS[t]), 'f60': f60(t), 'r0': str(DS[t0]) if t0 is not None else '(아직 방어)', 'r0f60': f60(t0), 'gap': (t0 - t) if t0 is not None else None,
                         'resell': str(DS[sold]) if sold is not None and (t0 is None or sold < t0) else '', 'mid': (min(NDX[t:(t0 if t0 is not None else N - 1) + 1]) / NDX[t] - 1)})
    DIFF.sort(key=lambda x: (x['d'], x['mode']))

    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    cn = lambda c: RN[c[1]] if c[0] == 'R' else f"{AXN[c[0]]} {c[1]}"
    b1 = base['E1']

    def line(PS, cs, nm):
        if PS:
            return f"{nm} 변경 후보: **있음** — " + ' · '.join(cn(c) for c in PS) + ' (룰은 안 바꿈 · 보고만)'
        bc = max(cs, key=lambda c: (AG[('E1', c)]['succ'] - max(0.0, AG[('E1', c)]['below'] - b1['below'])))
        a1 = AG[('E1', bc)]
        fails = [n_ for k, n_ in (('j1', '①'), ('j2', '②'), ('j3', '③')) if not J[bc][k]]
        return f"{nm} 변경 후보: **없음** — 가장 나은 칸 {cn(bc)} E1 {pc(a1['succ'])} · {pc(a1['below'])} ({pp(a1['succ'] - b1['succ'])} · {pp(a1['below'] - b1['below'])}) · 못 넘은 기준 {' '.join(fails)}"
    lA = line(PA, [c for c in CELLS[1:] if c[0] != 'R'], 'A')
    lB = line(PB, [c for c in CELLS[1:] if c[0] == 'R'], 'B')
    L_ = ['# 71단계. HY 숫자 두 개 + 재매수 방식 (측정만 · 판정 기준 판 E1)', '', f"**{lA}**  ", f"**{lB}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 E0 ~ E4 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          f"엔진 = `eng_defaults.eng_d`. 비교 기준 = 지금 룰 E1 {pc(b1['succ'])} · {pc(b1['below'])} (참고 E0 {pc(base['E0']['succ'])} · {pc(base['E0']['below'])}).", '',
          '변경 후보 기준(셋 다): ① E1 도달 +2%p 이상 · 원금손실 같거나 낮음 ② A = 이웃 칸(격자 한 칸 옆) 모두 E1 같은 방향 · B = E2~E4 중 둘 이상 같은 방향 ③ 2008 · 2022 실제 2배 계좌 낙폭이 지금보다 5%p 넘게 나빠지지 않음.', '',
          '## 1. 전 칸 (E1 먼저 · 나머지 참고)', '',
          '| 칸 | **E1 도달 · 원금손실** (지금 대비) | E1 낙폭 중앙 | 참고 E0 | 참고 E2 · E3 · E4 | 방어 비율(부트 E1 · 실제) | 헛경보 · 매도 | 큰 하락 2008 / 2022 (참고 2000) | ① | ② | ③ |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a1, a0, r = AG[('E1', c)], AG[('E0', c)], RS[c]
        row = f"| {'**' + cn(c) + '**' if c == BASEC else cn(c)} | **{pc(a1['succ'])} · {pc(a1['below'])}**" + ('' if c == BASEC else f" ({pp(a1['succ'] - b1['succ'])} · {pp(a1['below'] - b1['below'])})") + \
              f" | {a1['mdd50']*100:.0f}% | {pc(a0['succ'])} · {pc(a0['below'])} | " + ' · '.join(f"{pc(AG[(e, c)]['succ'])}/{pc(AG[(e, c)]['below'])}" for e in ('E2', 'E3', 'E4')) + \
              f" | {a1['defr']*100:.0f}% · {r['def']*100:.0f}% | {r['fa']} · {r['sells']} | {r['dd'][1]*100:.0f}% / {r['dd'][2]*100:.0f}% ({r['dd'][0]*100:.0f}%)"
        row += ' | 기준 | | |' if c == BASEC else f" | {'O' if J[c]['j1'] else 'X'} | {'O' if J[c]['j2'] else 'X'} ({J[c]['w2']}) | {'O' if J[c]['j3'] else 'X'} |"
        L_.append(row)
    L_ += ['', '## 2. 실제 날짜에서 R0 와 재매수일이 달라진 경우 (1999-04 ~)', '',
           f"R0 재매수 {len(rb['R0'])}번 · R1 {len(rb['R1'])}번 · R2 {len(rb['R2'])}번. 아래는 R1 · R2 재매수일 중 R0 에 없는 날 전부.", '',
           '| 방식 | 그 방식 재매수일 | 그 뒤 60거래일 나스닥100 | 다시 판 날(R0 재매수 전) | R0 재매수일 | R0 재매수 뒤 60거래일 | 앞당긴 거래일 | 그 사이 나스닥100 최저(재매수가 대비) |', '|---|---|---|---|---|---|---|---|']
    for x in DIFF:
        L_.append(f"| {x['mode']} | {x['d']} | {x['f60']*100:+.1f}% | {x['resell'] or '—'} | {x['r0']} | {'—' if x['r0f60'] is None else format(x['r0f60'] * 100, '+.1f') + '%'} | {x['gap'] if x['gap'] is not None else '—'} | {x['mid']*100:+.1f}% |")
    if not DIFF:
        L_.append('| (없음) | | | | | | | |')
    L_ += ['', '## 3. 원인 (후보가 없을 때)', '']
    if not PA:
        L_.append('- A: ' + ' · '.join(f"{AXN[ax]}: 지금 값 근처 최고 칸 {max([v for v in AX[ax] if v != CUR7[ax]], key=lambda v: AG[('E1', gc(ax, v))]['succ'])}" for ax in AX) + ' — 표 1 의 ① ② ③ 열 참고.')
    if not PB:
        L_.append('- B: 표 1 · 표 2 참고(재매수를 당기면 다시 빠진 경우가 있는지).')
    L_ += ['', '2차 시도는 사용자 승인 뒤에 함.', '', '## 제가 정한 것', '',
           '1. **R1 · R2 재매수 뒤**: 재매수 때 켜져 있던 다리(무시한 다리)는 한 번 꺼졌다가 다시 켜져야 새 방어를 엶. 그렇지 않으면 다음 날 바로 다시 팔게 되어 R0 와 같아짐.',
           '2. **R1 원인** = 방어에 들어간 날 켜져 있던 다리(둘 다 같은 날 켜졌으면 둘 다 원인 → 그 방어는 R0 와 같음).',
           '3. **R2** = 방어 중 전날 켜져 있던 다리 하나가 꺼지는 날 재매수(다리가 하나뿐이면 R0 와 같음).',
           '4. **A 의 W · L** = HY 원조건의 저점 창(W)과 "L거래일 전보다 높음"의 L 만 바꿈. 마진 1.0%p · 5일 · 20일 · 200일선 쪽은 그대로. 실제 날짜는 공식 신호 계산(cal) 그대로 숫자만 바꿈.',
           '5. 헛경보 · 큰 하락 낙폭 = 68단계 정의(실제 날짜 나스닥100 2배 · 세전 · 적립 없음 · 체결 다음 날 · 매매비용 0.1%).', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE71_sample.md' if SAMPLE else 'STAGE71_hy_window_reentry.md'), L_)
    ck = lambda c: f"{c[0]}|{c[1]}"
    if not SAMPLE:
        _json.dump({'summary': [lA, lB], 'passA': [ck(c) for c in PA], 'passB': [ck(c) for c in PB], 'boot': {f"{e}|{ck(c)}": v for (e, c), v in AG.items()},
                    'real': {ck(c): v for c, v in RS.items()}, 'judge': {ck(c): v for c, v in J.items()}, 'diff': DIFF, 'test': TEST},
                   open(BASE_DIR / 'STAGE71_hy_window_reentry.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(lA)
    print(lB)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print('끝', elapsed())
