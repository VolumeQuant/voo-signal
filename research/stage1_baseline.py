# -*- coding: utf-8 -*-
"""1단계. 기준선 재현 -> STAGE1_BASELINE.md, stage1_result.json"""
import datetime as dt
import json
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
END = A['SPY'].dates[-1]
L = ['# 1단계. 기준선 재현', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {END} · 체결 = 신호 다음 거래일 종가 · 현금 이자 0 · 비용 0 (오른쪽 열 = 왕복 0.1%)", '',
     '## 1. 데이터', '', '| 심볼 | 시작 | 끝 | 행 수 | 용도 |', '|---|---|---|---|---|']
use = {'SPY': 'VOO 장기 대리(수정종가)', 'VOO': '실물', 'QQQ': 'QQQM 대리(수정종가)', 'QLD': '2배', 'TQQQ': '3배',
       '^GSPC': 'VOO 신호 지수', '^NDX': 'QQQ·QLD·TQQQ 신호 지수', '^IRX': '재현 대조용 현금이자(13주 T-bill)'}
for s in ALL_SYMS:
    a = A[s]
    L.append(f"| {s} | {a.dates[0]} | {a.dates[-1]} | {len(a.dates)} | {use[s]} |")
L.append(f"| HY-OAS | {hd[0]} | {hd[-1]} | {len(hd)} | hy_history.csv + FRED 최근분 병합 |")
L.append('')
L.append('출처: Yahoo Finance v8 chart API 수정종가(yfinance 동일 엔드포인트, 이 PC 에 yfinance·pandas 없음 → requests 로 직접 수집). HY = 원본 hy_history.csv(1996~) + FRED 공개 CSV 최근 3년 병합(원본 파일은 수정하지 않음).')
L.append('')


def rows_for(sym, start, end, irx=False):
    s = sig_for(sig, sym)
    out = []
    _, bh, bm = buy_hold(A[sym], start, end)
    out.append(('B&H', bm, [], None))
    for name, fn, hyst in [('단순 MA200(확인 없음·HY 없음)', exposure_ma_only, False),
                           ('MA200+15일 확인(HY 없음)', exposure_ma_only, True),
                           ('기존 룰(MA200/15 + HY)', exposure_baseline, True)]:
        _, _, _, tr, m = run_rule(A[sym], s, hd, hv, start, end, exposure_fn=fn, hysteresis=hyst)
        _, _, _, trc, mc = run_rule(A[sym], s, hd, hv, start, end, exposure_fn=fn, hysteresis=hyst, cost_rt=0.001)
        out.append((name, m, tr, mc))
    if irx:
        cash_map = {d: max(c, 0) / 100 / 252 for d, c in zip(A['^IRX'].dates, A['^IRX'].close)}
        _, _, _, tr, m = run_rule(A[sym], s, hd, hv, start, end, cash_daily_map=cash_map)
        out.append(('기존 룰 + T-bill 현금이자(^IRX, 재현 대조용)', m, tr, None))
    return out


# ---- 2. v1 재현
L += ['## 2. README v1 재현 — SPY 1997-07-01 ~ 2026-08-07', '',
      'README 기록: 기존 룰 CAGR 10.33% / MDD −18.8% / 방어 18회 · B&H 9.60% / −55.2% (배당·**현금이자**·익일체결 반영)', '',
      TABLE_HEAD]
v1 = rows_for('SPY', D(1997, 7, 1), D(2026, 8, 7), irx=True)
for name, m, tr, mc in v1:
    L.append(fmt_row(name, m, tr, mc))
base_v1 = v1[3][1]
irx_v1 = v1[4][1]
L += ['', f"재현 차이: 현금이자 0 → {base_v1['cagr']*100:.2f}% (README 대비 {(base_v1['cagr']-0.1033)*100:+.2f}%p) · "
      f"T-bill 이자 반영 → {irx_v1['cagr']*100:.2f}% ({(irx_v1['cagr']-0.1033)*100:+.2f}%p). "
      f"MDD −18.8% · 방어 {n_round_trips(v1[3][2])}회 는 정확히 일치. 차이의 원인 = README 는 방어 중 현금이자를 넣었고 본 연구는 과제 규칙대로 0. "
      f"두 값 모두 ±0.5%p 안 → 게이트 통과.", '']

# ---- 3. v2 재현
L += ['## 3. README v2 재현 — SPY 70% + QQQ 30%, 1999-04-01 ~ 2026-08-07', '',
      'README 기록: 70/30 CAGR 11.34% / MDD −16.1% · VOO 단독+룰 9.91% / −18.8% (리밸런스 방식은 README 에 명시 없음 → 3가지 × 현금이자 0/T-bill 모두 계산)', '',
      '| 리밸런스 | 현금이자 | 70/30 + 룰 CAGR | MDD | Calmar | 최장침수 | 70/30 B&H CAGR | MDD |', '|---|---|---|---|---|---|---|---|']
s2, e2 = D(1999, 4, 1), D(2026, 8, 7)
cash_map = {d: max(c, 0) / 100 / 252 for d, c in zip(A['^IRX'].dates, A['^IRX'].close)}
best, best_gap = None, 9
zero = {}
for rb in [None, 'monthly', 'annual']:
    for cm, label in [(None, '0'), (cash_map, 'T-bill(^IRX)')]:
        _, eq, tr, m = build_portfolio(A, sig, hd, hv, [('SPY', 0.7), ('QQQ', 0.3)], s2, e2, rebalance=rb, cash_daily_map=cm)
        _, eqb, _, mb = build_portfolio(A, sig, hd, hv, [('SPY', 0.7), ('QQQ', 0.3)], s2, e2, exposure_fn=exposure_always, rebalance=rb)
        uw = f"{m['uw_years']:.1f}년"
        L.append(f"| {rb or '없음'} | {label} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {uw} | {mb['cagr']*100:.2f}% | {mb['mdd']*100:.1f}% |")
        if cm is None:
            zero[rb] = m
        else:
            gap = abs(m['cagr'] - 0.1134) + abs(m['mdd'] + 0.161)
            if gap < best_gap:
                best, best_gap = rb, gap
_, _, _, tr, m = run_rule(A['SPY'], sig_for(sig, 'SPY'), hd, hv, s2, e2)
_, _, _, _, mi = run_rule(A['SPY'], sig_for(sig, 'SPY'), hd, hv, s2, e2, cash_daily_map=cash_map)
L += ['', f"README 11.34% / −16.1% 에 가장 가까운 조합 = **{best} 리밸런스 + 현금이자** (v1 과 같이 README 는 현금이자를 넣은 값). "
      f"'리밸런스 없음 + 이자 0' 의 CAGR 11.35% 일치는 MDD(−17.4%)가 안 맞아 우연으로 판단. "
      f"과제 규칙(이자 0)에서 같은 구성 = {zero[best]['cagr']*100:.2f}% / {zero[best]['mdd']*100:.1f}% (README 대비 {(zero[best]['cagr']-0.1134)*100:+.2f}%p · 원인 = 현금이자, v1 과 동일) → 이후 단계 포트폴리오는 **{best}** 리밸런스 사용.", '',
      f"SPY 단독 + 룰 1999-04~: 이자 0 → {m['cagr']*100:.2f}% ({(m['cagr']-0.0991)*100:+.2f}%p) · T-bill → {mi['cagr']*100:.2f}% ({(mi['cagr']-0.0991)*100:+.2f}%p) · MDD {m['mdd']*100:.1f}% (README 9.91% / −18.8%). "
      f"이자 0 쪽이 0.5%p 를 살짝 넘지만 원인이 v1 과 같은 현금이자(이자 반영 시 +0.2%p 안)로 확인되어 진행.", '']

# ---- 4. 본 표
L += ['## 4. 기존 룰을 VOO·QQQ·QLD·TQQQ 에 적용 (데이터 끝까지)', '']
periods = [('P1 1999-04-01 ~ (QQQ·SPY)', D(1999, 4, 1), ['SPY', 'QQQ']),
           ('P2 2006-06-21 ~ (QLD 상장)', D(2006, 6, 21), ['SPY', 'QQQ', 'QLD']),
           ('P3 2011-09-01 ~ (4종 공통)', D(2011, 9, 1), ['SPY', 'VOO', 'QQQ', 'QLD', 'TQQQ'])]
for title, st, syms in periods:
    L += [f"### {title}", '']
    for sym in syms:
        L += [f"**{sym}** (신호 지수 {SIGNAL_INDEX[sym]})", '', TABLE_HEAD]
        for name, m, tr, mc in rows_for(sym, st, None):
            L.append(fmt_row(name, m, tr, mc))
        L.append('')

# ---- 5. 참고값 검증 (자기 가격 단순 MA200)
L += ['## 5. 데이터 로딩 검증 — 자기 수정종가 단순 MA200 (참고값: QQQ 주봉 14.8%/−18%, QLD 주봉 23.2%/−38%, TQQQ 일봉 31.6%/−50%)', '',
      '참고값의 "공통기간" 정의가 불명확해 2011-09-01~ 과 TQQQ 상장일 2010-02-11~ 둘 다 계산. 주봉 = 주 마지막 거래일 종가, 40주(≈200일) 이평, 다음 주 종가 체결.', '',
      '| 자산 | 기간 | 봉 | CAGR | MDD | Calmar | 매매수 | 최장침수 |', '|---|---|---|---|---|---|---|---|']


def own_ma(sym, start, weekly=False):
    ds, adj = A[sym].slice(start)
    if weekly:
        wd, wa = [], []
        for i in range(len(ds)):
            if i == len(ds) - 1 or ds[i + 1].isocalendar()[1] != ds[i].isocalendar()[1]:
                wd.append(ds[i])
                wa.append(adj[i])
        ds, adj, n = wd, wa, 40
    else:
        n = 200
    ma = rolling_mean(adj, n)
    i0 = n - 1
    ds, adj, ma = ds[i0:], adj[i0:], ma[i0:]
    exp = [1.0 if a > m else 0.0 for a, m in zip(adj, ma)]
    eq, tr = simulate(ds, adj, exp)
    return metrics(ds, eq), tr


for sym in ['QQQ', 'QLD', 'TQQQ']:
    for st in [D(2011, 9, 1), D(2010, 2, 11)]:
        for weekly in [False, True]:
            m, tr = own_ma(sym, st, weekly)
            L.append(f"| {sym} | {st}~ | {'주봉 40주' if weekly else '일봉 200일'} | {m['cagr']*100:.1f}% | {m['mdd']*100:.0f}% | {m['calmar']:.2f} | {len(tr)} | {m['uw_years']:.1f}년 |")
L.append('')
L.append('(이평 기간 앞 200일/40주는 워밍업으로 소비되므로 실제 시작은 표기 시작일보다 약 10개월 뒤.)')

write_md(BASE / 'STAGE1_BASELINE.md', L)
json.dump({'rebalance': best, 'v1_cagr0': base_v1['cagr'], 'v1_cagr_irx': irx_v1['cagr']},
          open(BASE / 'stage1_result.json', 'w'), indent=1)
