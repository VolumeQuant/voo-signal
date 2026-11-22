# -*- coding: utf-8 -*-
"""39단계. 룰 × 배수 적립 표 — "기한 있는 목표(2033년 말 10.6억)에 무엇이 닿나" -> STAGE39_RULE_X_LEVERAGE_DCA.md · STAGE39_result.json
자산 4줄: ① QQQ 1배 무지성 ② QQQ 1배 + 룰 ③ 합성 2배 무지성 ④ 합성 2배 + 룰. 합성 = 37단계 식(배당 포함 총수익 · 차입 DTB3+0.6%p · 보수 0.95%).
룰 = ^NDX + HY 현행(d=1 · 다음 거래일 종가 · 왕복 0.1%), 방어 중 달러 발행어음(DTB3 − 0.4%p, 0 아래 0).
적립 = 시작월 일시금 2,000만 + 월말 320만(해마다 +7만) + 2월 말 인센(3,250만 → 7년차 4,200만 고르게). 7년 롤링(매월 시작). 룰 변경 없음 · 측정만.
사용: py -3.11 -B s39_rule_x_lev_dca.py [--sample]"""
import math
from s34_lib import *
from s34_lib import bisect_left
from s25_lib import month_ends, contrib_map, win_ends, dca_roll, stats4, MONTHLY, FEB

GOAL = 10.6e8
LUMP0, MON0, MON_STEP, INC0, INC7 = 2000e4, 320e4, 7e4, 3250e4, 4200e4
NM = 84
FEE = {1: 0.002, 2: 0.0095}
GROSS = 0.002
LINES = ['①', '②', '③', '④']
NAME = {'①': 'QQQ 1배 무지성', '②': 'QQQ 1배 + 룰', '③': '합성 2배 무지성', '④': '합성 2배 + 룰'}
eok = lambda v: f"{v/1e8:.2f}"

r_ = R['QQQ']
DS, ADJ = r_.ds, r_.adj
N = len(DS)
dd_, dv_ = fred_series('DTB3')
RATE = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)
CASH_D = [max(0.0, x - 0.4) / 100 / 252 for x in RATE]
EXP = cal('QQQ').exp(CUR7)


def synth(adj, rate, L):
    out = [1.0]
    for k in range(1, len(adj)):
        x = L * (adj[k] / adj[k - 1] - 1 + GROSS / 252) - (L - 1) * (rate[k] + 0.6) / 100 / 252 - FEE[L] / 252
        out.append(out[-1] * max(0.0, 1 + x))
    return out


C1, C2 = synth(ADJ, RATE, 1), synth(ADJ, RATE, 2)
CV = {'①': C1, '②': simulate(DS, C1, EXP, COST, CASH_D)[0], '③': C2, '④': simulate(DS, C2, EXP, COST, CASH_D)[0]}
print('곡선 완료', elapsed())


# ================================================================ 시험: 옛 적립(월 300만 + 2월 3,300만 · 매 거래일 시작)으로 35 · 37단계 재현
def wst(x):
    s = sorted(x)
    n = len(s)
    return (s[0], s[round((n - 1) * 0.1)], s[round((n - 1) * 0.5)])


TEST = []
me = month_ends(DS)
cm = contrib_map(DS, me)
ws = [w for w in win_ends(DS, 7) if bisect_right(me, w[1]) > bisect_right(me, w[0])]
for ln, exp_ in (('①', (0.716, 1.177, 1.785)), ('③', (0.354, 1.077, 2.686))):
    x = dca_roll(DS, CV[ln], ws, me, cm)
    st = stats4(x)
    TEST.append({'what': f"{ln} vs 37단계 NDX 7년 {'1' if ln == '①' else '2'}배 (최악 · 하위 10% · 중앙)", 'n': len(x), 'got': st[:3], 'exp': exp_})
I02 = bisect_left(DS, D(2002, 7, 30))
ds2 = DS[I02:]
cv2 = simulate(ds2, ADJ[I02:], EXP[I02:], COST, CASH_D[I02:])[0]
me2 = month_ends(ds2)
cm2 = contrib_map(ds2, me2)
ws2 = [w for w in win_ends(ds2, 7) if bisect_right(me2, w[1]) > bisect_right(me2, w[0])]
x2 = dca_roll(ds2, cv2, ws2, me2, cm2)
TEST.append({'what': '② vs 35단계 룰(현금 = 달러 발행어음) 2002-07~ 7년 (최악 · 하위 10% · 중앙)', 'n': len(x2), 'got': wst(x2), 'exp': (1.204, 1.347, 1.623)})
cv2b = simulate(ds2, C1[I02:], EXP[I02:], COST, CASH_D[I02:])[0]
TEST.append({'what': '② 곡선(합성 1배 C1 위) = 35단계 곡선(QQQ 수정종가 위) 최대 상대 오차', 'n': len(cv2), 'got': (max(abs(a / b - 1) for a, b in zip(cv2b, cv2)),), 'exp': (0.0,)})
for t in TEST:
    t['ok'] = all(abs(g - e) <= (5e-4 if e else 1e-9) for g, e in zip(t['got'], t['exp']))
print('시험', [(t['what'][:2], t['ok'], [round(g, 4) for g in t['got']]) for t in TEST])

# ================================================================ 39단계 적립 일정 (역사 · 매월 시작)
MON = []                                           # [(y, m, 첫 거래일 색인, 마지막 거래일 색인)]
for i, d in enumerate(DS):
    if not MON or (MON[-1][0], MON[-1][1]) != (d.year, d.month):
        MON.append([d.year, d.month, i, i])
    else:
        MON[-1][3] = i
last = DS[-1]                                      # 자료 끝 다음 평일이 같은 달이면 그달은 미완 → 뺌
nxt_bd = last + dt.timedelta(days=1)
while nxt_bd.weekday() >= 5:
    nxt_bd += dt.timedelta(days=1)
if MON and (MON[-1][0], MON[-1][1]) == (last.year, last.month) and nxt_bd.month == last.month:
    MON = MON[:-1]


def schedule(first_lump_idx, month_end_idx, month_of):
    """-> [(색인, 금액)] : 일시금 + 84개월 월말 적립(해마다 +7만) + 2월 인센(i 번째 2월 = 3,250 + i × 950/6 만)."""
    out = [(first_lump_idx, LUMP0)]
    nfeb = 0
    for k in range(NM):
        a = MON0 + MON_STEP * (k // 12)
        if month_of[k] == 2:
            a += INC0 + (INC7 - INC0) * nfeb / 6
            nfeb += 1
        out.append((month_end_idx[k], a))
    return out


WINS = []
for s in range(len(MON) - NM + 1):
    ms = MON[s:s + NM]
    sch = schedule(ms[0][2], [m[3] for m in ms], [m[1] for m in ms])
    WINS.append({'start': f"{ms[0][0]}-{ms[0][1]:02d}", 'i0': ms[0][2], 'e': ms[-1][3], 'last24': MON[s + NM - 24][2], 'sch': sch, 'prin': sum(a for _, a in sch)})
if SAMPLE:
    WINS = WINS[::20]
PRIN = WINS[0]['prin']
print('창', len(WINS), WINS[0]['start'], '~', WINS[-1]['start'], f"원금 {PRIN/1e8:.4f}억", elapsed())


def run_window(cv, w):
    """한 창 일별 계좌. -> 끝 잔고, 흐름 반영 MDD, 마지막 24개월 MDD, −50% 아래 날수"""
    add = {}
    for i, a in w['sch']:
        add[i] = add.get(i, 0.0) + a
    U = 0.0
    peak = pp = prin = 0.0
    mdd = mdd24 = 0.0
    d50 = 0
    for t in range(w['i0'], w['e'] + 1):
        if t in add:
            U += add[t] / cv[t] if cv[t] > 0 else 0.0
            prin += add[t]
        V = U * cv[t]
        ref = peak + (prin - pp)
        if V >= ref:
            peak, pp = V, prin
            dd = 0.0
        else:
            dd = V / ref - 1
        mdd = min(mdd, dd)
        if t >= w['last24']:
            mdd24 = min(mdd24, dd)
        if dd < -0.5:
            d50 += 1
    return U * cv[w['e']], mdd, mdd24, d50


HIST = {}
for ln in LINES:
    rows = [run_window(CV[ln], w) for w in WINS]
    end = [r[0] for r in rows]
    k = min(range(len(end)), key=lambda i: end[i])
    hit30 = [r[0] for r in rows if r[2] < -0.30]
    HIST[ln] = {'n': len(end), 'worst': min(end), 'worst_start': WINS[k]['start'], 'p10': q(end, .1), 'p25': q(end, .25), 'p50': q(end, .5), 'p75': q(end, .75),
                'goal': sum(1 for v in end if v >= GOAL) / len(end), 'below': sum(1 for v, w in zip(end, WINS) if v < w['prin']) / len(end),
                'dd30_24': len(hit30) / len(end), 'dd30_24_med': q(hit30, .5) if hit30 else None,
                'mdd_med': q([r[1] for r in rows], .5), 'mdd_p10': q([r[1] for r in rows], .1), 'd50_med': q([r[3] for r in rows], .5), 'd50_p90': q([r[3] for r in rows], .9),
                'd50_any': sum(1 for r in rows if r[3] > 0) / len(rows), 'd50_max': max(r[3] for r in rows),
                'goal_starts': [w['start'] for v, w in zip(end, WINS) if v >= GOAL]}
    HIST[ln]['ends'] = end
print('역사 완료', elapsed())

# ================================================================ 부트스트랩 (22단계 C · QQQ 블록 · 같은 날 DTB3)
NB = 5 if SAMPLE else N_BOOT
BME_ = month_ends(BDATES[:K1 + 1])
mlist = [m for m in BME_ if m > K0][:NM]
BSCH = schedule(K0, mlist, [BDATES[m].month for m in mlist])
BEND = mlist[-1]
END7 = next(k for k in range(K0, K1) if BDATES[k] >= add_years(BDATES[K0], 7))
OLD = {m: MONTHLY + (FEB if BDATES[m].month == 2 else 0.0) for m in BME_ if K0 < m <= END7}
rr = [RATE[k] for k in range(1, N)]
BOOT = {ln: [] for ln in LINES}
BOLD = {ln: [] for ln in ('①', '③')}
for js in blocks()['QQQ'][:NB]:
    adj, close, hy, spx, dgs = build_path('QQQ', js)
    rt = [RATE[0]]
    for j in js:
        rt.extend(rr[j:j + BLOCK])
    c1, c2 = synth(adj, rt, 1), synth(adj, rt, 2)
    m_ = ma_states_arr(close, 200, CUR7['S'], CUR7['B'])
    h_ = hy_states_arr(hy, CUR7['win'], CUR7['margin'], CUR7['ne'], CUR7['nx'], CUR7['lag'])
    h_ = [False] * HYLAG + h_[:-HYLAG]
    ex = [0.0 if (a or b) else 1.0 for a, b in zip(m_, h_)]
    cd = [max(0.0, x - 0.4) / 100 / 252 for x in rt]
    bd = BDATES[:len(adj)]
    cvs = {'①': c1, '②': simulate(bd, c1, ex, COST, cd)[0], '③': c2, '④': simulate(bd, c2, ex, COST, cd)[0]}
    for ln, cv in cvs.items():
        BOOT[ln].append(sum(a * cv[BEND] / cv[i] for i, a in BSCH if cv[i] > 0))
    for ln in ('①', '③'):
        cv = cvs[ln]
        BOLD[ln].append(sum(a * cv[END7] / cv[m] for m, a in OLD.items()) / sum(OLD.values()) if cv[END7] > 0 else 0.0)
BPRIN = sum(a for _, a in BSCH)
BST = {ln: {'p10': q(v, .1), 'p50': q(v, .5), 'goal': sum(1 for x in v if x >= GOAL) / len(v), 'below': sum(1 for x in v if x < BPRIN) / len(v)} for ln, v in BOOT.items()}
for ln, exp_ in (('①', (0.835, 1.561)), ('③', (0.484, 1.827))):
    got = (q(BOLD[ln], .1), q(BOLD[ln], .5))
    TEST.append({'what': f"{ln} 부트스트랩 vs 37단계 NDX 7년 {'1' if ln == '①' else '2'}배 (하위 10% · 중앙)", 'n': len(BOLD[ln]), 'got': got, 'exp': exp_,
                 'ok': SAMPLE or all(abs(g - e) <= 5e-4 for g, e in zip(got, exp_))})
print('부트스트랩 완료', elapsed())

# ================================================================ 1-5 ④ 매도 5건 장부
EPI = [(a + 1, (b + 1) if b + 1 < N else None) for a, b in episodes(EXP)]
LED = []
for Y in (2000, 2008, 2020, 2022, 2025):
    def ov(e):
        a, b = e
        b = b if b is not None else N - 1
        return sum(1 for t in range(a, b) if DS[t].year == Y)
    e = max(EPI, key=ov)
    a, b = e
    k = EPI.index(e)
    h0 = EPI[k - 1][1] if k > 0 and EPI[k - 1][1] is not None else 0
    row = {'Y': Y, 'sell': DS[a], 'buy': DS[b] if b is not None else None, 'hold_from': DS[h0], 'days': (b if b is not None else N - 1) - a}
    for tag, cv in (('1', C1), ('2', C2)):
        pk = max(range(h0, a + 1), key=lambda t: cv[t])
        row[f'pk{tag}'] = DS[pk]
        row[f'dd{tag}'] = cv[a] / cv[pk] - 1
        lo = min(cv[a:(b if b is not None else N - 1) + 1])
        row[f'avoid{tag}'] = lo / cv[a] - 1
        row[f'rebuy{tag}'] = (cv[b] / cv[a] - 1) if b is not None else None
    r4 = CV['④']
    pk4 = max(r4[:a + 1])
    row['acct4'] = r4[a] / pk4 - 1
    rb = row['rebuy1']
    row['judge'] = '진행 중' if rb is None else ('잘 팔음' if rb <= -0.03 else ('헛팔음' if rb >= 0.03 else '본전'))
    LED.append(row)

# ================================================================ 2. 판정 (사전 등록)
best = lambda key, hi=True: (max if hi else min)(LINES, key=lambda ln: HIST[ln][key])
J = {'Q1': best('goal'), 'Q1b': max(LINES, key=lambda ln: BST[ln]['goal']), 'Q2': best('below', False), 'Q2b': min(LINES, key=lambda ln: BST[ln]['below']), 'Q3': best('p10')}
J['Q4'] = {'goal': HIST['④']['goal'] - HIST['②']['goal'], 'below': HIST['④']['below'] - HIST['②']['below'], 'p10': HIST['④']['p10'] - HIST['②']['p10'],
           'goal_b': BST['④']['goal'] - BST['②']['goal'], 'below_b': BST['④']['below'] - BST['②']['below'], 'p10_b': BST['④']['p10'] - BST['②']['p10'],
           'lose': sum(1 for a, b in zip(HIST['④']['ends'], HIST['②']['ends']) if a < b) / len(WINS), 'lose_b': sum(1 for a, b in zip(BOOT['④'], BOOT['②']) if a < b) / NB}
pp = lambda v: f"{v*100:.1f}%"
LINE = (f"10.6억 도달은 {J['Q1']}({NAME[J['Q1']]})가 {pp(HIST[J['Q1']]['goal'])}로 최고, 원금 손실은 {J['Q2']}({NAME[J['Q2']]})가 {pp(HIST[J['Q2']]['below'])}로 최저. "
        f"④는 ②보다 도달 {J['Q4']['goal']*100:+.1f}%p · 원금 손실 {J['Q4']['below']*100:+.1f}%p · 하위 10% {J['Q4']['p10']/1e8:+.2f}억.")

# ================================================================ 보고서
L_ = ['# 39단계. 룰 × 배수 적립 표 — "기한 있는 목표(2033년 말 10.6억)에 무엇이 닿나"', '',
      f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 자료 끝 {DS[-1]} · **룰 변경 없음 · 측정만 · 채택 판정 아님**" + (' · **표본 실행**' if SAMPLE else ''), '',
      '## 결론', '', '(표를 보고 작성)', '',
      '## 2. 판정 (사전 등록)', '',
      f"**결론 한 줄(지시문 형식): {LINE}**", '',
      '| 질문 | 1등 (역사) | 부트스트랩 | 숫자 (① / ② / ③ / ④) |', '|---|---|---|---|',
      f"| Q1 10.6억 도달 비율 | **{J['Q1']}** | {J['Q1b']} | 역사 " + ' / '.join(pp(HIST[l]['goal']) for l in LINES) + ' · 부트 ' + ' / '.join(pp(BST[l]['goal']) for l in LINES) + ' |',
      f"| Q2 원금 아래로 끝난 비율 | **{J['Q2']}** | {J['Q2b']} | 역사 " + ' / '.join(pp(HIST[l]['below']) for l in LINES) + ' · 부트 ' + ' / '.join(pp(BST[l]['below']) for l in LINES) + ' |',
      f"| Q3 하위 10% 끝 잔고(억) | **{J['Q3']}** | {max(LINES, key=lambda l: BST[l]['p10'])} | 역사 " + ' / '.join(eok(HIST[l]['p10']) for l in LINES) + ' · 부트 ' + ' / '.join(eok(BST[l]['p10']) for l in LINES) + ' |',
      f"| Q4 ④ − ② | — | — | 역사: 도달 {J['Q4']['goal']*100:+.1f}%p · 원금 손실 {J['Q4']['below']*100:+.1f}%p · 하위 10% {J['Q4']['p10']/1e8:+.2f}억 / 부트: 도달 {J['Q4']['goal_b']*100:+.1f}%p · 원금 손실 {J['Q4']['below_b']*100:+.1f}%p · 하위 10% {J['Q4']['p10_b']/1e8:+.2f}억 / ④ 끝 잔고가 ②보다 낮은 창 · 경로 {pp(J['Q4']['lose'])} · {pp(J['Q4']['lose_b'])} |", '',
      '## 정의 (지시문 0-1 ~ 0-3)', '',
      '- 0-1 ① QQQ 1배 무지성 ② QQQ 1배 + 룰 ③ 합성 2배 무지성 ④ 합성 2배 + 룰. 합성 2배 = 37단계 식(지수 총수익 ≈ QQQ 수정종가 + 0.2%/252 · 차입 DTB3+0.6%p · 보수 0.95%). 룰 = ^NDX + HY 현행(d=1 · 다음 거래일 종가 · 왕복 0.1%), 방어 중 달러 발행어음(DTB3 − 0.4%p, 0 아래 0).',
      f"- 0-2 적립 = 시작월 일시금 2,000만 + 월말 320만(해마다 +7만) + 2월 말 인센(3,250만 → 7년차 4,200만 고르게). 7년 원금 **{PRIN/1e8:.3f}억**(모든 창 같음). 방어 중 넣은 돈은 발행어음 → 복귀 체결일에 같이 매수.",
      f"- 0-3 구간 1999-04~ · 7년 롤링(매월 시작) **{len(WINS)}창**({WINS[0]['start']} ~ {WINS[-1]['start']} 시작) · 부트스트랩 22단계 C {NB}경로(QQQ 블록 · 예열 1년 뒤 첫 7년).", '',
      '## 제가 정한 것', '',
      '1. **창의 날짜**: 시작월 첫 거래일 종가에 일시금, 그달부터 84개월 월말 종가에 적립, **끝 = 84번째 달 마지막 거래일**(예: 2026-12 시작 → 2033-11 말). 해마다 +7만은 창 안의 해(1~12개월째 320만 · 13~24개월째 327만 …). 인센은 창 안 i 번째 2월(i = 0~6)에 3,250 + i × 950/6 만(3,250 · 3,408 · 3,567 · 3,725 · 3,883 · 4,042 · 4,200만). 자료 끝 달(미완)은 끝 달로 안 씀.',
      '2. **"계좌가 고점 대비"(1-3 · 1-4)** = 돈 흐름 반영 낙폭(26-A 단계 flow_mdd 와 같은 정의): 평가액 ÷ (직전 최고 평가액 + 그 뒤 넣은 원금) − 1. 적립이 낙폭을 가리지 않게 함. 1-3 "마지막 24개월 안" = 73번째 달 첫 거래일 ~ 끝날 사이 그 낙폭이 −30% 보다 깊었던 날이 있으면 해당(고점은 창 전체에서).',
      '3. **1-4 "고점 −50% 아래 날수"** = 위 낙폭 < −50% 인 거래일 수(창마다) — 중앙 · 상위 10%(많은 쪽) · 그런 날이 하루라도 있는 창 비율.',
      '4. **1-5 장부**: 해마다 방어 기간이 그해와 가장 많이 겹치는 매도 1건(2000 → 2000-04 매도 · 2008 → 2007-10 매도 등). "매도 전 고점" = 직전 매수 체결일 ~ 매도 체결일 사이 그 자산의 최고 종가. 헛팔음 비용 = 재매수가 ÷ 매도가 − 1(+ 면 비싸게 되삼) — 판정 라벨은 32단계 기준(1배 ±3%). ④ 계좌 낙폭 = ④ 곡선의 그때까지 최고 대비.',
      '5. **시험**: 지시문대로 ②는 35단계 룰 적립, ①③은 37단계와 같은지만 — 이번 적립(일시금 + 늘어나는 금액 · 매월 시작)은 숫자가 달라 직접 비교가 안 되므로 **같은 엔진에 옛 적립(월 300만 + 2월 3,300만 · 매 거래일 시작)을 넣어** 그 단계 표와 대조.', '',
      '## 시험', '', '| 대조 | 창/경로 | 이번 | 그 단계 | 일치 |', '|---|---|---|---|---|']
for t in TEST:
    L_.append(f"| {t['what']} | {t['n']} | " + ' · '.join(f"{g:.4g}" if abs(g) < 1e-3 and g else f"{g:.3f}" for g in t['got']) + ' | ' + ' · '.join(f"{e:.3f}" for e in t['exp']) + f" | {'O' if t['ok'] else 'X'} |")
L_ += ['', '## 1-1 · 1-2. 7년 끝 잔고 (억) · 목표 도달 · 원금 아래', '',
       f"| 줄 | 최악(시작월) | 하위 10% | 하위 25% | 중앙 | 상위 25% | ≥ 10.6억 역사 | ≥ 10.6억 부트 | 원금({PRIN/1e8:.2f}억) 아래 역사 | 원금 아래 부트 | 부트 하위 10% / 중앙 |", '|---|---|---|---|---|---|---|---|---|---|---|']
for ln in LINES:
    h, b = HIST[ln], BST[ln]
    L_.append(f"| {ln} {NAME[ln]} | **{eok(h['worst'])}** ({h['worst_start']}) | {eok(h['p10'])} | {eok(h['p25'])} | **{eok(h['p50'])}** | {eok(h['p75'])} | **{pp(h['goal'])}** | {pp(b['goal'])} | {pp(h['below'])} | {pp(b['below'])} | {eok(b['p10'])} / {eok(b['p50'])} |")
L_ += ['', '목표 도달 창의 시작월 범위:', '']
for ln in LINES:
    g = HIST[ln]['goal_starts']
    L_.append(f"- {ln}: {len(g)}창" + (f" · {g[0]} ~ {g[-1]}" if g else ''))
L_ += ['', '## 1-3 · 1-4. "돈 꺼내는 해" 위험 · 견뎌야 하는 것 (돈 흐름 반영 낙폭)', '',
       '| 줄 | 마지막 24개월 안 −30% 넘게 빠진 창 | 그 창들 끝 잔고 중앙(억) | 창 안 최대 낙폭 중앙 | 하위 10%(깊은 쪽) | −50% 아래 날수 중앙 · 상위 10% · 최대 | −50% 아래 날이 있는 창 |', '|---|---|---|---|---|---|---|']
for ln in LINES:
    h = HIST[ln]
    L_.append(f"| {ln} {NAME[ln]} | **{pp(h['dd30_24'])}** | {eok(h['dd30_24_med']) if h['dd30_24_med'] is not None else '—'} | {pc(h['mdd_med'])} | **{pc(h['mdd_p10'])}** | {h['d50_med']:.0f} · {h['d50_p90']:.0f} · {h['d50_max']} | {pp(h['d50_any'])} |")
L_ += ['', '## 1-5. ④ 합성 2배 + 룰 — 매도 5건 장부 (32단계 형식)', '',
       '| 해 | 매도 체결 → 재매수 체결 | 매도 전 고점 대비 1배 → 2배 (고점일) | ④ 계좌 낙폭(그때까지 최고 대비) | 방어 중 최저(피한 하락) 1배 / 2배 | 재매수가 ÷ 매도가 − 1 (헛팔음 비용) 1배 / 2배 | 판정(1배 기준) |', '|---|---|---|---|---|---|---|']
fpx = lambda v: '—' if v is None else f"{v*100:+.1f}%"
for r in LED:
    L_.append(f"| {r['Y']} | {r['sell']} → {r['buy'] or '진행 중'} ({r['days']}거래일) | **{pc(r['dd1'])} → {pc(r['dd2'])}** ({r['pk1']} · {r['pk2']}) | {pc(r['acct4'])} | {pc(r['avoid1'])} / {pc(r['avoid2'])} | "
              f"{fpx(r['rebuy1'])} / {fpx(r['rebuy2'])} | {r['judge']} |")
L_ += ['', f"실행 {elapsed()}", '']
OUT = BASE / ('STAGE39_sample.md' if SAMPLE else 'STAGE39_RULE_X_LEVERAGE_DCA.md')
if OUT.exists():                                   # 손으로 쓴 결론 절은 다시 돌려도 남김
    old = OUT.read_text(encoding='utf-8').split('\n')
    if '## 결론' in old and '## 2. 판정 (사전 등록)' in old:
        keep = old[old.index('## 결론') + 1:old.index('## 2. 판정 (사전 등록)')]
        a = L_.index('## 결론')
        L_ = L_[:a + 1] + keep + L_[L_.index('## 2. 판정 (사전 등록)'):]
write_md(OUT, L_)
if not SAMPLE:
    json.dump({'principal': PRIN, 'n_windows': len(WINS), 'judge': J, 'line': LINE, 'test': TEST,
               'hist': {ln: {k: v for k, v in h.items() if k != 'ends'} for ln, h in HIST.items()},
               'hist_ends': {ln: [(w['start'], v) for w, v in zip(WINS, HIST[ln]['ends'])] for ln in LINES},
               'boot': BST, 'ledger': LED},
              open(BASE / 'STAGE39_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(LINE)
print(f"총 {elapsed()}")
