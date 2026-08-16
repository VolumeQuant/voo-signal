# -*- coding: utf-8 -*-
"""Q2b: 무한매수법 장기 유효성 판정 + QLD 맞춤 변형 스윕.
데이터: ^NDX 1985-10~ (가격지수, 배당 제외 — 41.8년, 1987 포함). 합성 L배(차입+보수).
판정 설계: 무매는 평균적으로 시드의 일부만 주식에 노출 → 공정 벤치마크 =
  '같은 평균 노출의 고정비중 믹스(매일 리밸, 나머지 T-bill)'.
  무매 알파 = 무매 CAGR - 매칭믹스 CAGR. 이게 0 이하면 전략의 실체는 그냥 노출 축소.
[1] 풀기간 41.8년: L=1/2/3 무매 vs B&H vs 매칭믹스
[2] 롤링 3년 창(분기 스텝, 각 창 새 시드): vs B&H / vs 매칭믹스 승률
[3] QLD(2x) 변형 스윕: 익절목표 x 분할수 — 알파가 나는 셀이 있는가
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1980-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

ndx, irx = px('^NDX'), px('^IRX')
cal = ndx.index
rn = ndx.pct_change().fillna(0.0)
tb = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252)

def lev_px(L, fee):
    r = L * rn - (L - 1) * (tb + 0.005 / 252) - fee / 252
    return (1 + r).cumprod()

syn = {1: lev_px(1, 0.002), 2: lev_px(2, 0.0095), 3: lev_px(3, 0.0086)}
print(f"NDX {cal[0].date()}~{cal[-1].date()} ({(cal[-1]-cal[0]).days/365.25:.1f}년, 가격지수=배당 제외)")

def infinite_buy(price, tbill, target=1.10, splits=40):
    t = tbill.reindex(price.index).fillna(0.0).values
    p = price.values
    cash, shares, avg = 1.0, 0.0, 0.0
    seed = 1.0; unit = seed / splits
    cycles = qcuts = 0
    eq = np.empty(len(p)); expo = np.empty(len(p))
    for i in range(len(p)):
        c = p[i]
        cash *= 1 + t[i]
        if shares > 0 and c >= avg * target:
            cash += shares * c; shares, avg = 0.0, 0.0
            cycles += 1; seed = cash; unit = seed / splits
        else:
            want = unit if (shares == 0 or c < avg) else unit * 0.5
            if cash < want and shares > 0:
                sell = shares * 0.25
                cash += sell * c; shares -= sell; qcuts += 1
                seed = cash + shares * c; unit = seed / splits
            amt = min(want, cash)
            if amt > 0:
                ns = amt / c
                avg = (shares * avg + amt) / (shares + ns)
                shares += ns; cash -= amt
        eq[i] = cash + shares * c
        expo[i] = shares * c / eq[i] if eq[i] > 0 else 0
    return pd.Series(eq, index=price.index), cycles, qcuts, expo.mean()

def cagr_mdd(eq):
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return ((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1) * 100, ((eq / eq.cummax() - 1).min()) * 100

def mix_eq(L, w, idx):
    r = w * syn[L].pct_change().fillna(0).reindex(idx).values + (1 - w) * tb.reindex(idx).values
    return pd.Series(np.cumprod(1 + r), index=idx)

print(f"\n[1] 풀기간: {'L':>2} {'무매 CAGR/MDD':>16} {'평균노출':>7} | {'B&H':>14} | {'매칭믹스':>14} | {'알파':>6} | 익절/쿼터컷")
for L in (1, 2, 3):
    eq, cy, qc, w = infinite_buy(syn[L], tb)
    c1, d1 = cagr_mdd(eq)
    c2, d2 = cagr_mdd(syn[L])
    meq = mix_eq(L, w, cal)
    c3, d3 = cagr_mdd(meq)
    print(f"{L:>5}x {c1:>7.1f}%/{d1:6.1f}% {w*100:>6.0f}% | {c2:>6.1f}%/{d2:6.1f}% | {c3:>6.1f}%/{d3:6.1f}% | {c1-c3:>+5.1f}%p | {cy}/{qc}")

print("\n[2] 롤링 3년 창 (63일 스텝, 창마다 새 시드)")
W3, STEP = 756, 63
wins = list(range(0, len(cal) - W3 + 1, STEP))
print(f"창 {len(wins)}개  {'L':>2} | {'vs B&H 승률':>10} {'중앙차':>7} | {'vs 매칭믹스 승률':>13} {'중앙차':>7}")
for L in (1, 2, 3):
    d_bh, d_mx = [], []
    pr = syn[L]
    for a in wins:
        seg = pr.iloc[a:a + W3]
        eq, _, _, w = infinite_buy(seg / seg.iloc[0], tb)
        c1, _ = cagr_mdd(eq)
        c2, _ = cagr_mdd(seg)
        meq = mix_eq(L, w, seg.index)
        c3, _ = cagr_mdd(meq)
        d_bh.append(c1 - c2); d_mx.append(c1 - c3)
    d_bh, d_mx = np.array(d_bh), np.array(d_mx)
    print(f"{L:>5}x | {(d_bh>0).mean()*100:>9.0f}% {np.median(d_bh):>+6.1f}%p | {(d_mx>0).mean()*100:>12.0f}% {np.median(d_mx):>+6.1f}%p")

print("\n[3] QLD(2x) 변형 스윕: 익절목표 x 분할수 (풀기간, 알파 = 무매 - 같은노출 믹스)")
print(f"{'':>6}" + ''.join(f"{f'분할{s}':>16}" for s in (20, 40, 60)))
for tgt in (1.05, 1.08, 1.10, 1.15, 1.20):
    row = f"목표+{int((tgt-1)*100):>2}% "
    for sp in (20, 40, 60):
        eq, cy, qc, w = infinite_buy(syn[2], tb, tgt, sp)
        c1, d1 = cagr_mdd(eq)
        c3, _ = cagr_mdd(mix_eq(2, w, cal))
        row += f"{c1:>6.1f}%({c1-c3:>+.1f})".rjust(16)
    print(row)
print("괄호 = 알파(%p). 전 셀 계산 완료.")
