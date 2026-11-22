# -*- coding: utf-8 -*-
"""11단계 추가. 50/50 포트폴리오(월간 리밸런스) 기준 분할매도 4룰 비교 + SPY MDD 개선의 에피소드 귀속 -> STAGE11B_PORTFOLIO.md
룰: 기존 전량(d=15) / K=2 d=8,15 / K=3 d=5,10,15 / d=8 전량. 구간: 전 기간 1999-04~ · 2011-09~. 비용 0 · 왕복 0.1%.
채택: 포트폴리오 Calmar > 기존 AND MDD ≤ 기존(덜 나쁨), 두 구간 모두."""
import datetime as dt
import json
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
BUY_CONFIRM = 15
RULES = [('기존 전량 (d=15)', ((15, 1.0),)), ('K=2 d=8/15', ((8, 0.5), (15, 0.5))), ('K=3 d=5/10/15', ((5, 1 / 3), (10, 1 / 3), (15, 1 / 3))), ('d=8 전량', ((8, 1.0),))]
WINDOWS = [('전 기간 1999-04~', D(1999, 4, 1)), ('2011-09~', D(2011, 9, 1))]
MAEXP = {}


def ma_exposure(sym, stages):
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


def sleeve(sym, stages, start):
    ds, adj = A_[sym].slice(start)
    mexp = ffill_lookup(ma_exposure(sym, stages), ds, 1.0)
    hy_def = ffill_lookup(HY_MAP, ds, False)
    exp = [0.0 if h else e for e, h in zip(mexp, hy_def)]
    return ds, adj, exp


def port(stages, start, cost=0.0):
    sl = [sleeve(sym, stages, start) for sym in ('SPY', 'QQQ')]
    common = sorted(set(sl[0][0]) & set(sl[1][0]))
    sleeves = []
    for ds, adj, exp in sl:
        pos = {d: i for i, d in enumerate(ds)}
        idx = [pos[d] for d in common]
        sleeves.append((common, [adj[i] for i in idx], [exp[i] for i in idx]))
    eq, tr = portfolio(sleeves, [0.5, 0.5], rebalance='monthly', cost_rt=cost)
    return common, eq, tr


def dd_episodes(dates, eq, top=6):
    """고점→저점→회복 에피소드 상위 top (깊이순). 미회복은 끝까지."""
    eps = []
    peak, pk_i, trough, tr_i = eq[0], 0, eq[0], 0
    in_dd = False
    for i, v in enumerate(eq):
        if v >= peak:
            if in_dd:
                eps.append((trough / peak - 1, pk_i, tr_i, i))
                in_dd = False
            peak, pk_i, trough, tr_i = v, i, v, i
        else:
            in_dd = True
            if v < trough:
                trough, tr_i = v, i
    if in_dd:
        eps.append((trough / peak - 1, pk_i, tr_i, None))
    eps.sort()
    return eps[:top]


L = ['# 11단계 추가. 50/50 포트폴리오(월간 리밸런스) 분할매도 비교 + SPY MDD 개선의 에피소드 귀속', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {A_['SPY'].dates[-1]} · SPY/QQQ(VOO/QQQM 대리) 50/50 월간 리밸런스 · 슬리브별 자기 지수 신호 · 매수 15일 전량 · HY 불변 · 이자 0", '',
     '채택 기준: 포트폴리오 Calmar > 기존 **AND** MDD ≤ 기존(덜 나쁨), **두 구간 모두**(비용 0 기준 · 0.1% 병기).', '']
RES = {}
for wname, start in WINDOWS:
    L += [f"## 50/50 포트폴리오 × {wname}", '', '| 룰 | CAGR | MDD | Calmar | 최장침수 | 매매수 | 왕복 0.1%: CAGR / MDD / Calmar | Calmar>기존 | MDD≤기존 |', '|---|---|---|---|---|---|---|---|---|']
    base_m = None
    for name, st in RULES:
        ds, eq, tr = port(st, start)
        _, eqc, _ = port(st, start, cost=0.001)
        m, mc = metrics(ds, eq), metrics(ds, eqc)
        RES[(wname, name)] = (m, mc, len(tr))
        if base_m is None:
            base_m = m
        p1 = m['calmar'] > base_m['calmar'] + 1e-12
        p2 = m['mdd'] >= base_m['mdd'] - 1e-12
        lab = f"**{name} (기존)**" if st == RULES[0][1] else name
        L.append(f"| {lab} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {m['uw_years']:.1f}년 | {len(tr)} | {mc['cagr']*100:.2f}% / {mc['mdd']*100:.1f}% / {mc['calmar']:.2f} | "
                 f"{'기준' if st == RULES[0][1] else ('O' if p1 else 'X')} | {'기준' if st == RULES[0][1] else ('O' if p2 else 'X')} |")
    L.append('')
L += ['## 채택 판정 (두 구간 모두 Calmar > 기존 AND MDD ≤ 기존)', '', '| 룰 | 전 기간 Calmar / MDD | 2011~ Calmar / MDD | 판정 |', '|---|---|---|---|']
cands = []
for name, st in RULES[1:]:
    ok = True
    cells = []
    for wname, _ in WINDOWS:
        m = RES[(wname, name)][0]
        b = RES[(wname, RULES[0][0])][0]
        p = m['calmar'] > b['calmar'] + 1e-12 and m['mdd'] >= b['mdd'] - 1e-12
        ok &= p
        cells.append(f"{m['calmar']:.2f} / {m['mdd']*100:.1f}% ({'O' if p else 'X'})")
    if ok:
        cands.append(name)
    L.append(f"| {name} | {cells[0]} | {cells[1]} | {'**채택 후보**' if ok else '미충족'} |")
L.append('')
L.append(f"채택 후보: {cands if cands else '없음'}")
L.append('')

# ---- SPY MDD 귀속
L += ['## SPY 단독 — MDD 개선의 에피소드 귀속 (전 기간 1997-07~)', '',
      '기존 룰 SPY 의 낙폭 에피소드 상위 6건(고점→저점→회복). 각 룰 열 = 같은 고점~회복 구간 안에서 그 룰의 최대낙폭. 굵게 = 그 룰의 전 기간 MDD 에피소드.', '']
start = D(1997, 7, 1)
S = {}
for name, st in RULES:
    ds, adj, exp = sleeve('SPY', st, start)
    eq, tr = simulate(ds, adj, exp)
    S[name] = (ds, eq, metrics(ds, eq))
base_ds, base_eq, base_m = S[RULES[0][0]]
eps = dd_episodes(base_ds, base_eq, top=6)
L.append('| # | 기존 룰 고점 | 저점 | 회복 | 기존 낙폭 | ' + ' | '.join(n for n, _ in RULES[1:]) + ' |')
L.append('|---|---|---|---|---|' + '---|' * (len(RULES) - 1))
improve = {n: [] for n, _ in RULES[1:]}
for i, (dd, pk, tr_, rc) in enumerate(eps, 1):
    cells = []
    d0, d1 = base_ds[pk], base_ds[rc] if rc is not None else base_ds[-1]
    for name, _ in RULES[1:]:
        ds, eq, m = S[name]
        w = window_stats(ds, eq, d0, d1)
        is_mdd = abs(w['mdd'] - m['mdd']) < 1e-9
        cells.append(f"{'**' if is_mdd else ''}{w['mdd']*100:.1f}%{'**' if is_mdd else ''} ({(w['mdd']-dd)*100:+.1f})")
        improve[name].append((w['mdd'] - dd, base_ds[pk]))
    L.append(f"| {i} | {base_ds[pk]} | {base_ds[tr_]} | {d1 if rc is not None else '진행중'} | {dd*100:.1f}% | " + ' | '.join(cells) + ' |')
L.append('')
L.append('| 룰 | 전 기간 MDD | MDD 에피소드(고점→저점) | 기존 상위 6건 중 1%p 넘게 개선된 건수 | 판정 |')
L.append('|---|---|---|---|---|')
for name, _ in RULES[1:]:
    ds, eq, m = S[name]
    e = dd_episodes(ds, eq, top=1)[0]
    n_imp = sum(1 for d, _ in improve[name] if d > 0.01)
    L.append(f"| {name} | {m['mdd']*100:.1f}% | {ds[e[1]]} → {ds[e[2]]} | {n_imp} / 6 | {'한 사건 → 봉우리 취급' if n_imp <= 1 else f'{n_imp}건 분산'} |")
L += ['', '## 결론', '', '(표를 보고 작성)', '']
write_md(__import__('mahy_lib').BASE / 'STAGE11B_PORTFOLIO.md', L)
json.dump({'candidates': cands}, open(__import__('mahy_lib').BASE / 'stage11b_result.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
