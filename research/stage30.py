# -*- coding: utf-8 -*-
"""30단계. 보유 자산 로테이션 — 룰 보유 상태에서 QQQ 고정 대신 최근 L개월 수익 최고 자산(신호는 ^NDX + HY 그대로, 방어 = D0') -> STAGE30_HOLD_ROTATION.md · STAGE30_result.json
1축 U1 {QQQ, SPY} / U2 {QQQ, SPY, IWM, EFA} (L=12) · 2축 L ∈ {3, 6, 12}(+ 경계 한 칸) · 변형 S = MA 다리를 보유(선택) 자산의 자기 지수로(U1 만).
룰 변경 없음. 사용: py -3.11 -B stage30.py [--sample]"""
from s29_lib import *
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB

C04, C02 = D(2004, 11, 19), D(2002, 7, 31)
I04, I02, I11 = bisect_left(DS, C04), bisect_left(DS, C02), bisect_left(DS, W2011)
U1, U2 = ('QQQ', 'SPY'), ('QQQ', 'SPY', 'IWM', 'EFA')
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
MEND = {i for i in range(N - 1) if DS[i].month != DS[i + 1].month}
# 변형 S 용: ^GSPC MA 상태(QQQ 달력) · HY 상태(d=1)
SPX = R['QQQ'].spx
MA_SPX = ma_states_arr(SPX, 200, 15, 15)
from s33_lib import sig_real, sig_path
SIG = sig_real('QQQ')
MA_NDX, HY_D = SIG.ma_d, SIG.hy_d


def positions(i0, univ, L, S=False, exp=None, idx=None, mend=None, ma=None, hy=None, n=None):
    """보유 자산 계획: pos[k] = k 종가 정보로 정해 k+1 종가에 들고 있을 것('D0' 또는 자산). choice 는 월말 · 복귀 때 L×21 거래일 수익 최고."""
    exp = exp or EXP
    idx = idx or IDX
    mend = mend if mend is not None else MEND
    n = n or N
    lb = 21 * L
    best = lambda k: max(univ, key=lambda a: (idx[a][k] / idx[a][k - lb] - 1) if (k - lb >= 0 and idx[a][k - lb] and idx[a][k]) else -9)
    choice = best(i0)
    pos = []
    prev_def = None
    for k in range(i0, n):
        if S:
            if k in mend:
                choice = best(k)
            dfn = (ma['SPY' if choice == 'SPY' else 'QQQ'][k]) or hy[k]
            if prev_def and not dfn:
                choice = best(k)
                dfn = (ma['SPY' if choice == 'SPY' else 'QQQ'][k]) or hy[k]
        else:
            dfn = exp[k] == 0.0
            if (prev_def and not dfn) or (k in mend):
                choice = best(k)
        pos.append('D0' if dfn else choice)
        prev_def = dfn
    return pos


def sim_pos(i0, pos, cost=True, idx=None):
    """pos[j] (= i0+j 종가 정보) → 다음 날부터 보유. 전환 비용: ETF 한쪽 0.05% · 발행어음 0."""
    idx = idx or IDX
    E, held = 1.0, pos[0]
    eq, sw = [1.0], []
    for j in range(1, len(pos)):
        k = i0 + j
        E *= idx[held][k] / idx[held][k - 1]
        tgt = pos[j - 1]
        if tgt != held:
            if cost:
                E *= (1 - SIDE[held]) * (1 - SIDE[tgt])
            sw.append((k, held, tgt))
            held = tgt
        eq.append(E)
    return eq, sw


RES = {}


def run(name, univ, L, S=False):
    if name in RES:
        return RES[name]
    out = {'univ': univ, 'L': L, 'S': S}
    for pn, i0 in (('2004-11~', I04), ('2002-07~', I02)):
        if any(LIST[a] >= DS[max(0, i0 - 21 * L)] for a in univ):
            out[pn] = None
            continue
        pos = positions(i0, univ, L, S, ma={'QQQ': MA_NDX, 'SPY': MA_SPX}, hy=HY_D)
        e0, sw = sim_pos(i0, pos, False)
        e1, _ = sim_pos(i0, pos, True)
        ds = DS[i0:]
        j11 = I11 - i0
        yrs = (ds[-1] - ds[0]).days / 365.25
        hold = {}
        for p in pos:
            hold[p] = hold.get(p, 0) + 1
        rot = [x for x in sw if x[1] != 'D0' and x[2] != 'D0']
        out[pn] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'm11': strip(metrics(ds[j11:], [v / e0[j11] for v in e0[j11:]])),
                   'eq0': e0, 'eq1': e1, 'pos': pos, 'sw': sw, 'rot_per_y': len(rot) / yrs, 'sw_per_y': len(sw) / yrs, 'hold': {a: c / len(pos) for a, c in hold.items()}}
    RES[name] = out
    return out


BASE_NM = '기준선: 룰 QQQ 고정 + D0\''
RES[BASE_NM] = {}
for pn, i0 in (('2004-11~', I04), ('2002-07~', I02)):
    pos = ['D0' if EXP[k] == 0.0 else 'QQQ' for k in range(i0, N)]
    e0, sw = sim_pos(i0, pos, False)
    e1, _ = sim_pos(i0, pos, True)
    ds = DS[i0:]
    j11 = I11 - i0
    RES[BASE_NM][pn] = {'m0': strip(metrics(ds, e0)), 'm1': strip(metrics(ds, e1)), 'm11': strip(metrics(ds[j11:], [v / e0[j11] for v in e0[j11:]])),
                        'eq0': e0, 'eq1': e1, 'pos': pos, 'sw': sw, 'rot_per_y': 0.0, 'sw_per_y': len(sw) / ((ds[-1] - ds[0]).days / 365.25), 'hold': {}}
RES[BASE_NM]['univ'], RES[BASE_NM]['L'], RES[BASE_NM]['S'] = ('QQQ',), None, False
chk = max(abs(a / b - 1) for a, b in zip(RES[BASE_NM]['2004-11~']['eq0'], sim_def(I04, N - 1, [('D0', 1.0)], cost=False)))
cal_ = lambda nm: RES[nm]['2004-11~']['m0']['calmar']
nmU = lambda u, L, S=False: f"{'U1 {QQQ, SPY}' if u == U1 else 'U2 {QQQ, SPY, IWM, EFA}'} L={L}" + (' · 변형 S' if S else '')
for u in (U1, U2):
    run(nmU(u, 12), u, 12)
BU = U1 if cal_(nmU(U1, 12)) >= cal_(nmU(U2, 12)) else U2
LS = [3, 6, 12]
for L in LS:
    run(nmU(BU, L), BU, L)
bestL = max(LS, key=lambda L: cal_(nmU(BU, L)))
EXTN = ''
if bestL == 12:
    run(nmU(BU, 18), BU, 18)
    LS.append(18)
    EXTN = 'L=12 최선 → 18 확장'
elif bestL == 3:
    run(nmU(BU, 1), BU, 1)
    LS.insert(0, 1)
    EXTN = 'L=3 최선 → 1 확장'
bestL = max(LS, key=lambda L: cal_(nmU(BU, L)))
SH = shape([cal_(nmU(BU, L)) for L in LS])
run(nmU(U1, bestL, True), U1, bestL, True)
BEST = nmU(BU, bestL)
print('성적 완료', elapsed(), 'U*', BU, 'L*', bestL, SH, 'chk', chk)

# ---------------------------------------------------------------- 전환표 (최선 · 2004-11~)
SWT = []
rb = RES[BEST]['2004-11~']
for k, a, b in rb['sw']:
    if a == 'D0' or b == 'D0':
        continue
    rr = {}
    for m, h in ((1, 21), (3, 63), (12, 252)):
        if k + h < N:
            rr[m] = (IDX[b][k + h] / IDX[b][k] - 1) - (IDX[a][k + h] / IDX[a][k] - 1)
        else:
            rr[m] = None
    SWT.append({'date': DS[k], 'from': a, 'to': b, 'rel': rr})

# ---------------------------------------------------------------- 판정 준비: 적립 · 이웃
DCA = {}
for pn, i0 in (('2004-11~', I04), ('2011-09~', I11)):
    ds = DS[i0:]
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    ws = [w for w in win_ends(ds, 7) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
    DCA[pn] = {nm: stats4(dca_roll(ds, RES[nm]['2004-11~']['eq1'][i0 - I04:], ws, me, cm)) for nm in RES if RES[nm].get('2004-11~')}
base = RES[BASE_NM]['2004-11~']
p1 = lambda nm: RES[nm]['2004-11~'] is not None and cal_(nm) > base['m0']['calmar']


def neighbors(nm):
    r = RES[nm]
    if r['S']:
        return [nmU(U1, r['L'])]
    L = r['L']
    out = []
    if r['univ'] == U1:
        out.append(nmU(U2, L)) if nmU(U2, L) in RES else None
    else:
        out.append(nmU(U1, L)) if nmU(U1, L) in RES else None
    if r['univ'] == BU and L in LS:
        i = LS.index(L)
        out += [nmU(BU, LS[j]) for j in (i - 1, i + 1) if 0 <= j < len(LS)]
    return out


J = {}
for nm in RES:
    if nm == BASE_NM or RES[nm].get('2004-11~') is None:
        continue
    r = RES[nm]['2004-11~']
    nb = neighbors(nm)
    ok = sum(1 for x in nb if p1(x))
    j = {'p1': p1(nm), 'p2': r['m0']['mdd'] >= base['m0']['mdd'] * 1.2, 'p3': (ok * 2 >= len(nb)) if nb else True, 'p3txt': f"{ok}/{len(nb)}" if nb else '—',
         'p4': r['m1']['calmar'] > base['m1']['calmar'], 'p5': DCA['2004-11~'][nm][1] >= DCA['2004-11~'][BASE_NM][1] - 0.02, 'p7': r['rot_per_y'] <= 4.0}
    j['need_boot'] = all(j[k] for k in ('p1', 'p2', 'p3', 'p4', 'p5', 'p7'))
    J[nm] = j

# ---------------------------------------------------------------- 부트스트랩 (2004-11~ 블록 · 같은 날 수익)
NB = 5 if SAMPLE else N_BOOT
BOOTS = list(dict.fromkeys([BASE_NM, BEST, nmU(U1, bestL, True)] + [nm for nm in J if J[nm]['need_boot']]))
lo = I04 + 1
NDXc, HYa = R['QQQ'].close, R['QQQ'].hy
AS = ['QQQ', 'SPY', 'IWM', 'EFA', 'D0']
ret = {a: [IDX[a][k] / IDX[a][k - 1] - 1 for k in range(lo, N)] for a in AS}
ri = [NDXc[k] / NDXc[k - 1] - 1 for k in range(lo, N)]
rs = [SPX[k] / SPX[k - 1] - 1 for k in range(lo, N)]
dh = [HYa[k] - HYa[k - 1] for k in range(lo, N)]
nret = len(ri)
rng = random.Random(SEED + 30)
BMEND = set(month_ends(BDATES[:K1 + BLOCK]))
BR = {nm: [] for nm in BOOTS}
t0 = time.time()
for pi_ in range(NB):
    js = [rng.randrange(0, nret - BLOCK + 1) for _ in range(YEARS + 1)]
    close, spx, hy = [NDXc[I04]], [SPX[I04]], [HYa[I04]]
    idx = {a: [1.0] for a in AS}
    for jb in js:
        for k in range(jb, jb + BLOCK):
            close.append(close[-1] * (1 + ri[k]))
            spx.append(spx[-1] * (1 + rs[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            for a in AS:
                idx[a].append(idx[a][-1] * (1 + ret[a][k]))
    n = len(close)
    sp = sig_path(close, hy)
    exp = sp.R
    ma = {'QQQ': sp.ma_d, 'SPY': ma_states_arr(spx, 200, 15, 15)}
    for nm in BOOTS:
        if nm == BASE_NM:
            pos = ['D0' if exp[k] == 0.0 else 'QQQ' for k in range(n)]
        else:
            r = RES[nm]
            pos = positions(0, r['univ'], r['L'], r['S'], exp=exp, idx=idx, mend=BMEND, ma=ma, hy=sp.hy_d, n=n)
        eq, _ = sim_pos(0, pos, False, idx=idx)
        BR[nm].append(metrics(BDATES[K0:K1], [v / eq[K0] for v in eq[K0:K1]]))
    if pi_ == 4:
        print(f"  부트스트랩 5경로 {time.time()-t0:.1f}초 → 예상 {(time.time()-t0)/5*NB:.0f}초")
BS = {nm: {'cal': (q([m['calmar'] for m in BR[nm]], .1), q([m['calmar'] for m in BR[nm]], .5)), 'mdd': (q([m['mdd'] for m in BR[nm]], .1), q([m['mdd'] for m in BR[nm]], .5)),
           'lose': sum(1 for a, b in zip(BR[nm], BR[BASE_NM]) if a['calmar'] < b['calmar']) / NB} for nm in BOOTS}
for nm in J:
    J[nm]['p6'] = (BS[nm]['lose'] <= 0.30) if nm in BS else None
    fails = [lab for lab, k in (('①', 'p1'), ('②', 'p2'), ('③', 'p3'), ('④', 'p4'), ('⑤', 'p5'), ('⑥', 'p6'), ('⑦', 'p7')) if J[nm][k] is False]
    if J[nm]['p6'] is None and not fails:
        fails = ['⑥ 미측정']
    J[nm]['fails'], J[nm]['verdict'] = fails, ('후보' if not fails else '기각')
CANDS = [nm for nm in J if J[nm]['verdict'] == '후보']
print('부트스트랩 · 판정', elapsed(), CANDS)

# ---------------------------------------------------------------- 세후 7년 (해외 = 전환마다 22% · ISA = 같은 자산 × 환율, 계좌 안 전환 비과세 · 방어 = ISA 원화 발행어음 / 해외 달러 발행어음)
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)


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


KRW_IDX = {a: [(IDX[a][k] * FX[k]) if (IDX[a][k] and FX[k]) else None for k in range(N)] for a in AS}
KRW_IDX['KRWD'] = KI                                                # ISA 방어: 원화 발행어음(원화)


def acct(i, k, cd, heldpos, taxed):
    """heldpos[t] = t 종가 뒤 보유 자산. 해외: 자산 → 다른 것으로 바뀔 때 ETF 매도 실현이익 → 연 합산 − 250만 → 22% · 7년 말 청산(발행어음 이자 · 환차익 비과세). ISA: 방어는 원화 발행어음."""
    V = Bc = prin = 0.0
    gains = {}
    for t in range(i + 1, k + 1):
        a = heldpos[t - 1]
        key = a if (taxed or a != 'D0') else 'KRWD'
        V *= KRW_IDX[key][t] / KRW_IDX[key][t - 1]
        if heldpos[t] != a:
            if a != 'D0':
                gains[DS[t].year] = gains.get(DS[t].year, 0.0) + (V - Bc)
            Bc = V
        c = cd.get(t, 0.0)
        if c:
            V += c
            Bc += c
            prin += c
        if taxed and DS[t].month == 5 and t + 1 < N and DS[t + 1].month == 6:
            g_ = gains.pop(DS[t].year - 1, None)
            if g_ is not None and g_ > DEDUCT and V > 0:
                T = (g_ - DEDUCT) * TAX_RATE
                Bc *= max(0.0, 1 - T / V)
                V = max(0.0, V - T)
    if not taxed:
        return V - isa_tax(V - prin)
    gl = dict(gains)
    if heldpos[k] != 'D0':
        gl[DS[k].year] = gl.get(DS[k].year, 0.0) + (V - Bc)
    return V - sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())


TAXK = list(dict.fromkeys([BASE_NM, BEST, nmU(U1, bestL, True)] + CANDS))
HP = {}
for nm in TAXK:
    pos = RES[nm]['2004-11~']['pos']
    hp = ['D0'] * N
    for j in range(len(pos)):
        k = I04 + j
        if k + 1 < N:
            hp[k + 1] = pos[j]
    hp[I04] = pos[0]
    HP[nm] = hp
TAX = {}
for pn, i_lo in (('2004-11~', I04 + 1), ('2011-09~', I11)):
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
        rows.append({nm: acct(i, k, isa_c, HP[nm], False) + (acct(i, k, ov_c, HP[nm], True) if ov_c else 0.0) for nm in TAXK})
    TAX[pn] = {'n': len(rows)}
    for nm in TAXK:
        xs = sorted(r_[nm] for r_ in rows)
        n = len(xs)
        TAX[pn][nm] = (xs[0], xs[round((n - 1) * .1)], xs[round((n - 1) * .5)], xs[round((n - 1) * .9)])
        TAX[pn][nm + '|lose'] = sum(1 for r_ in rows if r_[nm] < r_[BASE_NM]) / n
print('세후 완료', elapsed())

# ---------------------------------------------------------------- 보고서
L = ['# 30단계. 보유 자산 로테이션 — 룰 "보유" 때 QQQ 대신 최근 L개월 수익 최고 자산', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 신호 = 현행 룰(^NDX + HY, d=1) 그대로(변형 S 제외) · 방어 = D0'(29단계 후보 없음) · **룰 변경 없음 · 보고만**" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 제가 정한 것', '',
     "1. **기준선** = 룰 QQQ 고정 + 방어 중 달러 발행어음(D0') — 29단계 후보가 없어 지시대로 D0'. 29단계 D0' 곡선과 오차 " + f"{chk:.1e}.",
     '2. **L개월 수익** = 최근 21 × L 거래일 수정종가 수익(월 말 · 복귀일 모두 같은 정의). **고르는 때** = 매월 마지막 거래일 종가 + 룰 복귀 신호일 종가 → 다음 거래일 종가에 그 자산으로(룰 체결과 같은 하루 지연). 방어 중엔 고르지만 들지 않음.',
     '3. **비용** = 자산 전환(QQQ ↔ SPY 등) 1번 = 왕복 0.1%(파는 쪽 0.05% + 사는 쪽 0.05%), 방어 진입 · 복귀는 ETF 한쪽 0.05%(발행어음 0) — 29단계와 같은 규칙.',
     '4. **구간** = 판정 공통 2004-11-19~ · 참고 2002-07-31~ · 2011-09~ 병기. 자산이 L개월 전에 없던 구간은 제외(IWM 2000-05 · EFA 2001-08 상장이라 2002-07~ 의 U2 L=12 는 가능).',
     '5. **⑦ 자산 전환 연 4회 이하** = 보유 자산끼리 바뀐 횟수(방어 진입 · 복귀 제외). 방어 진입 · 복귀 포함 횟수도 병기.',
     '6. **③ 이웃** = L 축 앞뒤(최선 집합에서) + 집합 축(U1 ↔ U2, 같은 L). 변형 S 는 같은 L 의 기본형.',
     '7. **변형 S** = MA 다리만 지금 고른 자산의 지수(QQQ → ^NDX, SPY → ^GSPC, 200일선 15일 연속), HY 다리 공용. **U1 에서만**(IWM · EFA 는 이 연구에 지수 신호가 없음 — ETF 가격 신호는 24-1a 에서 나쁨). 방어 중에도 월말 선택을 갱신하고, 복귀 판정은 그때 고른 자산의 MA 로.',
     '8. **부트스트랩** = 2004-11~ 일별 수익(QQQ · SPY · IWM · EFA · ^NDX · ^GSPC · HY · 발행어음)을 같은 날짜끼리 252일 블록으로(1,000 경로 · seed 고정). 월말 = 합성 달력 월말.',
     "9. **세후** = 20단계 B 모형. ISA = 같은 자산 × 환율(TIGER 나스닥100 133690 · TIGER 미국S&P500 360750 근사, IWM · EFA 도 × 환율로 근사), 계좌 안 전환 비과세, 방어는 원화 발행어음. 해외 = 자산 전환 · 방어 진입마다 그 ETF 매도 실현이익 → 연 합산 − 250만 → 22%, 방어는 달러 발행어음(이자 · 환차익 비과세). 거래 비용 0(20단계).", '',
     '채택 기준(사전 등록): ① Calmar > 기준선 ② MDD ≤ 기준선 × 1.2 ③ 고원 ④ 비용 0.1% 에서 ① 유지 ⑤ 적립 7년 하위 10% ≥ 기준선 −0.02 ⑥ 부트스트랩 기준선보다 Calmar 낮은 경로 ≤ 30% ⑦ 자산 전환 연 4회 이하. 전부 → 후보.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 4. 판정 (QQQ 기준선 · 2004-11~)', '', '| 구성 | ① Calmar(비용 0) | ② MDD | ③ 고원 | ④ 0.1% Calmar | ⑤ 적립 하위 10% | ⑥ 부트 낮은 경로 | ⑦ 자산 전환/년 | 판정 |', '|---|---|---|---|---|---|---|---|---|']
for nm, j in J.items():
    r = RES[nm]['2004-11~']
    L.append(f"| {nm} | {r['m0']['calmar']:.3f} vs {base['m0']['calmar']:.3f} {OX(j['p1'])} | {pc(r['m0']['mdd'])} {OX(j['p2'])} | {OX(j['p3'])} ({j['p3txt']}) | {r['m1']['calmar']:.3f} vs {base['m1']['calmar']:.3f} {OX(j['p4'])} | {DCA['2004-11~'][nm][1]:.3f} vs {DCA['2004-11~'][BASE_NM][1]:.3f} {OX(j['p5'])} | {('미측정' if j['p6'] is None else f'{BS[nm][chr(108)+chr(111)+chr(115)+chr(101)]*100:.1f}% ' + OX(j['p6']))} | {r['rot_per_y']:.1f} {OX(j['p7'])} | **{j['verdict']}**{(' — ' + ' '.join(j['fails'])) if j['fails'] else ''} |")
L += ['', f"**후보 {len(CANDS)}개**" + (': ' + ', '.join(CANDS) if CANDS else '') + f" · 1축 최선 집합 = **{'U1' if BU == U1 else 'U2'}** · 2축 L 모양 = **{SH}**({' → '.join(f'L={x} {cal_(nmU(BU, x)):.3f}' for x in LS)}){' · ' + EXTN if EXTN else ''}", '',
      '## 1. 성적표', '']
for pn in ('2004-11~', '2002-07~'):
    L += [f"### {pn}", '', '| 구성 | CAGR / MDD / Calmar (비용 0) | 0.1% Calmar | 최장 침수 | 2011-09~ Calmar | 자산 전환/년 (방어 포함 전체) | 보유 비율 |', '|---|---|---|---|---|---|---|']
    for nm in RES:
        r = RES[nm].get(pn)
        if r is None:
            L.append(f"| {nm} | 자산 상장 전 → 제외 | | | | | |")
            continue
        hold = ' · '.join(f"{a} {v*100:.0f}%" for a, v in sorted(r['hold'].items(), key=lambda x: -x[1])) if r['hold'] else 'QQQ · D0'
        L.append(f"| {nm} | {pc2(r['m0']['cagr'])} / {pc(r['m0']['mdd'])} / **{r['m0']['calmar']:.3f}** | {r['m1']['calmar']:.3f} | {r['m0']['uw_years']:.1f}년 | {r['m11']['calmar']:.3f} | {r['rot_per_y']:.1f} ({r['sw_per_y']:.1f}) | {hold} |")
    L.append('')
L += [f"## 2. 전환별 표 — {BEST} (2004-11~ · 상대 수익 = 새 자산 − 옛 자산)", '', '| 날짜(체결) | 전환 | 1개월 뒤 | 3개월 뒤 | 12개월 뒤 | 맞았나(12개월) |', '|---|---|---|---|---|---|']
for x in SWT:
    r12 = x['rel'][12]
    L.append(f"| {x['date']} | {x['from']} → {x['to']} | {fp(x['rel'][1])} | {fp(x['rel'][3])} | {fp(r12)} | {'—' if r12 is None else ('O' if r12 > 0 else 'X')} |")
good = [x for x in SWT if x['rel'][12] is not None]
L += ['', f"12개월 뒤 맞은 전환 {sum(1 for x in good if x['rel'][12] > 0)}/{len(good)} · 평균 상대 수익 1 / 3 / 12개월 " + ' / '.join(fp(sum(x['rel'][m] for x in SWT if x['rel'][m] is not None) / max(1, sum(1 for x in SWT if x['rel'][m] is not None))) for m in (1, 3, 12)), '',
      '## 3. 적립 7년 · 부트스트랩 · 세후 7년', '', '### 적립 7년 (비용 반영 · 최악 / 하위 10% / 중앙)', '', '| 구성 | 2004-11~ | 2011-09~ |', '|---|---|---|']
for nm in DCA['2004-11~']:
    L.append(f"| {nm} | " + ' | '.join(f"{DCA[pn][nm][0]:.3f} / **{DCA[pn][nm][1]:.3f}** / {DCA[pn][nm][2]:.3f}" for pn in DCA) + ' |')
L += ['', f"### 부트스트랩 ({NB}경로 · 2004-11~ 블록 · 27년)", '', '| 구성 | Calmar 하위 10% / 중앙 | MDD 하위 10% / 중앙 | 기준선보다 Calmar 낮은 경로 |', '|---|---|---|---|']
for nm in BOOTS:
    b = BS[nm]
    L.append(f"| {nm} | {b['cal'][0]:.3f} / {b['cal'][1]:.3f} | {pc(b['mdd'][0])} / {pc(b['mdd'][1])} | {'—' if nm == BASE_NM else f'**{b[chr(108)+chr(111)+chr(115)+chr(101)]*100:.1f}%**'} |")
L += ['', '### 세후 7년 (원화 · 억 · 최악 / 하위 10% / 중앙 / 상위 10%)', '', '| 구간 | 구성 | 값 | 기준선보다 못한 창 |', '|---|---|---|---|']
for pn, d_ in TAX.items():
    for nm in TAXK:
        L.append(f"| {pn} ({d_['n']}창) | {nm} | " + ' / '.join(f"{x/1e8:.2f}" for x in d_[nm]) + f" | {'—' if nm == BASE_NM else f'{d_[nm + chr(124)+chr(108)+chr(111)+chr(115)+chr(101)]*100:.0f}%'} |")
L += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE30_sample.md' if SAMPLE else 'STAGE30_HOLD_ROTATION.md'), L)
if not SAMPLE:
    json.dump({'judge': J, 'cands': CANDS, 'best': BEST, 'shape_L': SH, 'perf': {nm: {pn: (None if v is None else {k: v[k] for k in ('m0', 'm1', 'm11', 'rot_per_y', 'sw_per_y', 'hold')}) for pn, v in RES[nm].items() if pn in ('2004-11~', '2002-07~')} for nm in RES},
               'switches': SWT, 'dca': DCA, 'boot': BS, 'tax': TAX}, open(BASE / 'STAGE30_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
