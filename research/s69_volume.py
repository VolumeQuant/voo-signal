# -*- coding: utf-8 -*-
"""69단계. 거래량 신호를 지금 룰에 하나씩 더하기 — 측정만 · 룰 숫자 · 봇 변경 없음.
자료: QQQ 일간 거래량(Yahoo · 분할 반영) + 나스닥100 지수. 거래량은 '직전 50거래일 평균 대비 배수'로 씀.
후보(각각 지금 룰에 하나씩):
  ① 분산일 누적(매도 OR): 분산일 = 나스닥100 −0.2% 이상 하락 AND 거래량 > 전날. 최근 25거래일 중 x일 이상이면 방어. x = 4 5 6 7
  ② 투매 뒤 재매수: 방어 중 나스닥100 하루 −y% 이상 AND 거래량 z배 이상 = 투매일. 그 뒤 w거래일 안에 종가 > 투매일 종가면 재매수(지금 룰 해제보다 먼저여도).
     재매수 뒤에는 43단계 h0 처럼 매도 연속일을 재매수일부터 다시 셈(200일선 밑 15일 · HY 원조건 5일). 지금 룰 방어가 저절로 끝나면 평소대로.
     y = 2 3 4 · z = 1.5 2 3 · w = 5 10 20
  ③ 상승 중 거래량 감소(매도 OR): 50일 신고가 −2% 이내 AND 20일 평균 거래량 ≤ 50일 평균 × v → 방어. v = 0.7 0.8 0.9
엔진 · 판 · 잴 것 · 합격 기준 = 68단계 5) ~ 7) 그대로(eng_d · 블록 252 · 1,000경로 · 같은 시드 · E0 ~ E4).
부트스트랩 경로의 거래량 = 블록 원래 날짜의 '전날 대비 거래량 배율'을 지수 수익률과 같이 이어 붙여 만든 경로(지표는 경로 위에서 다시 계산).
사용: py -3.11 -B s69_volume.py [--sample] [--workers N]"""
import sys
import csv
import random
import json as _json
import datetime as dt
from bisect import bisect_right
from multiprocessing import Pool
from s58b_fx2_isa import *
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d, kr_path
from s24_lib import ma_states_arr, hy_raw_arr
from mahy_lib import confirm_asym, rolling_mean
from s34_lib import CUR7, HYLAG
from s68_multifactor_vote import add_months, spells, quality, real_stats, PEAKS, CRASH, NDX, EXP_R, run_eng, shift_ex

EK = ['E0', 'E1', 'E2', 'E3', 'E4']
XG = [4, 5, 6, 7]
VG = [0.7, 0.8, 0.9]
YG, ZG, WG = [2, 3, 4], [1.5, 2, 3], [5, 10, 20]
_vol = {r['date']: float(r['volume']) for r in csv.DictReader(open(DATA / 'QQQ_volume.csv', encoding='utf-8'))}
VOL = [_vol[d.isoformat()] for d in DS]
VRAT = [VOL[k + 1] / VOL[k] for k in range(N - 1)]          # 블록 풀과 같은 색인(k → k+1)
HYD = R['QQQ'].hy
CELLS = [('rule',)] + [('D', x) for x in XG] + [('C', y, z, w) for y in YG for z in ZG for w in WG] + [('V', v) for v in VG]


# ================================================================ 지표(경로 · 실제 날짜 같은 함수)
def runs(b):
    out, c = [], 0
    for x in b:
        c = c + 1 if x else 0
        out.append(c)
    return out


def feats(close, vol, hy):
    T = len(close)
    ma = rolling_mean(close, 200)
    below = [m is not None and c < m for c, m in zip(close, ma)]
    m_ = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
    hr = hy_raw_arr(hy, CUR7['win'], CUR7['margin'], CUR7['lag'])
    h_ = confirm_asym(hr, CUR7['ne'], CUR7['nx'])
    hr = [False] * HYLAG + hr[:-HYLAG]
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ret = [0.0] + [close[t] / close[t - 1] - 1 for t in range(1, T)]
    a50p = [None] * T                                  # 직전 50거래일 평균(오늘 뺌)
    s = 0.0
    for t in range(T):
        if t >= 50:
            a50p[t] = s / 50
        s += vol[t]
        if t >= 50:
            s -= vol[t - 50]
    vr = [None if a is None else v / a for v, a in zip(vol, a50p)]
    dist = [t > 0 and ret[t] <= -0.002 and vol[t] > vol[t - 1] for t in range(T)]
    dc = []
    s = 0
    for t in range(T):
        s += dist[t]
        if t >= 25:
            s -= dist[t - 25]
        dc.append(s if t >= 24 else 0)
    a20, a50 = rolling_mean(vol, 20), rolling_mean(vol, 50)
    hi50 = [None] * T
    from collections import deque
    dq = deque()
    for t in range(T):
        while dq and close[dq[-1]] <= close[t]:
            dq.pop()
        dq.append(t)
        if dq[0] <= t - 50:
            dq.popleft()
        if t >= 49:
            hi50[t] = close[dq[0]]
    rally = [hi50[t] is not None and a50[t] and close[t] >= 0.98 * hi50[t] for t in range(T)]
    r2050 = [None if (a20[t] is None or a50[t] is None) else a20[t] / a50[t] for t in range(T)]
    return dict(m=m_, h=h_, brun=runs(below), hrun=runs(hr), ret=ret, vr=vr, dc=dc, rally=rally, r2050=r2050, close=close)


def cap_def(F, y, z, w):
    m, h, brun, hrun, close, ret, vr = F['m'], F['h'], F['brun'], F['hrun'], F['close'], F['ret'], F['vr']
    T = len(m)
    out = [False] * T
    ov, e, cap = False, None, None
    early = []
    for t in range(T):
        rule = m[t] or h[t]
        if ov and (not rule or min(brun[t], t - e) >= CUR7['S'] or min(hrun[t], t - e) >= CUR7['ne']):
            ov = False
        if ov:
            continue
        d = rule
        if d:
            if ret[t] <= -y / 100 and vr[t] is not None and vr[t] >= z:
                cap = t
            elif cap is not None and t - cap <= w and close[t] > close[cap]:
                ov, e, cap, d = True, t, None, False
                early.append(t)
        else:
            cap = None
        out[t] = d
    return out, early


def cell_def(c, F):
    rule = [a or b for a, b in zip(F['m'], F['h'])]
    if c[0] == 'rule':
        return rule
    if c[0] == 'D':
        return [r or dc >= c[1] for r, dc in zip(rule, F['dc'])]
    if c[0] == 'V':
        return [r or (ra and rv is not None and rv <= c[1] + 1e-12) for r, ra, rv in zip(rule, F['rally'], F['r2050'])]
    return cap_def(F, *c[1:])[0]


# ================================================================ 부트스트랩
_PP = {}


def path_setup(e, pid):
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, synth(adj, rt, 2)]
    vol = [VOL[0]]
    for j in js:
        for k in range(j, j + BLOCK):
            vol.append(vol[-1] * VRAT[k])
        if len(vol) >= NP:
            break
    F = feats(close, vol[:NP], hy)
    return P, ci, f2, kr, F, close, hy


def task(arg):
    e, pid = arg
    P, ci, f2, kr, F, close, hy = path_setup(e, pid)
    out, cache = {}, {}
    for c in CELLS:
        hs = shift_ex(cell_def(c, F))
        hk = tuple(hs)
        if hk not in cache:
            ev = hs[K0:E33 + 1]
            cache[hk] = run_eng(P, ci, f2, kr, hs) + (1 - sum(ev) / len(ev), sum(1 for a, b in zip(ev, ev[1:]) if a == 1.0 and b == 0.0))
        out[c] = cache[hk]
    if pid < 20:
        out['chk'] = int(shift_ex(cell_def(('rule',), F)) != path_signals(close, hy))
    return (e, pid), out


def rand_task(arg):
    e, pid, c = arg
    P, ci, f2, kr, F, close, hy = path_setup(e, pid)
    hs = shift_ex(cell_def(c, F))
    W0, W1 = K0, len(hs)
    sp = spells([v == 0.0 for v in hs[W0:W1]])
    nsp = len(sp)
    L = round(sum(b - a + 1 for a, b in sp) / nsp) if nsp else 0
    W = W1 - W0
    if nsp * L > W:
        L = W // max(nsp, 1)
    out = []
    for r in range(100):
        rng = random.Random(SEED + 6900 + 100003 * pid + r)
        cuts = sorted(rng.randint(0, W - nsp * L) for _ in range(nsp))
        x = [1.0] * W1
        pos, prev = W0, 0
        for cu in cuts:
            pos += cu - prev
            prev = cu
            for t in range(pos, min(W1, pos + L)):
                x[t] = 0.0
            pos += L
        x[:W0] = hs[:W0]
        out.append(run_eng(P, ci, f2, kr, x)[0])
    return (e, pid, c), out


def runjobs(nw, fn, jobs):
    if nw > 1:
        with Pool(nw) as pool:
            return dict(pool.map(fn, jobs, chunksize=4))
    return dict(fn(j) for j in jobs)


# ================================================================ 이웃 · 고원
def neigh(c):
    if c[0] == 'D':
        i = XG.index(c[1])
        return [('D', XG[j]) for j in (i - 1, i + 1) if 0 <= j < len(XG)]
    if c[0] == 'V':
        i = VG.index(c[1])
        return [('V', VG[j]) for j in (i - 1, i + 1) if 0 <= j < len(VG)]
    out = []
    for d, G_ in enumerate((YG, ZG, WG)):
        i = G_.index(c[1 + d])
        for j in (i - 1, i + 1):
            if 0 <= j < 3:
                x = list(c)
                x[1 + d] = G_[j]
                out.append(tuple(x))
    return out


def interior(c):
    if c[0] == 'D':
        return 0 < XG.index(c[1]) < len(XG) - 1
    if c[0] == 'V':
        return 0 < VG.index(c[1]) < len(VG) - 1
    return all(0 < G_.index(c[1 + d]) < 2 for d, G_ in enumerate((YG, ZG, WG)))


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    # ---------------------------------------------------------------- 실제 날짜
    FR = feats(NDX, VOL, HYD)
    rule_r = cell_def(('rule',), FR)
    ndiff = sum(1 for a, b in zip(rule_r, EXP_R) if a != (b == 0.0))
    RS = {c: real_stats(cell_def(c, FR)) for c in CELLS}
    print('실제 날짜', elapsed(), '지금 룰 다른 날', ndiff)
    blocks()
    BR = runjobs(nw, task, [(e, i) for e in EK for i in range(NB)])
    print('부트스트랩', len(BR), elapsed())

    def agg(e, c):
        rs = [BR[(e, i)][c] for i in range(NB)]
        return {'succ': sum(1 for z in rs if z[0] >= NEED35) / NB, 'below': sum(1 for z in rs if z[0] < PRIN) / NB, 'mdd50': q([z[1] for z in rs], .5),
                'defr': sum(z[2] for z in rs) / NB, 'sells': sum(z[3] for z in rs) / NB}
    AG = {(e, c): agg(e, c) for e in EK for c in CELLS}
    RULE = CELLS[0]
    base = {e: AG[(e, RULE)] for e in EK}
    TEST = [{'what': '경로 신호: 지금 룰 칸 = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0},
            {'what': '실제 날짜: 지수 · HY 를 거래일 달력에 맞춘 지금 룰 = cal(QQQ).exp 다른 날 수(참고 · 지수 달력 차이)', 'got': float(ndiff), 'exp': 0.0, 'tol': 30}]
    if not SAMPLE:
        g65 = _json.load(open(BASE_DIR / 'STAGE65_wife_general.json', encoding='utf-8'))['G']['E0|2|d65']
        TEST.append({'what': 'E0 지금 룰 도달 · 원금손실 = 65단계 d65', 'got': base['E0']['succ'] + base['E0']['below'], 'exp': g65['succ'] + g65['below'], 'tol': 1e-12})
    t_ = [0.0] * 6 + [0.0]
    toy = dict(m=[False, True, True, True, True, True, True, True], h=[False] * 8, brun=[0, 1, 2, 3, 4, 5, 6, 7], hrun=[0] * 8,
               close=[100, 99, 95, 94, 96, 97, 98, 99], ret=[0, -0.01, -0.0404, -0.0105, 0.0213, 0.0104, 0.0103, 0.0102], vr=[1, 1, 2.5, 1, 1, 1, 1, 1])
    td, te = cap_def(toy, 3, 2, 5)
    TEST.append({'what': '손 예시 ②: 색인 2 −4.0% · 2.5배 = 투매일(종가 95) → 색인 4 종가 96 > 95 재매수 신호 · 그 뒤 200일선 밑 새로 세어 15일 전엔 보유', 'got': ''.join('1' if x else '0' for x in td), 'exp': '01110000', 'tol': 0})
    for t in TEST:
        t['ok'] = (t['got'] == t['exp']) if isinstance(t['got'], str) else abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    def better(e, c):
        return AG[(e, c)]['succ'] > base[e]['succ'] + 1e-12 and AG[(e, c)]['below'] <= base[e]['below'] + 1e-12

    def sim(a, b):
        return abs(AG[('E0', a)]['succ'] - AG[('E0', b)]['succ']) <= 0.03 + 1e-12 and abs(AG[('E0', a)]['below'] - AG[('E0', b)]['below']) <= 0.015 + 1e-12
    FAM = {'D': '① 분산일 누적', 'C': '② 투매 뒤 재매수', 'V': '③ 상승 중 거래량 감소'}
    SEL, J = {}, {}
    for f in FAM:
        cs = [c for c in CELLS if c[0] == f]
        pl = [c for c in cs if interior(c) and all(sim(c, x) for x in neigh(c))]
        SEL[f] = max(pl, key=lambda c: (AG[('E0', c)]['succ'], -AG[('E0', c)]['below'])) if pl else None
        for c in cs:
            J[c] = {'j1': AG[('E0', c)]['succ'] >= base['E0']['succ'] + 0.02 - 1e-12 and AG[('E0', c)]['below'] <= base['E0']['below'] + 1e-12,
                    'n2': sum(better(e, c) for e in EK[1:]), 'j3': all(better('E0', x) for x in neigh(c)), 'plateau': c in pl}
            J[c]['j2'] = J[c]['n2'] >= 3
    RJ = [c for c in SEL.values() if c]
    RR = runjobs(nw, rand_task, [('E0', i, c) for c in RJ for i in range(NB)])
    for c in RJ:
        rsucc = [sum(1 for i in range(NB) if RR[('E0', i, c)][r] >= NEED35) / NB for r in range(100)]
        me = AG[('E0', c)]['succ']
        J[c]['rand'] = {'pct': sum(1 for v in rsucc if v < me - 1e-12) / 100, 'p95': q(rsucc, .95), 'med': q(rsucc, .5)}
        J[c]['j4'] = J[c]['rand']['pct'] >= 0.95 - 1e-12
    print('무작위', len(RJ), elapsed())
    PASS = {f: SEL[f] is not None and all(J[SEL[f]][k] for k in ('j1', 'j2', 'j3', 'j4')) for f in FAM}

    # ---------------------------------------------------------------- 원인(68단계 8절 방식)
    rule_q = quality(rule_r)
    CAUSE = {}
    for f in ('D', 'V'):
        c = SEL[f] or [x for x in CELLS if x[0] == f][len([x for x in CELLS if x[0] == f]) // 2]
        add = [(dc >= c[1]) if f == 'D' else (ra and rv is not None and rv <= c[1] + 1e-12) for dc, ra, rv in zip(FR['dc'], FR['rally'], FR['r2050'])]
        qa = quality(add)
        cs = []
        for (ca, cb), p in zip(CRASH, PEAKS):
            i6, i3, ie = bisect_right(DS, add_months(DS[p], -6)) - 1, bisect_right(DS, add_months(DS[p], 3)) - 1, bisect_right(DS, cb) - 1
            if any(add[t] for t in range(i6, i3 + 1)):
                cs.append('제때')
            elif any(add[t] for t in range(i3 + 1, ie + 1)):
                f_ = next(t for t in range(i3 + 1, ie + 1) if add[t])
                cs.append(f"㉮ 늦게({(DS[f_] - DS[p]).days / 30.44:+.0f}개월)")
            else:
                cs.append('㉰ 안 켜짐')
        tags = sorted(set(x[0] for x in cs if x[0] in '㉮㉰') | ({'㉯'} if qa['fa'] > rule_q['fa'] else set()))
        CAUSE[f] = {'cell': c, 'crash': cs, 'fa': qa['fa'], 'n': qa['n'], 'on': qa['on'], 'tags': tags}
    cC = SEL['C'] or ('C', 3, 2, 10)
    _, early = cap_def(FR, *cC[1:])
    rbuy = [t for t in range(1, N) if (rule_r[t - 1] and not rule_r[t])]
    ev = []
    for t in early:
        nxt = next((u for u in rbuy if u > t), N - 1)
        lo = min(NDX[t:nxt + 1])
        ev.append({'d': str(DS[t]), 'gain_days': nxt - t, 'fall': lo / NDX[t] - 1, 'crash': any(a <= DS[t] <= b for a, b in CRASH)})
    nbad = sum(1 for x in ev if x['fall'] <= -0.10)
    tagsC = (['㉰'] if not ev else []) + (['㉯'] if nbad > len(ev) / 2 and ev else []) + (['㉮'] if ev and all(x['gain_days'] <= 10 for x in ev) else [])
    CAUSE['C'] = {'cell': cC, 'early': ev, 'bad': nbad, 'tags': tagsC}

    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"

    def cn(c):
        return {'rule': lambda: '지금 룰', 'D': lambda: f"① x={c[1]}", 'V': lambda: f"③ v={c[1]:g}", 'C': lambda: f"② y={c[1]} z={c[2]:g} w={c[3]}"}[c[0]]()
    b0 = base['E0']
    top = []
    for f, nm in FAM.items():
        c = SEL[f]
        if c is None:
            bc = max([x for x in CELLS if x[0] == f], key=lambda x: AG[('E0', x)]['succ'])
            top.append(f"{nm}: **기각** — 고원 없음(가운데 칸이 이웃과 도달 ±3%p · 원금손실 ±1.5%p 안에 안 듦) · 참고 최고 도달 칸 {cn(bc)} {pc(AG[('E0', bc)]['succ'])} · {pc(AG[('E0', bc)]['below'])} (지금 룰 {pc(b0['succ'])} · {pc(b0['below'])})")
        else:
            j, a0 = J[c], AG[('E0', c)]
            fails = [n_ for k, n_ in (('j1', '①'), ('j2', '②'), ('j3', '③'), ('j4', '④')) if not j[k]]
            top.append(f"{nm}: **{'2차 후보' if PASS[f] else '기각'}** — 고른 칸 {cn(c)} · E0 도달 {pc(a0['succ'])} · 원금손실 {pc(a0['below'])} (지금 룰 {pc(b0['succ'])} · {pc(b0['below'])} · {pp(a0['succ'] - b0['succ'])} · {pp(a0['below'] - b0['below'])})" + (f" · 못 넘은 기준 {' '.join(fails)}" if fails else ''))
    sel_c = SEL['C']
    l43 = ('43단계와 다른 점: 43단계는 재매수 신호를 가격 추세(5/20 골든크로스 · 200일선 위 5일)로 바꿔 **모든 방어**에 적용했고(2배 6칸 전부 기각 · 옛 엔진 M0 51.5 · 8.1 vs 최근접 M2-h1 · M3-h1 도달 51.2 · 원금손실 13.5 · 11.2), '
           '②는 거래량이 확인된 **투매일이 있는 방어에서만** 그 뒤 w일 안 반등 하나로 앞당기고 나머지는 지금 룰 해제 그대로(재매수 뒤 매도 연속일을 다시 세는 것은 43단계 h0 와 같음). '
           + (f"결과: 고른 칸 {cn(sel_c)} 실제 날짜 앞당긴 재매수 {len(ev)}번 · E0 도달 {pp(AG[('E0', sel_c)]['succ'] - b0['succ'])} · 원금손실 {pp(AG[('E0', sel_c)]['below'] - b0['below'])} — 43단계처럼 원금손실이 늘었는지가 같은 갈림길." if sel_c else f"결과: 고원 없음(참고 가운데 칸 {cn(cC)} 앞당긴 재매수 {len(ev)}번)."))
    L_ = ['# 69단계. 거래량 신호를 지금 룰에 더하기 (측정만)', ''] + [f"**{x}**  " for x in top] + ['', l43, '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 E0 ~ E4 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
          '엔진 = `eng_defaults.eng_d`(부부 ISA · 2배 + 룰 · 418660 환율 2배 · F2 · ISA 방어 현금 원화) — 68단계와 같음. 거래량 = QQQ(Yahoo · 2000-03 분할 반영된 값) · 직전 50거래일 평균 대비 배수.', '',
          '## 1. 전 칸 — 부트스트랩 (칸 = 도달 · 원금손실 · E0 은 7년 중 낙폭 중앙도)', '',
          '| 칸 | E0 원래 | E1 닷컴 | E2 금융위기 | E3 코로나 | E4 금리인상 | ① E0 +2%p · 손실 같거나 낮음 | ② E1~E4 | ③ 이웃 | 고원 |', '|---|---|---|---|---|---|---|---|---|---|']
    for c in CELLS:
        a0 = AG[('E0', c)]
        row = f"| {cn(c)}{' ★' if c in RJ else ''} | {pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}% | " + ' | '.join(f"{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}" for e in EK[1:])
        if c == RULE:
            L_.append(f"| **지금 룰** | **{pc(a0['succ'])} · {pc(a0['below'])} · {a0['mdd50']*100:.0f}%** | " + ' | '.join(f"**{pc(AG[(e, c)]['succ'])} · {pc(AG[(e, c)]['below'])}**" for e in EK[1:]) + ' | 기준 | | | |')
        else:
            j = J[c]
            L_.append(row + f" | {'O' if j['j1'] else 'X'} ({pp(a0['succ'] - b0['succ'])} · {pp(a0['below'] - b0['below'])}) | {'O' if j['j2'] else 'X'} ({j['n2']}/4) | {'O' if j['j3'] else 'X'} | {'안' if j['plateau'] else ''} |")
    L_ += ['', '★ = 고원 가운데로 고른 칸(후보마다 하나).', '', '## 2. 전 칸 — 실제 날짜 1999-04 ~ (나스닥100 2배 · 세전 · 적립 없음 · 체결 다음 날 · 매매비용 0.1%)', '',
           '| 칸 | 방어 기간 | 매도 횟수 | 헛경보(재매수가 > 매도가) | 큰 하락 계좌 낙폭 2000-03~2002-10 / 2007-10~2009-03 / 2021-11~2022-10 | 연복리 | 부트스트랩 7년 방어 비율 · 매도(E0 평균) |', '|---|---|---|---|---|---|---|']
    for c in CELLS:
        r = RS[c]
        L_.append(f"| {cn(c)} | {r['def']*100:.0f}% | {r['sells']} | {r['fa']} | {' / '.join(f'{x*100:.0f}%' for x in r['dd'])} | {r['cagr']*100:.1f}% | {AG[('E0', c)]['defr']*100:.0f}% · {AG[('E0', c)]['sells']:.1f} |")
    L_ += ['', '## 3. 판정 (68단계 7절 기준 그대로 · 넷 다 통과해야 2차 후보)', '', '| 후보 | 고른 칸 | ① | ② | ③ 이웃 | ④ 무작위 100개 | 결과 |', '|---|---|---|---|---|---|---|']
    for f, nm in FAM.items():
        c = SEL[f]
        if c is None:
            L_.append(f"| {nm} | 고원 없음 | — | — | — | — | 기각 |")
            continue
        j = J[c]
        L_.append(f"| {nm} | {cn(c)} | {'O' if j['j1'] else 'X'} | {'O' if j['j2'] else 'X'} ({j['n2']}/4) | {'O' if j['j3'] else 'X'} ({' '.join(cn(x) + ('O' if better('E0', x) else 'X') for x in neigh(c))}) | {'O' if j['j4'] else 'X'} (가짜보다 높은 비율 {j['rand']['pct']*100:.0f}% · 가짜 중앙 {pc(j['rand']['med'])} · 상위 5% 선 {pc(j['rand']['p95'])}) | {'**2차 후보**' if PASS[f] else '기각'} |")
    L_ += ['', '## 4. 원인 (68단계 8절 방식 · 2차 후보가 아닌 후보만)', '']
    for f in ('D', 'V'):
        if PASS[f]:
            continue
        cz = CAUSE[f]
        L_.append(f"- {FAM[f]} ({cn(cz['cell'])}{' · 고원 없어 가운데 칸으로 봄' if SEL[f] is None else ''} · 더해진 신호 단독): 큰 하락 2000-03 {cz['crash'][0]} · 2007-10 {cz['crash'][1]} · 2021-11 {cz['crash'][2]} · 켜짐 {cz['n']}번 · 켜진 비율 {cz['on']*100:.0f}% · 헛경보 {cz['fa']}번(지금 룰 {rule_q['fa']}번) → **{' · '.join(cz['tags']) or '해당 없음'}**")
    if not PASS['C']:
        cz = CAUSE['C']
        L_.append(f"- {FAM['C']} ({cn(cz['cell'])}{' · 고원 없어 가운데 칸으로 봄' if SEL['C'] is None else ''}): 실제 날짜 앞당긴 재매수 {len(cz['early'])}번 · 그 뒤 지금 룰 재매수일까지 나스닥100이 재매수 가격보다 −10% 넘게 더 빠진 것 {cz['bad']}번 → **{' · '.join(cz['tags']) or '해당 없음'}** (재매수 쪽이라 ㉯ = 너무 이른 재매수가 절반 넘음 · ㉮ = 앞당긴 날이 모두 10거래일 이하 · ㉰ = 한 번도 안 남)")
        for x in cz['early']:
            L_.append(f"  - {x['d']}: 지금 룰 재매수보다 {x['gain_days']}거래일 앞 · 그 사이 최저 {x['fall']*100:+.0f}%{' · 큰 하락 구간 안' if x['crash'] else ''}")
    L_ += ['', '2차 시도는 사용자 승인 뒤에 함.', '', '## 제가 정한 것', '',
           '1. **고원** = 후보 격자의 가운데 칸(모든 축에서 끝 칸이 아님) 중 이웃 칸 모두와 E0 도달 ±3%p · 원금손실 ±1.5%p 안(62단계 고원 폭)인 칸. 여럿이면 도달이 높은 칸. ① 은 x = 5 · 6, ③ 은 v = 0.8, ② 는 y=3 · z=2 · w=10 만 가운데 칸.',
           '2. **거래량 배수** = 오늘 거래량 ÷ 직전 50거래일(오늘 뺌) 평균. ③ 의 20일 · 50일 평균은 오늘 포함. 50일 신고가 = 오늘 포함 50거래일 최고 종가.',
           '3. **② 재매수 뒤**: 43단계 h0 처럼 매도 연속일을 재매수 신호일부터 다시 셈(200일선 밑 15일 · HY 원조건 5일이 새로 차면 다시 방어). 지금 룰 방어가 그 전에 저절로 끝나면 평소대로. 투매일이 또 나오면 가장 최근 투매일 기준.',
           '4. **① · ③ 해제**: 지시에 해제 조건이 없어 조건이 풀리는 날 바로 풀림(지금 룰 다리가 켜져 있으면 그대로 방어).',
           '5. **부트스트랩 거래량 경로**: 블록 원래 날짜의 전날 대비 거래량 배율을 지수 수익률과 같은 자리에 이어 붙임(블록 이음새 하루는 원래 날짜의 배율).',
           '6. **실제 날짜 성적**의 지금 룰은 지수 · HY 를 거래일 달력에 맞춰 다시 계산(경로와 같은 함수) — 공식 실제 신호(cal)와 다른 날 수를 시험 표에 적음.',
           '7. 판정 · 무작위 비교 · 헛경보 정의는 68단계 \'제가 정한 것\' 2 · 3 · 8 그대로.', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE69_sample.md' if SAMPLE else 'STAGE69_volume.md'), L_)
    ck = lambda c: '|'.join(str(x) for x in c)
    _json.dump({'summary': top, 'l43': l43, 'sel': {f: (ck(c) if c else None) for f, c in SEL.items()}, 'pass': PASS,
                'boot': {f"{e}|{ck(c)}": v for (e, c), v in AG.items()}, 'real': {ck(c): v for c, v in RS.items()},
                'judge': {ck(c): v for c, v in J.items()}, 'cause': {f: dict(v, cell=ck(v['cell'])) for f, v in CAUSE.items()}, 'test': TEST},
               open(BASE_DIR / ('STAGE69_sample.json' if SAMPLE else 'STAGE69_volume.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for x in top:
        print(x)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print('끝', elapsed())
