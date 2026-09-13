# -*- coding: utf-8 -*-
"""신호 개선 딥서치 1차 — 트렌드 leg 신규 변형 5족 전수 (2026-09-13 사용자 지시)
"현행(MA200/15 + HY)보다 수익은 높고 MDD는 낮은 조건" 탐색.

★탐색 공간 제한 (기각 이력 준수):
  - MA 기간x확인 격자(100~300 x 5~25) = 닫힘(MA_GRID_STABILITY: 식별 불가 실증)
  - 3번째 leg(브레드스·VIX·실업률·속도) = 기각(LEG_ATTRIBUTION)
  - 서킷브레이커·HY 속도·VIX = 기각(FAST_CRASH_REJECTION), HY NX 튜닝 = 금지
  → 여기서는 '같은 MA200 트렌드 leg의 판정 방식 변형'만 본다 (신규 지표 0).

후보 5족:
  A. 버퍼 밴드: below = px < ma*(1-b) / 복귀 raw = px > ma  (b = 0.25/0.5/1/2%)
  B. 기울기 게이트: below AND ma하락(ma < ma[21일전])  + slope-only 변형
  C. 비대칭 확인일: 진입 15 고정, 복귀 5/10/20/25 (기존 격자는 대칭만)
  D. 12개월 모멘텀(TSMOM): below = px < px[252일전]  단독 / MA와 AND / OR
  E. V자 조기복귀: 방어 중 px>ma AND 60일 신고가면 확인일 무시 즉시 복귀

판정(사전 등록): 50/50 포트(1999-04~, 슬리브 분리, HY 공용, 익일체결, 현금=T-bill).
1차 통과 기준 = CAGR >= 현행 AND MDD <= 현행 (둘 다). 통과자만 2차 배터리
(절단 ~2019/~2024·반반·롤링 5년·인접 셀·헛방어 수)로 보낸다.
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'):
        c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
hy = pd.read_csv(r'C:\dev\claude-code\voo-signal\hy_history.csv',
                 parse_dates=['date']).set_index('date')['hy'].dropna()
HY_RAW = (((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False)

def hysteresis(raw, n_on, n_off, override_off=None):
    """override_off: bool Series — True면 확인일 무시 즉시 해제 (E족용)."""
    on = off = 0; st = False; out = []
    ov = override_off.values if override_off is not None else None
    for i, v in enumerate(raw.values):
        on = on + 1 if v else 0
        off = 0 if v else off + 1
        if not st and on >= n_on:
            st = True
        elif st and (off >= n_off or (ov is not None and not v and ov[i])):
            st = False
        out.append(st)
    return pd.Series(out, index=raw.index)

def sleeve_states(sig_src, variant, p):
    """variant별 MA-leg 방어상태 Series (신호지수 캘린더)."""
    ma = sig_src.rolling(200).mean()
    if variant == 'base':
        return hysteresis((sig_src < ma).dropna(), 15, 15)
    if variant == 'A':      # 버퍼 밴드 b%
        raw = (sig_src < ma * (1 - p / 100)).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'B':      # 기울기 AND
        raw = ((sig_src < ma) & (ma < ma.shift(21))).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'B2':     # slope-only
        raw = (ma < ma.shift(21)).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'C':      # 비대칭 복귀 p일
        return hysteresis((sig_src < ma).dropna(), 15, p)
    if variant == 'D':      # TSMOM 단독
        raw = (sig_src < sig_src.shift(252)).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'D_AND':
        raw = ((sig_src < ma) & (sig_src < sig_src.shift(252))).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'D_OR':
        raw = ((sig_src < ma) | (sig_src < sig_src.shift(252))).dropna()
        return hysteresis(raw, 15, 15)
    if variant == 'E':      # V자 조기복귀
        raw = (sig_src < ma).dropna()
        hi60 = (sig_src >= sig_src.rolling(60).max()).reindex(raw.index).fillna(False)
        return hysteresis(raw, 15, 15, override_off=hi60)
    raise ValueError(variant)

def portfolio(variant, p=None, start='1999-04-01', end=None):
    """50/50 슬리브 분리 + HY 공용. 반환: (CAGR%, MDD%, Calmar, 방어에피소드수)"""
    legs = {}
    epis = 0
    for etf, src in [(spy, spx), (qqq, ndx)]:
        cal = etf.index
        ret = etf.pct_change().fillna(0.0)
        cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
        ma_st = sleeve_states(src, variant, p)
        A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
        hy_st = A(hysteresis(HY_RAW, 5, 20))
        dfn = (A(ma_st) | hy_st)
        sig = dfn.shift(1).fillna(False).astype(bool)
        legs[id(etf)] = pd.Series(np.where(sig, cash, ret), index=cal)
        d = dfn.astype(int).diff().fillna(0)
        epis += int((d == 1).sum())
    cal = qqq.index
    m = (cal >= start) & ((cal <= end) if end else True)
    dates = cal[m]
    port = 0.5 * legs[id(spy)].reindex(dates).fillna(0) + 0.5 * legs[id(qqq)].reindex(dates).fillna(0)
    eq = (1 + port).cumprod()
    yrs = (dates[-1] - dates[0]).days / 365.25
    cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
    mdd = (eq / eq.cummax() - 1).min() * 100
    return cagr, mdd, cagr / abs(mdd), epis

CANDS = [('base', None)] + \
    [('A', b) for b in (0.25, 0.5, 1.0, 2.0)] + \
    [('B', None), ('B2', None)] + \
    [('C', c) for c in (5, 10, 20, 25)] + \
    [('D', None), ('D_AND', None), ('D_OR', None), ('E', None)]

print('=== 1차 전수 (50/50 포트, 1999-04~, 익일체결, T-bill) ===')
base = None
rows = []
for v, p in CANDS:
    cagr, mdd, cal, ep = portfolio(v, p)
    tag = f'{v}' + (f'({p})' if p is not None else '')
    if v == 'base':
        base = (cagr, mdd, cal)
    ok = '' if v == 'base' else ('  ★통과' if (cagr >= base[0] and mdd >= base[1]) else '')
    rows.append((tag, cagr, mdd, cal, ep, ok))
    print(f'{tag:10s} CAGR {cagr:6.2f}%  MDD {mdd:6.1f}%  Calmar {cal:5.2f}  방어 {ep:3d}회{ok}')
print(f"\n기준(현행): CAGR {base[0]:.2f}% / MDD {base[1]:.1f}% — 통과 = 둘 다 개선")
