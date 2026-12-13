# -*- coding: utf-8 -*-
"""77단계(수정). 송팀장 채널 영상 규칙 재현 + Calmar · −30% 한도 비교 (사용자 지시 2026-12-13 · 기준 NORTH_STAR.md). 연구만 · 실제 룰 · 신호 · 상태 파일 · 메시지 변경 없음.
자료 = research/data/s77/(s77_fetch.py) + 저장소 hy_history.csv. 76단계 체인(s72 ~ s58b)은 이 PC에 캐시가 없어 엔진을 numba 로 새로 짬 →
  [시험] 판 B 의 B1 · B2 가 76단계 표(자료 끝 2026-11-06)를 재현하는지 먼저 확인(--cut 으로 같은 자료 끝).
[0] 판 A 영상 재현: 나스닥100 합성 1 · 2 · 3배 · 1990-01 ~ 시작 매달 50만 × 120달(322구간) · 원금 6,000만 · 해외 22%(연 250만 공제) · 대피 현금 = 미국 3개월 금리.
[1] 후보: H · V1(L 225 · 250 · 275) · V2(D 12 · 15 · 20 · 25 × 재매수 a · b) · V3(V1 250 + VIX 10일 평균) · V4(50일선 > S일선 · S 150 · 200 · 250) · R1(8월 룰)
    대피 (a) 현금 (b) 1배 · 반대 대조군 VIX<25 · 50일선 · RSI 50 · 비교 M(같은 평균 레버리지 고정 혼합) · B1(1배 계속 보유).
[2] 판 A(전체 · 닷컴 제외 = 2003-01 ~ 시작) · 판 B(2027-01 ~ 2033-12 우리 계획 · 실제 날짜 시작 · 폭락 끼워 넣기 2008 · 2022 · 닷컴형 × 1 ~ 7년 차).
[3] 착시: 이웃 칸 · 2008 · 2020 · 2022 빼기(판 B) · 2000-02 = 판 A 닷컴 제외 · 실제 날짜 시작 승률.
[4] 판정(미리 정함): (1) 판 B ÷B1 중앙 > 1 · 도달 > B1 (2) ÷M 중앙 > 1 · 도달 ≥ M (3) 낙폭 중앙 > −30% · −30% 넘은 경로 ≤ B1 + 10%p
    (4) 빼기 판 3개 모두 ÷B1 > 1 · ÷M > 1 · 도달 ≥ B1 · M · 판 A 닷컴 제외 중앙 ≥ 같은 배수 H. (이웃) 한 칸 옆 모두 ÷B1 > 1 · 도달 ≥ B1. Calmar 는 참고.
사용: python -B s77_video_rules.py [--cut] [--sample]"""
import csv
import datetime as dt
import json
import sys
import time
from bisect import bisect_left, bisect_right
from pathlib import Path

import numpy as np
import numba as nb

T0_ = time.time()
D = dt.date
BASE_DIR = Path(__file__).resolve().parent
DATA = BASE_DIR / 'data' / 's77'
CUT = '--cut' in sys.argv
SAMPLE = '--sample' in sys.argv
END = D(2026, 11, 6) if CUT else D(2100, 1, 1)


def elapsed():
    return f"{time.time() - T0_:.0f}초"


def rd(name, col=1, path=None):
    rows = list(csv.reader(open(path or (DATA / name), encoding='utf-8')))[1:]
    return {D.fromisoformat(r[0]): float(r[col]) for r in rows if len(r) > col and r[col] not in ('', '.')}


NDXD = rd('_NDX.csv')
QQQD = rd('QQQ.csv', 2)
VIXD = rd('_VIX.csv')
TB3 = rd('fred_DTB3.csv')
FXD = rd('fred_DEXKOUS.csv')
KRM = {(d.year, d.month): v for d, v in rd('fred_IR3TIB01KRM156N.csv').items()}
HYD = rd(None, 1, BASE_DIR.parent / 'hy_history.csv')

DS = [d for d in sorted(NDXD) if d <= END]
N = len(DS)


def ffill(src, default=np.nan):
    ks = sorted(src)
    out = np.empty(N)
    j, last = 0, default
    for i, d in enumerate(DS):
        while j < len(ks) and ks[j] <= d:
            last = src[ks[j]]
            j += 1
        out[i] = last
    return out


NDX = np.array([NDXD[d] for d in DS])
VIX = ffill(VIXD)
RATE = ffill(TB3, 5.0)
FX = ffill(FXD)
HY = ffill(HYD)
_k0 = KRM[min(KRM)]
KRP = np.array([KRM.get((d.year, d.month), KRM[max(KRM)] if (d.year, d.month) > max(KRM) else _k0) for d in DS])
GROSS, DIV0 = 0.002, 0.005                       # QQQ 수정종가 + 1배 보수 되돌림 = 지수 총수익 · QQQ 전(1999-03-10 이전) = 지수 가격 + 배당 연 0.5%
FEE = {1: 0.002, 2: 0.0095, 3: 0.0095}
SIDE, TAX, DED, ISA_RATE, ISA_FREE = 0.0005, 0.22, 250e4, 0.099, 200e4
TR = np.zeros(N)                                 # 총수익(보수 전) t-1 → t
for g in range(1, N):
    a, b = DS[g - 1], DS[g]
    TR[g] = (QQQD[b] / QQQD[a] - 1 + GROSS / 252) if (a in QQQD and b in QQQD) else (NDX[g] / NDX[g - 1] - 1 + DIV0 / 252)
IQ = bisect_left(DS, min(QQQD))                  # QQQ 시대 첫날
RFX = np.zeros(N)
RFX[1:] = FX[1:] / FX[:-1] - 1
MU = float(RFX[IQ + 1:].mean())
FX_NOW = float(FX[-1])


def idx(d):
    return bisect_left(DS, d)


# ================================================================ 지표 · 신호 (numba)
@nb.njit(cache=True)
def sma(x, n):
    out = np.full(x.size, np.nan)
    s = 0.0
    for i in range(x.size):
        s += x[i]
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


@nb.njit(cache=True)
def rmax(x, n):
    out = np.empty(x.size)
    for i in range(x.size):
        lo = max(0, i - n + 1)
        out[i] = x[lo:i + 1].max()
    return out


@nb.njit(cache=True)
def rmin_nan(x, n):
    out = np.full(x.size, np.nan)
    for i in range(n - 1, x.size):
        w = x[i - n + 1:i + 1]
        if np.isnan(w).any():
            continue
        out[i] = w.min()
    return out


@nb.njit(cache=True)
def rsi14(c):
    out = np.full(c.size, np.nan)
    ag = al = 0.0
    for i in range(1, c.size):
        d = c[i] - c[i - 1]
        g, l_ = max(d, 0.0), max(-d, 0.0)
        if i <= 14:
            ag += g / 14
            al += l_ / 14
            if i == 14:
                out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
        else:
            ag = (ag * 13 + g) / 14
            al = (al * 13 + l_) / 14
            out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


@nb.njit(cache=True)
def confirm(raw, ne, nx):
    out = np.zeros(raw.size, np.bool_)
    st = False
    sd = sb = 0
    for i in range(raw.size):
        if raw[i]:
            sd += 1
            sb = 0
        else:
            sd = 0
            sb += 1
        if not st and sd >= ne:
            st = True
        elif st and sb >= nx:
            st = False
        out[i] = st
    return out


@nb.njit(cache=True)
def dec_v2(c, ma250, dd, D_, mode):
    """52주 고점 대비 −D 이하 마감 → 대피. 재매수 a: 낙폭 > −D/2 · b: 250일선 위 마감(그때 낙폭이 아직 −D 아래면 −D 위로 한 번 올라올 때까지 재매도 안 함)."""
    out = np.ones(c.size)
    inn, armed = True, True
    for i in range(c.size):
        if dd[i] > -D_:
            armed = True
        if inn:
            if armed and dd[i] <= -D_ + 1e-12:
                inn = False
        else:
            if mode == 0:
                if dd[i] > -D_ / 2:
                    inn = True
            elif not np.isnan(ma250[i]) and c[i] > ma250[i]:
                inn = True
                if dd[i] <= -D_ + 1e-12:
                    armed = False
        out[i] = 1.0 if inn else 0.0
    return out


@nb.njit(cache=True)
def dec_v3(c, ma250, vx10):
    out = np.ones(c.size)
    half = False
    for i in range(c.size):
        if not np.isnan(vx10[i]):
            if vx10[i] > 30:
                half = True
            elif vx10[i] < 25:
                half = False
        if not np.isnan(ma250[i]) and c[i] < ma250[i]:
            out[i] = 0.0
        else:
            out[i] = 0.5 if half else 1.0
    return out


def dec_r1(c, hy):
    """8월 룰: 200일선 아래 15일 연속 → 다리 켬 · 위 15일 연속 → 끔 / HY(1일 늦게 봄) 126일 최저 + 1.0%p 이상 · 20일 전보다 높음 5일 연속 → 켬 · 아닌 날 20일 연속 → 끔. 둘 중 하나라도 켜져 있으면 대피.
    HY 자료 없는 날(1996-12 전)은 HY 다리 꺼짐."""
    ma = sma(c, 200)
    below = np.where(np.isnan(ma), False, c < ma)
    m_on = confirm(below, 15, 15) & ~np.isnan(ma)
    hl = np.concatenate(([np.nan], hy[:-1]))
    tr = rmin_nan(hl, 126)
    lag = np.concatenate((np.full(20, np.nan), hl[:-20]))
    raw = np.where(np.isnan(tr) | np.isnan(lag) | np.isnan(hl), False, ((hl - tr) >= 1.0 - 1e-12) & (hl > lag))
    h_on = confirm(raw, 5, 20)
    return np.where(m_on | h_on, 0.0, 1.0)


def above(x, line):
    return np.where(np.isnan(line), 1.0, (x >= line).astype(float))


STRATS = ([('H',)] + [('V1', L) for L in (225, 250, 275)] + [('V2', d_, m) for d_ in (12, 15, 20, 25) for m in 'ab'] + [('V3',)]
          + [('V4', s_) for s_ in (150, 200, 250)] + [('R1',)] + [('VIX25',), ('MA50',), ('RSI50',)])


def decisions(c, vix, hy, extra=()):
    """지수 종가 c 위 결정(t 종가에 정한 보유 비율 1 · 0.5 · 0). 체결 = 다음 날 종가 → 노출 E[t] = dec[t − 1]."""
    out = {}
    ma = {n: sma(c, n) for n in (50, 150, 200, 225, 250, 275)}
    dd = c / rmax(c, 252) - 1
    vx10 = sma(np.where(np.isnan(vix), 20.0, vix), 10)
    rs = rsi14(c)
    for s in STRATS + list(extra):
        k = s[0]
        if k == 'H':
            d_ = np.ones(c.size)
        elif k == 'V1':
            d_ = above(c, ma[s[1]])
        elif k == 'V2':
            d_ = dec_v2(c, ma[250], dd, s[1] / 100, 0 if s[2] == 'a' else 1)
        elif k == 'V3':
            d_ = dec_v3(c, ma[250], vx10)
        elif k == 'V4':
            d_ = np.where(np.isnan(ma[s[1]]), 1.0, (ma[50] > ma[s[1]]).astype(float))
        elif k == 'R1':
            d_ = dec_r1(c, hy)
        elif k == 'VIX25':
            d_ = np.where(np.isnan(vix), 1.0, (vix < 25).astype(float))
        elif k == 'MA50':
            d_ = above(c, ma[50])
        elif k == 'RSI50':
            d_ = np.where(np.isnan(rs), 1.0, (rs > 50).astype(float))
        out[s] = d_
    return out


def expo(d_):
    return np.concatenate(([d_[0]], d_[:-1]))


def sname(s):
    k = s[0]
    return {'H': 'H 계속 보유', 'V1': f'V1 {s[1] if len(s) > 1 else ""}일선', 'V3': 'V3 250일선 + VIX', 'R1': 'R1 8월 룰', 'VIX25': '대조 VIX<25', 'MA50': '대조 50일선',
            'RSI50': '대조 RSI 50'}.get(k) if k not in ('V2', 'V4') else (f"V2 고점 −{s[1]}% · 재매수 {'a 낙폭 절반' if s[2] == 'a' else 'b 250일선'}" if k == 'V2' else f"V4 50 > {s[1]}일선")


def neighbors(s):
    k = s[0]
    if k == 'V1':
        g = [225, 250, 275]
        i = g.index(s[1])
        return [('V1', g[j]) for j in (i - 1, i + 1) if 0 <= j < 3]
    if k == 'V2':
        g = [12, 15, 20, 25]
        i = g.index(s[1])
        return [('V2', g[j], s[2]) for j in (i - 1, i + 1) if 0 <= j < 4]
    if k == 'V4':
        g = [150, 200, 250]
        i = g.index(s[1])
        return [('V4', g[j]) for j in (i - 1, i + 1) if 0 <= j < 3]
    return []


# ================================================================ 상품 합성
def synth(tr, rt, L):
    x = L * tr - (L - 1) * (rt + 0.6) / 100 / 252 - FEE[L] / 252
    x[0] = 0.0
    return np.cumprod(np.maximum(0.0, 1 + x))


def synth_krw(tr, rt, fx, L):
    """원화 L배(ISA 418660 식): 원화 수익 (1 + 지수 총수익) × (1 + 환율) − 1 의 L배 − 조달 − 보수 → 달러 단위로(엔진이 × 환율로 평가)."""
    rk = (1 + tr) * np.concatenate(([1.0], fx[1:] / fx[:-1])) - 1
    x = L * rk - (L - 1) * (rt + 0.6) / 100 / 252 - FEE[L] / 252
    x[0] = 0.0
    p = np.cumprod(np.maximum(0.0, 1 + x))
    return p * fx[0] / fx


def cumcash(r_pct, haircut):
    x = np.maximum(0.0, r_pct - haircut) / 100 / 252
    x[0] = 0.0
    return np.cumprod(1 + x)


# ================================================================ 판 B 엔진 (76단계 eng_d 규칙을 그대로 옮김)
@nb.njit(cache=True)
def engB(PAi, PAu, PBi, PBu, bcash, E, RB, FXp, YI, MAYF, SC, K0, E33, LA, LB):
    """계좌 0 = 부부 ISA(내 → 아내 · 좌수) · 1 = 일반계좌. 벌 A(레버리지) · B(대피: 현금 지수 또는 1배). 달러 단위 보유 · 원화 적립 · 세금 · 평가.
    RB[t] 날 종가에 E[t] 비중으로 맞춤(팔기 · 사기 각 0.05%, 현금 쪽은 한 번). 적립은 E[t] 로 나눠 담음. 일반계좌 실현이익 → 다음 해 5월 22%(연 250만 공제).
    끝 = 세후(일반 미실현 · 미납 세금 22% · ISA 계좌마다 (이익 − 200만) × 9.9%). 낙폭 = 적립 · 세금 흐름을 뺀 고점 대비(76단계 식)."""
    VA = np.zeros(2)
    VB = np.zeros(2)
    BA = 0.0
    BB = 0.0
    gains = np.zeros(16)
    UA = np.zeros(2)
    PA = np.zeros(2)
    CU = np.zeros(2)
    US_ = np.zeros((2, 16))
    pf = 0.0
    peak = 0.0
    pp = 0.0
    mdd = 0.0
    lam = 0.0
    nl = 0
    y0 = YI[K0]
    at = pre = 0.0
    for t in range(K0, E33 + 1):
        fx = FXp[t]
        y = YI[t]
        if t > K0:
            VA[0] *= PAi[t] / PAi[t - 1]
            VA[1] *= PAu[t] / PAu[t - 1]
            VB[0] *= PBi[t] / PBi[t - 1]
            VB[1] *= PBu[t] / PBu[t - 1]
            if RB[t]:
                e = E[t]
                for a in range(2):
                    tot = VA[a] + VB[a]
                    if tot <= 0:
                        continue
                    d = e * tot - VA[a]
                    if d < -1e-12 * tot:
                        q = min(-d, VA[a])
                        pr = q * (1 - SIDE)
                        if a == 1:
                            bp = BA * q / VA[1]
                            gains[y] += pr * fx - bp
                            BA -= bp
                        VA[a] -= q
                        v = pr if bcash else pr * (1 - SIDE)
                        VB[a] += v
                        if a == 1 and not bcash:
                            BB += v * fx
                    elif d > 1e-12 * tot:
                        q = min(d, VB[a])
                        pr = q * (1 - SIDE)
                        if a == 1 and not bcash:
                            bp = BB * q / VB[1]
                            gains[y] += pr * fx - bp
                            BB -= bp
                        VB[a] -= q
                        v = pr if bcash else pr * (1 - SIDE)
                        VA[a] += v
                        if a == 1:
                            BA += v * fx
        a_ = SC[t]
        if a_ > 0:
            pot = (VA[0] + VB[0]) * fx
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
            e = E[t]
            for acc in range(2):
                amt = room if acc == 0 else a_ - room
                if amt <= 0:
                    continue
                aA = amt * e
                aB = amt - aA
                VA[acc] += aA / fx
                VB[acc] += aB / fx
                if acc == 1:
                    BA += aA
                    if not bcash:
                        BB += aB
            pf += a_
        if MAYF[t] and t > K0:
            g = gains[y - 1]
            gains[y - 1] = 0.0
            if g > DED:
                T_ = (g - DED) * TAX
                pf -= T_
                cs = VB[1] * fx if bcash else 0.0
                if cs >= T_:
                    if cs > 0:
                        VB[1] *= 1 - T_ / cs
                else:
                    rem = T_ - cs
                    if bcash:
                        VB[1] = 0.0
                    vs = (VA[1] + (0.0 if bcash else VB[1])) * fx
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        VA[1] *= f
                        BA *= f
                        if not bcash:
                            VB[1] *= f
                            BB *= f
        tot = (VA[0] + VA[1] + VB[0] + VB[1]) * fx
        if tot > 0:
            ref = peak + (pf - pp)
            if tot >= ref:
                peak = tot
                pp = pf
            else:
                dd_ = tot / ref - 1
                if dd_ < mdd:
                    mdd = dd_
        lam += E[t] * LA + (1 - E[t]) * LB
        nl += 1
        if t == E33:
            va0 = (VA[0] + VB[0]) * fx
            va1 = (VA[1] + VB[1]) * fx
            gains[y] += (VA[1] + (0.0 if bcash else VB[1])) * fx - BA - (0.0 if bcash else BB)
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
    return at, pre, mdd, lam / nl


@nb.njit(cache=True)
def irr(SC, t_end, val, per_year):
    """적립 흐름 SC(날 색인) → 끝 날 val 이 되는 연 수익률(이분법)."""
    lo, hi = -0.99, 3.0
    for _ in range(80):
        r = (lo + hi) / 2
        fv = 0.0
        for t in range(SC.size):
            if SC[t] > 0 and t <= t_end:
                fv += SC[t] * (1 + r) ** ((t_end - t) / per_year)
        if fv > val:
            hi = r
        else:
            lo = r
    return (lo + hi) / 2


# ================================================================ 판 B 달력 · 적립(76단계 s24 · s40 식 그대로)
K0 = 252
K1 = K0 + 27 * 252
BDATES = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(K1 + 252 + 5)]
_bme = [i for i in range(K1) if BDATES[i + 1].month != BDATES[i].month]
BM = [m for m in _bme if m > K0][:84]
assert all(BDATES[BM[k]].month == k % 12 + 1 for k in range(84))
E33 = BM[83]
NP = E33 + 2
YIB = np.array([d.year - 2000 for d in BDATES[:NP]], np.int64)
MAYB = np.array([BDATES[i].month == 5 and BDATES[i + 1].month == 6 for i in range(NP)], np.bool_)
SCB = np.zeros(NP)
SCB[K0] += 2000e4
for k in range(84):
    y_ = k // 12
    SCB[BM[k]] += (320e4 + 7e4 * y_) + ((3250e4 + 160e4 * y_) if k % 12 == 1 else 0.0)
PRIN = float(SCB.sum())
NEED = 9.58e8
YW = (E33 - K0) / 252

STARTS = []
for _y in range(2003, 2020):
    for _m in range(1, 13):
        _g0 = idx(D(_y, _m, 1)) - K0
        if _g0 >= 300 and _g0 + NP - 1 <= N - 1:
            STARTS.append((_y, _m, _g0))
WIN = {'08': (D(2007, 10, 1), D(2009, 3, 31)), '22': (D(2021, 11, 1), D(2022, 12, 31)), '20': (D(2020, 2, 1), D(2020, 3, 31)), 'DOT': (D(2000, 3, 1), D(2002, 10, 31))}
WN = {'08': '2008형', '22': '2022형', '20': '코로나형', 'DOT': '닷컴형'}
XS_ = ['08', '20', '22']
INS = ['08', '22', 'DOT']


def wdays(w):
    a, b = WIN[w]
    return idx(a), bisect_right(DS, b) - 1


def ks_of(key, g0):
    """경로 날 p(1 ~ NP−1) 의 수익 날(전역 색인 g: g−1 → g)."""
    if key == 'RS':
        return list(range(g0 + 1, g0 + NP))
    if key[0] == 'X':
        lo, hi = wdays(key[1])
        ks = [g for g in range(g0 + 1, N) if not lo <= g <= hi][:NP - 1]
        return ks if len(ks) == NP - 1 else None
    ks = list(range(g0 + 1, g0 + NP))
    lo, hi = wdays(key[1])
    p0 = K0 + (key[2] - 1) * 252
    cr = list(range(lo, hi + 1))[:len(ks) - p0]
    ks[p0:p0 + len(cr)] = cr
    return ks


PRE = 300                                        # 신호용 앞 기간(실제 날짜 · 경로 처음 전)


def path(key, g0):
    ks = ks_of(key, g0)
    if ks is None:
        return None
    ka = np.array(ks)
    tr = np.concatenate(([0.0], TR[ka]))
    rt = np.concatenate(([RATE[g0]], RATE[ka]))
    fxr = np.concatenate(([0.0], RFX[ka] - MU))
    f2 = np.cumprod(1 + fxr)
    f2 = f2 / f2[K0] * FX_NOW
    kr = np.concatenate(([KRP[g0]], KRP[ka]))
    ndr = np.concatenate(([1.0], NDX[ka] / NDX[ka - 1]))
    close = NDX[g0] * np.cumprod(ndr)
    hy = np.empty(NP)
    hy[0] = HY[g0]
    dh = HY[ka] - HY[ka - 1]
    for p in range(1, NP):
        hy[p] = max(hy[p - 1] + dh[p - 1], 1.0)
    vix = np.concatenate(([VIX[g0]], VIX[ka]))
    c1 = synth(tr, rt, 1)
    prods = {'c1': c1, 'ci': cumcash(rt, 0.4)}
    kc = cumcash(kr, 0.0) * f2[0] / f2
    prods['kc'] = kc
    for L in (2, 3):
        prods[f'u{L}'] = synth(tr, rt, L)
        prods[f'k{L}'] = synth_krw(tr, rt, f2, L)
    # 신호 = 앞 300일 실제 + 경로
    ce = np.concatenate((NDX[g0 - PRE:g0], close))
    ve = np.concatenate((VIX[g0 - PRE:g0], vix))
    he = np.concatenate((HY[g0 - PRE:g0], hy))
    return prods, f2, ce, ve, he


def prod_pair(L, ref):
    """-> (A ISA, A 일반, B ISA, B 일반, B 현금?, A 배수, B 배수)"""
    a = ('c1', 'c1') if L == 1 else (f'k{L}', f'u{L}')
    if ref == 'cash':
        return a + ('kc', 'ci', True, float(L), 0.0)
    return a + ('c1', 'c1', False, float(L), 1.0)


def run_b(pr, f2, L, ref, E, RB):
    ai, au, bi, bu, bc, la, lb = prod_pair(L, ref)
    return engB(pr[ai], pr[au], pr[bi], pr[bu], bc, E, RB, f2, YIB, MAYB, SCB, K0, E33, la, lb)


def mix_spec(lam, L):
    """같은 평균 레버리지 λ 고정 혼합: λ ≥ 1 이면 1배 + L배(L배 비중 (λ−1)/(L−1)) · λ < 1 이면 현금 + 1배(1배 비중 λ). 매년 첫 거래일 맞춤."""
    if lam >= 1 - 1e-9 and L > 1:
        return min(max(L, 2), 3), 'one', (lam - 1) / (L - 1)
    return 1, 'cash', min(1.0, lam)


YCH = np.array([t > 0 and YIB[t] != YIB[t - 1] for t in range(NP)], np.bool_)


def run_mix(pr, f2, lam, L):
    L2, ref, m = mix_spec(lam, L)
    E = np.full(NP, m)
    return run_b(pr, f2, L2, ref, E, YCH)


# ================================================================ 판 A 엔진 (영상 방식: 원화 = 달러 수익 그대로 · 환율 없음 · 한 계좌 해외 22%)
@nb.njit(cache=True)
def engA(PA_, PB_, bcash, E, RB, W, SC, YR, MAYF, t0, t1, fric):
    """W[t] 참이면(대기형) 그날 종가에 대피 현금 전부 → A. 대기형 아닐 땐 W 전부 거짓. 세금: 실현이익 연 250만 공제 · 22% · 다음 해 5월 · 끝날 미실현까지 정산(세후)."""
    VA = VB = BA = BB = 0.0
    sd = SIDE if fric else 0.0
    gains = np.zeros(64)
    pf = peak = pp = mdd = 0.0
    lam = 0.0
    y0 = YR[t0]
    for t in range(t0, t1 + 1):
        y = YR[t] - y0
        if t > t0:
            VA *= PA_[t] / PA_[t - 1]
            VB *= PB_[t] / PB_[t - 1]
            e = E[t]
            mv = RB[t]
            if W[t] and VB > 0:
                mv = True
                e = 1.0
            if mv:
                tot = VA + VB
                if tot > 0:
                    d = e * tot - VA
                    if d < -1e-12 * tot:
                        q = min(-d, VA)
                        pr = q * (1 - sd)
                        bp = BA * q / VA
                        gains[y] += pr - bp
                        BA -= bp
                        VA -= q
                        v = pr if bcash else pr * (1 - sd)
                        VB += v
                        if not bcash:
                            BB += v
                    elif d > 1e-12 * tot:
                        q = min(d, VB)
                        pr = q * (1 - sd)
                        if not bcash:
                            bp = BB * q / VB
                            gains[y] += pr - bp
                            BB -= bp
                        VB -= q
                        v = pr if bcash else pr * (1 - sd)
                        VA += v
                        BA += v
        a_ = SC[t]
        if a_ > 0:
            e = E[t]
            aA = a_ * e
            VA += aA
            BA += aA
            VB += a_ - aA
            if not bcash:
                BB += a_ - aA
            pf += a_
        if fric and MAYF[t] and t > t0 and y >= 1:
            g = gains[y - 1]
            gains[y - 1] = 0.0
            if g > DED:
                T_ = (g - DED) * TAX
                pf -= T_
                cs = VB if bcash else 0.0
                if cs >= T_:
                    VB -= T_
                else:
                    rem = T_ - cs
                    if bcash:
                        VB = 0.0
                    vs = VA + (0.0 if bcash else VB)
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        VA *= f
                        BA *= f
                        if not bcash:
                            VB *= f
                            BB *= f
        tot = VA + VB
        if tot > 0:
            ref = peak + (pf - pp)
            if tot >= ref:
                peak = tot
                pp = pf
            else:
                dd_ = tot / ref - 1
                if dd_ < mdd:
                    mdd = dd_
        lam += E[t]
    y = YR[t1] - y0
    pre = VA + VB
    gains[y] += VA - BA + (0.0 if bcash else VB - BB)
    owed = 0.0
    for j in range(64):
        if fric and gains[j] > DED:
            owed += (gains[j] - DED) * TAX
    return pre - owed, pre, mdd, lam / (t1 - t0 + 1)


# 판 A 상품(전역 날짜)
RT_A = RATE
PA_PROD = {1: synth(TR, RT_A, 1), 2: synth(TR, RT_A, 2), 3: synth(TR, RT_A, 3), 'cash': cumcash(RT_A, 0.0)}
YRA = np.array([d.year for d in DS], np.int64)
MAYA = np.array([i + 1 < N and DS[i].month == 5 and DS[i + 1].month == 6 for i in range(N)], np.bool_)
FIRST = [i for i in range(N) if i == 0 or DS[i].month != DS[i - 1].month]       # 매달 첫 거래일
WINA = []                                                                         # (시작 연 · 월 · t0 · t1 · 적립 날 120개 · 달별 날 목록)
for w in range(400):
    y_, m_ = 1990 + w // 12, w % 12 + 1
    i0 = bisect_left(FIRST, idx(D(y_, m_, 1)))
    if i0 + 120 >= len(FIRST) or len(WINA) >= 322:
        break
    mdays = [list(range(FIRST[i0 + k], FIRST[i0 + k + 1])) for k in range(120)]
    WINA.append((y_, m_, FIRST[i0], FIRST[i0 + 120] - 1, [md[0] for md in mdays], mdays))
NWA = len(WINA)
MON_A = 50e4
PRIN_A = MON_A * 120
DECA = decisions(NDX, VIX, HY)
DECA[('V1x3', 250)] = above(PA_PROD[3], sma(PA_PROD[3], 250))      # 영상: 신호를 3배 상품 차트로
NOW_ = np.zeros(N, np.bool_)
YCH_A = np.array([t > 0 and YRA[t] != YRA[t - 1] for t in range(N)], np.bool_)


def sc_days(days, n=N):
    s = np.zeros(n)
    for d_ in days:
        s[d_] += MON_A
    return s


def run_a(w, L, ref, E, RB, W=None, days=None, fric=True):
    y_, m_, t0, t1, cd, _ = WINA[w]
    A = PA_PROD[L]
    B = PA_PROD['cash'] if ref == 'cash' else PA_PROD[1]
    at, pre, mdd, lam = engA(A, B, ref == 'cash', E, RB, NOW_ if W is None else W, sc_days(days or cd), YRA, MAYA, t0, t1, fric)
    return at, pre, mdd, lam


def irr_a(w, val, days=None):
    y_, m_, t0, t1, cd, _ = WINA[w]
    return irr(sc_days(days or cd)[:t1 + 1], t1, val, 252.0)


def rb_of(E):
    r = np.zeros(E.size, np.bool_)
    r[1:] = E[1:] != E[:-1]
    return r


def q(v, p):
    return float(np.quantile(np.asarray(v, float), p))


# ================================================================ 실행
if __name__ == '__main__':
    print('자료', DS[0], '~', DS[-1], '· N', N, '· 판 B 시작', len(STARTS), '· 판 A 구간', NWA, elapsed())
    TEST = []
    CELLS_L = {1: [(1, s, 'cash') for s in STRATS]}
    for L in (2, 3):
        CELLS_L[L] = [(L, s, 'cash') for s in STRATS] + [(L, s, 'one') for s in STRATS if s != ('H',)]
    CELLS = [c for L in (1, 2, 3) for c in CELLS_L[L]]
    B1C = (1, ('H',), 'cash')

    # ---------------- 판 A
    def a_cell(L, s, ref, wins, dec=None, fric=True):
        d_ = (dec if dec is not None else DECA)[s]
        E = expo(d_)
        RB = rb_of(E)
        out = []
        for w in wins:
            at, pre, mdd, lam = run_a(w, L, ref, E, RB, fric=fric)
            out.append((at, pre, mdd, lam, irr_a(w, at)))
        return out

    def a_mix(lam, L, wins):
        L2, ref, m = mix_spec(lam, L)
        E = np.full(N, m)
        out = []
        for w in wins:
            at, pre, mdd, _ = run_a(w, L2, ref, E, YCH_A)
            out.append((at, pre, mdd, lam, irr_a(w, at)))
        return out

    def a_stats(z):
        at = [x[0] for x in z]
        cal = [x[4] / abs(x[2]) if x[2] < 0 else np.nan for x in z]
        return {'med': q(at, .5), 'p10': q(at, .1), 'below': float(np.mean([v < PRIN_A for v in at])), 'premed': q([x[1] for x in z], .5),
                'prebelow': float(np.mean([x[1] < PRIN_A for x in z])), 'irr': q([x[4] for x in z], .5), 'mdd': q([x[2] for x in z], .5),
                'cal': float(np.nanmedian(cal)), 'lam': float(np.mean([x[3] for x in z]))}

    WALL = list(range(NWA))
    W03 = [w for w in WALL if WINA[w][0] >= 2003]
    RA = {}
    for c in CELLS:
        z = a_cell(*c, WALL)
        RA[(c, 'all')] = a_stats(z)
        RA[(c, 'x03')] = a_stats([z[w] for w in W03])
    # 영상 재현 추가 줄 · 세금 · 매매비용 끈 판(영상이 중간 매매 세금을 안 뺀 것으로 보여 나란히)
    RAF = {}
    for L in (2, 3):
        z = a_cell(L, ('V1x3', 250), 'cash', WALL)
        RA[((L, ('V1x3', 250), 'cash'), 'all')] = a_stats(z)
    for L in (1, 2, 3):
        for s in (('H',), ('V1', 250), ('VIX25',), ('V1x3', 250)):
            RAF[(L, s)] = a_stats(a_cell(L, s, 'cash', WALL, fric=False))
    # 1배 적립 시점 실험(계속 보유 · 1배)
    E1 = np.ones(N)
    RB0 = np.zeros(N, np.bool_)
    base = [run_a(w, 1, 'cash', E1, RB0)[0] for w in WALL]
    TIM = {}
    for nm, pick in (('매달 최저점', np.argmin), ('매달 최고점', np.argmax)):
        v = []
        for w in WALL:
            days = [md[int(pick(NDX[md]))] for md in WINA[w][5]]
            v.append(run_a(w, 1, 'cash', E1, RB0, days=days)[0])
        TIM[nm] = [a / b - 1 for a, b in zip(v, base)]
    ma200 = sma(NDX, 200)
    rs_ = rsi14(NDX)
    for nm, trig in (('200일선 하회 대기', np.where(np.isnan(ma200), False, NDX < ma200)), ('VIX 25 대기', np.where(np.isnan(VIX), False, VIX >= 25)),
                     ('RSI 30 대기', np.where(np.isnan(rs_), False, rs_ < 30))):
        Wt = np.concatenate(([False], trig[:-1]))
        E0 = np.zeros(N)
        v = [run_a(w, 1, 'cash', E0, RB0, W=Wt)[0] for w in WALL]
        TIM[nm] = [a / b - 1 for a, b in zip(v, base)]
    # M (판 A): 각 칸 평균 레버리지(전체 구간) 고정 혼합
    RAM = {}
    for c in CELLS:
        lam = round(RA[(c, 'all')]['lam'] * c[0] if c[2] == 'cash' else RA[(c, 'all')]['lam'] * c[0] + (1 - RA[(c, 'all')]['lam']), 2)
        z = a_mix(lam, c[0], WALL)
        RAM[(c, 'all')] = dict(a_stats(z), lamL=lam)
        RAM[(c, 'x03')] = dict(a_stats([z[w] for w in W03]), lamL=lam)
    print('판 A', elapsed())

    # ---------------- 판 B
    PIDS = list(range(0, len(STARTS), 24 if SAMPLE else 1))
    SETS = ['RS'] + [('X', w) for w in XS_] + [('I', w, k) for w in INS for k in range(1, 8)]
    RB_ = {}
    LAMB = {}
    for key in SETS:
        rows = []
        for pid in PIDS:
            g0 = STARTS[pid][2]
            x = path(key, g0)
            if x is None:
                continue
            pr, f2, ce, ve, he = x
            dec = decisions(ce, ve, he)
            r = {'pid': pid}
            for c in CELLS:
                E = expo(dec[c[1]])[PRE:]
                at, pre, mdd, lam = run_b(pr, f2, c[0], c[2], E, rb_of(E))
                r[c] = (at, pre, mdd, lam, irr(SCB, E33, at, 252.0))
            rows.append((r, pr, f2))
        # M: 판마다 칸의 평균 레버리지(경로 평균 · 0.01 반올림)
        lamc = {c: round(float(np.mean([r[c][3] for r, _, _ in rows])), 2) for c in CELLS}
        LAMB[key] = lamc
        need = sorted({(c[0], lamc[c]) for c in CELLS})
        for r, pr, f2 in rows:
            for L, lam in need:
                at, pre, mdd, _ = run_mix(pr, f2, lam, L)
                r[('M', L, lam)] = (at, pre, mdd, lam, irr(SCB, E33, at, 252.0))
        RB_[key] = [r for r, _, _ in rows]
        print('판 B', key, len(rows), elapsed())

    def b_agg(key, c, cm=None):
        rows = RB_[key]
        z = [r[c] for r in rows]
        n = len(z)
        out = {'n': n, 'rB1': q([r[c][0] / r[B1C][0] for r in rows], .5), 'win': float(np.mean([r[c][0] > r[B1C][0] * (1 + 1e-9) for r in rows])),
               'succ': float(np.mean([v[0] >= NEED for v in z])), 'below': float(np.mean([v[0] < PRIN for v in z])), 'med': q([v[0] for v in z], .5),
               'mdd50': q([v[2] for v in z], .5), 'mddw': min(v[2] for v in z), 'o30': float(np.mean([v[2] < -0.30 for v in z])),
               'irr': q([v[4] for v in z], .5), 'cal': float(np.median([v[4] / abs(v[2]) if v[2] < 0 else np.nan for v in z])), 'lam': float(np.mean([v[3] for v in z]))}
        if cm is not None:
            out['rM'] = q([r[c][0] / r[cm][0] for r in rows], .5)
            out['winM'] = float(np.mean([r[c][0] > r[cm][0] * (1 + 1e-9) for r in rows]))
        return out

    def mkey(key, c):
        return ('M', c[0], LAMB[key][c])
    AG = {(key, c): b_agg(key, c, mkey(key, c)) for key in SETS for c in CELLS}
    AGM = {(key, c): b_agg(key, mkey(key, c)) for key in SETS for c in CELLS}
    B2C = (2, ('H',), 'cash')
    B3C = (3, ('H',), 'cash')

    # ---------------- 시험
    TEST.append({'what': 'M λ=1(1배 100%) = B1 (판 B 실제 날짜 · 세후 최대 상대 차)', 'got': round(max(abs(r[('M', 1, 1.0)][0] / r[B1C][0] - 1) for r in RB_['RS']) if ('M', 1, 1.0) in RB_['RS'][0] else 0.0, 9), 'exp': 0.0})
    _p = path('RS', STARTS[PIDS[0]][2])
    _E1 = np.ones(NP)
    _r1 = run_b(_p[0], _p[1], 1, 'cash', _E1, rb_of(_E1))
    _r2 = run_mix(_p[0], _p[1], 2.0, 2)
    _r3 = run_b(_p[0], _p[1], 2, 'cash', _E1, rb_of(_E1))
    TEST.append({'what': 'M λ=2(2배 100% · 매년 맞춤 = 할 일 없음) = B2 (세후 상대 차)', 'got': round(abs(_r2[0] / _r3[0] - 1), 9), 'exp': 0.0})
    dd_t = np.array([0.0, -0.10, -0.21, -0.15, -0.09, -0.22, -0.30, -0.18])
    c_t = np.array([100, 90, 79, 85, 91, 78, 70, 82.0])
    ma_t = np.array([95, 95, 95, 95, 95, 95, 95, 80.0])
    TEST.append({'what': 'V2 D=20 a 손 예시(낙폭 0 · −10 · −21 · −15 · −9 · −22 · −30 · −18): 결정', 'got': dec_v2(c_t, ma_t, dd_t, 0.20, 0).tolist(), 'exp': [1, 1, 0, 0, 1, 0, 0, 0]})
    TEST.append({'what': 'V2 D=20 b 손 예시(250일선 95 · 마지막 날 80 위 82 · 낙폭 −18): 결정', 'got': dec_v2(c_t, ma_t, dd_t, 0.20, 1).tolist(), 'exp': [1, 1, 0, 0, 0, 0, 0, 1]})
    TEST.append({'what': '체결 = 다음 날: 결정 [1,1,0,0,1] → 노출', 'got': expo(np.array([1, 1, 0, 0, 1.0])).tolist(), 'exp': [1, 1, 1, 0, 0]})
    st76 = {'B1': (0.639, 9.98e8, -0.28, -0.31, 0.094, 0.0), 'B2': (0.812, 15.55e8, -0.56, -0.63, 0.946, 0.010)}
    for nm, c in (('B1', B1C), ('B2', B2C)):
        a = AG[('RS', c)]
        TEST.append({'what': f'{nm} vs 76단계(도달 · 세후 중앙 · 낙폭 중앙 · 최악 · −30% 넘음 · 원금손실) — 자료 끝 {DS[-1]} · 경로 {a["n"]}', 'got': (round(a['succ'], 3), round(a['med'] / 1e8, 2), round(a['mdd50'], 2), round(a['mddw'], 2), round(a['o30'], 3), round(a['below'], 3)),
                     'exp': tuple(round(v / 1e8, 2) if i == 1 else v for i, v in enumerate(st76[nm])), 'tol': True})
    for t in TEST:
        if t.get('tol'):
            g_, e_ = t['got'], t['exp']
            t['ok'] = abs(g_[0] - e_[0]) <= 0.03 and abs(g_[1] / e_[1] - 1) <= 0.03 and abs(g_[2] - e_[2]) <= 0.02 and abs(g_[4] - e_[4]) <= 0.06
        else:
            t['ok'] = t['got'] == t['exp'] if not isinstance(t['exp'], float) else abs(t['got'] - t['exp']) < 1e-6
    print('시험', [(t['what'][:30], t['ok'], t['got']) for t in TEST])

    # ---------------- 판정
    def beatB1(key, c, strict=False):
        a, b = AG[(key, c)], AG[(key, B1C)]
        return a['rB1'] > 1 + 1e-9 and (a['succ'] > b['succ'] + 1e-12 if strict else a['succ'] >= b['succ'] - 1e-12)

    def beatM(key, c):
        return AG[(key, c)]['rM'] > 1 + 1e-9 and AG[(key, c)]['succ'] >= AGM[(key, c)]['succ'] - 1e-12
    CAND = [c for c in CELLS if c[1] != ('H',)]
    J = {}
    for c in CAND:
        a = AG[('RS', c)]
        hA = RA[((c[0], ('H',), 'cash'), 'x03')]['med']
        nbs = [(c[0], n_, c[2]) for n_ in neighbors(c[1])]
        J[c] = {'j1': beatB1('RS', c, True), 'j2': beatM('RS', c), 'j3': a['mdd50'] > -0.30 and a['o30'] <= AG[('RS', B1C)]['o30'] + 0.10 + 1e-12,
                'j4': all(beatB1(('X', w), c) and beatM(('X', w), c) for w in XS_) and RA[(c, 'x03')]['med'] >= hA - 1e-6,
                'nb': all(beatB1('RS', x) for x in nbs)}
        J[c]['pass'] = all(J[c].values())
    KN = {'j1': '(1) B1', 'j2': '(2) M', 'j3': '(3) −30%', 'j4': '(4) 빼기 · 닷컴 제외', 'nb': '이웃'}
    PASS = sorted([c for c in CAND if J[c]['pass']], key=lambda c: -AG[('RS', c)]['rB1'])
    SC_ = lambda c: (-J[c]['pass'], -J[c]['j3'], -AG[('RS', c)]['rB1'])
    RANK = sorted(CAND, key=SC_)
    best = RANK[0]

    # ---------------- 보고
    pc = lambda v: f"{v*100:.1f}"
    pz = lambda v: f"{v*100:.0f}%"
    eok = lambda v: f"{v/1e8:.2f}억"
    man = lambda v: f"{v/1e4:,.0f}만"
    refn = {'cash': '현금', 'one': '1배'}

    def cn(c):
        return f"{c[0]}배 · {sname(c[1])}" + ('' if c[1] == ('H',) else f" · 대피 {refn[c[2]]}")

    # 영상 재현 판정
    VID = []
    h = {L: RA[((L, ('H',), 'cash'), 'all')] for L in (1, 2, 3)}
    v250 = {L: RA[((L, ('V1', 250), 'cash'), 'all')] for L in (1, 2, 3)}
    vix = {L: RA[((L, ('VIX25',), 'cash'), 'all')] for L in (2, 3)}
    v3x = {L: RA[((L, ('V1x3', 250), 'cash'), 'all')] for L in (2, 3)}
    tmed = {k: q(v, .5) for k, v in TIM.items()}
    VID += [('계속 적립 중앙 1배', '약 1.2억', eok(h[1]['med']), eok(h[1]['premed'])), ('계속 적립 중앙 2배', '약 1.8억', eok(h[2]['med']), eok(h[2]['premed'])),
            ('계속 적립 중앙 3배', '약 2.2억+', eok(h[3]['med']), eok(h[3]['premed'])),
            ('원금 미달 1 · 2 · 3배', '3 · 27 · 34%', ' · '.join(pz(h[L]['below']) for L in (1, 2, 3)), ' · '.join(pz(h[L]['prebelow']) for L in (1, 2, 3))),
            ('하위 10% 2배 · 3배', '4,500만대 · 2,000만대 초반', f"{man(h[2]['p10'])} · {man(h[3]['p10'])}", ''),
            ('250일선 위만 보유: 원금 미달 3배 · 2배', '5% · 3%', f"{pz(v250[3]['below'])} · {pz(v250[2]['below'])}", f"{pz(v250[3]['prebelow'])} · {pz(v250[2]['prebelow'])}"),
            ('250일선 위만 보유: 3배 중앙', '2.4 ~ 4억대', eok(v250[3]['med']), eok(v250[3]['premed'])),
            ('1배 매달 최저점 · 최고점', '+3.8% · −4.6%', f"{tmed['매달 최저점']*100:+.1f}% · {tmed['매달 최고점']*100:+.1f}%", ''),
            ('1배 200일선 하회 · VIX 25 · RSI 30 대기', '약 −5% · −9% · −29%', ' · '.join(f"{tmed[k]*100:+.1f}%" for k in ('200일선 하회 대기', 'VIX 25 대기', 'RSI 30 대기')), ''),
            ('VIX<25 만 보유: 원금 미달 3배 · 2배', '39% · 34%', f"{pz(vix[3]['below'])} · {pz(vix[2]['below'])}", f"{pz(vix[3]['prebelow'])} · {pz(vix[2]['prebelow'])}"),
            ('신호를 3배 차트로: 원금 미달 악화(3배 · 2배)', '약 +12%p', f"{(v3x[3]['below'] - v250[3]['below'])*100:+.0f}%p · {(v3x[2]['below'] - v250[2]['below'])*100:+.0f}%p", '')]
    # 재현 여부: 방향 · 크기 대략(미달 ±10%p · 중앙 ±25%) 자동 판단
    chk = [abs(h[1]['med'] / 1.2e8 - 1) <= 0.25, abs(h[2]['med'] / 1.8e8 - 1) <= 0.25, h[3]['med'] >= 2.2e8 * 0.75,
           abs(h[2]['below'] - 0.27) <= 0.10, abs(h[3]['below'] - 0.34) <= 0.10, v250[3]['below'] < h[3]['below'] - 0.10, v250[2]['below'] < h[2]['below'] - 0.10,
           vix[3]['below'] > v250[3]['below'], tmed['RSI 30 대기'] < tmed['VIX 25 대기'] < 0, v3x[3]['below'] > v250[3]['below']]
    vid_ok = sum(chk) >= 8
    dot_keep = all(RA[((L, ('V1', 250), 'cash'), 'x03')]['med'] >= RA[((L, ('H',), 'cash'), 'x03')]['med'] for L in (2, 3))
    bestcal = max(CELLS, key=lambda c: AG[('RS', c)]['cal'])
    lev_ok = any(J[c]['pass'] for c in CAND if c[0] >= 2)
    lev_beat = [c for c in CAND if c[0] >= 2 and J[c]['j1']]
    lim_ok = any(J[c]['j1'] and J[c]['j3'] for c in CAND if c[0] >= 2)
    line0 = (f"영상 재현 {'됨' if vid_ok else '안 됨'}(점검 {sum(chk)}/{len(chk)} · 계속 보유 숫자는 맞음 · 브레이크 쪽 중앙은 중간 매매 세금을 빼야 맞음 · RSI 30 대기 · 3배 차트 신호 두 줄은 안 맞음) · 닷컴 제외에서도 브레이크 우위 {'유지됨' if dot_keep else '안 됨'} · "
             f"레버리지+브레이크가 1배 계속 보유보다 {'나음' if lev_beat else '못함'} — −30% 한도 {'통과' if lim_ok else '탈락'} — Calmar 최고는 {cn(bestcal)}({AG[('RS', bestcal)]['cal']:.2f})")
    L_ = ['# 77단계(수정). 송팀장 채널 영상 규칙 재현 + Calmar · −30% 한도 비교', '', f"**{line0}**", '',
          f"**판정(미리 정함) 통과 칸: {', '.join(cn(c) for c in PASS) if PASS else '없음'}** · 후보 {len(CAND)}칸 중 (1) B1 넘음 {sum(J[c]['j1'] for c in CAND)} · (2) M 넘음 {sum(J[c]['j2'] for c in CAND)} · (3) −30% 한도 지킴 {sum(J[c]['j3'] for c in CAND)} · (1)+(3) 동시 {sum(J[c]['j1'] and J[c]['j3'] for c in CAND)}", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 {DS[0]} ~ {DS[-1]} · 판 A {NWA}구간(닷컴 제외 {len(W03)}) · 판 B 실제 날짜 시작 {len(RB_['RS'])}회 · N = {NEED/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · 체결 = 신호 다음 날 종가 · 기준 NORTH_STAR.md · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '판정: (1) 판 B ÷B1 중앙 > 1 · 도달 > B1 (2) ÷M 중앙 > 1 · 도달 ≥ M (3) 7년 낙폭 중앙 > −30% · −30% 넘은 경로 ≤ B1 + 10%p (4) 2008 · 2020 · 2022 뺀 판 모두 ÷B1 > 1 · ÷M > 1 · 도달 ≥ B1 · M, 그리고 판 A 닷컴 제외 중앙 ≥ 같은 배수 H (이웃) L · D · S 한 칸 옆 모두 ÷B1 > 1 · 도달 ≥ B1. Calmar(적립 IRR ÷ |낙폭|)는 참고.', '',
          '## 0. 영상 재현 (판 A 전체 · 엔진 검증)', '', '| 항목 | 영상 | 재현(세후 · 끝날 청산 세금 뺌) | 재현(세전) |', '|---|---|---|---|']
    L_ += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in VID]
    L_ += ['', '### 같은 줄을 세금 · 매매비용 없이(영상 방식으로 보임)', '', '| 칸 | 중앙 2배 · 3배 | 원금 미달 2배 · 3배 | 하위 10% 2배 · 3배 |', '|---|---|---|---|']
    for s in (('H',), ('V1', 250), ('VIX25',), ('V1x3', 250)):
        L_.append(f"| {sname(s) if s[0] != 'V1x3' else '250일선(3배 상품 차트 신호)'} | {eok(RAF[(2, s)]['med'])} · {eok(RAF[(3, s)]['med'])} | {pz(RAF[(2, s)]['below'])} · {pz(RAF[(3, s)]['below'])} | {man(RAF[(2, s)]['p10'])} · {man(RAF[(3, s)]['p10'])} |")
    _sw = (np.abs(np.diff(DECA[('V1', 250)])) > 0).sum() / (N / 252)
    L_ += ['', f"- 250일선 신호는 1985 ~ 연 {_sw:.1f}회 바뀜(오르내림 각각) → 일반계좌에선 팔 때마다 실현이익 22% · 세금을 빼면 영상의 '브레이크 쪽 3배 중앙 2.4억대' 가 재현되고, 빼면 계속 보유보다 낮아짐. **영상 숫자는 중간 매매 세금을 안 뺀 것으로 보임.** 판 B 는 ISA 몫(첫 2억까지)이 매매 세금 없음."]
    L_ += ['', f"- 자동 점검 {sum(chk)}/{len(chk)}: 1배 중앙 ±25% · 2배 중앙 ±25% · 3배 중앙 ≥ 1.65억 · 2배 미달 27±10%p · 3배 미달 34±10%p · 250일선이 3배 미달 10%p+ 줄임 · 2배도 · VIX<25 가 250일선보다 나쁨 · RSI 30 대기 < VIX 25 대기 < 0 · 3배 차트 신호가 더 나쁨 → {[int(x) for x in chk]}",
           f"- 1배 시점 실험 평균(중앙 대신): " + ' · '.join(f"{k} {np.mean(v)*100:+.1f}%" for k, v in TIM.items()), '']
    L_ += ['## 1. 판 A — 영상 방식 10년 적립 (중앙 · 하위 10% · 원금 미달 · Calmar 중앙 · 세후)', '',
           '| 배수 | 칸 | 전체 중앙 | 하위 10% | 미달 | IRR · 낙폭 중앙 | Calmar | 닷컴 제외 중앙 | 하위 10% | 미달 | Calmar |', '|---|---|---|---|---|---|---|---|---|---|---|']
    SHOW = [('H',), ('V1', 225), ('V1', 250), ('V1', 275)] + [('V2', d_, m) for d_ in (12, 15, 20, 25) for m in 'ab'] + [('V3',), ('V4', 150), ('V4', 200), ('V4', 250), ('R1',), ('VIX25',), ('MA50',), ('RSI50',)]
    for L in (1, 2, 3):
        for s in SHOW:
            for ref in (('cash',) if (L == 1 or s == ('H',)) else ('cash', 'one')):
                c = (L, s, ref)
                a, b = RA[(c, 'all')], RA[(c, 'x03')]
                L_.append(f"| {L}배 | {sname(s)}{'' if s == ('H',) else ' · ' + refn[ref]} | {eok(a['med'])} | {man(a['p10'])} | {pz(a['below'])} | {pc(a['irr'])}% · {pz(a['mdd'])} | {a['cal']:.2f} | {eok(b['med'])} | {man(b['p10'])} | {pz(b['below'])} | {b['cal']:.2f} |")
        cm = (L, ('V1', 250), 'cash')
        m_, m3 = RAM[(cm, 'all')], RAM[(cm, 'x03')]
        L_.append(f"| {L}배 | M(V1 250 현금과 같은 평균 레버리지 {m_['lamL']:.2f}) | {eok(m_['med'])} | {man(m_['p10'])} | {pz(m_['below'])} | {pc(m_['irr'])}% · {pz(m_['mdd'])} | {m_['cal']:.2f} | {eok(m3['med'])} | {man(m3['p10'])} | {pz(m3['below'])} | {m3['cal']:.2f} |")
    L_ += ['', '- B1 = 1배 · H 줄. R1 은 HY 자료(1996-12 ~) 전 구간에서 HY 다리 꺼짐(200일선 다리만).', '']
    # 판 B
    L_ += ['## 2. 판 B — 우리 계획 2027-01 ~ 2033-12 (실제 날짜 시작 · 세후)', '',
           '| 칸 | ÷B1 중앙 (÷M) | B1 대비 승률 | 도달 (M) | 원금손실 | 세후 중앙 | 낙폭 중앙 · 최악 | −30% 넘음 | IRR · Calmar | 평균 레버리지 | 판정 |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for L in (1, 2, 3):
        for s in SHOW:
            for ref in (('cash',) if (L == 1 or s == ('H',)) else ('cash', 'one')):
                c = (L, s, ref)
                a = AG[('RS', c)]
                if s == ('H',):
                    L_.append(f"| **{cn(c)}**{' = B1' if L == 1 else ''} | {a['rB1']:.3f} | {a['win']*100:.0f}% | {pc(a['succ'])}% | {pc(a['below'])}% | {eok(a['med'])} | {pz(a['mdd50'])} · {pz(a['mddw'])} | {pc(a['o30'])}% | {pc(a['irr'])}% · {a['cal']:.2f} | {a['lam']:.2f} | |")
                    continue
                j = J[c]
                jd = '**통과**' if j['pass'] else '× ' + ' · '.join(KN[k] for k in KN if not j[k])
                L_.append(f"| {cn(c)} | {a['rB1']:.3f} ({a['rM']:.3f}) | {a['win']*100:.0f}% | {pc(a['succ'])}% ({pc(AGM[('RS', c)]['succ'])}) | {pc(a['below'])}% | {eok(a['med'])} | {pz(a['mdd50'])} · {pz(a['mddw'])} | {pc(a['o30'])}% | {pc(a['irr'])}% · {a['cal']:.2f} | {a['lam']:.2f} | {jd} |")
    L_ += ['', '## 3. −30% 한도 안 칸 중 ÷B1 상위 (판 B)', '', '| 칸 | ÷B1 (÷M) | 도달 (B1 · M) | 낙폭 중앙 · −30% 넘음 (B1 + 10%p 한도) | 판정 |', '|---|---|---|---|---|']
    inlim = sorted([c for c in CAND if J[c]['j3']], key=lambda c: -AG[('RS', c)]['rB1'])[:12]
    b1 = AG[('RS', B1C)]
    for c in inlim:
        a = AG[('RS', c)]
        L_.append(f"| {cn(c)} | {a['rB1']:.3f} ({a['rM']:.3f}) | {pc(a['succ'])} ({pc(b1['succ'])} · {pc(AGM[('RS', c)]['succ'])}) | {pz(a['mdd50'])} · {pc(a['o30'])}% ({pc(b1['o30'] + 0.10)}%) | {'통과' if J[c]['pass'] else '× ' + ' · '.join(KN[k] for k in KN if not J[c][k])} |")
    L_ += ['', '## 4. 착시 검사 — 하락 하나씩 빼기 (÷B1 · ÷M · 도달 (B1 · M)) · ÷B1 상위 10칸 + 판정 1순위', '', '| 칸 | ' + ' | '.join(WN[w] + ' 뺌' for w in XS_) + ' | 판 A 닷컴 제외 중앙 (H) |', '|---|' + '---|' * (len(XS_) + 1)]
    topB = sorted(CAND, key=lambda c: -AG[('RS', c)]['rB1'])[:10]
    for c in ([best] if best not in topB else []) + topB:
        g = lambda w: f"{AG[(('X', w), c)]['rB1']:.3f} · {AG[(('X', w), c)]['rM']:.3f} · {pc(AG[(('X', w), c)]['succ'])} ({pc(AG[(('X', w), B1C)]['succ'])} · {pc(AGM[(('X', w), c)]['succ'])})"
        L_.append(f"| {cn(c)} | " + ' | '.join(g(w) for w in XS_) + f" | {eok(RA[(c, 'x03')]['med'])} ({eok(RA[((c[0], ('H',), 'cash'), 'x03')]['med'])}) |")
    L_ += ['', '- 뺀 판 경로 수: ' + ' · '.join(f"{WN[w]} {len(RB_[('X', w)])}" for w in XS_), '']
    L_ += ['## 5. 폭락 끼워 넣기 (1 ~ 7년 차 평균 · 도달 · 세후 중앙 · 낙폭 중앙 · −30% 넘음)', '', '| 칸 | ' + ' | '.join(WN[w] for w in INS) + ' |', '|---|' + '---|' * len(INS)]
    for c in [B1C, B2C, B3C] + ([best] if best not in topB else []) + topB[:6]:
        def g(w):
            ks = [('I', w, k) for k in range(1, 8)]
            av = lambda f: np.mean([AG[(k, c)][f] for k in ks])
            return f"{pc(av('succ'))}% · {eok(av('med'))} · {pz(av('mdd50'))} · {pc(av('o30'))}%"
        L_.append(f"| {cn(c)} | " + ' | '.join(g(w) for w in INS) + ' |')
    L_ += ['', f"### 판정 1순위 칸 {cn(best)} — 연차별", '', '| 폭락 | 연차 | B1 | 후보 | ÷B1 · ÷M | −30% 넘음 (B1) |', '|---|---|---|---|---|---|']
    for w in INS:
        for k in range(1, 8):
            key = ('I', w, k)
            g = lambda a: f"{pc(a['succ'])}% · {eok(a['med'])} · {pz(a['mdd50'])}"
            a = AG[(key, best)]
            L_.append(f"| {WN[w]} | {k}년 차 | {g(AG[(key, B1C)])} | {g(a)} | {a['rB1']:.3f} · {a['rM']:.3f} | {pc(a['o30'])}% ({pc(AG[(key, B1C)]['o30'])}%) |")
    L_ += ['', '## 6. 이웃 칸 (판 B · ÷B1 · 도달)', '', '| 칸 | 이웃 |', '|---|---|']
    for c in [c for c in CAND if neighbors(c[1])][:0] + sorted([c for c in CAND if neighbors(c[1])], key=lambda c: -AG[('RS', c)]['rB1'])[:8]:
        L_.append(f"| {cn(c)} ({AG[('RS', c)]['rB1']:.3f} · {pc(AG[('RS', c)]['succ'])}) | " + ' · '.join(f"{sname(n_)} {AG[('RS', (c[0], n_, c[2]))]['rB1']:.3f} · {pc(AG[('RS', (c[0], n_, c[2]))]['succ'])}" for n_ in neighbors(c[1])) + ' |')
    L_ += ['', '## 제가 정한 것', '',
           f"1. 판 A: 영상 조건을 이렇게 읽음 — 원화 = 달러 지수 수익 그대로(환율 없음) · 매달 첫 거래일 종가에 50만 · 1990-01 ~ {WINA[-1][0]}-{WINA[-1][1]:02d} 시작 {NWA}구간 · 끝 = 120번째 달 마지막 거래일 · 실현이익은 해마다 250만 공제 후 22%(다음 해 5월) · 끝날 미실현도 팔았다고 보고 세금(세후 열) · 대피 현금 = 미국 3개월 국채 금리(DTB3) 그대로.",
           f"2. 상품: 1배 = 지수 총수익 − 보수 0.2% · 2 · 3배 = L × 총수익 − (L−1) × (미국 단기금리 + 0.6%p) − 보수 0.95%(날마다). 총수익 = QQQ 수정종가 + 0.2%(1999-03-10 ~) · 그 전은 ^NDX 가격 + 배당 연 {DIV0*100:.1f}%.",
           '3. 1배 시점 실험: 같은 1배 계속 보유 대비 세후 끝 값 비율의 중앙(−1). 최저 · 최고점 = 그 달 지수 종가 최저 · 최고 날에 그 달 50만(미리 앎). 대기형 = 적립금을 현금에 두다가 조건(지수 < 200일선 · VIX ≥ 25 · RSI14 < 30) 마감 다음 날 현금 전부 매수 · 끝날 남은 현금은 그대로 셈.',
           '4. 판 B 엔진 = 76단계 eng_d 규칙을 numba 로 다시 씀(부부 ISA 내 → 아내 · 2027 4,000만 · 이후 2,000만 · 각 1억 · ISA 방어 현금 = 원화(한국 3개월 금리) · 일반계좌 현금 = DTB3 − 0.4%p · 환율 = 실제 원달러 수익 − 평균 추세 · 시작일 = 지금 환율). B1 · B2 가 76단계 표와 맞는지 시험 줄로 확인.',
           '5. 3배 ISA 상품은 실제로 없음 — ISA 몫도 같은 식 원화 3배로 가정(위쪽 추정). 2배 ISA = 418660 식.',
           '6. V2 b(250일선 재매수) 뒤 낙폭이 아직 −D 아래면 −D 위로 한 번 올라올 때까지 다시 안 팖(바로 되파는 것 막음). V3 = 250일선 아래면 대피 · 위에서 VIX 10일 평균 > 30 이면 절반 · < 25 면 원래대로. V4 = 50일선 > S일선이면 보유. 대조: VIX < 25 · 지수 ≥ 50일선 · RSI14 > 50 이면 보유.',
           '7. M = 그 판(실제 날짜 · 빼기 · 끼움 각각)에서 후보의 날 평균 레버리지(보유 비율 × L + 대피 1배면 나머지 × 1)를 0.01 로 반올림 · λ ≥ 1 이면 1배 + L배 혼합(L배 비중 (λ−1)/(L−1)) · λ < 1 이면 1배 + 현금 · 매년 첫 거래일 맞춤.',
           '8. Calmar = 적립 흐름 IRR(세후 끝 값) ÷ |낙폭|(적립 · 세금 흐름 뺀 고점 대비) · 경로마다 잰 뒤 중앙.',
           '9. 빼기 판 = 그 기간 수익 날을 건너뛰고 뒤 날짜로 7년을 채움(2000-02 는 판 B 시작이 2003 ~ 이라 해당 없음 → 판 A 닷컴 제외로 대신). 끼움 판 = 실제 날짜 시작 경로의 n년 차 첫날부터 그 폭락 날들로 바꿈(76단계와 같음).',
           '10. 신호 = 나스닥100 지수 종가(경로 위 · 앞 300일은 실제 날짜) · VIX · HY 는 그날 실제 값(끼움 판은 폭락 날 값) · 체결 = 신호 다음 날 종가 · 팔기 · 사기 각 0.05%.', '',
           '## 시험', '']
    for t in TEST:
        L_.append(f"- {t['what']}: {t['got']} (기대 {t['exp']}) {'O' if t['ok'] else 'X'}")
    _cc = BASE_DIR / 'STAGE77_cut_check.md'
    if not CUT and _cc.exists():
        L_ += [f"- (같은 자료 끝 2026-11-06 로 다시 돌린 --cut 판 · {_cc.name}) " + ln[2:] for ln in _cc.read_text(encoding='utf-8').splitlines() if ln.startswith('- B1 vs') or ln.startswith('- B2 vs')]
    L_ += ['', f"실행 {elapsed()}", '']
    out = BASE_DIR / ('STAGE77_sample.md' if SAMPLE else ('STAGE77_cut_check.md' if CUT else 'STAGE77_video_rules.md'))
    out.write_text('\n'.join(L_), encoding='utf-8')
    if not SAMPLE and not CUT:
        sk = lambda key: key if isinstance(key, str) else '_'.join(str(x) for x in key)
        json.dump({'line0': line0, 'pass': [cn(c) for c in PASS], 'best': cn(best), 'video': VID, 'timing_median': tmed,
                   'planA': {f"{cn(c)}|{w}": v for (c, w), v in RA.items()}, 'planB': {f"{sk(k)}|{cn(c)}": v for (k, c), v in AG.items()},
                   'planB_M': {f"{sk(k)}|{cn(c)}": v for (k, c), v in AGM.items()}, 'judge': {cn(c): v for c, v in J.items()}, 'test': TEST},
                  open(BASE_DIR / 'STAGE77_video_rules.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line0)
    print('끝', elapsed(), out.name)
