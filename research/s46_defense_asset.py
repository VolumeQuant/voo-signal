# -*- coding: utf-8 -*-
"""46단계. 방어자산 두 가지 한 번 비교 — ① 달러 발행어음 100% vs ② v6 방식(방어 중 IEF 가 자기 200일선 위면 IEF 50% + 발행어음 50%, 아래면 발행어음 100%)
-> STAGE46_defense_asset.md · STAGE46_defense_asset.json
룰 = 8월 룰 고정 · 보유 QQQ 1배. 거치식 = 45단계 simulate · 적립 7년 = 29단계 dca_roll · 세후 = 45단계 run(1,000경로 · 252일 블록 · 같은 시드).
새로 만든 것: 방어 묶음 지수(def_curve)와 IEF 있는 날만으로 만든 블록 풀(make_path_ief)뿐. 측정만 · 룰 숫자 변경 없음.
사용: py -3.11 -B s46_defense_asset.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s45_lock_vol import *
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4
import s29_lib as S29

W_IEF = 0.5
C02 = D(2002, 7, 31)
C04 = D(2004, 11, 19)
I02, I04 = bisect_left(DS, C02), bisect_left(DS, C04)
W22 = (D(2022, 3, 4), D(2023, 2, 22))
IEFQ = S29.IDX['IEF']                                      # Yahoo 수정종가 · QQQ 달력 앞 값 채움 · 상장 전 None
II0 = next(i for i, x in enumerate(IEFQ) if x is not None)
SMAQ = [None] * II0 + rolling_mean(IEFQ[II0:], 200)        # 상장일부터 200거래일 쌓인 뒤에만
D0Q = CIH                                                  # 달러 발행어음 지수(DTB3 − 0.4%p)


def ief_on(ief, sma, t):
    return t >= 0 and ief[t] is not None and sma[t] is not None and ief[t] >= sma[t]


def def_curve(hs, ief, sma, d0, w, cost=True, log=None):
    """방어 묶음 지수(엔진의 현금 지수 CA 자리). hs[t] = t 종가 뒤 보유 1 / 방어 0 → 방어 날 t(hs[t-1] = 0) 만 움직임.
    매도 체결일 s 종가에 IEF 몫 w · 발행어음 몫 1−w 로 나눔(방어 중 리밸런싱 없음). IEF 몫: s−1 종가가 IEF 200일선 위면 IEF, 아니면 발행어음.
    방어 중 매일 전날 종가로 판단 → 그날 종가 전환(29단계 sim_def 와 같음). IEF 200일선이 없으면(상장 전 · 200일 전) 발행어음.
    cost: IEF 사기 · 팔기 · 전환 한쪽 0.05%(29단계 ETF 한쪽). QQQ 쪽 0.05% 는 엔진(simulate · run)이 뺌.
    log(list): 방어 날마다 (t, 그날 IEF 몫이 IEF 에 있었나)."""
    n = len(hs)
    out = [1.0] * n
    side = SIDE if cost else 0.0
    mode = False
    vi, vc = w, 1.0 - w
    if hs[0] == 0:
        mode = w > 0 and ief_on(ief, sma, 0)
    for t in range(1, n):
        if hs[t - 1] == 1:
            out[t] = out[t - 1]
            continue
        if t >= 2 and hs[t - 2] == 1:
            mode = w > 0 and ief_on(ief, sma, t - 2)
            vi, vc = (w * (1 - side) if mode else w), 1.0 - w
            base = 1.0
        else:
            base = vi + vc
        if log is not None:
            log.append((t, mode))
        rd = d0[t] / d0[t - 1]
        vi *= (ief[t] / ief[t - 1]) if mode else rd
        vc *= rd
        if w > 0:
            want = ief_on(ief, sma, t - 1)
            if want != mode:
                vi *= 1 - side
                mode = want
        if hs[t] == 1 and mode:
            vi *= 1 - side
        out[t] = out[t - 1] * (vi + vc) / base
    return out


def daily(curve):
    return [0.0] + [curve[k] / curve[k - 1] - 1 for k in range(1, len(curve))]


# ================================================================ 실제 자료 (QQQ 달력)
CA = {}
for cost in (True, False):
    CA[('1', cost)] = def_curve(HS_H, IEFQ, SMAQ, D0Q, 0.0, cost)
    CA[('2', cost)] = def_curve(HS_H, IEFQ, SMAQ, D0Q, W_IEF, cost)


def lump46(cfg, i0, cost=True):
    cd = daily(CA[(cfg, cost)])
    eq = simulate(DS[i0:], C1[i0:], EXP[i0:], COST if cost else 0.0, cd[i0:])[0]
    return eq, metrics(DS[i0:], eq)


# ================================================================ IEF 풀 (IEF 수익 있는 날만 · 같은 날짜 블록)
RA, RI, DH = PI_Q[0], PI_Q[1], PI_Q[2]
P0 = II0
POOL = (RA[P0:], RI[P0:], DH[P0:], rr[P0:], [IEFQ[k + 1] / IEFQ[k] - 1 for k in range(P0, N - 1)])
PSTART = (R['QQQ'].close[P0], R['QQQ'].hy[P0], RATE[P0])
_rng = random.Random(SEED + 1)
IBLK = [[_rng.randrange(0, len(POOL[0]) - BLOCK + 1) for _ in range(YEARS + 1)] for _ in range(1000)]


def make_path_ief(js):
    ra, ri, dh, rt_, rf = POOL
    c0, h0, r0 = PSTART
    adj, close, hy, rt, ief = [1.0], [c0], [h0], [r0], [1.0]
    for j in js:
        for k in range(j, j + BLOCK):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            ief.append(ief[-1] * (1 + rf[k]))
        rt.extend(rt_[j:j + BLOCK])
        if len(adj) >= NP:
            break
    return adj[:NP], close[:NP], hy[:NP], rt[:NP], ief[:NP]


def ev33(c1, ca, hs):
    return run(c1, c1, ca, hs, YRB, MAYB, SC40, 0.0, K0, E33, evals=[E33])['ev'][E33][0]


def boot46(pid):
    adj, close, hy, rt, ief = make_path_ief(IBLK[pid])
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = path_signals(close, hy)
    sma = rolling_mean(ief, 200)
    lg = []
    ca2 = def_curve(hs, ief, sma, ci, W_IEF, True, log=lg)
    out = {'v1': ev33(c1, ci, hs), 'v2': ev33(c1, ca2, hs)}
    dd = [m for t, m in lg if K0 < t <= E33]
    out['ddays'] = len(dd)
    out['ondays'] = sum(dd)
    if pid < 20:
        out['vz'] = ev33(c1, def_curve(hs, ief, sma, ci, 0.0, True), hs)
    pa, pc, ph, prt = make_path(blocks()['QQQ'][pid], BLOCK)
    s1 = synth(pa, prt, 1)
    sci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in prt])
    out['vs'] = ev33(s1, sci, path_signals(pc, ph))
    return pid, out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j29 = _json.load(open(BASE_DIR / 'STAGE29_result.json', encoding='utf-8'))
    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    # ---------------------------------------------------------------- 1. 거치식
    LUMP = {}
    for cfg in ('1', '2'):
        for pn, i0 in (('1999-04~', 0), ('2002-07~', I02)):
            eq, m = lump46(cfg, i0)
            LUMP[(cfg, pn)] = {'eq': eq, 'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['calmar'], 'final': eq[-1], 'from': str(DS[i0])}
    a = LUMP[('1', '1999-04~')]
    addt('① 1999-04~ 1배 거치 CAGR = 14.1% (±0.1%p)', a['cagr'], 0.141, 0.001)
    addt('① 1999-04~ 1배 거치 MDD = −18.4% (±0.1%p)', a['mdd'], -0.184, 0.001)
    addt('① 1999-04~ 1배 거치 Calmar = 0.77 (±0.01)', a['calmar'], 0.77, 0.01)
    addt('① 1999-04~ 끝값 = 45단계 1배+룰 거치(37.905억 · 1e-9)', a['final'], j45['real']['fix1']['final'], 1e-9 * j45['real']['fix1']['final'])
    m0 = lump46('1', I04, cost=False)[1]
    addt("29단계 2004-11~ D0' Calmar(비용 0) = 0.697 (29단계 json 값 · 1e-9)", m0['calmar'], j29['perf']["D0'"]['2004-11~']['m0']['calmar'], 1e-9)
    # 2022 방어 창 (비용 0 · 29단계 표와 같은 기준)
    s22, e22 = DS.index(W22[0]), DS.index(W22[1])
    assert HS_H[s22] == 0 and HS_H[s22 - 1] == 1 and HS_H[e22] == 1 and HS_H[e22 - 1] == 0, '2022 창 날짜가 룰 매도 · 재매수 체결일과 다름'
    W = {cfg: CA[(cfg, False)][e22] / CA[(cfg, False)][s22] - 1 for cfg in ('1', '2')}
    WC = {cfg: CA[(cfg, True)][e22] / CA[(cfg, True)][s22] - 1 for cfg in ('1', '2')}
    w29 = next(r for r in j29['windows'] if r['s'] == '2022-03-04')["D0'"][0]
    addt("29단계 2022 창(2022-03-04 → 2023-02-22) D0' = +2.3% (29단계 json 값 · 1e-9)", W['1'], w29, 1e-9)
    # ② 2004-11~ = 29단계 sim_def(IEF 0.5 · 발행어음 0.5 · 200일선 필터 · 비용) 끝값
    sd = S29.sim_def(I04, N - 1, [('IEF', W_IEF), ('D0', 1 - W_IEF)], cost=True, filt=True)
    e2 = lump46('2', I04)[0]
    addt('② 2004-11~ 비용 반영 끝값 = 29단계 sim_def(IEF/발행어음 50:50 + 200일선) 끝값 (상대 1e-9)', e2[-1], sd[-1], 1e-9 * sd[-1])
    # ② 단위 점검: IEF 몫이 IEF 에 있지 않은 방어 날 = 발행어음 일수익 · 판단(전날 종가 기준 = t−2 종가 상태) 과 맞는지
    lg = []
    c2f = def_curve(HS_H, IEFQ, SMAQ, D0Q, W_IEF, False, log=lg)
    r2 = daily(c2f)
    rd0 = daily(D0Q)
    off = [t for t, m in lg if not m]
    on = [t for t, m in lg if m]
    bad_off = sum(1 for t in off if abs(r2[t] - rd0[t]) > 1e-12)
    bad_state = sum(1 for t, m in lg if m != ief_on(IEFQ, SMAQ, t - 2))
    addt(f"② IEF 200일선 아래(또는 200일선 없음) 방어 날 {len(off)}일 중 일수익 ≠ 발행어음 날 수", bad_off, 0, 0)
    addt(f"② 방어 날 {len(lg)}일 중 IEF 보유 여부 ≠ 판단일(전날 종가 판단 → 그날 종가 전환) IEF ≥ 200일선 인 날 수", bad_state, 0, 0)
    addt(f"② IEF 위 방어 날 {len(on)}일 중 일수익이 발행어음과 다른 날 비율(≥ 95% · IEF 가 실제로 들어갔는지)", (sum(1 for t in on if abs(r2[t] - rd0[t]) > 1e-12) / len(on)) if on else 0.0, 1.0, 0.05)
    # ①과 ②가 방어 아닌 날 같은 수익 (거치식 1999-04~ 비용 반영 일수익)
    q1, q2 = daily(LUMP[('1', '1999-04~')]['eq']), daily(LUMP[('2', '1999-04~')]['eq'])
    hold_days = [t for t in range(1, N) if HS_H[t - 1] == 1]
    addt(f"①·② 방어 아닌 날 {len(hold_days)}일 중 일수익 다른 날 수", sum(1 for t in hold_days if abs(q1[t] - q2[t]) > 1e-12), 0, 0)
    rz = daily(def_curve(HS_H, IEFQ, SMAQ, D0Q, 0.0, True))
    addt('② 엔진에 IEF 비중 0 = ① 방어 날 일수익(실제 자료 · 최대 차)', max(abs(rz[t] - rd0[t]) for t in range(1, N) if HS_H[t - 1] == 0), 0.0, 1e-12)
    # 방어 날 중 IEF 보유 비율(실제)
    def share(i0):
        x = [m for t, m in lg if t > i0]
        return (sum(x) / len(x)) if x else 0.0, len(x)
    SHARE = {pn: share(i0) for pn, i0 in (('1999-04~', 0), ('2002-07~', I02))}
    first_on = next((str(DS[t]) for t, m in lg if m), None)
    # ---------------------------------------------------------------- 3. 적립 7년 (29단계 방식 · 비용 반영 곡선)
    DCA = {}
    for pn, i0 in (('1999-04~', 0), ('2002-07~', I02), ('2004-11~', I04)):
        ds = DS[i0:]
        me = month_ends(ds)
        cm = contrib_map(ds, me)
        ws = [w for w in win_ends(ds, 7) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
        for cfg in ('1', '2'):
            eq = lump46(cfg, i0)[0]
            DCA[(cfg, pn)] = stats4(dca_roll(ds, eq, ws, me, cm))
        DCA[('n', pn)] = len(ws)
    for k_, nm_ in ((0, '최악'), (1, '하위 10%'), (2, '중앙')):
        addt(f"29단계 D0' 적립 7년 2004-11~ {nm_} 재현 (29단계 json · 1e-9)", DCA[('1', '2004-11~')][k_], j29['dca']['2004-11~']["D0'"][k_], 1e-9)
    print('실제 자료 완료', elapsed())
    # ---------------------------------------------------------------- 4. 세후 도달 (IEF 풀 짝 + 표준 풀 ①)
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot46, range(NB), chunksize=8))
    else:
        BR = dict(boot46(i) for i in range(NB))
    print('부트스트랩', NB, elapsed())
    rs = [BR[i] for i in range(NB)]
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT = {}
    for key in ('v1', 'v2', 'vs'):
        v = [r[key] for r in rs]
        BT[key] = {'succ': pr(v, lambda x: x >= NEED35), 'below': pr(v, lambda x: x < PRIN40), 'p10': q(v, .1), 'p50': q(v, .5)}
    PAIR = {'d_succ': BT['v2']['succ'] - BT['v1']['succ'], 'd_below': BT['v2']['below'] - BT['v1']['below'],
            'only2': pr(rs, lambda r: r['v2'] >= NEED35 > r['v1']), 'only1': pr(rs, lambda r: r['v1'] >= NEED35 > r['v2']),
            'v2_gt': pr(rs, lambda r: r['v2'] > r['v1']), 'med_diff': q([r['v2'] - r['v1'] for r in rs], .5),
            'onshare': sum(r['ondays'] for r in rs) / max(1, sum(r['ddays'] for r in rs)), 'dshare': sum(r['ddays'] for r in rs) / NB / (E33 - K0)}
    zs = [r for r in rs if 'vz' in r]
    addt(f"IEF 풀 경로 {len(zs)}개: ② 엔진에 IEF 비중 0 = ① (세후 최대 차 · 원)", max(abs(r['vz'] - r['v1']) for r in zs), 0.0, 1e-3)
    if not SAMPLE:
        addt('표준 풀 ① 세후 도달(9.58억) = 22.4% (45단계 json)', BT['vs']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('표준 풀 ① 원금 손실 = 4.0% (45단계 json)', BT['vs']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    # ---------------------------------------------------------------- 판정 (사전 등록)
    dm = LUMP[('2', '1999-04~')]['mdd'] - LUMP[('1', '1999-04~')]['mdd']
    c1_ = PAIR['d_succ'] >= 0.05 - 1e-12
    c2_ = dm >= -0.02 - 1e-12
    KEEP2 = c1_ and c2_
    JL = (f"② 유지" if KEEP2 else "① (달러 발행어음 100%)") + f" — 도달 차(IEF 풀 · 짝) {PAIR['d_succ']*100:+.1f}%p {'≥' if c1_ else '<'} +5%p · 1999-04~ MDD 차 {dm*100:+.1f}%p {'(2%p 넘게 안 나빠짐)' if c2_ else '(2%p 넘게 나빠짐)'}"
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    sp_ = lambda v: f"{v*100:+.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    ox = lambda b: '통과' if b else '실패'
    NM = {'1': '① 달러 발행어음 100%', '2': '② v6 방식(IEF 위면 IEF 50% + 발행어음 50%)'}
    npass = sum(t['ok'] for t in TEST)
    L = ['# 46단계. 방어자산 두 가지 비교 — ① 달러 발행어음 100% vs ② v6 방식(IEF 200일선 필터 50%)', '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 룰 = 8월 룰 고정 · 보유 QQQ 1배 · 부트스트랩 {NB}경로 · **측정만 · 룰 숫자 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         f"## 판정: **{JL}**", '',
         '사전 등록: "②가 ①보다 세후 도달 확률(IEF 풀, 짝) +5%p 이상 높고, 1999-04~ MDD 가 2%p 넘게 나빠지지 않으면 ② 유지. 아니면 ①."', '',
         f"> **IEF 대체 주의**: IEF 는 2002-07-30 상장이고 200일선은 그 뒤 200거래일이 쌓여야 생김({DS[II0 + 199]}부터). 실제로 ②가 처음 IEF 를 든 날 = {first_on}. "
         f"**1999-04~ 줄의 ②는 IEF 가 없거나 200일선을 못 구하는 날을 발행어음으로 대체**했음(실제 v6 봇도 IEF 조회 실패 시 현금 폴백). 그래서 1999-04 ~ {first_on} 전까지 ②는 ①과 같음. 2002-07~ 줄도 같이 냄.", '',
         '| 구성 | CAGR | MDD | Calmar | 2022 방어 구간 | 적립 7년 최악 / 하위10% / 중앙 | 도달 | 원금손실 |', '|---|---|---|---|---|---|---|---|']
    for pn in ('1999-04~', '2002-07~'):
        for cfg in ('1', '2'):
            x, d_ = LUMP[(cfg, pn)], DCA[(cfg, pn)]
            b = BT['v' + cfg]
            extra = f" (표준 풀 {pc_(BT['vs']['succ'])})" if cfg == '1' else ''
            extra2 = f" (표준 풀 {pc_(BT['vs']['below'])})" if cfg == '1' else ''
            L.append(f"| {NM[cfg]} · {pn}{' (IEF 전 발행어음 대체)' if cfg == '2' and pn == '1999-04~' else ''} | {pc_(x['cagr'])} | {pc_(x['mdd'])} | **{x['calmar']:.2f}** | {sp_(W[cfg])} | {d_[0]:.3f} / {d_[1]:.3f} / {d_[2]:.3f} | **{pc_(b['succ'])}**{extra} | {pc_(b['below'])}{extra2} |")
    L += ['',
          '- 거치식 = 1억 · 왕복 0.1%(QQQ 한쪽 0.05% + IEF 몫 한쪽 0.05%) · CAGR/MDD/Calmar 는 비용 반영. 2022 방어 구간 = 2022-03-04 매도 체결 → 2023-02-22 재매수 체결 방어 묶음 수익(비용 0 · 29단계 표 기준. 비용 반영 시 ① '
          f"{sp_(WC['1'])} · ② {sp_(WC['2'])}).",
          '- 적립 7년 = 29단계 방식(평가액 ÷ 원금 · 비용 반영 곡선), 각 줄의 구간 안 7년 창 전부' + f" (1999-04~ {DCA[('n', '1999-04~')]}창 · 2002-07~ {DCA[('n', '2002-07~')]}창).",
          f"- 도달 · 원금손실 = 45단계 세후 엔진(9.58억 · 원금 {PRIN40/1e8:.2f}억) · **IEF 풀**(IEF 수익 있는 날 {DS[P0 + 1]} ~ {DS[-1]} 만으로 252일 블록 · {NB}경로) 에서 ①·②를 **같은 경로로 짝지어** 잼 — 구간 칸과 무관하게 같은 값. "
          f"① 의 '표준 풀' = 45단계와 같은 1999-04~ 풀 · 같은 경로(45단계 22.4% · 4.0% 재현).", '',
          '## 짝 비교 (IEF 풀 · 같은 경로)', '',
          '| 항목 | 값 |', '|---|---|',
          f"| 도달 ① → ② | {pc_(BT['v1']['succ'])} → {pc_(BT['v2']['succ'])} (**{pp_(PAIR['d_succ'])}**) |",
          f"| 원금 손실 ① → ② | {pc_(BT['v1']['below'])} → {pc_(BT['v2']['below'])} ({pp_(PAIR['d_below'])}) |",
          f"| ②만 도달 / ①만 도달 경로 | {pc_(PAIR['only2'])} / {pc_(PAIR['only1'])} |",
          f"| ②가 ① 보다 세후 큰 경로 | {pc_(PAIR['v2_gt'])} |",
          f"| 세후 차(② − ①) 중앙 | {PAIR['med_diff']/1e4:,.0f}만 원 |",
          f"| 하위 10% ① / ② | {eok(BT['v1']['p10'])} / {eok(BT['v2']['p10'])} |",
          f"| 중앙 ① / ② | {eok(BT['v1']['p50'])} / {eok(BT['v2']['p50'])} |",
          f"| 7년 중 방어 날 비율 · 방어 날 중 IEF 보유 비율(경로 평균) | {pc_(PAIR['dshare'])} · {pc_(PAIR['onshare'])} |",
          f"| (참고) 표준 풀 ① 도달 · 원금 손실 · 하위 10% · 중앙 | {pc_(BT['vs']['succ'])} · {pc_(BT['vs']['below'])} · {eok(BT['vs']['p10'])} · {eok(BT['vs']['p50'])} |", '',
          f"실제 자료에서 방어 날 중 ②가 IEF 를 들고 있던 비율: 1999-04~ {pc_(SHARE['1999-04~'][0])}({SHARE['1999-04~'][1]}일) · 2002-07~ {pc_(SHARE['2002-07~'][0])}({SHARE['2002-07~'][1]}일).", '',
          '## 정의', '',
          '- ① = 방어 중 전액 달러 발행어음(DTB3 − 0.4%p, 0 미만 0) = 29단계 기준선 D0\'.',
          '- ② = 29단계 틀 comps {IEF 0.5, 발행어음 0.5} + filt=True. 매도 체결일 종가에 반반으로 나누고(방어 중 리밸런싱 없음), IEF 몫은 매일 **전날 종가**가 IEF 자기 200일선(수정종가 단순 200일) 위면 IEF, 아래면 발행어음으로 **그날 종가 전환**. 발행어음 몫엔 필터 없음. 비용 = 29단계(QQQ 한쪽 0.05% · IEF 사기/팔기/전환 한쪽 0.05% · 발행어음 0).',
          '- 룰 = 8월 룰(^NDX 200일선 아래 15일 · HY 126일 저점 +1.0%p 5일 · 복귀 15일 · 20일 · HY d=1), 신호 다음 날 종가 체결.', '',
          '## 방법', '',
          '1. 거치식: 45단계 simulate(QQQ 1배 곡선 · 8월 룰 · 왕복 0.1%) 의 현금 일수익 자리에 방어 묶음 일수익(def_curve)을 넣음. ①은 45단계와 같은 곡선.',
          '2. 2022 창: 29단계 방어 창 표와 같은 정의(매도 체결일 종가 → 재매수 체결일 종가, 비용 0).',
          '3. 적립 7년: 29단계 ⑤ 와 같은 dca_roll(매월 말 300만 + 2월 3,300만, 7년 뒤 평가 ÷ 원금).',
          f"4. 세후 도달: 45단계 run(ISA · 해외 두 계좌 · 22% · 9.9% · 적립 s=1.0 · 2033 말 평가 · 9.58억) 그대로, 현금 지수 CA 자리에 방어 묶음 지수만 바꿔 넣음. 경로는 IEF 풀(QQQ · ^NDX · HY · DTB3 · IEF 일수익을 같은 날짜 블록으로) · 시드 SEED+1({SEED + 1}) · 경로 위 IEF 200일선은 경로 IEF 지수로 계산.", '',
          '## 시험', '', f"**{npass} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {ox(t['ok'])} |")
    L += ['', '## 제가 정한 것', '',
          f"1. **IEF 시세** = Yahoo 수정종가(분배금 재투자), QQQ 달력에 앞 값 채움(29단계와 같음). **IEF 200일선** = 상장일부터 200거래일 쌓인 뒤에만 계산({DS[II0 + 199]}부터 · 방어 중 실제 첫 IEF 보유 {first_on}), 그 전엔 판단 불가 → 발행어음. "
          '29단계 s29_lib 은 상장 전을 0 으로 채워 상장 직후 200일선이 낮게 나오지만 이번엔 그 방식을 안 씀(2004-11~ 는 두 방식이 같음 — sim_def 대조 시험).',
          '2. **2002-07~ 시작일** = 2002-07-31(29단계 C02 와 같음). 이 날 룰이 방어 중이면 그 방어 묶음 상태(1999-04~ 곡선의 상태)를 그대로 이어받음. 2002-07 ~ 2003-04-03 재매수까지의 방어는 IEF 200일선이 없어 ②도 발행어음.',
          '3. **2022 창은 비용 0**(29단계 표 기준, 재현 시험 때문). 비용 반영 값은 표 아래에 적음.',
          '4. **세후 엔진의 IEF 몫 과세**: 45단계 엔진은 방어 중 현금 수익(발행어음 이자)을 과세하지 않음 → IEF 몫 매매 차익 · 차손도 똑같이 과세하지 않음(방어 묶음을 한 덩어리로 봄 · 29단계 10번의 "내부 매매 과세 없음" 과 같은 단순화). IEF 가 번 경우 ②에 조금 유리, 잃은 경우 손실 공제를 안 받아 조금 불리. 환율 없음(45단계 엔진 그대로). 방어 중 들어온 적립금도 그 묶음 수익률로 굴림.',
          f"5. **IEF 풀** = IEF 수익이 있는 날({DS[P0 + 1]} ~ {DS[-1]}) 만으로 252일 블록 {YEARS + 1}개 · 1,000경로. 시드 = SEED+1(45단계 표준 풀의 시드 값), 풀 길이가 달라 표준 풀과 같은 경로는 아님 → ①은 표준 풀 값(22.4%)을 따로 병기. 경로 시작값(^NDX · HY · 금리) = 풀 첫날({DS[P0]}) 값(표준 풀은 1999-04-01 값).",
          '6. **판정의 MDD** = 1999-04~ 거치식(비용 반영) MDD. "2%p 넘게 나빠지지 않음" = MDD② − MDD① ≥ −2%p.',
          '7. **IEF 필터 판정** 은 IEF ≥ 200일선 이면 위(같으면 위 · 29단계와 같음).', '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE46_sample.md' if SAMPLE else 'STAGE46_defense_asset.md')
    write_md(OUT, L)
    if not SAMPLE:
        _json.dump({'judge': JL, 'keep2': KEEP2, 'mdd_diff': dm, 'pair': PAIR, 'boot': BT,
                    'lump': {f"{c}|{p}": {k: v for k, v in x.items() if k != 'eq'} for (c, p), x in LUMP.items()},
                    'win2022_cost0': W, 'win2022_cost': WC, 'dca': {f"{c}|{p}": v for (c, p), v in DCA.items()},
                    'ief_share_real': SHARE, 'first_ief_day': first_on, 'test': TEST, 'nb': NB},
                   open(BASE_DIR / 'STAGE46_defense_asset.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(JL)
    print('시험', npass, '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
