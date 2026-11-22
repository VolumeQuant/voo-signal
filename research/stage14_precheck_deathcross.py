# -*- coding: utf-8 -*-
"""14단계 사전확인. ^GSPC 데드크로스(단기 SMA < 장기 SMA 첫날, 골든크로스로 해제)가 진짜(2022·2018)와 가짜(신규 허위 경보 6건)를 가르는가 — 날짜표만.
격자 단기 {10,20,50} × 장기 {100,200} + 추가 장기 {50,60}(단기<장기: 10/50, 20/50, 10/60, 20/60, 50/60). 백테스트 없음."""
import datetime as dt
from mahy_lib import *

A_, hd, hv, sig = load_all()
D = dt.date
idx_dates, idx_close = sig_for(sig, 'SPY')      # ^GSPC
pos = {d: i for i, d in enumerate(idx_dates)}


def cross_states(s, l):
    ms, ml = rolling_mean(idx_close, s), rolling_mean(idx_close, l)
    dead, events = {}, []     # events: (date, 'D'|'G')
    state = False
    for i, d in enumerate(idx_dates):
        if ms[i] is None or ml[i] is None or i == 0 or ms[i - 1] is None or ml[i - 1] is None:
            dead[d] = False
            continue
        if not state and ms[i] < ml[i] and ms[i - 1] >= ml[i - 1]:
            state = True
            events.append((d, 'D'))
        elif state and ms[i] > ml[i] and ms[i - 1] <= ml[i - 1]:
            state = False
            events.append((d, 'G'))
        dead[d] = state
    return dead, events


def last_death_before(events, d):
    c = [e for e, k in events if k == 'D' and e <= d]
    return c[-1] if c else None


def tdays(a, b):
    """a→b 거래일 수(^GSPC 달력)"""
    ia = min((i for i, d in enumerate(idx_dates) if d >= a), default=None)
    ib = min((i for i, d in enumerate(idx_dates) if d >= b), default=None)
    return (ib - ia) if (ia is not None and ib is not None) else None


# 진짜: 현행 SPY 매도일(체결) 2022-03-11 · 2018-11-26 (13b 사건표)
REAL = [('2022-01-03~03-04', D(2022, 1, 3), D(2022, 3, 11)), ('2018-10-01~11-26', D(2018, 10, 1), D(2018, 11, 26))]
# 가짜: 13·13b 신규 허위 경보 6건 (월 창)
FAKE = [('1999-09', D(1999, 9, 1), D(1999, 9, 30)), ('2004-05', D(2004, 5, 1), D(2004, 5, 31)), ('2005-07', D(2005, 7, 1), D(2005, 7, 31)),
        ('2012-11', D(2012, 11, 1), D(2012, 11, 30)), ('2023-11', D(2023, 11, 1), D(2023, 11, 30)), ('2026-03~04', D(2026, 3, 1), D(2026, 4, 30))]
# 현행 22건 허위 경보 (2단계 정의 강세장 에피소드) 의 매도일
BULL_SELLS = []
SLOW = [(D(2000, 3, 1), D(2002, 10, 31)), (D(2007, 10, 1), D(2009, 3, 31)), (D(2022, 1, 1), D(2022, 12, 31))]
FAST = [(D(2011, 7, 1), D(2011, 9, 30)), (D(2018, 10, 1), D(2018, 12, 31)), (D(2020, 2, 1), D(2020, 4, 30)), (D(2025, 2, 1), D(2025, 4, 30))]
for sym, start in (('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))):
    d, e, eq, tr, m = run_rule(A_[sym], sig_for(sig, sym), hd, hv, start)
    ds = d['dates']
    p2 = {x: i for i, x in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        if b is None:
            continue
        tag = 'bull'
        for a, bb in SLOW:
            if sl[0] <= bb and b[0] >= a:
                tag = 'slow'
        if tag == 'bull':
            for a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and b[0] >= a:
                    tag = 'fast'
        if tag == 'bull':
            BULL_SELLS.append((sym, sl[0], b[0]))
assert len(BULL_SELLS) == 22, len(BULL_SELLS)

L = ['# 14단계 사전확인. S&P 데드크로스가 2022·2018(진짜)과 신규 허위 경보 6건(가짜)을 가르는가 — 날짜표만', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · ^GSPC 종가 SMA · 데드크로스 = 단기 SMA 가 장기 SMA 아래로 내려간 첫날, 골든크로스로 해제 · 백테스트 없음", '',
     '판정 기준(상태): 진짜 = 현행 SPY 매도 체결일(2022-03-11 · 2018-11-26) 에 데드크로스 상태가 살아 있고 그 교차일이 매도일보다 앞서면 O(교차일 · 앞선 거래일 수). 가짜 = 월 창 안에 데드크로스 상태가 하루라도 있으면 O(창 안 신규 교차일 또는 "창 전부터" S). 현행 22건 = 매도 체결일에 상태 O 인 건수.',
     '✓ = 진짜 2건 모두 O AND 가짜 6건 중 X 가 4건 이상.', '',
     '| 단기/장기 | ' + ' | '.join(n for n, _, _ in REAL) + ' | ' + ' | '.join(n for n, _, _ in FAKE) + ' | 현행 22건 중 O | ✓ |',
     '|---|' + '---|' * (len(REAL) + len(FAKE) + 2)]
checks = []
COMBOS = [(s, l) for s in (10, 20, 50) for l in (100, 200)] + [(10, 50), (20, 50), (10, 60), (20, 60), (50, 60)]
for s, l in COMBOS:
    if True:
        dead, events = cross_states(s, l)
        cells = []
        real_ok = True
        for name, w0, sell in REAL:
            if dead.get(sell, False):
                cd = last_death_before(events, sell)
                n = tdays(cd, sell)
                cells.append(f"O {cd} (+{n}일)")
            else:
                cells.append('X')
                real_ok = False
        fake_x = 0
        for name, w0, w1 in FAKE:
            days = [d for d in idx_dates if w0 <= d <= w1]
            if not days:
                cells.append('—(데이터 없음)')
                continue
            active = any(dead.get(d, False) for d in days)
            ev = [e for e, k in events if k == 'D' and w0 <= e <= w1]
            if active:
                cells.append(f"O ({ev[0]})" if ev else 'O (S, 창 전부터)')
            else:
                cells.append('X')
                fake_x += 1
        n22 = sum(1 for sym, sd, bd in BULL_SELLS if dead.get(sd, False))
        ok = real_ok and fake_x >= 4
        checks.append(((s, l), ok))
        L.append(f"| {s}/{l} | " + ' | '.join(cells) + f" | {n22} / 22 | {'✓' if ok else '✗'} |")
L.append('')
passed = [c for c, ok in checks if ok]
L.append(f"**✓ 조합: {passed if passed else '없음 → 본 실험 불필요'}**")
L.append('')
# 참고: 진짜 창 안 교차 일지
L += ['## 참고 — 진짜 2건 창의 데드크로스/골든크로스 일지 (창 시작 60일 전 ~ 매도일)', '']
for s, l in COMBOS:
    if True:
        dead, events = cross_states(s, l)
        for name, w0, sell in REAL:
            ev = [(e, k) for e, k in events if w0 - dt.timedelta(days=60) <= e <= sell]
            L.append(f"- {s}/{l} · {name}: " + (', '.join(f"{k} {e}" for e, k in ev) if ev else '교차 없음') + f" · 매도일 상태 {'D' if dead.get(sell) else '—'}")
L.append('')
write_md(__import__('mahy_lib').BASE / 'STAGE14_PRECHECK_DEATHCROSS.md', L)
print('\n'.join(L))
