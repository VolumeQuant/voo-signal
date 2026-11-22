# -*- coding: utf-8 -*-
"""32단계. 실전 매매장부 재현 — 현행 룰(^NDX MA200 15/15 + HY 126/1.0/5/20, HY d=1 · 다음 거래일 종가 체결)을 QQQ 1999-04~ 실제 운용했다고 보고 매매 전부 기록
-> STAGE32_TRADE_LOG.md · trades.csv · stage32_result.json. 룰 변경 없음 · 분석만. 사용: py -3.11 -B stage32_trade_log.py"""
import re
import requests
from s24_lib import *
from s24_lib import _read_csv, _write_csv

INIT = 1e8
SIDE = COST / 2                                 # 왕복 0.1% → 한쪽 0.05%
H90 = 90
START0 = D(1999, 4, 1)


def hy_lag(d):
    def f(vals, aux):
        st = default_hy(vals, aux)
        return ([False] * d + st[:-d]) if d else st
    return f


RULE = make_rule('현행 d=1', hy=hy_lag(1))
r = R['QQQ']
DS, ADJ = r.ds, r.adj
N = len(DS)
EXP, CTX = exposure_real('QQQ', RULE)
MA_DEF, HY_DEF = CTX['ma_def'], CTX['hy_def']
CLOSE_RAW = ffill_lookup(dict(zip(A_['QQQ'].dates, A_['QQQ'].close)), DS, None)          # Yahoo 종가(분할만 조정)
idx_d, idx_c = sig['^NDX']
_ma = rolling_mean(idx_c, 200)
NDX = ffill_lookup(dict(zip(idx_d, idx_c)), DS, None)
NDXMA = ffill_lookup(dict(zip(idx_d, _ma)), DS, None)
_above, _run = [], 0
for c, m in zip(idx_c, _ma):
    _run = _run + 1 if (m is not None and c >= m) else 0
    _above.append(_run)
ABOVE = ffill_lookup(dict(zip(idx_d, _above)), DS, 0)
HY_TR = rmin(hv, 126)
dd_, dv_ = fred_series('DTB3')
DTB = ffill_lookup(dict(zip(dd_, dv_)), DS, 0.0)


def hy_seen(i):
    """지수 거래일 i 판정에 쓰인 HY 관측(d=1) -> (관측일, 값, 126일 최저)."""
    k = bisect_right(hd, DS[i]) - 2
    return (hd[k], hv[k], HY_TR[k]) if k >= 0 else (None, None, None)


# ---------------------------------------------------------------- 장부
I0 = next(i for i in range(N) if DS[i] >= START0 and EXP[i] == 1.0 and ABOVE[i] >= 15)
cash, sh, held = INIT, 0.0, 0
eq = [None] * N
trades = []
for k in range(I0 + 1, N):
    if sh:
        pass
    tgt = int(EXP[k - 1])
    if tgt != held:
        a = k - 1
        if tgt == 1:
            sh = cash * (1 - SIDE) / ADJ[k]
            cash = 0.0
            side = 'BUY'
        else:
            cash = sh * ADJ[k] * (1 - SIDE)
            sh = 0.0
            side = 'SELL'
        trades.append({'k': k, 'a': a, 'side': side})
        held = tgt
    eq[k] = cash + sh * ADJ[k]
eq[I0] = INIT
EQ = eq
BH = [None] * N
for k in range(I0 + 1, N):
    BH[k] = INIT * (1 - SIDE) * ADJ[k] / ADJ[I0 + 1]
BH[I0] = INIT


def trig_sell(a):
    m, h = MA_DEF[a], HY_DEF[a]
    lab = '둘 다' if (m and h) else ('MA' if m else 'HY')
    return lab


def trig_buy(a):
    """복귀 신호일 a: 그날 꺼진 leg."""
    off = []
    if MA_DEF[a - 1] and not MA_DEF[a]:
        off.append('MA 회복 15일')
    if HY_DEF[a - 1] and not HY_DEF[a]:
        off.append('HY 해제 20일')
    return ' + '.join(off) or '—'


for n_, t in enumerate(trades, 1):
    k, a = t['k'], t['a']
    t['no'] = n_
    t['date'], t['raw'], t['adj'] = DS[k], CLOSE_RAW[k], ADJ[k]
    t['bal'] = EQ[k]
    prev = trades[n_ - 2] if n_ > 1 else None
    t['acc_ret'] = EQ[k] / (prev['bal'] if prev else INIT) - 1
    t['qqq_ret'] = ADJ[k] / (prev['adj'] if prev else ADJ[k]) - 1
    hs = hy_seen(a)
    t['hy_obs'], t['hy'], t['hy_tr'] = hs
    t['ndx_gap'] = NDX[a] / NDXMA[a] - 1
    if t['side'] == 'SELL':
        t['trig'] = trig_sell(a)
        nxt = trades[n_] if n_ < len(trades) else None
        if nxt:
            x = ADJ[nxt['k']] / ADJ[k] - 1
            t['judge_x'] = x
            t['judge'] = '잘 팔음' if x <= -0.03 else ('헛팔음' if x >= 0.03 else '본전')
            seg = ADJ[k:nxt['k'] + 1]
            kb = k + seg.index(min(seg))
            t['def_low'], t['def_low_day'], t['def_days'] = min(seg) / ADJ[k] - 1, DS[kb], nxt['k'] - k
            t['rebuy_from_low'] = ADJ[nxt['k']] / min(seg) - 1
        else:
            t['judge'] = '판정 보류(복귀 전)'
    else:
        t['trig'] = trig_buy(a) if n_ > 1 else '첫 매수(200일선 위 15일 연속 · 방어 아님)'
        w = ADJ[k + 1:min(N, k + H90 + 1)]
        t['dd90'] = min(w) / ADJ[k] - 1 if w else None
        t['dd90_full'] = k + H90 < N
        t['dd90_day'] = DS[k + 1 + w.index(min(w))] if w else None
        if t['dd90'] is None:
            t['judge'] = '판정 보류'
        else:
            t['judge'] = ('일찍 삼' if t['dd90'] < -0.10 else '잘 삼') + ('' if t['dd90_full'] else f"(90일 중 {len(w)}일만)")
        if prev:
            seg = ADJ[prev['k']:k + 1]
            t['from_low'] = ADJ[k] / min(seg) - 1
            t['low_day'] = DS[prev['k'] + seg.index(min(seg))]
            if t['from_low'] >= 0.20:
                t['judge'] += ' · 늦게 삼'
SELLS = [t for t in trades if t['side'] == 'SELL']
BUYS = [t for t in trades if t['side'] == 'BUY']


# ---------------------------------------------------------------- 배경 코멘트 (사람이 쓴 글 · 매도 체결일 기준)
BG = {
    D(2000, 4, 6): '닷컴 버블 붕괴 초입(NDX 고점 2000-03-10). 1999~2000 부도율 상승으로 HY 가 먼저 벌어져 있었음.',
    D(2004, 7, 29): '2004-06 연준 첫 인상 + 반도체 경기 둔화로 나스닥 여름 조정. 8월 저점 뒤 11월 대선 전후 반등.',
    D(2005, 4, 22): 'GM · 포드 신용 악화(3월 GM 실적 경고 → 5월 투기등급 강등)로 HY 만 벌어짐. 주가지수는 거의 안 빠짐.',
    D(2006, 6, 5): '2006년 5~6월 신흥국 · 원자재 급락과 연준 인상 막바지 우려로 기술주 조정. 7월 저점 뒤 회복.',
    D(2007, 7, 31): '서브프라임 → 베어스턴스 헤지펀드 붕괴 · 8월 신용경색. HY 는 진짜 위험을 봤지만 나스닥은 10월 말까지 올라감. 10-16 복귀 → 10일 뒤 다시 매도.',
    D(2007, 10, 26): '2008 금융위기 직전 고점 부근 매도. 리먼(2008-09) · 2008-11 저점까지 통째로 피함.',
    D(2010, 5, 26): '5-6 플래시 크래시 + 그리스 재정위기(유럽 1차). 여름 저점 뒤 9월 QE2 기대 랠리로 비싸게 되삼.',
    D(2011, 6, 23): '그리스 2차 + 미국 부채한도 → 8월 미국 신용등급 강등 폭락. 방어 중 저점 08-19. 복귀가 늦어 결과는 본전.',
    D(2011, 11, 28): '이탈리아 · 스페인 국채 위기로 HY 재상승. 12월 ECB 장기대출(LTRO)로 진정되며 주가는 바로 오름.',
    D(2012, 6, 8): '스페인 은행 · 그리스 총선 불안(유럽 3차). 7월 드라기 발언 무렵 복귀 → 본전.',
    D(2012, 11, 29): '미국 재정절벽 + 애플 급락(9월 고점 대비 20%대, NDX 비중 큼)으로 NDX 만 200일선 아래 15일. 1월 재정절벽 타결 뒤 복귀.',
    D(2014, 10, 6): '유가 급락 시작(에너지 HY 약세) + 10-15 급락. 지수는 몇 주 만에 신고가 → 크게 비싸게 되삼.',
    D(2015, 8, 14): '유가 · 원자재 붕괴(에너지 HY) 진행 중 + 8월 위안화 절하 → 8-24 급락, 2016-02 저점. 복귀가 2016-04 라 결과는 본전.',
    D(2016, 5, 18): '2016 상반기 조정 뒤 200일선 근처 횡보로 MA 15일 충족. 6-23 브렉시트 투표 직전 복귀.',
    D(2018, 11, 26): '연준 긴축 + 유가 4할 급락(10~12월)으로 에너지 HY 약세. 12-24 저점 뒤 연준 방향 전환(2019-01)으로 V자.',
    D(2020, 3, 5): '코로나. HY 가 정확히 울렸고 매도 뒤 저점(03-16)까지 더 빠졌으나, 연준 무제한 QE · 재정 부양으로 V자 반등해 복귀가 저점 +30% 에서 이뤄짐. 룰이 틀린 게 아니라 V자는 룰이 못 잡는 유형.',
    D(2020, 7, 7): '기계적 오경보: 126일 창에 코로나 전(2020-02) HY 저점 3.38% 가 남아 HY 6% 대가 "저점 +2.8%p" 로 잡히고, 6월 말 HY 가 잠깐 올라(20일 전보다 높음) 5일 연속 충족. 실제 신용 악화 아님.',
    D(2022, 3, 4): '인플레 · 연준 급속 인상 · 러-우 전쟁. 느린 계단식 하락 — 룰이 번 돈 = 이 구간을 통째로 피함.',
    D(2023, 3, 30): 'SVB 파산(3-10) 등 미국 지역은행 위기로 HY 확대. 나스닥은 금리 하락 기대로 오름 → 본전.',
    D(2025, 3, 27): '관세 우려로 2~3월 하락 → 4-2 상호관세 발표 뒤 폭락(저점 04-08), 4-9 유예로 V자. 15일 확인이 폭락 직전에 끝나 저점은 피했지만 복귀가 늦음.',
}
fp = lambda v: '—' if v is None else f"{v*100:+.1f}%"
won = lambda v: f"{v/1e8:,.3f}억"
for t in trades:
    k = t['k']
    if t['side'] == 'SELL':
        c = []
        if 'def_low' in t:
            c.append(f"방어 {t['def_days']}거래일 · 그 사이 QQQ 저점 {t['def_low_day']} {fp(t['def_low'])} · 재매수는 저점 {fp(t['rebuy_from_low'])}")
        c.append(BG.get(t['date'], ''))
        t['comment'] = ' '.join(x for x in c if x)
    else:
        if t['no'] == 1:
            t['comment'] = f"1999-04-01 이미 200일선 위 {ABOVE[I0]}일 연속 · HY 경보 없음 → 다음 거래일 매수. 이후 90거래일 안 최저 {t['dd90_day']} {fp(t['dd90'])}."
        else:
            t['comment'] = f"방어 중 저점 {t['low_day']} 대비 {fp(t['from_low'])} 에서 복귀. 이후 90거래일 안 최저 {t['dd90_day']} {fp(t['dd90'])}." + (' 10일 뒤 HY 재경보로 다시 매도.' if t['date'] == D(2007, 10, 16) else '')

# ---------------------------------------------------------------- 사이클
CYC = []
for i, b in enumerate(BUYS):
    s_ = next((t for t in SELLS if t['k'] > b['k']), None)
    nb = BUYS[i + 1] if i + 1 < len(BUYS) else None
    k1 = s_['k'] if s_ else N - 1
    pk, pkd, mdd, mdd_day = EQ[b['k']], b['date'], 0.0, None
    for k in range(b['k'], k1 + 1):
        if EQ[k] > pk:
            pk = EQ[k]
        x = EQ[k] / pk - 1
        if x < mdd:
            mdd, mdd_day = x, DS[k]
    c = {'buy': b['date'], 'sell': s_['date'] if s_ else None, 'hold_days': k1 - b['k'], 'hold_ret': EQ[k1] / EQ[b['k']] - 1, 'mdd': mdd, 'mdd_day': mdd_day, 'open': s_ is None}
    if s_ and nb:
        c['def'] = (s_['date'], nb['date'], nb['k'] - s_['k'])
        c['def_qqq'] = ADJ[nb['k']] / ADJ[s_['k']] - 1
        g = 1.0
        for k in range(s_['k'] + 1, nb['k'] + 1):
            g *= 1 + DTB[k] / 100 / 252
        c['def_cash_dtb3'] = g - 1
        c['judge'] = s_['judge']
    CYC.append(c)

# ---------------------------------------------------------------- 계좌 낙폭 구간 (TOP5) · 침수
_runs = []
_r = 0
for c_, m_ in zip(idx_c, _ma):
    _r = _r + 1 if (m_ is not None and c_ < m_) else 0
    _runs.append(_r)
BELOWRUN = ffill_lookup(dict(zip(idx_d, _runs)), DS, 0)
_hraw = hy_raw_arr(hv)
_hr, _hrun = 0, []
for x in _hraw:
    _hr = _hr + 1 if x else 0
    _hrun.append(_hr)


def confirm_start(t):
    """매도 신호의 확인 카운트 시작일(자산 거래일 색인)."""
    a = t['a']
    if t['trig'] in ('MA', '둘 다') and BELOWRUN[a] >= 15:
        return a - BELOWRUN[a] + 1
    k = bisect_right(hd, DS[a]) - 2
    run = _hrun[k]
    d0 = hd[k - run + 1]
    return bisect_right(DS, d0)          # 관측일 다음 지수 거래일부터 보임(d=1)


EPI = []
pk, pki, tr, tri = EQ[I0], I0, None, None
for k in range(I0 + 1, N):
    if EQ[k] >= pk:
        if tr is not None and EQ[tri] / pk - 1 < -0.05:
            EPI.append((pki, tri, k))
        pk, pki, tr, tri = EQ[k], k, None, None
    elif tr is None or EQ[k] < EQ[tri]:
        tr, tri = EQ[k], k
if tri is not None and EQ[tri] / pk - 1 < -0.05:
    EPI.append((pki, tri, None))
PAIN = []
for p, tr_, rec in EPI:
    end_ = rec if rec else N - 1
    sells_in = [t for t in SELLS if p < t['k'] <= tr_ + 1]
    sells_after = [t for t in SELLS if tr_ + 1 < t['k'] <= end_]
    buys_in = [t for t in BUYS if p < t['k'] <= tr_]
    why = []
    if sells_in:
        s_ = sells_in[0]
        cs = max(p, confirm_start(s_))
        why.append(f"매도 확인 전 하락(고점 → 확인 시작 {DS[cs]}) {fp(EQ[cs]/EQ[p]-1)} + {s_['trig']} 확인 대기 중({DS[cs]} → 매도 {s_['date']}) {fp(EQ[s_['k']]/EQ[cs]-1)}")
    if buys_in:
        b_ = buys_in[-1]
        why.append(f"복귀({b_['date']}) 뒤 하락 {fp(EQ[tr_]/EQ[b_['k']]-1)}")
    if not sells_in and not buys_in and sells_after:
        s_ = sells_after[0]
        cs = confirm_start(s_)
        why.append(f"보유 중 하락 — 저점까지 룰 미발동(확인 시작 {DS[cs]}{' = 저점 뒤' if cs > tr_ else ', 저점 때 카운트 중'}). 저점 {DS[tr_]} 뒤 {s_['trig']} 매도 {s_['date']}(고점 대비 {fp(EQ[s_['k']]/EQ[p]-1)})")
    if not sells_in and not buys_in and not sells_after:
        why.append('보유 중 룰 미발동 조정(200일선 15일 · HY 경보 모두 안 걸림)')
    PAIN.append({'peak': DS[p], 'trough': DS[tr_], 'rec': DS[rec] if rec else None, 'depth': EQ[tr_] / EQ[p] - 1, 'why': ' · '.join(why), 'bh': BH[tr_] / BH[p] - 1,
                 'uw': ((DS[rec] if rec else DS[-1]) - DS[p]).days / 365.25})
PAIN.sort(key=lambda x: x['depth'])
LONG = max(PAIN, key=lambda x: x['uw'])
# 침수(전 구간 고점 → 회복) 중 가장 긴 것 — 낙폭 5% 미만 구간도 포함해 다시 셈
best = (0, None, None, None)
pk, pki = EQ[I0], I0
for k in range(I0 + 1, N):
    if EQ[k] >= pk:
        if k - pki > 0 and (DS[k] - DS[pki]).days > best[0]:
            best = ((DS[k] - DS[pki]).days, pki, k, False)
        pk, pki = EQ[k], k
if (DS[-1] - DS[pki]).days > best[0]:
    best = ((DS[-1] - DS[pki]).days, pki, N - 1, True)
_, lp, lr, lopen = best
lmin = min(range(lp, lr + 1), key=lambda k: EQ[k])
UW = {'start': DS[lp], 'end': DS[lr], 'open': lopen, 'years': (DS[lr] - DS[lp]).days / 365.25, 'low': DS[lmin], 'low_dd': EQ[lmin] / EQ[lp] - 1,
      'bh_ret': BH[lr] / BH[lp] - 1, 'bh_low': min(BH[k] for k in range(lp, lr + 1)) / BH[lp] - 1}
bpk, bpki, bbest = BH[I0], I0, (0, None, None)
for k in range(I0 + 1, N):
    if BH[k] >= bpk:
        if (DS[k] - DS[bpki]).days > bbest[0]:
            bbest = ((DS[k] - DS[bpki]).days, bpki, k)
        bpk, bpki = BH[k], k
UW['bh_longest'] = (DS[bbest[1]], DS[bbest[2]], bbest[0] / 365.25)

# ---------------------------------------------------------------- 연도별
YEARS = sorted({d.year for d in DS[I0:]})
YR = []
for y in YEARS:
    ks = [k for k in range(I0, N) if DS[k].year == y]
    k0 = ks[0] - 1 if ks[0] > I0 else I0
    k1 = ks[-1]
    ry, by = EQ[k1] / EQ[k0] - 1, BH[k1] / BH[k0] - 1
    fake = [t for t in SELLS if t['date'].year == y and t['judge'] == '헛팔음']
    out_days = sum(1 for k in ks if k > I0 and EQ[k - 1] is not None and EXP[k - 1] == 0.0)
    carry = 0
    for k in ks:
        if k > I0 and EXP[k - 1] == 0.0 and not any(t['k'] <= k and t['date'].year == y and t['side'] == 'SELL' for t in SELLS):
            carry += 1
    oth = [t for t in SELLS if t['date'].year == y and t['judge'] != '헛팔음']
    YR.append({'y': y, 'rule': ry, 'bh': by, 'diff': ry - by, 'n_fake': len(fake), 'fake_cost': sum(t['judge_x'] for t in fake), 'partial': (y == YEARS[0] or y == YEARS[-1]), 'out_days': out_days, 'n_days': len(ks),
               'carry': carry, 'others': [f"{t['date']:%m-%d} {t['judge']} {fp(t.get('judge_x'))}" for t in oth]})

# ---------------------------------------------------------------- 4. ISA (TIGER 418660 · 원화) 2023~
NAVER = 'https://api.finance.naver.com/siseJson.naver?symbol={code}&requestType=1&startTime=20210101&endTime={end}&timeframe=day'


def krx(code):
    f = DATA / f'krx_{code}.csv'
    if f.exists():
        _, rows = _read_csv(f)
        return [D.fromisoformat(x[0]) for x in rows], [float(x[1]) for x in rows]
    today = dt.date.today()
    txt = requests.get(NAVER.format(code=code, end=today.strftime('%Y%m%d')), headers={'User-Agent': 'Mozilla/5.0'}, timeout=60).text
    rows = re.findall(r'\["(\d{8})",\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)', txt)
    out = [(D(int(x[0][:4]), int(x[0][4:6]), int(x[0][6:])), float(x[4])) for x in rows]
    out = [(d, c) for d, c in out if d < today and c > 0]
    _write_csv(f, ['date', 'close'], [(d.isoformat(), f"{c:.2f}") for d, c in out])
    return [d for d, _ in out], [c for _, c in out]


ISA_START = D(2023, 1, 1)


def isa_ledger(code):
    kd, kc = krx(code)
    i0 = next(i for i, d in enumerate(kd) if d >= ISA_START)
    kd, kc = kd[i0:], kc[i0:]
    sigs = [t for t in trades if DS[t['a']] >= kd[0] - dt.timedelta(days=5)]
    held = 1 if EXP[bisect_right(DS, kd[0]) - 2] == 1.0 else 0
    cash, sh = (0.0, INIT / kc[0]) if held else (INIT, 0.0)
    ex = {}
    for t in sigs:
        j = next((j for j, d in enumerate(kd) if d > DS[t['a']]), None)
        if j is not None:
            ex[j] = t
    eqk, rows = [], []
    for j in range(len(kd)):
        if j in ex:
            t = ex[j]
            if t['side'] == 'BUY' and not held:
                sh, cash, held = cash * (1 - SIDE) / kc[j], 0.0, 1
            elif t['side'] == 'SELL' and held:
                cash, sh, held = sh * kc[j] * (1 - SIDE), 0.0, 0
            else:
                continue
            rows.append({'j': j, 'date': kd[j], 'us_sig': DS[t['a']], 'side': t['side'], 'px': kc[j], 'trig': t['trig'], 'hy': t['hy'], 'hy_tr': t['hy_tr'], 'bal': cash + sh * kc[j]})
        eqk.append(cash + sh * kc[j])
    for n_, x in enumerate(rows):
        prev = rows[n_ - 1] if n_ else None
        x['no'] = n_ + 1
        x['acc_ret'] = x['bal'] / (prev['bal'] if prev else INIT) - 1
        x['px_ret'] = x['px'] / prev['px'] - 1 if prev else None
        j = x['j']
        if x['side'] == 'SELL':
            nb = rows[n_ + 1] if n_ + 1 < len(rows) else None
            if nb:
                v = nb['px'] / x['px'] - 1
                x['judge'] = '잘 팔음' if v <= -0.03 else ('헛팔음' if v >= 0.03 else '본전')
                x['judge_x'] = v
                seg = kc[j:nb['j'] + 1]
                x['def_low'], x['def_low_day'] = min(seg) / x['px'] - 1, kd[j + seg.index(min(seg))]
            else:
                x['judge'] = '판정 보류(복귀 전)'
        else:
            w = kc[j + 1:j + H90 + 1]
            x['dd90'] = min(w) / x['px'] - 1 if w else None
            x['judge'] = ('판정 보류' if not w else ('일찍 삼' if x['dd90'] < -0.10 else '잘 삼')) + ('' if len(w) >= H90 else f"(90일 중 {len(w)}일만)")
            if prev:
                seg = kc[prev['j']:j + 1]
                x['from_low'] = x['px'] / min(seg) - 1
                if x['from_low'] >= 0.20:
                    x['judge'] += ' · 늦게 삼'
    m_rule = metrics(kd, eqk)
    m_bh = metrics(kd, [c / kc[0] for c in kc])
    return {'code': code, 'dates': (kd[0], kd[-1]), 'rows': rows, 'final': eqk[-1], 'bh_final': INIT * kc[-1] / kc[0], 'm_rule': m_rule, 'm_bh': m_bh}


ISA = isa_ledger('418660')
try:
    ISA1 = isa_ledger('133690')
except Exception as e:  # noqa
    ISA1 = None
    print('WARN 133690', e)
iq0 = next(i for i in range(N) if DS[i] >= ISA_START)
QQQ23 = {'rule': EQ[-1] / EQ[iq0 - 1] - 1, 'bh': ADJ[-1] / ADJ[iq0 - 1] - 1, 'm_rule': metrics(DS[iq0 - 1:], EQ[iq0 - 1:]), 'm_bh': metrics(DS[iq0 - 1:], ADJ[iq0 - 1:])}

# ---------------------------------------------------------------- 보고서
M_RULE = metrics(DS[I0:], EQ[I0:])
M_BH = metrics(DS[I0:], BH[I0:])
cnt = lambda lst, j: sum(1 for t in lst if t['judge'].startswith(j))
L = ['# 32단계. 실전 매매장부 재현 — 현행 룰을 1999-04 부터 실제로 운용했다면', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · QQQ 자료 끝 {DS[-1]} · 현행 룰(^NDX MA200 15/15 + HY 126일 / 1.0%p / 20일 전 / 5일 발동 · 20일 해제) · **HY d=1(31단계 실전)** · 체결 신호 다음 거래일 종가 · 왕복 0.1% · 이자 0 · 적립 없음 · 초기 1억 · **룰 변경 없음 · 분석만**", '',
     '## 제가 정한 것', '',
     '1. **첫 매수**: 1999-04-01 부터 "그날 ^NDX 가 200일선 위 15일 연속 + 룰 방어 아님" 이 처음 충족된 날 = **1999-04-01**(이미 200일선 위 ' + f"{ABOVE[I0]}일 연속" + ') → 다음 거래일 1999-04-05 종가 매수(04-02 성금요일 휴장).',
     '2. **체결가** = QQQ 그날 종가(Yahoo, 분할만 조정 — 1999~2000 값은 2000-03 2:1 분할 반영) 와 수정종가(배당 재투자) 둘 다 적음. **계좌 잔고 · 수익률 · 판정은 수정종가**(보유 중 배당을 재투자한 총수익 기준, 방어 중 놓친 배당도 비용으로 잡힘).',
     '3. **비용** 왕복 0.1% = 매수 · 매도 각 0.05% 를 체결 금액에서 뺌. 현금 이자 0(사이클 표에 DTB3 받았다면 얼마인지 참고열).',
     '4. **방아쇠**: SELL = 매도 신호일에 켜져 있던 leg(MA = ^NDX 200일선 아래 15일 연속 / HY = 경보). HY 값 · 126일 최저는 **그 신호 판정에 쓰인 관측일(d=1 = 신호일 전 관측) 값**. BUY = 그 신호일에 꺼진 leg(MA 회복 15일 / HY 해제 20일).',
     '5. **판정(지시문 그대로)**: SELL = 다음 매수일 수정종가가 매도일 대비 −3% 이하 "잘 팔음", +3% 이상 "헛팔음", 사이 "본전". BUY = 매수일 대비 이후 **90 거래일**(제가 정한 것 — 룰의 다른 "일" 이 모두 거래일이라 맞춤) 안 최저 종가가 −10% 보다 나쁘면 "일찍 삼", 아니면 "잘 삼". 직전 방어 기간 중 QQQ 저점 대비 +20% 이상에서 샀으면 "늦게 삼" 병기. 90일이 안 찬 최근 매수는 그때까지 값으로 적고 표시.',
     '6. **코멘트**: 숫자 부분(방어 중 저점 · 재매수가 위치)은 자동, 배경 설명은 일반 시장 기록을 바탕으로 제가 쓴 글(숫자 근거 아님).',
     '7. **B&H** = 같은 1999-04-05 종가에 1억(매수 비용 0.05%) 사서 끝까지 보유(수정종가).',
     '8. **ISA(4절)**: 2023-01-02 부터 1억(그때 룰은 방어 중 → 현금으로 시작). 신호는 미국 룰 그대로, 미국 신호일 T 다음 **첫 한국 거래일 종가** 체결(KST 07:37 봇 메시지 → 그날 장 마감가). 418660 = TIGER 미국나스닥100**레버리지(합성) — 2배**(20단계 확인). 원래 ISA 계획 상품인 1배 TIGER 미국나스닥100(133690)도 같은 방식으로 참고 요약.', '',
     '## 결론', '', '(표를 보고 작성)', '',
     f"## 요약", '',
     f"- 기간 {DS[I0+1]} ~ {DS[-1]}({M_RULE['years']:.1f}년) · 거래 {len(trades)}건(매수 {len(BUYS)} · 매도 {len(SELLS)}) · 지금 **보유 중**(마지막 매수 {BUYS[-1]['date']}).",
     f"- 룰: 1억 → **{won(EQ[-1])}** · CAGR {pc2(M_RULE['cagr'])} · MDD {pc(M_RULE['mdd'])} · Calmar {M_RULE['calmar']:.2f} · 최장 침수 {M_RULE['uw_years']:.1f}년 / B&H: 1억 → **{won(BH[-1])}** · CAGR {pc2(M_BH['cagr'])} · MDD {pc(M_BH['mdd'])} · Calmar {M_BH['calmar']:.2f} · 최장 침수 {M_BH['uw_years']:.1f}년",
     f"- 매도 {len(SELLS)}건: 잘 팔음 {cnt(SELLS, '잘 팔음')} · 본전 {cnt(SELLS, '본전')} · 헛팔음 {cnt(SELLS, '헛팔음')} (방아쇠 MA {sum(1 for t in SELLS if t['trig']=='MA')} · HY {sum(1 for t in SELLS if t['trig']=='HY')} · 둘 다 {sum(1 for t in SELLS if t['trig']=='둘 다')}) / 매수 {len(BUYS)}건: 잘 삼 {sum(1 for t in BUYS if t['judge'].startswith('잘 삼'))} · 일찍 삼 {sum(1 for t in BUYS if t['judge'].startswith('일찍 삼'))} · 늦게 삼 병기 {sum(1 for t in BUYS if '늦게 삼' in t['judge'])}", '',
     '## 1. 매매장부 (시간순 · 한 줄 = 체결 1건)', '',
     '| 번호 | 체결일 | 구분 | 체결가(종가 / 수정) | 방아쇠 | 직전 거래 이후: 계좌 / QQQ | 계좌 잔고 | 판정(근거) | 코멘트 |', '|---|---|---|---|---|---|---|---|---|']
for t in trades:
    if t['side'] == 'SELL':
        tg = t['trig'] + (f" (HY {t['hy']:.2f}% vs 126일 최저 {t['hy_tr']:.2f}% · 관측 {t['hy_obs']})" if t['trig'] != 'MA' else '') + (f" (NDX 200일선 {fp(t['ndx_gap'])})" if t['trig'] != 'HY' else '')
        jx = f"{t['judge']} (다음 매수가 {fp(t['judge_x'])})" if 'judge_x' in t else t['judge']
    else:
        tg = t['trig']
        jx = f"{t['judge']} (90일 최저 {fp(t['dd90'])}" + (f" · 저점 대비 {fp(t['from_low'])}" if 'from_low' in t else '') + ')'
    L.append(f"| {t['no']} | {t['date']} | **{t['side']}** | {t['raw']:.2f} / {t['adj']:.2f} | {tg} | {fp(t['acc_ret'])} / {fp(t['qqq_ret']) if t['no'] > 1 else '—'} | {won(t['bal'])} | **{jx}** | {t['comment']} |")

L += ['', '## 2. 사이클별 요약 (매수 → 매도 → 다음 매수)', '', '| # | 보유(매수 ~ 매도) | 보유 거래일 | 보유 수익 | 보유 중 최대 낙폭(날짜) | 방어(매도 ~ 재매수 · 거래일) | 방어 중 QQQ 등락(− = 룰이 번 돈) | 방어 중 현금 수익(이자 0 · DTB3 참고) | 매도 판정 |', '|---|---|---|---|---|---|---|---|---|']
for i, c in enumerate(CYC, 1):
    dfn = f"{c['def'][0]} ~ {c['def'][1]} · {c['def'][2]}" if 'def' in c else ('보유 중' if c['open'] else '—')
    L.append(f"| {i} | {c['buy']} ~ {c['sell'] or '보유 중'} | {c['hold_days']} | {fp(c['hold_ret'])} | {fp(c['mdd'])} ({c['mdd_day'] or '—'}) | {dfn} | {fp(c.get('def_qqq'))} | 0% ({fp(c.get('def_cash_dtb3'))}) | {c.get('judge', '—')} |")
saved = sum(-c['def_qqq'] for c in CYC if 'def_qqq' in c and c['def_qqq'] < 0)
missed = sum(c['def_qqq'] for c in CYC if 'def_qqq' in c and c['def_qqq'] > 0)
L += ['', f"방어 {sum(1 for c in CYC if 'def' in c)}회: QQQ 가 내린 방어 {sum(1 for c in CYC if c.get('def_qqq', 0) < 0)}회(단순 합 −{saved*100:.0f}%p) · 오른 방어 {sum(1 for c in CYC if c.get('def_qqq', 0) > 0)}회(단순 합 +{missed*100:.0f}%p). 단순 합은 복리 아님(크기 감 잡기용).", '',
      '## 3. 코멘트', '', '### a. 가장 아팠던 순간 TOP5 (계좌 고점 대비 낙폭 순 · 5% 넘는 구간)', '',
      '| 순위 | 계좌 고점 → 저점 | 낙폭 | 회복 | 같은 기간 B&H | 왜 못 피했나 |', '|---|---|---|---|---|---|']
for i, p in enumerate(PAIN[:5], 1):
    L.append(f"| {i} | {p['peak']} → {p['trough']} | **{fp(p['depth'])}** | {p['rec'] or '미회복'} | {fp(p['bh'])} | {p['why']} |")
L += ['', '매도 뒤 QQQ 가 더 빠진 폭(이미 팔아서 안 맞음) TOP5:', '', '| 매도 체결 | 방아쇠 | 매도 뒤 QQQ 저점(날짜) | 재매수 | 재매수가 위치 |', '|---|---|---|---|---|']
for t in sorted([t for t in SELLS if 'def_low' in t], key=lambda x: x['def_low'])[:5]:
    nb = next(b for b in BUYS if b['k'] > t['k'])
    L.append(f"| {t['date']} | {t['trig']} | **{fp(t['def_low'])}** ({t['def_low_day']}) | {nb['date']} | 매도가 대비 {fp(t['judge_x'])} · 저점 대비 {fp(t['rebuy_from_low'])} |")

L += ['', '### b. 헛팔음 전체 — 방아쇠별', '']
for tg in ('HY', 'MA', '둘 다'):
    g = [t for t in SELLS if t['judge'] == '헛팔음' and t['trig'] == tg]
    if not g:
        continue
    L += [f"**{tg} 단독 {len(g)}건** — 비싸게 되산 폭 합 +{sum(t['judge_x'] for t in g)*100:.0f}%p · 평균 방어 {sum(t['def_days'] for t in g)/len(g):.0f}거래일 · 방어 중 QQQ 최저 평균 {fp(sum(t['def_low'] for t in g)/len(g))}", '',
          '| 매도 | 재매수 | 비싸게 되삼 | 방어 중 QQQ 최저 | 무엇이 보여서 울렸고 왜 안 빠졌나 |', '|---|---|---|---|---|']
    for t in g:
        nb = next(b for b in BUYS if b['k'] > t['k'])
        sig_ = (f"HY {t['hy']:.2f}% · 126일 최저 +{t['hy']-t['hy_tr']:.2f}%p" if tg != 'MA' else f"NDX 200일선 {fp(t['ndx_gap'])}")
        L.append(f"| {t['date']} | {nb['date']} | {fp(t['judge_x'])} | {fp(t['def_low'])} | {sig_}. {BG.get(t['date'], '')} |")
    L.append('')
L += ['공통 원인: HY 헛팔음은 **신용시장 일부(에너지 · 유럽 · 자동차 · 지역은행)만 흔들리고 나스닥 대형 기술주는 버틴 경우**이거나(2005 · 2010 · 2011-11 · 2014 · 2018), 126일 창 계산의 기계적 결과(2020-07). MA 헛팔음은 200일선 바로 아래(−2~−4%)에서 15일을 채운 뒤 곧바로 반등한 얕은 조정(2004 · 2006 · 2025 — 2025 는 폭락을 피했지만 복귀가 늦어 결과는 헛팔음).', '',
      '### c. 잘 팔음 — 피한 낙폭과 재매수가', '', '| 매도 | 방아쇠 | 매도가(수정) | 방어 중 QQQ 최저(날짜) | 재매수(날짜 · 가격) | 매도가 대비 재매수 | 저점 대비 재매수 |', '|---|---|---|---|---|---|---|']
for t in [t for t in SELLS if t['judge'] == '잘 팔음']:
    nb = next(b for b in BUYS if b['k'] > t['k'])
    L.append(f"| {t['date']} | {t['trig']} | {t['adj']:.2f} | **{fp(t['def_low'])}** ({t['def_low_day']}) | {nb['date']} · {nb['adj']:.2f} | {fp(t['judge_x'])} | {fp(t['rebuy_from_low'])} |")
L += ['', '- **2000**: 2000-04-06 HY 매도(나스닥 고점 2000-03-10 뒤 한 달, 고점 대비 이미 약 −20%) → 2002-10-09 까지 QQQ 매도가 대비 −80%. 2003-04-03 MA 회복으로 재매수, 매도가 대비 **−74%** — 같은 돈으로 주식 3.9배를 되삼. 대신 저점 대비 +32% 에서 사서 "늦게 삼".',
      '- **2008**: 2007-07-31 HY 매도는 헛팔음(+11%)이었지만, 10-16 복귀 10일 만인 10-26 HY 재매도가 금융위기를 통째로 피함(2008-11-20 까지 −52%). 2009-06-09 MA 회복 재매수, 매도가 대비 **−31%**, 저점 대비 +45%("늦게 삼").',
      '- **2022**: 2022-03-04 MA 매도 → 2022-11-03 까지 −22%. 2023-02-22 재매수, 매도가 대비 **−12%**. 느린 계단식 하락이라 15일 확인이 늦어도 대부분을 피함.', '',
      '### d. 늦게 삼 · 일찍 삼', '', '| 매수 | 판정 | 직전 방어 중 저점(날짜) → 매수가 | 매수 뒤 90거래일 최저(날짜) | 코멘트 |', '|---|---|---|---|---|']
for t in [t for t in BUYS if ('늦게' in t['judge'] or '일찍' in t['judge'])]:
    L.append(f"| {t['date']} | {t['judge']} | {fp(t.get('from_low'))} ({t.get('low_day', '—')}) | {fp(t['dd90'])} ({t['dd90_day']}) | {t['comment']} |")
L += ['', '- 늦게 삼은 전부 **급락 뒤 V자 또는 바닥 확인 뒤 15일 + HY 해제 20일** 을 기다린 비용(2003 · 2009 · 2019 · 2020 · 2025). 일찍 삼 1999-04-05 는 시작 시점 문제(1999 여름 조정), 2007-10-16 은 HY 해제 직후 금융위기 진입 — 10일 뒤 HY 재매도로 실제 손실은 +2% 로 막힘.', '',
      '### e. 최장 침수 (계좌 전고점 회복까지)', '',
      f"- 룰: **{UW['start']} → {UW['end']}{' (미회복)' if UW['open'] else ''} · {UW['years']:.1f}년** · 그 사이 최저 {UW['low']} {fp(UW['low_dd'])}. 같은 기간 B&H 는 {fp(UW['bh_ret'])}(그 사이 최저 {fp(UW['bh_low'])}).",
      f"- B&H 자체 최장 침수: {UW['bh_longest'][0]} → {UW['bh_longest'][1]} · **{UW['bh_longest'][2]:.1f}년**(닷컴 고점 회복).", '',
      '### f. 룰 vs B&H 연도별', '', '| 연도 | 룰 | B&H | 차이 | 그해 현금(방어) 거래일 | 뒤진 해: 그해 헛팔음 · 비용 |', '|---|---|---|---|---|---|']
for y in YR:
    note = ''
    if y['diff'] < -0.0005:
        parts = [f"헛팔음 {y['n_fake']}건, 비용 −{y['fake_cost']*100:.1f}%"]
        if y['others']:
            parts.append('그해 다른 매도 ' + ' · '.join(y['others']))
        if y['carry']:
            parts.append(f"전년 방어 이월 {y['carry']}일(복귀 전 반등 놓침)")
        note = ' / '.join(parts)
    L.append(f"| {y['y']}{' (부분)' if y['partial'] else ''} | {fp(y['rule'])} | {fp(y['bh'])} | **{y['diff']*100:+.1f}%p** | {y['out_days']}/{y['n_days']} | {note} |")
L += ['', f"룰이 이긴 해 {sum(1 for y in YR if y['diff'] > 0.0005)} · 진 해 {sum(1 for y in YR if y['diff'] < -0.0005)} · 같은 해(차이 ±0.05%p 안 = 1년 내내 보유) {sum(1 for y in YR if abs(y['diff']) <= 0.0005)}. '비용' = 그해 매도한 헛팔음 건의 (재매수가 / 매도가 − 1) 합(해를 넘긴 방어도 매도한 해에 셈).", '']


def isa_md(isa, title):
    out = [f"### {title} — {isa['dates'][0]} ~ {isa['dates'][1]}", '',
           f"룰: 1억 → **{won(isa['final'])}** · CAGR {pc2(isa['m_rule']['cagr'])} · MDD {pc(isa['m_rule']['mdd'])} / B&H(2023-01-02 매수): 1억 → **{won(isa['bh_final'])}** · CAGR {pc2(isa['m_bh']['cagr'])} · MDD {pc(isa['m_bh']['mdd'])}", '',
           '| 번호 | 한국 체결일 | (미국 신호일) | 구분 | 체결가(원) | 방아쇠 | 직전 거래 이후: 계좌 / 가격 | 계좌 잔고 | 판정(근거) |', '|---|---|---|---|---|---|---|---|---|']
    for x in isa['rows']:
        if x['side'] == 'SELL':
            jx = f"{x['judge']} (다음 매수가 {fp(x.get('judge_x'))} · 방어 중 최저 {fp(x.get('def_low'))} {x.get('def_low_day', '')})"
            tg = x['trig'] + (f" (HY {x['hy']:.2f} vs {x['hy_tr']:.2f})" if x['trig'] != 'MA' else '')
        else:
            jx = f"{x['judge']} (90일 최저 {fp(x.get('dd90'))}" + (f" · 저점 대비 {fp(x['from_low'])}" if 'from_low' in x else '') + ')'
            tg = x['trig']
        out.append(f"| {x['no']} | {x['date']} | {x['us_sig']} | **{x['side']}** | {x['px']:,.0f} | {tg} | {fp(x['acc_ret'])} / {fp(x['px_ret'])} | {won(x['bal'])} | {jx} |")
    return out + ['']


L += ['## 4. 같은 장부 — ISA 원화 기준 2023~ (신호 동일 · 한국 거래일 종가 체결)', '']
L += isa_md(ISA, '418660 TIGER 미국나스닥100레버리지(합성) — 2배')
if ISA1:
    L += isa_md(ISA1, '참고: 133690 TIGER 미국나스닥100 — 1배(원래 ISA 계획 상품)')
L += [f"같은 기간 QQQ 달러 장부(1절): 룰 {fp(QQQ23['rule'])} · MDD {pc(QQQ23['m_rule']['mdd'])} / B&H {fp(QQQ23['bh'])} · MDD {pc(QQQ23['m_bh']['mdd'])} (2022-12-30 종가 기준).", '', f"실행 {elapsed()}", '']
write_md(BASE / 'STAGE32_TRADE_LOG.md', L)

# ---------------------------------------------------------------- trades.csv
HEAD = ['계좌', '번호', '체결일', '구분', '체결가_종가', '수정종가', '방아쇠', 'HY_관측일', 'HY', 'HY_126일최저', 'NDX_200일선괴리(%)', '직전거래이후_계좌(%)', '직전거래이후_가격(%)', '계좌잔고(원)', '판정', '판정근거값(%)', '코멘트']
with open(BASE / 'trades.csv', 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(HEAD)
    for t in trades:
        jv = t.get('judge_x', t.get('dd90'))
        w.writerow(['QQQ(USD)', t['no'], t['date'], t['side'], f"{t['raw']:.2f}", f"{t['adj']:.4f}", t['trig'], t['hy_obs'] if t['side'] == 'SELL' and t['trig'] != 'MA' else '', f"{t['hy']:.2f}" if t['side'] == 'SELL' and t['trig'] != 'MA' else '',
                    f"{t['hy_tr']:.2f}" if t['side'] == 'SELL' and t['trig'] != 'MA' else '', f"{t['ndx_gap']*100:.2f}", f"{t['acc_ret']*100:.2f}", f"{t['qqq_ret']*100:.2f}" if t['no'] > 1 else '', f"{t['bal']:.0f}", t['judge'], f"{jv*100:.2f}" if jv is not None else '', t['comment']])
    for isa in [ISA] + ([ISA1] if ISA1 else []):
        for x in isa['rows']:
            jv = x.get('judge_x', x.get('dd90'))
            w.writerow([f"ISA {isa['code']}(KRW)", x['no'], x['date'], x['side'], f"{x['px']:.0f}", '', x['trig'], '', f"{x['hy']:.2f}" if x['side'] == 'SELL' and x['trig'] != 'MA' else '', f"{x['hy_tr']:.2f}" if x['side'] == 'SELL' and x['trig'] != 'MA' else '',
                        '', f"{x['acc_ret']*100:.2f}", f"{x['px_ret']*100:.2f}" if x['px_ret'] is not None else '', f"{x['bal']:.0f}", x['judge'], f"{jv*100:.2f}" if jv is not None else '', f"미국 신호일 {x['us_sig']}"])
print('-> trades.csv')
json.dump({'trades': trades, 'cycles': CYC, 'pain': PAIN, 'underwater': UW, 'years': YR, 'isa_418660': {k: v for k, v in ISA.items()}, 'isa_133690': ISA1, 'qqq_2023': QQQ23, 'metrics': {'rule': strip(M_RULE), 'bh': strip(M_BH)}},
          open(BASE / 'stage32_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {elapsed()} · 끝 잔고 {EQ[-1]/1e8:.2f}억 · B&H {BH[-1]/1e8:.2f}억")
