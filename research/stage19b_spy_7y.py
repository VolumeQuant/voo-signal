# -*- coding: utf-8 -*-
"""19단계 추가. 룰 SPY 100% 7년 롤링 — 일시금 CAGR 최악/하위 10%/중앙/최선 (19단계 windows/pick 코드 그대로, 비교 룰 QLD · 룰 QQQ · B&H SPY) -> STAGE19B_SPY_7Y.md
구간: 2006-06-21~ · 2011-09-01~ (19단계와 동일) + 참고 1997-07-01~ (SPY 전 기간, 2000 포함 — QLD 없음)."""
import datetime as dt
import json
import time
from bisect import bisect_right
from mahy_lib import *

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
N = 7
LUMP = 1e8
MONTHLY, YEAREND = 300e4, 3300e4
PERIODS = [('2006-06-21~ (19단계와 같은 구간)', D(2006, 6, 21), ['룰 SPY', '룰 QQQ', '룰 QLD', 'B&H SPY']),
           ('2011-09-01~ (19단계와 같은 구간)', D(2011, 9, 1), ['룰 SPY', '룰 QQQ', '룰 QLD', 'B&H SPY']),
           ('참고 1997-07-01~ (SPY 전 기간 · 2000 포함 · QLD 없음)', D(1997, 7, 1), ['룰 SPY', 'B&H SPY'])]


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def curves(start, names):
    out, axes = {}, {}
    for nm in names:
        kind, sym = nm.split(' ', 1)
        if kind == '룰':
            d, _, eq, _, _ = run_rule(A_[sym], sig_for(sig, sym), hd, hv, start)
            ds = d['dates']
        else:
            ds, eq, _ = buy_hold(A_[sym], start)
        out[nm], axes[nm] = dict(zip(ds, eq)), ds
    common = sorted(set.intersection(*(set(a) for a in axes.values())))
    return common, {nm: [out[nm][d] for d in common] for nm in names}


def windows(dates, eq, month_end, year_end):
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
        res.append({'start': dates[i], 'end': dates[k], 'lump': LUMP * r, 'cagr': r ** (1 / N) - 1, 'mdd': mdd, 'dca_val': val, 'dca_ratio': val / prin})
    return res


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


L = ['# 19단계 추가. 룰 SPY 100% 7년 롤링 — 일시금 CAGR 최악 / 하위 10% / 중앙 / 최선 (19단계 코드 그대로)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 현행 룰 · 매 거래일 시작 · 보유 7년 · 비용 0 · 이자 0 · 세금 미반영 · 수정종가", '',
     '일시금 1억: 7년 뒤 평가액(억) · **CAGR** · 시작일 · 창 안 최대낙폭. 순위 = 평가액(= CAGR) 기준, nearest-rank. 적립(월 300만 + 2월 말 3,300만) 배율은 참고열.', '']
RES = {}
for ptitle, start, names in PERIODS:
    dates, EQ = curves(start, names)
    month_end = [i for i in range(len(dates) - 1) if dates[i].month != dates[i + 1].month]
    year_end = [i for i in range(len(dates) - 1) if dates[i].month == 2 and dates[i + 1].month == 3]
    W = {nm: windows(dates, EQ[nm], month_end, year_end) for nm in names}
    nwin = len(W[names[0]])
    L += [f"## {ptitle}", '', f"공통 거래일 {dates[0]} ~ {dates[-1]} · 7년 창 {nwin}개 (시작 {W[names[0]][0]['start']} ~ {W[names[0]][-1]['start']})", '',
          '| 전략 | **최악** | 하위 10% | 중앙값 | 최선 | 원금 미달 창 | 적립 배율 최악 / 중앙 |', '|---|---|---|---|---|---|---|']
    RES[ptitle] = {}
    for nm in names:
        p = pick(W[nm], 'lump')
        pd_ = pick(W[nm], 'dca_ratio')
        loss = sum(1 for r in W[nm] if r['lump'] < LUMP) / nwin
        cells = [f"{p[k]['cagr']*100:.1f}% ({p[k]['lump']/1e8:.2f}억 · {p[k]['start']} · {p[k]['mdd']*100:.0f}%)" for k in ('최악', '하위 10%', '중앙값', '최선')]
        cells[0] = f"**{cells[0]}**"
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {loss*100:.0f}% | {pd_['최악']['dca_ratio']:.2f} / {pd_['중앙값']['dca_ratio']:.2f} |")
        RES[ptitle][nm] = {k: (round(p[k]['cagr'], 4), str(p[k]['start']), round(p[k]['mdd'], 3)) for k in p}
    L.append('')
write_md(Path(__file__).resolve().parent / 'STAGE19B_SPY_7Y.md', L)
json.dump(RES, open(Path(__file__).resolve().parent / 'stage19b_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"총 {time.time()-T0:.1f}초")
