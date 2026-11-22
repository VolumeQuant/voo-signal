# -*- coding: utf-8 -*-
"""2단계 진단 추가 (룰 변경 없음 · 격자 없음) -> STAGE2_DECOMP.md 하단에 표만 추가.
 - 강세장 허위 경보를 트리거별(MA 단독 / HY 단독 / 둘 다)로 분류: 건수 · 평균 방어일수 · 평균 헛거래 비용
 - 재진입 지연 3건(2009 · 2020 · 2023): 바닥일 -> 재진입일 B&H 수익"""
import datetime as dt
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
SLOW = [('2000', D(2000, 3, 1), D(2002, 10, 31)), ('2008', D(2007, 10, 1), D(2009, 3, 31)), ('2022', D(2022, 1, 1), D(2022, 12, 31))]
FAST = [('2011', D(2011, 7, 1), D(2011, 9, 30)), ('2018', D(2018, 10, 1), D(2018, 12, 31)),
        ('2020', D(2020, 2, 1), D(2020, 4, 30)), ('2025', D(2025, 2, 1), D(2025, 4, 30))]
DELAY = [('2009', D(2007, 10, 1), D(2009, 3, 31)), ('2020', D(2020, 2, 1), D(2020, 4, 30)), ('2023', D(2022, 1, 1), D(2022, 12, 31))]

L = ['', '## 진단 추가 (2026-11-09 · 룰 변경 없음 · 표만)', '']
for sym, start in [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]:
    daily, exp, eq, tr, m = run_rule(A[sym], sig_for(sig, sym), hd, hv, start)
    ds, adj = daily['dates'], daily['adj']
    pos = {d: i for i, d in enumerate(ds)}
    sells = [t for t in tr if t[2] < t[1]]
    buys = [t for t in tr if t[2] > t[1]]
    eps = []
    for sl in sells:
        b = next((b for b in buys if b[0] > sl[0]), None)
        i0 = pos[sl[0]]
        i1 = pos[b[0]] if b else len(ds) - 1
        sig_i = i0 - 1                      # 신호 확정일 = 매도일 전 거래일
        ma_t, hy_t = daily['ma_def'][sig_i], daily['hy_def'][sig_i]
        trig = '둘 다' if (ma_t and hy_t) else ('MA 단독' if ma_t else 'HY 단독')
        tag = '강세장'
        for name, a, bb in SLOW:
            if sl[0] <= bb and ds[i1] >= a:
                tag = '느린 ' + name
        if tag == '강세장':
            for name, a, bb in FAST:
                if sl[0] <= bb + dt.timedelta(days=45) and ds[i1] >= a:
                    tag = '빠른 ' + name
        eps.append({'sell': sl[0], 'buy': ds[i1], 'i0': i0, 'i1': i1, 'cost': adj[i1] / adj[i0] - 1,
                    'days': i1 - i0, 'trig': trig, 'tag': tag, 'open': b is None})

    bull = [e for e in eps if e['tag'] == '강세장' and not e['open']]
    L += [f"### {sym} — 강세장 허위 경보 {len(bull)}건 트리거별", '',
          '| 트리거 | 건수 | 평균 방어일수(거래일) | 평균 헛거래 비용(재매수가/매도가−1) | 건별 (매도일: 비용) |', '|---|---|---|---|---|']
    for trig in ['MA 단독', 'HY 단독', '둘 다']:
        g = [e for e in bull if e['trig'] == trig]
        if not g:
            L.append(f"| {trig} | 0 | — | — | — |")
            continue
        detail = ' · '.join(f"{e['sell']}: {e['cost']*100:+.1f}%" for e in g)
        L.append(f"| {trig} | {len(g)} | {sum(e['days'] for e in g)/len(g):.0f} | {sum(e['cost'] for e in g)/len(g)*100:+.1f}% | {detail} |")
    L.append(f"| 합계 | {len(bull)} | {sum(e['days'] for e in bull)/len(bull):.0f} | {sum(e['cost'] for e in bull)/len(bull)*100:+.1f}% | |")
    L.append('')

    L += [f"### {sym} — 재진입 지연 3건: 바닥일 → 재진입일", '',
          '| 구간 | 매도일 | 매도가 | 바닥일 | 바닥가 | 재진입일 | 재진입가 | 바닥→재진입 거래일 | 바닥→재진입 B&H 수익 |', '|---|---|---|---|---|---|---|---|---|']
    for name, a, bb in DELAY:
        cand = [e for e in eps if e['sell'] <= bb and e['buy'] >= a]
        if not cand:
            L.append(f"| {name} | — | | | | | | | |")
            continue
        e = max(cand, key=lambda x: x['days'])
        seg = adj[e['i0']:e['i1'] + 1]
        k = seg.index(min(seg)) + e['i0']
        L.append(f"| {name} | {e['sell']} | {adj[e['i0']]:.2f} | {ds[k]} | {adj[k]:.2f} | {e['buy']} | {adj[e['i1']]:.2f} | {e['i1']-k} | {(adj[e['i1']]/adj[k]-1)*100:+.1f}% |")
    L.append('')

p = BASE / 'STAGE2_DECOMP.md'
txt = p.read_text(encoding='utf-8')
marker = '## 진단 추가'
if marker in txt:
    txt = txt[:txt.index(marker)].rstrip('\n') + '\n'
p.write_text(txt + '\n'.join(L) + '\n', encoding='utf-8')
print('\n'.join(L))
