# -*- coding: utf-8 -*-
"""40단계 보고서: STAGE40_raw.json -> STAGE40_HOME_GOAL.md · STAGE40_result.json (계산은 s40_home_goal.py). 사용: py -3.11 -B s40_report.py [--sample]"""
import sys
import json
import math
import datetime as dt
from pathlib import Path

BASE = Path(__file__).resolve().parent
SAMPLE = '--sample' in sys.argv
RAW = json.load(open(BASE / ('STAGE40_raw_sample.json' if SAMPLE else 'STAGE40_raw.json'), encoding='utf-8'))
J39B = json.load(open(BASE / 'STAGE39B_result.json', encoding='utf-8'))
BOOT, HIST, NB = RAW['boot'], RAW['hist'], RAW['nb']
COSTH, LUMP0, MON0, MON_STEP, INC0, INC_STEP = 1.5e8, 2000e4, 320e4, 7e4, 3250e4, 160e4
MS_ = ['M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7']
MNAME = {'M1': '1배 + 룰', 'M2': '1.5배 + 룰', 'M3': '2배 + 룰', 'M4': '1배 무지성(참고)', 'M5': 'M2 + 내리막', 'M6': 'M3 + 내리막', 'M7': 'M2 + 즉시 내리막'}
SS = [1.0, 1.2, 1.4]
YE = [2033, 2034, 2035, 2036]


def q(v, p):
    s = sorted(v)
    k = (len(s) - 1) * p
    f, c = math.floor(k), math.ceil(k)
    return s[f] if f == c else s[f] + (s[c] - s[f]) * (k - f)


def need(Y, D=9e8, g=0.05, A=3e8):
    return D * (1 + g) ** (Y - 2026) + COSTH - A


def prin(s):
    tot = LUMP0
    for k in range(84):
        y = k // 12
        tot += (MON0 + MON_STEP * y) * s + ((INC0 + INC_STEP * y) * s if k % 12 == 1 else 0.0)
    return tot


eok = lambda v: f"{v/1e8:.2f}"
pp = lambda v: f"{v*100:.0f}%"
pc = lambda v: f"{v*100:.1f}%"
dp = lambda v: f"{v*100:+.0f}%p"
key = lambda M, s: f"{M}|{s}"
BUF = [b['buf'][0] for b in BOOT]
BUF43 = [b['buf'][1] for b in BOOT]


def v33(M, s, src=BOOT):
    return [b['main'][key(M, s)]['v'][0] for b in src] if src is BOOT else [h[key(M, s)][0] for h in src]


def succ(vals, nd, buf=None, f=1.0):
    if buf is None:
        return sum(1 for v in vals if v >= nd) / len(vals)
    return sum(1 for v, b in zip(vals, buf) if v + f * b >= nd) / len(vals)


def cum(M, s, Y, D=9e8, g=0.05, A=3e8):
    yrs = [y for y in YE if y <= Y]
    return sum(1 for b in BOOT if any(b['main'][key(M, s)]['v'][YE.index(y)] >= need(y, D, g, A) for y in yrs)) / len(BOOT)


def row(M, s, D=9e8, A=3e8, g=0.05):
    v = v33(M, s)
    md = [b['main'][key(M, s)]['mdd'] for b in BOOT]
    nd = need(2033, D, g, A)
    return {'succ': succ(v, nd), 'b1': succ(v, nd, BUF, 1.0), 'b2': succ(v, nd, BUF, 0.5), 'worst': min(v), 'p10': q(v, .1), 'p50': q(v, .5),
            'below': sum(1 for x in v if x < prin(s)) / len(v), 'mdd50': q(md, .5), 'mdd10': q(md, .1), 'tax50': q([b['main'][key(M, s)]['tax'] for b in BOOT], .5)}


# ================================================================ 시험: M1 · M3 + 39b 적립 = 39b 세후 L=1 · 2
TEST = []
for M, L in (('M1', '1.0'), ('M3', '2.0')):
    v = [b['test'][M] for b in BOOT]
    for k_, p_ in (('p10', .1), ('p50', .5)):
        exp_ = J39B['tax_boot'][L][k_]
        TEST.append({'what': f"{M} 세후 {k_} (39b 적립) = 39b L={L[0]}", 'got': q(v, p_), 'exp': exp_, 'ok': SAMPLE or abs(q(v, p_) - exp_) <= 1.0})

# ================================================================ A
A_ = {(M, s): row(M, s) for M in MS_ for s in SS}
for (M, s), r in A_.items():
    r['g3'] = succ(v33(M, s), need(2033, g=0.03))
    r['g7'] = succ(v33(M, s), need(2033, g=0.07))
    r['c'] = [cum(M, s, Y) for Y in (2034, 2035, 2036)]
    r['hist'] = succ(v33(M, s, HIST), need(2033)) if HIST else None
    r['hist_b1'] = succ(v33(M, s, HIST), need(2033), [h['buf'] for h in HIST], 1.0) if HIST else None

# ================================================================ B 손잡이
base = A_[('M1', 1.0)]
KN = [('적립 s 1.0 → 1.2', A_[('M1', 1.2)]), ('적립 s 1.0 → 1.4', A_[('M1', 1.4)]), ('배수 M1 → M2(1.5배)', A_[('M2', 1.0)]), ('배수 M1 → M3(2배)', A_[('M3', 1.0)]),
      ('내리막 M5(M2 + 내리막)', A_[('M5', 1.0)]), ('내리막 M7(M2 + 즉시)', A_[('M7', 1.0)]), ('내리막 M6(M3 + 내리막)', A_[('M6', 1.0)]),
      ('대출 A 3 → 4억(총 7억)', row('M1', 1.0, A=4e8)), ('대출 A 3 → 5억(총 8억)', row('M1', 1.0, A=5e8)),
      ('목표 D 9 → 8억', row('M1', 1.0, D=8e8)), ('목표 D 9 → 7억', row('M1', 1.0, D=7e8)), ('목표 D 9 → 6억', row('M1', 1.0, D=6e8)),
      ('버퍼 B0 → B2(절반 · 참고)', dict(base, succ=base['b2'])), ('버퍼 B0 → B1(전액 · 참고)', dict(base, succ=base['b1']))]
KN_SORT = sorted(KN, key=lambda x: -(x[1]['succ'] - base['succ']))

# ================================================================ C 조합
ORDER = {'M1': 0, 'M5': 1, 'M2': 2}
COMBO = []
for M in ('M1', 'M5', 'M2'):
    for s in SS:
        for A in (3e8, 4e8, 5e8):
            for D in (9e8, 8e8, 7e8, 6e8):
                r = row(M, s, D=D, A=A)
                COMBO.append({'M': M, 's': s, 'A': A, 'D': D, **r})
COMBO.sort(key=lambda c: (ORDER[c['M']], c['A'], c['s'], -c['D']))
TH = {th: [c for c in COMBO if c['succ'] >= th][:5] for th in (0.5, 0.7)}

# ================================================================ D 충격
SH = {}
for M in ('M1', 'M2', 'M3', 'M5', 'M6', 'M7'):
    v0 = v33(M, 1.0)
    v1 = [b['shock'][M] for b in BOOT]
    SH[M] = {'s0': succ(v0, need(2033)), 'p50_0': q(v0, .5), 'p10_0': q(v0, .1), 's1': succ(v1, need(2033)), 'p50_1': q(v1, .5), 'p10_1': q(v1, .1), 's1b': succ(v1, need(2033), BUF, 1.0)}
NOSHOCK = sum(1 for b in BOOT if b['shock_day'] is None)
rk0 = sorted(SH, key=lambda M: -SH[M]['s0'])
rk1 = sorted(SH, key=lambda M: -SH[M]['s1'])

# ================================================================ E 입성 뒤
EE = {}
for M in ('M1', 'M2', 'M5'):
    ok = [b['E'][M][1] for b in BOOT if b['E'][M][0]]
    no = [b['E'][M][1] for b in BOOT if not b['E'][M][0]]
    EE[M] = {'n_ok': len(ok), 'n_no': len(no), 'ok': (q(ok, .1), q(ok, .5), q(ok, .75)) if ok else None, 'no': (q(no, .1), q(no, .5), q(no, .75)) if no else None}

# ================================================================ 결론 한 줄
fam = {}
for k in KN_SORT:                                 # 손잡이 종류(적립 · 배수 · 내리막 · 대출 · 목표)마다 가장 큰 한 줄 — 버퍼는 계획 밖이라 뺌
    f = k[0].split()[0]
    if f != '버퍼' and f not in fam:
        fam[f] = k
km = sorted(fam.values(), key=lambda x: -x[1]['succ'])[:3]
TH9 = {th: [c for c in COMBO if c['D'] == 9e8 and c['succ'] >= th][:5] for th in (0.5, 0.7)}
c50 = TH[0.5][0] if TH[0.5] else None
c70 = TH[0.7][0] if TH[0.7] else None
cname = lambda c: f"{c['M']} · s={c['s']:g} · 대출 총 {(c['A']+3e8)/1e8:.0f}억 · D={c['D']/1e8:.0f}억 ({pp(c['succ'])})" if c else '범위 안에 없음'
LINE = [f"g=5% · 대출 6억 · 차이 9억 · 버퍼 미포함에서 2033년 말 성공: M1 {pp(A_[('M1', 1.0)]['succ'])} · M2 {pp(A_[('M2', 1.0)]['succ'])} · M5 {pp(A_[('M5', 1.0)]['succ'])} · M3 {pp(A_[('M3', 1.0)]['succ'])}.",
        '확률을 가장 많이 올리는 손잡이: ' + ' '.join(f"{'①②③'[i]}{k[0]}({dp(k[1]['succ'] - base['succ'])})" for i, k in enumerate(km)) + '.',
        f"성공 50%가 되는 가장 덜 위험한 조합: {cname(c50)}. 70%: {cname(c70)}. (목표 집 그대로 D=9 이면 50%: {cname(TH9[0.5][0] if TH9[0.5] else None)} · 70%: {cname(TH9[0.7][0] if TH9[0.7] else None)})",
        f"충격을 넣으면 순서가 {'안 바뀜' if rk0 == rk1 else '바뀜'}({' > '.join(rk0)} → {' > '.join(rk1)}).",
        f"버퍼(2033년 말 약 {eok(q(BUF, .5))}억)를 전액 보태면 M1 성공이 {pp(base['succ'])} → {pp(base['b1'])}."]

# ================================================================ 보고서
L = ['# 40단계. "2033년 말 한강 신축 매수 → 이후 10년 은퇴자금" 확률표', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · **룰 숫자 변경 없음 · 측정만 · 채택 아님** · 주 판정 = 부트스트랩 {NB}경로(22단계 C · 환율 고정) · 역사 {len(HIST)}창 참고" + (' · **표본 실행**' if SAMPLE else ''), '',
     '## 정의 (지시문 0-1 ~ 0-8)', '',
     f"- 적립 2027-01 시작, 평가 2033년 말(84개월) · 참고 2034 · 35 · 36년 말 누적. 시작월 일시금 2,000만 + 월말 (320만 + 7만 × 해) × s + 2월 말 인센 (3,250만 + 160만 × 해) × s. 7년 원금 s=1.0 / 1.2 / 1.4 = {eok(prin(1.0))} / {eok(prin(1.2))} / {eok(prin(1.4))}억.",
     f"- need(Y) = D × 1.05^(Y−2026) + 1.5억 − A. 기본 D=9억 · A=3억 → need(2033) = **{eok(need(2033))}억** (g=3% {eok(need(2033, g=0.03))} · 7% {eok(need(2033, g=0.07))}억). 성공 = 2033년 말 세후 계좌 ≥ need(2033).",
     '- M1 1배 + 룰 · M2 1.5배 + 룰(매 적립 50 : 50) · M3 2배 + 룰 · M4 1배 무지성(참고) · M5 M2 + 내리막(2032-01~ 새 적립 1배, 2배 몫은 그 뒤 첫 룰 매도 때 1배로) · M6 M3 + 내리막 · M7 M2 + 2032-01 첫 거래일 즉시 교체.',
     '- 세후 = 20단계 B 모형(39b 계산기): 달력 연도 ISA 2,000만 먼저(누적 2억) · 나머지 해외, 해외 매도 실현이익 − 250만 → 22% → 다음 해 5월 말 납부, 평가일 청산 과세(해외 미실현 22% · ISA 순이익 9.9%). 한쪽 매매 0.05% · 방어 중 달러 발행어음(DTB3 − 0.4%p).',
     '- 버퍼(계획 밖 · 성공 판정 미포함): 2029-02 ~ 2033-12 월 300만 원화 발행어음(CD91 − 0.2%p). B0 없음 · B1 전액 · B2 절반.', '',
     '## 제가 정한 것', '',
     '1. **부트스트랩 달력**: 22단계 C 경로의 예열 1년 뒤 첫 달(경로 달력 1월)을 2027-01 로 놓음 — 경로 달력은 1월에 시작해 월 · 해(ISA 한도 · 세금 · 2월 인센 · 5월 납부)가 그대로 맞음. 환율 고정. CD91 은 DTB3 와 같은 원본 날짜에서 뽑음(경로 금리 짝 유지).',
     '2. **역사 창(참고)**: 1999-04~ 매월 시작 84개월, 시작월을 2027-01 로 보고 2월 인센 · 해 증가 · 2032-01(61번째 달) 내리막은 창 안 순서로, ISA · 세금 연도는 실제 달력. 환율 고정 · 2033 말 성공만.',
     '3. **내리막 M5 · M6**: 2032-01 첫 거래일 이후 첫 룰 매도일에 2배 몫 매도 → 그 현금은 1배 몫 현금으로(복귀 때 QQQ). 2032-01 에 이미 방어 중이면 첫 복귀일에 2배 몫 현금을 1배로 삼. **M7**: 2032-01 첫 거래일 종가에 보유 중이면 2배 몫 매도(해외 몫 실현이익 과세) → 같은 날 1배 매수(양쪽 0.05%), 방어 중이면 현금만 옮김.',
     '4. **7년 중 최대 낙폭** = 돈 흐름 반영 낙폭(39 · 39b 와 같음, 세전 평가액 · 5월 세금 납부는 넣은 돈에서 빼서 낙폭으로 안 셈).',
     '5. **누적 성공(2034 · 35 · 36)** = 2033년 말에 못 미쳤으면 같은 방법 · 같은 적립 기울기로 계속, 해마다 말 세후 ≥ need(Y) 를 한 번이라도 넘은 경로 비율.',
     f"6. **충격(4)** = 2033-07 첫 거래일 이후 첫 보유일에 지수 · QQQ 를 그날부터 영구히 −20%(2배 약 −40%), 그날 룰 반응 없음 · 그 뒤 200일선 신호 다시 계산(HY 그대로). 그 전 6개월 내내 방어 중이라 충격이 없는 경로 {NOSHOCK}개는 값 그대로.",
     '7. **입성 뒤(5)** = 2033년 말 세후 금액에서 need(2033)를 빼고(성공) 또는 그대로(실패) **전액 다시 M1 으로 시작**(청산 뒤 재매수로 봄 — 실패 경로도 같은 처리, 세금 이연 효과 무시) · ISA 한도는 새로 셈. 이후 적립 = 0-2 흐름 − 추가 대출 3억 상환(4.5% · 30년 원리금균등 월 152만, 성공만). 2043년 말 세후.',
     '8. **버퍼 2043년 말** = 2034년부터 새로 넣지 않고 이자만(0-8 은 2033-12 까지로 정의).',
     '9. **조합(C) "덜 위험" 순서** = 배수(M1 < M5 < M2) → 대출 적음 → 적립 적음 → 그다음 목표가 큰 쪽 먼저(D 9 → 6).', '',
     '## 결론 (사전 등록 형식)', '']
L += [f"- **{x}**" for x in LINE]
L += ['', '## 시험 — M1 · M3 를 39b 적립으로 돌리면 39b 세후 L=1 · 2 와 같은가', '', '| 대조 | 이번 | 39b | 일치 |', '|---|---|---|---|']
for t in TEST:
    L.append(f"| {t['what']} | {eok(t['got'])} | {eok(t['exp'])} | {'O' if t['ok'] else 'X'} |")
L += ['', '## 출력 A — 확률표 (부트스트랩 · 세후 · 억)', '', f"성공 = 2033년 말 세후 ≥ need(2033) {eok(need(2033))}억(g=5%). 버퍼 열은 계획 숫자가 아니라 여유를 보는 참고.", '',
      '| 방법 | s | **성공 g=5%** (g=3 · 7%) | 버퍼 보태면 B1 · B2 | 누적 ~2034 · 35 · 36 | 최악 · 하위 10% · 중앙 | 원금 아래 | 최대 낙폭 중앙 · 하위 10% | 세금 중앙 | 역사 성공(참고) |', '|---|---|---|---|---|---|---|---|---|---|']
for M in MS_:
    for s in SS:
        r = A_[(M, s)]
        L.append(f"| {M} {MNAME[M]} | {s:g} | **{pp(r['succ'])}** ({pp(r['g3'])} · {pp(r['g7'])}) | {pp(r['b1'])} · {pp(r['b2'])} | " + ' · '.join(pp(x) for x in r['c']) +
                 f" | {eok(r['worst'])} · {eok(r['p10'])} · {eok(r['p50'])} | {pp(r['below'])} | {pc(r['mdd50'])} · {pc(r['mdd10'])} | {eok(r['tax50'])} | {pp(r['hist']) if r['hist'] is not None else '—'} |")
L += ['', '## 출력 B — 손잡이별 효과 (기준 M1 · s=1.0 · g=5% · D=9 · A=3 · B0 · 하나만 바꿈 · 성공 %p 큰 순)', '',
      f"기준: 성공 {pp(base['succ'])} · 하위 10% {eok(base['p10'])}억 · 최대 낙폭 중앙 {pc(base['mdd50'])}. 대출 · 목표가 · 버퍼는 계좌가 같아 하위 10% · 낙폭이 그대로.", '',
      '| 손잡이 | 성공 | 기준 대비 | 하위 10%(억) | 최대 낙폭 중앙 · 하위 10% |', '|---|---|---|---|---|']
for nm, r in KN_SORT:
    L.append(f"| {nm} | {pp(r['succ'])} | **{dp(r['succ'] - base['succ'])}** | {eok(r['p10'])} | {pc(r['mdd50'])} · {pc(r['mdd10'])} |")
L += ['', '내리막 비교(같은 배수 안):', '']
for a, b in (('M2', 'M5'), ('M2', 'M7'), ('M5', 'M7'), ('M3', 'M6')):
    ra, rb = A_[(a, 1.0)], A_[(b, 1.0)]
    L.append(f"- {a} → {b}: 성공 {pp(ra['succ'])} → {pp(rb['succ'])} ({dp(rb['succ'] - ra['succ'])}) · 하위 10% {eok(ra['p10'])} → {eok(rb['p10'])}억 · 최대 낙폭 중앙 {pc(ra['mdd50'])} → {pc(rb['mdd50'])}")
L += ['', '## 출력 C — 조합표 (g=5% · 버퍼 미포함 · 덜 위험한 순 상위 5)', '']
for th in (0.5, 0.7):
    L += [f"### 성공 {pp(th)} 이상", '', '| 조합 | 성공 | 버퍼 전액 보태면 | 하위 10%(억) | 최대 낙폭 중앙 |', '|---|---|---|---|---|']
    for c in TH[th]:
        L.append(f"| {c['M']} · s={c['s']:g} · A={c['A']/1e8:.0f}(총 {(c['A']+3e8)/1e8:.0f}억) · D={c['D']/1e8:.0f} | **{pp(c['succ'])}** | {pp(c['b1'])} | {eok(c['p10'])} | {pc(c['mdd50'])} |")
    if not TH[th]:
        L.append('| (범위 안에 없음) | | | | |')
    L.append('')
for th in (0.5, 0.7):
    L += [f"### 참고 — 목표 집 그대로(D=9) 에서 성공 {pp(th)} 이상 (덜 위험한 순 상위 5)", '', '| 조합 | 성공 | 버퍼 전액 보태면 | 하위 10%(억) | 최대 낙폭 중앙 |', '|---|---|---|---|---|']
    for c in TH9[th]:
        L.append(f"| {c['M']} · s={c['s']:g} · A={c['A']/1e8:.0f}(총 {(c['A']+3e8)/1e8:.0f}억) · D=9 | **{pp(c['succ'])}** | {pp(c['b1'])} | {eok(c['p10'])} | {pc(c['mdd50'])} |")
    if not TH9[th]:
        L.append('| (범위 안에 없음) | | | | |')
    L.append('')
L += ['전체 108개 조합 성공률(M · s 별, 열 = A 3/4/5억 × D 9/8/7/6억):', '', '| 방법 · s | ' + ' | '.join(f"A{a} D{d}" for a in (3, 4, 5) for d in (9, 8, 7, 6)) + ' |', '|---|' + '---|' * 12]
for M in ('M1', 'M5', 'M2'):
    for s in SS:
        cs = [c for c in COMBO if c['M'] == M and c['s'] == s]
        cs.sort(key=lambda c: (c['A'], -c['D']))
        L.append(f"| {M} · {s:g} | " + ' | '.join(pp(c['succ']) for c in cs) + ' |')
L += ['', f"## 출력 D — 막판 위험: 2033-07 이후 첫 보유일 하루 −20% (s=1.0 · g=5% · 충격 없는 경로 {NOSHOCK}개)", '',
      '| 방법 | 충격 없음 성공 · 중앙 · 하위 10% | 충격 성공 · 중앙 · 하위 10% | 충격 + 버퍼 B1 성공 |', '|---|---|---|---|']
for M, r in SH.items():
    L.append(f"| {M} {MNAME[M]} | {pp(r['s0'])} · {eok(r['p50_0'])} · {eok(r['p10_0'])} | **{pp(r['s1'])}** · {eok(r['p50_1'])} · {eok(r['p10_1'])} | {pp(r['s1b'])} |")
L += ['', f"순서: 충격 없음 {' > '.join(rk0)} / 충격 {' > '.join(rk1)}", '',
      '## 출력 E — 입성 뒤 10년 (2043년 말 세후 · 억 · 이후 전원 M1 · s=1.0 · g=5% · D=9 · A=3)', '',
      '| 2027~33 방법 | 성공 경로 수 · 2043 말 하위 10% / 중앙 / 상위 25% (집 있음 · 추가 대출 3억 상환 중) | 실패 경로 수 · 2043 말 하위 10% / 중앙 / 상위 25% (집 못 삼 · 계속 적립) |', '|---|---|---|']
for M, r in EE.items():
    f_ = lambda t: ' / '.join(eok(x) for x in t) if t else '—'
    L.append(f"| {M} {MNAME[M]} | {r['n_ok']} · {f_(r['ok'])} | {r['n_no']} · {f_(r['no'])} |")
L += ['', f"버퍼(B1 · 따로): 2033년 말 중앙 {eok(q(BUF, .5))}억(하위 10% {eok(q(BUF, .1))} · 상위 10% {eok(q(BUF, .9))}) → 2043년 말 중앙 {eok(q(BUF43, .5))}억(이자만). 원금 {59*300/1e4:.2f}억.", '',
      '## 6. 39b 에서 잘린 칸 (39b 결과 파일에서 그대로)', '']
b = J39B['boot']
tb = J39B['tax_boot']
L += [f"- L=1.5 7년 중 최대 낙폭 중앙 · 하위 10%: {pc(b['1.0|1.5']['mdd_med'])} · {pc(b['1.0|1.5']['mdd_p10'])}",
      f"- 세후 하위 10%(부트): L=1 {eok(tb['1.0']['p10'])} · L=1.5 {eok(tb['1.5']['p10'])} · L=2 {eok(tb['2.0']['p10'])}억",
      f"- 마지막 24개월에 −30% 넘게 빠진 경로: L=1.5 {pc(b['1.0|1.5']['dd30_24'])} · L=2 {pc(b['1.0|2.0']['dd30_24'])}", '']
OUT = BASE / ('STAGE40_sample.md' if SAMPLE else 'STAGE40_HOME_GOAL.md')
if OUT.exists():
    old = OUT.read_text(encoding='utf-8').split('\n')
    if '## 읽는 법' in old:
        L += old[old.index('## 읽는 법'):]
OUT.write_text('\n'.join(L) + ('\n' if L[-1] != '' else ''), encoding='utf-8')
if not SAMPLE:
    json.dump({'line': LINE, 'test': TEST, 'A': {f"{M}|{s}": r for (M, s), r in A_.items()}, 'knobs': [(n, r['succ'], r['p10'], r['mdd50']) for n, r in KN_SORT],
               'combo': COMBO, 'shock': SH, 'E': EE, 'buffer': {'p10': q(BUF, .1), 'p50': q(BUF, .5), 'p90': q(BUF, .9), 'p50_2043': q(BUF43, .5)}},
              open(BASE / 'STAGE40_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\n'.join(LINE))
print('시험', [(t['what'][:12], t['ok'], round(t['got'] / 1e8, 4), round(t['exp'] / 1e8, 4)) for t in TEST])
print('->', OUT)
