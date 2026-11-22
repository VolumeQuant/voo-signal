# -*- coding: utf-8 -*-
"""24-7. 이동평균 종류 -> STAGE24_7_MA_TYPE.md
EMA {150,200,250}(확인 15/15) · "P일 평균가 vs 200일선"(SMA200 · EMA200), P {5,10,20}."""
from s24_lib import *

DEC = ['EMA = 표준 지수이동평균(α = 2/(n+1)), 처음 n일 단순평균으로 시작. 확인 15/15, HY leg 불변.',
       '"P일 평균가 vs 200일선" = 비교 가격을 종가 대신 최근 P일 종가 단순평균으로 바꿈(기준선 SMA200 또는 EMA200), 확인 15/15 그대로. P=1 이 현행(SMA200).',
       '축: EMA 기간 {150,200,250}(끝이면 50 확장) → P {5,10,20} 을 SMA200 · EMA200 각각(끝이면 아래 P=2 · 위 P=30 확장). ③ 이웃 = 같은 축 인접값. "봉우리면 SMA200 유지" 는 EMA 축이 현행 SMA200 보다 못할 때.']
S = Stage('24-7', '이동평균 종류 — EMA 기간 · P일 평균가 비교', DEC)


def ma_ema(n):
    return lambda c, a: ma_states_arr(c, 200, 15, 15, line=ema(c, n))


def ma_avgprice(kind, P):
    def fn(c, a):
        line = rolling_mean(c, 200) if kind == 'SMA' else ema(c, 200)
        return ma_states_arr(c, 200, 15, 15, line=line, price=rolling_mean(c, P))
    return fn


namer = lambda m: (f"EMA{m['n']}" if 'n' in m else f"{m['kind']}200 vs P={m['P']}일 평균가")
GR = {'n': [150, 200, 250], 'P': [5, 10, 20]}
names, vals, _ = S.axis('EMA 기간', lambda v: make_rule(namer({'n': v}), ma=ma_ema(v), n=v), GR['n'], step=50)
GR['n'] = vals
GP = {}
for kind in ('SMA', 'EMA'):
    mkp = lambda v, kind=kind: make_rule(namer({'kind': kind, 'P': v}), ma=ma_avgprice(kind, v), kind=kind, P=v)
    names, vals, _ = S.axis(f'{kind}200 · P축', mkp, GR['P'], ext=False)
    cal = [S.score(n) for n in names]
    k = cal.index(max(cal))
    if k == 0:
        names.insert(0, S.add(mkp(2))); vals.insert(0, 2); S.axes[-1]['note'] = '아래 확장 2'
    elif k == len(cal) - 1:
        names.append(S.add(mkp(30))); vals.append(30); S.axes[-1]['note'] = '위 확장 30'
    S.axes[-1].update(names=names, vals=vals, cal=[S.score(n) for n in names]); S.axes[-1]['shape'] = shape(S.axes[-1]['cal'])
    GP[kind] = vals
print(f"룰 {len(S.order)}개 {elapsed()}")


def neigh(nm):
    m = S.rules[nm]['meta']
    if 'n' in m:
        return neighbors_of(m, {'n': GR['n']}, namer)
    return neighbors_of(m, {'P': GP[m['kind']]}, namer, fixed=('kind',))


S.judge_all(neigh)
L = S.table() + S.axes_table() + S.judge_table()
best_nm = max(S.order, key=S.score)
b, c = S.res[best_nm], S.cur
ema_ax = S.axes[0]
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('SMA200 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- EMA 축 Calmar 평균 " + ' · '.join(f"{v:g}→{cc:.3f}" for v, cc in zip(ema_ax['vals'], ema_ax['cal'])) + f" ({ema_ax['shape']}) vs 현행 SMA200 {(c['SPY']['full0']['calmar']+c['QQQ']['full0']['calmar'])/2:.3f}.",
       f"- P 축: SMA200 " + ' · '.join(f"{v:g}→{cc:.3f}" for v, cc in zip(S.axes[1]['vals'], S.axes[1]['cal'])) + f" ({S.axes[1]['shape']}) · EMA200 " + ' · '.join(f"{v:g}→{cc:.3f}" for v, cc in zip(S.axes[2]['vals'], S.axes[2]['cal'])) + f" ({S.axes[2]['shape']}).",
       f"- 가장 근접 {best_nm}: SPY {b['SPY']['full0']['calmar']:.3f} / QQQ {b['QQQ']['full0']['calmar']:.3f} (현행 {c['SPY']['full0']['calmar']:.3f} / {c['QQQ']['full0']['calmar']:.3f}), 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])}.",
       '- 룰 변경 없음.']
S.write('STAGE24_7_MA_TYPE.md', 'stage24_7_result.json', L, CON)
