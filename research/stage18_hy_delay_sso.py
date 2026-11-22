# -*- coding: utf-8 -*-
"""18단계. (A) HY 공표 1일 지연 재검증 + (B) SSO/QLD 레버리지 포트폴리오 -> STAGE18_HY_DELAY_SSO.md
A. HY 시계열을 1거래일 뒤로(t 일 판정에 t−1 일 HY). 성적 현행 vs 지연, 달라진 매매 전부, 사건 매도일.
B. (지연 HY 로) SSO 단독 성적, 포트폴리오 P1 SPY/QQQ · P2 SPY/QLD · P3 SSO/QLD · P4 SSO/QQQ × {30/70, 50/50} 월간 리밸런스, 2006-06~ · 2011-09~."""
import datetime as dt
import json
import math
from bisect import bisect_right
from mahy_lib import *

A_, hd, hv, sig = load_all()
d_, c_, a_ = fetch_yahoo('SSO')
A_['SSO'] = Asset('SSO', d_, c_, a_)
SIGNAL_INDEX['SSO'] = '^GSPC'
D = dt.date
END = A_['SPY'].dates[-1]
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1), 'QLD': D(2006, 6, 21), 'SSO': D(2006, 6, 21)}
W2011 = D(2011, 9, 1)
L06 = D(2006, 6, 21)
SYMS = ['SPY', 'QQQ', 'QLD']
HD1, HV1 = hd[1:], hv[:-1]          # 지연: 날짜 hd[i] 에 hv[i-1]
SLOW = [('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS_A = [('2020-03', D(2020, 2, 1), D(2020, 4, 30)), ('2011-06', D(2011, 5, 1), D(2011, 10, 31)), ('2008-10', D(2008, 9, 1), D(2008, 12, 31)), ('2007-10 (2008 방어 시작)', D(2007, 9, 1), D(2007, 12, 31))]
CACHE = {}


def run(sym, delay, start=None, end=END, cost=0.0):
    start = start or FULL[sym]
    key = (sym, delay, start, end, cost)
    if key in CACHE:
        return CACHE[key]
    idx = SIGNAL_INDEX[sym]
    h = (HD1, HV1) if delay else (hd, hv)
    daily = build_daily(A_[sym], sig[idx][0], sig[idx][1], h[0], h[1], start, end)
    ds, adj = daily['dates'], daily['adj']
    exp = exposure_baseline(daily['ma_def'], daily['hy_def'])
    eq, tr = simulate(ds, adj, exp, cost_rt=cost)
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'exp': exp, 'daily': daily}
    CACHE[key] = r
    return r


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def dca(dates, eq, N):
    n = len(dates)
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    j, ratios = 0, []
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        a, b = bisect_right(month_end, i), bisect_right(month_end, j)
        mes = month_end[a:b]
        if mes:
            ratios.append(sum(eq[j] / eq[m] for m in mes) / len(mes))
    s = sorted(ratios)
    return (s[0], s[len(s) // 2]) if s else (None, None)


L = ['# 18단계. (A) HY 공표 1일 지연 재검증 + (B) SSO/QLD 레버리지 포트폴리오', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {END} · 현행 룰(MA200 15/15 · HY 126·1.0·5/20) · 이자 0 · 비용 0 · 신호 종가 → 다음 거래일 종가 체결", '',
     '> **2000년형 미검증**: SSO · QLD 모두 2006-06-21 상장. 이 단계의 레버리지 결과에는 2000~2002 닷컴 약세장이 없다. 1999~ QQQ 룰 결과(2000 포함)와 직접 비교하지 말 것.', '',
     '## A. HY 1일 지연', '',
     'HY 시계열(FRED HY-OAS, 날짜 d 의 값)을 하루 밀어 d 의 판정에 d−1 값을 사용(HY 자체 영업일 기준 1관측 지연). MA leg · 체결 규칙 불변. 판정: 모든 자산·구간에서 Calmar 차 ≤0.02 AND MDD 차 ≤1%p 이면 "무해 확인".', '']
WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
HEAD = '| 자산 | 현행 CAGR / MDD / Calmar / 매매 / 침수 | 지연 CAGR / MDD / Calmar / 매매 / 침수 | Calmar 차 | MDD 차 %p | 판정 |\n|---|---|---|---|---|---|'
harm = []
for wname, smap in WINS:
    L += [f"### 성적 × {wname}", '', HEAD]
    for s in SYMS:
        r0, r1 = run(s, False, smap[s]), run(s, True, smap[s])
        m0, m1 = r0['m'], r1['m']
        dc, dm = m1['calmar'] - m0['calmar'], (m1['mdd'] - m0['mdd']) * 100
        ok = abs(dc) <= 0.02 and abs(dm) <= 1.0
        harm.append(ok)
        L.append(f"| {s} | {m0['cagr']*100:.2f}% / {m0['mdd']*100:.1f}% / {m0['calmar']:.2f} / {len(r0['tr'])} / {m0['uw_years']:.1f}년 | {m1['cagr']*100:.2f}% / {m1['mdd']*100:.1f}% / {m1['calmar']:.2f} / {len(r1['tr'])} / {m1['uw_years']:.1f}년 | {dc:+.3f} | {dm:+.2f} | {'O' if ok else '**X**'} |")
    L.append('')
VERDICT_A = '무해 확인' if all(harm) else '봇 실행 시각 조정 필요'
L += [f"**A 판정: {VERDICT_A}** ({sum(harm)}/{len(harm)} 셀 통과)", '']

# 달라진 매매
L += ['### 매도·매수일이 달라진 건 (전 기간) — 현행 체결일 → 지연 체결일 (거래일 차, 체결가 차 = 지연가/현행가 − 1)', '', '| 자산 | 방향 | 현행 체결 | 지연 체결 | 거래일 차 | 가격 차 | 트리거(현행) |', '|---|---|---|---|---|---|---|']
n_diff = 0
for s in SYMS:
    r0, r1 = run(s, False), run(s, True)
    pos = {d: i for i, d in enumerate(r0['dates'])}
    t0 = [(d, 'sell' if b < a else 'buy', p) for d, a, b, p in r0['tr']]
    t1 = [(d, 'sell' if b < a else 'buy', p) for d, a, b, p in r1['tr']]
    used = set()
    for d, side, p in t0:
        k = pos[d]
        trig = ('MA' if r0['daily']['ma_def'][k - 1] else '') + ('+HY' if r0['daily']['hy_def'][k - 1] else '') if side == 'sell' else '복귀'
        trig = trig.lstrip('+')
        cands = [(abs((d2 - d).days), j) for j, (d2, side2, p2) in enumerate(t1) if side2 == side and j not in used and abs((d2 - d).days) <= 60]
        if not cands:
            L.append(f"| {s} | {side} | {d} {p:.2f} | **없음(소멸)** | | | {trig} |")
            n_diff += 1
            continue
        _, j = min(cands)
        used.add(j)
        d2, _, p2 = t1[j]
        if d2 != d:
            n_diff += 1
            L.append(f"| {s} | {side} | {d} {p:.2f} | {d2} {p2:.2f} | {pos.get(d2, pos[d]) - pos[d]:+d} | {p2/p*100-100:+.2f}% | {trig} |")
    for j, (d2, side2, p2) in enumerate(t1):
        if j not in used:
            n_diff += 1
            L.append(f"| {s} | {side2} | **없음(신규)** | {d2} {p2:.2f} | | | |")
L += ['', f"달라진 건 합계 {n_diff} (세 자산 체결 합계 현행 {sum(len(run(s, False)['tr']) for s in SYMS)}건 중). 하루 차는 HY 지연이 5일 연속 진입 확정을 하루 늦추거나 20일 해제를 하루 늦춘 것.", '']

# 사건 매도일
L += ['### 사건별 매도일 비교 (체결일 · 수정종가)', '', '| 사건 | 자산 | 현행 | 지연 |', '|---|---|---|---|']
for ename, a, b in EVENTS_A:
    for s in SYMS:
        if a < FULL[s]:
            continue
        cells = []
        for delay in (False, True):
            r = run(s, delay)
            sells = [(d, p) for d, x, y, p in r['tr'] if y < x and a <= d <= b]
            if sells:
                cells.append(' · '.join(f"{d} {p:.2f}" for d, p in sells))
            else:
                k0 = next(i for i, d in enumerate(r['dates']) if d >= a)
                if r['exp'][k0 - 1] == 0.0:
                    last_sell = max((d for d, x, y, p in r['tr'] if y < x and d < a), default=None)
                    cells.append(f"방어 중 ({last_sell} 매도부터)")
                else:
                    cells.append('매도 없음')
        L.append(f"| {ename} | {s} | {cells[0]} | {cells[1]} |")
L.append('')

# ---------------------------------------------------------------- B
L += ['## B. SSO 포함 레버리지 포트폴리오 (HY 1일 지연 반영)', '',
      '### B-1. SSO 단독에 현행 룰 (신호 ^GSPC, 2006-06-21~)', '',
      '| 자산·룰 | 구간 | CAGR | MDD | Calmar | 매매 | 최장침수 | SPY 룰 대비 MDD 배율 | 2008 낙폭 | 2020 | 2022 | 2025 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
EV_B1 = [('2008', D(2007, 10, 1), D(2009, 3, 31)), ('2020', D(2020, 2, 1), D(2020, 4, 30)), ('2022', D(2022, 1, 1), D(2022, 12, 31)), ('2025', D(2025, 2, 1), D(2025, 4, 30))]
for wname, start in (('2006-06~', L06), ('2011-09~', W2011)):
    rows = []
    rs = run('SPY', True, start)
    rows.append(('SPY 룰', rs['dates'], rs['eq'], rs['tr']))
    ro = run('SSO', True, start)
    rows.append(('SSO 룰', ro['dates'], ro['eq'], ro['tr']))
    dsb, eqb, mb = buy_hold(A_['SSO'], start, END)
    rows.append(('SSO B&H', dsb, eqb, []))
    dsq, eqq, mq = buy_hold(A_['SPY'], start, END)
    rows.append(('SPY B&H', dsq, eqq, []))
    for name, ds, eq, tr in rows:
        m = metrics(ds, eq)
        evs = []
        for en, a, b in EV_B1:
            if a < start:
                evs.append('—')
                continue
            w = window_stats(ds, eq, a, b)
            evs.append(f"{w['mdd']*100:.1f}%" if w else '—')
        L.append(f"| {name} | {wname} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(tr) if tr else '—'} | {m['uw_years']:.1f}년 | {m['mdd']/rs['m']['mdd']:.2f}× | " + ' | '.join(evs) + ' |')
L += ['', '낙폭 = 그 구간 안에서 (전 구간 러닝피크 기준) 최대 낙폭.', '']

# 포트폴리오
PORTS = [('P1 SPY/QQQ', 'SPY', 'QQQ'), ('P2 SPY/QLD', 'SPY', 'QLD'), ('P3 SSO/QLD', 'SSO', 'QLD'), ('P4 SSO/QQQ', 'SSO', 'QQQ')]
WTS = [(0.3, 0.7), (0.5, 0.5)]
PRES = {}
L += ['### B-2. 포트폴리오 4종 × 비중(S&P 슬리브/나스닥 슬리브) · 월간 리밸런스 · 슬리브별 자기 지수 룰(HY 지연)', '',
      '적립 = 매월 말 100 투입, N년 뒤 평가액 ÷ 원금(매 거래일 시작) 최악 · 중앙. 동시 방어 = 두 슬리브가 같은 날 모두 방어(현금)였던 거래일 비율(^GSPC 룰 · ^NDX 룰 이라 P1~P4 동일).', '']
for wname, start in (('2006-06~', L06), ('2011-09~', W2011)):
    # 동시 방어 비율
    rg, rn = run('SPY', True, start), run('QQQ', True, start)
    pg, pn = dict(zip(rg['dates'], rg['exp'])), dict(zip(rn['dates'], rn['exp']))
    common = sorted(set(pg) & set(pn))
    both = sum(1 for d in common if pg[d] == 0 and pn[d] == 0)
    either = sum(1 for d in common if pg[d] == 0 or pn[d] == 0)
    L += [f"#### {wname} — 동시 방어 {both}/{len(common)} 거래일 = {both/len(common)*100:.1f}% (어느 한쪽 방어 {either/len(common)*100:.1f}%)", '',
          '| 포트 | 비중 | CAGR | MDD | Calmar | 최장침수 | 적립 N=3 최악 / 중앙 | 적립 N=7 최악 / 중앙 |', '|---|---|---|---|---|---|---|---|']
    for pname, s1, s2 in PORTS:
        for w in WTS:
            ds, eq, tr, m = build_portfolio(A_, sig, HD1, HV1, [(s1, w[0]), (s2, w[1])], start, END)
            d3, d7 = dca(ds, eq, 3), dca(ds, eq, 7)
            PRES[(pname, w, wname)] = {'dates': ds, 'eq': eq, 'm': m, 'd3': d3, 'd7': d7}
            L.append(f"| {pname} | {int(w[0]*100)}/{int(w[1]*100)} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {m['uw_years']:.1f}년 | {d3[0]:.3f} / {d3[1]:.3f} | {d7[0]:.3f} / {d7[1]:.3f} |")
    L.append('')

# P3 vs P2
L += ['### B-3. P3(SSO/QLD) − P2(SPY/QLD) 차이의 출처 — SSO 슬리브가 더한 수익 vs 더한 낙폭 (2006-06~)', '',
      '구간 수익 = 포트 평가액 변화 %, 구간 낙폭 = 구간 안 최대 낙폭(전 구간 러닝피크 기준). 차이 = P3 − P2 (%p). 강세장(나머지) = 아래 구간을 뺀 모든 날의 누적.', '']
REG = SLOW + FAST
for w in WTS:
    p2, p3 = PRES[('P2 SPY/QLD', w, '2006-06~')], PRES[('P3 SSO/QLD', w, '2006-06~')]
    L += [f"#### 비중 {int(w[0]*100)}/{int(w[1]*100)}", '', '| 구간 | P2 수익 | P3 수익 | 수익 차 %p | P2 낙폭 | P3 낙폭 | 낙폭 차 %p |', '|---|---|---|---|---|---|---|']
    ds = p2['dates']
    in_reg = [False] * len(ds)
    for name, a, b in REG:
        w2, w3 = window_stats(ds, p2['eq'], a, b), window_stats(ds, p3['eq'], a, b)
        for i, d in enumerate(ds):
            if a <= d <= b:
                in_reg[i] = True
        L.append(f"| {name} | {w2['ret']*100:+.1f}% | {w3['ret']*100:+.1f}% | {(w3['ret']-w2['ret'])*100:+.1f} | {w2['mdd']*100:.1f}% | {w3['mdd']*100:.1f}% | {(w3['mdd']-w2['mdd'])*100:+.1f} |")
    b2 = sum(math.log(p2['eq'][k] / p2['eq'][k - 1]) for k in range(1, len(ds)) if not in_reg[k])
    b3 = sum(math.log(p3['eq'][k] / p3['eq'][k - 1]) for k in range(1, len(ds)) if not in_reg[k])
    L.append(f"| 강세장(나머지, log 누적) | {(math.exp(b2)-1)*100:+.0f}% | {(math.exp(b3)-1)*100:+.0f}% | {(b3-b2)*100:+.0f} (log) | | | |")
    # 연도별
    yr2, yr3 = {}, {}
    for k in range(1, len(ds)):
        y = ds[k].year
        yr2[y] = yr2.get(y, 0) + math.log(p2['eq'][k] / p2['eq'][k - 1])
        yr3[y] = yr3.get(y, 0) + math.log(p3['eq'][k] / p3['eq'][k - 1])
    L += ['', '연도별 P3 − P2 (log %p): ' + ' · '.join(f"{y} {(yr3[y]-yr2[y])*100:+.0f}" for y in sorted(yr2)), '']

# 순위
L += ['## 결론 (채택 기준 없음 · 비중·레버리지 결정용 자료)', '']
for wname in ('2006-06~', '2011-09~'):
    items = [(pname, w) for pname, _, _ in PORTS for w in WTS]
    by_d7 = sorted(items, key=lambda x: -PRES[(x[0], x[1], wname)]['d7'][0])
    by_mdd = sorted(items, key=lambda x: -PRES[(x[0], x[1], wname)]['m']['mdd'])
    L.append(f"- **{wname} 7년 적립 최악 비율 순위**: " + ' > '.join(f"{p} {int(w[0]*100)}/{int(w[1]*100)} ({PRES[(p, w, wname)]['d7'][0]:.2f})" for p, w in by_d7))
    L.append(f"- **{wname} MDD 순위(작은 순)**: " + ' > '.join(f"{p} {int(w[0]*100)}/{int(w[1]*100)} ({PRES[(p, w, wname)]['m']['mdd']*100:.1f}%)" for p, w in by_mdd))
L += ['', '(표를 보고 작성)', '']
write_md(Path(__file__).resolve().parent / 'STAGE18_HY_DELAY_SSO.md', L)
out = {'A_verdict': VERDICT_A, 'A_diff_trades': n_diff,
       'A': {s: {w: {'cur': run(s, False, smap[s])['m'], 'delay': run(s, True, smap[s])['m']} for w, smap in [('full', FULL), ('2011', {x: W2011 for x in SYMS})]} for s in SYMS},
       'ports': {f"{p} {int(w[0]*100)}/{int(w[1]*100)} {wn}": {'m': v['m'], 'd3': v['d3'], 'd7': v['d7']} for (p, w, wn), v in PRES.items()}}
with open(Path(__file__).resolve().parent / 'stage18_result.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('done', VERDICT_A, n_diff)
