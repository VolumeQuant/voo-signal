# -*- coding: utf-8 -*-
"""62단계. 8월 룰 숫자가 특정 사건에 맞춰졌는지 점검 (2배 기준) — 측정만 · 룰 숫자 · 봇 변경 없음.
엔진 = research/eng_defaults.py eng_d(ISA 총 1억 · 2027 연 4,000만 이월 · ISA 방어 현금 원화) + 418660 환율 2배 노출(58b) · 환율 F2(58단계 3절). 비교 1배 + 룰.
판 E0 ~ E4 = 61단계와 같은 사건 빼기 블록 풀(pool61 · 블록 252 · 1,000경로 · 같은 시드). 신호는 경로마다 룰 숫자 한 축만 바꿔 다시 계산.
거친 격자(한 축씩): 매도 MA 연속 S 5 10 15 20 25 30 · HY 상승 margin 0.5 0.75 1.0 1.25 1.5 · HY 연속 ne 3 5 8 10 · 재매수 MA 연속 B 5 10 15 20 30 · HY 해소 nx 10 20 30 40.
판정(재기 전 고정): 판 · 축마다 지금 값이 그 축 최고 도달 칸 대비 도달 −3%p 이내 AND 원금손실 +1.5%p 이내면 고원 안. 25칸 중 고원 안 수.
고원 밖 (판, 축)은 그 축만 촘촘하게(1 ~ 2일 · 0.1%p) 다시 재 고원 폭을 적음.
사용: py -3.11 -B s62_rule_param_by_event.py [--sample] [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s58b_fx2_isa import *
from s58c_isa_krw import eng2, krw_cash
from s61_leave_one_out import pool61, EV
from eng_defaults import eng_d62 as eng_d, kr_path
from s24_lib import ma_states_arr, hy_states_arr
from s34_lib import CUR7, HYLAG

EK = ['E0', 'E1', 'E2', 'E3', 'E4']
CURV = {'S': 15, 'margin': 1.0, 'ne': 5, 'B': 15, 'nx': 20}
AX = {'S': [5, 10, 15, 20, 25, 30], 'margin': [0.5, 0.75, 1.0, 1.25, 1.5], 'ne': [3, 5, 8, 10], 'B': [5, 10, 15, 20, 30], 'nx': [10, 20, 30, 40]}
AXN = {'S': '매도: 200일선 밑 연속일', 'margin': '매도: HY 126일 저점 대비 상승(%p)', 'ne': '매도: HY 연속일', 'B': '재매수: 200일선 위 연속일', 'nx': '재매수: HY 해소 일수'}
FINE = {'S': list(range(3, 33)), 'margin': [round(0.4 + 0.1 * i, 1) for i in range(13)], 'ne': list(range(1, 13)), 'B': list(range(3, 33)), 'nx': list(range(6, 46, 2))}


def cfg(ax=None, v=None):
    c = dict(CURV)
    if ax:
        c[ax] = v
    return c


def sigs(close, hy, c):
    m_ = ma_states_arr(close, 200, c['S'], c['B'])
    h_ = hy_states_arr(hy, CUR7['win'], c['margin'], c['ne'], c['nx'], CUR7['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ex = [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]
    return [ex[0]] + ex[:-1]


_PP = {}


def task(arg):
    e, pid, cells = arg
    if e not in _PP:
        _PP[e] = pool61(e, 252)
    js = _PP[e][pid]
    adj, close, hy, rt, ckr, f1, f2 = make_path3(js, BLOCK)
    kr = kr_path(js, BLOCK)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    P = [c1, synth_krw2(adj, rt, f2), c1, c2]
    out = {}
    cache = {}
    for key in cells:
        c = cfg(*key) if key else cfg()
        hs = sigs(close, hy, c)
        hk = tuple(hs)
        if hk not in cache:
            r = {}
            for L in (1, 2):
                x = eng_d(P, ci, [hs] * 4, f2, YRB, MAYB, SC40, K0, E33, kr=kr, w=L - 1.0, ev_t=E33, track=True)
                r[L] = (x['at'], x['mdd'])
            cache[hk] = r
        out[key] = cache[hk]
    if pid < 20 and None in cells:
        hs0 = path_signals(close, hy)
        kc = krw_cash(kr, f2)
        b1 = eng2(P, ci, [hs0] * 4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, CAB=[kc, kc, None, None], isa=(ISA_YEAR, 1e8))['at']
        out['chk'] = (int(hs0 != sigs(close, hy, cfg())), b1)
    elif None in cells:
        hs0 = path_signals(close, hy)
        kc = krw_cash(kr, f2)
        out['chk'] = (0, eng2(P, ci, [hs0] * 4, f2, YRB, MAYB, SC40, K0, E33, w=1.0, ev_t=E33, CAB=[kc, kc, None, None], isa=(ISA_YEAR, 1e8))['at'])
    return (e, pid), out


def runjobs(nw, jobs):
    if nw > 1:
        with Pool(nw) as pool:
            return dict(pool.map(task, jobs, chunksize=4))
    return dict(task(j) for j in jobs)


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    blocks()
    CELLS = [None] + [(ax, v) for ax, vs in AX.items() for v in vs if v != CURV[ax]]
    BR = runjobs(nw, [(e, i, CELLS) for e in EK for i in range(NB)])
    print('거친 격자', len(BR), elapsed())

    def agg(BRx, e, key, L, nb=NB):
        rs = [BRx[(e, i)][key][L] for i in range(nb)]
        v = [z[0] for z in rs]
        return {'succ': sum(1 for z in v if z >= NEED35) / nb, 'below': sum(1 for z in v if z < PRIN) / nb, 'mdd50': q([z[1] for z in rs], .5)}

    key_of = lambda ax, v: None if v == CURV[ax] else (ax, v)
    G = {(e, ax, v, L): agg(BR, e, key_of(ax, v), L) for e in EK for ax in AX for v in AX[ax] for L in (1, 2)}
    TEST = [{'what': '흔든 신호 함수(지금 값) = 엔진 path_signals 다른 경로 수(경로 20개 × 5판)', 'got': float(sum(BR[(e, i)]['chk'][0] for e in EK for i in range(min(NB, 20)))), 'exp': 0.0, 'tol': 0}]
    B1 = {e: sum(1 for i in range(NB) if BR[(e, i)]['chk'][1] >= NEED35) / NB for e in EK}
    B1b = {e: sum(1 for i in range(NB) if BR[(e, i)]['chk'][1] < PRIN) / NB for e in EK}
    if not SAMPLE:
        j58 = _json.load(open(BASE_DIR / 'STAGE58_leverage_menu.json', encoding='utf-8'))['isa_krw']['boot']
        for e in ('E0', 'E1'):
            TEST.append({'what': f"{e} 58단계 B1 줄(이월 없음) L=2 F2 도달 + 원금손실 = 58단계 json", 'got': B1[e] + B1b[e], 'exp': j58[f"{e}|B1|F2|2.0"]['succ'] + j58[f"{e}|B1|F2|2.0"]['below'], 'tol': 1e-12})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12

    def judge(L):
        J = {}
        for e in EK:
            for ax in AX:
                cs = {v: G[(e, ax, v, L)] for v in AX[ax]}
                bv = max(AX[ax], key=lambda v: (cs[v]['succ'], -cs[v]['below']))
                cur, b = cs[CURV[ax]], cs[bv]
                ok = cur['succ'] >= b['succ'] - 0.03 - 1e-12 and cur['below'] <= b['below'] + 0.015 + 1e-12
                J[(e, ax)] = {'ok': ok, 'best': bv, 'cur': cur, 'b': b}
        return J
    J2, J1 = judge(2), judge(1)
    out2 = [k for k, v in J2.items() if not v['ok']]
    n_in = 25 - len(out2)
    evs = sorted(set(e for e, _ in out2))
    if not out2:
        VERD = '룰 숫자는 사건에 맞춰지지 않았다'
    elif len(evs) == 1:
        VERD = f"{evs[0]} {EV[evs[0]][0]} 사건에 기대는 축: " + ' · '.join(AXN[ax] for e, ax in out2)
    else:
        VERD = '2배에서는 그 축을 다시 볼 필요 있음'
    print('2배 고원 안', n_in, '/ 25', out2, VERD, elapsed())
    # ---------------------------------------------------------------- 촘촘한 격자 (고원 밖 (판, 축)만)
    FN = {}
    for e, ax in out2:
        cells = [(ax, v) for v in FINE[ax] if v != CURV[ax]]
        BF = runjobs(nw, [(e, i, cells) for i in range(NB)])
        rows = {}
        for v in FINE[ax]:
            if v == CURV[ax]:
                rows[v] = G[(e, ax, v, 2)]
            else:
                rows[v] = agg(BF, e, (ax, v), 2)
        bv = max(rows, key=lambda v: (rows[v]['succ'], -rows[v]['below']))
        ins = [v for v in rows if rows[v]['succ'] >= rows[bv]['succ'] - 0.03 - 1e-12 and rows[v]['below'] <= rows[bv]['below'] + 0.015 + 1e-12]
        FN[(e, ax)] = {'rows': rows, 'best': bv, 'inside': ins}
        print('촘촘', e, ax, '최고', bv, '고원', ins, elapsed())
    # ---------------------------------------------------------------- 보고서
    pc = lambda v: f"{v*100:.1f}"
    pp = lambda v: f"{v*100:+.1f}%p"
    fv = lambda ax, v: f"{v:g}"
    l1 = f"1) 2배 + 룰: 25칸 중 고원 안 {n_in}칸 → **{VERD}**."
    if out2:
        l2 = '2) 고원 밖: ' + ' / '.join(f"{e}, {AXN[ax]}: 지금 {fv(ax, CURV[ax])} → 도달 {pc(J2[(e, ax)]['cur']['succ'])} · 원금손실 {pc(J2[(e, ax)]['cur']['below'])}, 최고 {fv(ax, J2[(e, ax)]['best'])} → {pc(J2[(e, ax)]['b']['succ'])} · {pc(J2[(e, ax)]['b']['below'])} ({pp(J2[(e, ax)]['cur']['succ'] - J2[(e, ax)]['b']['succ'])})" for e, ax in out2) + '.'
    else:
        l2 = '2) 고원 밖 칸 없음.'
    l3 = f"3) 비교 1배 + 룰: 25칸 중 고원 안 {25 - sum(1 for v in J1.values() if not v['ok'])}칸" + (' — 밖: ' + ' · '.join(f"{e} {AXN[ax]}" for (e, ax), v in J1.items() if not v['ok']) if any(not v['ok'] for v in J1.values()) else '') + '.'
    L_ = ['# 62단계. 8월 룰 숫자가 특정 사건에 맞춰졌는지 점검 (2배 기준)', '', f"**{l1}**  ", f"**{l2}**  ", f"**{l3}**", '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252(61단계 사건 빼기 풀 · 같은 시드) · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 룰 숫자 · 봇 변경 없음**"
          + (' · **표본 실행**' if SAMPLE else ''), '',
          '엔진 = `eng_defaults.eng_d`(ISA 총 1억 · 2027 연 4,000만 이월 · ISA 방어 현금 원화 · 한국 3개월 금리) · ISA 2배 몫 = 418660 환율 2배 노출 · 환율 F2(58단계 3절) · 일반계좌 2배 = 달러 2배(QLD 꼴).', '',
          '## 0. 엔진 바꿈 대조 (E0 · E1 · 지금 룰 · F2)', '', '| 판 | 58단계 B1 줄(이월 없음) 2배 + 룰 도달 · 원금손실 | eng_d(이월 있음) 2배 + 룰 | eng_d 1배 + 룰 |', '|---|---|---|---|']
    for e in EK:
        L_.append(f"| {e} {EV[e][0]} | {pc(B1[e])} · {pc(B1b[e])} | **{pc(G[(e, 'S', 15, 2)]['succ'])} · {pc(G[(e, 'S', 15, 2)]['below'])}** | {pc(G[(e, 'S', 15, 1)]['succ'])} · {pc(G[(e, 'S', 15, 1)]['below'])} |")
    L_ += ['', f"예: \"B1 {pc(B1['E0'])}·{pc(B1b['E0'])} → eng_d {pc(G[('E0', 'S', 15, 2)]['succ'])}·{pc(G[('E0', 'S', 15, 2)]['below'])}\" (E0 2배 + 룰). 차이는 2027 이월(연 4,000만) 하나.", '']
    for L, J in ((2, J2), (1, J1)):
        L_ += [f"## {'1' if L == 2 else '2'}. 거친 격자 — {L}배 + 룰 (칸 = 도달 · 원금손실 · 7년 중 낙폭 중앙 · 굵게 = 지금 값 · ★ = 그 축 최고 도달)", '']
        for ax in AX:
            L_ += [f"### {AXN[ax]} (지금 {fv(ax, CURV[ax])})", '', '| 판 | ' + ' | '.join(fv(ax, v) for v in AX[ax]) + ' | 고원 |', '|---|' + '---|' * (len(AX[ax]) + 1)]
            for e in EK:
                cells = []
                for v in AX[ax]:
                    g = G[(e, ax, v, L)]
                    s_ = f"{pc(g['succ'])} · {pc(g['below'])} · {g['mdd50']*100:+.0f}%"
                    if v == CURV[ax]:
                        s_ = f"**{s_}**"
                    if v == J[(e, ax)]['best']:
                        s_ += ' ★'
                    cells.append(s_)
                L_.append(f"| {e} | " + ' | '.join(cells) + f" | {'안' if J[(e, ax)]['ok'] else '**밖**'} |")
            L_.append('')
    L_ += ['## 3. 판정 표 (2배 + 룰 · 지금 값이 최고 칸 대비 도달 −3%p 이내 AND 원금손실 +1.5%p 이내면 안)', '', '| 판 | ' + ' | '.join(AXN[ax] for ax in AX) + ' |', '|---|' + '---|' * len(AX)]
    for e in EK:
        L_.append(f"| {e} | " + ' | '.join(('안' if J2[(e, ax)]['ok'] else '**밖**') + f" (최고 {fv(ax, J2[(e, ax)]['best'])} · {pp(J2[(e, ax)]['cur']['succ'] - J2[(e, ax)]['b']['succ'])})" for ax in AX) + ' |')
    L_ += ['', '## 4. 촘촘한 격자 (고원 밖 축만 · 2배 + 룰)', '']
    if not FN:
        L_ += ['고원 밖 칸이 없어 재지 않음.', '']
    for (e, ax), f in FN.items():
        ins = sorted(f['inside'])
        L_ += [f"### {e} · {AXN[ax]} — 최고 {fv(ax, f['best'])} · 고원(최고 대비 −3%p · +1.5%p 안) 값: {', '.join(fv(ax, v) for v in ins)} · 폭 {fv(ax, ins[0])} ~ {fv(ax, ins[-1])} · 지금 {fv(ax, CURV[ax])} {'안' if CURV[ax] in ins else '밖'}", '',
               '| 값 | ' + ' | '.join(fv(ax, v) for v in sorted(f['rows'])) + ' |', '|---|' + '---|' * len(f['rows']),
               '| 도달 · 원금손실 | ' + ' | '.join(f"{pc(f['rows'][v]['succ'])}·{pc(f['rows'][v]['below'])}" for v in sorted(f['rows'])) + ' |', '']
    L_ += ['## 제가 정한 것', '',
           '1. **재는 법**: 지시의 "7년 적립 도달 · 원금손실 · 7년 중 낙폭 중앙" 은 모두 세후 부트스트랩(61단계 1절과 같은 경로 · 사건 빼기 풀)에서 잼. 부트스트랩 경로는 날짜가 섞여 "원래 날짜 신호" 가 없으므로, 경로마다 그 칸의 룰 숫자로 신호를 새로 계산(61단계 부트스트랩과 같음). 실제 자료 이어 붙이기 지표는 이번 기준에 없어 안 씀.',
           '2. **최고 칸** = 그 축에서 도달이 가장 높은 칸(같으면 원금손실 낮은 쪽). 원금손실 기준은 그 최고 칸 대비.',
           '3. **엔진**: 지시대로 eng_d(2027 이월 포함). 58단계 B1 줄은 이월이 없어 0절에 나란히 둠. 환율 = F2(58단계 3절의 움직이는 환율) · ISA 2배 = 환율 2배 노출 · 보수 · 조달은 58단계 B 줄 그대로(미국 금리 + 0.95%).',
           '4. **HY 신호 지연**: 엔진의 경로 신호(HY 하루 늦춤 · 다음 날 체결)를 그대로 쓰고 숫자 한 축만 바꿈. HY 126일 창 · 20일 전 비교 · 200일선 기간은 고정.',
           f"5. **촘촘한 격자** 값: 연속일 축 1일 간격(S · B 3~32 · ne 1~12) · 해소 nx 2일 간격(6~44) · margin 0.1%p(0.4~1.6).", '',
           '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE62_sample.md' if SAMPLE else 'STAGE62_rule_param_by_event.md'), L_)
    if not SAMPLE:
        _json.dump({'summary': [l1, l2, l3], 'verdict': VERD, 'n_in': n_in, 'out': [list(k) for k in out2], 'b1': {e: [B1[e], B1b[e]] for e in EK},
                    'grid': {f"{e}|{ax}|{v}|{L}": G[(e, ax, v, L)] for e in EK for ax in AX for v in AX[ax] for L in (1, 2)},
                    'judge2': {f"{e}|{ax}": {'ok': v['ok'], 'best': v['best']} for (e, ax), v in J2.items()},
                    'judge1': {f"{e}|{ax}": {'ok': v['ok'], 'best': v['best']} for (e, ax), v in J1.items()},
                    'fine': {f"{e}|{ax}": {'best': f['best'], 'inside': f['inside'], 'rows': {str(k): v for k, v in f['rows'].items()}} for (e, ax), f in FN.items()}, 'test': TEST},
                   open(BASE_DIR / 'STAGE62_rule_param_by_event.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(l1)
    print(l2)
    print(l3)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
