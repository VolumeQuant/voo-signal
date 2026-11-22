# -*- coding: utf-8 -*-
"""24-9. 적립금 투입 방식 — 방어 중 쌓인 현금을 복귀 시 일괄(현행) vs 복귀 후 {3,6,12}개월 균등 분할 -> STAGE24_9_DCA_DEPLOY.md
순서 의존 가설 → ⑤(적립 7년 최악 ≥ 현행) + 중앙값 ≥ 현행 + 23b 방식 ④a/④b/④c."""
from s24_lib import *

DEC = ['적립 = 10단계 방식(시작일 뒤 매월 말 100, 7년 뒤 평가 ÷ 원금, 매 거래일 시작, 비용 0, 이자 0). 보유 중 들어온 적립금은 그날 바로 투자, 방어 중 들어온 적립금과 매도 대금은 현금.',
       f"분할 = 복귀 체결일에 현금 풀(그때까지 쌓인 현금 전부)을 k 등분해 첫 몫은 복귀일, 나머지는 {21}거래일 간격으로 투입(k ∈ {{3,6,12}} 개월). 분할 중 다시 방어가 시작되면 남은 현금은 그대로 현금(다음 복귀 때 풀에 합산). 일괄 = k=1 = 현행.",
       '④a(사건 제외) = 복귀 사건별 기여 Δe = (그 사건만 일괄로 바꾼 분할안) 대비 분할안의 적립 비율 차이를 그 사건을 포함한 창들에서 중앙값으로 잰 것. 상위 3 사건을 하나씩 · 전부 일괄로 되돌린 뒤에도 분할안 최악 · 중앙 ≥ 현행이면 O(자산별, 4회 전부).',
       '④b(복귀 후 수익 분포) = 23b 와 같은 방법(복귀 체결일부터 12개월 자산 수익 vs 1999~/1997~ 전 기간 무작위 12개월 1,000개, seed 20261133). 분할이 유리하려면 복귀 뒤 수익이 **약해야** 하므로 기준을 뒤집어 "무작위 중앙 **아래**인 사건 비율 ≥ 60%" 로 둠(제가 정한 것).',
       '④c(워크포워드) = 창 시작일 기준 학습 8년 → 검증 2년, 학습창 적립 비율 중앙값 최대인 k 를 검증창에 적용, 검증창 전부를 모아 중앙 · 최악 vs 일괄. 판정 = ⑤(최악 ≥ 현행) AND 중앙 ≥ 현행 AND ④a 4/4 AND ④b AND ④c(OOS 중앙 ≥ 일괄), SPY · QQQ 둘 다.']
S = Stage('24-9', '적립금 투입 방식 — 복귀 시 일괄 vs 3 · 6 · 12개월 분할', DEC)
KS_ = [1, 3, 6, 12]
cur = current()


def dca_account(sym, k, lump_events=()):
    """-> list of ratio (매 거래일 시작 7년 창). lump_events = 일괄로 되돌릴 복귀 신호일 index 집합."""
    r = R[sym]
    ds, adj, exp = r.ds, r.adj, cur[sym]['exp']
    n = len(ds)
    held = [exp[0]] + exp[:-1]          # t 종가 체결 뒤 보유
    trans = [t for t in range(1, n) if held[t] != held[t - 1]]
    buys = [t for t in trans if held[t] == 1.0]
    month_end = r.month_end
    # 분할 투입일 사전 계산: 복귀 t → t, t+21, ... (다음 매도 전까지)
    tranche = {}
    for t in buys:
        kk = 1 if (k == 1 or t in lump_events) else k
        nxt = next((s for s in trans if s > t), n)
        days = [t + 21 * j for j in range(kk) if t + 21 * j < nxt and t + 21 * j < n]
        tranche[t] = (kk, days)
    out, j = [], 0
    for i in range(n):
        target = add_years(ds[i], 7)
        while j < n and ds[j] < target:
            j += 1
        if j >= n:
            break
        end = j
        mes = month_end[bisect_right(month_end, i):bisect_right(month_end, end)]
        trs = [t for t in trans if i < t <= end]
        tds = {}
        for t in buys:
            if i < t <= end:
                kk, days = tranche[t]
                for d_ in days:
                    if d_ <= end:
                        tds.setdefault(d_, []).append(t)
        ev = sorted(set(mes) | set(trs) | set(tds) | {end})
        V = C = prin = 0.0
        hold = held[i] == 1.0
        pool = {}        # 복귀 t -> 남은 몫 금액(한 몫)
        tp = i
        for t in ev:
            if hold and V > 0 and t > tp:
                V *= adj[t] / adj[tp]
            tp = t
            if t in trs:
                if held[t] == 0.0:
                    C += V; V = 0.0; hold = False; pool = {}
                else:
                    hold = True
                    kk, days = tranche[t]
                    if kk == 1:
                        V += C; C = 0.0
                    else:
                        per = C / kk
                        pool[t] = per
            if t in tds:
                for t0 in tds[t]:
                    if t0 in pool and hold:
                        amt = min(pool[t0], C)
                        V += amt; C -= amt
            if t in mes:
                if hold:
                    V += 100.0
                else:
                    C += 100.0
                prin += 100.0
        if prin > 0:
            out.append((V + C) / prin)
    return out


RES = {}
for s in SYMS:
    for k in KS_:
        RES[(s, k)] = dca_account(s, k)
    print(f"  {s} 적립 완료 {elapsed()}")
stat = lambda v: (min(v), q(v, .5))
L = ['## 적립 7년 롤링 — 비율 최악 / 하위 10% / 중앙 / 최선 (원금 대비)', '', '| 자산 | 투입 | 최악 | 하위 10% | **중앙** | 최선 | 창 수 | 현행 대비 최악 / 중앙 |', '|---|---|---|---|---|---|---|---|']
for s in SYMS:
    base = RES[(s, 1)]
    for k in KS_:
        v = RES[(s, k)]
        L.append(f"| {s} | {'일괄(현행)' if k == 1 else f'{k}개월 분할'} | {min(v):.3f} | {q(v, .1):.3f} | **{q(v, .5):.3f}** | {max(v):.3f} | {len(v)} | {min(v)-min(base):+.3f} / {q(v, .5)-q(base, .5):+.3f} |")
L.append('')
# 검증: 일괄 = 10단계 코드 적립 최악
L.append(f"검증: 일괄(k=1) 최악 SPY {min(RES[('SPY', 1)]):.3f} · QQQ {min(RES[('QQQ', 1)]):.3f} vs 10단계 코드(현행) {cur['SPY']['dca7'][0]:.3f} · {cur['QQQ']['dca7'][0]:.3f} (같아야 함)")
L.append('')

# ---------------------------------------------------------------- ④a
A4 = {}
L += ['## ④a 사건 제외 — 기여 상위 3 복귀 사건을 일괄로 되돌림', '']
for s in SYMS:
    r = R[s]
    exp = cur[s]['exp']
    held = [exp[0]] + exp[:-1]
    buys = [t for t in range(1, len(held)) if held[t] == 1.0 and held[t - 1] == 0.0]
    base = RES[(s, 1)]
    for k in KS_[1:]:
        full = RES[(s, k)]
        contrib = []
        for t in buys:
            alt = dca_account(s, k, lump_events={t})
            # 그 사건을 포함한 창 = 시작 i 가 t−7y < i < t
            diffs = [a - b for a, b in zip(full, alt) if a != b]
            contrib.append((q(diffs, .5) if diffs else 0.0, t))
        contrib.sort(key=lambda x: -x[0])
        top = [t for _, t in contrib[:3]]
        rows = []
        for label, evs in [(f"{r.ds[t]} 일괄로({c*100:+.2f}%p)", {t}) for c, t in contrib[:3]] + [('상위 3 전부 일괄', set(top))]:
            v = dca_account(s, k, lump_events=evs)
            ok = min(v) >= min(base) and q(v, .5) >= q(base, .5)
            rows.append((label, min(v), q(v, .5), ok))
        A4[(s, k)] = {'top': [str(r.ds[t]) for t in top], 'rows': rows, 'ok': all(x[3] for x in rows)}
        L += [f"### {s} · {k}개월 분할 — 기여 순위: " + ' · '.join(f"{r.ds[t]:%Y-%m}({c*100:+.2f})" for c, t in contrib[:5]), '', '| 제외 | 최악 | 중앙 | ≥ 현행(최악 · 중앙) |', '|---|---|---|---|']
        for label, w, m, ok in rows:
            L.append(f"| {label} | {w:.3f} | {m:.3f} | {OX(ok)} |")
        L += ['', f"현행 일괄 최악 {min(base):.3f} · 중앙 {q(base, .5):.3f}", '']
    print(f"  {s} ④a 완료 {elapsed()}")

# ---------------------------------------------------------------- ④b
B4 = {}
rng = random.Random(SEED + 23)
L += ['## ④b 복귀 후 12개월 수익 vs 무작위 — 분할 유리 조건 = 무작위 중앙 아래 비율 ≥ 60%', '', '| 자산 | 복귀 수 | 무작위 중앙 | 사건 중앙 | 중앙 아래 비율 | 평균 초과 |', '|---|---|---|---|---|---|']
for s in SYMS:
    r = R[s]
    exp = cur[s]['exp']
    n = len(r.ds)
    buys = [t + 1 for t in range(1, n) if exp[t] == 1.0 and exp[t - 1] == 0.0]
    rand = sorted(r.adj[i + 252] / r.adj[i] - 1 for i in [rng.randrange(0, n - 252) for _ in range(1000)])
    med = q(rand, .5)
    vals = [r.adj[b + 252] / r.adj[b] - 1 for b in buys if b + 252 < n]
    below = sum(1 for v in vals if v < med) / len(vals)
    B4[s] = {'n': len(vals), 'rand_med': med, 'ev_med': q(vals, .5), 'below': below, 'excess': sum(v - med for v in vals) / len(vals), 'ok': below >= 0.60}
    L.append(f"| {s} | {len(vals)} | {pc(med)} | {pc(q(vals, .5))} | **{pc(below)}** | {B4[s]['excess']*100:+.1f}%p |")
L.append('')

# ---------------------------------------------------------------- ④c
C4 = {}
L += ['## ④c 워크포워드 — 창 시작일 학습 8년 → 검증 2년, 학습 중앙값 최선 k 적용', '']
for s in SYMS:
    r = R[s]
    starts = [r.ds[i] for i in range(len(RES[(s, 1)]))]
    folds, oos_sel, oos_lump = [], [], []
    a = START[s]
    while True:
        tr1 = add_years(a, 8); te1 = add_years(tr1, 2)
        tr_idx = [i for i, d in enumerate(starts) if a <= d < tr1]
        te_idx = [i for i, d in enumerate(starts) if tr1 <= d < te1]
        if len(te_idx) < 120:
            break
        sel = max(KS_, key=lambda k: q([RES[(s, k)][i] for i in tr_idx], .5))
        folds.append((a, tr1, te1, sel))
        oos_sel += [RES[(s, sel)][i] for i in te_idx]
        oos_lump += [RES[(s, 1)][i] for i in te_idx]
        a = add_years(a, 2)
    C4[s] = {'folds': [(str(x[0]), str(x[1]), str(x[2]), x[3]) for x in folds], 'sel_med': q(oos_sel, .5), 'lump_med': q(oos_lump, .5), 'sel_worst': min(oos_sel), 'lump_worst': min(oos_lump), 'ok': q(oos_sel, .5) >= q(oos_lump, .5)}
    L += [f"### {s} — 폴드 {len(folds)}개: 선택 k = " + ', '.join(str(x[3]) for x in folds), '', f"OOS 중앙 선택 {q(oos_sel, .5):.3f} vs 일괄 {q(oos_lump, .5):.3f} · 최악 {min(oos_sel):.3f} vs {min(oos_lump):.3f} → {OX(C4[s]['ok'])}", '']

# ---------------------------------------------------------------- 판정
L += ['## 판정', '', '| k | ⑤ 최악 ≥ 현행 (SPY / QQQ) | 중앙 ≥ 현행 | ④a 4/4 (SPY / QQQ) | ④b 아래 비율 ≥ 60% (SPY / QQQ) | ④c OOS (SPY / QQQ) | 판정 |', '|---|---|---|---|---|---|---|']
JJ = {}
for k in KS_[1:]:
    p5 = {s: min(RES[(s, k)]) >= min(RES[(s, 1)]) for s in SYMS}
    pm = {s: q(RES[(s, k)], .5) >= q(RES[(s, 1)], .5) for s in SYMS}
    pa = {s: A4[(s, k)]['ok'] for s in SYMS}
    pb = {s: B4[s]['ok'] for s in SYMS}
    pcc = {s: C4[s]['ok'] for s in SYMS}
    allok = all(p5.values()) and all(pm.values()) and all(pa.values()) and all(pb.values()) and all(pcc.values())
    fails = [n for n, dct in (('⑤', p5), ('중앙', pm), ('④a', pa), ('④b', pb), ('④c', pcc)) if not all(dct.values())]
    JJ[k] = {'p5': p5, 'pm': pm, 'pa': pa, 'pb': pb, 'pc': pcc, 'verdict': '후보' if allok else '기각', 'fails': fails}
    f2 = lambda d: ' / '.join(OX(d[s]) for s in SYMS)
    L.append(f"| {k}개월 | {f2(p5)} | {f2(pm)} | {f2(pa)} | {f2(pb)} | {f2(pcc)} | {'**후보**' if allok else '기각 ' + ' '.join(fails)} |")
L.append('')
S.cands = [f"{k}개월 분할" for k in KS_[1:] if JJ[k]['verdict'] == '후보']
S.borders = []
S.extra_json = {'ratios': {f"{s}|{k}": stat(RES[(s, k)]) + (q(RES[(s, k)], .1),) for (s, k) in RES}, 'a4': {f"{s}|{k}": {'top': v['top'], 'rows': v['rows'], 'ok': v['ok']} for (s, k), v in A4.items()}, 'b4': B4, 'c4': C4, 'judge': JJ}
k_best = max(KS_[1:], key=lambda k: sum(q(RES[(s, k)], .5) for s in SYMS))
CON = [f"**후보 {len(S.cands)}개.** " + ('현행(복귀 시 일괄 투입) 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       '- 적립 7년 최악 / 중앙: ' + ' · '.join(f"{s} 일괄 {min(RES[(s,1)]):.3f} / {q(RES[(s,1)], .5):.3f} → 3개월 {min(RES[(s,3)]):.3f} / {q(RES[(s,3)], .5):.3f} · 6개월 {min(RES[(s,6)]):.3f} / {q(RES[(s,6)], .5):.3f} · 12개월 {min(RES[(s,12)]):.3f} / {q(RES[(s,12)], .5):.3f}" for s in SYMS) + '.',
       f"- ④b: 복귀 후 12개월 수익이 무작위 중앙 아래인 비율 SPY {pc(B4['SPY']['below'])} · QQQ {pc(B4['QQQ']['below'])} (분할이 유리하려면 ≥ 60% 필요) — 복귀 뒤 수익은 평균보다 강한 편이라 나눠 넣을수록 손해.",
       f"- ④c OOS 중앙: SPY 선택 {C4['SPY']['sel_med']:.3f} vs 일괄 {C4['SPY']['lump_med']:.3f} · QQQ {C4['QQQ']['sel_med']:.3f} vs {C4['QQQ']['lump_med']:.3f}.",
       f"- 가장 근접 {k_best}개월: 판정 {JJ[k_best]['verdict']} {' '.join(JJ[k_best]['fails'])}. 룰(봇) 변경 없음 — 투입 방식은 봇 밖의 운용 선택.", ]
S.J = {}
S.write('STAGE24_9_DCA_DEPLOY.md', 'stage24_9_result.json', L, CON)
