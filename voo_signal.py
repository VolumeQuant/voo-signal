# -*- coding: utf-8 -*-
"""나스닥 2배(ISA 418660 → 일반계좌 QLD) + 8월 룰 MA+HY 신호 엔진 (독립 시스템)

v12 2026-12-03: 구독자 메시지(compose_public → build_public) 전면 정리 — 처음 보는 사람 기준 · 4 경우 상태 블록 ·
  회사채 위험 · 주가 흐름 · 어제 미국장(<pre>) · 처음 보시는 분께(접힘). 국기 이모지 · 매일 용어 풀이 줄 없앰.
  신호 계산 · 숫자 · 상태 키 변경 0. 개인용 build_message(v11)는 그대로(KOREA QUANT 발송 꺼짐).

v11 2026-12-01 67단계: 메시지 다시 디자인(UX 검토안) — 상태 아이콘 제목 · 할 일 먼저 · 두 다리 진행(n/목표일) · 방어 시작일과 이유
  (defense_spell: compute() 의 날짜별 상태를 읽기만) · 상품 이름+코드 · 지수 표 고정폭 · 참고(과거 모의실험) · 기준 날짜 · 구독자용 면책 한 줄.
  신호 계산 · 숫자 · 상태 키 변경 0. 개인용(KOREA QUANT · 지금 발송 꺼짐)도 같은 디자인.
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


def defense_spell(r, key=None, ended=False):
    """표시 전용(67단계): 지금 방어 구간이 언제 시작됐고 그날 어느 다리가 켜졌나 — compute() 가 이미 돌려준
    날짜별 상태(ma_states · hy_states)를 읽기만 함(계산 · 숫자 변경 없음). selftest 와 같은 방식: 지수 거래일마다
    추세 상태 OR (그날까지 마지막 HY 상태). 반환 {'start': 날짜|None, 'ma_on': bool, 'hy_on': bool} — 방어 아니면 start None.
    ended=True(재매수 날 '방어 기간' 줄용) = 어제(직전 지수 거래일)까지 이어진 방어 구간의 시작."""
    import bisect
    key = key or MAIN
    d = r[key]
    none = {'start': None, 'ma_on': False, 'hy_on': False}
    if not ended and not d.get('defense'):
        return none
    days = list(d['below'].index)
    ma = list(d['ma_states'])
    hy_days = list(r['hy_raw'].index)
    hy = list(r['hy_states'])

    def hy_at(t):
        i = bisect.bisect_right(hy_days, t) - 1
        return bool(hy[i]) if i >= 0 else False

    i = len(days) - (2 if ended else 1)
    if i < 0 or not (ma[i] or hy_at(days[i])):
        return none
    while i > 0 and (ma[i - 1] or hy_at(days[i - 1])):
        i -= 1
    return {'start': days[i], 'ma_on': bool(ma[i]), 'hy_on': hy_at(days[i])}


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


def build_message(r, prev, today=None, public=False, market=None, tail=None):
    """v11(67단계) 메시지 — 결론(상태 · 할 일) 먼저, 두 다리 진행, 지수 · 상품 시세, 참고, 기준 날짜, (tail = AI 시황), 면책(구독자용만).
    prev = {'qqqm': 'boost'|'defense'|None, '_def_asset': 'ief'|'cash'(선택)} · 이전 상태에 없는 키는 전환 없이 넘어감.
    public=True = 구독자용 글자. market = (지수 줄 목록, 상품 시세 목록) — 없으면 여기서 조회. 반환 (cur, 본문). 신호 · 상태 계산은 그대로."""
    import html as _h
    prev = dict(prev) if prev else {}
    prev_asset = prev.pop('_def_asset', None)
    cur = {k: ('defense' if r[k]['defense'] else 'boost') for k, _, _, _ in SLEEVES}
    asset_key, asset_txt = def_asset(r)
    d = r[MAIN]
    pv = prev.get(MAIN)
    if pv is not None and cur[MAIN] != pv:
        st = 'sell' if cur[MAIN] == 'defense' else 'buy'
    else:
        st = 'def' if cur[MAIN] == 'defense' else 'hold'
    todo = (TODO_PUBLIC_V11 if public else TODO_V11)[st]
    lines = [f"<b>{STATE_TITLE[st]}</b>", todo[0]] + list(todo[1:])
    if not public and (today or _kst_today()) <= ACCUM_START_UNTIL:
        lines.append(f"<i>{ACCUM_START_TEXT}</i>")
    lines.append('')
    # v6: 방어 중 자산 전환 지시 (DEF_IEF=True 일 때만 쓰임 · v7~ 꺼짐)
    if cur[MAIN] == 'defense' and prev_asset is not None and prev_asset != asset_key and pv == 'defense':
        lines += [f"🔔 <b>방어자산 전환</b> — 다음 거래일 방어금을 {asset_txt}(으)로 이동.", '']
    if cur[MAIN] == 'defense' and asset_key == 'ief':
        gap_txt = '' if r.get('ief_gap') is None else ' (IEF 200일선 %+.1f%%)' % r['ief_gap']
        lines += [f"방어자산: {asset_txt}{gap_txt}", '']

    # ── 두 다리 ──
    if st == 'def':
        sp = defense_spell(r)
        if sp['start'] is not None:
            why = ' + '.join(w for w, on in (('주가 흐름', sp['ma_on']), ('회사채 위험 경보', sp['hy_on'])) if on) or '-'
            lines += [f"<b>방어 시작</b> {_md_wd(sp['start'])} · {why}", '']
    elif st == 'buy':
        sp = defense_spell(r, ended=True)
        if sp['start'] is not None:
            lines += [f"<b>방어 기간</b> {_md_wd(sp['start'])} ~ {_md_wd(d['px_date'])}", '']
    lines.append(LEG_HEAD[st])
    gap_pct = (d['px_now'] / d['ma_now'] - 1) * 100
    below, above, raw, clear = d['below_streak'], d['above_streak'], r['hy_raw_streak'], r['hy_clear_streak']
    ma_x = hy_x = None
    # 보유 · 매도 = 파는 조건 진행 / 방어 · 재매수 = 다시 사는 조건 진행(67단계 사용자 지시).
    # 방어 중이어도 방어를 일으키지 않은 다리는 재매수를 막지 않음(규칙: 둘 중 켜져 있는 다리만 풀리면 됨).
    if st == 'hold':
        ma_s = f"200일선 아래 {below}/{MA_CONFIRM}일째 ({MA_CONFIRM}일 되면 방어)" if below > 0 else '정상'
        hy_s = f"경보 쌓이는 중 {raw}/{HY_NE}일" if raw > 0 else '정상'
    elif st == 'sell':
        ma_s = (f"방어 확정 (200일선 아래 {MA_CONFIRM}일 연속 채움)" if d['ma_def'] else
                f"200일선 아래 {below}/{MA_CONFIRM}일째 ({MA_CONFIRM}일 되면 이쪽도 방어)" if below > 0 else '정상')
        hy_s = (f"경보 확정 ({HY_NE}일 연속 채움)" if r['hy_def'] else
                f"경보 쌓이는 중 {raw}/{HY_NE}일" if raw > 0 else '정상')
    elif st == 'def':
        # 방어 원인이 아닌 다리 = 지금은 재매수를 막지 않음 + 그 다리가 새로 걸릴 수 있는지(67단계 사용자 문구)
        nc = '방어 원인 아님 — 지금은 재매수를 막지 않음'
        if d['ma_def']:
            ma_s = f"200일선 위 {above}/{MA_CONFIRM}일 ({MA_CONFIRM}일 연속이면 이쪽 풀림)"
        else:
            ma_s = nc
            ma_x = (f"   단, 200일선 아래 {below}/{MA_CONFIRM}일째 · {MA_CONFIRM}일 채우면 이쪽도 풀려야 재매수"
                    if below > 0 else '   200일선 위 — 문제 없음')
        if r['hy_def']:
            hy_s = f"경보 중 → 해제까지 {clear}/{HY_NX}일"
        else:
            hy_s = nc
            hy_x = (f"   단, 경보 쌓이는 중 {raw}/{HY_NE}일 · {HY_NE}일 채우면 이쪽도 풀려야 재매수"
                    if raw > 0 else '   경보 조건 아님 — 문제 없음')
    else:
        ma_s = (f"200일선 위 {min(above, MA_CONFIRM)}/{MA_CONFIRM}일 ✔" if above >= MA_CONFIRM else
                '풀림 ✔ (이번 방어 원인 아님)')
        hy_s = (f"경보 아닌 날 {min(clear, HY_NX)}/{HY_NX}일 ✔" if clear >= HY_NX else
                '풀림 ✔ (이번 방어 원인 아님)')
    lines += [f"① 주가 흐름: {ma_s}"] + ([ma_x] if ma_x else []) + [
              f"   나스닥100이 200일선보다 {gap_pct:+.1f}%",
              '   <i>200일선 = 최근 200거래일 평균 가격</i>']
    hy_gap = r['hy_now'] - r['hy_trough']
    lines += [f"② 회사채 위험: {hy_s}"] + ([hy_x] if hy_x else []) + [
              f"   회사채 위험 프리미엄(HY) {r['hy_now']:.2f}%",
              f"   6개월 최저보다 {hy_gap:+.2f}%p (경보 기준 +{HY_MARGIN:.1f}%p)",
              '   <i>HY = 위험한 회사채가 국채보다 더 주는 금리. 오르면 시장 불안</i>']
    if r['hy_def']:
        lines.append(f"   <i>경보 조건이 아닌 날이 {HY_NX}일 연속이면 해제</i>")
    lines.append('')

    # ── 시세 ──
    idx_rows, hold_rows = market if market is not None else market_rows()
    lines += render_index(idx_rows) + ['']
    lines += render_hold(hold_rows, HOLD_HEAD[st]) + ['']

    # ── 참고 · 기준 날짜 ──
    lines += ['<b>참고</b> <i>과거 자료 모의실험 · 7년 매달 적립</i>', REF_PUBLIC if public else REF_PRIVATE, '']
    px_date = d['px_date']
    lag = _bday_lag(r['hy_date'], px_date)
    if lag >= HY_LAG_WARN:
        hy_txt = f"HY {r['hy_date']:%m/%d} (평소보다 {lag}영업일 늦음 — 회사채 판정은 마지막 자료 기준)"
    else:
        hy_txt = f"HY {r['hy_date']:%m/%d} (미국 연준 자료라 하루 늦는 게 정상)"
    lines.append(f"<i>기준: 지수 {px_date:%m/%d} 종가 · {hy_txt}</i>")
    if tail:
        lines += [''] + list(tail)
    if public:
        lines += ['', f"<i>{DISCLAIMER}</i>"]
    return cur, '\n'.join(lines)


# ---- v11 문구 (67단계 UX 검토안 · 표시 전용) ----
STATE_TITLE = {'hold': '🟢 보유 중 — 매매 없음', 'sell': '🔴 매도 신호 — 다음 거래일 전량 매도',
               'def': '🟡 방어 중 — 매매 없음', 'buy': '🔵 재매수 신호 — 다음 거래일 다시 매수'}
P_ISA = 'TIGER 미국나스닥100레버리지(418660)'
P_QLD = 'QLD(나스닥100 2배, 미국 상장)'
TODO_PUBLIC_V11 = {
    'hold': ['할 일: 그대로 보유 · 이번 달 적립금도 나스닥 2배 상품으로 매수'],
    'sell': ['할 일: 나스닥 2배 상품을 모두 팔고 현금으로', f'· ISA: {P_ISA} → 원화 현금', '· 일반: QLD → 달러 현금(발행어음)'],
    'def': ['할 일: 현금 그대로 · 이번 달 적립금도 현금으로 모아두기', '<i>ISA는 원화 현금 · 일반 계좌는 달러 발행어음</i>'],
    'buy': ['할 일: 모아둔 현금으로 나스닥 2배 상품을 전부 매수', f'· ISA: 원화 현금 → {P_ISA}', '· 일반: 달러 현금 → QLD']}
TODO_V11 = {
    'hold': ['할 일: 그대로 보유 · 이번 달 적립금 매수', f'· 내 ISA → {P_ISA}', '· 아내 ISA → 418660', '· ISA 한도 넘는 돈 → 일반계좌 QLD'],
    'sell': ['할 일: 나스닥 2배 상품을 모두 팔고 현금으로', '· 내 ISA · 아내 ISA: 418660 → 원화 현금', '· 일반계좌: QLD → 달러 현금(발행어음)'],
    'def': ['할 일: 현금 그대로 · 이번 달 적립금도 현금으로 모아두기', '<i>내 · 아내 ISA는 원화 현금 · 한도 넘는 돈은 달러 발행어음</i>'],
    'buy': ['할 일: 모아둔 현금으로 전부 다시 매수', '· 내 ISA · 아내 ISA: 원화 현금 → 418660', '· 일반계좌: 달러 현금 → QLD']}
LEG_HEAD = {'hold': '<b>위험 신호 점검</b> <i>둘 중 하나라도 걸리면 전량 매도</i>',
            'sell': '<b>방어 이유</b> <i>둘 중 하나라도 걸리면 전량 매도</i>',
            'def': '<b>다시 사는 조건</b> <i>방어를 일으킨 쪽이 풀리면 재매수</i>',
            'buy': '<b>해제 이유</b> <i>둘 다 풀림</i>'}
HOLD_HEAD = {'hold': '보유 상품 시세', 'sell': '매도할 상품 시세', 'def': '다시 살 상품 시세', 'buy': '매수할 상품 시세'}
REF_PUBLIC = '원금 손실 확률 약 8% · 보통 최대 낙폭 −38%'
REF_PRIVATE = '9.58억 도달 약 53% · 원금 손실 약 8% · 보통 최대 낙폭 −38%'
DISCLAIMER = '정해진 규칙에 따른 신호 안내이며 투자 권유가 아닙니다.'


def _md_wd(t):
    return f"{t.month}/{t.day}({'월화수목금토일'[t.weekday()]})"


# ---- 시세 (표시 전용 · 신호와 무관) ----
INDEX_SYMS = [('^GSPC', 'S&P500'), ('^IXIC', 'NASDAQ'), ('^DJI', 'DOW'), ('^RUT', 'R2000')]   # 영문 = 고정폭 정렬(한글 폭 기기차 회피)
HOLD_QUOTES = [('418660.KS', P_ISA, 'krw'), ('QLD', P_QLD, 'usd')]   # (야후 기호, 표시 이름, 통화)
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


def index_rows():
    """지수 4종 [(이름, 날짜, 종가, 어제%, 1년%, 고점대비%) | (이름, None …)] — 조회 실패한 지수는 값 None."""
    import yfinance as yf
    out = []
    for sym, nm in INDEX_SYMS:
        try:
            s = _close(yf.download(sym, period='1y', auto_adjust=True, progress=False, threads=False)).dropna()
            if len(s) < 2:
                raise RuntimeError('자료 2일 미만')
            last = float(s.iloc[-1])
            out.append((nm, s.index[-1], last, (last / float(s.iloc[-2]) - 1) * 100,
                        (last / float(s.iloc[0]) - 1) * 100, (last / float(s.max()) - 1) * 100))
        except Exception as e:
            log(f'{sym} 시세 조회 실패(그 줄만 – 표시): {type(e).__name__}: {e}')
            out.append((nm, None, None, None, None, None))
    return out


def hold_rows():
    """상품 2종 [(표시 이름, 가격 글자|None, 어제%|None)]."""
    import yfinance as yf
    out = []
    for sym, disp, cur in HOLD_QUOTES:
        try:
            s = _close(yf.download(sym, period='10d', auto_adjust=True, progress=False, threads=False)).dropna()
            # v12: 한국장 중(KST 15:40 전)에는 야후가 오늘 줄에 장중 가격을 넣음 → 종가가 아니므로 뺌(표시 전용)
            if cur == 'krw' and len(s) and s.index[-1].strftime('%Y-%m-%d') == _kst_today():
                from datetime import timezone, timedelta
                if datetime.now(timezone(timedelta(hours=9))).strftime('%H%M') < '1540':
                    s = s.iloc[:-1]
            if len(s) < 2:
                raise RuntimeError('자료 2일 미만')
            last, chg = float(s.iloc[-1]), (float(s.iloc[-1]) / float(s.iloc[-2]) - 1) * 100
            out.append((disp, f'{last:,.0f}원' if cur == 'krw' else f'${last:.2f}', chg, s.index[-1]))
        except Exception as e:
            log(f'{sym} 시세 조회 실패(가격 줄만 실패 표시): {type(e).__name__}: {e}')
            out.append((disp, None, None))
    return out


def market_rows():
    """(지수 줄, 상품 줄) — 어떤 예외도 밖으로 내보내지 않음(시세는 표시 전용 · 신호는 그대로 나감)."""
    try:
        ir = index_rows()
    except Exception as e:
        log(f'지수 시세 실패: {type(e).__name__}: {e}')
        ir = [(nm, None, None, None, None, None) for _, nm in INDEX_SYMS]
    try:
        hr = hold_rows()
    except Exception as e:
        log(f'상품 시세 실패: {type(e).__name__}: {e}')
        hr = [(disp, None, None) for _, disp, _ in HOLD_QUOTES]
    return ir, hr


def render_index(rows):
    import html as _h
    ok = [x for x in rows if x[2] is not None]
    if not ok:
        return ['<b>지수 마감</b>', f'<i>지수 {QUOTE_FAIL_TEXT}</i>']
    dt = max(x[1] for x in ok)
    body = []
    for nm, _, last, chg, yoy, dd in rows:
        if last is None:
            body.append(_padw(nm, 6) + _rjw('–', 7) + _rjw('–', 5) + _rjw('–', 4) + _rjw('–', 6))
        else:
            body.append(_padw(nm, 6) + _rjw(format(last, ',.0f'), 7) + _rjw('%+.1f' % chg, 5)
                        + _rjw('%+.0f' % yoy, 4) + _rjw('%+.1f' % dd, 6))
    return [f'<b>지수 마감 {dt.month}/{dt.day}</b>', '<i>종가 · 어제% · 1년% · 고점 대비%</i>',
            '<code>' + _h.escape('\n'.join(body), quote=False) + '</code>']


def render_hold(rows, head):
    out = [f'<b>{head}</b>']
    for disp, px, chg, *_ in rows:
        out += [disp, QUOTE_FAIL_TEXT if px is None else f'{px} (어제 {chg:+.1f}%)']
    return out


def market_block(idx_fn=None, hold_fn=None):
    """(옛 v9 호환) 시세 블록 글자 — v11 모양. 어떤 예외도 밖으로 내보내지 않음."""
    ir, hr = market_rows() if idx_fn is None and hold_fn is None else (idx_fn(), hold_fn())
    return '\n'.join(render_index(ir) + [''] + render_hold(hr, '상품 시세'))


# ---- v12 구독자 메시지(2026-12-03 사용자 지시 · 표시 전용) ----
# 기준: 주식을 처음 보는 사람도 이해. 국기 이모지 금지 · 고정폭 줄은 <pre> · 매일 반복되던 용어 풀이 · 모의실험 줄은 접는 칸으로.
# 신호 계산 · 숫자 · 상태 키 변경 0 — compute() 가 돌려준 값을 읽기만 함.
PUB_IDX_NAME = {'S&P500': 'S&P500', 'NASDAQ': '나스닥', 'DOW': '다우', 'R2000': '러셀'}
P_ISA_CODE = '418660'


def _mo_day(t):
    return f"{t.month}월 {t.day}일"


def _sgn(v, fmt):
    """부호 붙인 숫자 · 빼기는 '−'(U+2212)."""
    return (fmt % v).replace('-', '−')


def _pre(rows):
    import html as _h
    return '<pre>' + _h.escape('\n'.join(rows), quote=False) + '</pre>'


def _legs_on_yesterday(r):
    """재매수 날: 어제(직전 지수 거래일)까지 켜져 있던 다리 (주가 흐름, 회사채) — 읽기만."""
    import bisect
    d = r[MAIN]
    days = list(d['below'].index)
    ma = list(d['ma_states'])
    if len(days) < 2:
        return False, False
    t = days[-2]
    hy_days = list(r['hy_raw'].index)
    i = bisect.bisect_right(hy_days, t) - 1
    hy_on = bool(list(r['hy_states'])[i]) if i >= 0 else False
    return bool(ma[-2]), hy_on


def _price_line(hold):
    """할 일 아래 '최근 종가' 줄 — hold = hold_rows() 결과 [(이름, 가격 글자|None, 어제%|None, 날짜)] (418660, QLD 순).
    시장마다 마지막 종가 날짜가 달라(아침 기준 418660 = 전날 한국장 · QLD = 밤사이 미국장) 날짜를 붙임."""
    def one(i):
        x = hold[i] if len(hold) > i else (None, None, None)
        if x[1] is None:
            return QUOTE_FAIL_TEXT
        return x[1] + (f"({x[3].month}/{x[3].day})" if len(x) > 3 and x[3] is not None else '')
    return f"최근 종가: {P_ISA_CODE} {one(0)} · QLD {one(1)}"


# 매매 날짜 = 시장별 다음 거래일(표시 전용). 미국 = 규칙 기반 NYSE 휴장(eps-momentum-us _nyse_holidays 와 같은 규칙 ·
# 그쪽에서 mcal 2020~2030 대조 검증) · 한국 = KRX 휴장 표(2026~2027 · 제가 적은 표 · 해마다 KRX 공지로 확인 · 표 밖 해는 주말만).
KRX_CLOSED = {
    '2026-01-01', '2026-02-16', '2026-02-17', '2026-02-18', '2026-03-02', '2026-05-01', '2026-05-05',
    '2026-05-25', '2026-06-03', '2026-08-17', '2026-09-24', '2026-09-25', '2026-10-05', '2026-10-09',
    '2026-12-25', '2026-12-31',
    '2027-01-01', '2027-02-08', '2027-02-09', '2027-03-01', '2027-05-05', '2027-05-13', '2027-08-16',
    '2027-09-14', '2027-09-15', '2027-09-16', '2027-10-04', '2027-10-11', '2027-12-27', '2027-12-31'}


def _nyse_holidays(year):
    from datetime import date, timedelta

    def nth_wd(month, weekday, n):
        if n > 0:
            d = date(year, month, 1)
            d += timedelta(days=(weekday - d.weekday()) % 7)
            return d + timedelta(days=7 * (n - 1))
        d = (date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)) - timedelta(days=1)
        return d - timedelta(days=(d.weekday() - weekday) % 7)

    def observed(d, is_newyear=False):
        if d.weekday() == 5:
            return None if is_newyear else d - timedelta(days=1)
        if d.weekday() == 6:
            return d + timedelta(days=1)
        return d
    a, b, c = year % 19, year // 100, year % 100
    e = ((19 * a + b - b // 4 - ((b - (b + 8) // 25 + 1) // 3) + 15) % 30)
    f = (32 + 2 * (b % 4) + 2 * (c // 4) - e - (c % 4)) % 7
    g = a + 11 * e + 22 * f
    easter = date(year, 3 if (e + f - 7 * (g // 451) + 114) // 31 == 3 else 4,
                  ((e + f - 7 * (g // 451) + 114) % 31) + 1)
    out = {observed(date(year, 1, 1), True), nth_wd(1, 0, 3), nth_wd(2, 0, 3),
           easter - timedelta(days=2), nth_wd(5, 0, -1),
           observed(date(year, 7, 4)), nth_wd(9, 0, 1), nth_wd(11, 3, 4),
           observed(date(year, 12, 25))}
    if year >= 2022:
        out.add(observed(date(year, 6, 19)))
    return {d for d in out if d is not None}


def _next_open(today, market):
    """today(한국 날짜) 이후 첫 거래일(오늘 포함). 아침 발송 기준: 한국장 = 오늘 낮 · 미국장 = 오늘 밤(미국 날짜 = 같은 날)."""
    from datetime import timedelta
    d = today
    for _ in range(15):
        if d.weekday() < 5 and (d.strftime('%Y-%m-%d') not in KRX_CLOSED if market == 'kr'
                                else d not in _nyse_holidays(d.year)):
            return d
        d += timedelta(days=1)
    return d


def _trade_days(today=None):
    from datetime import date
    t = today or date.fromisoformat(_kst_today())
    return _next_open(t, 'kr'), _next_open(t, 'us')


def krx_table_warning(today=None):
    """KRX 휴장 표 마지막 해 12월 1일부터, 다음 해 표가 없으면 경고 한 줄(개인 로그용 · 채널 아님). 없으면 None.
    표에 없는 해는 주말만 반영해 계속 돎(멈추지 않음)."""
    from datetime import date
    t = today or date.fromisoformat(_kst_today())
    years = {int(x[:4]) for x in KRX_CLOSED}
    last = max(years)
    need = t.year + 1 if t.month == 12 else t.year
    if t >= date(last, 12, 1) and need not in years:
        return f"⚠️ KRX 휴장 표가 {last}년까지뿐입니다. {last + 1}년 휴장일을 추가하세요."
    return None


def _kday(d):
    return f"{d.month}월 {d.day}일({'월화수목금토일'[d.weekday()]})"


def build_public(r, prev, market=None, tail=None, today=None):
    """v12 구독자용 한 통 — (cur, 본문). 순서: 상태 블록(4 경우) → 회사채 위험 → 주가 흐름 → 어제 미국장 → (tail = AI 시황) → 처음 보시는 분께(접힘)."""
    prev = dict(prev) if prev else {}
    prev.pop('_def_asset', None)
    cur = {k: ('defense' if r[k]['defense'] else 'boost') for k, _, _, _ in SLEEVES}
    d = r[MAIN]
    pv = prev.get(MAIN)
    if pv is not None and cur[MAIN] != pv:
        st = 'sell' if cur[MAIN] == 'defense' else 'buy'
    else:
        st = 'def' if cur[MAIN] == 'defense' else 'hold'
    below, above, raw, clear = d['below_streak'], d['above_streak'], r['hy_raw_streak'], r['hy_clear_streak']
    idx_rows, hold = market if market is not None else market_rows()
    L = []

    # ── 상태 블록 ──
    if st == 'def':
        sp = defense_spell(r)
        L += ['<b>🟡 지금은 쉬는 중 · 오늘 매매 없음</b>']
        # 표시만(2026-12-03 사용자 승인): 신호일(미국장 마감) → 실제 매도일(그다음 아침 메시지 뒤 첫 거래일). 신호 계산 변경 0.
        if sp['start'] is not None:
            from datetime import timedelta as _td
            _s0 = sp['start'].date() if hasattr(sp['start'], 'date') else sp['start']
            _kd, _ud = _next_open(_s0 + _td(days=1), 'kr'), _next_open(_s0 + _td(days=1), 'us')
            _sell = _mo_day(_kd) if _kd == _ud else f"한국 {_mo_day(_kd)} · 미국 {_mo_day(_ud)}"
            L += [f"{_mo_day(sp['start'])} 미국장 마감 위험 신호 → {_sell} 매도 · 쉬는 중"]
        else:
            L += ['시장 위험 신호가 켜져서']
        L += ['주식을 팔고 현금으로 기다리고 있어요.', '', '<b>📍 언제 다시 사나요?</b>']
        if r['hy_def']:
            L += ['회사채 위험이 진정되면 다시 사요.',
                  f"지금 진정 {clear}일째 · {HY_NX}일 이어지면 매수" if clear > 0 else f"아직 진정 전 · 진정이 {HY_NX}일 이어지면 매수"]
        if d['ma_def']:
            L += ['주가가 200일 평균 위로 올라오면 다시 사요.',
                  f"지금 평균 위 {above}일째 · {MA_CONFIRM}일 이어지면 매수" if above > 0 else f"아직 평균 아래 · 평균 위가 {MA_CONFIRM}일 이어지면 매수"]
        # 방어 원인이 아닌 다리가 경보 쌓이는 중 → 그쪽도 켜지면 두 신호가 모두 풀려야 재매수(남은 일수 = 실제 계산값)
        if not d['ma_def'] and below > 0:
            L.append(f"⚠️ 주가 흐름이 {MA_CONFIRM - below}일 더 평균 아래면 그쪽 신호도 켜져서, 두 신호가 모두 풀려야 다시 사요.")
        if not r['hy_def'] and raw > 0:
            L.append(f"⚠️ 회사채 위험이 {HY_NE - raw}일 더 위험선 위면 그쪽 신호도 켜져서, 두 신호가 모두 풀려야 다시 사요.")
    elif st == 'hold':
        L += ['<b>🟢 보유 중 · 오늘 매매 없음</b>', '시장 위험 신호가 없어서 그대로 들고 가요.',
              '이번 달 적립금도 나스닥 2배 상품으로 사요.', '', '<b>📍 언제 파나요?</b>',
              '아래 둘 중 하나라도 켜지면 다음 날 전부 팔아요.',
              '회사채 위험: ' + (f"위험선 위 {raw}/{HY_NE}일째" if raw > 0 else '위험선 아래 · 문제 없음'),
              '주가 흐름: ' + (f"200일 평균 아래 {below}/{MA_CONFIRM}일째" if below > 0 else '200일 평균 위 · 문제 없음')]
    elif st == 'sell':
        L += ['<b>🔴 매도 신호 · 다음 거래일에 전부 팔아요</b>']
        if r['hy_def']:
            L.append(f"회사채 위험이 {HY_NE}일 연속 위험선을 넘었어요.")
        if d['ma_def']:
            L.append(f"나스닥100이 {MA_CONFIRM}일 연속 200일 평균 아래에 있어요.")
        kd, ud = _trade_days(today)
        L += ['', '<b>할 일</b>', f"ISA: {_kday(kd)} 한국장에서 {P_ISA} → 원화 현금",
              f"일반계좌: {_kday(ud)} 밤 미국장에서 QLD → 달러 발행어음", _price_line(hold)]
    else:
        ma_was, hy_was = _legs_on_yesterday(r)
        L += ['<b>🔵 재매수 신호 · 다음 거래일에 전부 사요</b>']
        if hy_was:
            L.append(f"회사채 위험이 {HY_NX}일 연속 진정됐어요.")
        if ma_was:
            L.append(f"나스닥100이 {MA_CONFIRM}일 연속 200일 평균 위에 있어요.")
        sp = defense_spell(r, ended=True)
        if sp['start'] is not None:
            L.append(f"({_mo_day(sp['start'])} ~ {_mo_day(d['px_date'])} 쉬었어요)")
        kd, ud = _trade_days(today)
        L += ['', '<b>할 일</b>', f"ISA: {_kday(kd)} 한국장에서 원화 현금 → {P_ISA}",
              f"일반계좌: {_kday(ud)} 밤 미국장에서 달러 → QLD",
              '쉬는 동안 모은 적립금도 함께 사요.', _price_line(hold)]
    L.append('')

    # ── 회사채 위험 ──
    gap = r['hy_now'] - r['hy_trough']
    L += ['<b>📊 회사채 위험 (오늘의 핵심 신호)</b>',
          _pre([_padw('지금', 12) + f"{r['hy_now']:.2f}%",
                _padw('6개월 최저', 12) + f"{r['hy_trough']:.2f}%",
                _padw('차이', 12) + _sgn(gap, '%+.2f') + f"%p  ← {HY_MARGIN:.1f}%p 넘으면 위험"])]
    if raw > 0:
        L.append(f"→ 위험선 위 · {raw}/{HY_NE}일째" if not r['hy_def'] else f"→ 위험선 위 {raw}일째")
    elif gap >= HY_MARGIN:
        # 차이는 기준을 넘었지만 한 달 전보다 낮아 경보 조건이 아님(규칙: 6개월 최저 +1.0%p 이상 AND 20거래일 전보다 높음)
        L.append('→ 기준은 넘었지만 한 달 전보다 낮아서 아직 위험 아님')
    elif r['hy_def']:
        L.append(f"→ 위험선 아래로 내려온 지 {clear}일째")
    else:
        L.append(f"→ 위험선 아래 · {clear}일째")
    lag = _bday_lag(r['hy_date'], d['px_date'])
    if lag >= HY_LAG_WARN:
        L.append(f"⚠️ 회사채 자료가 평소보다 늦어요(마지막 {r['hy_date'].month}/{r['hy_date'].day}) · 마지막 자료로 판단했어요")
    L.append('')

    # ── 주가 흐름 ──
    gap_pct = (d['px_now'] / d['ma_now'] - 1) * 100
    if d['ma_def']:
        ma_s = (f"평균 위 {above}일째 · {MA_CONFIRM}일 이어지면 이쪽 신호가 풀려요" if above > 0
                else '평균 아래 · 이쪽 위험 신호가 켜져 있어요')
    else:
        ma_s = f"평균 아래 {below}일째 · {MA_CONFIRM}일 채우면 위험 신호" if below > 0 else '평균 위 · 문제 없음'
    L += ['<b>📊 주가 흐름</b>', f"나스닥100이 200일 평균보다 {_sgn(gap_pct, '%+.1f')}%", ma_s, '']

    # ── 어제 미국장 ──
    ok = [x for x in idx_rows if x[2] is not None]
    if ok:
        dt = max(x[1] for x in ok)
        rows = []
        for nm, _, last, chg, _, _ in idx_rows:
            n = PUB_IDX_NAME.get(nm, nm)
            if last is None:
                rows.append(_padw(n, 7) + _rjw('–', 7) + _rjw('–', 7))
            else:
                rows.append(_padw(n, 7) + _rjw(format(last, ',.0f'), 7) + _rjw(_sgn(chg, '%+.1f') + '%', 7))
        L += [f"<b>어제 미국장 ({dt.month}/{dt.day})</b>", _pre(rows)]
    else:
        L += ['<b>어제 미국장</b>', f"지수 {QUOTE_FAIL_TEXT}"]

    # ── AI 시황(부르는 쪽이 생성됐을 때만 넘김) ──
    if tail:
        L += [''] + list(tail)

    # ── 처음 보시는 분께(접힘) ──
    L += ['', '<blockquote expandable><b>▸ 처음 보시는 분께</b>',
          '이 신호는 나스닥100 2배 상품을 들고 있다가, 위험 신호가 켜지면 팔고 현금으로 쉬는 규칙이에요.',
          '',
          '200일 평균: 최근 200거래일(약 10개월) 나스닥100 평균 가격. '
          f'주가가 이 아래에 {MA_CONFIRM}일 이어지면 위험 신호예요.',
          '회사채 위험(HY): 위험한 회사채가 국채보다 더 주는 금리. 오르면 시장이 불안하다는 뜻이에요. '
          f'6개월 최저보다 {HY_MARGIN:.1f}%p 넘게 올라 있고 한 달 전보다 높은 날이 {HY_NE}일 이어지면 위험 신호예요.',
          '',
          '팔 때: 둘 중 하나라도 켜지면 다음 거래일에 전부 팔아요.',
          '살 때: 켜졌던 신호가 풀리면 다음 거래일에 전부 사요.',
          '쉬는 동안 돈 두는 곳: ISA는 원화 현금, 일반계좌는 달러 발행어음.',
          '',
          '과거 모의실험: 7년 매달 적립 기준 원금 손실 확률 약 8%, 보통 최대 낙폭 −38%.',
          f"{DISCLAIMER}</blockquote>"]
    return cur, '\n'.join(L)


def compose_public(r, prev, market=None, today=None, tail=None):
    """구독자용 한 통(eps-momentum-us index-briefing 이 채널로 보냄) — (cur, 본문).
    tail = 기준 날짜 줄 뒤 · 면책 줄 앞에 넣을 줄 목록(eps 의 AI 시황). prev 는 부르는 쪽 상태(eps 는 자기 상태 파일)."""
    return build_public(r, prev, market=market, tail=tail)   # v12(2026-12-03) · 옛 v11 은 build_message(public=True)


def fake_case(r, case):
    """시험 발송용 가상값(67단계 · target=test 에서만 씀). 진짜 r 을 복사해 상태 · 연속 일수만 바꿈 → (r, prev)."""
    import copy
    f = copy.copy(r)
    d = dict(r[MAIN])
    if case == 'hold':
        d.update(ma_def=False, below_streak=0, above_streak=40, defense=False, px_now=d['ma_now'] * 1.062)
        f.update(hy_def=False, hy_raw_streak=3, hy_clear_streak=0, hy_now=3.42, hy_trough=2.30)
        prev = {MAIN: 'boost'}
    elif case == 'sell':
        d.update(ma_def=False, below_streak=11, above_streak=0, defense=True)
        f.update(hy_def=True, hy_raw_streak=5, hy_clear_streak=0, hy_now=r['hy_trough'] + 1.12)   # v12: 차이가 기준(1.0%p) 위로 보이게
        prev = {MAIN: 'boost'}
    elif case == 'buy':
        d.update(ma_def=False, below_streak=0, above_streak=20, defense=False, px_now=d['ma_now'] * 1.031)
        f.update(hy_def=False, hy_raw_streak=0, hy_clear_streak=20, hy_now=2.91, hy_trough=2.60)
        # v12[6]: 쉰 기간이 진정 20일을 담을 만큼 — 날짜별 상태 기록 자체를 가상으로 만듦(표시 코드는 진짜 경로 그대로 기록에서 읽음).
        #   매도 신호 = 오늘 판정일 45거래일 전 · 어제까지 방어(회사채 다리) · 오늘 해제. 추세 다리는 꺼 둠.
        days = list(d['below'].index)
        t0, t1 = days[max(-len(days), -46)], days[-2]
        f.update(hy_states=[bool(t0 <= t <= t1) for t in r['hy_raw'].index])
        d.update(ma_states=[False] * len(d['ma_states']))
        prev = {MAIN: 'defense'}
    else:
        raise ValueError(case)
    f[MAIN] = d
    return f, prev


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
