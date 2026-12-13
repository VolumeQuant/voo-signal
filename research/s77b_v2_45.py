# -*- coding: utf-8 -*-
"""77단계 추가 확인(사용자 지시 2026-12-13): 2배 V2(52주 고점 대비 −D% 매도 · 재매수 a 낙폭 −D/2 회복 / b 250일선 위)를 사용자 한도 −45% 가정으로 정밀 검증. 연구만.
엔진 · 자료 · 판 A/B 정의 = s77_video_rules.py 그대로(import). 판 B 는 실제 매매 세금 반영(ISA 안 418660 ↔ 133690/원화 현금 = 세금 없음 · 일반계좌 QLD ↔ QQQM/달러 현금 = 매도 이익 22% · 연 250만 공제 · 끝에 ISA 9.9%).
1. 이웃 표 D 15 · 20 · 25 · 30 × 재매수 a · b × 대피 현금 · 1배 (2배)
2. 하락 하나씩 빼기: 판 B 2008 · 2020 · 2022 · 판 A 2000-02 · 2008 · 2020 · 2022(그 기간 날을 건너뛰고 이어 붙인 지수로 신호 · 상품 다시 만듦) — 2배 H · B1 과 비교
3. 실제 날짜 매매표(2008 · 2020 · 2022)
판정(미리 정함): 기준 칸(D=25 · b) 과 D 이웃(20 · 30, 같은 재매수 · 같은 대피) 모두 판 B ÷B1 > 1 · 도달 > B1 · 낙폭 중앙 > −45%, 그리고 기준 칸이 하락 빼기 판 전부에서 2배 H · B1 보다 평가액 중앙 높음(판 B 는 도달도 ≥).
사용: python -B s77b_v2_45.py"""
import sys
from bisect import bisect_left, bisect_right
import numpy as np

sys.argv = [sys.argv[0]] + [a for a in sys.argv[1:] if a != '--cut']
import s77_video_rules as S

D = S.D
DG = [15, 20, 25, 30]
CELLS = [(2, ('V2', d_, m), ref) for d_ in DG for m in 'ab' for ref in ('cash', 'one')]
XV = [('V2k', 25, 5), ('V2k', 25, 15), ('V2h', 25)]                 # 사용자 추가(5번): 재매수 확인일 5 · 15 / 매도에 8월 룰 HY 경보 추가
XCELLS = [(2, v, ref) for v in XV for ref in ('cash', 'one')]
B1C, H2C = (1, ('H',), 'cash'), (2, ('H',), 'cash')
ALL = [B1C, H2C] + CELLS + XCELLS


@S.nb.njit(cache=True)
def dec_v2k(c, ma250, dd, D_, k):
    """V2 b 에 확인일: 250일선 위 마감이 k일 연속인 날 재매수(그때 낙폭이 −D 아래면 −D 위로 한 번 올라올 때까지 재매도 안 함)."""
    out = np.ones(c.size)
    inn, armed = True, True
    run = 0
    for i in range(c.size):
        if not np.isnan(ma250[i]) and c[i] > ma250[i]:
            run += 1
        else:
            run = 0
        if dd[i] > -D_:
            armed = True
        if inn:
            if armed and dd[i] <= -D_ + 1e-12:
                inn = False
        elif run >= k:
            inn = True
            if dd[i] <= -D_ + 1e-12:
                armed = False
        out[i] = 1.0 if inn else 0.0
    return out


def hy_on(hy):
    """8월 룰 HY 다리(1일 늦게 봄 · 126일 최저 + 1.0%p 이상 AND 20일 전보다 높음 5일 연속 → 켬 · 아닌 날 20일 연속 → 끔)."""
    hl = np.concatenate(([np.nan], hy[:-1]))
    tr = S.rmin_nan(hl, 126)
    lag = np.concatenate((np.full(20, np.nan), hl[:-20]))
    raw = np.where(np.isnan(tr) | np.isnan(lag) | np.isnan(hl), False, ((hl - tr) >= 1.0 - 1e-12) & (hl > lag))
    return S.confirm(raw, 5, 20)
LIM = -0.45


def decs(c, vix, hy):
    ma250 = S.sma(c, 250)
    dd = c / S.rmax(c, 252) - 1
    out = {('H',): np.ones(c.size)}
    for d_ in DG:
        for m in 'ab':
            out[('V2', d_, m)] = S.dec_v2(c, ma250, dd, d_ / 100, 0 if m == 'a' else 1)
    for k in (5, 15):
        out[('V2k', 25, k)] = dec_v2k(c, ma250, dd, 0.25, k)
    out[('V2h', 25)] = out[('V2', 25, 'b')] * np.where(hy_on(hy), 0.0, 1.0)
    return out


# ---------------- 판 B
def run_set(key):
    rows = []
    for pid in range(len(S.STARTS)):
        g0 = S.STARTS[pid][2]
        x = S.path(key, g0)
        if x is None:
            continue
        pr, f2, ce, ve, he = x
        dc = decs(ce, ve, he)
        r = {}
        for c in ALL:
            E = S.expo(dc[c[1]])[S.PRE:]
            rb = S.rb_of(E)
            at, pre, mdd, lam = S.run_b(pr, f2, c[0], c[2], E, rb)
            r[c] = (at, mdd, int(rb[S.K0 + 1:S.E33 + 1].sum()), S.irr(S.SCB, S.E33, at, 252.0))
        rows.append(r)
    return rows


def aggB(rows, c):
    z = [r[c] for r in rows]
    return {'n': len(z), 'rB1': S.q([r[c][0] / r[B1C][0] for r in rows], .5), 'rH': S.q([r[c][0] / r[H2C][0] for r in rows], .5),
            'win': float(np.mean([r[c][0] > r[B1C][0] for r in rows])), 'succ': float(np.mean([v[0] >= S.NEED for v in z])), 'below': float(np.mean([v[0] < S.PRIN for v in z])),
            'med': S.q([v[0] for v in z], .5), 'mdd50': S.q([v[1] for v in z], .5), 'mddw': min(v[1] for v in z), 'o45': float(np.mean([v[1] < LIM for v in z])),
            'o30': float(np.mean([v[1] < -0.30 for v in z])), 'tr': float(np.mean([v[2] for v in z])) / S.YW, 'cal': float(np.median([v[3] / abs(v[1]) for v in z if v[1] < 0]))}


KEYS = ['RS'] + [('X', w) for w in S.XS_]
B = {}
for key in KEYS:
    rows = run_set(key)
    B[key] = {c: aggB(rows, c) for c in ALL}
    print('판 B', key, len(rows), S.elapsed())


# ---------------- 판 A (빼기 판 = 그 기간 날을 건너뛰고 이어 붙임)
def planA(remove=None):
    keep = np.ones(S.N, bool)
    if remove:
        a, b = S.WIN[remove] if remove != '00' else (D(2000, 3, 1), D(2002, 10, 31))
        keep[S.idx(a):bisect_right(S.DS, b)] = False
    ix = np.nonzero(keep)[0]
    ds = [S.DS[i] for i in ix]
    n = len(ds)
    tr = S.TR[ix].copy()
    tr[0] = 0.0
    rt = S.RATE[ix]
    ndr = np.ones(n)
    ndr[1:] = S.NDX[ix[1:]] / S.NDX[ix[1:] - 1]          # 이어 붙인 날도 그날 하루 수익만(건너뛴 기간 수익은 버림)
    nd = S.NDX[ix[0]] * np.cumprod(ndr)
    vix, hy = S.VIX[ix], S.HY[ix]
    prod = {1: S.synth(tr, rt, 1), 2: S.synth(tr, rt, 2), 'cash': S.cumcash(rt, 0.0)}
    dc = decs(nd, vix, hy)
    yr = np.array([d.year for d in ds], np.int64)
    may = np.array([i + 1 < n and ds[i].month == 5 and ds[i + 1].month == 6 for i in range(n)], np.bool_)
    first = [i for i in range(n) if i == 0 or (ds[i].year, ds[i].month) != (ds[i - 1].year, ds[i - 1].month)]
    wins = []
    for i0 in range(len(first)):
        if ds[first[i0]] < D(1990, 1, 1):
            continue
        if i0 + 120 >= len(first) or len(wins) >= 322:
            break
        wins.append((ds[first[i0]], first[i0], first[i0 + 120] - 1, [first[i0 + k] for k in range(120)]))
    out = {}
    for c in ALL:
        E = S.expo(dc[c[1]])
        rb = S.rb_of(E)
        A_ = prod[c[0]]
        Bp = prod['cash'] if c[2] == 'cash' else prod[1]
        v = []
        for d0, t0, t1, cd in wins:
            sc = np.zeros(n)
            sc[cd] = S.MON_A
            at = S.engA(A_, Bp, c[2] == 'cash', E, rb, np.zeros(n, np.bool_), sc, yr, may, t0, t1, True)[0]
            v.append((d0, at))
        out[c] = v
    return out, len(wins)


def aggA(v, x03=False):
    z = [a for d0, a in v if (d0 >= D(2003, 1, 1) or not x03)]
    return {'med': S.q(z, .5), 'below': float(np.mean([a < S.PRIN_A for a in z])), 'n': len(z)}


A = {}
for rm in [None, '00', '08', '20', '22']:
    v, nw = planA(rm)
    A[rm] = {c: (aggA(v[c]), aggA(v[c], True)) for c in ALL}
    print('판 A', rm, nw, S.elapsed())


# ---------------- 실제 날짜 매매표
def ledger(d_, m, lo, hi):
    c = S.NDX
    dec = S.dec_v2(c, S.sma(c, 250), c / S.rmax(c, 252) - 1, d_ / 100, 0 if m == 'a' else 1)
    hi52 = S.rmax(c, 252)
    ma250 = S.sma(c, 250)
    rows = []
    for g in range(1, S.N - 1):
        if dec[g] != dec[g - 1] and lo <= S.DS[g] <= hi:
            sell = dec[g] == 0
            why = f"52주 고점 {hi52[g]:,.0f} 대비 {(c[g] / hi52[g] - 1) * 100:.1f}%" if sell else (
                f"250일선 {ma250[g]:,.0f} 위 마감(고점 대비 {(c[g] / hi52[g] - 1) * 100:.1f}%)" if m == 'b' else f"고점 대비 {(c[g] / hi52[g] - 1) * 100:.1f}% (−{d_ / 2:.1f}% 위로 회복)")
            rows.append((S.DS[g], S.DS[g + 1], '매도' if sell else '재매수', c[g], c[g + 1], why))
    return rows


# ---------------- 판정 · 보고
pc = lambda v: f"{v * 100:.1f}"
pz = lambda v: f"{v * 100:.0f}%"
eok = lambda v: f"{v / 1e8:.2f}억"
RN = {'cash': '현금', 'one': '1배'}
MN = {'a': 'a 낙폭 −D/2 회복', 'b': 'b 250일선 위'}


def cn(c):
    if c == B1C:
        return 'B1 1배 계속 보유'
    if c == H2C:
        return '2배 계속 보유(H)'
    if c[1][0] == 'V2k':
        return f"〔변형 a〕 2배 V2 −25% · 250일선 위 {c[1][2]}일 연속 재매수 · 대피 {RN[c[2]]}"
    if c[1][0] == 'V2h':
        return f"〔변형 b〕 2배 V2 −25% OR HY 경보 · 250일선 위 + HY 해제 재매수 · 대피 {RN[c[2]]}"
    return f"2배 V2 −{c[1][1]}% · {MN[c[1][2]]} · 대피 {RN[c[2]]}"


def nbs(c):
    i = DG.index(c[1][1])
    return [(2, ('V2', DG[j], c[1][2]), c[2]) for j in (i - 1, i + 1) if 0 <= j < len(DG)]


def core(c):
    a, b1 = B['RS'][c], B['RS'][B1C]
    return a['rB1'] > 1 and a['succ'] > b1['succ'] and a['mdd50'] > LIM


def loo(c):
    okB = all(B[k][c]['med'] > B[k][H2C]['med'] and B[k][c]['med'] > B[k][B1C]['med'] and B[k][c]['succ'] >= B[k][H2C]['succ'] and B[k][c]['succ'] >= B[k][B1C]['succ'] for k in KEYS[1:])
    okA = all(A[rm][c][0]['med'] > A[rm][H2C][0]['med'] and A[rm][c][0]['med'] > A[rm][B1C][0]['med'] for rm in ['00', '08', '20', '22'])
    return okB, okA


J = {}
for c in CELLS + XCELLS:
    lb, la = loo(c)
    J[c] = {'core': core(c), 'nb': all(core(x) for x in nbs(c)) if c in CELLS else True, 'looB': lb, 'looA': la}
    J[c]['pass'] = all(J[c].values())
TARGETS = [c for c in CELLS if c[1][1] == 25 and c[1][2] == 'b']
best = max(CELLS, key=lambda c: (J[c]['pass'], J[c]['core'] and J[c]['nb'], B['RS'][c]['rB1']))
okT = [c for c in TARGETS if J[c]['pass']]
bb = B['RS'][best]
line0 = (f"2배 V2가 −45% 기준에서 채택 {'가능' if okT else '불가'} — 기준 칸(−25% · 250일선 재매수) {' · '.join(f'대피 {RN[c[2]]} ' + ('통과' if J[c]['pass'] else '× ' + ' · '.join(k for k, v in (('B1·도달·낙폭', J[c]['core']), ('이웃', J[c]['nb']), ('판 B 빼기', J[c]['looB']), ('판 A 빼기', J[c]['looA'])) if not v)) for c in TARGETS)}"
         f" · 최선 칸 {cn(best)}: ÷B1 {bb['rB1']:.3f} · 도달 {pc(bb['succ'])}%(B1 {pc(B['RS'][B1C]['succ'])}%) · 낙폭 중앙 {bb['mdd50']*100:.1f}% · 최악 {pz(bb['mddw'])} · −45% 넘음 {pc(bb['o45'])}% · 매매 연 {bb['tr']:.1f}회")
L_ = ['# 77단계 추가 — 2배 V2(52주 고점 대비 −D% 매도) 를 낙폭 한도 −45% 가정으로 정밀 검증', '', f"**{line0}**", '',
      f"자료 {S.DS[0]} ~ {S.DS[-1]} · 판 B 실제 날짜 시작 {B['RS'][B1C]['n']}회(2027-01 ~ 2033-12 계획 · 세후) · 판 A 10년 322구간 · 체결 = 신호 다음 날 종가 · 연구만", '',
      '판정(미리 정함): 기준 칸(D=25 · 재매수 b)과 D 이웃(20 · 30 · 같은 재매수 · 같은 대피)이 모두 판 B ÷B1 > 1 · 도달 > B1 · 낙폭 중앙 > −45%, 그리고 하락 빼기 판 전부에서 2배 H · B1 보다 평가액 중앙 높음(판 B 는 도달도 같거나 높음 · 판 A 는 2000-02 · 2008 · 2020 · 2022 · 판 B 는 2008 · 2020 · 2022 — 판 B 시작이 2003 ~ 이라 2000-02 없음).', '',
      '## 1. 이웃 표 (판 B 실제 날짜 시작 · 세후 · 판 A 10년)', '',
      '| 칸 | ÷B1 · ÷2배H | 도달 | 원금손실 | 세후 중앙 | 낙폭 중앙 · 최악 | −45% 넘음 | −30% 넘음 | 매매 연 | Calmar | 판 A 전체 중앙 · 미달 | 판 A 닷컴 제외 중앙 · 미달 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for c in [B1C, H2C] + CELLS + XCELLS:
    a = B['RS'][c]
    aa, ax = A[None][c]
    j = '' if c not in J else ('**통과**' if J[c]['pass'] else '× ' + ' · '.join(k for k, v in (('B1·도달·낙폭', J[c]['core']), ('이웃', J[c]['nb']), ('판 B 빼기', J[c]['looB']), ('판 A 빼기', J[c]['looA'])) if not v))
    L_.append(f"| {cn(c)} | {a['rB1']:.3f} · {a['rH']:.3f} | {pc(a['succ'])}% | {pc(a['below'])}% | {eok(a['med'])} | {a['mdd50']*100:.1f}% · {pz(a['mddw'])} | {pc(a['o45'])}% | {pc(a['o30'])}% | {a['tr']:.1f} | {a['cal']:.2f} | {eok(aa['med'])} · {pz(aa['below'])} | {eok(ax['med'])} · {pz(ax['below'])} | {j} |")
def margins(c):
    mb = min(B[k][c]['med'] / B[k][H2C]['med'] - 1 for k in KEYS[1:])
    ma = min(A[rm][c][0]['med'] / A[rm][H2C][0]['med'] - 1 for rm in ['00', '08', '20', '22'])
    return B['RS'][c]['mdd50'] - LIM, mb, ma


L_ += ['', '### 통과 여유(얼마나 아슬아슬한가)', '', '| 칸 | 낙폭 중앙과 −45% 차 | 판 B 빼기 판 중 2배 H 대비 가장 작은 우위 | 판 A 빼기 판 중 2배 H 대비 가장 작은 우위 | −45% 넘은 경로 (2배 H) |', '|---|---|---|---|---|']
for c in TARGETS + [x for x in XCELLS if x[1][0] == 'V2k' and x[1][2] == 15]:
    m0, mb, ma = margins(c)
    L_.append(f"| {cn(c)} | {m0 * 100:+.1f}%p | {mb * 100:+.1f}% | {ma * 100:+.1f}% | {pc(B['RS'][c]['o45'])}% ({pc(B['RS'][H2C]['o45'])}%) |")
L_ += ['', '- 〔변형〕 줄은 비교용(이웃 판정 없음 · 나머지 기준은 같게 표시). 변형 b = 고점 −25% 이하 마감 OR 8월 룰 HY 다리 켜짐이면 대피, 둘 다 풀리면(250일선 위 · HY 다리 꺼짐) 재매수.',
       '- 매매 연 = 7년 동안 보유 비율이 바뀐 횟수(매도 · 재매수 각 1회) ÷ 7. 판 A 미달 = 10년 세후 끝 값 < 원금 6,000만.', '',
       '## 2. 하락 하나씩 빼기 — 평가액 중앙 (판 B 는 · 도달)', '', '| 칸 | 판 B 2008 뺌 | 판 B 2020 뺌 | 판 B 2022 뺌 | 판 A 2000-02 뺌 | 판 A 2008 뺌 | 판 A 2020 뺌 | 판 A 2022 뺌 |', '|---|---|---|---|---|---|---|---|']
for c in [B1C, H2C] + CELLS + XCELLS:
    gb = lambda k: f"{eok(B[k][c]['med'])} · {pc(B[k][c]['succ'])}%"
    ga = lambda rm: f"{eok(A[rm][c][0]['med'])}"
    L_.append(f"| {cn(c)} | " + ' | '.join(gb(k) for k in KEYS[1:]) + ' | ' + ' | '.join(ga(rm) for rm in ['00', '08', '20', '22']) + ' |')
L_ += ['', '- 판 B 빼기 = 그 기간 수익 날을 건너뛰고 뒤 날짜로 7년을 채움(경로 수 ' + ' · '.join(f"{S.WN[k[1]]} {B[k][B1C]['n']}" for k in KEYS[1:]) + '). 판 A 빼기 = 1985 ~ 지수에서 그 기간 날을 빼고 이어 붙인 뒤 신호 · 상품 · 10년 구간을 다시 만듦(2000-02 = 2000-03 ~ 2002-10).', '']
L_ += ['## 3. 실제 날짜 매매표 (나스닥100 지수 종가 신호 · 체결 다음 날 종가)', '']
_LG = [(25, 'b'), (25, 'a')] + ([(best[1][1], best[1][2])] if (best[1][1], best[1][2]) not in [(25, 'b'), (25, 'a')] else [])
for d_, m in _LG:
    L_ += [f"### V2 −{d_}% · 재매수 {MN[m]}", '', '| 구간 | 신호 날 | 체결 날 | 한 일 | 신호 날 종가 | 체결 날 종가 | 이유 |', '|---|---|---|---|---|---|---|']
    for nm, lo, hi in (('2008', D(2007, 6, 1), D(2010, 12, 31)), ('2020', D(2019, 6, 1), D(2021, 6, 30)), ('2022', D(2021, 7, 1), D(2024, 6, 30))):
        rs = ledger(d_, m, lo, hi)
        if not rs:
            L_.append(f"| {nm} | — | — | 매매 없음 | | | |")
        for sd, ed, k, c0, c1, why in rs:
            L_.append(f"| {nm} | {sd} | {ed} | {k} | {c0:,.0f} | {c1:,.0f} | {why} |")
    L_.append('')
def ledger_x(v, lo, hi):
    c = S.NDX
    d = decs(c, S.VIX, S.HY)[v]
    hl = hy_on(S.HY)
    hi52 = S.rmax(c, 252)
    rows = []
    for g in range(1, S.N - 1):
        if d[g] != d[g - 1] and lo <= S.DS[g] <= hi:
            why = f"고점 대비 {(c[g] / hi52[g] - 1) * 100:.1f}%" + (f" · HY 다리 {'켜짐' if hl[g] else '꺼짐'} · HY {S.HY[g - 1]:.2f}%" if v[0] == 'V2h' else '')
            rows.append((S.DS[g], S.DS[g + 1], '매도' if d[g] == 0 else '재매수', c[g], c[g + 1], why))
    return rows


for v in XV:
    L_ += [f"### {cn((2, v, 'cash')).replace(' · 대피 현금', '')}", '', '| 구간 | 신호 날 | 체결 날 | 한 일 | 신호 날 종가 | 체결 날 종가 | 이유 |', '|---|---|---|---|---|---|---|']
    for nm, lo, hi in (('2008', D(2007, 6, 1), D(2010, 12, 31)), ('2020', D(2019, 6, 1), D(2021, 6, 30)), ('2022', D(2021, 7, 1), D(2024, 6, 30))):
        rs = ledger_x(v, lo, hi)
        if not rs:
            L_.append(f"| {nm} | — | — | 매매 없음 | | | |")
        for sd, ed, k, c0, c1, why in rs:
            L_.append(f"| {nm} | {sd} | {ed} | {k} | {c0:,.0f} | {c1:,.0f} | {why} |")
    L_.append('')
L_ += ['## 제가 정한 것', '',
       '1. 판 B 매매 세금: ISA 안 2배(418660 식) ↔ 대피(133690 식 1배 또는 원화 현금)는 세금 없음 · 끝에 ISA 계좌마다 (이익 − 200만) × 9.9%. 일반계좌 QLD 식 ↔ QQQM 식 또는 달러 현금은 팔 때 실현이익(원화) 연 250만 공제 후 22%, 다음 해 5월 냄(현금 먼저 · 모자라면 주식 비례로 팔아 냄) · 끝날 미실현도 팔았다고 보고 세금. 팔기 · 사기 각 0.05%.',
       '2. 판정 기준 칸 = 사용자가 지목한 −25% · 250일선 재매수(대피 현금 · 1배 각각 따로 판정). 이웃 = D 한 칸 옆(20 · 30). 판 A 원금 미달 · −45% 넘은 경로 · 매매 횟수 · Calmar 는 참고.',
       '3. V2 b 재매수 뒤 낙폭이 아직 −D 아래면 −D 위로 한 번 올라올 때까지 다시 안 팖(바로 되팔기 막음 · 77단계와 같음). 52주 고점 = 최근 252거래일 지수 종가 최고.',
       '4. 판 A · 판 B 정의 · 엔진 · 상품 식은 s77_video_rules.py 그대로(같은 자료로 B1 · B2 가 76단계 표 재현).', '']
(S.BASE_DIR / 'STAGE77b_v2_45.md').write_text('\n'.join(L_), encoding='utf-8')
print(line0)
print('끝', S.elapsed())
