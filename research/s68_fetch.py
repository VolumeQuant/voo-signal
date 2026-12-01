# -*- coding: utf-8 -*-
"""68단계 자료 받기 — ALFRED 빈티지(처음 발표값 · 발표일) + FRED 현재값. 키 필요 없음(공개 CSV). 결과 research/data/s68/.
사용: py -3.11 -B s68_fetch.py"""
import re
import subprocess
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'data' / 's68'
OUT.mkdir(parents=True, exist_ok=True)
ALF = ['UNRATE', 'CPILFESL', 'GACDFSA066MSFRBPHI', 'USALOLITOAASTSAM']
FRED = ['UNRATE', 'CPILFESL', 'GACDFSA066MSFRBPHI', 'USALOLITOAASTSAM', 'DFEDTAR', 'DFEDTARU', 'T10Y3M']
V0 = '1998-01-01'


def get(url, tries=4):
    for k in range(tries):
        try:
            r = subprocess.run(['curl', '-s', '-f', '-m', '120', url], capture_output=True, check=True)   # FRED 는 파이썬 urllib 를 막아 curl 사용
            return r.stdout.decode('utf-8')
        except Exception as e:
            print('재시도', k, e)
            time.sleep(3 * (k + 1))
    raise RuntimeError(url)


for s in FRED:
    (OUT / f'fred_{s}.csv').write_text(get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}'), encoding='utf-8')
    print('FRED', s)
for s in ALF:
    vs = re.findall(r'<option value="(\d{4}-\d{2}-\d{2})"', get(f'https://alfred.stlouisfed.org/series/downloaddata?seid={s}'))
    vs = sorted(v for v in set(vs) if v >= V0)
    (OUT / f'alfred_{s}_vintages.txt').write_text('\n'.join(vs), encoding='utf-8')
    cols = {}
    obs = []
    for i in range(0, len(vs), 12):
        ch = vs[i:i + 12]
        txt = get(f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={','.join([s] * len(ch))}&vintage_date={','.join(ch)}")
        lines = txt.strip().splitlines()
        hd = lines[0].split(',')[1:]
        assert len(hd) == len(ch), (s, ch, hd)
        for ln in lines[1:]:
            p = ln.split(',')
            if p[0] not in cols:
                cols[p[0]] = {}
                obs.append(p[0])
            for v, x in zip(ch, p[1:]):
                if x not in ('', '.'):
                    cols[p[0]][v] = x
        time.sleep(0.5)
    obs = sorted(set(obs))
    with open(OUT / f'alfred_{s}.csv', 'w', encoding='utf-8') as f:     # 긴 꼴: 관측월, 빈티지, 값
        f.write('obs,vintage,value\n')
        for o in obs:
            for v in sorted(cols[o]):
                f.write(f'{o},{v},{cols[o][v]}\n')
    print('ALFRED', s, len(vs), '빈티지')
