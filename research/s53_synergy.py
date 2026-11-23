# -*- coding: utf-8 -*-
"""53단계. 실패한 재료들의 결합 — 서로 다른 구멍을 메우는 조합 찾기. 측정만.
재료 9개(작용하는 때마다 가장 아깝게 떨어진 것 + 52단계 주효과 스위치)를 한 엔진에 얹어 A(8월 룰) 대비로 다시 재고, 짝 궁합 · 쌓기(최대 3개) · 가짜 비교(무작위 · 시간 나누기 · 한 사건 빼기 · 이웃 값)를 함.
세후 = 46단계 엔진을 상태 'Q' 1배 · 'L' 2배 · 'T' 3배 · 'C' 현금으로 늘린 run4(두 계좌 · ISA 는 3배 대신 QQQ). 1,000경로 · 같은 시드.
사용: py -3.11 -B s53_synergy.py [--sample] [--workers N]"""
import sys
import math
import random
import itertools
import json as _json
from multiprocessing import Pool
from s52_combo import *
from s52_combo import bisect_left, bisect_right, _csv
from s43_fast_reentry import prep, prep_hy, runs
from s44_depth_sell import ds_state
from s45_lock_vol import vol20, vol_dec, wt_from, sec_series, lock_k, NS, BME_
import s49_grid as G49
from s25_lib import month_ends

# ================================================================ 재료
CAND = {
    'SMA5': dict(name='5일 평균가 vs 200일선 (24-7)', when='매도 시점', p={'n': 5}),
    'D8': dict(name='깊이 매도 D8×B0 (44)', when='매도 시점', p={'x': 8}),
    'V2': dict(name='공포에 일찍 되사기 x=5 (49-B V2)', when='재매수 시점', p={'x': 5}),
    'M3': dict(name='200일선 위 5일 되사기 M3-h1 (43)', when='재매수 시점', p={'k': 5}),
    'IEF': dict(name='쉬는 동안 IEF 추세 50% (46 ②)', when='쉬는 동안 자산', p={'w': 0.5}),
    'VOL2': dict(name='잔잔할 때만 2배 p=75 (45)', when='보유 중 배율', p={'p': 75}),
    'TQ': dict(name='TQQQ 갈아타기 ④공격만 d=40 · r=1.0 (52)', when='보유 중 배율', p={'d': 40, 'r': 1.0}),
    'TQV': dict(name='TQQQ 갈아타기 ④공격만 + ③VIX≥40 d=40 · r=1.0 (52)', when='보유 중 배율', p={'d': 40, 'r': 1.0, 'v': 40}),
    'LOCK': dict(name='잠그기 k=1.10 (45)', when='막판 처리', p={'k': 1.10}),
}
CN = list(CAND)
NEIGH = {'SMA5': ('n', [3, 5, 10]), 'D8': ('x', [6, 8, 10]), 'V2': ('x', [5, 10]), 'M3': ('k', [3, 5, 10]), 'IEF': ('w', [0.25, 0.5, 0.75]),
         'VOL2': ('p', [50, 75, 90]), 'TQ': ('d', [30, 40, 50]), 'TQV': ('v', [30, 40, 50]), 'LOCK': ('k', [1.0, 1.10, 1.20])}
EPIS = [('2000~02', D(2000, 1, 1), D(2002, 12, 31)), ('2008', D(2007, 10, 1), D(2009, 3, 31)), ('2020', D(2020, 2, 1), D(2020, 6, 30)), ('2022', D(2022, 1, 1), D(2022, 12, 31))]


def cfg_of(names, over=None):
    over = over or {}
    return tuple(sorted((n, tuple(sorted({**CAND[n]['p'], **over.get(n, {})}.items()))) for n in names))


def cname(cfg):
    return ' + '.join(n + ('' if dict(p) == CAND[n]['p'] else '(' + ','.join(f"{k}={v:g}" for k, v in p) + ')') for n, p in cfg) or 'A'


# ================================================================ 자료 묶음 → 상태
def sma(x, n):
    out, s = [None] * len(x), 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def rebuy_layer(base, Dd, use_v2, use_m3, xa, k3):
    """base(t 종가 신호 1/0) 위에 되사기: 방어로 현금일 때 V2(공포탐욕 ≤ xa) · M3(200일선 위 k3 일 연속 · HY 상태 꺼짐) → 매수.
    되산 보유: 8월 룰이 공격으로 돌아오면 보통 보유, 아니면 체결일부터 다시 센 200일선 아래 15일 · (V2) HY 원조건 5일 · (M3) HY 상태 켜짐이면 매도."""
    n = len(base)
    out = list(base)
    m, sx, kind = 'B', -10 ** 9, None
    brun, arun, rrun, hst, fg = Dd['pp']['brun'], Dd['pp']['arun'], Dd['rrun'], Dd['hst'], Dd['fg']
    for t in range(1, n):
        if m == 'B':
            out[t] = base[t]
            if base[t] == 0 and out[t - 1] == 0:
                if use_v2 and fg[t] is not None and fg[t] <= xa:
                    m, sx, kind, out[t] = 'E', t + 1, 'v2', 1
                elif use_m3 and arun[t] >= k3 and not hst[t]:
                    m, sx, kind, out[t] = 'E', t + 1, 'm3', 1
        else:
            if base[t]:
                m, out[t] = 'B', 1
            else:
                k = t - sx + 1
                sell = min(brun[t], k) >= 15 or (min(rrun[t], k) >= 5 if kind == 'v2' else hst[t])
                if sell:
                    m, out[t] = 'B', 0
                else:
                    out[t] = 1
    return out


def signals(Dd, cfg):
    """-> 위치 상태(t 종가 뒤 보유) 해외 · ISA, 현금 일수익."""
    C = dict(cfg)
    n = Dd['n']
    price = sma(Dd['close'], C['SMA5'][0][1]) if 'SMA5' in C else None
    if 'SMA5' in C:
        mst = ma_states_arr(Dd['close'], 200, CUR7['S'], CUR7['B'], price=[p if p is not None else c for p, c in zip(price, Dd['close'])])
    else:
        mst = Dd['mst']
    if 'D8' in C:
        I = {'c': Dd['close'], 'L': Dd['L200'], 'brun': Dd['pp']['brun'], 'arun': Dd['pp']['arun'], 'gcx': Dd['pp']['gcx'], 'mst': mst, 'hst': Dd['hst']}
        h0 = 0 if (mst[0] or Dd['hst'][0]) else 1
        base = [int(v) for v in ds_state(I, 'D', dict(C['D8'])['x'], 'B0', 0, h0)]
    else:
        base = [0 if (m or h) else 1 for m, h in zip(mst, Dd['hst'])]
    if 'V2' in C or 'M3' in C:
        xa = Dd['mapx'](dict(C['V2'])['x']) if 'V2' in C else None
        base = rebuy_layer(base, Dd, 'V2' in C, 'M3' in C, xa, dict(C['M3'])['k'] if 'M3' in C else 5)
    if 'TQ' in C or 'TQV' in C:
        p = dict(C['TQV']) if 'TQV' in C else dict(C['TQ'])
        if 'TQ' in C and 'TQV' in C:
            p = {**dict(C['TQ']), 'v': dict(C['TQV'])['v']}
        c = {'d': p['d'], 'r': p['r'], 'v': p.get('v'), 'att': True}
        sig = c52_state(Dd['T'], Dd['fg'], Dd['vix'], base, Dd['s0'], Dd['j0'], c, None, None)
        sig = [sig[Dd['s0']] if s is None else s for s in sig]
    else:
        sig = ['Q' if b else 'C' for b in base]
    st = [sig[0]] + sig[:-1]
    if 'VOL2' in C:
        dec = vol_dec(Dd['vol'], base, Dd['bme'], dict(C['VOL2'])['p'])
        wt = wt_from(dec, Dd['bme'], n)
        st = ['L' if (s == 'Q' and wt[t]) else s for t, s in enumerate(st)]
    sti = ['Q' if s == 'T' else s for s in st]
    cash = Dd['cash']
    if 'IEF' in C:
        w = dict(C['IEF'])['w']
        cash = [c_ + (w * (Dd['ief'][t] - c_) if (t > 0 and Dd['ieff'][t - 1] and Dd['ief'][t] is not None) else 0.0) for t, c_ in enumerate(cash)]
    return st, sti, cash, base


# ================================================================ 세후 계산기 (네 상태)
def run4(PX, CA, sti, sto, YR, MAY, sched, t0, t1, evals=(), l24=None):
    sts = (sti, sto)
    V, B, Cc = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    peak = pp_ = pf = 0.0
    mdd = m24 = dnow = 0.0
    l24_ = l24 if l24 is not None else 10 ** 9
    ev = {}
    evs = set(evals)
    for t in range(t0, t1 + 1):
        if t > t0:
            rc = CA[t] / CA[t - 1]
            for a in (0, 1):
                h0, h1 = sts[a][t - 1], sts[a][t]
                if h0 == 'C':
                    Cc[a] *= rc
                else:
                    V[a] *= PX[h0][t] / PX[h0][t - 1]
                if h1 != h0:
                    if h0 != 'C':
                        if V[a]:
                            pr = V[a] * (1 - SIDE)
                            if a == 1:
                                y = YR[t]
                                gains[y] = gains.get(y, 0.0) + pr - B[a]
                            Cc[a] += pr
                        V[a] = B[a] = 0.0
                    if h1 != 'C' and Cc[a]:
                        V[a] = B[a] = Cc[a] * (1 - SIDE)
                        Cc[a] = 0.0
        x = sched.get(t)
        if x:
            y = YR[t]
            room = max(0.0, min(x, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for a, amt in ((0, room), (1, x - room)):
                if amt:
                    if sts[a][t] != 'C':
                        V[a] += amt
                        B[a] += amt
                    else:
                        Cc[a] += amt
            pf += x
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T_ = (g - DEDUCT) * TAX_RATE
                pf -= T_
                if Cc[1] >= T_:
                    if Cc[1]:
                        Cc[1] *= 1 - T_ / Cc[1]
                else:
                    rem = T_ - Cc[1]
                    Cc[1] = 0.0
                    if V[1] > 0:
                        f = max(0.0, 1 - rem / V[1])
                        V[1] *= f
                        B[1] *= f
        tot = V[0] + V[1] + Cc[0] + Cc[1]
        ref_ = peak + (pf - pp_)
        if tot >= ref_:
            peak, pp_, dnow = tot, pf, 0.0
        else:
            dnow = tot / ref_ - 1
            mdd = min(mdd, dnow)
            if t >= l24_:
                m24 = min(m24, dnow)
        if t in evs:
            gl = dict(gains)
            y = YR[t]
            gl[y] = gl.get(y, 0.0) + (V[1] - B[1])
            owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
            ev[t] = (tot - owed - isa_tax(V[0] + Cc[0] - prin_i),)
    return ev[t1][0], mdd, m24, dnow, ev


MENDS = BM[:84]


def eval_cfg(Dd, cfg):
    st, sti, cash, base = signals(Dd, cfg)
    ci = cumidx(cash)
    PX = {'Q': Dd['Q'], 'L': Dd['L2'], 'T': Dd['T']}
    C = dict(cfg)
    if 'LOCK' in C:
        r0 = run4(PX, ci, sti, st, YRB, MAYB, SC40, K0, E33, evals=list(MENDS[:83]) + [E33], l24=L24B_)
        evd = {m: (v[0], 0.0) for m, v in r0[4].items()}
        sec = sec_series(evd, MENDS[:83], Dd['rt'], SC40, E33)
        kk = lock_k(sec, NS['main'][0] * dict(C['LOCK'])['k'], 82)
        if kk is None:
            r = r0
        else:
            tl = MENDS[kk]
            st = st[:tl + 1] + ['C'] * (len(st) - tl - 1)
            sti = sti[:tl + 1] + ['C'] * (len(sti) - tl - 1)
            r = run4(PX, ci, sti, st, YRB, MAYB, SC40, K0, E33, evals=[E33], l24=L24B_)
    else:
        r = run4(PX, ci, sti, st, YRB, MAYB, SC40, K0, E33, evals=[E33], l24=L24B_)
    return (r[0], r[3], st[E33] in ('T', 'L'))


# ---------------------------------------------------------------- 경로 · 풀
def attach(arr, js, Lb):
    out = [arr[0]]
    for j in js:
        out.extend(arr[j + 1:j + Lb + 1])
        if len(out) >= NP:
            break
    return out[:NP]


_ief = {}
with open(DATA / 'IEF.csv', encoding='utf-8') as f:
    for r in _csv.DictReader(f):
        _ief[D.fromisoformat(r['date'])] = float(r['adj'])
_IEFQ = [_ief.get(d) for d in DS]
_iefs = [None] * len(DS)
_k0 = next(i for i, v in enumerate(_IEFQ) if v is not None)
_sm = sma([v if v is not None else 0.0 for v in _IEFQ[_k0:]], 200)
for i, v in enumerate(_sm):
    _iefs[_k0 + i] = v
IEF_RET_DS = [None] + [(_IEFQ[k] / _IEFQ[k - 1] - 1) if (_IEFQ[k] is not None and _IEFQ[k - 1] is not None) else None for k in range(1, len(DS))]
IEF_ON_DS = [bool(_IEFQ[k] is not None and _iefs[k] is not None and _IEFQ[k] >= _iefs[k]) for k in range(len(DS))]


def pool_blocks(tag, Lb, allow=None, nb=1000):
    if tag == 'main':
        return blocks_L(Lb)
    n = len(PI_Q[0])
    starts = [j for j in range(0, n - Lb + 1) if allow(j, j + Lb)]
    rng = random.Random(SEED + 530 + sum(ord(ch) for ch in tag) + Lb)
    nblk = (NP + Lb - 1) // Lb + 1
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(nb)]


_DSI = {d: i for i, d in enumerate(DS)}


def ix_of(d):
    return bisect_left(DS, d)


POOLDEF = {
    'main': None,
    'h1': lambda a, b: b - 1 <= ix_of(D(2012, 12, 31)),
    'h2': lambda a, b: a >= ix_of(D(2013, 1, 1)) - 1,
    'x00': lambda a, b: b - 1 < ix_of(D(2000, 1, 1)) - 1 or a >= ix_of(D(2003, 1, 1)) - 1,
    'x08': lambda a, b: b - 1 < ix_of(D(2007, 10, 1)) - 1 or a >= ix_of(D(2009, 4, 1)) - 1,
    'x22': lambda a, b: b - 1 < ix_of(D(2022, 1, 1)) - 1 or a >= ix_of(D(2023, 1, 1)) - 1,
}
_PB = {}


def get_blocks(tag, Lb):
    if (tag, Lb) not in _PB:
        _PB[(tag, Lb)] = pool_blocks(tag, Lb, POOLDEF[tag])
    return _PB[(tag, Lb)]


def path_data(js, Lb):
    adj, close, hy, rt = make_path(js, Lb)
    cash = [0.0] + [max(0.0, x - 0.4) / 100 / 252 for x in rt[1:]]
    st_ = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    rr_, hs_ = prep_hy(hy)
    L200 = rolling_mean(close, 200)
    return {'n': len(adj), 'close': close, 'hy': hy, 'L200': L200, 'pp': prep(close, None, 5, 20), 'mst': ma_states_arr(close, 200, CUR7['S'], CUR7['B']),
            'hst': hs_, 'rrun': rr_, 'fg': G49.path_fg(js, Lb), 'vix': attach(VIX_DS, js, Lb), 'ief': attach(IEF_RET_DS, js, Lb), 'ieff': attach(IEF_ON_DS, js, Lb),
            'cash': cash, 'rt': rt, 'Q': synth(adj, rt, 1), 'L2': synth(adj, rt, 2), 'T': synth3(adj, rt), 'vol': vol20(close),
            'bme': [m for m in BME_ if m <= E33], 's0': 0, 'j0': 0, 'mapx': lambda x: G49.map_x(x)[0]}


def boot_task(arg):
    tag, Lb, pid, cfgs = arg
    js = get_blocks(tag, Lb)[pid]
    Dd = path_data(js, Lb)
    out = {c: eval_cfg(Dd, c) for c in cfgs}
    chk = None
    if tag == 'main' and pid < 20 and () in cfgs:
        hq = path_signals(Dd['close'], Dd['hy'])
        r0 = run(Dd['Q'], Dd['Q'], cumidx(Dd['cash']), hq, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]
        sg = [0 if (m or h) else 1 for m, h in zip(Dd['mst'], Dd['hst'])]
        chk = (abs(r0 - out[()][0]), sum(1 for a, b in zip([sg[0]] + sg[:-1], hq) if a != b))
    return (tag, Lb, pid), out, chk


# ---------------------------------------------------------------- 실제 자료 (^NDX 달력 · 1999-04~)
_rr_h, _hs_h = prep_hy(hv)
_hiI = [bisect_right(hd, d) - 1 for d in IX]
_ieI = [_ief.get(d) for d in IX]
_ieRI = [None] + [(_ieI[k] / _ieI[k - 1] - 1) if (_ieI[k] is not None and _ieI[k - 1] is not None) else None for k in range(1, NI)]
_dsix = {d: i for i, d in enumerate(DS)}
_ieOI = [IEF_ON_DS[_dsix[d]] if d in _dsix else False for d in IX]
L2I = cum([0.0] + [2 * R_IDX[k] - (RATE_I[k] + 0.6) / 100 / 252 - 0.0095 / 252 for k in range(1, NI)])
HIST = {'n': NI, 'close': IDX_C, 'L200': rolling_mean(IDX_C, 200), 'pp': prep(IDX_C, None, 5, 20), 'mst': ma_states_arr(IDX_C, 200, CUR7['S'], CUR7['B']),
        'hst': [(_hs_h[h] if h >= 0 else False) for h in _hiI], 'rrun': [(_rr_h[h] if h >= 0 else 0) for h in _hiI], 'fg': FGA_I, 'vix': VIX_I,
        'ief': _ieRI, 'ieff': _ieOI, 'cash': CASH_I, 'Q': Q1, 'L2': L2I, 'T': T3, 'vol': vol20(IDX_C), 'bme': month_ends(IX), 's0': I99, 'j0': 0,
        'mapx': lambda x: G49.map_x(x)[0]}


def hist_eq(cfg):
    """1999-04-01 ~ 실제 자료 곡선(세전 · 1억 · 왕복 0.1%). LOCK 은 과거 곡선에 영향 없음(목표 금액 기준)."""
    c2 = tuple(x for x in cfg if x[0] != 'LOCK')
    st, sti, cash, base = signals(HIST, c2)
    PX = {'Q': Q1, 'L': L2I, 'T': T3}
    eq = [1.0]
    for k in range(I99 + 1, NI):
        h = st[k - 1]
        g = cash[k] if h == 'C' else PX[h][k] / PX[h][k - 1] - 1
        v = eq[-1] * (1 + g)
        if st[k] != h:
            v *= (1 - COST / 2) ** ((h != 'C') + (st[k] != 'C'))
        eq.append(v)
    return eq, st


def epi(eqC, eqA):
    lr = lambda eq, k: math.log(eq[k] / eq[k - 1])
    out, used = {}, set()
    for nm, a, b in EPIS:
        ia, ib = bisect_left(IX, a) - I99, bisect_right(IX, b) - 1 - I99
        out[nm] = math.exp(sum(lr(eqC, k) - lr(eqA, k) for k in range(max(1, ia), ib + 1))) - 1
        used.update(range(max(1, ia), ib + 1))
    out['상승기'] = math.exp(sum(lr(eqC, k) - lr(eqA, k) for k in range(1, len(eqA)) if k not in used)) - 1
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    LOG = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j47 = _json.load(open(BASE_DIR / 'STAGE47_allocation_h2h.json', encoding='utf-8'))
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    A0 = ()
    STORE = {}
    CHK = []
    POOL = Pool(nw) if nw > 1 else None

    def measure(tag, Lbs, cfgs):
        cfgs = [c for c in dict.fromkeys(cfgs)]
        need = {(tag, Lb): [c for c in cfgs if (tag, Lb, c) not in STORE] for Lb in Lbs}
        args = []
        for (tg, Lb), cs in need.items():
            if cs:
                get_blocks(tg, Lb)
                args += [(tg, Lb, i, cs) for i in range(NB)]
        if not args:
            return
        res = POOL.map(boot_task, args, chunksize=4) if POOL else [boot_task(a) for a in args]
        acc = {}
        for (tg, Lb, pid), out, chk in res:
            if chk is not None:
                CHK.append(chk)
            for c, v in out.items():
                acc.setdefault((tg, Lb, c), {})[pid] = v
        for k, v in acc.items():
            STORE[k] = [v[i] for i in range(NB)]
        print('측정', tag, Lbs, len(cfgs), elapsed())

    prf = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)

    def stat(tag, Lb, c):
        rs = STORE[(tag, Lb, c)]
        ra = STORE[(tag, Lb, A0)]
        ev_ = [r[0] for r in rs]
        return {'succ': prf(ev_, lambda z: z >= NEED35), 'below': prf(ev_, lambda z: z < PRIN40), 'p50': q(ev_, .5),
                'd_succ': prf(ev_, lambda z: z >= NEED35) - prf([r[0] for r in ra], lambda z: z >= NEED35),
                'd_below': prf(ev_, lambda z: z < PRIN40) - prf([r[0] for r in ra], lambda z: z < PRIN40)}

    def pair_gain(tag, Lb, c_new, c_old):
        """같은 경로 짝: 도달 차(c_new − c_old)."""
        a, b = STORE[(tag, Lb, c_new)], STORE[(tag, Lb, c_old)]
        return prf(a, lambda r: r[0] >= NEED35) - prf(b, lambda r: r[0] >= NEED35)

    # ================================================================ 1단계: 재료 목록 (별도 파일에서)
    ING = open(sys.argv[sys.argv.index('--ing') + 1], encoding='utf-8').read()
    # 시험: 8월 룰 재구성 = Cal / EXI, D8 상태기계 S0×B0 = 8월 룰
    hb = [0 if (m or h) else 1 for m, h in zip(HIST['mst'], HIST['hst'])]
    addt('실제 자료: 재료 엔진의 8월 룰 신호 = EXI 다른 날 수', sum(1 for a, b in zip(hb, EXI) if a != b), 0, 0)
    I_ = {'c': HIST['close'], 'L': HIST['L200'], 'brun': HIST['pp']['brun'], 'arun': HIST['pp']['arun'], 'gcx': HIST['pp']['gcx'], 'mst': HIST['mst'], 'hst': HIST['hst']}
    addt('실제 자료: 44단계 상태기계 S0×B0 = 8월 룰 다른 날 수(1999-04~)', sum(1 for t, v in enumerate(ds_state(I_, 'S', 0, 'B0', 0, hb[0])) if t >= I99 and int(v) != hb[t]), 0, 0)
    # ================================================================ 2단계: 후보 재측정
    singles = [cfg_of([n]) for n in CN]
    measure('main', (BLOCK, 504), [A0] + singles)
    addt(f"경로: 재료 엔진 A = 45단계 run 세후 (경로 {len(CHK)}개 · 최대 차 · 원)", max(c[0] for c in CHK), 0.0, 1e-3)
    addt('경로: 재료 엔진 8월 룰 신호 = path_signals 다른 날 수', max(c[1] for c in CHK), 0, 0)
    if not SAMPLE:
        sA = stat('main', BLOCK, A0)
        addt('A 세후 도달 = 45단계 22.4%', sA['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('A 원금손실 = 45단계 4.0%', sA['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    REPRO = {'V2': (0.267, 0.033, '49-B V2'), 'TQ': (0.482, 0.115, '52 고른 칸'), 'M3': (0.239, 0.069, '43 M3-h1 1배'), 'D8': (0.221, 0.05, '44 D8×B0 1배'),
             'VOL2': (j45['boot']['252|vol|75']['succ_main3'], j45['boot']['252|vol|75']['below'], '45 vol p=75'),
             'LOCK': (j45['boot']['252|lock|0.0|main|1.1']['succ3'], j45['boot']['252|lock|0.0|main|1.1']['below'], '45 잠그기 1배 k=1.10')}
    NOREPRO = {'IEF': '46 ②: 도달 +4.2%p (IEF 상장 뒤 날짜만 쓴 다른 풀)', 'SMA5': '24-7: 세전 Calmar +0.064 (도달 미측정)', 'TQV': '52: 격자 평균 주효과만(이 칸 세후 미측정)'}
    eqA, stAh = hist_eq(A0)
    mA = metrics(IX[I99:], eqA)
    addt('실제 자료 A Calmar = 47단계 A (1e-9)', mA['calmar'], j47['lump']['A']['calmar'], 1e-9)
    vA = [x for x, _ in dca_windows([[eqA[_pos - I99] for _pos in [bisect_left(IX, d) for d in DS]]], (1.0,))]
    DCA_A = min(vA)

    def hist_row(cfg):
        eq, st = hist_eq(cfg)
        m = metrics(IX[I99:], eq)
        v = [x for x, _ in dca_windows([[eq[bisect_left(IX, d) - I99] for d in DS]], (1.0,))]
        return {'calmar': m['calmar'], 'cagr': m['cagr'], 'mdd': m['mdd'], 'worst': min(v), 'epi': epi(eq, eqA)}
    H = {c: hist_row(c) for c in [A0] + singles}
    print('2단계 완료', elapsed())
    # ================================================================ 3단계: 짝 궁합
    pairs = [cfg_of([a, b]) for a, b in itertools.combinations(CN, 2)]
    measure('main', (BLOCK, 504), pairs)
    SYN = []
    for a, b in itertools.combinations(CN, 2):
        ca, cb, cab = cfg_of([a]), cfg_of([b]), cfg_of([a, b])
        da, db, dab = stat('main', BLOCK, ca)['d_succ'], stat('main', BLOCK, cb)['d_succ'], stat('main', BLOCK, cab)['d_succ']
        same = CAND[a]['when'] == CAND[b]['when']
        SYN.append({'a': a, 'b': b, 'da': da, 'db': db, 'dab': dab, 'syn': dab - da - db, 'same': same, 'below': stat('main', BLOCK, cab)['below']})
    print('3단계 완료', elapsed())

    # ================================================================ 4단계: 쌓기
    def stack(tag, mode, cands=CN, Lbs=(BLOCK, 504)):
        """mode 'lit' = 그 차례 도달을 가장 많이 올리는 재료를 얹고 조건 미달이면 멈춤(글자 그대로) · 'feas' = 조건을 채우는 재료 중 도달을 가장 많이 올리는 것(참고 읽기)."""
        chosen, steps = [], []
        sA_ = stat(tag, BLOCK, A0)
        while len(chosen) < 3:
            pool_ = [n for n in cands if n not in chosen and all(CAND[n]['when'] != CAND[m]['when'] for m in chosen)]
            if not pool_:
                break
            cur = cfg_of(chosen)
            trial = {n: cfg_of(chosen + [n]) for n in pool_}
            measure(tag, Lbs, [cur] + list(trial.values()))

            def chk(n):
                c = trial[n]
                g252 = pair_gain(tag, BLOCK, c, cur)
                g504 = pair_gain(tag, 504, c, cur) if 504 in Lbs else None
                s = stat(tag, BLOCK, c)
                ok1, ok2 = g252 >= 0.02 - 1e-12, s['below'] - sA_['below'] <= 0.02 + 1e-12
                ok3 = g504 is None or ((g504 > 0) == (g252 > 0) and g504 != 0)
                return {'add': n, 'succ': s['succ'], 'below': s['below'], 'g252': g252, 'g504': g504, 'ok': ok1 and ok2 and ok3,
                        'why': [k for k, v in (('짝 도달 +2%p', ok1), ('원금손실 A+2%p 이내', ok2), ('504 부호', ok3)) if not v]}
            rows = sorted((chk(n) for n in pool_), key=lambda r: -r['succ'])
            if mode == 'lit':
                pick = rows[0]
            else:
                okr = [r for r in rows if r['ok']]
                pick = okr[0] if okr else rows[0]
            pick = dict(pick, others=[(r['add'], r['succ'], r['ok']) for r in rows if r['add'] != pick['add']])
            steps.append(pick)
            if not pick['ok']:
                break
            chosen.append(pick['add'])
        return chosen, steps

    def fake_tests(CH, mode):
        F = {}
        cc = cfg_of(CH)
        sc_ = stat('main', BLOCK, cc)
        rng = random.Random(SEED + 5301)
        draws = [tuple(sorted(rng.sample(CN, len(CH)))) for _ in range(200)]
        uniq = list(dict.fromkeys(cfg_of(list(d)) for d in draws))
        measure('main', (BLOCK,), uniq)
        dist = [stat('main', BLOCK, cfg_of(list(d)))['succ'] for d in draws]
        p95 = q(dist, 0.95)
        F['rand'] = {'k': len(CH), 'median': q(dist, .5), 'p95': p95, 'chosen': sc_['succ'], 'ok': sc_['succ'] >= p95 - 1e-12, 'n_uniq': len(uniq)}
        ts = {}
        for tr_, te_ in (('h1', 'h2'), ('h2', 'h1')):
            measure(tr_, (BLOCK, 504), [A0])
            ch, stp = stack(tr_, mode)
            if ch:
                measure(te_, (BLOCK,), [A0, cfg_of(ch)])
                g = pair_gain(te_, BLOCK, cfg_of(ch), A0)
            else:
                g = None
            ts[tr_] = {'chosen': ch, 'steps': stp, 'test_gain': g, 'ok': g is not None and g > 0}
        F['time'] = {'runs': ts, 'ok': all(v['ok'] for v in ts.values())}
        ex_ = {}
        for tg in ('x00', 'x08', 'x22'):
            measure(tg, (BLOCK,), [A0, cc])
            ex_[tg] = pair_gain(tg, BLOCK, cc, A0)
        F['drop'] = {'gain': ex_, 'ok': all(v > 0 for v in ex_.values())}
        nb_ = []
        for n in CH:
            key, vals = NEIGH[n]
            i = vals.index(CAND[n]['p'][key])
            for j in (i - 1, i + 1):
                if 0 <= j < len(vals):
                    nb_.append((n, key, vals[j], cfg_of(CH, {n: {key: vals[j]}})))
        measure('main', (BLOCK,), [x[3] for x in nb_])
        sA_ = stat('main', BLOCK, A0)
        nbr = [{'n': n, 'key': k, 'val': v, 'gain': pair_gain('main', BLOCK, c, A0), 'below': stat('main', BLOCK, c)['below'],
                'ok': pair_gain('main', BLOCK, c, A0) >= 0.02 - 1e-12 and stat('main', BLOCK, c)['below'] - sA_['below'] <= 0.02 + 1e-12} for n, k, v, c in nb_]
        F['neigh'] = {'rows': nbr, 'ok': all(r['ok'] for r in nbr) and bool(nbr)}
        return F

    FIX = [(j45['boot'][f'252|fix|{w}']['below'], j45['boot'][f'252|fix|{w}']['succ_main3']) for w in ('0.0', '0.5', '1.0')]
    near0 = all(abs(s['syn']) < 0.01 for s in SYN if not s['same'])
    TR = {}
    for mode in ('lit', 'feas'):
        CH, STP = stack('main', mode)
        print('4단계', mode, CH, elapsed())
        T_ = {'chosen': CH, 'steps': STP, 'fake': {}}
        if CH:
            cc = cfg_of(CH)
            T_['fake'] = fake_tests(CH, mode)
            H[cc] = hist_row(cc)
            s = stat('main', BLOCK, cc)
            F = T_['fake']
            ci_ = s['d_succ'] >= 0.05 - 1e-12 and s['d_below'] <= 0.02 + 1e-12 and H[cc]['worst'] >= 0.9 * DCA_A
            la = interp_line(FIX, s['below'])
            cii = s['succ'] - la >= 0.05 - 1e-12
            f_ok = all(F[k]['ok'] for k in ('rand', 'time', 'drop', 'neigh'))
            OK = f_ok and (ci_ or cii)
            T_.update(ok=OK, ci=ci_, cii=cii, line_at=la, s=s)
            T_['line'] = (f"{'채택 후보' if OK else '기각'} — 쌓은 조합 {cname(cc)} · 도달 {pc_(s['succ'])}({pp_(s['d_succ'])}) · 원금손실 {pc_(s['below'])}({pp_(s['d_below'])}) · 7년 적립 최악 {H[cc]['worst']/DCA_A:.3f} · "
                          f"가짜 비교: 무작위 {'통과' if F['rand']['ok'] else '미달'} · 시간 나누기 {'통과' if F['time']['ok'] else '미달'} · 한 사건 빼기 {'통과' if F['drop']['ok'] else '미달'} · 이웃 값 {'통과' if F['neigh']['ok'] else '미달'} · "
                          f"(i) {'통과' if ci_ else '미달'} · (ii) 선 대비 {pp_(s['succ'] - la)} {'통과' if cii else '미달'}")
        else:
            st0 = STP[0] if STP else None
            T_['ok'] = False
            T_['line'] = ('시너지 없음' if near0 else '기각') + ' — 쌓기 첫 재료부터 조건 미달' + (f"(그 차례 최선 {CAND[st0['add']]['name']}: 짝 도달 {pp_(st0['g252'])} · 원금손실 {pc_(st0['below'])} · 미달 {', '.join(st0['why'])})" if st0 else '') + \
                f" · 다른 자리끼리 궁합 절댓값 최대 {max(abs(s['syn']) for s in SYN if not s['same'])*100:.1f}%p"
        TR[mode] = T_
        print('5단계', mode, {k: v.get('ok') for k, v in T_['fake'].items()}, elapsed())
    JL = TR['lit']['line']
    # ================================================================ 보고서
    npass = sum(t['ok'] for t in TEST)
    sA = stat('main', BLOCK, A0)
    L = ['# 53단계. 실패한 재료들의 결합 — 서로 다른 구멍을 메우는 조합 찾기', '', f"## 판정: **{JL}**", '',
         f"참고 읽기(조건을 채우는 재료 중 최선을 얹음): {TR['feas']['line']}", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {IX[-1]} · 세후 엔진 = 46단계(N=9.58억 · 원금 {eok(PRIN40)}) 를 1 · 2 · 3배 · 현금 네 상태로 늘린 run4 · 부트스트랩 {NB}경로 × 블록 252 · 504 · 같은 시드 · **측정만**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '사전 등록: 채택 후보 = 5단계 네 가지(무작위 상위 5% · 시간 나누기 양방향 · 한 사건 빼기 셋 · 이웃 값) 모두 통과 + (i) A 대비 도달 +5%p · 원금손실 +2%p 이내 · 7년 적립 최악 90% 이상 또는 (ii) 고정 배율 선 대비 같은 원금손실에서 도달 +5%p. 궁합 전부 0 근처(절댓값 1%p 미만) + 쌓기 첫 재료 미달이면 "시너지 없음". 보류 없음.', '',
         '## 1단계. 재료 목록 (1~50단계 · 52단계는 아래 후보에)', '']
    body = ING.split('## 1. 재료 표', 1)[1] if '## 1. 재료 표' in ING else ING
    L += [ln.replace('## 2.', '### 1-2.').replace('## 3.', '### 1-3.') for ln in body.strip().splitlines()]
    L += ['', '- 52단계 주효과(이 표 뒤): ④ 8월 룰 공격만(평균 Calmar +0.40 / +0.33) · ③ VIX ≥ 40(+0.14 / +0.08) — 두 기간 모두 +0.05 이상이라 남김.', '',
          '## 2단계. 후보 9개 — 같은 엔진으로 다시 잼', '',
          '추린 기준: 작용하는 때마다 가장 아깝게 떨어진 것 1~2개 + 52단계 주효과 스위치. 적립 방식(26-A 등)은 계좌 구조를 바꿔야 해서 이번 엔진에 못 얹음 → 뺌.', '',
          '| 재료 | 작용하는 때 | 도달 (A 대비) | 원금손실 (A 대비) | 504일 도달 차 | 7년 적립 최악 (A 대비) | Calmar 1999-04~ | 2000~02 | 2008 | 2020 | 2022 | 나머지 상승기 | 원래 단계 숫자 (도달 · 원금손실) |',
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    L.append(f"| **A 8월 룰** | — | {pc_(sA['succ'])} | {pc_(sA['below'])} | — | {eok(DCA_A)} | {f2(H[A0]['calmar'])} | — | — | — | — | — | 22.4% · 4.0% |")
    for n in CN:
        c = cfg_of([n])
        s, s5, h = stat('main', BLOCK, c), stat('main', 504, c), H[c]
        rp = REPRO.get(n)
        e = h['epi']
        L.append(f"| {CAND[n]['name']} | {CAND[n]['when']} | {pc_(s['succ'])} ({pp_(s['d_succ'])}) | {pc_(s['below'])} ({pp_(s['d_below'])}) | {pp_(s5['d_succ'])} | {eok(h['worst'])} ({h['worst']/DCA_A:.3f}) | {f2(h['calmar'])} | "
                 + ' | '.join(pp_(e[k]).replace('%p', '%') for k in ('2000~02', '2008', '2020', '2022', '상승기')) + f" | {(f'{pc_(rp[0])} · {pc_(rp[1])} ({rp[2]})') if rp else NOREPRO[n]} |")
    L += ['', '- 구간 열 = 1999-04~ 실제 자료(세전 · 1억) 에서 그 구간 동안 A 대비 누적 손익(로그 차를 % 로). 2008 = 2007-10 ~ 2009-03, 2020 = 2020-02 ~ 06. 잠그기는 2033 목표 기준이라 과거 곡선에선 A 와 같음.', '',
          '## 3단계. 짝 궁합표 (도달 기준 · 블록 252)', '', '궁합 = (둘 다 켠 도달 차) − (A 만 켠 차) − (B 만 켠 차). 같은 작용하는 때끼리(⊘)는 재되 채택 대상에서 뺌.', '',
          '| 재료 A | 재료 B | A 만 | B 만 | 둘 다 | 궁합 | 둘 다 원금손실 | 비고 |', '|---|---|---|---|---|---|---|---|']
    for s in sorted(SYN, key=lambda s: -s['syn']):
        L.append(f"| {s['a']} | {s['b']} | {pp_(s['da'])} | {pp_(s['db'])} | {pp_(s['dab'])} | **{pp_(s['syn'])}** | {pc_(s['below'])} | {'⊘ 같은 자리' if s['same'] else ('그냥 더해짐' if abs(s['syn']) < 0.01 else ('서로 도움' if s['syn'] > 0 else '서로 깎음'))} |")
    L += ['', '## 4단계. 쌓기 (A 에서 시작 · 최대 3개)', '', '조건: 같은 경로 짝 도달 +2%p 이상 추가 · 원금손실 A + 2%p 이내 · 504일 블록에서 같은 부호. 같은 작용하는 때 재료는 두 번 얹지 않음.', '',
          '두 가지 읽기로 잼. **글자 그대로(판정)** = 그 차례 도달을 가장 많이 올리는 재료를 얹고, 조건을 못 채우면 멈춤. **참고 읽기** = 조건을 채우는 재료 중 도달을 가장 많이 올리는 것을 얹음(없으면 멈춤). 둘 다 5단계 가짜 비교까지 함.', '']
    for mode, title in (('lit', '글자 그대로 (판정)'), ('feas', '참고 읽기')):
        T_ = TR[mode]
        L += [f"### {title}", '', '| 차례 | 얹은 재료 | 도달 | 원금손실 | 짝 추가 도달 252 · 504 | 결과 | 그 차례 다른 재료(도달 · 조건) |', '|---|---|---|---|---|---|---|']
        for i, s in enumerate(T_['steps'], 1):
            oth = ' · '.join(f"{n} {pc_(su)}{'○' if ok else '×'}" for n, su, ok in s['others'])
            L.append(f"| {i} | {CAND[s['add']]['name']} | {pc_(s['succ'])} | {pc_(s['below'])} | {pp_(s['g252'])} · {pp_(s['g504'])} | {'얹음' if s['ok'] else '멈춤 — ' + ', '.join(s['why'])} | {oth} |")
        L += ['', f"쌓은 조합: **{cname(cfg_of(T_['chosen'])) if T_['chosen'] else '없음(A 그대로)'}** → {T_['line']}", '']
    L += ['## 5단계. 가짜와 비교', '']
    for mode, title in (('lit', '글자 그대로 (판정)'), ('feas', '참고 읽기')):
        T_ = TR[mode]
        L += [f"### {title}", '']
        if not T_['chosen']:
            L += ['쌓기에서 고른 조합이 없어 가짜 비교 대상이 없음.', '']
            continue
        F = T_['fake']
        R_ = F['rand']
        cc = cfg_of(T_['chosen'])
        L += [f"고른 조합 {cname(cc)}: 1999-04~ 실제 자료 Calmar {f2(H[cc]['calmar'])} · 7년 적립 최악 {eok(H[cc]['worst'])} · 구간(A 대비) " + ' · '.join(f"{k} {pp_(v).replace('%p', '%')}" for k, v in H[cc]['epi'].items()), '',
              f"(1) 무작위 {R_['k']}개 조합 200개(서로 다른 {R_['n_uniq']}가지): 중앙 {pc_(R_['median'])} · 상위 5% 경계 {pc_(R_['p95'])} / 고른 조합 {pc_(R_['chosen'])} → **{'통과' if R_['ok'] else '미달'}**", '']
        for k, v in F['time']['runs'].items():
            L.append(f"(2) {'1999~2012' if k == 'h1' else '2013~2026'} 자료로 쌓기 → {cname(cfg_of(v['chosen'])) if v['chosen'] else '없음'} · {'2013~2026' if k == 'h1' else '1999~2012'} 에서 A 대비 도달 {pp_(v['test_gain'])} → {'통과' if v['ok'] else '미달'}  ")
        L += ['', '(3) 한 사건 빼기(그 구간과 겹치는 블록을 풀에서 뺌): ' + ' · '.join(f"{ {'x00': '2000~02', 'x08': '2008', 'x22': '2022'}[k]} 빼면 A 대비 {pp_(v)}" for k, v in F['drop']['gain'].items()) + f" → **{'통과' if F['drop']['ok'] else '미달'}**", '',
              '(4) 이웃 값: ' + ' · '.join(f"{r['n']} {r['key']}={r['val']:g}: A 대비 {pp_(r['gain'])} · 원금손실 {pc_(r['below'])} {'○' if r['ok'] else '×'}" for r in F['neigh']['rows']) + f" → **{'통과' if F['neigh']['ok'] else '미달'}** (기준: 짝 도달 +2%p 이상 · 원금손실 A+2%p 이내)", '']
    L += ['## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **후보 9개**: 매도 = 24-7 · 44 D8×B0 / 재매수 = 49-B V2 · 43 M3-h1 / 쉬는 동안 = 46 IEF 50% / 보유 중 배율 = 45 잔잔할 때 2배 · 52 TQQQ 공격만 · 52 TQQQ 공격만 + VIX≥40 / 막판 = 45 잠그기. 33D(세전 워크포워드)와 24-4 R2 는 HY 상태기계를 바꾸는 큰 공사라 이번엔 뺌. 적립 방식은 엔진에 못 얹어 뺌.',
          '2. **얹는 순서(한 경로 안)**: 매도 규칙(SMA5 는 200일선 비교 가격만 5일 평균으로 · D8 은 44단계 상태기계에 그 MA 상태를 넣음) → 되사기 층(V2 · M3, 체결일부터 다시 셈) → TQQQ 층(그 결과를 "8월 룰 공격 상태" 로 봄) → 2배 층(보유 중 월말 판정) → 쉬는 동안 자산(현금 일수익) → 잠그기(월말 확보액 ≥ 9.58억 × k 이면 그 뒤 전부 현금).',
          '3. **IEF 는 날마다 반반**(현금 몫 일수익 = 발행어음 + 0.5 × (IEF − 발행어음), 전날 IEF 가 자기 200일선 위일 때만). 46단계의 "매도일에 나누고 방어 중 리밸런싱 없음" · 전환 비용 0.05% 는 빼서 단순화 — 46단계 숫자와 조금 다를 수 있음. 경로의 IEF 수익 · 추세는 블록 원래 날짜 값(상장 전 2002-07 이전 날짜는 현금).',
          '4. **ISA 는 3배를 못 사므로 TQQQ 상태일 때 ISA 는 QQQ**(52단계와 같음). 2배는 ISA 도 2배(국내 상장 2배, 45단계와 같음).',
          '5. **무작위 조합** = 후보 9개에서 같은 개수를 순서 없이 뽑음(같은 작용하는 때 겹침도 허용). **시간 나누기 풀** = 블록 전체가 1999-04 ~ 2012-12 안 / 2013-01 ~ 안에 드는 시작점만. **한 사건 빼기 풀** = 그 구간과 하루라도 겹치는 블록 시작점을 뺌. 세 풀 모두 시드 따로.',
          '6. **이웃 값 통과 기준** = 숫자 하나를 한 칸 옮긴 조합이 A 대비 짝 도달 +2%p 이상 · 원금손실 A+2%p 이내(4단계 얹기 조건과 같은 문턱).',
          '7. **궁합 "0 근처"** = 같은 자리(⊘)가 아닌 쌍의 절댓값이 모두 1%p 미만.',
          '8. **쌓기 읽기 두 가지**: 지시문 "도달을 가장 많이 올리는 재료를 얹는다 … 조건을 못 채우면 멈춘다" 를 글자 그대로 읽은 것을 판정으로 쓰고, "조건을 채우는 재료 중 가장 많이 올리는 것" 으로 읽은 결과를 참고로 나란히 둠(5단계 가짜 비교까지 같게). 시간 나누기 안의 쌓기도 각 읽기 그대로.', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE53_sample.md' if SAMPLE else 'STAGE53_synergy.md')
    write_md(OUT, L)
    ser = lambda c: cname(c)
    _json.dump({'judge': JL, 'tracks': {m: {k: v for k, v in t.items()} for m, t in TR.items()}, 'syn': SYN, 'near0': near0,
                'singles': {n: {'b252': stat('main', BLOCK, cfg_of([n])), 'b504': stat('main', 504, cfg_of([n])), 'hist': H[cfg_of([n])]} for n in CN},
                'A': {'b252': sA, 'hist': H[A0], 'dca_worst': DCA_A}, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE53_sample.json' if SAMPLE else 'STAGE53_synergy.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JL)
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
