# -*- coding: utf-8 -*-
"""24-13. 재채점 (새 실험 없음 · 24-2~24-9 모듈을 그대로 불러 같은 숫자로 다시 판정) -> STAGE24_13_RESCORE.md
①' 도전자 이웃 평균(인접점 포함) Calmar > 현행 이웃 평균(SPY 0.47 / QQQ 0.50) · ③ 삭제 · ⑤' 적립 7년 하위 10% ≥ 현행 − 0.02 · ②④⑥ 유지.
24-3 전용: 단독 Calmar ≥ 현행 − 0.03 AND 교란 MDD>30% < 현행 → 안전 후보. 새 후보는 23b 식 ④a · ④c 추가.
24-1a 점검: 지수 / ETF 수정종가 / ETF 미수정 종가 신호 셋 비교."""
import importlib
from s24_lib import *

CUR_NB = {'SPY': 0.47, 'QQQ': 0.50}
T0_ = time.time()
cur = current()
print('모듈 불러오기(각 단계 재실행, 숫자 동일) …')
M = {code: importlib.import_module(mod) for code, mod in (('24-2', 'stage24_2_buy_confirm'), ('24-3', 'stage24_3_hy_margin'), ('24-4', 'stage24_4_hy_release'), ('24-5', 'stage24_5_hy_partial'),
                                                           ('24-6', 'stage24_6_cross_index'), ('24-7', 'stage24_7_ma_type'), ('24-8', 'stage24_8_rate_leg'))}
print(f"불러오기 완료 {elapsed()}")
TITLE = {'24-2': '매수 확인 재설계', '24-3': 'HY 마진 안전 구간', '24-4': 'HY 해제 조건', '24-5': 'HY 단독 매도 분할', '24-6': '교차 지수 조건(QQQ)', '24-7': '이동평균 종류', '24-8': '금리 leg'}
SKIP = {'24-2': ('B0 현행',), '24-3': ('(i) 마진 1.0',), '24-4': ('R0 현행',), '24-5': ('HY 매도 100% (현행)',), '24-6': ('C3 현행(^NDX 만)',), '24-7': (), '24-8': ()}


def neigh_fn(code):
    m = M[code]
    if code == '24-5':
        return lambda nm: neighbors_of(m.S.rules[nm]['meta'], {'f': m.GR}, m.namer)
    if code == '24-8':
        return lambda nm: neighbors_of(m.S.rules[nm]['meta'], m.GR, m.namer)
    if code == '24-6':
        return lambda nm: None
    return m.neigh


def family(code, nm):
    meta = M[code].S.rules[nm]['meta']
    return (code, meta.get('kind', ''), tuple(sorted(k for k in meta if k != 'kind')))


def judge2(res, p1, boot=None, syms=SYMS):
    j = {'p1': p1}
    j['p2'] = {k: all(res[s]['full0']['mdd'] >= cur[s]['full0']['mdd'] * k for s in syms) for k in KS}
    j['p4'] = all(res[s]['full1']['calmar'] > cur[s]['full1']['calmar'] for s in syms)
    j['p5'] = all(res[s]['dca7'][2] >= cur[s]['dca7'][2] - 0.02 for s in syms)
    j['p6'] = {p: all(boot[s]['lose'] <= p for s in syms) for p in PS} if boot else None
    j['boot'] = {s: boot[s]['lose'] for s in syms} if boot else None
    core = p1 and j['p4'] and j['p5']
    fails = [n for n, ok in (("①'", p1), ('④', j['p4']), ("⑤'", j['p5'])) if not ok]
    if not core:
        j['verdict'], j['fails'] = '기각', fails + ([] if j['p2'][1.2] else ['②'])
    elif not j['p2'][1.3]:
        j['verdict'], j['fails'] = '기각', ['②']
    elif boot is None:
        j['verdict'], j['fails'] = '⑥ 미측정', []
    else:
        grid = {(k, p): j['p2'][k] and j['p6'][p] for k in KS for p in PS}
        if all(grid.values()):
            j['verdict'], j['fails'] = '후보', []
        elif any(grid.values()):
            j['verdict'] = '경계'; j['fails'] = ([] if j['p2'][1.2] else ['② k=1.2']) + ([] if j['p6'][0.30] else ['⑥ p=30%'])
            j['boundary'] = '통과 조합: ' + ', '.join(f"k={k} p={int(p*100)}%" for (k, p), ok in grid.items() if ok)
        else:
            j['verdict'], j['fails'] = '기각', (['②'] if not j['p2'][1.2] else []) + (['⑥'] if not j['p6'][0.30] else [])
    return j


ROWS, CHANGES, NEWC, NEWB = [], [], [], []
OUT = {}
for code, m in M.items():
    S = m.S
    nf = neigh_fn(code)
    syms = ['QQQ'] if code == '24-6' else SYMS
    for nm in S.order:
        res = S.res[nm]
        nb = [x for x in (nf(nm) or []) if x in S.res]
        pts = [nm] + nb
        nb_avg = {s: sum(S.res[x][s]['full0']['calmar'] for x in pts) / len(pts) for s in SYMS}
        if code == '24-3':
            pt = m.PERT.get(nm)
            p1 = (pt is not None and all(res[s]['full0']['calmar'] >= cur[s]['full0']['calmar'] - 0.03 for s in syms) and all(pt[s][30] < m.CURP[s][30] for s in syms))
            p1txt = ('—(교란 미측정)' if pt is None else f"{OX(p1)} 교란>30% " + ' / '.join(pc(pt[s][30]) for s in syms) + f" vs 현행 " + ' / '.join(pc(m.CURP[s][30]) for s in syms))
        else:
            p1 = all(nb_avg[s] > CUR_NB[s] for s in syms)
            p1txt = f"{OX(p1)} 이웃평균 " + ' / '.join(f"{nb_avg[s]:.3f}" for s in syms) + f" ({len(pts)}점)"
        j = judge2(res, p1, None, syms)
        if j['p1'] and j['p4'] and j['p5'] and j['p2'][1.3]:
            boot = S.boot.get(nm) or boot_eval(S.rules[nm], syms=syms)
            S.boot[nm] = boot
            j = judge2(res, p1, boot, syms)
            print(f"  ⑥ {code} {nm}: " + ' · '.join(f"{s} {boot[s]['lose']*100:.0f}%" for s in syms) + f" → {j['verdict']}")
        old = S.J[nm]['verdict'] if nm in S.J else '—'
        if old != j['verdict']:
            CHANGES.append((code, nm, old, j['verdict'] + (' ' + ' '.join(j['fails']) if j['fails'] else '')))
        if j['verdict'] == '후보':
            NEWC.append((code, nm))
        elif j['verdict'] == '경계':
            NEWB.append((code, nm))
        ROWS.append((code, nm, res, nb_avg, p1txt, j, old))
        OUT[f"{code}|{nm}"] = {'nb_avg': nb_avg, 'judge': {k: v for k, v in j.items()}, 'old': old, 'single': {s: res[s]['full0']['calmar'] for s in SYMS}, 'dca7_p10': {s: res[s]['dca7'][2] for s in SYMS}}
print(f"재채점 완료 {elapsed()} · 후보 {len(NEWC)} · 경계 {len(NEWB)} · 바뀜 {len(CHANGES)}")

# ---------------------------------------------------------------- 24-9 재채점 (json)
j9 = json.load(open(BASE / 'stage24_9_result.json', encoding='utf-8'))
rr = j9['extra']['ratios']
J9 = {}
for k in (3, 6, 12):
    p5 = all(rr[f'{s}|{k}'][2] >= rr[f'{s}|1'][2] - 0.02 for s in SYMS)
    pm = all(rr[f'{s}|{k}'][1] >= rr[f'{s}|1'][1] for s in SYMS)
    pa = all(j9['extra']['a4'][f'{s}|{k}']['ok'] for s in SYMS)
    pb = all(j9['extra']['b4'][s]['ok'] for s in SYMS)
    pcc = all(j9['extra']['c4'][s]['ok'] for s in SYMS)
    fails = [n for n, ok in (("⑤'", p5), ('중앙', pm), ('④a', pa), ('④b', pb), ('④c', pcc)) if not ok]
    J9[k] = {'verdict': '후보' if not fails else '기각', 'fails': fails, 'p10': {s: rr[f'{s}|{k}'][2] for s in SYMS}}

# ---------------------------------------------------------------- 새 후보 → 23b 식 ④a · ④c
EXTRA = {}
for code, nm in NEWC + NEWB:
    S = M[code].S
    syms = ['QQQ'] if code == '24-6' else SYMS
    fam = [x for x in S.order if family(code, x) == family(code, nm)]
    e = {}
    for s in syms:
        rows, n_ep = event_exclusion(s, S.res[nm][s]['exp'], cur[s]['exp'])
        wf = wf_oos(s, {x: S.res[x][s]['eq0'] for x in fam}, cur[s]['eq0'])
        e[s] = {'a4': rows, 'n_ep': n_ep, 'c4': wf}
    EXTRA[(code, nm)] = e
    print(f"  ④a/④c {code} {nm}: " + ' · '.join(f"{s} ④a {sum(1 for r in e[s]['a4'] if r['ok'])}/4 ④c {e[s]['c4']['oos_sel']['calmar']:.2f} vs {e[s]['c4']['oos_cur']['calmar']:.2f}" for s in syms))

# ---------------------------------------------------------------- 24-1a 점검: 지수 / ETF 수정 / ETF 미수정
A1 = {}
for s in SYMS:
    r = R[s]
    pos = {d: i for i, d in enumerate(A_[s].dates)}
    close_un = [A_[s].close[pos[d]] for d in r.ds]
    hy_def = ffill_lookup(dict(zip(hd, default_hy(hv, None))), r.ds, False)
    for lab, src in (('ETF 수정종가', r.adj), ('ETF 미수정 종가', close_un)):
        ma_def = ma_states_arr(src, 200, 15, 15)
        exp = default_expo(ma_def, hy_def, None)
        eq, tr = simulate(r.ds, r.adj, exp)
        m = metrics(r.ds, eq)
        nd = sum(1 for a, b in zip(exp, cur[s]['exp']) if a != b)
        A1[(s, lab)] = {'m': strip(m), 'ntr': len(tr), 'ndiff': nd}
    A1[(s, '지수(현행)')] = {'m': strip(cur[s]['full0']), 'ntr': cur[s]['n_tr'], 'ndiff': 0}
gap_adj = {s: A1[(s, 'ETF 수정종가')]['m']['calmar'] - A1[(s, '지수(현행)')]['m']['calmar'] for s in SYMS}
gap_un = {s: A1[(s, 'ETF 미수정 종가')]['m']['calmar'] - A1[(s, '지수(현행)')]['m']['calmar'] for s in SYMS}
cause = '수정종가(배당 조정)' if all(abs(gap_un[s]) < abs(gap_adj[s]) / 2 for s in SYMS) else ('ETF 가격 자체(미수정도 비슷하게 나쁨)' if all(gap_un[s] < -0.05 for s in SYMS) else '혼합')

# ---------------------------------------------------------------- 보고서
L = ['# 24-13. 재채점 — 이웃 평균 ①\' · ③ 삭제 · 적립 하위 10% ⑤\' (새 실험 없음)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 24-2~24-8 모듈을 그대로 다시 불러 같은 숫자(같은 seed)로 재판정 · 24-9 는 json · ⑥ 은 새로 ①'②④⑤' 통과한 룰만 측정(22단계 C 경로 재현)", '',
     '## 정한 것', '',
     "1. **①'** = 도전자 자신 + 인접점(같은 유형에서 파라미터 하나만 한 칸 다른 룰, 계산된 것만) 의 Calmar 단순평균 > 현행 이웃 평균 **SPY 0.47 / QQQ 0.50**(7~9단계 인접값 평균, 사용자 값), SPY·QQQ 둘 다. 파라미터 없는 룰(24-6 · B5 · R3)은 단독점 = 평균.",
     "2. **⑤'** = 적립 7년(10단계 방식) 하위 10% ≥ 현행 하위 10% − 0.02 (현행 SPY {:.3f} · QQQ {:.3f}). 최악은 보고만. json 에 하위 10% 가 없어 같은 코드로 다시 계산(숫자 동일).".format(cur['SPY']['dca7'][2], cur['QQQ']['dca7'][2]),
     "3. ② k=1.2(1.1/1.3 병기) · ④ 비용 0.1% ① 유지(단독점 기준, 원래 정의) · ⑥ p=30%(20/40) 유지. 24-6 은 QQQ 만.",
     "4. **24-3 전용** = ①' 대신 \"단독 Calmar ≥ 현행 − 0.03(SPY·QQQ) AND 교란 MDD>30% 비율 < 현행(1.0 의 비율, SPY·QQQ)\" → 통과하면 '안전 후보' 라벨, 나머지 ②④⑤'⑥ 동일. 교란 미측정 룰((ii)(iii) 최선 외)은 판정 불가 = 기각.",
     "5. 24-9 = ⑤'(하위 10% ≥ 일괄 − 0.02) AND 중앙 ≥ 일괄 AND ④a AND ④b AND ④c (json 값 그대로).",
     '6. 새 후보 · 경계 → 23b 식 ④a(노출이 다른 구간 중 기여 상위 3 잘라내기, 하나씩 · 전부) · ④c(같은 가족 격자 중 학습 8년 최선을 검증 2년에 적용, OOS 연결 Calmar vs 현행).', '',
     '## 결론', '',
     f"**새 후보 {len(NEWC)}개 · 경계 {len(NEWB)}개 · 판정이 바뀐 룰 {len(CHANGES)}개.** " + ('현행 유지 그대로.' if not NEWC and not NEWB else '후보/경계: ' + ', '.join(f"{c} {n}" for c, n in NEWC + NEWB) + ' — 아래 ④a · ④c 결과 참조.'), '']
if CHANGES:
    L += ['바뀐 룰: ' + ' · '.join(f"{c} {n} ({o} → {v})" for c, n, o, v in CHANGES), '']
L += ['24-1a: ' + ' · '.join(f"{s} 지수 {A1[(s, '지수(현행)')]['m']['calmar']:.3f} / ETF 수정 {A1[(s, 'ETF 수정종가')]['m']['calmar']:.3f} / ETF 미수정 {A1[(s, 'ETF 미수정 종가')]['m']['calmar']:.3f}" for s in SYMS) + f" → 격차 원인 = **{cause}**.", '']
L += ['## 재판정표 (24-2~24-8)', '', "| 항목 | 룰 | 단독 Calmar SPY / QQQ | ①' (이웃 평균 · 24-3 은 안전 기준) | ② 1.1/1.2/1.3 | ④ | ⑤' 하위 10% SPY / QQQ | ⑥ | 옛 판정 → 새 판정 | 떨어진 항목 |", '|---|---|---|---|---|---|---|---|---|---|']
for code, nm, res, nb_avg, p1txt, j, old in ROWS:
    p6 = '미측정' if j['p6'] is None else (' / '.join(pc(j['boot'][s]) for s in j['boot']) + ' (' + '/'.join(OX(j['p6'][p]) for p in PS) + ')')
    v = j['verdict'] + (' (안전 후보)' if code == '24-3' and j['verdict'] == '후보' else '')
    L.append(f"| {code} | {nm} | {res['SPY']['full0']['calmar']:.3f} / {res['QQQ']['full0']['calmar']:.3f} | {p1txt} | {'/'.join(OX(j['p2'][k]) for k in KS)} | {OX(j['p4'])} | {OX(j['p5'])} {res['SPY']['dca7'][2]:.3f} / {res['QQQ']['dca7'][2]:.3f} | {p6} | {old} → **{v}** | {' '.join(j['fails']) + (' · ' + j['boundary'] if 'boundary' in j else '')} |")
L += ['', '## 24-9 재판정', '', "| k | ⑤' 하위 10% (SPY / QQQ, 일괄 " + ' / '.join(f"{rr[f'{s}|1'][2]:.3f}" for s in SYMS) + ') | 판정 |', '|---|---|---|']
for k, v in J9.items():
    L.append(f"| {k}개월 | {v['p10']['SPY']:.3f} / {v['p10']['QQQ']:.3f} | {v['verdict']} {' '.join(v['fails'])} |")
L.append('')
if EXTRA:
    L += ['## 새 후보 · 경계의 ④a 사건 제외 · ④c 워크포워드', '']
    for (code, nm), e in EXTRA.items():
        L += [f"### {code} {nm}", '']
        for s, v in e.items():
            L += [f"**{s}** — 노출이 다른 구간 {v['n_ep']}개", '', '| 제외 | 뺀 날 | 룰 CAGR / MDD / Calmar | 현행 | 룰 > 현행 |', '|---|---|---|---|---|']
            for row in v['a4']:
                L.append(f"| {row['label']} | {row['ndays']} | {pc2(row['rule']['cagr'])} / {pc(row['rule']['mdd'])} / {row['rule']['calmar']:.2f} | {pc2(row['cur']['cagr'])} / {pc(row['cur']['mdd'])} / {row['cur']['calmar']:.2f} | {OX(row['ok'])} |")
            wf = v['c4']
            L += ['', f"④c OOS {wf['span'][0]} ~ {wf['span'][1]}: 선택 Calmar {wf['oos_sel']['calmar']:.2f} vs 현행 {wf['oos_cur']['calmar']:.2f} → {OX(wf['oos_sel']['calmar'] > wf['oos_cur']['calmar'])} · 폴드 선택: " + ', '.join(f['sel'] for f in wf['folds']), '']
        ok_a = all(all(r['ok'] for r in v['a4']) for v in e.values())
        ok_c = all(v['c4']['oos_sel']['calmar'] > v['c4']['oos_cur']['calmar'] for v in e.values())
        L += [f"→ ④a {OX(ok_a)} · ④c {OX(ok_c)} → **{'최종 후보' if ok_a and ok_c else '최종 탈락(' + ('④a ' if not ok_a else '') + ('④c' if not ok_c else '') + ')'}**", '']
        OUT[f"{code}|{nm}"]['final'] = '최종 후보' if ok_a and ok_c else '최종 탈락'
L += ['## 24-1a 점검 — 신호 가격 셋 비교', '', '| 자산 | 신호 | CAGR / MDD / Calmar | 매매 | 현행과 노출 다른 날 |', '|---|---|---|---|---|']
for s in SYMS:
    for lab in ('지수(현행)', 'ETF 수정종가', 'ETF 미수정 종가'):
        a = A1[(s, lab)]
        L.append(f"| {s} | {lab} | {pc2(a['m']['cagr'])} / {pc(a['m']['mdd'])} / **{a['m']['calmar']:.3f}** | {a['ntr']} | {a['ndiff']} |")
L += ['', f"격차 원인 = **{cause}** (수정 신호 − 지수 Calmar SPY {gap_adj['SPY']:+.3f} · QQQ {gap_adj['QQQ']:+.3f} / 미수정 − 지수 {gap_un['SPY']:+.3f} · {gap_un['QQQ']:+.3f}). " + ('수정종가는 배당만큼 가격을 소급해 낮추므로 과거 구간에서 MA 와의 거리가 지수와 달라져 경계 사례의 매매가 바뀜 → **수정종가 신호 사용 금지**(README 한 줄).' if cause.startswith('수정') else '미수정 ETF 종가 신호도 지수와 다르면 ETF 가격(거래 시간 · 괴리) 자체의 문제 — 코드 오류 아님, 지수 신호 유지.'), '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE24_13_RESCORE.md', L)
json.dump({'rules': OUT, 'changes': CHANGES, 'new_cands': NEWC, 'new_borders': NEWB, 'j9': J9, 'a1': {f"{s}|{l}": v for (s, l), v in A1.items()}, 'cause': cause, 'cur_nb': CUR_NB}, open(BASE / 'stage24_13_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"끝 {elapsed()} · 원인 {cause}")
