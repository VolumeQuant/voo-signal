# -*- coding: utf-8 -*-
"""24-11. S1 추적 장치 보고 (실험 아님) -> STAGE24_11_TRACKER.md · update_tracker.py 가 만든 tracker_s1.csv 를 표로."""
import csv
import datetime as dt
import json
from pathlib import Path

BASE_ = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(BASE_ / 'tracker_s1.csv', encoding='utf-8-sig')))
status = (BASE_ / 'tracker_s1_status.txt').read_text(encoding='utf-8').strip()
done = [r for r in rows if r['초과여부'] in ('O', 'X')]
n_over = sum(1 for r in done if r['초과여부'] == 'O')
L = ['# 24-11. S1 추적 장치 — 복귀 사건별 12개월 수익 vs 무작위 중앙값 (실험 아님 · 봇 코드 불변)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 파일 `research/tracker_s1.csv` · 갱신 스크립트 `research/update_tracker.py` (새 복귀 사건이 생기면 한 줄 추가, 진행 중 사건은 12개월이 차면 수익 · 초과 여부를 채움. `--refresh` 로 Yahoo · FRED 재수신)", '',
     '## 정한 것', '', '1. 복귀 사건 = 현행 룰(MA200 15/15 · HY 126/1.0/5/20 · 신호 ^NDX) 의 QQQ 노출 0→1 신호 다음 날(체결일), 1999-04-01~ 전부(자료 시작 보유는 제외).',
     '2. 복귀 후 12개월 수익 = 체결일 QQQ 수정종가 대비 252거래일 뒤 수익률. 무작위 12개월 중앙값 = 23b 와 같은 방법(1999-04~ 전 기간 무작위 시작 1,000개, seed 20261133)으로 **처음 기록할 때 한 번 계산해 고정**(이후 데이터가 늘어도 기준선은 그대로 — 사건이 기준선을 움직이지 않게). 23b 보고의 17.8% 는 6개월 추출 뒤 이어진 난수라 12개월만 뽑은 추적 장치 값(18.0%)과 0.2%p 다름 — 추적 장치 값으로 고정.',
     '3. 초과 여부 = 사건 수익 > 무작위 중앙값. 12개월이 안 찬 사건은 "진행중".', '',
     '## 현재 상태', '', status, '', f"**현재 {n_over}/{len(done)}** (23b 보고 때 12/20).", '',
     '| 복귀 체결일 | 매도 체결일 | 복귀 후 12개월 QQQ 수익 | 무작위 중앙값 | 초과 |', '|---|---|---|---|---|']
for r in rows:
    f = r['복귀후_12개월_QQQ수익(%)']
    L.append(f"| {r['복귀_체결일']} | {r['매도_체결일']} | {f + '%' if f else '진행중'} | {r['무작위_12개월_중앙값(%)']}% | {r['초과여부']} |")
L += ['', '봇(voo_signal.py) · README 변경 없음. 추적 장치는 research/ 안에서만 동작.', '']
(BASE_ / 'STAGE24_11_TRACKER.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
json.dump({'n_events': len(rows), 'n_done': len(done), 'n_over': n_over, 'status': status, 'rows': rows}, open(BASE_ / 'stage24_11_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"-> STAGE24_11_TRACKER.md · {n_over}/{len(done)}")
