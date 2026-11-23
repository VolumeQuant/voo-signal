# -*- coding: utf-8 -*-
"""49단계 2~4단계. 공포탐욕지수(CNN F&G) 매매 — 현금 중 지수 ≤ x → 다음 날 종가 QQQM 전량 매수 / 보유 중 지수 ≥ y → 다음 날 종가 전량 매도.
기간: 공개본 2011-01-03~ (원래 숫자 x · y) · 근사 1999-04~ (같은 빈도로 맞춘 x · y) · 참고 2021-02-01~ (공식 = 공개본).
비교 A = QQQM 100% + 8월 룰 · B = 그냥 보유. 엔진 · 비용 · 현금(달러 발행어음) · 세후 계산은 46 · 47단계 그대로. 측정만.
사용: py -3.11 -B s49_grid.py [--sample] [--workers N]"""
import sys
import csv as _csv
import json as _json
from multiprocessing import Pool
from s47_allocation_h2h import *
import s49_fear_greed as FGL

XS = [5, 10, 15, 20, 25, 30, 35, 40]
YS = [50, 55, 60, 65, 70, 75, 80, 85, 90]
GAP0, GAP1 = D(2020, 7, 14), D(2021, 1, 29)                 # 공식 값이 채움값(50)인 구간


def load_apx():
    with open(FGL.DATA / 'fg_approx_1999.csv', encoding='utf-8') as f:
        return {D.fromisoformat(r['date']): float(r['approx']) for r in _csv.DictReader(f)}


PUB = FGL.public()
APX = load_apx()
FG_PUB = [PUB.get(d) for d in DS]
FG_APX = [APX.get(d) for d in DS]

# ---------------------------------------------------------------- 같은 빈도로 맞추기 (2011~ 겹치는 날)
_OV = sorted(k for k in APX if k in PUB)
_PV = [PUB[k] for k in _OV]
_AV = sorted(APX[k] for k in _OV)
_NO = len(_OV)


def map_x(x):
    p = sum(1 for v in _PV if v <= x) / _NO
    m = max(1, round(p * _NO))
    xa = _AV[m - 1]
    return xa, p, sum(1 for v in _AV if v <= xa) / _NO


def map_y(y):
    p = sum(1 for v in _PV if v >= y) / _NO
    m = max(1, round(p * _NO))
    ya = _AV[_NO - m]
    return ya, p, sum(1 for v in _AV if v >= ya) / _NO


MAPX = {x: map_x(x) for x in XS}
MAPY = {y: map_y(y) for y in YS}

PERIODS = {
    'pub': dict(name='공개본 2011-01~', i0=bisect_left(DS, D(2011, 1, 3)), fg=FG_PUB, mx=lambda x: x, my=lambda y: y),
    'apx': dict(name='근사 1999-04~', i0=0, fg=FG_APX, mx=lambda x: MAPX[x][0], my=lambda y: MAPY[y][0]),
    'off': dict(name='참고: 공식 2021-02~', i0=bisect_left(DS, D(2021, 2, 1)), fg=FG_PUB, mx=lambda x: x, my=lambda y: y),
}


# ---------------------------------------------------------------- 신호 · 거치식
def fg_state(fg, x, y, i0=0, i1=None, h0=0):
    """t 종가 신호: 현금 중 fg ≤ x → 1 · 보유 중 fg ≥ y → 0 · 값 없는 날은 그대로."""
    n = len(fg)
    i1 = n - 1 if i1 is None else i1
    out = [h0] * n
    h = h0
    for t in range(i0, i1 + 1):
        v = fg[t]
        if v is not None:
            if h == 0 and v <= x:
                h = 1
            elif h == 1 and v >= y:
                h = 0
        out[t] = h
    return out


def sim0(sig, i0, adj=None, cash=CD0, cost=COST, held0=0):
    """simulate 와 같은 셈(어제 종가 신호 → 오늘 종가 체결, 한쪽 cost/2) · 시작 보유 held0(현금 시작 = 0)."""
    adj = C1Q if adj is None else adj
    eq, held, tr, hd = [1.0], held0, [], 0
    for k in range(i0 + 1, len(adj)):
        r = adj[k] / adj[k - 1] - 1
        v = eq[-1] * (1 + (r if held else cash[k]))
        hd += 1 if held else 0
        tgt = sig[k - 1]
        if tgt != held:
            v *= 1 - cost / 2
            tr.append((k, held, tgt))
            held = tgt
        eq.append(v)
    return eq, tr, hd / max(1, len(adj) - 1 - i0)


def mets(eq, i0):
    m = metrics(DS[i0:], eq)
    return {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'] if m['mdd'] < 0 else None}


def cell_run(pk, x, y):
    P = PERIODS[pk]
    xa, ya = P['mx'](x), P['my'](y)
    sig = fg_state(P['fg'], xa, ya, P['i0'])
    eq, tr, inv = sim0(sig, P['i0'])
    m = mets(eq, P['i0'])
    nb = sum(1 for _, a, b in tr if b == 1)
    if nb == 0:
        m['calmar'] = None
    m.update(inv=inv, nbuy=nb, nsell=sum(1 for _, a, b in tr if b == 0), xa=xa, ya=ya)
    return m, eq, tr, sig


def plateau(cal, thr):
    """고원 칸: 주변 8칸이 모두 있는 칸 중 그 칸 + 주변 8칸 Calmar ≥ thr 이고 주변 8칸 ≥ 그 칸 × 0.9. 덩어리(8방향) 중 가장 넓은 것의 가운데 칸."""
    P = set()
    for i in range(1, len(XS) - 1):
        for j in range(1, len(YS) - 1):
            c = cal[(XS[i], YS[j])]
            nb = [cal[(XS[i + a], YS[j + b])] for a in (-1, 0, 1) for b in (-1, 0, 1) if (a, b) != (0, 0)]
            if c is None or any(v is None for v in nb):
                continue
            if c >= thr and all(v >= thr for v in nb) and all(v >= 0.9 * c for v in nb):
                P.add((i, j))
    comps, seen = [], set()
    for s in sorted(P):
        if s in seen:
            continue
        st, comp = [s], []
        seen.add(s)
        while st:
            u = st.pop()
            comp.append(u)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    w = (u[0] + a, u[1] + b)
                    if w in P and w not in seen:
                        seen.add(w)
                        st.append(w)
        comps.append(sorted(comp))
    if not comps:
        return set(), [], None
    best = max(comps, key=lambda c: (len(c), sum(cal[(XS[i], YS[j])] for i, j in c) / len(c)))
    ci = sum(i for i, _ in best) / len(best)
    cj = sum(j for _, j in best) / len(best)
    i, j = min(best, key=lambda u: ((u[0] - ci) ** 2 + (u[1] - cj) ** 2, -cal[(XS[u[0]], YS[u[1]])]))
    return {(XS[i], YS[j]) for i, j in P}, [[(XS[i], YS[j]) for i, j in c] for c in comps], (XS[i], YS[j])


def seg_mdd(eq, i0, a, b):
    ia = max(i0, bisect_left(DS, a))
    ib = bisect_right(DS, b) - 1
    s = eq[ia - i0:ib - i0 + 1]
    pk, m = s[0], 0.0
    for v in s:
        pk = max(pk, v)
        m = min(m, v / pk - 1)
    return m


def win_ret(eq, i0, a, b):
    ia = max(i0, bisect_left(DS, a) - 1)
    ib = bisect_right(DS, b) - 1
    return eq[ib - i0] / eq[ia - i0] - 1


WINS = [('2000~2002', D(2000, 1, 1), D(2002, 12, 31)), ('2008', D(2008, 1, 1), D(2008, 12, 31)), ('2022', D(2022, 1, 1), D(2022, 12, 31))]


# ---------------------------------------------------------------- 부트스트랩 (근사 1999~ 값을 블록 원래 날짜에서 붙임)
def path_fg(js, Lb, fgd=None):
    fgd = FG_APX if fgd is None else fgd
    out = [fgd[0]]
    for j in js:
        out.extend(fgd[j + 1:j + Lb + 1])
        if len(out) >= NP:
            break
    return out[:NP]


def boot49(arg):
    pid, Lb, xa, ya = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    fgp = path_fg(js, Lb)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hq = path_signals(close, hy)
    sg = fg_state(fgp, xa, ya)
    hf = [sg[0]] + sg[:-1]
    a = run(c1, c1, ci, hq, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]
    f = run(c1, c1, ci, hf, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]
    return (pid, Lb), {'A': a, 'F': f, 'inv': sum(hf[K0:E33 + 1]) / (E33 - K0 + 1), 'hold_end': hf[E33]}


def heat(cal, thr, plat, pick, fmt=lambda v: f"{v:.2f}"):
    L = ['| y \\ x | ' + ' | '.join(str(x) for x in XS) + ' |', '|---|' + '---|' * len(XS)]
    for y in YS:
        row = []
        for x in XS:
            v = cal[(x, y)]
            if v is None:
                s = '—'
            else:
                s = fmt(v)
                if v >= thr:
                    s = f"**{s}**"
                if (x, y) in plat:
                    s += ' ▲'
                if (x, y) == pick:
                    s += ' ◎'
            row.append(s)
        L.append(f"| **{y}** | " + ' | '.join(row) + ' |')
    return L


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j47 = _json.load(open(BASE_DIR / 'STAGE47_allocation_h2h.json', encoding='utf-8'))
    S1 = FGL.step1()
    APX = load_apx()
    assert [APX.get(d) for d in DS] == FG_APX, '근사치 파일이 바뀜'
    # ---------------------------------------------------------------- 2단계 격자
    GRID, REF, PLAT = {}, {}, {}
    for pk, P in PERIODS.items():
        i0 = P['i0']
        eqA, trA = lump(C1Q, EXP_Q, i0)
        eqB, _ = lump(C1Q, [1.0] * N, i0)
        REF[pk] = {'A': mets(eqA, i0), 'B': mets(eqB, i0), 'from': str(DS[i0]), 'to': str(DS[-1]),
                   'A_inv': sum(EXP_Q[i0:]) / (N - i0), 'A_nsell': sum(1 for t in trA if t[2] == 0),
                   'A_seg': seg_mdd(eqA, i0, D(1999, 4, 1), D(2006, 6, 30)) if i0 == 0 else None}
        GRID[pk] = {}
        for x in XS:
            for y in YS:
                GRID[pk][(x, y)] = cell_run(pk, x, y)[0]
        cal = {k: v['calmar'] for k, v in GRID[pk].items()}
        thr = REF[pk]['A']['calmar']
        pl, comps, pick = plateau(cal, thr)
        okc = [k for k, v in cal.items() if v is not None]
        best = max(okc, key=lambda k: cal[k])
        PLAT[pk] = {'cells': sorted(pl), 'comps': comps, 'pick': pick, 'best': best, 'n_ge_A': sum(1 for k in okc if cal[k] >= thr)}
    addt('근사 1999-04~ A CAGR = 47단계 A (1e-12)', REF['apx']['A']['cagr'], j47['lump']['A']['cagr'], 1e-12)
    addt('근사 1999-04~ A Calmar = 47단계 A (1e-12)', REF['apx']['A']['calmar'], j47['lump']['A']['calmar'], 1e-12)
    eq_all, _, inv_all = sim0([1] * N, 0, held0=1)
    eqB0, _ = lump(C1Q, [1.0] * N, 0)
    addt('sim0 늘 보유 = simulate 늘 보유 끝값 (상대 1e-12)', eq_all[-1], eqB0[-1], 1e-12 * eqB0[-1])
    print('격자 완료', elapsed())
    # ---------------------------------------------------------------- 3단계 → 고른 칸
    d_ok = PLAT['pub']['pick'] is not None and PLAT['apx']['pick'] is not None
    if PLAT['apx']['pick'] is not None:
        PICK, PICK_WHY = PLAT['apx']['pick'], '근사 1999~ 고원 가운데 칸'
    elif PLAT['pub']['pick'] is not None:
        PICK, PICK_WHY = PLAT['pub']['pick'], '근사 1999~ 고원 없음 → 공개본 2011~ 고원 가운데 칸(참고)'
    else:
        PICK, PICK_WHY = PLAT['apx']['best'], '두 기간 모두 고원 없음 → 근사 1999~ 가장 나은 칸(참고)'
    xa, ya = MAPX[PICK[0]][0], MAPY[PICK[1]][0]
    # ---------------------------------------------------------------- 4단계 거치 · 적립 · 구간
    m_pick, eqF, trF, sigF = cell_run('apx', *PICK)
    eqA0, trA0 = lump(C1Q, EXP_Q, 0)
    SEG = {'F': seg_mdd(eqF, 0, D(1999, 4, 1), D(2006, 6, 30)), 'A': seg_mdd(eqA0, 0, D(1999, 4, 1), D(2006, 6, 30)),
           'B': seg_mdd(eqB0, 0, D(1999, 4, 1), D(2006, 6, 30))}
    WR = {k: {nm: win_ret(eq, 0, a, b) for nm, a, b in WINS} for k, eq in (('F', eqF), ('A', eqA0), ('B', eqB0))}
    DCA = {}
    for k, eq in (('F', eqF), ('A', eqA0)):
        v = [x for x, _ in dca_windows([eq], (1.0,))]
        DCA[k] = {'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5), 'n': len(v)}
    addt('A 7년 적립 최악 = 47단계 A (1원)', DCA['A']['worst'], j47['dca']['A']['worst'], 1.0)
    # 장부: 고른 칸 (근사 1999~) · 같은 칸 (공개본 2011~)
    def book(pk, x, y):
        m, eq, tr, sig = cell_run(pk, x, y)
        P = PERIODS[pk]
        rows = []
        for k, a, b in tr:
            ts = k - 1
            rows.append({'sig': str(DS[ts]), 'exec': str(DS[k]), 'side': '매수' if b == 1 else '매도', 'fg': P['fg'][ts], 'px': C1Q[k],
                         'gap': GAP0 <= DS[ts] <= GAP1 and pk != 'apx'})
        for r0, r1 in zip(rows, rows[1:] + [None]):
            if r0['side'] == '매수':
                end = C1Q[bisect_left(DS, D.fromisoformat(r1['exec']))] if r1 else C1Q[-1]
                r0['ret'] = end / r0['px'] - 1
                r0['open'] = r1 is None
        return rows
    BOOK = {'apx': book('apx', *PICK), 'pub': book('pub', *PICK)}
    # ---------------------------------------------------------------- 4단계 세후 부트스트랩
    blocks()
    args = [(i, Lb, xa, ya) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot49, args, chunksize=8))
    else:
        BR = dict(boot49(a) for a in args)
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT, PAIR = {}, {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        BT[Lb] = {k: {'succ': pr([r[k] for r in rs_], lambda x: x >= NEED35), 'below': pr([r[k] for r in rs_], lambda x: x < PRIN40),
                      'p10': q([r[k] for r in rs_], .1), 'p50': q([r[k] for r in rs_], .5)} for k in ('A', 'F')}
        PAIR[Lb] = {'d_succ': BT[Lb]['F']['succ'] - BT[Lb]['A']['succ'], 'd_below': BT[Lb]['F']['below'] - BT[Lb]['A']['below'],
                    'onlyF': pr(rs_, lambda r: r['F'] >= NEED35 > r['A']), 'onlyA': pr(rs_, lambda r: r['A'] >= NEED35 > r['F']),
                    'inv': sum(r['inv'] for r in rs_) / len(rs_), 'cash_end': pr(rs_, lambda r: not r['hold_end'])}
    if not SAMPLE:
        addt('블록 252 A 세후 도달(9.58억) = 45단계 22.4% (json)', BT[BLOCK]['A']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('블록 252 A 원금 손실 = 45단계 4.0% (json)', BT[BLOCK]['A']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
        addt('블록 504 A 도달 = 47단계 504 A (json)', BT[504]['A']['succ'], j47['boot']['504']['A']['succ'], 1e-12)
    # ---------------------------------------------------------------- 판정
    P2 = PAIR[BLOCK]
    ca = P2['d_succ'] >= 0.05 - 1e-12
    cb = P2['d_below'] <= 0.02 + 1e-12
    cc = DCA['F']['worst'] >= 0.9 * DCA['A']['worst']
    cd = d_ok
    OK = ca and cb and cc and cd
    fails = [k for k, v in (('a', ca), ('b', cb), ('c', cc), ('d', cd)) if not v]
    JL = ('채택 후보' if OK else '기각') + f" — 고른 칸 x={PICK[0]} · y={PICK[1]}({PICK_WHY}) · a 도달 차 {P2['d_succ']*100:+.1f}%p · b 원금손실 차 {P2['d_below']*100:+.1f}%p · " \
        f"c 적립 최악 F/A {DCA['F']['worst']/DCA['A']['worst']:.3f} · d 고원 공개본 {'있음' if PLAT['pub']['pick'] else '없음'} · 근사 {'있음' if PLAT['apx']['pick'] else '없음'}" + \
        (f" → 미달 {', '.join(fails)}" if fails else '')
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    npass = sum(t['ok'] for t in TEST)
    s1 = S1
    yr = s1['ap_vs_pub_yearly']
    L = ['# 49단계. 공포탐욕지수(CNN Fear & Greed) 매매 — 지수 ≤ x 면 사고, ≥ y 면 판다', '',
         f"## 판정: **{JL}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 체결 = 신호 다음 날 종가 · 왕복 0.1% · 현금 = 달러 발행어음(DTB3 − 0.4%p) · 부트스트랩 {NB}경로 × 블록 252 · 504 · **측정만 · 봇 · 룰 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록(A 대비, 모두 만족해야 "채택 후보"): a 도달 확률 +5%p 이상 · b 원금손실 확률 +2%p 넘게 나빠지지 않음 · c 7년 적립 최악값 A 의 90% 이상 · d 고원이 공개본 2011~ 과 근사 1999~ 양쪽에 있음. e(1999-04~2006-06 MDD)는 사용자 지시(11/23)로 판정에서 빼고 보고만. 보류 판정 없음.', '',
         '## 1단계. 자료', '',
         '| 자료 | 기간 | 공식과의 상관 (최대 차이) | 사용 여부 |', '|---|---|---|---|',
         f"| (가) CNN 공식 graphdata | {s1['official']['lo']} ~ {s1['official']['hi']} (그중 2020-07-14 ~ 2021-01-29 는 {s1['off_placeholder50']['n']}일 중 {s1['off_placeholder50']['n50']}일이 50 고정 채움값) | — | 2021-02-01~ 참고 줄에만 |",
         f"| (나) 공개 수집본 (whit3rabbit/fear-greed-data) | {s1['public']['lo']} ~ {s1['public']['hi']} | 받은 공식 전체 {s1['pub_vs_off']['r']:.3f} ({s1['pub_vs_off']['maxdiff']:.1f}점 · {s1['pub_vs_off']['maxdiff_day']}) · 공식 정상 구간 2021-02~ {s1['pub_vs_offclean']['r']:.4f} ({s1['pub_vs_offclean']['maxdiff']:.1f}점) | **사용** (사용자 결정: 0.948 은 공식 쪽 채움값 탓) |",
         f"| (다) 근사치 (모멘텀 · 변동성 · 정크 · 안전 · 풋콜) | {s1['approx']['lo']} ~ {s1['approx']['hi']} (1999-04-01 부터 사용) | 공식 정상 구간 {s1['ap_vs_offclean']['r']:.3f} ({s1['ap_vs_offclean']['maxdiff']:.1f}점) · 공개본 2011~ {s1['ap_vs_pub']['r']:.3f} ({s1['ap_vs_pub']['maxdiff']:.1f}점) | **사용** (0.8 이상) |", '',
         '- 출처: **2011-01 ~ 2020-06 은 공식 자료가 없어 공개본 그대로, 2021-02 이후는 공식과 일치**(차이 0). 2020-07 ~ 2021-01 은 공개본 값을 씀 — 그 기간 신호는 장부에 ※ 표시.',
         f"- 근사치 연도별 상관(공개본 대비): " + ' · '.join(f"{y} {yr[y]:.2f}" for y in sorted(yr, key=int)) + '.',
         f"- 근사치 지표: 모멘텀 = ^GSPC ÷ 125일 평균 · 변동성 = VIX ÷ 50일 평균(역) · 정크 = HY OAS − IG OAS(역) · 안전 = ^GSPC 20일 수익 − 20년 국채 20일 수익(DGS20 · 듀레이션 13, TLT 와 상관 {s1['bond_proxy_vs_tlt']['r']:.3f}) · 풋콜 = CBOE 전체 P/C 5일 평균(역, 2003-10 ~ 2019-10 만). 각 지표를 그날 포함 과거 252거래일 백분위로 바꿔 평균.",
         '- 예: ' + ' · '.join(f"{d} 근사 {v['근사']:.1f}" + (f"(공개 {v['공개']:.0f})" if v['공개'] is not None else '') for d, v in s1['examples'].items()), '',
         '## 같은 빈도로 맞춘 근사치 문턱 (2011-01-03 ~ ' + _OV[-1].isoformat() + f" 겹치는 {_NO}일)", '',
         '| 공개본 x | 공개본에서 x 이하인 날 | 근사치 짝 | 근사치에서 그 값 이하인 날 |', '|---|---|---|---|']
    for x in XS:
        xa_, p, pa = MAPX[x]
        L.append(f"| {x} | {p*100:.1f}% | {xa_:.2f} | {pa*100:.1f}% |")
    L += ['', '| 공개본 y | 공개본에서 y 이상인 날 | 근사치 짝 | 근사치에서 그 값 이상인 날 |', '|---|---|---|---|']
    for y in YS:
        ya_, p, pa = MAPY[y]
        L.append(f"| {y} | {p*100:.1f}% | {ya_:.2f} | {pa*100:.1f}% |")
    L += ['', '## 2 · 3단계. 격자 · 고원', '',
          '고원 = 주변 8칸이 다 있는 칸 중 그 칸과 주변 8칸 Calmar 가 모두 A 이상이고 주변 8칸이 그 칸의 90% 이상(▲). 가장 넓은 덩어리의 가운데 칸(◎). 굵게 = A 이상. — = 한 번도 사지 않음.', '']
    for pk in ('pub', 'apx', 'off'):
        P, R0, PL = PERIODS[pk], REF[pk], PLAT[pk]
        g = GRID[pk]
        cal = {k: v['calmar'] for k, v in g.items()}
        L += [f"### {P['name']} ({R0['from']} ~ {R0['to']})", '',
              f"- 비교: A(8월 룰) CAGR {pc_(R0['A']['cagr'])} · MDD {pc_(R0['A']['mdd'])} · **Calmar {f2(R0['A']['calmar'])}** · 투자 비중 {pc_(R0['A_inv'])} · 매도 {R0['A_nsell']}회 / B(그냥 보유) {pc_(R0['B']['cagr'])} · {pc_(R0['B']['mdd'])} · {f2(R0['B']['calmar'])}",
              f"- A 이상 칸 {PL['n_ge_A']} / 72 · 고원 칸 {len(PL['cells'])} · 덩어리 {len(PL['comps'])} · " + (f"고른 칸 ◎ x={PL['pick'][0]} · y={PL['pick'][1]}" if PL['pick'] else '**고원 없음**') +
              f" · 가장 나은 칸 x={PL['best'][0]} · y={PL['best'][1]} (Calmar {f2(cal[PL['best']])} · CAGR {pc_(g[PL['best']]['cagr'])} · MDD {pc_(g[PL['best']]['mdd'])})", '']
        L += heat(cal, R0['A']['calmar'] or 9e9, set(PL['cells']), PL['pick'])
        L += ['', '<details><summary>칸별 CAGR · MDD · Calmar · 투자 비중 · 매수/매도 횟수</summary>', '',
              '| x | y | 쓴 문턱 x · y | CAGR | MDD | Calmar | 투자 비중 | 매수 / 매도 |', '|---|---|---|---|---|---|---|---|']
        for x in XS:
            for y in YS:
                c = g[(x, y)]
                L.append(f"| {x} | {y} | {c['xa']:.2f} · {c['ya']:.2f} | {pc_(c['cagr'])} | {pc_(c['mdd'])} | {f2(c['calmar'])} | {pc_(c['inv'])} | {c['nbuy']} / {c['nsell']} |")
        L += ['', '</details>', '']
    R0 = REF['off']
    PLo = PLAT['off']
    L += [f"**참고 한 줄 — 공식 정상 구간만(2021-02-01~):** A Calmar {f2(R0['A']['calmar'])} · A 이상 칸 {PLo['n_ge_A']} / 72 · " + (f"고원 가운데 x={PLo['pick'][0]} · y={PLo['pick'][1]}" if PLo['pick'] else '고원 없음') +
          f" · 가장 나은 칸 x={PLo['best'][0]} · y={PLo['best'][1]} Calmar {f2(GRID['off'][PLo['best']]['calmar'])}. 판정에는 쓰지 않음.", '',
          f"## 4단계. 고른 칸 x={PICK[0]} · y={PICK[1]} — {PICK_WHY}", '',
          f"근사치 문턱 x {xa:.2f} · y {ya:.2f}(같은 빈도). 세후 = 46단계 엔진(ISA · 해외 22% · 250만 공제 · 9.9% · 2033 말 · N=9.58억 · 원금 {eok(PRIN40)}), 근사 F&G 는 블록 원래 날짜의 값을 그대로 붙임.", '',
          '| | CAGR · MDD · Calmar (1999-04~) | 1999-04~2006-06 MDD (보고만) | 2000~2002 · 2008 · 2022 수익 | 7년 적립 최악 / 하위10% / 중앙 | 도달 | 원금손실 | 504일 블록 도달 · 원금손실 |', '|---|---|---|---|---|---|---|---|']
    mA = REF['apx']['A']
    rowsF = [('F&G 고른 칸', m_pick, SEG['F'], WR['F'], DCA['F'], 'F'), ('A 8월 룰', mA, SEG['A'], WR['A'], DCA['A'], 'A')]
    for nm, m, sg, wr, dc, k in rowsF:
        L.append(f"| {nm} | {pc_(m['cagr'])} · {pc_(m['mdd'])} · {f2(m['calmar'])} | {pc_(sg)} | " + ' · '.join(pc_(wr[w]) for w, _, _ in WINS) +
                 f" | {eok(dc['worst'])} / {eok(dc['p10'])} / {eok(dc['p50'])} | **{pc_(BT[BLOCK][k]['succ'])}** | {pc_(BT[BLOCK][k]['below'])} | {pc_(BT[504][k]['succ'])} · {pc_(BT[504][k]['below'])} |")
    mB = REF['apx']['B']
    L.append(f"| B 그냥 보유 | {pc_(mB['cagr'])} · {pc_(mB['mdd'])} · {f2(mB['calmar'])} | {pc_(SEG['B'])} | " + ' · '.join(pc_(WR['B'][w]) for w, _, _ in WINS) + ' | — | — | — | — |')
    L += ['', f"- 짝 비교(블록 252): F 만 도달 {pc_(P2['onlyF'])} · A 만 도달 {pc_(P2['onlyA'])} · 2027~2033 경로 평균 투자 비중 F {pc_(P2['inv'])} · 2033 말 현금으로 끝난 경로 {pc_(P2['cash_end'])}.", '',
          '## 판정 항목', '', '| 항목 | 기준 | 값 | 결과 |', '|---|---|---|---|',
          f"| a 도달 확률 (블록 252, F − A) | ≥ +5%p | {pp_(P2['d_succ'])} | {'통과' if ca else '미달'} |",
          f"| b 원금손실 확률 (F − A) | ≤ +2%p | {pp_(P2['d_below'])} | {'통과' if cb else '미달'} |",
          f"| c 7년 적립 최악 F ÷ A | ≥ 0.90 | {DCA['F']['worst']/DCA['A']['worst']:.3f} | {'통과' if cc else '미달'} |",
          f"| d 고원 양쪽 | 공개본 2011~ · 근사 1999~ 둘 다 | 공개본 {'있음' if PLAT['pub']['pick'] else '없음'} · 근사 {'있음' if PLAT['apx']['pick'] else '없음'} | {'통과' if cd else '미달'} |",
          f"| (보고만) 1999-04~2006-06 MDD F − A | — | {pp_(SEG['F'] - SEG['A'])} ({pc_(SEG['F'])} vs {pc_(SEG['A'])}) | — |", '',
          '## 장부 — 고른 칸', '']
    for pk in ('apx', 'pub'):
        L += [f"### {PERIODS[pk]['name']}", '', '| 신호일 | 체결일 | 매매 | 그날 지수 | 보유 수익(매수 → 다음 매도) |', '|---|---|---|---|---|']
        for r in BOOK[pk]:
            L.append(f"| {r['sig']}{' ※' if r['gap'] else ''} | {r['exec']} | {r['side']} | {r['fg']:.1f} | " + (pc_(r['ret']) + (' (보유 중)' if r.get('open') else '') if r['side'] == '매수' else '') + ' |')
        L.append('')
    L += ['※ = 공식 값이 채움값(50)인 2020-07-14 ~ 2021-01-29 에 나온 신호(공개본 값 사용).', '',
          '## 공포 매수 계열 나란히 (LESSONS 5번)', '',
          'LESSONLINE', '',
          '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **근사치 백분위** = 그날 포함 과거 252거래일 안 순위(동점은 반으로). 국채 20일 수익 = DGS20 이자 y/252 − 듀레이션 13 × 금리 변화. 풋콜은 CBOE 무료 자료 기간(2003-10-17 ~ 2019-10-04, 5일 평균 기준 2004-10~)만 평균에 넣음.',
          '2. **같은 빈도로 맞추기** = 2011-01-03 ~ 근사치 끝 겹치는 날에서 공개본 ≤ x 비율 p → 근사치 아래쪽 p 가 되는 값(정렬 순위 round(p × n)번째). y 는 위쪽.',
          '3. **고원 칸 후보는 주변 8칸이 다 있는 안쪽 칸**(x 10~35 · y 55~85). 가장 넓은 덩어리가 둘 이상이면 평균 Calmar 높은 쪽, 가운데 칸 = 덩어리 무게중심에 가장 가까운 칸.',
          '4. **4단계 고른 칸** = 근사 1999~ 고원 가운데 칸(부트스트랩 자료와 같은 기간). 근사에 고원이 없으면 공개본 고원 가운데, 둘 다 없으면 근사 가장 나은 칸을 참고로 잼(판정 d 는 이미 미달).',
          '5. **값이 없는 날**(공개본 휴일 · 근사치 끝 2026-11-06)은 신호 판단 없이 그대로. 시작은 현금, 시작일 신호부터 봄.',
          '6. **구간 수익** = 전년 마지막 종가 → 그해(2000~2002 는 2002년) 마지막 종가. 7년 적립 = 47단계와 같은 일정(시작 2,000만 + 월말 84번, 원금 5.67억, 세전, 실제 자료 매 거래일 시작).',
          '7. **매매 횟수** = 매수 / 매도 체결 수. 투자 비중 = 수익일 중 보유한 날 비율.', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE49_sample.md' if SAMPLE else 'STAGE49_fear_greed.md')
    write_md(OUT, L)
    _json.dump({'judge': JL, 'ok': OK, 'crit': {'a': ca, 'b': cb, 'c': cc, 'd': cd}, 'pick': PICK, 'pick_why': PICK_WHY, 'pick_thr': (xa, ya),
                'step1': s1, 'mapx': MAPX, 'mapy': MAPY,
                'grid': {pk: {f"{x},{y}": v for (x, y), v in g.items()} for pk, g in GRID.items()}, 'ref': REF,
                'plateau': {pk: {'cells': v['cells'], 'pick': v['pick'], 'best': v['best'], 'n_ge_A': v['n_ge_A'], 'n_comps': len(v['comps'])} for pk, v in PLAT.items()},
                'pick_metrics': m_pick, 'seg': SEG, 'wins': WR, 'dca': DCA, 'boot': {str(k): v for k, v in BT.items()}, 'pair': {str(k): v for k, v in PAIR.items()},
                'book': BOOK, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE49_sample.json' if SAMPLE else 'STAGE49_fear_greed.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JL)
    for pk in PLAT:
        print(pk, 'A cal', REF[pk]['A']['calmar'], PLAT[pk]['pick'], PLAT[pk]['best'], GRID[pk][PLAT[pk]['best']]['calmar'], PLAT[pk]['n_ge_A'])
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
