# BACKEND & AGENT TEST RESULTS | 백엔드·AI Agent 최종 검증 보고서 (v8.1)

2026-12-16 · FinSight AI · D 파트(Backend & AI Agent) 최종 검증 기록

이 보고서는 FinSight AI v8.1의 API 계약(`4.3.0`), FastAPI 백엔드, 4단계 하이브리드 `AgentRouter` 및 공통 서버 검증 게이트, 다중 턴 문맥(`Context`), 성능(T10), 실서버 수동 QA(34건)의 최종 검증 결과를 기록합니다. 시험 ID와 합격 기준은 [09_TEST_PLAN.md](../docs/09_TEST_PLAN.md)를 따릅니다.

---

## 1. 검증 환경 및 기준 스냅샷

| 항목 | 기준 값 |
| :--- | :--- |
| **기준 브랜치 / 커밋** | `dev` (`28486b6`) *(Day 5 기준 커밋: `96e1ca8`)* |
| **최종 검증 일시** | 2026-12-14 실행 · 2026-12-16 QA 최종 해소 반영 |
| **실행 환경** | Windows 11 (`10.0.26300-SP0`) / 24 Cores / Python `3.13.16` / `pytest 9.2.0` / `ruff` |
| **API 계약 버전** | `docs/contracts/api_contract.json` **4.3.0** (`7`개 API · `40`개 스키마 · `48`개 응답 시나리오 · `43`개 부정 변이) |
| **원천 데이터셋** | `dart_financials_2025_enriched.csv` (`503,190`행 / `21`컬럼 / `2,791`기업, SHA-256: `807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210`) |
| **상장 매칭 범위** | 로컬 DB 상장 매칭 `2,600`개 기업 *(KRX seed `2,772`종목 기준 `2,602`개, 실시간 KRX 갱신 스냅샷 기준 변동)* |
| **LLM 설정** | `LLM_MODEL=gpt-6-luna` (키 미설정·타임아웃·장애 시 규칙 기반 `fallback` 200 정상 전환) |
| **환경 재현성(N05)** | `pip check` 정상, `python -m scripts.init_db` 재실행 시 기존 정상 DB 유지, `.env`·`*.db`·`*.csv` Git 미추적 유지 |

---

## 2. 정적 계약 및 내부 전달 검증 (v8.1 · 4.3.0)

| 시험 ID | 기능 ID | 실행 명령 | 기대값 | 관측 결과 | 상태 | 담당 |
| :---: | :---: | :--- | :--- | :--- | :---: | :---: |
| T09 | F09 | `python docs/contracts/validate_contract.py` | 7 API, 40 스키마(`ContextSearch`, `Median` 포함), 81 근거, 추세 4종 정적 검사 통과 | `PASS` (7 endpoints, 40 schemas, 81 evidence records; 1,936 static checks) | PASS | D |
| T09 | F09 | `python docs/contracts/validate_responses.py` | 48개 응답 시나리오, 33 조합 정적 검사 통과 | `PASS` (48 scenarios; 33 combinations; 2,730 static checks) | PASS | D |
| T09 | F09/T12 | `python docs/contracts/validate_negative.py` | 43개 부정 변이 거부 (기존 32 + v8 Context 6 + Median 5) 및 구버전 호환 | `PASS` (43 negative mutations 거부 및 구버전 Context/SearchResult 하위 호환) | PASS | D |
| T09 | F09/N01 | `python docs/contracts/validate_currency.py` | USD/CNY/JPY 외화 계약 검증 통과 | `PASS` (3 currency fixtures) | PASS | D |
| T04/T09 | F04/F09 | `python docs/contracts/examples/internal_flow_example.py` | 내부 전달 계약 합성 예제 통과 (v8.1 AgentResponse 10건) | `PASS: AccountBundle 27, DetailResult 45/15, SearchResult, CompareResult, AnalysisFacts, AgentResponse 10 cases (mock only)` | PASS | D |

---

## 3. 백엔드 자동화 회귀 · 실데이터 · 실LLM · 성능 검증 (`518` items)

전체 백엔드 테스트 스위트 **`518` items** (단위·통합 `501` + `real_data` `11` + `live_llm` `5` + `performance` `1`) 및 정적 린트(`ruff`) 전수 통과를 확인했습니다.

| 시험 ID | 기능 ID | 실행 명령 (`backend/` 기준) | 검증 범위 | 관측 결과 | 상태 | 담당 |
| :---: | :---: | :--- | :--- | :--- | :---: | :---: |
| T07/T09/T12 | F02~F16 | `python -m pytest tests/test_contract.py tests/test_router.py tests/test_english_finance.py tests/test_agent.py tests/test_api.py -q --tb=short` | 4.3.0 계약·Context·medians·LLM-First·`unparsed_conditions` 차단·T12·영문·7 API | `PASS` (`test_contract`+`test_router` `154 passed` 포함 D 영역 전수 통과; 전체 단위·통합 `501 passed`) | PASS | D |
| T01/T04 | F01, F04, F10 | `python -m pytest tests/test_loader.py tests/test_etl.py tests/test_krx_loader.py tests/test_listing_sync.py tests/test_repository.py -q` & `pytest -m real_data -q` & `python ../docs/db/verify_db.py` | CSV 무결성, KRX 장애 보존, SQLite FK/무결성, 실데이터 표본 11건 | `PASS` (B 영역 + `real_data` `11 passed` + `verify_db.py` 전수 통과) | PASS | B / D |
| T02~T06 | F03~F12 | `python -m pytest tests/test_metrics.py tests/test_trends.py tests/test_service.py tests/test_screening.py tests/test_comparison.py tests/test_generator.py -q` | Decimal 50자리, 추세 4종, 전체 표본 평균·중앙값, 비교·분석 근거 | `PASS` (C 영역 전수 통과) | PASS | C / D |
| T06/T07/T12 | F06, F07, F13~F15 | `python -m pytest -m live_llm -q --tb=short` | 실제 LLM 스키마(`unparsed_conditions` 포함)·기간/후속 질문·근거 검증 | `PASS` (`5 passed`, `gpt-6-luna`) | PASS | C / D |
| T10 | N02 | `python -m pytest -m performance -v -s` | 실데이터 2,600개사 warm 검색·상세 각 20회 `p95 ≤ 2,000ms` | `1 passed` (`5.44s`, 상세 `2.33ms` / 조건검색 `16.88ms` / 초기검색 `27.27ms`) | PASS | D |
| T09 | N05 | `python -m ruff check app/main.py app/core app/api app/agent tests/conftest.py tests/test_router.py tests/test_agent.py tests/test_api.py tests/test_contract.py tests/test_performance.py` | D 파트 정적 린트 오류 0건 | `All checks passed!` | PASS | D |

### T10 성능 실측 상세 (2,600개 기업 · 24 Cores · Warm 20회)

| 엔드포인트 / 시나리오 | min | median | **p95** | max | 목표 기준 | 판정 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `search_initial ({})` | `23.04ms` | `25.32ms` | **`27.27ms`** | `152.64ms` | ≤ 2,000ms | PASS |
| `search_filtered` | `14.75ms` | `16.02ms` | **`16.88ms`** | `17.20ms` | ≤ 2,000ms | PASS |
| `detail (00126380)` | `2.02ms` | `2.15ms` | **`2.33ms`** | `2.52ms` | ≤ 2,000ms | PASS |

---

## 4. 실서버 AI Agent 수동 QA 결과 (`34 / 34` 통과)

FastAPI 실서버 + React 프론트엔드 연동 상태에서 단일 질의, 다중 턴 후속 문맥, 예외·보안·UI 경계 시나리오 총 **34건**을 검수했습니다.

| 검수 영역 | 총 건수 | 통과 | 핵심 확인 내용 |
| :--- | :---: | :---: | :--- |
| **1. 기본 4대 의도 및 패스트패스 (단일)** | 6건 | 6/6 | 매출 추세 검색, 복합 AND 필터, 종목코드(`005930`) 패스트패스, 2기업 비교, 수익성 분석+근거 모달, 영문 자연어 검색 |
| **2. 다중 턴 후속 질문 (세트 A ~ E)** | 19건 | 19/19 | 검색 조건 누적(ADD)·교체(REPLACE)·모순 차단, 상세→후속 지표/기간 계승, 비교→기간 전환·분석, LLM-First 기업명 목록 검색(`삼양`) 및 정렬 |
| **3. 예외 · 보안 · UI 경계 케이스** | 9건 | 9/9 | 복수 후보 재질문, 빈 검색 차단, 주가/PER·5개년·프롬프트/SQL 인젝션·매수 추천 `UNSUPPORTED` 차단, 새 채팅 문맥 초기화, 단위 변환·복사·줄바꿈 입력 |
| **합계** | **34건** | **34/34** | **전수 통과 (100%)** |

### QA 중 식별 및 해소된 이슈 (3건)
1. **`C-3` (후속 기간 표시 동기화):** 이전 대화 기업에 대해 `"전기 영업이익은?"` 질문 시 상세 뷰가 당기(`current`)로 고정되던 현상을 `Context.last_period`와 동기화해 해결.
2. **`U-02` (복사 범위 누락):** 답변 복사 시 본문만 복사되고 표·분석 결과·매출 추이가 누락되던 문제를 개선.
3. **`U-03` (줄바꿈 복합 질의):** 줄바꿈으로 구분된 복합 자연어 질의 해석 경계 이슈를 수정하고 재검증 완료.

---

## 5. 아키텍처 안전장치 및 계약 보정 기록

### 1) D 파트 핵심 안전장치 (구현 및 테스트 검증 완료)
- **4단계 하이브리드 라우팅 + 공통 서버 검증 게이트 (`router.py`):**
  1. `Guardrail`: 주가·투자추천·5개년·분기·프롬프트 인젝션을 LLM 호출 0회로 즉시 `UNSUPPORTED` 차단(결과 패널 4개 `null`).
  2. `Fast-path`: 6자리 종목코드·8자리 법인코드 및 확정 결산연도 단건(`ValueLookup`)만 LLM 없이 처리(`_FOLLOWUP_METRIC_RE` 가드로 후속 질문 미가로채기).
  3. `LLM-First`: 일반 자연어와 v8.1 `Context`를 엄격 JSON 스키마(`unparsed_conditions` 필수)로 구조화.
  4. `Rule Fallback`: API 키 미설정, 개별 LLM 호출 `20초` 타임아웃, 공유 재시도 `1회`(`RetryBudget`) 소진 시 결정적 정규식 파서(`_plan_by_rules`)로 자동 전환.
  5. `validate_query_plan`: 2·3·4단계 모든 출구에서 DB 기업 해소, `unparsed_conditions` 비공백 차단, 모순·OR·빈 조건 차단, 후속 검색 `page=1` 초기화를 강제.
- **예산 및 도구 상한 (`service.py`, `tools.py`):** 요청당 전체 `45초` 공유 예산, 공유 재시도 `1회`, 허용 도구 4종(`search`, `detail`, `compare`, `analyze`) 화이트리스트 및 최대 `4회` 호출(`MAX_TOOL_CALLS = 4`).
- **하위 호환 직렬화 (`schemas.py`):** `StrictModel(extra="forbid", strict=True)` 기반 `DecimalString` 정밀 직렬화. 선택 필드(`Context.last_period`/`last_search`, `SearchResult.medians`)는 `@model_validator`로 명시적 `null` 입력을 422 차단하고, `@model_serializer`로 미설정 시 키 자체를 생략해 기존 48개 시나리오와 하위 호환 유지.

### 2) Day 6 계약 테스트 보정 기록
- v8.1 계약 패키지 반영으로 `docs/contracts/mock_examples.json`의 `search_response`에 `medians`가 기본 포함되면서 발생한 `test_contract.py`의 구버전(`medians` 생략) 전제 불일치를 수정(`medians` 포함 v8.1 응답과 `pop("medians", None)` 구버전 생략 응답 분리 검증). 보정 후 `test_contract.py` + `test_router.py` `154 passed` 및 `ruff` 통과 확인.

---

## 6. 시연 제한 및 차기 고도화 범위 (Post-v8.1)

- **대상 범위:** 2025 사업보고서 3기간(당기·전기·전전기) 및 KRX KOSPI·KOSDAQ 상장 매칭 기업. 5개년 추이·업종 평균·실시간 주가·투자 추천은 의도적 미지원으로 안내.
- **후속 문맥 경계:** 채팅방별 마지막 유효 `Context`(`corp_codes`, `last_intent`, `last_period`, `last_search`)만 유지. 마지막 단일 지표 계승(`"그럼 당기는?"`), 비교 대상 증감, 개별 조건 해제, 표 순서 참조, 비-검색 전환 후 과거 검색 복귀는 합의 보류 범위로 재질문 안내.
- **차기 플랫폼 고도화(로드맵):** 공시 원천 DB(`finsight.db`)와 물리 분리된 전용 세션 DB(`chat_history.db`) 기반 최근 채팅 영속화, v8.1 계약 본문을 건드리지 않는 HTTP 커스텀 헤더 기반 LLM 토큰 관측성, 허용 도구·예산 경계 내 다단계 도구 체이닝(`search → compare → analyze`).