# -*- coding: utf-8 -*-
"""23b. S1(복귀 후 T개월 m=2) 재검증 — 순서 의존 가설용 검증으로 교체 -> STAGE23B_S1_RECHECK.md
대상 S1 T ∈ {6, 9, 12, 18}, m_hi=2 (현행 신호 고정 · 보유 때 QQQ 1배 / 2배, 방어 = 현금). 비교 m=1 고정 · m=2 고정 · 같은 MDD 혼합.
①③⑤ 유지, ② 삭제, ④ → ④a 사건 제외 · ④b 복귀 후 수익 분포 · ④c 워크포워드. MDD 는 보고만(실측 + 22단계 C 경로 분포).
실제 QLD 가격 2006~ 병기. 사용: py -3.11 -B stage23b_s1_recheck.py [--sample]"""
import datetime as dt
import json
import math
import random
import sys
import time
from collections import deque
from pathlib import Path
from mahy_lib import *

SAMPLE = '--sample' in sys.argv
T_START = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
START, START_SPY, START_QLD = D(1999, 4, 1), D(1997, 7, 1), D(2006, 6, 21)
COST, SEED, MONTH = 0.001, 20261110, 21
N_C = 5 if SAMPLE else 1000
N_RAND = 1000
BLOCK, YEARS, HY_FLOOR = 252, 27, 1.0
TS = [6, 9, 12, 18]
HORIZ = {6: 126, 12: 252, 18: 378}
H_FOR_T = {6: 6, 9: 12, 12: 12, 18: 18}
TRAIN, TEST = 8, 2


# ---------------------------------------------------------------- 공통 (22 · 23단계 복사)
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


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def signal01(ds):
    """자산 달력 ds 위 현행 룰 0/1 (신호 ^NDX · HY)."""
    idx_d, idx_c = sig['^NDX']
    ms = ma_state_list(idx_c)
    hs = hy_state_list(hv)
    ma_def = ffill_lookup(dict(zip(idx_d, ms)), ds, False)
    hy_def = ffill_lookup(dict(zip(hd, hs)), ds, False)
    return [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]


def overlay_s1(exp01, T, m_hi=2):
    """S1: 복귀 신호일부터 T×21 신호일 동안 m_hi, 이후 1. 자료 시작 보유는 1. -> (expm, ev) ev = 복귀 사건 번호(0 = 시작 보유)."""
    out, ev = [], []
    prev, since, k = None, None, 0
    for e in exp01:
        if e == 0:
            out.append(0); ev.append(-1); prev = 0
            continue
        if prev == 0:
            k += 1; since = 0
        elif prev == 1 and since is not None:
            since += 1
        out.append(m_hi if (since is not None and since < T * MONTH) else 1)
        ev.append(k)
        prev = 1
    return out, ev


def sim(rets, expm, cost=COST, skip=None):
    """rets[m] = 일간 수익률 배열(k 번째 = k-1→k). skip = 제외할 수익 날 집합(그 날 수익 0 · 날짜도 빠짐).
    비용: 룰 매수/매도 cost/2 · 배수 전환 cost. -> eq(list), held(list)"""
    n = len(expm)
    eq, held_l = [1.0], [expm[0]]
    held = expm[0]
    for k in range(1, n):
        v = eq[-1]
        if not (skip and k in skip):
            v *= (1 + (rets[held][k] if held > 0 else 0.0))
        tg = expm[k - 1]
        if tg != held:
            v *= (1 - (cost if (held > 0 and tg > 0) else cost / 2))
            held = tg
        eq.append(v)
        held_l.append(held)
    return eq, held_l


def met(ds, eq, skip=None):
    if skip:
        keep = [i for i in range(len(ds)) if i not in skip]
        return metrics([ds[i] for i in keep], [eq[i] for i in keep])
    return metrics(ds, eq)


# ---------------------------------------------------------------- 실측 1999~ (환산)
DS, ADJ = A_['QQQ'].slice(START)
N = len(DS)
EXP01 = signal01(DS)
R1 = [0.0] + [ADJ[k] / ADJ[k - 1] - 1 for k in range(1, N)]
RETS = {1: R1, 2: [2 * r for r in R1], 3: [3 * r for r in R1]}


def run(expm, rets=RETS, ds=DS, cost=COST):
    eq, held = sim(rets, expm, cost)
    return {'eq': eq, 'held': held, 'm': met(ds, eq), 'expm': expm}


FIX1 = run([1 if e else 0 for e in EXP01])
FIX2 = run([2 if e else 0 for e in EXP01])
S1 = {}
for T in TS:
    expm, ev = overlay_s1(EXP01, T)
    S1[T] = run(expm); S1[T]['ev'] = ev
EV = S1[TS[0]]['ev']
N_EV = max(EV)
# 복귀 사건 목록 (신호일 t, 체결 b)
EVENTS = []
for k in range(1, N_EV + 1):
    t = EV.index(k)
    EVENTS.append({'k': k, 't': t, 'b': min(t + 1, N - 1), 'date': DS[min(t + 1, N - 1)]})

# 같은 MDD 혼합
MIX = []
for me in range(50, 301):
    m_eff = me / 100.0
    eq, _ = sim({m_eff: [m_eff * r for r in R1]}, [m_eff if e else 0 for e in EXP01])
    mm = met(DS, eq)
    MIX.append((m_eff, mm['mdd'], mm['cagr']))


def mix_match(mdd, mix=MIX, lo=1.0, hi=2.0):
    for i in range(1, len(mix)):
        if mix[i][1] <= mdd:
            a, b = mix[i - 1], mix[i]
            w = (mdd - a[1]) / (b[1] - a[1]) if b[1] != a[1] else 1.0
            m_eff = a[0] + (b[0] - a[0]) * w
            cagr = a[2] + (b[2] - a[2]) * w
            tag = '' if lo <= m_eff <= hi else ('참고: 현금 혼합' if m_eff < lo else f'참고: m={hi:g} 넘는 혼합')
            return m_eff, cagr, tag
    return None, None, '범위 밖'


# ---------------------------------------------------------------- ④a 사건 제외
def contrib(T):
    """사건별 기여 = 레버리지 구간(S1 held=2 인 수익 날) 의 ln(S1) − ln(m=1) 누적."""
    r = S1[T]
    out = {k: 0.0 for k in range(1, N_EV + 1)}
    days = {k: set() for k in range(1, N_EV + 1)}
    for k in range(1, N):
        if r['held'][k] == 2 and EV[k - 1] >= 1:
            e = EV[k - 1]
            out[e] += math.log(1 + 2 * R1[k]) - math.log(1 + R1[k])
            days[e].add(k)
    return out, days


EXCL = {}
for T in TS:
    c, days = contrib(T)
    top = sorted(c, key=lambda k: -c[k])[:3]
    rows = []
    exp_set = [e['k'] for e in EVENTS if str(e['date'])[:7] in ('2003-04', '2009-06', '2020-08')]
    for label, ks in [(f"{EVENTS[k-1]['date']} 제외", [k]) for k in top] + [('상위 3 전부 제외', top), ('참고: 2003-04 · 2009-06 · 2020-08 전부 제외(명세 예상 세트)', exp_set)]:
        skip = set().union(*(days[k] for k in ks))
        expm_off = [1 if (v == 2 and EV[i] in ks) else v for i, v in enumerate(S1[T]['expm'])]
        eq_s, _ = sim(RETS, S1[T]['expm'], skip=skip)
        eq_1, _ = sim(RETS, FIX1['expm'], skip=skip)
        eq_off, _ = sim(RETS, expm_off)
        rows.append({'label': label, 'ks': ks, 'ndays': len(skip), 's1': met(DS, eq_s, skip), 'm1': met(DS, eq_1, skip), 'off': met(DS, eq_off)})
    EXCL[T] = {'contrib': c, 'top': top, 'rows': rows}
print(f"④a 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- ④b 복귀 후 수익 분포
rng_b = random.Random(SEED + 23)
RAND = {}
for h, L in HORIZ.items():
    starts = [rng_b.randrange(0, N - L) for _ in range(N_RAND)]
    RAND[h] = sorted(ADJ[i + L] / ADJ[i] - 1 for i in starts)
FWD = {h: [] for h in HORIZ}
for e in EVENTS:
    for h, L in HORIZ.items():
        b = e['b']
        FWD[h].append((e, ADJ[b + L] / ADJ[b] - 1) if b + L < N else (e, None))
B_STAT = {}
for h in HORIZ:
    med = q(RAND[h], 0.5)
    vals = [v for _, v in FWD[h] if v is not None]
    B_STAT[h] = {'med': med, 'p25': q(RAND[h], 0.25), 'p75': q(RAND[h], 0.75), 'n': len(vals), 'above': sum(1 for v in vals if v > med) / len(vals),
                 'excess': sum(v - med for v in vals) / len(vals), 'ev_med': q(vals, 0.5),
                 'pct': sum(sum(1 for r in RAND[h] if r < v) / len(RAND[h]) for v in vals) / len(vals)}

# ---------------------------------------------------------------- ④c 워크포워드
def slice_m(eq, a, b):
    i0 = next(i for i, d in enumerate(DS) if d >= a)
    i1 = next((i for i, d in enumerate(DS) if d >= b), N)
    return metrics(DS[i0:i1], [v / eq[i0] for v in eq[i0:i1]]), i0, i1


WF, oos_r = [], {'S1': [], 'm1': [], 'm2': [], 'T12': []}
oos_d = []
a = START
while True:
    tr0, tr1 = a, add_years(a, TRAIN)
    te0, te1 = tr1, min(add_years(tr1, TEST), DS[-1] + dt.timedelta(days=1))
    if (te1 - te0).days < 365:
        break
    sel = max(TS, key=lambda T: slice_m(S1[T]['eq'], tr0, tr1)[0]['calmar'])
    row = {'train': (tr0, tr1), 'test': (te0, te1), 'sel': sel}
    for nm, eq in (('S1', S1[sel]['eq']), ('m1', FIX1['eq']), ('m2', FIX2['eq']), ('T12', S1[12]['eq'])):
        mm, i0, i1 = slice_m(eq, te0, te1)
        row[nm] = mm
        oos_r[nm] += [eq[k] / eq[k - 1] - 1 for k in range(i0 + 1, i1)]
        if nm == 'S1':
            oos_d += DS[i0 + 1:i1]
    row['train_c'] = {T: slice_m(S1[T]['eq'], tr0, tr1)[0]['calmar'] for T in TS}
    row['train_m1'] = slice_m(FIX1['eq'], tr0, tr1)[0]['calmar']
    WF.append(row)
    a = add_years(a, TEST)
OOS = {}
for nm, rs in oos_r.items():
    eq = [1.0]
    for r in rs:
        eq.append(eq[-1] * (1 + r))
    OOS[nm] = metrics([oos_d[0] - dt.timedelta(days=1)] + oos_d, eq)
print(f"④c 완료 {time.time()-T_START:.1f}초 · 폴드 {len(WF)}")

# ---------------------------------------------------------------- 실제 QLD 2006~
DSq, ADJq = A_['QLD'].slice(START_QLD)
pos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
ADJqq = [A_['QQQ'].adj[pos[d]] for d in DSq]
Nq = len(DSq)
EXPq = signal01(DSq)
R1q = [0.0] + [ADJqq[k] / ADJqq[k - 1] - 1 for k in range(1, Nq)]
R2q_real = [0.0] + [ADJq[k] / ADJq[k - 1] - 1 for k in range(1, Nq)]
RETSq_real = {1: R1q, 2: R2q_real}
RETSq_syn = {1: R1q, 2: [2 * r for r in R1q]}
QLD = {}
for T in TS:
    expm, _ = overlay_s1(EXPq, T)
    QLD[f"S1 T={T}"] = {'real': run(expm, RETSq_real, DSq)['m'], 'syn': run(expm, RETSq_syn, DSq)['m']}
QLD['m=1 고정(QQQ)'] = {'real': run([1 if e else 0 for e in EXPq], RETSq_real, DSq)['m'], 'syn': run([1 if e else 0 for e in EXPq], RETSq_syn, DSq)['m']}
QLD['m=2 고정'] = {'real': run([2 if e else 0 for e in EXPq], RETSq_real, DSq)['m'], 'syn': run([2 if e else 0 for e in EXPq], RETSq_syn, DSq)['m']}
MIXq = []
for w in range(0, 101):
    wq = w / 100.0
    rr = [(1 - wq) * a + wq * b for a, b in zip(R1q, R2q_real)]
    eq, _ = sim({1: rr}, [1 if e else 0 for e in EXPq])
    mm = met(DSq, eq)
    MIXq.append((1 + wq, mm['mdd'], mm['cagr']))
print(f"QLD 실측 완료 {time.time()-T_START:.1f}초")

# ---------------------------------------------------------------- 22단계 C 경로 MDD 분포 (보고용)
def path_inputs(sym, start):
    ds, adj = A_[sym].slice(start)
    idx_d, idx_c = sig[SIGNAL_INDEX[sym]]
    ic = ffill_lookup(dict(zip(idx_d, idx_c)), ds, None)
    hy = ffill_lookup(dict(zip(hd, hv)), ds, None)
    return ([adj[i] / adj[i - 1] - 1 for i in range(1, len(ds))], [ic[i] / ic[i - 1] - 1 for i in range(1, len(ds))],
            [hy[i] - hy[i - 1] for i in range(1, len(ds))], ic[0], hy[0])


PI = {'SPY': path_inputs('SPY', START_SPY), 'QQQ': path_inputs('QQQ', START)}
NBLK = YEARS + 1
rng = random.Random(SEED + 1)
if not SAMPLE:
    n_spy = len(PI['SPY'][0])
    for _ in range(1000 * NBLK):
        rng.randrange(0, n_spy - BLOCK + 1)
K0, K1 = BLOCK, BLOCK + YEARS * 252
BDATES = [D(2000, 1, 3) + dt.timedelta(days=round(i * 365.25 / 252)) for i in range(K1 + BLOCK)]
BOOT = {nm: [] for nm in ['m=1 고정', 'm=2 고정'] + [f"S1 T={T}" for T in TS]}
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
    rets = {1: r1, 2: [2 * r for r in r1]}
    for nm in BOOT:
        if nm.startswith('S1'):
            expm, _ = overlay_s1(exp01, int(nm.split('=')[1]))
        else:
            expm = [(1 if nm.startswith('m=1') else 2) if e else 0 for e in exp01]
        eq, _ = sim(rets, expm)
        mm = metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]])
        BOOT[nm].append(mm)
print(f"부트스트랩 완료 {time.time()-T_START:.1f}초")
BST = {}
for nm, rows in BOOT.items():
    k1 = [r['calmar'] for r in BOOT['m=1 고정']]
    BST[nm] = {'cagr': (q([r['cagr'] for r in rows], 0.5), q([r['cagr'] for r in rows], 0.1)), 'mdd': (q([r['mdd'] for r in rows], 0.5), q([r['mdd'] for r in rows], 0.1)),
               'calmar': q([r['calmar'] for r in rows], 0.5), 'lose': sum(1 for a, b in zip([r['calmar'] for r in rows], k1) if a < b) / len(rows)}

# ---------------------------------------------------------------- 판정
B1 = FIX1['m']
J = {}
for T in TS:
    f = S1[T]['m']
    p1 = f['calmar'] > B1['calmar']
    i = TS.index(T)
    nb = [TS[j] for j in (i - 1, i + 1) if 0 <= j < len(TS)]
    ok = sum(1 for t2 in nb if S1[t2]['m']['calmar'] > B1['calmar'])
    p3 = ok * 2 >= len(nb)
    m_eff, mc, tag = mix_match(f['mdd'])
    p5 = mc is not None and f['cagr'] > mc
    main4 = EXCL[T]['rows'][:4]      # 판정은 상위 3 하나씩 + 전부 (참고 행 제외)
    a4 = all(r['s1']['calmar'] > r['m1']['calmar'] for r in main4)
    a4n = sum(1 for r in main4 if r['s1']['calmar'] > r['m1']['calmar'])
    h = H_FOR_T[T]
    b4 = B_STAT[h]['above'] >= 0.60
    c4 = OOS['S1']['calmar'] > OOS['m1']['calmar']
    J[T] = dict(p1=p1, p3=p3, p3n=f"{ok}/{len(nb)}", p5=p5, mix=(m_eff, mc, tag), a4=a4, a4n=a4n, b4=b4, b4v=B_STAT[h]['above'], h=h, c4=c4,
                cand=p1 and p3 and p5 and a4 and b4 and c4)
CANDS = [T for T in TS if J[T]['cand']]

# ---------------------------------------------------------------- 보고서
pc = lambda v: f"{v*100:.1f}%"
pc2 = lambda v: f"{v*100:.2f}%"
OX = lambda b: 'O' if b else 'X'
m3 = lambda m: f"{pc2(m['cagr'])} / {pc(m['mdd'])} / {m['calmar']:.2f}"
L = ['# 23b. S1(복귀 후 T개월 m=2) 재검증 — 순서 의존 가설용 검증으로 교체', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY 126/1.0/5/20, 신호 ^NDX) · QQQ 1999-04-01~ · 체결 다음 날 종가 · 이자 0 · 비용 왕복 0.1%(배수 전환 = 한 왕복) · 룰 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
     '> 1999~ 의 2배는 **환산값**(QQQ 일간 ×2, 비용 · 금리 없음 → 실제보다 유리). 실제 QLD 가격은 2006-06-21~ 절에 따로.', '',
     '## 돌리기 전에 정한 것', '',
     f"1. **S1** = 23단계와 같은 상태기계(복귀 신호일부터 T×{MONTH} 신호일 m=2, 이후 1, 자료 시작 보유는 1). T ∈ {TS}, m_hi=2. 기준 m=1 고정 · m=2 고정 · 같은 MDD 혼합(m_eff 0.50~3.00 보간, 23단계와 동일).",
     '2. **④a 수익 기여** = 사건의 레버리지 구간(S1 이 m=2 로 들고 있던 수익 날) 에서 ln(1+2r) − ln(1+r) 누적 = 2배가 1배보다 더 번 로그수익. T 마다 자기 상위 3개. **제외** = 그 날들을 S1 · m=1 양쪽 수익률 곡선에서 잘라냄(날짜도 빠져 기간이 줄어듦, 두 쪽 같은 날). 참고열 = 잘라내지 않고 그 사건만 m=1 로 끈 S1.',
     f"3. **④b** 복귀 사건 = 자료 시작 보유 제외 전 복귀({N_EV}건), 복귀 체결일부터 QQQ 6 · 12 · 18개월(126 · 252 · 378 거래일) 수익률. 무작위 = 1999~ 전 기간에서 같은 길이 구간 시작일 {N_RAND}개 균등 추출(seed {SEED+23}, 룰 상태 무관). 자료 끝에 걸리는 사건은 그 길이에서 제외. **판정 길이**: T=6 → 6개월, T=9 · 12 → 12개월, T=18 → 18개월(제가 정한 것).",
     f"4. **④c** 학습 {TRAIN}년 → 검증 {TEST}년, {TEST}년 전진, 1999-04-01 부터. 학습창 최선 = T 네 개 중 학습창 Calmar 최대(m=1 은 후보 아님 — S1 가족 안에서 고르는 워크포워드). OOS 연결 = 검증창 일간수익률 이어붙임, 마지막 검증창은 1년 이상이면 포함. 참고: T=12 고정 · m=2 고정 OOS.",
     '5. **실제 QLD** 2006-06-21~: m=2 상태일 때 QLD 수정종가 일간수익률, m=1 일 때 QQQ, 방어 현금. 같은 MDD 혼합은 QQQ/QLD 일간 가중 혼합(w 0~1 = m_eff 1~2, 그 밖은 범위 밖). 같은 구간 환산값을 옆에 두어 환산 오차를 보임.',
     '6. **MDD 분포**: 22단계 C 와 같은 QQQ 경로(seed 재현) 에서 S1 각 T · m=1 · m=2 의 CAGR · MDD 중앙 / 하위 10% 와 m=1 보다 Calmar 낮은 경로 비율 — 기준 아님, 숫자만.',
     '7. **③ 고원** = T 축 이웃(양옆) 절반 이상 ① 충족. **판정** = ① ③ ⑤ + ④a 4회 전부 S1 Calmar > m=1 + ④b 사건 비율 ≥ 60% + ④c OOS S1 Calmar > m=1.', '',
     f"**표본 검증**: m=1 고정 {m3(FIX1['m'])} · m=2 고정 {m3(FIX2['m'])} · S1 T=12 {m3(S1[12]['m'])} (23단계 13.38% / −18.4% / 0.73 · 25.64% / −34.9% / 0.74 · 23.52% / −29.9% / 0.79 와 같아야 함)", '',
     '## 1. 성적표 1999~ (환산) · 같은 MDD 혼합 · ①③⑤', '',
     '| 룰 | CAGR | MDD | Calmar | 최장침수 | 같은 MDD m_eff → 혼합 CAGR | 룰 − 혼합 | ① | ③ | ⑤ |', '|---|---|---|---|---|---|---|---|---|---|']
for nm, r in (('m=1 고정', FIX1), ('m=2 고정', FIX2)):
    f = r['m']
    L.append(f"| {nm} | {pc2(f['cagr'])} | {pc(f['mdd'])} | {f['calmar']:.2f} | {f['uw_years']:.1f}년 | — | — | | | |")
for T in TS:
    f, j = S1[T]['m'], J[T]
    me, mc, tag = j['mix']
    L.append(f"| **S1 T={T}** | {pc2(f['cagr'])} | {pc(f['mdd'])} | {f['calmar']:.2f} | {f['uw_years']:.1f}년 | {me:.2f}{(' ' + tag) if tag else ''} → {pc2(mc)} | {pc2(f['cagr']-mc)} | {OX(j['p1'])} | {OX(j['p3'])} ({j['p3n']}) | {OX(j['p5'])} |")
L += ['', f"T 축 Calmar(소수 셋째 자리): m=1 {B1['calmar']:.3f} · " + ' · '.join(f"{T}→{S1[T]['m']['calmar']:.3f}" for T in TS), '']

# ④a
L += ['## 2. ④a 사건 제외 — 수익 기여 상위 3개를 하나씩 · 전부 잘라냄', '',
      '기여 = 레버리지 구간에서 2배가 1배보다 더 번 로그수익(%p). 표 = 제외 뒤 S1 vs m=1 (CAGR / MDD / Calmar), 참고 = 잘라내지 않고 그 사건만 m=1 로 끈 S1.', '']
for T in TS:
    c = EXCL[T]['contrib']
    rank = sorted(c, key=lambda k: -c[k])
    L += [f"### T={T} — 기여 순위: " + ' · '.join(f"{EVENTS[k-1]['date']:%Y-%m}({c[k]*100:+.1f})" for k in rank[:6]) + f" … 합계 {sum(c.values())*100:+.1f}%p / 음수 사건 {sum(1 for k in c if c[k] < 0)}건", '',
          '| 제외 | 뺀 날 | S1 CAGR / MDD / Calmar | m=1 CAGR / MDD / Calmar | S1 > m=1 | 참고: 레버리지 끈 S1 |', '|---|---|---|---|---|---|']
    for r in EXCL[T]['rows']:
        L.append(f"| {r['label']} | {r['ndays']} | {m3(r['s1'])} | {m3(r['m1'])} | {OX(r['s1']['calmar'] > r['m1']['calmar'])} | {m3(r['off'])} |")
    L.append('')

# ④b
L += ['## 3. ④b 복귀 후 수익 분포 — 복귀 체결일부터 QQQ 6 · 12 · 18개월 vs 같은 길이 무작위 구간', '',
      '| 길이 | 사건 수 | 무작위 중앙 (25~75%) | 사건 중앙 | **중앙 넘는 사건 비율** | 평균 초과(사건 − 무작위 중앙) | 사건의 평균 백분위 |', '|---|---|---|---|---|---|---|']
for h in HORIZ:
    b = B_STAT[h]
    L.append(f"| {h}개월 | {b['n']} | {pc(b['med'])} ({pc(b['p25'])}~{pc(b['p75'])}) | {pc(b['ev_med'])} | **{pc(b['above'])}** | {b['excess']*100:+.1f}%p | {b['pct']*100:.0f}% |")
L += ['', '| 복귀 체결 | 6개월 | 12개월 | 18개월 |', '|---|---|---|---|']
for i, e in enumerate(EVENTS):
    cells = []
    for h in HORIZ:
        v = FWD[h][i][1]
        cells.append('—' if v is None else (f"**{pc(v)}**" if v > B_STAT[h]['med'] else pc(v)))
    L.append(f"| {e['date']} | " + ' | '.join(cells) + ' |')
L += ['', '굵게 = 무작위 중앙값 초과.', '']

# ④c
L += [f"## 4. ④c 워크포워드 — 학습 {TRAIN}년 → 검증 {TEST}년, T ∈ {TS} 중 학습창 최선", '',
      '| 폴드 | 학습창 | 검증창 | 선택 T | 학습 Calmar (T6 / T9 / T12 / T18 · m=1) | 검증 S1 CAGR / MDD / Calmar | 검증 m=1 | 검증 m=2 |', '|---|---|---|---|---|---|---|---|']
for k, r in enumerate(WF, 1):
    tc = r['train_c']
    L.append(f"| {k} | {r['train'][0]:%Y-%m} ~ {r['train'][1]:%Y-%m} | {r['test'][0]:%Y-%m} ~ {r['test'][1]:%Y-%m} | {r['sel']} | {tc[6]:.2f} / {tc[9]:.2f} / {tc[12]:.2f} / {tc[18]:.2f} · {r['train_m1']:.2f} | {m3(r['S1'])} | {m3(r['m1'])} | {m3(r['m2'])} |")
L += ['', f"**OOS 연결 {oos_d[0]} ~ {oos_d[-1]}**: S1(선택) {m3(OOS['S1'])} · **m=1 {m3(OOS['m1'])}** · m=2 {m3(OOS['m2'])} · 참고 T=12 고정 {m3(OOS['T12'])} → ④c {'O' if J[TS[0]]['c4'] else 'X'} (S1 {OOS['S1']['calmar']:.2f} vs m=1 {OOS['m1']['calmar']:.2f}) · 검증창에서 S1 > m=1 {sum(1 for r in WF if r['S1']['calmar'] > r['m1']['calmar'])}/{len(WF)}", '']

# QLD
L += ['## 5. 실제 QLD 가격 2006-06-21~ (환산 아님) · 같은 구간 환산값 병기', '',
      '| 룰 | 실측 CAGR / MDD / Calmar | 환산 CAGR / MDD / Calmar | 실측 − 환산 CAGR | 실측 같은 MDD 혼합(QQQ/QLD) → CAGR | 룰 − 혼합 |', '|---|---|---|---|---|---|']
for nm, r in QLD.items():
    me, mc, tag = mix_match(r['real']['mdd'], MIXq, 1.0, 2.0)
    mixtxt = f"{me:.2f} → {pc2(mc)} | {pc2(r['real']['cagr']-mc)}" if mc is not None else f"{tag} | —"
    L.append(f"| {nm} | {m3(r['real'])} | {m3(r['syn'])} | {(r['real']['cagr']-r['syn']['cagr'])*100:+.2f}%p | {mixtxt} |")
L += ['', f"실측 S1 Calmar > m=1(QQQ) 인 T: " + (', '.join(str(T) for T in TS if QLD[f'S1 T={T}']['real']['calmar'] > QLD['m=1 고정(QQQ)']['real']['calmar']) or '없음'), '']

# 부트스트랩
L += [f"## 6. MDD 분포(보고용) — 22단계 C 와 같은 QQQ 경로 {N_C}개 · 27년 · 비용 0.1%", '',
      '| 룰 | CAGR 중앙 / 하위 10% | MDD 중앙 / 하위 10% | Calmar 중앙 | m=1 보다 Calmar 낮은 경로 |', '|---|---|---|---|---|']
for nm, b in BST.items():
    L.append(f"| {nm} | {pc(b['cagr'][0])} / {pc(b['cagr'][1])} | {pc(b['mdd'][0])} / {pc(b['mdd'][1])} | {b['calmar']:.2f} | {'(기준)' if nm == 'm=1 고정' else pc(b['lose'])} |")
L.append('')

# 판정
L += ['## 판정', '', f"기준 m=1 고정 Calmar {B1['calmar']:.2f}. 후보 = ① ③ ⑤ + ④a 4/4 + ④b ≥ 60% + ④c.", '',
      '| T | ① Calmar | ③ 고원 | ⑤ 혼합 | ④a 제외 S1>m=1 | ④b 사건 비율(판정 길이) | ④c OOS | 판정 |', '|---|---|---|---|---|---|---|---|']
for T in TS:
    j = J[T]
    L.append(f"| {T} | {OX(j['p1'])} ({S1[T]['m']['calmar']:.3f} vs {B1['calmar']:.3f}) | {OX(j['p3'])} ({j['p3n']}) | {OX(j['p5'])} | {OX(j['a4'])} ({j['a4n']}/4) | {OX(j['b4'])} ({pc(j['b4v'])} @{j['h']}개월) | {OX(j['c4'])} | {'**후보**' if j['cand'] else '탈락'} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': T=' + ', '.join(map(str, CANDS)) if CANDS else ' → 현행 유지(QQQ 1배 · 룰 변경 없음)'), '', f"실행 {time.time()-T_START:.0f}초", '']
BASE_DIR = Path(__file__).resolve().parent
write_md(BASE_DIR / 'STAGE23B_S1_RECHECK.md', L)
strip = lambda m: {k: v for k, v in m.items() if k != 'uw_span'}
json.dump({'fix1': strip(FIX1['m']), 'fix2': strip(FIX2['m']), 's1': {T: strip(S1[T]['m']) for T in TS}, 'judge': J,
           'excl': {T: {'top': EXCL[T]['top'], 'contrib': EXCL[T]['contrib'], 'rows': [{'label': r['label'], 'ndays': r['ndays'], 's1': strip(r['s1']), 'm1': strip(r['m1']), 'off': strip(r['off'])} for r in EXCL[T]['rows']]} for T in TS},
           'b': B_STAT, 'fwd': {h: [(str(e['date']), v) for e, v in FWD[h]] for h in HORIZ}, 'wf': [{'train': r['train'], 'test': r['test'], 'sel': r['sel'], 'S1': strip(r['S1']), 'm1': strip(r['m1']), 'm2': strip(r['m2'])} for r in WF],
           'oos': {k: strip(v) for k, v in OOS.items()}, 'qld': {k: {'real': strip(v['real']), 'syn': strip(v['syn'])} for k, v in QLD.items()}, 'boot': BST, 'mix': MIX, 'mixq': MIXq},
          open(BASE_DIR / 'stage23b_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"끝 {time.time()-T_START:.1f}초")
