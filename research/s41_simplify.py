# -*- coding: utf-8 -*-
"""41단계. 빼서 일반화 — 룰 단순화 사다리 S0(숫자 7) → S7(0) · 측정만 -> STAGE41_SIMPLIFY.md · STAGE41_result.json
판정 A 처음 보는 데이터(^IXIC 1971-02~1998 · ^GSPC 1950~1996, S5 · S6 · S7) · B 숫자 k배 흔들기 · C 워크포워드 8/2년 · D 40단계 목표(35억 · 대출 6억).
사용: py -3.11 -B s41_simplify.py [--sample] [--workers N]"""
import sys
import itertools
import json as _json
from multiprocessing import Pool
from s40_home_goal import *
from s24_lib import rmin, _read_csv
from s34_lib import win_metrics

RULES = ['S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7']
DEF = {'S0': dict(S=15, B=15, win=126, margin=1.0, lag=20, ne=5, nx=20), 'S1': dict(S=15, B=15, win=126, margin=1.0, ne=5, nx=20),
       'S2': dict(S=15, B=15, win=126, margin=1.0, nx=20), 'S3': dict(S=15, B=15, win=126, margin=1.0), 'S4': dict(N=15, win=126, margin=1.0),
       'S5': dict(P=200, N=15), 'S6': dict(M=10), 'S7': {}}
NNUM = {r: len(p) for r, p in DEF.items()}
DESC = {'S0': '현행 7개', 'S1': 'HY "20일 전보다 높음" 제거', 'S2': '+ HY "5일 연속" 제거', 'S3': '+ HY 해제 20일 제거(복귀 = MA 15일 · HY 경보 중 대기)',
        'S4': 'MA 매도 · 복귀 15일 하나로 공유', 'S5': 'MA 만(200일 · 15일)', 'S6': '월말 10개월선', 'S7': '무지성 보유'}
KS = [0.5, 0.7, 1.0, 1.3, 1.5]
SS_D = [1.0, 1.2, 1.4]
MINE = 17e8 * 1.05 ** 7
NEED35 = 35e8 - MINE + COSTH - A0


def scale_p(p, k):
    return {key: (round(v * k, 4) if key == 'margin' else max(2, int(round(v * k)))) for key, v in p.items()}


def monthly_state(close, me, M):
    """월말 종가 < 월말 종가 M개월 평균이면 방어 — 그 월말부터 다음 월말 전날까지 유지."""
    mv = [close[i] for i in me]
    sma = rolling_mean(mv, M)
    st = [False] * len(close)
    for j, i in enumerate(me):
        d = sma[j] is not None and mv[j] < sma[j]
        end = me[j + 1] if j + 1 < len(me) else len(close)
        for t in range(i, end):
            st[t] = d
    return st


def hy_state(hv_, p, rule):
    tr = rmin(hv_, p['win'])
    if rule == 'S0':
        lag = p['lag']
        cond = [False if (tr[i] is None or i < lag) else ((v - tr[i]) >= p['margin'] and v > hv_[i - lag]) for i, v in enumerate(hv_)]
    else:
        cond = [False if tr[i] is None else (v - tr[i]) >= p['margin'] for i, v in enumerate(hv_)]
    st = confirm_asym(cond, p.get('ne', 1), p.get('nx', 1))
    return [False] * HYLAG + st[:-HYLAG]


def rule_parts(rule, p, close, hv_, me):
    """-> (지수 달력 방어 상태 또는 None, HY 달력 방어 상태 또는 None)"""
    if rule in ('S0', 'S1', 'S2', 'S3'):
        return ma_states_arr(close, 200, p['S'], p['B']), hy_state(hv_, p, rule)
    if rule == 'S4':
        return ma_states_arr(close, 200, p['N'], p['N']), hy_state(hv_, p, rule)
    if rule == 'S5':
        return ma_states_arr(close, p['P'], p['N'], p['N']), None
    if rule == 'S6':
        return monthly_state(close, me, p['M']), None
    return None, None


def combine(ma, hy, ii, hi, n):
    out = []
    for t in range(n):
        a = ma is not None and ii[t] >= 0 and ma[ii[t]]
        b = hy is not None and hi[t] >= 0 and hy[hi[t]]
        out.append(0.0 if (a or b) else 1.0)
    return out


def mends(ds):
    return [i for i in range(len(ds) - 1) if ds[i].month != ds[i + 1].month]


# ================================================================ 실제 자료 (QQQ 1999-04~ · 신호 ^NDX · HY)
CQ_ = cal('QQQ')
IDX_D = R['QQQ'].idx_d
IDX_ME = mends(IDX_D)


def exp_real(rule, p):
    ma, hy = rule_parts(rule, p, CQ_.idx_c, hv, IDX_ME)
    return combine(ma, hy, CQ_.ii, CQ_.hi, N)


def qqq_eq(exp, cash=True):
    return simulate(DS, ADJ, exp, COST, CASH_D if cash else None)


def calmar(m):
    return m['cagr'] / abs(m['mdd']) if m['mdd'] else float('inf')


# ================================================================ 부트스트랩 (40단계 계산기 · M1 · 35억)
def path_hs(rule, p, close, hy, me):
    if rule == 'S7':
        return [1.0] * len(close)
    ma, h = rule_parts(rule, p, close, hy, me)
    n = len(close)
    ex = [0.0 if ((ma is not None and ma[t]) or (h is not None and h[t])) else 1.0 for t in range(n)]
    return [ex[0]] + ex[:-1]


L24B = BM[59] + 1                                          # 2032-01 첫날 = 마지막 24개월 시작


def boot_one(pid):
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    n = len(adj)
    me = mends(BDATES[:n])
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    e33 = EVB[2033]
    sc = {s: sched_for(s, BM, K0) for s in SS_D}
    out = {'B': {}, 'D': {}}
    for rule in RULES[:-1]:
        for k in KS:
            hs = path_hs(rule, scale_p(DEF[rule], k), close, hy, me)
            r = run(c1, c1, ci, hs, YRB, MAYB, sc[1.0], 0.0, K0, e33, evals=[e33])
            out['B'][f"{rule}|{k}"] = r['ev'][e33][0]
    for rule in RULES:
        p = DEF[rule]
        hs = path_hs(rule, p, close, hy, me)
        gm = 'bh' if rule == 'S7' else None
        trades = sum(1 for t in range(K0 + 1, e33 + 1) if hs[t] != hs[t - 1]) if rule != 'S7' else 0
        ts = SHB if rule == 'S7' else next((t for t in range(SHB, e33 + 1) if hs[t - 1] == 1), None)
        if ts is not None:
            cl2 = close[:ts] + [x * (1 - SHOCK) for x in close[ts:]]
            ad2 = adj[:ts] + [x * (1 - SHOCK) for x in adj[ts:]]
            s1 = synth(ad2, rt, 1)
            hs2 = path_hs(rule, p, cl2, hy, me)
        for s in SS_D:
            r = run(c1, c1, ci, hs, YRB, MAYB, sc[s], 0.0, K0, e33, gmode=gm, evals=[e33], dd_end=e33, l24=L24B)
            v = r['ev'][e33][0]
            vs = run(s1, s1, ci, hs2, YRB, MAYB, sc[s], 0.0, K0, e33, gmode=gm, evals=[e33])['ev'][e33][0] if ts is not None else v
            out['D'][f"{rule}|{s}"] = (v, r['mdd'], r['m24'], vs, trades)
    return pid, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 시험 1: S0 = 현행(Cal.exp) · 35단계 1999 일시금
    e0 = exp_real('S0', DEF['S0'])
    TEST.append({'what': 'S0 신호 = 현행 룰(34단계 Cal.exp CUR7) 날마다 같음', 'got': sum(1 for a, b in zip(e0, CQ_.exp(CUR7)) if a != b), 'exp': 0})
    m0 = metrics(DS, qqq_eq(e0, cash=False)[0])
    TEST.append({'what': 'S0 1999-04 일시금(현금 이자 0) CAGR = 35단계 0-7 13.37%', 'got': round(m0['cagr'] * 100, 2), 'exp': 13.37})
    TEST.append({'what': 'S0 1999-04 일시금 MDD = −18.4%', 'got': round(m0['mdd'] * 100, 1), 'exp': -18.4})
    # ---------------------------------------------------------------- 부트스트랩 (B 성공 % · D)
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot_one, range(NB), chunksize=8))
    else:
        BR = dict(boot_one(i) for i in range(NB))
    print('부트스트랩', NB, elapsed())
    # ---------------------------------------------------------------- B: QQQ 1999~ 숫자 k배
    BT = {}
    for rule in RULES[:-1]:
        rows = []
        for k in KS:
            ex = exp_real(rule, scale_p(DEF[rule], k))
            m = metrics(DS, qqq_eq(ex)[0])
            sv = [BR[i]['B'][f"{rule}|{k}"] for i in range(NB)]
            rows.append({'k': k, 'p': scale_p(DEF[rule], k), 'calmar': calmar(m), 'mdd': m['mdd'], 'cagr': m['cagr'], 'succ': sum(1 for x in sv if x >= NEED35) / NB})
        BT[rule] = rows
    mb = metrics(DS, [a / ADJ[0] for a in ADJ])
    BT['S7'] = [{'k': 1.0, 'p': {}, 'calmar': calmar(mb), 'mdd': mb['mdd'], 'cagr': mb['cagr'], 'succ': None}]
    print('B', elapsed())
    # ---------------------------------------------------------------- C: 워크포워드 8 / 2년 (S0~S5 · 숫자마다 ×0.7 · 1 · 1.3)
    WIN = []
    for y in range(1999, 2027, 2):
        a = D(y, 4, 1) if y == 1999 else D(y, 1, 1)
        b, c = D(y + 8, 1, 1), D(y + 10, 1, 1)
        if b > DS[-1]:
            break
        WIN.append((a, b, min(c, DS[-1] + dt.timedelta(days=1))))
    CT = {}
    for rule in (['S4', 'S5'] if SAMPLE else RULES[:6]):
        keys = list(DEF[rule])
        grid = list(itertools.product((1.0, 0.7, 1.3), repeat=len(keys)))
        eqs = []
        for g in grid:
            p = {kk: (round(DEF[rule][kk] * f, 4) if kk == 'margin' else max(2, int(round(DEF[rule][kk] * f)))) for kk, f in zip(keys, g)}
            eqs.append((p, qqq_eq(exp_real(rule, p))[0]))
        rows = []
        for a, b, c in WIN:
            best, bc = None, -1e9
            for p, eq in eqs:
                cm = win_metrics(DS, eq, a, b)[0]['calmar_f']
                if cm > bc + 1e-12:
                    best, bc = (p, eq), cm
            tc = win_metrics(DS, best[1], b, c)[0]['calmar_f']
            dc = win_metrics(DS, eqs[0][1], b, c)[0]['calmar_f']
            rows.append({'train': f"{a}~{b}", 'test': f"{b}~{c}", 'p': best[0], 'train_c': bc, 'test_c': tc, 'default_test_c': dc})
        CT[rule] = {'n_grid': len(grid), 'rows': rows, 'test_mean': sum(r['test_c'] for r in rows) / len(rows), 'test_min': min(r['test_c'] for r in rows),
                    'drop': sum(r['train_c'] - r['test_c'] for r in rows) / len(rows), 'default_mean': sum(r['default_test_c'] for r in rows) / len(rows)}
        print('C', rule, len(grid), elapsed())
    # ---------------------------------------------------------------- A: 처음 보는 데이터 (지수 가격 · 0.1% · 현금 = 3개월 국채 − 0.4%p)
    dd3, dv3 = fred_series('DTB3')
    tm_d, tm_v = fred_series('TB3MS')
    rate_map = dict(zip(tm_d, tm_v))
    rate_map.update(dict(zip(dd3, dv3)))
    AT = {}
    for ix, (fname, lo, hi_) in {'^IXIC': ('_IXIC.csv', (D(1971, 2, 5), D(1998, 12, 31)), (D(1999, 1, 1), DS[-1])),
                                 '^GSPC': ('_GSPC_1950.csv', (D(1950, 1, 3), D(1996, 12, 31)), (D(1999, 1, 1), DS[-1]))}.items():
        _, rows_ = _read_csv(DATA / fname)
        ds_ = [D.fromisoformat(r[0]) for r in rows_]
        cl_ = [float(r[1]) for r in rows_]
        rate_ = ffill_lookup(rate_map, ds_, 0.0)
        cd_ = [max(0.0, x - 0.4) / 100 / 252 for x in rate_]
        me_ = mends(ds_)
        idn = list(range(len(ds_)))
        for rule in ('S5', 'S6', 'S7'):
            ma, _ = rule_parts(rule, DEF[rule], cl_, None, me_)
            ex = combine(ma, None, idn, [-1] * len(ds_), len(ds_)) if rule != 'S7' else [1.0] * len(ds_)
            eq, tr = simulate(ds_, cl_, ex, COST, cd_)
            for pn, (a, b) in (('안 본 구간', lo), ('1999~', hi_)):
                i0 = bisect_left(ds_, a)
                i1 = bisect_right(ds_, b) - 1
                m = metrics(ds_[i0:i1 + 1], [v / eq[i0] for v in eq[i0:i1 + 1]])
                sells = [(d, px) for d, f_, t_, px in tr if t_ == 0 and a <= d <= b]
                buys = [(d, px) for d, f_, t_, px in tr if t_ == 1]
                fs = 0
                for d, px in sells:
                    nb_ = next((q_ for dd_b, q_ in buys if dd_b > d), None)
                    if nb_ is not None and nb_ / px - 1 >= 0.03:
                        fs += 1
                AT[(ix, rule, pn)] = {'from': str(ds_[i0]), 'to': str(ds_[i1]), 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': calmar(m), 'uw': m['uw_years'],
                                      'sells': len(sells), 'yrs': (ds_[i1] - ds_[i0]).days / 365.25, 'false': fs / len(sells) if sells else None}
                if rule == 'S7':
                    TEST.append({'what': f"S7 {ix} {pn} = 지수 매수후보유 CAGR", 'got': round(m['cagr'] * 100, 4), 'exp': round(((cl_[i1] / cl_[i0]) ** (1 / ((ds_[i1] - ds_[i0]).days / 365.25)) - 1) * 100, 4)})
    print('A', elapsed())
    # ---------------------------------------------------------------- D 집계
    DT = {}
    for rule in RULES:
        for s in SS_D:
            xs = [BR[i]['D'][f"{rule}|{s}"] for i in range(NB)]
            v = [x[0] for x in xs]
            pr = LUMP0 + sum(contrib_amounts(s, range(84)))
            DT[(rule, s)] = {'succ': sum(1 for x in v if x >= NEED35) / NB, 'p10': q(v, .1), 'below': sum(1 for x in v if x < pr) / NB, 'mdd50': q([x[1] for x in xs], .5),
                             'l24': sum(1 for x in xs if x[2] < -0.30) / NB, 'shock': sum(1 for x in xs if x[3] >= NEED35) / NB, 'tpy': sum(x[4] for x in xs) / NB / 7}
    if not SAMPLE:
        j40 = _json.load(open(BASE / 'STAGE40_ADD_result.json', encoding='utf-8'))['table']
        for s in SS_D:
            TEST.append({'what': f"S0 판정 D 성공 s={s:g} = 40단계 추가 표 35억 M1", 'got': DT[('S0', s)]['succ'], 'exp': j40[f"35억|M1|{s}"]['succ']})
            TEST.append({'what': f"S0 판정 D 충격 성공 s={s:g} = 40단계 추가 표", 'got': DT[('S0', s)]['shock'], 'exp': j40[f"35억|M1|{s}"]['sh']})
            TEST.append({'what': f"S0 판정 D 낙폭 중앙 s={s:g} = 40단계", 'got': DT[('S0', s)]['mdd50'], 'exp': j40[f"35억|M1|{s}"]['mdd50']})
        raw = _json.load(open(BASE / 'STAGE40_raw.json', encoding='utf-8'))['boot']
        for s in SS_D:
            TEST.append({'what': f"S7 판정 D 성공 s={s:g} = 40단계 M4(1배 무지성) 35억", 'got': DT[('S7', s)]['succ'], 'exp': sum(1 for b in raw if b['main'][f"M4|{s}"]['v'][0] >= NEED35) / len(raw)})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= 1e-9 + (0.005 if isinstance(t['exp'], float) and abs(t['exp']) > 1 else 0)
    # ---------------------------------------------------------------- 결론
    k1 = lambda r: next(x for x in BT[r] if x['k'] == 1.0)
    flat = {r: (max(x['calmar'] for x in BT[r]) - min(x['calmar'] for x in BT[r])) / k1(r)['calmar'] for r in RULES[:-1]}
    flat_s = {r: (max(x['succ'] for x in BT[r]) - min(x['succ'] for x in BT[r])) for r in RULES[:-1]}
    ratio = {(ix, r): AT[(ix, r, '안 본 구간')]['calmar'] / AT[(ix, r, '1999~')]['calmar'] for ix in ('^IXIC', '^GSPC') for r in ('S5', 'S6', 'S7')}
    ok_rules = [r for r in RULES[1:] if all(DT[(r, s)]['succ'] >= DT[('S0', s)]['succ'] - 0.03 - 1e-12 and DT[(r, s)]['below'] <= DT[('S0', s)]['below'] + 0.03 + 1e-12 for s in SS_D)]
    pick = min(ok_rules, key=lambda r: NNUM[r]) if ok_rules else None
    cmp_r = pick or 'S5'
    dsu = [DT[(cmp_r, s)]['succ'] - DT[('S0', s)]['succ'] for s in SS_D]
    dbe = [DT[(cmp_r, s)]['below'] - DT[('S0', s)]['below'] for s in SS_D]
    f2 = lambda v: f"{v:.2f}"
    pp_ = lambda v: f"{v*100:+.0f}%p"
    c_drop = {r: CT[r]['drop'] for r in CT}
    LINE = [f"숫자를 뺄수록 백테스트 Calmar는 S0 {f2(k1('S0')['calmar'])} → S5 {f2(k1('S5')['calmar'])} → S6 {f2(k1('S6')['calmar'])}로 "
            f"{'내려가지만' if k1('S0')['calmar'] > k1('S6')['calmar'] else '움직이고'}, 과적합 크기(판정 C 하락폭)는 S0 {f2(c_drop.get('S0', float('nan')))} → S5 {f2(c_drop.get('S5', float('nan')))}, "
            f"흔들림 폭(판정 B · Calmar 폭 ÷ k=1)은 S0 {f2(flat['S0'])} → S5 {f2(flat['S5'])} → S6 {f2(flat['S6'])}.",
            f"처음 보는 데이터에서 S5 · S6의 Calmar 비율은 ^IXIC {f2(ratio[('^IXIC', 'S5')])} · {f2(ratio[('^IXIC', 'S6')])} / ^GSPC {f2(ratio[('^GSPC', 'S5')])} · {f2(ratio[('^GSPC', 'S6')])}(무지성 S7 은 {f2(ratio[('^IXIC', 'S7')])} · {f2(ratio[('^GSPC', 'S7')])}).",
            f"우리 목표(성공 % · 원금 아래 %)에서 S0 대비 {cmp_r}는 성공 " + ' / '.join(pp_(x) for x in dsu) + ' · 원금 아래 ' + ' / '.join(pp_(x) for x in dbe) + '(적립 1.0 / 1.2 / 1.4배).',
            f"채택 권고: 성공 %가 S0 −3%p 이내이고 원금 아래 %가 S0 +3%p 이내인 것 중 숫자가 가장 적은 룰 = " + (f"{pick}({NNUM[pick]}개 · {DESC[pick]})." if pick else 'S0 유지(해당 없음).')]
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    pp0 = lambda v: '—' if v is None else f"{v*100:.0f}%"
    L = ['# 41단계. 빼서 일반화 — 룰 단순화 사다리', '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 QQQ {DS[-1]} · **측정만 · 룰 변경은 사용자 결정** · 부트스트랩 {NB}경로" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 사다리 (위에서 아래로 숫자를 하나씩 뺌 · 다음 거래일 종가 · 방어 중 달러 발행어음 · HY d=1)', '', '| 룰 | 숫자 수 | 내용 | 기본 숫자 |', '|---|---|---|---|']
    for r in RULES:
        L.append(f"| {r} | {NNUM[r]} | {DESC[r]} | " + (', '.join(f"{k_}={v_:g}" for k_, v_ in DEF[r].items()) or '—') + ' |')
    L += ['', '## 제가 정한 것', '',
          '1. **S3 과 S4 는 기본 숫자에서 같은 룰**: S3 은 MA 매도 15 · 복귀 15 를 따로 세고, S4 는 하나(N)로 공유 — k배 · 워크포워드에서만 달라짐. 사다리 순서는 지시문 그대로.',
          '2. **S0~S4 의 MA 기간 200 은 숫자 수에 안 셈**(지시문 S0 "7개"에 200 이 없음) → k배 · 워크포워드에서 200 고정. **S5 는 200 · 15 두 개**(지시문 "2개") → 둘 다 흔듦. S6 은 10개월 → 5 · 7 · 10 · 13 · 15.',
          '3. **S2~S4 의 HY 해제**: S2 = 조건 충족 즉시 경보 · 20일 연속 해소 때 해제, S3 · S4 = 조건이 풀리는 날 해제(경보 = 그날 조건). S1 이후 HY 조건 = HY − 126일 최저 ≥ 1.0%p.',
          '4. **S6** = 지수 월말 종가 < 월말 종가 10개월 평균이면 그 월말 신호 → 다음 거래일 매도, 위면 보유. HY 없음.',
          '5. **판정 A** = 지수 가격(배당 없음)에 룰 · 왕복 0.1% · 현금 = 3개월 국채 − 0.4%p(1954 전은 월 TB3MS). 안 본 구간: ^IXIC 1971-02-05 ~ 1998-12-31 · ^GSPC 1950-01-03 ~ 1996-12-31, 비교 구간 1999-01 ~ 끝(같은 지수 · 신호는 앞 역사로 예열). 헛팔음 = 다음 재매수가 ≥ 매도가 +3%(32단계). 비율 = 안 본 구간 Calmar ÷ 1999~ Calmar.',
          '6. **판정 B** = QQQ 1999-04 ~ 일시금(수정종가 · 0.1% · 발행어음) Calmar · MDD, 성공 % = 판정 D 와 같은 계산(적립 1.0배 · 35억). 흔들림 폭 = (최대 − 최소) ÷ k=1 값.',
          f"7. **판정 C** = 학습 8년 → 검증 2년, 2년씩 밀며 {len(WIN)}창(검증 2007 ~ 2026). 각 숫자를 ×0.7 · 1 · 1.3 세 값으로 한 격자 전부(S0 3^7 = 2,187 … S5 3^2 = 9)에서 학습 Calmar 최대를 고름(같으면 기본값 쪽). Calmar 는 34단계 win_metrics(MDD 1% 바닥). 하락폭 = 평균(학습 Calmar − 검증 Calmar).",
          '8. **판정 D** = 40단계 계산기 그대로(세후 · 22단계 C 1,000경로 · 1배 · ISA 2,000만), 35억 → need 9.58억(40단계 추가 표와 같음). 마지막 24개월 = 2032-01 ~ 2033-12 안 돈 흐름 반영 낙폭 < −30%. 충격 = 2033-07 이후 그 룰의 첫 보유일 하루 −20%(그 뒤 그 룰 신호 다시 계산, S7 은 2033-07 첫날). 연 매매 = 7년 안 매수 · 매도 체결 수 ÷ 7.',
          '9. **채택 권고 문턱은 적립 1.0 · 1.2 · 1.4배 세 줄 모두에서** 성공 ≥ S0 − 3%p 이고 원금 아래 ≤ S0 + 3%p (돌리기 전에 정함).', '',
          '## 결론 (사전 등록 형식)', '']
    L += [f"- **{x}**" for x in LINE]
    L += ['', '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.4g} | {t['exp']:.4g} | {'O' if t['ok'] else 'X'} |")
    L += ['', '## 판정 A — 처음 보는 데이터 (지수 가격 · S5 · S6 · S7)', '', '| 지수 | 룰 | 구간 | CAGR | MDD | Calmar | 최장 침수 | 매도(회 · 연) | 헛팔음 비율 |', '|---|---|---|---|---|---|---|---|---|']
    for ix in ('^IXIC', '^GSPC'):
        for r in ('S5', 'S6', 'S7'):
            for pn in ('안 본 구간', '1999~'):
                a = AT[(ix, r, pn)]
                L.append(f"| {ix} | {r} | {pn} {a['from'][:7]}~{a['to'][:7]} | {pc_(a['cagr'])} | {pc_(a['mdd'])} | **{a['calmar']:.2f}** | {a['uw']:.1f}년 | {a['sells']} · {a['sells']/a['yrs']:.2f} | {pp0(a['false'])} |")
    L += ['', '| 지수 | S5 비율 | S6 비율 | S7(무지성) 비율 |', '|---|---|---|---|']
    for ix in ('^IXIC', '^GSPC'):
        L.append(f"| {ix} | **{ratio[(ix, 'S5')]:.2f}** ({AT[(ix, 'S5', '1999~')]['calmar']:.2f} → {AT[(ix, 'S5', '안 본 구간')]['calmar']:.2f}) | **{ratio[(ix, 'S6')]:.2f}** ({AT[(ix, 'S6', '1999~')]['calmar']:.2f} → {AT[(ix, 'S6', '안 본 구간')]['calmar']:.2f}) | {ratio[(ix, 'S7')]:.2f} ({AT[(ix, 'S7', '1999~')]['calmar']:.2f} → {AT[(ix, 'S7', '안 본 구간')]['calmar']:.2f}) |")
    L += ['', '## 판정 B — 숫자 전부 k배 (QQQ 1999-04~ · 성공 % = 판정 D 적립 1.0배)', '', '| 룰 | k=0.5 / 0.7 / 1 / 1.3 / 1.5 Calmar | MDD 범위 | 성공 % 범위 | **Calmar 폭 ÷ k=1** | 성공 % 폭 |', '|---|---|---|---|---|---|']
    for r in RULES[:-1]:
        xs = BT[r]
        L.append(f"| {r} | " + ' / '.join(f"{x['calmar']:.2f}" for x in xs) + f" | {pc_(min(x['mdd'] for x in xs))} ~ {pc_(max(x['mdd'] for x in xs))} | {pp0(min(x['succ'] for x in xs))} ~ {pp0(max(x['succ'] for x in xs))} | **{flat[r]:.2f}** | {flat_s[r]*100:.0f}%p |")
    L.append(f"| S7 | {BT['S7'][0]['calmar']:.2f} (숫자 없음) | {pc_(BT['S7'][0]['mdd'])} | — | — | — |")
    L += ['', '## 판정 C — 워크포워드 (학습 8년 → 검증 2년 · Calmar)', '', '| 룰 | 격자 | 검증 평균 | 검증 최악 | 학습 − 검증(과적합 크기) | 참고: 기본 숫자 고정 검증 평균 |', '|---|---|---|---|---|---|']
    for r, c in CT.items():
        L.append(f"| {r} | {c['n_grid']} | **{c['test_mean']:.2f}** | {c['test_min']:.2f} | **{c['drop']:.2f}** | {c['default_mean']:.2f} |")
    L += ['', '창별(검증 Calmar · 고른 숫자):', '']
    for r, c in CT.items():
        L.append(f"- {r}: " + ' · '.join(f"{x['test'][:4]}~ {x['test_c']:.2f}" for x in c['rows']))
    L += ['', '## 판정 D — 우리 목표 (35억 · 대출 6억 · need 9.58억 · 세후 · 부트스트랩 · 1배)', '', '| 룰 | 적립 | **성공** | 하위 10%(억) | 원금 아래 | 7년 최대 낙폭 중앙 | 마지막 24개월 −30% 경로 | 충격 시 성공 | 연 매매 |', '|---|---|---|---|---|---|---|---|---|']
    for r in RULES:
        for s in SS_D:
            d_ = DT[(r, s)]
            L.append(f"| {r} | {s:g} | **{pp0(d_['succ'])}** | {d_['p10']/1e8:.2f} | {pp0(d_['below'])} | {pc_(d_['mdd50'])} | {pp0(d_['l24'])} | {pp0(d_['shock'])} | {d_['tpy']:.1f} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE / ('STAGE41_sample.md' if SAMPLE else 'STAGE41_SIMPLIFY.md')
    if OUT.exists():
        old = OUT.read_text(encoding='utf-8').split('\n')
        if '## 읽는 법' in old:
            L = L[:-3] + old[old.index('## 읽는 법'):]
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'line': LINE, 'pick': pick, 'test': TEST, 'A': {'|'.join(k_): v_ for k_, v_ in AT.items()}, 'B': BT, 'flat': flat, 'C': CT,
                    'D': {f"{r}|{s}": v_ for (r, s), v_ in DT.items()}}, open(BASE / 'STAGE41_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('\n'.join(LINE))
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:30] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
