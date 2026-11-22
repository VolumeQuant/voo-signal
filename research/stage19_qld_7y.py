# -*- coding: utf-8 -*-
"""19단계. 룰 QLD 100% 7년 롤링 — 일시금 1억 · 적립(월 300만 + 매년 2월 말 3,300만) 금액 환산 -> STAGE19_QLD_7Y.md
10단계 코드 재사용. 시작일 = 매 거래일, 보유 7년. 최선 / 중앙값 / 하위 10% / 최악 창의 7년 뒤 평가액 · CAGR(배율) · 시작일 · 창 안 최대낙폭.
비교: 룰 QQQ 100% · 룰 VOO30/QLD70(VOO 대리 = SPY, 월간 리밸런스) · B&H QLD. 구간 2006-06-21~ · 2011-09-01~. 세금 · 비용 · 이자 미반영."""
import datetime as dt
import json
import math
import time
from bisect import bisect_right
from mahy_lib import *

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
N = 7
LUMP = 1e8
MONTHLY, YEAREND = 300e4, 3300e4
PERIODS = [('2006-06-21~ (QLD 상장 이후 · 2008 포함 · 2000 없음)', D(2006, 6, 21)), ('2011-09-01~ (2008 도 없음)', D(2011, 9, 1))]
NAMES = ['룰 QLD', '룰 QQQ', '룰 VOO30/QLD70', 'B&H QLD']


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def curves(start):
    out, axes = {}, {}
    for nm in NAMES:
        if nm == '룰 VOO30/QLD70':
            ds, eq, _, _ = build_portfolio(A_, sig, hd, hv, [('SPY', 0.3), ('QLD', 0.7)], start, rebalance='monthly')
        elif nm.startswith('룰'):
            d, _, eq, _, _ = run_rule(A_[nm.split()[1]], sig_for(sig, nm.split()[1]), hd, hv, start)
            ds = d['dates']
        else:
            ds, eq, _ = buy_hold(A_['QLD'], start)
        out[nm], axes[nm] = dict(zip(ds, eq)), ds
    common = sorted(set.intersection(*(set(a) for a in axes.values())))
    return common, {nm: [out[nm][d] for d in common] for nm in NAMES}


def windows(dates, eq, month_end, year_end):
    """-> list of dict(i, k, lump, cagr, mdd, dca_val, dca_prin, dca_ratio, start)"""
    n = len(dates)
    res, j = [], 0
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        k = j
        peak, mdd = eq[i], 0.0
        for kk in range(i, k + 1):
            v = eq[kk]
            if v > peak:
                peak = v
            elif v / peak - 1 < mdd:
                mdd = v / peak - 1
        a, b = bisect_right(month_end, i), bisect_right(month_end, k)
        mes = month_end[a:b]
        ya, yb = bisect_right(year_end, i), bisect_right(year_end, k)
        yes = year_end[ya:yb]
        val = sum(MONTHLY * eq[k] / eq[m] for m in mes) + sum(YEAREND * eq[k] / eq[m] for m in yes)
        prin = MONTHLY * len(mes) + YEAREND * len(yes)
        r = eq[k] / eq[i]
        res.append({'i': i, 'k': k, 'start': dates[i], 'end': dates[k], 'lump': LUMP * r, 'cagr': r ** (1 / N) - 1, 'mdd': mdd,
                    'dca_val': val, 'dca_prin': prin, 'dca_ratio': val / prin, 'n_m': len(mes), 'n_y': len(yes)})
    return res


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


L = ['# 19단계. 룰 QLD 100% 7년 롤링 — 일시금 1억 · 적립(월 300만 + 매년 2월 말 3,300만) 금액 환산', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 현행 룰 변경 없음(MA200 15/15 · HY 126·1.0·5/20, 신호 QLD→^NDX · VOO 대리 SPY→^GSPC) · 매 거래일 시작 · 보유 7년 · 비용 0 · 현금 이자 0", '',
     '> **세금 미반영**(양도세 · 배당세 · 환전 비용 없음). 수정종가(배당 재투자) 기준. **2000년형 미검증**(QLD 2006-06 상장). 룰 VOO30/QLD70 의 VOO 는 2010-09 상장이라 두 구간 모두 SPY 로 대리(월간 리밸런스).', '',
     '일시금: 시작일 1억 → 7년 뒤 평가액 · CAGR · 시작일 · 창 안 최대낙폭(전략 평가액 경로, 창 시작 기준 러닝피크). 창의 순위는 **평가액 기준**이고 중앙값 · 하위 10% 는 그 순위의 창 하나를 골라 그 창의 시작일 · 낙폭을 적음(nearest-rank).', '',
     '적립: 시작일 뒤 매월 말 300만 + 매년 2월 말(2월 마지막 거래일) 3,300만 추가 투입, 7년 뒤 평가액 · 원금 대비 배율 · 시작일 · 창 안 최대낙폭(같은 전략 경로). 원금은 창마다 실제 투입 횟수로 계산(보통 84회 × 300만 + 7회 × 3,300만 = 4.83억). 순위는 **배율 기준**.', '']
RES = {}
for ptitle, start in PERIODS:
    dates, EQ = curves(start)
    month_end = [i for i in range(len(dates) - 1) if dates[i].month != dates[i + 1].month]
    year_end = [i for i in range(len(dates) - 1) if dates[i].month == 2 and dates[i + 1].month == 3]  # 매년 2월 말
    W = {nm: windows(dates, EQ[nm], month_end, year_end) for nm in NAMES}
    nwin = len(W['룰 QLD'])
    L += [f"## {ptitle}", '', f"공통 거래일 {dates[0]} ~ {dates[-1]} · 7년 창 {nwin}개 (시작 {W['룰 QLD'][0]['start']} ~ {W['룰 QLD'][-1]['start']})", '',
          '### 일시금 1억 — 7년 뒤 평가액(억) · CAGR · 시작일 · 창 안 최대낙폭', '',
          '| 전략 | 최선 | 중앙값 | 하위 10% | **최악** | 원금 미달 창 비율 |', '|---|---|---|---|---|---|']
    RES[ptitle] = {}
    for nm in NAMES:
        p = pick(W[nm], 'lump')
        loss = sum(1 for r in W[nm] if r['lump'] < LUMP) / nwin
        cells = [f"{p[k]['lump']/1e8:.2f}억 · {p[k]['cagr']*100:.1f}% · {p[k]['start']} · {p[k]['mdd']*100:.0f}%" for k in ('최선', '중앙값', '하위 10%', '최악')]
        cells[3] = f"**{cells[3]}**"
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {loss*100:.0f}% |")
        RES[ptitle][nm] = {'lump': {k: (p[k]['lump'], p[k]['cagr'], str(p[k]['start']), p[k]['mdd']) for k in p}, 'lump_loss': loss}
    L += ['', f"### 적립 (월 300만 + 매년 2월 말 3,300만) — 7년 뒤 평가액(억) · 원금 대비 배율 · 시작일 · 창 안 최대낙폭 (B&H QLD 는 참고)", '',
          '| 전략 | 최선 | 중앙값 | 하위 10% | **최악** | 원금 미달 창 비율 | 원금(억) 최소~최대 |', '|---|---|---|---|---|---|---|']
    for nm in NAMES:
        p = pick(W[nm], 'dca_ratio')
        loss = sum(1 for r in W[nm] if r['dca_ratio'] < 1) / nwin
        prins = [r['dca_prin'] for r in W[nm]]
        cells = [f"{p[k]['dca_val']/1e8:.2f}억 · {p[k]['dca_ratio']:.2f}배 · {p[k]['start']} · {p[k]['mdd']*100:.0f}%" for k in ('최선', '중앙값', '하위 10%', '최악')]
        cells[3] = f"**{cells[3]}**"
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {loss*100:.0f}% | {min(prins)/1e8:.2f}~{max(prins)/1e8:.2f} |")
        RES[ptitle][nm]['dca'] = {k: (p[k]['dca_val'], p[k]['dca_ratio'], str(p[k]['start']), p[k]['mdd']) for k in p}
        RES[ptitle][nm]['dca_loss'] = loss
    # 룰 QLD − 비교행 같은 창 차이
    L += ['', '### 같은 창에서 룰 QLD 가 비교행보다 못한 창 비율 · 차이 중앙값', '', '| 비교행 | 일시금: 룰 QLD 가 못한 창 | 평가액 차 중앙값(억) | 적립: 룰 QLD 가 못한 창 | 배율 차 중앙값 |', '|---|---|---|---|---|']
    for nm in NAMES[1:]:
        base, oth = W['룰 QLD'], W[nm]
        dl = [b['lump'] - o['lump'] for b, o in zip(base, oth)]
        dd = [b['dca_ratio'] - o['dca_ratio'] for b, o in zip(base, oth)]
        L.append(f"| {nm} | {sum(1 for x in dl if x < 0)/nwin*100:.0f}% | {sorted(dl)[nwin//2]/1e8:+.2f} | {sum(1 for x in dd if x < 0)/nwin*100:.0f}% | {sorted(dd)[nwin//2]:+.2f} |")
    L.append('')
L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(Path(__file__).resolve().parent / 'STAGE19_QLD_7Y.md', L)
with open(Path(__file__).resolve().parent / 'stage19_result.json', 'w', encoding='utf-8') as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print(f"총 {time.time()-T0:.1f}초")
