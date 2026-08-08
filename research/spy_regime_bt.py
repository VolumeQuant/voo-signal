# -*- coding: utf-8 -*-
"""SPY(1993~, 배당포함) 29년 백테스트: 현행 방어신호(MA200 15d / VIX36 2d / HY-OAS 1.0 5/20).
시작 1997-07-01 (HY-OAS 126d 워밍업 후 세 신호 전부 유효). 현금=T-bill(^IRX).
비교: B&H / 방어신호 / 80:20 버퍼 / 80:20+방어신호."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

START = '1997-07-01'

def fetch_close(t):
    df = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

spy, spx, vix, irx = fetch_close('SPY'), fetch_close('^GSPC'), fetch_close('^VIX'), fetch_close('^IRX')
hy = pd.read_parquet(r'C:\dev\claude code\eps-momentum-us\data_cache\hy_spread.parquet')['hy_spread'].dropna()
print(f"SPY {spy.index[0].date()}~{spy.index[-1].date()} / VIX {vix.index[0].date()}~ / HY {hy.index[0].date()}~")

def confirm_sym(raw, n):
    state, sd, sb, out = False, 0, 0, []
    for d in raw.values:
        sd, sb = (sd+1, 0) if d else (0, sb+1)
        if not state and sd >= n: state = True
        elif state and sb >= n: state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

def confirm_asym(raw, ne, nx):
    state, sd, sb, out = False, 0, 0, []
    for d in raw.values:
        sd = sd+1 if d else 0
        sb = 0 if d else sb+1
        if not state and sd >= ne: state = True
        elif state and sb >= nx: state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

ma_def = confirm_sym((spx < spx.rolling(200).mean()).dropna(), 15)
vix_def = confirm_sym((vix > 36.0), 2)
hy_def = confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20)

idx_full = spy.index
def align(s): return s.reindex(idx_full, method='ffill').fillna(False).astype(bool)
MA, VX, HYD = align(ma_def), align(vix_def), align(hy_def)
defense = MA | VX | HYD
sig_full = defense.shift(1).fillna(False).astype(bool)

ret_full = spy.pct_change().fillna(0.0)
cash_full = (irx.reindex(idx_full, method='ffill').fillna(0) / 100 / 252)

# 구간 절단
mask = idx_full >= START
idx = idx_full[mask]
ret = ret_full[mask]; sig = sig_full[mask]; cash_d = cash_full[mask]
MAs, VXs, HYs = MA[mask], VX[mask], HYD[mask]

strat = pd.Series(np.where(sig, cash_d, ret), index=idx)
buf = 0.8*ret + 0.2*cash_d                                  # 80:20 상시 (일별 리밸 근사)
bufsig = pd.Series(np.where(sig, cash_d, 0.8*ret + 0.2*cash_d), index=idx)  # 버퍼+신호

def stats(r, name):
    eq = (1+r).cumprod()
    yrs = (idx[-1]-idx[0]).days/365.25
    cagr = eq.iloc[-1]**(1/yrs)-1
    dd = eq/eq.cummax()-1
    mdd = dd.min()
    print(f"{name:<20}{(eq.iloc[-1]-1)*100:>10.0f}%{cagr*100:>7.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>7.2f}{r.std()*np.sqrt(252)*100:>7.1f}%")
    return eq

print(f"\n===== 전체 {START} ~ {idx[-1].date()} ({(idx[-1]-idx[0]).days/365.25:.1f}년) =====")
print(f"{'전략':<20}{'누적':>11}{'CAGR':>8}{'MDD':>8}{'Calmar':>7}{'변동성':>8}")
eq_bh = stats(ret, 'SPY 매수후보유')
eq_st = stats(strat, '방어신호 현금전환')
eq_bf = stats(buf, '80:20 버퍼 상시')
eq_bs = stats(bufsig, '80:20+방어신호')

n_def = int(sig.sum()); ent = int((sig & ~sig.shift(1).fillna(False).astype(bool)).sum())
print(f"\n현금 체류 {n_def/len(sig)*100:.1f}%, 방어 진입 {ent}회")

# 에피소드
sw = sig.astype(int).diff().fillna(0)
starts = idx[sw == 1]; ends = list(idx[sw == -1])
print('\n===== 방어(현금) 에피소드 =====')
print(f"{'진입':<12}{'복귀':<12}{'일수':>5}{'그동안 SPY':>11}  사유")
for st in starts:
    en = next((e for e in ends if e > st), None)
    seg = ret.loc[st:en] if en is not None else ret.loc[st:]
    chg = (1+seg).prod()-1
    rs = [n for n, L in (('MA200', MAs), ('VIX', VXs), ('HY', HYs)) if L.shift(1).fillna(False).loc[st]]
    print(f"{str(st.date()):<12}{str(en.date() if en is not None else '진행중'):<12}{len(seg):>5}{chg*100:>10.1f}%   {'+'.join(rs)}")

# 약세장별
print('\n===== 주요 하락 구간별 (방어신호 전략) =====')
bears = [('1998 LTCM', '1998-07-17', '1999-01-29'),
         ('2000-02 닷컴', '2000-03-24', '2003-12-31'),
         ('2007-09 금융위기', '2007-10-09', '2009-12-31'),
         ('2011 신용강등', '2011-04-29', '2012-03-01'),
         ('2015-16 위안화', '2015-05-20', '2016-07-01'),
         ('2018Q4', '2018-09-20', '2019-05-01'),
         ('2020 COVID', '2020-02-19', '2020-08-31'),
         ('2022 인플레', '2022-01-03', '2023-06-30'),
         ('2025 관세', '2025-02-19', '2025-12-31')]
for nm, a, b in bears:
    r_b, r_s = ret.loc[a:b], strat.loc[a:b]
    if len(r_b) == 0: continue
    eb, es = (1+r_b).cumprod(), (1+r_s).cumprod()
    mb, ms = (eb/eb.cummax()-1).min(), (es/es.cummax()-1).min()
    print(f"{nm:<16} SPY MDD {mb*100:>6.1f}% -> 전략 {ms*100:>6.1f}%  | 구간수익 SPY {(eb.iloc[-1]-1)*100:>7.1f}% vs 전략 {(es.iloc[-1]-1)*100:>7.1f}%")

# 10년 롤링 침수 기간(고점 회복까지 최장)
def underwater(eq):
    dd = eq/eq.cummax()-1
    uw = (dd < 0)
    best, cur = 0, 0
    for v in uw.values:
        cur = cur+1 if v else 0
        best = max(best, cur)
    return best
print(f"\n최장 침수(전고점 회복까지): SPY {underwater(eq_bh)}일 vs 방어신호 {underwater(eq_st)}일 (거래일)")

# 연도별 (차이 큰 해만)
print('\n===== 연도별 차이 ±3%p 이상만 (전략-SPY) =====')
yr_b = (1+ret).groupby(idx.year).prod()-1
yr_s = (1+strat).groupby(idx.year).prod()-1
for y in yr_b.index:
    d = (yr_s[y]-yr_b[y])*100
    if abs(d) >= 3:
        print(f"{y}: SPY {yr_b[y]*100:>7.1f}%  전략 {yr_s[y]*100:>7.1f}%  {d:>+6.1f}%p")
