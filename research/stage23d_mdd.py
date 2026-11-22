# -*- coding: utf-8 -*-
"""23d. 23c 세 구조(기준 / S1 T=12 ISA / ISA 항상 2배)의 낙폭 -> STAGE23D_MDD.md
전체 계좌 = ISA 몫(비중 w) + 해외 몫(1−w, 항상 QQQM 룰). 실제 역사 MDD(원화 · 달러 병기) · 2022-01~2023-06 창 낙폭 · 22단계 C 경로 1,000개 MDD 분포(달러, 환산) · 7년 적립 최악 비율(부트스트랩).
사용: py -3.11 -B stage23d_mdd.py [--sample]"""
import datetime as dt
import json
import math
import random
import sys
import time
from collections import deque
from mahy_lib import *

SAMPLE = '--sample' in sys.argv
T0 = time.time()
D = dt.date
A_, hd, hv, sig = load_all()
START_QLD, W2011, START_QQQ, START_SPY = D(2006, 6, 21), D(2011, 9, 1), D(1999, 4, 1), D(1997, 7, 1)
MONTH, SEED = 21, 20261110
N_C = 5 if SAMPLE else 1000
BLOCK, YEARS, HY_FLOOR = 252, 27, 1.0
WEIGHTS = [0.41, 0.58]           # ISA 몫 비중: 7년 말 원금 기준 2억/4.83억 = 41% · 처음 5년 4,000/6,900만 = 58%
EVT = (D(2022, 1, 1), D(2023, 6, 30))
STRUCT = ['기준: ISA 1배 + 해외 QQQM', 'S1 T=12: ISA 복귀 후 12개월 2배 + 해외 QQQM', 'ISA 항상 2배 + 해외 QQQM']


# ---------------------------------------------------------------- 공통
def rmin(vals, n):
    out = [None] * len(vals)
    dq = deque()
    for i, v in enumerate(vals):
        while dq and vals[dq[-1]] >= v:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - n:
            dq.popleft()
        if i >= n - 1:
            out[i] = vals[dq[0]]
    return out


def hy_state_list(vals, win=126, margin=1.0, ne=5, nx=20, lag=20):
    tr = rmin(vals, win)
    raw = [False if (tr[i] is None or i < lag) else ((v - tr[i]) >= margin and v > vals[i - lag]) for i, v in enumerate(vals)]
    return confirm_asym(raw, ne, nx)


def ma_state_list(close, ma=200, S=15, B=15):
    m = rolling_mean(close, ma)
    below = [(c < mm) if mm is not None else False for c, mm in zip(close, m)]
    st = confirm_asym(below, S, B)
    return [s if mm is not None else False for s, mm in zip(st, m)]


def q(vals, p):
    s = sorted(vals)
    k = (len(s) - 1) * p
    f, c = int(math.floor(k)), int(math.ceil(k))
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


def overlay_s1(exp01, T, m_hi=2):
    out, prev, since = [], None, None
    for e in exp01:
        if e == 0:
            out.append(0); prev = 0
            continue
        if prev == 0:
            since = 0
        elif prev == 1 and since is not None:
            since += 1
        out.append(m_hi if (since is not None and since < T * MONTH) else 1)
        prev = 1
    return out


def leg_returns(r1, r2, heldm):
    """heldm[k] = k 종가 확정 신호(목표 배수). k+1 종가 체결 → 수익 날 k 의 레그 수익 = heldm[k−2] 상품의 k 수익률(mahy simulate 와 동일 지연)."""
    out = [0.0]
    for k in range(1, len(heldm)):
        h = heldm[k - 2] if k >= 2 else heldm[0]
        out.append(r1[k] if h == 1 else (r2[k] if h == 2 else 0.0))
    return out


def portfolio(rI, rO, w, rb_idx):
    """두 레그 일간 수익률 → 전체 계좌 평가액(시작 1, ISA 비중 w, rb_idx 날 종가에 리밸런스). 비용 0."""
    VI, VO = w, 1 - w
    eq = [1.0]
    rb = set(rb_idx)
    for k in range(1, len(rI)):
        VI *= 1 + rI[k]; VO *= 1 + rO[k]
        tot = VI + VO
        if k in rb:
            VI, VO = tot * w, tot * (1 - w)
        eq.append(tot)
    return eq


def window_dd(dates, eq, d0, d1):
    """창 안 낙폭(창 시작 기준 러닝피크) · 창 수익 · 저점 날짜."""
    ii = [i for i, d in enumerate(dates) if d0 <= d <= d1]
    peak, mdd, low = eq[ii[0]], 0.0, dates[ii[0]]
    for i in ii:
        peak = max(peak, eq[i])
        dd = eq[i] / peak - 1
        if dd < mdd:
            mdd, low = dd, dates[i]
    return mdd, eq[ii[-1]] / eq[ii[0]] - 1, low


# ---------------------------------------------------------------- 실제 역사 (QLD 달력 2006-06-21~)
fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD, QADJ = A_['QLD'].dates, A_['QLD'].adj
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
ndx = ffill_lookup(dict(zip(A_['^NDX'].dates, A_['^NDX'].close)), QD, None)
qpos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
QQQ_USD = [A_['QQQ'].adj[qpos[d]] for d in QD]
QQQ_KRW = [a * f for a, f in zip(QQQ_USD, FXC)]
ISA2 = [1.0]
for i in range(1, len(QD)):
    rn = ndx[i] / ndx[i - 1] - 1
    rnk = ndx[i] * FXC[i] / (ndx[i - 1] * FXC[i - 1]) - 1
    rq = QADJ[i] / QADJ[i - 1] - 1
    ISA2.append(ISA2[-1] * (1 + 2 * rnk + (rq - 2 * rn)))
idx_d, idx_c = sig['^NDX']
MS = ma_states(idx_d, idx_c)
HS = hy_states(hd, hv)
ma_def = ffill_lookup({d: v[1] for d, v in MS.items()}, QD, False)
hy_def = ffill_lookup({d: v[1] for d, v in HS.items()}, QD, False)
EXP01 = [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]
HELD = {'B': EXP01, 'S12': overlay_s1(EXP01, 12), 'A2': [2 * e for e in EXP01]}      # 신호일 값 → leg_returns 가 하루 밀어 체결
ret = lambda P: [0.0] + [P[k] / P[k - 1] - 1 for k in range(1, len(P))]
R_KRW = {1: ret(QQQ_KRW), 2: ret(ISA2)}
R_USD = {1: ret(QQQ_USD), 2: ret(QADJ)}
LEG_O = {'KRW': leg_returns(R_KRW[1], None, HELD['B']), 'USD': leg_returns(R_USD[1], None, HELD['B'])}
LEG_I = {(key, cur): leg_returns(R[1], R[2], HELD[key]) for key in HELD for cur, R in (('KRW', R_KRW), ('USD', R_USD))}
MONTH_END_ALL = [i for i in range(len(QD) - 1) if QD[i].month != QD[i + 1].month]


def hist(start):
    i0 = next(i for i, d in enumerate(QD) if d >= start)
    ds = QD[i0:]
    rb = [m - i0 for m in MONTH_END_ALL if m >= i0]
    out = {}
    for key, nm in zip(('B', 'S12', 'A2'), STRUCT):
        for w in ([0.41] if key == 'B' else WEIGHTS):
            row = {}
            for cur in ('KRW', 'USD'):
                rI = LEG_I[(key, cur)][i0:]; rO = LEG_O[cur][i0:]
                eq = portfolio(rI, rO, w, rb)
                m = metrics(ds, eq)
                dd, r_, low = window_dd(ds, eq, *EVT)
                row[cur] = {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'uw': m['uw_years'], 'evt_dd': dd, 'evt_ret': r_, 'evt_low': low}
            out[(key, w)] = row
    return ds, out


HIST = {'2006-06-21~': hist(START_QLD), '2011-09-01~': hist(W2011)}
# 환율 창 정보
i_evt = [i for i, d in enumerate(QD) if EVT[0] <= d <= EVT[1]]
fx0, fx1, fxmax = FXC[i_evt[0]], FXC[i_evt[-1]], max(FXC[i] for i in i_evt)
# 2022 창 룰 매매 (체결일)
trades_evt = [(QD[k + 1], HELD['B'][k - 1], HELD['B'][k]) for k in i_evt if 0 < k < len(QD) - 1 and HELD['B'][k] != HELD['B'][k - 1]]
s12_evt = [(QD[k + 1], HELD['S12'][k - 1], HELD['S12'][k]) for k in i_evt if 0 < k < len(QD) - 1 and HELD['S12'][k] != HELD['S12'][k - 1]]
print(f"실측 완료 {time.time()-T0:.1f}초")

# ---------------------------------------------------------------- 22단계 C 경로 (QQQ 달러 · 환산 2배 · 환율 없음)
def path_inputs(sym, start):
    ds, adj = A_[sym].slice(start)
    idx_d_, idx_c_ = sig[SIGNAL_INDEX[sym]]
    ic = ffill_lookup(dict(zip(idx_d_, idx_c_)), ds, None)
    hy = ffill_lookup(dict(zip(hd, hv)), ds, None)
    return ([adj[i] / adj[i - 1] - 1 for i in range(1, len(ds))], [ic[i] / ic[i - 1] - 1 for i in range(1, len(ds))],
            [hy[i] - hy[i - 1] for i in range(1, len(ds))], ic[0], hy[0])


PI = {'SPY': path_inputs('SPY', START_SPY), 'QQQ': path_inputs('QQQ', START_QQQ)}
NBLK = YEARS + 1
rng = random.Random(SEED + 1)
if not SAMPLE:
    n_spy = len(PI['SPY'][0])
    for _ in range(1000 * NBLK):
        rng.randrange(0, n_spy - BLOCK + 1)
K0, K1 = BLOCK, BLOCK + YEARS * 252
BDATES = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(K1 + BLOCK)]
BME = list(range(K0 + MONTH, K1 + 1, MONTH))
RB_B = list(range(MONTH, K1 + BLOCK, MONTH))


def boot_dca(eq, N=7):
    P = [0.0]
    for m in BME:
        P.append(P[-1] + 1.0 / eq[m])
    out = []
    for y in range(0, YEARS - N + 1):
        i, j = K0 + y * 252, K0 + y * 252 + N * 252
        a, b = next(x for x, m in enumerate(BME) if m > i), sum(1 for m in BME if m <= j)
        out.append(eq[j] * (P[b] - P[a]) / (b - a))
    return out


BKEYS = [('B', 0.41)] + [(k, w) for k in ('S12', 'A2') for w in WEIGHTS]
BOOT = {bk: [] for bk in BKEYS}
BOOT_RULE = []      # 검증: 룰 QQQ 1배(22단계 C 와 같아야 함)
for pi in range(N_C):
    ra, ri, dh, c0, h0 = PI['QQQ']
    n = len(ra)
    Aa, Ii, Hh = [], [], []
    for _ in range(NBLK):
        j = rng.randrange(0, n - BLOCK + 1)
        Aa += ra[j:j + BLOCK]; Ii += ri[j:j + BLOCK]; Hh += dh[j:j + BLOCK]
    close, hy = [c0], [h0]
    for i, h in zip(Ii, Hh):
        close.append(close[-1] * (1 + i)); hy.append(max(hy[-1] + h, HY_FLOOR))
    ms = ma_state_list(close); hs = hy_state_list(hy)
    exp01 = [0 if (m or h) else 1 for m, h in zip(ms, hs)]
    r1 = [0.0] + Aa
    r2 = [2 * r for r in r1]
    held = {'B': exp01, 'S12': overlay_s1(exp01, 12), 'A2': [2 * e for e in exp01]}
    legO = leg_returns(r1, None, exp01)
    eqr = [1.0]
    for k in range(1, len(legO)):
        eqr.append(eqr[-1] * (1 + legO[k]))
    BOOT_RULE.append(metrics(BDATES[K0:K1], [v / eqr[K0] for v in eqr[K0:K1]]))
    for key, w in BKEYS:
        legI = leg_returns(r1, r2, held[key])
        eq = portfolio(legI, legO, w, RB_B)
        m = metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]])
        BOOT[(key, w)].append({'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'dca7': boot_dca(eq)})
print(f"부트스트랩 완료 {time.time()-T0:.1f}초")
BST = {}
base_k = [r['calmar'] for r in BOOT[('B', 0.41)]]
for bk, rows in BOOT.items():
    c = [r['cagr'] for r in rows]; m = [r['mdd'] for r in rows]; k = [r['calmar'] for r in rows]
    d7 = [x for r in rows for x in r['dca7']]
    BST[bk] = {'cagr': (q(c, .5), q(c, .1), min(c)), 'mdd': (q(m, .5), q(m, .1), min(m)), 'calmar': q(k, .5), 'lose': sum(1 for a, b in zip(k, base_k) if a < b) / len(k),
               'mdd30': sum(1 for x in m if x < -0.30) / len(m), 'mdd50': sum(1 for x in m if x < -0.50) / len(m),
               'dca7': (min(d7), q(d7, .1), q(d7, .5)), 'dca7_loss': sum(1 for x in d7 if x < 1) / len(d7)}
VER = {'cagr': (q([r['cagr'] for r in BOOT_RULE], .5), q([r['cagr'] for r in BOOT_RULE], .1), min(r['cagr'] for r in BOOT_RULE)),
       'mdd': (q([r['mdd'] for r in BOOT_RULE], .5), q([r['mdd'] for r in BOOT_RULE], .1), min(r['mdd'] for r in BOOT_RULE))}

# ---------------------------------------------------------------- 보고서
pc = lambda v: f"{v*100:.1f}%"
nm_of = lambda key, w: STRUCT[('B', 'S12', 'A2').index(key)] + ('' if key == 'B' else f" (ISA {w*100:.0f}%)")
L = ['# 23d. 23c 세 구조의 낙폭 — 실제 역사 MDD · 2022-01~2023-06 창 · 22단계 C 경로 MDD 분포 · 7년 적립 최악', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {QD[-1]} · 현행 룰 신호 고정 · 룰 변경 없음 · 채택 기준 없음(계좌 결정용)" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 돌리기 전에 정한 것', '',
     '1. **전체 계좌 경로** = ISA 몫(비중 w) + 해외 몫(1−w, 항상 QQQM 룰) 의 일간 수익률을 합친 평가액, **월말 리밸런스**(두 계좌 사이 실제 이체는 못 하지만 적립이 ISA 먼저 들어가며 비중을 되돌리는 효과를 대신함 — 제가 정한 것). w = **41%**(7년 말 원금 기준 2억/4.83억) 와 **58%**(처음 5년 연 4,000/6,900만) 두 값을 병기 — 실제 창은 그 사이. 기준(두 몫이 같은 자산)은 w 무관.',
     '2. **원화 경로** = 23c 와 동일: ISA 1배 = QQQ×환율, ISA 2배 = 2×(NDX×환율) + (QLD − 2×NDX) 당일 차이(c=0, 환노출 2배), 해외 = QQQ×환율. **달러 경로**(병기) = QQQ · 실제 QLD. 세금 · 거래 비용 0(20단계 모형). 체결 신호 다음 날 종가. MDD 는 일간 종가 기준(세전 평가액).',
     f"3. **2022 창** = {EVT[0]} ~ {EVT[1]}, 낙폭 = 창 시작 기준 러닝피크 대비 최저, 창 수익 = 끝/시작 − 1.",
     '4. **부트스트랩** = 22단계 C 와 같은 QQQ 경로(seed 재현) · **달러 · 환율 없음**(환율 자료 2003-12~ 라 1999~ 블록에 못 넣음) · 2배 = QQQ 일간 ×2 환산(비용 · 금리 없음) · 21일마다 리밸런스 · 비용 0. 실제 역사 표에 원화 · 달러를 나란히 두어 환율 효과 크기를 보임. 검증행 = 룰 QQQ 1배(22단계 C 10.0 / 5.8 / 1.3% · −32.5 / −45.2 / −71.2% 와 같아야 함).',
     '5. **7년 적립(부트스트랩)** = 경로 안 1년 간격 시작 7년 창(21개/경로) 에 21일마다 100 적립, 비율 = 평가 ÷ 원금 — 고정 비중 전체 계좌 경로에 적립(ISA 먼저 채우는 실제 순서는 생략). 최악 / 하위 10% / 중앙 과 원금 손실 창 비율.', '',
     f"**검증**: 부트스트랩 룰 QQQ 1배 CAGR {pc(VER['cagr'][0])} / {pc(VER['cagr'][1])} / {pc(VER['cagr'][2])} · MDD {pc(VER['mdd'][0])} / {pc(VER['mdd'][1])} / {pc(VER['mdd'][2])}", '']
for ptitle, (ds, out) in HIST.items():
    L += [f"## 1. 실제 역사 — {ptitle} ({ds[0]} ~ {ds[-1]})", '',
          '| 구조 | 원화 CAGR / MDD / Calmar | 원화 최장침수 | 달러 CAGR / MDD / Calmar | 2022 창 원화 낙폭 · 저점 · 창 수익 | 2022 창 달러 낙폭 · 창 수익 |', '|---|---|---|---|---|---|']
    for (key, w), row in out.items():
        k, u = row['KRW'], row['USD']
        L.append(f"| {nm_of(key, w)} | {pc(k['cagr'])} / **{pc(k['mdd'])}** / {k['calmar']:.2f} | {k['uw']:.1f}년 | {pc(u['cagr'])} / {pc(u['mdd'])} / {u['calmar']:.2f} | **{pc(k['evt_dd'])}** · {k['evt_low']} · {pc(k['evt_ret'])} | {pc(u['evt_dd'])} · {pc(u['evt_ret'])} |")
    L.append('')
L += [f"2022 창 환율 {fx0:.0f} → {fx1:.0f} ({(fx1/fx0-1)*100:+.0f}%) · 창 안 최고 {fxmax:.0f}. 창 안 룰 체결: " + ', '.join(f"{d} {a}→{b}" for d, a, b in trades_evt) + ' · S1 T=12 ISA 배수 체결: ' + ', '.join(f"{d} {a}→{b}" for d, a, b in s12_evt), '',
      f"## 2. 22단계 C 경로 {N_C}개 (달러 · 환산 2배 · 27년 · 비용 0)", '',
      '| 구조 | CAGR 중앙 / 하위 10% / 최악 | **MDD 중앙 / 하위 10% / 최악** | Calmar 중앙 | MDD −30% 넘는 경로 | −50% 넘는 경로 | 기준보다 Calmar 낮은 경로 | **7년 적립 최악 / 하위 10% / 중앙** | 적립 원금 손실 창 |', '|---|---|---|---|---|---|---|---|---|']
for bk in BKEYS:
    b = BST[bk]
    L.append(f"| {nm_of(*bk)} | {pc(b['cagr'][0])} / {pc(b['cagr'][1])} / {pc(b['cagr'][2])} | **{pc(b['mdd'][0])} / {pc(b['mdd'][1])} / {pc(b['mdd'][2])}** | {b['calmar']:.2f} | {pc(b['mdd30'])} | {pc(b['mdd50'])} | {'(기준)' if bk[0] == 'B' else pc(b['lose'])} | **{b['dca7'][0]:.2f} / {b['dca7'][1]:.2f} / {b['dca7'][2]:.2f}** | {pc(b['dca7_loss'])} |")
L += ['', '## 결론', '', '(표를 보고 작성)', '', f"실행 {time.time()-T0:.0f}초", '']
write_md(BASE / 'STAGE23D_MDD.md', L)
with open(BASE / 'stage23d_result.json', 'w', encoding='utf-8') as f:
    json.dump({'hist': {p: {f"{k}_{w}": v for (k, w), v in o.items()} for p, (_, o) in HIST.items()}, 'boot': {f"{k}_{w}": v for (k, w), v in BST.items()}, 'verify': VER,
               'evt_fx': (fx0, fx1, fxmax), 'evt_trades': trades_evt, 'evt_s12': s12_evt}, f, ensure_ascii=False, indent=1, default=str)
print(f"총 {time.time()-T0:.1f}초")
