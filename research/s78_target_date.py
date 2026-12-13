# -*- coding: utf-8 -*-
"""78단계. 날짜가 정해진 목표(2033-10)에 맞춘 단계적 전환 비교 (사용자 지시 2026-12-13 · 기준 NORTH_STAR.md). 연구만 · 실제 룰 · 신호 · 상태 파일 · 메시지 변경 없음.
적립 · 세금 · 계좌 순서 = 77단계 판 B(s77_video_rules.py) 그대로 · 평가일 = 2033-10 말(그날 전부 판다고 보고 세후) · 적립은 2033-10 까지.
엔진 = 77단계 engB 를 세 칸(2배 · 1배 · 현금)으로 넓힌 engG — B1 · 2배 계속 보유가 engB 와 같은지 시험 줄로 확인.
B1  1배 계속 보유
G1  B1 + 막바지 현금 전환(T = 6 · 12 · 24개월 · 남김 x = 0 · 50%) — 2033-10 의 T 개월 전 달 말부터 매달 같은 폭으로 주식 비중을 줄여 2033-09 말에 x
G2  2배 Y년(Y = 3 · 4 · 5) → 1배(한 번에 / 12개월에 나눠) → 2033-01 ~ 06 매달 1/6 씩 현금 → 2033-06 말부터 전부 현금
참고 2배 계속 보유 · 2배 V2(고점 −25% 매도 · 250일선 위 재매수 · 대피 1배)
현금 = 원화 현금(한국 3개월 금리 · ISA · 일반계좌 모두). 새 적립금도 그날 목표 비율대로.
판정(미리 정함 · '뚜렷이' = +3% 이상): 채택 = 실제 날짜 시작에서 하위 10% ÷B1 ≥ 1.03 · 막바지(5 ~ 7년 차) 폭락 끼움 판 평가액 중앙 ÷B1 ≥ 1.03(2008 · 2022 · 코로나형 × 5 · 6 · 7년 차 9판 평균)
 · 전체 중앙 ÷B1 ≥ 0.97 · 이웃 칸(T · x · Y · 나눔 한 칸씩)도 앞 셋 통과 · 2008 · 2020 · 2022 뺀 판 모두 하위 10% ÷B1 ≥ 1 · 중앙 ÷B1 ≥ 0.97.
 G2 는 추가로 원화 최대 손실액(경로 중앙) ≤ B1 의 1.5배.
사용: python -B s78_target_date.py"""
import sys
import datetime as dt
import numpy as np
import numba as nb

sys.argv = [sys.argv[0]]
import s77_video_rules as S

D = S.D
TEND = S.BM[81]                                           # 2033-10 말
SC = S.SCB.copy()
SC[TEND + 1:] = 0.0
PRIN = float(SC.sum())
NEED = S.NEED
SIDE, TAX, DED, ISA_RATE, ISA_FREE = S.SIDE, S.TAX, S.DED, S.ISA_RATE, S.ISA_FREE


@nb.njit(cache=True)
def engG(P, cashf, W, RB, FXp, YI, MAYF, SCd, K0, TE):
    """P[s, acc, t] = 칸 s(0 2배 · 1 1배 · 2 현금) · 계좌(0 ISA · 1 일반) 가격(달러 단위). cashf[s] = 현금 칸(세금 기준가 없음 · 팔기 비용 없음).
    W[s, t] = 목표 비중 · RB[t] 날 종가에 맞춤. 적립은 W[:, t] 로 나눔. 나머지 규칙 = 77단계 engB.
    -> 세후, 세전, 낙폭(%), 원화 최대 손실액, 그때 잔고, 그때 날 색인."""
    V = np.zeros((3, 2))
    Bs = np.zeros(3)
    gains = np.zeros(16)
    UA = np.zeros(2)
    PA = np.zeros(2)
    CU = np.zeros(2)
    US_ = np.zeros((2, 16))
    pf = peak = pp = mdd = 0.0
    lw = lbal = 0.0
    lt = K0
    y0 = YI[K0]
    at = pre = 0.0
    for t in range(K0, TE + 1):
        fx = FXp[t]
        y = YI[t]
        if t > K0:
            for s in range(3):
                for a in range(2):
                    V[s, a] *= P[s, a, t] / P[s, a, t - 1]
            if RB[t]:
                for a in range(2):
                    tot = V[0, a] + V[1, a] + V[2, a]
                    if tot <= 0:
                        continue
                    pool = 0.0
                    need = np.zeros(3)
                    for s in range(3):
                        d = W[s, t] * tot - V[s, a]
                        if d < -1e-12 * tot:
                            q = -d
                            pr = q if cashf[s] else q * (1 - SIDE)
                            if a == 1 and not cashf[s]:
                                bp = Bs[s] * q / V[s, 1]
                                gains[y] += pr * fx - bp
                                Bs[s] -= bp
                            V[s, a] -= q
                            pool += pr
                        elif d > 1e-12 * tot:
                            need[s] = d
                    ns = need.sum()
                    if ns > 0:
                        for s in range(3):
                            if need[s] > 0:
                                amt = pool * need[s] / ns
                                v = amt if cashf[s] else amt * (1 - SIDE)
                                V[s, a] += v
                                if a == 1 and not cashf[s]:
                                    Bs[s] += v * fx
                    else:
                        V[2, a] += pool
        a_ = SCd[t]
        if a_ > 0:
            pot = (V[0, 0] + V[1, 0] + V[2, 0]) * fx
            Ut = UA[0] + UA[1]
            if Ut > 0 and pot <= 0:
                UA[:] = 0.0
                Ut = 0.0
            nav = pot / Ut if Ut > 0 else 1.0
            room = 0.0
            for k in range(2):
                lim = 4000e4 if y == y0 else 2000e4
                r_ = max(0.0, min(a_ - room, lim - US_[k, y], 1e8 - CU[k]))
                if r_ > 0:
                    US_[k, y] += r_
                    CU[k] += r_
                    PA[k] += r_
                    UA[k] += r_ / nav
                    room += r_
            for acc in range(2):
                amt = room if acc == 0 else a_ - room
                if amt <= 0:
                    continue
                for s in range(3):
                    x = amt * W[s, t]
                    V[s, acc] += x / fx
                    if acc == 1 and not cashf[s]:
                        Bs[s] += x
            pf += a_
        if MAYF[t] and t > K0:
            g = gains[y - 1]
            gains[y - 1] = 0.0
            if g > DED:
                T_ = (g - DED) * TAX
                pf -= T_
                cs = 0.0
                for s in range(3):
                    if cashf[s]:
                        cs += V[s, 1] * fx
                if cs >= T_:
                    if cs > 0:
                        for s in range(3):
                            if cashf[s]:
                                V[s, 1] *= 1 - T_ / cs
                else:
                    rem = T_ - cs
                    vs = 0.0
                    for s in range(3):
                        if cashf[s]:
                            V[s, 1] = 0.0
                        else:
                            vs += V[s, 1] * fx
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        for s in range(3):
                            if not cashf[s]:
                                V[s, 1] *= f
                                Bs[s] *= f
        tot = 0.0
        for s in range(3):
            tot += (V[s, 0] + V[s, 1]) * fx
        if tot > 0:
            ref = peak + (pf - pp)
            if tot >= ref:
                peak = tot
                pp = pf
            else:
                dd_ = tot / ref - 1
                if dd_ < mdd:
                    mdd = dd_
                if ref - tot > lw:
                    lw = ref - tot
                    lbal = tot
                    lt = t
        if t == TE:
            va0 = (V[0, 0] + V[1, 0] + V[2, 0]) * fx
            va1 = (V[0, 1] + V[1, 1] + V[2, 1]) * fx
            un = 0.0
            for s in range(3):
                if not cashf[s]:
                    un += V[s, 1] * fx - Bs[s]
            gains[y] += un
            owed = 0.0
            for j in range(16):
                if gains[j] > DED:
                    owed += (gains[j] - DED) * TAX
            Ut = UA[0] + UA[1]
            ti = 0.0
            for k in range(2):
                av = va0 * UA[k] / Ut if Ut > 0 else 0.0
                ti += max(0.0, av - PA[k] - ISA_FREE) * ISA_RATE
            at = va0 + va1 - owed - ti
            pre = va0 + va1
    return at, pre, mdd, lw, lbal, lt


# ================================================================ 칸 → 목표 비중
NPB = S.NP
ME = S.BM                                                    # 월 k 말 색인(0 = 2027-01)


def mstep(w, k, val):
    """월 k 말 종가부터 그 값."""
    w[ME[k]:] = val


def wB1():
    W = np.zeros((3, NPB))
    W[1] = 1.0
    return W


def wG1(T, x):
    W = wB1()
    for j in range(1, T + 1):
        k = 81 - T + j - 1                                    # 2033-10 의 T 개월 전 달 말 ~ 2033-09 말
        s_ = 1 - (1 - x) * j / T
        mstep(W[1], k, s_)
        mstep(W[2], k, 1 - s_)
    return W


def wG2(Y, split):
    W = np.zeros((3, NPB))
    W[0] = 1.0
    k0 = 12 * Y                                               # 2배 마지막 달 다음 달(0-기준 월)
    if split:
        for j in range(1, 13):
            mstep(W[0], k0 - 1 + j - 1, 1 - j / 12)
            mstep(W[1], k0 - 1 + j - 1, j / 12)
    else:
        mstep(W[0], k0 - 1, 0.0)                              # 2배 마지막 달 말에 한 번에
        mstep(W[1], k0 - 1, 1.0)
    for j in range(1, 7):                                     # 2033-01 ~ 06 말
        k = 72 + j - 1
        mstep(W[0], k, 0.0)
        mstep(W[1], k, 1 - j / 6)
        mstep(W[2], k, j / 6)
    return W


def wH2():
    W = np.zeros((3, NPB))
    W[0] = 1.0
    return W


def rb(W):
    r = np.zeros(NPB, np.bool_)
    r[1:] = np.any(W[:, 1:] != W[:, :-1], axis=0)
    return r


CELLS = [('B1',), ('H2',), ('V2',)] + [('G1', T, x) for T in (6, 12, 24) for x in (0.0, 0.5)] + [('G2', Y, sp) for Y in (3, 4, 5) for sp in (False, True)]


def cname(c):
    if c[0] == 'B1':
        return 'B1 1배 계속 보유'
    if c[0] == 'H2':
        return '참고 2배 계속 보유'
    if c[0] == 'V2':
        return '참고 2배 V2(−25% · 250일선 · 대피 1배)'
    if c[0] == 'G1':
        return f"G1 T={c[1]} · x={c[2]*100:.0f}%"
    return f"G2 2배 {c[1]}년 → 1배 {'12개월 나눠' if c[2] else '한 번에'} → 2033 상반기 현금"


def neighbors(c):
    if c[0] == 'G1':
        g = [6, 12, 24]
        i = g.index(c[1])
        return [('G1', g[j], c[2]) for j in (i - 1, i + 1) if 0 <= j < 3] + [('G1', c[1], 0.5 - c[2])]
    if c[0] == 'G2':
        g = [3, 4, 5]
        i = g.index(c[1])
        return [('G2', g[j], c[2]) for j in (i - 1, i + 1) if 0 <= j < 3] + [('G2', c[1], not c[2])]
    return []


WFIX = {c: (lambda c_: wB1() if c_[0] == 'B1' else wH2() if c_[0] == 'H2' else wG1(c_[1], c_[2]) if c_[0] == 'G1' else wG2(c_[1], c_[2]) if c_[0] == 'G2' else None)(c) for c in CELLS}


def run_path(key, pid):
    g0 = S.STARTS[pid][2]
    x = S.path(key, g0)
    if x is None:
        return None
    pr, f2, ce, ve, he = x
    P = np.stack([np.stack([pr['k2'], pr['u2']]), np.stack([pr['c1'], pr['c1']]), np.stack([pr['kc'], pr['kc']])])
    cashf = np.array([False, False, True])
    out = {}
    for c in CELLS:
        if c[0] == 'V2':
            ma250 = S.sma(ce, 250)
            d_ = S.dec_v2(ce, ma250, ce / S.rmax(ce, 252) - 1, 0.25, 1)
            e = S.expo(d_)[S.PRE:]
            W = np.zeros((3, NPB))
            W[0] = e
            W[1] = 1 - e
        else:
            W = WFIX[c]
        out[c] = engG(P, cashf, W, rb(W), f2, S.YIB, S.MAYB, SC, S.K0, TEND)
    if pid == 0 and key == 'RS':
        out['_t'] = (S.engB(pr['c1'], pr['c1'], pr['kc'], pr['ci'], True, np.ones(NPB), np.zeros(NPB, np.bool_), f2, S.YIB, S.MAYB, SC, S.K0, TEND, 1.0, 0.0),
                     S.engB(pr['k2'], pr['u2'], pr['kc'], pr['ci'], True, np.ones(NPB), np.zeros(NPB, np.bool_), f2, S.YIB, S.MAYB, SC, S.K0, TEND, 2.0, 0.0),
                     engG(P, cashf, wG1(12, 1.0), rb(wG1(12, 1.0)), f2, S.YIB, S.MAYB, SC, S.K0, TEND))
    # 2배 구간(1 ~ 4년 차) · 5 ~ 6년 차 지수 수익(순서 분석용)
    c_ = ce[S.PRE:]
    out['_seq'] = (c_[ME[47]] / c_[S.K0] - 1, c_[ME[71]] / c_[ME[47]] - 1)
    return out


def agg(rows, c):
    z = [r[c] for r in rows]
    at = np.array([v[0] for v in z])
    b1 = np.array([r[('B1',)][0] for r in rows])
    i = int(np.argmax([v[3] for v in z]))
    return {'n': len(z), 'med': float(np.median(at)), 'p10': float(np.quantile(at, .1)), 'min': float(at.min()), 'succ': float(np.mean(at >= NEED)), 'below': float(np.mean(at < PRIN)),
            'rB1': float(np.median(at / b1)), 'win': float(np.mean(at > b1 * (1 + 1e-9))), 'mdd50': float(np.median([v[2] for v in z])), 'mddw': float(min(v[2] for v in z)),
            'loss50': float(np.median([v[3] for v in z])), 'lossw': float(z[i][3]), 'lossw_bal': float(z[i][4]), 'lossw_t': int(z[i][5]),
            'loss50_bal': float(np.median([v[4] for v in z])), 'lossyr': float(np.median([S.BDATES[v[5]].year + 26 + (S.BDATES[v[5]].month - 1) / 12 for v in z]))}


if __name__ == '__main__':
    INS = ['08', '22', '20']
    SETS = ['RS'] + [('X', w) for w in S.XS_] + [('I', w, k) for w in INS for k in range(1, 8)] + [('I', 'DOT', 1)]
    R = {}
    for key in SETS:
        rows = [r for r in (run_path(key, pid) for pid in range(len(S.STARTS))) if r is not None]
        R[key] = rows
        print(key, len(rows), S.elapsed())
    AG = {(key, c): agg(R[key], c) for key in SETS for c in CELLS}
    t1, t2, t3 = R['RS'][0]['_t']
    r0 = R['RS'][0]
    TEST = [('engG B1 = engB 1배 계속 보유(세후 · 낙폭 차)', abs(r0[('B1',)][0] / t1[0] - 1) + abs(r0[('B1',)][2] - t1[2]), 0.0),
            ('engG 2배 계속 보유 = engB 2배(세후 · 낙폭 차)', abs(r0[('H2',)][0] / t2[0] - 1) + abs(r0[('H2',)][2] - t2[2]), 0.0),
            ('G1 x=100%(안 옮김) = B1 (세후 차)', abs(t3[0] / r0[('B1',)][0] - 1), 0.0)]
    TEST = [(a, round(b, 9), c) for a, b, c in TEST]
    print('시험', TEST)

    LATE = [('I', w, k) for w in INS for k in (5, 6, 7)]

    def late(c):
        return float(np.mean([AG[(k, c)]['med'] / AG[(k, ('B1',))]['med'] for k in LATE]))

    def core(c):
        a = AG[('RS', c)]
        b = AG[('RS', ('B1',))]
        return {'p10': a['p10'] / b['p10'] >= 1.03, 'late': late(c) >= 1.03, 'med': a['med'] / b['med'] >= 0.97}

    J = {}
    for c in CELLS[3:]:
        k_ = core(c)
        J[c] = dict(k_)
        J[c]['nb'] = all(all(core(n).values()) for n in neighbors(c))
        J[c]['x'] = all(AG[(('X', w), c)]['p10'] >= AG[(('X', w), ('B1',))]['p10'] and AG[(('X', w), c)]['med'] / AG[(('X', w), ('B1',))]['med'] >= 0.97 for w in S.XS_)
        if c[0] == 'G2':
            J[c]['loss'] = AG[('RS', c)]['loss50'] <= 1.5 * AG[('RS', ('B1',))]['loss50']
        J[c]['pass'] = all(J[c].values())
    KN = {'p10': '하위 10% +3%', 'late': '막바지 폭락 +3%', 'med': '중앙 −3% 이내', 'nb': '이웃', 'x': '빼기', 'loss': '최대 손실액 1.5배'}
    G1s = [c for c in CELLS if c[0] == 'G1']
    G2s = [c for c in CELLS if c[0] == 'G2']
    keyf = lambda c: (J[c]['pass'], sum(J[c].values()), AG[('RS', c)]['p10'])
    b1g, b2g = max(G1s, key=keyf), max(G2s, key=keyf)
    B1A = AG[('RS', ('B1',))]
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    man = lambda v: f"{v/1e4:,.0f}만"

    def brief(c):
        a = AG[('RS', c)]
        return f"중앙 {eok(a['med'])} · 하위 10% {eok(a['p10'])} · 도달 {pc(a['succ'])}% · 막바지 폭락 ÷B1 {late(c):.3f}"
    g1ok = [c for c in G1s if J[c]['pass']]
    g2ok = [c for c in G2s if J[c]['pass']]
    line0 = (f"막바지 현금 전환 {'나음' if g1ok else '그대로 보유 나음'} — G2(초반 2배 · 후반 1배) {'나음' if g2ok else '못함'} · "
             f"최선 {cname(b1g)}: {brief(b1g)} / 최선 {cname(b2g)}: {brief(b2g)} / B1: 중앙 {eok(B1A['med'])} · 하위 10% {eok(B1A['p10'])} · 도달 {pc(B1A['succ'])}%")
    L_ = ['# 78단계. 날짜가 정해진 목표(2033-10)에 맞춘 단계적 전환 비교', '', f"**{line0}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 {S.DS[0]} ~ {S.DS[-1]} · 실제 날짜 시작 {len(R['RS'])}회 · 평가 = 2033-10 말 전부 매도 세후 · N = {NEED/1e8:.2f}억 · 원금(2033-10 까지 적립) {PRIN/1e8:.2f}억 · 77단계 판 B 엔진 · 연구만", '',
          '판정(미리 정함 · "뚜렷이" = +3% 이상): 채택 = 실제 날짜 시작 하위 10% ÷B1 ≥ 1.03 · 막바지(5 ~ 7년 차) 폭락 끼움 9판(2008 · 2022 · 코로나형) 평가액 중앙 ÷B1 평균 ≥ 1.03 · 전체 중앙 ÷B1 ≥ 0.97 · 이웃 칸도 이 셋 통과 · 2008 · 2020 · 2022 뺀 판 하위 10% ≥ B1 · 중앙 ÷B1 ≥ 0.97. G2 는 추가로 원화 최대 손실액(경로 중앙) ≤ B1 × 1.5.', '',
          '## 1. 실제 날짜 시작 (2033-10 세후)', '',
          '| 칸 | 중앙 (÷B1) | 하위 10% | 최악 | 도달 | 원금손실 | B1 대비 승률 | 막바지 폭락 ÷B1 | 낙폭 중앙 · 최악 | 원화 최대 손실 중앙 (그때 잔고 중앙 · 보통 시점) | 최대 손실 최악 (그때 잔고 · 시점) | 판정 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a = AG[('RS', c)]
        lt = S.BDATES[a['lossw_t']]
        j = '' if c not in J else ('**통과**' if J[c]['pass'] else '× ' + ' · '.join(KN[k] for k in KN if k in J[c] and not J[c][k]))
        L_.append(f"| {cname(c)} | {eok(a['med'])} ({a['med']/B1A['med']:.3f}) | {eok(a['p10'])} | {eok(a['min'])} | {pc(a['succ'])}% | {pc(a['below'])}% | {a['win']*100:.0f}% | {late(c):.3f} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | "
                  f"{man(a['loss50'])} ({man(a['loss50_bal'])} · {a['lossyr']:.0f}년쯤) | {man(a['lossw'])} ({man(a['lossw_bal'])} · {lt.year + 26}-{lt.month:02d}) | {j} |")
    L_ += ['', '- 원화 최대 손실 = 7년 동안 (적립 · 세금 흐름을 뺀 직전 고점 − 그날 잔고)의 최댓값(만 원). 시점 = 경로 달력(2027 ~ 2033).', '',
           '## 2. 폭락 시점별 (도달 · 평가액 중앙)', '', f"| 폭락 | 연차 | B1 | 최선 {cname(b1g)} | 최선 {cname(b2g)} | 2배 계속 보유 | 2배 V2 |", '|---|---|---|---|---|---|---|']
    for w in INS:
        for k in range(1, 8):
            key = ('I', w, k)
            g = lambda c: f"{pc(AG[(key, c)]['succ'])}% · {eok(AG[(key, c)]['med'])}"
            L_.append(f"| {S.WN[w]} | {k}년 차 | {g(('B1',))} | {g(b1g)} | {g(b2g)} | {g(('H2',))} | {g(('V2',))} |")
    key = ('I', 'DOT', 1)
    g = lambda c: f"{pc(AG[(key, c)]['succ'])}% · {eok(AG[(key, c)]['med'])}"
    L_.append(f"| 닷컴형(참고) | 1년 차 | {g(('B1',))} | {g(b1g)} | {g(b2g)} | {g(('H2',))} | {g(('V2',))} |")
    # 순서 분석
    seq = np.array([r['_seq'] for r in R['RS']])
    bad_good = [i for i, (a_, b_) in enumerate(seq) if a_ <= np.quantile(seq[:, 0], .25) and b_ >= np.median(seq[:, 1])]
    rr = lambda c, idx: float(np.median([R['RS'][i][c][0] / R['RS'][i][('B1',)][0] for i in idx]))
    L_ += ['', f"**앞 4년 나쁘고 뒤 2년 좋은 순서**: 실제 날짜 시작 중 1 ~ 4년 차 지수 수익 하위 25% 이면서 5 ~ 6년 차 수익 중앙 이상인 {len(bad_good)}경로에서 "
           + ' · '.join(f"{cname(c)} ÷B1 {rr(c, bad_good):.3f}" for c in G2s) + f" (전체 경로에선 {cname(b2g)} {AG[('RS', b2g)]['rB1']:.3f}). 닷컴형을 1년 차에 끼우면 위 표 마지막 줄.", '']
    L_ += ['## 3. 착시 검사', '', '| 칸 | 이웃 | 2008 뺌 중앙 · 하위 10% (B1) | 2020 뺌 | 2022 뺌 |', '|---|---|---|---|---|']
    for c in CELLS[3:]:
        g = lambda w: f"{eok(AG[(('X', w), c)]['med'])} · {eok(AG[(('X', w), c)]['p10'])} ({eok(AG[(('X', w), ('B1',))]['med'])} · {eok(AG[(('X', w), ('B1',))]['p10'])})"
        L_.append(f"| {cname(c)} | {', '.join(cname(n) for n in neighbors(c))} {'O' if J[c]['nb'] else 'X'} | " + ' | '.join(g(w) for w in S.XS_) + ' |')
    L_ += ['', '## 제가 정한 것', '',
           '1. 평가일 = 2033-10 마지막 거래일(경로 달력) 종가에 전부 판다고 보고 세후(일반계좌 미실현 22% · ISA 계좌마다 (이익 − 200만) × 9.9%). 적립은 2033-10 까지(11 · 12월 적립 뺌) → 원금 ' + f"{PRIN/1e8:.2f}억.",
           '2. G1: 2033-10 의 T 개월 전 달 말부터 매달 말 주식 목표 비중을 1 − (1 − x) × j/T 로 낮춤(j = 1 ~ T) → 2033-09 말에 x 도달 · 그 뒤 그대로. 예: T=12 · x=0 → 2032-10 말 11/12 … 2033-09 말 0.',
           '3. G2: 2배 Y년 = 2027-01 ~ (2026+Y)-12. 한 번에 = 그해 12월 말 종가에 2배 → 1배 전부 · 나눠 = 다음 12개월 매달 말 1/12 씩. 2033-01 ~ 06 매달 말 1/6 씩 현금 → 2033-06 말부터 전부 현금(Y=5 · 나눠는 2032-12 말에 1배 전환 끝).',
           '4. 현금 = 원화(한국 3개월 금리 · 일반계좌 현금도 원화로 바꿔 둔다고 봄 · 환전 비용 없음). ISA 안 전환은 세금 없음 · 일반계좌는 팔 때 실현이익 22%(연 250만 공제 · 다음 해 5월) · 팔기 · 사기 각 0.05%.',
           '5. 3칸(2배 · 1배 · 현금) 목표 비중으로 맞출 때 넘치는 칸을 먼저 팔고 그 돈을 모자라는 칸에 모자라는 만큼 비례로 삼. 새 적립금은 그날 목표 비중대로.',
           '6. "뚜렷이" = +3% 이상으로 미리 정함(사용자 문구에 숫자 없음). 막바지 폭락 판 = 2008 · 2022 · 코로나형을 5 · 6 · 7년 차에 끼운 9판의 평가액 중앙 ÷B1 평균(7년 차 끼움은 2033-10 에서 잘림).',
           '7. 이웃 = G1 은 T 한 칸 옆 · x 다른 값, G2 는 Y 한 칸 옆 · 나눔 다른 값.', '', '## 시험', '']
    L_ += [f"- {a}: {b} (기대 {c}) {'O' if abs(b - c) < 1e-6 else 'X'}" for a, b, c in TEST]
    L_ += ['', f"실행 {S.elapsed()}", '']
    (S.BASE_DIR / 'STAGE78_target_date.md').write_text('\n'.join(L_), encoding='utf-8')
    print(line0)
    print('끝', S.elapsed())
