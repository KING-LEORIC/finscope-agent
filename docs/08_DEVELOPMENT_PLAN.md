# DEVELOPMENT PLAN | 담당자별 파일 구현 순서

v8.2 · 2026-12-15 · 4인 / 기존 5일 + 추가 1단계(Day 6) · 저장소 루트 기준

전체 위치는 [폴더 구조](00_DIRECTORY_STRUCTURE.md), 시험 기준은 [TEST PLAN](09_TEST_PLAN.md)을 따른다. 아래 번호는 개인별 최초 착수 순서이며 Day1~5는 기존 개발 일정이다. 테스트는 구현과 함께 작성하고, 계약 합의 후 fake/mock으로 병렬 개발한다. 동일 파일의 재등장은 단계별 구현을 의미한다.

파일 존재는 구현 완료나 시험 통과를 의미하지 않는다. Day 6은 실제 작업 날짜가 아닌 추가 개발·최종 검증 단계다. 기존 구현도 확인 대상으로 포함하며 실패 시 담당자가 수정한다.

## 공통 인수인계 게이트
| 시점 | 전달 | 산출물 / 합격 기준 |
|---|---|---|
| Day1 오전 | D → A/B/C | API 계약서·공통 모델·Protocol·types·mock 합의, 05 내부 명세와 예제 검사, 미확정 항목 A 승인 |
| Day1 오후 | B → C | AccountBundle 27개·Value/Evidence·mini.csv, fake repository 및 05 인수 기준 합의 |
| Day1 종료 | A/D | React mock 진입·초기 목록, health 기본 서버(준비 전 503, override 200) |
| Day2 | B → C/D | ETL·repository·품질 보고서, T01 통과 |
| Day2 | C → D | detail/screen/compare, fake repo 시험 통과 |
| Day2 | D → A | 초기 목록·검색·상세·근거 route를 fake 또는 실제 서비스로 제공 |
| Day3 | C → D | generator/fallback 검증; D → A 실제 7개 API 연동 |
| Day4 | 전원 | Must 동결, E2E·LLM·성능·실데이터 및 장애 검증 |
| Day5 | 전원 → A | 회귀, 결과 확인, 재현·발표 |
| Day6 | D → C/B → A → 전원 | 확장 계약 합의, 데이터·통계·Agent 연동, 화면 확인 및 최종 회귀(09 Day 6) |

## A · PM / Frontend

Reviewer: D (API) / C (수치 UI)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `README.md` | 킥오프·읽는 순서 | — |
| 02 | `docs/01_SRS.md` | 범위 및 수용 기준 | — |
| 03 | `docs/07_UI_SPEC.md` | 4개 화면 설계 | SRS / API_SPEC |
| 04 | `docs/00_DIRECTORY_STRUCTURE.md` | 전체 파일 트리와 소유권 | 08_DEVELOPMENT_PLAN |
| 05 | `docs/08_DEVELOPMENT_PLAN.md` | 파일 소유권·일정 | SDS / API_SPEC |
| 06 | `docs/09_TEST_PLAN.md` | 시험 기준 (B/C/D 검토) | SRS / API_SPEC |
| 07 | `docs/CHANGELOG.md` | 변경 이력·검증 및 한계 | 전체 문서 |
| 08 | `docs/references/*.webp` | 제공 UI 이미지 4개 | — |
| 09 | `.gitignore` | CSV/SQLite/.env/node_modules 제외 | — |
| 10 | `frontend/package.json` | Vite 및 UI/test 의존성 | — |
| 11 | `frontend/package-lock.json` | npm 설치 재현 | package.json |
| 12 | `frontend/index.html` | SPA entry | — |
| 13 | `frontend/tsconfig.json` | TypeScript 설정 | — |
| 14 | `frontend/vite.config.ts` | proxy, Tailwind, Vitest 설정 | 06_API_SPEC/API 계약서 |
| 15 | `frontend/src/tests/setup.ts` | Vitest 초기화 | package.json |
| 16 | `frontend/src/api/types.ts` | TypeScript wire 타입 | 06_API_SPEC/API 계약서 |
| 17 | `frontend/src/api/fixtures/api_contract.json` | 원본과 동기화 복사 | docs 계약서 |
| 18 | `frontend/src/api/fixtures/mock_examples.json` | 원본과 동기화 복사, 자동 검증 원본은 docs | docs/contracts/mock_examples.json |
| 19 | `frontend/src/api/fixtures/response_scenarios.json` | 원본과 동기화 복사 | docs manifest |
| 20 | `docs/contracts/examples/validator.ts` | 구조 검증 어댑터·의미 규칙 | API 계약서 |
| 21 | `docs/contracts/examples/mock_fetch.ts` | HTTP mock·ID 조회 | mock, scenarios |
| 22 | `docs/contracts/examples/response_client.ts` | 수신/매핑 참조 코드 | types, 06_API_SPEC |
| 23 | `docs/contracts/examples/test_examples.cjs` | Node 참조 코드 회귀 | validator, mock, client |
| 23a | `docs/contracts/examples/currency_format.ts` | 정밀 통화 표시 및 필터 변환 참조 | types |
| 24 | `frontend/src/api/validator.ts` | Ajv 2020-12 + 의미 검증 | API 계약서, validator 참조 |
| 25 | `frontend/src/api/mock.ts` | 개발용 fixture 응답 어댑터 | mock_fetch.ts, mock_examples |
| 26 | `frontend/src/api/client.ts` | fetch/abort/error | types, mock |
| 27 | `frontend/src/hooks/useApi.ts` | Abort/stale/state | client |
| 28 | `frontend/src/utils/formatters.ts` | 수치·단위 표시 | types |
| 29 | `frontend/src/components/RequestState.tsx` | 상태 공통 UI | useApi |
| 30 | `frontend/src/styles.css` | Tailwind 및 테마 | 07_UI_SPEC |
| 31 | `frontend/src/components/Layout.tsx` | 상단 내비게이션·공통 레이아웃 | App, styles |
| 32 | `frontend/src/pages/ExplorePage.tsx` | 초기 Mock `search({})` 호출·간단 기업명 표시 | client, useApi |
| 33 | `frontend/src/pages/DetailPage.tsx` | 라우팅 placeholder | client (나머지는 Day2~3) |
| 34 | `frontend/src/pages/ComparePage.tsx` | 라우팅 placeholder | client (나머지는 Day2~3) |
| 35 | `frontend/src/pages/AgentPage.tsx` | 라우팅 placeholder | client (나머지는 Day3) |
| 36 | `frontend/src/App.tsx` | 라우팅 및 선택 상태 | 07_UI_SPEC |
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
| 46 | `frontend/src/pages/ExplorePage.tsx` | 초기 검색·정렬·페이지·선택 | client, FilterPanel, FinanceTable |
| 47 | `frontend/src/pages/DetailPage.tsx` | 기업 상세·근거 (완성) | client, FinanceTable, TrendChart |
| 48 | `frontend/src/tests/ExplorePage.test.tsx` | 초기 요청 {}, 재시도·페이지·필터·취소 | ExplorePage, mock |

### Day 3
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 49 | `frontend/src/components/AnalysisPanel.tsx` | 분석 모드/한계/근거 | types |
| 50 | `frontend/src/pages/ComparePage.tsx` | 2~5개 비교·분석 (완성) | client, FinanceTable, TrendChart |
| 51 | `frontend/src/pages/AgentPage.tsx` | 채팅·응답 렌더 | client, AnalysisPanel, TrendChart |
| 52 | `frontend/src/tests/pages.test.tsx` | 검색 상태·비교 제약·Agent 오류 | pages |
| 53 | `frontend/playwright.config.ts` | E2E 서버·실행 설정 | Vite, main |

### Day 4
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 54 | `frontend/e2e/platform.spec.ts` | 탐색→상세→비교→Agent | pages, API |

### Day 5
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 55 | 시험 결과 확인 | 결과/미통과/환경/시연 제한 취합 | 전체 시험 |

### Day 6
| 순서 | 파일 | 구현 점검 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 56 | `frontend/src/api/types.ts`, `validator.ts`, `api/fixtures/` | 계약 4.3.0·4개 추세 방향 및 fixture 3개 원본 동기화; 중앙값 생략 호환 | D-42~43 |
| 57 | `frontend/src/pages/ExplorePage.tsx`, `components/FilterPanel.tsx` | 중앙값 우선/평균 대체, 자연어 Agent 이동, 잘못된 필터 입력 확인 | C-18, D-45 |
| 58 | `frontend/src/utils/chatHistory.ts`, `pages/AgentPage.tsx` | 방별 Context 저장·복원, 구버전 호환, 방 전환·삭제·새 채팅 시 요청 취소·무효화 및 추이·기간 표시·오류 재시도 확인 | D-45 |
| 59 | `frontend/src/pages/ComparePage.tsx`, `components/CompanySelector.tsx` | 비교 기준 불일치 및 후보 검색 경합 확인; 07 요구사항과 차이 해소 | D-45 |
| 60 | `frontend/src/tests/client.test.ts`, `ExplorePage.test.tsx`, `pages.test.tsx`, `frontend/e2e/platform.spec.ts` | 09 A Day 6 시험 보강·실행 및 결과 취합 | 56~59 |
| 61 | `frontend/src/utils/exportHelpers.ts` | 텍스트·PNG 복사, CSV 직렬화, MD/CSV/PNG 다운로드 | formatters, 07 F20 |
| 62 | `frontend/src/components/EvidenceModal.tsx`, `TrendChart.tsx` | 원문 근거 복사·다운로드, 차트 PNG 복사·저장 | 61 |
| 63 | `frontend/src/pages/ExplorePage.tsx`, `DetailPage.tsx`, `ComparePage.tsx` | 현재 페이지 검색 결과, 3기간 재무표·비교 결과의 복사·다운로드 | 61~62 |
| 64 | `frontend/src/pages/AgentPage.tsx` | 답변 복사·MD 다운로드, 검색·비교 표가 있는 경우 CSV 제공 | 58, 07 F20 |
| 65 | `frontend/src/tests/ExplorePage.test.tsx`, `pages.test.tsx`, `frontend/e2e/platform.spec.ts` | 09 T13 시험 보강·실행 및 결과 취합 | 61~64 |


## B · Data Engineer

Reviewer: C (계정·수식)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `data/raw/dart_financials_2025_enriched.csv` | 고정 보강 CSV 배치 (Git 제외) | — |
| 02 | `docs/03_DATA_SPEC.md` | 데이터·계산 기준 (C 검토) | CSV / SRS |
| 03 | `backend/app/data/__init__.py` | 패키지 초기화 | — |
| 04 | `backend/tests/fixtures/mini.csv` | 합성 원본 21컬럼 및 예외(49행, 6기업, 4통화) | 03_DATA_SPEC |
| 05 | `backend/tests/test_loader.py` | 문자열 코드, 컬럼, 결측, 4통화 및 미지원 코드 거부 | mini.csv, loader |
| 06 | `backend/app/data/loader.py` | CSV 문자열 읽기·검증 및 정확한 통화 allowlist | config, mini.csv |
| 07 | `backend/app/data/account_map.py` | 9개 표준 계정 및 exact allowlist | schemas |

### Day 2
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 07a | `data/raw/krx_listings_20261204.csv` | API seed 복사 (Git 제외) | KRX 원본 |
| 07b | `docs/04_DATABASE_SPEC.md`, `docs/db/schema.sql`, `docs/db/verify_db.py` | DDL·실데이터 참조 검증 | DATA SPEC |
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

### Day 6
| 순서 | 파일 | 구현 점검 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 15 | `backend/app/data/` 및 `backend/tests/test_real_data.py`, `test_repository.py`, `test_listing_sync.py` | 신규 구현 배정 없음. 고정 CSV·DB·KRX 및 조회/근거 회귀, 실패 시 원인 수정 | 03·04 / 09 B Day 6 |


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
| 07 | `backend/tests/test_service.py` | 45개 값·15개 시리즈·근거·누락/기간 상태 | service, fake repository |
| 08 | `backend/app/finance/service.py` | 상세 조회 및 차트 | metrics, trends, repository 계약 |
| 09 | `backend/tests/test_screening.py` | AND·결측·정렬·경계·초기 목록·통계 회귀 | screening |
| 10 | `backend/app/finance/screening.py` | 사전 계산 인덱스·필터·정렬·페이지·평균/표본 수 | service, repository 계약 |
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

### Day 6
| 순서 | 파일 | 구현 점검 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 18 | `backend/app/finance/screening.py`, `backend/tests/test_screening.py` | 전체 필터 표본의 평균·중앙값·유효 수 및 페이지 독립성 확인 | D-42, B-15 |
| 19 | `backend/app/llm/generator.py`, `backend/tests/test_generator.py` | 기간별 사실·근거, 없는 값 생성 방지 및 fallback 확인 | D-42, 03·05 |
| 20 | `backend/tests/test_metrics.py`, `test_comparison.py`, `test_live_llm.py` | 기존 계산·비교 회귀 및 실제 분석 확인 | 18~19 |


## D · Agent Engineer / Backend

Reviewer: A (HTTP) / C (Agent)

### Day 1
| 순서 | 파일 | 구현 내용 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 01 | `docs/02_SDS.md` | 내부 인터페이스 (B/C/A 검토) | SRS / DATA_SPEC |
| 02 | `docs/06_API_SPEC.md` | 통합 요청·응답·예외 (A/B/C 검토) | SRS / SDS |
| 03 | `docs/contracts/api_contract.json` | OpenAPI 3.1 형식 설계 계약 | 06_API_SPEC |
| 04 | `docs/contracts/types.ts` | 프론트 wire 타입 원본 | api_contract.json |
| 05 | `docs/contracts/mock_examples.json` | 전체 합성 응답·오류 예시 | api_contract.json |
| 06 | `docs/contracts/response_scenarios.json` | 48개 응답 시험 시나리오 | API 계약서, mock |
| 07 | `docs/contracts/responses/*.json` | 전체 HTTP 응답 본문 48개 | mock, scenarios |
| 08 | `docs/contracts/semantic_rules.py` | 공통 의미 검증 참조 | api_contract.json |
| 09 | `docs/contracts/validate_contract.py` | 정적 계약 검증 | mock_examples, api_contract |
| 10 | `docs/contracts/validate_responses.py` | 응답 계약 검증 | scenarios, API 계약서 |
| 11 | `docs/contracts/validate_negative.py` | 부정 사례·하위 호환성 검증 | semantic_rules, fixtures |
| 11a | `docs/contracts/currency_examples.json`, `docs/contracts/validate_currency.py` | 독립 외화 계약 예제 및 검증 | API 계약 |
| 12 | `docs/contracts/examples/internal_contract.py` | 내부 모델/Protocol 참조, AgentResponse 보완 승인 | SDS / 05 내부 명세 |
| 12a | `docs/05_INTERNAL_INTERFACE_SPEC.md` | 전체 내부 스키마·함수·오류·인수인계 (제공 문서 검토) | SDS / DATA / API 계약 |
| 12b | `docs/contracts/examples/internal_flow_example.py` | 합성 전달 참조 예제 검사 | internal_contract / mock |
| 13 | `backend/requirements.txt` | Python 의존성 고정 및 SQLite/KRX·LLM 실행 환경 | — |
| 14 | `backend/.env.example` | 환경변수 설정 예시(KRX_API_KEY 필수) | — |
| 15 | `backend/pytest.ini` | pytest 경로·마커 설정 | — |
| 16 | `backend/app/__init__.py` | 패키지 초기화 | — |
| 17 | `backend/app/core/__init__.py` | 패키지 초기화 | — |
| 18 | `backend/app/api/__init__.py` | 패키지 초기화 | — |
| 19 | `backend/app/agent/__init__.py` | 패키지 초기화 | — |
| 20 | `backend/app/core/internal_models.py` | Decimal 기반 dataclass, 정규 요청 | internal_contract.py |
| 21 | `backend/app/core/protocols.py` | Repository/Finance/LLM/Agent Protocol | internal_models |
| 22 | `backend/app/core/schemas.py` | 공통 Pydantic 모델 | 06_API_SPEC/API 계약서 |
| 23 | `backend/app/core/semantic_rules.py` | Pydantic 의미 검증 이관(저장소 파일 직접 읽기 의존 제거) | docs/contracts/semantic_rules.py |
| 24 | `backend/app/core/config.py` | 환경변수 및 공통 경로 관리 | — |
| 25 | `backend/app/core/errors.py` | 도메인 오류 타입 | 06_API_SPEC/API 계약서 |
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
| 36 | `backend/app/agent/service.py` | 실행 횟수·문맥 검증/반환·결과 조합 | tools, router, generator |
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

### Day 6
| 순서 | 파일 | 구현 점검 / 완료 기준 | 선행 계약·파일 |
|---:|---|---|---|
| 42 | `backend/app/core/internal_models.py`, `schemas.py`, `semantic_rules.py` | Median 및 Context 확장, 직렬화/의미 제약 대조 | 05·06 |
| 43 | `docs/contracts/`, `backend/tests/test_contract.py` | 계약 4.3.0·4개 추세 방향·참조 예제·부정 사례·실제 wire 일치 | 42 |
| 44 | `backend/app/core/english_finance.py`, `backend/app/agent/router.py`, `backend/tests/test_english_finance.py`, `test_router.py` | 명시 조건·영문 질의 및 후속 기간/검색 조건 해석; LLM/규칙 경로 동일 문맥 규칙 적용 | 42 |
| 45 | `backend/app/agent/service.py`, `backend/app/api/agent.py`, `backend/tests/test_agent.py`, `test_api.py` | 문맥 갱신·실패/독립 질문·직접 API와 Agent 결과 일치 | 44, C-18~19 |
| 46 | `backend/tests/test_performance.py`, `test_live_llm.py` | 전체 API 및 성능·실제 LLM 회귀(C 공동) | 45, B-15 |


## 협업 및 작업량 관리
- 각 담당 일자의 완료 기준은 해당 시험 및 인수인계 게이트 통과이다.
- 단일 소유자 원칙. 공통 schemas/API 계약은 D만 수정, A/B/C 합의 후 동일 PR에서 타입·fixture 갱신. 다른 역할 1명 이상 리뷰.
- CSV, SQLite(.db/-wal/-shm), 실제 키는 Git 제외. lockfile은 커밋. Day1 Python/Node/SDK·Ajv 버전 고정. 복사 fixture는 docs 원본과 동기화하고 자동 생성물은 직접 편집하지 않는다.
- Day3 게이트 미달이면 선택 기능(스파크라인, 선택 상세 팝업)과 CSS 디테일을 먼저 중단. 필수 근거 조회는 유지. 실데이터 또는 LLM 미확보는 SKIP, 완료로 표시하지 않는다.
- A는 공통 Table/Chart/AnalysisPanel을 재사용하고, B/C/D는 fake repo/finance로 계약 선행 테스트. Day4 이후 기존 범위 변경은 오류 수정만 허용. Day 6 확장 범위는 공동 합의 후 검증한다. v8.2의 복사·다운로드(F20)는 A의 추가 개발·검증 범위이며 B/C/D 신규 구현 배정이나 API 계약 변경은 없다.


Day 6 완료는 09의 필수 시험 결과와 미해결 항목을 A가 취합한 뒤 판단한다. 파일 존재나 참조 시험 통과만으로 실제 서비스 완료 처리하지 않는다.
