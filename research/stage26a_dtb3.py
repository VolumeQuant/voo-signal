# -*- coding: utf-8 -*-
"""26-A 참고 재계산 — 1999~ 구간만, 방어 중 현금에 FRED DTB3 실제 이자 적용 후 현행 vs A안 -> STAGE26A_DTB3.md / stage26a_dtb3_result.json
이자: 24-1 과 같은 방식(DTB3 연 % 전일 채움, 일 이자 = 연율/252, 현금에만). 사용: py -3.11 -B stage26a_dtb3.py"""
from s25_lib import *

dd, dv = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd, dv)), DS, 0.0)
CASH = [x / 100.0 / 252 for x in RATE]
ME = month_ends(DS)
CM = contrib_map(DS, ME)
W7, W20 = win_ends(DS, 7), win_ends(DS, 20)


def acc(plan_a, cash):
    M = C = A = prin = 0.0
    V, PR = [0.0], [0.0]
    for t in range(1, N_ALL):
        r = ADJ[t] / ADJ[t - 1]
        if POS_CUR[t - 1] == 1:
            M *= r
        A *= r
        C *= 1 + (cash[t] if cash else 0.0)
        if POS_CUR[t] != POS_CUR[t - 1]:
            if POS_CUR[t] == 0:
                C += M; M = 0.0
            else:
                M = C + A; C = A = 0.0
        a = CM.get(t, 0.0)
        if a:
            if POS_CUR[t] == 1:
                M += a
            elif plan_a:
                A += a
            else:
                C += a
            prin += a
        V.append(M + C + A); PR.append(prin)
    return V, PR


OUT = {}
for lab, cash in (('이자 0', None), ('DTB3', CASH)):
    eq, _ = simulate(DS, ADJ, EXP_CUR, 0.0, cash)
    c7, a7 = dca_roll(DS, eq, W7, ME, CM), dca_roll_A(DS, ADJ, eq, POS_CUR, W7, ME, CM)
    c20, a20 = dca_roll(DS, eq, W20, ME, CM), dca_roll_A(DS, ADJ, eq, POS_CUR, W20, ME, CM)
    Vc, PR = acc(False, cash)
    Va, _ = acc(True, cash)
    OUT[lab] = {'m': strip(metrics(DS, eq)), 'c7': stats4(c7), 'a7': stats4(a7), 'c20': stats4(c20), 'a20': stats4(a20), 'lose7': sum(1 for x, y in zip(a7, c7) if x < y) / len(c7),
                'mdd_c': flow_mdd(DS, Vc, PR, 0), 'mdd_a': flow_mdd(DS, Va, PR, 0), 'fin_c': Vc[-1], 'fin_a': Va[-1]}
# 2000-04~2003-04 방어 구간 이자
a, b = next((a, b) for a, b in EPIS if DS[a] == D(2000, 4, 4))
acc_int = 1.0
for t in range(a + 2, b + 2):
    acc_int *= 1 + CASH[t]
avg = sum(RATE[a + 1:b + 2]) / (b + 1 - a)
OUT['ep2000'] = {'cum': acc_int - 1, 'avg': avg, 'from': DS[a + 1], 'to': DS[b + 1]}
z, d = OUT['이자 0'], OUT['DTB3']
p1, p2, p3 = d['a7'][0] >= d['c7'][0], d['a7'][1] >= d['c7'][1], d['a7'][2] > d['c7'][2]
p5 = d['mdd_a'][0] >= d['mdd_c'][0] * 1.1
OUT['judge'] = {'p1': p1, 'p2': p2, 'p3': p3, 'p5': p5}
L = ['# 26-A 참고 재계산 — 방어 중 현금에 DTB3 실제 이자 (1999-04~ 구간만)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {DS[-1]} · 현행 룰 신호 고정 · QQQ · 비용 0 · **룰 변경 없음 · 판정용이 아닌 참고**(사전 등록 판정은 이자 0 기준 STAGE26A)", '',
     '## 제가 정한 것', '',
     '1. 이자 = FRED DTB3(3개월 T-bill 할인수익률, 연 %)를 거래일에 전일 채움, 일 이자 = 연율 ÷ 252, 현금에만(24-1 과 같은 방식 · 이자 세금 0).',
     '2. 현행: 방어 중 보유 현금 + 방어 중 쌓인 적립금 모두 이자. A안: 보유 현금만 이자(적립금은 그날 QQQ 매수라 현금이 없음).',
     '3. 부트스트랩 ④ 는 다시 돌리지 않음(지시 범위 = 1999~ 구간 비교). ①②③⑤ 만 다시 봄.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     f"## 2000-04~2003-04 방어 구간 이자", '', f"- {OUT['ep2000']['from']} ~ {OUT['ep2000']['to']}: DTB3 평균 {avg:.2f}% · 현금 누적 이자 **{(acc_int-1)*100:+.1f}%**", '',
     '## 적립 롤링 (1999-04~ · 평가액 ÷ 원금)', '', '| 이자 | 기간 | 현행 최악 / 10% / 중앙 / 최선 | A안 최악 / 10% / 중앙 / 최선 | A안 − 현행 (최악 / 10% / 중앙) | A안 < 현행 창 |', '|---|---|---|---|---|---|']
for lab in ('이자 0', 'DTB3'):
    o = OUT[lab]
    for N, ck, ak in ((7, 'c7', 'a7'), (20, 'c20', 'a20')):
        c, a_ = o[ck], o[ak]
        L.append(f"| {lab} | {N}년 | {c[0]:.3f} / {c[1]:.3f} / {c[2]:.3f} / {c[3]:.2f} | {a_[0]:.3f} / {a_[1]:.3f} / {a_[2]:.3f} / {a_[3]:.2f} | {a_[0]-c[0]:+.3f} / {a_[1]-c[1]:+.3f} / {a_[2]-c[2]:+.3f} | {(str(round(o['lose7']*100)) + '%') if N == 7 else '—'} |")
L += ['', '## 적립 경로 MDD · 룰 성적 (1999-04~)', '', '| 이자 | 룰 QQQ CAGR / MDD / Calmar | 현행 경로 MDD | A안 경로 MDD | 끝 평가액 현행 / A안 |', '|---|---|---|---|---|']
for lab in ('이자 0', 'DTB3'):
    o = OUT[lab]
    L.append(f"| {lab} | {pc2(o['m']['cagr'])} / {pc(o['m']['mdd'])} / {o['m']['calmar']:.2f} | {pc(o['mdd_c'][0])} ({o['mdd_c'][1]}) | {pc(o['mdd_a'][0])} ({o['mdd_a'][1]}) | {o['fin_c']/1e8:.2f}억 / {o['fin_a']/1e8:.2f}억 |")
L += ['', f"DTB3 적용 뒤 1999~ 구간: ① {OX(p1)} ② {OX(p2)} ③ {OX(p3)} ⑤ {OX(p5)}", '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE26A_DTB3.md', L)
json.dump(OUT, open(BASE / 'stage26a_dtb3_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('\n'.join(L[14:]))
