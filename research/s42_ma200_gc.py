# -*- coding: utf-8 -*-
"""42단계. 200일선 이탈 즉시 매도 + 5/20 골든크로스 매수 검증 (A안 글자 그대로 · B안 상태 기준) vs 8월 룰 · 무지성, 1배 · 2배 -> STAGE42_ma200_gc.md · .json
엔진 · 비용 · 세금 · 적립 · 방어자산은 39 · 40 · 40-추가 그대로. 새로 만든 것은 신호 함수(ab_state)뿐. 측정만.
사용: py -3.11 -B s42_ma200_gc.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s40_home_goal import *
from s40_home_goal import bisect_left

MINE = 17e8 * 1.05 ** 7
NEED35 = 35e8 - MINE + COSTH - A0
L24B = BM[59] + 1
LONGS = [150, 200, 250]
PAIRS = [(3, 15), (5, 20), (10, 30)]
BASEC = (200, (5, 20))
CELLS = [(P, ab) for P in LONGS for ab in PAIRS]
LINES = ['bh', 'aug', 'A', 'B']
NAME = {'bh': '① 무지성 보유', 'aug': '② 8월 룰', 'A': '③ A안(글자 그대로)', 'B': '④ B안(상태 기준)'}
LV = [1, 2]
LUMP_ = 1e8


def ckey(kind, P, ab):
    return f"{kind}|{P}|{ab[0]},{ab[1]}"


def ab_state(close, kind, s0, P=200, a=5, b=20, end=None):
    """목표 비중(1 보유 / 0 현금) — t 종가에 정해져 다음 거래일 종가 체결. t ≤ s0 은 1(시작일 무조건 매수), 신호는 s0+1 부터.
    A: 보유 중 전일 종가 ≥ 전일 SMA_P 이고 당일 종가 < 당일 SMA_P → 0 · 현금 중 전일 SMA_a ≤ 전일 SMA_b 이고 당일 SMA_a > 당일 SMA_b → 1.
    B: 보유 중 당일 종가 < 당일 SMA_P → 0 · 현금 중 당일 SMA_a > SMA_b 이고 종가 > SMA_P → 1."""
    n = len(close) if end is None else end
    L_, A_s, B_s = rolling_mean(close[:n], P), rolling_mean(close[:n], a), rolling_mean(close[:n], b)
    tg = [1.0] * n
    h = 1.0
    for t in range(s0 + 1, n):
        if h:
            if L_[t] is not None:
                if kind == 'A':
                    if L_[t - 1] is not None and close[t - 1] >= L_[t - 1] and close[t] < L_[t]:
                        h = 0.0
                elif close[t] < L_[t]:
                    h = 0.0
        else:
            if A_s[t] is not None and B_s[t] is not None and A_s[t] > B_s[t]:
                if kind == 'A':
                    if A_s[t - 1] is not None and B_s[t - 1] is not None and A_s[t - 1] <= B_s[t - 1]:
                        h = 1.0
                elif L_[t] is not None and close[t] > L_[t]:
                    h = 1.0
        tg[t] = h
    return tg


# ================================================================ 실제 자료 (QQQ 달력 · 신호 ^NDX)
IDX_C = CQ.idx_c
II = CQ.ii
C1, C2 = C1H, C2H
CV = {1: C1, 2: C2}


def exp_ab(kind, i0, i1, P=200, ab=(5, 20)):
    """QQQ 색인 i0 시작(그날 무조건 보유) ~ i1 까지 노출(QQQ 달력, 길이 i1 − i0 + 1)."""
    s0 = II[i0]
    tg = ab_state(IDX_C, kind, s0, P, ab[0], ab[1], end=II[i1] + 1)
    return [tg[II[t]] for t in range(i0, i1 + 1)]


def lump(lev, exp, i0=0, i1=None, curve=None, ds=None, cash=None):
    i1 = N - 1 if i1 is None else i1
    c = (curve or CV[lev])[i0:i1 + 1]
    d_ = (ds or DS)[i0:i1 + 1]
    eq, tr = simulate(d_, c, exp, COST, (cash or CASH_D)[i0:i1 + 1])
    m = metrics(d_, eq)
    m['calmar'] = m['cagr'] / abs(m['mdd']) if m['mdd'] else float('inf')
    return eq, tr, m


# 39단계 적립 창(매월 시작 · 84개월 · 원금 5.67억)
LUMP0_39, INC7 = 2000e4, 4200e4
MON = []
for i, d in enumerate(DS):
    if not MON or (MON[-1][0], MON[-1][1]) != (d.year, d.month):
        MON.append([d.year, d.month, i, i])
    else:
        MON[-1][3] = i
_l = DS[-1]
_nb = _l + dt.timedelta(days=1)
while _nb.weekday() >= 5:
    _nb += dt.timedelta(days=1)
if (MON[-1][0], MON[-1][1]) == (_l.year, _l.month) and _nb.month == _l.month:
    MON = MON[:-1]


def sched39(first, mends_, months):
    out = [(first, LUMP0_39)]
    nfeb = 0
    for k in range(84):
        a = MON0 + MON_STEP * (k // 12)
        if months[k] == 2:
            a += INC0 + (INC7 - INC0) * nfeb / 6
            nfeb += 1
        out.append((mends_[k], a))
    return out


WINS = []
for s in range(len(MON) - 84 + 1):
    ms = MON[s:s + 84]
    WINS.append({'start': f"{ms[0][0]}-{ms[0][1]:02d}", 'i0': ms[0][2], 'e': ms[-1][3], 'sch': sched39(ms[0][2], [m[3] for m in ms], [m[1] for m in ms])})
PRIN39 = sum(a for _, a in WINS[0]['sch'])


def win_end(cv, w, off=0):
    return sum(a * cv[w['e'] - off] / cv[i - off] for i, a in w['sch'] if cv[i - off] > 0)


# ================================================================ 부트스트랩 (40-추가 설정 · s=1.0 · 35억 → need 9.58억)
def boot_one(pid):
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    e33 = EVB[2033]
    n = e33 + 2
    adj, close, hy, rt = adj[:n], close[:n], hy[:n], rt[:n]
    c = {1: synth(adj, rt, 1), 2: synth(adj, rt, 2)}
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    sc = sched_for(1.0, BM, K0)
    sig = {'bh': [1.0] * n, 'aug': path_signals(close, hy)}
    for kind in ('A', 'B'):
        for P, ab in CELLS:
            tg = ab_state(close, kind, K0, P, ab[0], ab[1])
            sig[ckey(kind, P, ab)] = [tg[0]] + tg[:-1]
    out = {}
    for key, hs in sig.items():
        main = key in ('bh', 'aug') or key.endswith(f"|{BASEC[0]}|{BASEC[1][0]},{BASEC[1][1]}")
        trades = 0 if key == 'bh' else sum(1 for t in range(K0 + 1, e33 + 1) if hs[t] != hs[t - 1])
        for lv in LV:
            r = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, gmode='bh' if key == 'bh' else None,
                    evals=[e33], dd_end=e33 if main else None, l24=L24B if main else None)
            out[f"{key}|{lv}"] = (r['ev'][e33][0], r['mdd'], r['m24'], trades)
    return pid, out


def lkey(ln):
    return ckey(ln, *BASEC) if ln in ('A', 'B') else ln


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 시험: 신호 함수 손 예시
    toy = [10.0] * 5 + [9.0, 9.4, 9.3, 9.2]
    ta = ab_state(toy, 'A', 1, P=3, a=1, b=2)
    tb = ab_state(toy, 'B', 1, P=3, a=1, b=2)
    TEST.append({'what': '손 예시 A (종가 10×5, 9, 9.4, 9.3, 9.2 · 장기 SMA3 · 1/2 크로스 · 선 아래 매수 → 다시 위로 갔다 깨질 때까지 보유)', 'got': ''.join(str(int(x)) for x in ta), 'exp': '111110110'})
    TEST.append({'what': '손 예시 B (같은 종가 · 선 아래라 매수 안 함)', 'got': ''.join(str(int(x)) for x in tb), 'exp': '111110000'})
    # ---------------------------------------------------------------- (1) 거치식 1999-04 ~
    EXPS = {'bh': [1.0] * N, 'aug': EXP}
    for kind in ('A', 'B'):
        for P, ab in CELLS:
            EXPS[ckey(kind, P, ab)] = exp_ab(kind, 0, N - 1, P, ab)
    # 신호 성질 시험(실제 자료 · 기본 칸)
    L200, S5, S20 = rolling_mean(IDX_C, 200), rolling_mean(IDX_C, 5), rolling_mean(IDX_C, 20)
    for kind in ('A', 'B'):
        tg = ab_state(IDX_C, kind, II[0], 200, 5, 20, end=II[N - 1] + 1)
        bad = 0
        for t in range(II[0] + 1, len(tg)):
            if tg[t - 1] == 1 and tg[t] == 0:
                ok = (IDX_C[t - 1] >= L200[t - 1] and IDX_C[t] < L200[t]) if kind == 'A' else IDX_C[t] < L200[t]
            elif tg[t - 1] == 0 and tg[t] == 1:
                ok = (S5[t - 1] <= S20[t - 1] and S5[t] > S20[t]) if kind == 'A' else (S5[t] > S20[t] and IDX_C[t] > L200[t])
            elif tg[t - 1] == 1:
                ok = not ((IDX_C[t - 1] >= L200[t - 1] and IDX_C[t] < L200[t]) if kind == 'A' else IDX_C[t] < L200[t])
            else:
                ok = not ((S5[t - 1] <= S20[t - 1] and S5[t] > S20[t]) if kind == 'A' else (S5[t] > S20[t] and IDX_C[t] > L200[t]))
            bad += 0 if ok else 1
        TEST.append({'what': f"{kind}안 실제 ^NDX 1999-04~ 모든 날 신호 정의 위반 수", 'got': bad, 'exp': 0})
    LUMP = {}
    for key, ex in EXPS.items():
        for lv in LV:
            eq, tr, m = lump(lv, ex)
            LUMP[f"{key}|{lv}"] = {'final': LUMP_ * eq[-1], 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'n': len(tr), 'npy': len(tr) / m['years'], 'tr': tr}
    m0 = metrics(DS, simulate(DS, C1, EXP, COST, None)[0])
    TEST.append({'what': '8월 룰 1배 1999-04 일시금(현금 이자 0) CAGR = 35단계 13.37%', 'got': round(m0['cagr'] * 100, 2), 'exp': 13.37})
    TEST.append({'what': '8월 룰 1배 일시금 MDD = 35단계 −18.4%', 'got': round(m0['mdd'] * 100, 1), 'exp': -18.4})
    print('(1) 완료', elapsed())
    # ---------------------------------------------------------------- (2) 매도 장부 · (3) A안 구멍
    LED, CNT = {}, {}
    for key in ('aug', 'A', 'B'):
        k_ = lkey(key)
        t1, t2 = LUMP[f"{k_}|1"]['tr'], LUMP[f"{k_}|2"]['tr']
        px2 = {d: p for d, a, b, p in t2}
        sells = [(d, p) for d, a, b, p in t1 if b == 0]
        buys = [(d, p) for d, a, b, p in t1 if b == 1]
        rows = []
        for d, p in sells:
            nb_ = next(((bd, bp) for bd, bp in buys if bd > d), None)
            r1 = nb_[1] / p - 1 if nb_ else None
            r2 = px2[nb_[0]] / px2[d] - 1 if nb_ else None
            lab = lambda r: '진행 중' if r is None else ('좋은 매도' if r <= -0.05 else ('가짜' if r >= 0.05 else '본전'))
            rows.append({'sell': str(d), 'buy': str(nb_[0]) if nb_ else None, 'r1': r1, 'r2': r2, 'j1': lab(r1), 'j2': lab(r2)})
        LED[key] = rows
        CNT[key] = {f"j{lv}": {j: sum(1 for r in rows if r[f'j{lv}'] == j) for j in ('좋은 매도', '본전', '가짜', '진행 중')} for lv in LV}
    HOLE = []
    tr1 = LUMP[f"{lkey('A')}|1"]['tr']
    di = {d: i for i, d in enumerate(DS)}
    for x, (d, a, b, p) in enumerate(tr1):
        if b != 1:
            continue
        k = di[d]
        s = II[k - 1]
        if not (IDX_C[s] < L200[s]):
            continue
        k2 = next((di[d2] for d2, a2, b2, p2 in tr1[x + 1:] if b2 == 0), N - 1)
        row = {'buy': str(d), 'sig': str(DS[k - 1]), 'gap200': IDX_C[s] / L200[s] - 1, 'until': str(DS[k2]), 'open': k2 == N - 1 and not any(b2 == 0 for _, _, b2, _ in tr1[x + 1:])}
        for lv in LV:
            cv = CV[lv]
            j = min(range(k, k2 + 1), key=lambda t: cv[t])
            row[f'dd{lv}'] = cv[j] / cv[k] - 1
            row[f'low{lv}'] = str(DS[j])
        HOLE.append(row)
    HOLE20 = {lv: [h for h in HOLE if h[f'dd{lv}'] <= -0.20] for lv in LV}
    # ---------------------------------------------------------------- (4) 7년 적립 (39단계 창 · A · B 는 창마다 시작일 무조건 매수)
    WS = WINS[::20] if SAMPLE else WINS
    DCA = {}
    for key in LINES:
        for lv in LV:
            if key in ('bh', 'aug'):
                cv = CV[lv] if key == 'bh' else simulate(DS, CV[lv], EXP, COST, CASH_D)[0]
                ends = [win_end(cv, w) for w in WS]
            else:
                ends = []
                for w in WS:
                    ex = exp_ab(key, w['i0'], w['e'])
                    cv = simulate(DS[w['i0']:w['e'] + 1], CV[lv][w['i0']:w['e'] + 1], ex, COST, CASH_D[w['i0']:w['e'] + 1])[0]
                    ends.append(win_end(cv, w, off=w['i0']))
            k = min(range(len(ends)), key=lambda i: ends[i])
            DCA[f"{key}|{lv}"] = {'worst': ends[k], 'worst_start': WS[k]['start'], 'p10': q(ends, .1), 'p50': q(ends, .5), 'below': sum(1 for v in ends if v < PRIN39) / len(ends), 'n': len(ends)}
    if not SAMPLE:
        j39 = _json.load(open(BASE / 'STAGE39_result.json', encoding='utf-8'))['hist']
        for key, lv, ln in (('bh', 1, '①'), ('aug', 1, '②'), ('bh', 2, '③'), ('aug', 2, '④')):
            for f in ('worst', 'p10', 'p50'):
                TEST.append({'what': f"(4) {NAME[key]} {lv}배 {f} = 39단계 {ln}", 'got': DCA[f"{key}|{lv}"][f] / 1e8, 'exp': j39[ln][f] / 1e8})
    print('(4) 완료', elapsed())
    # ---------------------------------------------------------------- (7) 실물 2006-07 ~ (QLD · QQQ 실제 수정종가)
    i07 = bisect_left(DS, D(2006, 7, 1))
    qd, qa = A_['QLD'].dates, A_['QLD'].adj
    qmap = dict(zip(qd, qa))
    QLDC = [qmap.get(d) for d in DS]
    assert all(x is not None for x in QLDC[i07:]), 'QLD 날짜 빠짐'
    REAL = {}
    for key in LINES:
        if key == 'bh':
            ex = [1.0] * (N - i07)
        elif key == 'aug':
            ex = EXP[i07:]
        else:
            ex = exp_ab(key, i07, N - 1)
        row = {}
        for tag, curve in (('qqq', ADJ), ('syn1', C1), ('qld', QLDC), ('syn2', C2)):
            row[tag] = lump(1, ex, i07, N - 1, curve=list(curve[:i07]) + list(curve[i07:]) if tag != 'qld' else [0.0] * i07 + QLDC[i07:])[2]
        REAL[key] = {t: {'cagr': m['cagr'], 'mdd': m['mdd']} for t, m in row.items()}
        REAL[key]['d1'] = row['syn1']['cagr'] - row['qqq']['cagr']
        REAL[key]['d2'] = row['syn2']['cagr'] - row['qld']['cagr']
    print('(7) 완료', elapsed())
    # ---------------------------------------------------------------- (5) · (6) 부트스트랩
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot_one, range(NB), chunksize=8))
    else:
        BR = dict(boot_one(i) for i in range(NB))
    print('부트스트랩', NB, elapsed())
    PRIN40 = LUMP0 + sum(contrib_amounts(1.0, range(84)))
    BT = {}
    for key in BR[0]:
        xs = [BR[i][key] for i in range(NB)]
        v = [x[0] for x in xs]
        BT[key] = {'succ': sum(1 for x in v if x >= NEED35) / NB, 'below': sum(1 for x in v if x < PRIN40) / NB, 'p10': q(v, .1), 'p50': q(v, .5),
                   'mdd50': q([x[1] for x in xs], .5), 'l24': sum(1 for x in xs if x[2] < -0.30) / NB, 'tpy': sum(x[3] for x in xs) / NB / 7}
    if not SAMPLE:
        j40 = _json.load(open(BASE / 'STAGE40_ADD_result.json', encoding='utf-8'))['table']
        for lv, M in ((1, 'M1'), (2, 'M3')):
            TEST.append({'what': f"(5) 8월 룰 {lv}배 도달 = 40-추가 35억 {M} s=1", 'got': BT[f"aug|{lv}"]['succ'], 'exp': j40[f"35억|{M}|1.0"]['succ']})
            TEST.append({'what': f"(5) 8월 룰 {lv}배 원금 아래 = 40-추가 {M}", 'got': BT[f"aug|{lv}"]['below'], 'exp': j40[f"35억|{M}|1.0"]['below']})
        raw = _json.load(open(BASE / 'STAGE40_raw.json', encoding='utf-8'))['boot']
        TEST.append({'what': '(5) 무지성 1배 도달 = 40단계 M4 35억', 'got': BT['bh|1']['succ'], 'exp': sum(1 for b in raw if b['main']['M4|1.0']['v'][0] >= NEED35) / len(raw)})
        j41 = _json.load(open(BASE / 'STAGE41_result.json', encoding='utf-8'))['D']
        TEST.append({'what': '(5) 8월 룰 1배 마지막 24개월 −30% = 41단계 S0 s=1', 'got': BT['aug|1']['l24'], 'exp': j41['S0|1.0']['l24']})
    for t in TEST:
        if isinstance(t['exp'], str):
            t['ok'] = t['got'] == t['exp']
        else:
            t['ok'] = abs(t['got'] - t['exp']) <= 1e-9 + (0.005 if isinstance(t['exp'], float) and abs(t['exp']) > 1 else 0)
    # ---------------------------------------------------------------- 판정 (사전 등록)
    GRID = {}
    for kind in ('A', 'B'):
        for lv in LV:
            for P, ab in CELLS:
                k_ = ckey(kind, P, ab)
                GRID[f"{k_}|{lv}"] = {'calmar': LUMP[f"{k_}|{lv}"]['calmar'], 'succ': BT[f"{k_}|{lv}"]['succ']}
    JD = {}
    for lv in LV:
        base = BT[f"aug|{lv}"]
        for kind in ('A', 'B'):
            b_ = BT[f"{lkey(kind)}|{lv}"]
            da = b_['succ'] - base['succ']
            db = b_['below'] - base['below']
            rc = DCA[f"{kind}|{lv}"]['worst'] / DCA[f"aug|{lv}"]['worst']
            nd = sum(1 for P, ab in CELLS if GRID[f"{ckey(kind, P, ab)}|{lv}"]['succ'] - base['succ'] >= 0.05 - 1e-12)
            ok = {'a': da >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'c': rc >= 0.90 - 1e-12, 'd': nd >= 7}
            JD[f"{kind}|{lv}"] = {'da': da, 'db': db, 'rc': rc, 'nd': nd, 'ok': ok, 'adopt': all(ok.values())}
    ox = lambda b: 'O' if b else 'X'

    def jline(lv):
        parts = []
        for kind in ('A', 'B'):
            j = JD[f"{kind}|{lv}"]
            parts.append(f"{kind}안 {'채택' if j['adopt'] else '기각'}(a 도달 {j['da']*100:+.1f}%p {ox(j['ok']['a'])} · b 원금손실 {j['db']*100:+.1f}%p {ox(j['ok']['b'])} · "
                         f"c 최악 {j['rc']*100:.2f}% {ox(j['ok']['c'])} · d 격자 {j['nd']}/9 {ox(j['ok']['d'])})")
        return f"{lv}배: " + ' · '.join(parts)
    JL = {lv: jline(lv) for lv in LV}
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    pp0 = lambda v: f"{v*100:.1f}%"
    eok = lambda v: f"{v/1e8:.2f}"
    rp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    L = [f"# 42단계. 200일선 이탈 즉시 매도 + 5/20 골든크로스 매수 검증", '',
         f"**판정 {JL[1]}**", '', f"**판정 {JL[2]}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 부트스트랩 {NB}경로 · 7년 적립 {len(WS)}창 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 8개 비교표', '',
         '(1) 거치식 1999-04-01 ~ 끝 · 1억 · 왕복 0.1% · 현금 중 달러 발행어음 / (4) 7년 적립 39단계 창(원금 5.67억) / (5) 세후 부트스트랩 40-추가 설정(s=1.0 · 35억 → need 9.58억 · 원금 5.72억)', '',
         '| 배율 | 줄 | 1억 → | CAGR | MDD | Calmar | 매매(연) | (4) 최악(시작월) | (4) 하위 10% | (4) 중앙 | (5) **도달** | (5) 원금 손실 | (5) 마지막 24개월 −30% | (5) 7년 최대 낙폭 중앙 | (5) 연 매매 |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for lv in LV:
        for ln in LINES:
            k_ = lkey(ln)
            a, d_, b_ = LUMP[f"{k_}|{lv}"], DCA[f"{ln}|{lv}"], BT[f"{k_}|{lv}"]
            L.append(f"| {lv}배 | {NAME[ln]} | {a['final']/1e8:.1f}억 | {pc_(a['cagr'])} | {pc_(a['mdd'])} | **{a['calmar']:.2f}** | {a['n']}회({a['npy']:.1f}) | {eok(d_['worst'])}({d_['worst_start']}) | {eok(d_['p10'])} | {eok(d_['p50'])} | "
                     f"**{pp0(b_['succ'])}** | {pp0(b_['below'])} | {pp0(b_['l24'])} | {pc_(b_['mdd50'])} | {b_['tpy']:.1f} |")
    L += ['', '예 출력(지시문 형식):', '']
    for lv in LV:
        for ln in LINES:
            a = LUMP[f"{lkey(ln)}|{lv}"]
            L.append(f"- {lv}배 {NAME[ln][2:]} | 1억→{a['final']/1e8:.1f}억 | CAGR {pc_(a['cagr'])} | MDD {pc_(a['mdd'])} | Calmar {a['calmar']:.2f} | 매매 {a['n']}회(연 {a['npy']:.1f}회)")
    L += ['', '판정 칸 (같은 배율의 8월 룰 대비 · a 도달 +5%p 이상 · b 원금손실 +2%p 이하 · c 7년 적립 최악 90% 이상 · d 격자 9칸 중 7칸 이상 a):', '',
          '| 배율 | 안 | a 도달 차 | b 원금손실 차 | c 최악 비율 | d 격자 a 충족 | 판정 |', '|---|---|---|---|---|---|---|']
    for lv in LV:
        for kind in ('A', 'B'):
            j = JD[f"{kind}|{lv}"]
            L.append(f"| {lv}배 | {kind}안 | {j['da']*100:+.1f}%p {ox(j['ok']['a'])} | {j['db']*100:+.1f}%p {ox(j['ok']['b'])} | {j['rc']*100:.2f}% {ox(j['ok']['c'])} | {j['nd']}/9 {ox(j['ok']['d'])} | **{'채택' if j['adopt'] else '기각'}** |")
    L += ['', '## (2) 매도 건별 장부 (거치식 1999-04~ · 매도 체결일 → 다음 재매수 체결일 · 재매수가 ÷ 매도가 − 1)', '',
          '판정 = 1배(QQQ 총수익) 가격 기준: 좋은 매도 ≤ −5% · 본전 ±5% 안 · 가짜 ≥ +5%. 2배 열은 합성 2배 가격(같은 날).', '',
          '| 룰 | 매도 | 좋은 매도 / 본전 / 가짜 / 진행 중 (1배 가격) | 같은 셈 (2배 가격) |', '|---|---|---|---|']
    for key in ('aug', 'A', 'B'):
        c1_, c2_ = CNT[key]['j1'], CNT[key]['j2']
        L.append(f"| {NAME[key]} | {len(LED[key])} | {c1_['좋은 매도']} / {c1_['본전']} / {c1_['가짜']} / {c1_['진행 중']} | {c2_['좋은 매도']} / {c2_['본전']} / {c2_['가짜']} / {c2_['진행 중']} |")
    for key in ('A', 'B'):
        L += ['', f"### {NAME[key]} 장부 ({len(LED[key])}건)", '']
        for r in LED[key]:
            L.append(f"- {r['sell']} 매도 → " + (f"{r['buy']} 재매수" if r['buy'] else '재매수 없음(자료 끝)') + f", {rp(r['r1'])} → {r['j1']} (2배 {rp(r['r2'])} → {r['j2']})")
    L += ['', '## (3) A안 구멍 — 200일선 아래에서 매수 후, 매도 신호 없이 매수가 대비 −20% 이상', '',
          f"A안 매수 {sum(1 for x in LUMP[lkey('A') + '|1']['tr'] if x[2] == 1)}건 중 신호일 ^NDX 종가가 200일선 아래였던 매수 {len(HOLE)}건. 그중 −20% 이상: 1배 **{len(HOLE20[1])}건** · 2배 **{len(HOLE20[2])}건**.", '',
          '| 매수 체결 | 신호일 200일선 대비 | 다음 매도 체결(또는 끝) | 1배 최대 하락(최저일) | 2배 최대 하락(최저일) |', '|---|---|---|---|---|']
    for h in HOLE:
        if h['dd2'] <= -0.20:
            L.append(f"| {h['buy']} | {pc_(h['gap200'])} | {h['until']}{' (보유 중)' if h['open'] else ''} | {'**' if h['dd1'] <= -0.2 else ''}{pc_(h['dd1'])}{'**' if h['dd1'] <= -0.2 else ''} ({h['low1']}) | **{pc_(h['dd2'])}** ({h['low2']}) |")
    L += ['', '## (6) 견고성 — 장기선 × 단기쌍 9칸 (거치식 Calmar · 부트스트랩 도달)', '']
    for kind in ('A', 'B'):
        for lv in LV:
            base = BT[f"aug|{lv}"]['succ']
            L += [f"**{kind}안 {lv}배** (8월 룰 도달 {pp0(base)} · a 문턱 {pp0(base + 0.05)})", '', '| 장기선 \\ 단기쌍 | ' + ' | '.join(f"({a},{b})" for a, b in PAIRS) + ' |', '|---|---|---|---|']
            for P in LONGS:
                cells = []
                for ab in PAIRS:
                    g = GRID[f"{ckey(kind, P, ab)}|{lv}"]
                    cells.append(f"Calmar {g['calmar']:.2f} · 도달 {pp0(g['succ'])} {ox(g['succ'] - base >= 0.05 - 1e-12)}")
                L.append(f"| {P} | " + ' | '.join(cells) + ' |')
            L.append('')
    L += ['## (7) 실물 확인 — 2006-07 ~ 실제 QQQ · QLD 수정종가 vs 합성', '', '| 줄 | QQQ 실제 CAGR · MDD | 합성 1배 | 차(합성 − 실제) | QLD 실제 CAGR · MDD | 합성 2배 | 차(합성 − 실제) | 1%p 이내 |', '|---|---|---|---|---|---|---|---|']
    for ln in LINES:
        r = REAL[ln]
        L.append(f"| {NAME[ln]} | {pc_(r['qqq']['cagr'])} · {pc_(r['qqq']['mdd'])} | {pc_(r['syn1']['cagr'])} · {pc_(r['syn1']['mdd'])} | {r['d1']*100:+.2f}%p | {pc_(r['qld']['cagr'])} · {pc_(r['qld']['mdd'])} | "
                 f"{pc_(r['syn2']['cagr'])} · {pc_(r['syn2']['mdd'])} | {r['d2']*100:+.2f}%p | {ox(abs(r['d2']) <= 0.01)} |")
    L += ['', '## 제가 정한 것', '',
          '1. **첫 진입**: 시작일 종가에 무조건 보유, 신호는 다음 거래일부터 판단. 거치식 = 1999-04-01, 7년 적립 = **창마다 그 창 시작일**(창마다 새로 시작), 부트스트랩 = 적립 시작일(K0), 실물 = 2006-07-03. 8월 룰 · 무지성은 이전 단계 그대로(8월 룰은 시작일에 방어 중이면 현금).',
          '2. **이평선 계산**: ^NDX 종가 단순평균. 신호는 ^NDX 거래일에서 판단해 QQQ 달력으로 옮김(34단계 Cal 과 같은 방식). 판단은 "정해진 상태"(체결 전 포함) 기준 — 매도 신호 다음 날은 이미 현금으로 보고 매수 조건을 봄.',
          '3. **(2) 판정 가격** = 1배(QQQ 총수익 = 합성 1배와 같음) 매도 체결가 · 재매수 체결가. 2배 가격 기준 셈도 따로 적음.',
          '4. **(3) 구멍**: "200일선 아래에서 매수" = 매수 신호일(골든크로스 날) ^NDX 종가 < 200일선. 하락폭 = 매수 체결가 대비 그 뒤 다음 매도 체결일(없으면 자료 끝)까지 최저. 표는 2배 기준 −20% 이상인 것을 모두 적고 1배 −20% 이상은 굵게.',
          '5. **(5)** 무지성 2배 = 40단계 M3 계산기에 항상 보유. A · B 2배 = 40단계 M3(2배 100% · 내리막 없음)에 신호만 바꿈. 마지막 24개월 = 2032-01 ~ 2033-12 돈 흐름 반영 낙폭 < −30%(41단계와 같음).',
          '6. **(6) 격자**: 장기선 = 매도 · 매수에 쓰는 200일선 자리, 단기쌍 = 골든크로스 (단기, 장기). 도달은 (5)와 같은 계산(1배는 1배끼리 · 2배는 2배끼리), d 는 그 칸 도달 − 8월 룰(기본) 도달 ≥ +5%p.',
          '7. **(7)** QLD 는 2006-06-21 상장 → 2006-07-03 부터. 같은 신호 · 같은 비용 · 같은 발행어음. 1%p 판정은 2배(QLD vs 합성 2배)에만.', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.4g}'} | {e_ if isinstance(e_, str) else f'{e_:.4g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE / ('STAGE42_sample.md' if SAMPLE else 'STAGE42_ma200_gc.md')
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'judge_line': JL, 'judge': JD, 'test': TEST, 'lump': {k: {kk: vv for kk, vv in v.items() if kk != 'tr'} for k, v in LUMP.items()},
                    'dca': DCA, 'boot': BT, 'grid': GRID, 'ledger': LED, 'ledger_count': CNT, 'hole': HOLE, 'real': REAL, 'need': NEED35, 'prin39': PRIN39, 'prin40': PRIN40},
                   open(BASE / 'STAGE42_ma200_gc.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JL[1])
    print(JL[2])
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
