# -*- coding: utf-8 -*-
"""73단계 2순위 보충(사용자 지시 2026-12-03): ① 닷컴 손익분기 확률 ② 공포 재매수의 되돌림(지금 룰 재매수로 다시 삼) 비율 ③ 되돌림 없는 순수 버전.
닷컴 손익분기 확률 = 7년 안에 닷컴형이 올 확률이 이 값을 넘으면 그 후보가 R0 보다 도달확률이 높아짐
  = (R0 도달 − 후보 도달) ÷ ((R0 도달 − 후보 도달) + (후보 닷컴 끼움 도달 − R0 닷컴 끼움 도달)). 후보 도달 ≥ R0 이면 0%(언제나 R0 이상).
사용: py -3.11 -B s73e_pure_breakeven.py [--sample] [--workers N]"""
import sys
import json as _json
import datetime as dt
from s72_framework_check import *
from s73d_sell_buy import (SELLS, BUYS, FEAR, decide2, base_arrays, path_fear, eval_path, js_of, path_js, path_days, runjobs, agg, cname, R0C, R1C, init_worker, G)

FEARB = [b for b in BUYS if b[0] in FEAR]
PURE = [(s, b + ('P',)) for s in SELLS for b in FEARB]
NORM = [(s, b) for s in SELLS for b in FEARB]


def task(arg):
    e, pid = arg
    x = js_of(e, pid)
    if e == 'DOT':
        P, ci, f2, kr, close, hy = path_days(x)
        ix = [x[0]] + [k + 1 for k in x[:NP - 1]]
    else:
        P, ci, f2, kr, close, hy = path_js(x)
        ix = path_idx(x, BLOCK)
    out = eval_path(P, ci, f2, kr, close, hy, ix, [R1C] + PURE)
    if e == 'E1':
        A = base_arrays(close, hy)
        F = path_fear(ix)
        st = {}
        for c in NORM:
            s_ = {}
            decide2(A, F, c[0], c[1], s_)
            st[c] = (s_.get('fear', 0), s_.get('fb', 0))
        out['stat'] = st
    return (e, pid), out


def brk(r0, r0d, x, xd):
    if x >= r0 - 1e-12:
        return 0.0
    if xd <= r0d + 1e-12:
        return None
    return (r0 - x) / ((r0 - x) + (xd - r0d))


if __name__ == '__main__':
    nw = int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 1
    NB = 6 if SAMPLE else N_BOOT
    blocks()
    BR = runjobs(nw, task, [(e, i) for e in ('E1', 'E0', 'DOT') for i in range(NB)], {'CELLS': []})
    print('부트스트랩', elapsed())
    AG = {(e, c): agg(BR, e, range(NB), c, R0C, R1C) for e in ('E1', 'E0', 'DOT') for c in [R0C, R1C] + PURE}
    J = _json.load(open(BASE_DIR / 'STAGE73_sell_buy.json', encoding='utf-8'))['agg']
    nrm = lambda e, c: J[f"{e}|{cname(c)}"]
    FB = {}
    for c in NORM:
        f_ = sum(BR[('E1', i)]['stat'][c][0] for i in range(NB))
        b_ = sum(BR[('E1', i)]['stat'][c][1] for i in range(NB))
        FB[c] = (b_ / (f_ + b_)) if (f_ + b_) else None
    r0, r0d = AG[('E1', R0C)]['succ'], AG[('DOT', R0C)]['succ']
    pc = lambda v: f"{v*100:.1f}"
    bk = lambda v: '— (닷컴에서도 R0 이하)' if v is None else f"{v*100:.0f}%"
    L_ = ['# 73단계 2순위 보충 — 닷컴 손익분기 확률 · 되돌림 비율 · 순수 버전', '',
          f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 세후 부트스트랩 {NB}경로 · 판정 판 E1 · 연구만" + (' · **표본 실행**' if SAMPLE else ''), '',
          '닷컴 손익분기 확률 = 7년 안에 닷컴형이 올 확률이 이 값을 넘으면 그 줄이 R0 보다 도달확률이 높아짐. 0% = 닷컴이 없어도 이미 R0 이상.', '',
          '되돌림 비율 = 공포 재매수 칸(되돌림 있는 기본판)에서 다시 산 날 중 공포 신호가 아니라 지금 룰 재매수 조건으로 산 비율(E1 경로 전체 · 신호 준비 1년 포함).', '',
          '| 줄 | 주수(R0 대비) | 도달 | 원금손실 | 닷컴 끼움 도달 · 원금손실 | 닷컴 손익분기 | 되돌림 비율 |', '|---|---|---|---|---|---|---|']

    def line(c, src, fb=None):
        a, d = src('E1', c), src('DOT', c)
        return f"| {cname(c)} | {a['sh50']:.2f} | {pc(a['succ'])}% | {pc(a['below'])}% | {pc(d['succ'])}% · {pc(d['below'])}% | {bk(brk(r0, r0d, a['succ'], d['succ']))} | {'' if fb is None else f'{fb*100:.0f}%'} |"
    agp = lambda e, c: AG[(e, c)]
    L_.append(line(R0C, agp))
    L_.append(line(R1C, agp))
    rank = sorted(NORM, key=lambda c: -nrm('E1', c)['sh50'])
    show = [c for c in NORM if c[0] == ('a',)] + [c for c in rank if c[0] != ('a',)][:12]
    for c in show:
        L_.append(line(c, nrm, FB[c]))
        L_.append(line((c[0], c[1] + ('P',)), agp))
    L_ += ['', '## 매도 × 재매수 종류별 순수 버전 가장 나은 칸(E1 주수)', '', '| 매도 × 재매수 | 순수 버전 가장 나은 칸 | 주수 | 도달 | 닷컴 끼움 원금손실 |', '|---|---|---|---|---|']
    for s in SELLS:
        for k in FEAR:
            cs = [c for c in PURE if c[0] == s and c[1][0] == k]
            b = max(cs, key=lambda c: AG[('E1', c)]['sh50'])
            L_.append(f"| {cname((s, ('a',)))} × {k} | {cname(b)} | {AG[('E1', b)]['sh50']:.2f} | {pc(AG[('E1', b)]['succ'])}% | {pc(AG[('DOT', b)]['below'])}% |")
    L_ += ['', f"실행 {elapsed()}", '']
    write_md(BASE_DIR / ('STAGE73_sample_pure.md' if SAMPLE else 'STAGE73_pure_breakeven.md'), L_)
    if not SAMPLE:
        _json.dump({'agg': {f"{e}|{cname(c)}": v for (e, c), v in AG.items()}, 'fallback': {cname(c): v for c, v in FB.items()}},
                   open(BASE_DIR / 'STAGE73_pure_breakeven.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
    print('끝', elapsed())
