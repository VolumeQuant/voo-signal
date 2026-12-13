# -*- coding: utf-8 -*-
"""77단계 자료 → research/data/s77/ (git 제외 폴더). 기존 data 파일은 안 건드림.
Yahoo v8: ^NDX(1985~) · QQQ(1999~ 수정종가) · ^VIX(1990~) / FRED: DTB3 · DEXKOUS · IR3TIB01KRM156N.
HY 는 저장소 hy_history.csv(1996~) 를 그대로 씀. 사용: python -B s77_fetch.py"""
import csv
import datetime as dt
import time
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent / 'data' / 's77'
OUT.mkdir(parents=True, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0'}


def get(url, ua=True):
    for a in range(4):
        try:
            r = requests.get(url, headers=UA if ua else None, timeout=120)
            r.raise_for_status()
            return r.text
        except Exception as e:  # noqa
            if a == 3:
                raise
            time.sleep(4)


def save(name, header, rows):
    with open(OUT / name, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(name, len(rows), rows[0][0], '~', rows[-1][0])


def yahoo(sym):
    import json
    j = json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=0&period2={int(time.time())}&interval=1d&events=div%2Csplit'))['chart']['result'][0]
    off = j['meta'].get('gmtoffset', -18000)
    q = j['indicators']['quote'][0]['close']
    adj = (j['indicators'].get('adjclose') or [{}])[0].get('adjclose') or q
    today = dt.date.today()
    by = {}
    for t, c, a in zip(j['timestamp'], q, adj):
        if c is None or a is None:
            continue
        d = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        if d < today:
            by[d] = (c, a)
    save(sym.replace('^', '_') + '.csv', ['date', 'close', 'adj'], [(d.isoformat(), f'{by[d][0]:.6f}', f'{by[d][1]:.6f}') for d in sorted(by)])


def fred(fid):
    txt = get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}', ua=False)
    rows = [(r[0], r[1]) for r in list(csv.reader(txt.splitlines()))[1:] if len(r) == 2 and r[1] not in ('', '.')]
    save(f'fred_{fid}.csv', ['date', 'value'], rows)


if __name__ == '__main__':
    for s in ('^NDX', 'QQQ', '^VIX'):
        yahoo(s)
    for f in ('DTB3', 'DEXKOUS', 'IR3TIB01KRM156N'):
        fred(f)
