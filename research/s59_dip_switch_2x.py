# -*- coding: utf-8 -*-
"""59단계. 하락장에 QQQ → 2배로 갈아타기, 회복하면 되돌리기 — 측정만. 봇 · 룰 변경 없음.
규칙: 평소 1배. 나스닥100 이 고점 대비 d% 빠진 날(종가) → 다음 날 종가에 1배 전부 팔고 2배. 2배 보유 중 나스닥100 이 (바꿀 때의 전고점) × r 이상 → 다음 날 1배.
S1 = 8월 룰 없음 · S2 = 방어 신호면 전부 현금, 재매수 신호 날 낙폭이 d 이상이면 2배로(아니면 1배).
엔진 = 45단계 run_sw(두 계좌 · 1배 ↔ 2배 전량 교체 · 해외 실현이익 22% · 250만 공제). 사용: py -3.11 -B s59_dip_switch_2x.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s57_video_ladder import *
from s57_video_ladder import bisect_left, bisect_right

DS_ = [20, 30, 40, 50]
RS_ = [0.85, 0.95, 1.0]
SS_ = ['S1', 'S2']
CELLS59 = [(s, d, r) for s in SS_ for d in DS_ for r in RS_]
SNAME = {'S1': 'S1 룰 없음', 'S2': 'S2 8월 룰'}
EVX3 = {'x00': ('2000~02', D(2000, 1, 1), D(2003, 1, 1)), 'x08': ('2008', D(2007, 10, 1), D(2009, 4, 1)), 'x22': ('2022', D(2022, 1, 1), D(2023, 1, 1))}
POOLS3 = [('main', 252), ('main', 504)] + [(k, 252) for k in EVX3]


def cn(c):
    return f"{c[0]} d={c[1]} r={c[2]:g}"


# ================================================================ 신호
def switch_sig(close, ex, d, r, S2, i0=0):
    """t 종가에 정한 상태 'Q'(1배) · 'T'(2배) · 'C'(현금, S2 방어). 다음 날 종가부터 적용. 낙폭 = close 의 그날까지 최고 대비(자료 첫날부터).
    T 로 바꿀 때 P = 그때 최고 · 되돌림 = close ≥ P × r. 되돌린 뒤 낙폭이 아직 d 이하면 낙폭이 d 위로 올라온 다음에 다시 무장(50단계와 같음).
    S2: 방어(ex = 0) 중엔 'C'. 재매수 신호 날(ex 0 → 1) 낙폭 ≤ −d 면 T(P = 그때 최고), 아니면 Q."""
    n = len(close)
    sig = ['Q'] * n
    mx = max(close[:i0 + 1])
    prod, armed, P = 'Q', True, None
    dth = -d / 100
    in_def = False
    for t in range(i0, n):
        c = close[t]
        if c > mx:
            mx = c
        dd = c / mx - 1
        if S2 and not ex[t]:
            in_def = True
            sig[t] = 'C'
            continue
        if S2 and in_def:
            in_def = False
            if dd <= dth:
                prod, P, armed = 'T', mx, False
            else:
                prod, armed = 'Q', True
            sig[t] = prod
            continue
        if prod == 'T':
            if c >= P * r:
                prod = 'Q'
                armed = dd > dth
        else:
            if not armed and dd > dth:
                armed = True
            if armed and dd <= dth:
                prod, P, armed = 'T', mx, False
        sig[t] = prod
    return sig


def to_hw(sig):
    """-> hs, wt (run_sw 용: t 종가 뒤 보유 · 벌). 하루 늦춤."""
    s0 = [sig[0]] + sig[:-1]
    hs = [0 if z == 'C' else 1 for z in s0]
    wt, cur = [], 0
    for z in s0:
        if z != 'C':
            cur = 1 if z == 'T' else 0
        wt.append(cur)
    return hs, wt


def wt_rebuy(sig):
    """현금 날의 벌 = 다음 재매수 때 살 벌(run_sw 는 재매수 날 wt[t] 로 삼)."""
    hs, wt = to_hw(sig)
    nxt = 0
    for t in range(len(wt) - 1, -1, -1):
        if hs[t]:
            nxt = wt[t]
        else:
            wt[t] = nxt
    return hs, wt


# ================================================================ 부트스트랩
def pool_blocks3(tag, Lb):
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    if tag == 'main':
        return blocks_L(Lb)
    _, a, b = EVX3[tag]
    ia, ib = bisect_left(DS, a), bisect_left(DS, b)
    starts = [j for j in range(0, n - Lb + 1) if (j + Lb - 1 < ia - 1 or j >= ib - 1)]
    rng = random.Random(SEED + 530 + sum(ord(ch) for ch in tag) + Lb)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


_PB3 = {}


def boot59(arg):
    tag, Lb, pid = arg
    if (tag, Lb) not in _PB3:
        _PB3[(tag, Lb)] = pool_blocks3(tag, Lb)
    js = _PB3[(tag, Lb)][pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    one = [1] * NP
    out = {}
    for w in WS_:
        out[('FR', w)] = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, evals=[E33])['ev'][E33][0]
        out[('FN', w)] = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, gmode='bh', evals=[E33])['ev'][E33][0]
    for c in CELLS59:
        s, d, r = c
        sig = switch_sig(close, ex, d, r, s == 'S2')
        h_, w_ = wt_rebuy(sig)
        if s == 'S1':
            h_ = one
        v = run_sw(c1, c2, ci, h_, w_, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        days = range(K0 + 1, E33 + 1)
        hold = [t for t in days if h_[t]]
        n2 = sum(1 for t in hold if w_[t])
        out[c] = (v, 1 + n2 / max(1, len(hold)), n2 / len(days))
    chk = None
    if tag == 'main' and Lb == BLOCK and pid < (5 if SAMPLE else 20):
        a1 = run_sw(c1, c2, ci, hs, [0] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        a2 = run_sw(c1, c2, ci, one, [0] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        a3 = run_sw(c1, c2, ci, hs, [1] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        chk = (abs(a1 - out[('FR', 0.0)]), abs(a2 - out[('FN', 0.0)]), abs(a3 - out[('FR', 1.0)]))
    return (tag, Lb, pid), out, chk


# ================================================================ 실제 7년 적립 (1999~ · 세전)
IDXH = [IDX_C[i] for i in II]


def sigH(c):
    s, d, r = c
    sI = switch_sig(IDX_C, EXI, d, r, s == 'S2')
    return [sI[i] for i in II]


def hist59(c):
    sig = sigH(c)
    h_, w_ = wt_rebuy(sig)
    if c[0] == 'S1':
        h_ = [1] * N
    ends = []
    for wd in WINS_:
        r_ = run_sw(C1H, C2H, CIH, h_, w_, YRH, set(), dict(wd['sch']), wd['i0'], wd['e'], evals=[wd['e']])['ev'][wd['e']]
        ends.append(r_[0] + r_[1])
    return c, ends


# ================================================================ 발동 장부 (1985~ 합성 · 지수 달력)
def sim_sig(sig, i0, Q, T, CA):
    """한 덩어리: t 종가 상태 sig[t] → t+1 수익. 바꿀 때 한쪽 0.05% × (판 것 + 산 것)."""
    eq, held = [1.0], sig[i0]
    for k in range(i0 + 1, len(Q)):
        g = Q[k] / Q[k - 1] - 1 if held == 'Q' else (T[k] / T[k - 1] - 1 if held == 'T' else CA[k] / CA[k - 1] - 1)
        v = eq[-1] * (1 + g)
        tg = sig[k - 1]
        if tg != held:
            v *= (1 - SIDE) ** ((held != 'C') + (tg != 'C'))
            held = tg
        eq.append(v)
    return eq


def ledger59(c, Q, T, CA, ds, idx, ex, i0=0):
    s, d, r = c
    S2 = s == 'S2'
    sig = switch_sig(idx, ex, d, r, S2, i0)
    sigA = [('Q' if ex[t] else 'C') if S2 else 'Q' for t in range(len(idx))]
    eq = sim_sig(sig, i0, Q, T, CA)
    eqA = sim_sig(sigA, i0, Q, T, CA)
    n = len(idx)
    rows = []
    t = i0 + 1
    while t < n:
        if sig[t] == 'T' and sig[t - 1] != 'T':
            a = t
            b = a
            while b + 1 < n and sig[b + 1] == 'T':
                b += 1
            done = b + 1 < n
            ea, eb = a + 1, min(n - 1, b + 2) if done else n - 1     # 체결: 다음 날 종가
            mxa = max(idx[i0:a + 1])
            low = min(idx[a:eb + 1])
            pr = (eq[eb - i0] / eq[ea - i0]) / (eqA[eb - i0] / eqA[ea - i0]) - 1
            rows.append({'sig': str(ds[a]), 'exe': str(ds[ea]), 'dd': idx[a] / mxa - 1, 'more': low / idx[a] - 1, 'back': str(ds[eb]) if done else None,
                         'yrs': (ds[eb] - ds[ea]).days / 365.25, 'pnl': pr, 'rebuy': S2 and sig[a - 1] == 'C'})
            t = b + 1
        t += 1
    tot = eq[-1] / eqA[-1] - 1
    return rows, tot, eq, eqA


def win_drops(idx, ds, th, nm=84):
    """7년 창(매달 시작 · 지수 달력 · 창 시작부터의 최고 기준)마다 −th 이상 하락 에피소드 수(닿음 → 그 고점 회복 = 한 번)."""
    mons = []
    for i, dd in enumerate(ds):
        if not mons or (mons[-1][0], mons[-1][1]) != (dd.year, dd.month):
            mons.append([dd.year, dd.month, i, i])
        else:
            mons[-1][3] = i
    mons = mons[:-1]
    cnt = []
    for s in range(len(mons) - nm + 1):
        a, b = mons[s][2], mons[s + nm - 1][3]
        pk, k, down = idx[a], 0, False
        for i in range(a, b + 1):
            v = idx[i]
            if v >= pk:
                pk, down = v, False
                continue
            if not down and v / pk - 1 <= -th:
                k += 1
                down = True
        cnt.append(k)
    return cnt


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    # ---------------------------------------------------------------- 손 시험: 신호
    tc = [100, 100, 79, 75, 90, 101, 101]
    s_ = switch_sig(tc, [1] * 7, 20, 1.0, False)
    TEST.append({'what': '신호 손 예시(d=20 · r=1: −21% 날 T · 전고점 회복 날 Q)', 'got': ''.join(s_), 'exp': 'QQTTTQQ'})
    s_ = switch_sig(tc, [1, 1, 1, 0, 0, 1, 1], 20, 1.0, True)
    TEST.append({'what': 'S2 손 예시(T 중 방어 → C · 재매수 날 낙폭 +1% → Q)', 'got': ''.join(s_), 'exp': 'QQTCCQQ'})
    s_ = switch_sig([100, 100, 75, 75, 70, 70, 85], [1, 1, 0, 0, 1, 1, 1], 20, 1.0, True)
    TEST.append({'what': 'S2 손 예시(방어 중 −25% → 재매수 날 낙폭 −30% → T)', 'got': ''.join(s_), 'exp': 'QQCCTTT'})
    h_, w_ = wt_rebuy(list('QQTCCTT'))
    TEST.append({'what': 'run_sw 입력(하루 늦춤 · 현금 날 벌 = 재매수 벌)', 'got': ''.join(map(str, h_)) + '/' + ''.join(map(str, w_)), 'exp': '1111001/0001111'})
    # ---------------------------------------------------------------- 부트스트랩
    blocks()
    jobs = [(tag, Lb, i) for tag, Lb in POOLS3 for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BRL = pool.map(boot59, jobs, chunksize=4)
    else:
        BRL = [boot59(j) for j in jobs]
    print('부트스트랩', len(jobs), elapsed())
    BR, CHK = {}, []
    for k, out, chk in BRL:
        BR[k] = out
        if chk:
            CHK.append(chk)
    TEST.append({'what': 'run_sw(늘 1배 · 룰) = run(w2=0) 경로별 최대 차(원)', 'got': max(z[0] for z in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': 'run_sw(늘 1배 · 룰 없음) = run 무지성 경로별 최대 차(원)', 'got': max(z[1] for z in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': 'run_sw(늘 2배 · 룰) = run(w2=1) 경로별 최대 차(원)', 'got': max(z[2] for z in CHK), 'exp': 0.0, 'tol': 1.0})

    def agg(tag, Lb, key):
        rs = [BR[(tag, Lb, i)][key] for i in range(NB)]
        v = [z[0] if isinstance(z, tuple) else z for z in rs]
        o = {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'p10': q(v, .1), 'p50': q(v, .5)}
        if isinstance(rs[0], tuple):
            o.update({'lev': sum(z[1] for z in rs) / NB, 'sh2': sum(z[2] for z in rs) / NB})
        return o

    BT = {}
    for tag, Lb in POOLS3:
        for key in [('FR', w) for w in WS_] + [('FN', w) for w in WS_] + CELLS59:
            BT[(tag, Lb, key)] = agg(tag, Lb, key)
    if not SAMPLE:
        j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
        for Lb in (252, 504):
            for w in WS_:
                TEST.append({'what': f"고정 {1+w:g}배+룰 블록 {Lb} 도달 · 원금손실 = 45단계", 'got': BT[('main', Lb, ('FR', w))]['succ'] + BT[('main', Lb, ('FR', w))]['below'],
                             'exp': j45['boot'][f"{Lb}|fix|{w}"]['succ_main3'] + j45['boot'][f"{Lb}|fix|{w}"]['below'], 'tol': 1e-12})

    def dline(tag, Lb, c, kind='FR'):
        b = BT[(tag, Lb, c)]
        pts = [(BT[(tag, Lb, (kind, w))]['below'], BT[(tag, Lb, (kind, w))]['succ']) for w in WS_]
        la, ext = interp(pts, b['below'])
        return b['succ'] - la, la, ext

    # ---------------------------------------------------------------- 판정
    def nbs(c):
        s, d, r = c
        i, j = DS_.index(d), RS_.index(r)
        return [(s, DS_[k], r) for k in (i - 1, i + 1) if 0 <= k < len(DS_)] + [(s, d, RS_[k]) for k in (j - 1, j + 1) if 0 <= k < len(RS_)]

    JD = {}
    for c in CELLS59:
        d0, la, ext = dline('main', 252, c)
        nb = {cn(n_): dline('main', 252, n_)[0] for n_ in nbs(c)}
        d5 = dline('main', 504, c)[0]
        evd = {EVX3[t][0]: dline(t, 252, c)[0] for t in EVX3}
        a = d0 >= 0.05 - 1e-12
        b = all(sgn(v) == sgn(d0) for v in nb.values())
        cc = sgn(d5) == sgn(d0)
        dd_ = all(sgn(v) == sgn(d0) for v in evd.values())
        JD[c] = {'d': d0, 'line': la, 'ext': ext, 'nb': nb, 'd504': d5, 'ev': evd, 'a': a, 'b': b, 'c': cc, 'dd': dd_, 'pass': a and b and cc and dd_,
                 'dN': dline('main', 252, c, 'FN')[0], 'dA': BT[('main', 252, c)]['succ'] - BT[('main', 252, ('FR', 0.0))]['succ'],
                 'dAb': BT[('main', 252, c)]['below'] - BT[('main', 252, ('FR', 0.0))]['below']}
    # ---------------------------------------------------------------- 실제 7년 적립
    hj = CELLS59
    if nw > 1:
        with Pool(nw) as pool:
            HR = dict(pool.map(hist59, hj, chunksize=1))
    else:
        HR = dict(hist59(c) for c in hj)
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    HRA = [win_end(eqA, wd) for wd in WINS_]
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    HR2 = [win_end(eq2, wd) for wd in WINS_]
    H7 = {c: {'worst': min(v), 'p50': q(v, .5)} for c, v in HR.items()}
    for w in WS_:
        hw = [(1 - w) * a + w * b for a, b in zip(HRA, HR2)]
        H7[('F', w)] = {'worst': min(hw), 'p50': q(hw, .5)}
    tA = hist59(('S2', 999, 1.0))[1]
    TEST.append({'what': '7년 적립 run_sw(S2 · 발동 없음 d=999) = 1배+룰 simulate + win_end 창마다 최대 차(원)', 'got': max(abs(a - b) for a, b in zip(tA, HRA)), 'exp': 0.0, 'tol': 1.0})
    print('7년 적립', elapsed())
    # ---------------------------------------------------------------- 장부 (1985~) · QLD 확인 · 7년 창 하락 횟수
    LED, LTOT = {}, {}
    for c in CELLS59:
        rows, tot, eq, eqA_ = ledger59(c, Q1, T2, CI_I, IX, IDX_C, EXI)
        LED[c], LTOT[c] = rows, tot
    QLDA = read_adj('QLD.csv')
    iq = bisect_left(IX, min(QLDA))
    QQA = {d: a for d, a in zip(DS, ADJ)}
    QL, QQ = [], []
    for d in IX[iq:]:
        QL.append(QLDA.get(d, QL[-1] if QL else None))
        QQ.append(QQA.get(d, QQ[-1] if QQ else None))
    QCHK = {}
    for c in [z for z in CELLS59 if z[2] == 1.0]:
        # 같은 신호(1985~ 최고 기준)로 2006-06-21 부터 한 덩어리: 합성 vs 실물
        s, d, r = c
        sig = switch_sig(IDX_C, EXI, d, r, s == 'S2')[iq:]
        sigA = [('Q' if EXI[iq + t] else 'C') if s == 'S2' else 'Q' for t in range(len(sig))]
        res = {}
        for nm, Qx, Tx in (('합성', Q1[iq:], T2[iq:]), ('실물', QQ, QL)):
            e1 = sim_sig(sig, 0, Qx, Tx, CI_I[iq:])
            e0 = sim_sig(sigA, 0, Qx, Tx, CI_I[iq:])
            res[nm] = e1[-1] / e0[-1] - 1
        QCHK[c] = res
    DROPS = {th: win_drops(IDX_C, IX, th) for th in (0.20, 0.30, 0.40)}
    print('장부', elapsed())
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    PASS = {s: [c for c in CELLS59 if c[0] == s and JD[c]['pass']] for s in SS_}
    VERD = {s: (f"채택 후보 — {' · '.join(cn(c) for c in PASS[s])}" if PASS[s] else f"기각 — 12칸 전부 a~d 를 다 넘지 못함 (선 대비 가장 나은 칸 {cn(max((c for c in CELLS59 if c[0] == s), key=lambda c: JD[c]['d']))} {JD[max((c for c in CELLS59 if c[0] == s), key=lambda c: JD[c]['d'])]['d']*100:+.1f}%p)") for s in SS_}
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    ox = lambda b: 'O' if b else 'X'
    eok = lambda v: f"{v/1e8:.2f}억"
    j50 = (BASE_DIR / 'STAGE50_tqqq_dip.md').read_text(encoding='utf-8').split('\n')
    j52 = (BASE_DIR / 'STAGE52_combo.md').read_text(encoding='utf-8').split('\n')
    l50 = [x.strip().strip('*').rstrip('*').strip() for x in j50 if x.startswith('**S1') or x.startswith('**S2')]
    l52 = [x.strip().strip('*').rstrip('*').strip() for x in j52 if x.startswith('**나:')]
    L = ['# 59단계. 하락장에 QQQ → 2배로 갈아타기, 회복하면 되돌리기', '',
         f"**S1 (8월 룰 없음): {VERD['S1']}**  ", f"**S2 (8월 룰): {VERD['S2']}**", '', '<<WHY>>', '',
         '나란히 (이전 단계 판정 줄 그대로):', '', *[f"- 50단계(TQQQ 갈아타기) {x}" for x in l50], *[f"- 52단계(A 위 TQQQ 결합) {x}" for x in l52], '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로(45 · 46단계 같은 시드 · 블록 252 · 504 · 사건 블록 빼기 3개) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · "
         '체결 = 신호 다음 날 종가 · 갈아탈 때 팔고 사기 각 0.05% · 해외 실현이익 22%(연 250만 공제) · **측정만 · 봇 · 룰 변경 없음**' + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록(모두 만족해야 채택 후보): a 같은 원금손실의 고정 배율 선(1 · 1.25 · 1.5 · 1.75 · 2배 + 8월 룰) 대비 도달 +5%p 이상 · b 이웃 칸(d · r 한 칸 옆) 같은 부호 · c 블록 504 같은 부호 · d 2000~02 · 2008 · 2022 블록을 하나씩 빼도 같은 부호.', '',
         '## 1. 비교표 (블록 252 · 2033년 말 세후)', '',
         '| 칸 | 실효 배율(보유일) | 2배 든 기간 | 도달 | 원금손실 | 하위 10% · 중앙 | 7년 적립 최악 · 중앙(실제 1999~ · 세전) | A 대비 도달 · 원금손실 | a 선 대비 | b 이웃 | c 504 | d 사건 빼기 2000~02 · 2008 · 2022 | 판정 | (참고) 룰 없는 고정 선 대비 |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for w in WS_:
        b = BT[('main', 252, ('FR', w))]
        nm = 'A 1배 + 8월 룰' if w == 0 else f"F{1+w:g} + 8월 룰"
        hh = H7[('F', w)]
        L.append(f"| {nm} | {1+w:g}배 | — | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {eok(hh['worst'])} · {eok(hh['p50'])} | — | (선 위의 점) | | | | | |")
    for s in SS_:
        for c in [z for z in CELLS59 if z[0] == s]:
            b, j = BT[('main', 252, c)], JD[c]
            h = H7[c]
            L.append(f"| **{cn(c)}** | {b['lev']:.2f}배 | {pc_(b['sh2'])} | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {eok(h['worst'])} · {eok(h['p50'])} | {pp_(j['dA'])} · {pp_(j['dAb'])} | "
                     f"{pp_(j['d'])}{' (연장)' if j['ext'] else ''} {ox(j['a'])} | {ox(j['b'])} | {pp_(j['d504'])} {ox(j['c'])} | " + ' · '.join(pp_(v) for v in j['ev'].values()) + f" {ox(j['dd'])} | **{'채택 후보' if j['pass'] else '탈락'}** | {pp_(j['dN'])} |")
    L += ['', '- 실효 배율 = 룰 보유일 중 (1 + 2배 든 날 비율) · 2배 든 기간 = 2027-01 ~ 2033-12 전체 날 중 2배를 든 날 비율. 연장 = 선(2배 점) 바깥이라 가까운 두 점으로 연장해 읽음.',
          '- 고정 선 점(블록 252, 도달 · 원금손실): ' + ' · '.join(f"{1+w:g}배 {pc_(BT[('main', 252, ('FR', w))]['succ'])} · {pc_(BT[('main', 252, ('FR', w))]['below'])}" for w in WS_)
          + ' / 룰 없는 고정: ' + ' · '.join(f"{1+w:g}배 {pc_(BT[('main', 252, ('FN', w))]['succ'])} · {pc_(BT[('main', 252, ('FN', w))]['below'])}" for w in WS_), '',
          '## 2. 발동 장부 (1985-10 ~ 합성 · ^NDX 낙폭 · r = 1.0 칸)', '',
          '"1배 대비" = 바꾼 날(체결)부터 되돌린 날(체결)까지 이 전략 ÷ 그냥 1배(S1) 또는 1배 + 8월 룰(S2) − 1. 그동안 S2 는 방어로 현금이었을 수 있음. 미회복 = 지금까지 2배(또는 S2 현금) 그대로.', '']
    for s in SS_:
        for d in DS_:
            c = (s, d, 1.0)
            rows = LED[c]
            L += [f"**{cn(c)}** — 발동 {len(rows)}번 · 1985~ 전 기간 끝 금액 {'1배' if s == 'S1' else '1배 + 8월 룰'} 대비 {sp_(LTOT[c])}", '',
                  '| 신호 날 → 바꾼 날 | 그때 낙폭 | 바꾼 뒤 추가 최대 낙폭 | 되돌린 날 | 1배 대비 |', '|---|---|---|---|---|']
            for rw in rows:
                back = rw['back'] if rw['back'] else f"미회복 · 현재까지 {rw['yrs']:.1f}년"
                L.append(f"| {rw['sig']} → {rw['exe']}{' (재매수)' if rw['rebuy'] else ''} | {sp_(rw['dd'])} | {sp_(rw['more'])} | {back} | **{sp_(rw['pnl'])}** |")
            L.append('')
    L += ['전 칸 요약 (발동 수 · 1985~ 끝 금액 비교 대상 대비 · 2006-06-21~ 같은 신호로 합성 vs 실물 QLD — r = 1.0 칸만):', '',
          '| 칸 | 발동 | 플러스 발동 | 1985~ 끝 금액 대비 | 2006~ 합성 · 실물 |', '|---|---|---|---|---|']
    for c in CELLS59:
        qq = QCHK.get(c)
        L.append(f"| {cn(c)} | {len(LED[c])} | {sum(1 for rw in LED[c] if rw['pnl'] > 0)} | {sp_(LTOT[c])} | " + (f"{sp_(qq['합성'])} · {sp_(qq['실물'])}" if qq else '—') + ' |')
    L += ['', '## 3. 참고 — 7년 창마다 큰 하락이 몇 번 왔나 (^NDX 1985-10 ~ · 매달 시작 84개월 창 · 창 시작부터의 최고 기준 · 닿음 → 그 고점 회복 = 한 번)', '',
          '| 하락 | 창 수 | 0번 | 1번 | 2번 | 3번 이상 |', '|---|---|---|---|---|---|']
    for th, cnt in DROPS.items():
        nn = len(cnt)
        L.append(f"| −{int(th*100)}% | {nn} | {pc_(sum(1 for z in cnt if z == 0)/nn)} | {pc_(sum(1 for z in cnt if z == 1)/nn)} | {pc_(sum(1 for z in cnt if z == 2)/nn)} | {pc_(sum(1 for z in cnt if z >= 3)/nn)} |")
    L += ['', '## 제가 정한 것', '',
          '1. **낙폭** = ^NDX 종가의 그날까지 최고(1985-10 부터 · 부트스트랩은 경로 시작부터) 대비. 되돌림 기준 P = 2배로 바꿀 때의 그 최고. 되돌린 뒤 낙폭이 아직 −d 이하면, −d 위로 올라온 다음에 다시 발동 가능(50단계와 같음).',
          '2. **S2** — 방어면 1배 · 2배 전부 현금(달러 발행어음). 재매수 신호 날 낙폭 ≤ −d 면 2배(P = 그때 최고), 아니면 1배. 2배 보유 중 방어로 팔렸다가 재매수 때 낙폭이 d 보다 얕으면 1배로 돌아옴(그 날이 되돌림).',
          '3. **세금 · 계좌** = 45단계 run_sw: ISA · 해외 두 계좌 모두 전량 교체 · 해외 매도 실현이익 연 합산 − 250만 → 22% 다음 해 5월. ISA 2배는 지시대로 418660 자리지만 엔진은 합성 2배 그대로(환율 고정 · 하루 지연 · 보수 차이는 58단계 5절: 도달 +0.4~0.5%p 수준).',
          '4. **판정 선** = 지시대로 고정 배율 + 8월 룰 선(S1 도 이 선). 룰 없는 고정 선 대비는 참고 열. 사건 블록 빼기 = 그 기간과 겹치는 블록을 풀에서 빼고 1,000경로 다시(53 · 56b 단계와 같은 시드 방식).',
          '5. **7년 적립** = 실제 1999-04~ QQQ 달력 39단계 창 · 세전 한 계좌(세금 없음). 신호는 ^NDX 1985~ 최고 기준.',
          '6. **발동 장부** = 1985-10 ~ 1999-03 은 ^NDX 가격지수(배당 없음) 위 합성. 한 덩어리 · 바꿀 때 팔기 · 사기 각 0.05%. "2006~ 합성 · 실물" = 같은 신호로 2006-06-21(QLD 상장) 부터 한 덩어리, 1배는 QQQ 수정종가 · 2배는 QLD 수정종가.',
          '7. **7년 창 하락 횟수** = 창 안에서 창 시작부터의 최고 기준(1985~ 최고 기준이면 2000 고점이 2015 까지 안 넘겨져 2008 이 셈에서 빠지므로).', '',
          '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        L.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.6g}'} | {e_ if isinstance(e_, str) else f'{e_:.6g}'} | {ox(t['ok'])} |")
    L += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE59_sample.md' if SAMPLE else 'STAGE59_dip_switch_2x.md'), L)
    if not SAMPLE:
        kj = lambda k: '|'.join(str(z) for z in k)
        _json.dump({'verdict': VERD, 'need': NEED35, 'prin': PRIN, 'boot': {f"{t}|{Lb}|{kj(k) if isinstance(k, tuple) else k}": v for (t, Lb, k), v in BT.items()},
                    'judge': {cn(c): v for c, v in JD.items()}, 'dca7': {(cn(c) if c[0] in SS_ else f"F{1+c[1]:g}"): v for c, v in H7.items()},
                    'ledger': {cn(c): {'rows': LED[c], 'total': LTOT[c]} for c in CELLS59}, 'qld_check': {cn(c): v for c, v in QCHK.items()},
                    'drops7': {str(th): {'n': len(cn_), 'dist': [sum(1 for z in cn_ if z == k) for k in range(max(cn_) + 1)]} for th, cn_ in DROPS.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE59_dip_switch_2x.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(VERD)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
