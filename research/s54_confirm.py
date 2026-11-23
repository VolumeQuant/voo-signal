# -*- coding: utf-8 -*-
"""54단계. 53단계 조합의 확인 시험 — 숫자 고정 · 한 번만 · 측정만.
K3 = 8월 룰 + ① 방어 중 IEF 추세부(46 v6 방식 · 실제 전환 · 비용) + ② 잔잔할 때만 2배(45 정의 · 20일 · 월말 · p=75 · run_sw 전환세) + ③ 공포 되사기 V2(x=5)
K2 = K3 − ③.  시험 1 나스닥(비용 포함) · 시험 2 S&P500 · 러셀2000(목표 = 그 시장 A 도달 22.4% 금액) · 시험 3 K2 이웃 값.
세후 = 45단계 run(고정 배율 선 · A) · run_sw(K2 · K3, 현금 자리에 46단계 방어 묶음 지수). 1,000경로 · 252일 블록 · 45단계와 같은 시드 · 세 시장 같은 날짜 블록.
사용: py -3.11 -B s54_confirm.py [--sample] [--workers N]"""
import sys
import math
import random
import json as _json
from multiprocessing import Pool
from s53_synergy import *
from s53_synergy import _ief, _csv
from s24_lib import sig, R
from mahy_lib import fetch_yahoo
from s45_lock_vol import wt_real, run_sw, interp_line, WS_, vol_dec, wt_from, BME_
from s40_home_goal import EXP, ADJ, CIH, RATE, rr, DS, N, SIDE, run, synth, cumidx, path_signals
from s47_allocation_h2h import dca_windows
import s46_defense_asset as S46
import s53_synergy as S53

MK = ['NDX', 'SPX', 'RUT']
MKN = {'NDX': '나스닥100', 'SPX': 'S&P500', 'RUT': '러셀2000'}
K_BASE = {'p': 75, 'vwin': 20, 'w': 0.5}
NB54 = [('p', 70), ('p', 80), ('vwin', 15), ('vwin', 25), ('w', 0.4), ('w', 0.6)]
RUT_PRE = 0.010                       # IWM 상장(2000-05-26) 전 러셀2000 1배 = ^RUT 가격 + 연 1.0%(배당 − 보수 근사)


# ================================================================ 시장별 자료 (QQQ 달력 DS · 1999-04-01 ~)
def _csv_adj(path):
    d = {}
    with open(path, encoding='utf-8') as f:
        for r in _csv.DictReader(f):
            d[D.fromisoformat(r['date'])] = float(r['adj'])
    return d


_spy = _csv_adj(DATA / 'SPY.csv')
_iwm = _csv_adj(DATA / 'IWM.csv')
_rd, _rc, _ = fetch_yahoo('^RUT')
_gd, _gc = sig['^GSPC']
IDXCAL = {'NDX': (list(IX), list(IDX_C)), 'SPX': (list(_gd), list(_gc)), 'RUT': (list(_rd), list(_rc))}
CLOSE_DS = {m: ffill_lookup(dict(zip(*IDXCAL[m])), DS, None) for m in MK}
ADJ_DS = {'NDX': list(ADJ), 'SPX': ffill_lookup(_spy, DS, None)}
_ra = [1.0]
_iwm_ds = [_iwm.get(d) for d in DS]
for k in range(1, N):
    if _iwm_ds[k] is not None and _iwm_ds[k - 1] is not None:
        g = _iwm_ds[k] / _iwm_ds[k - 1]
    else:
        g = CLOSE_DS['RUT'][k] / CLOSE_DS['RUT'][k - 1] * (1 + RUT_PRE / 252)
    _ra.append(_ra[-1] * g)
ADJ_DS['RUT'] = _ra
PIM = {}
for m in MK:
    a, c = ADJ_DS[m], CLOSE_DS[m]
    PIM[m] = ([a[k] / a[k - 1] - 1 for k in range(1, N)], [c[k] / c[k - 1] - 1 for k in range(1, N)], c[0])
H0 = PI_Q[6]
XA = G49.map_x(5)[0]


def make_path_m(js, m, Lb=BLOCK):
    ra, ri, c0 = PIM[m]
    dh = PI_Q[2]
    adj, close, hy, rt = [1.0], [c0], [H0], [RATE[0]]
    for j in js:
        for k in range(j, j + Lb):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
        rt.extend(rr[j:j + Lb])
        if len(adj) >= NP:
            break
    return adj[:NP], close[:NP], hy[:NP], rt[:NP]


def volN(close, w):
    out = [None] * len(close)
    r = [None] + [close[i] / close[i - 1] - 1 for i in range(1, len(close))]
    for i in range(w, len(close)):
        x = r[i - w + 1:i + 1]
        mu = sum(x) / w
        out[i] = math.sqrt(sum((v - mu) ** 2 for v in x) / (w - 1)) * math.sqrt(252)
    return out


def def_curve2(hs, ief, on, d0, w, cost=True):
    """46단계 def_curve 와 같은 계산, IEF 추세 판단만 on[t](블록 원래 날짜의 'IEF ≥ 자기 200일선')으로."""
    n = len(hs)
    out = [1.0] * n
    side = SIDE if cost else 0.0
    f = lambda t: t >= 0 and bool(on[t])
    mode = False
    vi, vc = w, 1.0 - w
    if hs[0] == 0:
        mode = w > 0 and f(0)
    for t in range(1, n):
        if hs[t - 1] == 1:
            out[t] = out[t - 1]
            continue
        if t >= 2 and hs[t - 2] == 1:
            mode = w > 0 and f(t - 2)
            vi, vc = (w * (1 - side) if mode else w), 1.0 - w
            base = 1.0
        else:
            base = vi + vc
        rd = d0[t] / d0[t - 1]
        vi *= (ief[t] / ief[t - 1]) if mode else rd
        vc *= rd
        if w > 0:
            want = f(t - 1)
            if want != mode:
                vi *= 1 - side
                mode = want
        if hs[t] == 1 and mode:
            vi *= 1 - side
        out[t] = out[t - 1] * (vi + vc) / base
    return out


def shift(b):
    return [b[0]] + b[:-1]


# ================================================================ 경로 한 개 (세 시장 같은 블록)
def kstate(Dd, base0, v2):
    return rebuy_layer(base0, Dd, True, False, XA, 5) if v2 else list(base0)


def k_eval(close, base, c1, c2, ci, ief, on, bme, p, vwin, w, vcache):
    hs = shift(base)
    if vwin not in vcache:
        vcache[vwin] = volN(close, vwin)
    dec = vol_dec(vcache[vwin], base, bme, p)
    wt = wt_from(dec, bme, NP)
    CA = def_curve2(hs, ief, on, ci, w, True)
    r = run_sw(c1, c2, CA, hs, wt, YRB, MAYB, SC40, K0, E33, evals=[E33])
    hd_ = [t for t in range(K0 + 1, E33 + 1) if hs[t]]
    return r['ev'][E33][0], r['nsw'], sum(wt[t] for t in hd_) / max(1, len(hd_))


def task54(pid):
    js = blocks_L(BLOCK)[pid]
    out, chk = {}, {}
    fg = G49.path_fg(js, BLOCK)
    iefr = attach(IEF_RET_DS, js, BLOCK)
    on = attach(IEF_ON_DS, js, BLOCK)
    ief = [1.0]
    for x in iefr[1:]:
        ief.append(ief[-1] * (1 + (x or 0.0)))
    bme = [m for m in BME_ if m <= E33]
    for m in MK:
        adj, close, hy, rt = make_path_m(js, m)
        c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
        ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
        rr_, hs_ = prep_hy(hy)
        mst = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
        base0 = [0 if (a or b) else 1 for a, b in zip(mst, hs_)]
        hsA = shift(base0)
        o = {'fix': {}}
        for w in WS_:
            o['fix'][w] = run(c1, c2, ci, hsA, YRB, MAYB, SC40, w, K0, E33, evals=[E33])['ev'][E33][0]
        Dd = {'pp': prep(close, None, 5, 20), 'rrun': rr_, 'hst': hs_, 'fg': fg}
        vc = {}
        bK3 = kstate(Dd, base0, True)
        o['K2'] = k_eval(close, base0, c1, c2, ci, ief, on, bme, 75, 20, 0.5, vc)
        o['K3'] = k_eval(close, bK3, c1, c2, ci, ief, on, bme, 75, 20, 0.5, vc)
        o['hold3'] = sum(shift(bK3)[t] for t in range(K0 + 1, E33 + 1)) / (E33 - K0)
        if m == 'NDX':
            o['nb'] = {}
            for key, val in NB54:
                kw = dict(K_BASE, **{key: val})
                o['nb'][(key, val)] = k_eval(close, base0, c1, c2, ci, ief, on, bme, kw['p'], kw['vwin'], kw['w'], vc)
            if pid < 20:
                ps = path_signals(close, hy)
                chk['sig'] = sum(1 for a, b in zip(hsA, ps) if a != b)
                z = run_sw(c1, c2, ci, hsA, [0] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
                chk['sw0'] = abs(z - o['fix'][0.0])
                z2 = run_sw(c1, c2, def_curve2(hsA, ief, on, ci, 0.0, True), hsA, [0] * NP, YRB, MAYB, SC40, K0, E33, evals=[E33])['ev'][E33][0]
                chk['ief0'] = abs(z2 - o['fix'][0.0])
        out[m] = o
    return pid, out, chk


# ================================================================ 실제 자료 (시장별 지수 달력에서 신호 → DS 로 옮김)
_hiDS = None


def hist_sig(m, v2, p=75, vwin=20):
    """-> (DS 위 t 종가 신호 b, DS 위 배율 wt)"""
    d, c = IDXCAL[m]
    n = len(d)
    hi = [bisect_right(hd, x) - 1 for x in d]
    rrh, hsh = prep_hy(hv)
    mst = ma_states_arr(c, 200, CUR7['S'], CUR7['B'])
    hst = [(hsh[h] if h >= 0 else False) for h in hi]
    base = [0 if (a or b) else 1 for a, b in zip(mst, hst)]
    if v2:
        Dd = {'pp': prep(c, None, 5, 20), 'rrun': [(rrh[h] if h >= 0 else 0) for h in hi], 'hst': hst, 'fg': [G49.APX.get(x) for x in d]}
        base = rebuy_layer(base, Dd, True, False, XA, 5)
    me = [i for i in range(n - 1) if d[i].month != d[i + 1].month]
    dec = vol_dec(volN(c, vwin), base, me, p)
    wt = wt_from(dec, me, n)
    return ffill_lookup(dict(zip(d, base)), DS, 0), ffill_lookup(dict(zip(d, wt)), DS, 0)


C12 = {m: (synth(ADJ_DS[m], RATE, 1), synth(ADJ_DS[m], RATE, 2)) for m in MK}


def lump(m, b, wt, w_ief):
    """거치식 1억 · DS 1999-04-01 ~ · 룰 매매 한쪽 0.05% · 보유 중 1↔2배 교체 0.1% · 방어 중 46단계 방어 묶음(IEF 비용 포함)."""
    hs = shift(b)
    CA = S46.def_curve(hs, S46.IEFQ, S46.SMAQ, S46.D0Q, w_ief, True) if w_ief > 0 else CIH
    c1, c2 = C12[m]
    eq = [1.0]
    lev = wt[0]
    nsw = 0
    for k in range(1, N):
        if hs[k - 1]:
            cv = c2 if lev else c1
            r = cv[k] / cv[k - 1] - 1
        else:
            r = CA[k] / CA[k - 1] - 1
        v = eq[-1] * (1 + r)
        if hs[k] != hs[k - 1]:
            v *= 1 - SIDE
        elif hs[k] and wt[k] != lev:
            v *= 1 - 2 * SIDE
            nsw += 1
        lev = wt[k]
        eq.append(v)
    return eq, hs, nsw


def worst_year_dd(eq):
    out = {}
    for y in sorted(set(x.year for x in DS)):
        ks = [k for k in range(N) if DS[k].year == y]
        pk, md = eq[ks[0] - 1] if ks[0] > 0 else eq[0], 0.0
        for k in ks:
            pk = max(pk, eq[k])
            md = min(md, eq[k] / pk - 1)
        out[y] = md
    y = min(out, key=out.get)
    return y, out[y]


def hist_row(m, kind, p=75, vwin=20, w=0.5):
    if kind == 'A':
        b, _ = hist_sig(m, False)
        wt = [0] * N
        w = 0.0
    else:
        b, wt = hist_sig(m, kind == 'K3', p, vwin)
    eq, hs, nsw = lump(m, b, wt, w)
    mt = metrics(DS, eq)
    v = [x for x, _ in dca_windows([eq], (1.0,))]
    held = [k for k in range(1, N) if hs[k]]
    yrs = (DS[-1] - DS[0]).days / 365.25
    wy = worst_year_dd(eq)
    return {'calmar': mt['calmar'], 'cagr': mt['cagr'], 'mdd': mt['mdd'], 'final': eq[-1], 'worst7': min(v), 'share2': sum(wt[k] for k in held) / max(1, len(held)),
            'swpy': nsw / yrs, 'nsw': nsw, 'wyear': wy[0], 'wydd': wy[1], 'hold': len(held) / (N - 1)}


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    j46 = _json.load(open(BASE_DIR / 'STAGE46_defense_asset.json', encoding='utf-8'))
    j53 = _json.load(open(BASE_DIR / 'STAGE53_synergy.json', encoding='utf-8'))
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    f2 = lambda v: '—' if v is None else f"{v:.2f}"
    ox = lambda b: '통과' if b else '미달'
    # ---------------------------------------------------------------- 실제 자료
    HR = {}
    for m in MK:
        HR[(m, 'A')] = hist_row(m, 'A')
        HR[(m, 'K2')] = hist_row(m, 'K2')
        HR[(m, 'K3')] = hist_row(m, 'K3')
    bN, wN = hist_sig('NDX', False)
    addt('실제 자료: 나스닥 8월 룰 신호(지수 달력 → DS) = 40단계 EXP 다른 날 수', sum(1 for a, b in zip(bN, EXP) if a != b), 0, 0)
    addt('실제 자료: 나스닥 p=75 배율(지수 달력 → DS) = 45단계 wt_real 다른 날 수', sum(1 for a, b in zip(wN, wt_real(75)[0]) if a != b), 0, 0)
    addt('실제 자료: A 거치 끝값 = 45단계 fix1 37.905 (상대 1e-9)', HR[('NDX', 'A')]['final'], j45['real']['fix1']['final'], 1e-9 * j45['real']['fix1']['final'])
    addt('실제 자료: A Calmar = 45단계 0.767 (1e-9)', HR[('NDX', 'A')]['calmar'], j45['real']['fix1']['calmar'], 1e-9)
    e_vol = lump('NDX', bN, wN, 0.0)[0][-1]
    addt('실제 자료: 잔잔할 때 2배만(IEF 0) 끝값 = 45단계 real vol75 끝값 (상대 1e-9)', e_vol, j45['real']['vol75']['final'], 1e-9 * j45['real']['vol75']['final'])
    e_ief = lump('NDX', bN, [0] * N, 0.5)[0][-1]
    addt('실제 자료: IEF 50%만(1배) 끝값 = 46단계 ② 46.337 (상대 1e-9)', e_ief, j46['lump']['2|1999-04~']['final'], 1e-9 * j46['lump']['2|1999-04~']['final'])
    HNB = {kv: hist_row('NDX', 'K2', **dict(K_BASE, **{kv[0]: kv[1]})) for kv in NB54}
    print('실제 자료 완료', elapsed())
    # ---------------------------------------------------------------- 부트스트랩
    blocks()
    POOL = Pool(nw) if nw > 1 else None
    res = POOL.map(task54, range(NB), chunksize=4) if POOL else [task54(i) for i in range(NB)]
    print('부트스트랩', NB, elapsed())
    BR = {pid: o for pid, o, _ in res}
    CHK = [c for _, _, c in res if c]
    addt(f"경로 {len(CHK)}개: 8월 룰 재구성 = path_signals 다른 날 수(최대)", max(c['sig'] for c in CHK), 0, 0)
    addt(f"경로 {len(CHK)}개: run_sw(배율 0 · 현금) = run 1배 (세후 최대 차 · 원)", max(c['sw0'] for c in CHK), 0.0, 1e-3)
    addt(f"경로 {len(CHK)}개: run_sw + 방어 묶음(IEF 0) = run 1배 (세후 최대 차 · 원)", max(c['ief0'] for c in CHK), 0.0, 1e-3)
    prf = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    NT = {}
    for m in MK:
        evA = sorted((BR[i][m]['fix'][0.0] for i in range(NB)), reverse=True)
        NT[m] = NEED35 if m == 'NDX' else evA[max(0, round(0.224 * NB) - 1)]

    def st(m, evs):
        return {'succ': prf(evs, lambda z: z >= NT[m]), 'below': prf(evs, lambda z: z < PRIN40), 'p50': q(evs, .5), 'p10': q(evs, .1)}
    S = {}
    for m in MK:
        S[(m, 'A')] = st(m, [BR[i][m]['fix'][0.0] for i in range(NB)])
        for w in WS_:
            S[(m, 'fix', w)] = st(m, [BR[i][m]['fix'][w] for i in range(NB)])
        for k in ('K2', 'K3'):
            S[(m, k)] = st(m, [BR[i][m][k][0] for i in range(NB)])
            S[(m, k)]['share2'] = sum(BR[i][m][k][2] for i in range(NB)) / NB
            S[(m, k)]['swpy'] = sum(BR[i][m][k][1] for i in range(NB)) / NB / 7
        S[(m, 'line')] = [(S[(m, 'fix', w)]['below'], S[(m, 'fix', w)]['succ']) for w in WS_]
    for kv in NB54:
        S[('NDX', 'nb', kv)] = st('NDX', [BR[i]['NDX']['nb'][kv][0] for i in range(NB)])
        S[('NDX', 'nb', kv)]['gain'] = prf([i for i in range(NB)], lambda i: BR[i]['NDX']['nb'][kv][0] >= NEED35) - S[('NDX', 'A')]['succ']
    if not SAMPLE:
        for w in WS_:
            kk = f"252|fix|{w}"
            addt(f"나스닥 고정 {1 + w:g}배 도달 = 45단계 {kk}", S[('NDX', 'fix', w)]['succ'], j45['boot'][kk]['succ_main3'], 1e-12)
            addt(f"나스닥 고정 {1 + w:g}배 원금손실 = 45단계 {kk}", S[('NDX', 'fix', w)]['below'], j45['boot'][kk]['below'], 1e-12)
        for m in MK:
            addt(f"{MKN[m]} A 도달 = 22.4% (목표 금액 맞춤)", S[(m, 'A')]['succ'], 0.224, 1e-12)
    # ---------------------------------------------------------------- 판정 (사전 등록)
    J = {}
    for k in ('K2', 'K3'):
        r = {}
        for m in MK:
            s = S[(m, k)]
            la = interp_line(S[(m, 'line')], s['below'])
            r[m] = {'gap': s['succ'] - la, 'line_at': la, 'd_succ': s['succ'] - S[(m, 'A')]['succ'], 'd_below': s['below'] - S[(m, 'A')]['below'],
                    'w7': HR[(m, k)]['worst7'] / HR[(m, 'A')]['worst7']}
        c1 = r['NDX']['gap'] >= 0.05 - 1e-12 and r['NDX']['w7'] >= 0.9 - 1e-12
        c2 = r['SPX']['gap'] >= 0.05 - 1e-12
        c3 = r['RUT']['gap'] >= 0.0
        J[k] = {'r': r, 'c1': c1, 'c2': c2, 'c3': c3}
    sA = S[('NDX', 'A')]
    NBR = []
    for kv in NB54:
        s = S[('NDX', 'nb', kv)]
        okb = s['below'] - sA['below'] <= 0.02 + 1e-12
        okg = s['gain'] >= 0.02 - 1e-12
        NBR.append({'kv': kv, 'succ': s['succ'], 'below': s['below'], 'gain': s['gain'], 'ok_below': okb, 'ok_gain': okg, 'h': HNB[kv]})
    c4 = all(x['ok_below'] for x in NBR)
    c4g = all(x['ok_below'] and x['ok_gain'] for x in NBR)
    J['K2']['c4'] = c4
    J['K2']['c4_53'] = c4g
    J['K3']['c4'] = False
    for k in ('K2', 'K3'):
        x = J[k]
        n13 = x['c1'] and x['c2'] and x['c3']
        x['ok'] = n13 and x['c4'] if k == 'K2' else False
        x['ref13'] = n13
    for k in ('K2', 'K3'):
        x, s, h = J[k], S[('NDX', k)], HR[('NDX', k)]
        tag = ('채택 후보' if x['ok'] else '기각. 조합 탐색 종결') if k == 'K2' else ('참고 — 1~3 통과(53단계 이웃 값 미달로 채택 후보 아님)' if x['ref13'] else '기각. 조합 탐색 종결')
        x['line'] = (f"{k} | 도달 {pc_(s['succ'])} | 원금손실 {pc_(s['below'])} | 7년 적립 최악 {eok(h['worst7'])}(A의 {x['r']['NDX']['w7']:.3f}) | 고정 배율 선 대비 {pp_(x['r']['NDX']['gap'])} | 1999~ 실제 Calmar {f2(h['calmar'])} "
                     f"→ **{tag}** (1 나스닥 {ox(x['c1'])} · 2 S&P500 {pp_(x['r']['SPX']['gap'])} {ox(x['c2'])} · 3 러셀2000 {pp_(x['r']['RUT']['gap'])} {ox(x['c3'])}"
                     + (f" · 4 이웃 값 {ox(x['c4'])})" if k == 'K2' else ' · 4 이웃 값 53단계에서 미달)'))
    # ---------------------------------------------------------------- 보고만: 53 무작위 비교 다시(원금손실 A+2%p 이내 조합끼리)
    rng = random.Random(SEED + 5301)
    draws = [tuple(sorted(rng.sample(S53.CN, 3))) for _ in range(200)]
    uniq = list(dict.fromkeys(S53.cfg_of(list(d)) for d in draws))
    K3c = S53.cfg_of(['IEF', 'VOL2', 'V2'])
    cfgs = [()] + [c for c in uniq if c != K3c] + [K3c]
    args = [('main', BLOCK, i, cfgs) for i in range(NB)]
    r53 = POOL.map(S53.boot_task, args, chunksize=2) if POOL else [S53.boot_task(a) for a in args]
    acc = {}
    for (_, _, pid), o, _ in r53:
        for c, v in o.items():
            acc.setdefault(c, {})[pid] = v[0]
    st53 = {c: {'succ': prf(list(v.values()), lambda z: z >= NEED35), 'below': prf(list(v.values()), lambda z: z < PRIN40)} for c, v in acc.items()}
    dist = [st53[S53.cfg_of(list(d))]['succ'] for d in draws]
    if not SAMPLE:
        addt('53 무작위 재현: 상위 5% 경계 = 53단계 57.3%', q(dist, .95), j53['tracks']['feas']['fake']['rand']['p95'], 1e-12)
        addt('53 무작위 재현: K3(53 엔진) 도달 = 53단계 56.4%', st53[K3c]['succ'], j53['tracks']['feas']['fake']['rand']['chosen'], 1e-12)
    lim = st53[()]['below'] + 0.02 + 1e-12
    keep = [d for d in draws if st53[S53.cfg_of(list(d))]['below'] <= lim]
    dk = [st53[S53.cfg_of(list(d))]['succ'] for d in keep]
    uk = sorted({S53.cfg_of(list(d)) for d in keep}, key=lambda c: -st53[c]['succ'])
    RAND = {'n_draw': len(keep), 'n_uniq': len(uk), 'median': q(dk, .5) if dk else None, 'p95': q(dk, .95) if dk else None, 'k3': st53[K3c]['succ'],
            'rank_uniq': next((i + 1 for i, c in enumerate(uk) if c == K3c), None), 'pct': prf(dk, lambda z: z <= st53[K3c]['succ'] + 1e-12) if dk else None,
            'top': [(S53.cname(c), st53[c]['succ'], st53[c]['below']) for c in uk[:8]], 'all_p95': q(dist, .95), 'all_med': q(dist, .5)}
    if POOL:
        POOL.close()
    print('53 무작위 재비교', elapsed())
    # ---------------------------------------------------------------- 보고서
    allfail = not J['K2']['ok']
    npass = sum(t['ok'] for t in TEST)
    L = ['# 54단계. 53단계 조합의 확인 시험 — 숫자 고정 · 한 번만', '',
         f"## 판정", '', f"- {J['K2']['line']}", f"- {J['K3']['line']}", '']
    if allfail:
        L += ['**기각. 조합 탐색 종결** — LESSONS 5번에 "레버리지 조합: 54단계로 종결" 한 줄 넣음.', '']
    L += [f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 세후 = 45단계 run(A · 고정 배율 선) · run_sw(K2 · K3) · 부트스트랩 {NB}경로 × 252일 블록 · 45단계 시드 · 세 시장 같은 날짜 블록 · **측정만 · 룰 숫자 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '사전 등록(결과 보기 전 지시문 그대로): 채택 후보 = 1 나스닥 고정 배율 선 대비 같은 원금손실에서 도달 +5%p 이상 · 7년 적립 최악 A의 90% 이상 / 2 S&P500 선 대비 +5%p 이상 / 3 러셀2000 선 대비 0 이상 / 4 K2 이웃 값 모두 원금손실 A+2%p 이내. K3 는 53단계 이웃 값 미달이라 1~3 을 넘어도 참고. 하나라도 미달이면 기각 · 조합 탐색 종결. 보류 없음.', '',
          '## 시험 1 · 2. 세 시장 (비용 · 전환세 포함)', '',
          '| 시장 | 목표 금액 N | 구성 | 도달 | 원금손실 | A 대비 도달 · 원금손실 | 같은 원금손실의 고정 배율 선 | 선 대비 | 7년 적립 최악 (A 대비) | 1999-04~ 실제 Calmar · CAGR · MDD |', '|---|---|---|---|---|---|---|---|---|---|']
    for m in MK:
        for k in ('A', 'K2', 'K3'):
            s, h = S[(m, k)], HR[(m, k)]
            if k == 'A':
                L.append(f"| {MKN[m]} | {eok(NT[m])} | A 8월 룰 | {pc_(s['succ'])} | {pc_(s['below'])} | — | — | — | {eok(h['worst7'])} | {f2(h['calmar'])} · {pc_(h['cagr'])} · {pc_(h['mdd'])} |")
            else:
                r = J[k]['r'][m]
                L.append(f"| | | **{k}** | **{pc_(s['succ'])}** | {pc_(s['below'])} | {pp_(r['d_succ'])} · {pp_(r['d_below'])} | {pc_(r['line_at'])} | **{pp_(r['gap'])}** | {eok(h['worst7'])} ({r['w7']:.3f}) | {f2(h['calmar'])} · {pc_(h['cagr'])} · {pc_(h['mdd'])} |")
    L += ['', '고정 배율 선(그 시장 · 8월 룰 + 고정 배율, 발행어음 현금 · 45단계 run):', '', '| 시장 | ' + ' | '.join(f"{1 + w:g}배" for w in WS_) + ' |', '|---|' + '---|' * len(WS_)]
    for m in MK:
        L.append(f"| {MKN[m]} | " + ' | '.join(f"{pc_(S[(m, 'fix', w)]['succ'])} · {pc_(S[(m, 'fix', w)]['below'])}" for w in WS_) + ' |')
    L += ['', '(칸 = 도달 · 원금손실. 선 값은 원금손실 축으로 선형 보간, 범위 밖이면 가장 가까운 두 점으로 연장.)', '',
          '## 시험 3. K2 이웃 값 (나스닥 · 한 칸씩)', '',
          f"A 원금손실 {pc_(sA['below'])} → 기준 {pc_(sA['below'] + 0.02)} 이내. 53단계 이웃 값 기준의 다른 한쪽(A 대비 도달 +2%p 이상)도 나란히 적음.", '',
          '| 이웃 | 도달 | A 대비 도달 | 원금손실 | 원금손실 기준 | (53 기준) 도달 +2%p | 1999~ Calmar | 7년 적립 최악 |', '|---|---|---|---|---|---|---|---|']
    nmk = {'p': '분위 p', 'vwin': '변동성 창', 'w': 'IEF 비중'}
    sK2 = S[('NDX', 'K2')]
    L.append(f"| K2 본값 (p=75 · 20일 · 50%) | {pc_(sK2['succ'])} | {pp_(sK2['succ'] - sA['succ'])} | {pc_(sK2['below'])} | {ox(sK2['below'] - sA['below'] <= 0.02 + 1e-12)} | — | {f2(HR[('NDX', 'K2')]['calmar'])} | {eok(HR[('NDX', 'K2')]['worst7'])} |")
    for x in NBR:
        k_, v_ = x['kv']
        vs = f"{v_*100:.0f}%" if k_ == 'w' else (f"{v_}일" if k_ == 'vwin' else f"{v_}")
        L.append(f"| {nmk[k_]} {vs} | {pc_(x['succ'])} | {pp_(x['gain'])} | {pc_(x['below'])} | {ox(x['ok_below'])} | {ox(x['ok_gain'])} | {f2(x['h']['calmar'])} | {eok(x['h']['worst7'])} |")
    L += ['', f"→ 시험 3 (지시문 기준: 원금손실) **{ox(c4)}** · (53단계 기준 둘 다) {ox(c4g)}", '',
          '## 보고만 하는 것', '',
          '### 2배 기간 · 전환 · 한 해 최대 낙폭', '',
          '| 시장 | 구성 | 실제: 보유 날 중 2배 비율 | 실제: 연 1↔2배 전환 | 실제: 한 해 최대 낙폭 (해) | 부트: 보유 날 중 2배 비율 | 부트: 연 전환 |', '|---|---|---|---|---|---|---|']
    for m in MK:
        for k in ('A', 'K2', 'K3'):
            h = HR[(m, k)]
            b_ = S[(m, k)]
            bs2 = pc_(b_['share2']) if k != 'A' else '0%'
            bsw = f"{b_['swpy']:.1f}회" if k != 'A' else '0회'
            L.append(f"| {MKN[m]} | {k} | {pc_(h['share2']) if k != 'A' else '0%'} | {h['swpy']:.1f}회 | {pc_(h['wydd'])} ({h['wyear']}) | {bs2} | {bsw} |")
    R_ = RAND
    L += ['', '### 53단계 무작위 비교 — 원금손실 A+2%p 이내 조합끼리만 (판정에 안 씀)', '',
          f"53단계 무작위 3개 조합 200개(같은 시드 · 53 엔진 = IEF 날마다 반반 · 전환 비용 없음) 전체: 중앙 {pc_(R_['all_med'])} · 상위 5% 경계 {pc_(R_['all_p95'])}. "
          f"그중 원금손실 ≤ A+2%p 인 뽑기 {R_['n_draw']}개(서로 다른 {R_['n_uniq']}가지): 중앙 {pc_(R_['median'])} · 상위 5% 경계 {pc_(R_['p95'])} · "
          f"K3(53 엔진) {pc_(R_['k3'])} = 서로 다른 조합 중 {R_['rank_uniq']}위 · 뽑기 분포에서 {pc_(R_['pct'])} 지점.", '',
          '| 순위 | 조합 | 도달 | 원금손실 |', '|---|---|---|---|']
    for i, (nm, su, be) in enumerate(R_['top'], 1):
        L.append(f"| {i} | {nm} | {pc_(su)} | {pc_(be)} |")
    L += ['', '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 정의 · 제가 정한 것', '',
          '1. **K2 · K3 의 세후 계산** = 45단계 run_sw(두 계좌 · 보유 중 1↔2배 바뀌면 그날 종가에 두 계좌 전량 교체 · 팔기+사기 0.05%씩 · 해외 실현이익 → 다음 해 5월 22%) 그대로. 45단계에 적은 대로 목표가 100% 1배 또는 100% 2배라 "ISA 먼저" 가 결국 두 계좌 다 바꿈. 현금 자리(CA)에 46단계 방어 묶음 지수(def_curve: 매도 체결일 IEF 50 · 발행어음 50 으로 나눔, IEF 몫은 전날 종가 판단 → 그날 종가 전환, IEF 사기 · 팔기 · 전환 0.05%)를 넣음.',
          '2. **IEF 몫 과세 없음** — 46단계와 같은 단순화(방어 묶음을 한 덩어리로 봄). 46단계 "제가 정한 것 4" 그대로.',
          '3. **경로 위 IEF 추세** = 블록 원래 날짜의 "IEF ≥ 자기 200일선"(53단계와 같음). IEF 상장 · 200일선 생기기 전 날짜(~2003-05)의 블록은 발행어음. 46단계는 IEF 있는 날만 쓴 별도 풀이었지만, 이번엔 A · 고정 배율 선과 같은 경로로 짝지으려고 표준 풀을 씀.',
          '4. **세 시장 같은 날짜 블록**: 나스닥 표준 풀(45단계 시드)의 블록 시작점을 그대로 쓰고, 그 날짜의 S&P500 · 러셀2000 수익을 붙임. HY · 금리 · 공포탐욕(근사) · IEF 는 같은 날짜 값.',
          f"5. **S&P500**: 신호 ^GSPC · 1배 SPY 수정종가 · 2배 = 45단계 합성식(SPY 일수익 × 2 − 차입 · 보수). **러셀2000**: 신호 ^RUT · 1배 IWM 수정종가(상장 2000-05-26 전은 ^RUT 가격 + 연 {RUT_PRE*100:.1f}% 근사) · 2배 합성. ^RUT 는 Yahoo 에서 이번에 받음(1987-09 ~).",
          f"6. **목표 금액**: 그 시장 A 세후 2033 말 분포에서 위에서 224번째 값(1,000경로 중 224개가 그 이상 = 22.4%). 나스닥은 9.58억 그대로. 원금(원금손실 기준) = {eok(PRIN40)} 세 시장 같음.",
          '7. **변동성 판정 분포** = 각 지수 자기 역사 전체(나스닥 1985~ · S&P500 1970~ · 러셀 1987~)의 보유 날 20일 변동성(45단계 실제 자료와 같은 방식). 경로 위에선 경로 시작부터 쌓음(45단계와 같음). K3 는 V2 로 되산 날도 보유 날로 셈(53단계와 같음).',
          '8. **실제 자료 곡선** = 1999-04-01 ~ QQQ 달력 · 1억 거치 · 룰 매매 한쪽 0.05% · 보유 중 1↔2배 교체 0.1%(45단계 lump_var) · 방어 중 46단계 방어 묶음(IEF 비용 포함). 7년 적립 최악 = 47단계 dca_windows(2,000만 + 월말 84번 · 세전). 한 해 최대 낙폭 = 달력 연도 안 고점 대비 최대 하락(전해 말 값에서 시작).',
          '9. **시험 3 의 기준**: 지시문은 "53단계와 같은 기준 그대로" + "모든 이웃에서 원금손실 A+2%p 이내". 판정엔 원금손실 쪽을 쓰고, 53단계 이웃 기준의 다른 한쪽(A 대비 도달 +2%p)도 표에 적음.',
          '10. **K3 의 이웃 값** 은 다시 재지 않음(지시대로 53단계 결과 = 미달 · V2 x=10 원금손실 6.3%).', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE54_sample.md' if SAMPLE else 'STAGE54_confirm.md')
    write_md(OUT, L)
    jser = {'judge': {k: {kk: vv for kk, vv in v.items()} for k, v in J.items()}, 'N': NT,
            'boot': {'|'.join(map(str, k)): v for k, v in S.items() if k[1] != 'line'}, 'line': {m: S[(m, 'line')] for m in MK},
            'hist': {'|'.join(k): v for k, v in HR.items()}, 'neigh': [{**x, 'kv': list(x['kv'])} for x in NBR], 'rand53': RAND, 'test': TEST, 'nb': NB}
    _json.dump(jser, open(BASE_DIR / ('STAGE54_sample.json' if SAMPLE else 'STAGE54_confirm.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(J['K2']['line'])
    print(J['K3']['line'])
    print('시험', npass, '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
