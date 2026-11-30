# -*- coding: utf-8 -*-
"""63단계. ISA 3년 뒤 해지 · 재가입 효과 — 측정만 · 판정 없음 · 룰 숫자 · 봇 변경 없음.
엔진 = research/eng_defaults.py eng_d(ISA 총 1억 · 2027 연 4,000만 이월 · ISA 방어 현금 원화) + 418660 환율 2배 노출(58b) · 환율 F2 · 2배 + 룰(w = 1).
판 E0 · E1(61단계 pool61 · 블록 252 · 1,000경로 · 같은 시드).
A 지금 기본값: ISA 총 1억이 2030년에 다 차면 그 뒤 적립은 전부 일반계좌(QLD 꼴).
B 재가입: 적립 4년 차 첫 거래일(2030-01 첫 거래일) 종가에 ISA 안 418660 · 현금을 전부 팔고 세금 → 원화 현금(한국 3개월 금리)으로 1 ~ 3거래일
  → 4거래일째 종가에 새 ISA(연 2,000만 · 총 1억)에서 다시 삼(룰이 방어면 새 ISA 안 원화 현금). 새 ISA 한도를 넘는 돈은 일반계좌 2배(QLD 꼴).
  2033년 말 새 ISA 도 같은 방식으로 세금. 연금 이전 없음.
ISA 세금 두 식: T1 = 지시 식 (이익 − 200만) × 9.9% · T2 = 지금 엔진 식(부부 두 계좌: 이익 반반 · 200만 · 400만 공제 · 9.9%). A · B 모두 같은 식으로.
사용: py -3.11 -B s63_isa_reopen.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61
import eng_defaults as _ED
from eng_defaults import eng_d62 as eng_d, kr_path, krw_cash, ISA_DEFAULT

# ---------------------------------------------------------------- 엔진: eng_defaults 의 고친 eng 에 해지 · 재가입(reopen = (해지일, 재매수일)) · ISA 세금 식(ITX)만 더한 사본
_f = _ED._f
_P = [('        isa=None, track=False, log=None, CAB=None):', '        isa=None, track=False, log=None, CAB=None, reopen=None, ITX=None):'),
      ('    hl = hsb[2 + lp]\n', '    hl = hsb[2 + lp]\n    KH = 0.0\n    ro = None\n    ITX = ITX or isa_tax\n'),
      ('        a_ = sched.get(t)\n',
       '        if reopen is not None:\n'
       '            if KH and t > reopen[0]:\n'
       '                KH *= CAB[0][t] / CAB[0][t - 1]\n'
       '            if t == reopen[0]:\n'
       '                kv = ((V[0] + V[1]) * (1 - SIDE) + C[0] + C[1] + R[0]) * fx\n'
       '                tx_ = ITX(kv - prin_i)\n'
       '                KH = (kv - tx_) / fx\n'
       '                pf -= tx_\n'
       '                ro = {"kv": kv, "prin": prin_i, "tax": tx_}\n'
       '                V[0] = V[1] = B[0] = B[1] = C[0] = C[1] = R[0] = 0.0\n'
       '                prin_i = cum_i = 0.0\n'
       '                used[y] = 0.0\n'
       '            if t == reopen[1]:\n'
       '                net = KH * fx\n'
       '                KH = 0.0\n'
       '                room = max(0.0, min(net, (ISAY.get(y, ISAY[\'*\']) if isinstance(ISAY, dict) else ISAY) - used.get(y, 0.0), ISAC - cum_i))\n'
       '                used[y] = used.get(y, 0.0) + room\n'
       '                cum_i += room\n'
       '                prin_i += room\n'
       '                ro.update({"net": net, "room": room})\n'
       '                for acc, amt in ((0, room), (1, net - room)):\n'
       '                    if not amt:\n'
       '                        continue\n'
       '                    a2 = amt * w\n'
       '                    for p_, am in ((0, amt - a2), (1, a2)):\n'
       '                        if am:\n'
       '                            bb = 2 * acc + p_\n'
       '                            if hsb[bb][t]:\n'
       '                                V[bb] += am / fx\n'
       '                                B[bb] += am\n'
       '                            else:\n'
       '                                C[bb] += am / fx\n'
       '        a_ = sched.get(t)\n'),
      ('            room = max(0.0, min(a_,', '            room = 0.0 if (reopen and reopen[0] <= t < reopen[1]) else max(0.0, min(a_,'),
      ('R[0] + R[1]) * fx\n            if tot > 0:', 'R[0] + R[1] + KH) * fx\n            if tot > 0:'),
      ('            ti = isa_tax(va[0] - prin_i)', '            ti = ITX(va[0] - prin_i)'),
      ("            res = {'at': va[0] + va[1] - owed - ti,", "            res = {'ro': ro, 'ti': ti, 'at': va[0] + va[1] - owed - ti,")]
for a, b in _P:
    assert _f.count(a) == 1, a
    _f = _f.replace(a, b)
_ns = dict(vars(_ED._S57))
exec(compile(_f, 'eng_reopen', 'exec'), _ns)
eng_r = _ns['eng']

EK = ['E0', 'E1']
EN = {'E0': 'E0 원래 풀', 'E1': 'E1 닷컴 뺀 풀'}
TR = next(t for t in range(K0, E33 + 1) if YRB[t] == YRB[K0] + 3)      # 적립 4년 차(2030) 첫 거래일
TB = TR + 4                                                              # 해지 다음 1 ~ 3거래일 현금 → 4거래일째 종가에 삼
ISA_ONE = lambda p: max(0.0, p - 200e4) * 0.099                          # T1 지시 식
TAXES = {'T1': ISA_ONE, 'T2': isa_tax}
TNAME = {'T1': 'T1 지시 식 (이익 − 200만) × 9.9%', 'T2': 'T2 지금 엔진 식(부부 두 계좌 · 이익 반반 · 200만 · 400만 공제 · 9.9%)'}


def isa_cash_default():
    yd = {k: v for k, v in ISA_DEFAULT[0].items() if k != 'first'}
    yd[YRB[K0]] = ISA_DEFAULT[0]['first']
    return yd, ISA_DEFAULT[1]


_PP = {}


def task(arg):
    e, pid = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, c2]
    hs = path_signals(close, hy)
    HS4 = [hs] * 4
    kc = krw_cash(kr, f2)
    cab = [kc, kc, None, None]
    isa = isa_cash_default()
    out = {}
    for tk, fn in TAXES.items():
        for ab, ro in (('A', None), ('B', (TR, TB))):
            x = eng_r(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, track=True, isa=isa, CAB=cab, reopen=ro, ITX=fn)
            out[(tk, ab)] = (x['at'], x['mdd'], x['ro'], x['ti'])
    if pid < 20:
        d = eng_d(P, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, w=1.0, ev_t=E33, track=True)
        out['chk'] = (abs(d['at'] - out[('T2', 'A')][0]), abs(d['mdd'] - out[('T2', 'A')][1]))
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

    def agg(e, k):
        rs = [BR[(e, i)][k] for i in range(NB)]
        v = [z[0] for z in rs]
        o = {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'med': q(v, .5), 'mdd50': q([z[1] for z in rs], .5)}
        if k[1] == 'B':
            o.update({'kv50': q([z[2]['kv'] for z in rs], .5), 'tax50': q([z[2]['tax'] for z in rs], .5), 'net50': q([z[2]['net'] for z in rs], .5),
                      'room50': q([z[2]['room'] for z in rs], .5), 'ti50': q([z[3] for z in rs], .5)})
        else:
            o['ti50'] = q([z[3] for z in rs], .5)
        return o

    G = {(e, tk, ab): agg(e, (tk, ab)) for e in EK for tk in TAXES for ab in 'AB'}
    nchk = min(NB, 20)
    TEST = [{'what': '손 예시: 평가 1.3억 · 넣은 돈 1억 → 해지 세금(만 원)', 'got': ISA_ONE(1.3e8 - 1e8) / 1e4, 'exp': 277.2, 'tol': 1e-9},
            {'what': f"고친 엔진 A(T2) = eng_d (경로 {nchk}개 × 2판 · 세후 최대 차 · 원)", 'got': max(BR[(e, i)]['chk'][0] for e in EK for i in range(nchk)), 'exp': 0.0, 'tol': 1e-6},
            {'what': '해지일 · 재매수일 해(달력 4년 차 = 2030)', 'got': float(YRB[TR] - YRB[K0] + 2027 + 0 * TB), 'exp': 2030.0, 'tol': 0},
            {'what': '해지일 직전 거래일은 3년 차(2029)', 'got': float(YRB[TR - 1] - YRB[K0] + 2027), 'exp': 2029.0, 'tol': 0},
            {'what': '해지 ~ 재매수 사이 적립일 수', 'got': float(sum(1 for t in SC40 if TR <= t < TB)), 'exp': 0.0, 'tol': 0},
            {'what': '해지 전 넣은 돈(만 원) = 2027 4,000 + 2028 2,000 + 2029 2,000', 'got': BR[('E0', 0)][('T1', 'B')][2]['prin'] / 1e4, 'exp': 8000.0, 'tol': 1e-6},
            {'what': '새 ISA 첫 입금 = min(세후 받은 돈, 2,000만) 어긋난 경로 수', 'got': float(sum(1 for e in EK for i in range(NB) for tk in TAXES
                                                                          if abs(BR[(e, i)][(tk, 'B')][2]['room'] - min(BR[(e, i)][(tk, 'B')][2]['net'], 2000e4)) > 1e-3)), 'exp': 0.0, 'tol': 0}]
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    pc = lambda v: f"{v*100:.1f}%"
    ek = lambda v: f"{v/1e8:.2f}억"
    mn = lambda v: f"{v/1e4:,.0f}만"
    dl = {e: (G[(e, 'T1', 'B')]['succ'] - G[(e, 'T1', 'A')]['succ']) * 100 for e in EK}
    top = 'B − A = 도달 ' + ' · '.join(f"{e} {dl[e]:+.1f}%p" for e in EK) + ' (T1 지시 세금 식)'
    L_ = ['# 63단계 — ISA 3년 뒤 해지 · 재가입 효과 (측정만 · 판정 없음)', '', top, '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · "
          '엔진 eng_d(ISA 총 1억 · 2027 연 4,000만 이월 · ISA 방어 현금 원화) · 2배 + 룰 · 418660 환율 2배 노출 · 환율 F2 · **룰 숫자 · 봇 변경 없음**'
          + (' · **표본 실행**' if SAMPLE else ''), '',
          '## 1. A vs B (T1 지시 세금 식: ISA 이익 − 200만 → 9.9%)', '',
          '| 판 | 줄 | 도달 | 원금손실 | 2033년 말 세후 중앙값 |', '|---|---|---|---|---|']
    for e in EK:
        for ab, nm in (('A', 'A 지금 기본값(1억 차면 일반계좌)'), ('B', 'B 2030-01 해지 · 재가입')):
            g = G[(e, 'T1', ab)]
            L_.append(f"| {EN[e]} | {nm} | {pc(g['succ'])} | {pc(g['below'])} | {ek(g['med'])} |")
    L_ += ['', '## 2. 같은 비교, T2 지금 엔진 세금 식(부부 두 계좌 · 이익 반반 · 200만 · 400만 공제 · 9.9%)', '',
           '| 판 | 줄 | 도달 | 원금손실 | 2033년 말 세후 중앙값 |', '|---|---|---|---|---|']
    for e in EK:
        for ab, nm in (('A', 'A 지금 기본값'), ('B', 'B 해지 · 재가입')):
            g = G[(e, 'T2', ab)]
            L_.append(f"| {EN[e]} | {nm} | {pc(g['succ'])} | {pc(g['below'])} | {ek(g['med'])} |")
    L_ += ['', '## 3. B 해지 때 돈 흐름 (경로별 중앙값 · 각 칸 따로 중앙값이라 더하면 안 맞을 수 있음)', '',
           '| 판 | 세금 식 | 해지 평가액 | 해지 세금 | 세후 받은 돈(4거래일째) | 새 ISA 입금 | 2033 말 ISA 세금 B · A |', '|---|---|---|---|---|---|---|']
    for e in EK:
        for tk in TAXES:
            g, ga = G[(e, tk, 'B')], G[(e, tk, 'A')]
            L_.append(f"| {e} | {tk} | {ek(g['kv50'])} | {mn(g['tax50'])} | {ek(g['net50'])} | {mn(g['room50'])} | {mn(g['ti50'])} · {mn(ga['ti50'])} |")
    L_ += ['', '## 4. 가정', '',
           f"- 해지일 = 적립 4년 차 첫 거래일(부트스트랩 경로 t = {TR}, 실제 날짜로 2030-01 첫 거래일) 종가에 ISA 안 1배 · 2배 · 현금을 전부 팔고(매도 비용 한쪽 0.05%) 세금을 냄. 넣은 돈 = 2027 4,000만 + 2028 · 2029 2,000만씩 = 8,000만.",
           '- 받은 돈은 해지 다음 1 ~ 3거래일 원화 현금(한국 3개월 금리)으로 두고, 4거래일째(t = ' + str(TB) + ') 종가에 새 ISA 에서 삼 · 그날 룰이 방어면 새 ISA 안 원화 현금. 해지 ~ 재매수 사이 적립일은 없음(적립은 월말).',
           '- 새 ISA 한도: 2030년 2,000만(재입금이 먼저 씀) · 2031 ~ 2033 2,000만씩 · 총 1억. 넘치는 재입금과 그 해 적립은 일반계좌 2배(QLD 꼴 · 달러 · 해외 양도세 22%). 일반계좌로 간 재입금의 취득가 = 그날 원화 금액.',
           '- 2033년 말 새 ISA 세금 = 같은 식(이익 = 평가 − 새 ISA 에 넣은 돈). 연금 이전 없음. 해지 세금은 원금손실 판정 기준(원금)에 넣지 않음(A · B 같은 원금).',
           '- 세금 식은 A · B 둘 다 같은 식으로 맞춤(1절 T1 · 2절 T2).', '',
           '| 시험 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_.append('')
    if not SAMPLE:
        assert all(t['ok'] for t in TEST)
        (BASE_DIR / 'STAGE63_isa_reopen.md').write_text('\n'.join(L_), encoding='utf-8')
        _json.dump({'G': {'|'.join(k): v for k, v in G.items()}, 'TR': TR, 'TB': TB, 'test': TEST},
                   open(BASE_DIR / 'STAGE63_isa_reopen.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(L_))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST))
    print(f"총 {elapsed()}")
