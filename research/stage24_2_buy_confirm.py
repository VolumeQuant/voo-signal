# -*- coding: utf-8 -*-
"""24-2. 매수 확인 재설계 (매도 15일 고정 · HY 20일 해제 유지) -> STAGE24_2_BUY_CONFIRM.md
B0 현행 위 15일 연속 / B1 최근 M일 중 위 N일 / B2 종가 ≥ MA200×(1+X%) / B3 15일 OR B2 / B4 위 AND 최근 N일 수익률 ≥ +X% / B5 15일 OR B4 최선"""
from s24_lib import *

DEC = ['매도 확인(아래 15일 연속) · HY leg(5/20) 고정. 매수 확인만 교체. 상태기계: 방어 진입 뒤 각 룰의 조건이 처음 참이 되는 신호일에 복귀.',
       'B1 의 "최근 M일" 창은 **방어 진입일부터** 세기 시작(진입 전 날은 안 셈, 21단계 T5 와 같은 처리). B4 의 N일 수익률 = 지수 종가 기준 c[t]/c[t−N]−1, "위" = 그날 종가 > MA200.',
       '축: B1 M {18,20,25,30}(N=15) → N {10,12,15}(M 최선) → 최선 조합 인접(M·N ±1칸). B2 · B3 X {2,3,5,8}. B4 N {5,10,20}(X=5) → X {3,5,8}(N 최선) → 인접 4점. B5 = 15일 OR B4 최선. 최선 = SPY·QQQ Calmar 평균(비용 0). 격자 끝이면 격자 간격만큼 확장.',
       '복귀 시점 저점 대비 상승률 = 복귀 신호일 지수 종가 ÷ 그 방어 구간(어느 leg 든) 지수 최저 종가 − 1. 사건 = 2003-01~12 · 2009-01~12 · 2020-04~12 · 2023-01~06 창의 첫 복귀. 휩소 = 2000-03-01~2002-12-31 안에 시작한 방어 진입 건수.',
       '③ 이웃 = 같은 유형에서 파라미터 하나만 인접 격자값으로 바꾼 룰(계산된 것만).']
S = Stage('24-2', '매수 확인 재설계 — 비연속 · 깊이 · 속도 · 혼합', DEC)
GR = {'M': [18, 20, 25, 30], 'N': [10, 12, 15], 'X2': [2, 3, 5, 8], 'N4': [5, 10, 20], 'X4': [3, 5, 8]}


def ma_buy(kind, M=0, N=0, X=0.0, Nr=0):
    def fn(close, aux):
        ma = rolling_mean(close, 200)
        st, sb, sa = False, 0, 0
        win = deque()
        out = []
        for i, (c, m) in enumerate(zip(close, ma)):
            if m is None:
                out.append(False); continue
            below = c < m
            sb, sa = (sb + 1, 0) if below else (0, sa + 1)
            if not st:
                if sb >= 15:
                    st = True; win.clear()
            else:
                above = not below
                if kind == 'B0':
                    ok = sa >= 15
                elif kind == 'B1':
                    win.append(above)
                    if len(win) > M:
                        win.popleft()
                    ok = sum(win) >= N
                elif kind == 'B2':
                    ok = c >= m * (1 + X / 100.0)
                elif kind == 'B3':
                    ok = sa >= 15 or c >= m * (1 + X / 100.0)
                elif kind == 'B4':
                    ok = above and i >= Nr and (c / close[i - Nr] - 1) >= X / 100.0
                elif kind == 'B5':
                    ok = sa >= 15 or (above and i >= Nr and (c / close[i - Nr] - 1) >= X / 100.0)
                if ok:
                    st = False
            out.append(st)
        return out
    return fn


def namer(m):
    k = m['kind']
    if k == 'B0':
        return 'B0 현행'
    if k == 'B1':
        return f"B1 M={m['M']} N={m['N']}"
    if k in ('B2', 'B3'):
        return f"{k} X={m['X2']:g}"
    if k == 'B4':
        return f"B4 N={m['N4']} X={m['X4']:g}"
    return f"B5 15일 OR B4 N={m['N4']} X={m['X4']:g}"


def rule(**m):
    k = m['kind']
    fn = ma_buy(k, M=m.get('M', 0), N=m.get('N', 0), X=m.get('X2', m.get('X4', 0.0)), Nr=m.get('N4', 0))
    return make_rule(namer(m), ma=fn, **m)


S.add(rule(kind='B0'))
# B1
names, vals, best = S.axis('B1 M축 (N=15)', lambda v: rule(kind='B1', M=v, N=15), GR['M'], step=5, ext=False)
# 확장: 최선이 18(아래 끝)이면 M=13 < N=15 라 "복귀 불가" 퇴화 → 확장 불가로 기록(위 끝이면 35)
cal = [S.score(n) for n in names]
if cal.index(max(cal)) == len(cal) - 1:
    names.append(S.add(rule(kind='B1', M=35, N=15))); vals.append(35); S.axes[-1].update(names=names, vals=vals, cal=[S.score(n) for n in names], note='위 확장 35')
    S.axes[-1]['shape'] = shape(S.axes[-1]['cal'])
else:
    S.axes[-1]['note'] = '아래 확장 불가(M=13 < N=15 → 복귀 불가 퇴화)' if cal.index(max(cal)) == 0 else ''
GR['M'] = vals
Mb = S.rules[best]['meta']['M']
names, vals, best = S.axis(f'B1 N축 (M={Mb})', lambda v: rule(kind='B1', M=Mb, N=v), GR['N'], step=2, ext=False)
cal = [S.score(n) for n in names]
if cal.index(max(cal)) == 0:
    names.insert(0, S.add(rule(kind='B1', M=Mb, N=8))); vals.insert(0, 8); S.axes[-1]['note'] = '아래 확장 8'
elif cal.index(max(cal)) == len(cal) - 1 and 17 <= Mb:
    names.append(S.add(rule(kind='B1', M=Mb, N=17))); vals.append(17); S.axes[-1]['note'] = '위 확장 17'
S.axes[-1].update(names=names, vals=vals, cal=[S.score(n) for n in names]); S.axes[-1]['shape'] = shape(S.axes[-1]['cal'])
GR['N'] = vals
Nb = S.rules[best]['meta']['N']
for nm in neighbors_of({'kind': 'B1', 'M': Mb, 'N': Nb}, {'M': GR['M'], 'N': GR['N']}, namer):
    m = dict(kind='B1'); m['M'] = int(nm.split('M=')[1].split()[0]); m['N'] = int(nm.split('N=')[1])
    S.add(rule(**m))
# B2 · B3
names, vals, _ = S.axis('B2 X축', lambda v: rule(kind='B2', X2=v), GR['X2'], step=1)
GR['X2'] = sorted(set(GR['X2']) | set(vals))
names, vals, _ = S.axis('B3 X축 (15일 OR 깊이)', lambda v: rule(kind='B3', X2=v), GR['X2'], step=1)
GR['X2'] = sorted(set(GR['X2']) | set(vals))
# B4
names, vals, best = S.axis('B4 N축 (X=5)', lambda v: rule(kind='B4', N4=v, X4=5), GR['N4'], step=5)
GR['N4'] = vals
N4b = S.rules[best]['meta']['N4']
names, vals, best = S.axis(f'B4 X축 (N={N4b})', lambda v: rule(kind='B4', N4=N4b, X4=v), GR['X4'], step=2)
GR['X4'] = vals
X4b = S.rules[best]['meta']['X4']
for nm in neighbors_of({'kind': 'B4', 'N4': N4b, 'X4': X4b}, {'N4': GR['N4'], 'X4': GR['X4']}, namer):
    m = dict(kind='B4'); m['N4'] = int(nm.split('N=')[1].split()[0]); m['X4'] = float(nm.split('X=')[1])
    S.add(rule(**m))
# B5
S.add(rule(kind='B5', N4=N4b, X4=X4b))
print(f"룰 {len(S.order)}개 평가 {elapsed()}")


def neigh(nm):
    m = S.rules[nm]['meta']
    k = m['kind']
    if k in ('B0', 'B5'):
        return None
    grids = {'B1': {'M': GR['M'], 'N': GR['N']}, 'B2': {'X2': GR['X2']}, 'B3': {'X2': GR['X2']}, 'B4': {'N4': GR['N4'], 'X4': GR['X4']}}[k]
    return neighbors_of(m, grids, namer)


S.judge_all(neigh)

# ---------------------------------------------------------------- 사건 · 휩소
EVW = [('2003', D(2003, 1, 1), D(2003, 12, 31)), ('2009', D(2009, 1, 1), D(2009, 12, 31)), ('2020', D(2020, 4, 1), D(2020, 12, 31)), ('2023', D(2023, 1, 1), D(2023, 6, 30))]
L = S.table() + S.axes_table()
L += ['## 복귀 시점 저점 대비 상승률 · 2000~02 휩소', '', '복귀 사건 전체 중앙값(상승률) · 사건별 (복귀 신호일 · 저점 대비 %) · 휩소 건수(2000-03~2002-12 방어 진입).', '']
EVJ = {}
for s in SYMS:
    r = R[s]
    L += [f"### {s}", '', '| 룰 | 복귀 수 | 상승률 중앙 | ' + ' | '.join(n for n, _, _ in EVW) + ' | 휩소 00~02 | 방어 진입 수 |', '|---|---|---|' + '---|' * len(EVW) + '---|---|']
    for nm in S.order:
        res = S.res[nm][s]
        ev = reentries(r.ds, res['exp'], r.close)
        cells = []
        for en, d0, d1 in EVW:
            hit = [e for e in ev if d0 <= e[0] <= d1]
            cells.append(f"{hit[0][0]} · {hit[0][1]*100:+.0f}%" if hit else '—')
        whip = sell_events(r.ds, res['exp'], D(2000, 3, 1), D(2002, 12, 31))
        EVJ[(nm, s)] = {'n': len(ev), 'med': q([e[1] for e in ev], .5) if ev else None, 'whip': whip}
        medtxt = f"{q([e[1] for e in ev], .5)*100:+.1f}%" if ev else '—'
        L.append(f"| {nm} | {len(ev)} | {medtxt} | " + ' | '.join(cells) + f" | {whip} | {res['n_def']} |")
    L.append('')
L += S.judge_table()
S.extra_json = {'events': {f"{nm}|{s}": v for (nm, s), v in EVJ.items()}}

best_nm = max([n for n in S.order if n != 'B0 현행' and all(math.isfinite(S.res[n][s]['full0']['calmar']) for s in SYMS)], key=S.score)
b = S.res[best_nm]; c = S.cur
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('현행(위 15일 연속) 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- 가장 근접 {best_nm}: Calmar SPY {b['SPY']['full0']['calmar']:.3f} / QQQ {b['QQQ']['full0']['calmar']:.3f} (현행 {c['SPY']['full0']['calmar']:.3f} / {c['QQQ']['full0']['calmar']:.3f}), MDD {pc(b['SPY']['full0']['mdd'])} / {pc(b['QQQ']['full0']['mdd'])}, 판정 {S.J[best_nm]['verdict']} {' '.join(S.J[best_nm]['fails'])}.",
       '- 축 모양: ' + ' · '.join(f"{a['title']} {a['shape']}" for a in S.axes) + '.',
       f"- 복귀 저점 대비 상승률 중앙(QQQ): 현행 {EVJ[('B0 현행', 'QQQ')]['med']*100:+.1f}% → {best_nm} {(EVJ[(best_nm, 'QQQ')]['med'] or 0)*100:+.1f}%. 휩소 00~02(QQQ) 현행 {EVJ[('B0 현행', 'QQQ')]['whip']} → {EVJ[(best_nm, 'QQQ')]['whip']}.",
       '- 유형별: ' + ' · '.join(f"{k} 최선 {S.J[max([n for n in S.order if S.rules[n]['meta']['kind'] == k], key=S.score)]['verdict']}" for k in ('B1', 'B2', 'B3', 'B4', 'B5')) + '.']
S.write('STAGE24_2_BUY_CONFIRM.md', 'stage24_2_result.json', L, CON)
