# -*- coding: utf-8 -*-
"""40단계 추가 표 — 대출 총 6억(A=3) 고정 · 2033년 목표 집값 35억 / 36.6억 두 벌. 40단계 raw(STAGE40_raw.json) 재사용,
없는 칸(막판 하루 −20% 충격의 s=1.2 · 1.4)만 새로 계산 -> STAGE40_ADD_TARGET35.md · STAGE40_ADD_result.json
사용: py -3.11 -B s40b_target35.py [--workers N]"""
import sys
import json as _json
from multiprocessing import Pool
from s40_home_goal import *

ROWS_M = ['M1', 'M2', 'M5', 'M3', 'M6']
NEW_S = [1.2, 1.4]
MINE = 17e8 * 1.05 ** 7                                   # 내 집 2033 ≈ 23.9억
NEEDS = [('35억', 35e8 - MINE + COSTH - A0), ('36.6억', need(2033))]


def shock_path(pid):
    js = blocks()['QQQ'][pid]
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
    hs = path_signals(close, hy)
    e33 = EVB[2033]
    ts = next((t for t in range(SHB, e33 + 1) if hs[t - 1] == 1), None)
    if ts is None:
        return pid, None
    cl2 = close[:ts] + [x * (1 - SHOCK) for x in close[ts:]]
    ad2 = adj[:ts] + [x * (1 - SHOCK) for x in adj[ts:]]
    s1, s2 = synth(ad2, rt, 1), synth(ad2, rt, 2)
    hs2 = path_signals(cl2, hy)
    out = {}
    for s in NEW_S:
        sc = sched_for(s, BM, K0)
        for M in ROWS_M:
            w2, gm = METH[M]
            out[f"{M}|{s}"] = run(s1, s2, ci, hs2, YRB, MAYB, sc, w2, K0, e33, glide=GLB if gm in ('sell', 'now') else None, gmode=gm, evals=[e33])['ev'][e33][0]
    return pid, out


def q_(v, p):
    s = sorted(v)
    k = (len(s) - 1) * p
    f, c = int(k), min(int(k) + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


if __name__ == '__main__':
    RAW = _json.load(open(BASE / 'STAGE40_raw.json', encoding='utf-8'))
    BOOT = RAW['boot']
    NB = len(BOOT)
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    blocks()
    if nw > 1:
        with Pool(nw) as pool:
            SH = dict(pool.map(shock_path, range(NB), chunksize=10))
    else:
        SH = dict(shock_path(i) for i in range(NB))
    print('충격 계산', elapsed())
    # 시험: 새 충격 계산기를 s=1.0 에 돌리면 raw 와 같은가(경로 3개)
    chk = []
    for pid in range(3):
        b = BOOT[pid]
        if b['shock_day'] is None:
            continue
        js = blocks()['QQQ'][pid]
        adj, close, hy, spx, dgs = build_path('QQQ', js)
        rt = [RATE[0]]
        for j in js:
            rt.extend(rr[j:j + BLOCK])
        ci = cumidx([max(0.0, x - 0.4) / 100 / 252 for x in rt])
        ts = b['shock_day']
        cl2 = close[:ts] + [x * (1 - SHOCK) for x in close[ts:]]
        ad2 = adj[:ts] + [x * (1 - SHOCK) for x in adj[ts:]]
        hs2 = path_signals(cl2, hy)
        v = run(synth(ad2, rt, 1), synth(ad2, rt, 2), ci, hs2, YRB, MAYB, sched_for(1.0, BM, K0), 0.5, K0, EVB[2033], glide=GLB, gmode='sell', evals=[EVB[2033]])['ev'][EVB[2033]][0]
        chk.append(abs(v - b['shock']['M5']) < 1.0)
    BUF = [b['buf'][0] for b in BOOT]
    principal = lambda s: LUMP0 + sum(contrib_amounts(s, range(84)))
    TAB = {}
    for tn, nd in NEEDS:
        for M in ROWS_M:
            for s in SS:
                v = [b['main'][f"{M}|{s}"]['v'][0] for b in BOOT]
                md = [b['main'][f"{M}|{s}"]['mdd'] for b in BOOT]
                if s == 1.0:
                    sv = [b['shock'][M] for b in BOOT]
                else:
                    sv = [SH[i][f"{M}|{s}"] if SH[i] is not None else v[i] for i in range(NB)]
                TAB[(tn, M, s)] = {'succ': sum(x >= nd for x in v) / NB, 'b1': sum(x + y >= nd for x, y in zip(v, BUF)) / NB, 'p10': q_(v, .1), 'p50': q_(v, .5),
                                   'below': sum(x < principal(s) for x in v) / NB, 'mdd50': q_(md, .5), 'mdd10': q_(md, .1),
                                   'sh': sum(x >= nd for x in sv) / NB, 'shb': sum(x + y >= nd for x, y in zip(sv, BUF)) / NB}
    pick = {}
    for th in (0.5, 0.7):
        cand = [(k, r) for k, r in TAB.items() if k[0] == '35억' and r['succ'] >= th]
        pick[th] = max(cand, key=lambda kr: (kr[1]['mdd50'], -kr[0][2])) if cand else None
    pp = lambda v: f"{v*100:.0f}%"
    pc = lambda v: f"{v*100:.1f}%"
    eok = lambda v: f"{v/1e8:.2f}"
    nm = lambda kr: f"{kr[0][1]} · s={kr[0][2]:g} (성공 {pp(kr[1]['succ'])} · 낙폭 중앙 {pc(kr[1]['mdd50'])} · 하위 10% {eok(kr[1]['p10'])}억)" if kr else '없음'
    LINE = f"35억 · 대출 6억에서 성공 50% 이상인 조합 중 낙폭이 가장 작은 것: {nm(pick[0.5])}, 70% 이상: {nm(pick[0.7])}."
    L = ['# 40단계 추가 표 — 대출 총 6억 고정 · 2033년 목표 35억 / 36.6억', '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 40단계 부트스트랩 {NB}경로 그대로(세후 · 환율 고정) · **룰 숫자 변경 없음 · 측정만**", '',
         f"- need = 2033 목표 집값 − 내 집(17억 × 1.05^7 = {MINE/1e8:.2f}억) + 비용 1.5억 − 추가 대출 3억: **35억 → {NEEDS[0][1]/1e8:.2f}억** · **36.6억 → {NEEDS[1][1]/1e8:.2f}억**(= 40단계 기본 D=9억 · 26억 × 1.05^7 = 36.58억).",
         '- 성공 · 낙폭 · 하위 10% 는 40단계 raw 를 그대로 다시 셈(목표만 바꿈). 막판 충격은 40단계 출력 D 와 같은 방식(2033-07 이후 첫 보유일 하루 −20% · 그 뒤 200일선 다시 계산), s=1.0 은 raw, **s=1.2 · 1.4 만 새로 계산**. 그 6개월 내내 방어 중이라 충격이 없는 경로는 값 그대로.',
         f"- 시험: 새 충격 계산기를 s=1.0 M5 에 돌리면 40단계 raw 와 같음 {sum(chk)}/{len(chk)}.", '',
         '## 결론 한 줄', '', f"**{LINE}**", '']
    for tn, nd in NEEDS:
        L += [f"## 목표 {tn} (need {nd/1e8:.2f}억)", '', '| 방법 | s | **성공** | 버퍼 전액 보탠 성공 | 하위 10% · 중앙(억) | 원금 아래 | 최대 낙폭 중앙 · 하위 10% | 충격 시 성공(버퍼 없이 · 보태서) |', '|---|---|---|---|---|---|---|---|']
        for M in ROWS_M:
            for s in SS:
                r = TAB[(tn, M, s)]
                L.append(f"| {M} | {s:g} | **{pp(r['succ'])}** | {pp(r['b1'])} | {eok(r['p10'])} · {eok(r['p50'])} | {pp(r['below'])} | {pc(r['mdd50'])} · {pc(r['mdd10'])} | {pp(r['sh'])} · {pp(r['shb'])} |")
        L.append('')
    L += ['## 읽는 법', '', '(표를 보고 작성)', '']
    OUT = BASE / 'STAGE40_ADD_TARGET35.md'
    if OUT.exists():
        old = OUT.read_text(encoding='utf-8').split('\n')
        if '## 읽는 법' in old:
            L = L[:L.index('## 읽는 법')] + old[old.index('## 읽는 법'):]
    OUT.write_text('\n'.join(L), encoding='utf-8')
    _json.dump({'line': LINE, 'needs': NEEDS, 'table': {'|'.join(map(str, k)): v for k, v in TAB.items()}, 'check': chk},
               open(BASE / 'STAGE40_ADD_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(LINE)
    print('시험', chk, '->', OUT)
