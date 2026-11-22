# -*- coding: utf-8 -*-
"""5단계. 조기 복귀 가설 — 매도 조건 불변, 되사는 시점만 앞당김 -> STAGE5_EARLY_REENTRY.md

신호 정의 (모두 신호 지수 종가 ^GSPC/^NDX 기준, MA leg 와 동일 데이터)
  R10      : 방어 중 저점 대비 종가 +10% (발동 뒤 그 저점보다 낮은 신저점이 나와야 재무장)
  GCs/l    : 단기 MA(5·10·20) 가 장기 MA(50·100·200) 를 상향 돌파 (단기<장기 9개)
칸 = 매도 후 경과(달력일 ≤30 / 31~182 / >182) × 매도가(매도 체결일 지수 종가) 대비 낙폭(≤15 / 15~30 / >30%)
결과 = 데드캣(신호 뒤 그 방어 안에서 신호 시점 저점보다 낮은 신저점) / 진짜(데드캣 아님 & 체결가 < 기존 룰 복귀가) / 비쌈(나머지)
룰화 = 진짜 비율 ≥70% & 건수 ≥3 인 칸에서만 조기 복귀. 매수 전량 / 3분할(신호 1/3, 신호가 +5% 1/3, +10% 1/3, 기존 복귀조건 충족 시 잔여 전량)
재매도 I = 기존 엔진 의미: 기존 상태기계가 방어 해제 → 다시 방어 진입하는 새 사건에서만 매도 (판정용 기본)
재매도 II = 조기 복귀일부터 MA(종가<MA200) 15일 / HY 원조건 5일 연속을 새로 세어 충족 시 매도 (민감도)
"""
import datetime as dt
import json
from mahy_lib import *

A, hd, hv, sig = load_all()
D = dt.date
WIN = {'2000': (D(2000, 1, 1), D(2003, 12, 31)), '2008': (D(2007, 1, 1), D(2009, 12, 31)), '2022': (D(2022, 1, 1), D(2023, 12, 31))}
ASSETS = [('SPY', D(1997, 7, 1)), ('QQQ', D(1999, 4, 1))]
SHORTS, LONGS = (5, 10, 20), (50, 100, 200)
SIGDEFS = ['R10'] + [f"GC{s}/{l}" for s in SHORTS for l in LONGS]
EB = ['≤1개월', '1~6개월', '>6개월']
DB = ['≤15%', '15~30%', '>30%']
DEADCAT = [('2001-01', D(2001, 1, 1), D(2001, 1, 31)), ('2001-04', D(2001, 4, 1), D(2001, 5, 31)), ('2001-10~2002-03', D(2001, 10, 1), D(2002, 3, 31))]


def ebin(days):
    return 0 if days <= 30 else (1 if days <= 182 else 2)


def dbin(dd):
    d = -dd
    return 0 if d <= 0.15 else (1 if d <= 0.30 else 2)


def prep(sym, start):
    idx_dates, idx_close = sig_for(sig, sym)
    daily = build_daily(A[sym], idx_dates, idx_close, hd, hv, start)
    ds = daily['dates']
    ms = ma_states(idx_dates, idx_close)
    hs = hy_states(hd, hv)
    daily['below'] = ffill_lookup({d: v[0] for d, v in ms.items()}, ds, False)
    daily['hy_raw'] = ffill_lookup({d: v[0] for d, v in hs.items()}, ds, False)
    daily['mas'] = {}
    for n in SHORTS + LONGS:
        r = rolling_mean(idx_close, n)
        daily['mas'][n] = ffill_lookup({d: v for d, v in zip(idx_dates, r) if v is not None}, ds, None)
    daily['base_def'] = [m or h for m, h in zip(daily['ma_def'], daily['hy_def'])]
    return daily


class Detector:
    def __init__(self, sigdef, daily):
        self.sd, self.d = sigdef, daily
        self.started = False
        if sigdef != 'R10':
            s, l = sigdef[2:].split('/')
            self.ms, self.ml = daily['mas'][int(s)], daily['mas'][int(l)]

    def start(self, k):
        c = self.d['close'][k]
        self.low, self.fire_low, self.sell_px, self.sell_date, self.started = c, None, c, self.d['dates'][k], True

    def step(self, k):
        """k 종가에서 신호 발생 여부. 발생 시 (elapsed_days, dd, low_at_fire)"""
        c = self.d['close'][k]
        self.low = min(self.low, c)
        fired = False
        if self.sd == 'R10':
            armed = self.fire_low is None or self.low < self.fire_low
            if armed and c >= self.low * 1.10:
                fired = True
        else:
            a, b, a0, b0 = self.ms[k], self.ml[k], self.ms[k - 1], self.ml[k - 1]
            if None not in (a, b, a0, b0) and a > b and a0 <= b0:
                fired = True
        if not fired:
            return None
        self.fire_low = self.low
        return (self.d['dates'][k] - self.sell_date).days, c / self.sell_px - 1, self.low


# ---------------------------------------------------------------- A. 사건 목록
def episodes_baseline(daily):
    """기존 룰 방어 에피소드 [(i0 매도 체결 idx, i1 재매수 체결 idx or None)]"""
    bd = daily['base_def']
    eps, i0 = [], None
    for k in range(1, len(bd)):
        if bd[k - 1] and not bd[k - 2 if k >= 2 else 0]:
            pass
    # 체결 = 신호 다음 날: 상태 전환 k-1 -> 체결 k
    state = bd[0]
    for k in range(1, len(bd)):
        if bd[k - 1] != state:
            state = bd[k - 1]
            if state:
                i0 = k
            else:
                eps.append((i0, k))
                i0 = None
    if i0 is not None:
        eps.append((i0, None))
    return eps


def list_events(daily, sigdef):
    ds, close, adj = daily['dates'], daily['close'], daily['adj']
    out = []
    for i0, i1 in episodes_baseline(daily):
        end = i1 if i1 is not None else len(ds)
        det = Detector(sigdef, daily)
        det.start(i0)
        for k in range(i0 + 1, end - 1):           # 체결 k+1 <= end-1 (기존 복귀 체결 전)
            r = det.step(k)
            if r is None:
                continue
            el, dd, low = r
            future_low = min(close[k + 1:end]) if k + 1 < end else close[k]
            dead = future_low < low
            if i1 is None:
                verdict = '진행중'
            elif dead:
                verdict = '데드캣'
            elif adj[k + 1] < adj[i1]:
                verdict = '진짜'
            else:
                verdict = '비쌈'
            out.append({'ep': ds[i0], 'date': ds[k], 'el': el, 'dd': dd, 'px': close[k], 'exec': adj[k + 1],
                        'base_px': adj[i1] if i1 else None, 'verdict': verdict, 'cell': (ebin(el), dbin(dd))})
    return out


def cell_table(events):
    cells = {}
    for e in events:
        if e['verdict'] == '진행중':
            continue
        c = cells.setdefault(e['cell'], [0, 0])
        c[0] += 1
        c[1] += (e['verdict'] == '진짜')
    return cells


def ok_cells(cells):
    return {c for c, (n, t) in cells.items() if n >= 3 and t / n >= 0.70}


# ---------------------------------------------------------------- C. 시뮬레이션
def simulate_early(daily, sigdef, oks, mode, resell):
    ds, close, adj, bd = daily['dates'], daily['close'], daily['adj'], daily['base_def']
    n = len(ds)
    exp = [0.0] * n
    det = Detector(sigdef, daily)
    phase = 'defense' if bd[0] else 'boost'
    pending = 0 if bd[0] else None
    tranches, sig_px, cb, ch = 0, None, 0, 0
    events, cur = [], None
    for k in range(n):
        if pending is not None and k == pending:
            det.start(k)
            pending = None
        if phase == 'boost':
            if bd[k]:
                phase, pending, target = 'defense', k + 1, 0.0
            else:
                target = 1.0
        elif phase == 'defense':
            if not bd[k]:
                phase, target = 'boost', 1.0
            else:
                target = 0.0
                if det.started and pending is None:
                    r = det.step(k)
                    if r is not None and (ebin(r[0]), dbin(r[1])) in oks:
                        phase, sig_px = 'override', close[k]
                        tranches = 3 if mode == '전량' else 1
                        cb = ch = 0
                        target = tranches / 3
                        cur = {'sig_date': ds[k], 'entry_k': k + 1, 'exit_k': None, 'kind': None}
                        events.append(cur)
        else:  # override
            if not bd[k]:
                phase, target = 'boost', 1.0
                cur['exit_k'], cur['kind'] = k + 1, '자연 복귀(기존 복귀조건)'
            else:
                resold = False
                if resell == 'II':
                    cb = cb + 1 if daily['below'][k] else 0
                    ch = ch + 1 if daily['hy_raw'][k] else 0
                    if cb >= MA_CONFIRM or ch >= HY_NE:
                        resold = True
                if resold:
                    phase, pending, target = 'defense', k + 1, 0.0
                    cur['exit_k'], cur['kind'] = k + 1, '재매도(II)'
                else:
                    if mode == '3분할':
                        while tranches < 3 and close[k] >= sig_px * (1 + 0.05 * tranches):
                            tranches += 1
                    target = tranches / 3
        exp[k] = target
    for e in events:
        if e['exit_k'] is None:
            e['exit_k'], e['kind'] = n - 1, '진행중'
        if e['entry_k'] >= n:
            e['entry_k'] = n - 1
    eq, tr = simulate(ds, adj, exp)
    return eq, tr, events


def neighbors(sigdef):
    if sigdef == 'R10':
        return []
    s, l = sigdef[2:].split('/')
    s, l = int(s), int(l)
    out = []
    si, li = SHORTS.index(s), LONGS.index(l)
    for j in (si - 1, si + 1):
        if 0 <= j < 3:
            out.append(f"GC{SHORTS[j]}/{l}")
    for j in (li - 1, li + 1):
        if 0 <= j < 3:
            out.append(f"GC{s}/{LONGS[j]}")
    return out


# ---------------------------------------------------------------- 실행
L = ['# 5단계. 조기 복귀 가설 — 매도 조건 불변, 되사는 시점만 앞당김', '',
     '**⚠️ 인샘플: B 의 확률표를 만든 사건(기존 룰 방어 에피소드 전부)으로 C 의 성적을 잰다. 칸 선택 자체가 결과를 본 뒤의 선택이므로 C 의 수치는 상한값이다. 교차 적용(SPY 칸 → QQQ) 한 줄을 별도 제시.**', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · SPY 1997-07~ · QQQ 1999-04~ · 데이터 끝 {A['SPY'].dates[-1]} · 체결 신호 다음 날 종가 · 이자 0 · 비용 0", '',
     '정의 (제가 정한 세부, 임계값은 지시값 그대로):',
     '- 신호·낙폭·저점은 모두 **신호 지수 종가**(^GSPC/^NDX, MA leg 와 같은 데이터). 체결·손익·"진짜" 판정은 자산 수정종가.',
     '- R10: 방어 중 저점 대비 종가 +10%. 한 번 발동하면 그 저점보다 낮은 신저점이 나와야 다시 발동. GC: 단기 MA 가 장기 MA 를 상향 돌파하는 날마다 발동.',
     '- 경과 = 매도 체결일부터 달력일(≤30 / 31~182 / >182). 낙폭 = 신호일 지수 종가 / 매도 체결일 지수 종가 − 1.',
     '- 결과: **데드캣** = 신호 뒤 그 방어 안에서 신호 시점 저점보다 낮은 신저점 발생 / **진짜** = 데드캣 아니고 체결가(수정종가) < 기존 룰 복귀 체결가 / **비쌈** = 나머지. 진짜 비율 = 진짜 ÷ 건수.',
     '- 칸 선택: 진짜 비율 ≥70% & 건수 ≥3. 3분할: 신호 1/3 · 신호일 지수 종가 +5% 에 1/3 · +10% 에 1/3 · 기존 복귀조건 충족 시 잔여 전량.',
     '- **재매도 I (판정 기본)**: 기존 엔진 의미 그대로 — 기존 상태기계(MA 15일·HY 5/20일)가 방어를 해제했다가 다시 방어로 들어가는 새 사건에서만 매도. 조기 복귀 뒤 기존 상태기계가 해제되면 그때부터 평소 룰.',
     '- **재매도 II (민감도)**: 조기 복귀일부터 종가<MA200 15일 연속 또는 HY 원조건 5일 연속을 새로 세어 충족 시 매도, 그 뒤 다시 방어(신호 재탐지).',
     '- 2000·2008·2022 MDD 창 = 3단계와 동일(2000-01~2003-12 · 2007-01~2009-12 · 2022-01~2023-12).', '']

DATA = {}
for sym, start in ASSETS:
    daily = prep(sym, start)
    base_eq, base_tr = simulate(daily['dates'], daily['adj'], [0.0 if b else 1.0 for b in daily['base_def']])
    bm = metrics(daily['dates'], base_eq)
    bw = {k: window_stats(daily['dates'], base_eq, *v) for k, v in WIN.items()}
    ev = {sd: list_events(daily, sd) for sd in SIGDEFS}
    cells = {sd: cell_table(ev[sd]) for sd in SIGDEFS}
    DATA[sym] = {'daily': daily, 'bm': bm, 'bw': bw, 'base_tr': base_tr, 'ev': ev, 'cells': cells, 'oks': {sd: ok_cells(cells[sd]) for sd in SIGDEFS}}
    # 무신호 = 기존 룰 재현 확인
    eq0, _, _ = simulate_early(daily, 'R10', set(), '전량', 'I')
    assert abs(metrics(daily['dates'], eq0)['cagr'] - bm['cagr']) < 1e-12, '기존 룰 재현 실패'

# ---- A
L += ['## A. 사건 목록', '']
for sym, _ in ASSETS:
    d = DATA[sym]
    n_eps = len(episodes_baseline(d['daily']))
    L += [f"### {sym} — 기존 룰 방어 에피소드 {n_eps}회", '']
    for sd in SIGDEFS:
        evs = d['ev'][sd]
        cnt = {v: sum(1 for e in evs if e['verdict'] == v) for v in ('진짜', '데드캣', '비쌈')}
        L += [f"**{sd}** — 신호 {len(evs)}건 (진짜 {cnt['진짜']} · 데드캣 {cnt['데드캣']} · 비쌈 {cnt['비쌈']})", '',
              '| 에피소드(매도 체결) | 신호일 | 경과(일) | 매도가 대비 낙폭 | 신호 시점 지수 | 체결가(수정) | 기존 복귀가(수정) | 결과 | 칸 |', '|---|---|---|---|---|---|---|---|---|']
        for e in evs:
            L.append(f"| {e['ep']} | {e['date']} | {e['el']} | {e['dd']*100:+.1f}% | {e['px']:.0f} | {e['exec']:.2f} | {e['base_px']:.2f} | {e['verdict']} | {EB[e['cell'][0]]} · {DB[e['cell'][1]]} |")
        L.append('')

# ---- B
L += ['## B. 확률표 — 칸 = 건수 / 진짜 비율. 건수 <3 = 표본 부족(판정 미사용). **굵게** = 룰화 칸(≥70% & ≥3)', '']
for sd in SIGDEFS:
    L += [f"### {sd}", '', '| 경과 \\ 낙폭 | ' + ' | '.join(f"SPY {b}" for b in DB) + ' | ' + ' | '.join(f"QQQ {b}" for b in DB) + ' |', '|---|' + '---|' * 6]
    for ei, eb in enumerate(EB):
        row = [eb]
        for sym, _ in ASSETS:
            cells, oks = DATA[sym]['cells'][sd], DATA[sym]['oks'][sd]
            for di in range(3):
                c = cells.get((ei, di))
                if c is None:
                    row.append('0')
                elif c[0] < 3:
                    row.append(f"{c[0]} / 표본 부족")
                else:
                    txt = f"{c[0]} / {c[1]/c[0]*100:.0f}%"
                    row.append(f"**{txt}**" if (ei, di) in oks else txt)
        L.append('| ' + ' | '.join(row) + ' |')
    L.append('')

# ---- C
L += ['## C. 룰화 및 성적', '']
HEAD = ('| 룰 | 칸 | CAGR | MDD | Calmar | 매매수 | 최장침수 | 2000 MDD | 2008 MDD | 2022 MDD | ① | ② | ③ |\n'
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|')
RES = {}   # (sym, resell, sd, mode) -> dict
for resell in ('I', 'II'):
    for sym, _ in ASSETS:
        d = DATA[sym]
        ds = d['daily']['dates']
        for sd in SIGDEFS:
            for mode in ('전량', '3분할'):
                oks = d['oks'][sd]
                eq, tr, events = simulate_early(d['daily'], sd, oks, mode, resell)
                m = metrics(ds, eq)
                w = {k: window_stats(ds, eq, *v) for k, v in WIN.items()}
                p1 = m['calmar'] > d['bm']['calmar'] + 1e-12
                p2 = w['2000']['mdd'] >= d['bw']['2000']['mdd'] - 1e-9 and w['2008']['mdd'] >= d['bw']['2008']['mdd'] - 1e-9
                RES[(sym, resell, sd, mode)] = {'m': m, 'w': w, 'tr': tr, 'ev': events, 'p1': p1, 'p2': p2, 'oks': oks}
    # ③
    for sym, _ in ASSETS:
        for sd in SIGDEFS:
            for mode in ('전량', '3분할'):
                r = RES[(sym, resell, sd, mode)]
                if sd == 'R10':
                    r['p3'] = None
                else:
                    r['p3'] = any(RES[(sym, resell, nb, mode)]['p1'] and RES[(sym, resell, nb, mode)]['p2'] for nb in neighbors(sd))


def crow(name, r, d, cells_txt):
    m, w = r['m'], r['w']
    uw = f"{m['uw_years']:.1f}년" + ('(진행중)' if m['uw_ongoing'] else '')
    f = lambda p: '—' if p is None else ('O' if p else 'X')
    return (f"| {name} | {cells_txt} | {m['cagr']*100:.2f}% | {m['mdd']*100:.1f}% | {m['calmar']:.2f} | {len(r['tr'])} | {uw} | "
            f"{w['2000']['mdd']*100:.1f}% | {w['2008']['mdd']*100:.1f}% | {w['2022']['mdd']*100:.1f}% | {f(r['p1'])} | {f(r['p2'])} | {f(r['p3'])} |")


def cells_txt(oks):
    return '없음(=기존 룰)' if not oks else ' · '.join(f"{EB[e]}/{DB[dd]}" for e, dd in sorted(oks))


for resell in ('I', 'II'):
    L += [f"### 재매도 {resell} {'(판정 기본)' if resell == 'I' else '(민감도)'}", '']
    for sym, _ in ASSETS:
        d = DATA[sym]
        L += [f"**{sym}**", '', HEAD]
        bm, bw = d['bm'], d['bw']
        L.append(f"| 기존 룰 | — | {bm['cagr']*100:.2f}% | {bm['mdd']*100:.1f}% | {bm['calmar']:.2f} | {len(d['base_tr'])} | {bm['uw_years']:.1f}년 | "
                 f"{bw['2000']['mdd']*100:.1f}% | {bw['2008']['mdd']*100:.1f}% | {bw['2022']['mdd']*100:.1f}% | 기준 | 기준 | 기준 |")
        for sd in SIGDEFS:
            for mode in ('전량', '3분할'):
                r = RES[(sym, resell, sd, mode)]
                L.append(crow(f"{sd} {mode}", r, d, cells_txt(r['oks'])))
        L.append('')

# 교차 적용: SPY 칸 -> QQQ (재매도 I)
L += ['### 교차 적용 — SPY 에서 고른 칸을 QQQ 에 적용 (재매도 I)', '', HEAD]
dq = DATA['QQQ']
bm, bw = dq['bm'], dq['bw']
L.append(f"| QQQ 기존 룰 | — | {bm['cagr']*100:.2f}% | {bm['mdd']*100:.1f}% | {bm['calmar']:.2f} | {len(dq['base_tr'])} | {bm['uw_years']:.1f}년 | "
         f"{bw['2000']['mdd']*100:.1f}% | {bw['2008']['mdd']*100:.1f}% | {bw['2022']['mdd']*100:.1f}% | 기준 | 기준 | 기준 |")
CROSS = {}
for sd in SIGDEFS:
    for mode in ('전량', '3분할'):
        oks = DATA['SPY']['oks'][sd]
        eq, tr, events = simulate_early(dq['daily'], sd, oks, mode, 'I')
        m = metrics(dq['daily']['dates'], eq)
        w = {k: window_stats(dq['daily']['dates'], eq, *v) for k, v in WIN.items()}
        r = {'m': m, 'w': w, 'tr': tr, 'ev': events, 'oks': oks,
             'p1': m['calmar'] > bm['calmar'] + 1e-12,
             'p2': w['2000']['mdd'] >= bw['2000']['mdd'] - 1e-9 and w['2008']['mdd'] >= bw['2008']['mdd'] - 1e-9, 'p3': None}
        CROSS[(sd, mode)] = r
        L.append(crow(f"QQQ ← SPY칸 {sd} {mode}", r, dq, cells_txt(oks)))
L.append('')

# ---- D
L += ['## D. 판정 (재매도 I 기준 · SPY·QQQ 둘 다 ①②③, R10 은 ③ 해당 없음 → ①②)', '', '| 룰 | SPY | QQQ | 교차(SPY칸→QQQ) ①② | 결과 |', '|---|---|---|---|---|']
survivors = []
for sd in SIGDEFS:
    for mode in ('전량', '3분할'):
        flags = {}
        for sym, _ in ASSETS:
            r = RES[(sym, 'I', sd, mode)]
            ps = [r['p1'], r['p2']] + ([] if r['p3'] is None else [r['p3']])
            flags[sym] = (all(ps), ''.join('O' if p else 'X' for p in ps))
        c = CROSS[(sd, mode)]
        ok = flags['SPY'][0] and flags['QQQ'][0]
        if ok:
            survivors.append(f"{sd} {mode}")
        L.append(f"| {sd} {mode} | {flags['SPY'][1]} | {flags['QQQ'][1]} | {''.join('O' if p else 'X' for p in (c['p1'], c['p2']))} | {'**채택 후보**' if ok else '기각'} |")
L.append('')
L.append(f"살아남은 룰: {survivors if survivors else '없음 — 전부 기각'}")
L.append('')

# ---- E
L += ['## E. 함정 체크 — 2000~2002 데드캣 3회(2001-01 · 2001-04~05 · 2001-10~2002-03)에서 각 룰이 물린 횟수 (재매도 I · II 모두)', '',
      '진입 = 조기 복귀 첫 체결(3분할은 첫 1/3) · 청산 = 재매도(II) 또는 자연 복귀 체결 · 손익 = 청산가/진입가 − 1 (수정종가) · 물림 = 손익 < 0', '']
for sym, _ in ASSETS:
    d = DATA[sym]
    ds, adj = d['daily']['dates'], d['daily']['adj']
    L += [f"### {sym}", '', '| 룰 | 재매도 | 데드캣 창 | 신호일 | 진입 체결일 | 진입가 | 청산 | 청산일 | 청산가 | 손익 | 진입~청산 최저 | 물림 |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    tally = {}
    for resell in ('I', 'II'):
        for sd in SIGDEFS:
            for mode in ('전량', '3분할'):
                r = RES[(sym, resell, sd, mode)]
                if not r['oks']:
                    continue
                for e in r['ev']:
                    k0, k1 = e['entry_k'], e['exit_k']
                    if not (D(2000, 3, 1) <= ds[k0] <= D(2003, 6, 30)):
                        continue
                    win = next((nm for nm, a, b in DEADCAT if a <= ds[k0] <= b), '창 밖')
                    pnl = adj[k1] / adj[k0] - 1
                    lo = min(adj[k0:k1 + 1]) / adj[k0] - 1
                    bit = pnl < 0
                    key = (f"{sd} {mode}", resell)
                    tally.setdefault(key, [0, 0])
                    tally[key][0] += 1
                    tally[key][1] += bit
                    L.append(f"| {sd} {mode} | {resell} | {win} | {e['sig_date']} | {ds[k0]} | {adj[k0]:.2f} | {e['kind']} | {ds[k1]} | {adj[k1]:.2f} | {pnl*100:+.1f}% | {lo*100:.1f}% | {'물림' if bit else '—'} |")
    L += ['', '| 룰 | 재매도 | 2000-03~2003-06 조기 진입 | 물림 |', '|---|---|---|---|']
    for (name, resell), (n, b) in sorted(tally.items()):
        L.append(f"| {name} | {resell} | {n} | {b} |")
    if not tally:
        L.append('| (룰화 칸 없음) | | | |')
    L.append('')

L += ['## 결론', '', '(표를 보고 작성)', '']
write_md(BASE / 'STAGE5_EARLY_REENTRY.md', L)
json.dump({'survivors': survivors}, open(BASE / 'stage5_result.json', 'w'), indent=1)
