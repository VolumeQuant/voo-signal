# -*- coding: utf-8 -*-
"""MA 기간 x 확인일 전체 격자 — 두 슬리브 각각 (HY leg 포함, 익일체결, T-bill)
VOO 슬리브: SPY 수익 / SPX 신호, 1997-07~
QQQM 슬리브: QQQ 수익 / NDX 신호, 1999-04~
+ 확인일의 실제 비용 분해(첫 레그 피해 vs 휩쏘 횟수)"""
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

def run_grid(etf, sig_src, start, label):
    cal = etf.index
    ret = etf.pct_change().fillna(0.0)
    cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
    m = cal >= start
    A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
    HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
    dates = cal[m]
    yrs = (dates[-1] - dates[0]).days / 365.25

    print(f"\n===== {label} ({start}~, {yrs:.1f}년) — Calmar (CAGR%/MDD%) =====")
    PS, CS = (100, 150, 200, 250, 300), (5, 10, 15, 20, 25)
    print(f"{'':>7}" + ''.join(f"{'확인'+str(c)+'일':>16}" for c in CS))
    res = {}
    for P in PS:
        row = f"MA{P:>4} "
        below = (sig_src < sig_src.rolling(P).mean()).dropna()
        for C in CS:
            MA = A(hysteresis(below, C, C))
            sig = (MA | HY).shift(1).fillna(False).astype(bool)
            r = pd.Series(np.where(sig[m], cash[m], ret[m]), index=dates)
            eq = (1 + r).cumprod()
            cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
            mdd = ((eq / eq.cummax() - 1).min()) * 100
            res[(P, C)] = cagr / abs(mdd)
            row += f"{cagr:6.1f}/{mdd:5.1f}={cagr/abs(mdd):4.2f}"
        print(row)
    base = res[(200, 15)]
    rank = sorted(res.values(), reverse=True).index(base) + 1
    vals = np.array(list(res.values()))
    print(f"  -> 현행 200/15 Calmar {base:.2f} = 25셀 중 {rank}위 | 격자 중앙 {np.median(vals):.2f} / 최고 {vals.max():.2f}({[k for k,v in res.items() if v==vals.max()][0]})")

    # 확인일 비용 분해 (MA200 고정): 에피소드 수·헛방어 비율·첫레그 피해
    print(f"  확인일 분해 (MA200 고정, MA leg 단독 에피소드 기준):")
    below = (sig_src < sig_src.rolling(200).mean()).dropna()
    for C in (5, 10, 15, 20, 25):
        MA = A(hysteresis(below, C, C))
        sig = (MA | HY).shift(1).fillna(False).astype(bool)[m].astype(int)
        sw = sig.diff().fillna(sig.iloc[0])
        starts = list(dates[sw == 1]); ends = list(dates[sw == -1])
        n = len(starts); false_ep = 0; dmg = []
        pk = sig_src.rolling(252, min_periods=1).max()
        for st in starts:
            en = next((e for e in ends if e > st), None)
            seg = ret[m].loc[st:en] if en is not None else ret[m].loc[st:]
            if (1 + seg).prod() - 1 > 0: false_ep += 1   # 나가 있는 동안 올랐으면 헛방어
            dmg.append((sig_src.asof(st) / pk.asof(st) - 1) * 100)
        r = pd.Series(np.where(sig.astype(bool), cash[m], ret[m]), index=dates)
        eq = (1 + r).cumprod()
        cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
        mdd = ((eq / eq.cummax() - 1).min()) * 100
        print(f"    확인{C:>2}일: 에피소드 {n:>2}회(헛방어 {false_ep}회) 진입시 고점대비 중앙 {np.median(dmg):>6.1f}% | {cagr:5.2f}%/{mdd:6.1f}%")

run_grid(spy, spx, '1997-07-01', 'VOO 슬리브 (SPY 수익 / S&P500 신호)')
run_grid(qqq, ndx, '1999-04-01', 'QQQM 슬리브 (QQQ 수익 / 나스닥100 신호)')
