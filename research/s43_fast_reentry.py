# -*- coding: utf-8 -*-
"""43단계. 매도는 8월 룰 그대로, 매수만 빠르게 — M0(8월 룰) vs M1 골든크로스 · M2 GC+200일선 위 · M3 200일선 위 5일 × h1(HY 해소 20일 유지) · h0(HY 무시 · 매수 뒤 새로 5일이면 매도)
엔진 · 비용 · 세금 · 적립 · 방어자산은 42단계(= 39 · 40 · 40-추가) 그대로. 새로 만든 것은 fr_state(매수 신호 + 체결일부터 다시 세는 매도) 하나. 측정만.
사용: py -3.11 -B s43_fast_reentry.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s42_ma200_gc import *
from s42_ma200_gc import bisect_left

BASE_DIR = BASE
BUYS = ['M1', 'M2', 'M3']
HM = ['h1', 'h0']
CELLS6 = [f"{m}-{h}" for m in BUYS for h in HM]
ROWS = ['M0'] + CELLS6
PAIRS = [(3, 15), (5, 20), (10, 30)]
NSS = [10, 15, 20]
BASE = ((5, 20), 15)
GRIDC = [(ab, ns) for ns in NSS for ab in PAIRS]
DESC = {'M0': '8월 룰 매수(위 15일 · HY 해소 20일)', 'M1': '5/20 골든크로스 난 날', 'M2': 'SMA5>SMA20 이고 종가>SMA200 처음', 'M3': '종가>SMA200 5일 연속'}
SEG = [('앞', D(1999, 4, 1), D(2006, 6, 30)), ('뒤', D(2006, 7, 1), None)]


def gkey(cell, ab, ns):
    return f"{cell}|{ab[0]},{ab[1]}|{ns}"


def runs(flags):
    out, k = [], 0
    for f in flags:
        k = k + 1 if f else 0
        out.append(k)
    return out


def prep(close, hyv, a, b):
    """한 달력 위 입력: 종가 · SMA200 · SMA a/b · 아래 연속 · 위 연속 · 골든크로스 · HY 원조건 연속(d=1) · HY 상태(5/20 · d=1)."""
    L_ = rolling_mean(close, 200)
    sa, sb = rolling_mean(close, a), rolling_mean(close, b)
    below = [L_[i] is not None and close[i] < L_[i] for i in range(len(close))]
    above = [L_[i] is not None and close[i] > L_[i] for i in range(len(close))]
    gcs = [sa[i] is not None and sb[i] is not None and sa[i] > sb[i] for i in range(len(close))]
    gcx = [i > 0 and gcs[i] and sb[i - 1] is not None and sa[i - 1] <= sb[i - 1] for i in range(len(close))]
    return {'below': below, 'above': above, 'brun': runs(below), 'arun': runs(above), 'gcs': gcs, 'gcx': gcx}


def prep_hy(hyv):
    raw = hy_raw_arr(hyv, CUR7['win'], CUR7['margin'], CUR7['lag'])
    raw = [False] * HYLAG + raw[:-HYLAG]
    st = hy_states_arr(hyv, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    st = [False] * HYLAG + st[:-HYLAG]
    return runs(raw), st


def fr_state(P, H, buy, hm, s0, h_init, ns=15, end=None, ev=None):
    """P = 지수 입력(prep · 같은 달력), H = (HY 원조건 연속, HY 상태). t ≤ s0 은 h_init. 보유 중: 아래 연속(매수 체결일부터 다시 셈) ≥ ns → 매도,
    HY: h1 = HY 상태 켜짐 · h0 = HY 원조건 연속(매수 체결일부터) ≥ 5. 현금 중: 매수 신호(h1 은 HY 상태 꺼짐일 때만)."""
    n = len(P['below']) if end is None else end
    rrun, hst = H
    tg = [h_init] * n
    h = h_init
    sx = -10 ** 9
    for t in range(s0 + 1, n):
        if h:
            k = t - sx + 1
            ma = min(P['brun'][t], k) >= ns
            hy = hst[t] if hm == 'h1' else min(rrun[t], k) >= CUR7['ne']
            if ma or hy:
                h = 0.0
                if ev is not None:
                    ev.append((t, 0, 'ma' if ma else 'hy'))
        else:
            if buy == 'M1':
                ok = P['gcx'][t]
            elif buy == 'M2':
                ok = P['gcs'][t] and P['above'][t]
            else:
                ok = P['arun'][t] >= 5
            if ok and (hm == 'h0' or not hst[t]):
                h = 1.0
                sx = t + 1
                if ev is not None:
                    ev.append((t, 1, P['below'][t]))
        tg[t] = h
    return tg


# ================================================================ 실제 자료: 지수 달력 계산 → QQQ 달력으로
HYD_R = prep_hy(hv)
PIX = {ab: prep(IDX_C, None, *ab) for ab in PAIRS}


def to_q(P):
    return {k: [v[II[t]] if II[t] >= 0 else (0 if k in ('brun', 'arun') else False) for t in range(N)] for k, v in P.items()}


PQ = {ab: to_q(P) for ab, P in PIX.items()}
HI = CQ.hi
HQ = ([HYD_R[0][HI[t]] if HI[t] >= 0 else 0 for t in range(N)], [HYD_R[1][HI[t]] if HI[t] >= 0 else False for t in range(N)])
L200Q = [rolling_mean(IDX_C, 200)[II[t]] for t in range(N)]


def exp_fr(cell, i0, i1, ab=(5, 20), ns=15, ev=None):
    buy, hm = cell.split('-')
    tg = fr_state(PQ[ab], HQ, buy, hm, i0, EXP[i0], ns, end=i1 + 1, ev=ev)
    return tg[i0:i1 + 1]


def seg_metrics(eq, a, b):
    i0 = bisect_left(DS, a)
    i1 = N - 1 if b is None else bisect_right(DS, b) - 1
    m = metrics(DS[i0:i1 + 1], [v / eq[i0] for v in eq[i0:i1 + 1]])
    return {'cagr': m['cagr'], 'mdd': m['mdd'], 'from': str(DS[i0]), 'to': str(DS[i1])}


# ================================================================ 부트스트랩 (42단계와 같은 설정)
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
    hs0 = path_signals(close, hy)
    ex0 = hs0[1:] + [hs0[-1]]
    Hp = prep_hy(hy)
    Pp = {ab: prep(close, None, *ab) for ab in PAIRS}
    sig = {'M0': hs0}
    for cell in CELLS6:
        buy, hm = cell.split('-')
        for ab, ns in GRIDC:
            tg = fr_state(Pp[ab], Hp, buy, hm, K0 - 1, ex0[K0 - 1], ns)
            sig[gkey(cell, ab, ns)] = [tg[0]] + tg[:-1]
    out = {}
    for key, hs in sig.items():
        main = key == 'M0' or key.endswith(f"|{BASE[0][0]},{BASE[0][1]}|{BASE[1]}")
        trades = sum(1 for t in range(K0 + 1, e33 + 1) if hs[t] != hs[t - 1])
        for lv in LV:
            r = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, evals=[e33], dd_end=e33 if main else None, l24=L24B if main else None)
            out[f"{key}|{lv}"] = (r['ev'][e33][0], r['mdd'], r['m24'], trades)
    return pid, out


def mkey(row):
    return row if row == 'M0' else gkey(row, *BASE)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 시험: 손 예시
    # 종가: 200일선 대신 길이 3 을 쓸 수 없어(prep 은 200 고정) → fr_state 를 직접 입력으로 시험
    toyP = {'below': [0, 0, 1, 1, 1, 1, 0, 0, 0, 0], 'above': [1, 1, 0, 0, 0, 0, 1, 1, 1, 1], 'gcs': [1, 1, 0, 0, 1, 1, 1, 1, 1, 1], 'gcx': [0, 0, 0, 0, 1, 0, 0, 0, 0, 0]}
    toyP['brun'], toyP['arun'] = runs(toyP['below']), runs(toyP['above'])
    toyH = ([0] * 10, [False] * 10)
    t1 = fr_state(toyP, toyH, 'M1', 'h1', 0, 1.0, ns=2)
    TEST.append({'what': '손 예시 M1 매도 2일 · 색인 3 매도 · 색인 4(아래) 골든크로스 매수 → 체결일(5)부터 다시 세어 2일째 아래가 없으면 보유', 'got': ''.join(str(int(x)) for x in t1), 'exp': '1110111111'})
    toyP2 = dict(toyP, below=[0, 0, 1, 1, 1, 1, 1, 0, 0, 0], above=[1, 1, 0, 0, 0, 0, 0, 1, 1, 1])
    toyP2['brun'], toyP2['arun'] = runs(toyP2['below']), runs(toyP2['above'])
    t2 = fr_state(toyP2, toyH, 'M1', 'h1', 0, 1.0, ns=2)
    TEST.append({'what': '손 예시 M1 같은데 체결일 5 · 6 이 아래 → 6 종가 신호 · 7 체결 매도(옛 연속 4일을 안 셈)', 'got': ''.join(str(int(x)) for x in t2), 'exp': '1110110000'})
    toyH2 = ([0, 0, 0, 1, 2, 3, 4, 5, 6, 7], [False, False, False, False, False, False, False, True, True, True])
    t3 = fr_state(dict(toyP, below=[0] * 10, above=[1] * 10, brun=[0] * 10, arun=list(range(1, 11))), toyH2, 'M3', 'h0', 0, 0.0, ns=15)
    TEST.append({'what': '손 예시 M3-h0 현금 시작 · 위 5일(색인 4) 매수 · HY 원조건 체결일(5)부터 5일 연속(5~9) → 9 신호 매도', 'got': ''.join(str(int(x)) for x in t3), 'exp': '0000111110'})
    # ---------------------------------------------------------------- (1) 거치식 · (2) 구간
    EXPS = {'M0': EXP}
    EVS = {}
    for cell in CELLS6:
        for ab, ns in GRIDC:
            ev = [] if (ab, ns) == BASE else None
            EXPS[gkey(cell, ab, ns)] = exp_fr(cell, 0, N - 1, ab, ns, ev=ev)
            if ev is not None:
                EVS[cell] = ev
    LUMP = {}
    for key, ex in EXPS.items():
        for lv in LV:
            eq, tr, m = lump(lv, ex)
            row = {'final': LUMP_ * eq[-1], 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'n': len(tr), 'npy': len(tr) / m['years'], 'tr': tr}
            if key == 'M0' or key in (mkey(c) for c in CELLS6):
                row['seg'] = {s: seg_metrics(eq, a, b) for s, a, b in SEG}
            LUMP[f"{key}|{lv}"] = row
    j42 = _json.load(open(BASE_DIR / 'STAGE42_ma200_gc.json', encoding='utf-8')) if not SAMPLE else None
    if j42:
        for lv in LV:
            TEST.append({'what': f"M0 {lv}배 거치식 최종 = 42단계 8월 룰(억)", 'got': LUMP[f"M0|{lv}"]['final'] / 1e8, 'exp': j42['lump'][f"aug|{lv}"]['final'] / 1e8})
    # 7단계 15/B=5 참고(비용 0 · 이자 0 · QQQ)
    m7 = metrics(DS, simulate(DS, ADJ, EXPS[mkey('M3-h1')], 0.0, None)[0])
    REF7 = {'calmar': m7['cagr'] / abs(m7['mdd']), 'mdd': m7['mdd'], 'cagr': m7['cagr']}
    print('(1) 완료', elapsed())
    # ---------------------------------------------------------------- (3) 매도 장부
    LEDC = {}
    for row in ROWS:
        k_ = mkey(row)
        t1_, t2_ = LUMP[f"{k_}|1"]['tr'], LUMP[f"{k_}|2"]['tr']
        px2 = {d: p for d, a, b, p in t2_}
        sells = [(d, p) for d, a, b, p in t1_ if b == 0]
        buys = [(d, p) for d, a, b, p in t1_ if b == 1]
        cnt = {lv: {'좋은 매도': 0, '본전': 0, '가짜': 0, '진행 중': 0} for lv in LV}
        for d, p in sells:
            nb_ = next(((bd, bp) for bd, bp in buys if bd > d), None)
            for lv, r in ((1, nb_[1] / p - 1 if nb_ else None), (2, px2[nb_[0]] / px2[d] - 1 if nb_ else None)):
                cnt[lv]['진행 중' if r is None else ('좋은 매도' if r <= -0.05 else ('가짜' if r >= 0.05 else '본전'))] += 1
        LEDC[row] = {'n': len(sells), 'cnt': cnt}
        if row != 'M0':
            ev = EVS[row]
            rows15 = []
            for x, (t, kind, info) in enumerate(ev):
                if kind == 1 and info:
                    nx = next(((tt, kk, ii_) for tt, kk, ii_ in ev[x + 1:] if kk == 0), None)
                    if nx and nx[2] == 'ma' and nx[0] + 1 < N and t + 1 < N:
                        b_, s_ = t + 1, nx[0] + 1
                        rows15.append({'buy': str(DS[b_]), 'sell': str(DS[s_]), 'r1': C1[s_] / C1[b_] - 1, 'r2': C2[s_] / C2[b_] - 1})
            nbelow = sum(1 for t, kind, info in ev if kind == 1 and info)
            LEDC[row].update({'below_buys': nbelow, 'r15': rows15, 'r15_n': len(rows15),
                              'r15_avg1': sum(r['r1'] for r in rows15) / len(rows15) if rows15 else None, 'r15_avg2': sum(r['r2'] for r in rows15) / len(rows15) if rows15 else None})
    # ---------------------------------------------------------------- (4) 7년 적립 (39 창 · 창마다 그 창 시작일의 8월 룰 상태로 시작)
    WS = WINS[::20] if SAMPLE else WINS
    DCA = {}
    for row in ROWS:
        for lv in LV:
            if row == 'M0':
                cv = simulate(DS, CV[lv], EXP, COST, CASH_D)[0]
                ends = [win_end(cv, w) for w in WS]
            else:
                ends = []
                for w in WS:
                    ex = exp_fr(row, w['i0'], w['e'])
                    cv = simulate(DS[w['i0']:w['e'] + 1], CV[lv][w['i0']:w['e'] + 1], ex, COST, CASH_D[w['i0']:w['e'] + 1])[0]
                    ends.append(win_end(cv, w, off=w['i0']))
            k = min(range(len(ends)), key=lambda i: ends[i])
            DCA[f"{row}|{lv}"] = {'worst': ends[k], 'worst_start': WS[k]['start'], 'p10': q(ends, .1), 'p50': q(ends, .5), 'n': len(ends)}
    if j42:
        for lv in LV:
            for f in ('worst', 'p10', 'p50'):
                TEST.append({'what': f"(4) M0 {lv}배 {f} = 42단계 8월 룰", 'got': DCA[f"M0|{lv}"][f] / 1e8, 'exp': j42['dca'][f"aug|{lv}"][f] / 1e8})
    print('(4) 완료', elapsed())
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
    if j42:
        for lv in LV:
            for f in ('succ', 'below', 'l24'):
                TEST.append({'what': f"(5) M0 {lv}배 {f} = 42단계 8월 룰", 'got': BT[f"M0|{lv}"][f], 'exp': j42['boot'][f"aug|{lv}"][f]})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= 1e-9 + (0.005 if isinstance(t['exp'], float) and abs(t['exp']) > 1 else 0)
    # ---------------------------------------------------------------- 판정 (사전 등록 · 같은 배율 M0 대비)
    GRID = {f"{gkey(c, ab, ns)}|{lv}": {'calmar': LUMP[f"{gkey(c, ab, ns)}|{lv}"]['calmar'], 'succ': BT[f"{gkey(c, ab, ns)}|{lv}"]['succ']}
            for c in CELLS6 for ab, ns in GRIDC for lv in LV}
    JD = {}
    for c in CELLS6:
        for lv in LV:
            b0, b_ = BT[f"M0|{lv}"], BT[f"{mkey(c)}|{lv}"]
            da, db = b_['succ'] - b0['succ'], b_['below'] - b0['below']
            rc = DCA[f"{c}|{lv}"]['worst'] / DCA[f"M0|{lv}"]['worst']
            dm = LUMP[f"{mkey(c)}|{lv}"]['seg']['앞']['mdd'] - LUMP[f"M0|{lv}"]['seg']['앞']['mdd']
            ne = sum(1 for ab, ns in GRIDC if GRID[f"{gkey(c, ab, ns)}|{lv}"]['succ'] - b0['succ'] >= 0.05 - 1e-12)
            ok = {'a': da >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'c': rc >= 0.90 - 1e-12, 'd': dm >= -0.05 - 1e-12, 'e': ne >= 7}
            JD[f"{c}|{lv}"] = {'da': da, 'db': db, 'rc': rc, 'dm': dm, 'ne': ne, 'ok': ok, 'pass': all(ok.values())}
    ADOPT = [c for c in CELLS6 if JD[f"{c}|1"]['pass'] and JD[f"{c}|2"]['pass']]
    ox = lambda b: 'O' if b else 'X'
    JLINE = ('채택: ' + ' · '.join(ADOPT) if ADOPT else '기각') + ' — 6칸 ' + ' · '.join(
        f"{c} {'채택' if c in ADOPT else '기각'}(1배 {''.join(k for k, v in JD[f'{c}|1']['ok'].items() if not v) or '통과'} 탈락 / 2배 {''.join(k for k, v in JD[f'{c}|2']['ok'].items() if not v) or '통과'} 탈락)"
        for c in CELLS6)
    JLINE = JLINE.replace('통과 탈락', '모두 통과')
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    eok = lambda v: f"{v/1e8:.2f}"
    rp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    nm = lambda r: f"M0 {DESC['M0']}" if r == 'M0' else f"{r} ({DESC[r[:2]]} · {'HY 해소 20일 유지' if r.endswith('h1') else 'HY 무시 · 새로 5일 매도'})"
    L = ['# 43단계. 매도는 8월 룰 그대로, 매수만 빠르게 — 검증', '', f"**판정: {JLINE}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 부트스트랩 {NB}경로 · 7년 적립 {len(WS)}창 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 이미 있던 "매수만 바꾼 실험"', '',
         '| 단계 | 내용 | 결과 | 이번과 겹침 |', '|---|---|---|---|',
         '| 3 (a)(b) | HY 되돌림 X% · MA 괴리 Y% 조기 복귀 | 기각 · QQQ 2000 MDD −53~−69% | 없음(신호 다름) |',
         '| 5 | 조기 복귀 R10 · 골든크로스 9조합(GC5/50 · 5/100 · 5/200 · 10/… · 20/…) | 20룰 기각 · QQQ GC5/200 2000~02 −71.8% | 없음(5/20 골든크로스는 없었음) |',
         '| 6 · 6R2 | 조기 복귀 + 손절 | 기각 · 후보 2개는 2020 한 번 | 없음 |',
         f"| **7 (3축 15/B)** | 매도 15일 고정 · 복귀 확인 B ∈ {{5, 15, 30, 60}} | B=5: QQQ Calmar **0.36** · MDD −36%(2000~02 되감기) · 기각 | **M3-h1 과 가장 가까움** — 다만 7단계는 MA 상태기계(위 5일이면 MA 경보 해제, 그 뒤 며칠 아래여도 유지) · 비용 0 · 이자 0 · 1배만. 이번 M3-h1 은 \"매수 신호일까지 위 5일 연속\" · 매도는 체결일부터 다시 셈 → 같은 칸 아님. 이번 엔진으로 비용 0 · 이자 0 에 돌리면 Calmar {REF7['calmar']:.2f} · MDD {pc_(REF7['mdd'])} |",
         '| 24-2 | 매수 확인 B1(최근 M일 중 N일) · B2(종가 ≥ 200일선 × (1+X%)) · B3 · B4(위 + N일 수익률) · B5 | 후보 0 · 최근접 B3 X=9 QQQ 0.740 | 없음(골든크로스 · 위 5일 없음) |',
         '| 33 A | 분할 복귀 | 기각 · MDD −36% 이하 | 없음 |',
         '| 42 | 200일선 이탈 즉시 매도 + 5/20 골든크로스 매수(A · B) | 1 · 2배 기각 | 매수는 M1 · M2 와 같으나 매도가 다름 → 같은 칸 없음. M0 = 42단계 8월 룰 값과 시험으로 대조 |', '',
         '→ 정확히 같은 칸이 없어 7칸 모두 계산. M0 는 42단계 8월 룰 숫자와 같음(시험).', '',
         '## 7줄 비교표', '',
         '(1) 거치식 1999-04-01 ~ · 1억 · 왕복 0.1% · 현금 중 달러 발행어음 / (4) 7년 적립 39단계 창(원금 5.67억) / (5) 세후 부트스트랩 40-추가(s=1.0 · need 9.58억)', '',
         '| 배율 | 줄 | 1억 → | CAGR | MDD | Calmar | 연 매매 | (4) 최악(시작월) | (4) 하위 10% | (4) 중앙 | (5) **도달** | (5) 원금 손실 | (5) 마지막 24개월 −30% |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for lv in LV:
        for r in ROWS:
            a, d_, b_ = LUMP[f"{mkey(r)}|{lv}"], DCA[f"{r}|{lv}"], BT[f"{mkey(r)}|{lv}"]
            L.append(f"| {lv}배 | {r} | {a['final']/1e8:.1f}억 | {pc_(a['cagr'])} | {pc_(a['mdd'])} | **{a['calmar']:.2f}** | {a['npy']:.1f} | {eok(d_['worst'])}({d_['worst_start']}) | {eok(d_['p10'])} | {eok(d_['p50'])} | **{pc_(b_['succ'])}** | {pc_(b_['below'])} | {pc_(b_['l24'])} |")
    L += ['', '판정 칸 (같은 배율 M0 대비 · a 도달 +5%p 이상 · b 원금손실 +2%p 이하 · c 7년 적립 최악 90% 이상 · d 앞구간 MDD 가 M0 보다 5%p 넘게 나쁘지 않음 · e 격자 9칸 중 7칸 이상 a):', '',
          '| 칸 | 배율 | a 도달 차 | b 원금손실 차 | c 최악 비율 | d 앞구간 MDD 차 | e 격자 | 그 배율 |', '|---|---|---|---|---|---|---|---|']
    for c in CELLS6:
        for lv in LV:
            j = JD[f"{c}|{lv}"]
            L.append(f"| {c} | {lv}배 | {j['da']*100:+.1f}%p {ox(j['ok']['a'])} | {j['db']*100:+.1f}%p {ox(j['ok']['b'])} | {j['rc']*100:.2f}% {ox(j['ok']['c'])} | {j['dm']*100:+.1f}%p {ox(j['ok']['d'])} | {j['ne']}/9 {ox(j['ok']['e'])} | {'통과' if j['pass'] else '탈락'} |")
    L += ['', '줄 이름: ' + ' · '.join(nm(r) for r in ROWS), '',
          '## (2) 구간 나눠 보기 (같은 거치식 곡선을 1999-04-01 ~ 2006-06-30 / 2006-07-03 ~ 끝으로 자름)', '']
    for lv in LV:
        for r in ROWS:
            s = LUMP[f"{mkey(r)}|{lv}"]['seg']
            L.append(f"- {lv}배 {r} | 앞구간 CAGR {pc_(s['앞']['cagr'])} MDD {pc_(s['앞']['mdd'])} | 뒷구간 CAGR {pc_(s['뒤']['cagr'])} MDD {pc_(s['뒤']['mdd'])}")
    L += ['', '## (3) 매도 장부 (거치식 1999-04~ · 재매수가 ÷ 매도가 − 1 · 좋은 매도 ≤ −5% · 본전 ±5% · 가짜 ≥ +5%)', '',
          '| 줄 | 매도 | 1배 가격: 좋은 / 본전 / 가짜 / 진행 중 | 2배 가격: 같은 셈 | 200일선 아래 매수 | 그중 15일 규칙으로 되판 건 | 건당 평균 손익 1배 · 2배 |', '|---|---|---|---|---|---|---|']
    for r in ROWS:
        x = LEDC[r]
        c1_, c2_ = x['cnt'][1], x['cnt'][2]
        extra = ('0 | — | —' if r == 'M0' else f"{x['below_buys']} | {x['r15_n']} | {rp(x['r15_avg1'])} · {rp(x['r15_avg2'])}")
        L.append(f"| {r} | {x['n']} | {c1_['좋은 매도']} / {c1_['본전']} / {c1_['가짜']} / {c1_['진행 중']} | {c2_['좋은 매도']} / {c2_['본전']} / {c2_['가짜']} / {c2_['진행 중']} | {extra} |")
    L += ['', '200일선 아래 매수 → 15일 규칙 매도 건(매수 체결 → 매도 체결 · 1배 · 2배):', '']
    for r in CELLS6:
        rows15 = LEDC[r]['r15']
        L.append(f"- {r}: " + ('없음' if not rows15 else ' · '.join(f"{x['buy']}→{x['sell']} {rp(x['r1'])}/{rp(x['r2'])}" for x in rows15)))
    L += ['', '## (6) 견고성 — 단기쌍 × 매도 연속일 9칸 (거치식 Calmar · 부트스트랩 도달 · a = M0 +5%p)', '']
    for c in CELLS6:
        for lv in LV:
            b0 = BT[f"M0|{lv}"]['succ']
            L += [f"**{c} {lv}배** (M0 도달 {pc_(b0)})", '', '| 매도 연속일 \\ 단기쌍 | ' + ' | '.join(f"({a},{b})" for a, b in PAIRS) + ' |', '|---|---|---|---|']
            for ns in NSS:
                L.append(f"| {ns} | " + ' | '.join(f"Calmar {GRID[f'{gkey(c, ab, ns)}|{lv}']['calmar']:.2f} · 도달 {pc_(GRID[f'{gkey(c, ab, ns)}|{lv}']['succ'])} {ox(GRID[f'{gkey(c, ab, ns)}|{lv}']['succ'] - b0 >= 0.05 - 1e-12)}" for ab in PAIRS) + ' |')
            L.append('')
    L += ['## 제가 정한 것', '',
          '1. **시작 상태**: M1~M3 도 시작일엔 8월 룰 상태 그대로(방어 중이면 현금) — 매수 방식만 비교하려고. 거치식 1999-04-01 · 7년 적립은 창마다 그 창 시작일 · 부트스트랩은 적립 시작일(K0). 시작일에 보유면 아래 연속은 실제 연속 일수로 셈.',
          '2. **"체결일부터 다시 세기"**: 아래 연속 = min(실제 연속 일수, 매수 체결일부터 날수). 체결일 포함 15일 연속 아래 → 15번째 날 신호 → 16번째 날 종가 매도(지시문 예시와 같음). 위에서 산 경우는 원래 연속과 같음.',
          '3. **HY**: 원조건 = 8월 룰 그대로(126일 저점 + 1.0%p 이상 · 20일 전보다 높음 · d=1). h1 = 매수는 HY 상태(5일 켜짐 / 20일 해소) 꺼짐일 때만 · 보유 중 HY 상태 켜지면 매도. h0 = 매수 때 HY 안 봄 · 보유 중 원조건이 체결일부터 5일 연속이면 매도(그 전 날들은 안 셈).',
          '4. **M2 · M3 는 상태 기준**(현금 중 그 조건이 참인 첫날 매수 — HY 로 판 직후에도 조건이 참이면 바로 다시 삼). M1 은 크로스 난 그날만.',
          '5. **(6) 격자**: 단기쌍 = 골든크로스 (단기, 장기), 연속일 = 매도 200일선 아래 연속일(기본 15). M3 는 골든크로스를 안 봐서 같은 연속일 세 칸이 같음. 계산이 싸서 **6칸 모두** 돌림(지시문은 M0 를 이긴 칸만) — e 판정은 칸마다 그대로.',
          '6. **(3)** 판정 가격 = 1배 체결가(2배 셈 따로). "200일선 아래 매수" = 매수 신호일 ^NDX 종가 < 200일선. 건당 손익 = 매도 체결가 ÷ 매수 체결가 − 1.',
          '7. **판정 표기**: 지시문대로 1배 · 2배 둘 다 a~e 모두 통과한 칸만 채택.', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.4g}'} | {e_ if isinstance(e_, str) else f'{e_:.4g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE43_sample.md' if SAMPLE else 'STAGE43_fast_reentry.md')
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'judge_line': JLINE, 'adopt': ADOPT, 'judge': JD, 'test': TEST, 'ref_stage7': REF7,
                    'lump': {k: {kk: vv for kk, vv in v.items() if kk != 'tr'} for k, v in LUMP.items()}, 'dca': DCA, 'boot': BT, 'grid': GRID,
                    'ledger': {r: {k: v for k, v in x.items()} for r, x in LEDC.items()}, 'need': NEED35},
                   open(BASE_DIR / 'STAGE43_fast_reentry.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JLINE)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
