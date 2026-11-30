# -*- coding: utf-8 -*-
"""64단계. ISA 두 계좌(부부) 기본값으로 다시 재기 — 측정만 · 판정 없음 · 룰 숫자 · 봇 변경 없음.
새 기본값 = research/eng_defaults.py eng_d(내 ISA 일반형 2026-12 가입 · 2027 4,000만(이월) · 2028~ 2,000만 · 총 1억 · 공제 200만 /
아내 ISA 서민형 2027-01 가입 · 연 2,000만 · 총 1억 · 공제 400만 / 내 → 아내 → 일반계좌 순 · 세금 계좌마다 · ISA 방어 현금 원화).
비교: 62단계 eng_d(지금 eng_d62: ISA 한 묶음 총 1억 · 옛 부부 세금 식) · 내 ISA 하나만(아내 ISA 없음).
판 E0 · E1(61단계 pool61 · 블록 252 · 1,000경로 · 같은 시드) · 2배 + 룰 · 1배 + 룰 · 418660 환율 2배 노출 · 환율 F2.
사용: py -3.11 -B s64_two_isa.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61
from eng_defaults import eng_d, eng_d62, kr_path, ACC_ME, ACC_WIFE64 as ACC_WIFE, ACC_DEFAULT64 as ACC_DEFAULT, acc_resolve   # 65단계에서 기본값이 바뀌어 64 값을 이름으로 부름

EK = ['E0', 'E1']
EN = {'E0': 'E0 원래 풀', 'E1': 'E1 닷컴 뺀 풀'}
CFG = ['old', 'two', 'me']
CN = {'old': '62단계 eng_d', 'two': '두 계좌', 'me': '내 계좌만'}
_PP = {}


def acc_deposits(acc):
    """적립 일정만으로 계좌마다 날짜별 입금(값과 무관) — 엔진 채우기 규칙을 따로 다시 씀(시험용)."""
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


DEP2 = None
UNLIM = {'name': '시험', 'y': {'*': 1e18}, 'cap': 1e18, 'free': 0.0}


def task(arg):
    global DEP2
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
    out = {}
    for L in (1, 2):
        w = L - 1.0
        o = eng_d62(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, w=w, ev_t=E33, track=True)
        t2 = eng_d(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, acc=ACC_DEFAULT, w=w, ev_t=E33, track=True)
        me = eng_d(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, acc=[ACC_ME], w=w, ev_t=E33, track=True)
        out[L] = {'old': o['at'], 'two': t2['at'], 'me': me['at']}
        out[(L, 'mdd')] = {'old': o['mdd'], 'two': t2['mdd'], 'me': me['mdd']}
        if pid < 20:
            if DEP2 is None:
                DEP2 = acc_deposits(ACC_DEFAULT)
            # 시험: 계좌별 좌수 몫 = 그 계좌 입금만 넣고 따로 돌린 ISA 값(ISA 통이 입금에 선형이라 같아야 함)
            lin = max(abs(eng_d(P, ci, HS4, f2, YRB, MAYB, DEP2[k], K0, E33, kr=kr, acc=[UNLIM], w=w, ev_t=E33)['acc'][0][0] - t2['acc'][k][0]) for k in (0, 1))
            out[('chk', L)] = {'pre_me_vs_old': abs(me['pre'] - o['pre']), 'lin': lin,
                               'us': [{2027 + y - YRB[K0]: v for y, v in a[2].items()} for a in t2['acc']]}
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

    def agg(e, L, c):
        v = [BR[(e, i)][L][c] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'med': q(v, .5), 'mdd50': q([BR[(e, i)][(L, 'mdd')][c] for i in range(NB)], .5)}

    G = {(e, L, c): agg(e, L, c) for e in EK for L in (1, 2) for c in CFG}
    nchk = min(NB, 20)
    chk = [BR[(e, i)][('chk', L)] for e in EK for i in range(nchk) for L in (1, 2)]
    us = chk[0]['us']
    yt = {}
    for t in SC40:
        if K0 <= t <= E33:
            y = 2027 + YRB[t] - YRB[K0]
            yt[y] = yt.get(y, 0.0) + SC40[t]
    man = lambda v: round(v / 1e4)
    full_year = lambda a: next(y for y in sorted(a) if abs(sum(a[z] for z in a if z <= y) - 1e8) < 1)
    TEST = [{'what': '손 예시: 내 ISA 평가 2.5억 · 넣은 돈 1억 → 세금(만) = (1.5억 − 200만) × 9.9%', 'got': max(0.0, 2.5e8 - 1e8 - ACC_ME['free']) * ISA_RATE / 1e4, 'exp': 1465.2, 'tol': 1e-6},
            {'what': '손 예시: 아내 ISA 평가 2.2억 · 넣은 돈 1억 → 세금(만) = (1.2억 − 400만) × 9.9%', 'got': max(0.0, 2.2e8 - 1e8 - ACC_WIFE['free']) * ISA_RATE / 1e4, 'exp': 1148.4, 'tol': 1e-6},
            {'what': '2027 적립 · 내 ISA · 아내 ISA · 일반계좌(만) = 9,090 · 4,000 · 2,000 · 3,090 맞음(1 = 예)', 'got': float([man(yt[2027]), man(us[0][2027]), man(us[1][2027]), man(yt[2027] - us[0][2027] - us[1][2027])] == [9090, 4000, 2000, 3090]), 'exp': 1.0, 'tol': 0},
            {'what': '2028 적립 · 내 · 아내 · 일반(만) = 7,334 · 2,000 · 2,000 · 3,334 맞음(1 = 예)', 'got': float([man(yt[2028]), man(us[0][2028]), man(us[1][2028]), man(yt[2028] - us[0][2028] - us[1][2028])] == [7334, 2000, 2000, 3334]), 'exp': 1.0, 'tol': 0},
            {'what': '내 ISA 1억 다 차는 해', 'got': float(full_year(us[0])), 'exp': 2030.0, 'tol': 0},
            {'what': '아내 ISA 1억 다 차는 해', 'got': float(full_year(us[1])), 'exp': 2031.0, 'tol': 0},
            {'what': f"내 계좌만 세전 평가 = 62단계 eng_d 세전 평가(한도 같음 · 세금 식만 다름 · 경로 {nchk}개 × 2판 × 1 · 2배 최대 차 · 원)", 'got': max(c['pre_me_vs_old'] for c in chk), 'exp': 0.0, 'tol': 1e-3},
            {'what': '좌수 몫 = 그 계좌 입금만 따로 돌린 ISA 값(최대 차 · 원)', 'got': max(c['lin'] for c in chk), 'exp': 0.0, 'tol': 1e-2}]
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    pc = lambda v: f"{v*100:.1f}"
    ek = lambda v: f"{v/1e8:.2f}억"
    L_ = ['# 64단계 — ISA 두 계좌(부부) 기본값 (측정만 · 판정 없음)', '']
    for e in EK:
        for L in (2, 1):
            g = {c: G[(e, L, c)] for c in CFG}
            L_.append(f"- {e} {L}배+룰: eng_d {pc(g['old']['succ'])}·{pc(g['old']['below'])} → 두 계좌 {pc(g['two']['succ'])}·{pc(g['two']['below'])} / 내 계좌만 {pc(g['me']['succ'])}·{pc(g['me']['below'])}")
    L_ += ['', f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · "
           '418660 환율 2배 노출 · 환율 F2 · ISA 방어 현금 원화 · 숫자 = 도달 · 원금손실(%) · **룰 숫자 · 봇 변경 없음**' + (' · **표본 실행**' if SAMPLE else ''), '',
           '## 1. 표 (도달 · 원금손실 · 2033년 말 세후 중앙값)', '',
           '| 판 | 전략 | 62단계 eng_d(ISA 한 묶음 1억) | 두 계좌(새 기본값) | 내 계좌만(아내 ISA 없음) |', '|---|---|---|---|---|']
    for e in EK:
        for L in (2, 1):
            L_.append(f"| {EN[e]} | {L}배+룰 | " + ' | '.join(f"{pc(G[(e, L, c)]['succ'])}% · {pc(G[(e, L, c)]['below'])}% · {ek(G[(e, L, c)]['med'])}" for c in CFG) + ' |')
    L_ += ['', '7년 중 낙폭 중앙값(적립 반영 세후 평가의 7년 최대 낙폭, 경로 중앙값 · 62단계 표의 낙폭 열과 같은 정의 · 메시지 기대값 문구용으로 덧붙임):', '']
    for e in EK:
        L_.append(f"- {e}: " + ' · '.join(f"{L}배+룰 " + ' / '.join(f"{CN[c]} {G[(e, L, c)]['mdd50']*100:.1f}%" for c in CFG) for L in (2, 1)))
    L_ += ['', '## 2. 해마다 입금(만 원)', '', '| 해 | 적립 | 내 ISA | 아내 ISA | 일반계좌 |', '|---|---|---|---|---|']
    for y in sorted(yt):
        a, b = us[0].get(y, 0.0), us[1].get(y, 0.0)
        L_.append(f"| {y} | {man(yt[y]):,} | {man(a):,} | {man(b):,} | {man(yt[y] - a - b):,} |")
    L_ += ['', '## 3. 가정', '',
           '- 62단계 eng_d = ISA 한 묶음(2027 4,000만 · 2028~ 2,000만 · 총 1억) · 세금 = 옛 부부 식(이익 반반 · 200만 · 400만 공제 · 9.9%). 이름을 `eng_d62` 로 바꿔 남김(62 · 63단계 스크립트는 그 이름으로 부름 · 숫자 그대로).',
           '- 두 계좌 = 내 ISA(2027 4,000만 · 2028~ 2,000만 · 총 1억 · 공제 200만) + 아내 ISA(2027~ 2,000만 · 총 1억 · 공제 400만). 매 적립일 내 ISA → 아내 ISA → 일반계좌 순으로 채움. 세금 = 계좌마다 (평가 − 넣은 돈 − 공제) × 9.9%, 0 미만이면 0(두 계좌 손익 상계 없음).',
           '- 내 계좌만 = 내 ISA 하나(한도는 62단계와 같음) · 세금 (이익 − 200만) × 9.9%.',
           '- 두 계좌는 같은 상품(1배+룰이면 ISA 1배 · 2배+룰이면 418660) · 같은 신호 · 방어 때 같은 원화 현금이라, ISA 통 하나를 좌수로 나눠 계좌별 몫을 셈(넣는 날 좌당 값으로 좌수를 받음).', '',
           '| 시험 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_.append('')
    if not SAMPLE:
        assert all(t['ok'] for t in TEST)
        (BASE_DIR / 'STAGE64_two_isa.md').write_text('\n'.join(L_), encoding='utf-8')
        _json.dump({'G': {f"{e}|{L}|{c}": v for (e, L, c), v in G.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE64_two_isa.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L_))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print(f"총 {elapsed()}")
