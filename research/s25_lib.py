# -*- coding: utf-8 -*-
"""25 · 26단계 공용 — QQQ(신호 ^NDX) 한 자산 · 구간 3종 · 공포 지표(RSI14 · VIX · HY · F&G) · 배수 포지션 엔진 · 적립(월 300만 + 2월 말 3,300만) 롤링 · 22단계 C 경로(+VIX).
현행 룰 신호는 s24_lib(=mahy_lib) 그대로. 체결 = 신호 다음 거래일 종가."""
from s24_lib import *
from s24_lib import _read_csv

SYM = 'QQQ'
RQ = R[SYM]
DS, ADJ, CLOSE, HYV = RQ.ds, RQ.adj, RQ.close, RQ.hy
N_ALL = len(DS)
PERIODS = [('1999-04~', D(1999, 4, 1)), ('2006-06~', D(2006, 6, 21)), ('2011-09~', D(2011, 9, 1))]
PKEYS = [p for p, _ in PERIODS]
MONTHLY, FEB = 300e4, 3300e4
MONTH = 21


def pidx(start):
    return next(i for i, d in enumerate(DS) if d >= start)


# ---------------------------------------------------------------- 지표
def rsi_wilder(c, n=14):
    """Wilder RSI. 첫 n개 변화는 단순평균으로 초기화, 이후 (prev*(n-1)+x)/n."""
    out = [None] * len(c)
    ag = al = 0.0
    for i in range(1, len(c)):
        ch = c[i] - c[i - 1]
        g, l = (ch, 0.0) if ch > 0 else (0.0, -ch)
        if i <= n:
            ag += g / n
            al += l / n
        else:
            ag = (ag * (n - 1) + g) / n
            al = (al * (n - 1) + l) / n
        if i >= n:
            out[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1 + ag / al)
    return out


def run_max_prev(c):
    """i 일 '이전'(< i) 최고 종가."""
    out, m = [], None
    for v in c:
        out.append(m)
        if v is not None and (m is None or v > m):
            m = v
    return out


_rsi_idx = rsi_wilder(RQ.idx_c)
RSI = ffill_lookup(dict(zip(RQ.idx_d, _rsi_idx)), DS, None)
ATH_PREV = ffill_lookup(dict(zip(RQ.idx_d, run_max_prev(RQ.idx_c))), DS, None)     # 전 역사(1985~) 기준, 그날 이전 최고 종가
def roll_max_prev(c, n=252):
    """i 일 이전 n 거래일(당일 제외) 최고 종가."""
    r = rmax(c, n)
    return [None if (i < n or r[i - 1] is None) else r[i - 1] for i in range(len(c))]


ATH52_PREV = ffill_lookup(dict(zip(RQ.idx_d, roll_max_prev(RQ.idx_c))), DS, None)                 # 민감도: 최근 252거래일 최고 종가
_vd, _vc, _ = fetch_yahoo('^VIX')
VIX = ffill_lookup(dict(zip(_vd, _vc)), DS, None)
_hyfall_h = [False if i < 20 else (hv[i] < hv[i - 20]) for i in range(len(hv))]
HYFALL = ffill_lookup(dict(zip(hd, _hyfall_h)), DS, False)
FG_FILE = DATA / 'fear_greed_cnn.csv'
FG = None
if FG_FILE.exists():
    _, _rows = _read_csv(FG_FILE)
    _fg = {D.fromisoformat(r[0]): float(r[1]) for r in _rows if r[1] not in ('', 'nan')}
    FG_START, FG_END = min(_fg), max(_fg)
    FG = [(_fg.get(d) if d >= FG_START else None) for d in DS]                     # 그날 값만(앞 채움 없음)

EXP_CUR, CTX_CUR = exposure_real(SYM, CURRENT_RULE)
DEF = [e < 1.0 for e in EXP_CUR]                                                   # 신호일 기준 방어 상태
POS_CUR = [EXP_CUR[0]] + EXP_CUR[:-1]                                              # t 종가 뒤 보유(체결 반영)
EQ_CUR0, _ = simulate(DS, ADJ, EXP_CUR, 0.0)
EQ_CUR1, _ = simulate(DS, ADJ, EXP_CUR, COST)
EPIS = episodes(EXP_CUR)


# ---------------------------------------------------------------- 25단계 포지션 엔진
def positions_fear(dfn, close, ath_prev, trig, v2, mult=3):
    """목표 포지션 tgt[t] ∈ {0 현금, 1 QQQ, mult 배 환산}. 방어 중(이미 현금) trig 첫날 → 다음 날 전량 mult 배.
    복귀: 종가 ≥ 발동일 이전 최고 종가 → QQQ(룰 보유로 취급, 룰이 방어 해제될 때까지 유지). v2: 룰 복귀 신호가 먼저면 그날 QQQ.
    한 방어 1회. 배수 보유 중 룰 신호 무시. -> (tgt, events[(t_trig, t_exit|None, reason)])"""
    n = len(dfn)
    tgt = [0] * n
    mode, fired, override, target, ev = 'rule', False, False, None, []
    for t in range(n):
        d = dfn[t]
        if mode == 'lev':
            hit = close[t] >= target
            if hit or (v2 and not d):
                ev[-1] = (ev[-1][0], t, '전고점' if hit else '룰')
                mode, override = 'rule', d
                if not d:
                    fired = False
                tgt[t] = 1
            else:
                tgt[t] = mult
            continue
        if not d:
            fired = override = False
            tgt[t] = 1
        elif override:
            tgt[t] = 1
        else:
            tgt[t] = 0
            if (not fired) and t >= 1 and tgt[t - 1] == 0 and trig[t] and ath_prev[t] is not None:
                fired, mode, target = True, 'lev', ath_prev[t]
                tgt[t] = mult
                ev.append((t, None, '보유 중'))
    return tgt, ev


def sim_pos(adj, close, tgt, cost=0.0):
    """tgt[t] = t 종가 신호가 요구하는 포지션 → t+1 종가 체결. 0 현금 / 1 = adj(QQQ 수정종가) / m>1 = 지수 일간수익 × m 복리(비용 · 금리 0).
    비용 = 한쪽 cost/2 (현금↔자산 1쪽 · 자산↔자산 2쪽)."""
    eq, held = [1.0], tgt[0]
    for k in range(1, len(adj)):
        if held == 0:
            v = eq[-1]
        elif held == 1:
            v = eq[-1] * adj[k] / adj[k - 1]
        else:
            v = eq[-1] * max(0.0, 1 + held * (close[k] / close[k - 1] - 1))
        new = tgt[k - 1]
        if new != held:
            if cost:
                v *= 1 - (1 if (held == 0 or new == 0) else 2) * cost / 2
            held = new
        eq.append(v)
    return eq


def lev_path(close, a, b, m):
    """a 종가 매수 → b 종가까지 m 배 환산 (손익, 경로 최대낙폭)."""
    v, peak, mdd = 1.0, 1.0, 0.0
    for k in range(a + 1, b + 1):
        v *= max(0.0, 1 + m * (close[k] / close[k - 1] - 1))
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    return v - 1, mdd


# ---------------------------------------------------------------- 적립 롤링 (월 300만 + 2월 말 3,300만)
def month_ends(ds):
    return [i for i in range(len(ds) - 1) if ds[i].month != ds[i + 1].month]


def contrib_map(ds, me=None):
    me = me if me is not None else month_ends(ds)
    return {m: MONTHLY + (FEB if ds[m].month == 2 else 0.0) for m in me}


def win_ends(ds, N, i_lo=0, i_hi=None):
    """[(i, j)] : 시작 i, 끝 j = N년 뒤 첫 거래일. j 는 i_hi 미만."""
    n = len(ds) if i_hi is None else i_hi
    out, j = [], i_lo
    for i in range(i_lo, n):
        target = add_years(ds[i], N)
        while j < n and ds[j] < target:
            j += 1
        if j >= n:
            break
        out.append((i, j))
    return out


def dca_roll(ds, eq, wins, me, cm):
    """평가 곡선 따라가는 적립(10단계 방식 · 금액 가중): 평가액 ÷ 원금 목록."""
    P, S = [0.0], [0.0]
    for m in me:
        P.append(P[-1] + cm[m] / eq[m])
        S.append(S[-1] + cm[m])
    out = []
    for i, j in wins:
        a, b = bisect_right(me, i), bisect_right(me, j)
        if b > a:
            out.append(eq[j] * (P[b] - P[a]) / (S[b] - S[a]))
    return out


def dca_roll_A(ds, adj, eq, pos, wins, me, cm):
    """26-A: 방어 중(pos=0) 적립금은 그날 종가 QQQ 매수 → 룰 복귀 체결일부터 평가 곡선에 합류. 그 외는 현행과 같음."""
    n = len(ds)
    nxt, b = [None] * n, None                     # nxt[t] = t 이후 첫 pos=1 인 날
    for t in range(n - 1, -1, -1):
        if pos[t] == 1:
            b = t
        nxt[t] = b
    est, a = [None] * n, None                     # est[t] = pos=0 구간의 시작(체결일)
    for t in range(n):
        if pos[t] == 0:
            if a is None:
                a = t
            est[t] = a
        else:
            a = None
    PG, PQ, S = [0.0], [0.0], [0.0]
    for m in me:
        if pos[m] == 1:
            g = eq[m]
        elif nxt[m] is not None:
            g = eq[nxt[m]] * adj[m] / adj[nxt[m]]
        else:
            g = None
        PG.append(PG[-1] + (cm[m] / g if g else 0.0))
        PQ.append(PQ[-1] + cm[m] / adj[m])
        S.append(S[-1] + cm[m])
    out = []
    for i, j in wins:
        ia, ib = bisect_right(me, i), bisect_right(me, j)
        if ib <= ia:
            continue
        if pos[j] == 1:
            v = eq[j] * (PG[ib] - PG[ia])
        else:
            ie = max(ia, bisect_left_(me, est[j]))
            v = eq[j] * (PG[ie] - PG[ia]) + adj[j] * (PQ[ib] - PQ[ie])
        out.append(v / (S[ib] - S[ia]))
    return out


def bisect_left_(a, x):
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def acc_path(ds, adj, pos, cm, i0, i1, plan_a):
    """한 줄기 적립 경로(일별): i0 뒤 월말마다 적립, i1 까지. -> (평가액 list, 누적 원금 list) (i0..i1). 비용 0."""
    M = C = A = prin = 0.0
    V, PR = [0.0], [0.0]
    for t in range(i0 + 1, i1 + 1):
        r = adj[t] / adj[t - 1]
        if pos[t - 1] == 1:
            M *= r
        A *= r
        if pos[t] != pos[t - 1]:
            if pos[t] == 0:
                C += M; M = 0.0
            else:
                M = C + A; C = A = 0.0
        a = cm.get(t, 0.0)
        if a:
            if pos[t] == 1:
                M += a
            elif plan_a:
                A += a
            else:
                C += a
            prin += a
        V.append(M + C + A); PR.append(prin)
    return V, PR


def flow_mdd(ds, V, PR, off):
    """돈 흐름 반영 낙폭: 평가액 ÷ (직전 최고 평가액 + 그 뒤 넣은 원금) − 1 의 최소. -> (mdd, 날짜, 원금 대비 최대 손실, 날짜)"""
    peak, pp, mdd, md, lo, ld = 0.0, 0.0, 0.0, None, 0.0, None
    for k, (v, p) in enumerate(zip(V, PR)):
        if v <= 0:
            continue
        ref = peak + (p - pp)
        if v >= ref:
            peak, pp = v, p
        else:
            dd = v / ref - 1
            if dd < mdd:
                mdd, md = dd, ds[off + k]
        x = v / p - 1
        if x < lo:
            lo, ld = x, ds[off + k]
    return mdd, md, lo, ld


# ---------------------------------------------------------------- 22단계 C 경로 + VIX
_PI = path_inputs(SYM)
BME = month_ends(BDATES[:1 + (YEARS + 1) * BLOCK])
BCM = contrib_map(BDATES, BME)


def build_path_x(js):
    """s24_lib.build_path 와 같은 경로 + VIX(원본 날짜의 수준 그대로 — 블록 안 수익과 같은 날)."""
    adj, close, hy, spx, dgs = build_path(SYM, js)
    vix = [VIX[0]]
    for j in js:
        vix.extend(VIX[j + 1:j + BLOCK + 1])
    return adj, close, hy, vix


def path_signals(close, hy):
    ma_def = default_ma(close, None)
    hy_def = default_hy(hy, None)
    return [bool(m or h) for m, h in zip(ma_def, hy_def)]


def path_cal(eq):
    return metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]])


def stats4(x):
    return (min(x), q(x, 0.1), q(x, 0.5), max(x)) if x else None


# ---------------------------------------------------------------- 26-B · 27단계 공용: 방어 중 1회 매수 → 룰 복귀 때 QQQ
def codes(dfn, trig):
    """tgt[t] ∈ {0 현금, 1 QQQ, 2 현금 + 레버리지 몫}. 방어 중(이미 현금) trig 첫날 발동, 한 방어 1회. -> (tgt, [(발동 신호일, 복귀 신호일|None)])"""
    tgt, ev, fired = [], [], False
    for t, d in enumerate(dfn):
        if not d:
            if fired and ev and ev[-1][1] is None:
                ev[-1] = (ev[-1][0], t)
            fired = False
            tgt.append(1)
        elif fired:
            tgt.append(2)
        elif t >= 1 and tgt[t - 1] == 0 and trig[t]:
            fired = True
            ev.append((t, None))
            tgt.append(2)
        else:
            tgt.append(0)
    return tgt, ev


def sim_b(adj, close, tgt, x, mult, cost=0.0):
    """발동 체결일에 현금의 x 를 mult 배 환산(지수 일간 × mult, 비용 · 금리 0), 나머지 현금. 복귀 체결일에 전부 QQQ.
    비용 한쪽 cost/2: 현금→레버리지 1쪽 · 레버리지→QQQ 2쪽 · 현금↔QQQ 1쪽."""
    held = tgt[0]
    Q, C, Lv = (1.0, 0.0, 0.0) if held == 1 else (0.0, 1.0, 0.0)
    eq = [1.0]
    for k in range(1, len(adj)):
        if Q:
            Q *= adj[k] / adj[k - 1]
        if Lv:
            Lv *= max(0.0, 1 + mult * (close[k] / close[k - 1] - 1))
        new = tgt[k - 1]
        if new != held:
            if new == 0:
                C, Q = Q * (1 - cost / 2), 0.0
            elif new == 2:
                Lv, C = x * C * (1 - cost / 2), (1 - x) * C
            else:
                Q, C, Lv = C * (1 - cost / 2) + Lv * (1 - cost), 0.0, 0.0
            held = new
        eq.append(Q + C + Lv)
    return eq
