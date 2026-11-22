# -*- coding: utf-8 -*-
"""15단계 A-1. 현재 S&P500 · 나스닥100 구성종목(위키피디아) 수집 → Yahoo v8 일별 수정종가 1996-01~ 캐시(research/data/breadth/).
산출: data/breadth/constituents_spx.txt · constituents_ndx.txt · <TICKER>.csv(date,close,adj) · fetch_log.json(성공/실패)"""
import datetime as dt
import json
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
BD = BASE / 'data' / 'breadth'
BD.mkdir(parents=True, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
P1 = int(dt.datetime(1996, 1, 1, tzinfo=dt.timezone.utc).timestamp())
WIKI = {'spx': ('https://en.wikipedia.org/wiki/List_of_S%26P_500_companies', 'Symbol'),
        'ndx': ('https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies', 'Ticker')}  # 2026-07-09 Nasdaq-100 문서에서 분리됨


class Tables(HTMLParser):
    """모든 <table> 을 행/셀 텍스트 2차원 리스트로."""
    def __init__(self):
        super().__init__()
        self.tables, self._t, self._r, self._c, self._in = [], None, None, None, False

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self._t = []
        elif tag == 'tr' and self._t is not None:
            self._r = []
        elif tag in ('td', 'th') and self._r is not None:
            self._c, self._in = [], True

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self._c is not None:
            self._r.append(''.join(self._c).strip())
            self._c, self._in = None, False
        elif tag == 'tr' and self._r is not None:
            self._t.append(self._r)
            self._r = None
        elif tag == 'table' and self._t is not None:
            self.tables.append(self._t)
            self._t = None

    def handle_data(self, data):
        if self._in:
            self._c.append(data)


def wiki_tickers(key):
    url, col = WIKI[key]
    f = BD / f'constituents_{key}.txt'
    html = requests.get(url, headers=UA, timeout=60).text
    p = Tables()
    p.feed(html)
    best = None
    for t in p.tables:
        if not t or col not in t[0]:
            continue
        j = t[0].index(col)
        syms = [r[j] for r in t[1:] if len(r) > j and re.fullmatch(r'[A-Z][A-Z0-9.\-]{0,6}', r[j])]
        if best is None or len(syms) > len(best):
            best = syms
    if not best:
        raise RuntimeError(f'{key}: 표를 못 찾음')
    f.write_text('\n'.join(best), encoding='utf-8')
    return best


def yahoo_sym(t):
    return t.replace('.', '-')


def fetch_one(t):
    f = BD / f'{yahoo_sym(t)}.csv'
    if f.exists():
        return 'cached', sum(1 for _ in f.open(encoding='utf-8')) - 1
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_sym(t)}"
           f"?period1={P1}&period2={int(time.time())}&interval=1d&events=div%2Csplit")
    for attempt in range(4):
        try:
            resp = requests.get(url, headers=UA, timeout=60)
            if resp.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            if resp.status_code == 404:
                return 'notfound', 0
            resp.raise_for_status()
            res = resp.json()['chart']['result'][0]
            break
        except Exception as e:  # noqa
            if attempt == 3:
                return f'error:{type(e).__name__}', 0
            time.sleep(3)
    else:
        return 'error:429', 0
    off = res['meta'].get('gmtoffset', -18000)
    ts = res.get('timestamp') or []
    q = res['indicators']['quote'][0].get('close') or []
    adj = (res['indicators'].get('adjclose', [{}])[0].get('adjclose')) or q
    by_date = {}
    for ts_, c, a in zip(ts, q, adj):
        if c is None or a is None:
            continue
        by_date[dt.datetime.fromtimestamp(ts_ + off, dt.timezone.utc).date()] = (c, a)
    if len(by_date) < 250:
        return f'short:{len(by_date)}', len(by_date)
    with f.open('w', encoding='utf-8', newline='') as fh:
        fh.write('date,close,adj\n')
        for d in sorted(by_date):
            fh.write(f"{d.isoformat()},{by_date[d][0]:.6f},{by_date[d][1]:.6f}\n")
    return 'ok', len(by_date)


def main():
    spx, ndx = wiki_tickers('spx'), wiki_tickers('ndx')
    allt = sorted(set(spx) | set(ndx))
    print(f'S&P500 {len(spx)} · NDX100 {len(ndx)} · 합집합 {len(allt)}', flush=True)
    log = {}
    t0 = time.time()
    for i, t in enumerate(allt, 1):
        st, n = fetch_one(t)
        log[t] = {'status': st, 'rows': n}
        if st not in ('ok', 'cached'):
            print(f'  {t}: {st}', flush=True)
        if st == 'ok':
            time.sleep(0.4)
        if i % 50 == 0:
            print(f'{i}/{len(allt)} {time.time()-t0:.0f}s', flush=True)
    ok = [t for t, v in log.items() if v['status'] in ('ok', 'cached')]
    bad = {t: v['status'] for t, v in log.items() if v['status'] not in ('ok', 'cached')}
    first = {}
    for t in ok:
        with (BD / f'{yahoo_sym(t)}.csv').open(encoding='utf-8') as fh:
            next(fh)
            first[t] = fh.readline().split(',')[0]
    out = {'generated': dt.datetime.now().isoformat(timespec='minutes'), 'spx': spx, 'ndx': ndx,
           'n_spx': len(spx), 'n_ndx': len(ndx), 'n_union': len(allt), 'ok': len(ok), 'failed': bad, 'first_date': first}
    (BD / 'fetch_log.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'완료 성공 {len(ok)} 실패 {len(bad)} {time.time()-t0:.0f}s')
    print('실패:', bad)


if __name__ == '__main__':
    main()
