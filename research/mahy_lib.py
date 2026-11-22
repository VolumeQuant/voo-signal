# -*- coding: utf-8 -*-
"""MA200+HY 전략 연구용 공통 라이브러리 (순수 Python, 외부 의존 = requests 만).

데이터
  - 가격: Yahoo Finance v8 chart API (yfinance 가 쓰는 동일 엔드포인트) 수정종가(adjclose).
          research/data/<sym>.csv 에 캐시. 지수(^GSPC, ^NDX)는 adjclose == close.
  - HY-OAS: ../hy_history.csv (1996-12-31~) + FRED 공개 CSV 최근분 병합 -> research/data/hy_merged.csv
            (원본 hy_history.csv 는 건드리지 않음)
신호 (voo_signal.py 와 동일)
  - MA leg: 지수 종가 < 200일 이평, 15일 연속 진입 / 위에서 15일 연속 복귀
  - HY leg: HY - 126일 최저 >= 1.0 AND HY > 20일 전, 5일 연속 진입 / 해소 20일 연속 복귀
체결
  - 신호는 종가 확정(t), 매매는 다음 거래일 종가(t+1). 현금 이자 0. 비용 0 (옵션: 왕복 0.1%).
"""
import csv
import io
import math
import subprocess
import sys
import time
import datetime as dt
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
HY_SRC = BASE.parent / 'hy_history.csv'
FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

MA_PERIOD, MA_CONFIRM = 200, 15
HY_MARGIN, HY_TROUGH_WIN, HY_MOM_LAG, HY_NE, HY_NX = 1.0, 126, 20, 5, 20

SIGNAL_INDEX = {'SPY': '^GSPC', 'VOO': '^GSPC', 'QQQ': '^NDX', 'QQQM': '^NDX',
                'QLD': '^NDX', 'TQQQ': '^NDX'}


# ---------------------------------------------------------------- 데이터
def _write_csv(path, header, rows):
    DATA.mkdir(exist_ok=True)
    tmp = path.with_suffix('.tmp')
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    tmp.replace(path)


def _read_csv(path):
    with open(path, encoding='utf-8') as f:
        r = csv.reader(f)
        header = next(r)
        rows = list(r)
    return header, rows


def fetch_yahoo(sym, force=False):
    """-> (dates[list[date]], close[list[float]], adj[list[float]])"""
    f = DATA / f"{sym.replace('^', '_')}.csv"
    if f.exists() and not force:
        _, rows = _read_csv(f)
        return ([dt.date.fromisoformat(r[0]) for r in rows],
                [float(r[1]) for r in rows], [float(r[2]) for r in rows])
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
           f"?period1=0&period2={int(time.time())}&interval=1d&events=div%2Csplit")
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=UA, timeout=90)
            resp.raise_for_status()
            res = resp.json()['chart']['result'][0]
            break
        except Exception as e:  # noqa
            if attempt == 2:
                raise
            time.sleep(3)
    off = res['meta'].get('gmtoffset', -18000)
    ts = res['timestamp']
    q = res['indicators']['quote'][0]['close']
    adj = res['indicators'].get('adjclose', [{}])[0].get('adjclose') or q
    by_date = {}
    for t, c, a in zip(ts, q, adj):
        if c is None or a is None:
            continue
        d = (dt.datetime.fromtimestamp(t + off, dt.timezone.utc)).date()
        by_date[d] = (c, a)
    dates = sorted(by_date)
    rows = [(d.isoformat(), f"{by_date[d][0]:.6f}", f"{by_date[d][1]:.6f}") for d in dates]
    _write_csv(f, ['date', 'close', 'adj'], rows)
    return dates, [by_date[d][0] for d in dates], [by_date[d][1] for d in dates]


def fetch_hy(force=False):
    """-> (dates, hy). 원본 hy_history.csv + FRED 최근분 병합본을 data/hy_merged.csv 에 저장."""
    f = DATA / 'hy_merged.csv'
    if f.exists() and not force:
        _, rows = _read_csv(f)
        return [dt.date.fromisoformat(r[0]) for r in rows], [float(r[1]) for r in rows]
    _, rows = _read_csv(HY_SRC)
    hist = {dt.date.fromisoformat(r[0]): float(r[1]) for r in rows if r[1] not in ('', '.')}
    recent = {}
    try:
        curl = 'curl.exe' if sys.platform == 'win32' else 'curl'
        p = subprocess.run([curl, '-s', '-m', '120', FRED_URL], capture_output=True, text=True, timeout=150)
        if p.returncode == 0 and p.stdout.startswith('observation_date'):
            for r in csv.reader(io.StringIO(p.stdout)):
                if r[0] == 'observation_date' or r[1] in ('', '.'):
                    continue
                recent[dt.date.fromisoformat(r[0])] = float(r[1])
    except Exception as e:  # noqa
        print(f"WARN FRED fetch failed: {e}")
    merged = dict(hist)
    merged.update(recent)
    dates = sorted(merged)
    _write_csv(f, ['date', 'hy'], [(d.isoformat(), f"{merged[d]:.2f}") for d in dates])
    return dates, [merged[d] for d in dates]


# ---------------------------------------------------------------- 신호
def confirm_asym(raw, ne, nx):
    state, sd, sb = False, 0, 0
    out = []
    for d in raw:
        sd = sd + 1 if d else 0
        sb = 0 if d else sb + 1
        if not state and sd >= ne:
            state = True
        elif state and sb >= nx:
            state = False
        out.append(state)
    return out


def rolling_mean(vals, n):
    out = [None] * len(vals)
    s = 0.0
    for i, v in enumerate(vals):
        s += v
        if i >= n:
            s -= vals[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def rolling_min(vals, n):
    out = [None] * len(vals)
    for i in range(n - 1, len(vals)):
        out[i] = min(vals[i - n + 1:i + 1])
    return out


def ma_states(idx_dates, idx_close, period=MA_PERIOD, confirm=MA_CONFIRM, hysteresis=True):
    """-> dict date -> (below(bool), state(bool), close, ma). hysteresis=False 면 단순 MA200(확인 없음)."""
    ma = rolling_mean(idx_close, period)
    ds, below = [], []
    for d, c, m in zip(idx_dates, idx_close, ma):
        if m is None:
            continue
        ds.append(d)
        below.append(c < m)
    states = confirm_asym(below, confirm, confirm) if hysteresis else below
    mad = dict(zip(idx_dates, ma))
    cl = dict(zip(idx_dates, idx_close))
    return {d: (b, s, cl[d], mad[d]) for d, b, s in zip(ds, below, states)}


def hy_states(hy_dates, hy_vals, margin=HY_MARGIN, win=HY_TROUGH_WIN, lag=HY_MOM_LAG, ne=HY_NE, nx=HY_NX):
    trough = rolling_min(hy_vals, win)
    raw = []
    for i, (v, tr) in enumerate(zip(hy_vals, trough)):
        if tr is None or i < lag:
            raw.append(False)
        else:
            raw.append((v - tr) >= margin and v > hy_vals[i - lag])
    states = confirm_asym(raw, ne, nx)
    return {d: (r, s, v, t) for d, r, s, v, t in zip(hy_dates, raw, states, hy_vals, trough)}


def ffill_lookup(src_map, target_dates, default=None):
    """src_map: date->value (정렬 가능). target 날짜별 '그 날 이하 최근' 값."""
    keys = sorted(src_map)
    out = []
    j = -1
    for d in target_dates:
        while j + 1 < len(keys) and keys[j + 1] <= d:
            j += 1
        out.append(src_map[keys[j]] if j >= 0 else default)
    return out


# ---------------------------------------------------------------- 백테스트
class Asset:
    def __init__(self, sym, dates, close, adj):
        self.sym, self.dates, self.close, self.adj = sym, dates, close, adj

    def slice(self, start, end=None):
        i0 = next(i for i, d in enumerate(self.dates) if d >= start)
        i1 = len(self.dates) if end is None else next((i for i, d in enumerate(self.dates) if d > end), len(self.dates))
        return self.dates[i0:i1], self.adj[i0:i1]


def exposure_baseline(ma_def, hy_def, **_):
    """기존 룰: 방어(0) / 공격(1)"""
    return [0.0 if (m or h) else 1.0 for m, h in zip(ma_def, hy_def)]


def exposure_hy_retrace(ma_def, hy_def, hy, X=None, **_):
    """(a) 방어 중 HY 가 방어기간 고점 대비 X% 되돌리면 가격 무관 전량 복귀.
    복귀 뒤엔 기존 복귀조건(ma_def, hy_def 모두 False) 이 자연 충족될 때까지 보유 유지(재방어 없음)."""
    out, in_def, peak, override = [], False, None, False
    for m, h, v in zip(ma_def, hy_def, hy):
        d = m or h
        if d and not in_def:
            in_def, peak, override = True, v, False
        elif not d and in_def:
            in_def, peak, override = False, None, False
        if in_def:
            peak = max(peak, v) if v is not None else peak
            if not override and v is not None and peak and v <= peak * (1 - X / 100.0):
                override = True
        out.append(1.0 if (not in_def or override) else 0.0)
    return out


def exposure_ma_gap(ma_def, hy_def, close, ma, Y=None, **_):
    """(b) 방어 중 지수 종가 <= MA200*(1-Y%) 이면 50% 복귀(래치), 기존 복귀조건 충족 시 100%."""
    out, in_def, half = [], False, False
    for m, h, c, mv in zip(ma_def, hy_def, close, ma):
        d = m or h
        if d and not in_def:
            in_def, half = True, False
        elif not d and in_def:
            in_def, half = False, False
        if in_def and not half and c is not None and mv is not None and c <= mv * (1 - Y / 100.0):
            half = True
        out.append(1.0 if not in_def else (0.5 if half else 0.0))
    return out


def build_daily(asset, idx_dates, idx_close, hy_dates, hy_vals, start, end=None, hysteresis=True):
    """자산 거래일 기준으로 정렬된 일별 입력 dict."""
    ds, adj = asset.slice(start, end)
    ms = ma_states(idx_dates, idx_close, hysteresis=hysteresis)
    hs = hy_states(hy_dates, hy_vals)
    ma_def = ffill_lookup({d: v[1] for d, v in ms.items()}, ds, False)
    hy_def = ffill_lookup({d: v[1] for d, v in hs.items()}, ds, False)
    close = ffill_lookup({d: v[2] for d, v in ms.items()}, ds, None)
    ma = ffill_lookup({d: v[3] for d, v in ms.items()}, ds, None)
    hy = ffill_lookup({d: v[2] for d, v in hs.items()}, ds, None)
    return {'dates': ds, 'adj': adj, 'ma_def': ma_def, 'hy_def': hy_def, 'close': close, 'ma': ma, 'hy': hy}


def simulate(dates, adj, exposure, cost_rt=0.0, cash_daily=None):
    """exposure[t] = t 종가 확정 신호가 요구하는 목표 비중. 체결 t+1 종가 -> t+2 수익률부터 반영.
    -> equity(list), trades(list of (date, from, to, price))"""
    n = len(dates)
    eq = [1.0] * n
    trades = []
    held = exposure[0]          # 시작 시점 보유 비중 = 첫날 신호
    target_prev = held
    side_cost = cost_rt / 2.0
    for k in range(1, n):
        r = adj[k] / adj[k - 1] - 1.0
        cr = cash_daily[k] if cash_daily else 0.0
        eq[k] = eq[k - 1] * (1 + held * r + (1 - held) * cr)
        target = exposure[k - 1]        # 어제 종가 신호 -> 오늘 종가 체결
        if target != held:
            eq[k] *= (1 - abs(target - held) * side_cost)
            trades.append((dates[k], held, target, adj[k]))
            held = target
    return eq, trades


def metrics(dates, eq):
    years = (dates[-1] - dates[0]).days / 365.25
    cagr = (eq[-1] / eq[0]) ** (1 / years) - 1
    peak, peak_date, mdd, longest, longest_span = eq[0], dates[0], 0.0, 0, None
    for d, v in zip(dates, eq):
        if v >= peak:
            dur = (d - peak_date).days
            if dur > longest:
                longest, longest_span = dur, (peak_date, d)
            peak, peak_date = v, d
        else:
            dd = v / peak - 1
            if dd < mdd:
                mdd = dd
    ongoing = False
    dur = (dates[-1] - peak_date).days
    if dur > longest:
        longest, longest_span, ongoing = dur, (peak_date, dates[-1]), True
    return {'cagr': cagr, 'mdd': mdd, 'calmar': (cagr / abs(mdd)) if mdd < 0 else float('inf'),
            'uw_years': longest / 365.25, 'uw_span': longest_span, 'uw_ongoing': ongoing,
            'years': years, 'total': eq[-1] / eq[0] - 1}


def window_stats(dates, eq, w0, w1):
    """구간 [w0,w1] 안 전략 수익률과 (전 구간 러닝피크 기준) 구간 내 최대낙폭."""
    peak = eq[0]
    i0 = i1 = None
    mdd = 0.0
    for i, (d, v) in enumerate(zip(dates, eq)):
        if d < w0:
            peak = max(peak, v)
            continue
        if d > w1:
            break
        if i0 is None:
            i0 = i - 1 if i > 0 else i
        i1 = i
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    if i0 is None or i1 is None:
        return None
    return {'ret': eq[i1] / eq[i0] - 1, 'mdd': mdd, 'days': i1 - i0}


def n_round_trips(trades):
    """1.0 -> <1.0 전환 횟수(방어 진입 건수)"""
    return sum(1 for _, a, b, _ in trades if a >= 1.0 and b < 1.0)


def fmt_row(name, m, trades, cost_m=None):
    uw = f"{m['uw_years']:.1f}년" + ('(진행중)' if m['uw_ongoing'] else '')
    cost = f" | {cost_m['cagr']*100:.2f}% / {cost_m['mdd']*100:.1f}% / {cost_m['calmar']:.2f}" if cost_m else ''
    return (f"| {name} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | "
            f"{len(trades)} ({n_round_trips(trades)}) | {uw}{cost} |")


TABLE_HEAD = ("| 전략 | CAGR | MDD | Calmar | 매매수(방어회수) | 최장침수 | 왕복0.1%: CAGR / MDD / Calmar |\n"
              "|---|---|---|---|---|---|---|")


def run_rule(asset, sig, hy_dates, hy_vals, start, end=None, exposure_fn=exposure_baseline,
             hysteresis=True, cost_rt=0.0, cash_daily_map=None, **kw):
    """편의 함수: 자산 + 신호 지수(dates, close) -> (daily, exposure, eq, trades, metrics)"""
    daily = build_daily(asset, sig[0], sig[1], hy_dates, hy_vals, start, end, hysteresis=hysteresis)
    exp = exposure_fn(**daily, **kw)
    cash = ffill_lookup(cash_daily_map, daily['dates'], 0.0) if cash_daily_map else None
    eq, tr = simulate(daily['dates'], daily['adj'], exp, cost_rt=cost_rt, cash_daily=cash)
    return daily, exp, eq, tr, metrics(daily['dates'], eq)


def buy_hold(asset, start, end=None):
    ds, adj = asset.slice(start, end)
    eq = [a / adj[0] for a in adj]
    return ds, eq, metrics(ds, eq)


ALL_SYMS = ['SPY', 'QQQ', 'QLD', 'TQQQ', 'VOO', '^GSPC', '^NDX', '^IRX']


def load_all():
    A = {}
    for s in ALL_SYMS:
        d, c, a = fetch_yahoo(s)
        A[s] = Asset(s, d, c, a)
    hd, hv = fetch_hy()
    sig = {'^GSPC': (A['^GSPC'].dates, A['^GSPC'].close), '^NDX': (A['^NDX'].dates, A['^NDX'].close)}
    return A, hd, hv, sig


def sig_for(sig, sym):
    return sig[SIGNAL_INDEX[sym]]


def exposure_ma_only(ma_def, **_):
    return [0.0 if m else 1.0 for m in ma_def]


def exposure_always(ma_def, **_):
    return [1.0 for _ in ma_def]


def build_portfolio(A, sig, hd, hv, legs, start, end=None, exposure_fn=exposure_baseline,
                    rebalance='monthly', cost_rt=0.0, cash_daily_map=None, **kw):
    """legs = [(sym, weight), ...]. 슬리브별 자기 지수 신호. 공통 거래일 교집합."""
    dailies = []
    for sym, w in legs:
        d = build_daily(A[sym], *sig_for(sig, sym), hd, hv, start, end)
        dailies.append((sym, w, d, exposure_fn(**d, **kw)))
    common = set(dailies[0][2]['dates'])
    for _, _, d, _ in dailies[1:]:
        common &= set(d['dates'])
    dates = sorted(common)
    sleeves, weights = [], []
    for sym, w, d, exp in dailies:
        pos = {dd: i for i, dd in enumerate(d['dates'])}
        idx = [pos[dd] for dd in dates]
        sleeves.append((dates, [d['adj'][i] for i in idx], [exp[i] for i in idx]))
        weights.append(w)
    cash = ffill_lookup(cash_daily_map, dates, 0.0) if cash_daily_map else None
    eq, tr = portfolio(sleeves, weights, rebalance=rebalance, cost_rt=cost_rt, cash_daily=cash)
    return dates, eq, tr, metrics(dates, eq)


def write_md(path, lines):
    Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f"-> {path}")


def portfolio(sleeves, weights, rebalance='monthly', cost_rt=0.0, cash_daily=None):
    """sleeves: list of (dates, adj, exposure) 같은 날짜축. weights: list. rebalance: None|'monthly'|'annual'.
    각 슬리브는 자기 신호대로 자산/현금 전환. 리밸런스 = 슬리브 평가액을 목표비중으로 재배분. cash_daily = 현금 일수익(기본 0)."""
    dates = sleeves[0][0]
    n = len(dates)
    vals = [w for w in weights]
    held = [s[2][0] for s in sleeves]
    eq = [1.0] * n
    trades = []
    side_cost = cost_rt / 2.0
    for k in range(1, n):
        tot = 0.0
        cr = cash_daily[k] if cash_daily else 0.0
        for i, (ds, adj, exp) in enumerate(sleeves):
            r = adj[k] / adj[k - 1] - 1
            vals[i] *= (1 + held[i] * r + (1 - held[i]) * cr)
            tgt = exp[k - 1]
            if tgt != held[i]:
                vals[i] *= (1 - abs(tgt - held[i]) * side_cost)
                trades.append((dates[k], i, held[i], tgt))
                held[i] = tgt
            tot += vals[i]
        d = dates[k]
        do_rb = (rebalance == 'monthly' and d.month != dates[k - 1].month) or \
                (rebalance == 'annual' and d.year != dates[k - 1].year)
        if do_rb:
            vals = [tot * w for w in weights]
        eq[k] = tot
    return eq, trades
