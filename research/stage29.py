# -*- coding: utf-8 -*-
"""29단계. 방어 자산 — 룰 방어 중 무엇을 드나(신호 그대로 · HY d=1 · QQQ) -> STAGE29_DEFENSE_ASSET.md · STAGE29_result.json
기준선 D0' = 달러 발행어음(DTB3 − 0.4%p) · 참고 현금 0% · D1 단일 {SHY, IEF, TLT, GLD, 원화 발행어음} · D2 50:50 {IEF/TLT, IEF/GLD, TLT/GLD, 달러발행어음/TLT} · D3 D1 · D2 최선 + 자기 200일선 필터.
룰 변경 없음. 사용: py -3.11 -B stage29.py [--sample]"""
from s29_lib import *
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB

C04 = D(2004, 11, 19)
C02 = D(2002, 7, 31)
I04, I02, I11 = bisect_left(DS, C04), bisect_left(DS, C02), bisect_left(DS, W2011)
NMK = {'D0': "D0' 달러 발행어음(기준선)", 'Z': '현금 0%(참고)', 'SHY': 'SHY', 'IEF': 'IEF', 'TLT': 'TLT', 'GLD': 'GLD', 'KRW': '원화 발행어음'}
D1 = ['SHY', 'IEF', 'TLT', 'GLD', 'KRW']
D2 = [('IEF', 'TLT'), ('IEF', 'GLD'), ('TLT', 'GLD'), ('D0', 'TLT')]
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
CFG = {}


def add(name, comps, filt=False, kind=''):
    CFG[name] = {'comps': comps, 'filt': filt, 'kind': kind}


add("D0'", [('D0', 1.0)], kind='기준')
add('현금 0%', [('Z', 1.0)], kind='참고')
for a in D1:
    add(NMK[a], [(a, 1.0)], kind='D1')
for a, b in D2:
    add(f"{NMK[a] if a != 'D0' else '달러발행어음'}/{b}", [(a, 0.5), (b, 0.5)], kind='D2')


def avail(name, i0):
    return all(LIST[a] < DS[i0] for a, _ in CFG[name]['comps'])


RES = {}


def run(name):
    if name in RES:
        return RES[name]
    c = CFG[name]
    out = {}
    for pn, i0 in (('2004-11~', I04), ('2002-07~', I02)):
        if not avail(name, i0):
            out[pn] = None
            continue
        e0 = sim_def(i0, N - 1, c['comps'], cost=False, filt=c['filt'])
        e1 = sim_def(i0, N - 1, c['comps'], cost=True, filt=c['filt'])
        ds = DS[i0:]
        j11 = I11 - i0
        out[pn] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'eq1': e1, 'eq0': e0,
                   'm11': strip(metrics(ds[j11:], [v / e0[j11] for v in e0[j11:]]))}
    RES[name] = out
    return out


for nm in list(CFG):
    run(nm)
calk = lambda nm: RES[nm]['2004-11~']['m0']['calmar']
B1 = max([NMK[a] for a in D1], key=calk)
B2 = max([n for n, c in CFG.items() if c['kind'] == 'D2'], key=calk)
for b in (B1, B2):
    add(b + ' + 200일선', CFG[b]['comps'], filt=True, kind='D3')
    run(b + ' + 200일선')
print('성적 완료', elapsed(), 'D1 최선', B1, 'D2 최선', B2)

# ---------------------------------------------------------------- 방어 창별 표 (20건)
EPS = episodes_exec(EXP)


def win_ret(comps, s, e, filt=False):
    """방어 창(매도 체결 s 종가 → 재매수 체결 e 종가) 수익 · 창 안 최대낙폭. 상장 전이면 None."""
    if any(LIST[a] >= DS[s] for a, _ in comps):
        return None
    ex = [1 if (k < s or k >= e) else 0 for k in range(N)]
    ex2 = [ex[k + 1] if k + 1 < N else 1 for k in range(N)]      # sim_def 는 전날 신호 → 오늘 체결
    eq = sim_def(s - 1, e, comps, cost=False, filt=filt, exp=ex2)
    seg = eq[1:]
    pk, dd = seg[0], 0.0
    for x in seg:
        pk = max(pk, x)
        dd = min(dd, x / pk - 1)
    return seg[-1] / seg[0] - 1, dd


WIN = []
COLS = ["D0'", '현금 0%'] + [NMK[a] for a in D1] + [n for n, c in CFG.items() if c['kind'] in ('D2', 'D3')]
for s, e in EPS:
    if e is None:
        continue
    row = {'s': DS[s], 'e': DS[e], 'qqq': ADJ[e] / ADJ[s] - 1}
    for nm in COLS:
        row[nm] = win_ret(CFG[nm]['comps'], s, e, CFG[nm]['filt'])
    cand = {k: v[0] for k, v in row.items() if k not in ('s', 'e', 'qqq') and v is not None and k != '현금 0%'}
    row['best'] = max(cand, key=cand.get) if cand else None
    WIN.append(row)
W2022 = next(r for r in WIN if r['s'] == D(2022, 3, 4))
print('창 표 완료', elapsed())

# ---------------------------------------------------------------- 적립 7년 (비용 반영 곡선 · 10단계 방식)
DCA = {}
for pn, i0 in (('2004-11~', I04), ('2011-09~', I11)):
    ds = DS[i0:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ws = [w for w in win_ends(ds, 7) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
    DCA[pn] = {}
    for nm in CFG:
        eq = RES[nm]['2004-11~']['eq1']
        sub = eq[i0 - I04:]
        DCA[pn][nm] = stats4(dca_roll(ds, sub, ws, me, cm))

# ---------------------------------------------------------------- 판정 ①~⑤ ⑦ → ⑥ 필요한 것만 부트스트랩
base = RES["D0'"]['2004-11~']
NB_ = {'SHY': ['IEF'], 'IEF': ['SHY', 'TLT'], 'TLT': ['IEF']}


def neighbors(nm):
    c = CFG[nm]
    if c['kind'] == 'D1':
        a = c['comps'][0][0]
        return [NMK[x] for x in NB_.get(a, [])] or None
    if c['kind'] == 'D2':
        return [NMK[a] for a, _ in c['comps'] if a != 'D0'] + (["D0'"] if any(a == 'D0' for a, _ in c['comps']) else [])
    if c['kind'] == 'D3':
        return [nm.replace(' + 200일선', '')]
    return None


p1 = lambda nm: RES[nm]['2004-11~']['m0']['calmar'] > base['m0']['calmar']
J = {}
for nm, c in CFG.items():
    if c['kind'] in ('기준', '참고'):
        continue
    r = RES[nm]['2004-11~']
    nb = neighbors(nm)
    j = {'p1': p1(nm), 'p2': r['m0']['mdd'] >= base['m0']['mdd'] * 1.2, 'p4': r['m1']['calmar'] > base['m1']['calmar'],
         'p5': DCA['2004-11~'][nm][1] >= DCA['2004-11~']["D0'"][1] - 0.02,
         'p7': W2022[nm] is not None and W2022[nm][0] >= W2022["D0'"][0] - 0.10}
    if nb is None:
        j['p3'], j['p3txt'] = True, '— (이웃 없음)'
    else:
        ok = sum(1 for x in nb if p1(x) or x == "D0'" and False)
        j['p3'], j['p3txt'] = ok * 2 >= len(nb), f"{ok}/{len(nb)}"
    j['need_boot'] = all(j[k] for k in ('p1', 'p2', 'p3', 'p4', 'p5', 'p7'))
    J[nm] = j

# ---------------------------------------------------------------- 부트스트랩 (2004-11~ 블록 · 같은 날 수익 · 1,000 경로)
NB = 5 if SAMPLE else N_BOOT
BOOTS = ["D0'"] + [nm for nm in J if J[nm]['need_boot']] + [B1, B2, B1 + ' + 200일선', B2 + ' + 200일선']
BOOTS = list(dict.fromkeys(BOOTS))
lo = I04 + 1
NDXc, HYa = R['QQQ'].close, R['QQQ'].hy
ASSETS = sorted({a for nm in BOOTS for a, _ in CFG[nm]['comps']} | {'D0'})
ret = {a: [IDX[a][k] / IDX[a][k - 1] - 1 for k in range(lo, N)] for a in ASSETS}
ra = [ADJ[k] / ADJ[k - 1] - 1 for k in range(lo, N)]
ri = [NDXc[k] / NDXc[k - 1] - 1 for k in range(lo, N)]
dh = [HYa[k] - HYa[k - 1] for k in range(lo, N)]
nret = len(ra)
rng = random.Random(SEED + 29)
BR = {nm: [] for nm in BOOTS}
t0 = time.time()
for pi_ in range(NB):
    js = [rng.randrange(0, nret - BLOCK + 1) for _ in range(YEARS + 1)]
    adj, close, hy = [1.0], [NDXc[I04]], [HYa[I04]]
    idx = {a: [1.0] for a in ASSETS}
    for jb in js:
        for k in range(jb, jb + BLOCK):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            for a in ASSETS:
                idx[a].append(idx[a][-1] * (1 + ret[a][k]))
    exp = path_sleeve_eq(adj, close, hy, CUR7)[1]
    sma = {a: rolling_mean(idx[a], 200) for a in ASSETS}
    for nm in BOOTS:
        eq = sim_def(0, len(adj) - 1, CFG[nm]['comps'], cost=False, filt=CFG[nm]['filt'], exp=exp, adj=adj, idx=idx, sma=sma)
        BR[nm].append(metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]]))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {}
for nm in BOOTS:
    cs = [m['calmar'] for m in BR[nm]]
    BS[nm] = {'cal': (q(cs, .1), q(cs, .5)), 'mdd': (q([m['mdd'] for m in BR[nm]], .1), q([m['mdd'] for m in BR[nm]], .5)),
              'lose': sum(1 for a, b in zip(BR[nm], BR["D0'"]) if a['calmar'] < b['calmar']) / NB}
for nm in J:
    J[nm]['p6'] = (BS[nm]['lose'] <= 0.30) if nm in BS else None
    fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4'), ('⑤', 'p5'), ('⑥', 'p6'), ('⑦', 'p7')) if J[nm][k] is False]
    if J[nm]['p6'] is None and not fails:
        fails = ['⑥ 미측정']
    J[nm]['fails'] = fails
    J[nm]['verdict'] = '후보' if not fails else '기각'
CANDS = [nm for nm in J if J[nm]['verdict'] == '후보']
print('부트스트랩 · 판정 완료', elapsed(), CANDS)

# ---------------------------------------------------------------- 세후 7년 (ISA = 원화 발행어음 고정 · 해외 = 격자 · 원화)
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
HELD = [EXP[0]] + EXP[:-1]


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def split_isa(contribs):
    isa, ovs, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = DS[t].year
        room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room
            used[y] = used.get(y, 0.0) + room
            cum += room
        if a - room > 0:
            ovs[t] = ovs.get(t, 0.0) + (a - room)
    return isa, ovs


def def_ret_usd(nm):
    """방어 중 일별 달러 수익(진입 때 무게 · 리밸런싱 없음 · 필터 반영) — 전 기간 곡선(비용 0)에서 꺼냄."""
    c = CFG[nm]
    eq = sim_def(I04, N - 1, c['comps'], cost=False, filt=c['filt'])
    return [0.0] * (I04 + 1) + [eq[k] / eq[k - 1] - 1 for k in range(1, len(eq))]


QK = [a * f if f else None for a, f in zip(ADJ, FX)]


def acct(i, k, cd, dret, taxed, taxable_frac):
    """한 계좌: 보유 = QQQ × 환율 · 방어 = dret(달러 수익) × 환율 변화. 해외: 매도(방어 진입 QQQM · 복귀 때 방어 ETF 몫) 실현이익 연 합산 − 250만 → 22% · 7년 말 청산. ISA: 끝에 순이익 − 비과세 → 9.9%."""
    V = Bc = 0.0
    prin = 0.0
    gains = {}
    for t in range(i + 1, k + 1):
        if HELD[t - 1] == 1:
            V *= QK[t] / QK[t - 1]
        else:
            V *= (1 + dret[t]) * FX[t] / FX[t - 1]
        if HELD[t] != HELD[t - 1]:
            g = V - Bc
            if HELD[t] == 0 or taxable_frac:
                f_ = 1.0 if HELD[t] == 0 else taxable_frac
                gains[DS[t].year] = gains.get(DS[t].year, 0.0) + g * f_
            Bc = V
        a = cd.get(t, 0.0)
        if a:
            V += a
            Bc += a
            prin += a
        if taxed and DS[t].month == 5 and t + 1 < N and DS[t + 1].month == 6:
            g_ = gains.pop(DS[t].year - 1, None)
            if g_ is not None and g_ > DEDUCT and V > 0:
                T = (g_ - DEDUCT) * TAX_RATE
                Bc *= max(0.0, 1 - T / V)
                V = max(0.0, V - T)
    if not taxed:
        return V - isa_tax(V - prin)
    gl = dict(gains)
    f_ = 1.0 if HELD[k] == 1 else taxable_frac
    gl[DS[k].year] = gl.get(DS[k].year, 0.0) + (V - Bc) * f_
    return V - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


TAXK = list(dict.fromkeys(["D0'", '현금 0%', B1, B2, B1 + ' + 200일선', B2 + ' + 200일선'] + CANDS))
DRET = {nm: def_ret_usd(nm) for nm in TAXK}
DRET_ISA = [0.0] + [KI[k] / KI[k - 1] * FX[k - 1] / FX[k] - 1 if FX[k] and FX[k - 1] else 0.0 for k in range(1, N)]
TFRAC = {nm: sum(w for a, w in CFG[nm]['comps'] if a not in ('D0', 'Z', 'KRW')) for nm in TAXK}
TAX = {}
for pn, i_lo in (('2004-11~', I04), ('2011-09~', I11)):
    me = [m for m in range(i_lo, N - 1) if DS[m].month != DS[m + 1].month]
    feb = [m for m in me if DS[m].month == 2]
    rows, j = [], i_lo
    for i in range(i_lo, N, 40 if SAMPLE else 1):
        target = add_years(DS[i], 7)
        while j < N and DS[j] < target:
            j += 1
        if j >= N:
            break
        k = j
        cd = {}
        for m in me[bisect_right(me, i):bisect_right(me, k)]:
            cd[m] = cd.get(m, 0.0) + MONTHLY
        for m in feb[bisect_right(feb, i):bisect_right(feb, k)]:
            cd[m] = cd.get(m, 0.0) + FEB
        isa_c, ov_c = split_isa(sorted(cd.items()))
        isa_v = acct(i, k, isa_c, DRET_ISA, False, 0.0)
        r_ = {}
        for nm in TAXK:
            r_[nm] = isa_v + (acct(i, k, ov_c, DRET[nm], True, TFRAC[nm]) if ov_c else 0.0)
        rows.append(r_)
    TAX[pn] = {'n': len(rows)}
    for nm in TAXK:
        xs = sorted(r_[nm] for r_ in rows)
        n = len(xs)
        TAX[pn][nm] = (xs[0], xs[round((n - 1) * .1)], xs[round((n - 1) * .5)], xs[round((n - 1) * .9)])
        TAX[pn][nm + '|lose'] = sum(1 for r_ in rows if r_[nm] < r_["D0'"]) / n
print('세후 완료', elapsed())

# ---------------------------------------------------------------- 늦은 복귀 5건
LATE = []
for t in (D(2003, 4, 3), D(2009, 6, 9), D(2019, 4, 1), D(2020, 5, 13), D(2025, 6, 3)):
    r = next(r for r in WIN if r['e'] == t)
    s, e = DS.index(r['s']), DS.index(r['e'])
    low = min(ADJ[s:e + 1])
    LATE.append({'e': t, 's': r['s'], 'x': ADJ[e] / low - 1, 'row': r})

# ---------------------------------------------------------------- 보고서
HL = {2008, 2011, 2018, 2020, 2022, 2025}
L = ['# 29단계. 방어 자산 — 룰이 방어(현금)일 때 무엇을 드나', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 신호 = 현행 룰(^NDX + HY, d=1) 그대로 · 보유 = QQQ · **룰 변경 없음 · 보고만**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 제가 정한 것', '',
     "1. **기준선 D0'** = 달러 발행어음 = DTB3 − 0.4%p(0 아래면 0), 환전 없음. **현금 0%** 참고행 = 32단계 곡선과 같음(아래 확인).",
     '2. **원화 발행어음** = 한국 CD91 금리(FRED IR3TCD01KRM156N 1991~2023-12 + 한국은행 ECOS 2024-01~2026-10, 월 값을 그달 모든 날에) 일 이자, 달러 기준 = 원화 지수 ÷ USD/KRW. 환율 자료가 2003-12~ 라 그 전 방어엔 못 씀. 환전 왕복 0.2% = 들어갈 때 0.1% · 나올 때 0.1%.',
     '3. **비용(왕복 0.1%)** = QQQ 매도 · 매수 한쪽 0.05% + 방어 자산 한쪽(ETF 0.05% · 원화 환전 0.1% · 달러 발행어음 0). 즉 QQQ ↔ ETF 전환 1번 = 0.1%, QQQ ↔ 달러 발행어음 = 0.05%(지금까지와 같음).',
     '4. **D2 50:50** = 방어 진입 때 반반으로 사서 방어 중 리밸런싱 없음(방어 기간이 짧아 단순화).',
     '5. **D3** = D1 최선 · D2 최선에 각각, 방어 중 그 자산(혼합이면 각 몫) 종가가 자기 200일선 아래면 그 몫을 달러 발행어음으로(전날 종가 판단 → 그날 종가 전환, 한쪽 0.05%). 발행어음 · 원화 몫엔 필터 없음.',
     '6. **판정 구간 = 공통 2004-11-19~**(GLD 상장 다음 날 · 모든 자산 있음). 2002-07~ 은 GLD 없는 자산만 참고, 2011~ 병기. 판정 자산 QQQ.',
     '7. **③ 고원의 이웃**: 범주 축이라 이웃을 이렇게 정함 — 채권은 듀레이션 순 SHY ↔ IEF ↔ TLT, 혼합은 구성 두 자산, D3 는 필터 없는 원래 것. GLD · 원화 발행어음은 이웃 없음(— = 통과, 24단계 틀과 같음).',
     '8. **⑤ 적립** = 비용 반영 곡선으로 10단계 방식. **⑥ 부트스트랩** = 채권 · 금 자료 때문에 2004-11~ 일별 수익(QQQ · ^NDX · HY · 각 방어 자산)을 같은 날짜끼리 252일 블록으로 다시 뽑음(1,000 경로 · seed 고정 · 22단계 C 와 다른 경로). ①②③④⑤⑦ 를 다 통과한 것 + D1 · D2 · D3 최선만 측정.',
     '9. **⑦** = 2022-03-04 → 2023-02-22 방어 창 수익이 기준선 대비 −10%p 이내.',
     "10. **세후** = 20단계 B 모형(ISA 4,000만/년 · 2억 먼저). **ISA 몫 방어 = 원화 발행어음 고정**(원화 평가, 환율 항 없음, 계좌 안 비과세 → 7년 말 9.9%), **해외 몫만 격자 자산**(원화 평가 = 달러 수익 × 환율). 방어 중 적립금은 그 방어 자산으로. 해외 양도세 = QQQM 매도(방어 진입) + 방어 ETF 매도(복귀 때, ETF 몫 비율만 — 발행어음 · 원화 몫의 이자 · 환차익은 과세 안 함) 연 합산 − 250만 → 22% → 다음 해 5월 말, 7년 말 청산. 거래 비용 0(20단계와 같음). 혼합 · 필터는 한 덩어리로 보고 방어 중 내부 매매 과세 없음(단순화).",
     '11. **늦은 복귀 5건** = 32단계 늦게 삼(2003 · 2009 · 2019 · 2020 · 2025): 복귀 비용 = 재매수가 / 방어 중 QQQ 저점 − 1, 방어 자산이 그 창에서 번 수익과 나란히.', '',
     '채택 기준(사전 등록): ① Calmar > 기준선 ② MDD ≤ 기준선 × 1.2 ③ 고원 ④ 비용 0.1% 에서 ① 유지 ⑤ 적립 7년 하위 10% ≥ 기준선 −0.02 ⑥ 부트스트랩 기준선보다 Calmar 낮은 경로 ≤ 30% ⑦ 2022-03-04 ~ 2023-02-22 방어 창 수익 ≥ 기준선 −10%p. 전부 → 후보.', '',
     f"확인: 현금 0% 곡선 = 기존 simulate(비용 0.1%) 곡선과 오차 0, D0' = simulate(현금 일수익 = 발행어음) 와 오차 0(1999-04~).", '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 5. 판정 (QQQ · 2004-11~)', '', "| 방어 자산 | ① Calmar(비용 0) vs D0' | ② MDD | ③ 고원 | ④ 0.1% Calmar | ⑤ 적립 하위 10% | ⑥ 부트 낮은 경로 | ⑦ 2022 창 | 판정 |", '|---|---|---|---|---|---|---|---|---|']
for nm, j in J.items():
    r = RES[nm]['2004-11~']
    w22 = W2022[nm]
    L.append(f"| {nm} | {r['m0']['calmar']:.3f} vs {base['m0']['calmar']:.3f} {OX(j['p1'])} | {pc(r['m0']['mdd'])} {OX(j['p2'])} | {j['p3txt'] if j['p3txt'].startswith('—') else OX(j['p3']) + ' (' + j['p3txt'] + ')'} | {r['m1']['calmar']:.3f} vs {base['m1']['calmar']:.3f} {OX(j['p4'])} | {DCA['2004-11~'][nm][1]:.3f} vs {DCA['2004-11~'][chr(68)+chr(48)+chr(39)][1]:.3f} {OX(j['p5'])} | {('미측정' if j['p6'] is None else f'{BS[nm][chr(108)+chr(111)+chr(115)+chr(101)]*100:.1f}% ' + OX(j['p6']))} | {fp(w22[0]) if w22 else '—'} vs {fp(W2022[chr(68)+chr(48)+chr(39)][0])} {OX(j['p7'])} | **{j['verdict']}**{(' — ' + ' '.join(j['fails'])) if j['fails'] else ''} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else ''), '', '## 1. 성적표 (QQQ)', '']
for pn in ('2004-11~', '2002-07~'):
    L += [f"### {pn}", '', '| 방어 자산 | CAGR / MDD / Calmar (비용 0) | 0.1% Calmar | 최장 침수 | 2011-09~ CAGR / MDD / Calmar |', '|---|---|---|---|---|']
    for nm in CFG:
        r = RES[nm].get(pn)
        if r is None:
            L.append(f"| {nm} | 상장 전 구간 포함 → 제외 | | | |")
            continue
        m0, m1, m11 = r['m0'], r['m1'], r['m11']
        L.append(f"| {nm} | {pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.3f}** | {m1['calmar']:.3f} | {m0['uw_years']:.1f}년 | {pc2(m11['cagr'])} / {pc(m11['mdd'])} / {m11['calmar']:.3f} |")
    L.append('')
L += [f"D1 최선 = **{B1}**, D2 최선 = **{B2}** (2004-11~ Calmar 비용 0).", '',
      '## 2. 방어 창별 (현행 룰 QQQ 방어 20건 · 창 수익 / 창 안 최대낙폭 · ★ = 2008 · 2011 · 2018 · 2020 · 2022 · 2025)', '',
      '| 방어(매도 체결 → 재매수 체결) | 그 사이 QQQ | ' + ' | '.join(COLS) + ' | 최선 |', '|---|---' + '|---' * len(COLS) + '|---|']
for r in WIN:
    star = '★ ' if (r['s'].year in HL or r['e'].year in HL) else ''
    cells = [('상장 전' if r[c] is None else f"{fp(r[c][0])} / {fp(r[c][1])}") for c in COLS]
    L.append(f"| {star}{r['s']} → {r['e']} | {fp(r['qqq'])} | " + ' | '.join(cells) + f" | {r['best'] or '—'} |")
L += ['', '## 3. 적립 7년 · 부트스트랩 · 세후 7년', '', '### 적립 7년 (비용 반영 · 최악 / 하위 10% / 중앙)', '', '| 방어 자산 | 2004-11~ | 2011-09~ |', '|---|---|---|']
for nm in CFG:
    L.append(f"| {nm} | " + ' | '.join(f"{DCA[pn][nm][0]:.3f} / **{DCA[pn][nm][1]:.3f}** / {DCA[pn][nm][2]:.3f}" for pn in DCA) + ' |')
L += ['', f"### 부트스트랩 ({NB}경로 · 2004-11~ 블록 · 27년)", '', "| 방어 자산 | Calmar 하위 10% / 중앙 | MDD 하위 10% / 중앙 | D0' 보다 Calmar 낮은 경로 |", '|---|---|---|---|']
for nm in BOOTS:
    b = BS[nm]
    L.append(f"| {nm} | {b['cal'][0]:.3f} / {b['cal'][1]:.3f} | {pc(b['mdd'][0])} / {pc(b['mdd'][1])} | {'—' if nm == chr(68)+chr(48)+chr(39) else f'**{b[chr(108)+chr(111)+chr(115)+chr(101)]*100:.1f}%**'} |")
L += ['', '### 세후 7년 (원화 · 억 · 최악 / 하위 10% / 중앙 / 상위 10% · ISA 몫 방어 = 원화 발행어음 고정)', '', "| 구간 | 해외 몫 방어 자산 | 값 | D0' 보다 못한 창 |", '|---|---|---|---|']
for pn, d_ in TAX.items():
    for nm in TAXK:
        L.append(f"| {pn} ({d_['n']}창) | {nm} | " + ' / '.join(f"{x/1e8:.2f}" for x in d_[nm]) + f" | {'—' if nm == chr(68)+chr(48)+chr(39) else f'{d_[nm + chr(124)+chr(108)+chr(111)+chr(115)+chr(101)]*100:.0f}%'} |")
L += ['', '## 4. 늦은 복귀 5건 — 방어 자산 수익이 복귀 비용을 얼마나 메웠나', '', '| 방어(매도 → 재매수) | 복귀 비용(재매수가 / 저점 − 1) | ' + ' | '.join(COLS) + ' |', '|---|---' + '|---' * len(COLS) + '|']
for x in LATE:
    L.append(f"| {x['s']} → {x['e']} | **{fp(x['x'])}** | " + ' | '.join(('상장 전' if x['row'][c] is None else fp(x['row'][c][0])) for c in COLS) + ' |')
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE29_sample.md' if SAMPLE else 'STAGE29_DEFENSE_ASSET.md'), L)
if not SAMPLE:
    json.dump({'judge': J, 'cands': CANDS, 'best_d1': B1, 'best_d2': B2, 'perf': {nm: {pn: (None if v is None else {k: v[k] for k in ('m0', 'm1', 'm11')}) for pn, v in RES[nm].items()} for nm in RES},
               'windows': WIN, 'dca': DCA, 'boot': BS, 'tax': TAX, 'late': LATE}, open(BASE / 'STAGE29_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
