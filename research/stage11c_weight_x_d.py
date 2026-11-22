# -*- coding: utf-8 -*-
"""11c. 비중 × 매도 확인일수 교차표 -> STAGE11C_WEIGHT_X_D.md
SPY/QQQ 비중 {100/0,70/30,50/50,30/70,0/100} × 매도 확인 d {5,8,15}(전량) · 매수 15 · HY 고정 · 월간 리밸런스
구간 전 기간 1999-04~ · 2011-09~ · 비용 0 / 왕복 0.1%. 적립식 롤링 N=3·7 최악·중앙 비율 추가. 판정 없음."""
import datetime as dt
import json
import math
import time
from bisect import bisect_right
from mahy_lib import *

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
BUY_CONFIRM = 15
WEIGHTS = [(1.0, 0.0), (0.7, 0.3), (0.5, 0.5), (0.3, 0.7), (0.0, 1.0)]
DS = [5, 8, 15]
WINDOWS = [('전 기간 1999-04~', D(1999, 4, 1)), ('2011-09~', D(2011, 9, 1))]
NS = [3, 7]
MAEXP = {}


def wlabel(w):
    return f"{int(w[0]*100)}/{int(w[1]*100)}"


def ma_exposure(sym, d_sell):
    key = (sym, d_sell)
    if key in MAEXP:
        return MAEXP[key]
    idx_dates, idx_close = sig_for(sig, sym)
    ma = rolling_mean(idx_close, MA_PERIOD)
    dsi, below = [], []
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        dsi.append(d)
        below.append(c < m)
    st = confirm_asym(below, d_sell, BUY_CONFIRM)
    MAEXP[key] = {d: (0.0 if s else 1.0) for d, s in zip(dsi, st)}
    return MAEXP[key]


def sleeve(sym, d_sell, start):
    ds, adj = A_[sym].slice(start)
    mexp = ffill_lookup(ma_exposure(sym, d_sell), ds, 1.0)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    return ds, adj, [0.0 if h else e for e, h in zip(mexp, hy_def)]


def port(w, d_sell, start, cost=0.0):
    sl = [sleeve(sym, d_sell, start) for sym in ('SPY', 'QQQ')]
    common = sorted(set(sl[0][0]) & set(sl[1][0]))
    sleeves = []
    for ds, adj, exp in sl:
        pos = {d: i for i, d in enumerate(ds)}
        idx = [pos[d] for d in common]
        sleeves.append((common, [adj[i] for i in idx], [exp[i] for i in idx]))
    eq, tr = portfolio(sleeves, list(w), rebalance='monthly', cost_rt=cost)
    return common, eq, tr


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def dca_rolling(dates, eq):
    n = len(dates)
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    out = {}
    for N in NS:
        j, ratios = 0, []
        for i in range(n):
            target = add_years(dates[i], N)
            while j < n and dates[j] < target:
                j += 1
            if j >= n:
                break
            a, b = bisect_right(month_end, i), bisect_right(month_end, j)
            mes = month_end[a:b]
            if mes:
                ratios.append(sum(eq[j] / eq[m] for m in mes) / len(mes))
        s = sorted(ratios)
        out[N] = (s[0], s[len(s) // 2], len(s))
    return out


L = ['# 11c. 비중 × 매도 확인일수 교차표 (비중 결정용 자료 · 판정 없음)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · SPY/QQQ(VOO/QQQM 대리) 월간 리밸런스 · 매도 확인 d 일 연속 이탈 시 전량 · 매수 15일 · HY 고정 · 이자 0", '',
     '셀 = CAGR / MDD / Calmar / 최장침수. 굵게 = 그 비중에서 Calmar 최선 d. 적립 롤링 = 시작일 뒤 매월 말 100 적립, N년 뒤 평가액 ÷ 원금(매 거래일 시작), 최악 / 중앙값.', '']
RES = {}
for wname, start in WINDOWS:
    for cost in (0.0, 0.001):
        L += [f"## {wname} · 비용 {'0' if cost == 0 else '왕복 0.1%'}", '', '| SPY/QQQ | d=5 | d=8 | d=15 | 최선 d (Calmar) | d=8 − d=15 Calmar / MDD |', '|---|---|---|---|---|---|']
        for w in WEIGHTS:
            ms = {}
            for d_ in DS:
                ds, eq, tr = port(w, d_, start, cost)
                ms[d_] = metrics(ds, eq)
                RES[(wname, cost, w, d_)] = (ms[d_], ds, eq)
            best = max(DS, key=lambda d_: ms[d_]['calmar'])
            cells = []
            for d_ in DS:
                m = ms[d_]
                txt = f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / {m['calmar']:.2f} / {m['uw_years']:.1f}년"
                cells.append(f"**{txt}**" if d_ == best else txt)
            L.append(f"| {wlabel(w)} | " + ' | '.join(cells) + f" | d={best} | {ms[8]['calmar']-ms[15]['calmar']:+.2f} / {(ms[8]['mdd']-ms[15]['mdd'])*100:+.1f}%p |")
        L.append('')

# 비중별 최선 d 한 줄 + 경계
L += ['## 비중별 최선 d 와 "d=8 이 d=15 를 이기는 비중 경계" (비용 0 · Calmar 기준, 괄호 = 비용 0.1%)', '']
for wname, _ in WINDOWS:
    lines = []
    border = []
    for w in WEIGHTS:
        c0 = {d_: RES[(wname, 0.0, w, d_)][0]['calmar'] for d_ in DS}
        c1 = {d_: RES[(wname, 0.001, w, d_)][0]['calmar'] for d_ in DS}
        b0, b1 = max(DS, key=c0.get), max(DS, key=c1.get)
        wins = c0[8] > c0[15]
        border.append((wlabel(w), wins, c0[8] - c0[15]))
        lines.append(f"- {wname} · {wlabel(w)}: 최선 d={b0} (비용 0.1% 시 d={b1}) · Calmar d5 {c0[5]:.2f} / d8 {c0[8]:.2f} / d15 {c0[15]:.2f} · d=8 − d=15 = {c0[8]-c0[15]:+.2f}")
    L += lines
    win_list = [b for b, w_, _ in border if w_]
    lose_list = [b for b, w_, _ in border if not w_]
    L.append(f"- **{wname} 경계**: d=8 > d=15 인 비중 = {win_list if win_list else '없음'} · d=15 ≥ d=8 인 비중 = {lose_list if lose_list else '없음'}")
    L.append('')

# 적립 롤링
L += ['## 적립식 롤링 — N=3 · N=7 원금 대비 비율 최악 / 중앙값 (각 구간 곡선에서 매 거래일 시작)', '']
for wname, start in WINDOWS:
    L += [f"### {wname}", '', '| SPY/QQQ | d | N=3 최악 | N=3 중앙 | N=7 최악 | N=7 중앙 | 윈도우 수 (N=3 / N=7) |', '|---|---|---|---|---|---|---|']
    for w in WEIGHTS:
        for d_ in DS:
            m, ds, eq = RES[(wname, 0.0, w, d_)]
            r = dca_rolling(ds, eq)
            L.append(f"| {wlabel(w)} | {d_} | **{r[3][0]:.2f}** | {r[3][1]:.2f} | **{r[7][0]:.2f}** | {r[7][1]:.2f} | {r[3][2]} / {r[7][2]} |")
    L.append('')
L += ['## 메모', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE11C_WEIGHT_X_D.md', L)
print(f"총 {time.time()-T0:.1f}초")
