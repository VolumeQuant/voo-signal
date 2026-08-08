# -*- coding: utf-8 -*-
"""해제(복귀) 조건 스윕 — 두 슬리브
[1] MA 진입(10/15/20) x 해제(5/10/15/20/25/30) 비대칭 격자 (HY 5/20 고정)
[2] 해제축 표본 안정성: 진입15 고정, 절단 4종에서 해제별 Calmar 순위
[3] HY 해제 NX(10/15/20/25/30) 스윕 (NE=5, MA 200/15 고정)
[4] 해제 짧을 때 약세장 내부 재진입 횟수 (2000-03, 2007-09) — 휩쏘 실측"""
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

def make_env(etf, src, start):
    cal = etf.index
    ret = etf.pct_change().fillna(0.0)
    cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
    A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
    below = (src < src.rolling(200).mean()).dropna()
    hyraw = (((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False)
    return dict(cal=cal, ret=ret, cash=cash, A=A, below=below, hyraw=hyraw, start=start)

def run(env, ma_ne, ma_nx, hy_ne=5, hy_nx=20, a=None, b=None):
    A = env['A']
    MA = A(hysteresis(env['below'], ma_ne, ma_nx))
    HYD = A(hysteresis(env['hyraw'], hy_ne, hy_nx))
    sig = (MA | HYD).shift(1).fillna(False).astype(bool)
    cal = env['cal']
    sel = (cal >= (a or env['start'])) & (cal <= (b or str(cal[-1].date())))
    r = np.where(sig[sel], env['cash'][sel], env['ret'][sel])
    eq = np.cumprod(1 + r)
    yrs = (cal[sel][-1] - cal[sel][0]).days / 365.25
    cagr = eq[-1] ** (1 / yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    return cagr * 100, mdd * 100, cagr / max(abs(mdd), 0.03)

for etf, src, start, nm in [(spy, spx, '1997-07-01', 'VOO 슬리브'), (qqq, ndx, '1999-04-01', 'QQQM 슬리브')]:
    env = make_env(etf, src, start)
    print(f"===== {nm} =====")
    print("[1] MA 진입x해제 격자 — Calmar")
    EX = (5, 10, 15, 20, 25, 30)
    print(f"{'':>8}" + ''.join(f"{'해제'+str(x):>8}" for x in EX))
    res = {}
    for ne in (10, 15, 20):
        row = f"진입{ne:>3} "
        for nx in EX:
            c, d, cl = run(env, ne, nx)
            res[(ne, nx)] = cl
            row += f"{cl:8.2f}"
        print(row)
    order = sorted(res, key=res.get, reverse=True)
    print(f"  1위 {order[0]} ({res[order[0]]:.2f}) | 현행 (15,15) = {order.index((15,15))+1}위 ({res[(15,15)]:.2f})")

    print("[2] 해제축 안정성 (진입15 고정, 절단 4종 1위 해제값)")
    end = str(etf.index[-1].date())
    cuts = [('전체', start, end), ('2025제외', start, '2024-12-31'),
            ('전반', start, '2011-12-31'), ('후반', '2012-01-01', end)]
    for cnm, a, b in cuts:
        vals = {nx: run(env, 15, nx, a=a, b=b)[2] for nx in EX}
        best = max(vals, key=vals.get)
        print(f"    {cnm:<8}: 1위 해제{best:>2} ({vals[best]:.2f}) | 현행 해제15 = {sorted(vals.values(), reverse=True).index(vals[15])+1}위 ({vals[15]:.2f})")

    print("[3] HY 해제 NX 스윕 (NE=5, MA 200/15 고정)")
    for nx in (10, 15, 20, 25, 30):
        c, d, cl = run(env, 15, 15, 5, nx)
        print(f"    NX={nx:>2}: CAGR {c:5.2f}%  MDD {d:6.1f}%  Cal {cl:.2f}")

    print("[4] 대약세장 내부 재진입 휩쏘 (MA 해제 5 vs 15)")
    for nx in (5, 15):
        A = env['A']
        MA = A(hysteresis(env['below'], 15, nx))
        HYD = A(hysteresis(env['hyraw'], 5, 20))
        sig = (MA | HYD).shift(1).fillna(False).astype(bool)
        for bear_a, bear_b, bnm in [('2000-03-01', '2003-06-30', '닷컴'), ('2007-10-01', '2009-07-31', 'GFC')]:
            s = sig.loc[bear_a:bear_b].astype(int)
            flips = int(s.diff().abs().sum())
            c, d, cl = run(env, 15, nx, a=bear_a, b=bear_b)
            print(f"    해제{nx:>2} {bnm}: 전환 {flips}회, 구간 CAGR {c:5.1f}%/MDD {d:6.1f}%")
    print()
