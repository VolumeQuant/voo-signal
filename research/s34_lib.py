# -*- coding: utf-8 -*-
"""34단계 공용 — 벌(sleeve) = 현행 룰 구조 그대로, 숫자 7개(S · win · margin · lag · ne · B · nx)만 다른 신호기. 앙상블 = 벌 계좌 합(리밸런싱 없음).
HY d=1(31단계 실전) · 다음 거래일 종가 체결 · 신호 지수 ^NDX/^GSPC · MA 기간 200 고정."""
from s24_lib import *

CUR7 = dict(S=15, win=126, margin=1.0, lag=20, ne=5, B=15, nx=20)
DAYS = ('S', 'win', 'lag', 'ne', 'B', 'nx')
HYLAG = 1


def scale(p, k):
    """7개 숫자 k 배. 일수는 파이썬 round(반올림 · .5 는 짝수 쪽 — 0-3 예시 10.5→10 · 3.5→4 와 일치), 최소 2. 임계는 k 배(소수 둘째 자리)."""
    q_ = {}
    for key, v in p.items():
        q_[key] = v if key == 'P' else (max(2, int(round(v * k))) if key in DAYS else round(v * k, 4))
    return q_


def key7(p):
    return tuple(p[k] for k in ('S', 'win', 'margin', 'lag', 'ne', 'B', 'nx')) + (p.get('P', 200),)


# ---------------------------------------------------------------- 실제 자료: 지수 · HY 달력 → 자산 달력 색인
class Cal:
    def __init__(self, sym):
        r = R[sym]
        self.sym, self.ds, self.adj, self.idx_c = sym, r.ds, r.adj, r.idx_c
        self.ii = [bisect_right(r.idx_d, d) - 1 for d in r.ds]          # 그날 이하 마지막 지수일
        self.hi = [bisect_right(hd, d) - 1 for d in r.ds]               # 그날 이하 마지막 HY 관측(지연은 상태에서 처리)
        self._ma, self._hy, self._exp, self._eq = {}, {}, {}, {}

    def ma(self, S, B, P=200):
        k = (S, B, P)
        if k not in self._ma:
            self._ma[k] = ma_states_arr(self.idx_c, P, S, B)
        return self._ma[k]

    def hy(self, win, margin, lag, ne, nx):
        k = (win, margin, lag, ne, nx)
        if k not in self._hy:
            st = hy_states_arr(hv, win, margin, ne, nx, lag)
            self._hy[k] = ([False] * HYLAG + st[:-HYLAG]) if HYLAG else st
        return self._hy[k]

    def exp(self, p):
        k = key7(p)
        if k not in self._exp:
            m = self.ma(p['S'], p['B'], p.get('P', 200))
            h = self.hy(p['win'], p['margin'], p['lag'], p['ne'], p['nx'])
            self._exp[k] = [0.0 if ((ii >= 0 and m[ii]) or (hi >= 0 and h[hi])) else 1.0 for ii, hi in zip(self.ii, self.hi)]
        return self._exp[k]

    def eq(self, p, cost=0.0):
        k = (key7(p), cost)
        if k not in self._eq:
            self._eq[k] = simulate(self.ds, self.adj, self.exp(p), cost)[0]
        return self._eq[k]


CAL = {}


def cal(sym):
    if sym not in CAL:
        CAL[sym] = Cal(sym)
    return CAL[sym]


def ens_eq(curves, i0=0):
    """벌 곡선들을 i0 시점에 1/N 씩 나눠 시작한 합산 계좌(리밸런싱 없음) — 값은 i0 기준 1."""
    n = len(curves)
    return [sum(c[i] / c[i0] for c in curves) / n for i in range(i0, len(curves[0]))]


def sleeves(center, ks):
    return [scale(center, k) for k in ks]


def win_metrics(ds, eq, a, b, floor=0.01):
    """[a, b) 구간 지표. MDD 절댓값이 floor 보다 작으면 Calmar 분모를 floor 로(현금만 든 구간의 무한대 방지)."""
    i0 = bisect_left(ds, a)
    i1 = bisect_left(ds, b)
    m = metrics(ds[i0:i1], [v / eq[i0] for v in eq[i0:i1]])
    m['calmar_f'] = m['cagr'] / max(abs(m['mdd']), floor)
    return m, i0, i1


from bisect import bisect_left  # noqa: E402


# ---------------------------------------------------------------- 22단계 C 경로 (QQQ) — 벌 신호를 경로 위에서
def path_sleeve_eq(adj, close, hy, p):
    m = ma_states_arr(close, p.get('P', 200), p['S'], p['B'])
    h = hy_states_arr(hy, p['win'], p['margin'], p['ne'], p['nx'], p['lag'])
    if HYLAG:
        h = [False] * HYLAG + h[:-HYLAG]
    exp = [0.0 if (a or b) else 1.0 for a, b in zip(m, h)]
    return simulate(BDATES[:len(adj)], adj, exp)[0], exp
