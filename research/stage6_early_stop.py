# -*- coding: utf-8 -*-
"""6단계. 조기 복귀 + 손절 — 1라운드 거친 격자 -> STAGE6_EARLY_STOP_R1.md

상태: 평시(기존 룰 보유) -> 방어(기존 룰 매도) -> 조기 보유(방어 중 신호로 매수) -> 기존 복귀조건 충족 시 평시(잔여 전량).
      조기 보유 중엔 손절만 적용. 손절 후 다시 방어 -> 다음 신호 대기(횟수 제한 없음).
격자: A 신호 {R10, R20, GC10/50, GC20/200} × B 분할 {1,2,4} × C 간격 {+5%, +15%, 재신호}(B>1) × D 손절 {없음, 반등저점, -5%, -15%} = 112룰
"""
import datetime as dt
import json
import time
from mahy_lib import *

T0 = time.time()
A_, hd, hv, sig = load_all()
D = dt.date
WIN = {'2000': (D(2000, 1, 1), D(2003, 12, 31)), '2008': (D(2007, 1, 1), D(2009, 12, 31)), '2022': (D(2022, 1, 1), D(2023, 12, 31))}
LEDGER_WIN = [('2000~2002', D(2000, 3, 1), D(2002, 12, 31)), ('2008', D(2007, 10, 1), D(2009, 3, 31))]
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
AX_A = ['R10', 'R20', 'GC10/50', 'GC20/200']
AX_B = [1, 2, 4]
AX_C = ['+5%', '+15%', '재신호']
AX_D = ['없음', '반등저점', '-5%', '-15%']
RULES = [(a, 1, None, d) for a in AX_A for d in AX_D] + [(a, b, c, d) for a in AX_A for b in (2, 4) for c in AX_C for d in AX_D]
assert len(RULES) == 112


def rname(r):
    a, b, c, d = r
    return f"{a} · {b}분할" + (f"({c})" if c else '') + f" · 손절 {d}"


from early_lib import prep as _prep, episodes_baseline, Det, run_rule


def prep(sym, start):
    return _prep(A_, sig, hd, hv, sym, start)


import math  # noqa: E402

# ---------------------------------------------------------------- 실행
DATA, RES = {}, {}
t1 = time.time()
for sym, start in ASSETS:
    daily = prep(sym, start)
    base_eq, base_tr = simulate(daily['dates'], daily['adj'], [0.0 if b else 1.0 for b in daily['base_def']])
    DATA[sym] = {'daily': daily, 'bm': metrics(daily['dates'], base_eq), 'base_tr': base_tr,
                 'bw': {k: window_stats(daily['dates'], base_eq, *v) for k, v in WIN.items()}, 'eps': episodes_baseline(daily['base_def'])}
    for r in RULES:
        RES[(sym, r)] = run_rule(daily, r)
        RES[(sym, r)]['mc'] = run_rule(daily, r, cost_rt=0.001)['m']
sim_sec = time.time() - t1
print(f"시뮬레이션 {len(RULES)*2*2}회 {sim_sec:.1f}초")

L = ['# 6단계. 조기 복귀 + 손절 — 1라운드 (거친 격자 112룰)', '',
     '**⚠️ 인샘플: 격자 전체를 같은 표본(SPY 1997-07~ · QQQ 1999-04~)에서 돌려 고른다. 교차 검증(출력 4)만이 유일한 아웃오브샘플 성격의 점검.**', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DATA['SPY']['daily']['dates'][-1]} · 시뮬레이션 {len(RULES)*2*2}회(비용 0 · 왕복 0.1%) {sim_sec:.1f}초 — 순수 Python 으로 충분", '',
     '## 정의 (상단 명시)',
     '- 신호·저점·MA·손절 판정 = 지수 종가(^GSPC/^NDX). 체결·손익 = ETF 수정종가. 신호 종가 확정 → 다음 거래일 종가 체결. 이자 0 · 비용 0 (왕복 0.1% 병기). 기존 매도 룰 불변. 방어 상태는 MA·HY 어느 쪽이 팔았든 동일.',
     '- 상태: 평시 → 방어(기존 룰 매도 체결일부터 신호 탐지 시작, 저점 = 그날 종가부터 추적) → 조기 보유 → 기존 복귀조건 충족 시 평시(잔여 전량 매수). 조기 보유 중 재매도는 **손절만**. 손절 체결일부터 탐지 재시작(저점 리셋), 횟수 제한 없음.',
     '- A 신호: R10/R20 = 추적 저점 대비 종가 +10%/+20%. GC10/50·GC20/200 = 단기 MA 가 장기 MA 를 상향 돌파한 날.',
     '- **재신호 정의**: R 은 발동 순간 저점 추적이 발동일 종가로 리셋되고, 그 뒤 새 저점(발동일 이후 최저 종가) 대비 다시 +X% 가 되면 재발동 — 상승이 이어지면 "+X% 간격" 과 같고, 되밀리면 되밀린 저점 기준. GC 는 데드크로스 뒤 다시 골든크로스.',
     '- B·C 분할: 첫 신호에 1/N, 다음 1/N 은 C 트리거(직전 매수 트리거 지수 종가 대비 +5%/+15%, 또는 재신호). 평시 전환 시 잔여 전량.',
     '- D 손절(조기 보유 중): 반등저점 이탈 = 종가 < 신호를 만든 저점(재신호로 추가 매수 시 그 신호의 저점으로 갱신) · 매수가 −5%/−15% = 종가 ≤ 매수 트리거 지수 종가들의 단순평균 × 0.95/0.85. 손절은 보유 전량.',
     '- 매매수 = 비중 변경 건수 · 조기복귀 = 조기 보유 진입 횟수 · 손절 = 손절 횟수 · 핑퐁 = 손절 체결 뒤 20거래일(5거래일) 안 재진입 건수.',
     '- 격자 인접점(③) = 축 하나 한 칸 이동(A·C·D 는 위 나열 순서, B 는 1↔2↔4. B=1 의 B-인접 = 같은 A·D 의 B=2 세 가지 C 모두, B=2 의 1쪽 인접 = B=1 한 점).', '']

# ---- 출력 1
HEAD1 = ('| 룰 | CAGR | MDD | Calmar | 매매수 | 최장침수 | 조기복귀 | 손절 | 핑퐁≤20일(≤5일) | 2000 MDD | 2008 MDD | 2022 MDD | 왕복0.1% CAGR / MDD / Calmar |\n'
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|')
L += ['## 출력 1 — 전체 성적표 (격자 순서)', '']
for sym, _ in ASSETS:
    d = DATA[sym]
    bm, bw = d['bm'], d['bw']
    L += [f"### {sym}", '', HEAD1,
          f"| **기존 룰** | {bm['cagr']*100:.2f}% | {bm['mdd']*100:.1f}% | {bm['calmar']:.2f} | {len(d['base_tr'])} | {bm['uw_years']:.1f}년 | 0 | 0 | 0 | {bw['2000']['mdd']*100:.1f}% | {bw['2008']['mdd']*100:.1f}% | {bw['2022']['mdd']*100:.1f}% | — |"]
    for r in RULES:
        x = RES[(sym, r)]
        m, w, mc = x['m'], x['w'], x['mc']
        L.append(f"| {rname(r)} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(x['tr'])} | {m['uw_years']:.1f}년 | {x['early']} | {x['stops']} | {x['pp20']} ({x['pp5']}) | "
                 f"{w['2000']['mdd']*100:.1f}% | {w['2008']['mdd']*100:.1f}% | {w['2022']['mdd']*100:.1f}% | {mc['cagr']*100:.2f}% / {mc['mdd']*100:.1f}% / {mc['calmar']:.2f} |")
    L.append('')

# ---- 출력 2
L += ['## 출력 2 — 민감도 표: 축 값별 Calmar 평균 (범위 = 그 값 안 룰들의 최소~최대). C 축은 B>1 인 72룰만.', '',
      '| 축 | 값 | 룰 수 | SPY 평균 (범위) | QQQ 평균 (범위) | 양자산 평균 |', '|---|---|---|---|---|---|']
AXES = [('A 신호', 0, AX_A), ('B 분할', 1, AX_B), ('C 간격', 2, AX_C), ('D 손절', 3, AX_D)]
sens = {}
for axname, idx, vals in AXES:
    for v in vals:
        rs = [r for r in RULES if r[idx] == v]
        cells = {}
        for sym, _ in ASSETS:
            cs = [RES[(sym, r)]['m']['calmar'] for r in rs]
            cells[sym] = (sum(cs) / len(cs), min(cs), max(cs))
        both = (cells['SPY'][0] + cells['QQQ'][0]) / 2
        sens.setdefault(axname, []).append((v, both))
        L.append(f"| {axname} | {v} | {len(rs)} | {cells['SPY'][0]:.2f} ({cells['SPY'][1]:.2f}~{cells['SPY'][2]:.2f}) | {cells['QQQ'][0]:.2f} ({cells['QQQ'][1]:.2f}~{cells['QQQ'][2]:.2f}) | {both:.2f} |")
L.append('')
L.append(f"기준(기존 룰) Calmar: SPY {DATA['SPY']['bm']['calmar']:.2f} · QQQ {DATA['QQQ']['bm']['calmar']:.2f} · 평균 {(DATA['SPY']['bm']['calmar']+DATA['QQQ']['bm']['calmar'])/2:.2f}")
L.append('')
L.append('축별 양자산 평균의 최대−최소:')
moving, fixed = [], []
for axname, vs in sens.items():
    rng = max(b for _, b in vs) - min(b for _, b in vs)
    order = ' > '.join(f"{v}({b:.2f})" for v, b in sorted(vs, key=lambda t: -t[1]))
    L.append(f"- {axname}: {rng:.2f} — {order} → **{'움직임' if rng >= 0.05 else '안 움직임(2라운드 고정 후보)'}**")
    (moving if rng >= 0.05 else fixed).append(axname)
L.append('')

# ---- 순위
rank = {}
for sym, _ in ASSETS:
    rank[sym] = sorted(RULES, key=lambda r: -RES[(sym, r)]['m']['calmar'])
avg_rank = sorted(RULES, key=lambda r: -(RES[('SPY', r)]['m']['calmar'] + RES[('QQQ', r)]['m']['calmar']) / 2)
top10 = {sym: rank[sym][:10] for sym, _ in ASSETS}
top10_avg = avg_rank[:10]

# ---- 출력 3
L += ['## 출력 3 — 2000~2002 · 2008 장부 (양자산 평균 Calmar 상위 10룰)', '',
      '손익 = 그 조기 보유 라운드 동안 전략 자산 변화(분할 비중 반영) · 매수가 = 각 분할 체결가(수정종가) 단순평균 · 에피소드 끝 세 숫자: 전략 실현(손절 포함 누적) / 첫 진입가에서 기존 복귀가까지 끝까지 보유 / 현금 대기 0%', '']
for r in top10_avg:
    L += [f"### {rname(r)} — Calmar SPY {RES[('SPY', r)]['m']['calmar']:.2f} · QQQ {RES[('QQQ', r)]['m']['calmar']:.2f}", '']
    for sym, _ in ASSETS:
        d = DATA[sym]
        ds, adj = d['daily']['dates'], d['daily']['adj']
        x = RES[(sym, r)]
        for wname, w0, w1 in LEDGER_WIN:
            for i0, i1 in d['eps']:
                e0, e1 = ds[i0], ds[i1] if i1 else ds[-1]
                if not (e0 <= w1 and e1 >= w0):
                    continue
                rs = [rd for rd in x['rounds'] if i0 <= rd['entry_k'] <= (i1 if i1 else len(ds) - 1)]
                L += [f"**{sym} · {wname} · 방어 에피소드 {e0} ~ {e1}** (기존 복귀가 {adj[i1] if i1 else adj[-1]:.2f})", '',
                      '| 신호일 | 분할 수 | 매수가(평균) | 종료일 | 종료사유 | 손익 |', '|---|---|---|---|---|---|']
                acc = 1.0
                for rd in rs:
                    acc *= (1 + rd['pnl'])
                    L.append(f"| {rd['sig']} | {rd['ntr']}/{r[1]} | {rd['avg_adj']:.2f} | {ds[rd['exit_k']]} | {rd['reason']} | {rd['pnl']*100:+.1f}% |")
                if rs and i1:
                    hold = adj[i1] / adj[rs[0]['entry_k']] - 1
                    L.append(f"| **합계** | {len(rs)}라운드 · 손절 {sum(1 for rd in rs if rd['reason']=='손절')} | | | | 전략 실현 **{(acc-1)*100:+.1f}%** / 끝까지 보유 {hold*100:+.1f}% / 현금 0% |")
                elif not rs:
                    L.append('| (조기 진입 없음) | | | | | 전략 실현 0% / 끝까지 보유 — / 현금 0% |')
                L.append('')

# ---- 출력 4
L += ['## 출력 4 — 교차 검증', '']
for sym, other in (('SPY', 'QQQ'), ('QQQ', 'SPY')):
    L += [f"### {sym} Calmar 상위 10 → {other} 적용", '', f"| 순위 | 룰 | {sym} Calmar / MDD | {other} Calmar / MDD | {other} 순위 |", '|---|---|---|---|---|']
    for i, r in enumerate(top10[sym], 1):
        a, b = RES[(sym, r)]['m'], RES[(other, r)]['m']
        L.append(f"| {i} | {rname(r)} | {a['calmar']:.2f} / {a['mdd']*100:.1f}% | {b['calmar']:.2f} / {b['mdd']*100:.1f}% | {rank[other].index(r)+1} |")
    L.append('')
both_top = [r for r in RULES if r in top10['SPY'] and r in top10['QQQ']]
L.append(f"양쪽 상위 10 에 모두 드는 룰: {', '.join(rname(r) for r in both_top) if both_top else '**없음**'}")
L.append('')


# ---- 채택 기준
def neighbors(r):
    a, b, c, d = r
    out = []
    ia = AX_A.index(a)
    for j in (ia - 1, ia + 1):
        if 0 <= j < len(AX_A):
            out.append((AX_A[j], b, c, d))
    ib = AX_B.index(b)
    for j in (ib - 1, ib + 1):
        if 0 <= j < len(AX_B):
            nb = AX_B[j]
            if nb == 1:
                out.append((a, 1, None, d))
            elif b == 1:
                out += [(a, nb, cc, d) for cc in AX_C]
            else:
                out.append((a, nb, c, d))
    if c is not None:
        ic = AX_C.index(c)
        for j in (ic - 1, ic + 1):
            if 0 <= j < len(AX_C):
                out.append((a, b, AX_C[j], d))
    idd = AX_D.index(d)
    for j in (idd - 1, idd + 1):
        if 0 <= j < len(AX_D):
            out.append((a, b, c, AX_D[j]))
    return out


def c1(r):
    return all(RES[(s, r)]['m']['calmar'] > DATA[s]['bm']['calmar'] + 1e-12 for s, _ in ASSETS)


def c2(r):
    return all(RES[(s, r)]['m']['mdd'] >= DATA[s]['bm']['mdd'] * 1.2 - 1e-12 for s, _ in ASSETS)


L += ['## 채택 기준 판정', '', '① Calmar > 기존 룰(SPY·QQQ 둘 다) · ② MDD ≤ 기존 룰 × 1.2 (SPY −22.6% · QQQ −22.1% 이내) · ③ 인접점 절반 이상 ① 충족 · ④ 교차 검증 양쪽 상위 10', '',
      '| 룰 | ① | ② | ③ (충족/인접) | ④ | 결과 |', '|---|---|---|---|---|---|']
cands = []
n1 = 0
for r in RULES:
    p1, p2 = c1(r), c2(r)
    nb = neighbors(r)
    k1 = sum(1 for q in nb if c1(q))
    p3 = k1 * 2 >= len(nb)
    p4 = r in both_top
    n1 += p1
    if p1 or p4:
        ok = p1 and p2 and p3 and p4
        if ok:
            cands.append(r)
        L.append(f"| {rname(r)} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} ({k1}/{len(nb)}) | {'O' if p4 else 'X'} | {'**2라운드 후보**' if ok else '기각'} |")
L.append('')
L.append(f"① 충족 룰 수(112 중): {n1} · 표에는 ① 또는 ④ 를 충족한 룰만 나열(나머지는 ①에서 탈락 = 기각).")
L.append('')
L.append(f"**{'2라운드 후보: ' + ', '.join(rname(r) for r in cands) if cands else '1라운드 기각 — ①②③④ 를 모두 충족하는 룰 없음.'}**")
L.append('')

# ---- 함정 체크: 핑퐁 집계
L += ['## 함정 체크 — 핑퐁(손절 뒤 20거래일 안 재진입) 집계', '',
      '| 자산 | 손절 있는 룰 수 | 손절 합계 | 핑퐁≤20일 합계 | 핑퐁≤5일 합계 | 핑퐁 라운드 손실(복리, 룰 평균) | 재진입가/손절가 −1 (룰 평균) | 핑퐁 최다 룰 |', '|---|---|---|---|---|---|---|---|']
for sym, _ in ASSETS:
    rs = [r for r in RULES if r[3] != '없음']
    xs = [RES[(sym, r)] for r in rs]
    worst = max(rs, key=lambda r: RES[(sym, r)]['pp20'])
    L.append(f"| {sym} | {len(rs)} | {sum(x['stops'] for x in xs)} | {sum(x['pp20'] for x in xs)} | {sum(x['pp5'] for x in xs)} | {sum(x['pp_cost'] for x in xs)/len(xs)*100:+.1f}% | {sum(x['pp_prem'] for x in xs)/len(xs)*100:+.1f}% | {rname(worst)} ({RES[(sym, worst)]['pp20']}건) |")
L.append('')
L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(BASE / 'STAGE6_EARLY_STOP_R1.md', L)
json.dump({'candidates': [rname(r) for r in cands], 'moving_axes': moving, 'fixed_axes': fixed,
           'top10_spy': [rname(r) for r in top10['SPY']], 'top10_qqq': [rname(r) for r in top10['QQQ']],
           'sim_sec': sim_sec}, open(BASE / 'stage6_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f"총 {time.time()-T0:.1f}초")
