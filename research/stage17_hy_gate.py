# -*- coding: utf-8 -*-
"""17단계. HY leg 게이트 — 지수가 200일선 아래일 때만 HY 매도 유효 -> STAGE17_HY_GATE.md
G0 = 현행. G1 = HY 강한 경보(현행 그대로 5일 연속 확정) 가 켜져도 슬리브 지수 종가 ≥ 200일선이면 매도 안 함,
     경보 켜진 채 지수가 200일선 아래로 내려온 날 매도(확인일수 없음). 해제(20일) · MA leg · 매수 불변.
G1' = 게이트 기준 200일선 × 0.98 (−2% 완충)."""
import datetime as dt
import json
import math
from bisect import bisect_right
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
FULL = {'SPY': D(1997, 7, 1), 'QQQ': D(1999, 4, 1), 'QLD': D(2006, 6, 21)}
W2011 = D(2011, 9, 1)
SYMS = ['SPY', 'QQQ', 'QLD']
JUDGE = ['SPY', 'QQQ']
RULES = [('G0', None, 'G0 현행'), ('G1', 0.0, 'G1 게이트(200일선)'), ("G1'", 0.02, "G1' 게이트(200일선 −2%)")]
SLOW = [('느린 2000', D(2000, 3, 1), D(2002, 10, 31)), ('느린 2008', D(2007, 10, 1), D(2009, 3, 31)), ('느린 2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('빠른 2011', D(2011, 7, 1), D(2011, 9, 30)), ('빠른 2018', D(2018, 10, 1), D(2018, 12, 31)), ('빠른 2020', D(2020, 2, 1), D(2020, 4, 30)), ('빠른 2025', D(2025, 2, 1), D(2025, 4, 30))]
EVENTS = [('2000-04', D(2000, 3, 1), D(2000, 12, 31)), ('2007-10', D(2007, 9, 1), D(2008, 1, 31)), ('2008-10', D(2008, 9, 1), D(2008, 12, 31)),
          ('2011-06', D(2011, 5, 1), D(2011, 10, 31)), ('2020-03', D(2020, 2, 1), D(2020, 4, 30))]
CACHE = {}


def regime_tag(sell_d, buy_d):
    for name, a, b in SLOW:
        if sell_d <= b and buy_d >= a:
            return name
    for name, a, b in FAST:
        if sell_d <= b + dt.timedelta(days=45) and buy_d >= a:
            return name
    return '강세장'


def exposure_gate(ma_def, hy_def, close, ma, buf=None, **_):
    out, act, hy_on = [], False, []
    for m, h, c, mv in zip(ma_def, hy_def, close, ma):
        if not h:
            act = False
        elif buf is None:
            act = True
        elif not act and c is not None and mv is not None and c < mv * (1 - buf):
            act = True
        out.append(0.0 if (m or act) else 1.0)
        hy_on.append(act)
    return out, hy_on


def run(sym, buf, start=None, cost=0.0):
    start = start or FULL[sym]
    key = (sym, buf, start, cost)
    if key in CACHE:
        return CACHE[key]
    idx = SIGNAL_INDEX[sym]
    daily = build_daily(A_[sym], sig[idx][0], sig[idx][1], hd, hv, start)
    ds, adj = daily['dates'], daily['adj']
    exp, hy_on = exposure_gate(daily['ma_def'], daily['hy_def'], daily['close'], daily['ma'], buf)
    eq, tr = simulate(ds, adj, exp, cost_rt=cost)
    gap = [(c / mv - 1) if (c is not None and mv is not None) else None for c, mv in zip(daily['close'], daily['ma'])]
    eps, in_def, i0 = [], False, None
    for k in range(1, len(ds)):
        d_prev = exp[k - 1] == 0.0
        if d_prev and not in_def:
            in_def, i0 = True, k
        elif not d_prev and in_def:
            eps.append((i0, k, False))
            in_def = False
    if in_def:
        eps.append((i0, len(ds) - 1, True))
    E = []
    for i0, i1, op in eps:
        trig = ('MA' if daily['ma_def'][i0 - 1] else '') + ('+' if daily['ma_def'][i0 - 1] and hy_on[i0 - 1] else '') + ('HY' if hy_on[i0 - 1] else '')
        E.append({'i0': i0, 'i1': i1, 'open': op, 'sell': ds[i0], 'buy': ds[i1], 'sell_p': adj[i0], 'buy_p': adj[i1], 'cost': adj[i1] / adj[i0] - 1,
                  'low': min(adj[i0:i1 + 1]) / adj[i0] - 1, 'tag': regime_tag(ds[i0], ds[i1]), 'trig': trig, 'gap': gap[i0 - 1]})
    bull = [e for e in E if e['tag'] == '강세장' and not e['open']]
    r = {'dates': ds, 'adj': adj, 'eq': eq, 'tr': tr, 'm': metrics(ds, eq), 'exp': exp, 'eps': E, 'gap': gap, 'hy_on': hy_on, 'hy_def': daily['hy_def'], 'ma_def': daily['ma_def'],
         'bull_n': len(bull), 'bull_cost': (math.exp(sum(math.log(1 + e['cost']) for e in bull)) - 1) if bull else 0.0, 'pos': {d: i for i, d in enumerate(ds)}}
    CACHE[key] = r
    return r


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def dca_worst(dates, eq, N):
    n = len(dates)
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    j, worst = 0, 9.0
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        a, b = bisect_right(month_end, i), bisect_right(month_end, j)
        mes = month_end[a:b]
        if mes:
            worst = min(worst, sum(eq[j] / eq[m] for m in mes) / len(mes))
    return worst


WINS = [('전 기간 (SPY 1997~ · QQQ 1999~ · QLD 2006~)', FULL), ('2011-09~', {s: W2011 for s in SYMS})]
G0 = {s: run(s, None) for s in SYMS}
L = ['# 17단계. HY leg 게이트 — 지수가 200일선 아래일 때만 HY 매도 유효', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · MA leg(200 · 15/15) · HY 강한 경보(126일 저점 +1.0%p · 20일 전보다 높음 · 5일 연속) · 해제 20일 · 이자 0 · 비용 0 / 0.1% · 신호 종가 → 다음 거래일 종가 체결", '',
     "G0 = 현행. **G1** = HY 경보가 확정돼도 슬리브 지수(SPY→^GSPC, QQQ·QLD→^NDX) 종가 ≥ 200일선이면 매도 안 함, 경보 켜진 채 지수가 200일선 아래로 내려온 날(종가) 매도 — 확인일수 없음. 일단 매도하면 HY 경보 해제(20일) 까지 방어 유지(해제 조건 불변 — 그 사이 지수가 200일선 위로 올라와도 안 되삼, 제가 정한 해석). **G1'** = 게이트 기준 200일선 × 0.98.", '',
     '③ 고원 = 2점 격자라 |Calmar(G1) − Calmar(G1\')| ≤ 0.05 (SPY·QQQ·두 구간). 지수 vs 200일선 % = 매도 신호일(체결 전날) 종가 기준.', '']
HEAD = '| 룰 | SPY CAGR / MDD / Calmar / 매매(방어) / 침수 | QQQ | QLD | 비용 0.1% Calmar SPY / QQQ / QLD |\n|---|---|---|---|---|'
for wname, smap in WINS:
    L += [f"## 성적 × {wname}", '', HEAD]
    for code, buf, lab in RULES:
        cells = []
        for s in SYMS:
            r = run(s, buf, smap[s])
            m = r['m']
            cells.append(f"{m['cagr']*100:.2f}% / {m['mdd']*100:.1f}% / **{m['calmar']:.2f}** / {len(r['tr'])} ({n_round_trips(r['tr'])}) / {m['uw_years']:.1f}년")
        L.append(f"| {'**' + lab + '**' if buf is None else lab} | " + ' | '.join(cells) + ' | ' + ' / '.join(f"{run(s, buf, smap[s], 0.001)['m']['calmar']:.2f}" for s in SYMS) + ' |')
    L.append('')

# HY 단독 매도 목록
L += ['## HY 단독 매도 전체 목록 (G0) — G1 에서 어떻게 됐나', '',
      'G1 결과: "같은 날" = G1 도 같은 날 매도 · "늦게 …" = 경보 켜진 채 지수가 200일선 아래로 내려온 날 매도(가격 차 = G1 매도가 / G0 매도가 − 1) · "MA …" = G1 은 HY 로 못 팔고 MA leg 로 매도 · "매도 없음" = G0 방어 창 안에 G1 매도 없음 → G0 비용이 + 면 **피한 가짜**(그만큼 절약), − 면 **놓친 진짜**(그만큼 손해). 놓친 낙폭 = G0 방어 창 안 최저가 / G0 매도가 − 1 (G1 이 들고 있었다면 맞았을 최대 낙폭).', '']
HYLIST = {}
for s in JUDGE:
    r0, r1, r2 = G0[s], run(s, 0.0), run(s, 0.02)
    hy_eps = [e for e in r0['eps'] if e['trig'] == 'HY']
    HYLIST[s] = hy_eps
    L += [f"### {s} — {len(hy_eps)}건", '', '| # | G0 매도 체결 | 구간 | 지수 vs 200일선 | G0 재매수 | G0 비용 | 방어중 최저 | G1 결과 | G1\' 결과 |', '|---|---|---|---|---|---|---|---|---|']
    for n, e in enumerate(hy_eps, 1):
        cells = []
        for rr in (r1, r2):
            k = None  # G0 방어 창 안 첫 매도(1→0 전환)
            for kk in range(e['i0'], e['i1'] + 1):
                if rr['exp'][kk - 1] == 0.0 and (kk - 2 < 0 or rr['exp'][kk - 2] > 0.0):
                    k = kk
                    break
            if k is None and rr['exp'][e['i0'] - 1] == 0.0:
                cells.append('이미 방어 중')
                continue
            if k is None:
                res = f"**피한 가짜** (+{e['cost']*100:.1f}% 절약)" if e['cost'] > 0 else f"**놓친 진짜** ({e['cost']*100:+.1f}%)"
                cells.append(f"매도 없음 → {res}, 놓친 낙폭 {e['low']*100:.1f}%")
            elif k == e['i0']:
                cells.append('같은 날')
            else:
                why = 'HY' if rr['hy_on'][k - 1] and not rr['ma_def'][k - 1] else ('MA' if rr['ma_def'][k - 1] and not rr['hy_on'][k - 1] else 'MA+HY')
                cells.append(f"늦게 {rr['dates'][k]} ({why}, +{k-e['i0']}일, 가격 {rr['adj'][k]/e['sell_p']*100-100:+.1f}%)")
        L.append(f"| {n} | {e['sell']} | {e['tag']} | {e['gap']*100:+.1f}% | {'진행중' if e['open'] else e['buy']} | {e['cost']*100:+.1f}% | {e['low']*100:.1f}% | {cells[0]} | {cells[1]} |")
    L.append('')

# 사건 표
L += ['## 사건별 G0 vs G1 vs G1\' 매도일 · 매도가(수정종가) · 신호일 지수 vs 200일선', '']
for s in SYMS:
    L += [f"### {s}", '', '| 사건 | ' + ' | '.join(lab for _, _, lab in RULES) + ' |', '|---|---|---|---|']
    for ename, a, b in EVENTS:
        if a < FULL[s]:
            continue
        cells = []
        for code, buf, lab in RULES:
            r = run(s, buf)
            sells = [e for e in r['eps'] if a <= e['sell'] <= b]
            if sells:
                cells.append(' · '.join(f"{e['sell']} {e['sell_p']:.2f} ({e['trig']}, 지수 {e['gap']*100:+.1f}%) → 재매수 {'진행중' if e['open'] else e['buy']} {e['cost']*100:+.1f}%" for e in sells))
            else:
                k0 = r['pos'][next(d for d in r['dates'] if d >= a)]
                if r['exp'][k0 - 1] == 0.0:
                    ep = next(e for e in r['eps'] if e['i0'] <= k0 <= e['i1'])
                    cells.append(f"방어 중 ({ep['sell']} 매도 {ep['sell_p']:.2f} 부터)")
                else:
                    cells.append('매도 없음')
        L.append(f"| {ename} | " + ' | '.join(cells) + ' |')
    L.append('')

# 가짜 경보
L += ['## 강세장 허위 경보 건수 · 복리 비용 G0 → G1 → G1\' (전 기간)', '', '| 룰 | SPY | QQQ | QLD |', '|---|---|---|---|']
for code, buf, lab in RULES:
    L.append(f"| {lab} | " + ' | '.join(f"{run(s, buf)['bull_n']}건 / {run(s, buf)['bull_cost']*100:+.0f}%" for s in SYMS) + ' |')
L += ['', '### G1 에서 새로 생긴 강세장 허위 경보 (G0 에 없던 에피소드)', '', '| 룰 | 자산 | 매도 | 트리거 | 재매수 | 비용 |', '|---|---|---|---|---|---|']
for code, buf, lab in RULES[1:]:
    for s in JUDGE:
        for e in run(s, buf)['eps']:
            if e['tag'] == '강세장' and not e['open'] and not any(e['i0'] <= be['i1'] and e['i1'] >= be['i0'] for be in G0[s]['eps']):
                L.append(f"| {lab} | {s} | {e['sell']} | {e['trig']} | {e['buy']} | {e['cost']*100:+.1f}% |")
L.append('')

# 채택
base_dca = {s: {n: dca_worst(G0[s]['dates'], G0[s]['eq'], n) for n in (3, 7)} for s in JUDGE}
L += ['## 채택 기준 판정', '', '| 룰 | SPY Calmar 전/2011~ | QQQ Calmar 전/2011~ | ① | ② MDD ≤1.2× | ③ 고원 | ④ 비용 0.1% | ⑤ 적립 N=3·7 최악 SPY / QQQ | 결과 |', '|---|---|---|---|---|---|---|---|---|']
L.append(f"| **G0 현행** | {G0['SPY']['m']['calmar']:.2f} / {run('SPY', None, W2011)['m']['calmar']:.2f} | {G0['QQQ']['m']['calmar']:.2f} / {run('QQQ', None, W2011)['m']['calmar']:.2f} | | | | | " + ' / '.join(f"{base_dca[s][3]:.3f}·{base_dca[s][7]:.3f}" for s in JUDGE) + ' | 기준 |')
JUD = {}
for code, buf, lab in RULES[1:]:
    other = 0.02 if buf == 0.0 else 0.0
    ok = {}
    ok['1'] = all(run(s, buf, smap[s])['m']['calmar'] > run(s, None, smap[s])['m']['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
    ok['2'] = all(run(s, buf, smap[s])['m']['mdd'] >= run(s, None, smap[s])['m']['mdd'] * 1.2 - 1e-12 for s in JUDGE for _, smap in WINS)
    ok['3'] = all(abs(run(s, buf, smap[s])['m']['calmar'] - run(s, other, smap[s])['m']['calmar']) <= 0.05 for s in JUDGE for _, smap in WINS)
    ok['4'] = all(run(s, buf, smap[s], 0.001)['m']['calmar'] > run(s, None, smap[s], 0.001)['m']['calmar'] + 1e-12 for s in JUDGE for _, smap in WINS)
    dca = {s: {n: dca_worst(run(s, buf)['dates'], run(s, buf)['eq'], n) for n in (3, 7)} for s in JUDGE}
    ok['5'] = all(dca[s][n] >= base_dca[s][n] - 1e-9 for s in JUDGE for n in (3, 7))
    JUD[code] = {'ok': ok, 'dca': dca}
    L.append(f"| {lab} | {run('SPY', buf)['m']['calmar']:.2f} / {run('SPY', buf, W2011)['m']['calmar']:.2f} | {run('QQQ', buf)['m']['calmar']:.2f} / {run('QQQ', buf, W2011)['m']['calmar']:.2f} | "
             + ' | '.join('O' if ok[k] else 'X' for k in ('1', '2', '3', '4')) + f" | {'O' if ok['5'] else 'X'} " + ' / '.join(f"{dca[s][3]:.3f}·{dca[s][7]:.3f}" for s in JUDGE) + f" | {'**후보**' if all(ok.values()) else '현행 유지'} |")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(Path(__file__).resolve().parent / 'STAGE17_HY_GATE.md', L)
out = {'rules': {lab: {s: {w: {'calmar': run(s, buf, smap[s])['m']['calmar'], 'cagr': run(s, buf, smap[s])['m']['cagr'], 'mdd': run(s, buf, smap[s])['m']['mdd'], 'trades': len(run(s, buf, smap[s])['tr'])}
                               for w, smap in [('full', FULL), ('2011', {x: W2011 for x in SYMS})]} for s in SYMS} for _, buf, lab in RULES},
       'judge': JUD, 'bull': {lab: {s: (run(s, buf)['bull_n'], run(s, buf)['bull_cost']) for s in SYMS} for _, buf, lab in RULES}}
with open(Path(__file__).resolve().parent / 'stage17_result.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=1, default=str)
print('done', {c: all(v['ok'].values()) for c, v in JUD.items()})
