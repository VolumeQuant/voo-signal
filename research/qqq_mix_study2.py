# -*- coding: utf-8 -*-
"""QQQ 혼합 연구 2 — 신호 소스 해부 + 표본 의존성
[A] SIG_S(SPX)와 SIG_N(NDX) 에피소드 dates 차이 + 어느 사건이 MDD 차이를 만드나
[B] SIG_B(SPX|NDX) 로 [1][5] 재실행 (혼합비별)
[C] 1999 거품 절단: 2000-01 시작으로 전 기간 재측정 (QQQ 1999년 +80% 제외)
[D] 1985-1999 NDX 프록시 스트레스 (MA200/15만, 배당無·현금0%): 1987 급락 포함
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import pandas as pd, numpy as np, yfinance as yf
pd.set_option('future.no_silent_downcasting', True)

START = '1999-04-01'
FEE_ADJ = 0.0012 / 252

def px(t):
    c = yf.download(t, start='1985-01-01', auto_adjust=True, progress=False, threads=2)['Close']
    if hasattr(c, 'columns'): c = c.iloc[:, 0]
    return c.dropna()

spy, qqq, spx, ndx, irx = px('SPY'), px('QQQ'), px('^GSPC'), px('^NDX'), px('^IRX')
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

cal = spy.index.intersection(qqq.index)
A = lambda s: s.reindex(cal, method='ffill').fillna(False).astype(bool)
rs = spy.pct_change().reindex(cal).fillna(0.0)
rq = (qqq.pct_change().reindex(cal).fillna(0.0) - FEE_ADJ)
cash = irx.reindex(cal, method='ffill').fillna(0) / 100 / 252
m = cal >= START

HY = A(hysteresis((((hy - hy.rolling(126).min()) >= 1.0) & (hy > hy.shift(20))).fillna(False), 5, 20))
MA_S = A(hysteresis((spx < spx.rolling(200).mean()).dropna(), 15, 15))
MA_N = A(hysteresis((ndx < ndx.rolling(200).mean()).dropna(), 15, 15))
SIG_S, SIG_N, SIG_B = MA_S | HY, MA_N | HY, MA_S | MA_N | HY

def episodes(sig, label):
    s = sig.shift(1).fillna(False).astype(bool)[m].astype(int)
    sw = s.diff().fillna(s.iloc[0])
    starts = list(cal[m][sw == 1]); ends = list(cal[m][sw == -1])
    print(f"  {label}: {len(starts)}회")
    return [(st, next((e for e in ends if e > st), None)) for st in starts]

print("[A] 에피소드 비교")
epS = episodes(SIG_S, 'SPX 신호')
epN = episodes(SIG_N, 'NDX 신호')
print("  NDX 신호에만 있거나 시기가 크게 다른 구간(±10일 매칭 실패):")
for st, en in epN:
    match = any(abs((st - s2).days) <= 10 for s2, _ in epS)
    if not match:
        seg_q = rq[m].loc[st:en] if en is not None else rq[m].loc[st:]
        print(f"    NDX만: {st.date()} ~ {en.date() if en else '진행중'}  그동안 QQQ {((1+seg_q).prod()-1)*100:+.1f}%")
for st, en in epS:
    match = any(abs((st - s2).days) <= 10 for s2, _ in epN)
    if not match:
        seg_q = rq[m].loc[st:en] if en is not None else rq[m].loc[st:]
        print(f"    SPX만: {st.date()} ~ {en.date() if en else '진행중'}  그동안 QQQ {((1+seg_q).prod()-1)*100:+.1f}%")
# 진입 시차 (매칭되는 에피소드)
print("  매칭 에피소드 진입일 차이 (NDX - SPX, 음수 = NDX가 빠름):")
for st, en in epS:
    cand2 = [s2 for s2, _ in epN if abs((st - s2).days) <= 45]
    if cand2:
        d = (min(cand2, key=lambda x: abs((st - x).days)) - st).days
        if d != 0: print(f"    {st.date()}: {d:+d}일")

def mix_ret(w, sig=None):
    base = w * rq + (1 - w) * rs
    if sig is None: return base[m]
    s = sig.shift(1).fillna(False).astype(bool)
    return pd.Series(np.where(s[m], cash[m], base[m]), index=cal[m])

def stats(r):
    eq = (1 + r).cumprod()
    yrs = (r.index[-1] - r.index[0]).days / 365.25
    return (eq.iloc[-1] ** (1/yrs) - 1) * 100, ((eq/eq.cummax()-1).min()) * 100

# MDD 발생 시점 확인
for nm, sig in [('SPX', SIG_S), ('NDX', SIG_N), ('SPX|NDX', SIG_B)]:
    r = mix_ret(0.5, sig)
    eq = (1 + r).cumprod(); dd = eq / eq.cummax() - 1
    print(f"  50%혼합+{nm}: MDD {dd.min()*100:.1f}% 발생일 {dd.idxmin().date()}")

print("\n[B] SPX|NDX 신호로 혼합비별 전 기간 + 7년 플랜")
print(f"{'QQQ비중':>7} | {'CAGR':>7}{'MDD':>8} | 플랜 중앙/하위10/최악/여정MDD최악")
LUMP, MONTHLY, DAYS = 3.2, 0.7/12, int(252*7)
month_key = np.array([d.year*12 + d.month for d in cal])
is_ms = np.concatenate(([False], month_key[1:] != month_key[:-1]))
cand = np.where(np.asarray(cal >= START))[0]
starts = [i for i in cand[::63] if i + DAYS < len(cal)]
sigB = SIG_B.shift(1).fillna(False).astype(bool).values
for w in (0, 0.25, 0.5, 0.75, 1.0):
    c, d = stats(mix_ret(w, SIG_B))
    base = (w*rq + (1-w)*rs).values
    finals, mdds = [], []
    for i0 in starts:
        Wv, tw, pk, md = LUMP, 1.0, 1.0, 0.0
        for k in range(DAYS):
            i = i0 + k
            if is_ms[i]: Wv += MONTHLY
            r_ = cash.iloc[i] if sigB[i] else base[i]
            Wv *= 1+r_; tw *= 1+r_
            pk = max(pk, tw); md = min(md, tw/pk-1)
        finals.append(Wv); mdds.append(md*100)
    f = np.array(finals)
    print(f"{w*100:6.0f}% | {c:6.2f}%{d:7.1f}% | {np.median(f):5.1f} / {np.percentile(f,10):5.1f} / {f.min():4.1f}억 / {min(mdds):6.1f}%")

print("\n[C] 1999 거품 절단 — 2000-01-03 시작 (QQQ 최악 진입점)")
m2 = cal >= '2000-01-03'
for nm, sig in [('SPX', SIG_S), ('SPX|NDX', SIG_B)]:
    for w in (0, 0.25, 0.5, 1.0):
        base = w*rq + (1-w)*rs
        s = sig.shift(1).fillna(False).astype(bool)
        r = pd.Series(np.where(s[m2], cash[m2], base[m2]), index=cal[m2])
        c, d = stats(r)
        print(f"    {nm:<8} QQQ{w*100:3.0f}%: CAGR {c:5.2f}%  MDD {d:6.1f}%")
    bh = pd.Series((w*rq + (1-w)*rs)[m2], index=cal[m2])

print("\n[D] 1985-1999 NDX 스트레스 (가격지수, MA200/15만, 현금 0%)")
nd = ndx.loc['1985-10-01':'1999-12-31']
sp8 = spx.loc['1985-10-01':'1999-12-31']
rn = nd.pct_change().fillna(0.0)
for src, nm in [(nd, 'NDX MA200'), (sp8, 'SPX MA200')]:
    st_ = hysteresis((src < src.rolling(200).mean()).dropna(), 15, 15)
    sg = st_.reindex(nd.index, method='ffill').fillna(False).astype(bool).shift(1).fillna(False)
    r = pd.Series(np.where(sg, 0.0, rn), index=nd.index).loc['1986-08-01':]
    b = rn.loc['1986-08-01':]
    e1, e0 = (1+r).cumprod(), (1+b).cumprod()
    yrs = (r.index[-1]-r.index[0]).days/365.25
    print(f"    {nm}: 방어 CAGR {(e1.iloc[-1]**(1/yrs)-1)*100:5.2f}% MDD {((e1/e1.cummax()-1).min())*100:6.1f}%"
          f"  (B&H {(e0.iloc[-1]**(1/yrs)-1)*100:.2f}% / {((e0/e0.cummax()-1).min())*100:.1f}%)")
    # 1987 블록
    r87 = r.loc['1987-01-01':'1988-12-31']; e87 = (1+r87).cumprod()
    b87 = b.loc['1987-01-01':'1988-12-31']; eb87 = (1+b87).cumprod()
    print(f"      1987-88: 방어 {((e87.iloc[-1]-1))*100:+.1f}%/{((e87/e87.cummax()-1).min())*100:.1f}%  B&H {(eb87.iloc[-1]-1)*100:+.1f}%/{((eb87/eb87.cummax()-1).min())*100:.1f}%")
