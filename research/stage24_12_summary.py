# -*- coding: utf-8 -*-
"""24-12. 종합 — 12항목 판정표 + 후보 목록 -> STAGE24_12_SUMMARY.md · stage24_12_result.json · RESULTS 삽입용 s24_results_block.md"""
import datetime as dt
import json
from pathlib import Path

BASE_ = Path(__file__).resolve().parent
J = lambda n: json.load(open(BASE_ / n, encoding='utf-8')) if (BASE_ / n).exists() else None
pc = lambda v: f"{v*100:.1f}%"
rows, cands, borders, near = [], [], [], []
cur = None


def rule_line(st, nm, r):
    c = st['current']
    return f"{nm}: Calmar SPY {r['SPY_full0']['calmar']:.3f} / QQQ {r['QQQ_full0']['calmar']:.3f} (현행 {c['SPY_full0']['calmar']:.3f} / {c['QQQ_full0']['calmar']:.3f}) · MDD {pc(r['SPY_full0']['mdd'])} / {pc(r['QQQ_full0']['mdd'])}"


def best_of(st, skip=()):
    c = st['current']
    base = (c['SPY_full0']['calmar'] + c['QQQ_full0']['calmar']) / 2
    bl = [(nm, (r['SPY_full0']['calmar'] + r['QQQ_full0']['calmar']) / 2 - base) for nm, r in st['rules'].items() if nm not in skip and all(abs(r[f'{s}_full0']['calmar']) < 1e6 for s in ('SPY', 'QQQ'))]
    return max(bl, key=lambda x: x[1]) if bl else (None, 0)


# 24-1
s = J('stage24_1_result.json')
if s:
    e, ca = s['extra']['etf'], s['extra']['cash']
    k = [k_ for k_ in ca if k_.endswith('DTB3 실제')]
    txt = f"a. ETF 신호 Calmar SPY {e['SPY']['m0']['calmar']:.3f} · QQQ {e['QQQ']['m0']['calmar']:.3f} (지수 신호 {s['current']['SPY_full0']['calmar']:.3f} · {s['current']['QQQ_full0']['calmar']:.3f}, 노출 다른 날 {e['SPY']['ndiff']} · {e['QQQ']['ndiff']}일) → 지수 유지"
    if k:
        txt += f" · b. DTB3 이자 반영 룰 CAGR SPY {ca['SPY|DTB3 실제']['full0']['cagr']*100:.2f}% · QQQ {ca['QQQ|DTB3 실제']['full0']['cagr']*100:.2f}% (0 가정 {s['current']['SPY_full0']['cagr']*100:.2f} · {s['current']['QQQ_full0']['cagr']*100:.2f}%)"
    rows.append(('24-1 기초 검증(신호 기준 · 현금 이자)', '룰 변경 없음(검증)', txt, '—'))
# 24-2~24-8 공통
for code, fn, title, skip in (('24-2', 'stage24_2_result.json', '매수 확인 재설계', ('B0 현행',)), ('24-3', 'stage24_3_result.json', 'HY 마진 안전 구간', ('(i) 마진 1.0',)), ('24-4', 'stage24_4_result.json', 'HY 해제 조건', ('R0 현행',)),
                              ('24-5', 'stage24_5_result.json', 'HY 단독 매도 분할', ('HY 매도 100% (현행)',)), ('24-6', 'stage24_6_result.json', '교차 지수 조건(QQQ)', ('C3 현행(^NDX 만)',)), ('24-7', 'stage24_7_result.json', '이동평균 종류', ()), ('24-8', 'stage24_8_result.json', '금리 leg', ())):
    st = J(fn)
    if not st:
        rows.append((f"{code} {title}", '미실행/실패', '—', '—')); continue
    cur = st['current']
    nm, d = best_of(st, skip)
    jr = st['rules'][nm]['judge'] if nm else None
    v = f"후보 {len(st['cands'])} · 경계 {len(st['borders'])}" + (' → 기각(현행 유지)' if not st['cands'] and not st['borders'] else '')
    extra = ''
    if code == '24-3' and 'perturb' in st['extra']:
        p = st['extra']['perturb']
        extra = ' · 교란 MDD>30%(QQQ) ' + ' / '.join(f"{k.split()[-1]}:{p[k]['QQQ']['30']*100:.0f}%" for k in p if k.startswith('(i)'))
    if code == '24-6':
        qn = [k for k in st['rules'] if k.startswith('C1')][0]
        extra = f" · C1 Calmar {st['rules'][qn]['QQQ_full0']['calmar']:.3f} · C2 {[st['rules'][k]['QQQ_full0']['calmar'] for k in st['rules'] if k.startswith('C2')][0]:.3f} vs 현행 {cur['QQQ_full0']['calmar']:.3f}"
    rows.append((f"{code} {title}", v, (rule_line(st, nm, st['rules'][nm]) + f" · 판정 {jr['verdict']} {' '.join(jr.get('fails', []))}" if nm else '—') + extra, ', '.join(st['cands']) or '—'))
    cands += [f"{code} {c}" for c in st['cands']]
    borders += [f"{code} {c}" for c in st['borders']]
    if nm:
        near.append((d, f"{code} {nm}", jr['verdict'] + ' ' + ' '.join(jr.get('fails', [])), st, nm))
# 24-9
st = J('stage24_9_result.json')
if st:
    jj = st['extra']['judge']
    rr = st['extra']['ratios']
    v = '후보 ' + str(len(st['cands'])) + (' → 기각(일괄 유지)' if not st['cands'] else '')
    txt = '적립 7년 최악/중앙 ' + ' · '.join(f"{s} 일괄 {rr[f'{s}|1'][0]:.3f}/{rr[f'{s}|1'][1]:.3f} → 3·6·12개월 " + ' / '.join(f"{rr[f'{s}|{k}'][0]:.3f}" for k in (3, 6, 12)) for s in ('SPY', 'QQQ'))
    txt += f" · ④b 무작위 아래 비율 SPY {pc(st['extra']['b4']['SPY']['below'])} · QQQ {pc(st['extra']['b4']['QQQ']['below'])}"
    rows.append(('24-9 적립금 투입 방식', v, txt, ', '.join(st['cands']) or '—'))
    cands += [f"24-9 {c}" for c in st['cands']]
else:
    rows.append(('24-9 적립금 투입 방식', '미실행/실패', '—', '—'))
# 24-10
st = J('stage24_10_result.json')
if st:
    p = st['2006-06-21~']
    k0, k3 = '기본(20단계 모형)', '전부 반영'
    txt = f"기준 구조 7년 세후 최악/중앙 기본 {p[k0]['최악'][0]/1e8:.2f}/{p[k0]['중앙값'][0]/1e8:.2f}억 → 전부 반영 {p[k3]['최악'][0]/1e8:.2f}/{p[k3]['중앙값'][0]/1e8:.2f}억 · ISA 먼저 − 전액 해외 중앙 {p[k0+'|O']['diff_med']/1e8:+.2f} → {p[k3+'|O']['diff_med']/1e8:+.2f}억 · 손실 연도 중앙 {p['loss_years']['med']} 최대 {p['loss_years']['max']}"
    rows.append(('24-10 세금 모형 보완', '결정 변경 없음' if p[k3 + '|O']['diff_med'] > 0 else '결정 재검토', txt, '—'))
else:
    rows.append(('24-10 세금 모형 보완', '미실행/실패', '—', '—'))
# 24-11
st = J('stage24_11_result.json')
if st:
    rows.append(('24-11 S1 추적 장치', '설치(실험 아님)', f"tracker_s1.csv {st['n_events']}건 · 현재 {st['n_over']}/{st['n_done']} · update_tracker.py", '—'))
else:
    rows.append(('24-11 S1 추적 장치', '미실행/실패', '—', '—'))

near.sort(key=lambda x: -x[0])
L = ['# 24-12. 종합 — 12항목 판정표 · 후보 목록', '', f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 공통 기준 ①~⑥(판정 k=1.2 · p=30%, 민감도 1.1/1.3 · 20/40%) · 순서 의존 항목(24-9)은 23b 식 ④a/④b/④c · 룰 변경 없음", '',
     '| 항목 | 판정 | 핵심 숫자 | 후보 파라미터 |', '|---|---|---|---|']
for a, b, c, d in rows:
    L.append(f"| {a} | {b} | {c} | {d} |")
L += ['', f"**후보 {len(cands)}개** · 경계 {len(borders)}개" + (': ' + ', '.join(cands + borders) if (cands or borders) else ' → **현행 유지 확정**(MA200 · 15/15 · HY 126/1.0/5/20 · 지수 신호 · HY 단독 100% 매도 · 복귀 시 일괄 투입).'), '']
if near:
    d, nm, vt, st, rn = near[0]
    r = st['rules'][rn]
    L += ['## 가장 근접했던 항목', '', f"**{nm}** — SPY·QQQ Calmar 평균이 현행보다 {d:+.3f} 높음({rule_line(st, rn, r)}). 떨어진 이유: {vt}.", '',
          '상위 5: ' + ' · '.join(f"{n}({dd:+.3f}, {v.strip()})" for dd, n, v, _, _ in near[:5]), '']
if cands or borders:
    L += ['## 후보 · 경계 추가 검증(23b 식 ④a 사건 제외 · ④c 워크포워드)', '', '후보/경계가 있어 해당 단계 스크립트를 다시 불러 ④a/④c 를 돌려야 함 — 아래 "추가 실행" 절 참조(없으면 아직 안 돌린 것).', '']
L += ['## 민감도에서 결론이 바뀐 항목(경계)', '', ('없음.' if not borders else '\n'.join(f"- {b}" for b in borders)), '']
(BASE_ / 'STAGE24_12_SUMMARY.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
json.dump({'rows': rows, 'cands': cands, 'borders': borders, 'near': [(d, n, v) for d, n, v, _, _ in near[:5]]}, open(BASE_ / 'stage24_12_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
# RESULTS 삽입 블록
B = ['## 24단계 종합 — 야간 일괄 검증 12항목: ' + (f"후보 {len(cands)}개" if cands else '후보 0 → 현행 유지 확정'), f"`STAGE24_12_SUMMARY.md` (각 항목 `STAGE24_n_*.md`). 공통 기준 ①~⑥ 사전 등록(k=1.2 · p=30%, 민감도 병기). 공용 코드 `s24_lib.py`(22단계 C 경로 seed 재현 · 현행 Calmar 캐시 `data/s24_boot_cur.json`).", '',
     '| 항목 | 판정 | 핵심 숫자 | 후보 |', '|---|---|---|---|']
for a, b, c, d in rows:
    B.append(f"| {a} | {b} | {c} | {d} |")
if near:
    B += ['', f"- 가장 근접: **{near[0][1]}** (Calmar 평균 {near[0][0]:+.3f}) — {near[0][2].strip()}."]
B.append('')
(BASE_ / 's24_results_block.md').write_text('\n'.join(B) + '\n', encoding='utf-8')
print(f"-> STAGE24_12_SUMMARY.md · 후보 {len(cands)} · 경계 {len(borders)} · 근접 {near[0][1] if near else '—'}")
