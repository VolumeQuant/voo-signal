# -*- coding: utf-8 -*-
"""빠른 폭락(2020년 3월형) 보완 후보 실측 — voo-signal MA+HY 베이스 위 한계기여 평가.
후보:
  F: 급락 서킷브레이커 leg — SPX가 '21일 롤링 고점' 대비 -thr% 이하 → 즉시(확인1일) 현금,
     조건 해소 nx일 연속 시 복귀. 느린 약세장에선 롤링 고점이 같이 내려와 발화 안 함(=MA leg와 직교).
  V: VIX36 2d (구 3-leg, 기각됐던 것 — 대조용)
  M: MA 진입확인 단축 5/15 비대칭 (대조용)
  H3: HY 발동확인 5→3일 (대조용)
평가: 전체 CAGR/MDD/Calmar + 빠른폭락 5개 창 MDD + 강세해 드래그 + (최종후보) 롤링5년.
원칙: 기존 체인 위 한계기여로 평가(개별 BT 금지 — 필터 적층=손실 복리 교훈)."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1997-07-01'
def px(t):
    c = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, spx, vix, irx = px('SPY'), px('^GSPC'), px('^VIX'), px('^IRX')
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
r_bh = ret[m]

MA = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
VX = A(hysteresis((vix > 36.0), 2, 2))
MA5 = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 5, 15))
HY3 = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 3, 20))

def floor_leg(thr, win=21, ne=1, nx=10):
    dd = (spx / spx.rolling(win).max() - 1).dropna()
    return A(hysteresis(dd <= -thr / 100, ne, nx))

def run(defense):
    sig = defense.shift(1).fillna(False).astype(bool)
    return pd.Series(np.where(sig[m], cash[m], r_bh), index=cal[m]), sig[m]

# 빠른 폭락 창 5개 + 강세해
FAST = [('1998 LTCM', '1998-07-17', '1998-12-31'),
        ('2011 강등', '2011-07-01', '2011-12-30'),
        ('2018Q4', '2018-09-20', '2019-04-30'),
        ('2020 COVID', '2020-02-19', '2020-08-31'),
        ('2025 관세', '2025-02-19', '2025-08-29')]
BULL_YEARS = None  # 아래서 계산

def wmdd(r, a, b):
    e = (1 + r.loc[a:b]).cumprod()
    return (e / e.cummax() - 1).min() * 100

def stats(r, sig, name, base_r=None):
    eq = (1 + r).cumprod()
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
    mdd = (eq / eq.cummax() - 1).min() * 100
    ent = int((sig & ~sig.shift(1).fillna(False)).sum())
    fast_mdds = [wmdd(r, a, b) for _, a, b in FAST]
    # 강세해 드래그: SPY 연수익 +10%↑ 해에서 (전략-SPY) 합
    yr_b = (1 + r_bh).groupby(r_bh.index.year).prod() - 1
    yr_s = (1 + r).groupby(r.index.year).prod() - 1
    drag = sum((yr_s[y] - yr_b[y]) for y in yr_b.index if yr_b[y] > 0.10) * 100
    print(f"{name:<26}{cagr:6.2f}%{mdd:7.1f}%{cagr/abs(mdd):6.2f}{ent:>5}회"
          + ''.join(f"{v:>8.1f}" for v in fast_mdds) + f"{drag:>+9.1f}%p")
    return cagr, mdd

BASE = MA | HY
hdr = f"{'변형':<26}{'CAGR':>6}{'MDD':>8}{'Cal':>6}{'진입':>6}" + ''.join(f"{n[:7]:>8}" for n, _, _ in FAST) + f"{'강세드래그':>9}"
print(hdr)
r0, s0 = run(BASE)
stats(r_bh, pd.Series(False, index=r_bh.index), 'SPY B&H')
stats(r0, s0, 'BASE: MA+HY')
r, s = run(BASE | VX);  stats(r, s, '+VIX36/2 (구 기각안)')
r, s = run(MA5 | HY);   stats(r, s, 'MA진입 15->5일')
r, s = run(MA | HY3);   stats(r, s, 'HY발동 5->3일')
print()
print('--- 급락 서킷브레이커(21일 고점대비, 진입확인1/해제10) 임계 스윕: BASE | Floor ---')
for thr in (8, 10, 12, 15, 18):
    r, s = run(BASE | floor_leg(thr))
    stats(r, s, f'+Floor -{thr}%')
print()
print('--- 최적후보 주변 스윕 (창/해제확인) ---')
for win in (13, 21, 42):
    for nx in (5, 10, 15):
        r, s = run(BASE | floor_leg(12, win, 1, nx))
        stats(r, s, f'+F12 win{win} nx{nx}')
