# -*- coding: utf-8 -*-
"""Q7: VOO/QLD 비중 스윕 — QLD 0~100%, 슬리브 분리 신호(현행 규칙 그대로).
[1] 풀기간 1999-04~ + 절단(전반 99-12 / 후반 13-26 / 2025제외)
[2] 7년 플랜 분포 (3.2억+월583만): 중앙/하위10%/최악/여정MDD
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'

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
rq = qqq.pct_change().reindex(cal).fillna(0.0)
tb = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252)
cash = tb.values
HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
sigS = ((A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))) | HY).shift(1).fillna(False).astype(bool).values
sigN = ((A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))) | HY).shift(1).fillna(False).astype(bool).values
R_VOO = (rs - 0.0003 / 252).values
R_QLD = (2 * rq - (tb + 0.005 / 252) - 0.0095 / 252).values
r_voo_s = np.where(sigS, cash, R_VOO)
r_qld_s = np.where(sigN, cash, R_QLD)

m = np.asarray(cal >= START)
CUTS = {'전체 99-26': m,
        '전반 99-12': m & np.asarray(cal <= '2012-12-31'),
        '후반 13-26': np.asarray(cal >= '2013-01-01'),
        '2025제외': m & np.asarray(cal <= '2024-12-31')}

WS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0)

def stats(r):
    eq = np.cumprod(1 + r)
    yrs = len(r) / 252
    cagr = (eq[-1] ** (1 / yrs) - 1) * 100
    mdd = ((eq / np.maximum.accumulate(eq) - 1).min()) * 100
    return cagr, mdd, cagr / abs(mdd)

print("[1] QLD 비중별 (나머지 VOO, 신호 포함) — CAGR/MDD/Calmar")
print(f"{'절단':<12}" + ''.join(f"{f'{int(w*100)}%':>18}" for w in WS))
for cn, msk in CUTS.items():
    row = f"{cn:<12}"
    for w in WS:
        r = (w * r_qld_s + (1 - w) * r_voo_s)[msk]
        c, d, cl = stats(r)
        row += f"{c:>6.1f}/{d:5.1f} {cl:4.2f}"
    print(row)

print("\n[2] 7년 플랜 (3.2억+월583만, 시작점 82개)")
month_key = np.array([d.year * 12 + d.month for d in cal])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
cand = np.where(m)[0]
starts = [i for i in cand[::63] if i + 252 * 7 < len(cal)]
print(f"{'QLD비중':>6} | {'중앙':>6}{'하위10%':>8}{'최악':>6} | {'여정MDD중앙':>9}{'최악':>7}")
for w in WS:
    rr = w * r_qld_s + (1 - w) * r_voo_s
    finals, mdds = [], []
    for i0 in starts:
        W, tw, pk, md = 3.2, 1.0, 1.0, 0.0
        for k in range(252 * 7):
            i = i0 + k
            if is_ms[i]: W += 0.7 / 12
            r = rr[i]
            W *= 1 + r; tw *= 1 + r
            pk = max(pk, tw); md = min(md, tw / pk - 1)
        finals.append(W); mdds.append(md * 100)
    f = np.array(finals)
    print(f"{w*100:5.0f}% | {np.median(f):5.1f}억{np.percentile(f,10):7.1f}억{f.min():5.1f}억 | {np.median(mdds):8.1f}%{min(mdds):6.1f}%")
