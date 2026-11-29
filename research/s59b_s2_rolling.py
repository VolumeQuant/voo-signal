# -*- coding: utf-8 -*-
"""59단계 S2 재측정 — 낙폭 = 그날까지 최근 252거래일 최고가 대비("이번 하락장에서 얼마나 빠졌나"). 나머지 · 판정 기준은 59단계 그대로. 측정만.
결과는 STAGE59_dip_switch_2x.md 에 "S2 재측정(1년 고점 기준)" 절로 붙이고 판정 줄 갱신 · json 에 's2_roll' 키.
사용: py -3.11 -B s59b_s2_rolling.py [--sample] [--workers N]"""
import sys
import json as _json
from collections import deque
from multiprocessing import Pool
from s59_dip_switch_2x import *
from s59_dip_switch_2x import _PB3, bisect_left

WIN = 252
CELLS_R = [('S2', d, r) for d in DS_ for r in RS_]


def roll_max(c, w=WIN):
    out, dq = [], deque()
    for i, v in enumerate(c):
        while dq and c[dq[-1]] <= v:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - w:
            dq.popleft()
        out.append(c[dq[0]])
    return out


def switch_sig_r(close, ex, d, r, i0=0, w=WIN):
    """59단계 switch_sig(S2) 와 같고, 고점만 '그날까지 최근 w 거래일 최고 종가'. 되돌림 기준 P = 바꿀 때의 그 1년 고점."""
    n = len(close)
    rm = roll_max(close, w)
    sig = ['Q'] * n
    prod, armed, P = 'Q', True, None
    dth = -d / 100
    in_def = False
    for t in range(i0, n):
        c = close[t]
        mx = rm[t]
        dd = c / mx - 1
        if not ex[t]:
            in_def = True
            sig[t] = 'C'
            continue
        if in_def:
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


def boot59r(arg):
    tag, Lb, pid = arg
    if (tag, Lb) not in _PB3:
        _PB3[(tag, Lb)] = pool_blocks3(tag, Lb)
    js = _PB3[(tag, Lb)][pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    ex = hs[1:] + [hs[-1]]
    out = {}
    for w in WS_:
        out[('FR', w)] = run(c1, c2, ci, hs, YRB, MAYB, SC40, w, K0, E33, evals=[E33])['ev'][E33][0]
    days = range(K0 + 1, E33 + 1)
    for c in CELLS_R:
        sig = switch_sig_r(close, ex, c[1], c[2])
        h_, w_ = wt_rebuy(sig)
        v = run_sw(c1, c2, ci, h_, w_, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
        hold = [t for t in days if h_[t]]
        n2 = sum(1 for t in hold if w_[t])
        out[c] = (v, 1 + n2 / max(1, len(hold)), n2 / len(days))
    return (tag, Lb, pid), out


def hist59r(c):
    sI = switch_sig_r(IDX_C, EXI, c[1], c[2])
    h_, w_ = wt_rebuy([sI[i] for i in II])
    ends = []
    for wd in WINS_:
        r_ = run_sw(C1H, C2H, CIH, h_, w_, YRH, set(), dict(wd['sch']), wd['i0'], wd['e'], evals=[wd['e']])['ev'][wd['e']]
        ends.append(r_[0] + r_[1])
    return c, ends


def ledger59r(c, Q, T, CA, ds, idx, ex):
    sig = switch_sig_r(idx, ex, c[1], c[2])
    rm = roll_max(idx)
    sigA = ['Q' if ex[t] else 'C' for t in range(len(idx))]
    eq, eqA = sim_sig(sig, 0, Q, T, CA), sim_sig(sigA, 0, Q, T, CA)
    n, rows, t = len(idx), [], 1
    while t < n:
        if sig[t] == 'T' and sig[t - 1] != 'T':
            a = b = t
            while b + 1 < n and sig[b + 1] == 'T':
                b += 1
            done = b + 1 < n
            ea, eb = a + 1, (min(n - 1, b + 2) if done else n - 1)
            pk_i = max(range(max(0, a - WIN + 1), a + 1), key=lambda i: idx[i])
            rows.append({'sig': str(ds[a]), 'exe': str(ds[ea]), 'peak': str(ds[pk_i]), 'dd': idx[a] / rm[a] - 1, 'more': min(idx[a:eb + 1]) / idx[a] - 1,
                         'back': str(ds[eb]) if done else None, 'yrs': (ds[eb] - ds[ea]).days / 365.25,
                         'pnl': (eq[eb] / eq[ea]) / (eqA[eb] / eqA[ea]) - 1, 'rebuy': sig[a - 1] == 'C'})
            t = b + 1
        t += 1
    return rows, eq[-1] / eqA[-1] - 1


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    rmI = roll_max(IDX_C)
    ex_ = {}
    for dstr in ('2022-06-13', '2008-11-20'):
        i = bisect_left(IX, D.fromisoformat(dstr))
        pk = max(range(i - WIN + 1, i + 1), key=lambda k: IDX_C[k])
        ex_[dstr] = (IDX_C[i] / rmI[i] - 1, str(IX[pk]))
    tc = [100, 90, 95, 70, 60, 100]
    TEST.append({'what': '1년 고점 손 예시(창 3일: 70 의 고점 = 최근 3일 최고 95 → −26%)', 'got': f"{[round(v / m - 1, 3) for v, m in zip(tc, roll_max(tc, 3))]}", 'exp': '[0.0, -0.1, -0.05, -0.263, -0.368, 0.0]'})
    TEST.append({'what': '1년 고점 S2 = 1985~ 고점 S2 (창이 자료 전체 길이일 때) 신호 일치', 'got': float(switch_sig_r(IDX_C, EXI, 30, 1.0, w=10 ** 9) == switch_sig(IDX_C, EXI, 30, 1.0, True)), 'exp': 1.0})
    blocks()
    jobs = [(tag, Lb, i) for tag, Lb in POOLS3 for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BRL = pool.map(boot59r, jobs, chunksize=4)
    else:
        BRL = [boot59r(j) for j in jobs]
    BR = dict(BRL)
    print('부트스트랩', len(jobs), elapsed())

    def agg(tag, Lb, key):
        rs = [BR[(tag, Lb, i)][key] for i in range(NB)]
        v = [z[0] if isinstance(z, tuple) else z for z in rs]
        o = {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'p10': q(v, .1), 'p50': q(v, .5)}
        if isinstance(rs[0], tuple):
            o.update({'lev': sum(z[1] for z in rs) / NB, 'sh2': sum(z[2] for z in rs) / NB})
        return o

    BT = {(tag, Lb, k): agg(tag, Lb, k) for tag, Lb in POOLS3 for k in [('FR', w) for w in WS_] + CELLS_R}
    J59 = _json.load(open(BASE_DIR / 'STAGE59_dip_switch_2x.json', encoding='utf-8'))
    if not SAMPLE:
        for tag, Lb in POOLS3:
            for w in WS_:
                k = f"{tag}|{Lb}|FR|{w}"
                TEST.append({'what': f"고정 {1+w:g}배+룰 {tag} {Lb} 도달 + 원금손실 = 59단계 본 측정", 'got': BT[(tag, Lb, ('FR', w))]['succ'] + BT[(tag, Lb, ('FR', w))]['below'],
                             'exp': J59['boot'][k]['succ'] + J59['boot'][k]['below'], 'tol': 1e-12})

    def dline(tag, Lb, c):
        b = BT[(tag, Lb, c)]
        la, ext = interp([(BT[(tag, Lb, ('FR', w))]['below'], BT[(tag, Lb, ('FR', w))]['succ']) for w in WS_], b['below'])
        return b['succ'] - la, la, ext

    def nbs(c):
        s, d, r = c
        i, j = DS_.index(d), RS_.index(r)
        return [(s, DS_[k], r) for k in (i - 1, i + 1) if 0 <= k < len(DS_)] + [(s, d, RS_[k]) for k in (j - 1, j + 1) if 0 <= k < len(RS_)]

    JD = {}
    for c in CELLS_R:
        d0, la, ext = dline('main', 252, c)
        nb = {cn(n_): dline('main', 252, n_)[0] for n_ in nbs(c)}
        d5 = dline('main', 504, c)[0]
        evd = {EVX3[t][0]: dline(t, 252, c)[0] for t in EVX3}
        a, b = d0 >= 0.05 - 1e-12, all(sgn(v) == sgn(d0) for v in nb.values())
        cc, dd_ = sgn(d5) == sgn(d0), all(sgn(v) == sgn(d0) for v in evd.values())
        JD[c] = {'d': d0, 'line': la, 'ext': ext, 'nb': nb, 'd504': d5, 'ev': evd, 'a': a, 'b': b, 'c': cc, 'dd': dd_, 'pass': a and b and cc and dd_,
                 'dA': BT[('main', 252, c)]['succ'] - BT[('main', 252, ('FR', 0.0))]['succ'], 'dAb': BT[('main', 252, c)]['below'] - BT[('main', 252, ('FR', 0.0))]['below']}
    if nw > 1:
        with Pool(nw) as pool:
            HR = dict(pool.map(hist59r, CELLS_R, chunksize=1))
    else:
        HR = dict(hist59r(c) for c in CELLS_R)
    H7 = {c: {'worst': min(v), 'p50': q(v, .5)} for c, v in HR.items()}
    LED, LTOT = {}, {}
    for c in CELLS_R:
        LED[c], LTOT[c] = ledger59r(c, Q1, T2, CI_I, IX, IDX_C, EXI)
    QLDA = read_adj('QLD.csv')
    iq = bisect_left(IX, min(QLDA))
    QQA = dict(zip(DS, ADJ))
    QL, QQ = [], []
    for d in IX[iq:]:
        QL.append(QLDA.get(d, QL[-1] if QL else None))
        QQ.append(QQA.get(d, QQ[-1] if QQ else None))
    QCHK = {}
    for c in [z for z in CELLS_R if z[2] == 1.0]:
        sig = switch_sig_r(IDX_C, EXI, c[1], c[2])[iq:]
        sigA = ['Q' if EXI[iq + t] else 'C' for t in range(len(sig))]
        QCHK[c] = {nm: sim_sig(sig, 0, Qx, Tx, CI_I[iq:])[-1] / sim_sig(sigA, 0, Qx, Tx, CI_I[iq:])[-1] - 1 for nm, Qx, Tx in (('합성', Q1[iq:], T2[iq:]), ('실물', QQ, QL))}
    print('7년 · 장부', elapsed())
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['exp'], str) else abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    PASS = [c for c in CELLS_R if JD[c]['pass']]
    best = max(CELLS_R, key=lambda c: JD[c]['d'])
    VR = (f"채택 후보 — {' · '.join(cn(c) for c in PASS)}" if PASS else f"기각 — 12칸 전부 a~d 를 다 넘지 못함 (선 대비 가장 나은 칸 {cn(best)} {JD[best]['d']*100:+.1f}%p)")
    # ---------------------------------------------------------------- 보고서 절
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    ox = lambda b: 'O' if b else 'X'
    eok = lambda v: f"{v/1e8:.2f}억"
    S = ['## S2 재측정(1년 고점 기준)', '',
         f"**S2 재측정 판정: {VR}**", '', '<<WHY2>>', '',
         f"낙폭 = 그날까지 **최근 {WIN}거래일 최고 종가** 대비(^NDX · 부트스트랩은 경로 위). 되돌림 기준 P = 2배로 바꿀 때의 그 1년 고점 × r. 그 밖의 규칙 · 엔진 · 판정 기준 · 시드는 위 본 측정과 같음."
         + (' **표본 실행**' if SAMPLE else ''), '',
         '확인(지시 예): ' + ' · '.join(f"{k} → {v[1]} 고점 대비 {sp_(v[0])}" for k, v in ex_.items()) + ' (2008-11 은 그달 가장 깊은 날 2008-11-20)', '',
         '| 칸 | 실효 배율(보유일) | 2배 든 기간 | 도달 | 원금손실 | 하위 10% · 중앙 | 7년 적립 최악 · 중앙 | A 대비 도달 · 원금손실 | a 선 대비 | b 이웃 | c 504 | d 사건 빼기 2000~02 · 2008 · 2022 | 판정 | 본 측정(1985~ 고점) 선 대비 |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c in CELLS_R:
        b, j, h = BT[('main', 252, c)], JD[c], H7[c]
        old = J59['judge'][cn(c)]['d']
        S.append(f"| **{cn(c)}** | {b['lev']:.2f}배 | {pc_(b['sh2'])} | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {eok(h['worst'])} · {eok(h['p50'])} | {pp_(j['dA'])} · {pp_(j['dAb'])} | "
                 f"{pp_(j['d'])}{' (연장)' if j['ext'] else ''} {ox(j['a'])} | {ox(j['b'])} | {pp_(j['d504'])} {ox(j['c'])} | " + ' · '.join(pp_(v) for v in j['ev'].values()) + f" {ox(j['dd'])} | **{'채택 후보' if j['pass'] else '탈락'}** | {pp_(old)} |")
    S += ['', '고정 선(블록 252 · 위와 같음): ' + ' · '.join(f"{1+w:g}배 {pc_(BT[('main', 252, ('FR', w))]['succ'])} · {pc_(BT[('main', 252, ('FR', w))]['below'])}" for w in WS_), '',
          '### 발동 장부 (1985-10 ~ 합성 · 1년 고점 기준 · r = 1.0 칸)', '',
          '"1배 대비" = 바꾼 날(체결)부터 되돌린 날(체결)까지 이 전략 ÷ 1배 + 8월 룰 − 1. 되돌린 날 = 1배로 돌아온 날 또는 방어로 현금이 된 날.', '']
    for d in DS_:
        c = ('S2', d, 1.0)
        S += [f"**{cn(c)}** — 발동 {len(LED[c])}번 · 1985~ 끝 금액 1배 + 8월 룰 대비 {sp_(LTOT[c])}", '',
              '| 신호 날 → 바꾼 날 | 1년 고점(날) | 그때 낙폭 | 바꾼 뒤 추가 최대 낙폭 | 되돌린 날 | 1배 대비 |', '|---|---|---|---|---|---|']
        for rw in LED[c]:
            back = rw['back'] if rw['back'] else f"미회복 · 현재까지 {rw['yrs']:.1f}년"
            S.append(f"| {rw['sig']} → {rw['exe']}{' (재매수)' if rw['rebuy'] else ''} | {rw['peak']} | {sp_(rw['dd'])} | {sp_(rw['more'])} | {back} | **{sp_(rw['pnl'])}** |")
        S.append('')
    S += ['전 칸 요약:', '', '| 칸 | 발동 | 플러스 발동 | 1985~ 끝 금액 대비 | 2006~ 합성 · 실물 QLD |', '|---|---|---|---|---|']
    for c in CELLS_R:
        qq = QCHK.get(c)
        S.append(f"| {cn(c)} | {len(LED[c])} | {sum(1 for rw in LED[c] if rw['pnl'] > 0)} | {sp_(LTOT[c])} | " + (f"{sp_(qq['합성'])} · {sp_(qq['실물'])}" if qq else '—') + ' |')
    S += ['', '재측정 시험:', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        g_, e_ = t['got'], t['exp']
        S.append(f"| {t['what']} | {g_ if isinstance(g_, str) else f'{g_:.6g}'} | {e_ if isinstance(e_, str) else f'{e_:.6g}'} | {ox(t['ok'])} |")
    S += ['', f"실행 {elapsed()}", '']
    if SAMPLE:
        write_md(BASE_DIR / 'STAGE59b_sample.md', S)
    else:
        mdp = BASE_DIR / 'STAGE59_dip_switch_2x.md'
        txt = mdp.read_text(encoding='utf-8')
        cut = txt.find('\n## S2 재측정(1년 고점 기준)')
        if cut >= 0:
            txt = txt[:cut + 1]
        lines = txt.rstrip('\n').split('\n')
        for i, ln in enumerate(lines):
            if ln.startswith('**S2 (8월 룰): '):
                lines[i] = f"**S2 (8월 룰): 재측정(1년 고점 기준) {VR}** (본 측정 1985~ 고점 기준: {J59['verdict']['S2']})"
                break
        write_md(mdp, lines + [''] + S)
        J59['s2_roll'] = {'verdict': VR, 'boot': {f"{t}|{Lb}|{'|'.join(str(z) for z in k)}": v for (t, Lb, k), v in BT.items()}, 'judge': {cn(c): v for c, v in JD.items()},
                          'dca7': {cn(c): v for c, v in H7.items()}, 'ledger': {cn(c): {'rows': LED[c], 'total': LTOT[c]} for c in CELLS_R},
                          'qld_check': {cn(c): v for c, v in QCHK.items()}, 'examples': ex_, 'test': TEST}
        _json.dump(J59, open(BASE_DIR / 'STAGE59_dip_switch_2x.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(VR)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
