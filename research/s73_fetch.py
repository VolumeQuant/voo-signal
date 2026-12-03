# -*- coding: utf-8 -*-
"""73단계 최근 자료(2026 하락 구간표 전용) → data/s73/. 기존 data/ 파일은 안 건드림.
^NDX · QQQ(Yahoo v8) · BAMLH0A0HYM2 · DTB3(FRED) · 418660(네이버 siseJson). 사용: py -3.11 -B s73_fetch.py"""
import csv
import datetime as dt
import re
import subprocess
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'data' / 's73'
OUT.mkdir(parents=True, exist_ok=True)
CURL = 'curl'
UA = 'Mozilla/5.0'


def get(url, ua=True):
    for a in range(3):
        p = subprocess.run([CURL, '-s', '-m', '150'] + (['-A', UA] if ua else []) + [url], capture_output=True, text=True, encoding='utf-8')
        if p.returncode == 0 and p.stdout:
            return p.stdout
        time.sleep(3)
    raise RuntimeError('받기 실패: ' + url.split('?')[0])


def save(name, header, rows):
    with open(OUT / name, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(name, len(rows), rows[0][0] if rows else '', '~', rows[-1][0] if rows else '')


def yahoo(sym):
    import json
    j = json.loads(get(f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=6mo&interval=1d'))['chart']['result'][0]
    off = j['meta'].get('gmtoffset', -18000)
    q = j['indicators']['quote'][0]['close']
    adj = (j['indicators'].get('adjclose') or [{}])[0].get('adjclose') or q
    today = dt.date.today()
    rows = []
    for t, c, a in zip(j['timestamp'], q, adj):
        if c is None or a is None:
            continue
        d = dt.datetime.fromtimestamp(t + off, dt.timezone.utc).date()
        if d < today:                                   # 오늘(장중일 수 있음) 뺌
            rows.append((d.isoformat(), f'{c:.6f}', f'{a:.6f}'))
    save(sym.replace('^', '_') + '.csv', ['date', 'close', 'adj'], rows)


def fred(fid):
    txt = get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}&cosd=2026-06-01', ua=False)
    rows = []
    for r in list(csv.reader(txt.splitlines()))[1:]:
        if len(r) == 2 and r[1] not in ('', '.'):
            rows.append((r[0], r[1]))
    save(f'fred_{fid}.csv', ['date', 'value'], rows)


def naver(code):
    end = dt.date.today()
    txt = get(f'https://api.finance.naver.com/siseJson.naver?symbol={code}&requestType=1&startTime=20260101&endTime={end:%Y%m%d}&timeframe=day')
    rows = []
    for r in re.findall(r'\["(\d{8})",\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)', txt):
        d = dt.date(int(r[0][:4]), int(r[0][4:6]), int(r[0][6:]))
        if d < end and float(r[4]) > 0:                 # 오늘(장중) 뺌
            rows.append((d.isoformat(), r[4]))
    save(f'krx_{code}.csv', ['date', 'close'], rows)


if __name__ == '__main__':
    import sys
    if '--skip-yahoo' not in sys.argv:
        for s in ('^NDX', 'QQQ'):
            yahoo(s)
    for f in ('BAMLH0A0HYM2', 'DTB3'):
        fred(f)
    naver('418660')
