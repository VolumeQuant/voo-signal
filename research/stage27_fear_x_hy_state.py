# -*- coding: utf-8 -*-
"""27단계. 공포 매수 × 룰의 HY 상태값 — 새 파라미터 없이 5개 조합 -> STAGE27_FEAR_X_HY_STATE.md / stage27_result.json
공포 극단 = RSI14 < 30 AND [VIX ≥ 35 | F&G < 10]. 조합 (i) HY 경보 OFF (ii) HY 경보 OFF 전환일 (iii) HY 꺾임 (v) 방어 초기 84거래일 (ix) MA 가 판 방어만.
매수 = 현금 전량 3배 / 현금 20% 2배, 한 방어 1회, 룰 복귀 신호 시 QQQ. 사용: py -3.11 -B stage27_fear_x_hy_state.py [--sample]"""
from s25_lib import *

MA_DEF, HY_DEF = CTX_CUR['ma_def'], CTX_CUR['hy_def']
_mom_h = [False if i < 20 else (hv[i] > hv[i - 20]) for i in range(len(hv))]
MOM = ffill_lookup(dict(zip(hd, _mom_h)), DS, False)                               # 룰의 "20일 전보다 높음"
FEAR = {'VIX': [(r is not None and v is not None and r < 30 and v >= 35) for r, v in zip(RSI, VIX)],
        'F&G': [(r is not None and f is not None and r < 30 and f < 10) for r, f in zip(RSI, FG)] if FG else None}
COMBOS = [('0', '참고: 조건 없음'), ('i', '(i) HY 경보 OFF'), ('ii', '(ii) HY 경보 OFF 전환일'), ('iii', '(iii) HY 꺾임'), ('v', '(v) 방어 초기 84일'), ('ix', '(ix) MA 가 판 방어만')]
CNAME = dict(COMBOS)
BUYS = [('3배 전량', 1.0, 3), ('2배 20%', 0.2, 2)]
INDS = ['VIX'] + (['F&G'] if FG else [])
ROWS = [('2000', D(2000, 4, 5)), ('2008', D(2007, 10, 25)), ('2011', D(2011, 6, 22)), ('2015(추가)', D(2015, 8, 13)), ('2018', D(2018, 11, 26)), ('2020', D(2020, 3, 4)), ('2022', D(2022, 3, 4)), ('2025', D(2025, 3, 27))]
fp = lambda v: f"{v*100:+.1f}%"


def build_trig(combo, fear, ma_def, hy_def, mom):
    """방어 기간을 따라가며 조합 조건을 날마다 판정. -> (trig, why{t: 사유})  방어 신호일 당일은 제외(아직 보유)."""
    n = len(fear)
    trig, why = [False] * n, {}
    in_def, a, seen, leg_ma = False, None, None, False
    for t in range(n):
        d = ma_def[t] or hy_def[t]
        if d and not in_def:
            in_def, a, seen, leg_ma = True, t, None, (ma_def[t] and not hy_def[t])
        elif not d:
            in_def = False
        if not in_def or t <= a:
            continue
        f = fear[t]
        if f and seen is None:
            seen = t
        if combo == '0':
            ok, w = f, '조건 없음'
        elif combo == 'i':
            ok, w = f and not hy_def[t], 'HY 경보 OFF(MA 단독 방어)'
        elif combo == 'ii':
            ok, w = (seen is not None) and hy_def[t - 1] and not hy_def[t], ('HY 경보 ON→OFF', seen)
        elif combo == 'iii':
            ok, w = (seen is not None) and hy_def[t] and not mom[t], ('HY 경보 ON · 20일 전보다 낮아짐', seen)
        elif combo == 'v':
            ok, w = f and (t - (a + 1)) <= 84, ('매도 체결 후', t - (a + 1))
        else:
            ok, w = f and leg_ma, 'MA 트리거 방어'
        if ok:
            trig[t] = True
            why[t] = w
    return trig, why


def why_txt(w):
    if isinstance(w, tuple):
        return f"{w[0]} (방어 중 공포 극단 첫날 {DS[w[1]]})" if w[0].startswith('HY') else f"{w[0]} {w[1]}거래일"
    return w


# ---------------------------------------------------------------- 사건표
TRIGS, EVTS = {}, {}
for ind in INDS:
    for ck, _ in COMBOS:
        trig, why = build_trig(ck, FEAR[ind], MA_DEF, HY_DEF, MOM)
        TRIGS[(ind, ck)] = trig
        tgt, ev = codes(DEF, trig)
        rows = []
        for t, rb in ev:
            ent = t + 1
            x_ = N_ALL - 1 if rb is None else min(rb + 1, N_ALL - 1)
            p2, d2 = lev_path(CLOSE, ent, x_, 2)
            p3, d3 = lev_path(CLOSE, ent, x_, 3)
            a, b = next((a, b) for a, b in EPIS if a < t < b)
            rows.append({'date': DS[t], 'ent': DS[ent], 'why': why_txt(why[t]), 'rsi': RSI[t], 'vix': VIX[t], 'hy': HYV[t], 'sell': DS[a + 1], 'ret': DS[x_], 'open': rb is None, 'ndx': CLOSE[x_] / CLOSE[ent] - 1,
                         'pl2': p2, 'dd2': d2, 'pl3': p3, 'dd3': d3, 'hy_reon': any(HY_DEF[k] and not HY_DEF[k - 1] for k in range(t + 1, min(b, N_ALL))) if ck == 'ii' else None})
        EVTS[(ind, ck)] = rows


def counts(rows):
    late = sum(1 for r in rows if r['date'] >= D(2011, 1, 1))
    return len(rows), late, len(rows) - late


# (ii) 휩소: 방어마다 HY ON→OFF 횟수
WHIP = []
for a, b in EPIS:
    e = min(b, N_ALL - 1)
    offs = [DS[t] for t in range(a + 1, e + 1) if HY_DEF[t - 1] and not HY_DEF[t]]
    if len(offs) >= 2:
        WHIP.append((DS[a + 1], DS[b + 1] if b + 1 < N_ALL else None, offs))
print('사건표 완료', elapsed())
for k, rows in EVTS.items():
    print(' ', k, counts(rows), [(str(r['date']), round(r['pl3'] * 100)) for r in rows])

# ---------------------------------------------------------------- 성적 (구간마다 새로 시작)
CUR, RES = {}, {}
for pk, start in PERIODS:
    i0 = pidx(start)
    ds, adj, close = DS[i0:], ADJ[i0:], CLOSE[i0:]
    n = len(ds)
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    w7, w20 = win_ends(ds, 7), win_ends(ds, 20)
    ones = [1.0] * n
    tgt0 = [0 if d else 1 for d in DEF[i0:]]
    e0, e1 = sim_b(adj, close, tgt0, 0.0, 2), sim_b(adj, close, tgt0, 0.0, 2, COST)
    d20 = dca_roll(ds, e0, w20, me, cm)
    CUR[pk] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'd7': stats4(dca_roll(ds, e0, w7, me, cm)), 'd20': stats4(d20), 'n20': len(d20)}
    for ind in INDS:
        if ind == 'F&G' and pk != '2011-09~':
            continue
        for ck, _ in COMBOS:
            tgt, ev = codes(DEF[i0:], TRIGS[(ind, ck)][i0:])
            held = [tgt[0]] + tgt[:-1]
            pos1 = [1 if h == 1 else 0 for h in held]
            for bn, x, m in BUYS:
                b0, b1 = sim_b(adj, close, tgt, x, m), sim_b(adj, close, tgt, x, m, COST)
                d7 = dca_roll_A(ds, ones, b0, pos1, w7, me, cm)
                d20 = dca_roll_A(ds, ones, b0, pos1, w20, me, cm)
                RES.setdefault((ind, ck, bn), {})[pk] = {'m0': strip(metrics(ds, b0)), 'm1': strip(metrics(ds, b1)), 'd7': stats4(d7), 'd20': stats4(d20), 'n20': len(d20), 'nev': len(ev)}
print('성적 완료', elapsed())

# ---------------------------------------------------------------- 부트스트랩 (VIX 판만 — F&G 는 경로에 붙일 자료 없음)
NB = 5 if SAMPLE else N_BOOT
BKEYS = [(ck, bn) for ck, _ in COMBOS for bn, _, _ in BUYS]
BR = {k: [] for k in BKEYS}
BNEV = {ck: [] for ck, _ in COMBOS}
BCUR = []
t0 = time.time()
for pi_, js in enumerate(blocks()[SYM][:NB]):
    adj, close, hy, vix = build_path_x(js)
    ma_def, hy_def = default_ma(close, None), default_hy(hy, None)
    dfn = [bool(a or b) for a, b in zip(ma_def, hy_def)]
    rsi = rsi_wilder(close)
    fear = [(r is not None and r < 30 and v >= 35) for r, v in zip(rsi, vix)]
    mom = [False if i < 20 else hy[i] > hy[i - 20] for i in range(len(hy))]
    mc = path_cal(sim_b(adj, close, [0 if d else 1 for d in dfn], 0.0, 2))
    BCUR.append((mc['calmar'], mc['mdd']))
    for ck, _ in COMBOS:
        trig, _w = build_trig(ck, fear, ma_def, hy_def, mom)
        tgt, ev = codes(dfn, trig)
        BNEV[ck].append(sum(1 for a, _ in ev if K0 <= a < K1))
        for bn, x, m in BUYS:
            mb = path_cal(sim_b(adj, close, tgt, x, m))
            BR[(ck, bn)].append((mb['calmar'], mb['mdd']))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {}
for k in BKEYS:
    r = BR[k]
    BS[k] = {'lose': sum(1 for a, c in zip(r, BCUR) if a[0] < c[0]) / NB, 'same': sum(1 for a, c in zip(r, BCUR) if a[0] == c[0]) / NB, 'cal_med': q([a[0] for a in r], .5),
             'mdd_med': q([a[1] for a in r], .5), 'mdd_p10': q([a[1] for a in r], .1), 'mdd_worst': min(a[1] for a in r), 'nev': sum(BNEV[k[0]]) / NB, 'fired': sum(1 for v in BNEV[k[0]] if v) / NB}
print('부트스트랩 완료', elapsed())

# ---------------------------------------------------------------- 판정
JUDGE = {}
for key, r in RES.items():
    ind, ck, bn = key
    pks = list(r.keys())
    n, late, early = counts(EVTS[(ind, ck)])
    j = {'p1': {pk: r[pk]['m0']['calmar'] > CUR[pk]['m0']['calmar'] for pk in pks}, 'p2': {pk: r[pk]['m0']['mdd'] >= CUR[pk]['m0']['mdd'] * 1.2 for pk in pks},
         'p3': {pk: r[pk]['d7'][0] >= CUR[pk]['d7'][0] - 1e-9 for pk in pks}, 'p4': {pk: r[pk]['d7'][1] >= CUR[pk]['d7'][1] - 1e-9 for pk in pks},
         'p5': (BS[(ck, bn)]['lose'] <= 0.30) if ind == 'VIX' else None, 'p6': early >= 2, 'counts': (n, late, early)}
    fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4')) if not all(j[k].values())] + (['⑤'] if j['p5'] is False else []) + ([] if j['p6'] else ['⑥'])
    j['fails'] = fails
    if ind == 'F&G':
        j['verdict'] = '기각 — 2011~ 자료뿐(1999~2010 발동 0 · 부트스트랩 불가)'
    elif n == 0:
        j['verdict'] = '발동 0건 — 기각'
    elif not fails:
        j['verdict'] = '후보'
    elif fails == ['⑥']:
        j['verdict'] = '표본 부족 — 기각'
    else:
        j['verdict'] = '기각'
    JUDGE[key] = j
CANDS = [f"{CNAME[k[1]]} · {k[2]} · {k[0]}" for k in RES if JUDGE[k]['verdict'] == '후보' and k[1] != '0']
print('후보', CANDS)

# ---------------------------------------------------------------- 보고서
EPL = {DS[a + 1]: ('MA' if (MA_DEF[a] and not HY_DEF[a]) else ('HY' if (HY_DEF[a] and not MA_DEF[a]) else 'MA+HY')) for a, b in EPIS}
L = ['# 27단계. 공포 매수 × 룰의 HY 상태값 — 새 파라미터 없이 5개 조합', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY 126/1.0/5/20, 신호 ^NDX) · 자산 QQQ · 구간 1999-04-01~ / 2006-06-21~ / 2011-09-01~ · 체결 신호 다음 거래일 종가 · 비용 0 / 왕복 0.1% · 이자 0 · **룰 변경 없음(보고만)**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '**공포 지표 범위: VIX 는 1990~ 전 구간, CNN F&G 는 2011~ 뿐 — 2000 · 2008 사건은 VIX 판에만 있음.** F&G 판은 2011-09~ 구간 성적만, 부트스트랩 없음.', '',
     '## 제가 정한 것 (룰 코드의 기존 정의를 그대로 씀)', '',
     '1. **공포 극단** = 그날 ^NDX RSI14(Wilder) < 30 AND [VIX 종가 ≥ 35 | F&G < 10]. "방어 중" = 룰 매도가 체결돼 보유분이 현금인 날(매도 신호일 당일 제외) — 25 · 26-B 와 같음.',
     '2. **HY 경보 ON/OFF** = 룰의 HY leg 상태(126일 저점 + 1.0%p 이상 AND 20일 전보다 높음, 5일 연속 → ON / 해소 20일 연속 → OFF). **"20일 전보다 높음"** = 룰의 HY 달력 기준 HY > 20거래일 전 HY. **MA leg** = 지수 종가 < SMA200 15일 연속 상태. **방어 시작일** = 매도 체결일. **방어 트리거 leg** = 방어 신호 첫날 켜져 있던 leg(둘 다면 MA+HY — (ix) 에선 차단).',
     '3. **(i)** 공포 극단일에 HY 경보 OFF(= 그날 방어가 MA leg 단독). **(ix)** 방어 트리거가 MA leg 단독이었던 방어의 공포 극단일(그날 HY 경보가 켜져 있어도 허용). (i) 과 (ix) 의 차이 = 그날 상태냐 시작 때 상태냐.',
     '4. **(ii)** HY 경보가 ON→OFF 로 바뀐 날(해소 20일 완성) 중 그 방어 기간에 공포 극단이 이미 한 번이라도 있었던 첫날. 그날 MA leg 도 꺼져 있으면 룰 복귀와 같은 날이라 따로 매수할 것이 없음(= 미발동, 사건표 아래에 따로 적음). 매수 뒤 HY 경보가 다시 켜져도 룰 복귀까지 보유(매도 조건 없음) — 다시 켜진 경우 표시.',
     '5. **(iii)** 지시문은 "공포 극단 AND 조건"이나, 같은 날 둘 다는 25단계 (c2) 에서 **실제 역사 0건**으로 확인됨(공포 극단일엔 HY 가 늘 오르는 중). 예시(2008 → 2009-01 매수)에 맞춰 (ii) 와 같은 완화를 적용: **그 방어 기간에 공포 극단이 한 번이라도 있은 뒤, HY 경보 ON 상태에서 "20일 전보다 높음"이 거짓인 첫날.** 같은 날 판(엄격)은 0건이라 표 없음.',
     '6. **(v)** 공포 극단일이 매도 체결일로부터 84거래일 이내(매도 체결일 = 0). **84** 는 지시문이 준 값(6단계 2라운드 재사용).',
     '7. **매수 · 복귀**: 발동 다음 거래일 종가에 (가) 현금 전량 3배 환산 / (나) 현금 20% 2배 환산(^NDX 일간 × 배수 일 복리, 보수 · 금리 0 — 실제보다 유리). 한 방어 1회. 룰 복귀 신호 다음 날 전부 QQQ. 비용 0.1% = 한쪽 0.05%(현금→레버리지 1쪽 · 레버리지→QQQ 2쪽).',
     '8. **적립** = 26-B 와 같은 코드: 월 300만 + 2월 말 3,300만, 방어 중 적립금은 현금(레버리지 대상 아님) → 룰 복귀 때 일괄 매수. 7년 · 20년 롤링.',
     '9. **부트스트랩** = 22단계 C 경로 + VIX(25 · 26-B 와 같음), ⑤ = 현행보다 Calmar 낮은 경로 ≤ 30%. 미발동 경로는 같음(낮지 않음). VIX 판만.',
     '10. **판정** ①~④ 는 세 구간 모두(F&G 판은 2011~ 만 측정 가능 → ⑥ 에서 자동 탈락). "참고: 조건 없음" 행 = 조합 조건 없이 공포 극단 첫날 매수(3배 전량 = 25단계 V2 를 룰 복귀 기준으로, 2배 20% = 26-B X=20%) — 비교용이며 후보 집계에서 제외.',
     '11. 세후 7년은 지시대로 통과(후보) 조합만.', '',
     '기준(사전 등록): ① Calmar > 현행 ② MDD ≤ 현행×1.2 ③ 적립 7년 최악 ≥ 현행 ④ 적립 하위 10% ≥ 현행 ⑤ 부트스트랩 Calmar 낮은 경로 ≤ 30% ⑥ 1999~2010 발동 ≥ 2건. 전부 충족 → 후보. 파라미터 없음 → 고원 기준 없음.', '',
     '현행: ' + ' · '.join(f"{pk} {pc2(CUR[pk]['m0']['cagr'])} / {pc(CUR[pk]['m0']['mdd'])} / {CUR[pk]['m0']['calmar']:.3f} · 적립 7년 최악 {CUR[pk]['d7'][0]:.3f} · 하위 10% {CUR[pk]['d7'][1]:.3f}" for pk in PKEYS), '',
     '방어 20건의 트리거 leg(매도 체결일): ' + ' · '.join(f"{d} {leg}" for d, leg in EPL.items()), '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 5. 판정', '', '| 조합 | 매수 | 공포 지표 | 발동(전 기간 / 2011~ / 1999~2010) | ① Calmar 1999 / 2006 / 2011 | ② MDD | ③ 7년 최악 | ④ 하위 10% | ⑤ 부트 Calmar 낮은 경로 | ⑥ | 판정 | 떨어진 항목 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
for key in RES:
    ind, ck, bn = key
    j = JUDGE[key]
    cell = lambda k: ' / '.join(OX(j[k].get(pk)) for pk in PKEYS)
    p5 = '미측정' if j['p5'] is None else f"{BS[(ck, bn)]['lose']*100:.1f}% {OX(j['p5'])}"
    n, late, early = j['counts']
    L.append(f"| {CNAME[ck]} | {bn} | {ind} | {n} / {late} / {early} | {cell('p1')} | {cell('p2')} | {cell('p3')} | {cell('p4')} | {p5} | {OX(j['p6'])} | **{j['verdict']}** | {' '.join(j['fails'])} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else '') + ' (참고 행 제외)', '']

L += ['## 1. 조합별 발동 사건표', '', '손익 = 매수 체결일 종가 → 룰 복귀 체결일 종가(비용 0). 전체 기여: 3배 전량 = 3배 손익 그대로, 2배 20% = 2배 손익 × 0.2.', '']
for ind in INDS:
    for ck, cn in COMBOS:
        rows = EVTS[(ind, ck)]
        n, late, early = counts(rows)
        L += [f"### {cn} · {ind} — 발동 수: 전 기간 {n}건 / 2011~ {late}건 / 1999~2010 {early}건", '',
              '| 발동일(신호) → 매수 | 조건 통과 사유 | RSI / VIX / HY | 방어(매도 체결 · 트리거) | 복귀 체결 | ^NDX | 3배 손익 = 전량 기여(%p) / 최대낙폭 | 2배 손익 / 최대낙폭 | 20% 2배 기여(%p) |', '|---|---|---|---|---|---|---|---|---|']
        for r in rows:
            extra = ' · 매수 뒤 HY 경보 재점등' if r['hy_reon'] else ''
            L.append(f"| {r['date']} → {r['ent']} | {r['why']}{extra} | {r['rsi']:.1f} / {r['vix']:.1f} / {r['hy']:.2f} | {r['sell']} · {EPL[r['sell']]} | {r['ret']}{' (진행 중)' if r['open'] else ''} | {fp(r['ndx'])} | **{fp(r['pl3'])}** / {fp(r['dd3'])} | {fp(r['pl2'])} / {fp(r['dd2'])} | **{r['pl2']*20:+.1f}** |")
        if not rows:
            L.append('| (발동 없음) | | | | | | | | |')
        L.append('')
L += ['### (ii) 참고 — 한 방어 안에서 HY 경보가 2번 이상 꺼진 경우(휩소)', '', '| 방어(매도 ~ 복귀 체결) | HY ON→OFF 날짜 |', '|---|---|']
for s, e, offs in WHIP:
    L.append(f"| {s} ~ {e} | {len(offs)}회: " + ' · '.join(str(o) for o in offs) + ' |')
L.append('')

L += ['## 3. 사건 비교표 — 조합 × 사건 (VIX 판 · 셀 = 통과/차단 + 전체 기여 %p: 3배 전량 / 2배 20%)', '', '| 사건(매도 체결 · 트리거) | ' + ' | '.join(cn for _, cn in COMBOS) + ' |', '|---' * (len(COMBOS) + 1) + '|']
CMP = {}
for lab, sell in ROWS:
    cells = []
    for ck, _ in COMBOS:
        r = next((r for r in EVTS[('VIX', ck)] if r['sell'] == sell), None)
        base = next((r for r in EVTS[('VIX', '0')] if r['sell'] == sell), None)
        if r is None:
            cells.append('공포 극단 없음' if (base is None and ck not in ('ii', 'iii')) else ('미발동' if base is None else '**차단** 0'))
        else:
            cells.append(f"통과 {r['date']} · **{r['pl3']*100:+.0f}** / {r['pl2']*20:+.1f}")
        CMP[(lab, ck)] = None if r is None else (str(r['date']), r['pl3'], r['pl2'] * 0.2)
    L.append(f"| {lab} ({sell} · {EPL[sell]}) | " + ' | '.join(cells) + ' |')
if FG:
    L += ['', 'F&G 판(2011~ 사건만):', '', '| 사건 | ' + ' | '.join(cn for _, cn in COMBOS) + ' |', '|---' * (len(COMBOS) + 1) + '|']
    for sell in sorted({r['sell'] for ck, _ in COMBOS for r in EVTS[('F&G', ck)]}):
        cells = []
        for ck, _ in COMBOS:
            r = next((r for r in EVTS[('F&G', ck)] if r['sell'] == sell), None)
            cells.append('—' if r is None else f"통과 {r['date']} · **{r['pl3']*100:+.0f}** / {r['pl2']*20:+.1f}")
        L.append(f"| {sell} · {EPL[sell]} | " + ' | '.join(cells) + ' |')
L.append('')

L += ['## 2 · 4. 성적표 — 조합 × 매수 × 공포 지표 (현행 첫 행) · 적립 7년 · 20년', '']
for pk in PKEYS:
    L += [f"### {pk}", '', '| 조합 | 매수 | 지표 | CAGR / MDD / Calmar | 0.1% Calmar | 발동 수 | 적립 7년 최악 / 하위 10% / 중앙 | 적립 20년 최악 / 중앙 |', '|---|---|---|---|---|---|---|---|',
          f"| 현행 | — | — | {pc2(CUR[pk]['m0']['cagr'])} / {pc(CUR[pk]['m0']['mdd'])} / **{CUR[pk]['m0']['calmar']:.3f}** | {CUR[pk]['m1']['calmar']:.3f} | 0 | {CUR[pk]['d7'][0]:.3f} / {CUR[pk]['d7'][1]:.3f} / {CUR[pk]['d7'][2]:.3f} | " + (f"{CUR[pk]['d20'][0]:.2f} / {CUR[pk]['d20'][2]:.2f}" if CUR[pk]['d20'] else '창 없음') + ' |']
    for key, rr in RES.items():
        if pk not in rr:
            continue
        r = rr[pk]
        L.append(f"| {CNAME[key[1]]} | {key[2]} | {key[0]} | {pc2(r['m0']['cagr'])} / {pc(r['m0']['mdd'])} / **{r['m0']['calmar']:.3f}** | {r['m1']['calmar']:.3f} | {r['nev']} | {r['d7'][0]:.3f} / {r['d7'][1]:.3f} / {r['d7'][2]:.3f} | " + (f"{r['d20'][0]:.2f} / {r['d20'][2]:.2f}" if r['d20'] else '창 없음') + ' |')
    L.append('')

L += [f"## 4. 부트스트랩 (22단계 C 경로 · {NB}개 · VIX 판) — 현행 Calmar 중앙 {q([c[0] for c in BCUR], .5):.2f} · MDD 중앙 {pc(q([c[1] for c in BCUR], .5))}", '',
      '| 조합 | 매수 | **Calmar 낮은 경로** | 같은 경로(미발동) | 발동한 경로 · 경로당 평균 | Calmar 중앙 | MDD 중앙 / 하위 10% / 최악 |', '|---|---|---|---|---|---|---|']
for k in BKEYS:
    b = BS[k]
    L.append(f"| {CNAME[k[0]]} | {k[1]} | **{b['lose']*100:.1f}%** | {b['same']*100:.1f}% | {b['fired']*100:.0f}% · {b['nev']:.2f}건 | {b['cal_med']:.2f} | {pc(b['mdd_med'])} / {pc(b['mdd_p10'])} / {pc(b['mdd_worst'])} |")
L += ['', '세후 7년: 후보(통과 조합) 없음 → 미실행.' if not CANDS else '세후 7년: 후보 있음 — 아래 추가 절.', '', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE27_sample.md' if SAMPLE else 'STAGE27_FEAR_X_HY_STATE.md'), L)
if not SAMPLE:
    json.dump({'stage': '27', 'cands': CANDS, 'current': CUR, 'events': {f"{k[0]}|{k[1]}": v for k, v in EVTS.items()}, 'rules': {f"{k[0]}|{k[1]}|{k[2]}": {'perf': RES[k], 'judge': JUDGE[k], 'boot': BS.get((k[1], k[2])) if k[0] == 'VIX' else None} for k in RES},
               'compare': {f"{k[0]}|{k[1]}": v for k, v in CMP.items()}, 'whipsaw': WHIP, 'legs': {str(k): v for k, v in EPL.items()}, 'n_boot': NB}, open(BASE / 'stage27_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()} · 후보 {len(CANDS)}")
