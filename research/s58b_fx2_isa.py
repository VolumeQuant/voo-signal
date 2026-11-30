# -*- coding: utf-8 -*-
"""58단계 3절 추가 — ISA 2배 몫(418660)을 원화 기준 2배(환율 변동도 2배)로 바꿔 L = 1.5 · 2.0 도달 · 원금손실 다시. E0(원래 풀) · E1(닷컴 뺀 풀) 두 판.
바꾼 것은 ISA 2배 버킷의 환율 노출 하나(조달 비용 · 보수 · 신호 시점 · 방어 자산은 58단계 3절 그대로). 측정만 · 판정 없음.
사용: py -3.11 -B s58b_fx2_isa.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58_leverage_menu import *
from s60_no_dotcom import pool6

L3 = [1.5, 2.0]
PL = {'E0': ('all', 252), 'E1': ('nodot', 252)}


def synth_krw2(adj, rate, fx):
    """원화 기준 2배: 하루 원화 수익 (1 + 지수) × (1 + 환율) − 1 의 2배 − 조달 − 보수(58단계 synth 와 같은 식). 엔진이 달러로 들고 × 환율로 평가하므로 달러 환산 경로로 돌려줌."""
    out = [1.0]
    for k in range(1, len(adj)):
        rk = (adj[k] / adj[k - 1]) * (fx[k] / fx[k - 1]) - 1
        x = 2 * (rk + GROSS / 252) - (rate[k] + 0.6) / 100 / 252 - FEE[2] / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return [p * fx[0] / f for p, f in zip(out, fx)]


def end_jump(p, X):
    """끝 환율 칸: 적립 동안 환율 고정 → 2033 말 평가 날만 X. 원화 2배 상품은 그날 환율 변화 g 를 2배로 받음 → 달러 경로 E33 값에 (1 + 2g)/(1 + g)."""
    g = X / FX_NOW - 1
    q_ = list(p)
    q_[E33] *= (1 + 2 * g) / (1 + g)
    return q_


_PP = {}


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = blocks_L(252) if e == 'E0' else pool6(*PL[e])
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    HS4 = [hs] * 4
    f0 = [FX_NOW] * NP
    k2 = synth_krw2(adj, rt, f2)
    k0 = synth_krw2(adj, rt, f0)
    out = {'chk': max(abs(a / b - 1) for a, b in zip(k0, c2) if b > 0)}
    for L in L3:
        w = L - 1
        out[('F0', L)] = eng([c1, c2, c1, c2], ci, HS4, f0, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33)['at']
        for tag in ('old', 'new'):
            out[(tag, 'F2', L)] = eng([c1, c2 if tag == 'old' else k2, c1, c2], ci, HS4, f2, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33)['at']
            for X in XFX:
                out[(tag, 'S', L, X)] = eng([c1, c2 if tag == 'old' else end_jump(c2, X), c1, c2], ci, HS4, f0, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, end_fx=X)['at']
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    jobs = [(e, i) for e in PL for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task, jobs, chunksize=4))
    else:
        BR = dict(task(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())
    KEYS = [('F0', L) for L in L3] + [(t, 'F2', L) for t in ('old', 'new') for L in L3] + [(t, 'S', L, X) for t in ('old', 'new') for L in L3 for X in XFX]

    def agg(e, k):
        v = [BR[(e, i)][k] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB}

    BT = {(e, k): agg(e, k) for e in PL for k in KEYS}
    TEST = [{'what': '환율 고정이면 원화 2배 경로 = 원래 2배 합성(경로별 최대 상대차)', 'got': max(BR[j]['chk'] for j in jobs), 'exp': 0.0, 'tol': 1e-9}]
    if not SAMPLE:
        j58 = _json.load(open(BASE_DIR / 'STAGE58_leverage_menu.json', encoding='utf-8'))['boot']
        for L in L3:
            TEST.append({'what': f"E0 옛 방식 L={L:g} F2 도달 + 원금손실 = 58단계", 'got': BT[('E0', ('old', 'F2', L))]['succ'] + BT[('E0', ('old', 'F2', L))]['below'],
                         'exp': j58[f"F2|{L}"]['succ'] + j58[f"F2|{L}"]['below'], 'tol': 1e-12})
            for X in XFX:
                TEST.append({'what': f"E0 옛 방식 L={L:g} 끝 환율 {X:.0f} 도달 = 58단계", 'got': BT[('E0', ('old', 'S', L, X))]['succ'], 'exp': j58[f"S|{L}|{X}"]['succ'], 'tol': 1e-12})
            TEST.append({'what': f"E0 L={L:g} 환율 고정 도달 = 58단계 기본", 'got': BT[('E0', ('F0', L))]['succ'], 'exp': j58[f"base|{L}"]['succ'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    pc = lambda v: f"{v*100:.1f}%"
    pp = lambda v: f"{v*100:+.1f}%p"
    EN = {'E0': 'E0 원래 풀', 'E1': 'E1 닷컴 뺀 풀'}
    L_ = ['', '### 3절 추가 — ISA 2배 몫을 환율 2배 노출로 (418660 = 원화 기준 2배 · 61단계 때 사용자 지시)', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 바꾼 것 하나: ISA 2배 버킷의 하루 수익 = 2 × 원화 기준 지수 수익(지수 × 환율) − 조달 − 보수. 나머지(조달 금리 · 보수 0.95% · 신호 시점 · 방어 = 달러 발행어음 · 1배 · 해외 2배)는 3절 그대로."
          + (' · **표본 실행**' if SAMPLE else ''), '',
          '| 판 | L | 환율 고정 도달 · 원금손실 | F2 옛(1배 노출) → 새(2배 노출) 도달 · 원금손실 | 끝 환율 1,100원 도달 옛 → 새 | 1,300원 | 1,500원 |', '|---|---|---|---|---|---|---|']
    for e in PL:
        for L in L3:
            f0 = BT[(e, ('F0', L))]
            o, n = BT[(e, ('old', 'F2', L))], BT[(e, ('new', 'F2', L))]
            cells = [f"{pc(BT[(e, ('old', 'S', L, X))]['succ'])} → **{pc(BT[(e, ('new', 'S', L, X))]['succ'])}**" for X in XFX]
            L_.append(f"| {EN[e]} | {L:g} | {pc(f0['succ'])} · {pc(f0['below'])} | {pc(o['succ'])} · {pc(o['below'])} → **{pc(n['succ'])} · {pc(n['below'])}** ({pp(n['succ'] - o['succ'])} · {pp(n['below'] - o['below'])}) | " + ' | '.join(cells) + ' |')
    L_ += ['', '- 환율 고정 칸은 환율이 안 움직여 옛 · 새가 같음(시험 1).',
           '- 끝 환율 칸: 적립 동안 환율 고정 · 2033 말 평가 날만 그 환율. 원화 2배 상품은 그날 환율 변화를 2배로 받는 것으로 계산(하루 2배 맞춤 상품의 하루 변화).',
           '- E1 풀 = 60 · 61단계 닷컴 뺀 풀(시드 SEED + 600 + 252) · 환율 변화도 같은 블록 날짜에서.',
           '- 제가 정한 것: ① ISA 2배 버킷이 방어로 갈 때 현금은 3절처럼 달러 발행어음(환율 1배)으로 둠 ② 조달 금리 · 보수는 3절처럼 미국 금리 · 0.95% 그대로(실제 418660 은 원화 조달 · 보수 0.25% 지만 지시가 환율 노출만이라 하나만 바꿈).', '',
           '| 시험 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_.append('')
    if not SAMPLE:
        p = BASE_DIR / 'STAGE58_leverage_menu.md'
        s = p.read_text(encoding='utf-8')
        anchor = '\n## 4. 아내분 소득 버퍼'
        assert s.count(anchor) == 1 and '### 3절 추가' not in s
        s = s.replace(anchor, '\n'.join(L_) + anchor)
        p.write_text(s, encoding='utf-8')
        jp = BASE_DIR / 'STAGE58_leverage_menu.json'
        j = _json.load(open(jp, encoding='utf-8'))
        j['fx2_isa'] = {'boot': {f"{e}|{'|'.join(str(x) for x in k)}": v for (e, k), v in BT.items()}, 'test': TEST}
        _json.dump(j, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L_))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print(f"총 {elapsed()}")
