# -*- coding: utf-8 -*-
"""24-1. 기초 검증 2건 (룰 변경 없음) -> STAGE24_1_BASICS.md
a. 신호 기준 ^NDX/^GSPC vs ETF 수정종가(QQQ/SPY) — 체결일 차이 · 성적 차이
b. 현금 이자 — 방어 중 현금에 FRED DTB3 실제값(+ 0/2/4% 고정 병기)"""
from s24_lib import *

DEC = ['a. ETF 신호 = 같은 룰(MA200 · 15/15)을 **자산 수정종가(배당 재투자)** 에 적용, HY leg 동일. 지수 신호는 가격지수(배당 제외)라 두 신호의 MA 위치가 조금 다름. 체결일 차이 = 두 신호의 매매를 순서대로 짝지어(건수가 같은 구간) 날짜 차이를 센 것, 건수가 다르면 건수 차이로 보고.',
       'b. DTB3(3개월 T-bill, 할인수익률, 연 %) 를 자산 거래일에 전일 채움, 일 이자 = 연율/252, 방어 중 현금 비중에만 적용(T-bill 이자 세금 0). 자료 없는 날 0. 고정 0 / 2 / 4% 병기. B&H 는 이자 없음(항상 보유).',
       '룰 변경 없음 · 채택 기준 판정 없음(기초 검증).']
S = Stage('24-1', '기초 검증 2건 — 신호 기준(지수 vs ETF) · 현금 이자(DTB3)', DEC)
cur = current()

# ---------------------------------------------------------------- a. ETF 신호
L = ['## a. 신호 기준: 지수 vs ETF 수정종가', '', '| 자산 | 신호 | CAGR / MDD / Calmar | 0.1% Calmar | 매매(방어) | 노출 다른 날 | 매매 건수 차 | 체결일 차이(ETF − 지수, 거래일) 중앙 / 최대 | 적립7 최악 |', '|---|---|---|---|---|---|---|---|---|']
ETF = {}
for s in SYMS:
    r = R[s]
    ma_def = ma_states_arr(r.adj, 200, 15, 15)
    hy_def = ffill_lookup(dict(zip(hd, default_hy(hv, None))), r.ds, False)
    exp = default_expo(ma_def, hy_def, None)
    eq0, tr0 = simulate(r.ds, r.adj, exp)
    eq1, _ = simulate(r.ds, r.adj, exp, COST)
    m0, m1 = metrics(r.ds, eq0), metrics(r.ds, eq1)
    d7 = dca_rolling(r.ds, eq0, 7, r.month_end)
    cexp, ctr = cur[s]['exp'], cur[s]['tr']
    ndiff = sum(1 for a, b in zip(exp, cexp) if a != b)
    # 매매 짝짓기
    pos = {d: i for i, d in enumerate(r.ds)}
    sells_e = [pos[t[0]] for t in tr0 if t[2] < t[1]]; sells_c = [pos[t[0]] for t in ctr if t[2] < t[1]]
    buys_e = [pos[t[0]] for t in tr0 if t[2] > t[1]]; buys_c = [pos[t[0]] for t in ctr if t[2] > t[1]]
    diffs = []
    for a, b in (([x for x in sells_e], sells_c), (buys_e, buys_c)):
        # 가장 가까운 짝(현행 각 매매 ↔ ETF 매매 중 가장 가까운 것, 60일 이내)
        for i in b:
            cand = [j - i for j in a if abs(j - i) <= 60]
            if cand:
                diffs.append(min(cand, key=abs))
    med = sorted(diffs, key=abs)[len(diffs) // 2] if diffs else 0
    mx = max(diffs, key=abs) if diffs else 0
    ETF[s] = {'m0': strip(m0), 'm1': strip(m1), 'ndiff': ndiff, 'ntr': len(tr0), 'ntr_cur': len(ctr), 'diff_med': med, 'diff_max': mx, 'dca7': (min(d7), q(d7, .5)), 'matched': len(diffs)}
    L.append(f"| {s} | 지수({IDX[s]}) 현행 | {pc2(cur[s]['full0']['cagr'])} / {pc(cur[s]['full0']['mdd'])} / **{cur[s]['full0']['calmar']:.3f}** | {cur[s]['full1']['calmar']:.3f} | {len(ctr)} ({cur[s]['n_def']}) | — | — | — | {cur[s]['dca7'][0]:.3f} |")
    L.append(f"| {s} | ETF 수정종가 | {pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.3f}** | {m1['calmar']:.3f} | {len(tr0)} ({n_round_trips(tr0)}) | {ndiff}일 ({ndiff/len(exp)*100:.1f}%) | {len(tr0)-len(ctr):+d} | {med:+d} / {mx:+d} (짝 {len(diffs)}) | {min(d7):.3f} |")
L.append('')

# ---------------------------------------------------------------- b. 현금 이자
dtb_d, dtb_v = fred_series('DTB3')
L += ['## b. 현금 이자 — 방어 중 현금', '']
if dtb_d:
    L.append(f"DTB3 자료 {dtb_d[0]} ~ {dtb_d[-1]} ({len(dtb_d)}일) · 구간 평균 SPY 기간 {sum(v for d, v in zip(dtb_d, dtb_v) if d >= START['SPY'])/max(1,sum(1 for d in dtb_d if d >= START['SPY'])):.2f}% · 2011-09~ 평균 {sum(v for d, v in zip(dtb_d, dtb_v) if d >= W2011)/max(1,sum(1 for d in dtb_d if d >= W2011)):.2f}%")
else:
    L.append('DTB3 받기 실패 → 고정 0 / 2 / 4% 만.')
L += ['', '| 자산 | 현금 이자 | 룰 CAGR / MDD / Calmar | 0.1% Calmar | 방어 중 비중(일수) | B&H CAGR | 룰 − B&H CAGR | 2011~ 룰 Calmar | 적립7 최악 |', '|---|---|---|---|---|---|---|---|---|']
CASH = {}
variants = [('0% (현행)', None)]
if dtb_d:
    variants.append(('DTB3 실제', 'dtb'))
variants += [('고정 2%', 0.02), ('고정 4%', 0.04)]
for s in SYMS:
    r = R[s]
    _, bheq, bhm = buy_hold(A_[s], START[s])
    def_share = sum(1 for e in cur[s]['exp'] if e < 1) / len(cur[s]['exp'])
    for lab, v in variants:
        if v is None:
            res = cur[s]
        else:
            if v == 'dtb':
                rate = ffill_lookup(dict(zip(dtb_d, dtb_v)), r.ds, 0.0)
                cash = [x / 100.0 / 252 for x in rate]
            else:
                cash = [v / 252] * len(r.ds)
            res = run_sym(s, CURRENT_RULE, cash)
        f0, f1 = res['full0'], res['full1']
        CASH[(s, lab)] = {'full0': strip(f0), 'full1': strip(f1), 'late0': strip(res['late0']), 'dca7': res['dca7'], 'bh_cagr': bhm['cagr']}
        L.append(f"| {s} | {lab} | {pc2(f0['cagr'])} / {pc(f0['mdd'])} / **{f0['calmar']:.3f}** | {f1['calmar']:.3f} | {def_share*100:.0f}% | {pc2(bhm['cagr'])} | {(f0['cagr']-bhm['cagr'])*100:+.2f}%p | {res['late0']['calmar']:.3f} | {res['dca7'][0]:.3f} |")
L.append('')
S.extra_json = {'etf': ETF, 'cash': {f"{s}|{l}": v for (s, l), v in CASH.items()}}
S.cands, S.borders, S.J = [], [], {}
# 결론
e = ETF
c_spy, c_qqq = CASH[('SPY', 'DTB3 실제')] if dtb_d else None, CASH[('QQQ', 'DTB3 실제')] if dtb_d else None
dC = {s: e[s]['m0']['calmar'] - cur[s]['full0']['calmar'] for s in SYMS}
verdict_a = ('ETF 신호가 뚜렷이 나쁨(Calmar −0.05 넘게)' if all(v < -0.05 for v in dC.values()) else ('ETF 신호가 뚜렷이 나음' if all(v > 0.05 for v in dC.values()) else '차이 작음(±0.05 안)'))
CON = [f"- **a. 신호 기준**: ETF 수정종가로 신호를 내면 노출이 다른 날 SPY {e['SPY']['ndiff']}일 · QQQ {e['QQQ']['ndiff']}일, 매매 건수 차 {e['SPY']['ntr']-e['SPY']['ntr_cur']:+d} / {e['QQQ']['ntr']-e['QQQ']['ntr_cur']:+d}, 짝지은 체결일 차이 중앙 {e['SPY']['diff_med']:+d} / {e['QQQ']['diff_med']:+d} · 최대 {e['SPY']['diff_max']:+d} / {e['QQQ']['diff_max']:+d} 거래일. Calmar SPY {cur['SPY']['full0']['calmar']:.3f} → {e['SPY']['m0']['calmar']:.3f} · QQQ {cur['QQQ']['full0']['calmar']:.3f} → {e['QQQ']['m0']['calmar']:.3f}, MDD {pc(cur['SPY']['full0']['mdd'])} → {pc(e['SPY']['m0']['mdd'])} · {pc(cur['QQQ']['full0']['mdd'])} → {pc(e['QQQ']['m0']['mdd'])} → **{verdict_a}**. 체결일 대부분은 같고(중앙 0일) 몇 건의 매매가 추가되거나 빠진 것(배당 재투자 가격이 지수보다 위에 떠 MA 신호의 경계 사례가 달라짐)이 성적 차이를 만듦 → 현행(지수 신호) 유지.",
       (f"- **b. 현금 이자(DTB3 실제)**: 룰 CAGR SPY {pc2(cur['SPY']['full0']['cagr'])} → {pc2(c_spy['full0']['cagr'])} · QQQ {pc2(cur['QQQ']['full0']['cagr'])} → {pc2(c_qqq['full0']['cagr'])}, Calmar {cur['SPY']['full0']['calmar']:.2f} → {c_spy['full0']['calmar']:.2f} · {cur['QQQ']['full0']['calmar']:.2f} → {c_qqq['full0']['calmar']:.2f}. 룰 − B&H CAGR 차 SPY {(cur['SPY']['full0']['cagr']-c_spy['bh_cagr'])*100:+.2f} → {(c_spy['full0']['cagr']-c_spy['bh_cagr'])*100:+.2f}%p · QQQ {(cur['QQQ']['full0']['cagr']-c_qqq['bh_cagr'])*100:+.2f} → {(c_qqq['full0']['cagr']-c_qqq['bh_cagr'])*100:+.2f}%p. 이자 0 가정은 룰에 불리한 쪽(보수적)이었음." if dtb_d else '- b. DTB3 자료 없음 → 고정 금리만.'),
       '- 룰 변경 없음.']
S.write('STAGE24_1_BASICS.md', 'stage24_1_result.json', L, CON)
