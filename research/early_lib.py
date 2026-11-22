# -*- coding: utf-8 -*-
"""6단계 공용: 조기 복귀 + 손절 상태기계 (1라운드·2라운드 공유).
평시 -> 방어(기존 룰 매도) -> 조기 보유(신호 매수, 손절만) -> 기존 복귀조건 충족 시 평시(잔여 전량).
gate_months: 조기 복귀 '첫 진입' 신호를 방어 시작(기존 룰 매도 체결일) 후 N개월 이내에만 허용(None = 게이트 없음).
             게이트 뒤엔 새 진입 없음. 이미 보유 중인 조기 포지션의 추가 분할·손절은 그대로."""
import datetime as dt
import math
from mahy_lib import *


def add_months(d, n):
    y, m = d.year, d.month + n
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    import calendar
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def prep(A_, sig, hd, hv, sym, start, ma_periods=(10, 20, 50, 200)):
    idx_dates, idx_close = sig_for(sig, sym)
    daily = build_daily(A_[sym], idx_dates, idx_close, hd, hv, start)
    ds = daily['dates']
    daily['mas'] = {}
    for n in ma_periods:
        r = rolling_mean(idx_close, n)
        daily['mas'][n] = ffill_lookup({d: v for d, v in zip(idx_dates, r) if v is not None}, ds, None)
    daily['base_def'] = [m or h for m, h in zip(daily['ma_def'], daily['hy_def'])]
    return daily


def episodes_baseline(bd):
    eps, i0, state = [], None, bd[0]
    for k in range(1, len(bd)):
        if bd[k - 1] != state:
            state = bd[k - 1]
            if state:
                i0 = k
            else:
                eps.append((i0, k))
                i0 = None
    if i0 is not None:
        eps.append((i0, None))
    return eps


class Det:
    """R: 저점 대비 +X%. 발동 순간 저점 추적을 발동일 종가로 리셋(재신호 = 리셋 뒤 새 저점 대비 다시 +X%).
       GC: 단기 MA 가 장기 MA 를 상향 돌파하는 날(재신호 = 데드크로스 뒤 다시 골든크로스). 저점 = 탐지 시작 이후 최저 종가."""
    def __init__(self, a, daily):
        self.a, self.close = a, daily['close']
        self.x = {'R10': 0.10, 'R20': 0.20}.get(a)
        if self.x is None:
            s, l = a[2:].split('/')
            self.ms, self.ml = daily['mas'][int(s)], daily['mas'][int(l)]
        self.started = False

    def start(self, k):
        self.low, self.started = self.close[k], True

    def step(self, k):
        c = self.close[k]
        self.low = min(self.low, c)
        if self.x is not None:
            if c >= self.low * (1 + self.x):
                fl, self.low = self.low, c
                return fl
            return None
        a, b, a0, b0 = self.ms[k], self.ml[k], self.ms[k - 1], self.ml[k - 1]
        if None not in (a, b, a0, b0) and a > b and a0 <= b0:
            return self.low
        return None


def run_rule(daily, rule, cost_rt=0.0, gate_months=None):
    """rule = (A 신호, N 분할, C 간격('+5%'|'+15%'|'재신호'|None), D 손절('없음'|'반등저점'|'-5%'|'-3%'|'-2%'|'-15%'))"""
    a, N, c, d = rule
    ds, close, adj, bd = daily['dates'], daily['close'], daily['adj'], daily['base_def']
    n = len(ds)
    exp = [0.0] * n
    det = Det(a, daily)
    phase = 'defense' if bd[0] else 'normal'
    pending = 0 if bd[0] else None
    rounds, cur = [], None
    tranches = avg = last_trig = reb_low = None
    def_start = ds[0] if bd[0] else None
    gate_end = None
    stop_pct = {'-2%': 0.98, '-3%': 0.97, '-5%': 0.95, '-15%': 0.85}.get(d)
    for k in range(n):
        if pending is not None and k == pending:
            det.start(k)
            pending = None
        if phase == 'normal':
            if bd[k]:
                phase, pending, target = 'defense', k + 1, 0.0
                def_start = ds[min(k + 1, n - 1)]
                gate_end = add_months(def_start, gate_months) if gate_months else None
            else:
                target = 1.0
        elif phase == 'defense':
            if not bd[k]:
                phase, target = 'normal', 1.0
            else:
                target = 0.0
                if det.started and pending is None:
                    fl = det.step(k)
                    if fl is not None and (gate_end is None or ds[k] <= gate_end):
                        phase, tranches, avg, last_trig, reb_low = 'early', 1, close[k], close[k], fl
                        cur = {'sig': ds[k], 'entry_k': min(k + 1, n - 1), 'tr': [k], 'exit_k': None, 'reason': None, 'def_start': def_start}
                        rounds.append(cur)
                        target = 1.0 / N
        else:
            if not bd[k]:
                phase, target = 'normal', 1.0
                cur['exit_k'], cur['reason'] = min(k + 1, n - 1), '자연 복귀'
            else:
                stop = (d == '반등저점' and close[k] < reb_low) or (stop_pct is not None and close[k] <= avg * stop_pct)
                if stop:
                    phase, pending, target = 'defense', k + 1, 0.0
                    cur['exit_k'], cur['reason'] = min(k + 1, n - 1), '손절'
                else:
                    if tranches < N:
                        add = False
                        if c in ('+5%', '+15%'):
                            add = close[k] >= last_trig * (1 + (0.05 if c == '+5%' else 0.15))
                        elif c == '재신호':
                            fl = det.step(k)
                            if fl is not None:
                                add, reb_low = True, fl
                        if add:
                            tranches += 1
                            avg = (avg * (tranches - 1) + close[k]) / tranches
                            last_trig = close[k]
                            cur['tr'].append(k)
                    target = tranches / N
        exp[k] = target
    if cur is not None and cur['exit_k'] is None:
        cur['exit_k'], cur['reason'] = n - 1, '진행중'
    eq, tr = simulate(ds, adj, exp, cost_rt=cost_rt)
    for r in rounds:
        r['pnl'] = eq[r['exit_k']] / eq[r['entry_k']] - 1
        r['ntr'] = len(r['tr'])
        r['avg_adj'] = sum(adj[min(k + 1, n - 1)] for k in r['tr']) / len(r['tr'])
    stops = sum(1 for r in rounds if r['reason'] == '손절')
    pp5 = pp20 = 0
    pp_cost, pp_prem = 0.0, []
    for i in range(len(rounds) - 1):
        r0, r1 = rounds[i], rounds[i + 1]
        if r0['reason'] == '손절':
            gap = r1['entry_k'] - r0['exit_k']
            if gap <= 20:
                pp20 += 1
                pp_cost += math.log(1 + r0['pnl'])
                pp_prem.append(adj[r1['entry_k']] / adj[r0['exit_k']] - 1)
                if gap <= 5:
                    pp5 += 1
    return {'eq': eq, 'tr': tr, 'rounds': rounds, 'stops': stops, 'early': len(rounds), 'm': metrics(ds, eq),
            'w': {k: window_stats(ds, eq, *v) for k, v in WIN6.items()},
            'pp5': pp5, 'pp20': pp20, 'pp_cost': math.exp(pp_cost) - 1, 'pp_prem': (sum(pp_prem) / len(pp_prem)) if pp_prem else 0.0}


WIN6 = {'2000': (dt.date(2000, 1, 1), dt.date(2003, 12, 31)), '2008': (dt.date(2007, 1, 1), dt.date(2009, 12, 31)), '2022': (dt.date(2022, 1, 1), dt.date(2023, 12, 31))}
