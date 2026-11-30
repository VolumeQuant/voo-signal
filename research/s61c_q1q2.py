# -*- coding: utf-8 -*-
"""61단계 답 반영 — (질문 1) E1 · 2배 + 룰 한 칸만 신호를 이어 붙인 자료로 처음부터 다시 계산한 판과 대조 한 줄 · (질문 2) 1절 표에 '7년 중 낙폭 중앙' 열을 따로 세운 표.
측정만 · 판정 없음. 사용: py -3.11 -B s61c_q1q2.py"""
import json as _json
from s61_leave_one_out import *
from s61_leave_one_out import bisect_right
from s34_lib import CUR7, HYLAG, ma_states_arr, hy_states_arr, hd, hv

RQ = R['QQQ']


def sig_spliced(a, b):
    """지수(^NDX 1985~) · HY 를 [a, b] 날을 빼고 변화로 이어 붙인 뒤 8월 룰 상태를 처음부터 다시 계산 → QQQ 달력(남은 날) 위 노출."""
    kd = [i for i, d in enumerate(RQ.idx_d) if a is None or not (a <= d <= b)]
    cs, f = [], 1.0                                                   # 이음새마다 배율 하나(이음새 없으면 원래 값 그대로)
    for n_, i in enumerate(kd):
        if n_ and kd[n_ - 1] != i - 1:
            f = cs[-1] / RQ.idx_c[i - 1]
        cs.append(RQ.idx_c[i] * f)
    kh = [i for i, d in enumerate(hd) if a is None or not (a <= d <= b)]
    hs_, o = [], 0.0
    for n_, i in enumerate(kh):
        if n_ and kh[n_ - 1] != i - 1:
            o = hs_[-1] - hv[i - 1]
        hs_.append(hv[i] + o)
    m = ma_states_arr(cs, 200, CUR7['S'], CUR7['B'])
    h = hy_states_arr(hs_, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    h = ([False] * HYLAG + h[:-HYLAG]) if HYLAG else h
    idd = [RQ.idx_d[i] for i in kd]
    hdd = [hd[i] for i in kh]
    keep = splice_idx_ab(a, b)
    out = []
    for k in keep:
        ii = bisect_right(idd, DS[k]) - 1
        hi = bisect_right(hdd, DS[k]) - 1
        out.append(0.0 if ((ii >= 0 and m[ii]) or (hi >= 0 and h[hi])) else 1.0)
    return keep, out


def splice_idx_ab(a, b):
    return list(range(N)) if a is None else [k for k in range(N) if not (a <= DS[k] <= b)]


if __name__ == '__main__':
    TEST = []
    k0, e0 = sig_spliced(None, None)
    TEST.append({'what': '빼는 구간 없이 다시 계산한 노출 = 원래 EXP (다른 날 수)', 'got': float(sum(1 for x, y in zip(e0, EXP) if x != y)), 'exp': 0.0})
    _, a, b = EV['E1']
    keep, ex1 = sig_spliced(a, b)
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    dsk = [DS[k] for k in keep]
    c2k = splice_curve(C2H, keep)
    cak = [0.0] + [CASH_D[k] for k in keep[1:]]
    exo = [EXP[k] for k in keep]
    old = splice_curve(eq2, keep)                                      # 61단계 방식: 원래 날짜 신호의 곡선을 이어 붙임
    old2 = simulate(dsk, c2k, exo, COST, cak)[0]
    TEST.append({'what': '원래 날짜 신호로 이어 붙인 자료 위 다시 굴림 = 61단계 이어 붙인 곡선(끝값 상대차)', 'got': abs(old2[-1] / old[-1] - 1), 'exp': 0.0, 'tol': 1e-6})
    new = simulate(dsk, c2k, ex1, COST, cak)[0]
    wins = windows_on(keep)
    vo = [wend((old, None), wd) for wd in wins]
    vn = [wend((new, None), wd) for wd in wins]
    j61 = _json.load(open(BASE_DIR / 'STAGE61_leave_one_out.json', encoding='utf-8'))
    TEST.append({'what': 'E1 2배 + 룰 7년 적립 최악 = 61단계 1절', 'got': min(vo), 'exp': j61['dca7']['E1|R2']['worst'], 'tol': 1.0})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    ndiff = sum(1 for x, y in zip(ex1, exo) if x != y)
    first_diff = next((dsk[i] for i, (x, y) in enumerate(zip(ex1, exo)) if x != y), None)
    last_diff = max((dsk[i] for i, (x, y) in enumerate(zip(ex1, exo)) if x != y), default=None)
    i03 = next(i for i, d in enumerate(dsk) if d >= D(2003, 1, 1))
    dfo = sum(1 for x in exo[i03:i03 + 252] if x == 0.0)
    dfn = sum(1 for x in ex1[i03:i03 + 252] if x == 0.0)
    eok = lambda v: f"{v/1e8:.2f}억"
    line1 = (f"- **질문 1 대조 (E1 닷컴 뺀 판 · 2배 + 룰 · 실제 7년 적립 {len(wins)}개 창)** — 원래 날짜 신호(1절 방식): 최악 {eok(min(vo))} · 중앙 {eok(q(vo, .5))} / "
             f"이어 붙인 자료로 신호를 처음부터 다시 계산: 최악 {eok(min(vn))} · 중앙 {eok(q(vn, .5))}. 신호가 다른 날 {ndiff}일"
             + (f"({first_diff} ~ {last_diff})" if first_diff else '') + f" · 2003-01 첫 252거래일 방어일 {dfo} → {dfn}일. "
             f"다시 계산판은 1999-03 지수 · HY 를 2003-01 에 바로 이은 200일선 · HY 126일 저점이라 이음새 직후 신호가 원래와 달라짐.")
    # ---------------------------------------------------------------- 질문 2: 1절 표에 '7년 중 낙폭 중앙' 열
    ST = [('B1', '1배 그냥'), ('R1', '1배 + 8월 룰'), ('B15', '1.5배 그냥'), ('R15', '1.5배 + 룰'), ('B2', '2배 그냥'), ('R2', '2배 + 룰')]
    T = ['', '### 1절 표를 열로 나눈 판 — 도달 · 원금손실 · 7년 중 낙폭 중앙값 (블록 252 · 61단계 때 사용자 지시로 열 추가)', '',
         '칸 = 도달 · 원금손실 · **7년 중 낙폭 중앙**(부트스트랩 경로마다 2027-01 ~ 2033-12 돈 흐름 반영 계좌 최대 낙폭의 중앙 · 위 표 셋째 값과 같음)', '',
         '| 전략 | ' + ' | '.join(f"{e} {EV[e][0]}" for e in EK) + ' |', '|---|' + '---|' * len(EK)]
    for k, nm in ST:
        T.append(f"| {nm} | " + ' | '.join(f"{j61['boot'][f'{e}|252|{k}']['succ']*100:.1f} · {j61['boot'][f'{e}|252|{k}']['below']*100:.1f} · **{j61['boot'][f'{e}|252|{k}']['mdd50']*100:+.1f}%**" for e in EK) + ' |')
    T += ['', line1, '']
    p = BASE_DIR / 'STAGE61_leave_one_out.md'
    s = p.read_text(encoding='utf-8')
    anchor = '\n### (가) 8월 룰을 붙이면'
    assert s.count(anchor) == 1 and '### 1절 표를 열로 나눈 판' not in s
    s = s.replace(anchor, '\n'.join(T) + anchor)
    tl = ['', '## 시험 (질문 1 · 2 답 반영)', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        tl.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    s = s.rstrip('\n') + '\n' + '\n'.join(tl) + '\n'
    p.write_text(s, encoding='utf-8')
    j61['q1_resignal'] = {'old': {'worst': min(vo), 'p50': q(vo, .5)}, 'new': {'worst': min(vn), 'p50': q(vn, .5)}, 'ndiff': ndiff, 'first': str(first_diff), 'last': str(last_diff),
                          'def252': [dfo, dfn], 'test': TEST}
    _json.dump(j61, open(BASE_DIR / 'STAGE61_leave_one_out.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(T))
    for t in TEST:
        print(t)
    print(f"총 {elapsed()}")
