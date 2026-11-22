# -*- coding: utf-8 -*-
"""25단계. 공포 매수 3배 — 전량 전환(크기 제한 없음) -> STAGE25_FEAR_3X.md / stage25_result.json
룰 방어 중 ^NDX RSI14 < 30 AND 공포 극단 첫날 → 다음 날 현금 전량 3배 환산. 복귀 = 발동일 이전 최고 종가 회복(기본) / 룰 복귀가 먼저면 그날(V2).
사용: py -3.11 -B stage25_fear_3x.py [--sample]"""
from s25_lib import *

TS, HS = [30, 35, 40], [5, 6, 7]
VARS = [('기본', False), ('V2', True)]
FWD = [(1, 21), (3, 63), (6, 126), (12, 252)]
CRISES = [('2000-03~2002-10', D(2000, 3, 1), D(2002, 10, 31), D(2002, 10, 9)), ('2007-10~2009-03', D(2007, 10, 1), D(2009, 3, 31), D(2009, 3, 9))]


def trig_a(T, rsi=RSI, vix=VIX):
    return [(r is not None and v is not None and r < 30 and v >= T) for r, v in zip(rsi, vix)]


def trig_c1(T, H, rsi=RSI, vix=VIX, hy=HYV):
    return [(r is not None and v is not None and h is not None and r < 30 and v >= T and h < H) for r, v, h in zip(rsi, vix, hy)]


def trig_c2(T, rsi=RSI, vix=VIX, fall=HYFALL):
    return [(r is not None and v is not None and r < 30 and v >= T and f) for r, v, f in zip(rsi, vix, fall)]


def trig_b():
    return [(r is not None and f is not None and r < 30 and f < 10) for r, f in zip(RSI, FG)]


def fmt(v, p=1):
    return '—' if v is None else f"{v*100:+.{p}f}%"


# ---------------------------------------------------------------- 사건표 (방어 기간마다 독립 평가)
def event_rows(trig, athp=ATH52_PREV):
    rows = []
    for a, b in EPIS:
        t = next((k for k in range(a + 1, min(b, N_ALL)) if POS_CUR[k] == 0 and trig[k]), None)
        if t is None or t + 1 >= N_ALL:
            continue
        ent = t + 1
        u = next((k for k in range(t + 1, N_ALL) if CLOSE[k] >= athp[t]), None)
        rb = b if b < N_ALL else None

        def leg(sig_day):
            x = N_ALL - 1 if sig_day is None else min(sig_day + 1, N_ALL - 1)
            pl, dd = lev_path(CLOSE, ent, x, 3)
            return {'sig': None if sig_day is None else DS[sig_day], 'exec': DS[x], 'ndx': CLOSE[x] / CLOSE[ent] - 1, 'pl': pl, 'dd': dd, 'open': sig_day is None}
        base = leg(u)
        cands = [(k, why) for k, why in ((u, '전고점'), (rb, '룰')) if k is not None]
        if cands:
            k2, why2 = min(cands, key=lambda x: (x[0], 0 if x[1] == '전고점' else 1))
        else:
            k2, why2 = None, '보유 중'
        v2 = leg(k2)
        v2['why'] = why2
        rule = leg(rb)
        rule['pl2'] = lev_path(CLOSE, ent, N_ALL - 1 if rb is None else min(rb + 1, N_ALL - 1), 2)[0]
        fw = {m: (CLOSE[t + n] / CLOSE[t] - 1 if t + n < N_ALL else None) for m, n in FWD}
        rows.append({'t': t, 'date': DS[t], 'ent': DS[ent], 'rsi': RSI[t], 'vix': VIX[t], 'hy': HYV[t], 'fg': FG[t] if FG else None, 'def0': DS[a + 1], 'ret': DS[rb + 1] if (rb is not None and rb + 1 < N_ALL) else None,
                     'base': base, 'v2': v2, 'rule': rule, 'fwd': fw})
    return rows


def event_table(rows, with_fg=False):
    L = ['| 발동일(신호) | 매수 체결 | RSI | VIX | HY' + (' | F&G' if with_fg else '') + ' | 기본: 전고점 회복일 → 전환 체결 | 기본: ^NDX / 3배 손익 / 3배 최대낙폭 | V2: 전환 체결(사유) | V2: ^NDX / 3배 손익 / 3배 최대낙폭 | 이후 ^NDX 1 / 3 / 6 / 12개월 | 26-B 식: 현금 10 / 20 / 30% 2배 → 룰 복귀일 전체 기여(%p) |',
         '|---|---|---|---|---' + ('|---' if with_fg else '') + '|---|---|---|---|---|---|']
    for r in rows:
        b, v = r['base'], r['v2']
        L.append(f"| {r['date']} | {r['ent']} | {r['rsi']:.1f} | {r['vix']:.1f} | {r['hy']:.2f}" + (f" | {r['fg']:.0f}" if with_fg and r['fg'] is not None else (' | —' if with_fg else '')) +
                 f" | {'미회복(자료 끝 ' + str(b['exec']) + ')' if b['open'] else str(b['sig']) + ' → ' + str(b['exec'])} | {fmt(b['ndx'])} / **{fmt(b['pl'])}** / {fmt(b['dd'])}"
                 f" | {v['exec']} ({v['why']}) | {fmt(v['ndx'])} / **{fmt(v['pl'])}** / {fmt(v['dd'])} | " + ' / '.join(fmt(r['fwd'][m]) for m, _ in FWD) + f" | {r['rule']['pl2']*10:+.1f} / **{r['rule']['pl2']*20:+.1f}** / {r['rule']['pl2']*30:+.1f} (2배 손익 {fmt(r['rule']['pl2'])}) |")
    if not rows:
        L.append('| (발동 없음) |' + ' |' * (10 + (1 if with_fg else 0)))
    return L


def counts(rows):
    n = len(rows)
    late = sum(1 for r in rows if r['date'] >= D(2011, 1, 1))
    return n, late, n - late


# ---------------------------------------------------------------- 성적 (구간마다 새로 시작)
ME_ALL = month_ends(DS)
CM_ALL = contrib_map(DS, ME_ALL)


def perf(trig, v2, athp=ATH52_PREV):
    out = {}
    for pk, start in PERIODS:
        i0 = pidx(start)
        ds, adj, close = DS[i0:], ADJ[i0:], CLOSE[i0:]
        if trig is None:
            tgt, ev = [0 if d else 1 for d in DEF[i0:]], []
        else:
            tgt, ev = positions_fear(DEF[i0:], close, athp[i0:], trig[i0:], v2)
        e0, e1 = sim_pos(adj, close, tgt, 0.0), sim_pos(adj, close, tgt, COST)
        me = month_ends(ds)
        cm = contrib_map(ds, me)
        d7 = dca_roll(ds, e0, win_ends(ds, 7), me, cm)
        d20 = dca_roll(ds, e0, win_ends(ds, 20), me, cm)
        out[pk] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'd7': stats4(d7), 'd20': stats4(d20), 'n20': len(d20), 'n7': len(d7),
                   'nev': len(ev), 'ev': [(str(ds[a]), None if b is None else str(ds[b]), w) for a, b, w in ev]}
    return out


RULES = []          # (name, kind, variant, trig, meta)
for vn, v2 in VARS:
    for T in TS:
        RULES.append((f"(a) VIX≥{T} {vn}", 'a', v2, trig_a(T), {'T': T, 'var': vn}))
CUR = perf(None, False)
ATHP = {'a2': ATH_PREV}
RES = {nm: perf(tr, v2) for nm, kind, v2, tr, meta in RULES}
avgcal = lambda nm: sum(RES[nm][pk]['m0']['calmar'] for pk in PKEYS) / len(PKEYS)
BEST_T = {vn: max(TS, key=lambda T: (avgcal(f"(a) VIX≥{T} {vn}"), -T)) for vn, _ in VARS}
for vn, v2 in VARS:
    T = BEST_T[vn]
    for H in HS:
        RULES.append((f"(c1) VIX≥{T} · HY<{H}% {vn}", 'c1', v2, trig_c1(T, H), {'T': T, 'H': H, 'var': vn}))
    RULES.append((f"(c2) VIX≥{T} · HY<20일 전 {vn}", 'c2', v2, trig_c2(T), {'T': T, 'var': vn}))
if FG:
    for vn, v2 in VARS:
        RULES.append((f"(b) F&G<10 {vn}", 'b', v2, trig_b(), {'var': vn}))
for vn, v2 in VARS:
    for T in TS:
        RULES.append((f"(a′) VIX≥{T} {vn}", 'a2', v2, trig_a(T), {'T': T, 'var': vn}))
for nm, kind, v2, tr, meta in RULES:
    if nm not in RES:
        RES[nm] = perf(tr, v2, ATHP.get(kind, ATH52_PREV))
META = {nm: (kind, v2, meta) for nm, kind, v2, tr, meta in RULES}
TRIG = {nm: tr for nm, kind, v2, tr, meta in RULES}
print('성적 완료', elapsed())
for nm in RES:
    print(f"  {nm}: " + ' | '.join(f"{pk} {RES[nm][pk]['m0']['cagr']*100:.1f}/{RES[nm][pk]['m0']['mdd']*100:.0f}/{RES[nm][pk]['m0']['calmar']:.2f} ev{RES[nm][pk]['nev']}" for pk in PKEYS))

# ---------------------------------------------------------------- 부트스트랩 (22단계 C 경로 + VIX)
BOOT_RULES = [nm for nm in RES if META[nm][0] != 'b']
NB = 5 if SAMPLE else N_BOOT
BOOT = {nm: {'cal': [], 'mdd': [], 'cagr': [], 'nev': []} for nm in BOOT_RULES}
BCUR = []
t0 = time.time()
for pi_, js in enumerate(blocks()[SYM][:NB]):
    adj, close, hy, vix = build_path_x(js)
    dfn = path_signals(close, hy)
    rsi = rsi_wilder(close)
    athp = run_max_prev(close)
    athp52 = roll_max_prev(close)
    hyfall = [False if i < 20 else hy[i] < hy[i - 20] for i in range(len(hy))]
    mc = path_cal(sim_pos(adj, close, [0 if d else 1 for d in dfn]))
    BCUR.append(mc['calmar'])
    cache = {}
    for nm in BOOT_RULES:
        kind, v2, meta = META[nm]
        key = (kind, meta.get('T'), meta.get('H'))
        if key not in cache:
            cache[key] = trig_a(meta['T'], rsi, vix) if kind in ('a', 'a2') else (trig_c1(meta['T'], meta['H'], rsi, vix, hy) if kind == 'c1' else trig_c2(meta['T'], rsi, vix, hyfall))
        tgt, ev = positions_fear(dfn, close, athp if kind == 'a2' else athp52, cache[key], v2)
        m = path_cal(sim_pos(adj, close, tgt))
        b = BOOT[nm]
        b['cal'].append(m['calmar']); b['mdd'].append(m['mdd']); b['cagr'].append(m['cagr']); b['nev'].append(sum(1 for a, _, _ in ev if K0 <= a < K1))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
cb = cur_boot()[SYM]
print('현행 경로 Calmar 캐시 대조 최대 차', max(abs(a - b[0]) for a, b in zip(BCUR, cb)))
BSUM = {}
for nm in BOOT_RULES:
    b = BOOT[nm]
    BSUM[nm] = {'lose': sum(1 for x, y in zip(b['cal'], BCUR) if x < y) / NB, 'same': sum(1 for x, y in zip(b['cal'], BCUR) if x == y) / NB, 'cal_med': q(b['cal'], .5), 'mdd_med': q(b['mdd'], .5), 'mdd_p10': q(b['mdd'], .1), 'mdd_worst': min(b['mdd']),
                'mdd50': sum(1 for x in b['mdd'] if x < -0.5) / NB, 'cagr_med': q(b['cagr'], .5), 'cagr_p10': q(b['cagr'], .1), 'nev_mean': sum(b['nev']) / NB, 'fired': sum(1 for x in b['nev'] if x > 0) / NB}
BCURSUM = {'cal_med': q(BCUR, .5), 'mdd_med': q([x[1] for x in cb[:NB]], .5), 'mdd_p10': q([x[1] for x in cb[:NB]], .1), 'mdd_worst': min(x[1] for x in cb[:NB]), 'cagr_med': q([x[2] for x in cb[:NB]], .5)}
print('부트스트랩 완료', elapsed())

# ---------------------------------------------------------------- 판정
EV = {}
for nm in RES:
    key = nm.rsplit(' ', 1)[0]
    if key not in EV:
        EV[key] = event_rows(TRIG[nm], ATHP.get(META[nm][0], ATH52_PREV))


def p1(nm, pk):
    return RES[nm][pk]['m0']['calmar'] > CUR[pk]['m0']['calmar']


def neighbors(nm):
    kind, v2, meta = META[nm]
    vn = meta['var']
    if kind in ('a', 'a2'):
        g, i = TS, TS.index(meta['T'])
        return [f"({'a' if kind == 'a' else 'a′'}) VIX≥{g[j]} {vn}" for j in (i - 1, i + 1) if 0 <= j < len(g)]
    if kind == 'c1':
        g, i = HS, HS.index(meta['H'])
        return [f"(c1) VIX≥{meta['T']} · HY<{g[j]}% {vn}" for j in (i - 1, i + 1) if 0 <= j < len(g)]
    return None


JUDGE = {}
for nm in RES:
    kind, v2, meta = META[nm]
    pks = PKEYS if kind != 'b' else ['2011-09~']
    j = {'p1': {pk: p1(nm, pk) for pk in pks}, 'p2': {pk: RES[nm][pk]['m0']['mdd'] >= CUR[pk]['m0']['mdd'] * 1.2 for pk in pks},
         'p4': {pk: RES[nm][pk]['m1']['calmar'] > CUR[pk]['m1']['calmar'] for pk in pks}, 'p5': {pk: RES[nm][pk]['d7'][0] >= CUR[pk]['d7'][0] for pk in pks}}
    nb = neighbors(nm)
    if nb is None:
        j['p3'], j['p3txt'] = None, '— (이웃 없음)'
    else:
        ok = sum(1 for x in nb if all(p1(x, pk) for pk in PKEYS))
        j['p3'], j['p3txt'] = ok * 2 >= len(nb), f"{ok}/{len(nb)}"
    bs = BSUM.get(nm)
    j['p6'] = None if bs is None else {p: bs['lose'] <= p for p in PS}
    fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('④', 'p4'), ('⑤', 'p5')) if not all(j[k].values())]
    if j['p3'] is False:
        fails.insert(2 if '②' in fails or '①' in fails else 0, '③')
    if j['p6'] is not None and not j['p6'][0.30]:
        fails.append('⑥')
    fails = sorted(set(fails), key='①②③④⑤⑥'.index)
    n, late, early = counts(EV[nm.rsplit(' ', 1)[0]])
    ok2011 = all(j[k]['2011-09~'] for k in ('p1', 'p2', 'p4', 'p5'))
    okold = all(j[k].get(pk, False) for k in ('p1', 'p2', 'p4', 'p5') for pk in PKEYS[:2])
    if kind == 'b':
        v = '기각 — 2011~ 자료뿐(1999~ · 2006~ 검증 불가)' + (' · 2011~ 만 통과 = V자 표본 효과' if ok2011 else '')
    elif kind in ('c1', 'c2') and early == 0:
        v = '표본 부족 — 기각'
    elif not fails:
        v = '후보'
    elif ok2011 and not okold:
        v = 'V자 표본 효과 — 기각'
    else:
        v = '기각'
    j['verdict'], j['fails'], j['counts'] = v, fails, (n, late, early)
    JUDGE[nm] = j
CANDS = [nm for nm in RES if JUDGE[nm]['verdict'] == '후보']

# ---------------------------------------------------------------- 보고서
c0 = CUR
L = ['# 25단계. 공포 매수 3배 — 전량 전환 (크기 제한 없음)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정(MA200 15/15 · HY 126/1.0/5/20, 신호 ^NDX) · 자산 QQQ · 구간 1999-04-01~ / 2006-06-21~ / 2011-09-01~ · 체결 신호 다음 거래일 종가 · 비용 0 / 왕복 0.1% · 현금 이자 0 · **룰 변경 없음(보고만)**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 제가 정한 것', '',
     '1. **RSI14** = ^NDX 종가 Wilder 방식, 첫 14일 변화는 단순평균으로 초기화(1985-10~ 전 역사로 계산).',
     '2. **발동 조건의 "방어 중"** = 룰 매도가 이미 체결돼 보유분이 현금인 날(매도 신호일 당일은 제외 — 아직 주식 보유). 그날 종가에 RSI14 < 30 AND 공포 조건 둘 다 충족한 첫날 → 다음 거래일 종가에 현금 전량 3배.',
     '3. **3배 환산** = ^NDX(가격지수) 일간수익 × 3 일 복리, 운용보수 · 차입 금리 · 괴리 0. **실제 TQQQ 보다 유리한 가정**(실제는 보수 약 0.9% + 금리 × 2 만큼 매년 덜 나옴). 1배 구간은 QQQ 수정종가.',
     '4. **전고점(주 정의 · 2026-11-11 사용자 지시로 교체)** = 발동일 이전 252거래일(당일 제외) ^NDX 최고 종가. 예: 2008-01-22 발동 → 2007-10-31 종가. 종가가 그 값 이상인 첫날이 회복 신호 → 다음 날 QQQ 전환. 전환 뒤엔 룰 보유로 취급: 그 순간 룰이 아직 방어 상태여도 QQQ 를 들고, 룰이 한 번 방어 해제된 뒤부터 다시 룰대로.',
     '5. **기본형**은 3배 보유 중 룰 신호(복귀 · 재매도)를 전부 무시 — 전고점 회복까지 들고 감(예: 2001 발동분은 2003 룰 복귀 · 2008 방어를 지나서도 3배). **V2** 는 룰 복귀 신호가 전고점보다 먼저면 그날 신호 → 다음 날 QQQ. 같은 날이면 사유 = 전고점.',
     '6. **성적은 구간마다 새로 시작**(1999 발동분이 2006~ · 2011~ 구간에 넘어오지 않음). **사건표는 방어 기간마다 독립 평가**(앞 사건의 3배 보유와 무관하게 그 방어 기간의 첫 충족일) — 그래서 성적의 발동 수와 사건표 건수가 다를 수 있음(기본형 1999~ 는 2001 발동분을 계속 들고 있어 뒤 사건이 안 생김).',
     '7. **비용 0.1%** = 한쪽 0.05%: 현금→3배 1쪽, 3배→QQQ 2쪽(팔고 삼), QQQ↔현금 1쪽.',
     '8. **적립** = 월 300만(매월 마지막 거래일) + 3,300만(2월 마지막 거래일), 10단계 방식(매 거래일 시작 · N년 뒤 평가액 ÷ 원금 · 평가 곡선을 따라감 = 3배 보유 중 들어온 적립금도 3배로, 방어 중엔 현금). 7년 · 20년. 20년 창은 1999~ 구간과 2006~ 구간 일부만 있음.',
     f"9. **(a) 최선 T** = 세 구간 Calmar 평균(비용 0)이 가장 높은 T, 형(기본 / V2)마다 따로: 기본 T={BEST_T['기본']} · V2 T={BEST_T['V2']}. (c) 는 그 T 에 HY 조건을 더함. (c1) HY < H% = 그날 HY-OAS 수준, (c2) HY < 20거래일 전 HY(HY 달력 기준).",
     '10. **(b) CNN F&G** = 공개 저장소 자료 `https://raw.githubusercontent.com/whit3rabbit/fear-greed-data/main/fear-greed.csv`' + (f"({FG_START} ~ {FG_END}, CNN 공식 과거 API 는 봇 차단(418)으로 직접 받지 못함 — 제3자 수집본, 값 검증은 못 함). 그날 값이 있는 날만 판정. 2011~ 구간만 측정, 부트스트랩 없음(1999~ 수익 블록에 붙일 F&G 가 없음)." if FG else ' — 받지 못함 → (b) 자료 없음.'),
     '11. **부트스트랩** = 22단계 C 경로 그대로(252일 블록 · 1,000개 · 같은 seed · QQQ) + VIX 는 블록 원본 날짜의 수준을 그대로 붙임(수익과 같은 날의 VIX — 변화량을 이으면 평균 회귀가 깨져서). RSI · 전고점 · HY 조건은 합성 경로에서 다시 계산. 경로 앞 252일은 예열, 뒤 27년 평가.',
     '13. **참고행 (a′) = 옛 정의 "발동일 이전 역대 최고 종가"**(1985~ 전 역사): ^NDX 역대 최고가 2000-03-27 의 4,704.7 이라 2008 · 2011 · 2015-08 발동분이 2015-11 까지 3배 보유가 됨 — 비현실적이라 참고행으로 강등. (a) 6룰만 병기, 판정은 주 정의.',
     '12. **판정**: ①②④⑤ 는 세 구간 모두 충족해야 통과. ③ 은 격자 이웃(T: 30↔35↔40, H: 5↔6↔7, 같은 형) 중 절반 이상이 세 구간 모두 ① 충족. (c2) · (b) 는 이웃 없음(—). ⑥ 판정 30%(20/40% 병기).', '',
     '공통 채택 기준(사전 등록): ① Calmar > 현행 ② MDD ≤ 현행×1.2 ③ 고원 ④ 비용 0.1% 에서 ① 유지 ⑤ 적립 7년 최악 ≥ 현행 ⑥ 부트스트랩에서 현행보다 Calmar 낮은 경로 ≤ 30%. 전부 충족 → 후보. 2011~ 만 통과하고 1999~ · 2006~ 에서 떨어지면 "V자 표본 효과 — 기각". (c) 는 1999~2010 발동 0건이면 "표본 부족 — 기각".', '',
     '현행 재현: ' + ' · '.join(f"{pk} {pc2(c0[pk]['m0']['cagr'])} / {pc(c0[pk]['m0']['mdd'])} / Calmar {c0[pk]['m0']['calmar']:.2f}(0.1% {c0[pk]['m1']['calmar']:.2f}) 적립 7년 최악 {c0[pk]['d7'][0]:.3f}" for pk in PKEYS), '',
     '## 결론', '', '(표를 보고 작성)', '']

L += ['## 채택 기준 판정', '', '| 룰 | 발동 사건(전 기간 / 2011~ / 1999~2010) | ① 1999 / 2006 / 2011 | ② | ③ | ④ | ⑤ | ⑥ 지는 비율 (p=20/30/40) | 판정 | 떨어진 항목 |', '|---|---|---|---|---|---|---|---|---|---|']
for nm in RES:
    j = JUDGE[nm]
    pks = list(j['p1'].keys())
    cell = lambda k: ' / '.join(OX(j[k].get(pk)) for pk in PKEYS)
    bs = BSUM.get(nm)
    p6 = '미측정' if bs is None else f"{bs['lose']*100:.1f}% (" + '/'.join(OX(j['p6'][p]) for p in PS) + ')'
    n, late, early = j['counts']
    L.append(f"| {nm} | {n} / {late} / {early} | {cell('p1')} | {cell('p2')} | {j['p3txt'] if j['p3'] is None else OX(j['p3']) + ' (' + j['p3txt'] + ')'} | {cell('p4')} | {cell('p5')} | {p6} | **{j['verdict']}** | {' '.join(j['fails'])} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else ''), '']

L += ['## 3. 성적 — 현행 룰 QQQ 와 나란히 (구간마다 새로 시작)', '']
for pk in PKEYS:
    L += [f"### {pk}", '', '| 룰 | CAGR / MDD / Calmar | 0.1%: CAGR / MDD / Calmar | 발동 수 | 적립 7년 최악 / 하위 10% / 중앙 / 최선 | 적립 20년 최악 / 중앙 (창 수) |', '|---|---|---|---|---|---|']
    for nm in ['현행'] + list(RES):
        r = CUR[pk] if nm == '현행' else RES[nm][pk]
        if nm != '현행' and META[nm][0] == 'b' and pk != '2011-09~':
            continue
        d20 = f"{r['d20'][0]:.2f} / {r['d20'][2]:.2f} ({r['n20']})" if r['d20'] else '창 없음'
        L.append(f"| {nm} | {pc2(r['m0']['cagr'])} / {pc(r['m0']['mdd'])} / **{r['m0']['calmar']:.2f}** | {pc2(r['m1']['cagr'])} / {pc(r['m1']['mdd'])} / {r['m1']['calmar']:.2f} | {r['nev']} | {r['d7'][0]:.3f} / {r['d7'][1]:.3f} / {r['d7'][2]:.3f} / {r['d7'][3]:.2f} | {d20} |")
    L.append('')
L += ['### (a) T 축 모양 (Calmar, 비용 0)', '', '| 형 | 구간 | T=30 → 35 → 40 | 모양 | 현행 |', '|---|---|---|---|---|']
AX = {}
for vn, _ in VARS:
    for pk in PKEYS:
        cal = [RES[f"(a) VIX≥{T} {vn}"][pk]['m0']['calmar'] for T in TS]
        AX[f"{vn} {pk}"] = (cal, shape(cal))
        L.append(f"| {vn} | {pk} | " + ' → '.join(f"{c:.3f}" for c in cal) + f" | {shape(cal)} | {CUR[pk]['m0']['calmar']:.3f} |")
L.append('')

L += ['## 1. 발동 사건표 — 지표 조합별 (방어 기간마다 독립 평가 · 3배 손익은 비용 0)', '',
      '손익 구간 = 매수 체결일 종가 → 전환 체결일 종가. 맨 오른쪽 열 = 같은 발동일에 현금의 10 / 20 / 30% 만 2배 환산으로 사서 룰 복귀 체결일에 QQQ 로 바꿨을 때 전체 포트 기여(비용 0) — **(a) VIX≥35 표가 26-B 의 발동 조건과 같음**(상세 STAGE26B). "미회복" 은 자료 끝까지 보유한 값. 이후 N개월 = 발동 신호일 종가 기준 ^NDX 수익(21 · 63 · 126 · 252 거래일).', '']
EVJ = {}
for key, rows in EV.items():
    n, late, early = counts(rows)
    L += [f"### {key} — 발동 사건 수: 전 기간 {n}건 / 2011~ {late}건 / 1999~2010 {early}건", ''] + event_table(rows, with_fg=key.startswith('(b)')) + ['']
    EVJ[key] = [{'date': str(r['date']), 'rsi': r['rsi'], 'vix': r['vix'], 'hy': r['hy'], 'base': {k: (str(v) if isinstance(v, D) else v) for k, v in r['base'].items()}, 'v2': {k: (str(v) if isinstance(v, D) else v) for k, v in r['v2'].items()},
                 'rule': {k: (str(v) if isinstance(v, D) else v) for k, v in r['rule'].items()}, 'fwd': r['fwd']} for r in rows]

L += ['## 2. 대위기 두 구간 사건별 손익 (3배 환산 · 비용 0)', '', '| 지표 | 대위기 | 발동일 → 매수 | 바닥일까지 ^NDX / 3배 | 3배 최대낙폭(기본 보유 전체) | 기본: 전환일 · 3배 손익 | V2: 전환일(사유) · 3배 손익 |', '|---|---|---|---|---|---|---|']
for key, rows in EV.items():
    for cn, c0d, c1d, bot in CRISES:
        hit = [r for r in rows if c0d <= r['date'] <= c1d]
        if not hit:
            L.append(f"| {key} | {cn} | 미발동 | — | — | — | — |")
        for r in hit:
            ib, ie = DS.index(bot), DS.index(r['ent'])
            if ib > ie:
                pl, _ = lev_path(CLOSE, ie, ib, 3)
                bt = f"{fmt(CLOSE[ib]/CLOSE[ie]-1)} / **{fmt(pl)}** ({bot})"
            else:
                bt = '바닥 뒤 발동'
            b, v = r['base'], r['v2']
            L.append(f"| {key} | {cn} | {r['date']} → {r['ent']} | {bt} | {fmt(b['dd'])} | {'미회복' if b['open'] else b['exec']} · {fmt(b['pl'])} | {v['exec']} ({v['why']}) · {fmt(v['pl'])} |")
L.append('')

L += ['## 4. 부트스트랩 (22단계 C 경로 · 252일 블록 · ' + f"{NB}개 · 27년) — 현행보다 Calmar 낮은 경로 비율 · MDD 분포", '',
      '| 룰 | 지는 비율 | 같은 비율(미발동) | 발동한 경로 | 경로당 발동 평균 | Calmar 중앙 | CAGR 중앙 / 하위 10% | MDD 중앙 / 하위 10% / 최악 | MDD < −50% 경로 |', '|---|---|---|---|---|---|---|---|---|',
      f"| 현행 | — | — | — | — | {BCURSUM['cal_med']:.2f} | {pc(BCURSUM['cagr_med'])} / — | {pc(BCURSUM['mdd_med'])} / {pc(BCURSUM['mdd_p10'])} / {pc(BCURSUM['mdd_worst'])} | {sum(1 for x in cb[:NB] if x[1] < -0.5)/NB*100:.1f}% |"]
for nm in BOOT_RULES:
    b = BSUM[nm]
    L.append(f"| {nm} | **{b['lose']*100:.1f}%** | {b['same']*100:.1f}% | {b['fired']*100:.0f}% | {b['nev_mean']:.2f} | {b['cal_med']:.2f} | {pc(b['cagr_med'])} / {pc(b['cagr_p10'])} | {pc(b['mdd_med'])} / {pc(b['mdd_p10'])} / {pc(b['mdd_worst'])} | {b['mdd50']*100:.1f}% |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE25_FEAR_3X_sample.md' if SAMPLE else 'STAGE25_FEAR_3X.md'), L)
out = {'stage': '25', 'best_T': BEST_T, 'current': CUR, 'rules': {nm: {'meta': META[nm][2], 'kind': META[nm][0], 'perf': RES[nm], 'judge': JUDGE[nm], 'boot': BSUM.get(nm)} for nm in RES}, 'axis_T': AX, 'events': EVJ, 'boot_current': BCURSUM, 'cands': CANDS, 'n_boot': NB}
if not SAMPLE:
    json.dump(out, open(BASE / 'stage25_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()} · 후보 {len(CANDS)}")
