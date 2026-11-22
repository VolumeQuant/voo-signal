# -*- coding: utf-8 -*-
"""24-5. HY 단독 매도 분할 -> STAGE24_5_HY_PARTIAL.md
HY 단독 발동 시 매도 비중 f ∈ {25,50,75,100}%, 잔여분은 MA 15일 조건 충족 시 매도."""
from s24_lib import *

DEC = ['노출 = MA 방어면 0 · HY 만 방어면 1 − f/100 · 둘 다 아니면 1. 복귀는 현행(두 leg 모두 해제). f=100 = 현행. 축 f {25,50,75,100}, 최선이 25 면 0(HY 매도 없음 = HY leg 제거) 으로 확장, 100 은 상한이라 위 확장 없음.',
       '사건 창 수익 = 창 안 룰 평가액 수익(window_stats, 전 구간 러닝피크 MDD) 2011 = 2011-07-01~2012-06-30 · 2020 = 2020-02-01~2020-12-31. 허위 경보 비용 = HY 단독 방어 에피소드(에피소드 내내 MA 방어 아님)에서 (매도 비중) × (복귀 체결가 ÷ 매도 체결가 − 1) 의 합과 건수.']
S = Stage('24-5', 'HY 단독 매도 분할 — 매도 비중 25 / 50 / 75 / 100%', DEC)


def expo_f(f):
    def fn(ma_def, hy_def, ctx):
        return [0.0 if m else ((1 - f / 100.0) if h else 1.0) for m, h in zip(ma_def, hy_def)]
    return fn


namer = lambda m: f"HY 매도 {m['f']:g}%" + (' (현행)' if m['f'] == 100 else '')
GR = [25, 50, 75, 100]
mkf = lambda v: make_rule(namer({'f': v}), expo=expo_f(v), f=v)
names, vals, best = S.axis('HY 매도 비중 f', mkf, GR, ext=False)
cal = [S.score(n) for n in names]
if cal.index(max(cal)) == 0:
    names.insert(0, S.add(mkf(0))); vals.insert(0, 0); S.axes[-1]['note'] = '아래 확장 0 (HY 매도 없음)'
else:
    S.axes[-1]['note'] = '위 확장 없음(100% 이 상한)'
S.axes[-1].update(names=names, vals=vals, cal=[S.score(n) for n in names]); S.axes[-1]['shape'] = shape(S.axes[-1]['cal'])
GR = vals
S.judge_all(lambda nm: neighbors_of(S.rules[nm]['meta'], {'f': GR}, namer))

WIN = [('2011', D(2011, 7, 1), D(2012, 6, 30)), ('2020', D(2020, 2, 1), D(2020, 12, 31))]
L = S.table() + S.axes_table()
L += ['## 사건 창 수익 · HY 단독 허위 경보 비용', '', '| 자산 | 룰 | ' + ' | '.join(f"{w} 창 수익 / 창 MDD" for w, _, _ in WIN) + ' | HY 단독 에피소드 · 비용 합(놓친 상승 × 비중) |', '|---|---|' + '---|' * len(WIN) + '---|']
EVJ = {}
for s in SYMS:
    r = R[s]
    for nm in S.order:
        res = S.res[nm][s]
        cells = []
        for w, d0, d1 in WIN:
            ws = window_stats(r.ds, res['eq0'], d0, d1)
            cells.append(f"{pc(ws['ret'])} / {pc(ws['mdd'])}")
        exp, ma_def = res['exp'], res['ctx']['ma_def']
        n = len(exp)
        cnt, cost = 0, 0.0
        for a, b in episodes(exp):
            if b >= n or any(ma_def[a:b]):
                continue
            cnt += 1
            cost += (1 - exp[a]) * (r.adj[min(b + 1, n - 1)] / r.adj[min(a + 1, n - 1)] - 1)
        EVJ[(nm, s)] = {'fa_n': cnt, 'fa_cost': cost}
        L.append(f"| {s} | {nm} | " + ' | '.join(cells) + f" | {cnt}건 · {cost*100:+.1f}%p |")
L.append('')
L += S.judge_table()
S.extra_json = {'events': {f"{nm}|{s}": v for (nm, s), v in EVJ.items()}}
cur_nm = namer({'f': 100})
best_nm = max([n for n in S.order if n != cur_nm], key=S.score)
b, c = S.res[best_nm], S.cur
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('현행(HY 단독 100% 매도) 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- f 축: " + ' · '.join(f"{v:g}→{cc:.3f}" for v, cc in zip(S.axes[0]['vals'], S.axes[0]['cal'])) + f" ({S.axes[0]['shape']}). 가장 근접 {best_nm}: Calmar SPY {b['SPY']['full0']['calmar']:.3f} / QQQ {b['QQQ']['full0']['calmar']:.3f} (현행 {c['SPY']['full0']['calmar']:.3f} / {c['QQQ']['full0']['calmar']:.3f}), MDD {pc(b['SPY']['full0']['mdd'])} / {pc(b['QQQ']['full0']['mdd'])}, 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])}.",
       f"- HY 단독 허위 경보 비용(QQQ): 현행 {EVJ[(cur_nm, 'QQQ')]['fa_n']}건 · {EVJ[(cur_nm, 'QQQ')]['fa_cost']*100:+.1f}%p → {best_nm} {EVJ[(best_nm, 'QQQ')]['fa_cost']*100:+.1f}%p (비중만큼 줄어듦) — 대신 2008 · 2020 형 급락에서 HY 가 먼저 잡아 주는 몫도 같은 비율로 줄어듦.",
       '- 룰 변경 없음.']
S.write('STAGE24_5_HY_PARTIAL.md', 'stage24_5_result.json', L, CON)
