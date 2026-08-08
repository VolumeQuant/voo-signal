# -*- coding: utf-8 -*-
"""2033 EXIT 플랜 시뮬레이션: 목돈 3.2억 + 월 583만 적립, 7년(84개월).
역사상 모든 7년 시작점(1997-07~2019-08, 분기 스텝)에서:
  A: 항상 100% 주식 (그냥 적립)
  B: 방어신호(현행 MA+VIX+HY) 현금전환
  B2: MA+HY
  C: B + 글라이드 (6년차 70% / 7년차 40% 상한)
  C2: A + 글라이드만 (신호 없이)
지표: 최종자산 분포(중앙/하위10%/최악), 원금(8.1억) 미달 확률, 여정 MDD."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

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

ma200 = spx.rolling(200).mean()
below = (spx < ma200).dropna()
MA = align(pd.Series(confirm_asym(below.values, 15, 15), index=below.index))
VX = align(pd.Series(confirm_asym((vix > 36).values, 2, 2), index=vix.index))
HY1 = align(pd.Series(confirm_asym((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False).values, 5, 20), index=hy.index))

SIG_CUR = MA | VX | HY1          # 현행
SIG_MAHY = MA | HY1              # MA+HY
ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values

LUMP = 3.2       # 억
MONTHLY = 0.7 / 12  # 억 (연 7천만 / 12 = 583.3만)
YEARS = 7
DAYS = int(252 * YEARS)

# 월 첫 거래일 플래그
month_key = np.array([d.year * 12 + d.month for d in idx])
is_month_start = np.concatenate(([False], month_key[1:] != month_key[:-1]))

start_candidates = np.where(np.asarray(idx >= '1997-07-01'))[0]
starts = [i for i in start_candidates[::63] if i + DAYS < len(idx)]

def simulate(i0, sig_full, glide=False, use_sig=True):
    """일별 근사: W *= 1 + w_eq*ret + (1-w_eq)*cash. w_eq = (신호 boost? 1:0) x 글라이드 상한."""
    sig = np.concatenate(([False], sig_full[:-1]))  # 전일 신호
    W = LUMP
    peak_tw, tw, mdd = 1.0, 1.0, 0.0
    for k in range(DAYS):
        i = i0 + k
        if is_month_start[i]:
            W += MONTHLY
        yr = k / 252
        cap = 1.0
        if glide:
            cap = 0.7 if yr >= 5 else 1.0
            if yr >= 6: cap = 0.4
        w_eq = cap if (not use_sig or not sig[i]) else 0.0
        r = w_eq * ret[i] + (1 - w_eq) * cash[i]
        W *= (1 + r)
        tw *= (1 + r)
        peak_tw = max(peak_tw, tw)
        mdd = min(mdd, tw / peak_tw - 1)
    return W, mdd

STRATS = {
    'A: 그냥 적립(100% 주식)': dict(sig=SIG_CUR, use_sig=False, glide=False),
    'B: 방어신호(현행)': dict(sig=SIG_CUR, use_sig=True, glide=False),
    'B2: 방어신호(MA+HY)': dict(sig=SIG_MAHY, use_sig=True, glide=False),
    'C: 신호+글라이드': dict(sig=SIG_CUR, use_sig=True, glide=True),
    'C2: 글라이드만': dict(sig=SIG_CUR, use_sig=False, glide=True),
}

total_in = LUMP + MONTHLY * 12 * YEARS
print(f"투입 원금 합계: {total_in:.2f}억 (목돈 {LUMP} + 적립 {MONTHLY*12*YEARS:.2f})")
print(f"7년 시작점 {len(starts)}개 ({idx[starts[0]].date()} ~ {idx[starts[-1]].date()})\n")
print(f"{'전략':<22}{'중앙값':>7}{'하위10%':>8}{'최악':>7}{'원금미달':>8}{'여정MDD중앙':>10}{'최악MDD':>8}")
for nm, cfg in STRATS.items():
    finals, mdds = [], []
    for i0 in starts:
        W, mdd = simulate(i0, cfg['sig'], cfg['glide'], cfg['use_sig'])
        finals.append(W); mdds.append(mdd)
    finals, mdds = np.array(finals), np.array(mdds)
    print(f"{nm:<22}{np.median(finals):>6.1f}억{np.percentile(finals,10):>7.1f}억{finals.min():>6.1f}억"
          f"{np.mean(finals < total_in)*100:>7.0f}%{np.median(mdds)*100:>9.1f}%{mdds.min()*100:>7.1f}%")

# 최악 시작점이 언제였는지 (B 기준)
print('\n===== 시작 시점별 최종자산 (일부, B: 방어신호) =====')
rows = []
for i0 in starts:
    Wa, _ = simulate(i0, SIG_CUR, False, False)
    Wb, _ = simulate(i0, SIG_CUR, False, True)
    Wc, _ = simulate(i0, SIG_CUR, True, True)
    rows.append((idx[i0].date(), Wa, Wb, Wc))
worst = sorted(rows, key=lambda r: r[1])[:5]
best = sorted(rows, key=lambda r: -r[1])[:3]
print("최악 5개 시작점(그냥적립 기준):  시작일 | A그냥 | B신호 | C신호+글라이드")
for d, a, b, c in worst:
    print(f"  {d} | {a:5.1f}억 | {b:5.1f}억 | {c:5.1f}억")
print("최고 3개 시작점:")
for d, a, b, c in best:
    print(f"  {d} | {a:5.1f}억 | {b:5.1f}억 | {c:5.1f}억")
