# -*- coding: utf-8 -*-
"""24-8. 새 정보: 금리 leg -> STAGE24_8_RATE_LEG.md
FRED DGS10. 조건: 10년물 ≥ L일 전 + Δ%p → MA 매도 확인 15 → d (13단계 구조)."""
from s24_lib import *

DEC = ['금리 = FRED DGS10(10년물 국채 수익률, %), 지수 달력에 전일 채움(결측 전일). 조건 R(t) = DGS10(t) ≥ DGS10(t−L 거래일) + Δ%p ("상승" 조건 포함 = Δ > 0). R(t) 참이면 그날의 MA 매도 확인 일수를 15 → d 로 줄임(아래 연속일 ≥ d 면 방어 진입). 해제 15일 · HY leg 불변. d=15 면 현행.',
       '축: L {60,120,250}(Δ=1.0 · d=5) → Δ {0.5,0.75,1.0,1.5}(L 최선) → d {1,5,8}(L·Δ 최선) → 최선 조합 인접(각 축 ±1칸). 끝이면 그쪽 격자 간격만큼 확장(L 위 380 · Δ 아래 0.25 / 위 2.0 · d 위 11; L 아래 · d 아래는 0 이하라 불가).',
       '사건 창 = 2022(2022-01~06) · 2018(2018-10~12) · 1999~2000(1999-06~2000-12): 창 안 첫 MA 방어 진입 신호일과 그날 지수의 고점 대비 낙폭. 1994 = SPY 1993-03~(HY 자료 없음) 로 MA+금리 leg 만 돌린 참고(현행 = MA 만). 허위 경보 = MA 방어 에피소드 중 복귀 체결가 > 매도 체결가(놓친 상승) 건수 · 합.',
       '부트스트랩 경로에 DGS10 일간 변화를 HY 와 같은 방식으로 붙임(바닥 0.3%). 정보원별 판정표에 금리 추가.']
S = Stage('24-8', '새 정보 — 금리(DGS10 상승) leg: MA 매도 확인 단축', DEC)
dd_, dv_ = dgs10()
S.notes.append(f"DGS10 {dd_[0]} ~ {dd_[-1]} ({len(dd_)}일)")


def ma_rate(L_, dlt, d):
    def fn(close, aux):
        g = aux.get('dgs')
        ma = rolling_mean(close, 200)
        st, sb, sa = False, 0, 0
        out = []
        for i, (c, m) in enumerate(zip(close, ma)):
            if m is None:
                out.append(False); continue
            below = c < m
            sb, sa = (sb + 1, 0) if below else (0, sa + 1)
            cond = g is not None and i >= L_ and g[i] is not None and g[i - L_] is not None and g[i] >= g[i - L_] + dlt
            if not st:
                if sb >= (d if cond else 15):
                    st = True
            elif sa >= 15:
                st = False
            out.append(st)
        return out
    return fn


namer = lambda m: f"L={m['L']} Δ={m['dlt']:g} d={m['d']}"
GR = {'L': [60, 120, 250], 'dlt': [0.5, 0.75, 1.0, 1.5], 'd': [1, 5, 8]}
mk = lambda L_, dlt, d: make_rule(namer({'L': L_, 'dlt': dlt, 'd': d}), ma=ma_rate(L_, dlt, d), L=L_, dlt=dlt, d=d)
names, vals, best = S.axis('L축 (Δ=1.0 · d=5)', lambda v: mk(v, 1.0, 5), GR['L'])
GR['L'] = vals; Lb = S.rules[best]['meta']['L']
names, vals, best = S.axis(f'Δ축 (L={Lb} · d=5)', lambda v: mk(Lb, round(v, 3), 5), GR['dlt'])
GR['dlt'] = [round(v, 3) for v in vals]; Db = S.rules[best]['meta']['dlt']
names, vals, best = S.axis(f'd축 (L={Lb} · Δ={Db:g})', lambda v: mk(Lb, Db, v), GR['d'])
GR['d'] = vals; db = S.rules[best]['meta']['d']
for nm in neighbors_of({'L': Lb, 'dlt': Db, 'd': db}, GR, namer):
    parts = dict(p.split('=') for p in nm.split())
    S.add(mk(int(parts['L']), float(parts['Δ']), int(parts['d'])))
print(f"룰 {len(S.order)}개 {elapsed()}")
S.judge_all(lambda nm: neighbors_of(S.rules[nm]['meta'], GR, namer))

# ---------------------------------------------------------------- 사건 · 허위 경보
EVW = [('2022', D(2022, 1, 1), D(2022, 6, 30)), ('2018', D(2018, 10, 1), D(2018, 12, 31)), ('1999~2000', D(1999, 6, 1), D(2000, 12, 31))]
best_nm = max(S.order, key=S.score)


def ma_events(sym, res):
    r = R[sym]
    ma_def = res['ctx']['ma_def']
    exp = res['exp']
    n = len(exp)
    cells = []
    for en, d0, d1 in EVW:
        hit = [i for i in range(1, n) if ma_def[i] and not ma_def[i - 1] and d0 <= r.ds[i] <= d1]
        if hit:
            i = hit[0]
            pk = max(r.close[:i + 1])
            cells.append(f"{r.ds[i]} ({(r.close[i]/pk-1)*100:+.0f}%)")
        else:
            cells.append('—')
    fa_n = fa_c = 0.0
    tot = 0
    eps = []
    i = 0
    while i < n:
        if ma_def[i]:
            j = i
            while j < n and ma_def[j]:
                j += 1
            eps.append((i, j)); i = j
        else:
            i += 1
    for a, b in eps:
        if b >= n:
            continue
        tot += 1
        g = r.adj[min(b + 1, n - 1)] / r.adj[min(a + 1, n - 1)] - 1
        if g > 0:
            fa_n += 1; fa_c += g
    return cells, tot, int(fa_n), fa_c


L = S.table() + S.axes_table()
L += ['## 사건 창 — 창 안 첫 MA 방어 진입(고점 대비 낙폭) · MA 허위 경보', '', '| 자산 | 룰 | ' + ' | '.join(n for n, _, _ in EVW) + ' | MA 에피소드 · 허위(놓친 상승 합) |', '|---|---|' + '---|' * len(EVW) + '---|']
EVJ = {}
for s in SYMS:
    for nm in ['현행'] + S.order:
        res = S.cur[s] if nm == '현행' else S.res[nm][s]
        cells, tot, fa_n, fa_c = ma_events(s, res)
        EVJ[(nm, s)] = {'cells': cells, 'tot': tot, 'fa_n': fa_n, 'fa_c': fa_c}
        L.append(f"| {s} | {nm} | " + ' | '.join(cells) + f" | {tot} · {fa_n}건 ({fa_c*100:+.0f}%p) |")
# 1994 참고 (SPY 1993-03~ · MA+금리만)
L += ['', '### 1994 참고 — SPY 1993-03-01~1995-12-31 · HY 없이 MA(+금리) leg 만', '']
ds94, adj94 = A_['SPY'].slice(D(1993, 3, 1), D(1995, 12, 31))
gd, gc = sig['^GSPC']
aux94 = {'spx': None, 'dgs': ffill_lookup(dict(zip(dd_, dv_)), gd, None), 'dates': gd}
L += ['| 룰 | 1994 MA 방어 진입(신호일 · 고점 대비) | 1993-03~1995-12 CAGR / MDD / Calmar | 매매 |', '|---|---|---|---|']
for nm, fn in [('현행(MA 만)', default_ma)] + [(n, S.rules[n]['ma']) for n in [best_nm]]:
    st = fn(gc, aux94)
    ma_def = ffill_lookup(dict(zip(gd, st)), ds94, False)
    exp = [0.0 if m else 1.0 for m in ma_def]
    eq, tr = simulate(ds94, adj94, exp)
    m = metrics(ds94, eq)
    close94 = ffill_lookup(dict(zip(gd, gc)), ds94, None)
    hits = [i for i in range(1, len(exp)) if ma_def[i] and not ma_def[i - 1] and ds94[i].year == 1994]
    txt = ', '.join(f"{ds94[i]} ({(close94[i]/max(close94[:i+1])-1)*100:+.0f}%)" for i in hits) or '—'
    L.append(f"| {nm} | {txt} | {pc2(m['cagr'])} / {pc(m['mdd'])} / {m['calmar']:.2f} | {len(tr)} |")
L.append('')
L += S.judge_table()
# 정보원별 판정표
L += ['## 정보원별 판정표', '', '| 정보원 | 검증 단계 | 결과 |', '|---|---|---|',
      '| 가격(MA · 확인일수 · 매도/매수 트리거 · MA 종류) | 7 · 8 · 21 · 24-2 · 24-7 | 전부 현행 유지(SMA200 · 15/15) |',
      '| 신용(HY-OAS 마진 · 정의 · 해제 · 분할 · 게이트) | 9 · 13 · 14 · 17 · 24-3 · 24-4 · 24-5 | 전부 현행 유지(126/1.0/5/20) |',
      '| 종목 폭(시장 폭) | 15 | 사전확인 전부 ✗(생존 편향) |',
      '| 변동성(σ 다이얼) | 16 · 16b | 후보 없음(QLD 만 표본 효과) |',
      f"| 금리(DGS10 상승 → 매도 확인 단축) | 24-8 | 최선 {best_nm} 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])} |", '']
S.extra_json = {'events': {f"{nm}|{s}": v for (nm, s), v in EVJ.items()}}
b, c = S.res[best_nm], S.cur
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('금리 leg 없이 현행 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- 가장 근접 {best_nm}: Calmar SPY {b['SPY']['full0']['calmar']:.3f} / QQQ {b['QQQ']['full0']['calmar']:.3f} (현행 {c['SPY']['full0']['calmar']:.3f} / {c['QQQ']['full0']['calmar']:.3f}), MDD {pc(b['SPY']['full0']['mdd'])} / {pc(b['QQQ']['full0']['mdd'])}, 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])}.",
       '- 축 모양: ' + ' · '.join(f"{a['title']} {a['shape']}" for a in S.axes) + '.',
       f"- 2022 매도(QQQ): 현행 {EVJ[('현행', 'QQQ')]['cells'][0]} → {best_nm} {EVJ[(best_nm, 'QQQ')]['cells'][0]}; 2018 {EVJ[('현행', 'QQQ')]['cells'][1]} → {EVJ[(best_nm, 'QQQ')]['cells'][1]}; MA 허위 경보 QQQ {EVJ[('현행', 'QQQ')]['fa_n']}건 → {EVJ[(best_nm, 'QQQ')]['fa_n']}건.",
       '- 정보원별 판정표에 금리 행 추가(아래). 룰 변경 없음.']
S.write('STAGE24_8_RATE_LEG.md', 'stage24_8_result.json', L, CON)
