# -*- coding: utf-8 -*-
"""73단계 [6] 적립금 투입 조절 — 환희 때 덜 넣고 절망 때 더 넣기(들고 있는 주식 매매와 별개 축). 연구만 · 실제 룰 변경 없음.
분위기 지표(그 날까지 알 수 있던 값의 과거 분위): 나스닥100 200일선 괴리 · 고점 대비 낙폭 · VIX · VXN · HY · FINRA 신용융자 전년 대비 · 합성(평균). AAII 는 못 받음(403).
S0 매달 같은 금액 · S1 환희(상위 q) 달 50% 만 사고 50% 대기 · 절망(하위 q) 달 기본 + 대기 전부 · S2 = S1 + 대기 최대 N개월(6 · 12 · 24). q = 10 · 20 · 30%.
방어와 부딪힐 때(R1 위): C1 방어 중이면 대기(지금 방식) · C2 방어 중이라도 절망이면 매수.
사용: py -3.11 -B s73c_dca_mood.py [--sample] [--workers N]"""
import sys
import csv
import random
import zipfile
import re
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right, insort
from multiprocessing import Pool
import s73_partial_derisk as M73
from s73b_shoulder_knee import (get_js, path_js, path_days, decide, ED, base_arrays, shiftf, I03, BLOCK as _B, WIN08, WIN22)
from s72_framework_check import *

S_ = ['S1', 'S2_6', 'S2_12', 'S2_24']
QG = [0.1, 0.2, 0.3]
IND = ['gap', 'dd', 'vix', 'vxn', 'hy', 'margin', 'combo']
INAME = {'gap': '200일선 괴리', 'dd': '고점 대비 낙폭', 'vix': 'VIX', 'vxn': 'VXN', 'hy': 'HY 금리차', 'margin': '신용융자 전년비', 'combo': '합성(평균)'}
YW = (E33 - K0) / 252

# ================================================================ 엔진: 대기 현금 줄
_S = M73._SRC
_P = [('log=None, CAB=None, ACC=None):', 'log=None, CAB=None, ACC=None, MOOD=None, MM=None):'),
      ('    hl = hsb[2 + lp]\n', '    WQ = [[], []]\n    WAIT = [0.0, 0.0]\n    if MM is not None:\n        MM[\'_wq\'] = WQ\n        MM[\'_wait\'] = WAIT\n    hl = hsb[2 + lp]\n'),
      ('            R[0] *= rc\n', '            R[0] *= (CAB[1][t] / CAB[1][t - 1]) if (CAB and CAB[1]) else rc\n'),
      ('                if not amt:\n                    continue\n                if lumpres and t == t0:',
       '                if not amt and not (MOOD is not None and R[acc] > 0):\n                    continue\n                if lumpres and t == t0:'),
      ('                if x:\n                    r_ = amt * x\n                    R[acc] += r_ / fx\n                    amt -= r_\n',
       '                if x:\n                    r_ = amt * x\n                    R[acc] += r_ / fx\n                    amt -= r_\n'
       '                md = None\n'
       '                if MOOD is not None:\n'
       '                    md = MOOD[t]\n'
       '                    if WQ[acc] and MM.get(\'N\'):\n'
       '                        tq = sum(z[1] for z in WQ[acc])\n'
       '                        old = [z for z in WQ[acc] if t - z[0] >= MM[\'N\']]\n'
       '                        if old and tq > 0:\n'
       '                            rel = R[acc] * sum(z[1] for z in old) / tq\n'
       '                            R[acc] -= rel\n'
       '                            amt += rel * fx\n'
       '                            for z in old:\n'
       '                                WAIT[0] += (t - z[0]) * z[1]\n'
       '                                WAIT[1] += z[1]\n'
       '                            WQ[acc] = [z for z in WQ[acc] if t - z[0] < MM[\'N\']]\n'
       '                    if md == \'D\' and R[acc] > 0:\n'
       '                        for z in WQ[acc]:\n'
       '                            WAIT[0] += (t - z[0]) * z[1]\n'
       '                            WAIT[1] += z[1]\n'
       '                        amt += R[acc] * fx\n'
       '                        R[acc] = 0.0\n'
       '                        WQ[acc] = []\n'
       '                    elif md == \'E\' and amt > 0:\n'
       '                        r_ = amt * 0.5\n'
       '                        R[acc] += r_ / fx\n'
       '                        WQ[acc].append([t, r_ / fx])\n'
       '                        amt -= r_\n'
       '                if not amt:\n'
       '                    continue\n'),
      ('                        f_ = hsb[bb][t]\n', '                        f_ = hsb[bb][t]\n                        if md == \'D\' and MM.get(\'C2\') and f_ < 1:\n                            f_ = 1.0\n')]
for a, b in _P:
    assert _S.count(a) == 1, a[:60]
    _S = _S.replace(a, b)
_NS = dict(vars(ED._S57))
exec(compile(_S, 's73c_eng', 'exec'), _NS)
eng_m = _NS['eng']


def run_m(P, ci, f2, kr, hs, mood=None, mm=None):
    kc = ED.krw_cash(kr, f2)
    mm = dict(mm or {})
    x = eng_m(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, track=True,
              CAB=[kc, kc, None, None], ACC=ED.acc_resolve(ED.ACC_DEFAULT, YRB, K0), MOOD=mood, MM=mm)
    wq, wa = mm.get('_wq', [[], []]), mm.get('_wait', [0.0, 0.0])
    num = wa[0] + sum((E33 - z[0]) * z[1] for q_ in wq for z in q_)
    den = wa[1] + sum(z[1] for q_ in wq for z in q_)
    return x['at'], x['mdd'], x['pre'], (num / den / 21) if den > 0 else 0.0, den


# ================================================================ 분위기 지표(실제 날짜 · 그날까지의 과거 분위)
def rd(path, col=1):
    rows = [r for r in csv.reader(open(path, encoding='utf-8'))][1:]
    return [(dt.date.fromisoformat(r[0]), float(r[col])) for r in rows if r[col] not in ('', '.')]


def exp_pct(vals, minn=252):
    """그날 값이 그날까지 값들 중 몇 분위인지(0 ~ 1) — 미래 자료 없음."""
    srt, out = [], []
    for v in vals:
        insort(srt, v)
        out.append(None if len(srt) < minn else (bisect_right(srt, v) - 0.5) / len(srt))
    return out


def ffmap(dates, vals, target):
    out, j, last = [], 0, None
    for d in target:
        while j < len(dates) and dates[j] <= d:
            last = vals[j]
            j += 1
        out.append(last)
    return out


def finra():
    z = zipfile.ZipFile(DATA / 's73' / 'finra_margin.xlsx')
    strs = [re.sub(r'<[^>]+>', '', x) for x in re.findall(r'<si>.*?</si>', z.read('xl/sharedStrings.xml').decode('utf-8'), re.S)]
    out = {}
    for r in re.findall(r'<row[^>]*>(.*?)</row>', z.read('xl/worksheets/sheet1.xml').decode('utf-8'), re.S):
        cs = {}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', r, re.S):
            col, at, inner = m.groups()
            v = re.search(r'<v>(.*?)</v>', inner or '')
            v = v.group(1) if v else ''
            if 't="s"' in at and v:
                v = strs[int(v)]
            cs[col] = v
        if re.match(r'^\d{4}-\d{2}$', cs.get('A', '')) and cs.get('B'):
            out[cs['A']] = float(cs['B'])
    return out


def build_mood():
    """→ {지표: 환희 점수(0 ~ 1, 높을수록 환희) 목록(DS 날짜)}"""
    nd = rd(DATA / '_NDX.csv')
    d85, c85 = [d for d, _ in nd], [c for _, c in nd]
    ma = rolling_mean(c85, 200)
    gap = [(c / m - 1) if m else None for c, m in zip(c85, ma)]
    pk, mx = [], 0.0
    for c in c85:
        mx = max(mx, c)
        pk.append(c / mx - 1)
    src = {}
    g = [(d, v) for d, v in zip(d85, gap) if v is not None]
    src['gap'] = ([d for d, _ in g], exp_pct([v for _, v in g]), False)
    src['dd'] = (d85, exp_pct(pk), False)
    for k, f in (('vix', '_VIX.csv'), ('vxn', '_VXN.csv')):
        s = rd(DATA / 's73' / f)
        src[k] = ([d for d, _ in s], exp_pct([v for _, v in s]), True)
    hy = rd(DATA / 'hy_merged.csv')
    hd_ = [d + dt.timedelta(days=1) for d, _ in hy]                 # 다음 날 알게 됨
    src['hy'] = (hd_, exp_pct([v for _, v in hy]), True)
    fm = finra()
    ks = sorted(fm)
    yo = [(k, fm[k] / fm[f"{int(k[:4]) - 1}-{k[5:]}"] - 1) for k in ks if f"{int(k[:4]) - 1}-{k[5:]}" in fm]
    av = []
    for k, v in yo:                                                  # 그달 자료 = 다다음 달 1일부터 씀(약 1개월 지연)
        y_, m_ = int(k[:4]), int(k[5:])
        m2 = m_ + 2
        av.append((dt.date(y_ + (m2 - 1) // 12, (m2 - 1) % 12 + 1, 1), v))
    src['margin'] = ([d for d, _ in av], exp_pct([v for _, v in av], minn=24), False)
    ep = {}
    for k, (ds_, pc, inv) in src.items():
        m_ = ffmap(ds_, pc, DS)
        ep[k] = [None if v is None else (1 - v if inv else v) for v in m_]
    ep['combo'] = [(sum(x for x in xs if x is not None) / sum(1 for x in xs if x is not None)) if any(x is not None for x in xs) else None
                   for xs in zip(*(ep[k] for k in IND[:-1]))]
    return ep


EP = build_mood()


def mood_of(ind, q):
    return ['E' if (v is not None and v >= 1 - q - 1e-12) else ('D' if (v is not None and v <= q + 1e-12) else 'N') for v in EP[ind]]


MOODS = {(i, q): mood_of(i, q) for i in IND for q in QG}


# ================================================================ 칸
def cells_all():
    c = [('R0', 'S0')] + [('R0', s, i, q) for i in IND for q in QG for s in S_]
    c += [('R1', 'S0')] + [('R1', s, i, 0.2, cc) for i in IND for s in ('S1', 'S2_12') for cc in ('C1', 'C2')]
    return c


def mm_of(c):
    if c[1] == 'S0':
        return None, None
    n_ = {'S1': None, 'S2_6': 6 * 21, 'S2_12': 12 * 21, 'S2_24': 24 * 21}[c[1]]
    return (c[2], c[3]), {'N': n_, 'C2': len(c) > 4 and c[4] == 'C2'}


G = {}


def init_worker(g):
    G.update(g)


def eval_path(P, ci, f2, kr, close, hy, ix, cells, wf_mood=None):
    A = base_arrays(close, hy)
    hs1 = shiftf(decide(A, ('R1',))[0])
    hs0 = [1.0] * len(hs1)
    out = {}
    for c in cells:
        hs = hs0 if c[0] == 'R0' else hs1
        key, mm = mm_of(c)
        mo = None
        if key is not None:
            src = wf_mood if key[0] == 'WF' else MOODS[key]
            mo = ['N'] + [src[ix[t - 1]] for t in range(1, len(hs))]
        out[c] = run_m(P, ci, f2, kr, hs, mo, mm)
    return out


def task(arg):
    e, pid = arg
    js = get_js(e, pid)
    P, ci, f2, kr, close, hy = path_js(js)
    return (e, pid), eval_path(P, ci, f2, kr, close, hy, path_idx(js, BLOCK), G['CELLS'], G.get('WFM'))


def task_rs(arg):
    e, i, s = arg
    ks = list(range(s, s + NP - 1))
    P, ci, f2, kr, close, hy = path_days(ks)
    return (e, i), eval_path(P, ci, f2, kr, close, hy, [s] + [k + 1 for k in ks], G['CELLS'])


def runjobs(nw, fn, jobs, g):
    if nw > 1:
        with Pool(nw, initializer=init_worker, initargs=(g,)) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    init_worker(g)
    return dict(fn(j) for j in jobs)


def agg(BR, e, keys, c, base):
    rs = [BR[(e, i)] for i in keys]
    z = [x[c] for x in rs]
    sh = [x[c][2] / x[base][2] for x in rs]
    return {'succ': sum(1 for v in z if v[0] >= NEED35) / len(z), 'below': sum(1 for v in z if v[0] < PRIN) / len(z), 'med': q([v[0] for v in z], .5),
            'mdd50': q([v[1] for v in z], .5), 'mddw': min(v[1] for v in z), 'sh50': q(sh, .5), 'win': sum(1 for s in sh if s > 1 + 1e-9) / len(sh),
            'wait': q([v[3] for v in z], .5), 'waitm': sum(v[3] for v in z) / len(z)}


# ================================================================ 워크포워드(실제 날짜 · 적립만 · 2배 · 세전)
def real_dca(mood, Nd):
    """1999-04 ~: 매달 첫 거래일 1 씩 2배 합성 매수(S 규칙 · 대기 현금 이자 CASH_D) → 날마다 평가액 / 같은 방식 S0 평가액."""
    sh = cash = 0.0
    sh0 = 0.0
    wq = []
    out = [None] * N
    for t in range(N):
        cash *= 1 + CASH_D[t]
        if t == 0 or DS[t].month != DS[t - 1].month:
            amt = 1.0
            sh0 += 1.0 / C2R[t]
            md = mood[t - 1] if t > 0 else 'N'
            if Nd and wq:
                tq = sum(z[1] for z in wq)
                old = [z for z in wq if t - z[0] >= Nd]
                if old:
                    rel = cash * sum(z[1] for z in old) / tq
                    cash -= rel
                    amt += rel
                    wq = [z for z in wq if t - z[0] < Nd]
            if md == 'D' and cash > 0:
                amt += cash
                cash = 0.0
                wq = []
            elif md == 'E':
                cash += 0.5
                wq.append([t, 0.5])
                amt -= 0.5
            sh += amt / C2R[t]
        out[t] = (sh * C2R[t] + cash) / (sh0 * C2R[t])
    return out


def wf(stype):
    Nd = {'S1': None, 'S2_6': 126, 'S2_12': 252, 'S2_24': 504}[stype]
    sc = {(i, q_): real_dca(MOODS[(i, q_)], Nd) for i in IND for q_ in QG}
    o = ['N'] * N
    pick = {}
    for y in range(2010, 2026):
        iT = bisect_right(DS, D(y, 12, 31)) - 1
        best = max(sc, key=lambda k: sc[k][iT])
        pick[y + 1] = best
        i0, i1 = bisect_left(DS, D(y + 1, 1, 1)), bisect_right(DS, D(y + 1, 12, 31)) - 1
        o[i0:i1 + 1] = MOODS[best][i0:i1 + 1]
    return o, pick


def cname(c):
    if c[1] == 'S0':
        return f"{c[0]} + S0 매달 같은 금액"
    s = {'S1': 'S1', 'S2_6': 'S2 6개월', 'S2_12': 'S2 12개월', 'S2_24': 'S2 24개월'}[c[1]]
    nm = 'WF 다시 고름' if c[2] == 'WF' else INAME[c[2]]
    return f"{c[0]} + {s} · {nm} {int(c[3]*100) if c[3] else ''}%" + (f" · {c[4]}" if len(c) > 4 else '')


def neighbors(c, cells):
    if c[1] == 'S0' or c[0] != 'R0':
        return []
    out = []
    i = QG.index(c[3])
    out += [(c[0], c[1], c[2], QG[j]) for j in (i - 1, i + 1) if 0 <= j < len(QG)]
    if c[1].startswith('S2'):
        order = ['S2_6', 'S2_12', 'S2_24']
        k = order.index(c[1])
        out += [(c[0], order[j], c[2], c[3]) for j in (k - 1, k + 1) if 0 <= j < 3]
    return [x for x in out if x in cells]


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    CELLS = cells_all()
    B0, B1 = ('R0', 'S0'), ('R1', 'S0')
    print('칸', len(CELLS), elapsed())
    cover = {k: next((DS[i] for i, v in enumerate(EP[k]) if v is not None), None) for k in IND}
    # 시험
    js0 = get_js('E1', 0)
    P, ci, f2, kr, close, hy = path_js(js0)
    a_ = M73.run_f(P, ci, f2, kr, [1.0] * NP)
    b_ = run_m(P, ci, f2, kr, [1.0] * NP)
    A0 = base_arrays(close, hy)
    h1 = shiftf(decide(A0, ('R1',))[0])
    a1 = M73.run_f(P, ci, f2, kr, h1)
    b1_ = run_m(P, ci, f2, kr, h1)
    TEST = [{'what': '대기 줄 엔진(분위기 없음) = 73 엔진(R0 · E1 경로 0) 세후 끝값 차', 'got': abs(a_[0] - b_[0]) / a_[0], 'exp': 0.0, 'tol': 1e-9},
            {'what': '대기 줄 엔진(분위기 없음) = 73 엔진(R1 · E1 경로 0) 세후 끝값 차 (ISA 예비 현금 이자를 원화로 바꾼 것 외 같음 · 예비 현금 안 씀)', 'got': abs(a1[0] - b1_[0]) / a1[0], 'exp': 0.0, 'tol': 1e-9},
            {'what': '손 예시 분위: 값 1 2 3 4 · 넷째 날(4) 분위 = 0.875 (최소 1개)', 'got': exp_pct([1, 2, 3, 4], minn=1)[3], 'exp': 0.875, 'tol': 1e-12}]
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', [t['ok'] for t in TEST])
    EXP = ['E1', 'E0', 'X08', 'X22']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)], {'CELLS': CELLS})
    print('부트스트랩', elapsed())
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BRS = runjobs(nw, task_rs, rsj, {'CELLS': CELLS})
    BR.update(BRS)
    AGR = {}
    for e in EXP + ['RS1', 'RS0']:
        keys = range(NRS) if e.startswith('RS') else range(NB)
        for c in CELLS:
            AGR[(e, c)] = agg(BR, e, keys, c, B0 if c[0] == 'R0' else B1)
    print('무작위 시작', elapsed())
    # 워크포워드: E1 에서 가장 나은 S 방식으로(지표 · 분위를 해마다 다시 고름)
    best_s = max(S_, key=lambda s: max(AGR[('E1', c)]['sh50'] for c in CELLS if c[0] == 'R0' and c[1] == s))
    WFM, PICK = wf(best_s)
    CW = [B0, ('R0', best_s, 'WF', None)]
    BW = runjobs(nw, task, [('W', i) for i in range(NB)], {'CELLS': CW, 'WFM': WFM})
    AGW = {c: agg(BW, 'W', range(NB), c, B0) for c in CW}
    print('워크포워드', elapsed())

    # ---------------------------------------------------------------- 판정(S0 대비)
    def ok(c, e='E1'):
        a, b = AGR[(e, c)], AGR[(e, B0 if c[0] == 'R0' else B1)]
        return a['sh50'] > 1 + 1e-12 and a['succ'] >= b['succ'] - 0.01 - 1e-12
    J = {}
    wf_ok = AGW[CW[1]]['sh50'] > 1 + 1e-12 and AGW[CW[1]]['succ'] >= AGW[B0]['succ'] - 0.01 - 1e-12
    for c in CELLS:
        if c[1] == 'S0' or c[0] != 'R0':
            continue
        nb_ = neighbors(c, CELLS)
        J[c] = {'a': AGR[('E1', c)]['sh50'] > 1 + 1e-12, 'b': AGR[('E1', c)]['succ'] >= AGR[('E1', B0)]['succ'] - 0.01 - 1e-12,
                'nb': bool(nb_) and all(ok(x) for x in nb_), 'x08': ok(c, 'X08'), 'x22': ok(c, 'X22'), 'wf': wf_ok and c[1] == best_s,
                'rs': AGR[('RS1', c)]['win'] >= 0.5 - 1e-12}
        J[c]['pass'] = all(J[c].values())
    PASS = sorted([c for c in J if J[c]['pass']], key=lambda c: -AGR[('E1', c)]['sh50'])
    pc = lambda v: f"{v*100:.1f}"
    eok = lambda v: f"{v/1e8:.2f}억"
    line3 = ('분위기 조절 투입이 꾸준한 적립보다 주수를 더 모음 — ' + cname(PASS[0])) if PASS else '분위기 조절 투입이 꾸준한 적립보다 주수를 더 못 모음(채택 후보 없음)'
    top = sorted([c for c in J], key=lambda c: -AGR[('E1', c)]['sh50'])[:10]
    L_ = ['# 73단계 [6] 적립금 투입 조절 (환희 때 덜 · 절망 때 더)', '', f"3) **{line3}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 × 블록 252 · 엔진 = eng_d(부부 ISA · 연 한도 · 이월 그대로) + 계좌 안 대기 현금(ISA 원화 · 일반 달러 이자) · N = {NEED35/1e8:.2f}억 · 판정 판 E1 · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '자료: ' + ' · '.join(f"{INAME[k]} {cover[k]} ~" for k in IND[:-1]) + ' · **AAII 강세−약세: 못 받음(aaii.com 403) → 뺌**. FINRA 신용융자 = 월간 · 그달 자료는 다다음 달 1일부터 씀 · 2010 전후 집계 기관 바뀜(전년비라 영향 작음).', '',
          '① 주수 = 2033 말 세전 평가액 ÷ 같은 경로 같은 룰 S0 평가액(같은 총 납입액 · 대기 현금 포함) 중앙값 · 승률 = S0 보다 많이 모은 경로 비율. 대기 개월 = 대기로 들어간 돈이 기다린 평균 개월(중앙값).', '',
          '판정(사용자 사전 기준): ① > 1(S0 보다 많음) · 도달 S0 −1%p 이내 · 이웃(분위 10 · 20 · 30 한 칸 옆 · S2 보관 기간 한 칸 옆) 모두 ①② · 2008 뺀 판 · 2022 뺀 판 ①② · 워크포워드 ①② · 실제 날짜 시작 150회 S0 대비 승률 50% 이상.', '',
          '## 비교표 (E1 · 괄호 E0) — 지금 룰과 별개 축(R0 = 방어 없이 계속 보유 위에서)', '',
          '| 줄 | **① 주수 ÷ S0** (E0) | S0 대비 승률 | **도달** (E0) | 원금손실 | 세후 중앙 | 낙폭 중앙 · 최악 | 대기 개월 | 판정 |', '|---|---|---|---|---|---|---|---|---|']

    def row(c):
        a, z = AGR[('E1', c)], AGR[('E0', c)]
        j = J.get(c)
        jd = '' if j is None else ('**통과**' if j['pass'] else '× ' + ' '.join({'a': '①', 'b': '②', 'nb': '이웃', 'x08': '−2008', 'x22': '−2022', 'wf': 'WF', 'rs': '150회'}[k] for k in j if k != 'pass' and not j[k]))
        return f"| {cname(c)} | **{a['sh50']:.3f}** ({z['sh50']:.3f}) | {a['win']*100:.0f}% | **{pc(a['succ'])}** ({pc(z['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% · {a['mddw']*100:.0f}% | {a['wait']:.1f} | {jd} |"
    L_.append(row(B0))
    L_.append('| *E1 ① 상위 10* | | | | | | | | |')
    for c in top:
        L_.append(row(c))
    L_ += ['', '### 지표 × 방식 — E1 ① 주수 ÷ S0 (분위 20%)', '', '| 지표 | ' + ' | '.join(S_) + ' |', '|---|' + '---|' * len(S_)]
    for i in IND:
        L_.append(f"| {INAME[i]} | " + ' | '.join(f"{AGR[('E1', ('R0', s, i, 0.2))]['sh50']:.3f}" for s in S_) + ' |')
    L_ += ['', '### 이웃 분위 — E1 ① (S2 12개월)', '', '| 지표 | 10% | 20% | 30% |', '|---|---|---|---|']
    for i in IND:
        L_.append(f"| {INAME[i]} | " + ' | '.join(f"{AGR[('E1', ('R0', 'S2_12', i, q_))]['sh50']:.3f}" for q_ in QG) + ' |')
    L_ += ['', '## 지금 룰(R1)과 조합 (C1 방어 중 대기 · C2 방어 중이라도 절망이면 매수 · 분위 20%)', '',
           '| 줄 | ① 주수 ÷ R1+S0 (E0) | R1+S0 대비 승률 | 도달 (E0) | 원금손실 | 세후 중앙 | 낙폭 중앙 | 대기 개월 |', '|---|---|---|---|---|---|---|---|']
    for c in [B1] + sorted([c for c in CELLS if c[0] == 'R1' and c[1] != 'S0'], key=lambda c: -AGR[('E1', c)]['sh50'])[:8]:
        a, z = AGR[('E1', c)], AGR[('E0', c)]
        L_.append(f"| {cname(c)} | {a['sh50']:.3f} ({z['sh50']:.3f}) | {a['win']*100:.0f}% | {pc(a['succ'])} ({pc(z['succ'])}) | {pc(a['below'])} | {eok(a['med'])} | {a['mdd50']*100:.0f}% | {a['wait']:.1f} |")
    a0r = AGR[('E1', B0)]
    L_ += ['', f"참고: R1 + S0 대 R0 + S0(E1) — 도달 {pc(AGR[('E1', B1)]['succ'])}% 대 {pc(a0r['succ'])}% · 원금손실 {pc(AGR[('E1', B1)]['below'])}% 대 {pc(a0r['below'])}%", '',
           '## 착시 검사 (E1 ① 상위 10)', '', '| 줄 | 2008 뺀 판 ① · 도달(S0) | 2022 뺀 판 ① · 도달(S0) | 시작 150회 S0 대비 승률 E1 · E0 | 이웃 |', '|---|---|---|---|---|']
    for c in top:
        x8, x2 = AGR[('X08', c)], AGR[('X22', c)]
        L_.append(f"| {cname(c)} | {x8['sh50']:.3f} · {pc(x8['succ'])} ({pc(AGR[('X08', B0)]['succ'])}) | {x2['sh50']:.3f} · {pc(x2['succ'])} ({pc(AGR[('X22', B0)]['succ'])}) | {AGR[('RS1', c)]['win']*100:.0f}% · {AGR[('RS0', c)]['win']*100:.0f}% | {'O' if J[c]['nb'] else 'X'} |")
    w1 = AGW[CW[1]]
    L_ += ['', f"### 워크포워드 ({best_s} · 해마다 말에 1999-04 ~ 그해 말 실제 날짜 적립(2배 · 세전 · 대기 현금 이자)이 가장 많이 모은 지표 · 분위를 골라 다음 1년 적용 · 2011 ~ 블록 부트스트랩)", '',
           f"① {w1['sh50']:.3f} · 도달 {pc(w1['succ'])}% (S0 {pc(AGW[B0]['succ'])}%) · 원금손실 {pc(w1['below'])}% → {'유지' if wf_ok else '안 됨'}", '']
    prev, xs = None, []
    for y, k in PICK.items():
        if k != prev:
            xs.append(f"{y} {INAME[k[0]]} {int(k[1]*100)}%")
            prev = k
    L_ += ['- 고른 칸: ' + ' → '.join(xs), '',
           '## 제가 정한 것', '',
           '1. 분위 = 그 지표의 그날까지 모든 값 중 위치(최소 1년치 · 신용융자는 24개월치 · 모자라면 보통 달). 환희 점수 = 괴리 · 낙폭(0 에 가까울수록) · 신용융자 전년비는 높을수록, VIX · VXN · HY 는 낮을수록 환희. 합성 = 그날 있는 지표 점수 평균.',
           '2. 달 판정 = 적립 날 전날 종가 기준(HY 는 하루 늦게 앎). 부트스트랩 경로 날의 분위기 = 그 날이 온 실제 날짜의 분위기(블록 이음새에서도 그 실제 날 뒤 수익과 짝이 맞음).',
           '3. 대기 현금은 그 계좌 안(ISA 원화 이자 · 일반 달러 이자). ISA 연 한도는 입금 날 그대로 씀(대기는 ISA 안 현금). 절망 달에는 그 계좌 대기 전부 매수, S2 는 N개월(21 거래일 × N) 넘은 몫을 그 달에 매수.',
           '4. 방어(R1) 중: C1 = 산 돈도 방어 현금으로 대기(재매수 날 같이 삼 · 지금 방식) · C2 = 절망 달이면 그 달 돈 + 대기금을 방어 중에도 2배 상품으로 삼(룰이 다시 사라고 할 때까지 들고 있음).',
           f"5. 워크포워드 = E1 에서 가장 나은 S 방식({best_s}) 하나로 지표 · 분위만 해마다 다시 고름. 잣대 = 실제 날짜 매달 1 적립(2배 합성 · 세전).",
           '6. 이웃 = 분위 10 · 20 · 30 중 한 칸 옆 + S2 는 보관 6 · 12 · 24 한 칸 옆. 시작 150회 = [3] 과 같은 실제 날짜 시작점.', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {round(t['got'], 9)} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_dca.md' if SAMPLE else 'STAGE73_dca_mood.md'), L_)
    if not SAMPLE:
        _json.dump({'line3': line3, 'agg': {f"{e}|{cname(c)}": v for (e, c), v in AGR.items()}, 'judge': {cname(c): v for c, v in J.items()}, 'wf': {cname(c): v for c, v in AGW.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE73_dca_mood.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(line3)
    print('끝', elapsed())
