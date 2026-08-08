# -*- coding: utf-8 -*-
"""EDA: S&P-MA200 / VIX / HY-OAS 3개 데이터의 분포·특성 + 주요 하락장별 발동 타이밍.
Step 1 (EDA) — 신호별 성능 BT는 다음 단계."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf

def fetch_close(t):
    df = yf.download(t, start='1988-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'): cl = cl.iloc[:, 0]
    return cl.dropna()

spx, vix = fetch_close('^GSPC'), fetch_close('^VIX')
hy = pd.read_parquet(r'C:\dev\claude code\eps-momentum-us\data_cache\hy_spread.parquet')['hy_spread'].dropna()
spx = spx[spx.index >= '1996-01-01']  # HY 시작 근처로 정렬(EDA 공정성)
vix_a = vix[vix.index >= '1996-01-01']

# ============ A. 분포 ============
print('===== A1. S&P vs MA200 (1996~) =====')
ma200 = spx.rolling(200).mean()
dist = (spx / ma200 - 1).dropna()
below = (dist < 0)
print(f"200일선 아래 비율: {below.mean()*100:.1f}% | 이격 분포 5/25/50/75/95%: "
      + ' '.join(f"{np.percentile(dist, q)*100:+.1f}%" for q in (5, 25, 50, 75, 95)))
# 연속 below 에피소드 길이 분포
runs, cur = [], 0
for v in below.values:
    if v: cur += 1
    elif cur: runs.append(cur); cur = 0
if cur: runs.append(cur)
runs = np.array(runs)
print(f"이탈 에피소드 {len(runs)}회 | 길이 중앙 {np.median(runs):.0f}일, 75% {np.percentile(runs,75):.0f}일, 최장 {runs.max()}일")
print(f"  15일 미만(=15일 확인이 걸러주는 휩쏘) {np.mean(runs<15)*100:.0f}% | 15일+ {np.sum(runs>=15)}회")

print('\n===== A2. VIX (1996~) =====')
print("분포 50/75/90/95/99%: " + ' '.join(f"{np.percentile(vix_a, q):.1f}" for q in (50, 75, 90, 95, 99)))
for thr in (28, 30, 33, 36, 40):
    d = (vix_a > thr)
    r, c = [], 0
    for v in d.values:
        if v: c += 1
        elif c: r.append(c); c = 0
    if c: r.append(c)
    print(f"  VIX>{thr}: 전체 {d.mean()*100:4.1f}%일 | 에피소드 {len(r):>3}회, 중앙길이 {np.median(r) if r else 0:.0f}일")

print('\n===== A3. HY-OAS (1997~) =====')
hy_e = hy[hy.index >= '1997-01-01']
print("분포 5/25/50/75/95%: " + ' '.join(f"{np.percentile(hy_e, q):.2f}" for q in (5, 25, 50, 75, 95)))
trough = hy.rolling(126).min()
for m in (0.6, 1.0, 1.5):
    raw = (((hy - trough) >= m) & (hy > hy.shift(20))).fillna(False)
    raw = raw[raw.index >= '1997-01-01']
    r, c = [], 0
    for v in raw.values:
        if v: c += 1
        elif c: r.append(c); c = 0
    if c: r.append(c)
    print(f"  트로프+{m}%p&상승중: {raw.mean()*100:4.1f}%일 | 에피소드 {len(r):>3}회, 중앙길이 {np.median(r) if r else 0:.0f}일")

# ============ B. 하락장별 발동 타이밍 ============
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

below_s = (spx < ma200).dropna()
ma_state = pd.Series(confirm_asym(below_s.values, 15, 15), index=below_s.index)
vix_state = pd.Series(confirm_asym((vix > 36).values, 2, 2), index=vix.index)
hy_raw = (((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False)
hy_state = pd.Series(confirm_asym(hy_raw.values, 5, 20), index=hy.index)

BEARS = [('1998 LTCM', '1998-07-17', '1998-08-31', -0.19),
         ('2000 닷컴', '2000-03-24', '2002-10-09', -0.49),
         ('2007 GFC', '2007-10-09', '2009-03-09', -0.57),
         ('2011 강등', '2011-04-29', '2011-10-03', -0.19),
         ('2015 위안화', '2015-05-21', '2016-02-11', -0.14),
         ('2018 Q4', '2018-09-20', '2018-12-24', -0.20),
         ('2020 COVID', '2020-02-19', '2020-03-23', -0.34),
         ('2022 인플레', '2022-01-03', '2022-10-12', -0.25),
         ('2025 관세', '2025-02-19', '2025-04-08', -0.19)]

def first_fire(state, peak, trough_plus):
    seg = state.loc[peak:trough_plus]
    hits = seg[seg]
    return hits.index[0] if len(hits) else None

def pct_off(dt, peak):
    if dt is None: return None
    pk = spx.loc[peak]
    return spx.asof(dt) / pk - 1

print('\n===== B. 하락장별 각 신호 발동 시점 (고점 대비 % 빠진 상태에서 발동했나) =====')
print(f"{'하락장':<12}{'저점깊이':>7} | {'MA200(15d)':>12} {'VIX36(2d)':>11} {'HY(5d)':>9} | 원시: {'VIX>28':>7} {'VIX>33':>7} {'HY원시':>7}")
for nm, pk, tr, depth in BEARS:
    tr_p = pd.Timestamp(tr) + pd.Timedelta(days=90)
    row = []
    for st in (ma_state, vix_state, hy_state):
        f = first_fire(st, pk, tr_p)
        row.append(f"{pct_off(f, pk)*100:+.0f}%" if f is not None else '미발동')
    raw28 = first_fire(pd.Series((vix > 28).values, index=vix.index), pk, tr_p)
    raw33 = first_fire(pd.Series((vix > 33).values, index=vix.index), pk, tr_p)
    rawhy = first_fire(hy_raw, pk, tr_p)
    row2 = [f"{pct_off(x, pk)*100:+.0f}%" if x is not None else '--' for x in (raw28, raw33, rawhy)]
    print(f"{nm:<12}{depth*100:>6.0f}% | {row[0]:>12} {row[1]:>11} {row[2]:>9} |       {row2[0]:>7} {row2[1]:>7} {row2[2]:>7}")

# ============ C. 복귀 타이밍 (저점 후 몇 % 반등 놓치고 복귀했나) ============
print('\n===== C. 하락장별 복귀 시점 (저점 대비 몇 % 반등한 뒤에야 주식 복귀했나) =====')
print(f"{'하락장':<12} | {'MA200':>8} {'VIX36':>8} {'HY':>8}  (셋 중 마지막 해제가 실제 복귀)")
for nm, pk, tr, depth in BEARS:
    tr_ts = pd.Timestamp(tr)
    low = spx.asof(tr_ts)
    outs = []
    for st in (ma_state, vix_state, hy_state):
        seg = st.loc[tr_ts:]
        fire_seg = st.loc[pd.Timestamp(pk):tr_ts]
        if not fire_seg.any():
            outs.append('--'); continue
        rel = seg[~seg]
        if len(rel) == 0:
            outs.append('미복귀'); continue
        d = rel.index[0]
        outs.append(f"+{(spx.asof(d)/low-1)*100:.0f}%")
    print(f"{nm:<12} | {outs[0]:>8} {outs[1]:>8} {outs[2]:>8}")
