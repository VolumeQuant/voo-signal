# -*- coding: utf-8 -*-
"""나스닥 2배(ISA 418660 → 일반계좌 QLD) + 8월 룰 MA+HY 신호 엔진 (독립 시스템)

v10 2026-12-01 66단계 최종: KOREA QUANT 발송 끔(daily-signal.yml env SEND_TELEGRAM=0 · 계산 · 상태 저장은 계속).
  구독자용 compose_public() 추가 — eps-momentum-us index-briefing 이 불러 'eps 봇 → 데일리 미국 종목 브리핑' 채널로 보냄.
  개인 문구만 다름(적립 시작 전 줄 없음 · TODO_PUBLIC · EXPECT_PUBLIC_TEXT). 신호 계산 · 숫자 · 상태 키 변경 0.
v9 2026-12-01 66단계: 아침 텔레그램을 이 봇 한 통으로 합침 — 신호 메시지 아래에 기대값 줄 + 시세 블록(지수 마감 4종 ·
  보유 ETF QLD · 418660, eps-momentum-us 지수 브리핑에서 옮김 · AI 시황은 안 옮김). 시세는 표시 전용이라 조회가 실패해도
  신호 부분은 그대로 나가고 시세 블록만 '시세 조회 실패' 한 줄이 됨. 신호 계산 · 숫자 · 상태 키 변경 0.
v8 2026-11-30 사용자 확정: 나스닥 2배 + 8월 룰(근거 research 61 · 62 · 64단계). 신호 계산 · 숫자 · 상태 키('qqqm') 변경 0 —
  메시지에 나오는 글자만 바꿈(제목 · 할 일 · 적립 시작 전 줄 · EXPECT_TEXT). SLEEVES 이름 'QQQM' 은 eps-momentum-us 가
  ETF 시세 조회에 쓰므로 그대로 둠. 아래 v7 이전 설명은 역사 기록.

전략 (v1 VOO 단독 -> v2 70/30 QQQM -> v3 08-17 QLD -> v4 09-13 QQQM 복귀 -> v5 09-13 50/50 -> v6 IEF 추세부
      -> v7 2026-11-23 QQQM 100% + 방어 = 달러 발행어음):
  v7 = 슬리브를 QQQM(나스닥100) 하나로. 신호 숫자(200일선 15일 · HY 126일 저점 +1.0%p 5일 ·
  복귀 15일/20일) 변경 0. 방어자산은 46단계 판정(research/STAGE46_defense_asset.md: v6 IEF 추세부의
  세후 도달 +4.2%p < 사전 기준 +5%p) → 달러 수시형 발행어음 100%(DEF_IEF=False, IEF 코드는 보존).
  근거 = research/RESULTS_2026_11_09.md(1~46단계, 1999-04~ 1배 CAGR 14.1%/MDD -18.4%/Calmar 0.77).
  HY 자료가 지수보다 3영업일 이상 늦으면 메시지에 경고. 아래 v1~v6 설명은 역사 기록.
  v5 = 사용자 확정 50/50 (v4와 같은 날). 판정 기준 = 위험조정(Calmar): QQQM 50% = 격자
  고원(40~80%) 내 최고점 0.82 + MDD 전 구간 최소 -15.0% (CAGR 12.27%). 근거 격자 =
  research/QQQ_MIX_STUDY_2026_08_08.md, 상세·경고 = research/DECISION_5050_2026_09_13.md.
  신호 로직·파라미터 변경 0.
  v6 = 방어자산 채권 추세부 (같은 날 딥서치 채택, DECISION_V6_DEFENSE_ASSET_2026_09_13.md):
  방어 중 IEF(중기국채)가 자기 200일선 위면 IEF 50%+현금 50%, 아니면 현금 100%.
  CAGR 12.22->13.32%(+1.1%p)/MDD -15.0% 동일/Calmar 0.89. 신호(매도/복귀 판정) 무변경.
  이득은 금리인하형 불황 의존(고물가형이면 이득 0·손해 0), 재튜닝 금지(고원 실증).
  v4 = 사용자 확정 QQQM 복귀. 근거 = 심리 내구성(EPS 시스템 6개월 실측: 실현수익 =
  계획수익 x 끝까지 드는 확률 — QLD +3.4%p CAGR은 -19% MDD·매일 2배 변동 통과가 전제인데
  같은 종류의 사전약정(8/4 동결)이 실제로 깨진 기록 확인). 신호 로직·파라미터 변경 0.
  상세 = research/DECISION_QQQM_RETURN_2026_09_13.md.
  평소 VOO 50% / QQQM 50%. 슬리브별로 따로 방어한다.
  [VOO 슬리브] S&P500 종가 < 200일 이동평균 15거래일 연속  OR 신용 leg -> VOO만 전량 현금
  [QQQM 슬리브] 나스닥100 종가 < 200일 이동평균 15거래일 연속 OR 신용 leg -> QQQM만 전량 현금
  [신용 leg(공용)] HY-OAS가 126거래일 최저 대비 +1.0%p 이상 AND 20거래일 전보다 높음, 5거래일 연속
                   (해제: 조건 해소 20거래일 연속)
  v3 = v2에서 QQQM 슬리브 ETF만 QLD(2x)로 교체 - 신호 로직·파라미터 변경 0 (검증 승계).
  근거·사전약정 4조(30% 고정/-19%까지 유지/1987형 무보험 인지/에폭 미래로만):
  research/DECISION_QLD30_2026_08_17.md. 비중 스윕 = qld_weight_sweep.py (30% = MDD가
  1x 슬리브에 지배되는 마지막 지점). 레버리지 앵커 = Gayed, Leverage for the Long Run.
판정: 종가 기준 확정, 매매는 다음 거래일. 상태는 매일 전체 히스토리에서 무상태 재계산.
리밸런스: 월 적립을 부족한 슬리브에 넣는 방식 우선(매도세금 0), 연 1회 점검.

사용: python voo_signal.py           # 계산 + 텔레그램 발송 (매일 크론)
      python voo_signal.py --dry    # 발송 없이 메시지 출력
      python voo_signal.py --selftest  # 슬리브별 방어 에피소드 전부 출력 (백테스트 대조)

검증 근거: VOO 단독 1997-07~ CAGR 10.33%/MDD -18.8% (에피소드 18회) +
           VOO50/QQQM50 슬리브분리 1999-04~ CAGR 12.27%/MDD -15.0%/Calmar 0.82
           (혼합 격자 40~80% 고원 내 최고점, 롤링 5년 90창 손실 0 — QQQ_MIX_STUDY).
           (v3 QLD30은 CAGR 14.7/MDD -19.0이었으나 위험조정 열위 — 창단위 Calmar
            87~90% 열위·롤링 MDD 160창 전패. v4에서 심리 내구성 사유로 복귀.)
"""
import sys
import io
import json
import traceback
from datetime import datetime
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE = Path(__file__).parent
CONFIG = BASE / 'config.json'
STATE_FILE = BASE / 'last_state.json'
LOG_FILE = BASE / 'voo_signal.log'

# ---- 전략 파라미터 (백테스트 검증값, 변경 금지) ----
ALLOC = {'qqqm': 100}  # 표시용 목표 비중(%) — v7 2026-11-23
MA_PERIOD = 200
MA_CONFIRM = 15          # 진입/복귀 대칭 (두 슬리브 동일 규칙)
HY_MARGIN = 1.0          # 6개월 최저 대비 +%p
HY_TROUGH_WIN = 126      # 거래일 (약 6개월)
HY_MOM_LAG = 20          # "상승 중" 판정: 20거래일 전 대비
HY_NE, HY_NX = 5, 20     # 발동 5일 / 해제 20일
FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2'
SLEEVES = [('qqqm', 'QQQM', '^NDX', '나스닥100')]
MAIN = SLEEVES[0][0]
DEF_IEF = False         # v7: 방어 = 발행어음 100% (True면 v6 IEF 추세부 — 46단계에서 기준 미달)
HY_LAG_WARN = 3         # HY 마지막 날짜가 지수보다 이 영업일 이상 늦으면 경고(평소 1일 · 공휴일 다음 날 2일)
# 지수 브리핑(eps-momentum-us)이 읽는 기대치 문구 — 1999-04~ 1배 거치 실측(RESULTS_2026_11_09.md)
# v8 2026-11-30: 2배 + 룰 · 부부 ISA 두 계좌 · 7년 적립 세후 부트스트랩 E0(research/STAGE64_two_isa.md: 53.3% · 7.5% · 낙폭 중앙 −37.5%)
EXPECT_TEXT = ['9.58억 도달 약 53% · 원금손실 약 8% · 7년 중 보통 낙폭 −38%']
TITLE = '나스닥 2배 신호'
ACCUM_START_TEXT = '적립 시작 전(2027-01부터) · 들고 있는 것 없음'
ACCUM_START_UNTIL = '2026-12-31'   # 이 날(한국 날짜)까지 메시지 맨 위에 ACCUM_START_TEXT
TODO = {'hold': '보유 유지 · 이번 달 적립: 내 ISA·아내 ISA → 418660, 한도 넘는 돈 → 일반계좌 QLD',
        'sell': '내일 전량 매도 · ISA 418660 → 원화 현금 / 일반계좌 QLD → 달러 현금(발행어음)',
        'def': '방어 유지 · 이번 달 적립금은 현금으로 모아두기(ISA 원화, 일반계좌 달러)',
        'buy': '내일 전량 재매수 · 모아둔 현금 전부 ISA 418660 / 일반계좌 QLD'}
# 구독자용(compose_public · eps 채널) — 개인 문구만 다름. 매도 · 재매수 문구엔 '내 ISA · 아내 ISA' 가 없어 개인용과 같음
TODO_PUBLIC = dict(TODO, hold='보유 유지 · 적립금은 나스닥 2배 매수', **{'def': '방어 유지 · 적립금은 현금으로 모아두기'})
EXPECT_PUBLIC_TEXT = ['7년 적립 기준 원금손실 약 8% · 보통 낙폭 −38%']


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def confirm_asym(raw_vals, ne, nx):
    """진입 ne일 / 해제 nx일 연속 확인 히스테리시스. bool 배열 -> 상태 배열."""
    state, sd, sb = False, 0, 0
    out = []
    for d in raw_vals:
        sd = sd + 1 if d else 0
        sb = 0 if d else sb + 1
        if not state and sd >= ne:
            state = True
        elif state and sb >= nx:
            state = False
        out.append(state)
    return out


def fetch_index(sym):
    import yfinance as yf
    df = yf.download(sym, start='1995-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'):
        cl = cl.iloc[:, 0]
    cl = cl.dropna()
    if len(cl) < MA_PERIOD + MA_CONFIRM + 10:
        raise RuntimeError(f"{sym} 데이터 부족: {len(cl)}행")
    return cl


def _fred_recent():
    """FRED 공개 CSV (이 시리즈는 최근 ~3년만 제공). curl 우선(urllib은 이 네트워크서 차단)."""
    import pandas as pd
    import subprocess
    err = []
    for attempt in range(2):
        try:
            curl = 'curl.exe' if sys.platform == 'win32' else 'curl'
            p = subprocess.run([curl, '-s', '-m', '120', FRED_URL],
                               capture_output=True, text=True, timeout=150)
            if p.returncode != 0 or not p.stdout.startswith('observation_date'):
                raise RuntimeError(f"curl rc={p.returncode} head={p.stdout[:40]!r}")
            df = pd.read_csv(io.StringIO(p.stdout))
            df.columns = ['date', 'hy']
            df['date'] = pd.to_datetime(df['date'])
            df['hy'] = pd.to_numeric(df['hy'], errors='coerce')
            return df.set_index('date')['hy'].dropna()
        except Exception as e:
            err.append(f"curl#{attempt+1}: {type(e).__name__}")
    raise RuntimeError('FRED 수집 실패: ' + ' / '.join(err))


def fetch_hy():
    """HY-OAS: 로컬 전체 히스토리(hy_history.csv, 1996~) + FRED 최근분 병합·누적.
    FRED 실패 시 로컬이 신선하면(<=5일) 로컬만으로 진행."""
    import pandas as pd
    hist_file = BASE / 'hy_history.csv'
    if not hist_file.exists():
        raise RuntimeError('hy_history.csv 없음 — 시딩 필요')
    hist = pd.read_csv(hist_file, parse_dates=['date']).set_index('date')['hy'].dropna()
    try:
        recent = _fred_recent()
        n_new = len(recent.index.difference(hist.index))
        merged = pd.concat([hist[~hist.index.isin(recent.index)], recent]).sort_index()
        if n_new > 0 or not merged.equals(hist):
            tmp = hist_file.with_suffix('.csv.tmp')
            out = merged.rename('hy')
            out.index.name = 'date'
            out.to_csv(tmp)
            tmp.replace(hist_file)
        s = merged
    except Exception as e:
        age = (pd.Timestamp.now() - hist.index[-1]).days
        if age > 5:
            raise RuntimeError(f"FRED 실패 + 로컬 {age}일 낡음: {e}")
        log(f"WARN: FRED 실패, 로컬 히스토리({hist.index[-1].date()})로 진행: {e}")
        s = hist
    if len(s) < HY_TROUGH_WIN + HY_NX + 10:
        raise RuntimeError(f"HY-OAS 데이터 부족: {len(s)}행")
    # 신선도: FRED는 1영업일 지연이 정상. 10일 이상 낡으면 경보.
    age = (pd.Timestamp.now() - s.index[-1]).days
    if age > 10:
        raise RuntimeError(f"HY-OAS 데이터 {age}일 낡음 (마지막 {s.index[-1].date()})")
    return s


def _bday_lag(hy_date, px_date):
    """HY 마지막 날짜 다음 날 ~ 지수 날짜 사이 평일 수(= 지수보다 몇 영업일 늦은가)."""
    from datetime import timedelta
    a, b = hy_date.date(), px_date.date()
    n = 0
    while a < b:
        a += timedelta(days=1)
        if a.weekday() < 5:
            n += 1
    return n


def _streak(vals, want):
    n = 0
    for v in reversed(vals):
        if bool(v) == want:
            n += 1
        else:
            break
    return n


def compute(idx_map, hy, ief=None):
    """슬리브별 MA 상태 + 공용 HY 상태. 전체 히스토리 무상태 재계산.
    idx_map = {'voo': spx시리즈, 'qqqm': ndx시리즈}
    ief: v6(2026-09-13) 방어자산 추세부 — IEF 종가 시리즈. None이면 구 동작(방어=현금)."""
    trough = hy.rolling(HY_TROUGH_WIN).min()
    hy_raw = ((hy - trough) >= HY_MARGIN) & (hy > hy.shift(HY_MOM_LAG))
    hy_raw = hy_raw.fillna(False)
    hy_states = confirm_asym(list(hy_raw.values), HY_NE, HY_NX)
    r = {
        'hy_def': hy_states[-1],
        'hy_raw_streak': _streak(list(hy_raw.values), True),
        'hy_clear_streak': _streak(list(hy_raw.values), False),
        'hy_now': float(hy.iloc[-1]), 'hy_trough': float(trough.iloc[-1]),
        'hy_date': hy.index[-1],
        'hy_states': hy_states, 'hy_raw': hy_raw,
        'ief_up': None, 'ief_gap': None,   # v6 방어자산 추세부 (DECISION_V6_DEFENSE_ASSET)
    }
    if DEF_IEF and ief is not None and len(ief) >= MA_PERIOD:
        ief_ma = ief.rolling(MA_PERIOD).mean()
        r['ief_up'] = bool(float(ief.iloc[-1]) > float(ief_ma.iloc[-1]))
        r['ief_gap'] = float((float(ief.iloc[-1]) / float(ief_ma.iloc[-1]) - 1) * 100)
    for key, src in idx_map.items():
        ma = src.rolling(MA_PERIOD).mean()
        below = (src < ma).dropna()
        states = confirm_asym(list(below.values), MA_CONFIRM, MA_CONFIRM)
        r[key] = {
            'ma_def': states[-1],
            'below_streak': _streak(list(below.values), True),
            'above_streak': _streak(list(below.values), False),
            'px_now': float(src.iloc[-1]), 'ma_now': float(ma.iloc[-1]),
            'px_date': src.index[-1],
            'below': below, 'ma_states': states,
            'defense': states[-1] or r['hy_def'],
        }
    return r


def def_asset(r):
    """v6 방어자산 판정: ('ief'|'cash', 지시 문구). ief 데이터 없으면 구 동작(현금)."""
    if DEF_IEF and r.get('ief_up'):
        return 'ief', '미국 중기국채(IEF) 50% + 현금 50%'
    return 'cash', 'ISA 원화 현금 · 일반계좌 달러 발행어음 (현금 100%)'


def _kst_today():
    from datetime import timezone, timedelta
    return datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d')


def build_message(r, prev, today=None, public=False):
    """prev = {'qqqm': 'boost'|'defense'|None, '_def_asset': 'ief'|'cash'(선택)}
    이전 상태에 없는 키(슬리브 구성이 바뀐 첫날)는 전환 줄 없이 넘어간다. today = 한국 날짜 'YYYY-MM-DD'(시험용 · 없으면 지금).
    public=True = 구독자용 글자(적립 시작 전 줄 없음 · TODO_PUBLIC · EXPECT_PUBLIC_TEXT). 신호 · 상태는 같음."""
    TODO = TODO_PUBLIC if public else globals()['TODO']
    prev = dict(prev) if prev else {}
    prev_asset = prev.pop('_def_asset', None)
    cur = {k: ('defense' if r[k]['defense'] else 'boost') for k, _, _, _ in SLEEVES}
    asset_key, asset_txt = def_asset(r)
    lines = []
    if not public and (today or _kst_today()) <= ACCUM_START_UNTIL:
        lines.append(ACCUM_START_TEXT)

    d = r[MAIN]
    pv = prev.get(MAIN)
    gap_pct = (d['px_now'] / d['ma_now'] - 1) * 100
    hy_gap = r['hy_now'] - r['hy_trough']
    if pv is not None and cur[MAIN] != pv:
        if cur[MAIN] == 'defense':
            why = []
            if d['ma_def']:
                why.append(f"나스닥100 200일선 {gap_pct:+.1f}%, {d['below_streak']}일 연속 아래")
            if r['hy_def']:
                why.append(f"HY +{hy_gap:.2f}%p (126일 저점 대비), {r['hy_raw_streak']}일 연속")
            lines.append(f"<b>{TITLE} — 방어 전환</b>")
            lines.append(f"이유: {' + '.join(why)}")
            lines.append(f"할 일: {TODO['sell']}")
        else:
            lines.append(f"<b>{TITLE} — 재매수 전환</b>")
            lines.append(f"이유: 나스닥100 200일선 {gap_pct:+.1f}%, {d['above_streak']}일 연속 위 + HY 경보 해소 {r['hy_clear_streak']}일 연속")
            lines.append(f"할 일: {TODO['buy']}")
    elif cur[MAIN] == 'defense':
        lines.append(f"<b>{TITLE} — 방어 중</b>")
        lines.append(f"할 일: {TODO['def']}")
    else:
        lines.append(f"<b>{TITLE} — 보유 중</b>")
        lines.append(f"할 일: {TODO['hold']}")
    lines.append('')
    # v6: 방어 중 자산 전환 지시 (DEF_IEF=True 일 때만 쓰임 · v7~ 꺼짐)
    if cur[MAIN] == 'defense' and prev_asset is not None and prev_asset != asset_key and pv == 'defense':
        lines.append(f"🔔 <b>방어자산 전환</b> — 다음 거래일 방어금을 {asset_txt}(으)로 이동.")
        lines.append('')
    if cur[MAIN] == 'defense' and asset_key == 'ief':
        gap_txt = '' if r.get('ief_gap') is None else ' (IEF 200일선 %+.1f%%)' % r['ief_gap']
        lines.append(f"방어자산: {asset_txt}{gap_txt}")

    # 추세 leg
    if d['ma_def']:
        t = f"200일선 {gap_pct:+.1f}% — 방어 중"
        if d['above_streak'] > 0:
            t += f", 회복 {d['above_streak']}/{MA_CONFIRM}일"
    else:
        t = f"200일선 {gap_pct:+.1f}%"
        if d['below_streak'] > 0:
            t += f" — ⚠️이탈 {d['below_streak']}/{MA_CONFIRM}일째"
        else:
            t += ' — 정상'
    lines.append(f"추세 나스닥100: {t}")

    # 신용 leg
    if r['hy_def']:
        t = f"HY {r['hy_now']:.2f}% (저점+{hy_gap:.2f}%p) — 방어 중"
        if r['hy_clear_streak'] > 0:
            t += f", 해제 {r['hy_clear_streak']}/{HY_NX}일"
    else:
        t = f"HY {r['hy_now']:.2f}% (6개월저점+{hy_gap:.2f}%p)"
        if r['hy_raw_streak'] > 0:
            t += f" — ⚠️발동 {r['hy_raw_streak']}/{HY_NE}일째"
        else:
            t += ' — 정상'
    lines.append(f"신용: {t}")
    lines += EXPECT_PUBLIC_TEXT if public else EXPECT_TEXT

    px_date = d['px_date']
    lag = _bday_lag(r['hy_date'], px_date)
    if lag >= HY_LAG_WARN:
        lines.append(f"⚠️ HY 데이터가 지수보다 {lag}영업일 늦음(HY {r['hy_date']:%m/%d} · 지수 {px_date:%m/%d}) — 신용 신호가 늦게 반영될 수 있음, FRED 확인")
    lines.append(f"<i>데이터: 지수 {px_date:%m/%d} · HY {r['hy_date']:%m/%d}(1일지연 정상)</i>")
    return cur, '\n'.join(lines)


# ---- v9 시세 블록 (표시 전용 · 신호와 무관) ----
INDEX_SYMS = [('^GSPC', 'S&P500'), ('^IXIC', '나스닥'), ('^DJI', '다우'), ('^RUT', '러셀2000')]
HOLD_QUOTES = [('QLD', 'QLD', 'usd'), ('418660.KS', '418660', 'krw')]   # (야후 기호, 표시, 통화)
QUOTE_FAIL_TEXT = '시세 조회 실패'


def _dw(t):
    """텔레그램 표시폭 (한글 2칸)."""
    return sum(2 if ord(c) > 0x2E7F else 1 for c in str(t))


def _padw(s, w):
    return str(s) + ' ' * max(0, w - _dw(s))


def _rjw(s, w):
    return ' ' * max(0, w - _dw(s)) + str(s)


def _close(df):
    cl = df['Close']
    return cl.iloc[:, 0] if hasattr(cl, 'columns') else cl


def index_quote_lines():
    """지수 4종 (어제 / 1년 / 52주 고점 대비). 조회 실패한 지수는 그 줄만 빠짐."""
    import yfinance as yf
    out = []
    for sym, nm in INDEX_SYMS:
        try:
            s = _close(yf.download(sym, period='1y', auto_adjust=True, progress=False, threads=False)).dropna()
            if len(s) < 2:
                raise RuntimeError('자료 2일 미만')
            last = float(s.iloc[-1])
            out.append('<code>%s%s %s %s %s</code>' % (
                _padw(nm, 9), _rjw(format(last, ',.0f'), 6), _rjw('%+.1f%%' % ((last / float(s.iloc[-2]) - 1) * 100), 6),
                _rjw('%+.0f%%' % ((last / float(s.iloc[0]) - 1) * 100), 5), _rjw('%+.1f%%' % ((last / float(s.max()) - 1) * 100), 6)))
        except Exception as e:
            log(f'{sym} 시세 조회 실패(그 줄만 생략): {type(e).__name__}: {e}')
    return out


def hold_quote_text():
    """보유 ETF 한 줄. 조회 실패한 기호는 그 항목만 빠짐."""
    import yfinance as yf
    parts = []
    for sym, disp, cur in HOLD_QUOTES:
        try:
            s = _close(yf.download(sym, period='10d', auto_adjust=True, progress=False, threads=False)).dropna()
            if len(s) < 2:
                raise RuntimeError('자료 2일 미만')
            last, chg = float(s.iloc[-1]), (float(s.iloc[-1]) / float(s.iloc[-2]) - 1) * 100
            parts.append(f"{disp} {f'{last:,.0f}원' if cur == 'krw' else f'{last:.2f}'} ({chg:+.1f}%)")
        except Exception as e:
            log(f'{sym} 시세 조회 실패(그 항목만 생략): {type(e).__name__}: {e}')
    return ' · '.join(parts)


def market_block(idx_fn=None, hold_fn=None):
    """신호 메시지 아래 붙는 시세 블록. 어떤 예외도 밖으로 내보내지 않음 — 둘 다 비면 '시세 조회 실패' 한 줄."""
    idx_fn, hold_fn = idx_fn or index_quote_lines, hold_fn or hold_quote_text
    try:
        il = idx_fn()
    except Exception as e:
        log(f'지수 시세 블록 실패: {type(e).__name__}: {e}')
        il = []
    try:
        hq = hold_fn()
    except Exception as e:
        log(f'보유 ETF 시세 실패: {type(e).__name__}: {e}')
        hq = ''
    if not il and not hq:
        return QUOTE_FAIL_TEXT
    out = ['<b>지수 마감</b> <i>어제 / 1년 / 고점대비</i>'] + il if il else [f'지수 마감: {QUOTE_FAIL_TEXT}']
    out += ['', f"보유 ETF: {hq or QUOTE_FAIL_TEXT}"]
    return '\n'.join(out)


def compose_public(r, prev, market=None, today=None):
    """구독자용 한 통(eps-momentum-us index-briefing 이 채널로 보냄) — (cur, 본문).
    합친 메시지에서 개인 문구만 바꿈. prev 는 부르는 쪽 상태(eps 는 자기 상태 파일). market 없으면 시세 블록을 여기서 조회."""
    cur, txt = build_message(r, prev, today=today, public=True)
    return cur, txt + '\n\n' + (market if market is not None else market_block())


def send_telegram(text):
    import os
    import urllib.request
    import urllib.parse
    # GH Actions = secrets(env) / 로컬 수동 실행 = config.json 폴백
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    chat = os.environ.get('TELEGRAM_CHAT_ID')
    if not (token and chat):
        cfg = json.loads(CONFIG.read_text(encoding='utf-8'))
        token, chat = cfg['telegram_bot_token'], cfg['telegram_chat_id']
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text, 'parse_mode': 'HTML'}).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30)
    ok = json.loads(resp.read()).get('ok')
    if not ok:
        raise RuntimeError('telegram sendMessage not ok')


def selftest():
    """슬리브별 방어 에피소드 전부 출력 — 백테스트 대조용.
    VOO 슬리브(1997-07~)는 v1 백테스트 18회와 정확 일치해야 한다(회귀 기준).
    QLD 슬리브 신호(NDX MA200/15)는 v2 QQQM 슬리브와 동일 — 에피소드 20회(SIG_N) 승계."""
    import pandas as pd
    idx_map = {k: fetch_index(sym) for k, _, sym, _ in SLEEVES}
    hy = fetch_hy()
    r = compute(idx_map, hy)
    for key, name, _, idx_name in SLEEVES:
        src = idx_map[key]
        ma_s = pd.Series(r[key]['ma_states'], index=r[key]['below'].index)
        hy_s = pd.Series(r['hy_states'], index=r['hy_raw'].index)
        start = '1997-07-01' if key == 'voo' else '1999-04-01'
        all_days = src.index[src.index >= start]
        ma_a = ma_s.reindex(all_days, method='ffill').fillna(False)
        hy_a = hy_s.reindex(all_days, method='ffill').fillna(False)
        d = (ma_a | hy_a).astype(int)
        sw = d.diff().fillna(d.iloc[0])
        starts = list(all_days[sw == 1])
        ends = list(all_days[sw == -1])
        print(f"[{name} 슬리브({idx_name})] 방어 에피소드 {len(starts)}회 (신호 확정일, {start}~):")
        for st in starts:
            en = next((e for e in ends if e > st), None)
            print(f"  {st.date()} ~ {en.date() if en else '진행중'}")


def main():
    import os
    dry = '--dry' in sys.argv
    # 66단계: SEND_TELEGRAM=0 이면 계산 · 상태 저장만(KOREA QUANT 발송 끔 · 발송 코드는 남김). 없거나 다른 값이면 발송.
    send_on = os.environ.get('SEND_TELEGRAM', '1') != '0'
    if '--selftest' in sys.argv:
        selftest()
        return
    try:
        idx_map = {k: fetch_index(sym) for k, _, sym, _ in SLEEVES}
        hy = fetch_hy()
        ief = None
        if DEF_IEF:
            try:
                ief = fetch_index('IEF')     # v6 방어자산 추세부 — 실패해도 신호는 진행(방어=현금 폴백)
            except Exception as _ie:
                log(f'IEF 조회 실패(방어=현금 폴백): {_ie}')
                ief = None
        r = compute(idx_map, hy, ief)
        prev = {}
        saved_all = {}
        if STATE_FILE.exists():
            saved_all = json.loads(STATE_FILE.read_text(encoding='utf-8'))
            saved = saved_all.get('state')
            if isinstance(saved, dict):
                prev = saved
            elif isinstance(saved, str):
                # v1(VOO 단독) 상태 파일 호환: 같은 상태를 두 슬리브에 적용
                prev = {k: saved for k, _, _, _ in SLEEVES}
            # v3 상태키 호환: qld -> qqqm (신호 소스 동일 = 상태 승계, 전환 배너 오발 방지)
            if 'qld' in prev and 'qqqm' not in prev:
                prev['qqqm'] = prev.pop('qld')
            if saved_all.get('def_asset'):
                prev['_def_asset'] = saved_all['def_asset']
        cur, msg = build_message(r, prev)
        msg = msg + '\n\n' + market_block()
        if dry:
            print(msg)
        else:
            if send_on:
                send_telegram(msg)
            else:
                print(msg)
            STATE_FILE.write_text(json.dumps(
                {'state': cur, 'def_asset': def_asset(r)[0],
                 'date': str(r[MAIN]['px_date'].date()),
                 'updated': datetime.now().isoformat()}, ensure_ascii=False), encoding='utf-8')
            log(f"{'발송 완료' if send_on else '계산 · 상태 저장 완료(SEND_TELEGRAM=0 · 발송 안 함)'}: {cur} (지수 {r[MAIN]['px_date']:%m/%d})")
    except Exception as e:
        err = f"⚠️ {TITLE} 계산 실패 — 어제 상태 유지하고 수동 확인 필요\n{type(e).__name__}: {e}"
        log(f"ERROR: {traceback.format_exc()}")
        if not dry and send_on:
            try:
                send_telegram(err)
            except Exception:
                log("ERROR: 텔레그램 발송도 실패 (무소음 위험!)")
        else:
            print(err)
        sys.exit(1)


if __name__ == '__main__':
    main()
