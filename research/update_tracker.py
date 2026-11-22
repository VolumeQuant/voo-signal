# -*- coding: utf-8 -*-
"""S1 추적 장치 (24-11, 실험 아님 · 봇 코드 불변) — research/tracker_s1.csv 갱신.
현행 룰(MA200 15/15 · HY 126/1.0/5/20, 신호 ^NDX) 의 QQQ 복귀 사건마다: 복귀 체결일 · 매도 체결일 · 복귀 후 12개월(252거래일) QQQ 수익 · 무작위 12개월 중앙값(23b 기준값, 고정) · 초과 여부.
사용: py -3.11 -B update_tracker.py [--refresh]   (--refresh = Yahoo · FRED 다시 받기)"""
import csv
import datetime as dt
import random
import sys
from pathlib import Path
from mahy_lib import *

BASE_ = Path(__file__).resolve().parent
CSV = BASE_ / 'tracker_s1.csv'
STATUS = BASE_ / 'tracker_s1_status.txt'
START = dt.date(1999, 4, 1)
SEED = 20261133          # 23b 와 동일
HORIZON = 252
HEAD = ['복귀_체결일', '매도_체결일', '복귀후_12개월_QQQ수익(%)', '무작위_12개월_중앙값(%)', '초과여부', '기록일']

if '--refresh' in sys.argv:
    for s in ('QQQ', '^NDX'):
        fetch_yahoo(s, force=True)
    fetch_hy(force=True)
A_, hd, hv, sig = load_all()
ds, adj = A_['QQQ'].slice(START)
n = len(ds)
idx_d, idx_c = sig['^NDX']
ms = ma_states(idx_d, idx_c)
hs = hy_states(hd, hv)
ma_def = ffill_lookup({d: v[1] for d, v in ms.items()}, ds, False)
hy_def = ffill_lookup({d: v[1] for d, v in hs.items()}, ds, False)
exp = [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]

# 기존 CSV 읽기 (무작위 중앙값은 첫 기록값을 고정 사용)
rows, rand_med = [], None
if CSV.exists():
    with open(CSV, encoding='utf-8-sig') as f:
        rd = csv.DictReader(f)
        rows = list(rd)
    if rows:
        rand_med = float(rows[0]['무작위_12개월_중앙값(%)'])
if rand_med is None:
    # 23b 와 같은 방법: 1999-04~ 전 기간 무작위 시작 1,000개, 252일 수익 중앙값 (처음 기록 때 한 번 고정)
    rng = random.Random(SEED)
    vals = sorted(adj[i + HORIZON] / adj[i] - 1 for i in [rng.randrange(0, n - HORIZON) for _ in range(1000)])
    rand_med = round(vals[len(vals) // 2] * 100, 2)

# 복귀 사건 (신호일 t: exp 0→1, 체결 t+1)
events = []
for t in range(1, n):
    if exp[t] == 1 and exp[t - 1] == 0:
        b = min(t + 1, n - 1)
        u = next((k for k in range(t + 1, n) if exp[k] == 0), None)
        sell = ds[min(u + 1, n - 1)] if u is not None else None
        fwd = (adj[b + HORIZON] / adj[b] - 1) * 100 if b + HORIZON < n else None
        events.append((ds[b], sell, fwd))
by_date = {r['복귀_체결일']: r for r in rows}
today = dt.date.today().isoformat()
added = updated = 0
out = []
for d, sell, fwd in events:
    key = d.isoformat()
    r = by_date.get(key)
    fwd_txt = '' if fwd is None else f"{fwd:.2f}"
    over = '진행중' if fwd is None else ('O' if fwd > rand_med else 'X')
    if r is None:
        r = {'복귀_체결일': key, '매도_체결일': sell.isoformat() if sell else '보유중', '복귀후_12개월_QQQ수익(%)': fwd_txt, '무작위_12개월_중앙값(%)': f"{rand_med:.2f}", '초과여부': over, '기록일': today}
        added += 1
    else:
        new = {'매도_체결일': sell.isoformat() if sell else '보유중', '복귀후_12개월_QQQ수익(%)': fwd_txt, '초과여부': over}
        if any(r.get(k) != v for k, v in new.items()):
            r.update(new); r['기록일'] = today; updated += 1
    out.append(r)
with open(CSV, 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=HEAD)
    w.writeheader()
    for r in out:
        w.writerow({k: r.get(k, '') for k in HEAD})
done = [r for r in out if r['초과여부'] in ('O', 'X')]
n_over = sum(1 for r in done if r['초과여부'] == 'O')
line = (f"S1 추적 {today}: 복귀 사건 {len(out)}건(완결 {len(done)} · 진행중 {len(out)-len(done)}) · 복귀 후 12개월 QQQ 수익이 무작위 중앙값 {rand_med:.1f}% 를 넘은 사건 **{n_over}/{len(done)}** ({n_over/len(done)*100:.0f}%, 23b 기준선 60%) · 이번 추가 {added} · 갱신 {updated} · 데이터 끝 {ds[-1]}")
STATUS.write_text(line + '\n', encoding='utf-8')
print(line)
