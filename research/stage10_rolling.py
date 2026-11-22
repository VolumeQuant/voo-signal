# -*- coding: utf-8 -*-
"""10단계. 보유 기간별 자산 선택 — 롤링 윈도우 (수정: 매월 말 100 적립이 기본, 일시금은 참고) -> STAGE10_ROLLING.md
전략 8: 룰 {SPY, QQQ, QLD, TQQQ} · B&H {QQQ, QLD, TQQQ} · 룰 50/50(SPY/QQQ 대리, 월간 리밸런스)
N ∈ {1,2,3,5,7,10}년 · 매 거래일 시작. 구간 (a) 2010-02-11~ (b) 2006-06-21~(TQQQ 제외)
적립 = 시작일 뒤 매월 말 100 씩, 평가 = 시작 N년 뒤 → 비율 = 평가액 / 투입 원금. N=7 은 목돈 3.2억 + 월말 583만 금액 환산."""
import datetime as dt
import json
import math
import time
from bisect import bisect_right
from mahy_lib import *

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
NS = [1, 2, 3, 5, 7, 10]
LUMP, MONTHLY = 3.2e8, 583e4
PERIODS = [('(a) 2010-02-11~ (TQQQ 상장 이후 · 세 자산 공통) — ⚠️ 2000·2008형 느린 약세장 없음(2011·2018·2020·2022·2025 만)', D(2010, 2, 11),
            ['룰 SPY', '룰 QQQ', '룰 QLD', '룰 TQQQ', 'B&H QQQ', 'B&H QLD', 'B&H TQQQ', '룰 50/50']),
           ('(b) 2006-06-21~ (QLD 상장 이후 · 2008 포함 · TQQQ 없음)', D(2006, 6, 21),
            ['룰 SPY', '룰 QQQ', '룰 QLD', 'B&H QQQ', 'B&H QLD', '룰 50/50'])]


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def curves(start, names):
    out, axes = {}, {}
    for nm in names:
        kind, sym = nm.split(' ', 1)
        if sym == '50/50':
            ds, eq, _, _ = build_portfolio(A_, sig, hd, hv, [('SPY', 0.5), ('QQQ', 0.5)], start, rebalance='monthly')
        elif kind == '룰':
            d, _, eq, _, _ = run_rule(A_[sym], sig_for(sig, sym), hd, hv, start)
            ds = d['dates']
        else:
            ds, eq, _ = buy_hold(A_[sym], start)
        out[nm] = dict(zip(ds, eq))
        axes[nm] = ds
    common = sorted(set.intersection(*(set(a) for a in axes.values())))
    return common, {nm: [out[nm][d] for d in common] for nm in names}


def window_ends(dates):
    n = len(dates)
    ends = {}
    for N in NS:
        j, idx = 0, []
        for i in range(n):
            target = add_years(dates[i], N)
            while j < n and dates[j] < target:
                j += 1
            idx.append(j if j < n else None)
        ends[N] = idx
    return ends


def rolling(dates, eq, ends, month_end):
    """-> res[N] = list of (i, k_end, lump_ratio, lump_mdd, dca_ratio)"""
    n = len(dates)
    res = {N: [] for N in NS}
    for i in range(n):
        last = max((ends[N][i] for N in NS if ends[N][i] is not None), default=None)
        if last is None:
            break
        peak, mdd = eq[i], 0.0
        marks = {ends[N][i]: N for N in NS if ends[N][i] is not None}
        for k in range(i, last + 1):
            v = eq[k]
            if v > peak:
                peak = v
            dd = v / peak - 1
            if dd < mdd:
                mdd = dd
            if k in marks:
                N = marks[k]
                a = bisect_right(month_end, i)
                b = bisect_right(month_end, k)
                mes = month_end[a:b]
                dca = sum(eq[k] / eq[m] for m in mes) / len(mes) if mes else float('nan')
                res[N].append((i, k, eq[k] / eq[i], mdd, dca))
    return res


def q(vals, p):
    s = sorted(vals)
    k = (len(s) - 1) * p
    f, c = int(math.floor(k)), int(math.ceil(k))
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


L = ['# 10단계. 보유 기간별 자산 선택 — 롤링 윈도우 (적립 기준 · 일시금 참고)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 기존 룰 변경 없음(MA200 · 15/15 · HY) · 매 거래일 시작 · 이자 0 · 비용 0 · 합성 레버리지 없음", '',
     '**투입 방식(수정): 시작일 뒤 매월 말 100 씩 적립, 시작 N년 뒤 평가. 비율 = 평가액 ÷ 투입 원금(금액 무관).** 일시금(시작일 전액)은 참고열. 룰 전략은 시작일이 방어 중이면 현금으로 시작.',
     '셀 = 적립 비율 중앙값 / 하위 10% / 최악 · 적립 원금 손실 확률 · 적립 기준 "룰 QQQ 보다 못할 확률"(같은 윈도우) · 참고: 일시금 CAGR 중앙값 / 최악 · 일시금 경로 윈도우 MDD 중앙값 / 최악.', '']
SUMMARY, EMPH = {}, {}
for ptitle, start, names in PERIODS:
    dates, EQ = curves(start, names)
    ends = window_ends(dates)
    month_end = [i for i in range(len(dates) - 1) if dates[i].month != dates[i + 1].month]
    R = {nm: rolling(dates, EQ[nm], ends, month_end) for nm in names}
    L += [f"## {ptitle}", '', f"공통 거래일 {dates[0]} ~ {dates[-1]} ({len(dates)}일)", '']
    SUMMARY[ptitle], EMPH[ptitle] = {}, {}
    for N in NS:
        rows_ref = {i: d for i, _, _, _, d in R['룰 QQQ'][N]}
        nwin = len(R['룰 QQQ'][N])
        L += [f"### N = {N}년 — 윈도우 {nwin}개 (시작 {dates[0]} ~ {dates[R['룰 QQQ'][N][-1][0]]}) · 적립 {12*N}회", '',
              '| 전략 | 적립 비율 중앙값 | 하위 10% | **최악** | 적립 원금 손실 확률 | 룰 QQQ 보다 못할 확률 | 참고 일시금 CAGR 중앙 / 최악 | 일시금 MDD 중앙 / 최악 |', '|---|---|---|---|---|---|---|---|']
        stats = {}
        for nm in names:
            rows = R[nm][N]
            dca = [d for _, _, _, _, d in rows]
            cagr = [r ** (1 / N) - 1 for _, _, r, _, _ in rows]
            mdds = [m for _, _, _, m, _ in rows]
            st = {'med': q(dca, 0.5), 'p10': q(dca, 0.1), 'worst': min(dca), 'loss': sum(1 for d in dca if d < 1) / len(dca),
                  'worse': sum(1 for i, _, _, _, d in rows if d < rows_ref.get(i, d)) / len(rows),
                  'l_med': q(cagr, 0.5), 'l_worst': min(cagr), 'l_ratio_worst': min(r for _, _, r, _, _ in rows), 'mdd_med': q(mdds, 0.5), 'mdd_worst': min(mdds)}
            stats[nm] = st
            L.append(f"| {nm} | {st['med']:.2f} | {st['p10']:.2f} | **{st['worst']:.2f}** | {st['loss']*100:.0f}% | {st['worse']*100:.0f}% | {st['l_med']*100:.1f}% / {st['l_worst']*100:.1f}% | {st['mdd_med']*100:.1f}% / {st['mdd_worst']*100:.1f}% |")
        best_med = max(names, key=lambda nm: stats[nm]['med'])
        best_worst = max(names, key=lambda nm: stats[nm]['worst'])
        lb_med = max(names, key=lambda nm: stats[nm]['l_med'])
        lb_worst = max(names, key=lambda nm: stats[nm]['l_worst'])
        SUMMARY[ptitle][N] = (nwin, best_med, best_worst, lb_med, lb_worst, stats)
        L += ['', f"판정 N={N} (적립): 중앙값 최고 **{best_med}** · 최악 최고 **{best_worst}**" + ('' if best_med == best_worst else ' — **둘이 다름**') + f" · (참고 일시금: {lb_med} / {lb_worst})", '']
    L += ['### 판정 요약 (적립 기준 · 괄호 = 일시금 참고)', '', '| N | 윈도우 | 중앙값 최고 | 최악 최고 | 같은가 | 룰 QLD − 룰 QQQ 적립 비율: 중앙 / 하위10% / 최악 | 룰 TQQQ − 룰 QQQ |', '|---|---|---|---|---|---|---|']
    for N in NS:
        nwin, bm, bw, lm, lw, st = SUMMARY[ptitle][N]
        dq, dqq, dt_ = st['룰 QLD'], st['룰 QQQ'], st.get('룰 TQQQ')
        t_txt = f"{dt_['med']-dqq['med']:+.2f} / {dt_['p10']-dqq['p10']:+.2f} / {dt_['worst']-dqq['worst']:+.2f}" if dt_ else '—'
        L.append(f"| {N} | {nwin} | {bm} ({lm}) | {bw} ({lw}) | {'같음' if bm == bw else '**다름**'} | {dq['med']-dqq['med']:+.2f} / {dq['p10']-dqq['p10']:+.2f} / {dq['worst']-dqq['worst']:+.2f} | {t_txt} |")
    L.append('')
    # N=2·3 강조
    L += ['### ★ N = 2 · 3 — 전략별 적립 원금 대비 최악 비율 (일시금 최악 비율 참고)', '', '| 전략 | N=2 적립 최악 | N=2 손실 확률 | N=2 일시금 최악 | N=3 적립 최악 | N=3 손실 확률 | N=3 일시금 최악 |', '|---|---|---|---|---|---|---|']
    for nm in sorted(names, key=lambda x: -SUMMARY[ptitle][3][5][x]['worst']):
        s2, s3 = SUMMARY[ptitle][2][5][nm], SUMMARY[ptitle][3][5][nm]
        L.append(f"| {nm} | **{s2['worst']:.2f}** | {s2['loss']*100:.0f}% | {s2['l_ratio_worst']:.2f} | **{s3['worst']:.2f}** | {s3['loss']*100:.0f}% | {s3['l_ratio_worst']:.2f} |")
        EMPH[ptitle][nm] = (s2['worst'], s3['worst'])
    L.append('')
    # N=7 금액
    N = 7
    L += [f"### N = 7 금액 환산 — 목돈 {LUMP/1e8:.1f}억 + 월말 {MONTHLY/1e4:.0f}만 적립(84회, 투입 원금 {(LUMP+MONTHLY*84)/1e8:.2f}억) · 7년 뒤 도달 금액(억)", '',
          '| 전략 | 중앙값 | 하위 10% | 최악 | 원금 미달 확률 | 최악 시작일 | (적립만 100씩) 비율 최악 |', '|---|---|---|---|---|---|---|']
    for nm in names:
        eq = EQ[nm]
        finals = []
        for i, k_end, r, _, d in R[nm][N]:
            a, b = bisect_right(month_end, i), bisect_right(month_end, k_end)
            mes = month_end[a:b][:84]
            total = LUMP * r + sum(MONTHLY * eq[k_end] / eq[m] for m in mes)
            finals.append((total, dates[i]))
        vals = [f for f, _ in finals]
        worst = min(finals)
        principal = LUMP + MONTHLY * 84
        L.append(f"| {nm} | {q(vals, 0.5)/1e8:.1f} | {q(vals, 0.1)/1e8:.1f} | {worst[0]/1e8:.1f} | {sum(1 for v in vals if v < principal)/len(vals)*100:.0f}% | {worst[1]} | {SUMMARY[ptitle][7][5][nm]['worst']:.2f} |")
    L.append('')

L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE10_ROLLING.md', L)
json.dump({p[:3]: {str(N): [v[1], v[2]] for N, v in s.items()} for p, s in SUMMARY.items()}, open(__import__('mahy_lib').BASE / 'stage10_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f"총 {time.time()-T0:.1f}초")
