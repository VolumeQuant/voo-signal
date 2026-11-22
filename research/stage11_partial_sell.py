# -*- coding: utf-8 -*-
"""11단계. 분할매도 + 강세장 허위 경보 — 매도 쪽 구조 실험 -> STAGE11_PARTIAL_SELL.md
고정: MA200 · 매수 확인 15일 전량 · HY leg 불변(발동 시 전량) · SPY 1997-07~ · QQQ 1999-04~ · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)
분할매도: MA leg 매도를 K단계. 단계 k = 'MA200 아래 연속 d_k일' 에 원래 보유분의 w_k 매도(합 = 1, d_K = 15 고정).
  연속이 끊기면 멈춤(판 것 유지). 같은 부분매도 상태에서 새 이탈 연속이 생겨도 이미 실행한 단계는 다시 팔지 않음(남은 단계만).
  위로 15일 연속(기존 매수조건) → 전량 복귀 · 단계 초기화. HY 방어 중엔 비중 0.
1축 K {1,2,3,5} 균등 · 2축 d_1 {1,3,5,8,12} (K=2) · 3축 첫 비중 {25,50,75}% (K=2, d_1 = 1·2축 최선)"""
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
BUY_CONFIRM = 15
CACHE, MAEXP = {}, {}


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def ma_exposure(sym, stages):
    """stages = ((d1,w1),(d2,w2),...) -> {date: MA leg 목표 비중}"""
    key = (sym, stages)
    if key in MAEXP:
        return MAEXP[key]
    idx_dates, idx_close = sig_for(sig, sym)
    ma = rolling_mean(idx_close, MA_PERIOD)
    exp, done, sb, sa = 1.0, 0, 0, 0
    out = {}
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        if c < m:
            sb, sa = sb + 1, 0
            while done < len(stages) and sb >= stages[done][0]:
                exp -= stages[done][1]
                done += 1
            exp = max(exp, 0.0)
        else:
            sa, sb = sa + 1, 0
            if exp < 1.0 and sa >= BUY_CONFIRM:
                exp, done = 1.0, 0
        out[d] = exp
    MAEXP[key] = out
    return out


def run(sym, stages, start=None):
    start = start or FULL[sym]
    key = (sym, stages, start)
    if key in CACHE:
        return CACHE[key]
    ds, adj = A_[sym].slice(start)
    mexp = ffill_lookup(ma_exposure(sym, stages), ds, 1.0)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if h else e for e, h in zip(mexp, hy_def)]
    eq, tr = simulate(ds, adj, exp)
    eqc, _ = simulate(ds, adj, exp, cost_rt=0.001)
    # 구간 분해
    contrib = {'느린': 0.0, '빠른': 0.0, '강세장': 0.0}
    for k in range(1, len(ds)):
        le = math.log(eq[k] / eq[k - 1]) - math.log(adj[k] / adj[k - 1])
        d = ds[k]
        tag = '강세장'
        for name, a, b in SLOW:
            if a <= d <= b:
                tag = '느린'
        for name, a, b in FAST:
            if a <= d <= b:
                tag = '빠른'
        contrib[tag] += le
    # 에피소드(비중 < 1 구간) — 체결일 기준
    pos = {d: i for i, d in enumerate(ds)}
    eps, i0 = [], None
    for date, frm, to, px in tr:
        k = pos[date]
        if i0 is None and to < 1.0:
            i0 = k
        elif i0 is not None and to >= 1.0:
            eps.append((i0, k))
            i0 = None
    if i0 is not None:
        eps.append((i0, None))
    ep_rows = []
    for a, b in eps:
        b_ = b if b is not None else len(ds) - 1
        cost = (adj[b_] / adj[a]) / (eq[b_] / eq[a]) - 1   # B&H 대비 놓친 수익 = 되사기 비용
        ep_rows.append({'i0': a, 'i1': b_, 'open': b is None, 'sell': ds[a], 'buy': ds[b_], 'cost': cost, 'tag': regime_tag(ds[a], ds[b_]),
                        'min_exp': min(exp[a:b_ + 1]) if b_ > a else exp[a]})
    bull = [e for e in ep_rows if e['tag'] == '강세장' and not e['open']]
    fast = {}
    for name, a, b in FAST:
        w = window_stats(ds, eq, a, b)
        fast[name] = w
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'mc': metrics(ds, eqc), 'contrib': contrib, 'eps': ep_rows,
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0, 'fast': fast}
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


def equal_stages(K):
    ds_ = [round(15 * k / K) for k in range(1, K + 1)]
    return tuple((d, 1.0 / K) for d in ds_)


BASE_ST = equal_stages(1)
BASE = {sym: run(sym, BASE_ST) for sym in SYMS}
# 기존 룰 재현 확인
for sym in SYMS:
    _, _, _, tr0, m0 = run_rule(A_[sym], sig_for(sig, sym), hd, hv, FULL[sym])
    assert abs(m0['cagr'] - BASE[sym]['m']['cagr']) < 1e-12 and len(tr0) == len(BASE[sym]['tr']), f'{sym} 기존 룰 재현 실패'

HEAD = ('| 룰 | SPY CAGR | MDD | Calmar | 매매수 | 최장침수 | QQQ CAGR | MDD | Calmar | 매매수 | 최장침수 | 비용 반영 Calmar SPY / QQQ |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|')
L = ['# 11단계. 분할매도 + 강세장 허위 경보 — 매도 쪽 구조 실험', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · 고정 = MA200 · 매수 확인 15일 전량 · HY leg 불변 · 체결 다음 날 종가 · 이자 0 · 비용 0(왕복 0.1% 병기)", '',
     '정의(제가 정한 해석 포함): 단계 k = MA200 아래 **연속** d_k일째 종가에 **원래 보유분의 w_k**(균등 1/K · 3축은 첫 단계 w, 나머지 1−w) 매도, d_K = 15 고정. 연속이 끊기면 멈추고 판 것은 유지. 같은 부분매도 상태에서 새 이탈 연속이 생겨도 이미 실행한 단계는 다시 팔지 않음(남은 단계만 진행). 위로 15일 연속이면 전량 복귀·단계 초기화. HY 방어 중엔 비중 0(불변). K=1 = 기존 룰(재현 assert 통과).',
     '에피소드 = 비중 < 1 인 구간(첫 부분매도 체결 ~ 전량 복귀 체결). 되사기 비용 = 그 구간 B&H 수익 ÷ 룰 수익 − 1 (기존 룰에선 재매수가/매도가 − 1 과 같음). 구간 태그 = 2단계 정의.',
     '판독: 고원(≤0.05) / 단조 / 봉우리 / 혼합(봉우리 취급). 채택: ① Calmar > 기존 SPY·QQQ ② MDD ≤ 기존 × 1.2 ③ 고원 위(두 구간·두 자산) ④ 비용 반영 ① 유지.', '',
     f"기존 룰(K=1, d=15): SPY {BASE['SPY']['m']['cagr']*100:.2f}% / {BASE['SPY']['m']['mdd']*100:.1f}% / Calmar {BASE['SPY']['m']['calmar']:.2f} · QQQ {BASE['QQQ']['m']['cagr']*100:.2f}% / {BASE['QQQ']['m']['mdd']*100:.1f}% / {BASE['QQQ']['m']['calmar']:.2f} · 강세장 허위 경보 SPY {BASE['SPY']['bull_n']}건(+{BASE['SPY']['bull_cost']*100:.0f}%) · QQQ {BASE['QQQ']['bull_n']}건(+{BASE['QQQ']['bull_cost']*100:.0f}%)", '']


def stage_label(st):
    return 'd=' + '/'.join(str(d) for d, _ in st) + ' · w=' + '/'.join(f"{w*100:.0f}%" for _, w in st)


def axis_block(title, rules, labels):
    """rules: list of stages tuples. -> shapes {(w,sym): (shape, best_label)}"""
    out = [f"## {title}", '']
    shapes = {}
    for wname, start in WINDOWS:
        out += [f"### {title} × {wname}", '', HEAD]
        for st, lab in zip(rules, labels):
            cells = []
            for sym in SYMS:
                r = run(sym, st, start)
                m = r['m']
                cells.append(f"{m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {m['uw_years']:.1f}년")
            lab2 = f"**{lab} (기존)**" if st == BASE_ST else lab
            out.append(f"| {lab2} | " + ' | '.join(cells) + f" | {run('SPY', st, start)['mc']['calmar']:.2f} / {run('QQQ', st, start)['mc']['calmar']:.2f} |")
        out.append('')
        for sym in SYMS:
            cs = [run(sym, st, start)['m']['calmar'] for st in rules]
            s = shape(cs)
            shapes[(wname, sym)] = (s, labels[cs.index(max(cs))])
            ib = rules.index(BASE_ST) if BASE_ST in rules else None
            base_txt = f" · 기존은 최대 대비 {cs[ib]-max(cs):+.2f}" if ib is not None else ''
            out.append(f"- {sym} {wname}: {' → '.join(f'{l}: {c:.2f}' for l, c in zip(labels, cs))} → **{s}** (최선 {labels[cs.index(max(cs))]}){base_txt}")
        out.append('')
    # 분해 표 (전 기간)
    out += [f"### {title} — 2단계 분해 (전 기간, log 초과 %p vs B&H) · 허위 경보 · 빠른 폭락 4건 창 수익 (괄호 = 기존 대비 %p)", '',
            '| 룰 | 자산 | 느린 | 빠른 | 강세장 | 허위 경보 건수 / 비용 | 2011 | 2018 | 2020 | 2025 |', '|---|---|---|---|---|---|---|---|---|---|']
    for st, lab in zip(rules, labels):
        for sym in SYMS:
            r, b = run(sym, st), BASE[sym]
            c = r['contrib']
            fast_cells = []
            for name, _, _ in FAST:
                w, wb = r['fast'][name], b['fast'][name]
                fast_cells.append(f"{w['ret']*100:+.1f}% ({(w['ret']-wb['ret'])*100:+.1f})")
            out.append(f"| {lab} | {sym} | {c['느린']*100:+.0f} | {c['빠른']*100:+.0f} | {c['강세장']*100:+.0f} | {r['bull_n']} / {r['bull_cost']*100:+.0f}% | " + ' | '.join(fast_cells) + ' |')
    out.append('')
    return out, shapes


# ---- 1축
K_vals = [1, 2, 3, 5]
rules1 = [equal_stages(K) for K in K_vals]
labels1 = [f"K={K} ({stage_label(st)})" for K, st in zip(K_vals, rules1)]
blk, sh1 = axis_block('1축. 분할 수 K (균등 간격, d_K=15)', rules1, labels1)
L += blk
# ---- 2축
d1_vals = [1, 3, 5, 8, 12]
rules2 = [((d1, 0.5), (15, 0.5)) for d1 in d1_vals]
labels2 = [f"d_1={d1} (K=2, 50/50)" for d1 in d1_vals]
blk, sh2 = axis_block('2축. 첫 매도 시점 d_1 (K=2, d_2=15, 50%/50%)', rules2, labels2)
L += blk
# ---- 3축: d_1 = 1·2축 K=2 룰 중 양자산 평균 Calmar 최선
cand_d1 = {d1: (run('SPY', st)['m']['calmar'] + run('QQQ', st)['m']['calmar']) / 2 for d1, st in zip(d1_vals, rules2)}
best_d1 = max(cand_d1, key=cand_d1.get)
w_vals = [0.25, 0.5, 0.75]


def rules_w(ws):
    rs, ls = [], []
    for w in ws:
        if w >= 1.0:
            rs.append(((best_d1, 1.0),))
            ls.append(f"첫 비중 100% (= d={best_d1} 에 전량)")
        elif w <= 0.0:
            rs.append(BASE_ST)
            ls.append('첫 비중 0% (= 기존 룰, d=15 전량)')
        else:
            rs.append(((best_d1, w), (15, 1 - w)))
            ls.append(f"첫 비중 {w*100:.0f}% (K=2, d={best_d1}/15)")
    return rs, ls


rules3, labels3 = rules_w(w_vals)
# 단조 확장(두 구간 · 두 자산 중 하나라도 단조면 그 방향 한 점)
sh_probe = [shape([run(sym, st, start)['m']['calmar'] for st in rules3]) for sym in SYMS for _, start in WINDOWS]
ext_w = []
if any('클수록' in s for s in sh_probe):
    ext_w.append(1.0)
if any('작을수록' in s for s in sh_probe):
    ext_w.append(0.0)
if ext_w:
    rules3, labels3 = rules_w(sorted(w_vals + ext_w))
blk, sh3 = axis_block(f"3축. 첫 매도 비중 (K=2, d_1={best_d1} = 1·2축 K=2 최선 · 양자산 평균 Calmar {cand_d1[best_d1]:.2f})" + (f" · 단조 확장 {[int(w*100) for w in ext_w]}% 포함" if ext_w else ''), rules3, labels3)
L += blk

# ---- 허위 경보 22건 건별
ALL = list(zip(rules1 + rules2 + rules3, labels1 + labels2 + labels3))
seen, uniq = set(), []
for st, lab in ALL:
    if st not in seen:
        seen.add(st)
        uniq.append((st, lab))
L += ['## 강세장 허위 경보 건별 — 기존 룰 비용 vs 각 룰 비용 (전 기간 · 겹치는 에피소드의 되사기 비용 · 괄호 = 그 룰의 최저 비중)', '',
      '| 자산 | 기존 매도일 → 재매수일 | ' + ' | '.join(lab for _, lab in uniq) + ' |', '|---|---|' + '---|' * len(uniq)]
for sym in SYMS:
    b = BASE[sym]
    for e in b['eps']:
        if e['tag'] != '강세장' or e['open']:
            continue
        cells = []
        for st, lab in uniq:
            r = run(sym, st)
            ov = [x for x in r['eps'] if x['i0'] <= e['i1'] and x['i1'] >= e['i0']]
            if not ov:
                cells.append('없음')
            else:
                x = max(ov, key=lambda x: min(x['i1'], e['i1']) - max(x['i0'], e['i0']))
                cells.append(f"{x['cost']*100:+.1f}% ({x['min_exp']*100:.0f}%)")
        L.append(f"| {sym} | {e['sell']} → {e['buy']} | " + ' | '.join(cells) + ' |')
L.append('')

# ---- 채택 기준
L += ['## 채택 기준 판정 (기존 룰 외 모든 룰)', '', '| 룰 | SPY Calmar | QQQ Calmar | ① | ② | ③ 두 구간·두 자산 고원 | ④ | 결과 |', '|---|---|---|---|---|---|---|---|']
cands = []
axis_of = {}
for st, lab in zip(rules1, labels1):
    axis_of[st] = sh1
for st, lab in zip(rules2, labels2):
    axis_of.setdefault(st, sh2)
for st, lab in zip(rules3, labels3):
    axis_of.setdefault(st, sh3)
for st, lab in uniq:
    if st == BASE_ST:
        continue
    rs = {sym: run(sym, st) for sym in SYMS}
    p1 = all(rs[s]['m']['calmar'] > BASE[s]['m']['calmar'] + 1e-12 for s in SYMS)
    p2 = all(rs[s]['m']['mdd'] >= BASE[s]['m']['mdd'] * 1.2 - 1e-12 for s in SYMS)
    sh = axis_of[st]
    p3 = all(sh[(w, s)][0] == '고원' for w, _ in WINDOWS for s in SYMS)
    p4 = all(rs[s]['mc']['calmar'] > BASE[s]['mc']['calmar'] + 1e-12 for s in SYMS)
    ok = p1 and p2 and p3 and p4
    if ok:
        cands.append(lab)
    L.append(f"| {lab} | {rs['SPY']['m']['calmar']:.2f} | {rs['QQQ']['m']['calmar']:.2f} | {'O' if p1 else 'X'} | {'O' if p2 else 'X'} | {'O' if p3 else 'X'} | {'O' if p4 else 'X'} | {'**채택 후보**' if ok else '—'} |")
L += ['', f"채택 후보: {cands if cands else '없음'}", '', '## 축별 모양 판정 한 줄', '']
for title, sh in (('1축 K', sh1), ('2축 d_1', sh2), ('3축 첫 비중', sh3)):
    L.append(f"- {title}: " + ' · '.join(f"{w} {s}: {sh[(w, s)][0]}(최선 {sh[(w, s)][1]})" for w, _ in WINDOWS for s in SYMS))
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE11_PARTIAL_SELL.md', L)
json.dump({'candidates': cands, 'best_d1': best_d1, 'shapes': {f"{a}|{w}|{s}": v for a, sh in (('K', sh1), ('d1', sh2), ('w', sh3)) for (w, s), v in sh.items()}},
          open(__import__('mahy_lib').BASE / 'stage11_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
