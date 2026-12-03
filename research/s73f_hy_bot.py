# -*- coding: utf-8 -*-
"""73단계 4번(사용자 지시 2026-12-03): 연구 엔진 HY 집계를 봇(정본)과 같게 — HY 자기 관측 달력(주식 휴장일 관측 포함)에서
126 관측 저점 · 20 관측 전 비교 · 5/20 확인 → 지수 거래일 d 의 HY 상태 = d 보다 앞선 마지막 HY 관측의 상태(발표 하루 늦음).
옛 연구 방식 = HY 를 주식 거래일에 채워 넣고(휴장일 관측 빠짐) 하루 늦춤. 신호 계산(봇)은 안 바꿈 — 연구 쪽만 봇에 맞춤.
부트스트랩 경로는 주식 거래일 블록이라, 경로 날마다 그 날이 온 실제 날짜 구간의 HY 관측(휴장일 포함)을 실제 변화폭 그대로 끼워 넣어 같은 셈을 함.
사용: py -3.11 -B s73f_hy_bot.py [--sample] [--workers N]"""
import sys
import csv
import random
import json as _json
import datetime as dt
from bisect import bisect_left, bisect_right
from s72_framework_check import *
from s73b_shoulder_knee import (get_js, path_js, path_days, base_arrays, shiftf, run_g, flat, I03, real_spells, DSX, NDXX, HYX, C2RX, AX, NX)
from mahy_lib import confirm_asym
from s24_lib import hy_raw_arr

P_ = CUR7


def hy_obs():
    rows = [r for r in csv.reader(open(DATA / 'hy_merged.csv', encoding='utf-8'))][1:]
    d = {dt.date.fromisoformat(r[0]): float(r[1]) for r in rows}
    for r in list(csv.reader(open(DATA / 's73' / 'fred_BAMLH0A0HYM2.csv', encoding='utf-8')))[1:]:
        dd = dt.date.fromisoformat(r[0])
        if dd not in d:
            d[dd] = float(r[1])
    ds = sorted(d)
    return ds, [d[x] for x in ds]


HOD, HOV = hy_obs()


def bot_states(vals):
    raw = hy_raw_arr(vals, P_['win'], P_['margin'], P_['lag'])
    return raw, confirm_asym(raw, P_['ne'], P_['nx'])


def runs_(b):
    out, c = [], 0
    for x in b:
        c = c + 1 if x else 0
        out.append(c)
    return out


def real_bot():
    """실제 날짜(DSX) 위 봇 방식 HY 다리 · 원조건 · 원조건 연속 일수."""
    raw, st = bot_states(HOV)
    rr = runs_(raw)
    h, hr, hn = [], [], []
    for d in DSX:
        i = bisect_left(HOD, d) - 1                     # d 보다 앞선 마지막 관측
        h.append(bool(st[i]) if i >= 0 else False)
        hr.append(bool(raw[i]) if i >= 0 else False)
        hn.append(rr[i] if i >= 0 else 0)
    return h, hr, hn


def path_bot(ks, hy0):
    """경로(수익 날 색인 k 목록) 위 봇 방식 HY 다리: 경로 날 t(원래 날짜 DS[k+1]) 마다 (DS[k], DS[k+1]] 의 실제 관측을 실제 변화폭으로 끼움."""
    vals, tag = [hy0], [(0, True)]
    cur = hy0
    for t, k in enumerate(ks[:NP - 1], start=1):
        a, b = DS[k], DS[k + 1]
        ia = bisect_right(HOD, a) - 1
        base_v = HOV[ia] if ia >= 0 else HOV[0]
        j0, j1 = bisect_right(HOD, a), bisect_right(HOD, b)
        start = cur
        for j in range(j0, j1):
            v = max(start + (HOV[j] - base_v), 1.0)
            vals.append(v)
            tag.append((t, HOD[j] == b))
            cur = v
    raw, st = bot_states(vals)
    rr = runs_(raw)
    T = min(NP, len(ks) + 1)
    h, hr, hn = [False] * T, [False] * T, [0] * T
    j = -1
    for t in range(T):
        while j + 1 < len(tag) and (tag[j + 1][0] < t or (tag[j + 1][0] == t and not tag[j + 1][1])):
            j += 1
        if j >= 0:
            h[t], hr[t], hn[t] = bool(st[j]), bool(raw[j]), rr[j]
    return h, hr, hn


def rule_bot(A, h):
    from s24_lib import ma_states_arr
    m = ma_states_arr(A['close'], 200, P_['S'], P_['B'])
    return [a or b for a, b in zip(m, h)]


G = {}


def init_worker(g):
    G.update(g)


def eval_ks(P, ci, f2, kr, close, hy, ks):
    A = base_arrays(close, hy)
    h, hr, hn = path_bot(ks, hy[0])
    old = [0.0 if r else 1.0 for r in A['rule']]
    new = [0.0 if r else 1.0 for r in rule_bot(A, h)]
    out = {}
    for k, f in (('R0', [1.0] * len(close)), ('R1', old), ('R1b', new)):
        hs = shiftf(f)
        w = hs[K0:E33 + 1]
        out[k] = run_g(P, ci, f2, kr, hs) + (sum(1 for x, y in zip(w, w[1:]) if x != y) / ((E33 - K0) / 252),)
    out['diff'] = sum(1 for x, y in zip(old, new) if x != y)
    return out


def task(arg):
    e, pid = arg
    x = get_js(e, pid) if e in ('E1', 'E0', 'X08', 'X22', 'DOT') else None
    if e == 'DOT':
        P, ci, f2, kr, close, hy = path_days(x)
        ks = x
    else:
        P, ci, f2, kr, close, hy = path_js(x)
        ks = flat(x)
    return (e, pid), eval_ks(P, ci, f2, kr, close, hy, ks)


def task_rs(arg):
    e, i, s = arg
    ks = list(range(s, s + NP - 1))
    P, ci, f2, kr, close, hy = path_days(ks)
    return (e, i), eval_ks(P, ci, f2, kr, close, hy, ks)


def runjobs(nw, fn, jobs):
    from multiprocessing import Pool
    if nw > 1:
        with Pool(nw) as pool:
            return dict(pool.map(fn, jobs, chunksize=2))
    return dict(fn(j) for j in jobs)


def agg(BR, e, keys, k):
    rs = [BR[(e, i)] for i in keys]
    sh = [x[k][2] / x['R0'][2] for x in rs]
    return {'sh50': q(sh, .5), 'succ': sum(1 for x in rs if x[k][0] >= NEED35) / len(rs), 'below': sum(1 for x in rs if x[k][0] < PRIN) / len(rs),
            'mdd50': q([x[k][1] for x in rs], .5), 'tr': sum(x[k][3] for x in rs) / len(rs), 'diff': sum(1 for x in rs if x['diff']) / len(rs)}


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    NRS = 6 if SAMPLE else 150
    blocks()
    # ---------------------------------------------------------------- 실제 날짜
    hb, hrb, hnb = real_bot()
    old_rule = AX['rule']
    m_ = [a and not b for a, b in zip(old_rule, AX['h'])]
    from s24_lib import ma_states_arr
    mm = ma_states_arr(NDXX, 200, P_['S'], P_['B'])
    new_rule = [a or b for a, b in zip(mm, hb)]
    assert [a or b for a, b in zip(mm, AX['h'])] == old_rule
    diffd = [DSX[i] for i in range(NX) if new_rule[i] != old_rule[i]]
    i26 = bisect_left(DSX, D(2026, 11, 20))
    TEST = [{'what': '봇 방식 실제 날짜: 2026-11-27(금) 지수 날 HY 다리 켜짐(11/26 추수감사절 관측까지 5일)', 'got': float(hb[DSX.index(D(2026, 11, 27))]), 'exp': 1.0, 'tol': 0},
            {'what': '봇 방식 실제 날짜: 2026-11-25 은 아직 꺼짐(4일)', 'got': float(hb[DSX.index(D(2026, 11, 25))]), 'exp': 0.0, 'tol': 0}]
    js0 = get_js('E1', 0)
    P, ci, f2, kr, close, hy = path_js(js0)
    hp, _, _ = path_bot(flat(js0), hy[0])
    TEST.append({'what': '경로 0(E1): 봇 방식 HY 다리와 옛 방식이 다른 날 비율(작아야 함 · 참고)', 'got': sum(1 for a, b in zip(hp, base_arrays(close, hy)['h']) if a != b) / NP, 'exp': 0.0, 'tol': 0.05})
    for t in TEST:
        t['ok'] = abs(t['got'] - t['exp']) <= t['tol'] + 1e-12
    print('시험', [t['ok'] for t in TEST])
    f_old = [0.0 if r else 1.0 for r in old_rule]
    f_new = [0.0 if r else 1.0 for r in new_rule]
    sp_old = [s for s in real_spells(f_old) if s['d0'] >= D(2003, 1, 1)]
    sp_new = [s for s in real_spells(f_new) if s['d0'] >= D(2003, 1, 1)]
    m_old = m_new = 1.0
    for s in sp_old:
        m_old *= s['mult']
    for s in sp_new:
        m_new *= s['mult']
    # ---------------------------------------------------------------- 부트스트랩
    EXP = ['E1', 'E0', 'X08', 'X22', 'DOT']
    BR = runjobs(nw, task, [(e, i) for e in EXP for i in range(NB)])
    n = len(PI_Q[0])
    rsj = []
    for e, lo in (('RS1', I03 - K0), ('RS0', 0)):
        rng = random.Random(SEED + 7350 + (1 if e == 'RS1' else 0))
        rsj += [(e, i, rng.randint(max(0, lo), n - NP + 1)) for i in range(NRS)]
    BR.update(runjobs(nw, task_rs, rsj))
    AG = {(e, k): agg(BR, e, range(NRS if e.startswith('RS') else NB), k) for e in EXP + ['RS1', 'RS0'] for k in ('R0', 'R1', 'R1b')}
    print('부트스트랩', elapsed())
    pc = lambda v: f"{v*100:.1f}"
    nm = {'E1': 'E1', 'E0': 'E0', 'X08': '2008 뺀 판', 'X22': '2022 뺀 판', 'DOT': '닷컴 끼움', 'RS1': '시작 150회 E1', 'RS0': '시작 150회 E0'}
    L_ = ['# 73단계 4번 — 연구 엔진 HY 집계를 봇과 같게 맞춘 뒤 R0 · R1 다시', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 부트스트랩 {NB}경로 · 연구만 · 봇 신호 계산 변경 없음" + (' · **표본 실행**' if SAMPLE else ''), '',
          f"실제 날짜 1999-04 ~ {DSX[-1]}: 지금 룰 방어 상태가 달라진 날 {len(diffd)}일 / {NX}일" + (f" (처음 {diffd[0]} · 마지막 {diffd[-1]})" if diffd else ''), '',
          f"실제 날짜 E1(2003 ~) 지금 룰 누적 주수 배율(가격만): 옛 {m_old:.3f} → 봇 방식 {m_new:.3f} · 방어 구간 {len(sp_old)} → {len(sp_new)}개", '',
          '2026 마지막 방어 구간: 옛 ' + (f"{sp_old[-1]['d0']} 결정" if sp_old else '') + ' → 봇 방식 ' + (f"{sp_new[-1]['d0']} 결정" if sp_new else ''), '',
          '## R0 · R1 표 (옛 → 봇 방식, 바뀐 칸만 굵게)', '',
          '| 판 | R1 주수(R0 대비) | R1 도달 | R1 원금손실 | R1 낙폭 중앙 | R1 매매 연 | 경로 중 결정이 하루라도 달라진 비율 |', '|---|---|---|---|---|---|---|']
    for e in EXP + ['RS1', 'RS0']:
        a, b = AG[(e, 'R1')], AG[(e, 'R1b')]
        f = lambda x, y, fmt: (f"**{fmt(x)} → {fmt(y)}**" if fmt(x) != fmt(y) else fmt(x))
        L_.append(f"| {nm[e]} | {f(a['sh50'], b['sh50'], lambda v: f'{v:.2f}')} | {f(a['succ'], b['succ'], pc)} | {f(a['below'], b['below'], pc)} | {f(a['mdd50'], b['mdd50'], lambda v: f'{v*100:.0f}%')} | {f(a['tr'], b['tr'], lambda v: f'{v:.1f}')} | {b['diff']*100:.0f}% |")
    L_ += ['', 'R0 은 HY 를 안 써서 그대로.', '', '## 실제 날짜에서 방어 시작이 달라진 구간(2003 ~)', '']
    so = {s['d0'] for s in sp_old}
    sn = {s['d0'] for s in sp_new}
    L_.append('- 옛에만: ' + (' · '.join(str(d) for d in sorted(so - sn)) or '없음'))
    L_.append('- 봇 방식에만: ' + (' · '.join(str(d) for d in sorted(sn - so)) or '없음'))
    L_ += ['', '## 시험', '', '| 대조 | 이번 | 기대 | 일치 |', '|---|---|---|---|']
    for t in TEST:
        L_.append(f"| {t['what']} | {round(t['got'], 4)} | {t['exp']} | {'O' if t['ok'] else 'X'} |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_hybot.md' if SAMPLE else 'STAGE73_hy_bot.md'), L_)
    if not SAMPLE:
        _json.dump({'agg': {f"{e}|{k}": v for (e, k), v in AG.items()}, 'diff_days': [str(d) for d in diffd], 'mult': [m_old, m_new], 'test': TEST},
                   open(BASE_DIR / 'STAGE73_hy_bot.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('끝', elapsed())
