# -*- coding: utf-8 -*-
"""37단계. 배수 × 지수 — 합성 1 · 2 · 3배 매달 넣기(룰 무관 · 안 팜) -> STAGE37_LEVERAGE_DCA.md · STAGE37_result.json
합성 L배 일수익 = L × 지수 일수익 − (L−1) × (DTB3 + 0.6%p)/252 − 보수(1배 0.2% · 2배 0.95% · 3배 0.95%)/252.
지수 ^NDX 1999-04~ · ^GSPC 1997-07~ · 적립 월 300만 + 2월 3,300만. 룰 변경 없음. 사용: py -3.11 -B s37_leverage_dca.py [--sample]"""
import math
from s24_lib import *
from bisect import bisect_left
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB

FEE = {1: 0.002, 2: 0.0095, 3: 0.0095}
LS = (1, 2, 3)
IXN = {'NDX': ('QQQ', '^NDX'), 'SPX': ('SPY', '^GSPC')}
REAL = {('NDX', 1): 'QQQ', ('NDX', 2): 'QLD', ('NDX', 3): 'TQQQ', ('SPX', 1): 'SPY', ('SPX', 2): 'SSO', ('SPX', 3): 'UPRO'}
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
eok = lambda v: f"{v/1e8:,.2f}억"
dd_, dv_ = fred_series('DTB3')
DTB = dict(zip(dd_, dv_))


GROSS = 0.002                                  # 주 계산: 지수 총수익 ≈ QQQ · SPY 수정종가 + 1배 보수 되돌림


def synth(dates, close, L, gross=0.0):
    rate = ffill_lookup(DTB, dates, 0.0)
    out = [1.0]
    for k in range(1, len(dates)):
        r = close[k] / close[k - 1] - 1 + gross / 252
        x = L * r - (L - 1) * (rate[k] + 0.6) / 100 / 252 - FEE[L] / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return out


# 자산 달력(QQQ · SPY) 위 지수 종가 = 22단계 C 와 같은 날짜
DAT = {}
for ix, (sym, idxsym) in IXN.items():
    r = R[sym]
    DAT[ix] = {'ds': r.ds, 'close': r.close, 'adj': r.adj, 'curves': {L: synth(r.ds, r.adj, L, GROSS) for L in LS}, 'pr': {L: synth(r.ds, r.close, L, 0.0) for L in LS}, 'rate': ffill_lookup(DTB, r.ds, 0.0)}

# ================================================================ 0-2 사전 확인: 합성 vs 실제 ETF
CHK = []
for (ix, L), etf in [(k, v) for k, v in REAL.items()] * 1:
  for ver in ('curves', 'pr'):
    d_, c_, a_ = fetch_yahoo(etf)
    ds = DAT[ix]['ds']
    cv = DAT[ix][ver][L]
    pos = {d: i for i, d in enumerate(ds)}
    common = [d for d in d_ if d in pos]
    am = dict(zip(d_, a_))
    yrs = sorted({d.year for d in common})
    rows = []
    for y in yrs:
        dy = [d for d in common if d.year == y]
        if len(dy) < 240:
            continue
        prev = [d for d in common if d.year == y - 1]
        if not prev:
            continue
        a0, a1 = prev[-1], dy[-1]
        rs = cv[pos[a1]] / cv[pos[a0]] - 1
        ra = am[a1] / am[a0] - 1
        rows.append((y, rs, ra, rs - ra))
    a0, a1 = common[0], common[-1]
    yrs_ = (a1 - a0).days / 365.25
    gs = (cv[pos[a1]] / cv[pos[a0]]) ** (1 / yrs_) - 1
    ga = (am[a1] / am[a0]) ** (1 / yrs_) - 1
    CHK.append({'ver': '총수익(주)' if ver == 'curves' else '가격지수(참고)', 'ix': ix, 'L': L, 'etf': etf, 'from': a0, 'n': len(rows), 'cagr_s': gs, 'cagr_a': ga, 'gap': gs - ga,
                'mean_abs': sum(abs(x[3]) for x in rows) / len(rows), 'max_abs': max(abs(x[3]) for x in rows), 'rows': rows, 'ok': abs(gs - ga) <= 0.01})
print('0-2 완료', elapsed(), [(c['ver'][:3], c['etf'], round(c['gap'] * 100, 2)) for c in CHK])

# ================================================================ 2-1 · 2-5 일시금 1억
LUMP = 1e8


def lump(ds, cv, i0):
    eq = [v / cv[i0] for v in cv[i0:]]
    m = strip(metrics(ds[i0:], eq))
    pk, d20, d50 = eq[0], 0, 0
    for x in eq:
        pk = max(pk, x)
        if x / pk - 1 < -0.2:
            d20 += 1
        if x / pk - 1 < -0.5:
            d50 += 1
    return {'m': m, 'end': LUMP * eq[-1], 'd20': d20, 'd50': d50}


LMP = {}
for ix, d in DAT.items():
    for pn, st in (('전 기간', d['ds'][0]), ('2009~', D(2009, 1, 2))):
        i0 = bisect_left(d['ds'], st)
        for L in LS:
            LMP[(ix, L, pn)] = lump(d['ds'], d['curves'][L], i0)
# 참고행: 현행 룰 1배(QQQ · SPY 수정종가 · HY d=1 · 비용 0.1% · 현금 0)


def hy1(vals, aux):
    st = default_hy(vals, aux)
    return [False] + st[:-1]


RULE = make_rule('현행 d=1', hy=hy1)
RULECV = {}
for ix, (sym, _) in IXN.items():
    exp, _ = exposure_real(sym, RULE)
    RULECV[ix] = simulate(R[sym].ds, R[sym].adj, exp, COST)[0]
    for pn, st in (('전 기간', R[sym].ds[0]), ('2009~', D(2009, 1, 2))):
        LMP[(ix, '룰', pn)] = lump(R[sym].ds, RULECV[ix], bisect_left(R[sym].ds, st))
print('2-1 완료', elapsed())

# ================================================================ 2-2 · 2-3 적립 롤링 7 · 15년
ROLL = {}
for ix, d in DAT.items():
    ds = d['ds']
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    for N_ in (7, 15):
        ws = [w for w in win_ends(ds, N_) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
        for key, cv in [(L, d['curves'][L]) for L in LS] + [('룰', RULECV[ix])]:
            x = dca_roll(ds, cv, ws, me, cm)
            k = min(range(len(x)), key=lambda i: x[i])
            ROLL[(ix, key, N_)] = {'n': len(x), 'st': stats4(x), 'p90': q(x, .9), 'worst_start': ds[ws[k][0]], 'below1': sum(1 for v in x if v < 1) / len(x), 'vals': x}
for ix in DAT:
    for N_ in (7, 15):
        base = ROLL[(ix, 1, N_)]['vals']
        for key in (2, 3, '룰'):
            ROLL[(ix, key, N_)]['lose1'] = sum(1 for a, b in zip(ROLL[(ix, key, N_)]['vals'], base) if a < b) / len(base)
print('2-2 · 2-3 완료', elapsed())

PRJ = {}
for ix, d in DAT.items():
    ds = d['ds']
    me = month_ends(ds)
    cm = contrib_map(ds, me)
    out = {}
    for N_ in (7, 15):
        ws = [w for w in win_ends(ds, N_) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
        for L in LS:
            x = dca_roll(ds, d['pr'][L], ws, me, cm)
            out[(L, N_)] = stats4(x)
    mdd = {L: lump(ds, d['pr'][L], 0)['m']['mdd'] for L in LS}
    d50 = {L: lump(ds, d['pr'][L], 0)['d50'] for L in LS}
    med7 = {L: out[(L, 7)][2] for L in LS}
    med15 = {L: out[(L, 15)][2] for L in LS}
    upto = max([L for L in LS if L == 1 or (med7[L] > med7[1] and med15[L] > med15[1])])
    PRJ[ix] = {'st': out, 'mdd': mdd, 'd50': d50, 'med7': max(LS, key=med7.get), 'med15': max(LS, key=med15.get), 'p10': max(LS, key=lambda L: out[(L, 7)][1]), 'mddbest': max(LS, key=mdd.get), 'upto': upto}

# ================================================================ 2-4 부트스트랩 (22단계 C 블록 · 같은 날 DTB3)
NB = 5 if SAMPLE else N_BOOT
BME_ = month_ends(BDATES[:K1 + 1])
END = {N_: next(k for k in range(K0, K1) if BDATES[k] >= add_years(BDATES[K0], N_)) for N_ in (7, 15)}
BOOT = {}
for ix, (sym, _) in IXN.items():
    d = DAT[ix]
    cl, rt = d['adj'], d['rate']
    ri = [cl[k] / cl[k - 1] - 1 + GROSS / 252 for k in range(1, len(cl))]
    rr = [rt[k] for k in range(1, len(rt))]
    res = {(L, N_): [] for L in LS for N_ in (7, 15)}
    for js in blocks()[sym][:NB]:
        r_, c_ = [], []
        for j in js:
            r_.extend(ri[j:j + BLOCK])
            c_.extend(rr[j:j + BLOCK])
        for L in LS:
            cv = [1.0]
            for x, rate in zip(r_, c_):
                cv.append(cv[-1] * max(0.0, 1 + L * x - (L - 1) * (rate + 0.6) / 100 / 252 - FEE[L] / 252))
            for N_ in (7, 15):
                kk = END[N_]
                cd = {m: MONTHLY + (FEB if BDATES[m].month == 2 else 0.0) for m in BME_ if K0 < m <= kk}
                pr = sum(cd.values())
                res[(L, N_)].append(sum(a * cv[kk] / cv[m] for m, a in cd.items()) / pr if cv[kk] > 0 else 0.0)
    for (L, N_), v in res.items():
        BOOT[(ix, L, N_)] = {'p10': q(v, .1), 'p50': q(v, .5), 'lose1': (sum(1 for a, b in zip(v, res[(1, N_)]) if a < b) / NB) if L != 1 else None}
print('2-4 완료', elapsed())

# ================================================================ 2-6 장기 복리: 실측 vs 산식
GROW = []
for ix, d in DAT.items():
    ds, cl = d['ds'], d['adj']
    rets = [cl[k] / cl[k - 1] - 1 + GROSS / 252 for k in range(1, len(cl))]
    mu = sum(rets) / len(rets) * 252
    var = sum((x - mu / 252) ** 2 for x in rets) / (len(rets) - 1) * 252
    rbar = sum(d['rate'][1:]) / (len(ds) - 1) / 100
    yrs = (ds[-1] - ds[0]).days / 365.25
    for L in LS:
        g_pred = L * mu - L * L * var / 2 - (L - 1) * (rbar + 0.006) - FEE[L]
        cv = d['curves'][L]
        g_real = math.log(cv[-1] / cv[0]) / yrs
        GROW.append({'ix': ix, 'L': L, 'mu': mu, 'sig': math.sqrt(var), 'rbar': rbar, 'pred': g_pred, 'real': g_real, 'pred_c': math.exp(g_pred) - 1, 'real_c': math.exp(g_real) - 1})

# ================================================================ 3. 판정
JUD = {}
for ix in DAT:
    med7 = {L: ROLL[(ix, L, 7)]['st'][2] for L in LS}
    med15 = {L: ROLL[(ix, L, 15)]['st'][2] for L in LS}
    p10 = {L: ROLL[(ix, L, 7)]['st'][1] for L in LS}
    mdd = {L: LMP[(ix, L, '전 기간')]['m']['mdd'] for L in LS}
    upto = max([L for L in LS if L == 1 or (med7[L] > med7[1] and med15[L] > med15[1])])
    JUD[ix] = {'med7': max(LS, key=med7.get), 'med15': max(LS, key=med15.get), 'p10': max(LS, key=p10.get), 'mdd': max(LS, key=mdd.get), 'upto': upto,
               'cost_mdd': mdd[upto], 'cost_d50': LMP[(ix, upto, '전 기간')]['d50']}

# ================================================================ 보고서
nmL = lambda L: '룰 1배(참고)' if L == '룰' else f"{L}배"
L_ = ['# 37단계. 배수 × 지수 — 합성 1 · 2 · 3배 매달 넣기 ("몇 배까지"를 닫는 측정)', '',
      f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 NDX {DAT['NDX']['ds'][-1]} · SPX {DAT['SPX']['ds'][-1]} · **룰 무관 · 안 팜 · 룰 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
      '## 정의 (지시문 0-1 ~ 0-4)', '',
      '- 0-1 합성 L배 일수익 = L × 지수 일수익 − (L−1) × (DTB3 + 0.6%p)/252 − 보수(1배 0.2% · 2배 0.95% · 3배 0.95%)/252.',
      '- 0-3 지수 ^NDX 1999-04-01~ · ^GSPC 1997-07-01~, 적립 월 300만(월말) + 2월 말 3,300만, 신호 없음 · 안 팜. 0-4 참고행 = 현행 룰 1배 적립(32 · 35단계와 같은 곡선).', '',
      '## 제가 정한 것', '',
      '1. **"지수 일수익" = 배당 포함 총수익으로 읽음(주 계산)**: 가격지수(배당 없음)로 하면 사전 확인 0-2 에서 실제 ETF 보다 연 −0.8(QQQ) ~ −6.9%p(UPRO) 낮아 1%p 기준을 6개 중 5개가 못 넘음 — 레버리지 ETF 도 보유 주식 배당을 받으므로 실제 수익은 총수익의 L배에 가까움. 그래서 **지수 총수익 ≈ QQQ · SPY 수정종가 일수익 + 1배 보수 0.2%/252 되돌림**으로 바꾸면 6개 모두 1%p 이내(+0.00 ~ +0.72%p). 판정은 이 판으로 하고, 지시문 글자 그대로의 **가격지수판은 참고 판정**으로 나란히 둠.',
      '2. **날짜** = 22단계 C 와 같은 QQQ · SPY 거래일 달력 위 지수 종가(전일 채움). DTB3 는 그날 값(전일 채움). 합성 지수는 0 아래로 못 감(하루 −100% 이하면 0).',
      '3. **사전 확인 0-2** = 실제 ETF 수정종가와 상장 다음 해부터 겹치는 **온전한 해** 연수익 비교 + 겹치는 전 기간 연복리 차이. 기준 "연 추적 오차 1%p 이내" 는 **겹치는 전 기간 연복리 차이**로 판정(해마다 차이는 병기).',
      '4. **적립 롤링** = 10단계 방식(매 거래일 시작 · N년 뒤 평가 · 금액 가중), 7 · 15년. 원금 아래 = 끝 자산 ÷ 원금 < 1.',
      '5. **부트스트랩** = 22단계 C 블록(같은 seed · 1999-04~ QQQ / 1997-07~ SPY 달력) 그대로, 지수 수익과 DTB3 를 같은 날짜로 뽑음. 경로 예열 1년 뒤 첫 7 · 15년 적립.',
      '6. **2-6 산식** g = L·μ − L²·σ²/2 − (L−1)·(평균 DTB3 + 0.6%p) − 보수, μ · σ² = 지수 일수익 평균 · 분산 × 252(전 기간). 실측 = ln(끝/처음) ÷ 년. 둘 다 연 로그 성장률(괄호 = 연복리 %).',
      '7. **판정 "_배까지"** = 7년 중앙 **그리고** 15년 중앙이 둘 다 1배보다 높은 가장 큰 배수. 대가 = 그 배수의 일시금 전 기간 MDD · 고점 −50% 아래 날수.', '',
      '## 결론', '', '(표를 보고 작성)', '',
      '## 3. 판정 — 네 칸에서 몇 배가 1위인가', '', '| 지수 | 7년 중앙 | 15년 중앙 | 7년 하위 10% | MDD(덜 빠짐) | 1배보다 중앙이 높은 최대 배수 |', '|---|---|---|---|---|---|']
for ix, j in JUD.items():
    L_.append(f"| {ix} | {j['med7']}배 | {j['med15']}배 | {j['p10']}배 | {j['mdd']}배 | **{j['upto']}배** (MDD {pc(j['cost_mdd'])} · −50% 아래 {j['cost_d50']}일) |")
L_ += ['', '참고 — 가격지수판(지시문 글자 그대로) 판정:', '', '| 지수 | 7년 중앙 | 15년 중앙 | 7년 하위 10% | MDD | 1배보다 중앙이 높은 최대 배수 | 배수별 7년 중앙 / 15년 중앙 |', '|---|---|---|---|---|---|---|']
for ix, p in PRJ.items():
    L_.append(f"| {ix} | {p['med7']}배 | {p['med15']}배 | {p['p10']}배 | {p['mddbest']}배 | {p['upto']}배 (MDD {pc(p['mdd'][p['upto']])} · −50% 아래 {p['d50'][p['upto']]}일) | " + ' · '.join(f"{L}배 {p['st'][(L, 7)][2]:.3f}/{p['st'][(L, 15)][2]:.3f}" for L in LS) + ' |')
L_ += ['', '## 0-2. 사전 확인 — 합성 vs 실제 ETF (수정종가)', '', '| 판 | 지수 · 배수 | 실제 ETF | 겹침 시작 | 겹치는 기간 연복리 합성 / 실제 / **차이** | 온전한 해 수 · 연 차이 평균 절댓값 · 최대 | 1%p 이내 |', '|---|---|---|---|---|---|---|']
for c in CHK:
    L_.append(f"| {c['ver']} | {c['ix']} {c['L']}배 | {c['etf']} | {c['from']} | {pc2(c['cagr_s'])} / {pc2(c['cagr_a'])} / **{c['gap']*100:+.2f}%p** | {c['n']}년 · {c['mean_abs']*100:.2f}%p · {c['max_abs']*100:.2f}%p | {'O' if c['ok'] else 'X'} |")
L_ += ['', '## 2-1 · 2-5. 일시금 1억 — 성적과 "견뎌야 하는 것"', '']
for pn in ('전 기간', '2009~'):
    L_ += [f"### {pn}", '', '| 지수 | 배수 | CAGR | MDD | 최장 침수 | 끝 자산 | 고점 −20% 아래 날수 | 고점 −50% 아래 날수 |', '|---|---|---|---|---|---|---|---|']
    for ix in DAT:
        for L in list(LS) + ['룰']:
            r = LMP[(ix, L, pn)]
            m = r['m']
            L_.append(f"| {ix} | {nmL(L)} | {pc2(m['cagr'])} | {pc(m['mdd'])} | {m['uw_years']:.1f}년{'(진행)' if m['uw_ongoing'] else ''} | {eok(r['end'])} | {r['d20']} | {r['d50']} |")
    L_.append('')
L_ += ['## 2-2 · 2-3. 적립 롤링 (끝 자산 ÷ 원금)', '', '| 지수 | 기간 | 배수 | 창 수 | 최악(시작일) | 하위 10% | 중앙 | 상위 10% | 원금 아래로 끝난 창 | 1배보다 못한 창 |', '|---|---|---|---|---|---|---|---|---|---|']
for ix in DAT:
    for N_ in (7, 15):
        for L in list(LS) + ['룰']:
            r = ROLL[(ix, L, N_)]
            st = r['st']
            L_.append(f"| {ix} | {N_}년 | {nmL(L)} | {r['n']} | **{st[0]:.3f}** ({r['worst_start']}) | {st[1]:.3f} | **{st[2]:.3f}** | {r['p90']:.3f} | {r['below1']*100:.1f}% | {('—' if L == 1 else f'{r[chr(108)+chr(111)+chr(115)+chr(101)+chr(49)]*100:.0f}%')} |")
L_ += ['', f"## 2-4. 부트스트랩 (22단계 C · {NB}경로 · 끝 자산 ÷ 원금)", '', '| 지수 | 배수 | 7년 하위 10% / 중앙 | 7년 1배보다 낮은 경로 | 15년 하위 10% / 중앙 | 15년 1배보다 낮은 경로 |', '|---|---|---|---|---|---|']
for ix in DAT:
    for L in LS:
        b7, b15 = BOOT[(ix, L, 7)], BOOT[(ix, L, 15)]
        L_.append(f"| {ix} | {L}배 | {b7['p10']:.3f} / {b7['p50']:.3f} | {fp(b7['lose1']) if L != 1 else '—'} | {b15['p10']:.3f} / {b15['p50']:.3f} | {fp(b15['lose1']) if L != 1 else '—'} |")
L_ += ['', '## 2-6. 장기 복리 성장률 — 실측 vs 산식', '', '| 지수 | 배수 | μ(연) · σ(연) · 평균 DTB3 | 산식 g = Lμ − L²σ²/2 − 차입 − 보수 | 실측 ln(끝/처음)/년 | 차이 |', '|---|---|---|---|---|---|']
for g in GROW:
    L_.append(f"| {g['ix']} | {g['L']}배 | {g['mu']*100:.1f}% · {g['sig']*100:.1f}% · {g['rbar']*100:.2f}% | {g['pred']*100:+.2f}% ({pc2(g['pred_c'])}) | {g['real']*100:+.2f}% ({pc2(g['real_c'])}) | {(g['real']-g['pred'])*100:+.2f}%p |")
L_ += ['', f"실행 {elapsed()}", '']
write_md(BASE / ('STAGE37_sample.md' if SAMPLE else 'STAGE37_LEVERAGE_DCA.md'), L_)
if not SAMPLE:
    json.dump({'judge': JUD, 'check': [{k: v for k, v in c.items()} for c in CHK], 'lump': {f"{a}|{b}|{c}": v for (a, b, c), v in LMP.items()},
               'roll': {f"{a}|{b}|{c}": {k: v for k, v in r.items() if k != 'vals'} for (a, b, c), r in ROLL.items()}, 'boot': {f"{a}|{b}|{c}": v for (a, b, c), v in BOOT.items()}, 'growth': GROW},
              open(BASE / 'STAGE37_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()}")
