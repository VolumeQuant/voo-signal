# -*- coding: utf-8 -*-
"""Step 4: 강건성 검증 — 사용자 지적 2건.
(1) 임계값 인접 스윕(피크냐 고원이냐): MA기간/MA확인일/HY마진/HY창/HY모멘텀/HY방식/VIX임계
(2) 짧은 기간 검증: 롤링 5년 창(투자자가 어느 시점에 시작했어도 되나) + 전반/후반 워크포워드"""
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

def confirm_asym(raw_vals, ne, nx):
    state, sd, sb = False, 0, 0
    out = np.empty(len(raw_vals), dtype=bool)
    for i, d in enumerate(raw_vals):
        sd = sd+1 if d else 0
        sb = 0 if d else sb+1
        if not state and sd >= ne: state = True
        elif state and sb >= nx: state = False
        out[i] = state
    return out

idx = spy.index
def align(s):
    return s.reindex(idx, method='ffill').infer_objects(copy=False).fillna(False).astype(bool).values

def ma_leg(period=200, conf=15):
    ma = spx.rolling(period).mean()
    b = (spx < ma).dropna()
    return align(pd.Series(confirm_asym(b.values, conf, conf), index=b.index))

def hy_leg(margin=1.0, win=126, lag=20, ne=5, nx=20):
    raw = (((hy - hy.rolling(win).min()) >= margin) & (hy > hy.shift(lag))).fillna(False)
    return align(pd.Series(confirm_asym(raw.values, ne, nx), index=hy.index))

def hy_level_leg(level, ne=5, nx=20):
    raw = ((hy > level) & (hy > hy.shift(20))).fillna(False)
    return align(pd.Series(confirm_asym(raw.values, ne, nx), index=hy.index))

def vix_leg(thr=36, conf=2):
    return align(pd.Series(confirm_asym((vix > thr).values, conf, conf), index=vix.index))

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]

BLOCKS = [('닷컴', '1997-07-01', '2003-12-31'), ('GFC', '2004-01-01', '2009-12-31'),
          ('10-14', '2010-01-01', '2014-12-31'), ('15-19', '2015-01-01', '2019-12-31'),
          ('20-22', '2020-01-01', '2022-12-31'), ('23-26', '2023-01-01', '2026-08-07')]
bmasks = [np.asarray((dates >= a) & (dates <= b)) for _, a, b in BLOCKS]
r_bh = ret[mask]

def strat_ret(sig_full):
    sig = np.concatenate(([False], sig_full[:-1]))[mask]
    return np.where(sig, cash[mask], ret[mask])

def metrics(r):
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    mbc = 1e9
    for bm in bmasks:
        rb = r[bm]; eb = np.cumprod(1 + rb)
        bc = eb[-1] ** (252/len(rb)) - 1
        bmdd = (eb / np.maximum.accumulate(eb) - 1).min()
        mbc = min(mbc, bc / max(abs(bmdd), 0.05))
    return cagr, mdd, cagr/abs(mdd), mbc

def row(sig, name):
    c, m, cal, mbc = metrics(strat_ret(sig))
    print(f"  {name:<28}CAGR {c*100:5.2f}%  MDD {m*100:6.1f}%  Cal {cal:5.2f}  minBlkCal {mbc:5.2f}")
    return cal

# ============ (1) 축별 인접 스윕 — 베이스: MA+HY(200,15,1.0,126,20) ============
print('===== 스윕 1: MA 기간 (MA+HY, 확인15 고정) =====')
cals = [row(ma_leg(p, 15) | hy_leg(), f"MA{p}") for p in (100, 150, 200, 250, 300)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

print('===== 스윕 2: MA 확인일 (MA200 고정) =====')
cals = [row(ma_leg(200, c) | hy_leg(), f"확인 {c}일") for c in (5, 10, 15, 20, 25)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

print('===== 스윕 3: HY 마진 (트로프 대비 +x%p) =====')
cals = [row(ma_leg() | hy_leg(margin=m), f"+{m}%p") for m in (0.6, 0.8, 1.0, 1.25, 1.5)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

print('===== 스윕 4: HY 트로프 창 (6개월=126일 기준) =====')
cals = [row(ma_leg() | hy_leg(win=w), f"{w}일") for w in (63, 126, 189, 252)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

print('===== 스윕 5: HY 상승중 판정 lag (20일 기준) =====')
cals = [row(ma_leg() | hy_leg(lag=L), f"lag {L}") for L in (10, 20, 40)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

print('===== 스윕 6: HY 방식 교체 — 절대 레벨 (분포 50/75%: 4.5/6.1) =====')
for lv in (4.5, 5.0, 6.0):
    row(ma_leg() | hy_level_leg(lv), f"HY레벨>{lv}")
row(ma_leg() | hy_leg(), '트로프+1.0 (현행 방식)')

print('===== 스윕 7: VIX 임계 (3-leg 현행 구조서) =====')
cals = [row(ma_leg() | vix_leg(t) | hy_leg(), f"VIX>{t}") for t in (28, 30, 33, 36, 40)]
print(f"  -> Calmar CV {np.std(cals)/np.mean(cals):.3f}")

# ============ (2) 짧은 기간 검증 ============
CANDS = {'MA+HY': ma_leg() | hy_leg(),
         '현행3OR': ma_leg() | vix_leg() | hy_leg(),
         'C(VIX회복해제)': None}
ab5 = (spx < spx.rolling(200).mean()).dropna()
ABOVE5 = align(pd.Series((ab5.rolling(5).sum() == 0).fillna(False), index=ab5.index))
CANDS['C(VIX회복해제)'] = ma_leg() | (vix_leg() & ~ABOVE5) | hy_leg()

print('\n===== 롤링 5년 창 (분기 스텝, 투자자가 어느 시점 시작했어도?) =====')
W, STEP = 1260, 63
n = len(r_bh)
wins = [(s, s+W) for s in range(0, n-W+1, STEP)]
print(f"창 {len(wins)}개")
print(f"{'전략':<16}{'MDD개선 창비율':>10}{'CAGR중앙差':>10}{'최악 CAGR差':>10}{'5년손실 창':>8}")
for nm, sig in CANDS.items():
    rs = strat_ret(sig)
    mdd_win, cagr_diff, neg = 0, [], 0
    for a, b in wins:
        eb = np.cumprod(1+r_bh[a:b]); es = np.cumprod(1+rs[a:b])
        mb = (eb/np.maximum.accumulate(eb)-1).min(); ms = (es/np.maximum.accumulate(es)-1).min()
        cb = eb[-1]**(252/W)-1; cs = es[-1]**(252/W)-1
        if ms > mb: mdd_win += 1
        cagr_diff.append(cs-cb)
        if es[-1] < 1: neg += 1
    print(f"{nm:<16}{mdd_win/len(wins)*100:>9.0f}%{np.median(cagr_diff)*100:>+9.1f}%p{min(cagr_diff)*100:>+9.1f}%p{neg:>7}개")
# SPY 자체 5년 손실 창
negb = sum(1 for a, b in wins if np.prod(1+r_bh[a:b]) < 1)
print(f"{'SPY':<16}{'--':>10}{'--':>10}{'--':>10}{negb:>7}개")

print('\n===== 워크포워드: 전반(97-11) 최적 -> 후반(12-26) 검증 =====')
half = np.asarray(dates < '2012-01-01')
family = {}
for p in (150, 200, 250):
    for m in (0.8, 1.0, 1.25):
        family[f"MA{p}+HY{m}"] = ma_leg(p) | hy_leg(margin=m)
        family[f"MA{p}+VIX+HY{m}"] = ma_leg(p) | vix_leg() | hy_leg(margin=m)
def cal_of(r):
    eq = np.cumprod(1+r)
    cagr = eq[-1]**(252/len(r))-1
    mdd = (eq/np.maximum.accumulate(eq)-1).min()
    return cagr/max(abs(mdd), 0.03)
rows = []
for nm, sig in family.items():
    rs = strat_ret(sig)
    rows.append((nm, cal_of(rs[half]), cal_of(rs[~half])))
df = pd.DataFrame(rows, columns=['config', 'cal_전반', 'cal_후반'])
df['rank_전반'] = df.cal_전반.rank(ascending=False)
df['rank_후반'] = df.cal_후반.rank(ascending=False)
rho = df[['cal_전반','cal_후반']].corr(method='spearman').iloc[0,1]
print(df.sort_values('cal_전반', ascending=False).to_string(index=False, float_format=lambda x: f"{x:.2f}"))
print(f"\ntrain-test 순위상관(spearman): {rho:.2f}")
