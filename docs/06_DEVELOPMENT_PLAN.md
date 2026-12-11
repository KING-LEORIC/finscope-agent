# DEVELOPMENT PLAN | 담당자별 파일 구현 순서

v7.5 · 4인 / 5일 · 저장소 루트 기준 · 앱 구현은 계획이며 ZIP에는 문서·계약·DB 참조 DDL/검증만 포함

전체 위치는 [폴더 구조](00_DIRECTORY_STRUCTURE.md), 개인별 테스트는 [TEST PLAN](07_TEST_PLAN.md). 아래 번호는 **개인별 착수 순서**이며 테스트 먼저 작성 후 구현을 함께 완료한다. Day1 계약이 선행되면 실제 타 팀 모듈을 기다리지 않고 fake/mock을 이용한다. 같은 날 독립 파일은 병렬 가능하다. 내부 계약은 [08_INTERNAL_INTERFACE_SPEC.md](08_INTERNAL_INTERFACE_SPEC.md)와 참조 코드에 따른다. 기존 순번과 담당은 유지한다. v7.1 추가 문서/예제는 D Day1 보완 작업이며 B/C 검토, A 승인 대상이다. v7.2 통화 보완은 기존 파일 순서·담당을 유지한다.

## 공통 인수인계 게이트
| 시점 | 전달 | 산출물 / 합격 기준 |
|---|---|---|
| Day1 오전 | D → A/B/C | API 계약서·공통 모델·Protocol·types·mock 합의, 08 내부 명세와 예제 검사, D 미확정 항목 승인 |
| Day1 오후 | B → C | AccountBundle 27개·Value/Evidence·mini.csv, fake repository 및 08 인수 기준 합의 |
| Day1 종료 | A/D | React mock 진입·초기 목록, health 기본 서버(준비 전 503, override 200) |
| Day2 | B → C/D | ETL·repository·품질 보고서, T01 통과 |
| Day2 | C → D | detail/screen/compare, fake repo 시험 통과 |
| Day2 | D → A | 초기 목록·검색·상세·근거 route를 fake 또는 실제 서비스로 제공 |
| Day3 | C → D | generator/fallback 검증; D → A 실제 7개 API 연동 |
| Day4 | 전원 | Must 동결, E2E·LLM·성능·실데이터 및 장애 검증 |
| Day5 | 전원 → A | 회귀, 결과 기록, 재현·발표 |

## A · PM / Frontend

Reviewer: D (API) / C (수치 UI)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `README.md` | 킥오프·읽는 순서 | — |
| 02 | `docs/01_SRS.md` | 범위 및 수용 기준 | — |
| 03 | `docs/05_UI_SPEC.md` | 4개 화면 설계 | SRS / API_SPEC |
| 04 | `docs/00_DIRECTORY_STRUCTURE.md` | 전체 파일 트리와 소유권 | 06_DEVELOPMENT_PLAN |
| 05 | `docs/06_DEVELOPMENT_PLAN.md` | 파일 소유권·일정 | SDS / API_SPEC |
| 06 | `docs/07_TEST_PLAN.md` | 시험 기준 (B/C/D 검토) | SRS / API_SPEC |
| 07 | `docs/CHANGELOG.md` | 변경 이력·검증 및 한계 | 전체 문서 |
| 08 | `docs/references/*.webp` | 제공 UI 이미지 4개 | — |
| 09 | `.gitignore` | CSV/SQLite/.env/node_modules 제외 | — |
| 10 | `frontend/package.json` | Vite 및 UI/test 의존성 | — |
| 11 | `frontend/package-lock.json` | npm 설치 재현 | package.json |
| 12 | `frontend/index.html` | SPA entry | — |
| 13 | `frontend/tsconfig.json` | TypeScript 설정 | — |
| 14 | `frontend/vite.config.ts` | proxy, Tailwind, Vitest 설정 | 04_API_SPEC/API 계약서 |
| 15 | `frontend/src/tests/setup.ts` | Vitest 초기화 | package.json |
| 16 | `frontend/src/api/types.ts` | TypeScript wire 타입 | 04_API_SPEC/API 계약서 |
| 17 | `frontend/src/api/fixtures/api_contract.json` | 필요 시 동기화 복사 | docs 계약서 |
| 18 | `frontend/src/api/fixtures/mock_examples.json` | 필요 시 복사본, 자동 검증 원본은 docs | docs/contracts/mock_examples.json |
| 19 | `frontend/src/api/fixtures/response_scenarios.json` | 필요 시 동기화 복사 | docs manifest |
| 20 | `docs/contracts/examples/validator.ts` | 구조 검증 어댑터·의미 규칙 | API 계약서 |
| 21 | `docs/contracts/examples/mock_fetch.ts` | HTTP mock·ID 조회 | mock, scenarios |
| 22 | `docs/contracts/examples/response_client.ts` | 수신/매핑 참조 코드 | types, 04_API_SPEC |
| 23 | `docs/contracts/examples/test_examples.cjs` | Node 참조 코드 회귀 | validator, mock, client |
| 24 | `frontend/src/api/validator.ts` | Ajv 2020-12 + 의미 검증 | API 계약서, validator 참조 |
| 25 | `frontend/src/api/mock.ts` | 개발용 fixture 응답 어댑터 | mock_fetch.ts, mock_examples |
| 26 | `frontend/src/api/client.ts` | fetch/abort/error | types, mock |
| 27 | `frontend/src/hooks/useApi.ts` | Abort/stale/state | client |
| 28 | `frontend/src/utils/formatters.ts` | 수치·단위 표시 | types |
| 29 | `frontend/src/components/RequestState.tsx` | 상태 공통 UI | useApi |
| 30 | `frontend/src/styles.css` | Tailwind 및 테마 | 05_UI_SPEC |
| 31 | `frontend/src/components/Layout.tsx` | 상단 내비게이션·공통 레이아웃 | App, styles |
| 32 | `frontend/src/pages/ExplorePage.tsx` | 초기 Mock `search({})` 호출·간단 기업명 표시 | client, useApi |
| 33 | `frontend/src/pages/DetailPage.tsx` | 라우팅 placeholder | client (나머지는 Day2~3) |
| 34 | `frontend/src/pages/ComparePage.tsx` | 라우팅 placeholder | client (나머지는 Day2~3) |
| 35 | `frontend/src/pages/AgentPage.tsx` | 라우팅 placeholder | client (나머지는 Day3) |
| 36 | `frontend/src/App.tsx` | 라우팅 및 선택 상태 | 05_UI_SPEC |
| 37 | `frontend/src/main.tsx` | React 진입 | — |

### Day 2
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 38 | `frontend/src/tests/client.test.ts` | HTTP 실패/abort/응답 | client, mock |
| 39 | `frontend/src/components/FilterPanel.tsx` | 수치 조건 및 기간 | types |
| 40 | `frontend/src/components/MetricCard.tsx` | 수치 카드·근거 | types, formatters |
| 41 | `frontend/src/components/EvidenceModal.tsx` | 필수 근거 조회 | client, useApi |
| 42 | `frontend/src/components/CompanySelector.tsx` | 기업 선택 | types |
| 43 | `frontend/src/components/FinanceTable.tsx` | 정밀 문자열·N/A·근거 | types |
| 44 | `frontend/src/components/TrendChart.tsx` | Recharts, 기간/통화 라벨 | types |
| 45 | `frontend/src/tests/FinanceTable.test.tsx` | null/정밀 숫자/근거 | FinanceTable |
| 46 | `frontend/src/pages/ExplorePage.tsx` | 검색·정렬·페이지·선택 / 최초 무조건 검색·페이지 재조회 (완성) | client, FilterPanel, FinanceTable |
| 47 | `frontend/src/pages/DetailPage.tsx` | 기업 상세·근거 (완성) | client, FinanceTable, TrendChart |
| 48 | `frontend/src/tests/ExplorePage.test.tsx` | 초기 요청 {}, 재시도·페이지·필터·취소 | ExplorePage, mock |

### Day 3
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 49 | `frontend/src/components/AnalysisPanel.tsx` | 분석 모드/한계/근거 | types |
| 50 | `frontend/src/pages/ComparePage.tsx` | 2~5개 비교·분석 (완성) | client, FinanceTable, TrendChart |
| 51 | `frontend/src/pages/AgentPage.tsx` | 채팅·응답 렌더 (완성) | client, AnalysisPanel, TrendChart |
| 52 | `frontend/src/tests/pages.test.tsx` | 검색 상태/비교 제약/Agent 오류 | pages |
| 53 | `frontend/playwright.config.ts` | E2E 서버·실행 설정 | Vite, main |

### Day 4
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 54 | `frontend/e2e/platform.spec.ts` | 탐색→상세→비교→Agent | pages, API |

### Day 5
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 55 | 담당자별 `reports/` | 결과/미통과/환경/시연 제한 취합 | 전체 시험 |

**완료 기준:** 해당 일자 담당 테스트와 인수인계 게이트를 통과해야 완료 처리한다.

## B · Data Engineer

Reviewer: C (계정·수식)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `data/raw/dart_financials_2025_enriched.csv` | 원본 복사 (Git 제외) | — |
| 02 | `docs/02_DATA_SPEC.md` | 데이터·계산 기준 (C 검토) | CSV / SRS |
| 03 | `backend/app/data/__init__.py` | 패키지 초기화 | — |
| 04 | `backend/tests/fixtures/mini.csv` | 합성 원본 21컬럼 및 예외(49행, 6기업, 4통화) | 02_DATA_SPEC |
| 05 | `backend/tests/test_loader.py` | 문자열 코드, 컬럼, 결측, 4통화 및 미지원 코드 거부 | mini.csv, loader |
| 06 | `backend/app/data/loader.py` | CSV 문자열 읽기·검증 및 정확한 통화 allowlist | config, mini.csv |
| 07 | `backend/app/data/account_map.py` | 9개 표준 계정 및 exact allowlist | schemas |

### Day 2
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 07a | `data/raw/krx_listings_20261204.csv` | API seed 복사 (Git 제외) | KRX 원본 |
| 07b | `docs/09_DATABASE_SPEC.md`, `docs/db/schema.sql`, `docs/db/verify_db.py` | DDL·실데이터 참조 검증 | DATA SPEC |
| 07c | `backend/app/data/schema.sql`, `database.py` | DDL 이관·연결/트랜잭션 | 참조 DDL |
| 07d | `backend/tests/fixtures/krx_mini.csv`, `backend/tests/test_krx_loader.py`, `backend/app/data/krx_loader.py` | CSV/API 검증 및 매핑 | KRX seed |
| 08 | `backend/tests/test_etl.py` | 행 보존·원자적 저장 | etl |
| 09 | `backend/app/data/etl.py` | SQLite·품질 보고서 | loader |
| 09a | `backend/scripts/init_db.py` | 최초 DB 구축 CLI | etl, krx_loader |
| 10 | `data/processed/finsight.db` | 정제 산출물 (자동 생성) | ETL |
| 11 | `data/processed/quality_report.json` | 품질 보고서 (자동 생성) | ETL |
| 11a | `backend/tests/test_listing_sync.py`, `backend/app/data/listing_sync.py` | 양 시장 빈 응답 구분·날짜/시간 예산·시장별 5%·원자적 교체/하루 1회 | database, krx_loader |
| 11b | `backend/scripts/sync_krx.py` | 서버 중지 후 수동 갱신/force/allow-large-change | listing_sync |
| 12 | `backend/tests/test_repository.py` | 충돌/IS-CIS/근거/기간·선호출 없는 근거 조회 | repository |
| 13 | `backend/app/data/repository.py` | 상장 필터, 기업 조회·근거·중복 처리, prepare_repository | account_map, etl, listing_sync, schemas |

### Day 3
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 14 | `backend/tests/test_real_data.py` | 삼성전자 기준 회귀(C 검토) | repository, finance/service |

### Day 4
담당 모듈 재검증 및 통합 지원; 실패 수정.

### Day 5
회귀 시험·환경 재현·A에게 결과 전달.

**완료 기준:** 해당 일자 담당 테스트와 인수인계 게이트를 통과해야 완료 처리한다.

## C · AI Engineer

Reviewer: B (데이터) / D (LLM·Tool)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `backend/app/finance/__init__.py` | 패키지 초기화 | — |
| 02 | `backend/app/llm/__init__.py` | 패키지 초기화 | — |
| 03 | `backend/tests/test_metrics.py` | 분모 0, 음수, ROE, 정밀도 | metrics |
| 04 | `backend/app/finance/metrics.py` | Decimal 비율·증감 계산 | schemas, fixture |

### Day 2
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 05 | `backend/tests/test_trends.py` | 동일값/결측/부호/기간 | trends |
| 06 | `backend/app/finance/trends.py` | 엄격한 3기간 변화·시계열 | metrics |
| 07 | `backend/tests/test_service.py` | 45개 값·15개 시리즈·근거·누락 상태 | service, fake repository |
| 08 | `backend/app/finance/service.py` | 상세 조회 및 차트 | metrics, trends, repository 계약 |
| 09 | `backend/tests/test_screening.py` | AND/결측 카운트/정렬/경계 / 초기 무필터 목록·안정 정렬 | screening |
| 10 | `backend/app/finance/screening.py` | 사전 계산 인덱스·필터·정렬·페이지 / 초기 무필터 목록·안정 정렬 | service, repository 계약 |
| 11 | `backend/tests/test_comparison.py` | 통화/FS/기간 차단·N/A | comparison |
| 12 | `backend/app/finance/comparison.py` | 동일 기준 2~5개 비교 | service |
| 13 | `backend/app/llm/prompts.py` | 분석용 근거 제한 프롬프트 | schemas |
| 14 | `backend/app/llm/client.py` | SDK 어댑터·시간 제한 | config |

### Day 3
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 15 | `backend/tests/test_generator.py` | 환각/실패/근거 ID 검증 | generator |
| 16 | `backend/app/llm/generator.py` | claim 검증·fallback | prompts, client, service |

### Day 4
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 17 | `backend/tests/test_live_llm.py` | 실제 질문 5건, 키 필요 | generator, agent/service |

### Day 5
회귀 시험·환경 재현·A에게 결과 전달.

**완료 기준:** 해당 일자 담당 테스트와 인수인계 게이트를 통과해야 완료 처리한다.

## D · Agent Engineer / Backend

Reviewer: A (HTTP) / C (Agent)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `docs/03_SDS.md` | 내부 인터페이스 (B/C/A 검토) | SRS / DATA_SPEC |
| 02 | `docs/04_API_SPEC.md` | 통합 요청·응답·예외 (A/B/C 검토) | SRS / SDS |
| 03 | `docs/contracts/api_contract.json` | OpenAPI 3.1 형식 설계 계약 | 04_API_SPEC |
| 04 | `docs/contracts/types.ts` | 프론트 wire 타입 원본 | api_contract.json |
| 05 | `docs/contracts/mock_examples.json` | 전체 합성 응답·오류 예시 | api_contract.json |
| 06 | `docs/contracts/response_scenarios.json` | 48개 응답 시험 시나리오 | API 계약서, mock |
| 07 | `docs/contracts/responses/*.json` | 전체 HTTP 응답 본문 48개 | mock, scenarios |
| 08 | `docs/contracts/semantic_rules.py` | 공통 의미 검증 참조 | api_contract.json |
| 09 | `docs/contracts/validate_contract.py` | 정적 계약 검증 | mock_examples, api_contract |
| 10 | `docs/contracts/validate_responses.py` | 응답 계약 검증 | scenarios, API 계약서 |
| 11 | `docs/contracts/validate_negative.py` | 32개 변이 검증 | semantic_rules, fixtures |
| 12 | `docs/contracts/examples/internal_contract.py` | 내부 모델/Protocol 참조, AgentResponse 보완 승인 | SDS / 08 |
| 12a | `docs/08_INTERNAL_INTERFACE_SPEC.md` | 전체 내부 스키마·함수·오류·인수인계 (제공 문서 검토) | SDS / DATA / API 계약 |
| 12b | `docs/contracts/examples/internal_flow_example.py` | 합성 전달 참조 예제 검사 | internal_contract / mock |
| 13 | `backend/requirements.txt` | Python 의존성 고정(requests 추가, pyarrow가 다른 모듈에서 필요 없으면 제거) | — |
| 14 | `backend/.env.example` | 환경변수 설정 예시(KRX_API_KEY 필수) | — |
| 15 | `backend/pytest.ini` | pytest 경로·마커 설정 | — |
| 16 | `backend/app/__init__.py` | 패키지 초기화 | — |
| 17 | `backend/app/core/__init__.py` | 패키지 초기화 | — |
| 18 | `backend/app/api/__init__.py` | 패키지 초기화 | — |
| 19 | `backend/app/agent/__init__.py` | 패키지 초기화 | — |
| 20 | `backend/app/core/internal_models.py` | Decimal 기반 dataclass, 정규 요청 | internal_contract.py |
| 21 | `backend/app/core/protocols.py` | Repository/Finance/LLM/Agent Protocol | internal_models |
| 22 | `backend/app/core/schemas.py` | 공통 Pydantic 모델 | 04_API_SPEC/API 계약서 |
| 23 | `backend/app/core/semantic_rules.py` | Pydantic 의미 검증 이관(저장소 파일 직접 읽기 의존 제거) | docs/contracts/semantic_rules.py |
| 24 | `backend/app/core/config.py` | 환경변수 및 공통 경로 관리 | — |
| 25 | `backend/app/core/errors.py` | 도메인 오류 타입 | 04_API_SPEC/API 계약서 |
| 26 | `backend/tests/conftest.py` | fake repo/generator fixture | schemas |
| 27 | `backend/app/main.py` | health·오류 handler·준비 상태 | config, errors; Day2~3 실제 서비스 |

### Day 2
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 28 | `backend/app/api/deps.py` | 의존성 주입 및 테스트 override | config, schemas |
| 29 | `backend/tests/test_router.py` | 의도/조건/금지 입력 | router |
| 30 | `backend/app/agent/router.py` | 질문→검증 QueryPlan | schemas, client 계약 |
| 31 | `backend/app/agent/tools.py` | 허용 도구 디스패치 | schemas, finance 계약 |
| 32 | `backend/app/api/companies.py` | 탐색·상세·근거 routes / 최초 POST {} 처리 | deps, finance 계약 |
| 33 | `backend/app/api/analysis.py` | 비교·AI 분석 routes | deps, finance/llm 계약 |
| 34 | `backend/app/main.py` | 기본 route 등록 및 fake 서비스 연결 | config, errors; Day2~3 실제 서비스 |

### Day 3
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 35 | `backend/tests/test_agent.py` | mock tool/LLM, timeout, injection | service |
| 36 | `backend/app/agent/service.py` | 실행 횟수/문맥/결과 조합 | tools, router, generator |
| 37 | `backend/app/api/agent.py` | Agent route | agent/service |
| 38 | `backend/app/main.py` | 실제 lifespan/Agent route 통합(B prepare_repository 호출 후 기존 인덱스 구축) | config, errors; Day2~3 실제 서비스 |
| 39 | `backend/tests/test_api.py` | HTTP 및 응답 계약 / 초기 무필터 목록 회귀 | main, conftest |
| 40 | `backend/tests/test_contract.py` | FastAPI 자동 생성 명세 및 wire 예시 대조 | main, api_contract.json |

### Day 4
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 41 | `backend/tests/test_performance.py` | warm p95 측정 | main, real data |

### Day 5
회귀 시험·환경 재현·A에게 결과 전달.

**완료 기준:** 해당 일자 담당 테스트와 인수인계 게이트를 통과해야 완료 처리한다.

## 협업 및 작업량 관리
- 단일 소유자 원칙. 공통 schemas/API 계약은 D만 수정, A/B/C 합의 후 동일 PR에서 타입·fixture 갱신. 다른 역할 1명 이상 리뷰.
- CSV, SQLite(.db/-wal/-shm), 실제 키는 Git 제외. lockfile은 커밋. Day1 Python/Node/SDK·Ajv 버전 고정. 복사 fixture는 docs 원본과 동기화하고 자동 생성물은 직접 편집하지 않는다.
- Day3 게이트 미달이면 선택 기능(스파크라인, CSV export, 선택 상세 팝업)과 CSS 디테일을 먼저 중단. 필수 근거 조회는 유지. 실데이터 또는 LLM 미확보는 SKIP, 완료로 표시하지 않는다.
- A는 공통 Table/Chart/AnalysisPanel을 재사용하고, B/C/D는 fake repo/finance로 계약 선행 테스트. Day4 이후 Must 변경은 오류 수정만 허용.

## v7.2 기존 개발 파일 보완 (담당/순서 유지)
| 담당 | 반영 위치 | 완료 기준 |
|---|---|---|
| B / Day1 보완 | loader.py, test_loader.py, mini.csv | 4통화 허용 및 6가지 잘못된 코드 거부; 기존 31행 유지 + CNY/JPY 18행; 19개 테스트 |
| B / Day2 | etl.py, repository.py, test_etl.py, test_repository.py | 원본 ×1 및 Decimal/근거, 품질 보고서에 정책·해시·표본 범위, 알려진 단위 불일치 실패, AccountBundle 경고 |
| C / Day2~3 | service.py, screening.py, comparison.py, generator.py 및 테스트 | 동일 통화 계산·필터·비교, 전 기간 단위·경고 전파, LLM 가정 유지 |
| D / Day1 계약·Day3 API | semantic_rules.py, schemas.py, API 및 Agent, test_contract.py | 기존 17개 + 추가 15개 부정 검사, 4통화 및 경고 전파; docs 참조 코드 이관 |
| A / Day1~2 | validator.ts, formatters.ts, FilterPanel.tsx, 표·차트·분석/근거 UI | 정확한 문자열 단위 변환, 통화 필터/비교 선택, 경고·원문 표시; 외화 독립 예제 활용 |

기존 소스 전체 덮어쓰기 금지. `currency_examples.json`과 `validate_currency.py`는 독립 계약 시험이며 실제 API나 기본 Mock 경로의 외화 검색을 구현한 것은 아니다. A/D는 기존 앱에 해당 검증 및 외화 테스트를 이관한다.


## v7.4 이관 범위
B가 SQLite 및 KRX를 구현한다. D는 필수 KRX_API_KEY 설정 검증/의존성/기동 함수 호출만 연결(기존 공통 모델·HTTP 변경 없음). A는 Git 제외 및 문서 확인, C는 기존 계산·검색 코드 유지 및 전체 후보 수 회귀 확인. 수동 갱신은 서버 중지 후 재시작으로 인덱스 일관성 확보. 기존 순서에 B의 07a~07d/09a/11a~11b를 추가하며 Day2 B→C/D 게이트에 상장 필터·갱신 실패 시험을 포함한다. [09_DATABASE_SPEC.md](09_DATABASE_SPEC.md).

### B 진행 기록 및 잔여 순서 (v7.4 당시, 2026-12-08)

| 범위 | 상태 |
|---|---|
| Day1 / 07a~07d / 08~11 | 사용자 로컬 Loader 19 + KRX Loader 22 + ETL 10 통과, 실데이터 DB/보고서 구축 및 재실행 PASS; ACCOUNT_MAP 및 DATA_ROOT 통합 후 51 PASS |
| 11a 선행 | 기존 krx_loader.py 및 test_krx_loader.py에 양 시장 빈 응답 구분/시간 예산 전달 반영(기존 CSV 검증 유지) |
| 11a~11b | 갱신 테스트 및 구현, CLI, 실 API 갱신/실패 보존 검증 |
| 12~13 | Repository 테스트 및 구현, prepare_repository, C/D 인수인계 |
| Day3 | test_real_data.py 및 통합 회귀, 성능 확인 |

D는 기존 5개 Protocol·공통 모델·예외 유지, config의 parquet_path 미사용 여부 전체 확인 후 제거, 기존 lifespan 연결 및 ReadyState 검증. C는 기존 기간 검증/ScreenIndex 재사용. 타 담당 파일은 소유자와 조율한다.

### v7.5 데이터셋 전환
B의 입력 경로·고정 해시·회귀 기대값만 갱신한다. 기존 담당자 및 Day1~5 일정은 유지한다. 각 담당자는 최종 시험·검증 보고서를 `reports/` 아래 자신의 디렉토리에 기록하고 A가 취합한다.

## v8.0 후속 질문

[공통 계약](04_API_SPEC.md#v80-후속-질문-공통-계약)을 적용한다. 기존 기능 및 기타 리팩토링은 범위 밖이다.

| 담당 | 작업 |
|---|---|
| A | AgentPage 및 채팅 저장소, API 타입/검증 계약 동기화; 구기록/새 방/경합 확인 |
| D | core/schemas.py, agent/router.py, agent/service.py의 문맥 검증·계획·반환; API 계약 및 회귀 |
| C | 동일 기업·기간·조건 직접 조회 대조, 근거와 회귀 검증; 필요 시 기존 분석 인터페이스 내 기간 전달 수정 |
| B | 신규 작업 없음 (기존 데이터 계약 유지) |

반영 순서: A의 새 필드 수용 검증 → D의 문맥 반환/후속 처리 → A/D/C 연동 검증.
