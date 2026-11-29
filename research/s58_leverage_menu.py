# -*- coding: utf-8 -*-
"""58단계. 1배~2배 결정 자료 — 같은 자로 나란히. 측정만 · 판정 없음 · 봇 · 룰 변경 없음.
공통: 46단계 세후 엔진(N = 9.58억 · 1,000경로 · 같은 시드 · 블록 252) · 8월 룰 · 방어 = 달러 발행어음. 배율 L = 1 ~ 2배(적립금을 1배 · 2배에 나눠 넣기 · 팔아서 맞추지 않음).
1 기본표 · 2 실제 배율 흔들림(+ 연 1회 2월 맞춤) · 3 환율(48단계 F2 · 끝 환율 1,100 / 1,300 / 1,500) · 4 아내분 소득 버퍼 · 5 실제 상품(ISA 418660 하루 늦음 · 보수).
엔진 = 57단계 eng(x = 0 이면 45단계 run 과 같음). 사용: py -3.11 -B s58_leverage_menu.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s57_video_ladder import *
from s48_fx import RFX, MU, FX_NOW, FX_NOW_D, make_path3

LS = [1.0, 1.25, 1.5, 1.75, 2.0]
XFX = [1100.0, 1300.0, 1500.0]
FEE_K = 0.0025                                                       # 418660 총보수(지시: 상품 보수 차이) — 2배 합성식의 0.95% 자리에
BUF_K0 = 24                                                          # 2029-01(지시)
STEER = {BM[k] for k in range(84) if k % 12 == 1}                    # 2월 말(인센 들어오는 달)
L5 = [1.5, 2.0]
V5 = [('d', '하루 늦음만'), ('f', '보수 차이만'), ('df', '둘 다'), ('dfa', '둘 다 + ISA 1배도 하루 늦음(참고)')]


def synth_fee(adj, rate, fee):
    out = [1.0]
    for k in range(1, len(adj)):
        x = 2 * (adj[k] / adj[k - 1] - 1 + GROSS / 252) - (rate[k] + 0.6) / 100 / 252 - fee / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return out


def buf_val(cdp, t_end):
    """아내분 버퍼: 2029-01 ~ 2033-12 월말마다 300만(세후) 원화 발행어음(CD91 − 0.2%p · 40단계 buffer_val 과 같은 식)."""
    idx = cumidx([max(0.0, z - 0.2) / 100 / 252 for z in cdp])
    return sum(BUF_MON * idx[t_end] / idx[BM[k]] for k in range(BUF_K0, 84))


def boot58(pid):
    js = blocks_L(BLOCK)[pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ck2 = synth_fee(adj, rt, FEE_K)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    hd = [hs[0]] + hs[:-1]
    HS4 = [hs] * 4
    Pb = [c1, c2, c1, c2]
    out = {'buf': buf_val(ckr, E33)}
    f0 = [FX_NOW] * NP
    for L in LS:
        w = L - 1
        r = eng(Pb, ci, HS4, None, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, track=True)
        out[('base', L)] = (r['at'], r['mdd'], r['f20'], r['levS'], r['lmin'], r['lmax'])
        out[('F2', L)] = eng(Pb, ci, HS4, f2, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33)['at']
        out[('F0', L)] = eng(Pb, ci, HS4, f0, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33)['at']
        for X in XFX:
            out[('S', L, X)] = eng(Pb, ci, HS4, f0, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, end_fx=X)['at']
        if L in (1.5, 1.75):
            r = eng(Pb, ci, HS4, None, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, track=True, steer=STEER)
            out[('steer', L)] = (r['at'], r['mdd'], r['f20'], r['levS'], r['lmin'], r['lmax'])
        if L in L5:
            for k, _ in V5:
                Pk = [c1, ck2 if 'f' in k else c2, c1, c2]
                Hk = [hd if k == 'dfa' else hs, hd if 'd' in k else hs, hs, hs]
                out[('isa', L, k)] = eng(Pk, ci, Hk, None, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33)['at']
    return pid, out


def lump_curve(w):
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    return [(1 - w) * a + w * b for a, b in zip(eqA, eq2)]


def year_returns(eq):
    out = {}
    last = {}
    for i, d in enumerate(DS):
        last[d.year] = i
    ys = sorted(last)
    for y0, y1 in zip(ys, ys[1:]):
        if y1 == DS[-1].year and DS[-1].month < 12:
            continue
        out[y1] = eq[last[y1]] / eq[last[y0]] - 1
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot58, range(NB), chunksize=4))
    else:
        BR = dict(boot58(i) for i in range(NB))
    print('부트스트랩', NB, elapsed())
    pr = lambda xs, f: sum(1 for z in xs if f(z)) / len(xs)
    rs = [BR[i] for i in range(NB)]

    def summ(key):
        v = [r[key][0] if isinstance(r[key], tuple) else r[key] for r in rs]
        d = {'succ': pr(v, lambda z: z >= NEED35), 'below': pr(v, lambda z: z < PRIN), 'p10': q(v, .1), 'p50': q(v, .5)}
        if isinstance(rs[0][key], tuple):
            d.update({'mdd50': q([r[key][1] for r in rs], .5), 'mdd10': q([r[key][1] for r in rs], .1), 'f20': sum(r[key][2] for r in rs) / NB,
                      'lev': sum(r[key][3] for r in rs) / NB, 'lmin50': q([r[key][4] for r in rs], .5), 'lmax50': q([r[key][5] for r in rs], .5),
                      'lmin10': q([r[key][4] for r in rs], .1), 'lmax90': q([r[key][5] for r in rs], .9),
                      'lmin_all': min(r[key][4] for r in rs), 'lmax_all': max(r[key][5] for r in rs)})
        return d

    BT = {}
    for L in LS:
        for k in (('base', L), ('F2', L), ('F0', L)) + tuple(('S', L, X) for X in XFX):
            BT[k] = summ(k)
        if L in (1.5, 1.75):
            BT[('steer', L)] = summ(('steer', L))
        if L in L5:
            for k, _ in V5:
                BT[('isa', L, k)] = summ(('isa', L, k))
        vb = [r[('base', L)][0] + r['buf'] for r in rs]
        BT[('buf', L)] = {'succ': pr(vb, lambda z: z >= NEED35), 'p50': q(vb, .5)}
    BUF50 = q([r['buf'] for r in rs], .5)
    if not SAMPLE:
        j45 = _json.load(open(BASE_DIR / 'STAGE45_lock_and_vol.json', encoding='utf-8'))
        for L in LS:
            TEST.append({'what': f"{L:g}배 도달 = 45단계 고정 배율 + 룰", 'got': BT[('base', L)]['succ'], 'exp': j45['boot'][f"252|fix|{L-1}"]['succ_main3'], 'tol': 1e-12})
            TEST.append({'what': f"{L:g}배 원금손실 = 45단계", 'got': BT[('base', L)]['below'], 'exp': j45['boot'][f"252|fix|{L-1}"]['below'], 'tol': 1e-12})
        j48 = _json.load(open(BASE_DIR / 'STAGE48_fx.json', encoding='utf-8')) if (BASE_DIR / 'STAGE48_fx.json').exists() else None
        if j48:
            try:
                TEST.append({'what': '1배 F2 도달 = 48단계 F2', 'got': BT[('F2', 1.0)]['succ'], 'exp': j48['boot']['252']['F2']['succ'], 'tol': 1e-12})
                TEST.append({'what': '1배 F2 원금손실 = 48단계 F2', 'got': BT[('F2', 1.0)]['below'], 'exp': j48['boot']['252']['F2']['below'], 'tol': 1e-12})
                for X in XFX:
                    TEST.append({'what': f"1배 끝 환율 {X:,.0f}원 도달 = 48단계 S{X:.0f}", 'got': BT[('S', 1.0, X)]['succ'], 'exp': j48['boot']['252'][f"S{X:.0f}"]['succ'], 'tol': 1e-12})
            except (KeyError, TypeError):
                pass
    TEST.append({'what': '환율 고정(지금 환율) 엔진 = 환율 없는 엔진 경로별 최대 상대차', 'got': max(abs(r[('F0', L)] / r[('base', L)][0] - 1) for r in rs for L in LS), 'exp': 0.0, 'tol': 1e-9})
    # ---------------------------------------------------------------- 실제 1999-04~ 거치식
    REAL = {}
    for L in LS:
        eq = lump_curve(L - 1)
        m = metrics(DS, eq)
        yr = year_returns(eq)
        wy = min(yr, key=yr.get)
        REAL[L] = {'cagr': m['cagr'], 'mdd': m['mdd'], 'calmar': m['cagr'] / abs(m['mdd']), 'final': eq[-1], 'worst_y': wy, 'worst': yr[wy]}
    print('실제', elapsed())
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    # ---------------------------------------------------------------- 보고서
    pc_ = lambda v: '—' if v is None else f"{v*100:.1f}%"
    sp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%"
    pp_ = lambda v: '—' if v is None else f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}억"
    L_ = ['# 58단계. 1배 ~ 2배 결정 자료 — 같은 자로 나란히', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로(45 · 46단계 같은 시드 · 블록 252) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · 8월 룰 · 방어 = 달러 발행어음 · "
          '**측정만 · 판정 없음 · 봇 · 룰 변경 없음**' + (' · **표본 실행**' if SAMPLE else ''), '',
          'L = 적립금을 1배(QQQM) 와 2배(합성 2배 · QLD 자리)에 (2 − L) : (L − 1) 로 나눠 넣음(45단계 방식 · 팔아서 맞추지 않음). 예: L = 1.5 · 매달 320만 → 1배 160만 + 2배 160만.', '',
          '## 1. 기본표', '',
          '| L | 도달 | 원금손실 | 2033 말 하위 10% · 중앙 | 1999-04~ 거치식 CAGR · MDD · Calmar | 최악의 한 해 | 적립 중 계좌 최대 낙폭 중앙 · 하위 10% | −20% 이하로 지낸 기간 |', '|---|---|---|---|---|---|---|---|']
    for L in LS:
        b, x = BT[('base', L)], REAL[L]
        L_.append(f"| {L:g} | **{pc_(b['succ'])}** | {pc_(b['below'])} | {eok(b['p10'])} · {eok(b['p50'])} | {pc_(x['cagr'])} · {sp_(x['mdd'])} · {x['calmar']:.2f} | {sp_(x['worst'])} ({x['worst_y']}) | "
                  f"{sp_(b['mdd50'])} · {sp_(b['mdd10'])} | {pc_(b['f20'])} |")
    b = BT[('base', 1.5)]
    L_ += ['', f"예: \"1.5 | 도달 {pc_(b['succ'])} | 원금손실 {pc_(b['below'])} | 하위10% {eok(b['p10'])} | 중앙 {eok(b['p50'])} | MDD {sp_(REAL[1.5]['mdd'])} | 최악의 해 {sp_(REAL[1.5]['worst'])} | 적립 중 낙폭 중앙 {sp_(b['mdd50'])} · 하위10% {sp_(b['mdd10'])} | −20% 이하 기간 {pc_(b['f20'])}\"", '',
           '- 도달 · 원금손실 · 하위 10% · 중앙 = 2033년 말 세후(1,000경로). 거치식 = 실제 1999-04 ~ 1억 한 번(1배 · 2배 각각 8월 룰 · 나눈 비율 그대로 · 리밸런싱 없음 · 왕복 0.1% · 방어 달러 발행어음). 최악의 한 해 = 거치식 달력 연도 수익(2000 ~ 마지막 꽉 찬 해).',
           '- 적립 중 계좌 최대 낙폭 = 부트스트랩 경로마다 2027-01 ~ 2033-12 돈 흐름 반영 최대 낙폭(39b · 40단계 방식: 넣은 돈은 고점에 더함)의 중앙 · 하위 10%. −20% 이하 기간 = 그 낙폭이 −20% 이하인 날 비율(경로 평균).', '',
           '## 2. 실제 배율의 흔들림 (보유일 · 1배 금액 + 2 × 2배 금액 ÷ 주식 합 · 팔지 않음)', '',
           '| L | 넣는 돈만 나눔: 경로 중앙 최저 ~ 최고 · 평균 | 하위 10% 경로 최저 · 상위 10% 경로 최고 · 전체 최저 ~ 최고 | 연 1회 2월 맞춤: 경로 중앙 최저 ~ 최고 · 평균 | 연 1회: 하위 10% 최저 · 상위 10% 최고 | 연 1회 도달 · 원금손실 (나눔만 대비) |', '|---|---|---|---|---|---|']
    for L in (1.5, 1.75):
        b, s = BT[('base', L)], BT[('steer', L)]
        L_.append(f"| {L:g} | {b['lmin50']:.2f} ~ {b['lmax50']:.2f} · 평균 {b['lev']:.2f} | {b['lmin10']:.2f} · {b['lmax90']:.2f} · {b['lmin_all']:.2f} ~ {b['lmax_all']:.2f} | "
                  f"{s['lmin50']:.2f} ~ {s['lmax50']:.2f} · 평균 {s['lev']:.2f} | {s['lmin10']:.2f} · {s['lmax90']:.2f} | {pc_(s['succ'])} · {pc_(s['below'])} ({pp_(s['succ'] - b['succ'])} · {pp_(s['below'] - b['below'])}) |")
    L_ += ['', f"예: \"1.5 | 실제 배율 {BT[('base', 1.5)]['lmin50']:.2f}~{BT[('base', 1.5)]['lmax50']:.2f}, 평균 {BT[('base', 1.5)]['lev']:.2f} / 연 1회 맞춤: {BT[('steer', 1.5)]['lmin50']:.2f}~{BT[('steer', 1.5)]['lmax50']:.2f}\"", '',
           '- 연 1회 맞춤 = 2월 말(인센 달) 적립금만으로 계좌마다 2배 비중을 목표 (L − 1) 에 가깝게(모자란 쪽에 먼저 · 넘치면 그 달은 한쪽만) · 나머지 달은 나눔 그대로 · 팔지 않음.', '',
           f"## 3. 환율 넣기 (48단계 F2 = 실제 환율 일 변화에서 추세(1999-04~ 평균 {MU*100:+.4f}%/일)를 뺀 블록 · 시작 환율 {FX_NOW:,.0f}원({FX_NOW_D}))", '',
           '| L | 환율 고정 도달 · 원금손실 | F2 도달 · 원금손실 | 2033 말 환율 1,100원 도달 | 1,300원 | 1,500원 |', '|---|---|---|---|---|---|']
    for L in LS:
        b0, b2 = BT[('base', L)], BT[('F2', L)]
        L_.append(f"| {L:g} | {pc_(b0['succ'])} · {pc_(b0['below'])} | **{pc_(b2['succ'])}** · {pc_(b2['below'])} | " + ' | '.join(pc_(BT[('S', L, X)]['succ']) for X in XFX) + ' |')
    L_ += ['', '- 끝 환율 칸 = 48단계 (나) 방식: 적립 동안 환율은 지금 값 고정, 2033년 말 평가 날만 그 환율(해외 미실현 이익에 환차익 · 환차손 포함 · 세금 원화 기준).', '',
           f"## 4. 아내분 소득 버퍼 (2029-01 ~ 2033-12 월 300만 세후 → 원화 발행어음 CD91 − 0.2%p · 2033 말 중앙 {eok(BUF50)})", '',
           '| L | 투자만 도달 | 투자 + 버퍼 도달 | 차 | 투자 + 버퍼 중앙 |', '|---|---|---|---|---|']
    for L in LS:
        b0, bb = BT[('base', L)], BT[('buf', L)]
        L_.append(f"| {L:g} | {pc_(b0['succ'])} | **{pc_(bb['succ'])}** | {pp_(bb['succ'] - b0['succ'])} | {eok(bb['p50'])} |")
    L_ += ['', f"예: \"1.5 + 버퍼 | 도달 {pc_(BT[('buf', 1.5)]['succ'])}\"", '',
           '## 5. 실제 상품 — ISA 2배 몫 = TIGER 미국나스닥100레버리지(합성) 418660', '',
           f"미국 종가 신호 → 다음 한국 거래일 체결 = ISA 2배 버킷만 신호를 하루 더 늦춤. 보수 = 2배 합성식의 0.95% 자리에 {FEE_K*100:.2f}%(나머지 식 · 조달 비용 · 환율 노출은 그대로).", '',
           '| L | 기본 도달 · 원금손실 | ' + ' | '.join(nm for _, nm in V5) + ' |', '|---|---|' + '---|' * len(V5)]
    for L in L5:
        b0 = BT[('base', L)]
        L_.append(f"| {L:g} | {pc_(b0['succ'])} · {pc_(b0['below'])} | " + ' | '.join(f"{pc_(BT[('isa', L, k)]['succ'])} ({pp_(BT[('isa', L, k)]['succ'] - b0['succ'])}) · {pc_(BT[('isa', L, k)]['below'])}" for k, _ in V5) + ' |')
    L_ += ['', '## 제가 정한 것', '',
           '1. **엔진** = 57단계 eng(버킷 4개 · x = 0 → 45단계 run 과 경로별 같음, 57단계 시험). 1 · 2 · 4 · 5 는 환율 고정(지금까지 엔진과 같음).',
           '2. **실제 배율** = 보유일(8월 룰 보유)만, 주식 안에서 (1배 + 2 × 2배) ÷ (1배 + 2배). 방어일(전부 현금)은 뺌. 경로마다 7년 최저 · 최고 · 평균 → 1,000경로의 중앙(최저 · 최고) · 평균(평균).',
           '3. **연 1회 맞춤** = 2월 말 적립(월급 + 인센)만 계좌별로 나눔을 바꿈(그때 그 계좌 1배 · 2배 값 기준, 방어 중이면 현금 몫 값으로). 나머지 11달은 보통 나눔.',
           '4. **환율** = 48단계 그대로(FRED DEXKOUS · 블록과 같은 날짜의 환율 변화 · F2 는 일 평균을 뺌 · 2027-01 시작 환율 = 지금 환율 · 환전 비용 0). 끝 환율 칸은 48단계 S 칸과 같은 방식.',
           f"5. **버퍼** = 40단계 buffer_val 식(경로 위 CD91 − 0.2%p · 이자 세금 없음)에서 시작만 2029-01(지시)로. 2033 말 투자 세후 + 버퍼 ≥ {NEED35/1e8:.2f}억 이면 도달.",
           '6. **418660** — 지시대로 하루 지연과 보수만 넣음. 실제 418660 은 원화 기준 환노출 2배(20단계)이고 원화로 조달하지만, 여기선 환율 고정이라 그 차이는 안 들어감. 하루 지연은 ISA 2배 버킷의 룰 매도 · 매수와 그 버킷의 적립(보유 중이면 주식 · 방어면 현금) 판단에만 걸림. ISA 1배(국내 상장 나스닥100)도 같은 지연이 있으므로 참고 칸으로 같이.',
           '7. **최악의 한 해** = 거치식(1999-04~) 곡선의 달력 연도(1999 는 4월 시작이라 뺌 · 2026 은 덜 찼으면 뺌).', '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE58_sample.md' if SAMPLE else 'STAGE58_leverage_menu.md'), L_)
    if not SAMPLE:
        _json.dump({'need': NEED35, 'prin': PRIN, 'fx_now': FX_NOW, 'boot': {'|'.join(str(z) for z in k): v for k, v in BT.items()}, 'buf_p50': BUF50, 'real': REAL, 'test': TEST},
                   open(BASE_DIR / 'STAGE58_leverage_menu.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
