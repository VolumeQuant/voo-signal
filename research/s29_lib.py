# -*- coding: utf-8 -*-
"""29 · 30단계 공용 — 방어 자산 · 보유 자산. 신호 = 현행 룰(^NDX + HY, d=1) 그대로. QQQ 거래일 달력."""
from s34_lib import *
from s34_lib import bisect_left
from s24_lib import _read_csv

r_ = R['QQQ']
DS, ADJ = r_.ds, r_.adj
N = len(DS)
EXP = cal('QQQ').exp(CUR7)
LIST = {}
IDX = {}
for s in ('SHY', 'IEF', 'TLT', 'GLD', 'SPY', 'IWM', 'EFA', 'QQQ'):
    d_, c_, a_ = fetch_yahoo(s)
    LIST[s] = d_[0]
    IDX[s] = [x if d >= d_[0] else None for x, d in zip(ffill_lookup(dict(zip(d_, a_)), DS, None), DS)]
dd_, dv_ = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)
CI = [1.0]
for k in range(1, N):
    CI.append(CI[-1] * (1 + max(0.0, RATE[k] - 0.4) / 100 / 252))
IDX['D0'] = CI                                                   # 달러 발행어음
IDX['Z'] = [1.0] * N                                             # 현금 0%
fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
FX = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, DS, None)
FX = [f if d >= fxd[0][0] else None for f, d in zip(FX, DS)]
_, _cd = _read_csv(DATA / 'kr_cd91_monthly.csv')
CDM = {r[0]: float(r[1]) for r in _cd}
CD = [CDM.get(f"{d.year}-{d.month:02d}", CDM[max(CDM)]) for d in DS]
KI = [1.0]                                                       # 원화 발행어음(원화 지수)
for k in range(1, N):
    KI.append(KI[-1] * (1 + max(0.0, CD[k]) / 100 / 252))
IDX['KRW'] = [(ki / f) if f else None for ki, f in zip(KI, FX)]   # 달러 기준
LIST['KRW'] = next(d for d, f in zip(DS, FX) if f)
LIST['D0'] = LIST['Z'] = DS[0]
SIDE = {'D0': 0.0, 'Z': 0.0, 'KRW': 0.001, 'SHY': 0.0005, 'IEF': 0.0005, 'TLT': 0.0005, 'GLD': 0.0005, 'SPY': 0.0005, 'IWM': 0.0005, 'EFA': 0.0005, 'QQQ': 0.0005}
QSIDE = 0.0005
SMA = {k: rolling_mean([x if x is not None else 0.0 for x in v], 200) for k, v in IDX.items() if k not in ('Z',)}


def sim_def(i0, i1, comps, cost=True, filt=False, exp=None, adj=None, idx=None, sma=None):
    """룰 신호대로 QQQ ↔ 방어 묶음. comps = [(자산, 무게)] 방어 진입 때 그 무게로 나눠 방어 중 리밸런싱 없음.
    filt(D3) = 방어 중 그 자산 종가가 자기 200일선 아래면(전날 종가 판단) 달러 발행어음. 비용: QQQ 한쪽 0.05% + 자산 한쪽(ETF 0.05% · 원화 환전 0.1% · 발행어음 0)."""
    exp = exp or EXP
    adj = adj or ADJ
    idx = idx or IDX
    sma = sma or SMA
    E = 1.0
    held = exp[i0]
    v = None
    mode = None
    if held == 0:                                   # 시작일에 이미 방어 중이면 그 방어 묶음으로 시작(비용 없음)
        mode = []
        for a, w in comps:
            m_ = 'a'
            if filt and a not in ('D0', 'Z', 'KRW') and not (sma[a][i0] is not None and idx[a][i0] >= sma[a][i0]):
                m_ = 'c'
            mode.append(m_)
        v = [w for _, w in comps]
    eq = [1.0]
    for k in range(i0 + 1, i1 + 1):
        if held == 1:
            E *= adj[k] / adj[k - 1]
        else:
            for j, (a, w) in enumerate(comps):
                key = a if mode[j] == 'a' else 'D0'
                v[j] *= idx[key][k] / idx[key][k - 1]
            E = sum(v)
            if filt:
                for j, (a, w) in enumerate(comps):
                    if a in ('D0', 'Z', 'KRW'):
                        continue
                    want = 'a' if (sma[a][k - 1] is not None and idx[a][k - 1] >= sma[a][k - 1]) else 'c'
                    if want != mode[j]:
                        if cost:
                            v[j] *= 1 - SIDE[a]
                        mode[j] = want
                E = sum(v)
        tgt = exp[k - 1]
        if tgt != held:
            if tgt == 0:
                if cost:
                    E *= 1 - QSIDE
                mode = []
                for a, w in comps:
                    m_ = 'a'
                    if filt and a not in ('D0', 'Z', 'KRW') and not (sma[a][k - 1] is not None and idx[a][k - 1] >= sma[a][k - 1]):
                        m_ = 'c'
                    mode.append(m_)
                v = [E * w * (1 - (SIDE[a] if (cost and m_ == 'a') else 0.0)) for (a, w), m_ in zip(comps, mode)]
                E = sum(v)
            else:
                if cost:
                    E = sum(x * (1 - (SIDE[a] if m_ == 'a' else 0.0)) for x, (a, w), m_ in zip(v, comps, mode)) * (1 - QSIDE)
                else:
                    E = sum(v)
            held = tgt
        eq.append(E)
    return eq


def episodes_exec(exp):
    """룰 방어 [(매도 체결일, 재매수 체결일 또는 None)] (색인)."""
    out = []
    for a, b in episodes(exp):
        out.append((a + 1, b + 1 if b + 1 < len(exp) else None))
    return out
