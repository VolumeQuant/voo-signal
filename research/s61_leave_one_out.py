# -*- coding: utf-8 -*-
"""61단계 1 · 3절. 한 사건 매몰 점검 — 큰 하락을 하나씩 빼도 결론이 그대로인가. 측정만 · 새 판정 없음 · 봇 · 룰 변경 없음.
E0 원래 · E1 닷컴 1999-04~2002-12 · E2 금융위기 2007-10~2009-06 · E3 코로나 2020-02~2020-06 · E4 금리인상 2021-11~2022-12.
부트스트랩: 블록 풀에서 그 구간과 겹치는 블록만 뺌(46단계 세후 엔진 · N 9.58억 · 1,000경로 · 블록 252 · 504). 실제 7년 적립: 그 구간 날을 건너뛰고 앞뒤를 이어 붙인 곡선 위에서.
사용: py -3.11 -B s61_leave_one_out.py [--sample] [--workers N]"""
import sys
import random
import json as _json
from multiprocessing import Pool
from s60_no_dotcom import *
from s60_no_dotcom import bisect_left, bisect_right

EV = {'E0': ('원래', None, None), 'E1': ('닷컴', D(1999, 4, 1), D(2002, 12, 31)), 'E2': ('금융위기', D(2007, 10, 1), D(2009, 6, 30)),
      'E3': ('코로나', D(2020, 2, 1), D(2020, 6, 30)), 'E4': ('금리인상', D(2021, 11, 1), D(2022, 12, 31))}
EK = list(EV)
ST6 = [('B1', '1배 그냥'), ('R1', '1배 + 8월 룰'), ('B15', '1.5배 그냥'), ('R15', '1.5배 + 룰'), ('B2', '2배 그냥'), ('R2', '2배 + 룰')]
LBS6 = [252, 504]


def pool61(e, Lb):
    if e == 'E0':
        return blocks_L(Lb)
    if e == 'E1':
        return pool6('nodot', Lb)                                    # 60단계 닷컴 제외 풀 그대로
    _, a, b = EV[e]
    n = len(PI_Q[0])
    nblk = (NP + Lb - 1) // Lb + 1
    ia, ib = bisect_left(DS, a), bisect_right(DS, b) - 1            # 그 구간 첫 · 끝 거래일
    starts = [j for j in range(0, n - Lb + 1) if j + Lb <= ia - 1 or j >= ib]   # 블록 수익 날 = j+1 ~ j+Lb
    rng = random.Random(SEED + 700 + 10 * EK.index(e) + Lb)
    return [[rng.choice(starts) for _ in range(nblk)] for _ in range(1000)]


_P61 = {}


def boot61(arg):
    e, Lb, pid = arg
    if (e, Lb) not in _P61:
        _P61[(e, Lb)] = pool61(e, Lb)
    js = _P61[(e, Lb)][pid]
    adj, close, hy, rt = make_path(js, Lb)
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    ci = cumidx([max(0.0, z - 0.4) / 100 / 252 for z in rt])
    hs = path_signals(close, hy)
    one = [1] * NP
    out = {}
    for k, (v, w) in FIXW.items():
        r = eng([c1, c2, c1, c2], ci, [hs if v == 'R' else one] * 4, None, YRB, MAYB, SC40, K0, E33, w=w, ev_t=E33, track=True)
        out[k] = (r['at'], r['mdd'])
    return (e, Lb, pid), out


# ================================================================ 이어 붙인 실제 자료
def splice_idx(e):
    _, a, b = EV[e]
    return list(range(N)) if a is None else [k for k in range(N) if not (a <= DS[k] <= b)]


def splice_curve(cv, keep):
    out = [1.0]
    for k in keep[1:]:
        out.append(out[-1] * cv[k] / cv[k - 1])
    return out


def windows_on(keep):
    mons = []
    for i, k in enumerate(keep):
        d = DS[k]
        if not mons or (mons[-1][0], mons[-1][1]) != (d.year, d.month):
            mons.append([d.year, d.month, i, i])
        else:
            mons[-1][3] = i
    mons = [m for m in mons if (m[0], m[1]) <= (MON[-1][0], MON[-1][1])]     # 39단계 창과 같이 덜 찬 마지막 달 뺌
    out = []
    for s in range(len(mons) - 84 + 1):
        ms = mons[s:s + 84]
        out.append({'start': f"{ms[0][0]}-{ms[0][1]:02d}", 'i0': ms[0][2], 'e': ms[-1][3], 'sch': sched39(ms[0][2], [m[3] for m in ms], [m[1] for m in ms])})
    return out


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 5 if SAMPLE else N_BOOT
    TEST = []
    blocks()
    for e in EK[2:]:
        p_ = pool61(e, 252)
        _, a, b = EV[e]
        ia, ib = bisect_left(DS, a), bisect_right(DS, b) - 1
        bad = sum(1 for js in p_ for j in js if not (j + 252 <= ia - 1 or j >= ib))
        TEST.append({'what': f"{e} 풀: 그 구간 수익 날이 들어간 블록 수", 'got': float(bad), 'exp': 0.0})
    jobs = [(e, Lb, i) for e in EK for Lb in LBS6 for i in range(NB)]
    if nw > 1:
        with Pool(nw) as pool:
            BR = dict(pool.map(boot61, jobs, chunksize=4))
    else:
        BR = dict(boot61(j) for j in jobs)
    print('부트스트랩', len(jobs), elapsed())

    def agg(e, Lb, k):
        rs = [BR[(e, Lb, i)][k] for i in range(NB)]
        v = [z[0] for z in rs]
        return {'succ': sum(1 for z in v if z >= NEED35) / NB, 'below': sum(1 for z in v if z < PRIN) / NB, 'p50': q(v, .5), 'mdd50': q([z[1] for z in rs], .5)}

    BT = {(e, Lb, k): agg(e, Lb, k) for e in EK for Lb in LBS6 for k, _ in ST6}
    if not SAMPLE:
        j60 = _json.load(open(BASE_DIR / 'STAGE60_no_dotcom.json', encoding='utf-8'))
        for k, _ in ST6:
            for tag, e in (('all', 'E0'), ('nodot', 'E1')):
                TEST.append({'what': f"{e} {k} 도달 · 원금손실 · 낙폭 중앙 = 60단계 {tag}", 'got': BT[(e, 252, k)]['succ'] + BT[(e, 252, k)]['below'] + BT[(e, 252, k)]['mdd50'],
                             'exp': j60['boot'][f"{tag}|252|{k}"]['succ'] + j60['boot'][f"{tag}|252|{k}"]['below'] + j60['boot'][f"{tag}|252|{k}"]['mdd50'], 'tol': 1e-12})
    # ---------------------------------------------------------------- 실제 7년 적립 (이어 붙임)
    eqA = simulate(DS, C1H, EXP, COST, CASH_D)[0]
    eq2 = simulate(DS, C2H, EXP, COST, CASH_D)[0]
    CV0 = {'B1': (C1H, None), 'R1': (eqA, None), 'B2': (C2H, None), 'R2': (eq2, None), 'B15': (C1H, C2H), 'R15': (eqA, eq2)}
    H7 = {}
    for e in EK:
        keep = splice_idx(e)
        wins = windows_on(keep)
        if SAMPLE:
            wins = wins[::20]
        for k, _ in ST6:
            a_, b_ = CV0[k]
            cs = (splice_curve(a_, keep), splice_curve(b_, keep) if b_ is not None else None)
            v = [wend(cs, wd) for wd in wins]
            H7[(e, k)] = {'worst': min(v), 'p50': q(v, .5), 'n': len(v), 'first': wins[0]['start']}
    if not SAMPLE:
        TEST.append({'what': 'E0 이어 붙임 7년 적립 = 60단계 1999~ 창(1배 + 룰 최악)', 'got': H7[('E0', 'R1')]['worst'], 'exp': j60['dca7']['R1']['all'][0], 'tol': 1.0})
        TEST.append({'what': 'E0 이어 붙임 7년 적립 = 60단계 1999~ 창(2배 그냥 중앙)', 'got': H7[('E0', 'B2')]['p50'], 'exp': j60['dca7']['B2']['all'][1], 'tol': 1.0})
    print('7년 적립', elapsed())
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t.get('tol', 0) + 1e-9
    # ---------------------------------------------------------------- (가) · (나)
    pc_ = lambda v: f"{v*100:.1f}"
    pp_ = lambda v: f"{v*100:+.1f}%p"
    eok = lambda v: f"{v/1e8:.2f}"
    QA, QB, EFF = {}, {}, {}
    for e in EK:
        rr = []
        for b, r_, nm in (('B1', 'R1', '1배'), ('B15', 'R15', '1.5배'), ('B2', 'R2', '2배')):
            x0, x1 = BT[(e, 252, b)], BT[(e, 252, r_)]
            rr.append({'L': nm, 'dbelow': x1['below'] - x0['below'], 'dsucc': x1['succ'] - x0['succ'], 'b0': x0['below'], 'b1': x1['below']})
        QA[e] = rr
        eff = {k: (BT[(e, 252, k)]['succ'] / BT[(e, 252, k)]['below'] if BT[(e, 252, k)]['below'] > 0 else None) for k, _ in ST6}
        EFF[e] = eff
        fin = {k: v for k, v in eff.items() if v is not None}
        best_r = max(('R1', 'R15', 'R2'), key=lambda k: eff[k] if eff[k] is not None else 9e9)
        best_b = max(('B1', 'B15', 'B2'), key=lambda k: eff[k] if eff[k] is not None else 9e9)
        QB[e] = {'rule': best_r, 'bh': best_b, 'all': max(fin, key=fin.get) if fin else None}
    NM6 = dict(ST6)
    LN = {'R1': '1배', 'R15': '1.5배', 'R2': '2배', 'B1': '1배', 'B15': '1.5배', 'B2': '2배'}
    reduce_all = all(r['dbelow'] < 0 for e in EK for r in QA[e])
    top3 = ('3) 같은 원금손실 대비 도달(도달 ÷ 원금손실) 1등 — 룰 붙인 셋 중: ' + ' · '.join(f"{e} {LN[QB[e]['rule']]}" for e in EK)
            + ' / 그냥 보유 셋 중: ' + ' · '.join(f"{e} {LN[QB[e]['bh']]}" for e in EK) + '.')
    top2 = ('2) 사건을 하나씩 빼도 8월 룰이 원금손실을 ' + ('줄임 — E0~E4 × 1 · 1.5 · 2배 15판 모두' if reduce_all else '모든 판에서 줄이지는 않음')
            + ': ' + ' / '.join(f"{e} " + ' · '.join(f"{r['L']} {pp_(r['dbelow'])}" for r in QA[e]) for e in EK) + '.')
    # ---------------------------------------------------------------- 보고서
    L = ['# 61단계. 한 사건 매몰 점검 — 큰 하락을 하나씩 빼도 결론이 그대로인가', '',
         '**1) <<LINE1>>**  ', f"**{top2}**  ", f"**{top3}**", '',
         f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · 세후 부트스트랩 {NB}경로 × 블록 252 · 504 · N = {NEED35/1e8:.2f}억 · 원금 {PRIN/1e8:.2f}억 · **측정만 · 새 판정 없음 · 봇 · 룰 변경 없음**"
         + (' · **표본 실행**' if SAMPLE else ''), '',
         '빼는 사건(같은 대우): ' + ' · '.join(f"{e} {EV[e][0]}" + ('' if EV[e][1] is None else f" {EV[e][1]:%Y-%m} ~ {EV[e][2]:%Y-%m}") for e in EK)
         + '. 부트스트랩 = 그 구간 수익 날이 하루라도 들어간 블록을 풀에서 뺌. 7년 적립 = 그 구간 날을 건너뛰고 앞뒤 곡선을 이어 붙인 뒤 39단계 창(매달 시작 84개월 · 세전).', '',
         '## 1. 지금 결정에 쓰이는 것 (블록 252)', '',
         '칸 = 도달 · 원금손실(%) / 7년 적립 최악 · 중앙(억) / 7년 중 계좌 최대 낙폭 중앙', '',
         '| 전략 | ' + ' | '.join(f"{e} {EV[e][0]}" for e in EK) + ' |', '|---|' + '---|' * len(EK)]
    for k, nm in ST6:
        L.append(f"| {nm} | " + ' | '.join(f"**{pc_(BT[(e, 252, k)]['succ'])} · {pc_(BT[(e, 252, k)]['below'])}** / {eok(H7[(e, k)]['worst'])} · {eok(H7[(e, k)]['p50'])} / {BT[(e, 252, k)]['mdd50']*100:+.1f}%" for e in EK) + ' |')
    L += ['', '예: "1.5배 + 룰 | ' + ' | '.join(f"{pc_(BT[(e, 252, 'R15')]['succ'])}·{pc_(BT[(e, 252, 'R15')]['below'])}" for e in EK) + '"', '',
          '7년 적립 창 수 · 첫 창: ' + ' · '.join(f"{e} {H7[(e, 'R1')]['n']}개({H7[(e, 'R1')]['first']}~)" for e in EK), '',
          '블록 504 (도달 · 원금손실 / 낙폭 중앙):', '', '| 전략 | ' + ' | '.join(EK) + ' |', '|---|' + '---|' * len(EK)]
    for k, nm in ST6:
        L.append(f"| {nm} | " + ' | '.join(f"{pc_(BT[(e, 504, k)]['succ'])} · {pc_(BT[(e, 504, k)]['below'])} / {BT[(e, 504, k)]['mdd50']*100:+.1f}%" for e in EK) + ' |')
    L += ['', '### (가) 8월 룰을 붙이면 원금손실이 줄어드나, 대가로 도달을 얼마나 잃나 (블록 252 · 그냥 → 룰)', '', '| 판 | 1배 원금손실 · 도달 | 1.5배 | 2배 |', '|---|---|---|---|']
    for e in EK:
        L.append(f"| {e} {EV[e][0]} | " + ' | '.join(f"{pp_(r['dbelow'])} · {pp_(r['dsucc'])}" for r in QA[e]) + ' |')
    L += ['', '### (나) 같은 원금손실 대비 도달이 가장 효율적인 것 (도달 ÷ 원금손실 · 블록 252)', '', '| 판 | ' + ' | '.join(nm for _, nm in ST6) + ' | 룰 셋 중 1등 | 그냥 셋 중 1등 |', '|---|' + '---|' * (len(ST6) + 2)]
    for e in EK:
        L.append(f"| {e} {EV[e][0]} | " + ' | '.join('—' if EFF[e][k] is None else f"{EFF[e][k]:.1f}" for k, _ in ST6) + f" | **{LN[QB[e]['rule']]}** | **{LN[QB[e]['bh']]}** |")
    L += ['', '- 효율 = 도달 ÷ 원금손실(원금손실 1%p 당 도달 %p). 원금손실 0 이면 — 로 두고 1등으로 셈(손실 없이 도달).', '',
          '## 3. 8월 룰 자체 점검', '',
          '- **처음 보는 자료(41단계 판정 A · HY 없이 200일선 15일 다리만 · 지수 가격 · 왕복 0.1%)**: ^IXIC 1971-02 ~ 1998-12 룰 CAGR 11.0% · MDD −36.0% · Calmar 0.31 vs 그냥 보유 11.7% · −59.9% · 0.20 / '
          '^GSPC 1950-01 ~ 1996-12 룰 8.6% · −33.2% · 0.26 vs 그냥 8.4% · −48.2% · 0.17 — 두 지수 모두 룰이 낙폭을 크게 줄이고 CAGR 은 비슷(−0.7 ~ +0.2%p).']
    for e in EK[1:]:
        L.append(f"- **{e} {EV[e][0]} 뺀 판**: 원금손실 그냥 → 룰 " + ' · '.join(f"{r['L']} {pc_(r['b0'])}% → {pc_(r['b1'])}% ({pp_(r['dbelow'])})" for r in QA[e])
                 + f" — {'세 배율 모두 줄임' if all(r['dbelow'] < 0 for r in QA[e]) else '줄지 않는 배율 있음'}.")
    L += ['', '## 2. 1~60단계 판정 점검', '', '<<PART2>>', '',
          '## 제가 정한 것 (1 · 3절)', '',
          '1. **풀** — E1 = 60단계 닷컴 제외 풀 그대로(60단계와 숫자 일치). E2 ~ E4 = 그 구간 첫 거래일 ~ 끝 거래일 수익이 하루라도 들어간 블록을 뺀 시작점 목록에서 무작위(시드 SEED + 700 + 10 × 번호 + 블록 길이).',
          '2. **이어 붙임** — 각 전략의 실제 곡선(1999-04 ~ · 신호는 원래 날짜의 8월 룰)의 날 수익에서 그 구간 날만 빼고 곱함. 그래서 이어 붙인 날의 룰 상태는 원래 그날 상태(구간 앞 마지막 날 → 뒤 첫날로 바로 넘어감). E1 은 자료가 1999-04 부터라 2003-01 부터 시작. 7년 창은 이어 붙인 달력의 달로 셈(구간을 건너는 창 포함).',
          '3. **(나) 효율** = 도달 ÷ 원금손실. 지시의 "같은 원금손실 대비 도달" 을 한 숫자로 읽은 것. 1등은 룰 셋 · 그냥 셋 따로.', '',
          '## 시험 (1 · 3절)', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L.append(f"| {t['what']} | {t['got']:.6g} | {t['exp']:.6g} | {'O' if t['ok'] else 'X'} |")
    L += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE61_sample.md' if SAMPLE else 'STAGE61_leave_one_out.md'), L)
    if not SAMPLE:
        _json.dump({'events': {e: [EV[e][0], str(EV[e][1]), str(EV[e][2])] for e in EK}, 'boot': {f"{e}|{Lb}|{k}": v for (e, Lb, k), v in BT.items()},
                    'dca7': {f"{e}|{k}": v for (e, k), v in H7.items()}, 'qa': QA, 'eff': EFF, 'qb': QB, 'lines': [top2, top3], 'test': TEST},
                   open(BASE_DIR / 'STAGE61_leave_one_out.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print(top2)
    print(top3)
    print('시험', sum(t['ok'] for t in TEST), '/', len(TEST), [t['what'][:50] for t in TEST if not t['ok']])
    print(f"총 {elapsed()}")
