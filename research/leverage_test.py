# -*- coding: utf-8 -*-
"""MA+HY 오버레이 x 레버리지(1x/2x/3x 합성, 일일리셋+차입비용+보수).
검증: 합성 vs 실제 SSO/UPRO 겹침구간. 그 후 29.1년 + 7년 플랜 분포."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

START = '1997-07-01'

def fetch_close(t):
    df = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

spy, spx, irx = fetch_close('SPY'), fetch_close('^GSPC'), fetch_close('^IRX')
sso, upro = fetch_close('SSO'), fetch_close('UPRO')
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

ma200 = spx.rolling(200).mean()
below = (spx < ma200).dropna()
MA = align(pd.Series(confirm_asym(below.values, 15, 15), index=below.index))
HY1 = align(pd.Series(confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False).values, 5, 20), index=hy.index))
SIG = MA | HY1

ret = spy.pct_change().fillna(0.0)
tb = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252)

def lev_ret(L, fee=0.0091, spread=0.005):
    """일일 리셋 레버리지: L*r - (L-1)*(T-bill+스프레드)/일 - 보수/일"""
    return L * ret - (L - 1) * (tb + spread / 252) - fee / 252

# ---- 합성 검증 (겹침 구간) ----
for t, L, actual in (('SSO(2x)', 2, sso), ('UPRO(3x)', 3, upro)):
    syn = lev_ret(L)
    a_r = actual.pct_change().dropna()
    common = a_r.index.intersection(syn.index)[1:]
    s, a = syn.loc[common], a_r.loc[common]
    cs = (1 + s).prod() ** (252 / len(s)) - 1
    ca = (1 + a).prod() ** (252 / len(a)) - 1
    print(f"합성 vs 실제 {t}: 상관 {s.corr(a):.4f} | CAGR 합성 {cs*100:.1f}% vs 실제 {ca*100:.1f}% ({common[0].date()}~)")

mask = np.asarray(idx >= START)
dates = idx[mask]
cash = tb.values
sig_lag = np.concatenate(([False], SIG[:-1]))

def stats(r, name):
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    print(f"{name:<28}{cagr*100:>7.2f}%{mdd*100:>7.1f}%{cagr/abs(mdd):>7.2f}  누적 {eq[-1]-1:>12,.0f}%".replace(',', ''))

print(f"\n===== 29.1년 ({START}~) =====")
print(f"{'전략':<28}{'CAGR':>8}{'MDD':>7}{'Calmar':>7}")
for L, nm in ((1, '1x'), (2, '2x'), (3, '3x')):
    lr = lev_ret(L).values
    stats(lr[mask], f"{nm} 그냥 보유")
    stats(np.where(sig_lag, cash, lr)[mask], f"{nm} + MA+HY")

# ---- 7년 플랜 분포 ----
LUMP, MONTHLY, DAYS = 3.2, 0.7/12, 252*7
month_key = np.array([d.year * 12 + d.month for d in idx])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
start_candidates = np.where(np.asarray(idx >= START))[0]
starts = [i for i in start_candidates[::63] if i + DAYS < len(idx)]

print(f"\n===== 7년 플랜 (3.2억+월583만, 투입 8.1억, 시작점 {len(starts)}개) =====")
print(f"{'전략':<16}{'중앙':>7}{'하위10%':>8}{'최악':>7}{'원금미달':>8}{'여정MDD중앙':>10}{'최악':>7}")
for L, nm in ((1, '1x'), (2, '2x'), (3, '3x')):
    lr = lev_ret(L).values
    strat_r = np.where(sig_lag, cash, lr)
    for use_sig, tag in ((False, f"{nm} 그냥"), (True, f"{nm}+신호")):
        rr = lr if not use_sig else strat_r
        finals, mdds = [], []
        for i0 in starts:
            W, tw, pk, mdd = LUMP, 1.0, 1.0, 0.0
            for k in range(DAYS):
                i = i0 + k
                if is_ms[i]: W += MONTHLY
                r = rr[i]
                W *= (1 + r); tw *= (1 + r)
                pk = max(pk, tw); mdd = min(mdd, tw/pk - 1)
            finals.append(W); mdds.append(mdd)
        finals, mdds = np.array(finals), np.array(mdds)
        print(f"{tag:<16}{np.median(finals):>6.1f}억{np.percentile(finals,10):>7.1f}억{finals.min():>6.1f}억"
              f"{np.mean(finals < 8.1)*100:>7.0f}%{np.median(mdds)*100:>9.1f}%{mdds.min()*100:>6.1f}%")

# 3x+신호의 최악 여정 상세 (언제 얼마나 깨졌나)
print("\n===== 3x+신호: 방어 진입 시점에 이미 맞은 손실 (레버리지 배율 반영) =====")
sw = pd.Series(sig_lag[mask].astype(int), index=dates).diff().fillna(0)
starts_d = dates[sw == 1]
lr3 = lev_ret(3)
spx_a = spx.reindex(idx, method='ffill')
pk252 = spx_a.rolling(252, min_periods=1).max()
rows = []
for st in starts_d:
    off = spx_a.asof(st) / pk252.asof(st) - 1
    rows.append((st.date(), off))
worst5 = sorted(rows, key=lambda r: r[1])[:5]
for d, off in worst5:
    print(f"  {d} 지수 {off*100:>6.1f}% -> 3x 계좌 체감 약 {off*3*100:>6.0f}%")
