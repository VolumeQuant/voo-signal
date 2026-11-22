# -*- coding: utf-8 -*-
"""2단계. 한계 원인 분해 -> STAGE2_DECOMP.md"""
import datetime as dt
import math
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
SLOW = [('느린 약세장 2000 닷컴', D(2000, 3, 1), D(2002, 10, 31)),
        ('느린 약세장 2008 GFC', D(2007, 10, 1), D(2009, 3, 31)),
        ('느린 약세장 2022 긴축', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 폭락 2011-07~09', D(2011, 7, 1), D(2011, 9, 30)),
        ('빠른 폭락 2018-10~12', D(2018, 10, 1), D(2018, 12, 31)),
        ('빠른 폭락 2020-02~04', D(2020, 2, 1), D(2020, 4, 30)),
        ('빠른 폭락 2025-02~04', D(2025, 2, 1), D(2025, 4, 30))]


def regime_of(d):
    for name, a, b in SLOW:
        if a <= d <= b:
            return name
    for name, a, b in FAST:
        if a <= d <= b:
            return name
    return '강세장(나머지)'


L = ['# 2단계. 한계 원인 분해 — 기존 룰 − B&H 초과수익은 어디서 나오고 어디서 새는가', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 구간 정의: 느린 약세장 = 2000-03~2002-10 · 2007-10~2009-03 · 2022-01~12 / 빠른 폭락 = 2011-07~09 · 2018-10~12 · 2020-02~04 · 2025-02~04 / 나머지 = 강세장", '',
     '초과수익 기여 = 구간 안 일별 (ln 룰수익 − ln B&H수익) 합계. 표의 "초과(%p)" 는 그 합을 % 로 바꾼 값(복리 분해이므로 합계 = 전체 초과와 일치).', '']

for sym, start in [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]:
    s = sig_for(sig, sym)
    daily, exp, eq, tr, m = run_rule(A[sym], s, hd, hv, start)
    ds, adj = daily['dates'], daily['adj']
    _, _, eq_ma, tr_ma, m_ma = run_rule(A[sym], s, hd, hv, start, exposure_fn=exposure_ma_only)
    bh = [a / adj[0] for a in adj]
    mb = metrics(ds, bh)
    contrib, contrib_ma, days, bh_ret, st_ret = {}, {}, {}, {}, {}
    for k in range(1, len(ds)):
        r = regime_of(ds[k])
        le = math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
        le_ma = math.log(eq_ma[k] / eq_ma[k - 1]) - math.log(adj[k] / adj[k - 1])
        contrib[r] = contrib.get(r, 0) + le
        contrib_ma[r] = contrib_ma.get(r, 0) + le_ma
        days[r] = days.get(r, 0) + 1
        bh_ret[r] = bh_ret.get(r, 0) + math.log(adj[k] / adj[k - 1])
        st_ret[r] = st_ret.get(r, 0) + math.log(eq[k] / eq[k - 1])
    total = sum(contrib.values())
    L += [f"## {sym} {start} ~ {ds[-1]} — 기존 룰 {m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / Calmar {m['calmar']:.2f} · B&H {mb['cagr']*100:.2f}% / {mb['mdd']*100:.1f}% / {mb['calmar']:.2f} · MA만(HY 없음) {m_ma['cagr']*100:.2f}% / {m_ma['mdd']*100:.1f}% / {m_ma['calmar']:.2f}", '',
          '### 구간별 초과수익 기여', '',
          '| 구간 | 거래일 | B&H 수익 | 기존 룰 수익 | 초과(%p, log) | 전체 초과 대비 기여 | MA만(HY 없음) 초과(%p) |', '|---|---|---|---|---|---|---|']
    order = [n for n, _, _ in SLOW] + [n for n, _, _ in FAST] + ['강세장(나머지)']
    for r in order:
        if r not in days:
            continue
        L.append(f"| {r} | {days[r]} | {(math.exp(bh_ret[r])-1)*100:+.1f}% | {(math.exp(st_ret[r])-1)*100:+.1f}% | {contrib[r]*100:+.1f} | {contrib[r]/total*100:+.0f}% | {contrib_ma[r]*100:+.1f} |")
    slow_sum = sum(contrib.get(n, 0) for n, _, _ in SLOW)
    fast_sum = sum(contrib.get(n, 0) for n, _, _ in FAST)
    bull_sum = contrib.get('강세장(나머지)', 0)
    L.append(f"| **합계** | {sum(days.values())} | {(math.exp(sum(bh_ret.values()))-1)*100:+.0f}% | {(math.exp(sum(st_ret.values()))-1)*100:+.0f}% | {total*100:+.1f} | 100% | {sum(contrib_ma.values())*100:+.1f} |")
    L += ['', f"소계: 느린 약세장 {slow_sum*100:+.1f}%p · 빠른 폭락 {fast_sum*100:+.1f}%p · 강세장 {bull_sum*100:+.1f}%p (전체 {total*100:+.1f}%p, 연율 {(math.exp(total/m['years'])-1)*100:+.2f}%p)", '']

    # ---- 에피소드 표
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    pos = {d: i for i, d in enumerate(ds)}
    close_map = dict(zip(A[sym].dates, A[sym].close))
    L += ['### 방어 에피소드 전체 (빠른 폭락 구간 = 헛거래 비용 수치화 대상)', '',
          '차이(%) = 재매수가/매도가 − 1 (수정종가, +면 더 비싸게 되삼) · 방어중 최저 = 방어 기간 중 최저 수정종가의 매도가 대비 % · 그 사이 B&H = 매도일~재매수일 B&H 수익(배당 포함, 차이와 동일 정의) · 종가차이 = 미수정 종가 기준', '',
          '| # | 구간 | 매도일 | 매도가 | 재매수일 | 재매수가 | 차이(%) | 종가차이(%) | 방어중 최저 | 방어 일수 |', '|---|---|---|---|---|---|---|---|---|---|']
    fast_cost, fast_n, slow_gain, bull_cost = 0.0, 0, 0.0, 0.0
    for i, sl in enumerate(sells, 1):
        b = next((b for b in buys if b[0] > sl[0]), None)
        bd = b[0] if b else ds[-1]
        bp = b[3] if b else adj[-1]
        i0, i1 = pos[sl[0]], pos[bd]
        lo = min(adj[i0:i1 + 1]) / sl[3] - 1
        diff = bp / sl[3] - 1
        cdiff = close_map[bd] / close_map[sl[0]] - 1
        tag = '강세장'
        for name, a, bb in SLOW:
            if sl[0] <= bb and bd >= a:
                tag = name
        if tag == '강세장':
            for name, a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and bd >= a:
                    tag = name
        if tag.startswith('빠른'):
            fast_cost += math.log(1 + diff)
            fast_n += 1
        elif tag.startswith('느린'):
            slow_gain += math.log(1 + diff)
        else:
            bull_cost += math.log(1 + diff)
        L.append(f"| {i} | {tag} | {sl[0]} | {sl[3]:.2f} | {b[0] if b else '진행중'} | {bp:.2f} | {diff*100:+.1f} | {cdiff*100:+.1f} | {lo*100:.1f}% | {i1-i0} |")
    L += ['', f"빠른 폭락 에피소드 {fast_n}건의 헛거래 비용(더 비싸게 되산 비율의 복리 합) = **{(math.exp(fast_cost)-1)*100:+.1f}%** · "
          f"느린 약세장 에피소드의 회피 이득 = {(math.exp(slow_gain)-1)*100:+.1f}% (음수 = 싸게 되삼 = 이득) · 강세장 헛거래 = {(math.exp(bull_cost)-1)*100:+.1f}%", '',
          '(에피소드 차이의 합과 구간 기여표는 정의가 달라 — 전자는 매도~재매수 사이만, 후자는 달력 구간 — 숫자가 정확히 같지는 않음.)', '']

L += ['## 결론', '', '(아래 문단은 표를 보고 작성)', '']
write_md(BASE / 'STAGE2_DECOMP.md', L)
