# -*- coding: utf-8 -*-
"""12단계. QLD 체결 기준 파라미터 재스윕 — 룰이 레버리지와 무관한지 -> STAGE12_QLD_RESWEEP.md
신호 = ^NDX 종가(불변), 체결·손익 = QLD 수정종가. 비교 = 같은 구간 QQQ. 구간 2006-06-21~ · 2011-09-01~.
1축 MA {100..300} · 2축 S {1,5,8,15,30} · 3축 B {5,15,30,60} · 4축 마진 {0.5..1.5} · 5축 해제 {5,10,20,40}. 단조면 한 점 확장.
횡보 = 지수 종가가 200일선 ±5% 안 / 추세 = 그 밖. 구간별 룰 vs B&H log 초과."""
import datetime as dt
import json
import math
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
SYMS = ['QLD', 'QQQ']
WINDOWS = [('2006-06~', D(2006, 6, 21)), ('2011-09~', D(2011, 9, 1))]
BASE_P = dict(period=200, S=15, B=15, margin=1.0, ne=5, nx=20, win=126)
AXES = [('1축 MA 기간', 'period', [100, 150, 200, 250, 300], (400, 50)),
        ('2축 매도 확인 S', 'S', [1, 5, 8, 15, 30], (60, None)),
        ('3축 매수 확인 B', 'B', [5, 15, 30, 60], (120, 1)),
        ('4축 HY 마진(%p)', 'margin', [0.5, 0.75, 1.0, 1.25, 1.5], (2.0, 0.25)),
        ('5축 HY 해제일', 'nx', [5, 10, 20, 40], (80, 1))]
HY_CACHE, MA_CACHE, CACHE = {}, {}, {}


def hy_map(margin, ne, nx, win):
    key = (margin, ne, nx, win)
    if key not in HY_CACHE:
        HY_CACHE[key] = {d: v[1] for d, v in hy_states(hd, hv, margin=margin, win=win, ne=ne, nx=nx).items()}
    return HY_CACHE[key]


def ma_info(period, S, B):
    key = (period, S, B)
    if key not in MA_CACHE:
        idx_dates, idx_close = sig_for(sig, 'QQQ')          # ^NDX
        ma = rolling_mean(idx_close, period)
        ma200 = rolling_mean(idx_close, 200)
        dsi, below, gap200 = [], [], []
        for d, c, m, m2 in zip(idx_dates, idx_close, ma, ma200):
            if m is None:
                continue
            dsi.append(d)
            below.append(c < m)
            gap200.append((c / m2 - 1) if m2 else None)
        st = confirm_asym(below, S, B)
        MA_CACHE[key] = ({d: s for d, s in zip(dsi, st)}, {d: g for d, g in zip(dsi, gap200) if g is not None})
    return MA_CACHE[key]


def run(sym, start, **kw):
    p = dict(BASE_P)
    p.update(kw)
    key = (sym, start, tuple(sorted(p.items())))
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    ma_st, gap = ma_info(p['period'], p['S'], p['B'])
    ma_def = ffill_lookup(ma_st, ds, False)
    hy_def = ffill_lookup(hy_map(p['margin'], p['ne'], p['nx'], p['win']), ds, False)
    g = ffill_lookup(gap, ds, 0.0)
    exp = [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    side = {'횡보': 0.0, '추세': 0.0}
    days = {'횡보': 0, '추세': 0}
    bh = {'횡보': 0.0, '추세': 0.0}
    for k in range(1, len(ds)):
        cls = '횡보' if abs(g[k]) <= 0.05 else '추세'
        side[cls] += math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
        bh[cls] += math.log(adj[k] / adj[k - 1])
        days[cls] += 1
    r = {'m': metrics(ds, eq), 'mc': metrics(ds, eqc), 'tr': tr, 'n_def': n_round_trips(tr), 'side': side, 'days': days, 'bh': bh}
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


DIRECTION = {'period': ('더 긴 MA 를 원함', '더 짧은 MA 를 원함'), 'S': ('더 늦게 팜', '더 빨리 팜'), 'B': ('더 늦게 삼', '더 빨리 삼'),
             'margin': ('HY 에 더 둔감(늦게 팜)', 'HY 에 더 민감(빨리 팜)'), 'nx': ('HY 해제 더 느림(늦게 삼)', 'HY 해제 더 빠름(빨리 삼)')}

B0 = {(sym, w): run(sym, st) for sym in SYMS for w, st in WINDOWS}
L = ['# 12단계. QLD 체결 기준 파라미터 재스윕 — 룰이 레버리지와 무관한가', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['QLD'].dates[-1]} · 신호 ^NDX 종가(불변) · 체결·손익 QLD / QQQ 수정종가 · 구간 2006-06-21~ · 2011-09-01~ (QQQ 도 같은 구간 재계산, 1999~ 값과 비교하지 않음) · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)", '',
     '판독 7단계 규칙: 고원(≤0.05) / 단조(최선이 경계 → 그 방향 한 점 확장: MA 400·50 / S 60 / B 120·1 / 마진 2.0·0.25 / 해제 80·1) / 봉우리 / 혼합(봉우리 취급). "같은 자리" = QLD 와 QQQ 의 Calmar 최선값이 같음.',
     '횡보 분해: 지수 종가가 200일선 ±5% 안인 날 = 횡보, 그 밖 = 추세. 값 = 그 날들에서 룰 − B&H 의 log 초과 합(%p).', '']
L += ['## 현행 룰(200 / 15 / 15 / 1.0 / 20) 성적', '', '| 구간 | QLD CAGR / MDD / Calmar / 최장침수 / 방어 | QQQ CAGR / MDD / Calmar / 최장침수 / 방어 | 비용 0.1% Calmar QLD / QQQ |', '|---|---|---|---|']
for w, st in WINDOWS:
    a, b = B0[('QLD', w)], B0[('QQQ', w)]
    L.append(f"| {w} | {a['m']['cagr']*100:.2f}% / {a['m']['mdd']*100:.1f}% / {a['m']['calmar']:.2f} / {a['m']['uw_years']:.1f}년 / {a['n_def']} | {b['m']['cagr']*100:.2f}% / {b['m']['mdd']*100:.1f}% / {b['m']['calmar']:.2f} / {b['m']['uw_years']:.1f}년 / {b['n_def']} | {a['mc']['calmar']:.2f} / {b['mc']['calmar']:.2f} |")
L.append('')
L += ['## 횡보 / 추세 분해 — 현행 룰 (log 초과 %p vs B&H · 괄호 = B&H 자체 수익 %p · 일수)', '', '| 구간 | 자산 | 횡보 초과 (B&H · 일수) | 추세 초과 (B&H · 일수) | 합계 |', '|---|---|---|---|---|']
for w, st in WINDOWS:
    for sym in SYMS:
        r = B0[(sym, w)]
        L.append(f"| {w} | {sym} | {r['side']['횡보']*100:+.0f} ({r['bh']['횡보']*100:+.0f} · {r['days']['횡보']}) | {r['side']['추세']*100:+.0f} ({r['bh']['추세']*100:+.0f} · {r['days']['추세']}) | {(r['side']['횡보']+r['side']['추세'])*100:+.0f} |")
L.append('')

HEAD = '| 값 | QLD CAGR / MDD / Calmar | QQQ CAGR / MDD / Calmar | 비용 0.1% Calmar QLD / QQQ |\n|---|---|---|---|'
SUMMARY = []
for title, key, vals, ext in AXES:
    vals = list(vals)
    base_v = BASE_P[key]
    probe = [shape([run(sym, st, **{key: v})['m']['calmar'] for v in vals]) for sym in SYMS for _, st in WINDOWS]
    added = None
    if any('클수록' in s for s in probe) and ext[0] is not None:
        added = ext[0]
    elif any('작을수록' in s for s in probe) and ext[1] is not None:
        added = ext[1]
    if added is not None:
        vals = sorted(vals + [added])
    L += [f"## {title} — 격자 {vals}" + (f" (단조 확장 {added} 포함)" if added else ''), '']
    SH = {}
    for w, st in WINDOWS:
        L += [f"### {title} × {w}", '', HEAD]
        for v in vals:
            a, b = run('QLD', st, **{key: v}), run('QQQ', st, **{key: v})
            lab = f"**{v} (현행)**" if v == base_v else str(v)
            L.append(f"| {lab} | {a['m']['cagr']*100:.2f}% / {a['m']['mdd']*100:.1f}% / {a['m']['calmar']:.2f} | {b['m']['cagr']*100:.2f}% / {b['m']['mdd']*100:.1f}% / {b['m']['calmar']:.2f} | {a['mc']['calmar']:.2f} / {b['mc']['calmar']:.2f} |")
        L.append('')
        for sym in SYMS:
            cs = [run(sym, st, **{key: v})['m']['calmar'] for v in vals]
            s = shape(cs)
            SH[(w, sym)] = (s, vals[cs.index(max(cs))], dict(zip(vals, cs)))
            L.append(f"- {sym} {w}: {' → '.join(f'{v}: {c:.2f}' for v, c in zip(vals, cs))} → **{s}** (최선 {vals[cs.index(max(cs))]})")
        L.append('')
    # 횡보 분해 (2006~)
    L += [f"### {title} — 횡보 / 추세 초과 (2006-06~, log %p vs B&H)", '', '| 값 | QLD 횡보 | QLD 추세 | QLD 합 | QQQ 횡보 | QQQ 추세 | QQQ 합 | 차이(QLD−QQQ) 횡보 / 추세 |', '|---|---|---|---|---|---|---|---|']
    for v in vals:
        a, b = run('QLD', WINDOWS[0][1], **{key: v}), run('QQQ', WINDOWS[0][1], **{key: v})
        L.append(f"| {'**' + str(v) + '**' if v == base_v else v} | {a['side']['횡보']*100:+.0f} | {a['side']['추세']*100:+.0f} | {(a['side']['횡보']+a['side']['추세'])*100:+.0f} | {b['side']['횡보']*100:+.0f} | {b['side']['추세']*100:+.0f} | {(b['side']['횡보']+b['side']['추세'])*100:+.0f} | {(a['side']['횡보']-b['side']['횡보'])*100:+.0f} / {(a['side']['추세']-b['side']['추세'])*100:+.0f} |")
    L.append('')
    # 같은 자리 판정
    bq_06, bqq_06 = SH[('2006-06~', 'QLD')][1], SH[('2006-06~', 'QQQ')][1]
    bq_11, bqq_11 = SH[('2011-09~', 'QLD')][1], SH[('2011-09~', 'QQQ')][1]
    same06 = bq_06 == bqq_06
    direction = ''
    if not same06:
        direction = DIRECTION[key][0] if bq_06 > bqq_06 else DIRECTION[key][1]
    same11 = bq_11 == bqq_11
    dir11 = '' if same11 else (DIRECTION[key][0] if bq_11 > bqq_11 else DIRECTION[key][1])
    # (i) 횡보 설명: 두 최선값 사이 QLD−QQQ 초과 차이의 변화가 횡보에서 더 큰가
    if not same06:
        a1, b1 = run('QLD', WINDOWS[0][1], **{key: bq_06}), run('QQQ', WINDOWS[0][1], **{key: bq_06})
        a2, b2 = run('QLD', WINDOWS[0][1], **{key: bqq_06}), run('QQQ', WINDOWS[0][1], **{key: bqq_06})
        d_side = (a1['side']['횡보'] - a2['side']['횡보']) - (b1['side']['횡보'] - b2['side']['횡보'])
        d_trend = (a1['side']['추세'] - a2['side']['추세']) - (b1['side']['추세'] - b2['side']['추세'])
        explained = abs(d_side) > abs(d_trend)
        expl_txt = f"QLD 최선 {bq_06} 대 QQQ 최선 {bqq_06} 사이 (QLD−QQQ) 초과 변화: 횡보 {d_side*100:+.0f}%p · 추세 {d_trend*100:+.0f}%p → {'횡보가 주도' if explained else '추세가 주도(횡보로 설명 안 됨)'}"
    else:
        explained, expl_txt = None, '—'
    sh_q = SH[('2006-06~', 'QLD')][0]
    plateau_ok = sh_q.startswith('고원') or sh_q.startswith('단조')
    same_dir_11 = (not same06) and (not same11) and dir11 == direction
    if same06:
        verdict = '같은 자리'
    else:
        verdict = 'QLD 전용값 후보' if (explained and same_dir_11 and plateau_ok) else '다른 자리 — 샘플 노이즈 판정(현행 유지)'
    line = (f"- **{title}**: QLD 최선 {bq_06} vs QQQ 최선 {bqq_06} (2006~) → **{'같은 자리' if same06 else '다른 자리 · ' + direction}** · 2011~ QLD {bq_11} vs QQQ {bqq_11}"
            f"{'' if same11 else ' (' + dir11 + ')'} · QLD 모양 2006~ {sh_q} / 2011~ {SH[('2011-09~', 'QLD')][0]}"
            + ('' if same06 else f" · (i) {expl_txt} · (ii) 2011~ 같은 방향: {'O' if same_dir_11 else 'X'} · (iii) 고원/단조: {'O' if plateau_ok else 'X(' + sh_q + ')'}")
            + f" → **{verdict}**")
    SUMMARY.append(line)
    L += ['### 같은 자리 판정', '', line, '']

L += ['## 축별 판정 요약', ''] + SUMMARY + ['']
n_same = sum(1 for s in SUMMARY if '**같은 자리**' in s)
n_cand = sum(1 for s in SUMMARY if 'QLD 전용값 후보' in s)
L.append(f"다섯 축 중 같은 자리 {n_same} · QLD 전용값 후보 {n_cand} · 노이즈 판정 {5 - n_same - n_cand}.")
L.append(f"**{'룰은 레버리지 무관 — QLD 에 현행 룰 그대로(종료)' if n_same == 5 else ('QLD 전용값 후보 있음(보고만, 룰 변경 없음)' if n_cand else '다른 자리인 축은 모두 샘플 노이즈 → 현행 유지')}**")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE12_QLD_RESWEEP.md', L)
json.dump({'summary': SUMMARY}, open(__import__('mahy_lib').BASE / 'stage12_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
