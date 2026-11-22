# -*- coding: utf-8 -*-
"""31단계. HY 발표 시차 비용 — HY leg 만 d 영업일 늦게 본다고 가정(MA leg 시차 없음) -> STAGE31_HY_LAG.md / stage31_result.json
d=0 현행 백테스트 · d=1 지수 T + HY T−1 · d=2 지수 T + HY T−2 · d=3 참고. 룰 · 신호 변경 없음.
FRED 실제 지연은 웹 아카이브 스냅샷(받은 시각 ↔ 마지막 관측일) 표로 따로 판정. 사용: py -3.11 -B stage31_hy_lag.py"""
from s24_lib import *

DS_ = [0, 1, 2, 3]
C1999 = D(1999, 4, 1)
HILITE = {2008: '2008', 2011: '2011', 2015: '2015', 2018: '2018', 2020: '2020', 2022: '2022', 2025: '2025'}
LOW2020 = D(2020, 3, 23)


def hy_lag(d):
    def f(vals, aux):
        st = default_hy(vals, aux)
        return ([False] * d + st[:-d]) if d else st
    return f


RULES = {d: make_rule(f"d={d}", hy=hy_lag(d)) for d in DS_}
RES = {d: evaluate(RULES[d]) for d in DS_}
assert all(RES[0][s]['full0']['calmar'] == current()[s]['full0']['calmar'] for s in SYMS)


def sub(sym, d, start, key='eq0'):
    r = R[sym]
    eq = RES[d][sym][key]
    i0 = next(i for i, x in enumerate(r.ds) if x >= start)
    return metrics(r.ds[i0:], [v / eq[i0] for v in eq[i0:]])


PER = [('기본(SPY 1997-07~ · QQQ 1999-04~)', None), ('공통(1999-04~)', C1999), ('2011-09~', W2011)]
PERF = {}
for d in DS_:
    for s in SYMS:
        for pn, st in PER:
            m0 = RES[d][s]['full0'] if st is None else sub(s, d, st)
            m1 = RES[d][s]['full1'] if st is None else sub(s, d, st, 'eq1')
            PERF[(d, s, pn)] = (strip(m0), strip(m1))
print('성적 완료', elapsed())

# ---------------------------------------------------------------- HY 발 매도 사건 (d=0 기준) ↔ d=1·2·3
EVT = []
for s in SYMS:
    r = R[s]
    ds, adj = r.ds, r.adj
    ctx0 = RES[0][s]['ctx']
    eps = {d: episodes(RES[d][s]['exp']) for d in DS_}
    for a, b in eps[0]:
        if not ctx0['hy_def'][a]:
            continue
        trig = '둘 다' if ctx0['ma_def'][a] else 'HY 단독'
        row = {'sym': s, 'trig': trig, 'by': {}}
        for d in DS_:
            m = next(((a2, b2) for a2, b2 in eps[d] if a - 3 <= a2 <= a + 40 and a2 < b), None)
            if m is None:
                row['by'][d] = None
                continue
            a2, b2 = m
            i_s = min(a2 + 1, len(ds) - 1)
            i_b = min(b2 + 1, len(ds) - 1)
            seg = adj[i_s:i_b + 1]
            low = min(seg)
            row['by'][d] = {'sig': ds[a2], 'sell': ds[i_s], 'sell_px': adj[i_s], 'buy': ds[i_b] if b2 + 1 < len(ds) else None, 'buy_px': adj[i_b], 'open': b2 + 1 >= len(ds),
                            'net': adj[i_b] / adj[i_s] - 1, 'to_low': low / adj[i_s] - 1, 'low_day': ds[i_s + seg.index(low)], 'i_s': i_s, 'i_b': i_b}
        EVT.append(row)
EVT.sort(key=lambda x: (x['by'][0]['sell'], x['sym']))


def tdiff(sym, x, y):
    return y - x


SUMM = {}
for d in DS_[1:]:
    rows = [e for e in EVT if e['by'][0] and e['by'][d]]
    moved = [e for e in rows if e['by'][d]['sell'] != e['by'][0]['sell']]
    SUMM[d] = {'n': len(rows), 'moved': len(moved), 'lost': sum(1 for e in EVT if e['by'][d] is None),
               'sell_px_mean': sum(e['by'][d]['sell_px'] / e['by'][0]['sell_px'] - 1 for e in rows) / len(rows),
               'buy_px_mean': sum(e['by'][d]['buy_px'] / e['by'][0]['buy_px'] - 1 for e in rows) / len(rows),
               'net_mean': sum(e['by'][d]['net'] - e['by'][0]['net'] for e in rows) / len(rows)}

# 2020 예시 표
EX2020 = []
for s in SYMS:
    r = R[s]
    il = r.ds.index(LOW2020)
    for d in DS_:
        e = next((e for e in EVT if e['sym'] == s and e['by'][0]['sell'].year == 2020 and e['by'][0]['sell'].month == 3), None)
        if e is None or e['by'][d] is None:
            continue
        x = e['by'][d]
        hd_ = RES[d][s]['ctx']['hy_def']
        EX2020.append({'sym': s, 'd': d, 'sig': x['sig'], 'sell': x['sell'], 'px': x['sell_px'], 'low': r.adj[il], 'dd': r.adj[il] / x['sell_px'] - 1, 'buy': x['buy'], 'net': x['net']})

# ---------------------------------------------------------------- FRED 실제 지연 (웹 아카이브 스냅샷 · 이번 세션 직접 조회)
SNAP = [  # (스냅샷 UTC, CSV 마지막 관측일) — web.archive.org/web/<ts>id_/https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2
    ('2026-07-16 15:52', '2026-07-15'), ('2026-08-01 08:00', '2026-07-30'), ('2026-08-18 10:15', '2026-08-14'), ('2026-08-28 22:28', '2026-08-27'),
    ('2026-09-17 07:43', '2026-09-15'), ('2026-09-30 08:37', '2026-09-28'), ('2026-10-10 01:12', '2026-10-08'), ('2026-10-10 02:18', '2026-10-08'),
    ('2026-10-10 22:43', '2026-10-08'), ('2026-10-14 11:48', '2026-10-12'), ('2026-10-15 14:31', '2026-10-14'), ('2026-10-17 08:54', '2026-10-15'),
    ('2026-10-26 12:58', '2026-10-22'), ('2026-11-02 10:46', '2026-10-29'), ('2026-11-02 13:56', '2026-10-29'), ('2026-11-05 22:56', '2026-11-04'),
    ('2026-11-09 06:03', '2026-11-05'), ('2026-11-12 04:06', '2026-11-09')]   # 마지막 줄 = 이번 세션 직접 조회
NDX_D = sig['^NDX'][0]
_hy_dates = sorted(hd)


def et(utc):
    t = dt.datetime.strptime(utc, '%Y-%m-%d %H:%M')
    dst = D(t.year, 3, 8) <= t.date() <= D(t.year, 11, 1)          # 2026 서머타임 3/8 ~ 11/1
    return t - dt.timedelta(hours=4 if dst else 5), ('EDT' if dst else 'EST')


SNAPR = []
for utc, last in SNAP:
    t_et, zone = et(utc)
    # 그 시각에 확보된 마지막 지수 종가일(16:00 ET 이후면 당일)
    cut = t_et.date() if t_et.hour >= 16 else t_et.date() - dt.timedelta(days=1)
    idx_last = max(x for x in NDX_D if x <= cut) if cut <= NDX_D[-1] else cut
    while idx_last.weekday() >= 5:
        idx_last -= dt.timedelta(days=1)
    hl = D.fromisoformat(last)
    lag = sum(1 for x in _hy_dates if hl < x <= idx_last) if idx_last <= _hy_dates[-1] else None
    if lag is None:      # 자료 끝 이후(최근) — 평일 수로 셈(미국 채권시장 휴장일 표시)
        k, x = 0, hl
        while x < idx_last:
            x += dt.timedelta(days=1)
            if x.weekday() < 5:
                k += 1
        lag = k
    near = abs((dt.datetime.strptime(utc, '%Y-%m-%d %H:%M').hour * 60 + dt.datetime.strptime(utc, '%Y-%m-%d %H:%M').minute) - (22 * 60 + 37)) <= 30
    SNAPR.append({'utc': utc, 'kst': (dt.datetime.strptime(utc, '%Y-%m-%d %H:%M') + dt.timedelta(hours=9)).strftime('%m-%d %H:%M'), 'et': t_et.strftime('%m-%d %H:%M') + ' ' + zone, 'idx': idx_last, 'hy': hl, 'lag': lag, 'near_bot': near})
LAGS = [x['lag'] for x in SNAPR]
NEAR = [x for x in SNAPR if x['near_bot']]

# ---------------------------------------------------------------- 판정
DC = {}
for d in (1, 2):
    DC[d] = {(s, pn): PERF[(d, s, pn)][0]['calmar'] - PERF[(0, s, pn)][0]['calmar'] for s in SYMS for pn, _ in PER}
OK = {d: all(v >= -0.02 for k, v in DC[d].items() if k[1] != '2011-09~') for d in (1, 2)}
OK11 = {d: all(v >= -0.02 for k, v in DC[d].items() if k[1] == '2011-09~') for d in (1, 2)}

# ---------------------------------------------------------------- 보고서
fp = lambda v: f"{v*100:+.1f}%"
L = ['# 31단계. HY 발표 시차 비용 측정', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 가격 자료 끝 {R['SPY'].ds[-1]} · HY 자료 끝 {hd[-1]} · 현행 룰(MA200 15/15 · HY 126/1.0/5/20) · **룰 · 신호 변경 없음(측정만)** · 체결 신호 다음 거래일 종가 · 이자 0", '',
     '## 제가 정한 것', '',
     '1. **d 일 지연** = HY 상태(126일 저점 + 1.0%p · 20일 전 비교 · 5일 발동 / 20일 해제)를 HY 자체 달력(FRED 관측일)에서 계산한 뒤 **d 관측일 뒤로 밀어** 지수 거래일에 전일 채움. 즉 지수 T일 판정에 HY 는 T−d 관측일까지만 씀. MA leg 는 지연 없음. 18단계 "HY 1일 지연"과 같은 방식(d=1 이 18단계 재현).',
     '2. **구간**: 기본 = SPY 1997-07-01~ · QQQ 1999-04-01~(지금까지 판정 구간) / 공통 = 둘 다 1999-04-01~ / 2011-09-01~. 공통 · 2011~ 은 전 기간 곡선을 그 날짜에서 잘라 다시 잼(상태는 앞에서 이어짐). 최장 침수 = 고점 회복까지 가장 긴 기간(년).',
     '3. **HY 발 매도** = d=0 에서 방어가 시작된 신호일에 HY leg 가 켜져 있던 방어(HY 단독 + 둘 다). d=1·2·3 의 같은 사건 = d=0 신호일 −3 ~ +40 거래일 안에서 시작한 첫 방어. 매도가 · 재매수가는 수정종가. 거래일 차이는 지수 거래일 수.',
     '4. **판정(지시문)**: d=1·2 의 Calmar 가 d=0 대비 −0.02 이내면 "시차 무시". **기본 · 공통 구간의 SPY · QQQ 4칸 모두**로 판정, 2011~ 은 병기.',
     '5. **봇 실제 지연**: 이 PC 엔 GitHub Actions 로그 · git 이력이 없어(README: 매일 KST 07:37 = UTC 22:37 실행, 러너가 hy_history.csv 를 커밋) **웹 아카이브에 남은 FRED CSV(`fredgraph.csv?id=BAMLH0A0HYM2`) 스냅샷 17개 + 이번 세션 직접 조회 1회**의 "받은 시각 ↔ CSV 마지막 관측일"로 대신 판정. 그 시각에 확보된 마지막 지수 종가일(미국 동부 16:00 이후면 그날)과 비교해 몇 영업일 늦은지 셈. 실제 러너 로그 10일 확인 명령은 맨 아래.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     '## 1. d 별 성적 (비용 0 · 괄호 = 왕복 0.1% Calmar)', '']
for pn, _ in PER:
    L += [f"### {pn}", '', '| d | SPY CAGR / MDD / Calmar | SPY 최장 침수 | QQQ CAGR / MDD / Calmar | QQQ 최장 침수 | Calmar 차이(d=0 대비) SPY / QQQ |', '|---|---|---|---|---|---|']
    for d in DS_:
        cells = []
        for s in SYMS:
            m0, m1 = PERF[(d, s, pn)]
            cells.append(f"{pc2(m0['cagr'])} / {pc(m0['mdd'])} / **{m0['calmar']:.3f}** ({m1['calmar']:.3f}) | {m0['uw_years']:.1f}년{'(진행)' if m0['uw_ongoing'] else ''}")
        dd_ = ' / '.join(f"{PERF[(d, s, pn)][0]['calmar'] - PERF[(0, s, pn)][0]['calmar']:+.3f}" for s in SYMS)
        L.append(f"| {d}{' (참고)' if d == 3 else ''} | " + ' | '.join(cells) + f" | {dd_ if d else '—'} |")
    L.append('')
L += ['적립 7년 최악 / 중앙(10단계 방식, 기본 구간): ' + ' · '.join(f"d={d} SPY {RES[d]['SPY']['dca7'][0]:.3f}/{RES[d]['SPY']['dca7'][1]:.3f} QQQ {RES[d]['QQQ']['dca7'][0]:.3f}/{RES[d]['QQQ']['dca7'][1]:.3f}" for d in DS_), '',
      '## 2. HY 발 매도 — d=0 대비 d=1 · 2 · 3 의 매도일 · 매도가 · 재매수 (★ = 2008 · 2011 · 2015 · 2018 · 2020 · 2022 · 2025)', '',
      '| 지수 | 트리거 | d=0 매도 체결(매도가) → 재매수 | d=1: 매도일 차이 · 매도가 차이 · 재매수 차이 | d=2: 같음 | d=3(참고): 같음 | 사건 손익(재매수가/매도가−1) d=0 / 1 / 2 / 3 |', '|---|---|---|---|---|---|---|']
for e in EVT:
    x0 = e['by'][0]
    star = '★ ' if x0['sell'].year in HILITE or (x0['buy'] and x0['buy'].year in HILITE and x0['sell'].year >= 2007) else ''
    cells = []
    for d in DS_[1:]:
        x = e['by'][d]
        if x is None:
            cells.append('**방어 사라짐**')
            continue
        ds_ = x['i_s'] - x0['i_s']
        db = x['i_b'] - x0['i_b']
        cells.append(f"{ds_:+d}일 · {fp(x['sell_px']/x0['sell_px']-1)} · 재매수 {db:+d}일 {fp(x['buy_px']/x0['buy_px']-1)}" if (ds_ or db) else '같음')
    nets = ' / '.join('—' if e['by'][d] is None else fp(e['by'][d]['net']) for d in DS_)
    L.append(f"| {star}{e['sym']} | {e['trig']} | {x0['sell']}({x0['sell_px']:.2f}) → {x0['buy'] or '보유 중'}{' (진행 중)' if x0['open'] else ''} | " + ' | '.join(cells) + f" | {nets} |")
L += ['', '| d | 비교 사건 | 매도일이 바뀐 사건 | 사라진 방어 | 매도가 차이 평균 | 재매수가 차이 평균 | 사건 손익 차이 평균 |', '|---|---|---|---|---|---|---|']
for d in DS_[1:]:
    sm = SUMM[d]
    L.append(f"| {d} | {sm['n']} | {sm['moved']} | {sm['lost']} | {fp(sm['sell_px_mean'])} | {fp(sm['buy_px_mean'])} | {sm['net_mean']*100:+.2f}%p |")
L += ['', '### 2020-03 예시 — 매도가와 그 뒤 저점(2020-03-23 종가)까지 낙폭', '', '| 지수 | d | 방어 신호일 | 매도 체결 | 매도가(수정) | 03-23 종가 | 매도가 → 저점 | 재매수 체결 | 사건 손익 |', '|---|---|---|---|---|---|---|---|---|']
for x in EX2020:
    L.append(f"| {x['sym']} | {x['d']} | {x['sig']} | {x['sell']} | {x['px']:.2f} | {x['low']:.2f} | **{fp(x['dd'])}** | {x['buy']} | {fp(x['net'])} |")
L += ['', '## 3. 봇이 실제로 쓰는 HY 날짜 — FRED CSV 스냅샷(받은 시각 ↔ 마지막 관측일)', '',
      '코드(`voo_signal.py`): `FRED_URL = …fredgraph.csv?id=BAMLH0A0HYM2` 를 curl 로 받아 `hy_history.csv` 에 병합, **마지막 관측일 값을 그대로** 사용(`hy.iloc[-1]`). 지수는 yfinance 마지막 종가. 메시지 끝에 "HY mm/dd(1일지연 정상)" 표시. 실행 = GitHub Actions `daily-signal.yml` cron `37 22 * * *`(UTC) = **KST 07:37**(README). 즉 실행 시점에 FRED 에 올라와 있는 마지막 날짜가 곧 봇의 HY 날짜.', '',
      '| 받은 시각(UTC) | KST | 미국 동부 | 그 시각 마지막 지수 종가일 | CSV 마지막 HY 관측일 | **지연(영업일)** | 봇 실행 시각 ±30분 |', '|---|---|---|---|---|---|---|']
for x in SNAPR:
    L.append(f"| {x['utc']} | {x['kst']} | {x['et']} | {x['idx']} | {x['hy']} | **{x['lag']}** | {'◎' if x['near_bot'] else ''} |")
L += ['', f"- 지연 분포: " + ' · '.join(f"{k}일 {LAGS.count(k)}회" for k in sorted(set(LAGS))) + f" (총 {len(LAGS)}회). 봇 실행 시각 ±30분 스냅샷 {len(NEAR)}개: " + ' · '.join(f"{x['utc']} → {x['lag']}일" for x in NEAR) + '.',
      '- 읽는 법: HY T일 값은 **다음 미국 영업일 오전(동부 대략 9~11시, KST 밤 22~24시)** 에 FRED 에 올라옴(10-15 10:31 ET · 07-16 11:52 ET 엔 전날 값이 이미 있음 = 지연 0, 10-26 08:58 ET · 08-18 06:15 ET 엔 아직 없음). 봇이 도는 KST 07:37 = 미국 동부 전날 17:37(서머타임 18:37) 은 지수 T일 종가가 막 확정되고 HY 는 T−1 까지 있는 시각 → **평소 d=1**.',
      '- 예외: 미국 **채권시장만 쉬는 날**(콜럼버스 데이 · 재향군인의 날 등 — 주식시장은 열림)엔 ICE 가 그 다음 날 값을 안 내 한 번 더 밀림 → 그 주는 **d=2**. 이번 세션 직접 조회(2026-11-12 04:06 UTC = 11-11 재향군인의 날 밤)에 마지막 HY 가 11-09 였던 것이 그 경우.',
      '- 실제 러너 로그 10일 확인(레포 PC · 레포 루트, PowerShell 한 줄) — 커밋마다 지수 날짜(last_state.json 의 date)와 HY 마지막 날짜:', '',
      '```', "git log -10 --format='%H %cI' -- hy_history.csv | ForEach-Object { $h, $t = $_ -split ' '; $hy = (git show ($h + ':hy_history.csv') | Select-Object -Last 1); $st = (git show ($h + ':last_state.json') | ConvertFrom-Json).date; $t + '  지수 ' + $st + '  HY ' + $hy }", '```', '',
      '## 4. 판정', '']
for d in (1, 2):
    L.append(f"- d={d}: Calmar 차이 기본 · 공통 " + ' · '.join(f"{s} {pn.split('(')[0]} {DC[d][(s, pn)]:+.3f}" for s in SYMS for pn, _ in PER if pn != '2011-09~') + f" → **{'−0.02 이내' if OK[d] else '−0.02 초과'}** · 2011~ " + ' · '.join(f"{s} {DC[d][(s, '2011-09~')]:+.3f}" for s in SYMS))
L += ['', f"**결론: {'시차 무시 — 봇 실행 시각 변경 불필요' if (OK[1] and OK[2]) else '봇 실행 시각 변경 필요'}**", '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE31_HY_LAG.md', L)
json.dump({'perf': {f"{d}|{s}|{pn}": v for (d, s, pn), v in PERF.items()}, 'dca7': {d: {s: RES[d][s]['dca7'] for s in SYMS} for d in DS_}, 'events': EVT, 'summary': SUMM, 'ex2020': EX2020, 'snapshots': SNAPR,
           'dcalmar': {d: {f"{k[0]}|{k[1]}": v for k, v in DC[d].items()} for d in DC}, 'ok': OK, 'ok2011': OK11}, open(BASE / 'stage31_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('\n'.join(L[L.index('## 1. d 별 성적 (비용 0 · 괄호 = 왕복 0.1% Calmar)'):]))
