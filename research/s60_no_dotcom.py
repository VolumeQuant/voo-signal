# -*- coding: utf-8 -*-
"""60단계. 닷컴 버블을 뺀 세상에서 다시 재기 — 측정만 · 판정 없음 · 봇 · 룰 변경 없음.
부트스트랩 블록 풀에서 1999-04 ~ 2002-12 수익이 들어간 블록을 전부 뺌(2003 이후 자료만). 나머지(46단계 세후 엔진 · N 9.58억 · 1,000경로 · 블록 252 · 504) 그대로.
전략: 1 · 1.5 · 2배 그냥 보유 / + 8월 룰 · 59단계 S1 · S2(1년 고점 재측정판) 가장 나은 칸 · 50단계 TQQQ 폭락 매수 d=50 r=1.0 S1 · S2.
사용: py -3.11 -B s60_no_dotcom.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s59b_s2_rolling import *
from s59b_s2_rolling import _PB3, bisect_left

D03 = D(2003, 1, 1)
I03 = bisect_left(DS, D03)
J59 = _json.load(open(BASE_DIR / 'STAGE59_dip_switch_2x.json', encoding='utf-8'))


def best_of(judge, pre):
    k = max((k for k in judge if k.startswith(pre)), key=lambda k: judge[k]['d'])
    _, d, r = k.split()
    return int(d[2:]), float(r[2:])


B59S1 = best_of(J59['judge'], 'S1')
B59S2 = best_of(J59['s2_roll']['judge'], 'S2') if 's2_roll' in J59 else best_of(J59['judge'], 'S2')
S2ROLL = 's2_roll' in J59
B59S2_OLD = B59S2
B59S2 = (20, B59S2[1])                         # 61단계 때 사용자 지시: 가장 나은 칸(d=40)은 거의 발동 안 함 → 발동이 있는 d=20(r 은 그대로)
STRATS = [('B1', '1배 그냥 보유'), ('R1', '1배 + 8월 룰'), ('B15', '1.5배 그냥 보유'), ('R15', '1.5배 + 8월 룰'), ('B2', '2배 그냥 보유'), ('R2', '2배 + 8월 룰'),
          ('S59a', f"59단계 S1 가장 나은 칸 (d={B59S1[0]} · r={B59S1[1]:g})"),
          ('S59b', f"59단계 S2 ({'1년 고점 재측정 ' if S2ROLL else ''}d={B59S2[0]} · r={B59S2[1]:g} · 발동 있는 칸)"),
          ('T50a', '50단계 TQQQ 폭락 매수 S1 (d=50 · r=1.0)'), ('T50b', '50단계 TQQQ 폭락 매수 S2 (d=50 · r=1.0)')]
FIXW = {'B1': ('N', 0.0), 'R1': ('R', 0.0), 'B15': ('N', 0.5), 'R15': ('R', 0.5), 'B2': ('N', 1.0), 'R2': ('R', 1.0)}
POOLS6 = [('all', 252), ('all', 504), ('nodot', 252), ('nodot', 504)]
WN = {'all': '닷컴 포함', 'nodot': '닷컴 제외'}


def pool6(tag, Lb):
    if tag == 'all':
        return blocks_L(Lb)
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    lo = I03 - 1                                   # ra[k] = k → k+1 수익: 2003 첫 거래일 수익 = ra[I03 − 1]
    rng = random.Random(SEED + 600 + Lb)
    return [[rng.randrange(lo, n - Lb + 1) for _ in range(nblk)] for _ in range(1000)]


_P6 = {}


def boot60(arg):
    tag, Lb, pid = arg
    if (tag, Lb) not in _P6:
        _P6[(tag, Lb)] = pool6(tag, Lb)
    js = _P6[(tag, Lb)][pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2, c3 = synth(adj, rt, 1), synth(adj, rt, 2), synth3(adj, rt)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    one = [1] * NP
    out = {}
    for k, (v, w) in FIXW.items():
        r = eng([c1, c2, c1, c2], ci, [hs if v == 'R' else one] * 4, None, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, track=True)
        out[k] = (r['at'], r['mdd'])
    sh = lambda s: [s[0]] + s[:-1]
    s1 = sh(switch_sig(close, ex, B59S1[0], B59S1[1], False))
    s2 = sh(switch_sig_r(close, ex, B59S2[0], B59S2[1]) if S2ROLL else switch_sig(close, ex, B59S2[0], B59S2[1], True))
    out['S59a'] = run3(c1, c2, ci, s1, s1, YRB, MAYB, SC40, K0, E33)[:2]
    out['S59b'] = run3(c1, c2, ci, s2, s2, YRB, MAYB, SC40, K0, E33)[:2]
    for k, S2 in (('T50a', False), ('T50b', True)):
        st = sh(dip_state(c3, 0, 0, 50, 1.0, S2, ex))
        out[k] = run3(c1, c3, ci, st, st, YRB, MAYB, SC40, K0, E33)[:2]
    chk = None
    if tag == 'all' and Lb == BLOCK and pid < (5 if SAMPLE else 20):
        h_, w_ = wt_rebuy(switch_sig(close, ex, B59S1[0], B59S1[1], False))
        a = run_sw(c1, c2, ci, one, w_, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        stA = ['Q' if h else 'C' for h in hs]
        b = run3(c1, c2, ci, stA, stA, YRB, MAYB, SC40, K0, E33)[0]
        chk = (abs(a - out['S59a'][0]), abs(b - out['R1'][0]))
    return (tag, Lb, pid), out, chk


# ================================================================ 실제 7년 적립 (1999~ · 세전 · 한 덩어리 곡선 × 적립)
def wend(c, wd):
    a, b = c
    return win_end(a, wd) if b is None else 0.5 * win_end(a, wd) + 0.5 * win_end(b, wd)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    blocks()
    p0 = pool6('nodot', 252)
    TEST.append({'what': '닷컴 제외 풀: 가장 이른 블록 첫 수익 날 ≥ 2003-01-02', 'got': float(DS[min(min(js) for js in p0) + 1] >= D03), 'exp': 1.0})
    jobs = [(tag, Lb, i) for tag, Lb in POOLS6 for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BRL = pool.map(boot60, jobs, chunksize=4)
    else:
        BRL = [boot60(j) for j in jobs]
    BR, CHK = {}, []
    for k, out, chk in BRL:
        BR[k] = out
        if chk:
            CHK.append(chk)
    print('부트스트랩', len(jobs), elapsed())
    TEST.append({'what': 'run3(59 S1 칸) = run_sw(같은 신호) 경로별 최대 차(원)', 'got': max(z[0] for z in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': 'run3(1배 + 룰) = eng(1배 + 룰) 경로별 최대 차(원)', 'got': max(z[1] for z in CHK), 'exp': 0.0, 'tol': 1.0})

    def agg(tag, Lb, k):
        rs = [BR[(tag, Lb, i)][k] for i in range(NB)]
        v = [z[0] for z in rs]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'p10': q(v, .1), 'p50': q(v, .5), 'mdd50': q([z[1] for z in rs], .5)}

    BT = {(tag, Lb, k): agg(tag, Lb, k) for tag, Lb in POOLS6 for k, _ in STRATS}
    if not SAMPLE:
        j58 = _json.load(open(BASE_DIR / 'STAGE58_leverage_menu.json', encoding='utf-8'))
        for k, L in (('R1', 1.0), ('R15', 1.5), ('R2', 2.0)):
            TEST.append({'what': f"닷컴 포함 {k} 도달 · 원금손실 = 58단계 L={L:g}", 'got': BT[('all', 252, k)]['succ'] + BT[('all', 252, k)]['below'],
                         'exp': j58['boot'][f"base|{L}"]['succ'] + j58['boot'][f"base|{L}"]['below'], 'tol': 1e-12})
            TEST.append({'what': f"닷컴 포함 {k} 적립 중 낙폭 중앙 = 58단계", 'got': BT[('all', 252, k)]['mdd50'], 'exp': j58['boot'][f"base|{L}"]['mdd50'], 'tol': 1e-12})
    # ---------------------------------------------------------------- 실제 7년 적립
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    C3H = synth3(ADJ, RATE)
    mp = lambda sI: [sI[i] for i in II]
    sA = ['Q' if e else 'C' for e in EXP]
    eqA2 = sim_sig(sA, 0, C1H, C2H, CIH)
    TEST.append({'what': '한 덩어리 sim_sig(1배 + 룰) = simulate 끝값 상대차', 'got': abs(eqA2[-1] / eqA[-1] - 1), 'exp': 0.0, 'tol': 1e-9})
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    s1 = mp(switch_sig(IDX_C, EXI, B59S1[0], B59S1[1], False))
    s2 = mp(switch_sig_r(IDX_C, EXI, B59S2[0], B59S2[1]) if S2ROLL else switch_sig(IDX_C, EXI, B59S2[0], B59S2[1], True))
    T3I = cum([0.0] + [3 * R_IDX[k] - 2 * (RATE_I[k] + 0.6) / 100 / 252 - FEE3 / 252 for k in range(1, NI)])
    t1 = mp(dip_state(T3I, 0, 0, 50, 1.0, False, EXI))
    t2 = mp(dip_state(T3I, 0, 0, 50, 1.0, True, EXI))
    CV = {'B1': (C1H, None), 'R1': (eqA, None), 'B2': (C2H, None), 'R2': (eq2, None), 'B15': (C1H, C2H), 'R15': (eqA, eq2),
          'S59a': (sim_sig(s1, 0, C1H, C2H, CIH), None), 'S59b': (sim_sig(s2, 0, C1H, C2H, CIH), None),
          'T50a': (sim_sig(t1, 0, C1H, C3H, CIH), None), 'T50b': (sim_sig(t2, 0, C1H, C3H, CIH), None)}
    j59 = J59['dca7'].get(f"S1 d={B59S1[0]} r={B59S1[1]:g}")
    H7 = {}
    for k, _ in STRATS:
        ea = [wend(CV[k], wd) for wd in WINS_]
        en = [wend(CV[k], wd) for wd in WINS_ if DS[wd['i0']] >= D03]
        H7[k] = {'all': (min(ea), q(ea, .5)), 'nodot': (min(en), q(en, .5)), 'n_all': len(ea), 'n_nodot': len(en)}
    if j59 and not SAMPLE:
        TEST.append({'what': '59 S1 칸 7년 적립 최악(한 덩어리 곡선 × 적립) = 59단계 run_sw 세전', 'got': H7['S59a']['all'][0], 'exp': j59['worst'], 'tol': 1.0})
    print('7년 적립', elapsed())
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    # ---------------------------------------------------------------- 요약 두 줄
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    eok = lambda v: f"{v/1e8:.2f}억"
    NM = dict(STRATS)
    top = {tag: sorted(STRATS, key=lambda s: -BT[(tag, 252, s[0])]['succ'])[:3] for tag in ('all', 'nodot')}
    l1 = ('1) 도달 1등: 닷컴 포함 ' + ' > '.join(f"{nm} {pc_(BT[('all', 252, k)]['succ'])}" for k, nm in top['all'])
          + ' → 닷컴 제외 ' + ' > '.join(f"{nm} {pc_(BT[('nodot', 252, k)]['succ'])}" for k, nm in top['nodot']) + '.')
    rr = []
    for b, r_, L in (('B1', 'R1', '1배'), ('B15', 'R15', '1.5배'), ('B2', 'R2', '2배')):
        x0, x1 = BT[('nodot', 252, b)], BT[('nodot', 252, r_)]
        rr.append(f"{L} 원금손실 {pc_(x0['below'])} → {pc_(x1['below'])}({pp_(x1['below'] - x0['below'])}) · 도달 {pc_(x0['succ'])} → {pc_(x1['succ'])}({pp_(x1['succ'] - x0['succ'])})")
    l2 = '2) 닷컴 제외에서 8월 룰(그냥 보유 → 룰): ' + ' / '.join(rr) + '.'
    L = ['# 60단계. 닷컴 버블을 뺀 세상에서 다시 재기', '', f"**{l1}**  ", f"**{l2}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252 · 504 · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 판정 없음 · 봇 · 룰 변경 없음**"
         + (' · **표본 실행**' if SAMPLE else ''), '',
         '닷컴 제외 = 블록 풀에서 1999-04 ~ 2002-12 수익이 하루라도 들어간 블록을 전부 뺌(2003-01-02 수익부터 시작하는 블록만). 닷컴 포함 = 지금까지 쓰던 풀(45 · 46단계 같은 시드).', '',
         '## 1. 나란히 (블록 252)', '',
         '| 전략 | 닷컴 포함 도달 · 원금손실 | 닷컴 제외 도달 · 원금손실 | 2033 말 중앙 (포함 · 제외) | 7년 적립 최악 · 중앙 (실제 · 1999~ 창 / 2003~ 창) | 7년 중 계좌 최대 낙폭 중앙 (포함 · 제외) |', '|---|---|---|---|---|---|']
    for k, nm in STRATS:
        a, n_ = BT[('all', 252, k)], BT[('nodot', 252, k)]
        h = H7[k]
        L.append(f"| {nm} | {pc_(a['succ'])} · {pc_(a['below'])} | **{pc_(n_['succ'])} · {pc_(n_['below'])}** | {eok(a['p50'])} · {eok(n_['p50'])} | "
                 f"{eok(h['all'][0])} · {eok(h['all'][1])} / {eok(h['nodot'][0])} · {eok(h['nodot'][1])} | {sp_(a['mdd50'])} · {sp_(n_['mdd50'])} |")
    L += ['', '예: ' + ' / '.join(f"\"{NM[k]} | 닷컴 포함 {pc_(BT[('all', 252, k)]['succ'])} · {pc_(BT[('all', 252, k)]['below'])} | 닷컴 제외 {pc_(BT[('nodot', 252, k)]['succ'])} · {pc_(BT[('nodot', 252, k)]['below'])}\"" for k in ('B2', 'R2')), '',
          '## 2. 블록 504 로 다시', '', '| 전략 | 닷컴 포함 도달 · 원금손실 | 닷컴 제외 도달 · 원금손실 | 계좌 최대 낙폭 중앙 (포함 · 제외) |', '|---|---|---|---|']
    for k, nm in STRATS:
        a, n_ = BT[('all', 504, k)], BT[('nodot', 504, k)]
        L.append(f"| {nm} | {pc_(a['succ'])} · {pc_(a['below'])} | {pc_(n_['succ'])} · {pc_(n_['below'])} | {sp_(a['mdd50'])} · {sp_(n_['mdd50'])} |")
    L += ['', '## 제가 정한 것', '',
          f"1. **닷컴 제외 풀** = 블록 시작점을 2003-01-02 수익(1999 자료의 {I03 - 1}번째 수익)부터만 무작위로 · 시드 = SEED + 600 + 블록 길이(닷컴 포함 풀과 다른 난수열 — 같은 시드로는 같은 시작점을 뽑을 수 없어서). 경로 시작 지수 · HY 수준은 이전과 같은 1999 값에서 변화만 이어 붙임(룰은 변화로만 판단).",
          f"2. **59단계 가장 나은 칸** = 59단계 판정의 선 대비 값이 가장 큰 칸: S1 d={B59S1[0]} · r={B59S1[1]:g} · S2 " + ('1년 고점 재측정판' if S2ROLL else '1985~ 고점판') + f" d={B59S2[0]} · r={B59S2[1]:g}(처음엔 가장 나은 칸 d={B59S2_OLD[0]} · r={B59S2_OLD[1]:g} 였으나 거의 발동하지 않아 사용자 지시로 d=20 으로 바꿈 · r 은 그대로). 엔진은 50단계 run3(두 계좌 같은 상태 · 갈아탈 때 해외 실현이익 22%).",
          '3. **50단계 TQQQ** = 50단계 dip_state 그대로(TQQQ 합성의 전고점 대비 50% · 그 고점 회복 시 QQQ) · 두 계좌 모두 같은 상태(50단계 주 계산).',
          '4. **1.5배** = 적립금을 1배 · 2배에 반씩(45 · 58단계 방식 · 리밸런싱 없음).',
          '5. **7년 적립** = 실제 1999-04~ 39단계 창 · 세전 · 각 전략의 한 덩어리 곡선 위에 적립(곡선은 상태로만 움직여 금액과 무관). "2003~ 창" = 2003-01 이후 시작한 창만.',
          '6. **계좌 최대 낙폭** = 부트스트랩 경로마다 2027-01 ~ 2033-12 돈 흐름 반영 최대 낙폭(39b · 58단계 방식)의 중앙.', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE60_sample.md' if SAMPLE else 'STAGE60_no_dotcom.md'), L)
    if not SAMPLE:
        _json.dump({'summary': [l1, l2], 'strats': STRATS, 'best59': {'S1': B59S1, 'S2': B59S2, 's2_roll': S2ROLL}, 'boot': {f"{t}|{Lb}|{k}": v for (t, Lb, k), v in BT.items()},
                    'dca7': H7, 'test': TEST}, open(BASE_DIR / 'STAGE60_no_dotcom.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(l1)
    print(l2)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
