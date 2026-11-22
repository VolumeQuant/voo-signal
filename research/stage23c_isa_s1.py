# -*- coding: utf-8 -*-
"""23c. S1 을 실제 계좌 구조로 — ISA 몫만 복귀 후 T개월 TIGER 2배(c=0 · 환노출 2배 실제 경로), 해외 몫은 항상 QQQM -> STAGE23C_ISA_S1.md
20단계 B 모형 그대로: 적립 월 300만 + 2월 말 3,300만 · ISA 연 4,000만 · 누적 2억 먼저 · 초과 해외계좌 · ISA 9.9%(만기, 비과세 600만) · 해외 22%(매도 시, 공제 250만, 다음 해 5월 말 유출) · 7년 말 청산.
비교 기준 = 같은 계좌 구조에서 ISA 몫 항상 1배(QQQ×환율) + 해외 QQQM (= QQQM 100% 룰). T ∈ {9, 12}. 사용: py -3.11 -B stage23c_isa_s1.py"""
import datetime as dt
import json
import time
from bisect import bisect_right
from mahy_lib import *

T0 = time.time()
D = dt.date
A_, hd, hv, sig = load_all()
N = 7
MONTHLY, FEB = 300e4, 3300e4
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
MONTH = 21
TS = [9, 12]
PERIODS = [('2006-06-21~ (QLD 상장 이후 · 2008 포함 · 2000 없음)', D(2006, 6, 21)), ('2011-09-01~ (2008 도 없음)', D(2011, 9, 1))]


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def split_isa(dates, contribs, year_cap, cum_cap):
    isa, qld, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = dates[t].year
        room = max(0.0, min(a, year_cap - used.get(y, 0.0), cum_cap - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room
            used[y] = used.get(y, 0.0) + room
            cum += room
        if a - room > 0:
            qld[t] = qld.get(t, 0.0) + (a - room)
    return isa, qld


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


def sim_overseas(dates, adj, held, i, k, cdict, trade_idx, may_end):
    """20단계 sim(isa=False, tax=True) 그대로: 룰 매도 체결 실현이익 → 연 합산 − 250만 → 22% → 다음 해 5월 말 유출. 7년 말 청산. -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(trade_idx) | set(may_end) | {k})
    V = C = B = prin = paid = 0.0
    tp, hold, gains = i, held[i] == 1, {}
    for t in ev:
        if hold and t > tp and V > 0:
            V *= adj[t] / adj[tp]
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0:
                y = dates[t].year
                gains[y] = gains.get(y, 0.0) + (V - B)
                C += V
                V = B = 0.0
                hold = False
            else:
                V = B = C
                C = 0.0
                hold = True
        a = cdict.get(t, 0.0)
        if a:
            if hold:
                V += a; B += a
            else:
                C += a
            prin += a
        if t in may_end:
            g = gains.pop(dates[t].year - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                if C >= T:
                    C -= T
                else:
                    rem, C = T - C, 0.0
                    if V > 0:
                        B *= max(0.0, 1 - rem / V)
                        V = max(0.0, V - rem)
    total = V + C
    gl = dict(gains)
    if hold:
        y = dates[k].year
        gl[y] = gl.get(y, 0.0) + (V - B)
    owed = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gl.values())
    return total - owed, paid + owed, prin


def sim_isa(dates, paths, heldm, i, k, cdict, change_idx):
    """ISA 계좌: heldm[t] ∈ {0,1,2} = t 종가 체결 뒤 보유 배수. paths[m] = 그 상품의 원화 가격 경로. 계좌 안 매매 비과세 · 비용 0.
    7년 말 인출: 순이익 − 비과세(200 · 400만) 후 9.9%. -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(change_idx) | {k})
    V = C = prin = 0.0
    tp, m = i, heldm[i]
    for t in ev:
        if m > 0 and t > tp and V > 0:
            V *= paths[m][t] / paths[m][tp]
        tp = t
        if heldm[t] != heldm[t - 1]:
            if heldm[t] == 0:
                C += V; V = 0.0
            elif heldm[t - 1] == 0:
                V = C; C = 0.0
            m = heldm[t]
        a = cdict.get(t, 0.0)
        if a:
            if m > 0:
                V += a
            else:
                C += a
            prin += a
    total = V + C
    tx = isa_tax(total - prin)
    return total - tx, tx, prin


def overlay_s1(exp01, T, m_hi=2):
    out = []
    prev, since = None, None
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


# ---------------------------------------------------------------- 경로 (20단계 B 와 동일 구성)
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
QQQ_KRW = [A_['QQQ'].adj[qpos[d]] * f for d, f in zip(QD, FXC)]           # ISA 1배(국내 1배 ETF ≈ QQQ×환율) · 해외 QQQM 원화 평가
ISA2 = [1.0]                                                              # ISA 2배 = 2×(NDX×환율) 일간 복리 + (QLD − 2×NDX) 당일 차이, c = 0
for i in range(1, len(QD)):
    rn = ndx[i] / ndx[i - 1] - 1
    rnk = ndx[i] * FXC[i] / (ndx[i - 1] * FXC[i - 1]) - 1
    rq = QADJ[i] / QADJ[i - 1] - 1
    ISA2.append(ISA2[-1] * (1 + 2 * rnk + (rq - 2 * rn)))
QIDX = {d: i for i, d in enumerate(QD)}
idx_d, idx_c = sig['^NDX']
MS = ma_states(idx_d, idx_c)
HS = hy_states(hd, hv)


def signal01(ds):
    ma_def = ffill_lookup({d: v[1] for d, v in MS.items()}, ds, False)
    hy_def = ffill_lookup({d: v[1] for d, v in HS.items()}, ds, False)
    return [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]


# ---------------------------------------------------------------- 롤링
SCEN = [('기준: ISA 항상 1배 + 해외 QQQM (= QQQM 100% 룰)', 'B'), ('S1 T=9: ISA 복귀 후 9개월 2배 → 1배 + 해외 QQQM', 'S9'), ('S1 T=12: ISA 복귀 후 12개월 2배 → 1배 + 해외 QQQM', 'S12'),
        ('참고: ISA 항상 2배 + 해외 QQQM', 'A2'), ('참고: 전액 해외 QQQM 룰(ISA 없음)', 'O')]
L = ['# 23c. S1 을 실제 계좌 구조로 — ISA 몫만 복귀 후 T개월 TIGER 2배, 해외 몫은 항상 QQQM', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {QD[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY, 신호 ^NDX) · 룰 변경 없음 · 채택 기준 없음(계좌 결정용)", '',
     '## 돌리기 전에 정한 것', '',
     '1. **20단계 B 모형 그대로**: 적립 월 300만 + 2월 말 3,300만, 매 거래일 시작 7년 창. 달력 연도마다 ISA(부부 합산) 4,000만 먼저 · 누적 2억까지, 초과분 해외계좌. 세금 = ISA 7년 말 인출 순이익 − 비과세 600만 → 9.9% / 해외 룰 매도 체결 실현이익 연 합산 − 250만 → 22% → 다음 해 5월 말 유출, 7년 말 청산 과세. 거래 비용 · 이자 0(20단계와 동일 — 23/23b 의 0.1% 와 다름). 실제 USD/KRW 경로(Yahoo KRW=X 평일, 튄 값 보정) · 원화 평가.',
     '2. **ISA 몫 상품**: 2배 구간 = TIGER 418660 경로 = 2×(NDX×환율) 일간 복리 + (QLD − 2×NDX) 당일 차이, **c = 0**(20단계 기본, 환노출 2배). 1배 구간 = QQQ 달러 수정종가 × 환율(국내 1배 나스닥100 ETF 근사, 비용 QQQ 와 같다고 봄 — 제가 정한 것). 방어 = 현금. ISA 안 1배↔2배 전환은 비과세 · 비용 0, 다음 날 종가 체결.',
     '3. **해외 몫** = QQQM ≈ QQQ 달러 수정종가 × 환율(환노출 1배), 룰대로 매매 · 22% 과세. S1 이든 기준이든 동일.',
     f"4. **S1** = 23/23b 와 같은 상태기계(복귀 신호일부터 T×{MONTH} 신호일 2배, 이후 1배, 자료 시작 보유는 1배). 창 시작 때 이미 복귀 후 T개월 안이면 그 상태 그대로(전 기간 신호에서 자름).",
     '5. **기준(비교 대상)** = 같은 계좌 구조에서 ISA 몫을 항상 1배로 둔 것(= "QQQM 100% 룰"). 참고로 ISA 항상 2배(20단계 S2 의 QQQM 판) · 전액 해외 QQQM(ISA 없음) 도 둠. **한 줄 답** = S1 중앙값 창 − 기준 중앙값 창(순위 기준) 과 같은 창 차이의 중앙값, 둘 다 표기.',
     '6. 2배 · 1배 모두 2006-06-21~ 실제 QLD · QQQ 가격 기반(환산 아님). 2000 년형 없음.', '']
RES = {}
for ptitle, start in PERIODS:
    i0 = QIDX[next(d for d in QD if d >= start)]
    dates = QD[i0:]
    n = len(dates)
    P1 = QQQ_KRW[i0:]
    P2 = ISA2[i0:]
    exp01 = signal01(dates)
    held = [exp01[0]] + exp01[:-1]
    HELD = {'B': held, 'A2': [2 * h for h in held]}
    for T in TS:
        em = overlay_s1(exp01, T)
        HELD[f'S{T}'] = [em[0]] + em[:-1]
    CHG = {key: [t for t in range(1, n) if hm[t] != hm[t - 1]] for key, hm in HELD.items()}
    trade_idx = CHG['B']
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    feb_end = [i for i in month_end if dates[i].month == 2]
    may_end = set(i for i in month_end if dates[i].month == 5)
    W = []
    j = 0
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        k = j
        mes = month_end[bisect_right(month_end, i):bisect_right(month_end, k)]
        fes = feb_end[bisect_right(feb_end, i):bisect_right(feb_end, k)]
        cd = {}
        for m in mes:
            cd[m] = cd.get(m, 0.0) + MONTHLY
        for m in fes:
            cd[m] = cd.get(m, 0.0) + FEB
        contribs = sorted(cd.items())
        tr = trade_idx[bisect_right(trade_idx, i):bisect_right(trade_idx, k)]
        me = [m for m in may_end if i < m <= k]
        isa_c, ov_c = split_isa(dates, contribs, ISA_YEAR, ISA_CAP)
        r = {'i': i, 'k': k, 'start': dates[i], 'end': dates[k], 'fx': FXC[i0 + k] / FXC[i0 + i] - 1, 'prin': sum(cd.values())}
        ov = sim_overseas(dates, P1, held, i, k, ov_c, tr, me) if ov_c else (0.0, 0.0, 0.0)
        for key in ('B', 'S9', 'S12', 'A2'):
            hm = HELD[key]
            ch = CHG[key][bisect_right(CHG[key], i):bisect_right(CHG[key], k)]
            a = sim_isa(dates, {1: P1, 2: P2}, hm, i, k, isa_c, ch)
            r[key], r[key + 'tax'], r[key + 'isa'] = a[0] + ov[0], a[1] + ov[1], a[0]
        r['isa_prin'] = a[2]
        o = sim_overseas(dates, P1, held, i, k, cd, tr, me)
        r['O'], r['Otax'] = o[0], o[1]
        W.append(r)
    nwin = len(W)
    L += [f"## {ptitle}", '', f"7년 창 {nwin}개 (시작 {W[0]['start']} ~ {W[-1]['start']}) · 원금 {min(r['prin'] for r in W)/1e8:.2f}~{max(r['prin'] for r in W)/1e8:.2f}억 · ISA 몫 원금 {min(r['isa_prin'] for r in W)/1e8:.2f}~{max(r['isa_prin'] for r in W)/1e8:.2f}억 · 창 안 환율 변화 중앙 {sorted(r['fx'] for r in W)[nwin//2]*100:+.0f}%", '',
          '### 7년 뒤 세후 평가액(억) · 원금 대비 배율 · 시작일 · 세금 총액(억) — 청산 가정 · 원화 · 순위 = 세후 평가액', '',
          '| 시나리오 | **최악** | 하위 10% | 중앙값 | 최선 | 세금 총액 중앙(억) |', '|---|---|---|---|---|---|']
    RES[ptitle] = {'nwin': nwin}
    for nm, key in SCEN:
        p = pick(W, key)
        cells = [f"{p[q][key]/1e8:.2f}억 · {p[q][key]/p[q]['prin']:.2f}배 · {p[q]['start']} · 세금 {p[q][key+'tax']/1e8:.2f}" for q in ('최악', '하위 10%', '중앙값', '최선')]
        cells[0] = f"**{cells[0]}**"
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {sorted(r[key+'tax'] for r in W)[nwin//2]/1e8:.2f} |")
        RES[ptitle][key] = {q: (p[q][key], p[q][key] / p[q]['prin'], str(p[q]['start'])) for q in p}
    bmed = sorted(r['B'] for r in W)[nwin // 2]
    L += ['', '### S1 − 기준 (억) — 순위 기준 차이(각자 중앙값 창) 와 같은 창 차이(최소 / 하위 10% / 중앙 / 최대) · 기준보다 못한 창 비율', '',
          '| 비교 | 최악 창 차이(순위) | 하위 10% 차이(순위) | **중앙값 차이(순위)** | 같은 창 최소 / 하위 10% / 중앙 / 최대 | 기준보다 못한 창 | 중앙/기준 중앙 |', '|---|---|---|---|---|---|---|']
    for nm, key in SCEN[1:]:
        pa, pb = pick(W, key), pick(W, 'B')
        dd = sorted(r[key] - r['B'] for r in W)
        neg = sum(1 for x in dd if x < 0) / nwin
        L.append(f"| {nm.split(':')[0]} − 기준 | {(pa['최악'][key]-pb['최악']['B'])/1e8:+.2f} | {(pa['하위 10%'][key]-pb['하위 10%']['B'])/1e8:+.2f} | **{(pa['중앙값'][key]-pb['중앙값']['B'])/1e8:+.2f}** | {dd[0]/1e8:+.2f} / {dd[round((nwin-1)*0.1)]/1e8:+.2f} / {dd[nwin//2]/1e8:+.2f} / {dd[-1]/1e8:+.2f} | {neg*100:.0f}% | {(pa['중앙값'][key]-pb['중앙값']['B'])/bmed*100:+.1f}% |")
        RES[ptitle][key + '_diff'] = {'rank_med': pa['중앙값'][key] - pb['중앙값']['B'], 'same_med': dd[nwin // 2], 'same_min': dd[0], 'same_max': dd[-1], 'neg': neg}
    # ISA 몫만 따로
    L += ['', '### ISA 몫만(세후, 억) — 최악 / 중앙 / 최선 (해외 몫은 모든 시나리오 동일)', '', '| 시나리오 | 최악 | 중앙값 | 최선 |', '|---|---|---|---|']
    for nm, key in SCEN[:4]:
        p = pick(W, key + 'isa')
        L.append(f"| {nm.split(':')[0]} | {p['최악'][key+'isa']/1e8:.2f} · {p['최악']['start']} | {p['중앙값'][key+'isa']/1e8:.2f} | {p['최선'][key+'isa']/1e8:.2f} |")
    # 창 안 2배 보유 비중
    for T in TS:
        hm = HELD[f'S{T}']
        shares = [sum(1 for t in range(r['i'], r['k'] + 1) if hm[t] == 2) / (r['k'] - r['i'] + 1) for r in W]
        L.append('')
        L.append(f"S1 T={T} 창 안 2배 보유일 비중: 최소 {min(shares)*100:.0f}% · 중앙 {sorted(shares)[nwin//2]*100:.0f}% · 최대 {max(shares)*100:.0f}% (ISA 몫 기준, 전체 적립 중 ISA 몫 원금은 {sorted(r['isa_prin']/r['prin'] for r in W)[nwin//2]*100:.0f}%)")
    L.append('')
L += ['## 결론', '', '(표를 보고 작성)', '', f"실행 {time.time()-T0:.0f}초", '']
write_md(BASE / 'STAGE23C_ISA_S1.md', L)
with open(BASE / 'stage23c_result.json', 'w', encoding='utf-8') as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print(f"총 {time.time()-T0:.1f}초")
