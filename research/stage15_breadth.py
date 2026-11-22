# -*- coding: utf-8 -*-
"""15단계. 시장 폭(breadth) 데이터 구축 + 사전확인 -> STAGE15_BREADTH_PRECHECK.md (백테스트 없음)
A. 현재 구성종목(위키피디아, 생존 편향 있음) 일별 수정종가로 (a) 종가>자기 200일선 비율 (b) 종가>자기 50일선 비율 (c) (a)의 20거래일 변화량.
   분모 = 그날 해당 이평이 계산되는(데이터 있는) 종목 수. 교차 확인 = RSP/SPY · QQEW/QQQ 비율 20일 변화율과의 상관.
B. 현행 룰 방어 진입(매도) 체결일마다 (a)(b)(c) 기록 → 진짜(싸게 되삼) / 가짜(2단계 22건) 비교, 임계값 격자 걸러짐/놓침."""
import csv
import datetime as dt
import json
import math
import statistics as stx
from pathlib import Path
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
HERE = Path(__file__).resolve().parent
BD = HERE / 'data' / 'breadth'
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1)}
IDX_OF = {'SPY': 'spx', 'QQQ': 'ndx'}
CAL_OF = {'spx': '^GSPC', 'ndx': '^NDX'}
LAG = 20
GRID_AB = [30, 40, 50, 60]
GRID_C = [-20, -10, 0]
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
log = json.loads((BD / 'fetch_log.json').read_text(encoding='utf-8'))
TICK = {'spx': log['spx'], 'ndx': log['ndx']}
OK = set(t for t in log['spx'] + log['ndx'] if t not in log['failed'])


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def read_stock(t):
    f = BD / f"{t.replace('.', '-')}.csv"
    ds, adj = [], []
    with f.open(encoding='utf-8') as fh:
        r = csv.reader(fh)
        next(r)
        for row in r:
            ds.append(D.fromisoformat(row[0]))
            adj.append(float(row[2]))
    return ds, adj


def breadth(key):
    """-> dates(cal), rows dict date -> (n200, up200, n50, up50)"""
    f = BD / f'breadth_{key}.csv'
    cal = set(A_[CAL_OF[key]].dates)
    acc = {}
    used = 0
    for t in TICK[key]:
        if t not in OK:
            continue
        used += 1
        ds, adj = read_stock(t)
        m200, m50 = rolling_mean(adj, 200), rolling_mean(adj, 50)
        for d, a, x, y in zip(ds, adj, m200, m50):
            if d not in cal:
                continue
            c = acc.setdefault(d, [0, 0, 0, 0])
            if x is not None:
                c[0] += 1
                c[1] += a > x
            if y is not None:
                c[2] += 1
                c[3] += a > y
    dates = sorted(d for d in acc if acc[d][0] > 0)
    pa = [acc[d][1] / acc[d][0] * 100 for d in dates]
    pb = [acc[d][3] / acc[d][2] * 100 if acc[d][2] else None for d in dates]
    pc = [None] * len(dates)
    for i in range(LAG, len(dates)):
        pc[i] = pa[i] - pa[i - LAG]
    with f.open('w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['date', 'n_ma200', 'pct_above_ma200', 'n_ma50', 'pct_above_ma50', 'chg20_pct_above_ma200'])
        for i, d in enumerate(dates):
            w.writerow([d.isoformat(), acc[d][0], f"{pa[i]:.2f}", acc[d][2], f"{pb[i]:.2f}" if pb[i] is not None else '', f"{pc[i]:.2f}" if pc[i] is not None else ''])
    return {'dates': dates, 'n': [acc[d][0] for d in dates], 'a': pa, 'b': pb, 'c': pc, 'used': used,
            'map': {d: (pa[i], pb[i], pc[i], acc[d][0]) for i, d in enumerate(dates)}}


def corr(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy) if sx and sy else float('nan')


def cross_check(key, num, den, start):
    """num/den 비율의 20일 변화율(%) vs (a) 수준 · (c) 의 상관."""
    dn, _, an = fetch_yahoo(num)
    dd, _, ad = fetch_yahoo(den)
    md = dict(zip(dd, ad))
    ratio = {d: a / md[d] for d, a in zip(dn, an) if d in md and d >= start}
    rd = sorted(ratio)
    rv = [ratio[d] for d in rd]
    chg = {rd[i]: (rv[i] / rv[i - LAG] - 1) * 100 for i in range(LAG, len(rd))}
    bm = BR[key]['map']
    common = [d for d in chg if d in bm and bm[d][2] is not None]
    x = [chg[d] for d in common]
    return {'n': len(common), 'first': common[0], 'last': common[-1],
            'corr_c': corr(x, [bm[d][2] for d in common]), 'corr_a': corr(x, [bm[d][0] for d in common])}


BR = {k: breadth(k) for k in ('spx', 'ndx')}
XC = {'spx': cross_check('spx', 'RSP', 'SPY', D(2003, 5, 1)), 'ndx': cross_check('ndx', 'QQEW', 'QQQ', D(2006, 5, 1))}

# ---------------------------------------------------------------- B. 매도 체결일 기록
def sells(sym):
    idx = SIGNAL_INDEX[sym]
    daily = build_daily(A_[sym], sig[idx][0], sig[idx][1], hd, hv, FULL[sym])
    ds, adj = daily['dates'], daily['adj']
    exp = exposure_baseline(daily['ma_def'], daily['hy_def'])
    eq, tr = simulate(ds, adj, exp)
    bm = BR[IDX_OF[sym]]['map']
    out = []
    in_def, i0 = False, None
    for k in range(1, len(ds)):
        d_prev = exp[k - 1] == 0.0
        if d_prev and not in_def:
            in_def, i0 = True, k
        elif not d_prev and in_def:
            out.append((i0, k, False))
            in_def = False
    if in_def:
        out.append((i0, len(ds) - 1, True))
    eps = []
    for i0, i1, open_ in out:
        trig = ('MA' if daily['ma_def'][i0 - 1] else '') + ('+' if daily['ma_def'][i0 - 1] and daily['hy_def'][i0 - 1] else '') + ('HY' if daily['hy_def'][i0 - 1] else '')
        b = bm.get(ds[i0])
        bprev = bm.get(ds[i0 - 1])
        eps.append({'sell': ds[i0], 'buy': ds[i1], 'open': open_, 'cost': adj[i1] / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[i1]), 'trig': trig,
                    'a': b[0] if b else None, 'b': b[1] if b else None, 'c': b[2] if b else None, 'n': b[3] if b else None, 'a_prev': bprev[0] if bprev else None})
    for e in eps:
        if e['tag'] == '강세장' and not e['open']:
            e['group'] = '가짜'
        elif e['cost'] < 0 and not e['open']:
            e['group'] = '진짜'
        else:
            e['group'] = '기타'
    return eps


EPS = {s: sells(s) for s in ('SPY', 'QQQ')}


def grp(sym_list, g):
    return [e for s in sym_list for e in EPS[s] if e['group'] == g]


def mmm(vals):
    v = [x for x in vals if x is not None]
    return f"{min(v):.0f} / {stx.median(v):.0f} / {max(v):.0f} (n={len(v)})" if v else '—'


# ---------------------------------------------------------------- 보고서
L = ['# 15단계. 시장 폭(breadth) — 데이터 구축 + 사전확인 (백테스트 없음)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 구성종목 수집 {log['generated']}", '',
     '> **생존 편향 경고**: 구성종목은 **현재(2026-11)** S&P500 · 나스닥100 명단(위키피디아)이다. 과거 시점에 지수에 있었다가 빠진 종목(파산 · 피인수 · 탈락)은 없고, 지금 있는 종목의 과거만 본다. 따라서 과거의 폭 지표는 실제보다 **건강하게(높게)** 치우쳐 있을 가능성이 크고, 특히 2000~2002 · 2008 의 값은 당시 실시간 값과 다르다. 초기 연도는 표본 수도 적다(아래 표). 여기서 얻은 임계값은 실시간 폭 데이터로 다시 확인해야 한다.', '',
     '## A. 데이터', '',
     f"- 위키피디아: S&P500 {log['n_spx']} 종목(`List of S&P 500 companies`) · 나스닥100 {log['n_ndx']} 종목(`List of NASDAQ-100 companies` — 2026-07-09 Nasdaq-100 문서에서 분리) · 합집합 {log['n_union']} · 겹침 {log['n_spx'] + log['n_ndx'] - log['n_union']}.",
     f"- Yahoo v8 일별 수정종가 1996-01~ (`data/breadth/<티커>.csv`, BRK.B→BRK-B 식 변환). 성공 {log['ok']} / 실패 {len(log['failed'])}: " + (', '.join(f"{t}({v})" for t, v in log['failed'].items()) or '없음') + ' (short = 상장 250일 미만, notfound = Yahoo 에 없음).',
     f"- 폭 지표는 종목 자신의 **수정종가** 이평(분할 왜곡 방지). 분모 = 그날 그 이평(200일 · 50일)이 계산되는 종목 수. 달력 = 지수(^GSPC · ^NDX) 거래일. (c) = (a) − 20거래일 전 (a), %p. 파일 `data/breadth/breadth_spx.csv` · `breadth_ndx.csv`.", '',
     '### 표본 수(200일선 계산 가능 종목) 추이', '', '| 시점 | S&P500 (현재 503) | 나스닥100 (현재 101) |', '|---|---|---|']
for y in (1997, 1999, 2000, 2003, 2005, 2008, 2010, 2015, 2020, 2026):
    cells = []
    for k in ('spx', 'ndx'):
        br = BR[k]
        i = next((i for i, d in enumerate(br['dates']) if d >= D(y, 1, 1)), None)
        cells.append(f"{br['n'][i]}" if i is not None else '—')
    L.append(f"| {y}-01 | {cells[0]} | {cells[1]} |")
L += ['', '### 교차 확인 — 동일가중/시총가중 비율의 20거래일 변화율(%)과의 상관(피어슨)', '', '| 지수 | 비율 | 기간 | 표본일 | 상관: 비율 변화 vs (c) (a)의 20일 변화 | 상관: 비율 변화 vs (a) 수준 |', '|---|---|---|---|---|---|']
for k, lab_, pair in (('spx', 'S&P500', 'RSP/SPY'), ('ndx', '나스닥100', 'QQEW/QQQ')):
    x = XC[k]
    L.append(f"| {lab_} | {pair} | {x['first']} ~ {x['last']} | {x['n']} | {x['corr_c']:+.2f} | {x['corr_a']:+.2f} |")
L += ['', '(동일가중 ETF 가 시총가중을 이기는 20일 = 중소형 · 다수 종목이 상대적으로 강한 20일. (c) 와의 상관이 양수면 폭 지표가 실제 시장의 "다수 종목 상태" 변화를 따라간다는 뜻. 수준 (a) 와의 상관은 참고.)', '']

# 현재 값
for k, lab_ in (('spx', 'S&P500'), ('ndx', '나스닥100')):
    br = BR[k]
    L.append(f"- {lab_} 최근 값 {br['dates'][-1]}: (a) {br['a'][-1]:.0f}% · (b) {br['b'][-1]:.0f}% · (c) {br['c'][-1]:+.0f}%p · 표본 {br['n'][-1]}")
L.append('')

# ---------------------------------------------------------------- B
L += ['## B. 사전확인 — 현행 룰 방어 진입(매도) 체결일의 폭 지표', '',
      '그룹: **가짜** = 2단계 강세장 허위 경보 22건(SPY 10 · QQQ 12, 2단계 정의 그대로 — SPY 2015-08-13 은 −0.7% 로 싸게 되샀지만 2단계 목록에 있어 가짜로 둠) · **진짜** = 현행 복귀가가 매도가보다 싼 방어(2000 · 2008-10 · 2022, SPY 3 · QQQ 3) · **기타** = 둘 다 아닌 방어(빠른 폭락 2011 · 2018 · 2020 · 2025, 2007-07 — 비싸게 되샀지만 2단계가 허위 경보로 세지 않은 건). 트리거 = 매도 신호일에 켜진 leg.', '',
      '지시는 "MA leg 매도 체결일" 이나 22건 중 16건이 HY 단독 트리거라 **모든 방어 진입 체결일**을 기록하고 트리거 열로 구분(제가 정한 것). 폭 값은 체결일 종가 기준(괄호 = 전날 (a)). 표본 = 그날 200일선 계산 가능 종목 수.', '']
for s in ('SPY', 'QQQ'):
    L += [f"### {s} — 폭 지표 = {'S&P500' if s == 'SPY' else '나스닥100'} 구성종목", '',
          '| 그룹 | 매도 체결 | 트리거 | 구간 | 재매수 | 재매수/매도−1 | (a) >200일선 % (전날) | (b) >50일선 % | (c) 20일 변화 %p | 표본 |', '|---|---|---|---|---|---|---|---|---|---|']
    for g in ('진짜', '가짜', '기타'):
        for e in [x for x in EPS[s] if x['group'] == g]:
            L.append(f"| {g} | {e['sell']} | {e['trig']} | {e['tag']} | {'진행중' if e['open'] else e['buy']} | {e['cost']*100:+.1f}% | "
                     f"{e['a']:.0f} ({e['a_prev']:.0f}) | {e['b']:.0f} | {e['c']:+.0f} | {e['n']} |" if e['a'] is not None else f"| {g} | {e['sell']} | {e['trig']} | {e['tag']} | {e['buy']} | {e['cost']*100:+.1f}% | — | — | — | — |")
    L.append('')
L += ['### 그룹별 최소 / 중앙 / 최대 (SPY + QQQ 합산, 자산별은 위 표)', '', '| 지표 | 진짜 (6) | 가짜 (22) | 기타 |', '|---|---|---|---|']
for key, name in (('a', '(a) >200일선 %'), ('b', '(b) >50일선 %'), ('c', '(c) 20일 변화 %p')):
    L.append(f"| {name} | {mmm([e[key] for e in grp(('SPY', 'QQQ'), '진짜')])} | {mmm([e[key] for e in grp(('SPY', 'QQQ'), '가짜')])} | {mmm([e[key] for e in grp(('SPY', 'QQQ'), '기타')])} |")
L += ['', '### 임계값 격자 — "폭 지표 ≥ 임계값이면 매도 보류" 로 가정했을 때 가짜 중 걸러지는 건수 / 진짜 중 놓치는 건수', '',
      '걸러짐 = 그 값이 임계값 이상(시장 폭이 아직 건강) 인 가짜 매도. 놓침 = 같은 조건에 걸리는 진짜 매도(= 보류했으면 큰 하락을 맞음). ✓ 기준: 진짜 놓침 0 이고 가짜 걸러짐 ≥ 8 (22건 중).', '',
      '| 지표 | 임계값 | 가짜 걸러짐 SPY / QQQ / 합계(22) | 진짜 놓침 SPY / QQQ / 합계(6) | 기타 걸러짐 | 판정 |', '|---|---|---|---|---|---|']
CHECK = []
for key, name, grid in (('a', '(a) >200일선 %', GRID_AB), ('b', '(b) >50일선 %', GRID_AB), ('c', '(c) 20일 변화 %p', GRID_C)):
    for thr in grid:
        f_ = {s: sum(1 for e in EPS[s] if e['group'] == '가짜' and e[key] is not None and e[key] >= thr) for s in ('SPY', 'QQQ')}
        m_ = {s: sum(1 for e in EPS[s] if e['group'] == '진짜' and e[key] is not None and e[key] >= thr) for s in ('SPY', 'QQQ')}
        o_ = sum(1 for s in ('SPY', 'QQQ') for e in EPS[s] if e['group'] == '기타' and e[key] is not None and e[key] >= thr)
        ft, mt = f_['SPY'] + f_['QQQ'], m_['SPY'] + m_['QQQ']
        ok = mt == 0 and ft >= 8
        CHECK.append((name, thr, ft, mt, ok))
        L.append((f"| {name} | ≥ {thr:+d}%p | " if key == 'c' else f"| {name} | ≥ {thr}% | ") + f"{f_['SPY']} / {f_['QQQ']} / **{ft}** | {m_['SPY']} / {m_['QQQ']} / **{mt}** | {o_} | {'**✓**' if ok else '✗'} |")
L.append('')
L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(HERE / 'STAGE15_BREADTH_PRECHECK.md', L)
with open(HERE / 'stage15_result.json', 'w', encoding='utf-8') as f:
    json.dump({'eps': EPS, 'check': CHECK, 'xc': XC, 'used': {k: BR[k]['used'] for k in BR}}, f, ensure_ascii=False, indent=1, default=str)
print('done', [c for c in CHECK if c[4]])
