# -*- coding: utf-8 -*-
"""VOO buy&hold vs 현행 방어신호(MA200 15d / VIX36 2d / HY-OAS +1.0 5d,20d) 현금전환 백테스트.
production daily_runner.py 로직 정확 복제. 신호는 전일 종가 확정 -> 익일 수익률부터 적용 (look-ahead 없음).
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd
import numpy as np
import yfinance as yf

# ---------- 데이터 ----------
def fetch_close(ticker, start='1990-01-01', auto_adjust=True):
    df = yf.download(ticker, start=start, auto_adjust=auto_adjust, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'):
        cl = cl.iloc[:, 0]
    return cl.dropna()

voo = fetch_close('VOO')                      # 총수익(배당 재투자, auto_adjust)
spx = fetch_close('^GSPC')                    # 신호용 (production과 동일)
vix = fetch_close('^VIX')
hy = pd.read_parquet(r'C:\dev\claude code\eps-momentum-us\data_cache\hy_spread.parquet')['hy_spread'].dropna()
try:
    irx = fetch_close('^IRX')                 # 13주 T-bill 연이율(%) — 현금 수익 시나리오용
except Exception:
    irx = None

print(f"VOO {voo.index[0].date()}~{voo.index[-1].date()} ({len(voo)}일)")
print(f"SPX {spx.index[0].date()}~ / VIX {vix.index[0].date()}~ / HY {hy.index[0].date()}~")

# ---------- 신호 (production 복제) ----------
def confirm_sym(raw, n):
    """_confirm_regime: 진입/퇴출 n일 연속 히스테리시스. raw: bool Series -> state Series"""
    state, sd, sb = False, 0, 0
    out = []
    for d in raw.values:
        if d:
            sd += 1; sb = 0
        else:
            sb += 1; sd = 0
        if not state and sd >= n:
            state = True
        elif state and sb >= n:
            state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

def confirm_asym(raw, ne, nx):
    """_confirm_asym: 진입 ne일 / 퇴출 nx일."""
    state, sd, sb = False, 0, 0
    out = []
    for d in raw.values:
        sd = sd + 1 if d else 0
        sb = 0 if d else sb + 1
        if not state and sd >= ne:
            state = True
        elif state and sb >= nx:
            state = False
        out.append(state)
    return pd.Series(out, index=raw.index)

# leg 1: SPX < MA200, 15/15
ma200 = spx.rolling(200).mean()
below = (spx < ma200).dropna()
ma_def = confirm_sym(below, 15)

# leg 2: VIX > 36, 2/2
vix_def = confirm_sym((vix > 36.0), 2)

# leg 3: HY-OAS - 126d rolling min >= 1.0 AND oas > oas 20d ago, 5/20
trough = hy.rolling(126).min()
hy_raw = ((hy - trough) >= 1.0) & (hy > hy.shift(20))
hy_def = confirm_asym(hy_raw.fillna(False), 5, 20)

# VOO 캘린더로 정렬 (각 leg 상태를 ffill), OR 결합
idx = voo.index
def align(s):
    return s.reindex(idx, method='ffill').fillna(False).astype(bool)
MA, VX, HYD = align(ma_def), align(vix_def), align(hy_def)
defense = MA | VX | HYD

# ---------- 리턴 ----------
ret = voo.pct_change().fillna(0.0)
sig = defense.shift(1).fillna(False)          # 전일 종가 신호 -> 오늘 수익률에 적용
# 현금수익: 0% / T-bill
if irx is not None:
    cash_d = (irx.reindex(idx, method='ffill').fillna(0) / 100 / 252)
else:
    cash_d = pd.Series(0.0, index=idx)

strat0 = np.where(sig, 0.0, ret)              # 현금 0%
strat_tb = np.where(sig, cash_d, ret)         # 현금 T-bill
strat0 = pd.Series(strat0, index=idx)
strat_tb = pd.Series(strat_tb, index=idx)

def stats(r, name):
    eq = (1 + r).cumprod()
    yrs = (idx[-1] - idx[0]).days / 365.25
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    dd = eq / eq.cummax() - 1
    mdd = dd.min()
    calmar = cagr / abs(mdd) if mdd != 0 else np.nan
    vol = r.std() * np.sqrt(252)
    return dict(name=name, total=eq.iloc[-1] - 1, cagr=cagr, mdd=mdd, calmar=calmar, vol=vol, eq=eq, dd=dd)

bh = stats(ret, 'VOO 매수후보유')
s0 = stats(strat0, '방어신호(현금0%)')
stb = stats(strat_tb, '방어신호(현금T-bill)')

print('\n===== 전체 기간 =====')
print(f"{'전략':<22}{'누적':>10}{'CAGR':>8}{'MDD':>8}{'Calmar':>8}{'변동성':>8}")
for s in (bh, s0, stb):
    print(f"{s['name']:<20}{s['total']*100:>9.1f}%{s['cagr']*100:>7.2f}%{s['mdd']*100:>7.1f}%{s['calmar']:>8.2f}{s['vol']*100:>7.1f}%")

# 현금 체류 & 전환 횟수
n_def = int(sig.sum())
flips = int((sig != sig.shift(1).fillna(False)).sum())
episodes = flips // 2 + (1 if sig.iloc[-1] and flips % 2 else 0)
print(f"\n현금 체류: {n_def}일 / {len(sig)}일 ({n_def/len(sig)*100:.1f}%), 방어 진입 횟수: {(sig & ~sig.shift(1).fillna(False)).sum()}회")

# 방어 에피소드 상세
sw = sig.astype(int).diff().fillna(0)
starts = idx[sw == 1]
ends = list(idx[sw == -1])
print('\n===== 방어(현금) 에피소드 =====')
print(f"{'진입':<12}{'복귀':<12}{'일수':>5}{'그동안 VOO':>11}{'사유(진입일)':>14}")
for st in starts:
    en = next((e for e in ends if e > st), None)
    seg = ret.loc[st:en] if en is not None else ret.loc[st:]
    voo_chg = (1 + seg).prod() - 1
    en_s = en.date() if en is not None else '진행중'
    reasons = []
    if MA.shift(1).loc[st]: reasons.append('MA200')
    if VX.shift(1).loc[st]: reasons.append('VIX')
    if HYD.shift(1).loc[st]: reasons.append('HY')
    print(f"{str(st.date()):<12}{str(en_s):<12}{(len(seg)):>5}{voo_chg*100:>10.1f}%   {'+'.join(reasons)}")

# 주요 하락장별 비교 (VOO 고점->저점 에피소드)
print('\n===== 주요 하락 구간별 MDD 비교 (현금0% 기준) =====')
bears = [('2011 미국신용강등', '2011-04-29', '2012-03-01'),
         ('2015-16 위안화쇼크', '2015-05-20', '2016-07-01'),
         ('2018Q4', '2018-09-20', '2019-05-01'),
         ('2020 COVID', '2020-02-19', '2020-08-31'),
         ('2022 인플레', '2022-01-03', '2023-06-30'),
         ('2025 관세쇼크', '2025-02-19', '2025-12-31'),
         ('2026 여름', '2026-06-01', '2026-08-07')]
for nm, a, b in bears:
    try:
        r_b = ret.loc[a:b]; r_s = strat0.loc[a:b]
        if len(r_b) == 0: continue
        eb = (1+r_b).cumprod(); es = (1+r_s).cumprod()
        mb = (eb/eb.cummax()-1).min(); ms = (es/es.cummax()-1).min()
        tb_ = eb.iloc[-1]-1; ts_ = es.iloc[-1]-1
        print(f"{nm:<18} VOO MDD {mb*100:>6.1f}% -> 전략 {ms*100:>6.1f}%  | 구간수익 VOO {tb_*100:>6.1f}% vs 전략 {ts_*100:>6.1f}%")
    except Exception as e:
        print(nm, 'skip', e)

# 연도별
print('\n===== 연도별 수익률 (VOO vs 방어신호 현금0%) =====')
yr_b = (1+ret).groupby(idx.year).prod()-1
yr_s = (1+strat0).groupby(idx.year).prod()-1
for y in yr_b.index:
    d = (yr_s[y]-yr_b[y])*100
    flag = ' <<<' if abs(d) > 3 else ''
    print(f"{y}: VOO {yr_b[y]*100:>7.1f}%  전략 {yr_s[y]*100:>7.1f}%  차이 {d:>+6.1f}%p{flag}")
