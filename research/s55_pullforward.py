# -*- coding: utf-8 -*-
"""55단계. 당기기의 상한 — 8월 룰 MA 매도 · 매수를 k일째로 당김. 신의 버전(미래 앎) G1 매도 · G2 매수 · G3 둘 다 × k, 현실 버전 R(채울 확률 70% 이상 칸에서만).
엔진 · 기준(A = 8월 룰 1배 · 세후 부트스트랩 9.58억)은 44단계 S0×B0 그대로. 새로 만든 것은 pull(기준 노출 위에 당김만 얹기) 하나. 측정만.
사용: py -3.11 -B s55_pullforward.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s44_depth_sell import *

KS = [1, 3, 5, 8, 10, 12]
BN_B = ['0~−2%', '−2~−5%', '−5% 이하']
BN_A = ['0~+2%', '+2~+5%', '+5% 이상']
P_MIN = 0.70


def bk_b(d):
    return 0 if d > -0.02 else (1 if d > -0.05 else 2)


def bk_a(d):
    return 0 if d < 0.02 else (1 if d < 0.05 else 2)


def fin_runs(r):
    """연속 구간마다 끝 길이(그 구간이 최종적으로 몇 일까지 갔나). 자료 끝에서 열린 구간은 그때까지 길이."""
    out = [0] * len(r)
    m = 0
    for t in range(len(r) - 1, -1, -1):
        if r[t] == 0:
            m = 0
        elif t == len(r) - 1 or r[t + 1] == 0:
            m = r[t]
        out[t] = m
    return out


def nxt(base, v):
    """t 이후(t 포함) base == v 인 첫 색인."""
    n = len(base)
    out = [n] * n
    k = n
    for t in range(n - 1, -1, -1):
        if base[t] == v:
            k = t
        out[t] = k
    return out


def pull(I, base, s0, sk=None, bk=None, sc=None, bc=None, ev=None):
    """base = 8월 룰 목표 노출(t 종가 결정 · 다음 날 체결). 신의 버전: sk / bk = 당길 k(같은 구간이 실제 매도 · 매수로 이어질 때만).
    현실 버전: sc / bc = (k, 거리 칸) 집합 — 구간 안에서 그 칸을 만난 날부터 당김, 구간이 깨지면 기준으로 돌아감."""
    n = len(base)
    c, L, br, ar, mst, hst = I['c'], I['L'], I['brun'], I['arun'], I['mst'], I['hst']
    n0, n1 = nxt(base, 0), nxt(base, 1)
    tg = list(base)
    qs = qb = False
    for t in range(s0 + 1, n):
        d = c[t] / L[t] - 1 if L[t] else None
        qs = False if br[t] == 0 else (qs or (sc is not None and d is not None and (br[t], bk_b(d)) in sc))
        qb = False if ar[t] == 0 else (qb or (bc is not None and d is not None and (ar[t], bk_a(d)) in bc))
        sell = False
        if base[t] == 1 and br[t] > 0:
            if sk is not None and br[t] >= sk:
                u = n0[t]
                sell = u < n and br[u] >= 15 and mst[u] and br[u] - br[t] == u - t
            if sc is not None and qs:
                sell = True
        buy = False
        if base[t] == 0 and mst[t] and not hst[t] and ar[t] > 0:
            if bk is not None and ar[t] >= bk:
                u = n1[t]
                buy = u < n and ar[u] - ar[t] == u - t
            if bc is not None and qb:
                buy = True
        if sell:
            tg[t] = 0.0
        elif buy:
            tg[t] = 1.0
        if ev is not None and tg[t] != tg[t - 1] and tg[t] != base[t]:
            ev.append((t, int(tg[t]), (I['fb'][t] if tg[t] == 0 else I['fa'][t])))
    return tg


VAR = [(f"G1 k={k}", dict(sk=k)) for k in KS] + [(f"G2 k={k}", dict(bk=k)) for k in KS] + [(f"G3 k={k}", dict(sk=k, bk=k)) for k in KS]
VAR_R = ['R1 매도만', 'R2 매수만', 'R3 둘 다']


def rkw(name, SC, BC):
    return {'R1 매도만': dict(sc=SC), 'R2 매수만': dict(bc=BC), 'R3 둘 다': dict(sc=SC, bc=BC)}[name]


# ================================================================ 실제 자료 (QQQ 달력 · 신호 ^NDX)
PX0 = PIX[(5, 20)]
IQ['fb'] = [fin_runs(PX0['brun'])[II[t]] if II[t] >= 0 else 0 for t in range(N)]
IQ['fa'] = [fin_runs(PX0['arun'])[II[t]] if II[t] >= 0 else 0 for t in range(N)]


def prob_table():
    """측정 1: ^NDX 지수 달력 1999-04-01 ~, 아래(위) k일 연속이 된 날의 200일선 거리 칸별로 15일 채운 비율. 자료 끝에서 열려 있고 15일 못 채운 구간은 뺌."""
    IXD = R['QQQ'].idx_d
    L_ = rolling_mean(IDX_C, 200)
    i0 = bisect_left(IXD, D(1999, 4, 1))
    out = {}
    for side, rr_, bf in (('below', PX0['brun'], bk_b), ('above', PX0['arun'], bk_a)):
        fr = fin_runs(rr_)
        n_ = len(rr_)
        for k in KS:
            cnt = [[0, 0] for _ in range(3)]
            for t in range(i0, n_):
                if rr_[t] != k or L_[t] is None:
                    continue
                end_open = (t + (fr[t] - k)) == n_ - 1
                if fr[t] < 15 and end_open:
                    continue
                b = bf(IDX_C[t] / L_[t] - 1)
                cnt[b][0] += 1
                cnt[b][1] += fr[t] >= 15
            out[(side, k)] = cnt
    return out


def ledger(base, tg, ev_side):
    """신의 버전 장부: 기준의 MA 매도(매수) 체결과, 당긴 노출의 그 구간 첫 체결을 짝지음. 이득 = 1배(QQQ 총수익) 체결가 비율."""
    rows = []
    for t in range(1, N - 1):
        if ev_side == 0 and base[t - 1] == 1 and base[t] == 0:
            kind = 'MA' if (IQ['mst'][t] and IQ['brun'][t] >= 15) else 'HY'
            u = t
            while u - 1 >= 1 and tg[u - 1] == 0 and base[u - 1] == 1:
                u -= 1
            rows.append({'sig': str(DS[t]), 'exec': str(DS[t + 1]), 'kind': kind, 'p_sig': str(DS[u]), 'p_exec': str(DS[u + 1]),
                         'days': t - u, 'gain': C1[u + 1] / C1[t + 1] - 1, 'dist': IQ['c'][u] / IQ['L'][u] - 1})
        if ev_side == 1 and base[t - 1] == 0 and base[t] == 1:
            kind = 'MA' if (IQ['arun'][t] == 15) else 'HY'
            u = t
            while u - 1 >= 1 and tg[u - 1] == 1 and base[u - 1] == 0:
                u -= 1
            rows.append({'sig': str(DS[t]), 'exec': str(DS[t + 1]), 'kind': kind, 'p_sig': str(DS[u]), 'p_exec': str(DS[u + 1]),
                         'days': t - u, 'gain': C1[t + 1] / C1[u + 1] - 1, 'dist': IQ['c'][u] / IQ['L'][u] - 1})
    return rows


# ================================================================ 부트스트랩 (44단계 boot_one 과 같은 경로 · 같은 엔진)
def boot55(arg):
    pid, SC, BC = arg
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    e33 = EVB[2033]
    n = e33 + 2
    adj, close, hy, rt = adj[:n], close[:n], hy[:n], rt[:n]
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    sc_ = sched_for(1.0, BM, K0)
    hs0 = path_signals(close, hy)
    ex0 = hs0[1:] + [hs0[-1]]
    pp = prep(close, None, 5, 20)
    st = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    I = {'c': close, 'L': rolling_mean(close, 200), 'brun': pp['brun'], 'arun': pp['arun'], 'gcx': pp['gcx'],
         'mst': ma_states_arr(close, 200, 15, 15), 'hst': [False] * HYLAG + st[:-HYLAG]}
    I['fb'], I['fa'] = fin_runs(I['brun']), fin_runs(I['arun'])
    base = ds_state(I, 'S', 0, 'B0', K0 - 1, ex0[K0 - 1])
    out = {}
    for name, kw in [('A', None)] + VAR + [(v, rkw(v, SC, BC)) for v in VAR_R]:
        ev = []
        tg = base if kw is None else pull(I, base, K0 - 1, ev=ev, **kw)
        hs = [tg[0]] + tg[:-1]
        trades = sum(1 for t in range(K0 + 1, e33 + 1) if hs[t] != hs[t - 1])
        fs = sum(1 for t, s, f in ev if K0 <= t <= e33 and s == 0 and f < 15)
        fbuy = sum(1 for t, s, f in ev if K0 <= t <= e33 and s == 1 and f < 15)
        r = run(c1, c1, ci, hs, YRB, MAYB, sc_, 0.0, K0, e33, evals=[e33], dd_end=e33, l24=L24B)
        out[name] = (r['ev'][e33][0], r['mdd'], trades, fs, fbuy)
    return pid, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 측정 1
    PT = prob_table()
    SC = {(k, b) for k in KS for b in range(3) if PT[('below', k)][b][0] and PT[('below', k)][b][1] / PT[('below', k)][b][0] >= P_MIN}
    BC = {(k, b) for k in KS for b in range(3) if PT[('above', k)][b][0] and PT[('above', k)][b][1] / PT[('above', k)][b][0] >= P_MIN}
    nrun_b = sum(1 for t in range(bisect_left(R['QQQ'].idx_d, D(1999, 4, 1)), len(IDX_C)) if PX0['brun'][t] == 1)
    TEST.append({'what': '측정 1 k=1 아래 표본 수 = 1999-04~ 아래 구간 시작 수(열린 끝 제외 0~1)', 'got': sum(x[0] for x in PT[('below', 1)]), 'exp': nrun_b, 'tol': 1})
    # ---------------------------------------------------------------- 실제 자료: 기준 · 당김
    BASE0 = exp_ds(REF, 0, N - 1)
    TEST.append({'what': '기준 노출 = 8월 룰(EXP) 다른 날 수', 'got': sum(1 for a, b in zip(BASE0, EXP) if a != b), 'exp': 0})
    flips = [t for t in range(1, N) if BASE0[t - 1] == 1 and BASE0[t] == 0 and IQ['mst'][t] and not IQ['mst'][t - 1]]
    TEST.append({'what': 'MA 매도 날마다 아래 연속 = 15일', 'got': sum(1 for t in flips if IQ['brun'][t] != 15), 'exp': 0})
    TEST.append({'what': 'k=15 로 당기면 기준과 같음(다른 날 수)', 'got': sum(1 for a, b in zip(pull(IQ, BASE0, 0, sk=15, bk=15), BASE0) if a != b), 'exp': 0})
    EXPS, EVS = {'A': BASE0}, {}
    for name, kw in VAR + [(v, rkw(v, SC, BC)) for v in VAR_R]:
        ev = []
        EXPS[name] = pull(IQ, BASE0, 0, ev=ev, **kw)
        EVS[name] = ev
    LUMP = {}
    for name, ex in EXPS.items():
        eq, tr, m = lump(1, ex)
        LUMP[name] = {'final': LUMP_ * eq[-1], 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'n': len(tr), 'npy': len(tr) / m['years']}
    j44 = None if SAMPLE else _json.load(open(BASE_DIR / 'STAGE44_depth_sell.json', encoding='utf-8'))
    if j44:
        TEST.append({'what': 'A 거치식 최종 = 44단계 S0×B0 1배(억)', 'got': LUMP['A']['final'] / 1e8, 'exp': j44['lump'][f"{REF}|1"]['final'] / 1e8})
    # 장부
    LEDG = {}
    for k in KS:
        LEDG[f"G1 k={k}"] = ledger(BASE0, EXPS[f"G1 k={k}"], 0)
        LEDG[f"G2 k={k}"] = ledger(BASE0, EXPS[f"G2 k={k}"], 1)
    n_sell = len(LEDG['G1 k=1'])
    n_ma = sum(1 for r in LEDG['G1 k=1'] if r['kind'] == 'MA')
    TEST.append({'what': 'G1 장부: HY 매도는 당기지 않음(당긴 일수 0)', 'got': sum(r['days'] for k in KS for r in LEDG[f"G1 k={k}"] if r['kind'] == 'HY'), 'exp': 0})
    TEST.append({'what': 'G1 k=1 MA 매도는 모두 14일 당김', 'got': sum(1 for r in LEDG['G1 k=1'] if r['kind'] == 'MA' and r['days'] != 14), 'exp': 0})
    FAKE = {}
    for v in VAR_R:
        fs = [(t, f) for t, s, f in EVS[v] if s == 0]
        fb_ = [(t, f) for t, s, f in EVS[v] if s == 1]
        FAKE[v] = {'sell': len(fs), 'sell_fake': sum(1 for t, f in fs if f < 15), 'buy': len(fb_), 'buy_fake': sum(1 for t, f in fb_ if f < 15),
                   'fake_list': [str(DS[t]) for t, f in fs if f < 15], 'fakeb_list': [str(DS[t]) for t, f in fb_ if f < 15]}
    print('실제 자료 완료', elapsed())
    # ---------------------------------------------------------------- 부트스트랩
    blocks()
    args = [(i, SC, BC) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot55, args, chunksize=8))
    else:
        BR = dict(boot55(a) for a in args)
    print('부트스트랩', NB, elapsed())
    PRIN40 = LUMP0 + sum(contrib_amounts(1.0, range(84)))
    BT = {}
    for key in BR[0]:
        xs = [BR[i][key] for i in range(NB)]
        v = [x_[0] for x_ in xs]
        BT[key] = {'succ': sum(1 for x_ in v if x_ >= NEED35) / NB, 'below': sum(1 for x_ in v if x_ < PRIN40) / NB, 'p50': q(v, .5),
                   'mdd50': q([x_[1] for x_ in xs], .5), 'tpy': sum(x_[2] for x_ in xs) / NB / 7, 'fs': sum(x_[3] for x_ in xs) / NB, 'fb': sum(x_[4] for x_ in xs) / NB}
    if j44:
        for f in ('succ', 'below'):
            TEST.append({'what': f"A 부트스트랩 {f} = 44단계 S0×B0 1배", 'got': BT['A'][f], 'exp': j44['boot'][f"{REF}|1"][f]})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9 + (0.005 if isinstance(t['exp'], float) and abs(t['exp']) > 1 else 0)
    # ---------------------------------------------------------------- 판정 (사전 등록)
    A_ = BT['A']
    GOD = [nm for nm, _ in VAR]
    da = {nm: BT[nm]['succ'] - A_['succ'] for nm in BT}
    db = {nm: BT[nm]['below'] - A_['below'] for nm in BT}
    god_pass = [nm for nm in GOD if da[nm] >= 0.05 - 1e-12]
    real_pass = [nm for nm in VAR_R if da[nm] >= 0.05 - 1e-12 and db[nm] <= 0.02 + 1e-12]
    best = max(GOD, key=lambda nm: da[nm])
    if not god_pass:
        JLINE = f"완벽히 맞혀도 기준 미달 — 당기기 계열 영구 종결 (신의 버전 18칸 중 A 대비 도달 +5%p 칸 0 · 최고 {best} {da[best]*100:+.1f}%p)"
    elif not real_pass:
        JLINE = f"기각 — 신의 버전 {len(god_pass)}칸 통과(최고 {best} {da[best]*100:+.1f}%p)했지만 현실 버전(70% 칸) 3개 모두 도달 +5%p · 원금손실 +2%p 이내 미달"
    else:
        JLINE = f"통과 — 신의 버전 {len(god_pass)}칸 · 현실 버전 {' · '.join(real_pass)}"
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    L = ['# 55단계. 당기기의 상한 — 미래를 완벽히 안다고 가정해도 이득이 얼마인가', '', f"**판정: {JLINE}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 부트스트랩 {NB}경로 · 기준 A = 8월 룰 1배(44단계 S0×B0 와 같은 노출 · 같은 엔진) · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## 0. 이미 잰 것 (7 · 13 · 21 · 42 · 43 · 44단계)', '',
         '| 단계 | 무엇 | 당김 · 상한 기록 | 도달 확률(전 구간 · 세후)로 잰 상한인가 |', '|---|---|---|---|',
         '| 7 | 매도 확인일수 S = 1 · 5 · 15 · 30 (매수 15) | 상한(미래 앎) 측정 없음. S=5 QQQ Calmar 0.59 < 15일 0.73, 허위 경보 15건 vs 12건 | 아니오 (Calmar · 실제 규칙) |',
         '| 13 · 13B | HY 두 단계(W=0.5 · 0.75) | 2022 매도 QQQ +23일 · +6.4%p, 2018 QQQ +17일 · +3.7%p 당김(사건 표) | 아니오 (사건별 낙폭 · Calmar) |',
         '| 21 | 매도 트리거 T1~T6 | 2022 한 사건 QQQ +4.0~+5.1%p · SPY +4.6%p — "당긴 폭 4~5%p 가 상한" | 아니오 (2022 한 사건 · 실제 규칙의 최고값, 미래 앎 아님) |',
         '| 42 | 200일선 이탈 즉시 매도 + 골든크로스 매수 | 상한 측정 없음. A안 1배 도달 +2.2%p · 원금손실 +14.7%p | 아니오 (실제 규칙) |',
         '| 43 | 매수만 빠르게 M1~M3 | 상한 측정 없음. 6칸 모두 도달 +5%p 미달 | 아니오 (실제 규칙) |',
         '| 44 | 깊이 매도 D · E × 싸면 빨리 사기 | 상한 측정 없음. 17칸 모두 도달 +5%p 미달 | 아니오 (실제 규칙) |', '',
         '→ 전 구간 · 세후 도달 확률로 잰 "미래를 아는 당김" 상한은 없음 → 측정 1~3 진행.', '',
         '## 1. 측정 1 — 얼마나 확실한가 (^NDX 1999-04-01 ~ · k일 연속이 된 날의 200일선 거리 칸 · 15일 채운 수)', '']
    for side, bn, title in (('below', BN_B, '200일선 **아래** k일 연속 → 15일 채움(= 8월 룰 매도 조건)'), ('above', BN_A, '200일선 **위** k일 연속 → 15일 채움(= 8월 룰 매수 MA 조건)')):
        L += [f"**{title}**", '', '| k | ' + ' | '.join(bn) + ' | 전체 |', '|---|---|---|---|---|']
        for k in KS:
            cs = PT[(side, k)]
            cell = lambda n_, f_: '—' if n_ == 0 else (f"{n_}번 중 {f_}번 ({f_/n_*100:.0f}%)" + (' **≥70%**' if f_ / n_ >= P_MIN else ''))
            tn, tf = sum(x[0] for x in cs), sum(x[1] for x in cs)
            L.append(f"| {k} | " + ' | '.join(cell(*x) for x in cs) + f" | {cell(tn, tf)} |")
        L.append('')
    L += [f"현실 버전에 쓴 70% 이상 칸: 매도 {sorted((k, BN_B[b]) for k, b in SC) or '없음'} · 매수 {sorted((k, BN_A[b]) for k, b in BC) or '없음'}", '',
          '## 2. 신의 버전 · 현실 버전 표 (세후 부트스트랩 9.58억 · 1배)', '',
          '| 칸 | 도달 | A 대비 | 원금손실 | A 대비 | 7년 낙폭 중앙 | 연 매매 | 경로당 가짜 매도 · 가짜 매수 | 1999~ 1억 → | CAGR | MDD | Calmar |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for nm in ['A'] + GOD + VAR_R:
        b_, a_ = BT[nm], LUMP[nm]
        L.append(f"| {'**A (8월 룰)**' if nm == 'A' else nm} | **{pc_(b_['succ'])}** | {'—' if nm == 'A' else pp_(da[nm])} | {pc_(b_['below'])} | {'—' if nm == 'A' else pp_(db[nm])} | {pc_(b_['mdd50'])} | {b_['tpy']:.1f} | "
                 f"{b_['fs']:.2f} · {b_['fb']:.2f} | {a_['final']/1e8:.1f}억 | {pc_(a_['cagr'])} | {pc_(a_['mdd'])} | **{a_['calmar']:.2f}** |")
    L += ['', '현실 버전 실제 자료(1999-04~) 당긴 매도 · 매수와 가짜(그 구간이 15일을 못 채움):', '']
    for v in VAR_R:
        f_ = FAKE[v]
        L.append(f"- {v} | 당긴 매도 {f_['sell']}건 중 가짜 {f_['sell_fake']}건 | 당긴 매수 {f_['buy']}건 중 가짜 {f_['buy_fake']}건" +
                 (f" | 가짜 매도 신호일 {', '.join(f_['fake_list'][:12])}{' …' if len(f_['fake_list']) > 12 else ''}" if f_['fake_list'] else '') +
                 (f" | 가짜 매수 신호일 {', '.join(f_['fakeb_list'])}" if f_['fakeb_list'] else ''))
    L += ['', f"## 3. 매도별 장부 (1999-04~ 실제 · 8월 룰 매도 {n_sell}번 = MA {n_ma} · HY {n_sell - n_ma} · 이득 = 원래 체결가 대비 당긴 체결가, 1배 QQQ 총수익)", '',
          '| 원래 신호일 → 체결일 | 이유 | ' + ' | '.join(f"k={k} 체결일 · 이득" for k in KS) + ' |', '|---|---|' + '---|' * len(KS)]
    for i, r0 in enumerate(LEDG['G1 k=1']):
        cells = []
        for k in KS:
            r = LEDG[f"G1 k={k}"][i]
            cells.append('그대로(HY)' if r['kind'] == 'HY' else f"{r['p_exec']} · {r['gain']*100:+.1f}%")
        L.append(f"| {r0['sig']} → {r0['exec']} | {r0['kind']} | " + ' | '.join(cells) + ' |')
    L += ['', '합계(MA 매도만 · 이득 단순 합 · 평균): ' + ' · '.join(
        f"k={k} {sum(r['gain'] for r in LEDG[f'G1 k={k}'] if r['kind'] == 'MA')*100:+.1f}% · {sum(r['gain'] for r in LEDG[f'G1 k={k}'] if r['kind'] == 'MA')/max(1, n_ma)*100:+.2f}%" for k in KS), '']
    nbuy = len(LEDG['G2 k=1'])
    nbma = sum(1 for r in LEDG['G2 k=1'] if r['kind'] == 'MA')
    L += [f"### 매수 장부 (8월 룰 매수 {nbuy}번 = MA 위 15일로 산 것 {nbma} · HY 해소로 산 것 {nbuy - nbma} · 이득 = 원래 체결가 대비 싸게 산 %)", '',
          '| 원래 신호일 → 체결일 | 이유 | ' + ' | '.join(f"k={k} 체결일 · 이득" for k in KS) + ' |', '|---|---|' + '---|' * len(KS)]
    for i, r0 in enumerate(LEDG['G2 k=1']):
        cells = []
        for k in KS:
            r = LEDG[f"G2 k={k}"][i]
            cells.append('그대로' if r['days'] == 0 else f"{r['p_exec']} · {r['gain']*100:+.1f}%")
        L.append(f"| {r0['sig']} → {r0['exec']} | {r0['kind']} | " + ' | '.join(cells) + ' |')
    L += ['', '## 제가 정한 것', '',
          '1. **기준 A = 8월 룰 1배**(QQQ · 발행어음 · 왕복 0.1%), 세후 도달 = 45 · 46단계와 같은 세후 엔진(40-추가 · s=1.0 · 9.58억 · 표준 풀 1000경로) — 44단계 S0×B0 1배와 같은 경로 · 같은 값(시험). 2배는 재지 않음(지시문 A 기준).',
          '2. **신의 매도**: 보유 중 아래 연속 k일째부터 현금, 단 그 구간이 실제로 15일을 채워 8월 룰 MA 매도로 이어질 때만. HY 매도는 그대로. **신의 매수**: MA 로 현금(8월 룰 MA 상태 켜짐)이고 HY 상태 꺼진 날, 위 연속 k일째부터 보유, 단 그 구간 안에서 실제 매수가 일어날 때만. HY 해소로 늦게 산 매수는 HY 꺼진 날부터만 당겨짐.',
          '3. **측정 1**: 아래(위) 연속이 정확히 k일이 된 날을 한 번으로 셈(구간마다 k 당 한 번). 거리 = 그날 ^NDX 종가 ÷ SMA200 − 1. 위쪽 칸은 아래쪽을 뒤집어 0~+2% · +2~+5% · +5% 이상. 자료 끝에서 열려 있고 15일 못 채운 구간은 뺌.',
          '4. **현실 버전**: 측정 1에서 70% 이상인 (k, 거리) 칸을 구간 안에서 만난 날 신호(다음 날 체결). 틀리면(구간이 15일 전에 끊기면) 끊긴 날 8월 룰 상태로 돌아감 = 다시 삼(매도) / 다시 팜(매수). 칸 고르기에 표본 수 하한 없음(지시문대로 70%만). 칸은 실제 자료(1999~) 전체로 고른 것이라 실제 자료 줄은 표본 안 성적.',
          '5. **가짜 매도 · 가짜 매수** = 당긴 신호의 구간이 15일을 못 채운 것. 부트스트랩은 2027~2033 경로당 평균.',
          '6. Calmar · MDD · 1억 → 는 1999-04-01 ~ 실제 자료 거치식(44단계 (1) 과 같은 셈).', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L += ['', f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE55_sample.md' if SAMPLE else 'STAGE55_pullforward_bound.md')
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'judge_line': JLINE, 'god_pass': god_pass, 'real_pass': real_pass, 'prob': {f"{s}|{k}": v for (s, k), v in PT.items()},
                    'cells_sell': sorted(SC), 'cells_buy': sorted(BC), 'boot': BT, 'lump': LUMP, 'da': da, 'db': db, 'fake': FAKE,
                    'ledger': LEDG, 'test': TEST, 'need': NEED35},
                   open(BASE_DIR / 'STAGE55_pullforward_bound.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JLINE)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:40] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
