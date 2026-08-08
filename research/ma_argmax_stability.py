# -*- coding: utf-8 -*-
"""'최적 조건'의 식별 가능성 실증 — 격자 argmax의 표본 안정성
표본 절단 4종(전체 / 2025 제외 / 전반 / 후반)에서 argmax 셀이 움직이는지,
그리고 전반 argmax를 후반에 적용하면(=미래에 최적을 안다고 가정한 워크포워드) 몇 위인지."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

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

PS, CS = (100, 150, 200, 250, 300), (5, 10, 15, 20, 25)

def grid_ranks(etf, src, a, b, label):
    cal = etf.index
    ret = etf.pct_change().fillna(0.0)
    cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
    A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
    HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
    sel = (cal >= a) & (cal <= b)
    dates = cal[sel]
    yrs = (dates[-1] - dates[0]).days / 365.25
    res = {}
    for P in PS:
        below = (src < src.rolling(P).mean()).dropna()
        for C in CS:
            MA = A(hysteresis(below, C, C))
            sig = (MA | HY).shift(1).fillna(False).astype(bool)
            r = np.where(sig[sel], cash[sel], ret[sel])
            eq = np.cumprod(1 + r)
            cagr = eq[-1] ** (1 / yrs) - 1
            mdd = (eq / np.maximum.accumulate(eq) - 1).min()
            res[(P, C)] = cagr / max(abs(mdd), 0.03)
    order = sorted(res, key=res.get, reverse=True)
    r_cur = order.index((200, 15)) + 1
    top3 = ' > '.join(f"{p}/{c}({res[(p,c)]:.2f})" for p, c in order[:3])
    print(f"  {label:<22} 1~3위: {top3} | 현행 200/15 = {r_cur}위({res[(200,15)]:.2f})")
    return res, order

for etf, src, s0, nm in [(spy, spx, '1997-07-01', 'VOO 슬리브'), (qqq, ndx, '1999-04-01', 'QQQM 슬리브')]:
    print(f"===== {nm} =====")
    end = str(etf.index[-1].date())
    full, _ = grid_ranks(etf, src, s0, end, f'전체({s0[:4]}~26)')
    ex25, _ = grid_ranks(etf, src, s0, '2024-12-31', '2025 제외(~24)')
    h1, o1 = grid_ranks(etf, src, s0, '2011-12-31', '전반(~11)')
    h2, o2 = grid_ranks(etf, src, '2012-01-01', end, '후반(12~)')
    # 워크포워드: 전반 1위를 후반에 적용하면 후반에서 몇 위인가
    am1 = o1[0]
    print(f"  -> 전반 1위 {am1[0]}/{am1[1]}을 후반에 적용 시: 후반 {o2.index(am1)+1}위 / 현행 200/15은 후반 {o2.index((200,15))+1}위")
    # 순위 상관 (전반 vs 후반)
    import scipy.stats as st
    ks = list(h1.keys())
    rho = st.spearmanr([h1[k] for k in ks], [h2[k] for k in ks]).statistic
    print(f"  -> 전반<->후반 25셀 순위 상관(spearman): {rho:.2f}\n")
