# -*- coding: utf-8 -*-
"""8단계. MA 기간 스윕 — 고원 탐색 + 표본 안정성(전 기간 vs 2011-09~) -> STAGE8_MA_SWEEP.md
고정: 확인 15/15 · HY leg(126일 저점 +1.0%p, 5/20일) · 신호 지수 ^GSPC/^NDX 종가 · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)
격자: MA {50,100,150,200,250,300} (단조면 {400} 또는 {20} 추가). 최선 기간 ≠ 200 이면 그 기간에서 N/N {10,15,20} 재측정."""
import datetime as dt
import json
import math
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1)}
W2011 = D(2011, 9, 1)
WINDOWS = [('전 기간', None), ('2011-09~', W2011)]
SYMS = ['SPY', 'QQQ']
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
CACHE = {}


def regime_of(d):
    for name, a, b in SLOW + FAST:
        if a <= d <= b:
            return name
    return '강세장'


def run(sym, period, S=15, B=15, start=None):
    start = start or FULL[sym]
    key = (sym, period, S, B, start)
    if key in CACHE:
        return CACHE[key]
    idx_dates, idx_close = sig_for(sig, sym)
    ds, adj = A_[sym].slice(start)
    ma = rolling_mean(idx_close, period)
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
    # 구간 분해 (log 초과 vs B&H)
    contrib = {'느린': 0.0, '빠른': 0.0, '강세장': 0.0}
    for k in range(1, len(ds)):
        le = math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
        r = regime_of(ds[k])
        contrib['느린' if r.startswith('느린') else ('빠른' if r.startswith('빠른') else '강세장')] += le
    # 허위 경보
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    bull = []
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        if b is None:
            continue
        i0, i1 = pos[sl[0]], pos[b[0]]
        tag = '강세장'
        for name, a, bb in SLOW:
            if sl[0] <= bb and ds[i1] >= a:
                tag = name
        if tag == '강세장':
            for name, a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and ds[i1] >= a:
                    tag = name
        if tag == '강세장':
            bull.append(adj[i1] / adj[i0] - 1)
    bull_cost = math.exp(sum(math.log(1 + c) for c in bull)) - 1 if bull else 0.0
    r = {'m': metrics(ds, eq), 'mc': metrics(ds, eqc), 'tr': tr, 'n_def': n_round_trips(tr), 'contrib': contrib, 'bull_n': len(bull), 'bull_cost': bull_cost}
    CACHE[key] = r
    return r


def shape(cs):
    rng = max(cs) - min(cs)
    if rng <= 0.05 + 1e-9:
        return '고원'
    inc = all(cs[i + 1] >= cs[i] for i in range(len(cs) - 1))
    dec = all(cs[i + 1] <= cs[i] for i in range(len(cs) - 1))
    if inc or dec:
        return '단조(' + ('클수록 좋음' if inc else '작을수록 좋음') + ')'
    imax = cs.index(max(cs))
    nb = [cs[j] for j in (imax - 1, imax + 1) if 0 <= j < len(cs)]
    if nb and all(max(cs) - v >= 0.05 - 1e-9 for v in nb):
        return '봉우리'
    return '혼합(봉우리 취급)'


PERIODS = [50, 100, 150, 200, 250, 300]
HEAD = ('| MA | SPY CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | QQQ CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | 비용 반영 Calmar SPY / QQQ |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')


def table(periods, start, label_fn=lambda p: f"MA{p}", S=15, B=15):
    lines = [HEAD]
    for p in periods:
        cells = []
        for sym in SYMS:
            r = run(sym, p, S, B, start)
            m = r['m']
            cells.append(f"{m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {m['uw_years']:.1f}년 | {r['n_def']}")
        lab = label_fn(p)
        if p == 200 and S == 15 and B == 15:
            lab = f"**{lab} (기존)**"
        lines.append(f"| {lab} | " + ' | '.join(cells) + f" | {run('SPY', p, S, B, start)['mc']['calmar']:.2f} / {run('QQQ', p, S, B, start)['mc']['calmar']:.2f} |")
    return lines


def shapes_for(periods, start):
    out = {}
    for sym in SYMS:
        cs = [run(sym, p, 15, 15, start)['m']['calmar'] for p in periods]
        out[sym] = (shape(cs), periods[cs.index(max(cs))], cs)
    return out


L = ['# 8단계. MA 기간 스윕 — 고원 탐색 + 표본 안정성 (전 기간 vs 2011-09~)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = 확인 15/15 · HY leg · 신호 지수 ^GSPC/^NDX 종가 · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)", '',
     '판독: 고원(최대·최소 차 ≤0.05) / 단조(최선이 경계 → 그 방향 확장) / 봉우리(최대점 양옆 모두 0.05 이상 낮음) / 혼합(= 봉우리 취급, 채택 불가). SPY·QQQ 둘 다, **그리고 두 구간(전 기간 · 2011-09~) 모두** 같은 자리가 고원이어야 믿는다.',
     '채택 기준: ① 전 기간 Calmar > MA200 SPY·QQQ 둘 다 ② 전 기간 MDD ≤ MA200 × 1.2 ③ 고원 위(봉우리·혼합 불가), 두 구간 모두 ④ 왕복 0.1% 비용 반영 ① 유지.', '']

# 단조 확장 여부 (전 기간 기준)
periods = list(PERIODS)
sh_full = shapes_for(periods, None)
ext = []
if any('클수록' in v[0] for v in sh_full.values()):
    ext.append(400)
if any('작을수록' in v[0] for v in sh_full.values()):
    ext.append(20)
if ext:
    periods = sorted(periods + ext)
    sh_full = shapes_for(periods, None)
sh_2011 = shapes_for(periods, W2011)

for wname, start in WINDOWS:
    L += [f"## MA 기간 × {wname}" + (f" (확장 {ext} 포함)" if ext else ''), ''] + table(periods, start) + ['']
    sh = sh_full if start is None else sh_2011
    for sym in SYMS:
        s, best, cs = sh[sym]
        i200 = periods.index(200)
        L.append(f"- {sym} {wname} Calmar: {' → '.join(f'{p}: {c:.2f}' for p, c in zip(periods, cs))} → **{s}** (최선 MA{best}) · 200 은 최대 대비 {cs[i200]-max(cs):+.2f}")
    L.append('')

# 나란히 요약
L += ['## 두 구간 나란히 — Calmar 와 최선 기간', '', '| MA | SPY 전 기간 | SPY 2011-09~ | QQQ 전 기간 | QQQ 2011-09~ |', '|---|---|---|---|---|']
for p in periods:
    cells = [f"{run(sym, p, 15, 15, st)['m']['calmar']:.2f}" for sym in SYMS for st in (None, W2011)]
    L.append(f"| {'**200**' if p == 200 else p} | " + ' | '.join(cells) + ' |')
L.append('')
L.append('| 자산 | 전 기간 판정 (최선) | 2011-09~ 판정 (최선) | 같은 자리? |')
L.append('|---|---|---|---|')
stable = {}
for sym in SYMS:
    a, b = sh_full[sym], sh_2011[sym]
    same = (a[1] == b[1])
    stable[sym] = same and a[0] == '고원' and b[0] == '고원'
    L.append(f"| {sym} | {a[0]} (MA{a[1]}) | {b[0]} (MA{b[1]}) | {'최선 같음' if same else '**최선 다름**'}{' · 둘 다 고원' if a[0] == b[0] == '고원' else ''} |")
L.append('')

# 구간 분해 (전 기간)
L += ['## 기간별 구간 분해 (전 기간, 2단계 정의) — log 초과수익 %p vs B&H · 강세장 허위 경보', '',
      '| MA | SPY 느린 약세장 | 빠른 폭락 | 강세장 | 허위 경보 건수 / 복리 비용 | QQQ 느린 약세장 | 빠른 폭락 | 강세장 | 허위 경보 건수 / 복리 비용 |', '|---|---|---|---|---|---|---|---|---|']
for p in periods:
    cells = []
    for sym in SYMS:
        r = run(sym, p)
        c = r['contrib']
        cells.append(f"{c['느린']*100:+.0f} | {c['빠른']*100:+.0f} | {c['강세장']*100:+.0f} | {r['bull_n']} / {r['bull_cost']*100:+.0f}%")
    L.append(f"| {'**200**' if p == 200 else p} | " + ' | '.join(cells) + ' |')
L.append('')

# 최선 기간 ≠ 200 이면 N/N 재측정
avgc = lambda p: (run('SPY', p)['m']['calmar'] + run('QQQ', p)['m']['calmar']) / 2
best_full = max(periods, key=avgc)
if best_full != 200:
    L += [f"## 최선 기간 MA{best_full}(양자산 평균 Calmar, 전 기간) 에서 확인일수 N/N {{10, 15, 20}} 재측정 (7단계 1축 부분)", '']
    for wname, start in WINDOWS:
        L += [f"**{wname}**", ''] + table([best_full] * 3, start, S=15, B=15)[:1]
        L.pop()  # placeholder 제거
        lines = [HEAD]
        for n in (10, 15, 20):
            cells = []
            for sym in SYMS:
                r = run(sym, best_full, n, n, start)
                m = r['m']
                cells.append(f"{m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {m['uw_years']:.1f}년 | {r['n_def']}")
            lines.append(f"| MA{best_full} N={n}/{n} | " + ' | '.join(cells) + f" | {run('SPY', best_full, n, n, start)['mc']['calmar']:.2f} / {run('QQQ', best_full, n, n, start)['mc']['calmar']:.2f} |")
        L += lines + ['']
else:
    L += ['## 확인일수 재측정 — 생략 (양자산 평균 Calmar 최선 기간 = 200)', '']

# 채택 기준
base = {sym: run(sym, 200) for sym in SYMS}
L += ['## 채택 기준 판정 (200 외 모든 기간)', '', '| MA | SPY Calmar | QQQ Calmar | ① | ② | ③ 두 구간·두 자산 고원 | ④ 비용 반영 ① | 결과 |', '|---|---|---|---|---|---|---|---|']
cands = []
for p in periods:
    if p == 200:
        continue
    rs = {sym: run(sym, p) for sym in SYMS}
    p1 = all(rs[s]['m']['calmar'] > base[s]['m']['calmar'] + 1e-12 for s in SYMS)
    p2 = all(rs[s]['m']['mdd'] >= base[s]['m']['mdd'] * 1.2 - 1e-12 for s in SYMS)
    p3 = all(sh_full[s][0] == '고원' and sh_2011[s][0] == '고원' for s in SYMS)
    p4 = all(rs[s]['mc']['calmar'] > base[s]['mc']['calmar'] + 1e-12 for s in SYMS)
    ok = p1 and p2 and p3 and p4
    if ok:
        cands.append(p)
    L.append(f"| {p} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} | {'O' if p4 else 'X'} | {'**채택 후보**' if ok else '—'} |")
L.append('')
L.append(f"채택 후보: {cands if cands else '없음'}")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE8_MA_SWEEP.md', L)
json.dump({'periods': periods, 'ext': ext, 'shape_full': {k: v[:2] for k, v in sh_full.items()}, 'shape_2011': {k: v[:2] for k, v in sh_2011.items()},
           'best_full_avg': best_full, 'candidates': cands}, open(__import__('mahy_lib').BASE / 'stage8_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
