# -*- coding: utf-8 -*-
"""Q1b: 하락일 가중 매일적립 — 배수 스윕으로 sweet spot 탐색.
사용자 안: 매일 종가 무렵 매수. 당일 하락이면 base*m, 상승이면 base/m, 보합(|r|<0.05%)이면 base.
두 flavor: TILT(월 예산 내 정규화) / CARRY(안 쓴 돈 이월 적립, 현금 T-bill 이자).
기준 = 매일 균등(D1). 참고 = 월초 일괄(M1). 적립분만 7년, 시작점 82개.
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
cash_r = (irx.reindex(cal, method='ffill').fillna(0) / 100 / 252).values

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
sigS = (A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15)) | HY).shift(1).fillna(False).astype(bool).values
sigN = (A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15)) | HY).shift(1).fillna(False).astype(bool).values
r_strat = np.where(sigS, cash_r, rs.values) * 0.7 + np.where(sigN, cash_r, rq.values) * 0.3

blend_px = (1 + pd.Series(0.7 * rs.values + 0.3 * rq.values, index=cal)).cumprod()
dret = blend_px.pct_change().fillna(0.0).values
FLAT = 0.0005
state = np.where(dret < -FLAT, -1, np.where(dret > FLAT, 1, 0))  # -1 하락 / 0 보합 / +1 상승

month_key = np.array([d.year * 12 + d.month for d in cal])
N = len(cal)
mstart = np.zeros(N, int); mend = np.zeros(N, int)
s = 0
for i in range(1, N + 1):
    if i == N or month_key[i] != month_key[s]:
        mstart[s:i] = s; mend[s:i] = i - 1; s = i

MONTHLY = 0.0583
DAYS = 252 * 7
cand = np.where(np.asarray(cal >= START))[0]
starts = [i for i in cand[::63] if i + DAYS < N]

def run(i0, mode, m=1.0):
    i1 = i0 + DAYS
    W = 0.0          # 투자계좌
    C = 0.0          # 대기현금 (CARRY만 사용)
    i = i0
    while i < i1:
        a, b = i, min(mend[i] + 1, i1)
        ndays = b - a
        if mode == 'M1':
            W += MONTHLY
            for k in range(a, b): W *= 1 + r_strat[k]
        elif mode in ('D1', 'TILT'):
            rem = MONTHLY
            for k in range(a, b):
                if mode == 'D1' or k == b - 1:
                    amt = rem / (b - k) if k < b - 1 else rem
                else:
                    base = rem / (b - k)
                    mult = m if state[k] == -1 else (1 / m if state[k] == 1 else 1.0)
                    amt = min(rem, base * mult)
                W += amt; rem -= amt
                W *= 1 + r_strat[k]
        elif mode == 'CARRY':
            for k in range(a, b):
                C += MONTHLY / ndays
                C *= 1 + cash_r[k]
                base = MONTHLY / 21
                mult = m if state[k] == -1 else (1 / m if state[k] == 1 else 1.0)
                amt = min(C, base * mult)
                W += amt; C -= amt
                W *= 1 + r_strat[k]
        i = b
    return W + C

base_D1 = np.array([run(i0, 'D1') for i0 in starts])
base_M1 = np.array([run(i0, 'M1') for i0 in starts])
print(f"시작점 {len(starts)}개, 7년 적립분만(월 583만), 전략수익=v2 슬리브분리")
print(f"D1(매일균등) 중앙 {np.median(base_D1):.4f}억 | M1(월초일괄) 중앙 {np.median(base_M1):.4f}억 (M1/D1 {np.median(base_M1/base_D1)*100-100:+.2f}%)")
print(f"\n{'스킴':<12} | {'중앙(억)':>9} | {'vs D1':>8} | {'승률vsD1':>8} | {'vs M1':>8}")
for mode in ('TILT', 'CARRY'):
    for m in (1.1, 1.25, 1.5, 2.0, 3.0, 5.0):
        w = np.array([run(i0, mode, m) for i0 in starts])
        print(f"{mode}x{m:<7} | {np.median(w):>9.4f} | {np.median(w/base_D1)*100-100:>+7.3f}% | {(w>base_D1).mean()*100:>7.0f}% | {np.median(w/base_M1)*100-100:>+7.3f}%")
