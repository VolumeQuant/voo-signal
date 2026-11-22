# -*- coding: utf-8 -*-
"""7단계. MA leg 확인일수 스윕 — 고원 탐색 (한 축씩) -> STAGE7_CONFIRM_SWEEP.md
고정: MA200 · HY leg(126일 저점 +1.0%p, 5일/20일) · SPY 1997-07~ · QQQ 1999-04~ · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)
1축 N/N {1,5,10,15,20,30} (단조면 {45,60} 추가) · 2축 S/15 {1,5,15,30} · 3축 15/B {5,15,30,60} · 4축 조건부 상호작용"""
import datetime as dt
import json
import math
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
DELAY = [('2009', D(2007, 10, 1), D(2009, 3, 31)), ('2020', D(2020, 2, 1), D(2020, 4, 30)), ('2023', D(2022, 1, 1), D(2022, 12, 31))]
CACHE = {}


def run(sym, S, B):
    key = (sym, S, B)
    if key in CACHE:
        return CACHE[key]
    start = dict(ASSETS)[sym]
    idx_dates, idx_close = sig_for(sig, sym)
    ds, adj = A_[sym].slice(start)
    ma = rolling_mean(idx_close, MA_PERIOD)
    dsi, below = [], []
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        dsi.append(d)
        below.append(c < m)
    st = confirm_asym(below, S, B)
    ma_def = ffill_lookup(dict(zip(dsi, st)), ds, False)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    eps = []
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0, i1 = pos[sl[0]], pos[b[0]] if b else len(ds) - 1
        tag = '강세장'
        for name, a, bb in SLOW:
            if sl[0] <= bb and ds[i1] >= a:
                tag = name
        if tag == '강세장':
            for name, a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and ds[i1] >= a:
                    tag = name
        eps.append({'i0': i0, 'i1': i1, 'open': b is None, 'tag': tag, 'cost': adj[i1] / adj[i0] - 1})
    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    bull_cost = math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1 if bull else 0.0
    delay = {}
    for name, a, bb in DELAY:
        cand = [e for e in eps if ds[e['i0']] <= bb and ds[e['i1']] >= a]
        if not cand:
            delay[name] = None
            continue
        e = max(cand, key=lambda x: x['i1'] - x['i0'])
        seg = adj[e['i0']:e['i1'] + 1]
        k = seg.index(min(seg)) + e['i0']
        delay[name] = {'bottom': ds[k], 'reentry': ds[e['i1']], 'days': e['i1'] - k, 'missed': adj[e['i1']] / adj[k] - 1}
    r = {'m': metrics(ds, eq), 'mc': metrics(ds, eqc), 'tr': tr, 'n_def': n_round_trips(tr), 'eps': eps,
         'bull_n': len(bull), 'bull_cost': bull_cost, 'bull_days': (sum(e['i1'] - e['i0'] for e in bull) / len(bull)) if bull else 0, 'delay': delay}
    CACHE[key] = r
    return r


def shape(cs):
    """cs = Calmar 리스트(축 순서). -> 판정 문자열"""
    rng = max(cs) - min(cs)
    if rng <= 0.05 + 1e-9:
        return '고원'
    inc = all(cs[i + 1] >= cs[i] for i in range(len(cs) - 1))
    dec = all(cs[i + 1] <= cs[i] for i in range(len(cs) - 1))
    if inc or dec:
        return '단조(' + ('값이 클수록 좋음' if inc else '값이 작을수록 좋음') + ')'
    imax = cs.index(max(cs))
    nb = [cs[j] for j in (imax - 1, imax + 1) if 0 <= j < len(cs)]
    if nb and all(max(cs) - v >= 0.05 - 1e-9 for v in nb):
        return '봉우리'
    return '혼합(고원·단조·봉우리 어디에도 안 맞음)'


BASE = {sym: run(sym, 15, 15) for sym, _ in ASSETS}
L = ['# 7단계. MA leg 확인일수 스윕 — 고원 탐색 (한 축씩)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = MA200 · HY leg(126일 저점 +1.0%p, 5/20일) · SPY 1997-07~ · QQQ 1999-04~ · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)", '',
     '판독 기준: 값별 Calmar 를 축 순서로 놓고 — **고원** = 최대·최소 차 ≤0.05 / **단조** = 한 방향으로 계속(최선이 경계) / **봉우리** = 최대점 양옆이 모두 0.05 이상 낮음(우연) / 셋 다 아니면 **혼합** 으로 따로 표기. SPY·QQQ 둘 다 같은 판정이어야 채택.',
     '채택 기준: ① Calmar > 기존(15/15) SPY·QQQ 둘 다 ② MDD ≤ 기존 × 1.2 ③ 고원 위(봉우리 불가) ④ 왕복 0.1% 비용 반영 Calmar 도 ① 유지.', '',
     f"기존 룰 15/15: SPY {BASE['SPY']['m']['cagr']*100:.2f}% / {BASE['SPY']['m']['mdd']*100:.1f}% / Calmar {BASE['SPY']['m']['calmar']:.2f} (비용 반영 {BASE['SPY']['mc']['calmar']:.2f}) · QQQ {BASE['QQQ']['m']['cagr']*100:.2f}% / {BASE['QQQ']['m']['mdd']*100:.1f}% / {BASE['QQQ']['m']['calmar']:.2f} (비용 반영 {BASE['QQQ']['mc']['calmar']:.2f})", '']

HEAD = ('| 값 | SPY CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | QQQ CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | 비용 반영 Calmar SPY / QQQ |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')


def row(label, rs, mark=False):
    cells = []
    for sym, _ in ASSETS:
        r = rs[sym]
        m = r['m']
        cells.append(f"{m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {m['uw_years']:.1f}년 | {r['n_def']}")
    lab = f"**{label} (기존)**" if mark else label
    return f"| {lab} | " + ' | '.join(cells) + f" | {rs['SPY']['mc']['calmar']:.2f} / {rs['QQQ']['mc']['calmar']:.2f} |"


def axis_table(title, points, label_fn):
    """points: list of (label, S, B). -> (lines, shapes dict, results dict)"""
    lines = [f"## {title}", '', HEAD]
    res = {}
    for lab, S, B in points:
        rs = {sym: run(sym, S, B) for sym, _ in ASSETS}
        res[lab] = rs
        lines.append(row(label_fn(lab), rs, mark=(S == 15 and B == 15)))
    shapes = {}
    lines.append('')
    for sym, _ in ASSETS:
        cs = [res[lab][sym]['m']['calmar'] for lab, _, _ in points]
        shapes[sym] = shape(cs)
        best = max(range(len(cs)), key=lambda i: cs[i])
        base_i = next((i for i, (lab, S, B) in enumerate(points) if S == 15 and B == 15), None)
        base_txt = f" · 15 는 최대 대비 {cs[base_i]-cs[best]:+.2f}" if base_i is not None else ''
        lines.append(f"- {sym} Calmar 순서: {' → '.join(f'{lab}: {c:.2f}' for (lab, _, _), c in zip(points, cs))} → **{shapes[sym]}** (최선 {points[best][0]}){base_txt}")
    lines.append('')
    return lines, shapes, res


# ---- 1축
pts1 = [(str(n), n, n) for n in (1, 5, 10, 15, 20, 30)]
lines, sh1, res1 = axis_table('1축. 매도·매수 확인일수 같이 (N/N)', pts1, lambda l: f"N={l}")
L += lines
ext_note = ''
if any(s.startswith('단조') for s in sh1.values()):
    # 큰 값 방향 단조인 자산이 있으면 45·60 추가
    if any('클수록' in s for s in sh1.values()):
        pts1x = pts1 + [(str(n), n, n) for n in (45, 60)]
        lines, sh1x, res1x = axis_table('1축 확장. N/N 에 {45, 60} 추가 (단조 규칙)', pts1x, lambda l: f"N={l}")
        L += lines
        sh1, res1, pts1 = sh1x, res1x, pts1x
        ext_note = ' (45·60 확장 뒤 재판정)'
    else:
        L += ['1축 단조 방향이 "작을수록 좋음"(최선 N=1) → 1 아래로는 확장 불가(0 = 확인 없음 = N=1 과 동일). 확장 생략.', '']
L.append(f"**1축 판정{ext_note}: SPY {sh1['SPY']} · QQQ {sh1['QQQ']}**")
L.append('')

# ---- 2축
pts2 = [(str(s), s, 15) for s in (1, 5, 15, 30)]
lines, sh2, res2 = axis_table('2축. 매도 확인만 (S/15, 매수 15 고정)', pts2, lambda l: f"S={l}/15")
L += lines
L += ['### 2축 — 강세장 허위 경보(2단계 구간 정의) 건수 · 비용', '', '| S | SPY 허위 경보 건수 | 평균 방어일 | 복리 비용 | 느린·빠른 방어 수 | QQQ 허위 경보 건수 | 평균 방어일 | 복리 비용 | 느린·빠른 방어 수 |', '|---|---|---|---|---|---|---|---|---|']
for lab, S, B in pts2:
    cells = []
    for sym, _ in ASSETS:
        r = res2[lab][sym]
        other = sum(1 for e in r['eps'] if e['tag'] != '강세장')
        cells.append(f"{r['bull_n']} | {r['bull_days']:.0f} | {r['bull_cost']*100:+.1f}% | {other}")
    L.append(f"| {S} | " + ' | '.join(cells) + ' |')
L.append('')
L.append(f"**2축 판정: SPY {sh2['SPY']} · QQQ {sh2['QQQ']}**")
L.append('')

# ---- 3축
pts3 = [(str(b), 15, b) for b in (5, 15, 30, 60)]
lines, sh3, res3 = axis_table('3축. 매수 확인만 (15/B, 매도 15 고정)', pts3, lambda l: f"15/B={l}")
L += lines
L += ['### 3축 — 반등 초입 놓친 비용 (바닥일 → 재진입일 B&H 수익 · 거래일)', '', '| B | SPY 2009 | SPY 2020 | SPY 2023 | QQQ 2009 | QQQ 2020 | QQQ 2023 |', '|---|---|---|---|---|---|---|']
for lab, S, B in pts3:
    cells = []
    for sym, _ in ASSETS:
        for name, _, _ in DELAY:
            dl = res3[lab][sym]['delay'][name]
            cells.append('—' if dl is None else f"{dl['missed']*100:+.1f}% ({dl['days']}일, 재진입 {dl['reentry']})")
    L.append(f"| {B} | " + ' | '.join(cells) + ' |')
L.append('')
L.append(f"**3축 판정: SPY {sh3['SPY']} · QQQ {sh3['QQQ']}**")
L.append('')

# ---- 4축 (조건부)
need4 = any(sh2[sym] != '고원' and sh3[sym] != '고원' for sym, _ in ASSETS)
if need4:
    avgc = lambda res, lab: (res[lab]['SPY']['m']['calmar'] + res[lab]['QQQ']['m']['calmar']) / 2
    Sv = [1, 5, 15, 30]
    Bv = [5, 15, 30, 60]
    Sb = max(Sv, key=lambda s: avgc(res2, str(s)))
    Bb = max(Bv, key=lambda b: avgc(res3, str(b)))
    if (Sb, Bb) == (15, 15):
        need4 = False
        L += [f"## 4. 상호작용 확인 — 조건 충족(2·3축 비(非)고원)이나 2축 최선 S={Sb} · 3축 최선 B={Bb}(양자산 평균 Calmar 기준) = 기존 룰 15/15 자체. 인접 4룰(5/15 · 30/15 · 15/5 · 15/30)은 2·3축 표에 이미 있음 → 추가 측정 없음.", '']
        res4 = {}
if need4:
    pts4 = [(f"{Sb}/{Bb}", Sb, Bb)]
    iS, iB = Sv.index(Sb), Bv.index(Bb)
    for j in (iS - 1, iS + 1):
        if 0 <= j < len(Sv):
            pts4.append((f"{Sv[j]}/{Bb}", Sv[j], Bb))
    for j in (iB - 1, iB + 1):
        if 0 <= j < len(Bv):
            pts4.append((f"{Sb}/{Bv[j]}", Sb, Bv[j]))
    pts4.append(('15/15', 15, 15))
    lines, sh4, res4 = axis_table(f"4. 상호작용 — 2축 최선 S={Sb} × 3축 최선 B={Bb} + 인접 4룰 (+ 기존 15/15)", pts4, lambda l: l)
    L += lines
    comb = res4[f"{Sb}/{Bb}"]
    L.append(f"조합 {Sb}/{Bb} Calmar SPY {comb['SPY']['m']['calmar']:.2f} / QQQ {comb['QQQ']['m']['calmar']:.2f} vs 2축 단독 S={Sb}/15: {res2[str(Sb)]['SPY']['m']['calmar']:.2f} / {res2[str(Sb)]['QQQ']['m']['calmar']:.2f} · 3축 단독 15/B={Bb}: {res3[str(Bb)]['SPY']['m']['calmar']:.2f} / {res3[str(Bb)]['QQQ']['m']['calmar']:.2f}")
    L.append('')
elif not any(line.startswith('## 4.') for line in L):
    L += ['## 4. 상호작용 확인 — 생략 (어느 자산도 2축·3축이 동시에 비(非)고원이 아님)', '']
    res4 = {}

# ---- 채택 기준
L += ['## 채택 기준 판정 (15/15 외 모든 측정점)', '', '| 점 | SPY Calmar | QQQ Calmar | ① | ② | ③ 고원 위 | ④ 비용 반영 ① | 결과 |', '|---|---|---|---|---|---|---|---|']
all_pts = {}
for lab, S, B in pts1 + pts2 + pts3:
    all_pts[(S, B)] = {sym: run(sym, S, B) for sym, _ in ASSETS}
for lab, S, B in [p for p in (pts4 if need4 else [])]:
    all_pts[(S, B)] = {sym: run(sym, S, B) for sym, _ in ASSETS}
shape_of_point = {}
for pts, sh in ((pts1, sh1), (pts2, sh2), (pts3, sh3)):
    for lab, S, B in pts:
        shape_of_point.setdefault((S, B), []).append((sh['SPY'], sh['QQQ']))
cands = []
for (S, B), rs in sorted(all_pts.items()):
    if (S, B) == (15, 15):
        continue
    p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s, _ in ASSETS)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s, _ in ASSETS)
    shp = shape_of_point.get((S, B), [])
    p3 = bool(shp) and all(a != '봉우리' and b != '봉우리' and a == b for a, b in shp)
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s, _ in ASSETS)
    ok = p1 and p2 and p3 and p4
    if ok:
        cands.append((S, B))
    shp_txt = ' / '.join(f"{a}·{b}" for a, b in shp) if shp else '(4축 점 — 축 모양 없음)'
    L.append(f"| {S}/{B} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} {shp_txt} | {'O' if p4 else 'X'} | {'**채택 후보**' if ok else '—'} |")
L.append('')
L.append(f"채택 후보: {', '.join(f'{s}/{b}' for s, b in cands) if cands else '없음'}")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(BASE_DIR := __import__('mahy_lib').BASE / 'STAGE7_CONFIRM_SWEEP.md', L)
json.dump({'shapes': {'axis1': sh1, 'axis2': sh2, 'axis3': sh3}, 'need4': need4, 'candidates': cands},
          open(__import__('mahy_lib').BASE / 'stage7_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
