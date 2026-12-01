# 66단계 조사 — 텔레그램 방 3개 · 보내는 곳 · Secrets 이름 (읽기 전용)

생성 2026-12-01 15시대(KST) · 코드 · 워크플로 · Secrets 수정 없음 · 발송 · dry 없음 · 값(토큰 · 키 · 방 ID)은 적지 않음. 이름과 위치만 적음.

## 0. 지금 실제 상태 (먼저 볼 것)

이번 조사 지시 직전에 받은 승인으로, 66단계 변경은 **이미 반영 · push 됨**:

- voo-signal master = `cd384a1`(시험 브랜치 `s66-one-message` 를 합침, 브랜치는 남아 있음). `voo_signal.py` v9: 신호 + 기대값 줄 + 시세 블록.
- eps-momentum-us `5c3dc3b`: `index-briefing.yml` · `unified-signal.yml` · `daily-screening.yml` 의 `schedule` 주석 처리(수동 실행은 남음).

그래서 **되돌리지 않으면 내일(12/02) 아침**:

| 방 | 내일 아침 |
|---|---|
| KOREA QUANT | voo-signal 합친 메시지 1통(07:37 예정 · 평소 4~6시간 늦게 뜸) |
| 데일리 미국 종목 브리핑(구독자 채널) | **아무것도 안 감**(index-briefing 정기 실행 꺼짐) |
| Eps Momentum US | 아무것도 안 감(index-briefing · daily-screening 정기 실행 꺼짐) |

## 1. 방마다 누가 보내나

| 방 | repo · 워크플로 | 코드(함수) | Secrets 이름(봇 · 방) | 근거 |
|---|---|---|---|---|
| **KOREA QUANT** | voo-signal `daily-signal.yml`(정기 + 수동) | `voo_signal.py` `main()` → `send_telegram()`(줄 약 413~428) | 봇 `TELEGRAM_BOT_TOKEN`(voo-signal) · 방 `TELEGRAM_CHAT_ID`(voo-signal) | 워크플로 env 두 줄. 로그 "발송 완료" |
| **데일리 미국 종목 브리핑** | eps `index-briefing.yml`(정기는 지금 꺼짐 · 수동 남음) | `unified_vm_track.py` `_compose_index_and_send()`(3258~) → 채널 부분(3412~3426) `_send_long()` | 봇 `TELEGRAM_BOT_TOKEN`(eps) · 방 `TELEGRAM_CHAT_ID`(eps, env 이름 `UNIFIED_CHANNEL_ID` 로 넘김 · `no_channel=1` 이면 빈 값) | yml 78~80줄. 12/01 수동 실행 로그 "채널 발송 완료: 데일리 미국 종목 브리핑". `UNIFIED_CHANNEL_BOT_TOKEN` 은 안 넘김 → 개인봇과 같은 eps 봇으로 보냄 |
| **Eps Momentum US**(추정: eps 봇 개인 대화방) | ① eps `index-briefing.yml` ② eps `daily-screening.yml` ③ eps `test-private-only.yml`(수동) ④ eps `unified-signal.yml`(지금은 보낼 메시지 없음) | ① `_compose_index_and_send()` → `_tg_personal()`(3225~) → `_send_long()`(3407~3408) ② `daily_runner.py` 시스템 로그 `send_telegram_long(msg_log, …, chat_id=private_id)`(7621) · 수집 미달 경보 `_send_personal_alert()`(7398 · 7409) · 아침 Signal/AI Risk 는 `US_MORNING_MSG_DISABLE=1` 로 꺼짐(7584~7599) ④ `VM_LEDGER_ONLY=1` → 원장만(12/01 로그 "메시지 발송 없음") | 봇 `TELEGRAM_BOT_TOKEN`(eps) · 방 `TELEGRAM_PRIVATE_ID`(eps) | yml env. 12/01 로그 "개인봇 발송 완료". "Eps Momentum US" 가 이 개인 대화방이라는 건 이름으로 한 추정 — 코드로는 확인 불가 |

**같은 봇인가**
- 데일리 미국 종목 브리핑 · Eps Momentum US = **같은 봇**(둘 다 eps 의 `TELEGRAM_BOT_TOKEN` 하나로 보냄 · 코드상 확실).
- KOREA QUANT 를 보내는 voo-signal 봇과 eps 봇이 같은지는 **알 수 없음**. Secrets 이름은 둘 다 `TELEGRAM_BOT_TOKEN` 이지만 repo 가 다르고 등록일도 다름(voo-signal 2026-08-09 · eps 2026-05-02). 이 PC 에 voo-signal 의 `config.json` 이 없어 로컬 비교도 못 함. 값을 대조하거나 봇 이름을 묻는(getMe) 일은 하지 않았음.

## 2. Secrets 이름 (gh secret list · 이름과 등록일만)

| repo | 이름 |
|---|---|
| voo-signal | `TELEGRAM_BOT_TOKEN`(2026-08-09) · `TELEGRAM_CHAT_ID`(2026-08-09) |
| eps-momentum-us | `ECOS_API_KEY` · `FRED_API_KEY` · `GEMINI_API_KEY` · `KR_REPO_TOKEN` · `TELEGRAM_BOT_TOKEN`(2026-05-02) · `TELEGRAM_CHAT_ID`(2026-05-02) · `TELEGRAM_PRIVATE_ID`(2026-02-05) |

Variables 는 두 repo 모두 없음.

## 3. 워크플로별 정기 실행 · 보내는 것

시각은 cron 기준(KST). 실제로는 GitHub 가 늦게 띄움(11/26~11/30 실측: voo daily-signal 07:37 예정 → 12:11~13:28, eps index-briefing 06:07 예정 → 11:37~12:33).

| repo · 워크플로 | 정기 실행(cron) | 지금 상태 | 보내는 것 |
|---|---|---|---|
| voo `daily-signal.yml` | 매일 07:37 (`37 22 * * *` UTC) | 켜짐 | KOREA QUANT: v9 합친 메시지(신호 + 기대값 + 지수 마감 + 보유 ETF). 발송 뒤 `last_state.json` · `hy_history.csv` 커밋 |
| voo `hy-probe.yml`(이름 hy-probe-temp) | 매일 21:00~23:50 10분마다 (`*/10 12-14 * * *` UTC) | 켜짐 | 보내는 것 없음(FRED 마지막 줄을 로그에 찍기만) |
| eps `index-briefing.yml` | 월~토 06:07 · 06:47(백업 · 날짜 가드) | **정기 꺼짐**(12/01) · 수동 남음 | 채널 + 개인봇: 지수 브리핑(신호 상태 · 기대값 · 지수 마감 · 보유 ETF · 매도 신호 점검 · AI 시황). 발송 뒤 `data_cache/voo_state_unified.json` 커밋 |
| eps `unified-signal.yml` | 월~토 08:00 · 08:30 + daily-screening 끝나면 자동(`workflow_run`) | **정기 꺼짐**(12/01) · `workflow_run` · 수동 남음 | 원장만(`VM_LEDGER_ONLY=1`) — 메시지 없음 |
| eps `daily-screening.yml` | 화~토 05:58 | **정기 꺼짐**(12/01) · 수동 남음 | 개인봇: 시스템 로그(매 실행) · 수집 미달 경보(있을 때). 아침 Signal/AI Risk 는 꺼짐. gap_sleeve 단계 `if: false` · paper_tracker 는 기록만 |
| eps `test-private-only.yml` | 없음(수동만) | — | 개인봇: `daily_runner.py` 시험 실행 |

## 4. 서로 읽는 곳

**voo-signal → eps 를 읽는 곳: 없음.** `daily-signal.yml` 은 자기 repo 만 checkout(27줄), `voo_signal.py` 가 읽는 것은 자기 파일(`last_state.json` 63줄 · `hy_history.csv` 154~157줄 · 로컬 `config.json` 62줄) · FRED(74줄) · 야후 시세뿐. `hy-probe.yml` 은 FRED 만.

**eps → voo-signal 을 읽는 곳: 있음(지수 브리핑).**

| 위치 | 읽는 것 |
|---|---|
| eps `index-briefing.yml` 53~59줄 | `VolumeQuant/voo-signal` 을 `voo-signal/` 에 checkout(토큰 `KR_REPO_TOKEN`) |
| eps `index-briefing.yml` 82줄 | `VOO_SIGNAL_DIR` = 그 폴더 |
| eps `unified_vm_track.py` 2995~3004 `_load_voo_signal()` | `voo_signal.py` 를 모듈로 불러옴(다른 후보 경로: `C:\dev\invest\voo-signal` 등) |
| 같은 파일 3011~3021 `_index_status()` | `vs.fetch_index` · `vs.fetch_hy`(→ voo-signal 의 `hy_history.csv` 를 읽음) · `vs.compute` · `vs.SLEEVES` |
| 같은 파일 3050~3053 `_expect_lines()` · 3267 · 3299 등 | `vs.EXPECT_TEXT` · `vs.def_asset` · `vs.ALLOC` · `vs.MA_CONFIRM` · `vs.HY_NE` · `vs.HY_NX` · `vs.HY_MARGIN` |

eps 는 voo-signal 의 `last_state.json` 은 읽지 않음 — 전환 배너용 이전 상태는 자기 파일 `data_cache/voo_state_unified.json`(2983줄 · 3024~3029) 에 따로 보관(2979줄 주석: voo-signal 07:37 실행이 먼저 상태를 바꿔 배너를 삼킬 수 있어서).

## 5. 새 Secrets 없이 목표("데일리 미국 종목 브리핑" 채널에 아침 한 통 · "Eps Momentum US" 는 시험용)를 이루는 방법

채널에 보낼 수 있는 봇 · 방 ID 는 지금 eps 의 `TELEGRAM_BOT_TOKEN` · `TELEGRAM_CHAT_ID` 뿐이고, GitHub Secrets 는 다른 repo 에서 읽을 수 없음 → **채널 발송은 eps 워크플로에서 해야 함**(voo-signal 이 직접 보내려면 voo-signal 에 채널 ID 를 넣는 Secrets 변경이 필요해 이번 조건 밖).

KOREA QUANT(voo-signal 봇) 을 계속 받을지는 지시에 없어 두 방법 모두 "그대로 둠 / 끔" 을 따로 정해야 함.

### 방법 A — eps 지수 브리핑을 채널 정본으로 되살리기(내용은 지금 eps 브리핑)

- 바꿀 파일
  - eps `index-briefing.yml`: `schedule` 주석 풀기(12/01 정지 되돌림).
  - eps `unified_vm_track.py` `_compose_index_and_send()`: 정기 실행 때 개인봇(`_tg_personal` → `_send_long`, 3407~3408) 발송을 빼고 채널만. 개인봇은 `--index-test` · 수동 `no_channel=1` 일 때만.
  - eps `daily-screening.yml` 은 꺼 둔 채로 두면 Eps Momentum US 에 시스템 로그가 안 감(되살리면 다시 감).
  - voo-signal: 66 합친 메시지를 쓸지 v8 로 되돌릴지 결정 필요(KOREA QUANT 를 계속 받는다면).
- 위험
  - 중복 발송: 06:07 · 06:47 두 cron 은 날짜 가드(`voo_state_unified.json` 의 date)로 막힘. 가드는 채널 발송 성공 뒤 커밋이 돼야 작동 — 커밋 실패 날엔 06:47 이 한 번 더 보냄(지금도 같은 위험).
  - 구독자에게 잘못 나갈 가능성: 내용이 voo-signal 과 따로 만들어짐(같은 신호 함수를 불러 쓰지만 문구 · 배너 · 할 일 줄은 eps 코드). KOREA QUANT 와 채널의 글이 다를 수 있음. AI 시황(Gemini) 이 그대로 나감. 개인봇을 빼면 "개인봇에 먼저 보고 확인" 하는 안전판이 사라짐.
  - 신호 날짜 어긋남: eps 는 지수 · HY 를 실행 때 새로 받아 계산 → voo-signal 실행과 몇 시간 차이로 HY 하루치가 다를 수 있음(같은 함수 · 다른 시각). 전환 배너 상태가 두 repo 에 따로 있어 배너 날짜가 하루 어긋날 수 있음.

### 방법 B — eps 워크플로가 voo-signal 의 합친 메시지를 그대로 채널로 나르기(내용 정본 = voo-signal)

- 바꿀 파일
  - eps `unified_vm_track.py`: 새 경로 하나(예: `--voo-relay`) — `_load_voo_signal()` 로 불러온 `vs.build_message()` + `vs.market_block()` 결과를 eps 봇으로 채널에 보냄. 이전 상태는 eps 자기 파일에 따로 보관(배너 삼킴 방지).
  - eps `index-briefing.yml`(또는 새 yml): `schedule` 되살리고 위 경로를 부름.
  - voo-signal `daily-signal.yml`: KOREA QUANT 를 끈다면 `schedule` 주석(상태 커밋도 멈춤 → voo-signal `last_state.json` 이 더 안 바뀜 · eps 는 그 파일을 안 읽으니 무관).
  - voo-signal `voo_signal.py`: 바꿀 것 없음(이미 v9 가 함수로 나뉘어 있음).
- 위험
  - 중복 발송: KOREA QUANT 를 안 끄면 같은 글이 두 방에 감(의도라면 문제 아님). eps 쪽 두 cron 날짜 가드는 A 와 같음.
  - 구독자에게 잘못 나갈 가능성: 채널 글 = voo-signal 글이라 문구가 하나로 맞음. 다만 "적립 시작 전 · 들고 있는 것 없음" · "할 일: 내 ISA · 아내 ISA …" 같은 **개인 계좌 문구가 구독자 채널에 그대로 나감** — 채널용으로 뺄지 정해야 함. AI 시황은 안 나감.
  - 신호 날짜 어긋남: 이전 상태를 eps 가 따로 들고 있어서, voo-signal 이 따로 돌면 두 곳의 "방어 전환" 배너가 다른 날 뜰 수 있음. voo-signal 정기 실행을 끄면 이 문제는 없어짐.

두 방법 모두 Eps Momentum US 를 시험 전용으로 만들려면: 정기 실행 경로의 개인봇 발송을 빼고(A · B 의 eps 코드), `daily-screening` 정기 실행은 꺼 둔 채로 둠.
