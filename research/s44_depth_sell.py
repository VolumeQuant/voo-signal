# -*- coding: utf-8 -*-
"""44단계. 깊이 기준 매도(D · E) + "판 값보다 싸면 빨리 사기"(B5) — 매도 9 × 매수 2 = 18칸 · 1배 · 2배 -> STAGE44_depth_sell.md · .json
엔진 · 비용 · 세금 · 적립 · 방어자산 · HY(h1)는 43단계 그대로. 새로 만든 것은 ds_state(매도 · 매수 상태기계) 하나. 측정만.
사용: py -3.11 -B s44_depth_sell.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s43_fast_reentry import *

XS = [2, 4, 6, 8]
SELLS = [('S', 0)] + [('D', x) for x in XS] + [('E', x) for x in XS]
SNAME = lambda s: 'S0' if s[0] == 'S' else f"{s[0]}{s[1]}"
BUYS2 = ['B0', 'B5']
CELLS = [f"{SNAME(s)}×{b}" for s in SELLS for b in BUYS2]
SPEC = {f"{SNAME(s)}×{b}": (s[0], s[1], b) for s in SELLS for b in BUYS2}
REF = 'S0×B0'
EVENTS = [('2020', D(2020, 2, 1), D(2020, 4, 30)), ('1987', D(1987, 10, 1), D(1987, 10, 31)), ('2000', D(2000, 3, 1), D(2000, 5, 31))]


def ds_state(I, sell, x, buy, s0, h_init, end=None, ev=None):
    """I: c 종가 · L SMA200 · brun/arun 아래/위 연속 · gcx 5/20 골든크로스 · mst 8월 룰 MA 상태(15/15) · hst HY 상태(5/20 · d=1). 같은 달력.
    보유 중 매도: HY 상태 켜짐, 또는 MA 쪽 — S = S0 조건 · D = 깊이(무장 뒤) · E = S0 또는 깊이. S0 조건 = B0 로 산 포지션은 8월 룰 MA 상태, B5 로 산 포지션은 체결일부터 다시 센 아래 15일.
    깊이 = 종가 < SMA200 × (1 − x%), 무장(B0 매수 · 위에서 산 B5 는 처음부터, 아래에서 산 B5 는 종가가 한 번 SMA200 위로 올라온 뒤). D 의 무장 전엔 S0 조건.
    현금 중 매수: B0 = MA 상태 꺼짐 · MA/깊이 매도 뒤 위 15일 연속이 한 번 있었음 · HY 꺼짐. B5 = B0 또는 (종가 < 직전 매도 체결일 종가 · 골든크로스 · HY 꺼짐)."""
    n = len(I['c']) if end is None else end
    c, L = I['c'], I['L']
    tg = [h_init] * n
    h, ptype, armed, sx, lock, last = h_init, 'B0', True, -10 ** 9, False, None
    for t in range(s0 + 1, n):
        if I['arun'][t] >= 15:
            lock = False
        if h:
            if L[t] is not None and c[t] > L[t]:
                armed = True
            s0c = I['mst'][t] if ptype == 'B0' else min(I['brun'][t], t - sx + 1) >= 15
            dep = bool(x) and armed and L[t] is not None and c[t] < L[t] * (1 - x / 100)
            ma = s0c if sell == 'S' else ((dep if armed else s0c) if sell == 'D' else (s0c or dep))
            if ma or I['hst'][t]:
                h = 0.0
                if ma:
                    lock = True
                last = c[t + 1] if t + 1 < n else c[t]
                if ev is not None:
                    ev.append((t, 0, ('dep' if (dep and not (sell == 'E' and s0c)) else 'ma') if ma else 'hy'))
        else:
            b0 = not I['mst'][t] and not lock and not I['hst'][t]
            b5 = buy == 'B5' and last is not None and c[t] < last and I['gcx'][t] and not I['hst'][t]
            if b0 or b5:
                h = 1.0
                sx = t + 1
                ptype = 'B0' if b0 else 'B5'
                armed = True if b0 else (L[t] is not None and c[t] > L[t])
                if ev is not None:
                    ev.append((t, 1, ptype))
        tg[t] = h
    return tg


# ================================================================ 실제 자료 (QQQ 달력)
P520 = PQ[(5, 20)]
MST_IX = CQ.ma(15, 15)
IQ = {'c': [IDX_C[II[t]] for t in range(N)], 'L': L200Q, 'brun': P520['brun'], 'arun': P520['arun'], 'gcx': P520['gcx'],
      'mst': [MST_IX[II[t]] for t in range(N)], 'hst': HQ[1]}


def exp_ds(cell, i0, i1, ev=None):
    sl, x, b = SPEC[cell]
    return ds_state(IQ, sl, x, b, i0, EXP[i0], end=i1 + 1, ev=ev)[i0:i1 + 1]


# ================================================================ 부트스트랩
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
    pp = prep(close, None, 5, 20)
    st = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    I = {'c': close, 'L': rolling_mean(close, 200), 'brun': pp['brun'], 'arun': pp['arun'], 'gcx': pp['gcx'],
         'mst': ma_states_arr(close, 200, 15, 15), 'hst': [False] * HYLAG + st[:-HYLAG]}
    out = {}
    for cell in CELLS:
        sl, x, b = SPEC[cell]
        tg = ds_state(I, sl, x, b, K0 - 1, ex0[K0 - 1])
        hs = [tg[0]] + tg[:-1]
        trades = sum(1 for t in range(K0 + 1, e33 + 1) if hs[t] != hs[t - 1])
        for lv in LV:
            r = run(c[1], c[lv], ci, hs, YRB, MAYB, sc, 0.0 if lv == 1 else 1.0, K0, e33, evals=[e33], dd_end=e33, l24=L24B)
            out[f"{cell}|{lv}"] = (r['ev'][e33][0], r['mdd'], r['m24'], trades)
    return pid, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 시험: 손 예시 (SMA200 = 100 고정)
    def toy(cs, mst=None):
        n = len(cs)
        bl = [v < 100 for v in cs]
        ab = [v > 100 for v in cs]
        return {'c': cs, 'L': [100.0] * n, 'brun': runs(bl), 'arun': runs(ab), 'gcx': [False] * n, 'mst': mst or [False] * n, 'hst': [False] * n}
    t_ = ds_state(toy([101, 99, 95.9, 99, 99]), 'D', 4, 'B0', 0, 1.0)
    TEST.append({'what': '손 예시 D4: 종가 99(−1%) 보유 · 95.9(−4.1%) 날 매도 신호', 'got': ''.join(str(int(v)) for v in t_), 'exp': '11000'})
    t_ = ds_state(toy([101, 98, 98, 98, 93.4, 98]), 'E', 6, 'B0', 0, 1.0)
    TEST.append({'what': '손 예시 E6: 아래 3일째 −6.6% → 15일 안 기다리고 매도', 'got': ''.join(str(int(v)) for v in t_), 'exp': '111100'})
    I5 = toy([101, 101, 90, 88, 88, 88, 88, 88, 88])
    I5['gcx'] = [False, False, False, False, True, False, False, False, False]
    t_ = ds_state(I5, 'D', 4, 'B5', 0, 1.0)
    TEST.append({'what': '손 예시 D4×B5: 90 에 깊이 매도(체결 88) · 88 은 직전 매도가 88 보다 안 쌈 → 골든크로스 무시', 'got': ''.join(str(int(v)) for v in t_), 'exp': '110000000'})
    I6 = toy([101, 101, 90, 89, 85] + [85] * 16)
    I6['gcx'] = [False] * 4 + [True] + [False] * 16
    t_ = ds_state(I6, 'D', 4, 'B5', 0, 1.0)
    TEST.append({'what': '손 예시 D4×B5: 89 체결 매도 → 85 골든크로스 매수(선 아래 · 깊이 무장 안 됨) → 체결일부터 15일 아래 → 매도', 'got': ''.join(str(int(v)) for v in t_), 'exp': '1100' + '1' * 15 + '00'})
    # ---------------------------------------------------------------- (1) 거치식 · (2) 구간 · 장부
    EXPS, EVS = {}, {}
    for cell in CELLS:
        ev = []
        EXPS[cell] = exp_ds(cell, 0, N - 1, ev=ev)
        EVS[cell] = ev
    TEST.append({'what': 'S0×B0 노출 = 8월 룰(Cal.exp) 날마다 다른 날 수', 'got': sum(1 for a, b in zip(EXPS[REF], EXP) if a != b), 'exp': 0})
    LUMP = {}
    for cell, ex in EXPS.items():
        for lv in LV:
            eq, tr, m = lump(lv, ex)
            LUMP[f"{cell}|{lv}"] = {'final': LUMP_ * eq[-1], 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'n': len(tr), 'npy': len(tr) / m['years'], 'tr': tr,
                                    'seg': {s: seg_metrics(eq, a, b) for s, a, b in SEG}}
    j43 = None if SAMPLE else _json.load(open(BASE_DIR / 'STAGE43_fast_reentry.json', encoding='utf-8'))
    if j43:
        for lv in LV:
            TEST.append({'what': f"S0×B0 {lv}배 거치식 최종 = 43단계 M0(억)", 'got': LUMP[f"{REF}|{lv}"]['final'] / 1e8, 'exp': j43['lump'][f"M0|{lv}"]['final'] / 1e8})
    di = {d: i for i, d in enumerate(DS)}
    LED = {}
    for cell in CELLS:
        t1_, t2_ = LUMP[f"{cell}|1"]['tr'], LUMP[f"{cell}|2"]['tr']
        px2 = {d: p for d, a, b, p in t2_}
        sells = [(d, p) for d, a, b, p in t1_ if b == 0]
        buys = [(d, p) for d, a, b, p in t1_ if b == 1]
        cnt = {lv: {'좋은 매도': 0, '본전': 0, '가짜': 0, '진행 중': 0} for lv in LV}
        pos, cheap, done = [], 0, 0
        for d, p in sells:
            k = di[d]
            pos.append(IQ['c'][k] / IQ['L'][k] - 1)
            nb_ = next(((bd, bp) for bd, bp in buys if bd > d), None)
            if nb_:
                done += 1
                cheap += 1 if nb_[1] < p else 0
            for lv, r in ((1, nb_[1] / p - 1 if nb_ else None), (2, px2[nb_[0]] / px2[d] - 1 if nb_ else None)):
                cnt[lv]['진행 중' if r is None else ('좋은 매도' if r <= -0.05 else ('가짜' if r >= 0.05 else '본전'))] += 1
        why = {}
        for t, kind, info in EVS[cell]:
            if kind == 0:
                why[info] = why.get(info, 0) + 1
        nb5 = sum(1 for t, kind, info in EVS[cell] if kind == 1 and info == 'B5')
        LED[cell] = {'n': len(sells), 'cnt': cnt, 'pos': sum(pos) / len(pos) if pos else None, 'cheap': cheap, 'done': done, 'why': why, 'b5': nb5}
    # ---------------------------------------------------------------- (7) 급락 대응
    def peak_before(cl, k):
        return max(cl[max(0, k - 252):k + 1])
    CR = {}
    for cell in CELLS:
        tr = LUMP[f"{cell}|1"]['tr']
        for name, a, b in EVENTS:
            if name == '1987':
                continue
            ss = [(d, di[d]) for d, x0, x1, p in tr if x1 == 0 and a <= d <= b]
            held_a = EXPS[cell][bisect_left(DS, a) - 1] == 1
            nx_ = next(((d, di[d]) for d, x0, x1, p in tr if x1 == 0 and d > b), None)
            CR[(cell, name)] = {'sells': [(str(d), IQ['c'][k] / peak_before(IQ['c'], k) - 1) for d, k in ss], 'held': held_a,
                                'next': (str(nx_[0]), IQ['c'][nx_[1]] / peak_before(IQ['c'], nx_[1]) - 1) if nx_ else None}
    # 1987: ^NDX 지수 달력 · HY 없음(1996~) · SMA200 생긴 날 보유로 시작
    i87 = next(i for i, v in enumerate(rolling_mean(IDX_C, 200)) if v is not None)
    PX = PIX[(5, 20)]
    IX = {'c': IDX_C, 'L': rolling_mean(IDX_C, 200), 'brun': PX['brun'], 'arun': PX['arun'], 'gcx': PX['gcx'], 'mst': MST_IX, 'hst': [False] * len(IDX_C)}
    IXD = R['QQQ'].idx_d
    a87, b87 = bisect_left(IXD, D(1987, 10, 1)), bisect_right(IXD, D(1987, 10, 31)) - 1
    for cell in CELLS:
        sl, x, b = SPEC[cell]
        tg = ds_state(IX, sl, x, b, i87, 1.0, end=b87 + 252)
        ss = [t + 1 for t in range(a87 - 1, b87) if tg[t] == 0 and tg[t - 1] == 1]
        nx_ = next((t + 1 for t in range(b87, b87 + 250) if tg[t] == 0 and tg[t - 1] == 1), None)
        CR[(cell, '1987')] = {'sells': [(str(IXD[k]), IDX_C[k] / peak_before(IDX_C, k) - 1) for k in ss], 'held': tg[a87 - 2] == 1, 'start': str(IXD[i87]),
                              'next': (str(IXD[nx_]), IDX_C[nx_] / peak_before(IDX_C, nx_) - 1) if nx_ else None}
    print('(1)~(4) · (7) 완료', elapsed())
    # ---------------------------------------------------------------- (5) 7년 적립
    WS = WINS[::20] if SAMPLE else WINS
    DCA = {}
    for cell in CELLS:
        for lv in LV:
            if cell == REF:
                cv = simulate(DS, CV[lv], EXP, COST, CASH_D)[0]
                ends = [win_end(cv, w) for w in WS]
            else:
                ends = []
                for w in WS:
                    ex = exp_ds(cell, w['i0'], w['e'])
                    cv = simulate(DS[w['i0']:w['e'] + 1], CV[lv][w['i0']:w['e'] + 1], ex, COST, CASH_D[w['i0']:w['e'] + 1])[0]
                    ends.append(win_end(cv, w, off=w['i0']))
            k = min(range(len(ends)), key=lambda i: ends[i])
            DCA[f"{cell}|{lv}"] = {'worst': ends[k], 'worst_start': WS[k]['start'], 'p10': q(ends, .1), 'p50': q(ends, .5), 'n': len(ends)}
    if j43:
        for lv in LV:
            TEST.append({'what': f"(5) S0×B0 {lv}배 최악 = 43단계 M0", 'got': DCA[f"{REF}|{lv}"]['worst'] / 1e8, 'exp': j43['dca'][f"M0|{lv}"]['worst'] / 1e8})
    print('(5) 완료', elapsed())
    # ---------------------------------------------------------------- (6) 부트스트랩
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
        if BR[0][key] is None:
            continue
        xs = [BR[i][key] for i in range(NB)]
        v = [x_[0] for x_ in xs]
        BT[key] = {'succ': sum(1 for x_ in v if x_ >= NEED35) / NB, 'below': sum(1 for x_ in v if x_ < PRIN40) / NB, 'p10': q(v, .1), 'p50': q(v, .5),
                   'mdd50': q([x_[1] for x_ in xs], .5), 'l24': sum(1 for x_ in xs if x_[2] < -0.30) / NB, 'tpy': sum(x_[3] for x_ in xs) / NB / 7}
    if j43:
        for lv in LV:
            for f in ('succ', 'below', 'l24'):
                TEST.append({'what': f"(6) S0×B0 {lv}배 {f} = 43단계 M0", 'got': BT[f"{REF}|{lv}"][f], 'exp': j43['boot'][f"M0|{lv}"][f]})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= 1e-9 + (0.005 if isinstance(t['exp'], float) and abs(t['exp']) > 1 else 0)
    # ---------------------------------------------------------------- 판정 (사전 등록)
    def neigh(cell):
        sl, x, b = SPEC[cell]
        if sl == 'S':
            return []
        i = XS.index(x)
        return [f"{sl}{XS[j]}×{b}" for j in (i - 1, i + 1) if 0 <= j < len(XS)]
    JD = {}
    for lv in LV:
        r0 = BT[f"{REF}|{lv}"]
        da_ = {c_: BT[f"{c_}|{lv}"]['succ'] - r0['succ'] for c_ in CELLS}
        for c_ in CELLS:
            if c_ == REF:
                continue
            b_ = BT[f"{c_}|{lv}"]
            db = b_['below'] - r0['below']
            rc = DCA[f"{c_}|{lv}"]['worst'] / DCA[f"{REF}|{lv}"]['worst']
            dm = LUMP[f"{c_}|{lv}"]['seg']['앞']['mdd'] - LUMP[f"{REF}|{lv}"]['seg']['앞']['mdd']
            nb = neigh(c_)
            ok = {'a': da_[c_] >= 0.05 - 1e-12, 'b': db <= 0.02 + 1e-12, 'c': rc >= 0.90 - 1e-12, 'd': dm >= -0.05 - 1e-12, 'e': all(da_[n_] >= 0.05 - 1e-12 for n_ in nb)}
            JD[f"{c_}|{lv}"] = {'da': da_[c_], 'db': db, 'rc': rc, 'dm': dm, 'nb': nb, 'nb_da': [da_[n_] for n_ in nb], 'ok': ok, 'pass': all(ok.values())}
    C17 = [c_ for c_ in CELLS if c_ != REF]
    ADOPT = [c_ for c_ in C17 if JD[f"{c_}|1"]['pass'] and JD[f"{c_}|2"]['pass']]
    one = [c_ for c_ in C17 if (JD[f"{c_}|1"]['pass'] or JD[f"{c_}|2"]['pass']) and c_ not in ADOPT]
    fail = lambda c_, lv: '·'.join(k for k, v in JD[f"{c_}|{lv}"]['ok'].items() if not v) or '없음'
    JLINE = (('채택: ' + ' · '.join(ADOPT)) if ADOPT else '기각') + f" — 17칸 중 1배 · 2배 둘 다 통과 {len(ADOPT)}칸" + (f" · 한쪽만 통과(기각) {' · '.join(one)}" if one else '') + '.'
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    eok = lambda v: f"{v/1e8:.2f}"
    ox = lambda b: 'O' if b else 'X'
    L = ['# 44단계. 깊이 기준 매도 + "판 값보다 싸면 빨리 사기" 검증', '', f"**판정: {JLINE}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 부트스트랩 {NB}경로 · 7년 적립 {len(WS)}창 · 기준 S0×B0 = 8월 룰 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 18칸 비교표', '',
         '(1) 거치식 1999-04-01 ~ · 1억 · 왕복 0.1% · 발행어음 / (5) 7년 적립 39단계 창(원금 5.67억) / (6) 세후 부트스트랩 40-추가(s=1.0 · need 9.58억)', '',
         '| 배율 | 칸 | 1억 → | CAGR | MDD | Calmar | 연 매매 | (5) 최악(시작월) | (5) 하위 10% | (5) 중앙 | (6) **도달** | (6) 원금 손실 | (6) 마지막 24개월 −30% |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for lv in LV:
        for c_ in CELLS:
            a, d_, b_ = LUMP[f"{c_}|{lv}"], DCA[f"{c_}|{lv}"], BT[f"{c_}|{lv}"]
            L.append(f"| {lv}배 | {'**' + c_ + '**' if c_ == REF else c_} | {a['final']/1e8:.1f}억 | {pc_(a['cagr'])} | {pc_(a['mdd'])} | **{a['calmar']:.2f}** | {a['npy']:.1f} | {eok(d_['worst'])}({d_['worst_start']}) | {eok(d_['p10'])} | {eok(d_['p50'])} | **{pc_(b_['succ'])}** | {pc_(b_['below'])} | {pc_(b_['l24'])} |")
    L += ['', '판정 칸 (같은 배율 S0×B0 대비 · a 도달 +5%p 이상 · b 원금손실 +2%p 이하 · c 7년 적립 최악 90% 이상 · d 앞구간 MDD −5%p 이내 · e 이웃 칸(x 한 칸 옆 · 같은 계열 · 같은 매수) 모두 a):', '',
          '| 칸 | 배율 | a 도달 차 | b 원금손실 차 | c 최악 비율 | d 앞구간 MDD 차 | e 이웃 도달 차 | 그 배율 |', '|---|---|---|---|---|---|---|---|']
    for c_ in C17:
        for lv in LV:
            j = JD[f"{c_}|{lv}"]
            nbs = ' · '.join(f"{n_} {v*100:+.1f}%p" for n_, v in zip(j['nb'], j['nb_da'])) or '이웃 없음'
            L.append(f"| {c_} | {lv}배 | {j['da']*100:+.1f}%p {ox(j['ok']['a'])} | {j['db']*100:+.1f}%p {ox(j['ok']['b'])} | {j['rc']*100:.2f}% {ox(j['ok']['c'])} | {j['dm']*100:+.1f}%p {ox(j['ok']['d'])} | {nbs} {ox(j['ok']['e'])} | {'통과' if j['pass'] else '탈락(' + fail(c_, lv) + ')'} |")
    L += ['', '## (2) 구간별 (1999-04-01 ~ 2006-06-30 / 2006-07-03 ~ 끝)', '', '| 칸 | 1배 앞 CAGR · MDD | 1배 뒤 CAGR · MDD | 2배 앞 CAGR · MDD | 2배 뒤 CAGR · MDD |', '|---|---|---|---|---|']
    for c_ in CELLS:
        s1, s2 = LUMP[f"{c_}|1"]['seg'], LUMP[f"{c_}|2"]['seg']
        L.append(f"| {c_} | {pc_(s1['앞']['cagr'])} · {pc_(s1['앞']['mdd'])} | {pc_(s1['뒤']['cagr'])} · {pc_(s1['뒤']['mdd'])} | {pc_(s2['앞']['cagr'])} · {pc_(s2['앞']['mdd'])} | {pc_(s2['뒤']['cagr'])} · {pc_(s2['뒤']['mdd'])} |")
    L += ['', '## (3) 매도 장부 · (4) 판 값보다 싸게 되산 비율 (거치식 1999-04~ · 1배 가격)', '']
    for c_ in CELLS:
        x_ = LED[c_]
        k1 = x_['cnt'][1]
        L.append(f"- {c_} | 매도 {x_['n']}건 | 좋은 {k1['좋은 매도']} / 본전 {k1['본전']} / 가짜 {k1['가짜']}" + (f" / 진행 중 {k1['진행 중']}" if k1['진행 중'] else '') +
                 f" | 평균 매도 위치 200일선 {x_['pos']*100:+.1f}% | 싸게 되삼 {x_['done']}건 중 {x_['cheap']}건({x_['cheap']/x_['done']*100:.0f}%)" +
                 f" | 매도 이유 " + ' · '.join(f"{ {'ma': '15일', 'dep': '깊이', 'hy': 'HY'}[k]} {v}" for k, v in sorted(x_['why'].items())) + (f" | B5 매수 {x_['b5']}건" if c_.endswith('B5') else ''))
    L += ['', '2배 가격 기준 좋은 / 본전 / 가짜: ' + ' · '.join(f"{c_} {LED[c_]['cnt'][2]['좋은 매도']}/{LED[c_]['cnt'][2]['본전']}/{LED[c_]['cnt'][2]['가짜']}" for c_ in CELLS), '',
          '## (7) 급락 대응 (매도 체결일 · 체결일 ^NDX 종가가 직전 252거래일 최고 종가 대비)', '',
          f"1987 은 ^NDX 지수 달력에서 HY 없이(HY 자료 1996~) MA 쪽만, {CR[(REF, '1987')]['start']} 보유로 시작. 2020 · 2000 은 거치식 그대로(HY 포함).", '',
          '| 칸 | 2020-02~04 | 1987-10 | 2000-03~05 |', '|---|---|---|---|']
    for c_ in CELLS:
        cells = []
        for name, a, b in EVENTS:
            r = CR[(c_, name)]
            cells.append(' · '.join(f"{d} 매도 {v*100:+.0f}%" for d, v in r['sells']) if r['sells'] else (('매도 없음(보유' + (f" · 구간 뒤 첫 매도 {r['next'][0]} {r['next'][1]*100:+.0f}%" if r.get('next') else '') + ')') if r['held'] else '매도 없음(이미 현금)'))
        L.append(f"| {c_} | " + ' | '.join(cells) + ' |')
    L += ['', '## 제가 정한 것', '',
          '1. **지시문 끝이 "보류 판정" 에서 끊김** → 42 · 43단계처럼 "보류 판정 금지"로 읽음. 출력 이름은 `STAGE44_depth_sell.md` · `.json`(제가 정함). 표 순서는 43단계와 같게(판정 → 비교표 → (2)(3)(4)(7)).',
          '2. **S0 조건 = 8월 룰 MA 상태 그대로**(B0 로 산 포지션) — 그래서 S0×B0 가 8월 룰과 날마다 같음(시험). **B0 매수 = 8월 룰 MA 상태 꺼짐 · HY 꺼짐**, 단 깊이로 판 뒤엔 위 15일 연속이 한 번 나와야 함(아니면 깊이로 판 다음 날 8월 룰 기준으론 보유라 바로 되삼).',
          '3. **B5 로 산 포지션**: S0 조건은 체결일부터 다시 센 아래 15일(43단계와 같음, 200일선 위에서 산 B5 도 같은 셈). 깊이 무장 = 위에서 샀으면 바로, 아래에서 샀으면 종가가 SMA200 위로 한 번 올라온 뒤. D 칸에서 무장 전엔 15일 규칙으로만 팔고, 무장 뒤엔 깊이로만 팜.',
          '4. **"직전 매도 체결가"** = 가장 최근 매도 체결일 ^NDX 종가(지시문대로). B5 비교는 종가 < 그 값(같으면 안 삼). (3)(4) 의 판정 · "싸게 되삼"은 앞 단계와 같이 1배(QQQ 총수익) 체결가.',
          '5. **평균 매도 위치** = 매도 체결일 ^NDX 종가 ÷ 그날 SMA200 − 1, 모든 매도(HY 매도 포함) 평균.',
          '6. **(7) 고점** = 체결일까지 252거래일 최고 ^NDX 종가. 구간 안 매도 체결이 없으면 구간 시작 때 보유 / 현금 표기.',
          '7. **e 이웃**: 같은 계열(D 또는 E) · 같은 매수의 x 한 칸 옆. S0×B5 는 x 가 없어 이웃 없음 → e 는 통과로 셈(a~d 로만 판정).',
          '8. 시작 상태 · 7년 적립 창마다 새로 시작 · 부트스트랩 K0 시작은 43단계와 같음(그날 8월 룰 상태로).', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.4g}'} | {e_ if isinstance(e_, str) else f'{e_:.4g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE44_sample.md' if SAMPLE else 'STAGE44_depth_sell.md')
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'judge_line': JLINE, 'adopt': ADOPT, 'judge': JD, 'test': TEST, 'lump': {k: {kk: vv for kk, vv in v.items() if kk != 'tr'} for k, v in LUMP.items()},
                    'dca': DCA, 'boot': BT, 'ledger': LED, 'crash': {'|'.join(k): v for k, v in CR.items()}, 'need': NEED35},
                   open(BASE_DIR / 'STAGE44_depth_sell.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JLINE)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
