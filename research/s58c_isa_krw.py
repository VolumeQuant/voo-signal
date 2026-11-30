# -*- coding: utf-8 -*-
"""58단계 3절 추가 2 — 418660(ISA 2배)을 실제에 가깝게: ① ISA 몫 방어 현금 = 원화 현금(이자 = 한국 3개월 금리 FRED IR3TIB01KRM156N) · 일반계좌 몫은 달러 그대로
② 비교 줄: 418660 조달 = 원화 금리(같은 한국 3개월 금리 + 0.6%p) · 보수 0.25% ③ ISA 총 한도 1억(사용자 지시 · 지금 엔진은 2억)으로 넘는 몫은 일반계좌(2배 몫 = QLD 꼴 달러 2배).
환율 2배 노출(58b)은 그대로. L = 1.5 · 2.0 · E0 · E1. 한 번에 하나씩 쌓은 줄로 보임. 측정만 · 판정 없음.
사용: py -3.11 -B s58c_isa_krw.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58b_fx2_isa import *
import s57_video_ladder as _S57

# ---------------------------------------------------------------- 엔진: 버킷별 현금 지수(CAB)를 받도록 eng 를 한 줄만 고친 사본(없으면 원래와 같음)
_src = open(BASE_DIR / 's57_video_ladder.py', encoding='utf-8').read()
_f = _src[_src.index('def eng('):_src.index('\n\n\n', _src.index('def eng('))]
_a1, _b1 = '        isa=None, track=False, log=None):', '        isa=None, track=False, log=None, CAB=None):'
_a2, _b2 = '                    C[b] *= rc', '                    C[b] *= (CAB[b][t] / CAB[b][t - 1]) if (CAB and CAB[b]) else rc'
assert _f.count(_a1) == 1 and _f.count(_a2) == 1
_ns = dict(vars(_S57))
exec(compile(_f.replace(_a1, _b1).replace(_a2, _b2), 'eng_cab', 'exec'), _ns)
eng2 = _ns['eng']

_kr = {}
with open(DATA / 'fred_IR3TIB01KRM156N.csv', encoding='utf-8') as f_:
    next(f_)
    for ln in f_:
        d_, v_ = ln.strip().split(',')
        if v_ and v_ != '.':
            _kr[d_[:7]] = float(v_)
KRP = [_kr.get(f"{d.year}-{d.month:02d}", _kr[max(_kr)]) for d in DS]          # % 연율 · 자료 끝 뒤는 마지막 값
KRC = [KRP[k] for k in range(1, len(DS))]


def kr_path(js, Lb):
    out = [KRP[0]]
    for j in js:
        out.extend(KRC[j:j + Lb])
        if len(out) >= NP:
            break
    return out[:NP]


def synth_krw2b(adj, fund, fx, fee):
    """원화 기준 2배 · 조달 금리 fund(% 연율) + 0.6%p · 보수 fee → 달러 환산 경로."""
    out = [1.0]
    for k in range(1, len(adj)):
        rk = (adj[k] / adj[k - 1]) * (fx[k] / fx[k - 1]) - 1
        x = 2 * (rk + GROSS / 252) - (fund[k] + 0.6) / 100 / 252 - fee / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return [p * fx[0] / f for p, f in zip(out, fx)]


def krw_cash(kr, fx):
    """원화 현금(이자 = 한국 3개월 금리, 0 미만 0)을 달러 단위로 든 지수: 원화 지수 × fx[0] / fx[t]."""
    idx = cumidx([max(0.0, z) / 100 / 252 for z in kr])
    return [v * fx[0] / f for v, f in zip(idx, fx)]


EN = {'E0': 'E0 원래 풀', 'E1': 'E1 닷컴 뺀 풀'}
CASES = [('A', '58b 지금(환율 2배 · 미국 금리 + 0.95% · ISA 현금 달러)'), ('B', 'A + ISA 방어 현금 원화'), ('C', 'B + 비교: 조달 원화 금리 · 보수 0.25%'),
         ('B1', 'B + ISA 총 한도 1억'), ('C1', 'C + ISA 총 한도 1억')]
_PP2 = {}


def task2(arg):
    e, pid = arg
    if e not in _PP2:
        _PP2[e] = blocks_L(252) if e == 'E0' else pool6(*PL[e])
    js = _PP2[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    HS4 = [hs] * 4
    f0 = [FX_NOW] * NP
    out = {}
    for fxn, FXP in (('F2', f2), ('F0', f0)):
        pA = synth_krw2(adj, rt, FXP)
        pC = synth_krw2b(adj, kr, FXP, FEE_K)
        kc = krw_cash(kr, FXP)
        cab = [kc, kc, None, None]
        for L in L3:
            w = L - 1
            for key, P2, CB, isa in (('A', pA, None, None), ('B', pA, cab, None), ('C', pC, cab, None), ('B1', pA, cab, (ISA_YEAR, 1e8)), ('C1', pC, cab, (ISA_YEAR, 1e8))):
                out[(key, fxn, L)] = eng2([c1, P2, c1, c2], ci, HS4, FXP, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, CAB=CB, isa=isa)['at']
    if pid < 20:
        out['chk'] = abs(eng2([c1, synth_krw2(adj, rt, f2), c1, c2], ci, HS4, f2, YRB, MAYB, SC40, K0, E33, w=0.5, ev_t=E33)['at']
                         - eng([c1, synth_krw2(adj, rt, f2), c1, c2], ci, HS4, f2, YRB, MAYB, SC40, K0, E33, w=0.5, ev_t=E33)['at'])
    return arg, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    jobs = [(e, i) for e in PL for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(task2, jobs, chunksize=4))
    else:
        BR = dict(task2(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())

    def agg(e, k):
        v = [BR[(e, i)][k] for i in range(NB)]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB}

    BT = {(e, c, fx, L): agg(e, (c, fx, L)) for e in PL for c, _ in CASES for fx in ('F2', 'F0') for L in L3}
    _k = krw_cash([0.0, 0.0], [1200.0, 1450.0])
    TEST = [{'what': '손 예시: 환율 1,200 → 1,450 · 이자 0 → 원화 현금 원화 값 변화(%) (달러 현금이면 +20.8%)', 'got': (_k[1] * 1450.0) / (_k[0] * 1200.0) * 100 - 100, 'exp': 0.0, 'tol': 1e-9},
            {'what': '고친 엔진(CAB 없음) = 원래 엔진 (경로 20개 최대 차 · 원)', 'got': max(BR[(e, i)]['chk'] for e in PL for i in range(min(NB, 20))), 'exp': 0.0, 'tol': 1e-6}]
    if not SAMPLE:
        j58 = _json.load(open(BASE_DIR / 'STAGE58_leverage_menu.json', encoding='utf-8'))['fx2_isa']['boot']
        for e in PL:
            for L in L3:
                TEST.append({'what': f"{e} L={L:g} A 줄 F2 도달 + 원금손실 = 58b 새 줄", 'got': BT[(e, 'A', 'F2', L)]['succ'] + BT[(e, 'A', 'F2', L)]['below'],
                             'exp': j58[f"{e}|new|F2|{L}"]['succ'] + j58[f"{e}|new|F2|{L}"]['below'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    pc = lambda v: f"{v*100:.1f}%"
    L_ = ['', '### 3절 추가 2 — ISA 방어 현금 원화 · 418660 원화 조달 · 보수 0.25% · ISA 총 한도 1억 (61단계 뒤 사용자 지시)', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 한 줄에 하나씩 더함 · 칸 = 도달 · 원금손실. 한국 3개월 금리 = FRED IR3TIB01KRM156N(월, 1991-01 ~ {max(_kr)} · 그 뒤는 마지막 값) · 블록과 같은 날짜의 값."
          + (' · **표본 실행**' if SAMPLE else ''), '',
          '| 판 | 줄 | L=1.5 F2(환율 움직임) | L=1.5 환율 고정 | L=2 F2 | L=2 환율 고정 |', '|---|---|---|---|---|---|']
    for e in PL:
        for c, nm in CASES:
            L_.append(f"| {EN[e]} | {c}. {nm} | " + ' | '.join(f"{pc(BT[(e, c, fx, L)]['succ'])} · {pc(BT[(e, c, fx, L)]['below'])}" for L in L3 for fx in ('F2', 'F0')) + ' |')
    L_ += ['', '- **ISA 한도를 넘는 2배 몫**: 엔진은 원래부터 ISA(연 2,000만 · 누적 한도) 먼저 채우고 넘는 적립금을 일반계좌로 보내며, 일반계좌 2배 몫은 달러 2배(QLD 꼴 · 미국 금리 조달 · 0.95%)로 계산함 — 이 방식은 그대로. '
           '다만 **지금 엔진의 누적 한도는 2억**(40단계부터)이라, 지시의 \"총 1억\" 은 B1 · C1 줄로 따로 잼. 연 2,000만 × 7년 = 1.4억이라 2억이면 한도가 안 걸리고, 1억이면 2032 년부터 걸림.',
           '- 제가 정한 것: ① ISA 원화 현금은 ISA 1배 · 2배 버킷 둘 다(ISA 안 방어 현금은 원화) ② 원화 현금 이자 = 한국 3개월 금리 그대로(0 미만 0 · 발행어음 차감 없음) ③ 418660 원화 조달 = 한국 3개월 금리 + 0.6%p(미국 조달식의 가산 0.6%p 를 그대로 씀) ④ 환율 고정 칸은 2027-01 환율 그대로 · 끝 환율 칸(1,100 · 1,300 · 1,500)은 원화 현금 처리가 따로 필요해 이번엔 안 잼.', '',
           '| 시험 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_.append('')
    if not SAMPLE:
        assert all(t['ok'] for t in TEST)
        p = BASE_DIR / 'STAGE58_leverage_menu.md'
        s = p.read_text(encoding='utf-8')
        anchor = '\n## 4. 아내분 소득 버퍼'
        assert s.count(anchor) == 1 and '### 3절 추가 2' not in s
        p.write_text(s.replace(anchor, '\n'.join(L_) + anchor), encoding='utf-8')
        jp = BASE_DIR / 'STAGE58_leverage_menu.json'
        j = _json.load(open(jp, encoding='utf-8'))
        j['isa_krw'] = {'boot': {'|'.join(map(str, k)): v for k, v in BT.items()}, 'cases': CASES, 'test': TEST}
        _json.dump(j, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L_))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print(f"총 {elapsed()}")
