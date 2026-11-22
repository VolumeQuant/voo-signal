# -*- coding: utf-8 -*-
"""24-4. HY 해제 조건 재정의 -> STAGE24_4_HY_RELEASE.md
R0 현행 해소 20일 연속 / R1 HY ≤ 126일 저점 + W 지속 D일 / R2 HY < 자기 L일 이동평균 지속 D일 / R3 방어 중 지수 신고가 → 즉시 해제(R0 에 추가)"""
from s24_lib import *

DEC = ['HY 진입(원시조건 5일 연속)은 현행. 해제만 교체: R1 "HY ≤ 126일 저점 + W" 가 D일 연속 / R2 "HY < HY 의 L일 단순평균" 이 D일 연속. R1 · R2 는 **현행 20일 해소 조건을 대체**(둘 다 아님).',
       'R3 = 현행 R0 해제에 **추가**로, HY 방어 중 신호 지수 종가가 그때까지의 역대 최고 종가(전 기간 러닝 최고) 이상이면 그 날 즉시 해제, 그 HY 에피소드는 R0 상태가 풀릴 때까지 무시. "방어 시작 후 신고가" 를 역대 신고가로 읽음(보수적). MA leg 방어는 그대로.',
       '축: R1 W {0.25,0.5,0.75}(D=20) → D {5,10,20}(W 최선) → 인접 4점. R2 L {20,50,100}(D=10) → D {5,10,20}(L 최선) → 인접. 최선 = SPY·QQQ Calmar 평균(비용 0). 끝이면 격자 간격 확장.',
       '출력 창: 재진입 = 창 안 복귀(노출 <1 → 1) 신호일 전부 · 휩소 = 창 안 방어 진입 건수. 2000~02 = 2000-03-01~2003-06-30 · 2008~09 = 2007-10-01~2009-12-31 · 2011 = 2011-07-01~2012-06-30 · 2020 = 2020-02-01~2020-12-31. 허위 경보 비용 = HY 단독 방어(에피소드 내내 MA 방어 아님) 에피소드에서 복귀 체결가 ÷ 매도 체결가 − 1 의 합(양수 = 놓친 상승) 과 건수.']
S = Stage('24-4', 'HY 해제 조건 재정의 — 저점 근접 · 이동평균 하회 · 지수 신고가', DEC)
GR = {'W': [0.25, 0.5, 0.75], 'D1': [5, 10, 20], 'L': [20, 50, 100], 'D2': [5, 10, 20]}


def hy_release(kind, W=0.0, Lw=0, Dd=0):
    def fn(v, a):
        raw = hy_raw_arr(v, 126, 1.0, 20)
        tr = rmin(v, 126)
        mm = rolling_mean(v, Lw) if kind == 'R2' else None
        st, sd, sr = False, 0, 0
        out = []
        for i, x in enumerate(v):
            sd = sd + 1 if raw[i] else 0
            if not st:
                if sd >= 5:
                    st, sr = True, 0
            else:
                cond = (tr[i] is not None and x <= tr[i] + W) if kind == 'R1' else (mm[i] is not None and x < mm[i])
                sr = sr + 1 if cond else 0
                if sr >= Dd:
                    st = False
            out.append(st)
        return out
    return fn


def expo_r3(ma_def, hy_def, ctx):
    close = ctx['close']
    out, rel, prev_h, runmax = [], False, False, -1e300
    for i, (m, h) in enumerate(zip(ma_def, hy_def)):
        c = close[i]
        if h and not prev_h:
            rel = False
        if h and not rel and c is not None and c >= runmax and i > 0:
            rel = True
        if c is not None and c > runmax:
            runmax = c
        eff = h and not rel
        out.append(0.0 if (m or eff) else 1.0)
        prev_h = h
    return out


namer = lambda m: ('R0 현행' if m['kind'] == 'R0' else (f"R1 W={m['W']:.2f} D={m['D1']}" if m['kind'] == 'R1' else (f"R2 L={m['L']} D={m['D2']}" if m['kind'] == 'R2' else 'R3 지수 신고가 즉시 해제')))


def rule(**m):
    k = m['kind']
    if k == 'R0':
        return make_rule(namer(m), **m)
    if k == 'R1':
        return make_rule(namer(m), hy=hy_release('R1', W=m['W'], Dd=m['D1']), **m)
    if k == 'R2':
        return make_rule(namer(m), hy=hy_release('R2', Lw=m['L'], Dd=m['D2']), **m)
    return make_rule(namer(m), expo=expo_r3, **m)


S.add(rule(kind='R0'))
names, vals, best = S.axis('R1 W축 (D=20)', lambda v: rule(kind='R1', W=round(v, 2), D1=20), GR['W'], step=0.25)
GR['W'] = [round(v, 2) for v in vals]
Wb = S.rules[best]['meta']['W']
names, vals, best = S.axis(f'R1 D축 (W={Wb:.2f})', lambda v: rule(kind='R1', W=Wb, D1=v), GR['D1'], step=5)
GR['D1'] = vals
Db = S.rules[best]['meta']['D1']
for nm in neighbors_of({'kind': 'R1', 'W': Wb, 'D1': Db}, {'W': GR['W'], 'D1': GR['D1']}, namer):
    S.add(rule(kind='R1', W=float(nm.split('W=')[1].split()[0]), D1=int(nm.split('D=')[1])))
names, vals, best = S.axis('R2 L축 (D=10)', lambda v: rule(kind='R2', L=v, D2=10), GR['L'], step=50)
GR['L'] = vals
Lb = S.rules[best]['meta']['L']
names, vals, best = S.axis(f'R2 D축 (L={Lb})', lambda v: rule(kind='R2', L=Lb, D2=v), GR['D2'], step=5)
GR['D2'] = vals
D2b = S.rules[best]['meta']['D2']
for nm in neighbors_of({'kind': 'R2', 'L': Lb, 'D2': D2b}, {'L': GR['L'], 'D2': GR['D2']}, namer):
    S.add(rule(kind='R2', L=int(nm.split('L=')[1].split()[0]), D2=int(nm.split('D=')[1])))
S.add(rule(kind='R3'))
print(f"룰 {len(S.order)}개 평가 {elapsed()}")


def neigh(nm):
    m = S.rules[nm]['meta']
    if m['kind'] in ('R0', 'R3'):
        return None
    return neighbors_of(m, {'W': GR['W'], 'D1': GR['D1']} if m['kind'] == 'R1' else {'L': GR['L'], 'D2': GR['D2']}, namer)


S.judge_all(neigh)

WIN = [('2000~02', D(2000, 3, 1), D(2003, 6, 30)), ('2008~09', D(2007, 10, 1), D(2009, 12, 31)), ('2011', D(2011, 7, 1), D(2012, 6, 30)), ('2020', D(2020, 2, 1), D(2020, 12, 31))]


def false_alarms(sym, res):
    r = R[sym]
    exp, ma_def = res['exp'], res['ctx']['ma_def']
    n = len(exp)
    cost, cnt = 0.0, 0
    for a, b in episodes(exp):
        if b >= n or any(ma_def[a:b]):
            continue
        sp, bp = r.adj[min(a + 1, n - 1)], r.adj[min(b + 1, n - 1)]
        cnt += 1
        cost += bp / sp - 1
    return cnt, cost


L = S.table() + S.axes_table()
L += ['## 사건 창 — 재진입 시점 · 휩소 · HY 단독 허위 경보 비용', '']
EVJ = {}
for s in SYMS:
    r = R[s]
    L += [f"### {s}", '', '| 룰 | ' + ' | '.join(f"{n} 복귀(휩소)" for n, _, _ in WIN) + ' | HY 단독 에피소드 수 · 놓친 상승 합 |', '|---|' + '---|' * len(WIN) + '---|']
    for nm in S.order:
        res = S.res[nm][s]
        cells = []
        for wn, d0, d1 in WIN:
            re = [d for a, b in episodes(res['exp']) if b < len(res['exp']) for d in [r.ds[b]] if d0 <= d <= d1]
            cells.append((', '.join(f"{d:%y-%m-%d}" for d in re[:4]) + (' …' if len(re) > 4 else '') if re else '—') + f" ({sell_events(r.ds, res['exp'], d0, d1)})")
        cnt, cost = false_alarms(s, res)
        EVJ[(nm, s)] = {'fa_n': cnt, 'fa_cost': cost}
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {cnt}건 · {cost*100:+.1f}%p |")
    L.append('')
L += S.judge_table()
S.extra_json = {'events': {f"{nm}|{s}": v for (nm, s), v in EVJ.items()}}
best_nm = max([n for n in S.order if n != 'R0 현행'], key=S.score)
b, c = S.res[best_nm], S.cur
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('현행(해소 20일 연속) 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- 가장 근접 {best_nm}: Calmar SPY {b['SPY']['full0']['calmar']:.3f} / QQQ {b['QQQ']['full0']['calmar']:.3f} (현행 {c['SPY']['full0']['calmar']:.3f} / {c['QQQ']['full0']['calmar']:.3f}), 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])}.",
       '- 축 모양: ' + ' · '.join(f"{a['title']} {a['shape']}" for a in S.axes) + '.',
       f"- HY 단독 허위 경보(QQQ): 현행 {EVJ[('R0 현행', 'QQQ')]['fa_n']}건 · 놓친 상승 {EVJ[('R0 현행', 'QQQ')]['fa_cost']*100:+.1f}%p → {best_nm} {EVJ[(best_nm, 'QQQ')]['fa_n']}건 · {EVJ[(best_nm, 'QQQ')]['fa_cost']*100:+.1f}%p. R3 {EVJ[('R3 지수 신고가 즉시 해제', 'QQQ')]['fa_n']}건 · {EVJ[('R3 지수 신고가 즉시 해제', 'QQQ')]['fa_cost']*100:+.1f}%p.",
       '- 유형별: ' + ' · '.join(f"{k} 최선 {S.J[max([n for n in S.order if S.rules[n]['meta']['kind'] == k], key=S.score)]['verdict']}" for k in ('R1', 'R2', 'R3')) + '.']
S.write('STAGE24_4_HY_RELEASE.md', 'stage24_4_result.json', L, CON)
