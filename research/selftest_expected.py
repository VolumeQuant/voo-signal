# -*- coding: utf-8 -*-
"""봇 `voo_signal.py --selftest` 출력의 기대값을 순수 파이썬(mahy_lib)으로 재현 — 봇 수정 전후 대조용.
봇 selftest 와 같은 규칙: 지수 종가 < 200일선 15/15 확인 · HY 126일 저점 +1.0%p & 20일 전보다 높음 5일/해제 20일(날짜 기준 · 지연 없음),
지수 거래일에 HY 상태 전일 채움, 방어 = MA 또는 HY, 시작 = 0→1 날 · 끝 = 1→0 날(신호 확정일).
사용: py -3.11 -B selftest_expected.py  -> selftest_expected_before_YYYYMMDD.txt (VOO + QQQM) · selftest_expected_after_YYYYMMDD.txt (QQQM 만)"""
import datetime as dt
from mahy_lib import *

A, hd, hv, sig = load_all()
HS = hy_states(hd, hv)
HY_MAP = {d: v[1] for d, v in HS.items()}
SLEEVES = [('voo', 'VOO', '^GSPC', 'S&P500', dt.date(1997, 7, 1)), ('qqqm', 'QQQM', '^NDX', '나스닥100', dt.date(1999, 4, 1))]


def episodes_of(idx_sym, start):
    d_, c_ = sig[idx_sym]
    ms = ma_states(d_, c_)                             # 200일선 계산이 되는 날부터 15/15 확인
    days = [d for d in d_ if d >= start]
    ma_a = ffill_lookup({d: v[1] for d, v in ms.items()}, days, False)
    hy_a = ffill_lookup(HY_MAP, days, False)
    dfn = [int(m or h) for m, h in zip(ma_a, hy_a)]
    starts, ends = [], []
    for i, x in enumerate(dfn):
        prev = dfn[i - 1] if i else 0
        if x == 1 and prev == 0:
            starts.append(days[i])
        elif x == 0 and prev == 1 and i:
            ends.append(days[i])
    out = []
    for st in starts:
        en = next((e for e in ends if e > st), None)
        out.append(f"  {st} ~ {en if en else '진행중'}")
    return out


def block(key, name, idx_sym, idx_name, start):
    eps = episodes_of(idx_sym, start)
    return [f"[{name} 슬리브({idx_name})] 방어 에피소드 {len(eps)}회 (신호 확정일, {start}~):"] + eps


tag = f"{dt.date.today():%Y%m%d}"
before, after = [], []
for s in SLEEVES:
    b = block(*s)
    before += b
    if s[0] == 'qqqm':
        after += b
head = [f"# 기대값(순수 파이썬 재현) · 생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 지수 자료 끝 {sig['^NDX'][0][-1]} · HY 자료 끝 {hd[-1]}",
        '# 봇 실제 출력과 맨 끝 에피소드(최근 자료 차이)를 빼고 같아야 함. 지수: Yahoo · HY: research/data/hy_merged.csv(= 레포 hy_history.csv + FRED 최근분).']
(BASE / f'selftest_expected_before_{tag}.txt').write_text('\n'.join(head + before) + '\n', encoding='utf-8')
(BASE / f'selftest_expected_after_{tag}.txt').write_text('\n'.join(head + after) + '\n', encoding='utf-8')
print('\n'.join(before))
