# -*- coding: utf-8 -*-
"""20단계. ISA(TIGER 418660) + 해외 QLD 혼합 — 추적비용 실측(A) 과 세후 7년 롤링(B) -> STAGE20_ISA_QLD.md
A. 418660(TIGER 미국나스닥100레버리지(합성), 환노출) 일별 종가 vs QLD 수정종가 × USD/KRW. 409820(KODEX, 합성 H = 환헤지)은 QLD 달러와 비교(참고).
B. 19단계 적립(월 300만 + 2월 말 3,300만) 롤링에 계좌 배분(ISA 연 4,000만 · 누적 2억 먼저, 나머지 QLD 해외계좌) + 세금.
   QLD 계좌: 룰 매도 체결마다 실현이익, 연 합산 − 250만 공제 후 22%, 다음 해 5월 말 계좌에서 유출. 손실은 같은 해 이익과만 상계.
   ISA: 계좌 내 비과세, 7년 말 인출 가정 순이익 − 비과세(본인 200 · 아내 400만) 후 9.9%. ISA 몫 경로 = 룰 QLD 경로 − A 의 연 추가비용(거래일 일할, 보유일만).
   세금 · 추적비용 외 비용 0 · 이자 0 · 환율 변동 미반영(두 계좌 같은 노출). 룰 변경 없음. 채택 기준 없음."""
import datetime as dt
import json
import math
import re
import time
from bisect import bisect_left, bisect_right
from mahy_lib import *
from mahy_lib import _read_csv, _write_csv

T0 = time.time()
D = dt.date
TODAY = D.today()
A_, hd, hv, sig = load_all()
N = 7
MONTHLY, FEB = 300e4, 3300e4
ISA_YEAR, ISA_CAP = 4000e4, 2e8          # 부부 합산 연 4,000만 · 누적 1억 × 2
TAX_RATE, DEDUCT = 0.22, 250e4
ISA_RATE, ISA_FREE = 0.099, (200e4, 400e4)
PERIODS = [('2006-06-21~ (QLD 상장 이후 · 2008 포함 · 2000 없음)', D(2006, 6, 21)), ('2011-09-01~ (2008 도 없음)', D(2011, 9, 1))]
EVENTS_A = [('2022-09 (CPI 쇼크 9/13)', D(2022, 9, 1), D(2022, 9, 30)), ('2024-08-05 전후', D(2024, 8, 1), D(2024, 8, 9)), ('2025-04 관세 쇼크', D(2025, 4, 1), D(2025, 4, 15))]
NAVER = 'https://api.finance.naver.com/siseJson.naver?symbol={code}&requestType=1&startTime=20210101&endTime={end}&timeframe=day'


# ---------------------------------------------------------------- A. 데이터
def fetch_naver(code):
    """네이버 금융 siseJson (일별 시가·고가·저가·종가·거래량) -> (dates, close). data/krx_<code>.csv 캐시. 당일(장중 가능) 제외."""
    f = DATA / f'krx_{code}.csv'
    if f.exists():
        _, rows = _read_csv(f)
        return [D.fromisoformat(r[0]) for r in rows], [float(r[1]) for r in rows]
    txt = requests.get(NAVER.format(code=code, end=TODAY.strftime('%Y%m%d')), headers=UA, timeout=60).text
    rows = re.findall(r'\["(\d{8})",\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)', txt)
    out = [(D(int(r[0][:4]), int(r[0][4:6]), int(r[0][6:])), float(r[4])) for r in rows]
    out = [(d, c) for d, c in out if d < TODAY and c > 0]
    _write_csv(f, ['date', 'close'], [(d.isoformat(), f"{c:.2f}") for d, c in out])
    return [d for d, _ in out], [c for _, c in out]


def align(k_dates, k_close, us_dates, us_px):
    """한국 거래일 t ↔ t 보다 앞선 마지막 미국 거래일(미국 t−1 종가 = 한국 t 새벽). 마지막 미국 거래일에 처음 닿는 한국 날짜까지만.
    -> rows [(t, K, u, U, normal)] normal = 직전 한국 거래일과 짝지은 미국 거래일이 정확히 연속(한·미 휴장 없음)"""
    rows, prev_ui = [], None
    for t, kc in zip(k_dates, k_close):
        ui = bisect_left(us_dates, t) - 1
        if ui < 0:
            continue
        normal = prev_ui is not None and ui == prev_ui + 1
        rows.append((t, kc, us_dates[ui], us_px[ui], normal, ui))
        prev_ui = ui
        if ui == len(us_dates) - 1:
            break
    return rows


def track_stats(rows):
    """정상 짝 일일 수익률 차이(K − U) 평균 · 표준편차, 연도별 누적, 전체 기하 연율."""
    diffs, by_year = [], {}
    for p, q in zip(rows, rows[1:]):
        if not q[4]:
            continue
        dk, du = q[1] / p[1] - 1, q[3] / p[3] - 1
        diffs.append((q[0], dk, du, dk - du))
    m = sum(x[3] for x in diffs) / len(diffs)
    sd = math.sqrt(sum((x[3] - m) ** 2 for x in diffs) / (len(diffs) - 1))
    years = sorted({r[0].year for r in rows})
    yr = []
    for y in years:
        rr = [r for r in rows if r[0].year == y]
        prev = [r for r in rows if r[0] < rr[0][0]]
        base = prev[-1] if prev else rr[0]            # 전년 마지막 날 기준(첫해는 첫날)
        rk, ru = rr[-1][1] / base[1] - 1, rr[-1][3] / base[3] - 1
        nd = sum(1 for x in diffs if x[0].year == y)
        yr.append((y, base[0], rr[-1][0], rk, ru, rk - ru, (1 + rk) / (1 + ru) - 1, nd))
    yrs = (rows[-1][0] - rows[0][0]).days / 365.25
    rk, ru = rows[-1][1] / rows[0][1], rows[-1][3] / rows[0][3]
    geo = (rk / ru) ** (1 / yrs) - 1
    return {'n': len(diffs), 'mean_d': m, 'sd_d': sd, 'ann_mean': m * 252, 'ann_sd': sd * math.sqrt(252), 'years': yr, 'geo_ann': geo, 'yrs': yrs,
            'k_tot': rk - 1, 'u_tot': ru - 1, 'diffs': diffs, 'n_abnormal': sum(1 for q in rows[1:] if not q[4])}


def event_rows(rows, d0, d1, thr=0.05):
    out = []
    for p, q in zip(rows, rows[1:]):
        if d0 <= q[0] <= d1:
            dk, du = q[1] / p[1] - 1, q[3] / p[3] - 1
            if abs(du) >= thr or abs(dk) >= thr:
                out.append((q[0], q[2], dk, du, dk - du, q[4]))
    return out


L = ['# 20단계. ISA(TIGER 418660) + 해외 QLD 혼합 — 추적비용 실측과 세후 7년 결과', '',
     f"생성 {dt.datetime.now():%Y-%m-%d %H:%M} · 데이터 끝 QLD {A_['QLD'].dates[-1]} · 현행 룰 변경 없음(MA200 15/15 · HY 126·1.0·5/20, 신호 ^NDX) · 채택 기준 없음(계좌 결정용)", '',
     '> 단순화 가정(제가 정한 것 포함): ① 환율은 **실제 USD/KRW 경로를 각 창에 적용**(원화 기준 평가 · 세금). 418660 은 **원화환산 지수의 2배**라 환노출이 QLD(1배)의 2배(A 에서 확인) — ISA 몫 경로에 그대로 반영. ② QLD 계좌 양도세는 1인(공제 250만 1회) · 배당세 · 환전 비용 · 거래 비용 0. ③ ISA 연 한도는 달력 연도 기준 4,000만(부부 합산), 미사용 한도 이월 없음, 납입은 부부 절반씩 · 비과세 본인 200 · 아내 400만 각각 적용. ④ ISA 몫의 추적비용은 보유일에만 거래일 일할(현금 보유일은 0). ⑤ 세후 평가액의 기본은 **7년 말 전량 매도(청산) 가정**(ISA 인출과 맞춤) — 해외계좌 미청산(실현분 세금만 차감) 값도 병기. ⑥ 2000 년형 없음(QLD 2006-06 상장). 추적비용 표본은 418660 상장 2022-02-22 이후 약 3.7년.', '']
RES = {}

# ---------------------------------------------------------------- A
fx_d, fx_c, _ = fetch_yahoo('KRW=X')
fx = ffill_lookup(dict(zip(fx_d, fx_c)), A_['QLD'].dates, None)
qld_krw = [a * f for a, f in zip(A_['QLD'].adj, fx)]
L += ['## A. 추적비용 실측', '',
      '소스: 418660 · 409820 일별 종가 = 네이버 금융 siseJson API(KRX 종가, 원) → `data/krx_418660.csv` · `krx_409820.csv`. QLD 수정종가(배당 재투자) = Yahoo v8. USD/KRW = Yahoo `KRW=X` 종가(QLD 와 같은 미국 날짜, 결측 전일 채움) → `data/KRW=X.csv`.', '',
      '정렬: 한국 거래일 t 의 종가는 그 날 새벽 끝난 **미국 t−1 거래일** 종가와 짝(t 보다 앞선 마지막 미국 거래일). 일일 차이 통계는 **정상 짝**(직전 한국 거래일과 짝지은 미국 거래일이 바로 연속 = 어느 쪽도 휴장 없음)만 사용하고, 연도별 · 전체 누적은 휴장 상관없이 양 끝 가격으로 계산. 국내 ETF 는 한국 장중 나스닥 선물 · 환율 움직임을 반영하므로 일일 차이의 표준편차는 시차 잡음이 대부분이고 **평균(연율)** 이 비용. 418660 은 분배금 없음(합성 재투자), QLD 는 수정종가라 둘 다 총수익 기준.', '']
TRK = {}
for code, nm, us_px, lab in [('418660', 'TIGER 미국나스닥100레버리지(합성) — 환노출', qld_krw, 'QLD 원화(QLD × USD/KRW)'),
                             ('409820', 'KODEX 미국나스닥100레버리지(합성 H) — 환헤지 · 참고', A_['QLD'].adj, 'QLD 달러(헤지 비용 포함 비교)')]:
    kd, kc = fetch_naver(code)
    rows = align(kd, kc, A_['QLD'].dates, us_px)
    st = track_stats(rows)
    TRK[code] = (rows, st)
    L += [f"### {code} {nm} vs {lab}", '',
          f"기간 {rows[0][0]} ~ {rows[-1][0]} ({st['yrs']:.2f}년, 한국 거래일 {len(rows)}일 · 정상 짝 {st['n']}일 · 비정상(휴장 끼임) {st['n_abnormal']}일) · 상장 첫 거래일(네이버 자료 기준) {kd[0]}", '',
          '| 항목 | 값 |', '|---|---|',
          f"| 일일 수익률 차이(국내 − QLD) 평균 | {st['mean_d']*1e4:+.2f} bp/일 → **연율 {st['ann_mean']*100:+.2f}%** (음수 = 국내 상품이 그만큼 비쌈) |",
          f"| 일일 차이 표준편차 | {st['sd_d']*100:.2f}%/일 (연율 {st['ann_sd']*100:.1f}%) — 시차 잡음 |",
          f"| 전체 누적 | 국내 {st['k_tot']*100:+.1f}% vs QLD {st['u_tot']*100:+.1f}% → 비율 기하 연율 **{st['geo_ann']*100:+.2f}%/년** |", '',
          '| 연도 | 기준일 → 끝 | 국내 수익 | QLD 수익 | 차이(%p) | 상대(국내/QLD − 1) | 정상 짝 일수 |', '|---|---|---|---|---|---|---|']
    for y, b, e, rk, ru, df, rel, nd in st['years']:
        L.append(f"| {y} | {b} → {e} | {rk*100:+.1f}% | {ru*100:+.1f}% | {df*100:+.1f} | {rel*100:+.1f}% | {nd} |")
    L.append('')
    RES[f'track_{code}'] = {k: v for k, v in st.items() if k not in ('diffs',)}
rows418, st418 = TRK['418660']
EVENT_LINES = []
big = [x for x in st418['diffs'] if abs(x[2]) >= 0.05]
L += ['', f"전 기간 정상 짝 중 |QLD 원화 일일 수익률| ≥ 5% 인 날 {len(big)}일: 차이 평균 {sum(x[3] for x in big)/len(big)*1e4:+.0f} bp · 평균 절대 차이 {sum(abs(x[3]) for x in big)/len(big)*100:.2f}%p "
      f"(전체 정상 짝 평균 절대 차이 {sum(abs(x[3]) for x in st418['diffs'])/st418['n']*100:.2f}%p). 하락일(QLD 원화 ≤ −5%)만 {sum(1 for x in big if x[2] < 0)}일: 차이 평균 {(sum(x[3] for x in big if x[2] < 0)/max(1,sum(1 for x in big if x[2] < 0)))*1e4:+.0f} bp.", '']

# ---- 환노출 배수 점검 + 벤치마크 대비 비용 (제가 정한 것: 명세의 'QLD × 환율' 은 환노출 1배, 418660 은 원화환산 지수의 2배라 환노출 2배)
FXU = dict(zip(A_['QLD'].dates, fx))
QA = dict(zip(A_['QLD'].dates, A_['QLD'].adj))
me_rows = [r for r, nxt in zip(rows418, rows418[1:] + [None]) if nxt is None or nxt[0].month != r[0].month]
xs, ys = [], []
for p, q in zip(me_rows, me_rows[1:]):
    rk, ru, rf = q[1] / p[1] - 1, q[3] / p[3] - 1, FXU[q[2]] / FXU[p[2]] - 1
    xs.append(rf)
    ys.append(rk - ru)
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
sxx = sum((x - mx) ** 2 for x in xs)
slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
corr = slope * math.sqrt(sxx / sum((y - my) ** 2 for y in ys))
ndx = ffill_lookup(dict(zip(A_['^NDX'].dates, A_['^NDX'].close)), A_['QLD'].dates, None)
bm_usd, bm_krw = [1.0], [1.0]
for i in range(1, len(ndx)):
    bm_usd.append(bm_usd[-1] * (1 + 2 * (ndx[i] / ndx[i - 1] - 1)))
    bm_krw.append(bm_krw[-1] * (1 + 2 * (ndx[i] * fx[i] / (ndx[i - 1] * fx[i - 1]) - 1)))
rows_bm = align([r[0] for r in rows418], [r[1] for r in rows418], A_['QLD'].dates, bm_krw)
BMK = {r[0]: r[3] for r in rows_bm}
st_bm = track_stats(rows_bm)
u0, u1 = rows418[0][2], rows418[-1][2]
ui0, ui1 = A_['QLD'].dates.index(u0), A_['QLD'].dates.index(u1)
qd = [(A_['QLD'].adj[i] / A_['QLD'].adj[i - 1] - 1) - (bm_usd[i] / bm_usd[i - 1] - 1) for i in range(ui0 + 1, ui1 + 1)]
q_mean = sum(qd) / len(qd)
q_geo = ((A_['QLD'].adj[ui1] / A_['QLD'].adj[ui0]) / (bm_usd[ui1] / bm_usd[ui0])) ** (1 / st418['yrs']) - 1
d_T, d_Q = st_bm['ann_mean'], q_mean * 252
C_ANN = d_Q - d_T                 # 양수 = TIGER 가 QLD 보다 연 그만큼 비쌈
C_GEO = q_geo - st_bm['geo_ann']
L += ['### 환노출 배수 점검 · 벤치마크 대비 비용 (제가 정한 것)', '',
      f"418660 의 기초지수는 **NASDAQ-100 원화환산 지수의 일간 2배** 라 환율 노출도 2배다(QLD × 환율은 환율 노출 1배). 점검: 월간 수익률로 (418660 − QLD원화) 를 환율 월간 수익률에 회귀 → 기울기 **{slope:.2f}** (상관 {corr:.2f}, n={len(xs)}개월). 기울기 ≈ 1 = 환율 노출이 QLD원화보다 1배 더 많음 = 총 2배. 위 '누적 +{(st418['k_tot']-st418['u_tot'])*100:.0f}%p 초과' 는 비용이 아니라 원화 약세 × 2배 노출 효과.", '',
      '그래서 비용은 각자 **자기 무비용 벤치마크**(일간 2배 복리, 지수는 가격지수라 배당만큼 둘 다 유리하게 나오지만 차이는 상쇄) 대비로 재고, 둘의 차이를 연 추가비용으로 쓴다:', '',
      '| 비교 | 일일 차이 평균(연율) | 기하 연율 | 뜻 |', '|---|---|---|---|',
      f"| 418660 − 2×(NDX×USD/KRW) 벤치 (정상 짝 {st_bm['n']}일) | {d_T*100:+.2f}% | {st_bm['geo_ann']*100:+.2f}% | 국내 상품의 보수 · 스왑 · 괴리 · 원화 조달 |",
      f"| QLD − 2×NDX 벤치 (같은 미국 기간 {len(qd)}일) | {d_Q*100:+.2f}% | {q_geo*100:+.2f}% | QLD 의 보수 · 달러 조달 |",
      f"| **차이 = TIGER 연 추가비용 c** | **{C_ANN*100:+.2f}%/년** | {C_GEO*100:+.2f}%/년 | 양수 = TIGER 가 QLD 보다 비쌈 |", '',
      '| 연도 | 418660 | 2×NDX원화 벤치 | 상대(국내/벤치 − 1) | QLD | 2×NDX 벤치 | 상대(QLD/벤치 − 1) |', '|---|---|---|---|---|---|---|']
for (y, b, e, rk, ru, df, rel, nd) in st_bm['years']:
    i0, i1 = A_['QLD'].dates.index([r for r in rows418 if r[0] == b][0][2]), A_['QLD'].dates.index([r for r in rows418 if r[0] == e][0][2])
    rq, rb = A_['QLD'].adj[i1] / A_['QLD'].adj[i0] - 1, bm_usd[i1] / bm_usd[i0] - 1
    L.append(f"| {y} | {rk*100:+.1f}% | {ru*100:+.1f}% | {rel*100:+.1f}% | {rq*100:+.1f}% | {rb*100:+.1f}% | {((1+rq)/(1+rb)-1)*100:+.1f}% |")
r23 = [r for r in rows418 if r[0] >= D(2022, 12, 29)]
i23, i_end = A_['QLD'].dates.index(r23[0][2]), ui1
y23 = (r23[-1][0] - r23[0][0]).days / 365.25
g_T23 = ((r23[-1][1] / r23[0][1]) / (BMK[r23[-1][0]] / BMK[r23[0][0]])) ** (1 / y23) - 1
g_Q23 = ((A_['QLD'].adj[i_end] / A_['QLD'].adj[i23]) / (bm_usd[i_end] / bm_usd[i23])) ** (1 / y23) - 1
L += ['', f"상장 첫해(2022, 418660 이 벤치를 +3.3% 이긴 해 — 상장 초 괴리 가능성) 를 빼고 2022-12-29~ 만 보면: 418660 기하 {g_T23*100:+.2f}% · QLD {g_Q23*100:+.2f}% → 차이 **{(g_Q23-g_T23)*100:+.2f}%/년** ({y23:.1f}년). 두 값(전 기간 {C_GEO*100:+.2f} · 2023~ {(g_Q23-g_T23)*100:+.2f}) 사이가 c 의 현실적 범위."]
RES['c_geo_2023'] = g_Q23 - g_T23
L += ['', f"일일 차이 평균(연율)과 기하 연율이 418660 쪽에서 크게 다른({d_T*100:+.2f}% vs {st_bm['geo_ann']*100:+.2f}%) 이유: 국내 ETF 일일 수익률은 시차 · 괴리 변동으로 벤치보다 분산이 커서 산술평균이 분산 차이(−σ²/2)만큼 낮게 나온다. 보유자가 실제 얻는 것은 두 끝 가격의 비율이므로 **기하 연율이 비용**이고, QLD 쪽은 시차가 없어 둘이 거의 같다({d_Q*100:+.2f}% vs {q_geo*100:+.2f}%).", '',
      f"**B 의 기본 c = 0**(사용자 결정: TIGER 와 QLD 비용 같다고 봄). 실측 기하 c = {C_GEO*100:+.2f}%/년(음수 = TIGER 가 QLD 보다 연 {abs(C_GEO)*100:.2f}%p 유리 — QLD 의 달러 조달비용 · 보수 0.95% vs TIGER 의 원화 조달비용 · 보수 0.25%) 은 **2022~26 금리차 환경에서의 실측이고 지속 보장이 없어 참고열**로만. 일일 산술평균 정의(c = {C_ANN*100:+.2f}%) 는 환노출 2배 상품에 맞지 않는 정의라 폐기. 명세 글자 그대로(418660 − QLD×환율) {-st418['ann_mean']*100:+.2f}%/년도 환노출 차이가 섞여 비용이 아님. 418660 현재 괴리율 ≈ 0(2026-11-10 네이버 NAV 33,321 vs 종가 33,335, +0.04%)이라 끝점 괴리가 기하 연율을 왜곡하지 않음(시작점 상장일 괴리는 미확인).", '']
L += ['### 점검: 급락 구간의 일일 수익률 차이 (|수익률| ≥ 5% 인 날 · 미국 날짜 = 짝지은 미국 거래일 · 벤치 = 2×NDX 원화환산 일간 복리)', '',
      '| 구간 | 한국 날짜 | 미국 날짜 | 418660 | QLD 원화(환 1배) | 차이(%p) | 벤치(환 2배) | 418660 − 벤치(%p) | 짝 |', '|---|---|---|---|---|---|---|---|---|']
EV = {}
for nm, d0, d1 in EVENTS_A:
    er = event_rows(rows418, d0, d1)
    EV[nm] = er
    for t, u, dk, du, df, normal in er:
        tp = max(x[0] for x in rows418 if x[0] < t)
        db = BMK[t] / BMK[tp] - 1
        L.append(f"| {nm} | {t} | {u} | {dk*100:+.1f}% | {du*100:+.1f}% | {df*100:+.1f} | {db*100:+.1f}% | {(dk-db)*100:+.1f} | {'정상' if normal else '휴장 끼임'} |")
L += ['', '| 구간 | 한국 날짜 범위 | 418660 누적 | 벤치(환 2배) 누적 | 차이(%p) | QLD 원화(환 1배) 누적 |', '|---|---|---|---|---|---|']
for nm, d0, d1 in EVENTS_A:
    seg = [r for r in rows418 if d0 <= r[0] <= d1]
    pre = max(r for r in rows418 if r[0] < seg[0][0])
    ck, cb, cu = seg[-1][1] / pre[1] - 1, BMK[seg[-1][0]] / BMK[pre[0]] - 1, seg[-1][3] / pre[3] - 1
    L.append(f"| {nm} | {pre[0]} → {seg[-1][0]} | {ck*100:+.1f}% | {cb*100:+.1f}% | {(ck-cb)*100:+.1f} | {cu*100:+.1f}% |")
bigb = [x for x in st_bm['diffs'] if abs(x[2]) >= 0.05]
dn = [x for x in bigb if x[2] < 0]
L += ['', f"벤치 대비: 정상 짝 중 |벤치 일일| ≥ 5% 인 날 {len(bigb)}일 차이 평균 {sum(x[3] for x in bigb)/len(bigb)*1e4:+.0f} bp · 평균 절대 차이 {sum(abs(x[3]) for x in bigb)/len(bigb)*100:.2f}%p (전체 {sum(abs(x[3]) for x in st_bm['diffs'])/st_bm['n']*100:.2f}%p) · 하락일(≤ −5%) {len(dn)}일 차이 평균 {sum(x[3] for x in dn)/max(1,len(dn))*1e4:+.0f} bp. 큰 날의 차이는 대부분 **시차**(한국 장중 선물 · 환율이 먼저 반영) 로, 다음 날 반대 부호로 되돌아온다(위 표 2024-08-05/06 · 2025-04-07/08).", '']
RES['c_ann'], RES['c_geo'], RES['fx_slope'], RES['fx_corr'], RES['d_T'], RES['d_Q'], RES['c_used_in_B'] = C_ANN, C_GEO, slope, corr, d_T, d_Q, 0.0
RES['track_418660_bm'] = {k: v for k, v in st_bm.items() if k != 'diffs'}

# ---------------------------------------------------------------- B
# 환율 정리(제가 정한 것): Yahoo KRW=X 주말 날짜 제거 + 하루 튀고 다음 날 되돌아오는 값(>3% 뒤 1.5% 이내 복귀)은 양옆 평균으로 보정
fxd = [(d, c) for d, c in zip(fx_d, fx_c) if d.weekday() < 5]
vals = [c for _, c in fxd]
FX_FIX = []
for i in range(1, len(vals) - 1):
    if abs(vals[i] / vals[i - 1] - 1) > 0.03 and abs(vals[i + 1] / vals[i - 1] - 1) < 0.015:
        FX_FIX.append((fxd[i][0], vals[i], (vals[i - 1] + vals[i + 1]) / 2))
        vals[i] = (vals[i - 1] + vals[i + 1]) / 2
QD, QADJ = A_['QLD'].dates, A_['QLD'].adj
FXC = ffill_lookup({d: v for (d, _), v in zip(fxd, vals)}, QD, None)
QIDX = {d: i for i, d in enumerate(QD)}
# 전 기간(QLD 거래일) 원화 경로: QLD 몫 = QLD 달러 × 환율 · ISA 몫 = 2×(NDX×환율) 일간 복리 + (QLD − 2×NDX) 당일 차이(= QLD 와 같은 비용) · 벤치 그대로(비용 0, 명세 글자 그대로)
QLD_KRW, ISA_IDX, BM_KRW = [QADJ[0] * FXC[0]], [1.0], [1.0]
for i in range(1, len(QD)):
    rn = ndx[i] / ndx[i - 1] - 1
    rnk = ndx[i] * FXC[i] / (ndx[i - 1] * FXC[i - 1]) - 1
    rq = QADJ[i] / QADJ[i - 1] - 1
    QLD_KRW.append(QADJ[i] * FXC[i])
    ISA_IDX.append(ISA_IDX[-1] * (1 + 2 * rnk + (rq - 2 * rn)))
    BM_KRW.append(BM_KRW[-1] * (1 + 2 * rnk))


def rule_path(start):
    d, exp, eq, tr, _ = run_rule(A_['QLD'], sig['^NDX'], hd, hv, start)
    held = [exp[0]] + list(exp[:-1])          # t 종가 체결 후 보유 상태 (simulate 와 동일)
    i0, i1 = QIDX[d['dates'][0]], QIDX[d['dates'][-1]] + 1
    return d['dates'], held, exp, {'qld_krw': QLD_KRW[i0:i1], 'isa': ISA_IDX[i0:i1], 'bm': BM_KRW[i0:i1], 'qld_usd': d['adj'], 'fx': FXC[i0:i1]}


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


def sim(dates, adj, held, i, k, cdict, isa, drag, tax=True, trade_idx=(), may_end=()):
    """이벤트 기반 계좌 시뮬레이션(원화). cdict {idx: 금액} (i < idx <= k). adj = 그 계좌 상품의 원화 가격 경로.
    -> (청산 세후, 미청산 세후, 세금 청산, 세금 미청산, 원금)"""
    ev = sorted(set(cdict) | set(trade_idx) | (set(may_end) if (not isa and tax) else set()) | {k})
    V = C = B = prin = paid = 0.0
    tp, hold, gains = i, held[i] == 1.0, {}
    for t in ev:
        if hold and t > tp and V > 0:
            V *= adj[t] / adj[tp] * (drag ** (t - tp) if drag != 1.0 else 1.0)
        tp = t
        if held[t] != held[t - 1]:
            if held[t] == 0.0:
                if not isa:
                    y = dates[t].year
                    gains[y] = gains.get(y, 0.0) + (V - B)
                C += V
                V = B = 0.0
                hold = False
            else:
                V = B = C
                C = 0.0
                hold = True
        a = cdict.get(t, 0.0)
        if a:
            if hold:
                V += a
                B += a
            else:
                C += a
            prin += a
        if not isa and tax and t in may_end:
            g = gains.pop(dates[t].year - 1, None)
            if g is not None and g > DEDUCT:
                T = (g - DEDUCT) * TAX_RATE
                paid += T
                if C >= T:
                    C -= T
                else:
                    rem, C = T - C, 0.0
                    if V > 0:
                        ratio = max(0.0, 1 - rem / V)
                        B *= ratio
                        V = max(0.0, V - rem)
    total = V + C
    if isa:
        tx = isa_tax(total - prin) if tax else 0.0
        return total - tx, total - tx, tx, tx, prin
    if not tax:
        return total, total, 0.0, 0.0, prin
    owed_h = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gains.values())
    gl = dict(gains)
    if hold:
        y = dates[k].year
        gl[y] = gl.get(y, 0.0) + (V - B)
    owed_l = sum(max(0.0, g - DEDUCT) * TAX_RATE for g in gl.values())
    return total - owed_l, total - owed_h, paid + owed_l, paid + owed_h, prin


def split_isa(dates, contribs, year_cap, cum_cap):
    """contribs [(idx, amt)] 시간순 -> (isa_dict, qld_dict)"""
    isa, qld, used, cum = {}, {}, {}, 0.0
    for t, a in contribs:
        y = dates[t].year
        room = max(0.0, min(a, year_cap - used.get(y, 0.0), cum_cap - cum))
        if room:
            isa[t] = isa.get(t, 0.0) + room
            used[y] = used.get(y, 0.0) + room
            cum += room
        if a - room > 0:
            qld[t] = qld.get(t, 0.0) + (a - room)
    return isa, qld


def pick(rows, key):
    s = sorted(rows, key=lambda r: r[key])
    n = len(s)
    return {'최악': s[0], '하위 10%': s[round((n - 1) * 0.10)], '중앙값': s[round((n - 1) * 0.50)], '최선': s[-1]}


def mdd_in(dates, eq, d0, d1):
    w = window_stats(dates, eq, d0, d1)
    return w['mdd'], w['ret']


DRAG_G = 1.0 - C_GEO / 252
SCEN = [('S1 전액 QLD 해외계좌 (QLD달러 × 환율)', 'S1'), ('S2 ISA 먼저(연 4,000만 · 누적 2억) + 초과 QLD — **c = 0**', 'S2'), ('S3 참고: 전액 ISA(생산적금융 ISA 가정, 연 8,000만) — **c = 0**', 'S3'),
        (f'S2 참고열: c = {C_GEO*100:+.2f}% (2022~26 금리차 환경 실측 · 지속 보장 없음)', 'S2g'), (f'S3 참고열: c = {C_GEO*100:+.2f}%', 'S3g'),
        ('S2 참고: ISA 몫 = 벤치 그대로(QLD 비용도 안 뺌, 명세 글자 그대로)', 'S2b'), ('S0 세전 · 전액 QLD달러 × 환율 · 세금 0', 'S0')]
L += ['## B. 세후 7년 롤링 (적립 월 300만 + 2월 말 3,300만 · 매 거래일 시작 · 보유 7년 · **실제 USD/KRW 경로 적용**)', '',
      f"룰 신호는 ^NDX 그대로(두 계좌 같은 날 매매). **QLD 몫 = QLD 달러 수정종가 × 환율**(환노출 1배). **ISA 몫 = 2×(NDX×환율) 일간 복리 + (QLD − 2×NDX) 당일 차이 − c**(환노출 2배 · c = 0 이면 QLD 와 같은 비용 — c 는 'QLD 대비 추가비용' 이라 QLD 의 실제 비용을 같이 넣어야 정의가 맞음, 제가 정한 것). 참고열로 ISA 몫 = 벤치 그대로(비용 0) 도 둠. 환율 = Yahoo KRW=X 평일 종가, 하루 튀고 되돌아온 값 {len(FX_FIX)}일 보정({', '.join(f'{d} {a:.0f}→{b:.0f}' for d, a, b in FX_FIX[:6])}{' …' if len(FX_FIX) > 6 else ''}). 세금은 원화 손익 기준.", '',
      '계좌 배분: 달력 연도마다 ISA 4,000만(부부 합산)까지 먼저, 초과분 QLD 계좌, ISA 누적 2억(각 1억) 도달 후 전액 QLD 계좌. QLD 계좌 세금: 룰 매도 체결일 실현이익 → 연 합산 − 250만 → 22% → 다음 해 5월 마지막 거래일에 계좌에서 유출(현금 부족분은 보유분 비례 매도). 7년 말 **청산 가정**(QLD 잔여 미실현이익도 그해 이익에 합산 과세 · ISA 인출 순이익 − 600만 → 9.9%). 손실 이월 없음.', '',
      '세후 평가액 순위 기준으로 최악 / 하위 10% / 중앙값 / 최선 창을 고르고(nearest-rank) 그 창의 시작일 · 세금 총액(납부 + 청산 시 세액) 을 적음. 원금은 창마다 실제 투입 횟수(4.47~5.19억).', '']
RES['fx_fix'] = [(str(d), a, b) for d, a, b in FX_FIX]
for ptitle, start in PERIODS:
    dates, held, exp, P = rule_path(start)
    n = len(dates)
    month_end = [i for i in range(n - 1) if dates[i].month != dates[i + 1].month]
    feb_end = [i for i in month_end if dates[i].month == 2]
    may_end = set(i for i in month_end if dates[i].month == 5)
    trade_idx = [t for t in range(1, n) if held[t] != held[t - 1]]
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
        r = {'i': i, 'k': k, 'start': dates[i], 'end': dates[k], 'fx': P['fx'][k] / P['fx'][i] - 1}
        s1 = sim(dates, P['qld_krw'], held, i, k, cd, False, 1.0, True, tr, me)
        r['S1'], r['S1h'], r['S1tax'], r['S1taxh'], r['prin'] = s1
        isa2, qld2 = split_isa(dates, contribs, ISA_YEAR, ISA_CAP)
        b = sim(dates, P['qld_krw'], held, i, k, qld2, False, 1.0, True, tr, me) if qld2 else (0, 0, 0, 0, 0)
        for key, adjk, drag in (('S2', 'isa', 1.0), ('S2g', 'isa', DRAG_G), ('S2b', 'bm', 1.0)):
            a = sim(dates, P[adjk], held, i, k, isa2, True, drag, True, tr, me)
            r[key], r[key + 'h'], r[key + 'tax'], r[key + 'taxh'], r[key + 'isa'] = a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3], a[0]
            r[key + 'qld'] = b[0]
        r['S2isa_prin'] = a[4]
        for key, drag in (('S3', 1.0), ('S3g', DRAG_G)):
            s3 = sim(dates, P['isa'], held, i, k, cd, True, drag, True, tr, me)
            r[key], r[key + 'tax'] = s3[0], s3[2]
        s0 = sim(dates, P['qld_krw'], held, i, k, cd, False, 1.0, False, tr, me)
        r['S0'], r['S0tax'] = s0[0], 0.0
        W.append(r)
    nwin = len(W)
    L += [f"## {ptitle}", '', f"7년 창 {nwin}개 (시작 {W[0]['start']} ~ {W[-1]['start']}) · 창 안 룰 매매 체결 수 중앙 {sorted(len([t for t in trade_idx if r['i'] < t <= r['k']]) for r in W)[nwin//2]}회 · 창 안 환율 변화(시작→끝) 최소 {min(r['fx'] for r in W)*100:+.0f}% · 중앙 {sorted(r['fx'] for r in W)[nwin//2]*100:+.0f}% · 최대 {max(r['fx'] for r in W)*100:+.0f}%", '',
          f"ISA 몫 원금(S2) {min(r['S2isa_prin'] for r in W)/1e8:.2f}~{max(r['S2isa_prin'] for r in W)/1e8:.2f}억 (전체 원금 {min(r['prin'] for r in W)/1e8:.2f}~{max(r['prin'] for r in W)/1e8:.2f}억)", '',
          '### 시나리오별 7년 뒤 세후 평가액(억) · 원금 대비 배율 · 시작일 · 세금 총액(억) — 청산 가정 · 원화', '',
          '| 시나리오 | **최악** | 하위 10% | 중앙값 | 최선 | 세금 총액 중앙(억) |', '|---|---|---|---|---|---|']
    RES[ptitle] = {'nwin': nwin}
    for nm, key in SCEN:
        p = pick(W, key)
        cells = [f"{p[q][key]/1e8:.2f}억 · {p[q][key]/p[q]['prin']:.2f}배 · {p[q]['start']} · 세금 {p[q][key+'tax']/1e8:.2f}" for q in ('최악', '하위 10%', '중앙값', '최선')]
        cells[0] = f"**{cells[0]}**"
        L.append(f"| {nm} | " + ' | '.join(cells) + f" | {sorted(r[key+'tax'] for r in W)[nwin//2]/1e8:.2f} |")
        RES[ptitle][key] = {q: (p[q][key], p[q][key] / p[q]['prin'], str(p[q]['start']), p[q][key + 'tax']) for q in p}
    L += ['', '### 같은 창 차이(억) — 최소 / 중앙값 / 최대 · 중앙값 창의 S1 대비 %', '',
          '| 차이 | 뜻 | 최소 | 중앙값 | 최대 | 중앙/S1 중앙 |', '|---|---|---|---|---|---|']
    s1med = sorted(r['S1'] for r in W)[nwin // 2]
    for a, b, meaning, key in [('S2', 'S1', 'ISA 절세액 (c = 0 · 환노출 2배 포함)', 'd21'), ('S3', 'S2', '2027 확인 가치 (c = 0)', 'd32'),
                               ('S2g', 'S1', f'ISA 절세액 (참고 c = {C_GEO*100:+.2f}%)', 'd21g'), ('S3g', 'S2g', f'2027 확인 가치 (참고 c = {C_GEO*100:+.2f}%)', 'd32g'),
                               ('S2g', 'S2', f'참고 c 가 S2 에 더하는 몫', 'dcost'), ('S2b', 'S2', 'ISA 몫을 벤치 그대로 두면 더해지는 몫(= QLD 비용분)', 'dbm'),
                               ('S1h', 'S1', 'S1 미청산(실현분 세금만) − 청산', 'dhold')]:
        dd = sorted(r[a] - r[b] for r in W)
        L.append(f"| {a} − {b} | {meaning} | {dd[0]/1e8:+.2f} | {dd[nwin//2]/1e8:+.2f} | {dd[-1]/1e8:+.2f} | {dd[nwin//2]/s1med*100:+.1f}% |")
        RES[ptitle][key] = (dd[0], dd[nwin // 2], dd[-1])
    # 환율이 S2−S1 에 미친 영향: 창 안 환율 변화와 차이의 관계
    xs = [r['fx'] for r in W]
    ys = [(r['S2'] - r['S1']) / 1e8 for r in W]
    mx, my = sum(xs) / nwin, sum(ys) / nwin
    sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    neg = sum(1 for y in ys if y < 0) / nwin
    lo = [r for r in W if r['fx'] < -0.10]
    hi = [r for r in W if r['fx'] > 0.10]
    med = lambda rs: (f"{sorted(r['S2']-r['S1'] for r in rs)[len(rs)//2]/1e8:+.2f}억" if rs else '—')
    L += ['', f"S2 − S1 이 음수인 창 {neg*100:.0f}% · 창 안 환율 변화 10%p 당 S2 − S1 변화 {sl*0.10:+.2f}억(회귀) · 환율 −10% 넘게 떨어진 창({len(lo)}개) S2 − S1 중앙 {med(lo)} · +10% 넘게 오른 창({len(hi)}개) 중앙 {med(hi)}", '']
    RES[ptitle]['fx_slope_per_10pct'] = sl * 0.10
    RES[ptitle]['neg_share'] = neg
    L += ['### 참고: 해외계좌 미청산 기준(7년 말 보유 유지 · 실현분 세금만 차감) 세후 평가액(억)', '',
          '| 시나리오 | 최악 | 중앙값 | 최선 |', '|---|---|---|---|']
    for nm, key in [('S1 미청산', 'S1h'), ('S2 미청산 (c = 0)', 'S2h')]:
        p = pick(W, key)
        L.append(f"| {nm} | {p['최악'][key]/1e8:.2f} · {p['최악']['start']} | {p['중앙값'][key]/1e8:.2f} | {p['최선'][key]/1e8:.2f} |")
    hold_end = sum(1 for r in W if held[r['k']] == 1.0) / nwin
    L += ['', f"S1 세금 총액(청산): 최소 {min(r['S1tax'] for r in W)/1e8:.2f} · 중앙 {sorted(r['S1tax'] for r in W)[nwin//2]/1e8:.2f} · 최대 {max(r['S1tax'] for r in W)/1e8:.2f}억 · 7년 말 보유 중인 창 {hold_end*100:.0f}%", '']
    if start == PERIODS[0][1]:
        # 사건 창: 룰 적용 ISA 몫 vs QLD 몫(원화) 낙폭
        eq_isa, _ = simulate(dates, P['isa'], exp)
        eq_qk, _ = simulate(dates, P['qld_krw'], exp)
        eq_qu, _ = simulate(dates, P['qld_usd'], exp)
        bh_isa = [v / P['isa'][0] for v in P['isa']]
        bh_qk = [v / P['qld_krw'][0] for v in P['qld_krw']]
        L += ['### 사건 창에서 ISA 몫(환 2배) vs QLD 몫(원화 · 환 1배) 낙폭 — 룰 적용 경로(같은 신호) · 참고로 B&H', '',
              '| 사건 창 | 환율 시작→끝 · 창 안 최고 | 룰 ISA 몫 MDD | 룰 QLD 몫(원화) MDD | 차이(%p) | 룰 QLD 달러 MDD | 룰 ISA 몫 수익 | 룰 QLD 몫 수익 | B&H ISA MDD | B&H QLD원화 MDD |', '|---|---|---|---|---|---|---|---|---|---|']
        EVB = [('2008 (2007-10-01 → 2009-06-30)', D(2007, 10, 1), D(2009, 6, 30)), ('2020 (2020-01-01 → 2020-12-31)', D(2020, 1, 1), D(2020, 12, 31)), ('2022 (2021-11-01 → 2023-06-30)', D(2021, 11, 1), D(2023, 6, 30))]
        RES['events'] = {}
        for nm, d0, d1 in EVB:
            ii = [i for i, d in enumerate(dates) if d0 <= d <= d1]
            f0, f1, fmax = P['fx'][ii[0]], P['fx'][ii[-1]], max(P['fx'][i] for i in ii)
            m_isa, r_isa = mdd_in(dates, eq_isa, d0, d1)
            m_qk, r_qk = mdd_in(dates, eq_qk, d0, d1)
            m_qu, _ = mdd_in(dates, eq_qu, d0, d1)
            mb_isa, _ = mdd_in(dates, bh_isa, d0, d1)
            mb_qk, _ = mdd_in(dates, bh_qk, d0, d1)
            L.append(f"| {nm} | {f0:.0f}→{f1:.0f} ({(f1/f0-1)*100:+.0f}%) · 최고 {fmax:.0f} | {m_isa*100:.1f}% | {m_qk*100:.1f}% | {(m_isa-m_qk)*100:+.1f} | {m_qu*100:.1f}% | {r_isa*100:+.1f}% | {r_qk*100:+.1f}% | {mb_isa*100:.1f}% | {mb_qk*100:.1f}% |")
            RES['events'][nm] = {'fx0': f0, 'fx1': f1, 'mdd_isa': m_isa, 'mdd_qld_krw': m_qk, 'mdd_qld_usd': m_qu, 'ret_isa': r_isa, 'ret_qld_krw': r_qk, 'bh_isa': mb_isa, 'bh_qld_krw': mb_qk}
        L.append('')
        L.append('MDD 는 사건 창 시작 전 러닝피크 기준(전 구간 경로). 룰이 방어 중(현금)인 날은 두 계좌 다 0% 라, 차이는 보유 중 환율 움직임(ISA 몫은 환율에 2배) 에서만 생긴다.')
        L.append('')
L += ['## C. 결론', '', '(표를 보고 작성)', '']
write_md(BASE / 'STAGE20_ISA_QLD.md', L)
with open(BASE / 'stage20_result.json', 'w', encoding='utf-8') as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print(f"총 {time.time()-T0:.1f}초")

