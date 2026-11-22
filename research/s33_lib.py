# -*- coding: utf-8 -*-
"""33단계 공용 — 현행 룰(숫자 7개 그대로) 위에 얹는 분할 변형. 노출 0~1 실수, 움직인 몫에만 비용(s24 simulate).
A 분할 복귀 · B 분할 이탈 · C = A × B · D HY 126일 최저를 '직전 재매수일 이후' 로. HY d=1 · 다음 거래일 종가 체결."""
from s34_lib import *
from s34_lib import bisect_left


def streak(arr):
    out, r = [], 0
    for x in arr:
        r = r + 1 if x else 0
        out.append(r)
    return out


# ---------------------------------------------------------------- 신호 배열 (자산 거래일 정렬)
class Sig:
    """R = 현행 룰 노출(0/1) · ma_d / hy_d = 상태 · above_st = 200일선 아래 아님 연속일 · below_st = 아래 연속일 · hyf_st = HY 경보 조건 거짓 연속 관측 수(d=1)."""

    def __init__(self, ma_d, hy_d, above_st, below_st, hyf_st, p):
        self.ma_d, self.hy_d, self.above_st, self.below_st, self.hyf_st, self.p = ma_d, hy_d, above_st, below_st, hyf_st, p
        self.R = [0.0 if (a or b) else 1.0 for a, b in zip(ma_d, hy_d)]


_SIG = {}


def sig_real(sym, p=None):
    p = p or CUR7
    key = (sym, key7(p))
    if key in _SIG:
        return _SIG[key]
    c = cal(sym)
    P = p.get('P', 200)
    ma_line = rolling_mean(c.idx_c, P)
    below = [(x < m) if m is not None else False for x, m in zip(c.idx_c, ma_line)]
    notb = [(not b) if m is not None else False for b, m in zip(below, ma_line)]
    b_st, a_st = streak(below), streak(notb)
    ma_s = c.ma(p['S'], p['B'], P)
    raw = hy_raw_arr(hv, p['win'], p['margin'], p['lag'])
    rawS = ([False] * HYLAG + raw[:-HYLAG]) if HYLAG else raw
    f_st = streak([not x for x in rawS])
    hy_s = c.hy(p['win'], p['margin'], p['lag'], p['ne'], p['nx'])
    g = lambda arr, ix, dflt: [arr[i] if i >= 0 else dflt for i in ix]
    s = Sig(g(ma_s, c.ii, False), g(hy_s, c.hi, False), g(a_st, c.ii, 0), g(b_st, c.ii, 0), g(f_st, c.hi, 0), p)
    _SIG[key] = s
    return s


def sig_path(close, hy, p=None):
    p = p or CUR7
    P = p.get('P', 200)
    ma_line = rolling_mean(close, P)
    below = [(x < m) if m is not None else False for x, m in zip(close, ma_line)]
    notb = [(not b) if m is not None else False for b, m in zip(below, ma_line)]
    ma_s = ma_states_arr(close, P, p['S'], p['B'])
    raw = hy_raw_arr(hy, p['win'], p['margin'], p['lag'])
    rawS = ([False] * HYLAG + raw[:-HYLAG]) if HYLAG else raw
    st = hy_states_arr(hy, p['win'], p['margin'], p['ne'], p['nx'], p['lag'])
    hy_s = ([False] * HYLAG + st[:-HYLAG]) if HYLAG else st
    return Sig(ma_s, hy_s, streak(notb), streak(below), streak([not x for x in rawS]), p)


# ---------------------------------------------------------------- 변형
def exp_A(s, pp):
    """방어 중(R=0) 이번 방어에서 켜졌던 다리가 다시 충족(MA: 아래 아님 B일 연속 · HY: 경보 조건 거짓 nx 관측 연속)되면 pp. 1일이라도 깨지면 연속일이 0 이 되어 자동으로 0%."""
    out, in_def, ma_seen, hy_seen = [], False, False, False
    B, nx = s.p['B'], s.p['nx']
    for r, m, h, a, f in zip(s.R, s.ma_d, s.hy_d, s.above_st, s.hyf_st):
        if r == 1.0:
            in_def = False
            out.append(1.0)
            continue
        if not in_def:
            in_def, ma_seen, hy_seen = True, False, False
        ma_seen |= m
        hy_seen |= h
        flag = (ma_seen and not m and a >= B) or (hy_seen and not h and f >= nx)
        out.append(pp if flag else 0.0)
    return out


def exp_B(s, n, q):
    """보유 중(R=1) 200일선 아래 n일 연속이면 1−q, 아래 연속이 끊기면(위로 1일) 다시 1. 15일(또는 HY 경보)이면 R=0 → 0."""
    return [0.0 if r == 0.0 else ((1.0 - q) if b >= n else 1.0) for r, b in zip(s.R, s.below_st)]


def exp_C(s, pp, n, q):
    a = exp_A(s, pp)
    b = exp_B(s, n, q)
    return [b[i] if s.R[i] == 1.0 else a[i] for i in range(len(a))]


def exp_D(ma_d, vals, avail, obs_from_day, p, enable=True, min_obs=20):
    """HY 126일 최저를 '직전 재매수일(룰 0→1 체결일) 이후 관측' 으로만. 재매수 뒤 관측이 min_obs 미만이면 현행 창. 순차 계산(상태가 재매수일에 되먹임).
    avail[i] = 거래일 i 판정에 쓸 수 있는 마지막 관측 색인(d=1 반영). obs_from_day(j) = 거래일 j 이후 첫 관측 색인."""
    win, margin, lag, ne, nx = p['win'], p['margin'], p['lag'], p['ne'], p['nx']
    tr_std = rmin(vals, win)
    out, k_done, state, sd, sb, reb, runmin, prev = [], -1, False, 0, 0, None, None, None
    for i in range(len(ma_d)):
        while k_done < avail[i]:
            k = k_done + 1
            v = vals[k]
            if reb is not None and k >= reb:
                runmin = v if runmin is None else min(runmin, v)
            if tr_std[k] is None or k < lag:
                raw = False
            else:
                tr = tr_std[k]
                if enable and reb is not None and k >= reb and (k - reb + 1) >= min_obs and reb > k - win + 1:
                    tr = runmin
                raw = (v - tr) >= margin and v > vals[k - lag]
            sd = sd + 1 if raw else 0
            sb = 0 if raw else sb + 1
            if not state and sd >= ne:
                state = True
            elif state and sb >= nx:
                state = False
            k_done = k
        r = 0.0 if (ma_d[i] or state) else 1.0
        if prev == 0.0 and r == 1.0:
            reb, runmin = obs_from_day(i + 1), None
        out.append(r)
        prev = r
    return out


def exp_D_real(sym, p=None, enable=True):
    p = p or CUR7
    c = cal(sym)
    s = sig_real(sym, p)
    avail = [h - HYLAG for h in c.hi]
    ds = c.ds
    f = lambda j: bisect_left(hd, ds[j]) if j < len(ds) else len(hd)
    return exp_D(s.ma_d, hv, avail, f, p, enable)


def exp_D_path(close, hy, p=None):
    p = p or CUR7
    ma_d = ma_states_arr(close, p.get('P', 200), p['S'], p['B'])
    return exp_D(ma_d, hy, [i - HYLAG for i in range(len(close))], lambda j: j, p)


# ---------------------------------------------------------------- 세후: 노출 → 층(벌) 분해 · 가중 적립
def layers(held):
    lv = sorted({round(e, 6) for e in held if e > 1e-9})
    out, prev = [], 0.0
    for l in lv:
        out.append((l - prev, [1 if e >= l - 1e-9 else 0 for e in held]))
        prev = l
    return out
