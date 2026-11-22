# -*- coding: utf-8 -*-
"""25 · 26 종합 — 판정 세 줄 + 사건 비교표 -> STAGE25_26_SUMMARY.md / stage25_26_summary.json
json 만 읽음(재계산 없음). 사용: py -3.11 -B stage25_26_summary.py"""
import datetime as dt
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ld = lambda f: json.load(open(BASE / f, encoding='utf-8'))
S25, S26, S26B, DTB = ld('stage25_result.json'), ld('stage26a_result.json'), ld('stage26b_result.json'), ld('stage26a_dtb3_result.json')
NOW = f"{dt.datetime.now():%Y-%m-%d %H:%M}"
ROWS = [('2001', '2000-04-05'), ('2008', '2007-10-25'), ('2011', '2011-06-22'), ('2018', '2018-11-26'), ('2020', '2020-03-04'), ('2022', '2022-03-04'), ('2025', '2025-03-27')]
EA = {e['sell']: e for e in S26['events']}
EB = {e['sell']: e for e in S26B['events']}
RB = S26B['rules']
b20 = RB['X=20% · 2배']


def ev25(key, sell, ret):
    return next((e for e in S25['events'][key] if sell <= e['date'] <= (ret or '9999')), None)


L = ['# 25 · 26단계 종합', '', f"생성 {NOW} · 현행 룰 신호 고정 · 자산 QQQ(신호 ^NDX) · **룰 변경 없음(보고만)** · 공포 매수: 시점 · 크기 · 조건 전부 측정 완료", '',
     '## 1. 판정 세 줄', '',
     f"- **25단계(공포 매수 3배 · 전량)**: 기각 — 후보 {len(S25['cands'])} / {len(S25['rules'])}룰. 1999~ Calmar 0.06~0.22 vs 현행 0.73, MDD −96~−100%. 2000-04 발동분 3배 −99.8%, 2008 −81~−89%. 2011~ 에서도 MDD −44% 로 ② 탈락. (c) HY 조건은 1999~2010 발동 0~1건 = 표본 부족. 전고점 주 정의 = 발동일 이전 252거래일 최고 종가(역대 최고는 참고행, 판정 동일).",
     f"- **26-A(방어 중 적립 계속)**: {S26['verdict']} — 떨어진 항목 {' '.join(S26['fails'])}. 1999~ 7년 최악 {S26['roll']['1999-04~']['7']['A'][0]:.3f} vs 현행 {S26['roll']['1999-04~']['7']['cur'][0]:.3f}(2000-04~2003-04 적립 2.07억이 복귀일 −24.9%), 경로 MDD {S26['path_mdd']['1999-04~']['A'][0]*100:.1f}% vs {S26['path_mdd']['1999-04~']['cur'][0]*100:.1f}%, 부트스트랩 {S26['boot']['worse_worst']*100:.1f}%. 현금에 DTB3 이자를 넣으면 현행 최악 {DTB['DTB3']['c7'][0]:.3f} vs A안 {DTB['DTB3']['a7'][0]:.3f} — 격차 확대(−0.086 → {DTB['DTB3']['a7'][0]-DTB['DTB3']['c7'][0]:+.3f}), 기각 유지.",
     f"- **26-B(현금 X% 1회 2배/3배 · VIX≥35)**: 기각 — 후보 {len(S26B['cands'])} / {len(RB)}룰, 공통 탈락 ① ② ④ ⑥. 발동 {S26B['counts'][0]}건(1999~2010 {S26B['counts'][2]}건). X=20% 2배: 1999~ 7년 최악 {b20['perf']['1999-04~']['d7'][0]:.3f} vs 1.064 · Calmar {b20['perf']['1999-04~']['m0']['calmar']:.3f} vs 0.733 · 부트스트랩 최악 낮은 경로 {b20['boot']['worse_worst']*100:.1f}%. X 축이 구간마다 반대(1999~ 단조↓ · 2011~ 단조↑).", '',
     '## 2. 사건 비교표 — 그 사건에서 전체 포트폴리오 기여(%p)', '',
     '- 현행 = 방어 중 현금(0).',
     '- 25단계 = 현금 전량 3배(환산 · 비용 0), **룰 복귀 체결일 시점** 손익(방어 중이라 포트 전부가 현금). 괄호 = 발동 신호일. 전고점까지 들고 간 최종 손익은 STAGE25 사건표.',
     '- 26-B = 현금 20% 를 2배(환산 · 비용 0), VIX≥35 발동 → 룰 복귀 체결일. 괄호 = 그 몫 손익.',
     '- 26-A = 방어 중 적립분의 복귀일 평가손익 ÷ 1999-04 부터 같은 적립을 해 온 현행 포트의 복귀일 평가액. 괄호 = 그 몫 손익률 · 원.', '',
     '| 사건(매도 ~ 복귀 체결) | 현행(현금) | 25 전량 3배 VIX≥35 | 25 전량 3배 VIX≥30 | 26-B 현금 20% 2배 | 26-A 적립 계속 |', '|---|---|---|---|---|---|']
OUT = []
for lab, sell in ROWS:
    a = EA[sell]
    cells = []
    for key in ('(a) VIX≥35', '(a) VIX≥30'):
        e = ev25(key, sell, a.get('ret'))
        cells.append('미발동 0' if e is None else f"**{e['rule']['pl']*100:+.0f}** ({e['date']})")
    b = EB.get(sell)
    cb = '미발동 0' if b is None else f"**{b['pl2']*20:+.1f}** ({b['pl2']*100:+.1f}%)"
    L.append(f"| {lab} ({sell} ~ {a.get('ret')}) | 0 | {cells[0]} | {cells[1]} | {cb} | **{a['pp']*100:+.1f}** ({a['pl_ret']*100:+.1f}% · {a['pl_ret_w']/1e4:+,.0f}만) |")
    OUT.append({'event': lab, 'sell': sell, 'ret': a.get('ret'), 's25_T35': cells[0], 's25_T30': cells[1], 's26b_x20_2x': None if b is None else b['pl2'] * 20, 's26a_pp': a['pp']})
L += ['',
      '- 읽는 법: 25단계는 얕은 위기에서 +7~+97%p, 대위기 2번에서 −60~−100%p. 26-B 는 같은 사건을 1/5 크기 · 2배로 줄인 것 — 얕은 위기 +1.5~+10.2%p, 대위기 −6.9 · −8.4%p. 26-A 는 ±1%p 안쪽이지만 2001 만 −17.7%p(그때 포트 2.9억 · 방어 36개월).',
      '- 세 방식 모두 **2011 이후(V자뿐)만 보면 좋고 2000형이 낀 1999~ 구간에서 최악 · 하위 10% 가 현행보다 나빠져** 기각.', '',
      '## 3. 후보 추가 검증(23b 방식 ④a · ④c)', '', '후보 없음 → 실행하지 않음. 룰 문서 변경안 없음.', '',
      '## 4. 현행 유지', '', '룰 · 적립 방식 모두 현행 그대로: 방어 중 적립금은 현금에 쌓고 룰 복귀 때 보유분과 함께 일괄 매수. 공포 지표(RSI · VIX · F&G) 기반 매수는 시점(25) · 크기(26-A · 26-B) · 조건(25 c: HY 임계값) 전부 기각.', '']
(BASE / 'STAGE25_26_SUMMARY.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
json.dump({'verdicts': {'25': '기각', '26-A': S26['verdict'], '26-B': '기각'}, 'events': OUT, 'cands': S25['cands'] + S26B['cands']}, open(BASE / 'stage25_26_summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\n'.join(L[16:26]))
