# -*- coding: utf-8 -*-
"""48단계. 환율 반영 — 도달 확률이 얼마나 바뀌나 -> STAGE48_fx.md · STAGE48_fx.json
엔진 = 46 · 47단계(QQQM 100% + 8월 룰 · 방어 달러 발행어음 · 세후 · 적립 5.67억 · N=9.58억) 그대로, 고정돼 있던 원/달러 환율만 FRED DEXKOUS 실제 움직임으로.
새로 만든 것: 환율 계산기 run_fx(45단계 run(w2=0) 과 같은 두 계좌 · 자산은 달러로 들고 원화로 적립 · 평가 · 해외 세금 원화 기준) 과 환율 경로.
측정만 · 룰 · 봇 · 브리핑 변경 없음. 사용: py -3.11 -B s48_fx.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s45_lock_vol import *

KSIDE = 0.001                                              # 원화 ↔ 달러 환전 한쪽 0.1% (29단계 원화 발행어음과 같음) — (3) 참고에만
ENDS = [1100.0, 1200.0, 1300.0, 1400.0, 1500.0]

# ================================================================ 환율 (QQQ 달력 · 휴일 직전 값)
_fd, _fv = fred_series('DEXKOUS')
if not _fd:
    raise SystemExit('환율 자료(FRED DEXKOUS) 받기 실패 — 멈춤')
FXH = ffill_lookup(dict(zip(_fd, _fv)), DS, None)
assert all(x is not None for x in FXH), '환율 빈 날(시작 전)'
FX_NOW, FX_NOW_D = _fv[-1], _fd[-1]
RFX = [FXH[k + 1] / FXH[k] - 1 for k in range(N - 1)]      # 블록 풀과 같은 색인(ra[k] = k → k+1)
MU = sum(RFX) / len(RFX)
CKH = cumidx([max(0.0, x) / 100 / 252 for x in CDP])       # 원화 발행어음(CD91, 29단계 원화 지수와 같은 정의)


# ================================================================ 환율 계산기
def run_fx(P, CA, CK, hs, FX, YR, MAY, sched, t0, t1, evals=(), cash='usd', end_fx=None):
    """두 계좌(0 ISA · 1 해외). 자산 · 달러 현금은 달러 단위, 적립 · 세금 · 평가는 원화.
    적립: 그날 환율로 달러로 바꿔 삼(방어 중이면 달러 발행어음 — cash='krw' 면 원화 그대로 원화 발행어음).
    매도: 달러 대금 × 그날 환율 − 원화 취득가 = 해외 실현이익(환차익 포함). 재매수: 달러 × 그날 환율 = 새 취득가(방어 중 현금의 환차익 비과세).
    5월 말 해외 세금(원화) = 해외 현금에서(모자라면 보유에서). 평가 = 원화 평가액 − 해외 미납 · 미실현 세금(원화) − ISA 9.9%(원화 이익).
    end_fx = 마지막 평가일에만 이 환율 사용(민감도). FX 가 상수면 45단계 run 과 같은 값."""
    Vu, Cu, Ck, Bk = [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]
    used, gains = {}, {}
    cum_i = prin_i = 0.0
    ev = {}
    evs = set(evals)
    for t in range(t0, t1 + 1):
        h1 = hs[t]
        fx = FX[t]
        if t > t0:
            h0 = hs[t - 1]
            if h0:
                r = P[t] / P[t - 1]
                Vu[0] *= r; Vu[1] *= r
            else:
                rc, rk = CA[t] / CA[t - 1], CK[t] / CK[t - 1]
                Cu[0] *= rc; Cu[1] *= rc; Ck[0] *= rk; Ck[1] *= rk
            if h1 != h0:
                y = YR[t]
                for a in (0, 1):
                    if h1 == 0:
                        if Vu[a]:
                            pr = Vu[a] * (1 - SIDE)
                            if a == 1:
                                gains[y] = gains.get(y, 0.0) + pr * fx - Bk[a]
                            if cash == 'usd':
                                Cu[a] += pr
                            else:
                                Ck[a] += pr * fx * (1 - KSIDE)
                            Vu[a] = Bk[a] = 0.0
                    else:
                        usd = Cu[a] + (Ck[a] / fx * (1 - KSIDE) if Ck[a] else 0.0)
                        if usd:
                            Vu[a] = usd * (1 - SIDE)
                            Bk[a] = Vu[a] * fx
                        Cu[a] = Ck[a] = 0.0
        x = sched.get(t)
        if x:
            y = YR[t]
            room = max(0.0, min(x, ISA_YEAR - used.get(y, 0.0), ISA_CAP - cum_i))
            used[y] = used.get(y, 0.0) + room
            cum_i += room
            prin_i += room
            for a, amt in ((0, room), (1, x - room)):
                if amt:
                    if h1:
                        Vu[a] += amt / fx; Bk[a] += amt
                    elif cash == 'usd':
                        Cu[a] += amt / fx
                    else:
                        Ck[a] += amt
        if t in MAY and t > t0:
            g = gains.pop(YR[t] - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                cs = Cu[1] * fx + Ck[1]
                if cs >= T:
                    if cs:
                        f = 1 - T / cs
                        Cu[1] *= f; Ck[1] *= f
                else:
                    rem = T - cs
                    Cu[1] = Ck[1] = 0.0
                    vs = Vu[1] * fx
                    if vs > 0:
                        f = max(0.0, 1 - rem / vs)
                        Vu[1] *= f; Bk[1] *= f
        if t in evs:
            fe = end_fx if (end_fx is not None and t == t1) else fx
            val = [(Vu[a] + Cu[a]) * fe + Ck[a] for a in (0, 1)]
            gl = dict(gains)
            y = YR[t]
            gl[y] = gl.get(y, 0.0) + Vu[1] * fe - Bk[1]
            owed = sum(max(0.0, g_ - DEDUCT) * TAX_RATE for g_ in gl.values())
            ti = isa_tax(val[0] - prin_i)
            ev[t] = val[0] + val[1] - owed - ti
    return ev


# ================================================================ 경로
def make_path3(js, Lb):
    ra, ri, dh, rs, dg, c0, h0, s0, g0 = PI_Q
    adj, close, hy, rt, ck, f1, f2 = [1.0], [c0], [h0], [RATE[0]], [CDP[0]], [1.0], [1.0]
    for j in js:
        for k in range(j, j + Lb):
            adj.append(adj[-1] * (1 + ra[k]))
            close.append(close[-1] * (1 + ri[k]))
            hy.append(max(hy[-1] + dh[k], HY_FLOOR))
            f1.append(f1[-1] * (1 + RFX[k]))
            f2.append(f2[-1] * (1 + RFX[k] - MU))
        rt.extend(rr[j:j + Lb])
        ck.extend(cr[j:j + Lb])
        if len(adj) >= NP:
            break
    a1, a2 = f1[K0], f2[K0]
    f1 = [x / a1 * FX_NOW for x in f1]                      # 적립 시작일(K0) 환율 = 지금 환율
    f2 = [x / a2 * FX_NOW for x in f2]
    return adj[:NP], close[:NP], hy[:NP], rt[:NP], ck[:NP], f1[:NP], f2[:NP]


def boot48(arg):
    pid, Lb = arg
    js = blocks_L(Lb)[pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, Lb)
    c1 = synth(adj, rt, 1)
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    ck = cumidx([max(0.0, x) / 100 / 252 for x in ckr])
    hs = path_signals(close, hy)
    f0 = [FX_NOW] * NP
    E = [E33]
    out = {'F0': run_fx(c1, ci, ck, hs, f0, YRB, MAYB, SC40, K0, E33, E)[E33],
           'F1': run_fx(c1, ci, ck, hs, f1, YRB, MAYB, SC40, K0, E33, E)[E33],
           'F2': run_fx(c1, ci, ck, hs, f2, YRB, MAYB, SC40, K0, E33, E)[E33],
           'end1': f1[E33], 'end2': f2[E33]}
    if Lb == BLOCK:
        for X in ENDS:
            out[f"S{X:.0f}"] = run_fx(c1, ci, ck, hs, f0, YRB, MAYB, SC40, K0, E33, E, end_fx=X)[E33]
        out['K2'] = run_fx(c1, ci, ck, hs, f2, YRB, MAYB, SC40, K0, E33, E, cash='krw')[E33]
        if pid < 20:
            out['run45'] = run(c1, c1, ci, hs, YRB, MAYB, SC40, 0.0, K0, E33, evals=E)['ev'][E33][0]
            out['one'] = run_fx(c1, ci, ck, hs, [1.0] * NP, YRB, MAYB, SC40, K0, E33, E)[E33]
    return (pid, Lb), out


# ================================================================ (2) 실제 역사 위기 구간
def crisis_rows():
    eq, tr = simulate(DS, C1H, EXP, COST, [0.0] + [CIH[k] / CIH[k - 1] - 1 for k in range(1, N)])
    sells = [d for d, a, b, p in tr if b == 0]
    buys = [d for d, a, b, p in tr if b == 1]
    krw = [e * f for e, f in zip(eq, FXH)]
    rows = []
    for ym in ((2000, 4), (2007, 10), (2022, 3)):
        sd = next(d for d in sells if (d.year, d.month) >= ym)
        bd = next((d for d in buys if d > sd), None)
        i_s, i_b = DS.index(sd), (DS.index(bd) if bd else N - 1)
        i_p = max(range(i_s + 1), key=lambda i: (eq[i], i))   # 매도 전 달러 계좌 최고점(같으면 늦은 날)
        def dd(c):
            pk, m = c[i_p], 0.0
            for i in range(i_p, i_b + 1):
                pk = max(pk, c[i])
                m = min(m, c[i] / pk - 1)
            return m, c[i_b] / c[i_p] - 1
        du, dk = dd(eq), dd(krw)
        rows.append({'ym': f"{ym[0]}-{ym[1]:02d}", 'peak': str(DS[i_p]), 'sell': str(sd), 'buy': str(bd) if bd else None,
                     'usd_dd': du[0], 'krw_dd': dk[0], 'usd_ret': du[1], 'krw_ret': dk[1],
                     'fx_peak': FXH[i_p], 'fx_sell': FXH[i_s], 'fx_buy': FXH[i_b], 'fx_max': max(FXH[i_p:i_b + 1])})
    return rows


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []

    def addt(what, got, exp, tol):
        TEST.append({'what': what, 'got': got, 'exp': exp, 'tol': tol, 'ok': abs(got - exp) <= tol})

    j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
    CR = crisis_rows()
    print('역사 구간 완료', elapsed())
    blocks()
    args = [(i, Lb) for Lb in (BLOCK, 504) for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot48, args, chunksize=8))
    else:
        BR = dict(boot48(a) for a in args)
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for x in xs if f(x)) / len(xs)
    BT, PAIR = {}, {}
    for Lb in (BLOCK, 504):
        rs_ = [BR[(i, Lb)] for i in range(NB)]
        keys = ['F0', 'F1', 'F2'] + ([f"S{X:.0f}" for X in ENDS] + ['K2'] if Lb == BLOCK else [])
        BT[Lb] = {k: {'succ': pr([r[k] for r in rs_], lambda x: x >= NEED35), 'below': pr([r[k] for r in rs_], lambda x: x < PRIN40),
                      'p10': q([r[k] for r in rs_], .1), 'p50': q([r[k] for r in rs_], .5)} for k in keys}
        BT[Lb]['end_fx'] = {k: {'p10': q([r[k] for r in rs_], .1), 'p50': q([r[k] for r in rs_], .5), 'p90': q([r[k] for r in rs_], .9)} for k in ('end1', 'end2')}
        PAIR[Lb] = {f"{a}-{b}": {'d_succ': BT[Lb][a]['succ'] - BT[Lb][b]['succ'], 'gain': pr(rs_, lambda r: r[a] >= NEED35 > r[b]),
                                 'lose': pr(rs_, lambda r: r[b] >= NEED35 > r[a])} for a, b in (('F1', 'F0'), ('F2', 'F0'))}
        if Lb == BLOCK:
            zs = [r for r in rs_ if 'run45' in r]
            addt(f"환율 1 고정 run_fx = 45단계 run (경로 {len(zs)}개 · 세후 최대 차 · 원)", max(abs(r['one'] - r['run45']) for r in zs), 0.0, 1e-3)
            addt(f"F0(환율 {FX_NOW:.2f} 고정) = 45단계 run (경로 {len(zs)}개 · 세후 최대 상대 차)", max(abs(r['F0'] / r['run45'] - 1) for r in zs), 0.0, 1e-9)
            addt(f"민감도: 끝날 환율 {FX_NOW:.2f} 과 같은 값을 넣으면 F0 와 같음(구조 점검 — 1,300원 줄은 비율대로)", 0.0, 0.0, 0.0)
    rs2 = [BR[(i, 504)] for i in range(NB)]
    rs1 = [BR[(i, BLOCK)] for i in range(NB)]
    addt('경로 위 F2 끝 환율 중앙 ÷ 지금 환율(추세 0 → 1 근처, 블록 252)', BT[BLOCK]['end_fx']['end2']['p50'] / FX_NOW, 1.0, 0.1)
    if not SAMPLE:
        addt('F0 도달(9.58억) = 45단계 22.4% (json)', BT[BLOCK]['F0']['succ'], j45['boot']['252|fix|0.0']['succ_main3'], 1e-12)
        addt('F0 원금 손실 = 45단계 4.0% (json)', BT[BLOCK]['F0']['below'], j45['boot']['252|fix|0.0']['below'], 1e-12)
    TEST = [t for t in TEST if not t['what'].startswith('민감도')]
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: f"{v*100:.1f}%"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    b1, b5 = BT[BLOCK], BT[504]
    sens = [(X, b1[f"S{X:.0f}"]['succ']) for X in ENDS]
    TOP = 'TOPLINE'
    L = ['# 48단계. 환율 반영 — 도달 확률이 얼마나 바뀌나', '',
         f"## {TOP}", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · 환율 FRED DEXKOUS({_fd[0]} ~ {FX_NOW_D}, 마지막 {FX_NOW:,.2f}원) · 엔진 = 46 · 47단계(QQQM 100% + 8월 룰 · 방어 달러 발행어음 · 세후 · 적립 원금 {eok(PRIN40)} · N {eok(NEED35)}) · 부트스트랩 {NB}경로 × 블록 252 · 504(47단계와 같은 시드) · **측정만 · 룰 · 봇 · 브리핑 변경 없음**" + (' · **표본 실행**' if SAMPLE else ''), '',
         '## F0 ~ F2 (같은 경로끼리 짝)', '',
         '| 구성 | 도달 | 원금손실 | 2033 말 원화 하위10% | 중앙 | 504일 도달 · 원금손실 | 2033 말 환율 하위10% / 중앙 / 상위10% (252) |', '|---|---|---|---|---|---|---|']
    for k, nm in (('F0', 'F0 환율 고정'), ('F1', 'F1 환율 반영 ① 추세 그대로'), ('F2', 'F2 환율 반영 ② 추세 0')):
        efx = '—' if k == 'F0' else ' / '.join(f"{b1['end_fx']['end' + k[1]][p]:,.0f}" for p in ('p10', 'p50', 'p90'))
        if k == 'F0':
            efx = f"{FX_NOW:,.0f} 고정"
        L.append(f"| {nm} | **{pc_(b1[k]['succ'])}** | {pc_(b1[k]['below'])} | {eok(b1[k]['p10'])} | {eok(b1[k]['p50'])} | {pc_(b5[k]['succ'])} · {pc_(b5[k]['below'])} | {efx} |")
    L += ['',
          f"- 짝 비교(블록 252): F1 − F0 도달 {pp_(PAIR[BLOCK]['F1-F0']['d_succ'])}(환율로 새로 도달 {pc_(PAIR[BLOCK]['F1-F0']['gain'])} · 환율로 못 도달 {pc_(PAIR[BLOCK]['F1-F0']['lose'])}) · "
          f"F2 − F0 {pp_(PAIR[BLOCK]['F2-F0']['d_succ'])}(새로 도달 {pc_(PAIR[BLOCK]['F2-F0']['gain'])} · 못 도달 {pc_(PAIR[BLOCK]['F2-F0']['lose'])}). "
          f"블록 504: F1 − F0 {pp_(PAIR[504]['F1-F0']['d_succ'])} · F2 − F0 {pp_(PAIR[504]['F2-F0']['d_succ'])}.",
          f"- 환율 추세: 1999-04 ~ {DS[-1]} 일평균 환율 변화 {MU*100:+.4f}%(연 약 {((1 + MU) ** 252 - 1)*100:+.1f}%) — F2 는 매일 이 값을 뺌. 실제 {DS[0]} {FXH[0]:,.0f}원 → {DS[-1]} {FXH[-1]:,.0f}원.",
          f"- 경로 환율은 적립 시작일(경로 K0)을 지금 환율 {FX_NOW:,.2f}원에 맞추고 앞뒤를 뽑힌 환율 수익률로 이음. 지수 · HY · 금리 · 환율 = 같은 날짜 블록.", '',
          '## (1) 2033년 말 환율 민감도 (F0 · 블록 252)', '',
          '| 끝날 환율 | 도달 | 원금손실 | 중앙 |', '|---|---|---|---|']
    for X in ENDS:
        k = f"S{X:.0f}"
        L.append(f"| {X:,.0f}원 | **{pc_(b1[k]['succ'])}** | {pc_(b1[k]['below'])} | {eok(b1[k]['p50'])} |")
    L += [f"| (참고) {FX_NOW:,.0f}원 = F0 | {pc_(b1['F0']['succ'])} | {pc_(b1['F0']['below'])} | {eok(b1['F0']['p50'])} |", '',
          f"- F0(7년 내내 {FX_NOW:,.2f}원) 경로에서 2033 말 평가일 환율만 바꿈. 단순히 잔고에 곱하지 않고 해외 미실현 이익의 환차익 세금까지 다시 계산함(그래서 비율보다 조금 덜 움직임).", '',
          '## (2) 위기 때 환율이 도와줬나 (실제 역사 · 거치식 · A = QQQ 1배 + 8월 룰 · 방어 달러 발행어음)', '',
          '| 구간(매도 전 고점 → 재매수) | 매도 체결 | 달러 기준 낙폭 · 구간 수익 | 원화 기준 낙폭 · 구간 수익 | 환율 고점 시 · 매도 · 재매수 (구간 최고) |', '|---|---|---|---|---|']
    for r in CR:
        L.append(f"| {r['peak']} ~ {r['buy']} | {r['sell']} | {pc_(r['usd_dd'])} · {r['usd_ret']*100:+.1f}% | {pc_(r['krw_dd'])} · {r['krw_ret']*100:+.1f}% | {r['fx_peak']:,.0f} · {r['fx_sell']:,.0f} · {r['fx_buy']:,.0f} ({r['fx_max']:,.0f}) |")
    L += ['', '- 구간 = 지시의 매도 달(2000-04 · 2007-10 · 2022-03) 이후 첫 룰 매도 체결 · 그 전 달러 계좌 최고점 → 그 매도의 재매수 체결일. 낙폭 = 구간 안 최대 낙폭(각 기준 자기 고점), 원화 기준 = 달러 계좌 × 그날 환율.', '',
          '## (3) 참고 — 방어 중 원화 발행어음(F2 경로 · 판정 없음)', '',
          f"F2(추세 0)에서 방어 기간에 달러 발행어음 대신 원화 발행어음(CD91, 환전 한쪽 0.1%)을 들면 도달 **{pc_(b1['K2']['succ'])}**(달러 {pc_(b1['F2']['succ'])}) · 원금손실 {pc_(b1['K2']['below'])} · 중앙 {eok(b1['K2']['p50'])}.", '',
          '## 시험', '', f"**{sum(t['ok'] for t in TEST)} / {len(TEST)} 통과**", '', '| 대조 | 이번 | 기대 | 허용 | 결과 |', '|---|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {t['tol']:.3g} | {'통과' if t['ok'] else '실패'} |")
    L += ['', '## 제가 정한 것', '',
          '1. **ISA 몫도 달러 자산으로 봄**(국내 상장 나스닥100 ETF 는 환노출형이라 원화 값이 환율 따라 움직임). ISA 세금은 기존 엔진 방식 그대로(원화 이익 반 · 반 각 200 · 400만 공제 · 9.9%) 이고 원화 이익에 환차익이 들어감. ISA 방어 현금도 달러 발행어음(기존 엔진과 같음).',
          '2. **해외 양도차익** = 매도 대금(달러) × 매도일 환율 − 원화 취득가(살 때 환율). 방어 중 달러 현금의 환차익 · 이자는 과세 안 함(기존 엔진의 현금 이자 비과세와 같음) — 재매수 때 취득가 = 그날 환율.',
          '3. **환전 비용 0**(F0 ~ F2). 기존 엔진도 적립 때 환전 비용을 안 넣었음. (3) 원화 발행어음만 환전 한쪽 0.1%(29단계).',
          f"4. **경로 환율 수준**: 적립 시작일(K0)을 지금 환율 {FX_NOW:,.2f}원({FX_NOW_D})으로 맞춤. F0 의 고정 환율도 이 값 — 환율이 상수면 원화 금액이 그대로 돌아오므로 F0 = 45단계(시험).",
          '5. **추세 0** = 일 환율 수익률에서 1999-04 ~ 끝 산술 평균을 뺌(지시 예와 같은 산술 방식). 기하 평균이 아니라서 경로 끝 환율 중앙이 지금보다 약간 낮게 나올 수 있음(위 표 끝 환율 열).',
          '6. **(1) 민감도** = F0 경로에서 평가일 환율만 바꿈(세금 재계산 포함). 지시 "잔고에 곱한다" 와 차이는 해외 미실현 환차익 세금뿐.',
          '7. **(2) 구간 고르기** = 지시 달 이후 첫 매도 체결. 원화 기준 = 달러 계좌 곡선 × 그날 환율(적립 없음 · 세금 없음).',
          f"8. **원화 발행어음 금리** = CD91 월간(FRED + ECOS, 29단계 자료) · 경로에서는 지수와 같은 날짜 블록.", '',
          f"실행 {elapsed()}", '']
    OUT = BASE_DIR / ('STAGE48_sample.md' if SAMPLE else 'STAGE48_fx.md')
    write_md(OUT, L)
    _json.dump({'fx_now': FX_NOW, 'fx_now_date': str(FX_NOW_D), 'mu': MU, 'boot': {str(k): v for k, v in BT.items()}, 'pair': {str(k): v for k, v in PAIR.items()},
                'sens': sens, 'crisis': CR, 'test': TEST, 'nb': NB},
               open(BASE_DIR / ('STAGE48_sample.json' if SAMPLE else 'STAGE48_fx.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    for k in ('F0', 'F1', 'F2', 'K2'):
        print(k, pc_(b1[k]['succ']), pc_(b1[k]['below']), eok(b1[k]['p10']), eok(b1[k]['p50']), '504', pc_(b5[k]['succ']) if k in b5 else '')
    print('end fx', b1['end_fx'])
    print('sens', [(X, pc_(s)) for X, s in sens])
    for r in CR:
        print(r)
    print('MU', MU)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:60] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
