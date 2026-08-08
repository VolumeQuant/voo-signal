# -*- coding: utf-8 -*-
"""QQQ 혼합 연구 3 —
[E] 10% 격자 (슬리브 분리 신호): 전 기간 + 7년 플랜 + 최장 침수
[F] 리밸런스 방식: 일별근사 vs 연1회 vs 무리밸(드리프트) — 50/50
[G] 상대모멘텀 스위치 (L=3/6/9/12개월): 과적합 경계 포함 정직 측정
[H] 플랜 글라이드: 5년차까지 50% -> 이후 25% -> 7년차 0% vs 상수 50%
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'
FEE_ADJ = 0.0012 / 252

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
hy = pd.read_csv(r'C:\dev\claude-code\voo-signal\hy_history.csv', parse_dates=['date']).set_index('date')['hy'].dropna()

def hysteresis(raw, n_on, n_off):
    on = off = 0; st = False; out = []
    for v in raw.values:
        on = on + 1 if v else 0
        off = 0 if v else off + 1
        if not st and on >= n_on: st = True
        elif st and off >= n_off: st = False
        out.append(st)
    return pd.Series(out, index=raw.index)

cal = spy.index.intersection(qqq.index)
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
rs = spy.pct_change().reindex(cal).fillna(0.0)
rq = (qqq.pct_change().reindex(cal).fillna(0.0) - FEE_ADJ)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
m = np.asarray(cal >= START)
dates = cal[m]

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
MA_S = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
MA_N = A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))
sS = (MA_S | HY).shift(1).fillna(False).astype(bool).values
sN = (MA_N | HY).shift(1).fillna(False).astype(bool).values
rs_v, rq_v, cash_v = rs.values, rq.values, cash.values

# 슬리브 일별 수익 (각자 신호)
sleeve_s = np.where(sS, cash_v, rs_v)
sleeve_q = np.where(sN, cash_v, rq_v)

def stats(rr, idx):
    eq = np.cumprod(1 + rr)
    yrs = (idx[-1] - idx[0]).days / 365.25
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    dd = eq / np.maximum.accumulate(eq) - 1
    mdd = dd.min() * 100
    uw = (dd < 0); best = cur = 0
    for v in uw:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return cagr, mdd, cagr / abs(mdd), best

print("[E] 10% 격자 (슬리브 분리 신호), 일별 리밸 근사 + 7년 플랜")
LUMP, MONTHLY, DAYS = 3.2, 0.7 / 12, int(252 * 7)
month_key = np.array([d.year * 12 + d.month for d in cal])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
cand = np.where(m)[0]
starts = [i for i in cand[::63] if i + DAYS < len(cal)]
total_in = LUMP + MONTHLY * 84
print(f"{'QQQ':>4} | {'CAGR':>7}{'MDD':>7}{'Cal':>6}{'침수(년)':>8} | {'플랜중앙':>7}{'하위10%':>8}{'최악':>6}{'여정MDD중앙/최악':>14}")
mix_all = {}
for w in np.arange(0, 1.01, 0.1):
    rr_full = w * np.where(sN, cash_v, rq_v) + (1 - w) * np.where(sS, cash_v, rs_v)
    rr = rr_full[m]
    c, d, cl, uw = stats(rr, dates)
    finals, mdds = [], []
    for i0 in starts:
        Wv, tw, pk, md = LUMP, 1.0, 1.0, 0.0
        for k in range(DAYS):
            i = i0 + k
            if is_ms[i]: Wv += MONTHLY
            r_ = rr_full[i]
            Wv *= 1 + r_; tw *= 1 + r_
            pk = max(pk, tw); md = min(md, tw / pk - 1)
        finals.append(Wv); mdds.append(md * 100)
    f = np.array(finals); md_ = np.array(mdds)
    mix_all[round(w, 1)] = (c, d, f)
    print(f"{w*100:3.0f}% | {c:6.2f}%{d:6.1f}%{cl:6.2f}{uw/252:7.1f}년 | {np.median(f):6.1f}억{np.percentile(f,10):7.1f}억{f.min():5.1f}억 {np.median(md_):6.1f}/{md_.min():6.1f}%")

print("\n[F] 리밸런스 방식 (50/50, 슬리브 분리 신호)")
# 일별 근사
rr = (0.5 * sleeve_q + 0.5 * sleeve_s)[m]
c, d, cl, _ = stats(rr, dates)
print(f"    일별 근사        CAGR {c:5.2f}%  MDD {d:6.1f}%  Cal {cl:.2f}")
# 연 1회 / 무리밸: 슬리브 자산 경로
for mode in ('연1회', '무리밸'):
    Wq = Ws = 0.5
    out = []
    yr_prev = dates[0].year
    for k, i in enumerate(np.where(m)[0]):
        if mode == '연1회' and dates[k].year != yr_prev:
            tot = Wq + Ws; Wq = Ws = tot / 2
            yr_prev = dates[k].year
        Wq *= 1 + sleeve_q[i]; Ws *= 1 + sleeve_s[i]
        out.append(Wq + Ws)
    eq = np.array(out) / 1.0
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    dd = eq / np.maximum.accumulate(eq) - 1
    endw = Wq / (Wq + Ws) * 100
    print(f"    {mode:<6}          CAGR {cagr:5.2f}%  MDD {dd.min()*100:6.1f}%  (기말 QQQ 비중 {endw:.0f}%)")

print("\n[G] 상대모멘텀 스위치 (월말 판정, L개월 수익 비교, 승자 100%) + 슬리브 신호 방어")
mret_q = (1 + pd.Series(rq_v, index=cal)).cumprod()
mret_s = (1 + pd.Series(rs_v, index=cal)).cumprod()
month_end = pd.Series(np.arange(len(cal)), index=cal).groupby([cal.year, cal.month]).last().values
for L in (3, 6, 9, 12):
    hold_q = np.zeros(len(cal), dtype=bool)
    cur = False
    me_set = set(month_end)
    Ld = L * 21
    for i in range(len(cal)):
        if i in me_set and i >= Ld:
            cur = (mret_q.iloc[i] / mret_q.iloc[i - Ld]) > (mret_s.iloc[i] / mret_s.iloc[i - Ld])
        hold_q[i] = cur
    hold_lag = np.concatenate(([False], hold_q[:-1]))  # 월말 판정 -> 익일 적용
    rr_full = np.where(hold_lag, np.where(sN, cash_v, rq_v), np.where(sS, cash_v, rs_v))
    c, d, cl, _ = stats(rr_full[m], dates)
    sw = int(np.sum(hold_lag[1:] != hold_lag[:-1]))
    print(f"    L={L:>2}개월: CAGR {c:5.2f}%  MDD {d:6.1f}%  Cal {cl:.2f}  스위치 {sw}회")

print("\n[H] 플랜 글라이드 (50% -> 5년차 25% -> 6년차 0%) vs 상수 50% / 상수 100%")
for nm, sched in [('상수 50%', lambda yr: 0.5), ('글라이드', lambda yr: 0.5 if yr < 5 else (0.25 if yr < 6 else 0.0)), ('상수 100%', lambda yr: 1.0)]:
    finals, mdds = [], []
    for i0 in starts:
        Wv, tw, pk, md = LUMP, 1.0, 1.0, 0.0
        for k in range(DAYS):
            i = i0 + k
            if is_ms[i]: Wv += MONTHLY
            w = sched(k / 252)
            r_ = w * (cash_v[i] if sN[i] else rq_v[i]) + (1 - w) * (cash_v[i] if sS[i] else rs_v[i])
            Wv *= 1 + r_; tw *= 1 + r_
            pk = max(pk, tw); md = min(md, tw / pk - 1)
        finals.append(Wv); mdds.append(md * 100)
    f = np.array(finals)
    print(f"    {nm:<8}: 중앙 {np.median(f):5.1f}억  하위10% {np.percentile(f,10):5.1f}억  최악 {f.min():4.1f}억  여정MDD최악 {min(mdds):6.1f}%")
