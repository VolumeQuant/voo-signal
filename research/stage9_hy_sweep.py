# -*- coding: utf-8 -*-
"""9단계. HY leg 스윕 (한 축씩 · 전 기간 vs 2011-09~ · 고원 판독) -> STAGE9_HY_SWEEP.md + synth_block.md(1~9 종합)
고정: MA200 · 확인 15/15. 기본 HY = 저점 창 126일 · 마진 +1.0%p · 지속 5일 · 해제 20일.
1축 마진 {0.5,0.75,1.0,1.25,1.5,2.0} · 2축 지속 {1,3,5,10,20} · 3축 창 {63,126,252} · 4축 해제 {5,10,20,40}. 단조면 한 점 확장."""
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
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
SURV = {'2011': (D(2011, 5, 1), D(2011, 10, 31)), '2020': (D(2020, 2, 1), D(2020, 4, 30))}   # 2011 은 6/21 발동을 포함하도록 5월부터
BASE_P = dict(period=200, S=15, B=15, margin=1.0, ne=5, nx=20, win=126)
HY_CACHE, MA_CACHE, CACHE = {}, {}, {}


def hy_map(margin, ne, nx, win):
    key = (margin, ne, nx, win)
    if key not in HY_CACHE:
        hs = hy_states(hd, hv, margin=margin, win=win, ne=ne, nx=nx)
        HY_CACHE[key] = {d: v[1] for d, v in hs.items()}
    return HY_CACHE[key]


def ma_info(sym, period, S, B):
    key = (sym, period, S, B)
    if key not in MA_CACHE:
        idx_dates, idx_close = sig_for(sig, sym)
        ma = rolling_mean(idx_close, period)
        dsi, below, gap = [], [], []
        for d, c, m in zip(idx_dates, idx_close, ma):
            if m is None:
                continue
            dsi.append(d)
            below.append(c < m)
            gap.append(c / m - 1)
        st = confirm_asym(below, S, B)
        streak, n = [], 0
        for b in below:
            n = n + 1 if b else 0
            streak.append(n)
        MA_CACHE[key] = ({d: s for d, s in zip(dsi, st)}, {d: g for d, g in zip(dsi, gap)}, {d: s for d, s in zip(dsi, streak)})
    return MA_CACHE[key]


def run(sym, start=None, **kw):
    p = dict(BASE_P)
    p.update(kw)
    start = start or FULL[sym]
    key = (sym, start, tuple(sorted(p.items())))
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    ma_st, ma_gap, ma_streak = ma_info(sym, p['period'], p['S'], p['B'])
    ma_def = ffill_lookup(ma_st, ds, False)
    hy_def = ffill_lookup(hy_map(p['margin'], p['ne'], p['nx'], p['win']), ds, False)
    gap = ffill_lookup(ma_gap, ds, 0.0)
    streak = ffill_lookup(ma_streak, ds, 0)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    eps = []
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0 = pos[sl[0]]
        i1 = pos[b[0]] if b else len(ds) - 1
        k = i0 - 1
        trig = '둘 다' if (ma_def[k] and hy_def[k]) else ('HY 단독' if hy_def[k] else 'MA 단독')
        tag = '강세장'
        for name, a, bb in SLOW:
            if sl[0] <= bb and ds[i1] >= a:
                tag = name
        if tag == '강세장':
            for name, a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and ds[i1] >= a:
                    tag = name
        eps.append({'sell': sl[0], 'buy': ds[i1] if b else None, 'trig': trig, 'tag': tag, 'cost': adj[i1] / adj[i0] - 1, 'days': i1 - i0,
                    'gap': gap[k], 'streak': streak[k]})
    # HY 상승 에지(창 내 발동) — 2011 · 2020
    surv = {}
    for nm, (a, b) in SURV.items():
        fired = any(hy_def[k] and not hy_def[k - 1] and a <= ds[k] <= b for k in range(1, len(ds)))
        trig = next((e['trig'] for e in eps if e['sell'] <= b + dt.timedelta(days=30) and (e['buy'] or ds[-1]) >= a), '—')
        surv[nm] = (fired, trig)
    hy_only = [e for e in eps if e['trig'] == 'HY 단독']
    bull_hy = [e for e in hy_only if e['tag'] == '강세장' and e['buy']]
    r = {'m': metrics(ds, eq), 'mc': metrics(ds, eqc), 'tr': tr, 'n_def': n_round_trips(tr), 'eps': eps, 'hy_only': hy_only,
         'bull_hy_n': len(bull_hy), 'bull_hy_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull_hy)) - 1) if bull_hy else 0.0,
         'bull_n': sum(1 for e in eps if e['tag'] == '강세장' and e['buy']), 'surv': surv}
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


HEAD = ('| 값 | SPY CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | QQQ CAGR | MDD | Calmar | 매매수 | 최장침수 | 방어 | 비용 반영 Calmar SPY / QQQ |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
AXES = [('1축 마진(%p)', 'margin', [0.5, 0.75, 1.0, 1.25, 1.5, 2.0], (2.5, 0.25)),
        ('2축 지속일', 'ne', [1, 3, 5, 10, 20], (40, None)),
        ('3축 저점 창(일)', 'win', [63, 126, 252], (504, 42)),
        ('4축 해제일', 'nx', [5, 10, 20, 40], (80, 1))]
BASE = {sym: run(sym) for sym in SYMS}
L = ['# 9단계. HY leg 스윕 — 한 축씩 · 전 기간 vs 2011-09~ · 고원 판독', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = MA200 · 확인 15/15 · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기) · 기본 HY = 창 126일 · 마진 1.0%p · 지속 5일 · 해제 20일", '',
     '판독: 고원(≤0.05) / 단조(최선이 경계 → 그 방향 한 점 확장: 마진 2.5 또는 0.25 · 지속 40 · 창 504 또는 42 · 해제 80 또는 1) / 봉우리 / 혼합(봉우리 취급). SPY·QQQ 둘 다 · 두 구간 모두 같은 자리가 고원이어야 채택.',
     '채택 기준: ① 전 기간 Calmar > 기존 SPY·QQQ 둘 다 ② MDD ≤ 기존 × 1.2 ③ 고원 위(두 구간·두 자산) ④ 비용 반영 ① 유지.',
     'HY 단독 사건 = 매도 신호일에 HY 상태기계만 방어(MA 상태기계는 아님). "MA 상태" = 그날 지수 종가의 200일선 대비 % · 이탈 연속일. 결과 = 2단계 구간 태그 · 재매수가/매도가 −1 · 방어 거래일. 2011·2020 "HY 발동" = 그 창 안에서 HY 상태기계가 켜졌는가, "트리거" = 그 창의 방어를 연 신호.', '',
     f"기존 룰: SPY {BASE['SPY']['m']['cagr']*100:.2f}% / {BASE['SPY']['m']['mdd']*100:.1f}% / Calmar {BASE['SPY']['m']['calmar']:.2f} · QQQ {BASE['QQQ']['m']['cagr']*100:.2f}% / {BASE['QQQ']['m']['mdd']*100:.1f}% / {BASE['QQQ']['m']['calmar']:.2f}", '']

SHAPES = {}
NEIGH = {}
for title, key, vals, ext in AXES:
    vals = list(vals)
    base_v = BASE_P[key]
    # 단조 확장 (전 기간 기준)
    sh = [shape([run(sym, st, **{key: v})['m']['calmar'] for v in vals]) for sym in SYMS for _, st in WINDOWS]
    added = None
    if any('클수록' in s for s in sh) and ext[0] is not None:
        added = ext[0]
    elif any('작을수록' in s for s in sh) and ext[1] is not None:
        added = ext[1]
    if added is not None:
        vals = sorted(vals + [added])
    L += [f"## {title} — 격자 {vals}" + (f" (두 구간 중 단조가 있어 {added} 확장 포함)" if added else '') + f" · 나머지 기존값 고정", '']
    for wname, start in WINDOWS:
        L += [f"### {title} × {wname}", '', HEAD]
        for v in vals:
            cells = []
            for sym in SYMS:
                r = run(sym, start, **{key: v})
                m = r['m']
                cells.append(f"{m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {m['uw_years']:.1f}년 | {r['n_def']}")
            lab = f"**{v} (기존)**" if v == base_v else str(v)
            L.append(f"| {lab} | " + ' | '.join(cells) + f" | {run('SPY', start, **{key: v})['mc']['calmar']:.2f} / {run('QQQ', start, **{key: v})['mc']['calmar']:.2f} |")
        L.append('')
        for sym in SYMS:
            cs = [run(sym, start, **{key: v})['m']['calmar'] for v in vals]
            s = shape(cs)
            SHAPES[(key, wname, sym)] = (s, vals[cs.index(max(cs))], dict(zip(vals, cs)))
            ib = vals.index(base_v)
            L.append(f"- {sym} {wname}: {' → '.join(f'{v}: {c:.2f}' for v, c in zip(vals, cs))} → **{s}** (최선 {vals[cs.index(max(cs))]}) · 기존 {base_v} 는 최대 대비 {cs[ib]-max(cs):+.2f}")
        L.append('')
    # 인접값 평균 (전 기간)
    ib = vals.index(base_v)
    nb = [vals[j] for j in (ib - 1, ib + 1) if 0 <= j < len(vals)]
    NEIGH[key] = {sym: sum(run(sym, **{key: v})['m']['calmar'] for v in nb) / len(nb) for sym in SYMS}
    NEIGH[key]['nb'] = nb
    # HY 단독 사건 요약
    L += [f"### {title} — HY 단독 사건 요약 (전 기간)", '',
          '| 값 | SPY 방어 | HY 단독 | 강세장 허위 경보 (HY 단독 / 전체) | HY 단독 허위 비용 | 2011 HY 발동 / 트리거 | 2020 HY 발동 / 트리거 | QQQ 방어 | HY 단독 | 허위 (HY 단독 / 전체) | HY 단독 허위 비용 | 2011 | 2020 |', '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for v in vals:
        cells = []
        for sym in SYMS:
            r = run(sym, **{key: v})
            s11, s20 = r['surv']['2011'], r['surv']['2020']
            cells.append(f"{r['n_def']} | {len(r['hy_only'])} | {r['bull_hy_n']} / {r['bull_n']} | {r['bull_hy_cost']*100:+.0f}% | {'Y' if s11[0] else 'N'} / {s11[1]} | {'Y' if s20[0] else 'N'} / {s20[1]}")
        L.append(f"| {'**' + str(v) + '**' if v == base_v else v} | " + ' | '.join(cells) + ' |')
    L.append('')
    L += [f"### {title} — HY 단독 사건 목록 (전 기간)", '', '| 값 | 자산 | 매도 체결일 | 당시 MA 상태 | 재매수일 | 구간 | 결과(재매수/매도 −1) | 방어 거래일 |', '|---|---|---|---|---|---|---|---|']
    for v in vals:
        for sym in SYMS:
            for e in run(sym, **{key: v})['hy_only']:
                ma_txt = f"200일선 {e['gap']*100:+.1f}%" + (f" · 이탈 {e['streak']}일째" if e['streak'] else ' · 위')
                L.append(f"| {v} | {sym} | {e['sell']} | {ma_txt} | {e['buy'] or '진행중'} | {e['tag']} | {e['cost']*100:+.1f}% | {e['days']} |")
    L.append('')

# 채택 기준
L += ['## 채택 기준 판정 (기존값 외 모든 측정점)', '', '| 축 | 값 | SPY Calmar | QQQ Calmar | ① | ② | ③ 두 구간·두 자산 고원 | ④ | 결과 |', '|---|---|---|---|---|---|---|---|---|']
cands = []
for title, key, vals, ext in AXES:
    allv = sorted({v for (k, w, s), (sh, best, cs) in SHAPES.items() if k == key for v in cs})
    for v in allv:
        if v == BASE_P[key]:
            continue
        rs = {sym: run(sym, **{key: v}) for sym in SYMS}
        p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in SYMS)
        p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in SYMS)
        p3 = all(SHAPES[(key, w, s)][0] == '고원' for w, _ in WINDOWS for s in SYMS)
        p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in SYMS)
        ok = p1 and p2 and p3 and p4
        if ok:
            cands.append((key, v))
        L.append(f"| {title} | {v} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} | {'O' if p4 else 'X'} | {'**채택 후보**' if ok else '—'} |")
L += ['', f"채택 후보: {cands if cands else '없음'}", '', '## 축별 판정 한 줄', '']
for title, key, vals, ext in AXES:
    parts = [f"{w} {s}: {SHAPES[(key, w, s)][0]}(최선 {SHAPES[(key, w, s)][1]})" for w, _ in WINDOWS for s in SYMS]
    L.append(f"- {title}: " + ' · '.join(parts))
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE9_HY_SWEEP.md', L)

# ---- 1~9 종합 블록 (7·8단계 인접값은 여기서 재계산)
syn = ['| 파라미터 | 현행 | 격자 | SPY 전 기간 | QQQ 전 기간 | SPY 2011~ | QQQ 2011~ | 인접값 | 인접 평균 Calmar SPY / QQQ (현행 대비) |', '|---|---|---|---|---|---|---|---|---|']


def sh_txt(cs_map, vals):
    cs = [cs_map[v] for v in vals]
    return f"{shape(cs)} (최선 {vals[cs.index(max(cs))]})"


rows = []
# MA 기간 (8단계)
for sym in SYMS:
    pass
ma_vals = [50, 100, 150, 200, 250, 300]
ma_cs = {(sym, w): {v: run(sym, st, period=v)['m']['calmar'] for v in ma_vals} for sym in SYMS for w, st in WINDOWS}
nb_ma = {sym: (run(sym, period=150)['m']['calmar'] + run(sym, period=250)['m']['calmar']) / 2 for sym in SYMS}
rows.append(('MA 기간', 200, ma_vals, ma_cs, '150 · 250', nb_ma))
# 매도 확인 S (7단계 2축) · 매수 확인 B (3축) — 전 기간만 측정됐으나 여기서 두 구간 모두 계산
S_vals = [1, 5, 15, 30]
S_cs = {(sym, w): {v: run(sym, st, S=v)['m']['calmar'] for v in S_vals} for sym in SYMS for w, st in WINDOWS}
rows.append(('매도 확인 S', 15, S_vals, S_cs, '5 · 30', {sym: (run(sym, S=5)['m']['calmar'] + run(sym, S=30)['m']['calmar']) / 2 for sym in SYMS}))
B_vals = [5, 15, 30, 60]
B_cs = {(sym, w): {v: run(sym, st, B=v)['m']['calmar'] for v in B_vals} for sym in SYMS for w, st in WINDOWS}
rows.append(('매수 확인 B', 15, B_vals, B_cs, '5 · 30', {sym: (run(sym, B=5)['m']['calmar'] + run(sym, B=30)['m']['calmar']) / 2 for sym in SYMS}))
for title, key, vals, ext in AXES:
    vals_used = sorted(SHAPES[(key, '전 기간', 'SPY')][2].keys())
    cs = {(sym, w): SHAPES[(key, w, sym)][2] for sym in SYMS for w, _ in WINDOWS}
    rows.append((title.split(' ', 1)[1], BASE_P[key], vals_used, cs, ' · '.join(str(x) for x in NEIGH[key]['nb']), {s: NEIGH[key][s] for s in SYMS}))
peaks = 0
exp_lo = {s: 9 for s in SYMS}
exp_hi = {s: -9 for s in SYMS}
for name, cur, vals, cs, nbtxt, nbavg in rows:
    cells = [sh_txt(cs[(sym, w)], vals) for w, _ in WINDOWS for sym in SYMS]
    if any(not c.startswith('고원') for c in cells[:2]):
        peaks += 1
    for s in SYMS:
        exp_lo[s] = min(exp_lo[s], nbavg[s])
        exp_hi[s] = max(exp_hi[s], nbavg[s])
    syn.append(f"| {name} | {cur} | {vals} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {nbtxt} | {nbavg['SPY']:.2f} / {nbavg['QQQ']:.2f} ({nbavg['SPY']-BASE['SPY']['m']['calmar']:+.2f} / {nbavg['QQQ']-BASE['QQQ']['m']['calmar']:+.2f}) |")
syn += ['', f"전 기간 기준 고원이 아닌(봉우리·혼합·단조) 파라미터 수: **{peaks} / {len(rows)}** (SPY 또는 QQQ 어느 한쪽이라도 비(非)고원이면 셈).",
        f"실전 기대 Calmar 범위(각 파라미터를 한 칸 틀렸을 때의 인접값 평균, 전 기간): **SPY {exp_lo['SPY']:.2f}~{exp_hi['SPY']:.2f}** (최적점 {BASE['SPY']['m']['calmar']:.2f}) · **QQQ {exp_lo['QQQ']:.2f}~{exp_hi['QQQ']:.2f}** (최적점 {BASE['QQQ']['m']['calmar']:.2f}).",
        f"모든 파라미터 인접 평균의 평균: SPY {sum(r[5]['SPY'] for r in rows)/len(rows):.2f} · QQQ {sum(r[5]['QQQ'] for r in rows)/len(rows):.2f}."]
(__import__('mahy_lib').BASE / 'synth_block.md').write_text('\n'.join(syn) + '\n', encoding='utf-8')
print('\n'.join(syn))
json.dump({'candidates': cands, 'shapes': {f"{k}|{w}|{s}": v[:2] for (k, w, s), v in SHAPES.items()}},
          open(__import__('mahy_lib').BASE / 'stage9_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
