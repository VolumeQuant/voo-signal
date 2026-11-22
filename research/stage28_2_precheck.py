# -*- coding: utf-8 -*-
"""28-2 사전확인. 연준 반응 속도(DFF 63거래일 변화 · WALCL 13주 변화)로 '좋은 복귀'를 가를 수 있는가 — 백테스트 전 표 -> STAGE28_2_PRECHECK_FED.md / stage28_2_precheck.json
복귀 사건 = 24-11 tracker_s1.csv 의 QQQ 20건(복귀 후 12개월 수익 vs 무작위 중앙값). 사용: py -3.11 -B stage28_2_precheck.py"""
from s24_lib import *

CS, WS = [50, 100, 150], [10, 20, 40]
r = R['QQQ']
DS, ADJ, CLOSE = r.ds, r.adj, r.close
c = current()['QQQ']
EXP = c['exp']
dd, dv = fred_series('DFF')
wd, wv = fred_series('WALCL')
DFF = ffill_lookup(dict(zip(dd, dv)), DS, None)
DFF63 = [None if i < 63 else (DFF[i] - DFF[i - 63]) * 100 for i in range(len(DS))]                      # bp
_w13 = [None if i < 13 else wv[i] / wv[i - 13] - 1 for i in range(len(wv))]
W13 = ffill_lookup({d: v for d, v in zip(wd, _w13)}, DS, None)                                           # 주간(수요일) 값 전일 채움
TR = {row['복귀_체결일']: row for row in csv.DictReader(open(BASE / 'tracker_s1.csv', encoding='utf-8-sig'))}
POS = {d: i for i, d in enumerate(DS)}

EV = []
for a, b in episodes(EXP):
    if b + 1 >= len(DS):
        continue
    x = b + 1                                           # 복귀 체결일
    t = TR.get(str(DS[x]))
    seg = [CLOSE[k] for k in range(a, b + 1)]
    kb = a + seg.index(min(seg))
    e = {'sell': DS[a + 1], 'ret_sig': DS[b], 'ret': DS[x], 'days': b - a, 'dff': DFF[b], 'dff63': DFF63[b], 'w13': W13[b], 'fwd': float(t['복귀후_12개월_QQQ수익(%)']) if t and t['복귀후_12개월_QQQ수익(%)'] else None,
         'good': (t['초과여부'] == 'O') if t else None, 'bottom': DS[kb], 'min_dff63': min(v for v in DFF63[a + 1:b + 1] if v is not None), 'max_w13': max((v for v in W13[a + 1:b + 1] if v is not None), default=None), 'first': {}}
    for C in CS:
        k = next((k for k in range(a + 1, b + 1) if DFF63[k] is not None and DFF63[k] <= -C), None)
        e['first'][f'C{C}'] = None if k is None else {'date': DS[k], 'to_bottom': kb - k, 'ndx_to_bottom': CLOSE[kb] / CLOSE[k] - 1 if kb > k else 0.0, 'ndx_to_ret': CLOSE[x] / CLOSE[k] - 1}
    for W in WS:
        k = next((k for k in range(a + 1, b + 1) if W13[k] is not None and W13[k] >= W / 100), None)
        e['first'][f'W{W}'] = None if k is None else {'date': DS[k], 'to_bottom': kb - k, 'ndx_to_bottom': CLOSE[kb] / CLOSE[k] - 1 if kb > k else 0.0, 'ndx_to_ret': CLOSE[x] / CLOSE[k] - 1}
    EV.append(e)
RAND = float(next(iter(TR.values()))['무작위_12개월_중앙값(%)'])


def group(fast_fn):
    f = [e for e in EV if fast_fn(e)]
    s = [e for e in EV if not fast_fn(e)]
    st = lambda g: {'n': len(g), 'good': sum(1 for e in g if e['good']), 'med': q([e['fwd'] for e in g], .5) if g else None, 'mean': sum(e['fwd'] for e in g) / len(g) if g else None}
    return {'fast': st(f), 'slow': st(s), 'fast_list': [f"{e['ret']}({'O' if e['good'] else 'X'} {e['fwd']:+.1f}%)" for e in f], 'ok': len(f) >= 3 and all(e['good'] for e in f)}


G = {}
for C in CS:
    G[f"DFF 63일 변화 ≤ −{C}bp · 복귀일 기준"] = group(lambda e, C=C: e['dff63'] is not None and e['dff63'] <= -C)
    G[f"DFF 63일 변화 ≤ −{C}bp · 방어 중 한 번이라도"] = group(lambda e, C=C: e['first'][f'C{C}'] is not None)
for W in WS:
    G[f"WALCL 13주 ≥ +{W}% · 복귀일 기준 (2003~)"] = group(lambda e, W=W: e['w13'] is not None and e['w13'] >= W / 100)
    G[f"WALCL 13주 ≥ +{W}% · 방어 중 한 번이라도 (2003~)"] = group(lambda e, W=W: e['first'][f'W{W}'] is not None)
OKS = [k for k, v in G.items() if v['ok'] and '복귀일 기준' in k]          # 판정은 지시문 정의(복귀일 기준)만
REF_OK = [k for k, v in G.items() if v['ok'] and '복귀일 기준' not in k]   # 참고 읽기에서 형식만 충족

L = ['# 28-2 사전확인. 연준 반응 속도로 "좋은 복귀"를 가를 수 있는가', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {DS[-1]} · DFF {dd[0]} ~ {dd[-1]} · WALCL {wd[0]} ~ {wd[-1]}(주간 {len(wd)}개) · 현행 룰 변경 없음 · **백테스트 아님(표만)**", '',
     '## 제가 정한 것', '',
     '1. **복귀 사건** = 24-11 추적 장치(`tracker_s1.csv`)의 QQQ(신호 ^NDX) 복귀 20건. "좋은 복귀" = 복귀 후 12개월(252거래일) QQQ 수익 > 무작위 12개월 중앙값 ' + f"{RAND:.1f}%(추적 장치 고정값) — 현재 {sum(1 for e in EV if e['good'])}/{len(EV)}.",
     '2. **DFF 63일 변화** = 복귀 신호일의 실효연방기금금리 − 63거래일 전 값(bp, FRED DFF 일별을 QQQ 거래일에 전일 채움). 실효금리는 분기 말 등에 하루씩 튀므로 ±10bp 안쪽은 잡음. **WALCL 13주 변화율** = 주간(수요일) 총자산 ÷ 13주 전 − 1, 거래일에 전일 채움. WALCL 은 2002-12-18~ 이라 13주 변화는 2003-03-19~.',
     '3. **"빠름"** = 본 측정 격자의 조건 그대로: DFF 63일 변화 ≤ −C bp(C ∈ {50, 100, 150}) 또는 WALCL 13주 ≥ +W%(W ∈ {10, 20, 40}). 지시문대로 **복귀일 기준**으로 판정하고, 본 측정 룰이 "방어 중" 조건이므로 **방어 중 한 번이라도 충족**한 경우도 병기.',
     '4. **✓ 기준(지시문)**: "빠름" 그룹이 3건 이상이고 전부 무작위 초과. 조건 · 임계마다 따로 봄. **판정은 지시문 정의인 복귀일 기준 행만.** "방어 중 한 번이라도" 행은 제가 덧붙인 참고이며 ✓ 판정에 쓰지 않음(사전 등록 정의를 결과를 보고 바꾸지 않기 위해).',
     '5. **바닥일** = 방어 기간(매도 신호일 ~ 복귀 신호일) 중 ^NDX 종가 최저일. "첫 충족 → 바닥" = 방어 중 조건이 처음 충족된 날에서 바닥일까지 거래일 수와 그 사이 ^NDX 변화(양수 거리 = 바닥보다 먼저 신호).', '',
     '## 결론', '', '(표를 보고 작성)', '',
     f"## 복귀 사건 {len(EV)}건", '', '| 매도 체결 | 복귀 체결 | 방어 일수 | 복귀일 DFF(%) | **복귀일 DFF 63일 변화(bp)** | 방어 중 최소 63일 변화(bp) | **복귀일 WALCL 13주** | 방어 중 최대 13주 | 복귀 후 12개월 QQQ | 좋은 복귀 |', '|---|---|---|---|---|---|---|---|---|---|']
for e in EV:
    w = '자료 없음' if e['w13'] is None else f"{e['w13']*100:+.1f}%"
    mw = '자료 없음' if e['max_w13'] is None else f"{e['max_w13']*100:+.1f}%"
    L.append(f"| {e['sell']} | {e['ret']} | {e['days']} | {e['dff']:.2f} | **{e['dff63']:+.0f}** | {e['min_dff63']:+.0f} | **{w}** | {mw} | {e['fwd']:+.1f}% | {'O' if e['good'] else 'X'} |")
L += ['', '## 빠름 / 느림 그룹 비교', '', '| 조건 | 빠름 건수 · 좋은 복귀 | 빠름 12개월 수익 중앙 / 평균 | 느림 건수 · 좋은 복귀 | 느림 중앙 / 평균 | 빠름 사건 | ✓ |', '|---|---|---|---|---|---|---|']
for k, v in G.items():
    f, s = v['fast'], v['slow']
    fm = '—' if not f['n'] else f"{f['med']:+.1f}% / {f['mean']:+.1f}%"
    L.append(f"| {k} | {f['n']} · {f['good']}/{f['n']} | {fm} | {s['n']} · {s['good']}/{s['n']} | {s['med']:+.1f}% / {s['mean']:+.1f}% | {' · '.join(v['fast_list']) or '—'} | {('✓' if v['ok'] else '✗') if '복귀일 기준' in k else ('참고(형식 충족)' if v['ok'] else '참고(✗)')} |")
L += ['', '## 방어 중 "빠름" 첫 충족일과 바닥의 거리', '', '| 방어(매도 ~ 복귀 체결) | 바닥일 | 조건 | 첫 충족일 | 바닥까지 거래일 | 그 사이 ^NDX | 첫 충족일 → 복귀 체결 ^NDX |', '|---|---|---|---|---|---|---|']
for e in EV:
    for key, lab in [(f'C{C}', f"DFF ≤ −{C}bp") for C in CS] + [(f'W{W}', f"WALCL ≥ +{W}%") for W in WS]:
        f = e['first'][key]
        if f is None:
            continue
        L.append(f"| {e['sell']} ~ {e['ret']} | {e['bottom']} | {lab} | {f['date']} | {f['to_bottom']:+d}{' (바닥 뒤)' if f['to_bottom'] < 0 else ''} | {f['ndx_to_bottom']*100:+.1f}% | {f['ndx_to_ret']*100:+.1f}% |")
L += ['', f"**사전확인(복귀일 기준 · 지시문 정의): {'✓ — ' + ' / '.join(OKS) if OKS else '✗ — 빠름 그룹이 3건 이상이면서 전부 무작위 초과인 조건 없음'}**", '', '참고 읽기(방어 중 한 번이라도)에서 형식만 충족한 조건: ' + (' / '.join(REF_OK) or '없음') + ' — 판정에 쓰지 않음.', '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE28_2_PRECHECK_FED.md', L)
json.dump({'events': EV, 'groups': G, 'ok': OKS, 'ref_ok': REF_OK, 'rand_med': RAND}, open(BASE / 'stage28_2_precheck.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('\n'.join(L[14:]))
