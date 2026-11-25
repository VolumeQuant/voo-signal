# -*- coding: utf-8 -*-
"""56단계 보충. 2층의 약점 확인 + 계곡 매수를 직접 재기. 측정만. 봇 · 룰 변경 없음.
1. 이미 나온 결과 꺼내기(1층 D 표 · 시대별 · T×D · 2층 D 비중표 · 학습 구간 −35% 이하 날 수)
2. 사건별 장부(^IXIC 1971~ · ^GSPC 1950~ · 규칙 하나 고정: 평소 현금 20% · −20% 절반 · −35% 나머지 · 신고가 뒤 적립금으로 다시 채움)
3. 계곡 매수 18칸(x 10/20/30% × P1/P2 × R1/R2/R3) — (가) 세후 엔진 부트스트랩(블록 252 · 504 · 사건 블록 빼기) · (나) 지수 7년 적립 굴리기
사용: py -3.11 -B s56b_valley.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s56_state_sizing import *

XS3 = [0.10, 0.20, 0.30]
PMS = ['P1', 'P2']
RS3 = ['R1', 'R2', 'R3']
CELLS3 = [(x, p, r) for r in RS3 for p in PMS for x in XS3]
CN = lambda c: f"{c[2]}·{c[1]}·{int(round(c[0]*100))}%"
LINE_W = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4]
E33 = EVB[2033]
NP = E33 + 2
PI_Q = path_inputs('QQQ')
SC40 = sched_for(1.0, BM, K0)
PRIN40 = LUMP0 + sum(contrib_amounts(1.0, range(84)))
EVX = {'x00': ('2000~02', D(2000, 1, 1), D(2003, 1, 1)), 'x08': ('2008', D(2007, 10, 1), D(2009, 4, 1)),
       'x20': ('2020', D(2020, 1, 1), D(2021, 1, 1)), 'x22': ('2022', D(2022, 1, 1), D(2023, 1, 1))}
POOLS = [('main', 252), ('main', 504)] + [(k, 252) for k in EVX]
NMON7 = 84


# ================================================================ 경로 (45 · 53단계와 같은 방식 · 같은 시드)
def ix_of(d):
    return bisect_left(DS, d)


def pool_blocks(tag, Lb):
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    if tag == 'main':
        if Lb == BLOCK:
            return blocks()['QQQ']
        rng = random.Random(SEED + 45)
        return [[rng.randrange(0, n - Lb + 1) for _ in range(nblk)] for _ in range(1000)]
    _, a, b = EVX[tag]
    ia, ib = ix_of(a), ix_of(b)
    starts = [j for j in range(0, n - Lb + 1) if (j + Lb - 1 < ia - 1 or j >= ib - 1)]
    rng = random.Random(SEED + 530 + sum(ord(ch) for ch in tag) + Lb)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


_PB = {}


def get_blocks(tag, Lb):
    if (tag, Lb) not in _PB:
        _PB[(tag, Lb)] = pool_blocks(tag, Lb)
    return _PB[(tag, Lb)]


def make_path(js, Lb):
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = PI_Q
    adj, close, hy, rt = [1.0], [c0], [h0], [RATE[0]]
    for j in js:
        for k in range(j, j + Lb):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
        rt.extend(rr[j:j + Lb])
        if len(adj) >= NP:
            break
    return adj[:NP], close[:NP], hy[:NP], rt[:NP]


def ddser(c):
    pk, out = 0.0, []
    for v in c:
        pk = max(pk, v)
        out.append(v / pk - 1)
    return out


# ================================================================ 계곡 매수 상태 (공통)
class Valley:
    """예비 현금 풀기 상태. t 에서 dd[t-1](전날 종가 낙폭)로 정해 t 종가에 체결.
    신고가(dd = 0) → 단계 0(채우기) · 닿은 표시 지움. −20% · −35% 닿으면 표시가 남음(신고가까지).
    P1: −35% 표시 + 단계 < 2 → 나머지 전부(단계 2) · −20% 표시 + 단계 0 → 절반(단계 1). P2: −35% 표시 + 단계 < 2 → 전부.
    R1 은 룰 공격일 때만 풂(방어 중 닿으면 공격 복귀 날 풂)."""
    __slots__ = ('pm', 'rr', 'stage', 'h20', 'h35')

    def __init__(self, pm, rr):
        self.pm, self.rr = pm, rr
        self.stage, self.h20, self.h35 = 0, False, False

    def step(self, d, on):
        if d >= 0:
            self.stage, self.h20, self.h35 = 0, False, False
        if d <= -0.20:
            self.h20 = True
        if d <= -0.35:
            self.h35 = True
        if self.rr == 'R1' and not on:
            return 0.0
        if self.h35 and self.stage < 2:
            self.stage = 2
            return 1.0
        if self.pm == 'P1' and self.h20 and self.stage < 1:
            self.stage = 1
            return 0.5
        return 0.0


# ================================================================ (가) 세후 엔진 (40 · 45 · 46단계 run 의 계곡판)
def run_v(P, CA, hs, dd, YR, MAY, sched, t0, t1, x, pm, rr, ev_t):
    """두 계좌(0 ISA · 1 해외) 각각: 본체 주식 Vm · 지킨 주식 Vp(R2 방어 중 산 몫, 공격 복귀 때 본체로) · 원가 B · 본체 현금 Cm · 예비 현금 Rc.
    룰(hs, 이미 하루 늦춘 값)은 본체만 사고팖. 적립금: 단계 0 이면 예비가 x × 계좌 에 닿을 때까지 예비 먼저, 나머지 본체(공격 = 주식 · 방어 = 현금).
    x = 0 · R1 이면 run(8월 룰) 과 같고, x = 0 · R3 이면 run 무지성(bh) 과 같다(시험). -> (세후, 세전 합, 주식 평가액, 예비 평균 비중)"""
    Vm, Vp, B, Cm, Rc = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    vs = Valley(pm, rr)
    r3 = rr == 'R3'
    res = None
    rsum = rn = 0.0
    for t in range(t0, t1 + 1):
        y = YR[t]
        on = 1 if r3 else hs[t]
        if t > t0:
            r1, rc = P[t] / P[t - 1], CA[t] / CA[t - 1]
            for j in (0, 1):
                Vm[j] *= r1; Vp[j] *= r1; Cm[j] *= rc; Rc[j] *= rc
            on0 = 1 if r3 else hs[t - 1]
            if on != on0:
                for j in (0, 1):
                    if on == 0:
                        if Vm[j] > 0:
                            f = Vm[j] / (Vm[j] + Vp[j])
                            pr = Vm[j] * (1 - SIDE)
                            if j == 1:
                                gains[y] = gains.get(y, 0.0) + pr - B[j] * f
                            B[j] *= 1 - f
                            Cm[j] += pr
                            Vm[j] = 0.0
                    else:
                        if Cm[j] > 0:
                            b = Cm[j] * (1 - SIDE)
                            Vm[j] += b; B[j] += b
                            Cm[j] = 0.0
                        Vm[j] += Vp[j]
                        Vp[j] = 0.0
            if x > 0:
                fr = vs.step(dd[t - 1], on)
                if fr:
                    for j in (0, 1):
                        a_ = Rc[j] * fr
                        if a_ > 0:
                            Rc[j] -= a_
                            b = a_ * (1 - SIDE)
                            B[j] += b
                            if on:
                                Vm[j] += b
                            else:
                                Vp[j] += b
        a = sched.get(t)
        if a:
            room = max(0.0, min(a, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for j, xa in ((0, room), (1, a - room)):
                if xa:
                    if x > 0 and vs.stage == 0:
                        tot = Vm[j] + Vp[j] + Cm[j] + Rc[j] + xa
                        ra_ = min(xa, max(0.0, x * tot - Rc[j]))
                        Rc[j] += ra_
                        xa -= ra_
                    if xa:
                        if on:
                            Vm[j] += xa; B[j] += xa
                        else:
                            Cm[j] += xa
        if t in MAY and t > t0:
            g = gains.pop(y - 1, None)
            if g is not None and g > DEDUCT:
                T_ = (g - DEDUCT) * TAX_RATE
                cs = Cm[1] + Rc[1]
                if cs >= T_:
                    if cs:
                        f = 1 - T_ / cs
                        Cm[1] *= f; Rc[1] *= f
                else:
                    rem = T_ - cs
                    Cm[1] = Rc[1] = 0.0
                    vv = Vm[1] + Vp[1]
                    if vv > 0:
                        f = max(0.0, 1 - rem / vv)
                        Vm[1] *= f; Vp[1] *= f; B[1] *= f
        tot = Vm[0] + Vm[1] + Vp[0] + Vp[1] + Cm[0] + Cm[1] + Rc[0] + Rc[1]
        if tot > 0:
            rsum += (Rc[0] + Rc[1]) / tot
            rn += 1
        if t == ev_t:
            gl = dict(gains)
            gl[y] = gl.get(y, 0.0) + (Vm[1] + Vp[1] - B[1])
            owed = sum(max(0.0, v - DEDUCT) * TAX_RATE for v in gl.values())
            ti = isa_tax(Vm[0] + Vp[0] + Cm[0] + Rc[0] - prin_i)
            res = (tot - owed - ti, tot, Vm[0] + Vm[1] + Vp[0] + Vp[1])
    return res + (rsum / rn if rn else 0.0,)


def boot_task(arg):
    tag, Lb, pid = arg
    js = get_blocks(tag, Lb)[pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = path_signals(close, hy)
    dd = ddser(close)
    out = {'A': run_v(c1, ci, hs, dd, YRB, MAYB, SC40, K0, E33, 0.0, 'P1', 'R1', E33),
           'BH': run_v(c1, ci, hs, dd, YRB, MAYB, SC40, K0, E33, 0.0, 'P1', 'R3', E33)}
    for c in CELLS3:
        out[c] = run_v(c1, ci, hs, dd, YRB, MAYB, SC40, K0, E33, c[0], c[1], c[2], E33)
    for w in LINE_W:
        if w < 1:
            out[('LR', w)] = (run_w(c1, ci, [w * h for h in hs], YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0],)
        out[('LN', w)] = (run_w(c1, ci, [w] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0],)
    chk = None
    if tag == 'main' and Lb == BLOCK:
        r0 = run(c1, c1, ci, hs, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]
        rb = run(c1, c1, ci, hs, YRB, MAYB, SC40, 0.0, K0, E33, gmode='bh', evals=[E33])['ev'][E33][0]
        chk = (abs(r0 - out['A'][0]), abs(rb - out['BH'][0]), abs(rb - out[('LN', 1.0)][0]))
    return (tag, Lb, pid), out, chk


# ================================================================ 세전 한 계좌 (실제 자료 7년 적립 · (나) 지수 굴리기)
def sim_p(P, CA, hs, dd, sched, t0, t1, x, pm, rr):
    """run_v 와 같은 규칙 · 세금 없음 · 계좌 하나. -> (끝 금액, 예비 현금 평균 비중(날 평균))"""
    Vm = Vp = Cm = Rc = 0.0
    vs = Valley(pm, rr)
    r3 = rr == 'R3'
    rsum = rn = 0.0
    for t in range(t0, t1 + 1):
        on = 1 if r3 else hs[t]
        if t > t0:
            r1, rc = P[t] / P[t - 1], CA[t] / CA[t - 1]
            Vm *= r1; Vp *= r1; Cm *= rc; Rc *= rc
            on0 = 1 if r3 else hs[t - 1]
            if on != on0:
                if on == 0:
                    Cm += Vm * (1 - SIDE)
                    Vm = 0.0
                else:
                    Vm += Cm * (1 - SIDE) + Vp
                    Cm = Vp = 0.0
            if x > 0:
                fr = vs.step(dd[t - 1], on)
                if fr and Rc > 0:
                    a_ = Rc * fr
                    Rc -= a_
                    if on:
                        Vm += a_ * (1 - SIDE)
                    else:
                        Vp += a_ * (1 - SIDE)
        a = sched.get(t)
        if a:
            if x > 0 and vs.stage == 0:
                tot = Vm + Vp + Cm + Rc + a
                ra_ = min(a, max(0.0, x * tot - Rc))
                Rc += ra_
                a -= ra_
            if on:
                Vm += a
            else:
                Cm += a
        tot = Vm + Vp + Cm + Rc
        if tot > 0:
            rsum += Rc / tot
            rn += 1
    return Vm + Vp + Cm + Rc, (rsum / rn if rn else 0.0)


def comp_p(P, CA, wser, sched, t0, t1):
    """같은 현금을 그냥 든 것: t 종가 목표 비중 wser[t] 를 t+1 수익에 · 날마다 비중 유지 · 비중 바뀐 만큼 한쪽 0.05%. 적립 = sched."""
    A = sched.get(t0, 0.0)
    w = wser[t0]
    for t in range(t0 + 1, t1 + 1):
        A *= 1 + w * (P[t] / P[t - 1] - 1) + (1 - w) * (CA[t] / CA[t - 1] - 1)
        w1 = wser[t]
        if w1 != w:
            A *= 1 - SIDE * abs(w1 - w)
            w = w1
        A += sched.get(t, 0.0)
    return A


_SD = {}


def idx_set(key):
    if key not in _SD:
        S = load_set(key)
        n = len(S['ds'])
        T = S['st']['T']
        on = [1] + [1 if (T[t - 1] is None or T[t - 1] == 0) else 0 for t in range(1, n)]
        mons = []
        for i, d in enumerate(S['ds']):
            if not mons or (mons[-1][0], mons[-1][1]) != (d.year, d.month):
                mons.append([d.year, d.month, i, i])
            else:
                mons[-1][3] = i
        mons = mons[:-1]                                  # 자료 끝 달(덜 찬 달) 뺌
        _SD[key] = (S, on, mons)
    return _SD[key]


def roll_task(arg):
    key, c = arg
    S, on, mons = idx_set(key)
    P, CA, dd = S['c'], S['ci'], S['dd']
    out = []
    starts = range(0, len(mons) - NMON7 + 1)
    if SAMPLE:
        starts = list(starts)[::24]
    for s in starts:
        ms = mons[s:s + NMON7]
        t0, t1 = ms[0][2], ms[-1][3]
        sc = {m[3]: 1.0 for m in ms}
        v, rho = sim_p(P, CA, on, dd, sc, t0, t1, c[0], c[1], c[2])
        if c[2] == 'R3':
            ws = [1 - rho] * len(P)
        else:
            ws = [(1 - rho) * h for h in on]
        v0 = comp_p(P, CA, ws, sc, t0, t1)
        out.append((str(S['ds'][t0]), v, v0, rho))
    return arg, out


# ================================================================ 사건별 장부
def episodes(c):
    pk, pk_i, cur, ev = c[0], 0, None, []
    for i, v in enumerate(c):
        if v >= pk:
            if cur:
                cur['end'] = i
                ev.append(cur)
                cur = None
            pk, pk_i = v, i
            continue
        d = v / pk - 1
        if cur is None and d <= -0.20:
            cur = {'peak': pk_i, 'h20': i, 'h35': None, 'trough': i, 'mdd': d, 'end': None}
        if cur:
            if d < cur['mdd']:
                cur['mdd'], cur['trough'] = d, i
            if cur['h35'] is None and d <= -0.35:
                cur['h35'] = i
    if cur:
        ev.append(cur)
    return ev


def ledger(S, f=0.20, H=756):
    """규칙 하나: 평소 예비 f(20%) · −20% 닿은 다음 날 종가 절반 · −35% 닿은 다음 날 종가 나머지. 신고가 뒤 예비가 다시 f 로 차 있다고 봄(장부 단순화).
    금액은 '그 사건의 기다림 시작(직전 사건 신고가 · 첫 사건은 자료 첫날) 계좌 = 100' 기준 %.
    기다린 비용 = 예비 각 절반이 시작부터 넣은 날(못 넣었으면 신고가 날)까지 현금이라 주식 대비 덜 번 것.
    풀어서 얻은 이득 = 넣은 돈이 그 뒤 3년(756거래일) 주식으로 번 것 − 그대로 현금이었으면 번 것."""
    c, ci, ds = S['c'], S['ci'], S['ds']
    n = len(c)
    rows, t0 = [], 0
    for e in episodes(c):
        d1 = min(n - 1, e['h20'] + 1)
        d2 = min(n - 1, e['h35'] + 1) if e['h35'] is not None else None
        te = e['end'] if e['end'] is not None else n - 1
        halves = [d1, d2 if d2 is not None else None]
        cost = gain = 0.0
        short = False
        for dk in halves:
            stop = dk if dk is not None else te
            cost += f / 2 * (ci[stop] / ci[t0] - c[stop] / c[t0])
            if dk is not None:
                h = min(n - 1, dk + H)
                short = short or dk + H > n - 1
                gain += f / 2 * ci[dk] / ci[t0] * (c[h] / c[dk] - ci[h] / ci[dk])
        rows.append({'peak': str(ds[e['peak']]), 'trough': str(ds[e['trough']]), 'end': str(ds[e['end']]) if e['end'] is not None else '회복 전',
                     'mdd': e['mdd'], 'd1': str(ds[d1]), 'dd1': c[d1] / max(c[:d1 + 1]) - 1, 'd2': str(ds[d2]) if d2 is not None else None,
                     'dd2': (c[d2] / max(c[:d2 + 1]) - 1) if d2 is not None else None, 'after': c[e['trough']] / c[d1] - 1,
                     'gain': gain, 'cost': cost, 'net': gain + cost, 'wait_from': str(ds[t0]), 'wait_to': str(ds[d1]), 'short': short,
                     'wait_up': c[d1] / c[t0] - 1, 'h20_date': ds[e['h20']]})
        t0 = te
    return rows


# ================================================================ 1번: 이미 나온 결과 꺼내기
def era_D(S):
    out = {}
    ds, n = S['ds'], len(S['ds'])
    for en, a, b_ in ERAS:
        rr_ = []
        for b in range(5):
            idx = [i for i in range(n) if a <= ds[i] <= b_ and S['st']['D'][i] == b]
            rr_.append({'days': len(idx), 252: stats([S['fwd'][252][i] for i in idx if S['fwd'][252][i] is not None]),
                        756: stats([S['fwd'][756][i] for i in idx if S['fwd'][756][i] is not None])})
        if sum(r['days'] for r in rr_):
            out[en] = rr_
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    j56 = _json.load(open(BASE_DIR / 'STAGE56_state_sizing.json', encoding='utf-8'))
    # ---------------------------------------------------------------- 1번
    SD = {k: load_set(k) for k in SETS}
    L1 = {k: layer1(S) for k, S in SD.items()}
    ERD = {k: era_D(S) for k, S in SD.items()}
    TEST.append({'what': '1층 다시 셈 = 56단계 json ((다) D −35% 이하 12개월 평균)', 'got': L1['다']['D']['rows'][4][252]['mean'], 'exp': j56['layer1']['다']['D']['rows'][4]['252']['mean'], 'tol': 1e-12})
    WT = {}
    for k, S in SD.items():
        rows = [r for r in j56['layer2'][k]['D']['rows'] if r['W'] == 0.8]
        out = []
        for r in rows:
            y0, y1 = (int(x) for x in r['train'].split('~'))
            i_lo, i_hi = bisect_left(S['ds'], D(y0, 1, 1)), bisect_right(S['ds'], D(y1, 12, 31)) - 1
            nd = [sum(1 for i in range(i_lo, i_hi + 1) if S['st']['D'][i] == b) for b in range(5)]
            out.append({'train': r['train'], 'test': r['tlab'], 'w': r['w'], 'n3': r['info']['n'], 'days': nd, 'short': r['info']['short'],
                        'm': r['info']['m'], 'v': r['info']['v']})
        WT[k] = out
    print('1번 완료', elapsed())
    # ---------------------------------------------------------------- 2번
    LED = {k: ledger(SD[k]) for k in ('가', '다')}
    print('2번 완료', elapsed())
    # ---------------------------------------------------------------- 3번 (가) 실제 자료 7년 적립(세전 · 39단계 창 · QQQ 1999~)
    DDI = ddser(IDX_C)
    DDQ = [DDI[i] for i in II]
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    WS = WINS[::20] if SAMPLE else WINS
    H7 = {}
    for key in [('A',), ('BH',)] + CELLS3:
        if key == ('A',):
            x, pm, r_ = 0.0, 'P1', 'R1'
        elif key == ('BH',):
            x, pm, r_ = 0.0, 'P1', 'R3'
        else:
            x, pm, r_ = key
        ends = [sim_p(C1H, CIH, HS_H, DDQ, dict(w['sch']), w['i0'], w['e'], x, pm, r_)[0] for w in WS]
        H7[key] = {'worst': min(ends), 'p50': q(ends, .5), 'ends': ends}
    TEST.append({'what': '7년 적립: 계곡 엔진 x=0·R1 = 8월 룰 simulate+win_end 창마다 최대 차(원)', 'got': max(abs(a - win_end(eqA, w)) for a, w in zip(H7[('A',)]['ends'], WS)), 'exp': 0.0, 'tol': 1.0})
    if not SAMPLE:
        TEST.append({'what': '7년 적립 최악 A = 0층 100%(억)', 'got': H7[('A',)]['worst'] / 1e8, 'exp': j56['layer0']['1.0']['dca_worst'] / 1e8, 'tol': 0.005})
    print('3번 7년 적립 완료', elapsed())
    # ---------------------------------------------------------------- 3번 (나) 지수 7년 적립 굴리기
    rargs = [(k, c) for k in ('가', '다') for c in CELLS3] + [(k, (0.0, 'P1', 'R1')) for k in ('가', '다')]
    if nw > 1:
        with Pool(nw) as pool:
            RR = dict(pool.map(roll_task, rargs, chunksize=1))
    else:
        RR = dict(roll_task(a) for a in rargs)
    for k in ('가', '다'):
        TEST.append({'what': f"({k}) 굴리기: x=0·R1 계곡 엔진 = 같은 현금(0%) 고정 최대 비율 차", 'got': max(abs(v / v0 - 1) for _, v, v0, _ in RR[(k, (0.0, 'P1', 'R1'))]), 'exp': 0.0, 'tol': 1e-9})
    print('3번 굴리기 완료', elapsed())
    ROLL = {}
    for k in ('가', '다'):
        for c in CELLS3:
            rs_ = RR[(k, c)]
            er = {}
            for en, a, b_ in [('1950~70', D(1950, 1, 1), D(1970, 12, 31))] + ERAS:
                xs = [v / v0 - 1 for d, v, v0, _ in rs_ if a <= D.fromisoformat(d) <= b_]
                if xs:
                    er[en] = {'n': len(xs), 'mean': sum(xs) / len(xs), 'win': sum(1 for z in xs if z > 0) / len(xs)}
            allx = [v / v0 - 1 for _, v, v0, _ in rs_]
            n4 = sum(1 for en, _, _ in ERAS if en in er and er[en]['mean'] > 0)
            ROLL[(k, c)] = {'era': er, 'mean': sum(allx) / len(allx), 'n': len(allx), 'rho': sum(r[3] for r in rs_) / len(rs_), 'n_era_win': n4,
                            'n_era': sum(1 for en, _, _ in ERAS if en in er)}
    # ---------------------------------------------------------------- 3번 (가) 부트스트랩
    blocks()
    args = [(tag, Lb, i) for tag, Lb in POOLS for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BRL = pool.map(boot_task, args, chunksize=4)
    else:
        BRL = [boot_task(a) for a in args]
    print('부트스트랩', len(args), elapsed())
    BR = {}
    CHK = []
    for kk, out, chk in BRL:
        BR[kk] = out
        if chk:
            CHK.append(chk)
    TEST.append({'what': '부트스트랩: 계곡 엔진 x=0·R1 = run(8월 룰) 경로별 최대 차(원)', 'got': max(c_[0] for c_ in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': '부트스트랩: 계곡 엔진 x=0·R3 = run 무지성(bh) 경로별 최대 차(원)', 'got': max(c_[1] for c_ in CHK), 'exp': 0.0, 'tol': 1.0})
    TEST.append({'what': '부트스트랩: run_w 고정 100%(룰 없음) = run 무지성 최대 차(원)', 'got': max(c_[2] for c_ in CHK), 'exp': 0.0, 'tol': 1.0})

    def agg(tag, Lb, key):
        v = [BR[(tag, Lb, i)][key][0] for i in range(NB)]
        return {'succ': sum(1 for x_ in v if x_ >= NEED35) / NB, 'below': sum(1 for x_ in v if x_ < PRIN40) / NB, 'p50': q(v, .5)}

    BT = {}
    for tag, Lb in POOLS:
        keys = ['A', 'BH'] + CELLS3 + [('LR', w) for w in LINE_W if w < 1] + [('LN', w) for w in LINE_W]
        for key in keys:
            BT[(tag, Lb, key)] = agg(tag, Lb, key)
    if not SAMPLE:
        TEST.append({'what': '부트스트랩 A 도달 = 56단계 0층 F100', 'got': BT[('main', 252, 'A')]['succ'], 'exp': j56['layer0']['1.0']['succ'], 'tol': 1e-12})
        TEST.append({'what': '부트스트랩 A 원금손실 = 56단계 0층 F100', 'got': BT[('main', 252, 'A')]['below'], 'exp': j56['layer0']['1.0']['below'], 'tol': 1e-12})
        TEST.append({'what': '부트스트랩 룰 고정 현금 80% 선 도달 = 56단계 0층 F80', 'got': BT[('main', 252, ('LR', 0.8))]['succ'], 'exp': j56['layer0']['0.8']['succ'], 'tol': 1e-12})
    SH = {}
    for c in CELLS3 + ['BH']:
        sA = sum(BR[('main', 252, i)]['A'][2] for i in range(NB))
        s_ = sum(BR[('main', 252, i)][c][2] for i in range(NB))
        tr_ = [BR[('main', 252, i)][c][1] / BR[('main', 252, i)]['A'][1] for i in range(NB)]
        SH[c] = {'shares': s_ / sA * 100, 'tot50': q(tr_, .5) * 100, 'rho': sum(BR[('main', 252, i)][c][3] for i in range(NB)) / NB}

    def line_at(tag, Lb, kind, below):
        pts = [((BT[(tag, Lb, 'A')] if kind == 'LR' else BT[(tag, Lb, ('LN', 1.0))]) if w == 1 else BT[(tag, Lb, (kind, w))]) for w in LINE_W]
        for p0, p1 in zip(pts, pts[1:]):
            lo, hi = sorted((p0['below'], p1['below']))
            if lo - 1e-12 <= below <= hi + 1e-12:
                if hi - lo < 1e-12:
                    return max(p0['succ'], p1['succ'])
                t_ = (below - p0['below']) / (p1['below'] - p0['below'])
                return p0['succ'] + t_ * (p1['succ'] - p0['succ'])
        return None

    # ---------------------------------------------------------------- 판정
    JUD = {}
    for c in CELLS3:
        kind = 'LN' if c[2] == 'R3' else 'LR'
        m = BT[('main', 252, c)]
        A_ = BT[('main', 252, 'A')]
        dA = m['succ'] - A_['succ']
        dB = m['below'] - A_['below']
        wr = H7[c]['worst'] / H7[('A',)]['worst']
        aA = dA >= 0.05 - 1e-12 and dB <= 0.02 + 1e-12 and wr >= 0.90 - 1e-12
        la = line_at('main', 252, kind, m['below'])
        dL = None if la is None else m['succ'] - la
        aL = dL is not None and dL >= 0.05 - 1e-12
        br = 'A' if (aA or not aL) else 'L'

        def metric(tag, Lb, cc=c):
            mm = BT[(tag, Lb, cc)]
            if br == 'A':
                return mm['succ'] - BT[(tag, Lb, 'A')]['succ']
            la_ = line_at(tag, Lb, kind, mm['below'])
            return None if la_ is None else mm['succ'] - la_

        m0 = metric('main', 252)
        sg = lambda v: None if v is None else (v > 0) - (v < 0)
        bk = {k: ROLL[(k, c)]['n_era_win'] for k in ('가', '다')}
        b_ok = all(v >= 3 for v in bk.values())
        nb_ = [(x2, c[1], c[2]) for x2 in XS3 if abs(x2 - c[0]) > 1e-9 and abs(x2 - c[0]) < 0.11] + [(c[0], 'P2' if c[1] == 'P1' else 'P1', c[2])]
        nbv = {CN(n_): metric('main', 252, n_) for n_ in nb_}
        c_ok = m0 is not None and all(sg(v) == sg(m0) and v is not None for v in nbv.values())
        d5 = metric('main', 504)
        d_ok = m0 is not None and d5 is not None and sg(d5) == sg(m0)
        ev_ = {EVX[t][0]: metric(t, 252) for t in EVX}
        e_ok = m0 is not None and all(v is not None and sg(v) == sg(m0) for v in ev_.values())
        a_ok = aA or aL
        JUD[c] = {'dA': dA, 'dB': dB, 'wr': wr, 'aA': aA, 'la': la, 'dL': dL, 'aL': aL, 'a': a_ok, 'br': br, 'm0': m0, 'b': bk, 'b_ok': b_ok,
                  'nb': nbv, 'c_ok': c_ok, 'd5': d5, 'd_ok': d_ok, 'ev': ev_, 'e_ok': e_ok, 'pass': a_ok and b_ok and c_ok and d_ok and e_ok}
    PASS = [CN(c) for c in CELLS3 if JUD[c]['pass']]
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    if PASS:
        VERD = f"채택 후보 있음 — {' · '.join(PASS)} · 멈추고 보고(봇에는 넣지 않음)"
    else:
        VERD = '계곡의 뒤 수익은 실제로 높지만(1층), 기다리는 비용이 더 커서 전략으로는 못 이김 — 종결'
    # ---------------------------------------------------------------- 보고서 (보충 절)
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    ox = lambda b: 'O' if b else 'X'
    L = ['## 보충. 2층의 약점 확인 + 계곡 매수를 직접 재기', '', f"**보충 판정: {VERD}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 부트스트랩 {NB}경로 × 풀 {len(POOLS)}개 · **측정만 · 봇 · 룰 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '### 보충 1. 이미 나온 결과 (새 계산 없음 · 같은 자료로 다시 표만)', '']
    for k, S in SD.items():
        r1 = L1[k]['D']
        L += [f"**({k}) {S['name']} {S['ds'][0]} ~ {S['ds'][-1]} · 낙폭(D) 구간**", '',
              '| 구간 | 날 수 | 12개월 뒤 평균 | 손실 확률 | 최악 | 36개월 뒤 평균 | 손실 확률 | 최악 |', '|---|---|---|---|---|---|---|---|']
        for b, lab in enumerate(LAB['D']):
            rw = r1['rows'][b]
            s1, s3 = rw[252], rw[756]
            L.append(f"| {lab} | {rw['days']:,} | {sp_(s1 and s1['mean'])} | {pc_(s1 and s1['loss'])} | {sp_(s1 and s1['worst'])} | {sp_(s3 and s3['mean'])} | {pc_(s3 and s3['loss'])} | {sp_(s3 and s3['worst'])} |")
        t1, t3 = r1['tot'][252], r1['tot'][756]
        L.append(f"| **전체** | {r1['tot']['days']:,} | {sp_(t1['mean'])} | {pc_(t1['loss'])} | {sp_(t1['worst'])} | {sp_(t3['mean'])} | {pc_(t3['loss'])} | {sp_(t3['worst'])} |")
        L += ['', '시대별 (칸 = 날 수 · 12개월 뒤 평균 · 손실 확률 · 최악 / 36개월 뒤 평균):', '', '| 구간 | ' + ' | '.join(ERD[k]) + ' |', '|---|' + '---|' * len(ERD[k])]
        for b, lab in enumerate(LAB['D']):
            cells_ = []
            for en, rr_ in ERD[k].items():
                z = rr_[b]
                if not z['days']:
                    cells_.append('0일')
                    continue
                s1, s3 = z[252], z[756]
                cells_.append(f"{z['days']:,}일 · {sp_(s1 and s1['mean'])} · {pc_(s1 and s1['loss'])} · {sp_(s1 and s1['worst'])} / {sp_(s3 and s3['mean'])}")
            L.append(f"| {lab} | " + ' | '.join(cells_) + ' |')
        L.append('')
    L += ['**T×D (8월 룰 상태 × 낙폭) · 12개월 뒤 평균 (날 수)** — T = 200일선 15/15(HY 없음)', '', '| 자료 | 상태 | ' + ' | '.join(LAB['D']) + ' |', '|---|---|' + '---|' * 5]
    for k, S in SD.items():
        for ti, tn in enumerate(LAB['T']):
            rws = L1[k]['TD']['rows'][ti * 5:(ti + 1) * 5]
            L.append(f"| ({k}) {S['name']} | {tn} | " + ' | '.join('—' if not rw[252] else f"{sp_(rw[252]['mean'])} ({rw['days']:,})" for rw in rws) + ' |')
    L += ['', '**2층이 실제로 만든 비중표 — 변수 D · W 80%** (칸 = 다음 시험 구간에 쓴 비중 · 괄호 = 학습 구간 그 칸 날 수)', '']
    WSUM = {}
    for k, S in SD.items():
        L += [f"({k}) {S['name']}", '', '| 학습 → 시험 | ' + ' | '.join(LAB['D']) + ' | −35% 이하 칸 순위(1 = 가장 낮음) |', '|---|' + '---|' * 6]
        low = high = deep_lt = deep_gt = zero35 = few35 = 0
        for r in WT[k]:
            w = r['w']
            rank35 = sorted(w).index(w[4]) + 1
            tie = sum(1 for z in w if abs(z - w[4]) < 1e-9)
            if abs(w[4] - min(w)) < 1e-9:
                low += 1
            if abs(w[4] - max(w)) < 1e-9:
                high += 1
            deep, shallow = (w[3] + w[4]) / 2, (w[0] + w[1]) / 2
            deep_lt += deep < shallow - 1e-9
            deep_gt += deep > shallow + 1e-9
            zero35 += r['days'][4] == 0
            few35 += r['n3'][4] < 2
            L.append(f"| {r['train']} → {r['test']} | " + ' | '.join(f"{w[b]*100:.0f}% ({r['days'][b]:,})" for b in range(5)) + f" | {rank35}" + (f" (같은 값 {tie}칸)" if tie > 1 else '') + ' |')
        nn = len(WT[k])
        WSUM[k] = {'n': nn, 'low': low, 'high': high, 'deep_lt': deep_lt, 'deep_gt': deep_gt, 'zero35': zero35, 'few35': few35}
        L += ['', f"→ {nn}구간 중 −35% 이하 칸 비중이 가장 낮음(같은 값 포함) {low} · 가장 높음 {high} · 깊은 두 칸(−20~−35 · −35 이하) 평균이 얕은 두 칸(0~−5 · −5~−10)보다 낮음 {deep_lt} · 높음 {deep_gt}.",
              f"→ 학습 구간에 −35% 이하 날이 0일인 구간 {zero35}개 · 2일 미만(3개월 뒤가 학습 안에 있는 날 기준)이라 계산 못 한 구간 {few35}개 — 그때는 그 칸 비중 = W(80%) 그대로(56단계 make_weights: 학습에 없던 칸 = W).", '']
    L += ['### 보충 2. 사건별 장부 — 규칙 하나 고정: 평소 현금 20% · −20% 에 예비 절반 · −35% 에 나머지 · 신고가 뒤 다시 채움', '',
          '금액은 모두 "그 사건의 기다림 시작(직전 사건이 신고가로 끝난 날 · 첫 사건은 자료 첫날) 계좌 = 100" 기준 %. 이득은 넣은 날부터 3년(756거래일) 뒤 기준.', '']
    LEDS = {}
    for k in ('가', '다'):
        rows = LED[k]
        L += [f"**({k}) {SD[k]['name']}**", '', '| 고점 → 바닥 (신고가 회복) | 최대 낙폭 | 예비 넣은 날 · 그때 낙폭 | 넣은 뒤 추가 하락 | 풀어서 얻은 이득 | 기다린 비용 (기다린 기간 · 그동안 지수) | 순손익 |', '|---|---|---|---|---|---|---|']
        for r in rows:
            put = f"−20%: {r['d1']} ({sp_(r['dd1'])})" + (f" · −35%: {r['d2']} ({sp_(r['dd2'])})" if r['d2'] else ' · −35% 안 닿음')
            L.append(f"| {r['peak']} → {r['trough']} ({r['end']}) | {sp_(r['mdd'])} | {put} | {sp_(r['after'])} | {sp_(r['gain'])}{' (3년 안 됨)' if r['short'] else ''} | {sp_(r['cost'])} ({r['wait_from'][:7]} ~ {r['wait_to'][:7]} · 지수 {sp_(r['wait_up'])}) | **{sp_(r['net'])}** |")
        hd_ = [r['h20_date'] for r in rows]
        gap = [(b - a).days / 365.25 for a, b in zip(hd_, hd_[1:])]
        LEDS[k] = {'n': len(rows), 'gain': sum(r['gain'] for r in rows), 'cost': sum(r['cost'] for r in rows), 'net': sum(r['net'] for r in rows),
                   'pos': sum(1 for r in rows if r['net'] > 0), 'gap': sum(gap) / len(gap) if gap else None}
        s_ = LEDS[k]
        L += [f"| **합계 {s_['n']}건** | | | | **{sp_(s_['gain'])}** | **{sp_(s_['cost'])}** | **{sp_(s_['net'])}** |", '',
              f"→ 순손익 플러스 {s_['pos']} / {s_['n']}건 · −20% 사건 평균 간격 {s_['gap']:.1f}년 (−20% 닿은 날 사이).", '']
    L += ['- 사건 = 고점에서 −20% 이상 떨어진 뒤 다시 그 고점을 넘을 때까지 한 번. 그 안에서 더 떨어진 것(예: ^IXIC 2000 사건 안의 2008)은 같은 사건 — 규칙대로면 예비는 신고가 전까지 다시 차지 않음.',
          '- 장부는 단순화(신고가 날 예비가 바로 20% 로 다시 참). 적립금으로 천천히 채우는 실제 모양은 보충 3번에서.', '']
    L += ['### 보충 3. 계곡 매수를 그대로 재기 (18칸 · 고정 규칙)', '',
          '(가) 1999~ 세후 엔진 (9.58억 · 1,000경로 · 블록 252 · 같은 시드). 7년 적립 = 실제 QQQ 1999~ 39단계 창(세전). 주식 수 = 2033 말 보유 주식 수 합 ÷ A 의 합 × 100 · 괄호 = 현금 포함 환산(경로별 세전 합 ÷ A, 중앙).', '',
          '| 칸 | 예비 평균 비중 | 도달 | 원금손실 | 7년 적립 최악 · 중앙 | 주식 수 (A=100) | A 대비 도달 · 원금손실 · 적립 최악 | 같은 원금손실의 고정 현금 선 대비 도달 |', '|---|---|---|---|---|---|---|---|']
    A0_ = BT[('main', 252, 'A')]
    L.append(f"| A (8월 룰 전액) | 0% | **{pc_(A0_['succ'])}** | {pc_(A0_['below'])} | {H7[('A',)]['worst']/1e8:.2f}억 · {H7[('A',)]['p50']/1e8:.2f}억 | 100 | — | — |")
    b0_ = BT[('main', 252, 'BH')]
    L.append(f"| 그냥 보유(룰 없음) | 0% | {pc_(b0_['succ'])} | {pc_(b0_['below'])} | {H7[('BH',)]['worst']/1e8:.2f}억 · {H7[('BH',)]['p50']/1e8:.2f}억 | {SH['BH']['shares']:.0f} ({SH['BH']['tot50']:.0f}) | — | — |")
    for c in CELLS3:
        m = BT[('main', 252, c)]
        j_ = JUD[c]
        L.append(f"| {CN(c)} | {pc_(SH[c]['rho'])} | **{pc_(m['succ'])}** | {pc_(m['below'])} | {H7[c]['worst']/1e8:.2f}억 · {H7[c]['p50']/1e8:.2f}억 | {SH[c]['shares']:.0f} ({SH[c]['tot50']:.0f}) | {pp_(j_['dA'])} · {pp_(j_['dB'])} · {j_['wr']*100:.0f}% | {pp_(j_['dL'])}{'' if j_['la'] is not None else ' (선 밖)'} |")
    L += ['', '고정 현금 선 (A 와 같은 경로 · 공격 때 주식 비중 고정 · R3 은 룰 없이 고정):', '', '| 현금 | 룰 + 고정 현금 도달 · 원금손실 | 룰 없이 고정 현금 도달 · 원금손실 |', '|---|---|---|']
    for w in LINE_W:
        a_ = A0_ if w == 1 else BT[('main', 252, ('LR', w))]
        b_ = BT[('main', 252, ('LN', w))]
        L.append(f"| {int(round((1-w)*100))}% | {pc_(a_['succ'])} · {pc_(a_['below'])} | {pc_(b_['succ'])} · {pc_(b_['below'])} |")
    L += ['', '(나) 지수 7년 적립 굴리기(세전 · 모든 시작 월 · 매달 말 1씩 84번) — "같은 평균 현금 비중을 그냥 든 것" 대비 최종금액 평균 % (그 시대 시작 창 수 · 이긴 창 비율)', '',
          '| 칸 | 자료 | 예비 평균 비중 | 전체 | 1950~70 (참고) | ' + ' | '.join(en for en, _, _ in ERAS) + ' | 4개 시대 중 나음 |', '|---|---|---|---|---|' + '---|' * 4 + '---|']
    for c in CELLS3:
        for k in ('가', '다'):
            r_ = ROLL[(k, c)]
            ce = lambda en: '—' if en not in r_['era'] else f"{sp_(r_['era'][en]['mean'])} ({r_['era'][en]['n']} · {r_['era'][en]['win']*100:.0f}%)"
            L.append(f"| {CN(c)} | ({k}) {SD[k]['name']} | {pc_(r_['rho'])} | {sp_(r_['mean'])} | {ce('1950~70')} | " + ' | '.join(ce(en) for en, _, _ in ERAS) + f" | {r_['n_era_win']}/{r_['n_era']} |")
    L += ['', '#### 사전 등록 판정 (18칸 · 모두 만족해야 채택 후보)', '',
          '| 칸 | a. A 대비 또는 고정 현금 선 대비 | b. (나) 시대 3/4 이상 (가 · 다) | c. 이웃 칸 같은 부호 | d. 블록 504 같은 부호 | e. 사건 블록 빼기 같은 부호 | 판정 |', '|---|---|---|---|---|---|---|']
    for c in CELLS3:
        j_ = JUD[c]
        a_s = f"{ox(j_['a'])} (A 대비 {pp_(j_['dA'])} · 선 대비 {pp_(j_['dL'])})"
        b_s = f"{ox(j_['b_ok'])} ({j_['b']['가']}/4 · {j_['b']['다']}/4)"
        c_s = f"{ox(j_['c_ok'])} (" + ' · '.join(f"{k_} {pp_(v)}" for k_, v in j_['nb'].items()) + ')'
        d_s = f"{ox(j_['d_ok'])} ({pp_(j_['d5'])})"
        e_s = f"{ox(j_['e_ok'])} (" + ' · '.join(f"{k_} {pp_(v)}" for k_, v in j_['ev'].items()) + ')'
        L.append(f"| {CN(c)} | {a_s} | {b_s} | {c_s} | {d_s} | {e_s} | **{'채택 후보' if j_['pass'] else '탈락'}** |")
    L += ['', 'c · d · e 의 "부호" = a 에서 쓴 차이(A 대비 도달 차, A 기준을 못 넘고 선 기준만 넘으면 선 대비 도달 차)의 부호. 사건 블록 빼기 = 그 기간과 겹치는 블록을 풀에서 빼고 1,000경로 다시(53단계와 같은 방식 · 2020 은 새로 추가).', '',
          '#### 보충에서 제가 정한 것', '',
          '1. **예비 다시 채우기**: 신고가(그날 지수 = 그때까지 최고) 뒤 매달 적립금을 예비에 먼저 넣어 예비가 계좌의 x 가 될 때까지 · 주식은 팔지 않음. 평소(아직 못 채움 포함)에도 같음 — 오르는 장에서 예비 비중이 x 아래로 내려가도 주식을 팔아 맞추지 않음(0층 고정 현금 선은 맞춤).',
          '2. **닿음 판정**: 전날 종가 낙폭(그때까지 최고 대비)이 −20% · −35% 이하면 그날 종가에 체결. 닿은 표시는 신고가까지 남음 — R1 에서 방어 중 닿으면 공격으로 돌아온 날 풂(그때 낙폭이 회복됐어도). 절반 = 그때 예비 현금의 절반.',
          '3. **R2 지킨 몫**: 방어 중 산 예비 주식은 공격 복귀 날 본체로 합쳐지고 그 뒤 룰을 따름. 공격 중 산 예비 주식은 바로 본체(다음 룰 매도 때 같이 팖). R1 · R3 도 산 몫은 본체.',
          '4. **세후 엔진**: 계좌마다 원가 하나(평균) · 해외 계좌 매도 이익 22% · 세금은 해외 본체 현금 → 예비 현금 → 주식 순으로 냄. 예비 풀 때 한쪽 0.05%.',
          '5. **(가) 낙폭** = 부트스트랩 경로 지수(경로 시작부터 최고) · 실제 7년 적립 = ^NDX(1985~ 최고). **(나)** = 지수 가격만 · 현금 DTB3(1954 전 TB3MS) · 룰 = 200일선 15/15(HY 없음) · 하루 늦춤. "같은 현금" = 그 창에서 계곡 칸의 예비 현금 평균 비중(날 평균)을 공격 때(R3 은 늘) 고정 · 날마다 유지.',
          '6. **(나) 시대** = 시작 월 기준 1층과 같은 4개(2013~ 은 2019 시작까지). 그 시대 평균 % 차가 0 보다 크면 "나음". ^GSPC 1950~70 은 표에만.',
          '7. **고정 현금 선 대비** = 같은 경로의 고정 현금 0~60%(10%p 간격) 점을 원금손실 확률 순으로 이어 그 칸 원금손실 자리의 도달을 직선으로 읽음. 선 범위 밖이면 "선 밖"(그 기준 미충족).',
          '8. **사건 블록 빼기 기간**: 2000~02 = 2000-01 ~ 2002-12 · 2008 = 2007-10 ~ 2009-03 · 2022 = 2022 한 해(53단계 그대로) · 2020 = 2020 한 해(새로).',
          '9. **주식 수(A=100)**: 2033 말 보유 주식 평가액 ÷ 그날 가격의 1,000경로 합을 A 의 합으로 나눔(A 가 현금인 경로는 0주). 괄호는 현금까지 그날 가격으로 바꾼 수(경로별 비율 중앙).', '',
          '#### 보충 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L += ['', f"실행 {elapsed()}", '']
    if SAMPLE:
        write_md(BASE_DIR / 'STAGE56b_sample.md', L)
    else:
        mdp = BASE_DIR / 'STAGE56_state_sizing.md'
        txt = mdp.read_text(encoding='utf-8')
        cut = txt.find('\n## 보충. ')
        if cut >= 0:
            txt = txt[:cut + 1]
        lines = txt.rstrip('\n').split('\n')
        for i, ln in enumerate(lines):
            if ln.startswith('**판정: '):
                base = '상태에 따라 비중을 바꿔서 얻을 것이 없음 — 1층 같은 순서 변수: D · T · 2층 통과: 없음'
                lines[i] = (f"**판정: 상태에 따라 비중을 바꿔서 얻을 것이 없음 — 분할·비중 조절 계열 종결** (본 측정: 1층 같은 순서 변수 D · T · 2층 통과 없음 · 보충: {VERD})"
                            if not PASS else f"**판정: 보충 측정 중 — {VERD}** (본 측정 결과: {base})")
                break
        write_md(mdp, lines + [''] + L)
        jp = BASE_DIR / 'STAGE56_state_sizing.json'
        J = _json.load(open(jp, encoding='utf-8'))
        J['supplement'] = {
            'verdict': VERD, 'pass': PASS,
            'weights_D_W80': WT, 'weights_summary': WSUM, 'ledger': {k: [{kk: vv for kk, vv in r.items() if kk != 'h20_date'} for r in LED[k]] for k in LED}, 'ledger_sum': LEDS,
            'boot': {f"{t}|{Lb}|{key if isinstance(key, str) else ','.join(str(z) for z in key)}": v for (t, Lb, key), v in BT.items()},
            'dca7': {(k[0] if len(k) == 1 else CN(k)): {'worst': v['worst'], 'p50': v['p50']} for k, v in H7.items()},
            'shares': {(c if isinstance(c, str) else CN(c)): v for c, v in SH.items()},
            'roll': {f"{k}|{CN(c)}": v for (k, c), v in ROLL.items()},
            'judge': {CN(c): v for c, v in JUD.items()}, 'test': TEST}
        _json.dump(J, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(VERD)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
