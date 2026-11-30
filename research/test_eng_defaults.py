# -*- coding: utf-8 -*-
"""eng_defaults 시험: ① 옛 설정(연 2,000만 · 총 2억 · 달러 현금)이면 57단계 eng 와 같음 ② 58c B1 줄(원화 현금 · 연 2,000만 · 총 1억)과 같음 ③ 2027 ISA 입금 = 4,000만(이월) · 총 1억에서 멈춤."""
from s58c_isa_krw import *
from eng_defaults import eng_x, eng_d62 as eng_d, kr_path, ISA_DEFAULT
from s57_video_ladder import ISA_YEAR, ISA_CAP

blocks()
T = []
for pid in range(5):
    js = blocks_L(252)[pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    P = [c1, synth_krw2(adj, rt, f2), c1, c2]
    a = eng(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=0.5, ev_t=E33)['at']
    b = eng_d(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, isa=(ISA_YEAR, ISA_CAP), isa_cash='usd', w=0.5, ev_t=E33)['at']
    T.append(('① 옛 설정 = 57단계 eng', abs(a - b) < 1e-6))
    kc = krw_cash(kr, f2)
    a = eng2(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=0.5, ev_t=E33, CAB=[kc, kc, None, None], isa=(ISA_YEAR, 1e8))['at']
    b = eng_d(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, isa=({'*': ISA_YEAR}, 1e8), w=0.5, ev_t=E33)['at']
    T.append(('② 58c B1 = eng_d(연 2,000만 · 총 1억 · 원화 현금)', abs(a - b) < 1e-6))
# ③ 해마다 ISA 입금: 엔진과 같은 식으로 적립 일정을 따라 셈
used, cum, Y = {}, 0.0, {}
ISAY, ISAC = ISA_DEFAULT
FY = YRB[K0]                                   # 경로 달력의 첫해 = 2027
ISAY = {'*': ISAY['*'], FY: ISAY['first']}
for t in sorted(SC40):
    if not (K0 <= t <= E33):
        continue
    y = YRB[t]
    room = max(0.0, min(SC40[t], ISAY.get(y, ISAY['*']) - used.get(y, 0.0), ISAC - cum))
    used[y] = used.get(y, 0.0) + room
    cum += room
    Y[y] = Y.get(y, 0.0) + SC40[t]
print('해마다 적립 / ISA 입금(만):', {2027 + y - FY: (round(Y[y] / 1e4), round(used[y] / 1e4)) for y in sorted(used)})
T.append(('③ 2027 ISA 입금 4,000만', abs(used[FY] - 4000e4) < 1))
T.append(('③ 누적 1억에서 멈춤', abs(cum - 1e8) < 1))
r1 = eng_d(P, ci, [[1] * NP] * 4, None, YRB, MAYB, SC40, K0, E33, kr=kr, w=0.0, ev_t=E33)
r0 = eng_d(P, ci, [[1] * NP] * 4, None, YRB, MAYB, SC40, K0, E33, kr=kr, isa=({'*': 2000e4}, 1e8), w=0.0, ev_t=E33)
T.append(('③ 엔진: 이월 넣으면 결과가 달라짐(첫해 한도가 실제로 걸림)', abs(r1['at'] - r0['at']) > 1))
for w, ok in T:
    print('O' if ok else 'X', w)
assert all(ok for _, ok in T)
print('시험', sum(ok for _, ok in T), '/', len(T))
