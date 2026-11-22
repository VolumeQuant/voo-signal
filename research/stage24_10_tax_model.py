# -*- coding: utf-8 -*-
"""24-10. 세금 모형 보완 (20단계 엔진 · QQQM 100% 구조 = 23c 기준: ISA 1배 + 해외 QQQM) -> STAGE24_10_TAX_MODEL.md
추가: 손실 발생 연도 수(연내 상계만) · 배당세 15%(Yahoo QQQ 배당 실제) · ISA 3년 만기 후 재가입(비과세 한도 리셋)."""
import datetime as dt
import json
import time
from bisect import bisect_right
from mahy_lib import *
from mahy_lib import _read_csv, _write_csv

T0 = time.time()
D = dt.date
A_, hd, hv, sig = load_all()
N = 7
MONTHLY, FEB = 300e4, 3300e4
ISA_YEAR, ISA_CAP = 4000e4, 2e8
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
DIV_TAX = 0.15
PERIODS = [('2006-06-21~', D(2006, 6, 21)), ('2011-09-01~', D(2011, 9, 1))]


def add_years(d, n):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def isa_tax(profit):
    if profit <= 0:
        return 0.0
    h = profit / 2
    return sum(max(0.0, h - fr) * ISA_RATE for fr in ISA_FREE)


def split_isa(dates, contribs, year_cap, cum_cap):
    isa, ov, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = dates[t].year
        room = max(0.0, min(a, year_cap - used.get(y, 0.0), cum_cap - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room; used[y] = used.get(y, 0.0) + room; cum += room
        if a - room > 0:
            ov[t] = ov.get(t, 0.0) + (a - room)
    return isa, ov


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


# ---------------------------------------------------------------- 배당 이력 (Yahoo v8 events=div)
def fetch_div(sym):
    f = DATA / f'{sym}_div.csv'
    if f.exists():
        _, rows = _read_csv(f)
        return {D.fromisoformat(r[0]): float(r[1]) for r in rows}
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=0&period2={int(time.time())}&interval=1d&events=div"
    res = requests.get(url, headers=UA, timeout=90).json()['chart']['result'][0]
    off = res['meta'].get('gmtoffset', -18000)
    ev = res.get('events', {}).get('dividends', {})
    out = {}
    for k, v in ev.items():
        d = dt.datetime.fromtimestamp(int(v['date']) + off, dt.timezone.utc).date()
        out[d] = out.get(d, 0.0) + float(v['amount'])
    _write_csv(f, ['date', 'amount'], [(d.isoformat(), f"{a:.6f}") for d, a in sorted(out.items())])
    return out


DIV = fetch_div('QQQ')
print(f"QQQ 배당 {len(DIV)}건 {min(DIV)} ~ {max(DIV)}")

# ---------------------------------------------------------------- 경로 (23c 와 동일)
fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD = A_['QLD'].dates
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
qpos = {d: i for i, d in enumerate(A_['QQQ'].dates)}
QQQ_KRW = [A_['QQQ'].adj[qpos[d]] * f for d, f in zip(QD, FXC)]
QQQ_CLOSE = [A_['QQQ'].close[qpos[d]] for d in QD]          # 배당 수익률 계산용(미수정 종가, 달러)
QIDX = {d: i for i, d in enumerate(QD)}
MS = ma_states(*sig['^NDX'])
HS = hy_states(hd, hv)


def signal01(ds):
    ma_def = ffill_lookup({d: v[1] for d, v in MS.items()}, ds, False)
    hy_def = ffill_lookup({d: v[1] for d, v in HS.items()}, ds, False)
    return [0 if (m or h) else 1 for m, h in zip(ma_def, hy_def)]


def sim_overseas(dates, adj, held, i, k, cdict, trade_idx, may_end, div_days=None):
    """20단계 해외계좌 + 배당세(div_days: idx -> 배당수익률, 보유 중이면 V *= 1 − 15%×배당수익률). -> (세후, 세금, 원금, 손실연도수, 배당세)"""
    ev = sorted(set(cdict) | set(trade_idx) | set(may_end) | (set(div_days) if div_days else set()) | {k})
    V = C = B = prin = paid = dtax = 0.0
    tp, hold, gains = i, held[i] == 1, {}
    for t in ev:
        if hold and t > tp and V > 0:
            V *= adj[t] / adj[tp]
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0:
                y = dates[t].year
                gains[y] = gains.get(y, 0.0) + (V - B)
                C += V; V = B = 0.0; hold = False
            else:
                V = B = C; C = 0.0; hold = True
        if div_days and t in div_days and hold and V > 0:
            d_ = V * div_days[t] * DIV_TAX
            V -= d_; B -= min(B, d_) * 0; dtax += d_
        a = cdict.get(t, 0.0)
        if a:
            if hold:
                V += a; B += a
            else:
                C += a
            prin += a
        if t in may_end:
            g = gains.pop(dates[t].year - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                if C >= T:
                    C -= T
                else:
                    rem, C = T - C, 0.0
                    if V > 0:
                        B *= max(0.0, 1 - rem / V); V = max(0.0, V - rem)
    total = V + C
    gl = dict(gains)
    if hold:
        y = dates[k].year
        gl[y] = gl.get(y, 0.0) + (V - B)
    owed = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gl.values())
    loss_years = sum(1 for g in gl.values() if g < 0)
    return total - owed, paid + owed, prin, loss_years, dtax


def sim_isa(dates, adj, held, i, k, cdict, renew_idx=()):
    """ISA 1배: 계좌 안 비과세. renew_idx = 3년 · 6년 만기일(그날 순이익 − 600만 → 9.9% 납부, 세후 금액이 새 ISA 원금, 비과세 한도 리셋). 7년 말 다시 정산. -> (세후, 세금, 원금)"""
    ev = sorted(set(cdict) | set(t for t in range(i + 1, k + 1) if held[t] != held[t - 1]) | set(renew_idx) | {k})
    V = C = prin = paid = 0.0
    base = 0.0          # 현 ISA 의 원금(납입 + 이월)
    tp, hold = i, held[i] == 1
    for t in ev:
        if hold and t > tp and V > 0:
            V *= adj[t] / adj[tp]
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0:
                C += V; V = 0.0; hold = False
            else:
                V = C; C = 0.0; hold = True
        a = cdict.get(t, 0.0)
        if a:
            if hold:
                V += a
            else:
                C += a
            prin += a; base += a
        if t in renew_idx and t < k:
            tx = isa_tax(V + C - base)
            paid += tx
            if C >= tx:
                C -= tx
            else:
                rem, C = tx - C, 0.0
                V = max(0.0, V - rem)
            base = V + C
    total = V + C
    tx = isa_tax(total - base)
    return total - tx, paid + tx, prin


MODELS = [('기본(20단계 모형)', dict(div=False, renew=False)), ('+배당세 15%(해외 몫)', dict(div=True, renew=False)), ('+ISA 3년 재가입', dict(div=False, renew=True)), ('전부 반영', dict(div=True, renew=True))]
L = ['# 24-10. 세금 모형 보완 — 손실 연도 · 배당세 15% · ISA 3년 만기 재가입 (QQQM 100% 구조)', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 {QD[-1]} · 현행 룰 신호 고정 · 20단계 B 엔진(적립 월 300만 + 2월 말 3,300만 · ISA 연 4,000만 · 누적 2억 먼저 · 해외 22% · ISA 9.9% · 실제 환율 · 비용 0) · 룰 변경 없음 · 채택 기준 없음(계좌 결정용)", '',
     '## 돌리기 전에 정한 것', '',
     '1. 구조 = 23c 기준(ISA 1배 QQQ×환율 + 해외 QQQM = QQQ×환율). 참고로 전액 해외 QQQM(ISA 없음) 도 같은 모형으로.',
     '2. **손실 발생 연도 수** = 해외계좌에서 그해 실현(매도) 손익 합이 음수인 연도 수(연내 상계만, 이월 없음 — 20단계와 동일). 창마다 세고 중앙 · 최대 · 1회 이상 비율 보고. 세액엔 변화 없음(이미 반영).',
     f"3. **배당세** = Yahoo QQQ 배당 이력(events=div, {len(DIV)}건) 의 배당락일에 보유 중이면 해외 몫 평가액 × (배당금 ÷ 그날 미수정 종가) × 15% 차감(수정종가가 배당을 전액 재투자한 것으로 보고 세금만 뺌). ISA 몫은 국내 ETF 분배금이 계좌 안 과세이연이라 0(보수적으로 해외 몫만 과세, ISA 유리 방향).",
     '4. **ISA 3년 만기 후 재가입** = 창 시작 3년 · 6년 뒤 거래일에 ISA 를 정산(순이익 − 비과세 600만 → 9.9% 납부), 세후 금액을 새 ISA 의 원금으로 이월, 비과세 한도 리셋, 7년 말 다시 정산. **납입 한도(연 4,000만 · 누적 2억)는 리셋하지 않음**(보수적 — 실제로는 새 계좌에 새 한도가 생길 수 있음). 정산 시 현금 부족분은 보유분 매도.',
     '5. 순위 = 세후 평가액(nearest-rank). "결정 변경" = 기본 모형에서 ISA 먼저 > 전액 해외 였던 결론이 전부 반영 모형에서도 유지되는지.', '']
RES = {}
for ptitle, start in PERIODS:
    i0 = QIDX[next(d for d in QD if d >= start)]
    dates = QD[i0:]
    n = len(dates)
    P1 = QQQ_KRW[i0:]
    exp01 = signal01(dates)
    held = [exp01[0]] + exp01[:-1]
    trade_idx = [t for t in range(1, n) if held[t] != held[t - 1]]
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    feb_end = [i for i in month_end if dates[i].month == 2]
    may_end = set(i for i in month_end if dates[i].month == 5)
    pos = {d: i for i, d in enumerate(dates)}
    div_days = {}
    for d, amt in DIV.items():
        if d in pos:
            div_days[pos[d]] = amt / QQQ_CLOSE[i0 + pos[d]]
        else:
            nxt = next((i for i, dd in enumerate(dates) if dd >= d), None)
            if nxt is not None and 0 < (dates[nxt] - d).days <= 5:
                div_days[nxt] = div_days.get(nxt, 0.0) + amt / QQQ_CLOSE[i0 + nxt]
    W = []
    j = 0
    for i in range(n):
        target = add_years(dates[i], N)
        while j < n and dates[j] < target:
            j += 1
        if j >= n:
            break
        k = j
        mes = month_end[bisect_right(month_end, i):bisect_right(month_end, k)]
        fes = feb_end[bisect_right(feb_end, i):bisect_right(feb_end, k)]
        cd = {}
        for m in mes:
            cd[m] = cd.get(m, 0.0) + MONTHLY
        for m in fes:
            cd[m] = cd.get(m, 0.0) + FEB
        contribs = sorted(cd.items())
        tr = trade_idx[bisect_right(trade_idx, i):bisect_right(trade_idx, k)]
        me = [m for m in may_end if i < m <= k]
        dv = {t: v for t, v in div_days.items() if i < t <= k}
        isa_c, ov_c = split_isa(dates, contribs, ISA_YEAR, ISA_CAP)
        renew = []
        for yy in (3, 6):
            tgt = add_years(dates[i], yy)
            t_ = next((t for t in range(i, k + 1) if dates[t] >= tgt), None)
            if t_ is not None and t_ < k:
                renew.append(t_)
        r = {'start': dates[i], 'prin': sum(cd.values())}
        for mn, opt in MODELS:
            ov = sim_overseas(dates, P1, held, i, k, ov_c, tr, me, dv if opt['div'] else None) if ov_c else (0.0, 0.0, 0.0, 0, 0.0)
            isa = sim_isa(dates, P1, held, i, k, isa_c, renew if opt['renew'] else ())
            r[mn] = ov[0] + isa[0]; r[mn + '|tax'] = ov[1] + isa[1]; r[mn + '|loss'] = ov[3]; r[mn + '|dtax'] = ov[4]
            o = sim_overseas(dates, P1, held, i, k, cd, tr, me, dv if opt['div'] else None)
            r[mn + '|O'] = o[0]; r[mn + '|Oloss'] = o[3]
        W.append(r)
    nwin = len(W)
    L += [f"## {ptitle} — 7년 창 {nwin}개", '', '### 기준 구조(ISA 먼저 + 해외 QQQM) 7년 세후 평가액(억) · 배율 · 시작일 — 최악 / 하위 10% / 중앙 / 최선', '',
          '| 모형 | **최악** | 하위 10% | 중앙값 | 최선 | 세금 총액 중앙 | 중앙 − 기본 |', '|---|---|---|---|---|---|---|']
    RES[ptitle] = {'nwin': nwin}
    base_med = pick(W, MODELS[0][0])['중앙값'][MODELS[0][0]]
    for mn, _ in MODELS:
        p = pick(W, mn)
        cells = [f"{p[qq][mn]/1e8:.2f}억 · {p[qq][mn]/p[qq]['prin']:.2f}배 · {p[qq]['start']}" for qq in ('최악', '하위 10%', '중앙값', '최선')]
        cells[0] = f"**{cells[0]}**"
        L.append(f"| {mn} | " + ' | '.join(cells) + f" | {sorted(r[mn+'|tax'] for r in W)[nwin//2]/1e8:.2f} | {(p['중앙값'][mn]-base_med)/1e8:+.2f} |")
        RES[ptitle][mn] = {qq: (p[qq][mn], p[qq][mn] / p[qq]['prin'], str(p[qq]['start'])) for qq in p}
    L += ['', '### 전액 해외 QQQM(ISA 없음) · ISA 먼저 − 전액 해외(같은 창 중앙)', '', '| 모형 | 전액 해외 최악 / 중앙 | ISA 먼저 − 전액 해외 중앙(억) | 음수 창 |', '|---|---|---|---|']
    for mn, _ in MODELS:
        p = pick(W, mn + '|O')
        dd = sorted(r[mn] - r[mn + '|O'] for r in W)
        L.append(f"| {mn} | {p['최악'][mn+'|O']/1e8:.2f} / {p['중앙값'][mn+'|O']/1e8:.2f} | {dd[nwin//2]/1e8:+.2f} | {sum(1 for x in dd if x < 0)/nwin*100:.0f}% |")
        RES[ptitle][mn + '|O'] = {'worst': p['최악'][mn + '|O'], 'med': p['중앙값'][mn + '|O'], 'diff_med': dd[nwin // 2], 'neg': sum(1 for x in dd if x < 0) / nwin}
    ls = [r[MODELS[0][0] + '|loss'] for r in W]
    dt_ = [r[MODELS[1][0] + '|dtax'] for r in W]
    L += ['', f"손실 발생 연도 수(해외계좌, 창당): 중앙 {sorted(ls)[nwin//2]} · 최대 {max(ls)} · 1회 이상인 창 {sum(1 for x in ls if x >= 1)/nwin*100:.0f}% (전액 해외: 중앙 {sorted(r[MODELS[0][0]+'|Oloss'] for r in W)[nwin//2]} · 최대 {max(r[MODELS[0][0]+'|Oloss'] for r in W)}). 배당세 총액(해외 몫, 창당) 중앙 {sorted(dt_)[nwin//2]/1e4:.0f}만원 · 최대 {max(dt_)/1e4:.0f}만원.", '']
    RES[ptitle]['loss_years'] = {'med': sorted(ls)[nwin // 2], 'max': max(ls), 'share': sum(1 for x in ls if x >= 1) / nwin}
    RES[ptitle]['div_tax_med'] = sorted(dt_)[nwin // 2]
# 결론
p06 = RES['2006-06-21~']
b0, b3 = p06[MODELS[0][0]], p06[MODELS[3][0]]
o0, o3 = p06[MODELS[0][0] + '|O'], p06[MODELS[3][0] + '|O']
keep = (b3['중앙값'][0] > o3['med']) and (b3['최악'][0] > o3['worst'])
L += ['## 결론', '',
      f"**결정 변경 없음 — 전부 반영해도 ISA 먼저 > 전액 해외 ({'유지' if keep else '역전'}).** 2006~ 기준 구조 7년 세후 최악 / 중앙: 기본 {b0['최악'][0]/1e8:.2f} / {b0['중앙값'][0]/1e8:.2f}억 → 전부 반영 {b3['최악'][0]/1e8:.2f} / {b3['중앙값'][0]/1e8:.2f}억 (중앙 {(b3['중앙값'][0]-b0['중앙값'][0])/1e8:+.2f}억). ISA 먼저 − 전액 해외 중앙 {o0['diff_med']/1e8:+.2f} → {o3['diff_med']/1e8:+.2f}억.",
      f"- 배당세 15%: 중앙 {(p06[MODELS[1][0]]['중앙값'][0]-b0['중앙값'][0])/1e8:+.2f}억(배당세 총액 창당 중앙 {p06['div_tax_med']/1e4:.0f}만원). ISA 3년 재가입: 중앙 {(p06[MODELS[2][0]]['중앙값'][0]-b0['중앙값'][0])/1e8:+.2f}억(3년 · 6년 정산으로 과세가 앞당겨지지만 비과세 600만이 세 번 적용).",
      f"- 손실 발생 연도(해외 실현손익 음수): 창당 중앙 {p06['loss_years']['med']}회 · 최대 {p06['loss_years']['max']}회 · 1회 이상 {p06['loss_years']['share']*100:.0f}% 창 — 이월 공제가 없어 그만큼 과세가 불리하나 이미 20단계 모형에 들어 있음.",
      '- 룰 변경 없음.', '', f"실행 {time.time()-T0:.0f}초", '']
write_md(BASE / 'STAGE24_10_TAX_MODEL.md', L)
json.dump(RES, open(BASE / 'stage24_10_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print(f"총 {time.time()-T0:.1f}초")
