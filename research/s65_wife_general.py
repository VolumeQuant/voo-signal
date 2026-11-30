# -*- coding: utf-8 -*-
"""65단계. 아내 ISA 를 일반형 · 2026-12 가입(이월)으로 바꾼 기본값 다시 재기 — 측정만 · 판정 없음 · 룰 숫자 · 봇 변경 없음.
새 기본값 = eng_defaults.eng_d(ACC_DEFAULT): 내 ISA · 아내 ISA 둘 다 일반형 · 2027 4,000만(이월) · 2028~ 2,000만 · 총 1억 · 공제 200만.
비교 = 64단계 기본값(ACC_DEFAULT64: 아내 서민형 · 2027-01 가입 · 연 2,000만 · 공제 400만).
판 E0(61단계 pool61 · 블록 252 · 1,000경로 · 같은 시드) · 2배 + 룰 · 418660 환율 2배 노출 · 환율 F2 · ISA 방어 현금 원화.
사용: py -3.11 -B s65_wife_general.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61
from eng_defaults import eng_d, kr_path, ACC_ME, ACC_WIFE, ACC_DEFAULT, ACC_DEFAULT64, acc_resolve

EK = ['E0']
CFG = ['d64', 'd65']
CN = {'d64': '64단계 기본값(아내 서민형)', 'd65': '아내 일반형 · 이월(새 기본값)'}
_PP = {}
UNLIM = {'name': '시험', 'y': {'*': 1e18}, 'cap': 1e18, 'free': 0.0}
DEP = None


def acc_deposits(acc):
    """적립 일정만으로 계좌마다 날짜별 입금 — 엔진 채우기 규칙을 따로 다시 씀(시험용)."""
    A = acc_resolve(acc, YRB, K0)
    used = [{} for _ in A]
    cum = [0.0] * len(A)
    dep = [{} for _ in A]
    for t in sorted(SC40):
        if not (K0 <= t <= E33):
            continue
        y, left = YRB[t], SC40[t]
        for k, ac in enumerate(A):
            r = max(0.0, min(left, ac['y'].get(y, ac['y']['*']) - used[k].get(y, 0.0), ac['cap'] - cum[k]))
            if r > 0:
                used[k][y] = used[k].get(y, 0.0) + r
                cum[k] += r
                dep[k][t] = r
                left -= r
    return dep


def task(arg):
    global DEP
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, c2]
    HS4 = [path_signals(close, hy)] * 4
    w = 1.0
    a = eng_d(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, acc=ACC_DEFAULT64, w=w, ev_t=E33, track=True)
    b = eng_d(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, w=w, ev_t=E33, track=True)
    out = {'at': {'d64': a['at'], 'd65': b['at']}, 'mdd': {'d64': a['mdd'], 'd65': b['mdd']}}
    if pid < 20:
        if DEP is None:
            DEP = acc_deposits(ACC_DEFAULT)
        lin = max(abs(eng_d(P, ci, HS4, f2, YRB, MAYB, DEP[k], K0, E33, kr=kr, acc=[UNLIM], w=w, ev_t=E33)['acc'][0][0] - b['acc'][k][0]) for k in (0, 1))
        out['chk'] = {'lin': lin, 'us': [{2027 + y - YRB[K0]: v for y, v in z[2].items()} for z in b['acc']]}
    return (e, pid), out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    jobs = [(e, i) for e in EK for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())

    def agg(e, c):
        v = [BR[(e, i)]['at'][c] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'med': q(v, .5),
                'mdd50': q([BR[(e, i)]['mdd'][c] for i in range(NB)], .5)}

    G = {(e, c): agg(e, c) for e in EK for c in CFG}
    s64 = _json.load(open(BASE_DIR / 'STAGE64_two_isa.json', encoding='utf-8'))['G']['E0|2|two']
    nchk = min(NB, 20)
    chk = [BR[('E0', i)]['chk'] for i in range(nchk)]
    us = chk[0]['us']
    yt = {}
    for t in SC40:
        if K0 <= t <= E33:
            y = 2027 + YRB[t] - YRB[K0]
            yt[y] = yt.get(y, 0.0) + SC40[t]
    man = lambda v: round(v / 1e4)
    full_year = lambda a: next(y for y in sorted(a) if abs(sum(a[z] for z in a if z <= y) - 1e8) < 1)
    TEST = [{'what': '손 예시: 아내 ISA 평가 2.2억 · 넣은 돈 1억 → 세금(만) = (1.2억 − 200만) × 9.9%', 'got': max(0.0, 2.2e8 - 1e8 - ACC_WIFE['free']) * ISA_RATE / 1e4, 'exp': 1168.2, 'tol': 1e-6},
            {'what': '2027 적립 · 내 · 아내 · 일반(만) = 9,090 · 4,000 · 4,000 · 1,090 맞음(1 = 예)', 'got': float([man(yt[2027]), man(us[0][2027]), man(us[1][2027]), man(yt[2027] - us[0][2027] - us[1][2027])] == [9090, 4000, 4000, 1090]), 'exp': 1.0, 'tol': 0},
            {'what': '2028 적립 · 내 · 아내 · 일반(만) = 7,334 · 2,000 · 2,000 · 3,334 맞음(1 = 예)', 'got': float([man(yt[2028]), man(us[0][2028]), man(us[1][2028]), man(yt[2028] - us[0][2028] - us[1][2028])] == [7334, 2000, 2000, 3334]), 'exp': 1.0, 'tol': 0},
            {'what': '내 ISA 1억 다 차는 해', 'got': float(full_year(us[0])), 'exp': 2030.0, 'tol': 0},
            {'what': '아내 ISA 1억 다 차는 해', 'got': float(full_year(us[1])), 'exp': 2030.0, 'tol': 0},
            {'what': '64단계 기본값 다시 잰 값 = STAGE64 표(도달 · 원금손실 · 중앙값 최대 차)', 'got': max(abs(G[('E0', 'd64')][k] - s64[k]) for k in ('succ', 'below', 'med')), 'exp': 0.0, 'tol': 1e-6},
            {'what': '좌수 몫 = 그 계좌 입금만 따로 돌린 ISA 값(최대 차 · 원)', 'got': max(c['lin'] for c in chk), 'exp': 0.0, 'tol': 1e-2}]
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    pc = lambda v: f"{v*100:.1f}"
    ek = lambda v: f"{v/1e8:.2f}억"
    a, b = G[('E0', 'd64')], G[('E0', 'd65')]
    L_ = ['# 65단계 — 아내 ISA 일반형 · 2026-12 가입(이월) 기본값 (측정만 · 판정 없음)', '',
          f"- E0 2배+룰: 64단계 {pc(a['succ'])}·{pc(a['below'])}·{ek(a['med'])} → 아내 일반형·이월 {pc(b['succ'])}·{pc(b['below'])}·{ek(b['med'])}", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · "
          '418660 환율 2배 노출 · 환율 F2 · ISA 방어 현금 원화 · 숫자 = 도달 · 원금손실(%) · 2033년 말 세후 중앙값 · **룰 숫자 · 봇 변경 없음**' + (' · **표본 실행**' if SAMPLE else ''), '',
          '## 1. 표 (E0 원래 풀 · 2배 + 룰)', '', '| 기본값 | 도달 | 원금손실 | 세후 중앙값 | 7년 중 낙폭 중앙값 |', '|---|---|---|---|---|']
    for c in CFG:
        g = G[('E0', c)]
        L_.append(f"| {CN[c]} | {pc(g['succ'])}% | {pc(g['below'])}% | {ek(g['med'])} | {g['mdd50']*100:.1f}% |")
    L_ += ['', '## 2. 해마다 입금(만 원 · 새 기본값)', '', '| 해 | 적립 | 내 ISA | 아내 ISA | 일반계좌 |', '|---|---|---|---|---|']
    for y in sorted(yt):
        x, z = us[0].get(y, 0.0), us[1].get(y, 0.0)
        L_.append(f"| {y} | {man(yt[y]):,} | {man(x):,} | {man(z):,} | {man(yt[y] - x - z):,} |")
    L_ += ['', '## 3. 가정', '',
           '- 새 기본값: 내 ISA · 아내 ISA 둘 다 일반형 · 2026-12 가입 · 2026 한도 이월 → 2027 4,000만 · 2028~ 2,000만 · 총 1억 · 공제 200만. 매 적립일 내 ISA → 아내 ISA → 일반계좌 순. 세금 = 계좌마다 (평가 − 넣은 돈 − 200만) × 9.9%, 0 미만이면 0.',
           '- 64단계 기본값: 아내 ISA 서민형 · 2027-01 가입 · 연 2,000만 · 공제 400만(eng_defaults ACC_DEFAULT64 · 64 스크립트도 이 이름으로 부름 · 숫자 그대로).',
           '- 그 밖(풀 · 시드 · 엔진 · 418660 · 방어 현금)은 64단계와 같음.', '',
           '| 시험 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_.append('')
    if not SAMPLE:
        assert all(t['ok'] for t in TEST)
        (BASE_DIR / 'STAGE65_wife_general.md').write_text('\n'.join(L_), encoding='utf-8')
        _json.dump({'G': {f"{e}|2|{c}": v for (e, c), v in G.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE65_wife_general.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L_))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print(f"총 {elapsed()}")
