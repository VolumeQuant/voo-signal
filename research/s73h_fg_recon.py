# -*- coding: utf-8 -*-
"""73단계 공포탐욕 재구성(사용자 지시 2026-12-03): 구성요소를 그날까지의 과거 분위로 바꿔 평균 → 0 ~ 100.
VIX 대 50일 평균(높을수록 공포) · HY 금리차(높을수록 공포) · S&P500 대 125일선(낮을수록 공포) · 주식 대 국채 20일 수익 차(낮을수록 공포 · 국채 = 10년 금리 변화 × 듀레이션 7.5)
· 풋콜 비율 5일 평균(2003 ~ 2019 받은 기간만 · 높을수록 공포). 52주 신고가 · 신저가 비율은 생존 편향 없는 자료를 못 구해 뺌. 구성요소 3개 이상인 날만 값.
검증: 2011 ~ 실제 CNN 과 상관 · 5 미만 · 10 미만 날 일치. 2008-10 ~ 2009-03 일별 표. 사용: py -3.11 -B s73h_fg_recon.py"""
import csv
import math
import datetime as dt
from bisect import bisect_right, insort
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'


def rd(p, col=1, date_fmt=None, skip=1):
    out = []
    for r in list(csv.reader(open(p, encoding='utf-8', errors='ignore')))[skip:]:
        try:
            d = dt.datetime.strptime(r[0].strip(), date_fmt).date() if date_fmt else dt.date.fromisoformat(r[0].strip())
            v = float(r[col])
        except (ValueError, IndexError):
            continue
        out.append((d, v))
    return sorted(dict(out).items())


def rmean(v, n):
    out, s = [], 0.0
    for i, x in enumerate(v):
        s += x
        if i >= n:
            s -= v[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def exp_pct(vals, minn=252):
    srt, out = [], []
    for v in vals:
        if v is None:
            out.append(None)
            continue
        insort(srt, v)
        out.append(None if len(srt) < minn else (bisect_right(srt, v) - 0.5) / len(srt))
    return out


def ff(series, dates):
    ds = [d for d, _ in series]
    out = []
    for d in dates:
        i = bisect_right(ds, d) - 1
        out.append(series[i][1] if i >= 0 else None)
    return out


def build():
    spx = rd(DATA / '_GSPC.csv')
    D_ = [d for d, _ in spx if d >= dt.date(1990, 1, 2)]
    sp = dict(spx)
    s = [sp[d] for d in D_]
    vix = ff(rd(DATA / 's73' / '_VIX.csv'), D_)
    hy = ff(rd(DATA / 'hy_merged.csv'), D_)
    y10 = ff(rd(DATA / 'fred_DGS10.csv'), D_)
    pc = {}
    for f in ('cboe_totalpc_2003_2012.csv', 'cboe_totalpc_2006_2019.csv'):
        for d, v in rd(DATA / f, col=4, date_fmt='%m/%d/%Y', skip=2):
            pc[d] = v
    pcs = sorted(pc.items())
    pcv = [pc.get(d) for d in D_]
    ma125 = rmean(s, 125)
    vm = [v for v in vix]
    vma = [None] * len(D_)
    acc = []
    for i, v in enumerate(vm):
        acc.append(v)
        if len(acc) > 50:
            acc.pop(0)
        if v is not None and len(acc) == 50 and all(x is not None for x in acc):
            vma[i] = sum(acc) / 50
    comp = {
        'vol': [None if (vix[i] is None or vma[i] is None) else -(vix[i] / vma[i] - 1) for i in range(len(D_))],
        'hy': [None if hy[i] is None else -hy[i] for i in range(len(D_))],
        'mom': [None if ma125[i] is None else s[i] / ma125[i] - 1 for i in range(len(D_))],
        'safe': [None if (i < 20 or y10[i] is None or y10[i - 20] is None) else (s[i] / s[i - 20] - 1) - (-7.5 * (y10[i] - y10[i - 20]) / 100) for i in range(len(D_))],
    }
    pc5 = [None] * len(D_)
    for i in range(len(D_)):
        w = [pcv[j] for j in range(max(0, i - 4), i + 1) if pcv[j] is not None]
        if pcv[i] is not None and len(w) >= 3:
            pc5[i] = -sum(w) / len(w)
    comp['pc'] = pc5
    pct = {k: exp_pct(v) for k, v in comp.items()}
    fg = []
    for i in range(len(D_)):
        xs = [pct[k][i] for k in pct if pct[k][i] is not None]
        fg.append(sum(xs) / len(xs) * 100 if len(xs) >= 3 else None)
    return D_, fg, pct, s


def validate(D_, fg):
    cnn = dict((dt.date.fromisoformat(r[0]), float(r[1])) for r in list(csv.reader(open(DATA / 'fear_greed_cnn.csv', encoding='utf-8')))[1:] if r[1])
    rc = dict(zip(D_, fg))
    both = [(cnn[d], rc[d]) for d in sorted(cnn) if rc.get(d) is not None]
    n = len(both)
    mx, my = sum(a for a, _ in both) / n, sum(b for _, b in both) / n
    cov = sum((a - mx) * (b - my) for a, b in both)
    r = cov / math.sqrt(sum((a - mx) ** 2 for a, _ in both) * sum((b - my) ** 2 for _, b in both))
    res = {'n': n, 'r': r}
    for th in (5, 10, 15, 20, 25):
        a = {d for d in cnn if cnn[d] < th and rc.get(d) is not None}
        b = {d for d in cnn if rc.get(d) is not None and rc[d] < th}
        res[th] = (len(a), len(b), len(a & b))
    return res


if __name__ == '__main__':
    D_, fg, pct, s = build()
    v = validate(D_, fg)
    with open(DATA / 's73' / 'fg_recon.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['date', 'fg_recon'] + list(pct))
        for i, d in enumerate(D_):
            w.writerow([d.isoformat(), '' if fg[i] is None else f"{fg[i]:.2f}"] + ['' if pct[k][i] is None else f"{pct[k][i]*100:.1f}" for k in pct])
    first = next(d for d, x in zip(D_, fg) if x is not None)
    print('첫 값', first, '상관', round(v['r'], 3), {k: v[k] for k in (5, 10, 15, 20, 25)})
    lo = sorted(x for x in fg if x is not None)
    print('재구성 분포: 최소', round(lo[0], 1), '1%', round(lo[len(lo) // 100], 1), '5%', round(lo[len(lo) // 20], 1))
