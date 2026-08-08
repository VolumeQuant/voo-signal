# -*- coding: utf-8 -*-
"""VOO MA+HY 신호 엔진 (독립 시스템, 2026-08-08)

전략: 평소 VOO 100% / 아래 둘 중 하나라도 발동 시 전량 현금(수시형 발행어음·RP·CMA)
  [추세] S&P500 종가 < 200일 이동평균, 15거래일 연속 (복귀: 위 15거래일 연속)
  [신용] HY-OAS가 126거래일 최저 대비 +1.0%p 이상 AND 20거래일 전보다 높음, 5거래일 연속
         (복귀: 조건 해소 20거래일 연속)
판정: 종가 기준 확정, 매매는 다음 거래일. 상태는 매일 전체 히스토리에서 무상태 재계산.

사용: python voo_signal.py           # 계산 + 텔레그램 발송 (매일 크론)
      python voo_signal.py --dry    # 발송 없이 메시지 출력
      python voo_signal.py --selftest  # 1997~ 방어 에피소드 전부 출력 (백테스트 대조)

검증 근거: 1997-07~2026-08 SPY 백테스트 CAGR 10.33%/MDD -18.8%, 롤링 5년 97개 창 전부 낙폭 개선.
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
MA_PERIOD = 200
MA_CONFIRM = 15          # 진입/복귀 대칭
HY_MARGIN = 1.0          # 6개월 최저 대비 +%p
HY_TROUGH_WIN = 126      # 거래일 (약 6개월)
HY_MOM_LAG = 20          # "상승 중" 판정: 20거래일 전 대비
HY_NE, HY_NX = 5, 20     # 발동 5일 / 해제 20일
FRED_URL = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2'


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


def fetch_spx():
    import yfinance as yf
    df = yf.download('^GSPC', start='1995-01-01', auto_adjust=True, progress=False, threads=2)
    cl = df['Close']
    if hasattr(cl, 'columns'):
        cl = cl.iloc[:, 0]
    cl = cl.dropna()
    if len(cl) < MA_PERIOD + MA_CONFIRM + 10:
        raise RuntimeError(f"S&P500 데이터 부족: {len(cl)}행")
    return cl


def _fred_recent():
    """FRED 공개 CSV (이 시리즈는 최근 ~3년만 제공). curl 우선(urllib은 이 네트워크서 차단)."""
    import pandas as pd
    import subprocess
    err = []
    for attempt in range(2):
        try:
            p = subprocess.run(['curl.exe', '-s', '-m', '120', FRED_URL],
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


def compute(spx, hy):
    """두 leg 상태 + 진단정보. 전체 히스토리 무상태 재계산."""
    ma = spx.rolling(MA_PERIOD).mean()
    below = (spx < ma).dropna()
    ma_states = confirm_asym(list(below.values), MA_CONFIRM, MA_CONFIRM)

    trough = hy.rolling(HY_TROUGH_WIN).min()
    hy_raw = ((hy - trough) >= HY_MARGIN) & (hy > hy.shift(HY_MOM_LAG))
    hy_raw = hy_raw.fillna(False)
    hy_states = confirm_asym(list(hy_raw.values), HY_NE, HY_NX)

    def streak(vals, want):
        n = 0
        for v in reversed(vals):
            if bool(v) == want:
                n += 1
            else:
                break
        return n

    return {
        'ma_def': ma_states[-1],
        'hy_def': hy_states[-1],
        'ma_below_streak': streak(list(below.values), True),
        'ma_above_streak': streak(list(below.values), False),
        'hy_raw_streak': streak(list(hy_raw.values), True),
        'hy_clear_streak': streak(list(hy_raw.values), False),
        'spx_now': float(spx.iloc[-1]), 'ma_now': float(ma.iloc[-1]),
        'spx_date': spx.index[-1], 'hy_date': hy.index[-1],
        'hy_now': float(hy.iloc[-1]), 'hy_trough': float(trough.iloc[-1]),
        'hy_rising': bool(hy.iloc[-1] > hy.shift(HY_MOM_LAG).iloc[-1]),
        'below': below, 'ma_states': ma_states, 'hy_states': hy_states, 'hy_raw': hy_raw,
    }


def build_message(r, prev_state):
    defense = r['ma_def'] or r['hy_def']
    state = 'defense' if defense else 'boost'
    lines = []

    if state != prev_state and prev_state is not None:
        if defense:
            lines.append('🚨🚨 <b>방어 전환 — VOO 전량 매도</b> 🚨🚨')
            why = []
            if r['ma_def']:
                why.append('S&P500 200일선 이탈 15일 확정')
            if r['hy_def']:
                why.append('신용 스프레드 경보 확정')
            lines.append(f"사유: {' + '.join(why)}")
            lines.append('지시: 다음 거래일 VOO 전량 매도 → 수시형 발행어음/RP/CMA.')
            lines.append('월 적립도 중단하고 현금에 적립.')
        else:
            lines.append('✅✅ <b>공격 복귀 — VOO 전량 매수</b> ✅✅')
            lines.append('지시: 다음 거래일 현금 전부(적립분 포함)로 VOO 일괄 매수.')
        lines.append('')

    icon = '🔴 방어 (현금 100%)' if defense else '🟢 공격 (VOO 100%)'
    lines.append(f"<b>VOO 신호</b> — {icon}")

    # 추세 leg
    gap_pct = (r['spx_now'] / r['ma_now'] - 1) * 100
    if r['ma_def']:
        t = f"200일선 {gap_pct:+.1f}% — 방어 중"
        if r['ma_above_streak'] > 0:
            t += f", 회복 {r['ma_above_streak']}/{MA_CONFIRM}일"
    else:
        t = f"200일선 {gap_pct:+.1f}%"
        if r['ma_below_streak'] > 0:
            t += f" — ⚠️이탈 {r['ma_below_streak']}/{MA_CONFIRM}일째"
        else:
            t += ' — 정상'
    lines.append(f"추세: {t}")

    # 신용 leg
    hy_gap = r['hy_now'] - r['hy_trough']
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

    lines.append(f"<i>데이터: S&P {r['spx_date']:%m/%d} · HY {r['hy_date']:%m/%d}(1일지연 정상)</i>")
    return state, '\n'.join(lines)


def send_telegram(text):
    import urllib.request
    import urllib.parse
    cfg = json.loads(CONFIG.read_text(encoding='utf-8'))
    token, chat = cfg['telegram_bot_token'], cfg['telegram_chat_id']
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text, 'parse_mode': 'HTML'}).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30)
    ok = json.loads(resp.read()).get('ok')
    if not ok:
        raise RuntimeError('telegram sendMessage not ok')


def selftest():
    """1997-07 이후 방어 에피소드 전부 출력 — 백테스트(18회)와 대조용."""
    import pandas as pd
    spx, hy = fetch_spx(), fetch_hy()
    r = compute(spx, hy)
    ma_s = pd.Series(r['ma_states'], index=r['below'].index)
    hy_s = pd.Series(r['hy_states'], index=r['hy_raw'].index)
    all_days = spx.index[spx.index >= '1997-07-01']
    ma_a = ma_s.reindex(all_days, method='ffill').fillna(False)
    hy_a = hy_s.reindex(all_days, method='ffill').fillna(False)
    d = (ma_a | hy_a).astype(int)
    sw = d.diff().fillna(d.iloc[0])
    starts = list(all_days[sw == 1])
    ends = list(all_days[sw == -1])
    print(f"방어 에피소드 {len(starts)}회 (신호 확정일 기준):")
    for st in starts:
        en = next((e for e in ends if e > st), None)
        print(f"  {st.date()} ~ {en.date() if en else '진행중'}")


def main():
    dry = '--dry' in sys.argv
    if '--selftest' in sys.argv:
        selftest()
        return
    try:
        spx, hy = fetch_spx(), fetch_hy()
        r = compute(spx, hy)
        prev = None
        if STATE_FILE.exists():
            prev = json.loads(STATE_FILE.read_text(encoding='utf-8')).get('state')
        state, msg = build_message(r, prev)
        if dry:
            print(msg)
        else:
            send_telegram(msg)
            STATE_FILE.write_text(json.dumps(
                {'state': state, 'date': str(r['spx_date'].date()),
                 'updated': datetime.now().isoformat()}, ensure_ascii=False), encoding='utf-8')
            log(f"발송 완료: {state} (S&P {r['spx_date']:%m/%d})")
    except Exception as e:
        err = f"⚠️ VOO 신호 계산 실패 — 어제 상태 유지하고 수동 확인 필요\n{type(e).__name__}: {e}"
        log(f"ERROR: {traceback.format_exc()}")
        if not dry:
            try:
                send_telegram(err)
            except Exception:
                log("ERROR: 텔레그램 발송도 실패 (무소음 위험!)")
        else:
            print(err)
        sys.exit(1)


if __name__ == '__main__':
    main()
