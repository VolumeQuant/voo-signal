# -*- coding: utf-8 -*-
"""24-6. 교차 지수 조건 (QQQ 단일 보유 전제) -> STAGE24_6_CROSS_INDEX.md
C1 ^NDX 또는 ^GSPC 매도 조건 → 매도 / C2 둘 다 → 매도 / C3 현행(^NDX 만). 매수 ^NDX 현행."""
from s24_lib import *

DEC = ['QQQ 만 대상(SPY 는 해당 없음) → 기준 ①②④⑤⑥ 을 QQQ 만으로 판정(제가 정한 것, 명세의 "SPY·QQQ 둘 다" 적용 불가). HY leg 불변.',
       '매도 조건 = 각 지수의 현행 MA 상태(MA200 아래 15일 연속 진입 / 위 15일 연속 해제). C1 = ^NDX 상태 OR ^GSPC 상태가 참이 되는 날 방어 진입 · C2 = 둘 다 참인 날 진입 · C3 = ^NDX 만(현행).',
       '복귀(매수) = ^NDX 현행: 방어 진입 뒤 ^NDX 가 MA200 위 15일 연속이고 **진입 후 15일 이상 지난 날**(^GSPC 때문에 ^NDX 가 이미 위인 상태로 진입했을 때 다음 날 바로 재매수되는 퇴화를 막는 보수적 처리). C3 는 이 처리로도 현행과 같음(검증).',
       'QLD 환산 = QQQ 노출을 QQQ 일간 수익률 ×2 경로에 적용(비용 · 금리 없음) 참고열.']
S = Stage('24-6', '교차 지수 조건 — ^NDX 와 ^GSPC 매도 조건 결합(QQQ 단일 보유)', DEC)
QS = ['QQQ']


def ma_cross(kind):
    def fn(close, aux):
        st_n = ma_states_arr(close, 200, 15, 15)
        spx = aux['spx']
        st_s = ma_states_arr(spx, 200, 15, 15) if spx and all(x is not None for x in spx) else ma_states_arr([x if x is not None else close[i] for i, x in enumerate(spx)], 200, 15, 15)
        ma = rolling_mean(close, 200)
        st, sa, entry = False, 0, -1
        out = []
        for i, (c, m) in enumerate(zip(close, ma)):
            sa = 0 if (m is None or c < m) else sa + 1
            if not st:
                trig = (st_n[i] or st_s[i]) if kind == 'C1' else ((st_n[i] and st_s[i]) if kind == 'C2' else st_n[i])
                if trig and m is not None:
                    st, entry = True, i
            else:
                if sa >= 15 and i - entry >= 15:
                    st = False
            out.append(st)
        return out
    return fn


NAMES = {'C1': 'C1 ^NDX 또는 ^GSPC', 'C2': 'C2 둘 다', 'C3': 'C3 현행(^NDX 만)'}
for k in ('C3', 'C1', 'C2'):
    S.add(make_rule(NAMES[k], ma=ma_cross(k), kind=k))
# 검증: C3 = 현행
same = sum(1 for a, b in zip(S.res[NAMES['C3']]['QQQ']['exp'], S.cur['QQQ']['exp']) if a != b)
S.notes.append(f"검증: C3 노출이 현행과 다른 날 {same}일")
print(S.notes[-1])
# 판정 (QQQ 만)
for nm in S.order:
    S.J[nm] = judge(S.res[nm], None, None, syms=QS)
S.p3txt = {nm: '—' for nm in S.order}
todo = [nm for nm in S.order if need_boot(S.J[nm])]
for nm in todo:
    S.boot[nm] = boot_eval(S.rules[nm], syms=QS)
    S.J[nm] = judge(S.res[nm], None, S.boot[nm], syms=QS)
    print(f"  ⑥ {nm}: QQQ {S.boot[nm]['QQQ']['lose']*100:.0f}%")
S.cands = [nm for nm in S.order if S.J[nm]['verdict'] == '후보']
S.borders = [nm for nm in S.order if S.J[nm]['verdict'] == '경계']

# QLD 환산
r = R['QQQ']
adj2 = [1.0]
for i in range(1, len(r.ds)):
    adj2.append(adj2[-1] * (1 + 2 * (r.adj[i] / r.adj[i - 1] - 1)))
L = S.table() + ['## QLD 환산(QQQ ×2 일간) 참고', '', '| 룰 | CAGR / MDD / Calmar | 2011~ Calmar | 매매(방어) |', '|---|---|---|---|']
QLD = {}
for nm in S.order:
    exp = S.res[nm]['QQQ']['exp']
    eq, tr = simulate(r.ds, adj2, exp)
    m = metrics(r.ds, eq)
    ml = metrics(r.ds[r.i11:], [v / eq[r.i11] for v in eq[r.i11:]])
    QLD[nm] = {'full': strip(m), 'late': strip(ml)}
    L.append(f"| {nm} | {pc2(m['cagr'])} / {pc(m['mdd'])} / {m['calmar']:.2f} | {ml['calmar']:.2f} | {len(tr)} ({n_round_trips(tr)}) |")
L += ['', '## 판정 (QQQ 만)', '', '| 룰 | ① | ② 1.1/1.2/1.3 | ④ | ⑤ | ⑥ QQQ (20/30/40) | 판정 | 떨어진 항목 |', '|---|---|---|---|---|---|---|---|']
for nm in S.order:
    j = S.J[nm]
    p6 = '미측정' if j['p6'] is None else (pc(j['boot']['QQQ']) + ' (' + '/'.join(OX(j['p6'][p]) for p in PS) + ')')
    L.append(f"| {nm} | {OX(j['p1'])} | {'/'.join(OX(j['p2'][k]) for k in KS)} | {OX(j['p4'])} | {OX(j['p5'])} | {p6} | {j['verdict']} | {' '.join(j.get('fails', []))} |")
L += ['', S.notes[-1], '']
S.extra_json = {'qld': QLD, 'c3_diff_days': same}
c1, c2, c = S.res[NAMES['C1']]['QQQ'], S.res[NAMES['C2']]['QQQ'], S.cur['QQQ']
CON = [f"**후보 {len(S.cands)}개 · 경계 {len(S.borders)}개.** " + ('현행(^NDX 만) 유지.' if not S.cands else '후보: ' + ', '.join(S.cands)),
       f"- C1(둘 중 하나) Calmar {c1['full0']['calmar']:.3f} · MDD {pc(c1['full0']['mdd'])} · 매매 {c1['n_tr']} / C2(둘 다) {c2['full0']['calmar']:.3f} · {pc(c2['full0']['mdd'])} · {c2['n_tr']} / 현행 {c['full0']['calmar']:.3f} · {pc(c['full0']['mdd'])} · {c['n_tr']}. 판정 C1 {S.J[NAMES['C1']]['verdict']} {' '.join(S.J[NAMES['C1']]['fails'])} · C2 {S.J[NAMES['C2']]['verdict']} {' '.join(S.J[NAMES['C2']]['fails'])}.",
       f"- QLD 환산 Calmar 현행 {QLD[NAMES['C3']]['full']['calmar']:.2f} · C1 {QLD[NAMES['C1']]['full']['calmar']:.2f} · C2 {QLD[NAMES['C2']]['full']['calmar']:.2f}.",
       '- 룰 변경 없음.']
S.write('STAGE24_6_CROSS_INDEX.md', 'stage24_6_result.json', L, CON)
