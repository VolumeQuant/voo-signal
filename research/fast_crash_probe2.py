# -*- coding: utf-8 -*-
"""Floor leg(급락 서킷브레이커) 정밀 검증:
[A] 한계 에피소드 전수 — floor만 발동(베이스 미발동)한 구간 날짜·비용/이득 각각
[B] 인접 스윕 thr x win 격자 (plateau 확인)
[C] 롤링 5년 창: 베이스 대비 MDD 개선/악화 창 수
[D] 1987 스트레스(^GSPC 가격지수, MA200+floor만 — HY 데이터 없음): 하루 -20% 갭에서 floor가
    바닥 매도를 하는가
[E] 해제 확인일 불변 원인 — floor 에피소드 지속일 분포"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1997-07-01'
def px(t, start='1980-01-01'):
    c = yf.download(t, start=start, auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, spx, irx = px('SPY'), px('^GSPC'), px('^IRX')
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

cal = spy.index
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
ret = spy.pct_change().fillna(0.0)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
m = cal >= START

MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
BASE = MA | HY

def floor_leg(thr, win, nx=10):
    dd = (spx / spx.rolling(win).max() - 1).dropna()
    return A(hysteresis(dd <= -thr / 100, 1, nx))

def perf(defense):
    sig = defense.shift(1).fillna(False).astype(bool)
    r = pd.Series(np.where(sig[m], cash[m], ret[m]), index=cal[m])
    eq = (1 + r).cumprod()
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
    mdd = (eq / eq.cummax() - 1).min() * 100
    return cagr, mdd, r

# ---- [B] 격자 스윕 ----
print("[B] thr x win 격자 (CAGR% / MDD% / Cal):")
print(f"{'':>8}" + ''.join(f"{'win'+str(w):>22}" for w in (21, 42, 63)))
for thr in (10, 12, 14, 16):
    row = f"  -{thr:>2}%  "
    for w in (21, 42, 63):
        c, d, _ = perf(BASE | floor_leg(thr, w))
        row += f"{c:8.2f}/{d:6.1f}/{c/abs(d):4.2f}  "
    print(row)
c0, d0, r0 = perf(BASE)
print(f"  BASE  {c0:.2f} / {d0:.1f} / {c0/abs(d0):.2f}")

# ---- [A] 한계 에피소드: floor(12,42)만 발동 구간 ----
F = floor_leg(12, 42)
sigB = BASE.shift(1).fillna(False).astype(bool)[m]
sigF = (BASE | F).shift(1).fillna(False).astype(bool)[m]
extra = sigF & ~sigB   # floor 때문에 현금인 날
grp = (extra != extra.shift(1)).cumsum()
print(f"\n[A] floor(-12%,42d)만의 현금일 {int(extra.sum())}일. 한계 에피소드:")
tot_cost = 0.0
for g, seg in extra.groupby(grp):
    if not seg.iloc[0]: continue
    a, b = seg.index[0], seg.index[-1]
    spy_chg = (spy.asof(b) / spy.asof(a - pd.Timedelta(days=1)) - 1) * 100
    cash_chg = ((1 + cash.loc[a:b]).prod() - 1) * 100
    gain = cash_chg - spy_chg   # +면 현금이 나았음(이득), -면 비용
    tot_cost += gain
    print(f"    {a.date()} ~ {b.date()} ({len(seg):>3}일)  SPY {spy_chg:>+6.1f}% vs 현금 {cash_chg:>4.1f}%  한계기여 {gain:>+6.1f}%p")
print(f"    한계기여 합 {tot_cost:+.1f}%p")

# ---- [C] 롤링 5년 ----
_, _, rF = perf(BASE | F)
W, STEP = 1260, 63
rb, rf = r0.values, rF.values
wins = [(s, s + W) for s in range(0, len(rb) - W + 1, STEP)]
better = worse = 0
for a, b in wins:
    e1 = np.cumprod(1 + rb[a:b]); e2 = np.cumprod(1 + rf[a:b])
    m1 = (e1 / np.maximum.accumulate(e1) - 1).min(); m2 = (e2 / np.maximum.accumulate(e2) - 1).min()
    if m2 > m1 + 1e-12: better += 1
    elif m2 < m1 - 1e-12: worse += 1
print(f"\n[C] 롤링5년 {len(wins)}개 창: floor 추가로 MDD 개선 {better} / 동일 {len(wins)-better-worse} / 악화 {worse}")

# ---- [D] 1987 스트레스 (^GSPC, MA200/15 + floor만, 1985-1990) ----
print("\n[D] 1987 스트레스 (^GSPC 가격지수, 현금 0% 가정):")
spx87 = spx.loc['1984-01-01':'1990-12-31']
ret87 = spx87.pct_change().fillna(0.0)
MA87 = hysteresis((spx87 < spx87.rolling(200).mean()).dropna(), 15, 15).reindex(spx87.index, method='ffill').fillna(False).astype(bool)
for use_floor in (False, True):
    dfn = MA87.copy()
    if use_floor:
        dd87 = (spx87 / spx87.rolling(42).max() - 1)
        F87 = hysteresis((dd87 <= -0.12).fillna(False), 1, 10)
        dfn = MA87 | F87
    sig = dfn.shift(1).fillna(False).astype(bool)
    r = pd.Series(np.where(sig, 0.0, ret87), index=spx87.index).loc['1987-01-01':'1988-12-31']
    e = (1 + r).cumprod()
    b = (1 + ret87.loc['1987-01-01':'1988-12-31']).cumprod()
    nm = 'MA200+floor' if use_floor else 'MA200만    '
    print(f"    {nm}: 87-88 수익 {(e.iloc[-1]-1)*100:>+6.1f}% MDD {((e/e.cummax()-1).min())*100:>6.1f}%  (B&H {(b.iloc[-1]-1)*100:+.1f}% / {((b/b.cummax()-1).min())*100:.1f}%)")
    if use_floor:
        sw = sig.loc['1987-09-01':'1988-06-30'].astype(int).diff().fillna(0)
        for d, v in sw[sw != 0].items():
            print(f"      {'현금진입' if v>0 else '복귀'}: {d.date()}")

# ---- [E] floor 에피소드 지속일 ----
Fm = F[m]
grpF = (Fm != Fm.shift(1)).cumsum()
lens = [len(seg) for _, seg in Fm.groupby(grpF) if seg.iloc[0]]
print(f"\n[E] floor 자체 에피소드 {len(lens)}개, 지속일 분포: {sorted(lens)}")
