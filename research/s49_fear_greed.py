"""49단계 공포탐욕지수(CNN Fear & Greed) — 1단계 자료.

(가) CNN 공식 graphdata   (나) 2011~ 공개 수집본   (다) 1999~ 근사치(무료 지표만, 과거 252거래일 백분위 평균)
근사치 지표(높을수록 탐욕):
  모멘텀  ^GSPC / 125일 평균 − 1
  변동성  −(VIX / 50일 평균 − 1)
  정크    −(HY OAS − IG OAS)
  안전    ^GSPC 20일 수익률 − 20년 국채 20일 수익률(DGS20 으로 계산: 이자 y/252 − 듀레이션 13 × 금리 변화)
  풋콜    −(CBOE 전체 P/C 5일 평균), 자료 있는 날만(2003-10-17 ~ 2019-10-04)
백분위 = 그날 포함 과거 252거래일 안에서의 순위(0~100). 미래 자료 없음.
"""
import csv, json, math, sys
import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data'
sys.path.insert(0, str(HERE))

WIN = 252
DUR = 13.0


def read_close(name, col='close'):
    with open(DATA / name, encoding='utf-8') as f:
        r = csv.DictReader(f)
        return {D.date.fromisoformat(x['date']): float(x[col]) for x in r if x[col] not in ('', 'nan', 'null')}


def read_kv(name, col):
    with open(DATA / name, encoding='utf-8') as f:
        r = csv.DictReader(f)
        return {D.date.fromisoformat(x['date']): float(x[col]) for x in r if x[col] not in ('', '.', 'nan')}


def read_pc():
    out = {}
    for name in ('cboe_totalpc_2003_2012.csv', 'cboe_totalpc_2006_2019.csv'):
        with open(DATA / name, encoding='utf-8-sig') as f:
            for row in csv.reader(f):
                if len(row) < 5:
                    continue
                try:
                    m, d, y = row[0].strip().split('/')
                    dt = D.date(int(y), int(m), int(d))
                    out[dt] = float(row[4])
                except ValueError:
                    continue
    return out


def official():
    j = json.loads((DATA / 'fg_cnn_official_20200714.json').read_text(encoding='utf-8-sig'))
    out = {}
    for p in j['fear_and_greed_historical']['data']:
        out[D.datetime.fromtimestamp(p['x'] / 1000, D.timezone.utc).date()] = float(p['y'])
    return out


def public():
    with open(DATA / 'fg_public_whit3rabbit_20261120.csv', encoding='utf-8') as f:
        return {D.date.fromisoformat(x['Date']): float(x['Fear Greed']) for x in csv.DictReader(f) if x['Fear Greed'] not in ('', 'nan')}


def ffill(src, days):
    ks = sorted(src)
    out, j, last = [], 0, None
    for d in days:
        while j < len(ks) and ks[j] <= d:
            last = src[ks[j]]
            j += 1
        out.append(last)
    return out


def sma(v, n):
    out, s, q = [None] * len(v), 0.0, []
    for i, x in enumerate(v):
        if x is None:
            q, s = [], 0.0
            continue
        q.append(x)
        s += x
        if len(q) > n:
            s -= q.pop(0)
        if len(q) == n:
            out[i] = s / n
    return out


def pct_rank(v, n=WIN):
    out = [None] * len(v)
    for i in range(len(v)):
        if v[i] is None or i < n - 1:
            continue
        w = v[i - n + 1:i + 1]
        if any(x is None for x in w):
            continue
        lt = sum(1 for x in w if x < v[i])
        eq = sum(1 for x in w if x == v[i])
        out[i] = 100.0 * (lt + 0.5 * (eq - 1)) / (n - 1)
    return out


def build():
    from s24_lib import fred_series
    gs = read_close('_GSPC.csv')
    days = [d for d in sorted(gs) if d >= D.date(1996, 1, 1)]
    vix_d = read_close('_VIX.csv')
    hy = read_kv('hy_merged.csv', 'hy')
    ig = read_kv('ig_history.csv', 'ig')
    gd, gv = fred_series('DGS20')
    if gd is None:
        raise SystemExit('DGS20 받기 실패 — 멈춤')
    g20 = dict(zip(gd, gv))
    pc = read_pc()
    end = min(max(gs), max(vix_d), max(hy), max(ig), max(g20))
    days = [d for d in days if d <= end]
    S = [gs[d] for d in days]
    V = ffill(vix_d, days)
    H = ffill(hy, days)
    I = ffill(ig, days)
    Y = ffill(g20, days)
    ma125, vma50 = sma(S, 125), sma(V, 50)
    mom = [None if m is None else s / m - 1 for s, m in zip(S, ma125)]
    vol = [None if m is None else -(v / m - 1) for v, m in zip(V, vma50)]
    junk = [None if (h is None or g is None) else -(h - g) for h, g in zip(H, I)]
    bret = [None] + [None if (Y[i] is None or Y[i - 1] is None) else Y[i - 1] / 100 / 252 - DUR * (Y[i] - Y[i - 1]) / 100 for i in range(1, len(days))]
    safe = [None] * len(days)
    for i in range(20, len(days)):
        b = bret[i - 19:i + 1]
        if any(x is None for x in b):
            continue
        safe[i] = (S[i] / S[i - 20] - 1) - (math.prod(1 + x for x in b) - 1)
    pcv = [pc.get(d) for d in days]
    pc5 = [None] * len(days)
    for i in range(4, len(days)):
        w = pcv[i - 4:i + 1]
        if all(x is not None for x in w):
            pc5[i] = -sum(w) / 5
    comp = {k: pct_rank(v) for k, v in (('모멘텀', mom), ('변동성', vol), ('정크', junk), ('안전', safe), ('풋콜', pc5))}
    rows = []
    for i, d in enumerate(days):
        core = [comp[k][i] for k in ('모멘텀', '변동성', '정크', '안전')]
        if any(x is None for x in core):
            continue
        parts = core + ([comp['풋콜'][i]] if comp['풋콜'][i] is not None else [])
        rows.append((d, *core, comp['풋콜'][i], sum(parts) / len(parts)))
    tlt = read_close('TLT.csv', 'adj')
    return rows, dict(days=days, bret=bret, tlt=tlt)


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((x - mb) ** 2 for x in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def compare(x, y, lo=None, hi=None):
    ks = sorted(k for k in set(x) & set(y) if (lo is None or k >= lo) and (hi is None or k <= hi))
    a, b = [x[k] for k in ks], [y[k] for k in ks]
    diffs = [abs(p - q) for p, q in zip(a, b)]
    imax = max(range(len(ks)), key=lambda i: diffs[i])
    return dict(n=len(ks), lo=ks[0].isoformat(), hi=ks[-1].isoformat(), r=corr(a, b),
                maxdiff=diffs[imax], maxdiff_day=ks[imax].isoformat(), mae=sum(diffs) / len(diffs))


def step1():
    off, pub = official(), public()
    rows, aux = build()
    ap = {r[0]: r[-1] for r in rows}
    res = dict(
        official=dict(lo=min(off).isoformat(), hi=max(off).isoformat(), n=len(off)),
        public=dict(lo=min(pub).isoformat(), hi=max(pub).isoformat(), n=len(pub)),
        approx=dict(lo=rows[0][0].isoformat(), hi=rows[-1][0].isoformat(), n=len(rows),
                    pc_days=sum(1 for r in rows if r[5] is not None)),
        pub_vs_off=compare(pub, off),
        ap_vs_off=compare(ap, off),
        ap_vs_pub=compare(ap, pub),
        ap_vs_pub_pre2020=compare(ap, pub, hi=D.date(2020, 7, 13)),
    )
    # 국채 수익 근사 점검: DGS20 식 20일 수익 vs TLT 수정종가 20일 수익
    days, bret, tlt = aux['days'], aux['bret'], aux['tlt']
    a, b = [], []
    for i in range(20, len(days)):
        d0, d1 = days[i - 20], days[i]
        w = bret[i - 19:i + 1]
        if d0 in tlt and d1 in tlt and all(x is not None for x in w):
            a.append(math.prod(1 + x for x in w) - 1)
            b.append(tlt[d1] / tlt[d0] - 1)
    res['bond_proxy_vs_tlt'] = dict(n=len(a), r=corr(a, b))
    ex = {}
    for s in ('2000-04-14', '2002-07-23', '2008-10-10', '2011-08-08', '2020-03-16', '2022-06-16'):
        d = D.date.fromisoformat(s)
        r = next((x for x in rows if x[0] == d), None)
        if r:
            ex[s] = dict(모멘텀=r[1], 변동성=r[2], 정크=r[3], 안전=r[4], 풋콜=r[5], 근사=r[6],
                         공개=pub.get(d), 공식=off.get(d))
    res['examples'] = ex
    c0 = D.date(2021, 2, 1)
    offc = {k: v for k, v in off.items() if k >= c0}
    res['off_placeholder50'] = dict(n50=sum(1 for k, v in off.items() if k < c0 and v == 50.0), n=sum(1 for k in off if k < c0))
    res['pub_vs_offclean'] = compare(pub, offc)
    res['ap_vs_offclean'] = compare(ap, offc)
    res['ap_vs_pub_yearly'] = {y: corr([ap[k] for k in sorted(ap) if k in pub and k.year == y], [pub[k] for k in sorted(ap) if k in pub and k.year == y])
                               for y in range(2011, 2027)}
    with open(DATA / 'fg_approx_1999.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['date', 'momentum', 'volatility', 'junk', 'safe', 'putcall', 'approx'])
        for r in rows:
            w.writerow([r[0].isoformat()] + ['' if x is None else f'{x:.2f}' for x in r[1:]])
    return res


if __name__ == '__main__':
    print(json.dumps(step1(), ensure_ascii=False, indent=1, default=str))
