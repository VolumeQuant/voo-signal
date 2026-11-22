# 로컬 문서 기록 (저장소 밖 · 저장소에 없는 문서)
작성 2026-11-22 · 읽기 전용(코드 실행 없음, git 명령과 파일 읽기만) · 시크릿 값은 열지 않음

범위
1. `C:\dev\invest\archive\claude_code_old\` 옛 저장소 사본 12개 + 맨 위 파일 2개
2. `C:\dev\invest\archive\kr_local\` KR 로컬 작업 사본(.git 깨짐)
3. `C:\dev\docs\` · `C:\dev\CHANGELOG.md` (KR 저장소 `C:\dev\invest\archive\quant_py-main` HEAD `81b4247f`(2026-08-13) 와 비교)

"저장소에 있음" 판정 방법
- US: `git hash-object` 로 파일 blob 해시를 구해 `C:\dev\invest\archive\eps-momentum-us` 객체 DB 에 있는지(`cat-file -e`) + `log --find-object` 로 커밋 확인.
- KR: KR 저장소 전체 이력 `git log --all --raw --no-abbrev`(blob 해시 179,677개 · 경로 99,731개)와 파일 blob 해시를 대조. 같으면 "저장소에 있음", 경로만 같고 내용 다르면 "내용 다름", 둘 다 없으면 "저장소에 없음".
- `C:\dev\docs`: 위 대조 + HEAD `ls-tree`. HEAD 에 없는 파일은 줄 단위로 HEAD `CLAUDE.md` 와 대조.

---

## 1. 출처 목록

### 1-1. claude_code_old (옛 저장소 사본)
사본 안의 `.git` 폴더는 12개 모두 깨져 있음(`fatal: not a git repository`). quant_py-main · quant_py-main_henry 는 .git 없음.

| 경로 | 종류 | 저장소에 있음/없음 | 읽음/안 읽음(이유) |
|---|---|---|---|
| `claude_code_old\temp_files.txt` | 파일 목록 899줄(옛 quant_py-main 파일 경로: data_cache 847 · backtest_results 18 · daily_reports 10 …) | 없음 | 읽음(앞 120줄 + 폴더별 개수) |
| `claude_code_old\unified_watchdog.log` | 로그 3줄(2026-07-21~22) | 없음 | 읽음 |
| `ackman-quality-screen\README.md` | 설명서 | 없음(사본 .git 깨짐, 정식 저장소 없음) | 읽음 |
| `ackman-quality-screen\config.json` | 설정 | 없음 | **안 읽음(시크릿 의심)** |
| `ackman-quality-screen\requirements.txt` · `.py` 3 · `.db` | 의존성 · 코드 · DB | 없음 | 안 읽음(문서 아님) |
| `eps-momentum-kr\README.md` | 설명서(파일 시각 2026-03-20) | 없음 | 읽음 |
| `eps-momentum-us\CLAUDE.md` | 규칙 문서 | **저장소에 있음** — blob `da785cd1` = 커밋 `c2d1a80`(2026-08-04) | 안 읽음(저장소에 있음) |
| `eps-momentum-us\CHANGELOG.md` | 변경 기록 | **저장소에 있음** — `7d69d07`(2026-07-10) | 안 읽음 |
| `eps-momentum-us\README.md` | 설명서 | **저장소에 있음** — `7d69d07`(2026-07-10) | 안 읽음 |
| `eps-momentum-us\requirements.txt` | 의존성 | 저장소에 있음 — `e20b8c7`(2026-06-11) | 안 읽음 |
| `eps-momentum-us\` 나머지 코드 · db · json · csv 71개 | 코드·데이터 | 저장소에 있음(blob 일치) | 안 읽음 |
| `eps-momentum-us\config.json` · `secrets.local.bat` | 설정 · 비밀 | **없음** | **안 읽음(시크릿 의심)** |
| `eps-momentum-us\eps_test*.db` 7개 · `grid_unified_results.pkl` · `gridsearch_case1_full_results.pkl` | 실험 DB · 결과 pkl | 없음 | 안 읽음(대용량 데이터, 개수만) |
| `ETF_Volume_Lab\README.md` | 모노레포 설명 | 없음 | 읽음 |
| `etf-volume-portfolio\README.md` | 대시보드 설명(ETF Pulse) | 없음 | 머리글만 읽음(투자 규칙 없음) |
| `etf-volume-portfolio\SETUP_GUIDE.md` · `requirements.txt` | 설치 안내 | 없음 | 안 읽음(설치 안내) |
| `kairos-ai-prototype\` md 9개 + txt 1 | 회사 발표 시연물 문서 | 없음 | README 첫 25줄만 — "AI SUMMIT 2025 발표를 위한 HTS 스타일 종목 시황 분석 시연용 프로토타입". 투자 규칙 무관 |
| `quant_py-main\KR_YF_EPS_INTEGRATION_2026_05_14.md` | KR EPS 통합 문서 | **저장소에 있음** — `4cde50bd`(2026-05-14) | 안 읽음 |
| `quant_py-main\backtest_strategy.py` · `eda_ranking_analysis.py` | 코드 | 저장소에 있음 | 안 읽음 |
| `quant_py-main\config.py` | 설정 | **없음** | **안 읽음(시크릿 의심)** |
| `quant_py-main_henry\` | 빈 폴더(안에 빈 quant_py-main 폴더 하나) | — | 읽을 것 없음 |
| `sector_rotation_research\RESEARCH_RESULTS_SUMMARY.md` · `FINAL_IMPLEMENTATION_SUMMARY.md` · `FIXES_SUMMARY.md` | 연구 결과 · 수정 요약 | 없음 | 읽음(전체) |
| `sector_rotation_research\` 나머지 md 7개(APPLIED_FIXES · CODE_REVIEW_REPORT(검토 일자 2025-12-08) · DATA_LOADER · EXECUTION_GUIDE · PROJECT_EXPLANATION · README · SIMPLE_…) | 설명 · 검토 | 없음 | 키워드(결론·CAGR·look-ahead·기각·날짜)로만 훑음 |
| `Sector-Rotation-Radar\README.md` | 계획서(작성일 2026-01-30, "초기 계획 단계") | 없음 | 읽음 |
| `trading-strategy-ideas\README.md` · `STRATEGY_IDEAS.md` · `IMPLEMENTATION_PLAN.md` | 전략 아이디어 7개 · 계획(작성일 2026-01-30) | 없음 | 제목만(아이디어·계획, 결과 숫자 없음) |
| `trading-strategy-ideas\CAREER_STRATEGY_2026.md` · `AI_PLATFORM_VISION.md` | 회사 신년사 대응 · 경력 계획 | 없음 | 제목만(개인 경력 문서, 투자 규칙 무관 — 내용 옮기지 않음) |
| `volume-breakout-backtest\PROJECT_FINAL_SUMMARY.md` · `RESULTS_SUMMARY.md` · `README.md` | 최종 보고 · 결과 요약 | 없음 | 읽음(전체) |
| `volume-breakout-backtest\SESSION_HANDOFF.md` (46KB) | 인계 문서 | 없음 | 부분 읽음(180~330행 · 1360~1480행) + 키워드 |
| `volume-breakout-backtest\PROGRESS_2026_01_28.md` · `PROJECT_OVERVIEW.md` | 진행 · 개요 | 없음 | 키워드(기각·교훈·날짜)로만 |

### 1-2. kr_local (KR 로컬 작업 사본)
전체 파일 3,816개(.json 2,700 · .py 808 · .csv 162 · .md 45 · .txt 33 · .pkl 19 · .parquet 9 · .db 4 · .log 2 …).

| 경로 | 종류 | 저장소에 있음/없음 | 읽음/안 읽음(이유) |
|---|---|---|---|
| 문서 *.md · *.txt · *.log 80개 중 65개 (README.md · SYSTEM_MAP.md · research/*.md 13 · kr_eps_momentum/*.md·txt 11 · backtest/*.md·txt·log 20 · etf_research 3 · yf_eps_workspace 3 · daily_reports 2 · bad_*·incomplete_* txt 11) | 문서 · 메모 | **저장소에 있음**(blob 일치) | 안 읽음(저장소에 있음) |
| `kr_local\fetch_adjusted.log` | 로그(2026-06-17) | 없음 | 읽음 |
| `kr_local\sector_rotation_research\` md 10 · txt 1 · py 1 | 옛 연구 사본 | 없음 | 안 읽음 — claude_code_old 사본과 빈 줄만 다름(같은 내용, 1-1 에서 읽음) |
| `kr_local\etf-volume-portfolio\` md 2 · txt 1 · ps1 3 · .gitignore | 옛 사본 | 없음 | 안 읽음 — README 는 "Last Updated" 날짜 한 줄만 다름, 나머지 동일 |
| 코드·설정 842개(py · ps1 · bat · yml · .bak 등) 중 809개 | 코드 | 저장소에 있음 | 안 읽음 |
| 루트 `check_*.py` 10 · `verify_*.py` 12 · `fix_*.py` 4 · `diagnose_missing_803.py` (2026-05-12~14) | 데이터 점검 스크립트 27개 | **없음** | 첫 docstring 만 읽음 |
| `kr_local\backtest\_sl_cooldown_eda_20260710.py` | 실험 스크립트 | **없음** | 첫 docstring 만 읽음 |
| `kr_local\config.py.bak_20260504` | 설정 백업 | **저장소에 있음**(커밋 `89e580f42` 에서 추가, HEAD `81b4247f` 에도 남아 있음) | **안 읽음(시크릿 의심)** |
| `kr_local\temp_body.json` · `temp_wf.b64` · `temp_wf_new.b64` · `temp_wf_decoded.yml` | 임시 파일 | 저장소에 있음 | 안 읽음(내용 미확인) |
| 루트 결과 json 6 · csv 5 · db 1 (deep_check_summary · offline_diag_summary · split_169_analysis · bt_autopilot_* 등) | 결과 데이터 | 저장소에 있음 | 최상위 키 이름만 봄(split_169: total 169 · deep_check: sign_anomalies 132건 · fn_mismatch_tickers 171 등) |
| `kr_local\state\` | json 2,114 + bak 4 + csv 2 (약 300MB) | (대조 안 함) | 안 열음(개수만) |
| `kr_local\backtest\` 데이터 | json 541 · csv 72 · pkl 16 (약 1.6GB 폴더) | (대조 안 함) | 안 열음(개수만) |
| `kr_local\backtest_results\` | csv 73 · json 28 | (대조 안 함) | 안 열음(개수만) |
| `kr_local\docs_cache\` pkl 1 · `data_cache\` · `v80_7_workspace\` 빈 폴더 | 데이터 | — | 안 열음 |

### 1-3. C:\dev\docs · C:\dev\CHANGELOG.md
| 경로 | 종류 | KR HEAD `81b4247f` 와 비교 | 읽음/안 읽음 |
|---|---|---|---|
| `C:\dev\CHANGELOG.md` | KR 변경 기록 | **HEAD 와 같음** | 안 읽음 |
| `C:\dev\docs\SYSTEM_OVERVIEW.md` · `VERSION_HISTORY.md` | 개요 · 버전 서사 | **HEAD 와 같음** | 안 읽음 |
| `C:\dev\docs\kr\*.md` 12개 (2026-11-05) | KR 주제별 문서 | HEAD 에 없는 파일. 단 **머리말 2줄을 빼면 모든 줄이 HEAD `CLAUDE.md` 에 그대로 있음** = 2026-11-05 에 CLAUDE.md 내용을 옮겨 나눈 것. `KR_STRATEGY.md` 만 새 줄 50개(주제 안내표 · "자세한 내용은 … 참고" 안내 줄) | 키워드(기각·동결·사용자·롤백·손실) grep 으로 읽음 |
| `C:\dev\docs\archive\kr_*.md` 4개 (rejected_research · validation_freeze_2026 · incidents_2026 · superseded) | KR 아카이브 | 위와 같음(내용은 HEAD CLAUDE.md 와 같은 글, 머리말만 새것) | 읽음(전체) |
| HEAD 의 `docs/archive/` 38개(HANDOVER_20260513 · DATA_AUDIT_20260513 · ROLLBACK_PLAN_20260512 · CHANGELOG_20260528_snapshot …) | — | **로컬 `C:\dev\docs\archive` 에 없음** | 비교 불가(로컬에 없음 — `KR_STRATEGY.md` 에도 "이 PC에는 없음" 이라고 적혀 있음) |

**결론(1-3)**: `C:\dev\docs` 와 `CHANGELOG.md` 에 KR 저장소 HEAD 보다 **새로 생긴 내용은 없음**. 다른 점은 2026-11-05 의 문서 재배치(파일 나누기)뿐. 아래 표의 KR 항목(2026-05~07)은 HEAD `CLAUDE.md` 에도 같은 글이 있으므로 월별 기록과 겹칠 수 있음 — 출처 칸에 함께 적음.

---

## 2. 규칙 변경 (날짜순)
| # | 날짜 | 무엇을 바꿨나 | 왜(계기) | 결과(숫자·출처) | 나중에 어떻게 됐나 | 출처 |
|---|---|---|---|---|---|---|
| R1 | 날짜 기록 없음(파일 시각 2026-02-19) | Ackman 품질 스크리너: S&P500, 매주 월요일 → 품질 Top20 → 포트폴리오 8종목 → 텔레그램. 6팩터 z점수(FCF Yield 25 · ROE 20 · 재무 20 · 영업이익률 15 · 매출성장 10 · EV/EBITDA 10), 하드필터 FCF>0 · ROE>0 · D/E<3 · 시총>$5B · 영업이익률>5%, Gemini 정성 분석 | 기록 없음 | 성과 기록 없음 | 기록 없음(왜 접었는지 문서 없음) | `claude_code_old\ackman-quality-screen\README.md` |
| R2 | 날짜 기록 없음(파일 시각 2026-03-20) | 단독 KR EPS 모멘텀(US 로직 이식): 진입 w_gap 상위 3종목 · min_seg ≥ 0%, 이탈 Top15 밖 · min_seg < −2% · −10% 손절. 유니버스 KOSPI200+KOSDAQ150, 애널 ≥5명, 하드필터 9개 | 미국 로직을 한국에 이식 | 성과 기록 없음. "w_gap 미구현 · 3일 검증 미구현 · 이탈 감지 미구현"(알려진 한계) | 기록 없음(이 사본 안에는 없음; 나중 KR EPS 작업은 KR 저장소 `4cde50bd`(2026-05-14) 등) | `claude_code_old\eps-momentum-kr\README.md` |
| R3 | 2026-05-28 | v80.21 트레일링 스탑 TS−8% 제거 | 비용반영 7년 BT 에서 제거 시 회전 −39% 인데 Calmar 우위 | 회전 360→220, Calmar 3.19→3.32(중간 비용), MDD −26.1→−26.7% | 유지(이후 SL 쪽만 바뀜) | `C:\dev\docs\archive\kr_superseded.md` (= HEAD CLAUDE.md) |
| R4 | 2026-05-28 | v80.22 손절 SL−10% 제거 → 매도 룰 "3일 가중순위 4위 밖" 하나 | SL 유지가 모든 지표에서 살짝 손해 + 연 4회 손절 부담 | Cal 3.26 vs 3.33, WF min 1.37 vs 1.47 | **2026-07-08 v80.35 에서 SL −15% 재도입**(R16) | `kr_superseded.md` |
| R5 | 2026-06-05 | v80.23 과열 캡(성장-밸류 괴리 pen_cs, W=0.2) | 사용자 지적 "가격이 폭등/폭락해도 순위가 안 바뀐다." (V 팩터가 동결 PER 이라 IC 0.01) | Cal 3.14→3.83, MDD 28.9→27.1%, WFmin 0.69→1.39 | 유지(문서 시점) | `C:\dev\docs\kr\filters.md` |
| R6 | 2026-06-08 | v80.24 이탈 순위 X4→X6 | 사용자 "진입/이탈/슬롯 현재가 최적이냐" → 과열캡 뒤 재최적화 | Cal 3.84→4.43, MDD 27.1→25.9%, 회전 667→385 | **2026-07-04 v80.33 에서 X6→X5**(R14) | `kr_superseded.md` |
| R7 | 2026-06-09 | v80.25 일회성 이익 페널티(accruals + 분기쏠림, 성장점수 ×0.24) | 에스에이엠티 · 삼지전자 일회성 이익으로 시스템 1위 → "사용자 실제 매수 후 손실" | 0.30~0.22 평탄(Cal~4.48), 0.20부터 절벽 · 하드컷/진입차단 기각 | 유지 | `filters.md` |
| R8 | 2026-06-12 → 06-16 → 06-18 | 권리락 자동보정(무상증자/분할 back-adjust) 도입 → 06-16 기본 OFF → 06-18 KRX 수정주가 + 최근 CA 페널티로 교체 | 06-16: 7.4년 BT 에서 Calmar 4.31→1.74 반토막 판명. 06-18: "corp-OFF 4.31" 자체가 측정오류(원주가 왜곡 착시) | 정직한 수정주가 2.76 → CA 페널티 넣어 **3.98 배포**. down-only(병합 제외) 4.050 채택 | 06-24 자작 보정 OFF 배포(R10)로 정리 | `kr_superseded.md` · `C:\dev\docs\kr\ca_penalty.md` |
| R9 | 2026-06-18 | `ca_events` 를 매일 전체 재계산 → **append-only** | 6/18 raw 오염 사고(사고 I4) | ca_events 742 복구 | 유지(재발방지) | `C:\dev\docs\archive\kr_incidents_2026.md` |
| R10 | 2026-06-24 | 자작 corpaction 보정 **OFF 배포**(`CORPACTION_ADJ_DISABLE='1'`) | 사용자 "무상증자 가격보정이 유리했나, 안 하는 게 나아서 안 했나" → 자작 보정 630건/275종목이 진짜 CA 0건 | ON 4.515 vs OFF 4.306 이나 노이즈로 판정, 매수권 0% 다름 | 유지 | `kr_incidents_2026.md` |
| R11 | 2026-06-24 / 06-25 | v80.29 일회성 분기(lumpiness) 페널티(min/max<0.25 → 성장점수 ×0.3) · 06-25 계절성 페널티 제거(lumpiness 와 완전 중복) | 사용자 이전버전 손실(성과 절 참고) | lumpiness 코호트 fwd60 −0.15%·승률 28% vs 나머지 +10.5%·50% | 유지 | `filters.md` |
| R12 | 2026-06-22 | 메타 배분: 현금 20% / 시스템 80%(70/30→80/20), 시스템 안 KR 60 / US 40 → US 검증되면 50:50 | 문서: "사용자 결정 — 5년 50억 목표 공격운용" | 총자산 48% KR + 32% US + 20% 현금 | 기록 없음(문서 시점 유지) | `C:\dev\docs\kr\meta_allocation.md` |
| R13 | 2026-06-25 | 선행성장 확신가중 융합 — **표시 제안만** 배포(자동매매 X) | 사용자 알파 "기대성장 = 컨센 선행EPS / TTM 후행EPS" | 매매신호·시스템 수익률 불변 | "실배포 판단은 forward 누적 60일+로" | `C:\dev\docs\kr\conviction_fusion.md` |
| R14 | 2026-07-04 | v80.33 이탈 X6→X5 | 사용자 "순위가 가격에 더 민감하게" | E3X5S3 4.55→4.85 — 단 브레드스 50% 축소를 지킬 때만(안 지키면 4.19<4.29) | 유지 | `C:\dev\docs\kr\trading_rules.md` |
| R15 | 2026-07-04 | v80.34 재진입 쿨다운 10거래일(승격 금지 · 슬롯 비움) | 기록: 사용자 "지금 바로 발효" 승인 | 승격 시 Cal 4.23→3.93, 승격금지 4.77 | 유지 | `trading_rules.md` |
| R16 | 2026-07-08 | v80.35 SL −15% 재도입(테일 보험), SL 이탈도 쿨다운 기록 | 제주 보유분 −24.9%(순위 2위 유지한 채 폭락) → 사용자 "−30% 트리거 기다리면 늦다, 미리 재검증해라" | 숫자는 이 문서 범위에서 생략(긴 줄 안 읽음) | 유지. 07-10 사용자가 SL 쿨다운 길이를 다시 물음(실험 E23) | `trading_rules.md` |
| R17 | 2026-07-31 ~ 08-31 | **검증 동결**: 재최적화 · 파라미터 재검증 · 새 필터 실험 · look-ahead 재감사 금지. 예외는 실제로 깨진 버그 · 8/14 반기실적 이상 | 사용자 말(사용자 절 U1) | — | 문서 제목 "기간 종료"(8/31) | `C:\dev\docs\archive\kr_validation_freeze_2026.md` |
| R18 | 2026-11-05 | `C:\dev\CLAUDE.md` 의 KR 내용을 `docs/kr/*.md` · `docs/archive/kr_*.md` 로 옮김("고치지 않음", "삭제 없음") | 문서 정리 | 규칙 변화 없음 | — | `C:\dev\docs\kr\KR_STRATEGY.md` 머리말 |

## 3. 실험
| # | 무엇을 재봤나 | 숫자(출처) | 채택/기각/보류 | 근거 문서 |
|---|---|---|---|---|
| E1 | (2025, 2011~2025 미국 섹터 ETF 11개) Hidden Volume(거래량 급증 + 가격 거의 안 움직임) | CAGR Train −0.8~−2.0% · Val −0.5~−2.7%, 승률 5~8% / 1~4% | **기각** — "섹터 ETF 레벨의 숨겨진 거래량 Alone → 예측력 거의 없고 오히려 마이너스" | `claude_code_old\sector_rotation_research\RESEARCH_RESULTS_SUMMARY.md` |
| E2 | Rotation Spread(Top1/Bottom1) | Long only Train 13% · Val 6.6% · Sharpe 0.42~0.79 / Long-Short 2~3% · 0~1% | **기각** — "Noise가 Signal보다 크다" | 같은 파일 |
| E3 | 섹터 연구 코드 수정: 거래량 변화를 단일 시점 → 롤링 평균, 신호 T일·거래 T+1일, 거래비용(0.1% + 5bps) | 숫자 없음 | 수정 적용("과학적으로 타당한 백테스트") | `FIXES_SUMMARY.md` · `FINAL_IMPLEMENTATION_SUMMARY.md` |
| E4 | (2026-01-22~29) KR 거래량 폭발 Phase 1: VR≥3.0 | 연 3,154건, 20일 2.38%, 승률 44.8%, MDD −98.33% | "거래량만으로는 부족" | `volume-breakout-backtest\PROJECT_FINAL_SUMMARY.md` |
| E5 | Phase 2: VR × 가격 96조합 | 최적 VR≥6.5·Price≥10%: IS 3.24%, 승률 48.4%, MDD −93.54% | 개선됐지만 실전 불가 | 같은 파일 |
| E6 | Phase 3-1 수급 필터(연기금 매도 · SS-Sniper) | +0.15%p / +0.92%p, 신호 주 15→0.3개 | **기각**("수급 필터의 알파 기여도 미미") | 같은 파일 |
| E7 | Phase 3-2 VR+2×Price≥30 | IS 3.30% · OOS 6.39% · 승률 48.3% · MDD −99.51% | 근본 한계 못 넘음 | 같은 파일 |
| E8 | Phase 3-5 손절 · 트레일링 | 손절 −3%: 승률 19.4% · MDD −82.80% / Trailing −5%: 1.25% · 평균보유 1.3일 | **기각**("손절이 오히려 독", "Baseline(아무것도 안 함)이 최고") | 같은 파일 |
| E9 | 최종 판정(300+ 조합) | 최고 승률 48.4%, MDD −98% | **프로젝트 판정 "실전 가치 ★☆☆☆☆"** | 같은 파일 |
| E10 | (다른 판본) 개인(−)+연기금(−) 조합 2022~24 IS → 2025 OOS | 1일 1.91%→**−0.61%**, 10일 3.85%→5.96%; 연도별 1일 3.83→2.20→0.89→−0.61% | 1일 보유 "Alpha Decay 심각" → 10일 권장 | `volume-breakout-backtest\RESULTS_SUMMARY.md` |
| E11 | 5일 매집 + 당일 돌파 가설 | 10일 1.84% / 0.62% vs 기존 3.85% | **기각** | 같은 파일 |
| E12 | (2026-01-29) 20일 보유엔 20일 누적 수급이 필요하다는 가설 | 20D 평균 8.32% vs 다른 기간 8.46% | **기각**("단기 수급(1D, 3D)이 오히려 더 예측력이 좋음"). Track A 1위(18.43%)는 신호 11건 → 과적합 경고 | `volume-breakout-backtest\SESSION_HANDOFF.md` 1382~1435행 |
| E13 | P1-08 시장 필터(지수>20일선) · Inst_Ratio 조합 · Trailing −3.5% | 신호 0건 / 0건 / 복잡도만 증가 | 실패("필터 조합 시 통과율 사전 검증 필요") | `SESSION_HANDOFF.md` 185~200행 |
| E14 | (2026-06-14) 분할매수 | 한번에 Cal 3.935 vs 분할 3.885 | 기각("분할매수는 알파 아님") | `C:\dev\docs\kr\KR_STRATEGY.md` 안내 줄 · `trading_rules.md` |
| E15 | (2026-06-13) EPS × 볼륨 융합 | 두 시스템 교집합 1종목 | signal-fusion **부적합** → 포트폴리오 분리 sleeve | `kr_rejected_research.md` |
| E16 | (2026-06-17) 수정주가 재수집 | 999종목 · 2,216일 · 실패 0 · 22.5분 | (R8 의 데이터) | `kr_local\fetch_adjusted.log` |
| E17 | (2026-06-18) CA 페널티 방향 분해 | W0 2.797 / both 3.978 / **down-only 4.050** / up-only 2.608 | down-only 채택 | `ca_penalty.md` |
| E18 | (2026-06-23) MA 필터 126→60일 완화 | (긴 줄, 숫자 안 읽음) | 기각, MA120 유지 | `KR_STRATEGY.md` 안내 줄 |
| E19 | (2026-06-25) 창의적 함정 시그니처 전수(진입 346건, 피처 20+) + 개선 BT 3종 | 모멘텀게이트 4.24→3.30, 슬롯비중 40/40/20 → 3.96, SL/TS 전부 미달 | **전부 기각** — "lumpiness 외 추가 사전필터 불가 확정", "사전필터 추가탐색 중단 권고" | `kr_rejected_research.md` |
| E20 | (2026-06-25) 일회성 필터 변형 · G 서브팩터 cap | +영익 lumpiness 2.643, 면제선 풀기 3.866, rev_z cap 2.0~2.5 전부 baseline 미달 | 기각(계절성 제거만 채택) | `filters.md` |
| E21 | (2026-06-25) 확신가중 적용법 | 점수 보너스 best +0.14 후 급락 / 커버 안 되는 중소형 제외 Calmar 4.24→2.03 · MDD −38% / 점수반영(0.15) | **기각**(비중으로만 유효) | `conviction_fusion.md` |
| E22 | (2026-06-26) 고모멘텀 V 면제(EXTREME_MODE=E) | 코호트 fwd60 +2.5% < 정상 +4.2%, 3슬롯 BT Calmar 4.10→3.40, MDD −26.4→−30.0% | **기각** — "-1.5σ 완화는 어떤 형태든(A/C/D/E) 성과 하락 재확인" | `kr_rejected_research.md` |
| E23 | (2026-07-10) SL 이탈 쿨다운 차등(면제/3/5/10) · K 재스윕 0~20 · 제주 가설 | **결과 기록 없음**(이 폴더엔 스크립트 docstring 만) | 기록 없음 | `kr_local\backtest\_sl_cooldown_eda_20260710.py` (저장소에 없음) |
| E24 | (2026-07-31) 국면 복귀 확인일 1/3/5일 | 1일 1.903 < 5일 1.956 < 3일 1.985, 약세 22-23 복귀1일 0.51 | 변경 없음(+0.029 는 노이즈) | `C:\dev\docs\kr\regime_breadth.md` |

## 4. 사고 · 버그
| # | 날짜(기간) | 무엇이 깨졌나 | 얼마나 오래 몰랐나 | 원인 | 고친 방법 | 출처 |
|---|---|---|---|---|---|---|
| I1 | 2026-05-12 ~ 05-14 | KR 데이터 무결성: OHLCV refill 뒤 가격 점프(21종목 액면분할 미반영 · 204620 등), ranking 803일 누락, fs_dart vs fs_fnguide 불일치, kospi 캐시 컬럼 둘로 갈라짐 | 기록 없음 | `fix_kospi_columns.py`: "data_refresher.py가 새 데이터 'kospi' 컬럼명으로 저장 → 옛 '종가' 컬럼과 concat → 분리". 803일 누락은 가설 4개(저장 실패 · boost+defense 동시 실행 충돌 · 디스크 I/O · 삭제)만 적힘 | 옛 OHLCV 로 복원(`fix_ohlcv_21_tickers` · `fix_ohlcv_full_restore`), Phase A1~C2 검증 12개 | `kr_local` 루트 check_/verify_/fix_/diagnose_ 27개 docstring(저장소에 없음). 같은 날 KR 커밋 메시지: `666fecb10` "fs_dart 캐시 무결성 사건", `a71128496` "OHLCV 복원", `f94e7f4ca` "5/13 새벽 사고 인계 보고서", `c54f85b5a` "OHLCV 결손 통째 재수집" |
| I2 | 2026-06-12 ~ 06-16 | 권리락 자동보정이 7.4년 Calmar 를 4.31→1.74 로 깎음 | 약 4일 | "6/12 도입 검증은 '최근6주 매수결정 0건변경=무해'만 봤고 7.4년 Calmar 미측정이 사고" | 기본 OFF | `kr_superseded.md` |
| I3 | 2026-06-16 ~ 06-18 | 위 판정("corp-OFF 4.31") 자체가 측정오류 | 2일 | 원주가 왜곡으로 권리락 직후 종목을 우연히 회피한 착시 | 수정주가 + CA 페널티(3.98) | `kr_superseded.md` · `ca_penalty.md` |
| I4 | 2026-06-18 | 첫 라이브에서 `ca_events.json` 742→246종목, 디바이스 페널티 소실 → 잘못된 #3 | 배포 후 첫 라이브 당일 발견 | data_refresher sync 루프가 adjusted 파일을 raw 이름으로 덮어써 raw 오염 + 매일 전체 재계산 | git 복구, append-only, 루프 방어, state 재생성 + 재전송. "매수신호(제주/SK/타이거)는 무관·정상" | `kr_incidents_2026.md` |
| I5 | 2026-06-18 | Gemini 503(Google 장애)로 AI 분석 누락 | 당일 | 외부 장애("우리 버그 아님") | 폴백 후 graceful skip, 재전송 때 포함 | `kr_incidents_2026.md` |
| I6 | 기록 없음 ~ 2026-06-24 | 자작 corpaction 보정이 코드 기본 ON 이었음(스크립트 주석은 "OFF"), 수정주가 배선은 죽은 코드 | 기록 없음 | 인식과 실제 불일치. 단 raw == adj(3,406종목 중 1개만 차이)라 가격은 무해 | OFF 배포(R10) | `kr_incidents_2026.md` |
| I7 | v80.18 ~ 2026-05-28 | defense 메시지의 옛 문구(MA200 10일) 남아 있음 | 기록 없음 | "v80.18 누락 버그" | v80.21 때 정정 | `kr_superseded.md` |
| I8 | ~ 2026-07-06 | 표시점수: 필터 제외일 sentinel(−999)이 가중평균에 섞여 0.0점 | 기록 없음 | 결측 처리 결함 | 결측일 재정규화(표시 전용) | `C:\dev\docs\kr\display.md` |
| I9 | 2026-02 ~ 2026-07 (요약) | 사용자 말로 "맨날 알고보니 시스템에 오류가 있었다 … look ahead가 있었다" | — | 문서 판단: "대부분 성적표 측정 문제이지 매매 신호 오류가 아니었다", "시스템 문제가 아니라 운영 방식 문제" | 검증 동결(R17) | `kr_validation_freeze_2026.md` |
| I10 | 2026-07-21 | 워치독 로그 2·3번째 줄 한글 깨짐(첫 줄은 정상) | — | 인코딩 | 기록 없음 | `claude_code_old\unified_watchdog.log` |

## 5. 사용자 지적 · 결정 (문서에 '사용자'로 적힌 말만, 따옴표 그대로)
| # | 날짜 | 인용 | 출처 |
|---|---|---|---|
| U1 | 2026-07-31 | "2월부터 7월말까지 맨날 알고보니 시스템에 오류가 있었다, 기준이 잘못 측정되었다, look ahead가 있었다. 계속 6개월동안 이 짓만 반복하네 지친다." | `kr_validation_freeze_2026.md` |
| U2 | 2026-07-31 | "하루만에 벗어나는 게 낫지 않나" | `regime_breadth.md` |
| U3 | 2026-07-10 | "제주 SL 후 +17% 반등, SL 이탈도 10일 막는 게 맞나? K=10 너무 긴가?" | `kr_local\backtest\_sl_cooldown_eda_20260710.py` (저장소에 없음) |
| U4 | 2026-07-08 무렵 | "−30% 트리거 기다리면 늦다, 미리 재검증해라" | `trading_rules.md` |
| U5 | 2026-07-06 | "케이씨텍 0.0점/삼지 8점 그러면 안되지" | `display.md` |
| U6 | 2026-07-05 무렵 | "top20 신규/급등 종목 매번 수동 검색 힘들다 + 가짜 순위(디바이스·선익·삼지 유형) 재발 걱정" | `C:\dev\docs\kr\ops_monitoring.md` |
| U7 | 2026-07-04 | "지금 바로 발효" (재진입 쿨다운 승인) | `trading_rules.md` 제목 |
| U8 | 2026-07-04 무렵 | "순위가 가격에 더 민감하게" / "이탈 빡빡하게 = 가격민감도 아니라 순위민감도" | `trading_rules.md` |
| U9 | 2026-06-26 | "V<-1.5라도 고모멘텀(M≥1.0)이면 면제하자" (제안 → 기각) | `kr_rejected_research.md` |
| U10 | 2026-06-25 | "놓친 종목·어이없이 손실난 종목 EDA → 함정 데이터 찾아 개선점" | `kr_rejected_research.md` |
| U11 | 2026-06-25 | "또 다른 일회성에 또 당하나, 빈틈 없나" | `filters.md` |
| U12 | 2026-06-25 무렵 | "G 0.55 압도적, 서브팩터 뻥튀기 위험" | `filters.md` |
| U13 | 2026-06-25 | "삼성 fwd PER≪PER인데 4위? sleeve를 점수에 반영해 순위 올리면?" | `conviction_fusion.md` |
| U14 | 2026-06-25 | "전종목 뒤져서 fwd PER 얻어지는 종목 체크, 월1회 재스캔" | `conviction_fusion.md` |
| U15 | 2026-06-24 | "무상증자 가격보정이 유리했나, 안 하는 게 나아서 안 했나" → 결정 "잘못된 건 안 하는 게 맞다" | `kr_incidents_2026.md` |
| U16 | 2026-06-22 | 문서 표기: "사용자 결정 — 5년 50억 목표 공격운용" (직접 인용인지 요약인지 불명) | `meta_allocation.md` |
| U17 | 2026-06-14 | "5일째 알면 대비 못함" (국면 전환 조기경보 표시 계기) | `KR_STRATEGY.md` |
| U18 | 2026-06-09 무렵 | "일회성 스캠을 일괄로 걸러라." | `filters.md` |
| U19 | 2026-06-08 | "진입/이탈/슬롯 현재가 최적이냐" | `kr_superseded.md` |
| U20 | 2026-06-05 무렵 | "가격이 폭등/폭락해도 순위가 안 바뀐다." | `filters.md` |
| U21 | 날짜 없음 | "점수는 솔직하게" | `display.md` |
| U22 | 날짜 없음 | "고객 추격매수 위험" (v80.20 신팩터 계기) | `C:\dev\docs\kr\factors.md` |
| U23 | 2026-06-24 무렵 | lumpiness 임계: 문서 "사용자가 한계 긋지 말라 밀어붙여 0.25 발견" (인용 아님, 서술) | `filters.md` |

## 6. 재탐색 금지 · 기각 목록 (빠짐없이)
- KR 사전필터 추가 탐색 중단 권고 — 가격/거래량/모멘텀 기반 사전필터 "전부 막다른 길"(2026-06-25, E19) · `kr_rejected_research.md`
- KR −1.5σ 밸류 바닥 완화 A/C/D/E 전부 기각(2026-06-26, E22)
- KR 확신가중: 점수 보너스 · G 블렌드 · 커버 안 되는 중소형 제외 · 점수반영 기각(E21) — "제외 금지"
- KR 일회성: +영익 lumpiness · 면제선 풀기 · G 서브팩터 cap 기각(E20) — "현재 3중방어 … 최적"
- KR 가격민감도(당일 cr 이탈) 무익 · X4 는 약세 붕괴로 기각(trading_rules)
- KR 분할매수 · MA60 완화 · 복귀 1일 · TTM PER 전환 기각(E14 · E18 · E24 · ttm_value)
- KR 권리락 "가짜 트리거만 거르는 정밀화" 기각(`kr_superseded.md`)
- KR 일회성 하드컷 · 진입차단 기각(×0.24 채택, R7)
- KR EPS×볼륨 signal-fusion 부적합(E15)
- 옛 연구: 거래량 폭발(+가격) 단독 · 수급 필터 · 손절/트레일링 · 5일 매집 · 20일 누적수급 기각(E4~E13)
- 옛 연구: 섹터 ETF Hidden Volume · Rotation Spread 기각(E1 · E2)
- 검증 동결 기간(2026-07-31~08-31)에 "안 하는 것": "재최적화 · 파라미터 재검증 · 새 필터 실험 · look-ahead 재감사"(R17)

## 7. 왜 접었나 (문서에 적힌 것만)
- volume-breakout-backtest(2026-01-22~29): "거래량과 가격만으로는 **불가능**", 승률 47% · MDD −98% · "실전 가치 ★☆☆☆☆", "다음 단계는 Claude Chat과 상담하여 결정하세요." · `PROJECT_FINAL_SUMMARY.md`
- sector_rotation_research: "섹터 ETF 거래량만으로는 한계" → 종목 드릴다운 권고 · `RESEARCH_RESULTS_SUMMARY.md`
- Sector-Rotation-Radar: 2026-01-30 "초기 계획 단계"로 끝, 접은 이유 기록 없음
- trading-strategy-ideas: 계획만, 실행 결과 기록 없음
- ackman-quality-screen · eps-momentum-kr(단독판): 접은 이유 기록 없음
- kairos-ai-prototype · etf-volume-portfolio · ETF_Volume_Lab: 회사 발표 · 포트폴리오용("직무 전환 증명 + 실전 투자 도구"), 투자 규칙 무관

## 8. 이 자료에서 규칙을 바꾸게 된 계기 (문서에 적힌 것만)
- 실계좌 손실 종목(디바이스 · 선익시스템 · 삼지전자 · 에스에이엠티) → 일회성 페널티 · lumpiness(R7 · R11) · 신규진입 검문소(U6)
- 제주 보유분 −24.9% → SL −15% 재도입(R16)
- 6/18 첫 라이브 산출물 붕괴 → append-only · "배포 후 첫 라이브 산출물 … 반드시 검수"(R9)
- 짧은 기간 검증만 보고 배포한 권리락 보정 → "look-ahead 단기검증 배포 금지 교훈", 확신가중 실배포는 forward 60일+(R13)
- 6개월 반복된 재측정 피로 → 검증 동결(R17)

## 9. 실계좌 · 모의 성과 (문서에 숫자가 있을 때만)
- KR 사용자 이전버전 손실: 선익시스템 **−300만** · 삼지전자 **−1000만** · 디바이스(187870) **−400만**(7거래일 ~−50%) · `C:\dev\docs\kr\filters.md` (= HEAD CLAUDE.md)
- 에스에이엠티: "사용자 실제 매수 후 손실" — 금액 기록 없음 · `filters.md`
- 제주(반도체) 보유분 **−24.9%**(순위 2위 유지한 채) · `trading_rules.md`
- KR 라이브 시작 2026-02, 그 전은 시뮬 · `C:\dev\docs\kr\backtest.md`
- US 라이브 2026-02부터 "N=1·2슬롯 집중이라 검증할인" · `meta_allocation.md`
- 시스템 표시 수익률(실계좌 아님, 리플레이): 재진입 쿨다운 배포로 "누적 16547→26198%·YTD 213→247.5%" · `trading_rules.md`
- 옛 사본(claude_code_old) · kr_local 비저장소 파일: 실계좌 · 모의 숫자 **없음**

## 10. 시크릿 의심 (값 안 봄 · 파일명만)
- `claude_code_old\eps-momentum-us\config.json` — US 저장소 이력에 없음, 안 엶
- `claude_code_old\eps-momentum-us\secrets.local.bat` — US 저장소 이력에 없음, 안 엶
- `claude_code_old\ackman-quality-screen\config.json` — README 에 "Create `config.json` with your Telegram bot token" 이라고 적힘, 안 엶
- `claude_code_old\quant_py-main\config.py` — KR 저장소 이력에 없음, 안 엶
- ★ `kr_local\config.py.bak_20260504` — **KR 저장소에 커밋됨**: 추가 커밋 `89e580f42`(2026-05-13 "feat(v80.6): production 업데이트"), HEAD `81b4247f` 에도 남아 있음. 내용 안 엶(진짜 값이 들어 있는지 미확인 → 사용자 확인 필요)
- `kr_local\temp_body.json` · `temp_wf.b64` · `temp_wf_new.b64` · `temp_wf_decoded.yml` — 이름상 워크플로 수정용 임시 파일, KR 저장소에 있음, 내용 미확인
- 참고(시크릿 아님): `volume-breakout-backtest\RESULTS_SUMMARY.md` 에 개인 PC 사용자 폴더 경로가 적혀 있음(값 생략)

## 11. 읽지 못한 것
- 옛 사본 12개의 `.git`: 전부 `fatal: not a git repository (or any of the parent directories): .git` — 사본 자체의 커밋 이력은 못 봄
- `kr_local\.git`: 깨짐(지시대로 쓰지 않음)
- KR HEAD `docs/archive/` 38개는 로컬 `C:\dev\docs\archive` 에 없어 로컬판과 비교 못 함(`CHANGELOG_20260528_snapshot.md` 포함 — `KR_STRATEGY.md` 에 "이 PC에는 없음")
- `unified_watchdog.log` 2·3번째 줄 인코딩 깨짐
- `_sl_cooldown_eda_20260710.py` 의 실험 결과: 이 폴더에 결과 문서 없음
- 일부러 덜 읽은 것: trading-strategy-ideas 본문 · kairos 문서 9개 · etf-volume-portfolio SETUP_GUIDE · volume-breakout PROJECT_OVERVIEW · PROGRESS(키워드만) · SESSION_HANDOFF 나머지 · sector_rotation 나머지 7개(키워드만) · `docs\kr\*.md` 의 긴 줄(grep 결과에서 잘린 줄 — R16 · E18 숫자 등)
- 대용량 데이터(state json 2,114 · backtest json 541/csv 72/pkl 16 · backtest_results 101 · eps_test db 7 · pkl 2): 열지 않음

## 12. 숫자 요약
- 출처 파일(문서·로그·설정 단위): claude_code_old 문서 52 + 맨 위 2 · kr_local 문서 80 + 비저장소 코드 33 · C:\dev 문서 19
- 읽음(전체·부분·docstring·grep 포함): 약 70 · 저장소에 있어 건너뜀: 72(US 4 · KR 사본 1 · kr_local 65 · C:\dev 3 — CHANGELOG · SYSTEM_OVERVIEW · VERSION_HISTORY, 단 C:\dev\docs\kr 16개는 HEAD CLAUDE.md 와 같은 글이지만 읽음) · 못 읽음/안 엶: 시크릿 의심 6 + 깨진 .git 13 + 로컬에 없는 HEAD 문서 38
- 항목: 규칙 18 · 실험 24 · 사고 10 · 사용자 23 · 시크릿 의심 6
