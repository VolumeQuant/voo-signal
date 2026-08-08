# -*- coding: utf-8 -*-
"""맹점 감사 4건 (MA+HY, SPY 29.1년):
 1. HY 공표 1영업일 지연 반영 (실전과 동일 조건) — 잠재 look-ahead 검증
 2. 체결 지연 스트레스 (신호 후 1일 -> 2일)
 3. HY 확인일 NE/NX 스윕 (이번 세션 미검증 축)
 4. MA 계산 소스: ^GSPC(가격지수) vs SPY(배당포함) 정합"""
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

def ma_leg(src):
    ma = src.rolling(200).mean()
    b = (src < ma).dropna()
    return align(pd.Series(confirm_asym(b.values, 15, 15), index=b.index))

def hy_leg(series, ne=5, nx=20):
    raw = (((series - series.rolling(126).min()) >= 1.0) & (series > series.shift(20))).fillna(False)
    return align(pd.Series(confirm_asym(raw.values, ne, nx), index=series.index))

ret = spy.pct_change().fillna(0.0).values
cash = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252).values
mask = np.asarray(idx >= START)
dates = idx[mask]

def run(sig_full, name, lag=1):
    sig = np.concatenate(([False]*lag, sig_full[:-lag]))[mask]
    r = np.where(sig, cash[mask], ret[mask])
    eq = np.cumprod(1 + r)
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = eq[-1] ** (1/yrs) - 1
    mdd = (eq / np.maximum.accumulate(eq) - 1).min()
    print(f"  {name:<36}CAGR {cagr*100:5.2f}%  MDD {mdd*100:6.1f}%  Cal {cagr/abs(mdd):5.2f}")

MA_G = ma_leg(spx)

print("===== 1. HY 공표 지연 (실전 = 전일값만 앎) =====")
run(MA_G | hy_leg(hy), '기준: 당일값 사용 (구 백테스트)')
run(MA_G | hy_leg(hy.shift(1)), 'HY 1일 지연 (실전 조건)')
run(MA_G | hy_leg(hy.shift(2)), 'HY 2일 지연 (스트레스)')

print("\n===== 2. 체결 지연 =====")
run(MA_G | hy_leg(hy.shift(1)), '신호 다음날 체결 (기준)', lag=1)
run(MA_G | hy_leg(hy.shift(1)), '신호 이틀 뒤 체결 (스트레스)', lag=2)

print("\n===== 3. HY 확인일 NE(발동)/NX(해제) 스윕 (HY 1일 지연 조건) =====")
for ne in (3, 5, 8):
    for nx in (10, 20, 30):
        run(MA_G | hy_leg(hy.shift(1), ne, nx), f"발동{ne}일/해제{nx}일")

print("\n===== 4. MA 소스: 가격지수(^GSPC) vs SPY(배당포함) =====")
run(ma_leg(spx) | hy_leg(hy.shift(1)), 'MA on ^GSPC (기준)')
run(ma_leg(spy) | hy_leg(hy.shift(1)), 'MA on SPY')
