# FinSight AI | 프로젝트 디렉토리 구조 및 파일별 담당표

v7.5 · React + FastAPI · 4인 / 5일

첨부 예시의 형식(트리 + 파일별 담당 및 설명)을 적용했다. 예시의 PostgreSQL/RAG/정적 UI 구조를 가져오지 않고 기존 React + FastAPI 설계를 유지하고 SQLite 및 상장 필터를 추가한다. **제공**은 설계 ZIP에 실제 포함된 파일, **구현**은 개발자가 작성할 예정 파일, **원본/생성물**은 별도 복사 또는 자동 생성 대상이다. `*`는 동일 담당의 파일 묶음이다.

## 1. 전체 저장소 구조
```text
finsight/
├── .gitignore  # [A · 구현] CSV/SQLite/.env/node_modules 제외
├── README.md  # [A · 제공] 킥오프·읽는 순서
├── backend/
│   ├── .env.example  # [D · 구현] 환경변수 설정 예시
│   ├── pytest.ini  # [D · 구현] pytest 경로·마커 설정
│   ├── requirements.txt  # [D · 구현] Python 의존성 고정(requests 추가, sqlite3 표준 라이브러리)
│   ├── app/
│   │   ├── __init__.py  # [D · 구현] 패키지 초기화
│   │   ├── main.py  # [D · 구현] Day1 health·오류 handler·준비 상태, Day2 routes, Day3 lifespan 통합(B 준비 함수 호출)
│   │   ├── agent/
│   │   │   ├── __init__.py  # [D · 구현] 패키지 초기화
│   │   │   ├── router.py  # [D · 구현] 질문→검증 QueryPlan
│   │   │   ├── service.py  # [D · 구현] 실행 횟수/문맥/결과 조합
│   │   │   └── tools.py  # [D · 구현] 허용 도구 디스패치
│   │   ├── api/
│   │   │   ├── __init__.py  # [D · 구현] 패키지 초기화
│   │   │   ├── agent.py  # [D · 구현] Agent route
│   │   │   ├── analysis.py  # [D · 구현] 비교·AI 분석 routes
│   │   │   ├── companies.py  # [D · 구현] 탐색·상세·근거 routes / 최초 POST {} 처리
│   │   │   └── deps.py  # [D · 구현] 의존성 주입 및 테스트 override
│   │   ├── core/
│   │   │   ├── __init__.py  # [D · 구현] 패키지 초기화
│   │   │   ├── config.py  # [D · 구현] 환경변수 및 공통 경로 관리
│   │   │   ├── errors.py  # [D · 구현] 도메인 오류 타입
│   │   │   ├── internal_models.py  # [D · 구현] Decimal 기반 dataclass, 정규 요청
│   │   │   ├── protocols.py  # [D · 구현] Repository/Finance/LLM/Agent Protocol
│   │   │   ├── schemas.py  # [D · 구현] 공통 Pydantic 모델
│   │   │   └── semantic_rules.py  # [D · 구현] Pydantic 의미 검증 이관(저장소 파일 직접 읽기 의존 제거)
│   │   ├── data/
│   │   │   ├── __init__.py  # [B · 구현] 패키지 초기화
│   │   │   ├── account_map.py  # [B · 구현] 9개 표준 계정 및 exact allowlist
│   │   │   ├── database.py  # [B · 구현] SQLite 연결/트랜잭션/검증
│   │   │   ├── schema.sql  # [B · 구현] DB DDL (docs/db/schema.sql 참조)
│   │   │   ├── etl.py  # [B · 구현] SQLite 초기 적재·품질 보고서
│   │   │   ├── krx_loader.py  # [B · 구현] CSV/API 정규화·검증
│   │   │   ├── listing_sync.py  # [B · 구현] 상장 목록 비교·급변 방지·원자적 갱신
│   │   │   ├── loader.py  # [B · 구현] CSV 문자열 읽기·검증
│   │   │   └── repository.py  # [B · 구현] 기업 조회·근거·중복 처리
│   │   ├── finance/
│   │   │   ├── __init__.py  # [C · 구현] 패키지 초기화
│   │   │   ├── comparison.py  # [C · 구현] 동일 기준 2~5개 비교
│   │   │   ├── metrics.py  # [C · 구현] Decimal 비율·증감 계산
│   │   │   ├── screening.py  # [C · 구현] 사전 계산 인덱스·필터·정렬·페이지 / 초기 무필터 목록·안정 정렬
│   │   │   ├── service.py  # [C · 구현] 상세 조회 및 차트
│   │   │   └── trends.py  # [C · 구현] 엄격한 3기간 변화·시계열
│   │   └── llm/
│   │       ├── __init__.py  # [C · 구현] 패키지 초기화
│   │       ├── client.py  # [C · 구현] SDK 어댑터·시간 제한
│   │       ├── generator.py  # [C · 구현] claim 검증·fallback
│   │       └── prompts.py  # [C · 구현] 분석용 근거 제한 프롬프트
│   ├── scripts/
│   │   ├── init_db.py  # [B · 구현] 최초 DB 구축 CLI
│   │   └── sync_krx.py  # [B · 구현] 서버 중지 후 수동 갱신 CLI
│   └── tests/
│       ├── conftest.py  # [D · 구현] fake repo/generator fixture
│       ├── test_agent.py  # [D · 구현] mock tool/LLM, timeout, injection
│       ├── test_api.py  # [D · 구현] HTTP 및 응답 계약 / 초기 무필터 목록 회귀
│       ├── test_comparison.py  # [C · 구현] 통화/FS/기간 차단·N/A
│       ├── test_contract.py  # [D · 구현] FastAPI 자동 생성 명세 및 wire 예시 대조
│       ├── test_krx_loader.py  # [B · 구현] CSV/API 및 시장별 응답 검증
│       ├── test_listing_sync.py  # [B · 구현] 성공/실패/원자성/하루 1회
│       ├── test_etl.py  # [B · 구현] 행 보존·원자적 저장
│       ├── test_generator.py  # [C · 구현] 환각/실패/근거 ID 검증
│       ├── test_live_llm.py  # [C · 구현] 실제 질문 5건, 키 필요
│       ├── test_loader.py  # [B · 구현] 문자열 코드, 컬럼, 결측
│       ├── test_metrics.py  # [C · 구현] 분모 0, 음수, ROE, 정밀도
│       ├── test_performance.py  # [D · 구현] warm p95 측정
│       ├── test_real_data.py  # [B · 구현] 삼성전자 기준 회귀(C 검토)
│       ├── test_repository.py  # [B · 구현] 충돌/IS-CIS/근거/기간
│       ├── test_router.py  # [D · 구현] 의도/조건/금지 입력
│       ├── test_screening.py  # [C · 구현] AND/결측 카운트/정렬/경계 / 초기 무필터 목록·안정 정렬
│       ├── test_service.py  # [C · 구현] 45개 값·15개 시리즈·근거·누락 상태
│       ├── test_trends.py  # [C · 구현] 동일값/결측/부호/기간
│       └── fixtures/
│           ├── krx_mini.csv  # [B · 구현] 상장/미매칭/영문코드/GLOBAL 합성 fixture; KONEX는 테스트 변형
│           └── mini.csv  # [B · 구현] 합성 원본 21컬럼 및 예외
├── data/
│   ├── processed/
│   │   ├── finsight.db  # [B · 생성물] SQLite 데이터베이스 (자동 생성)
│   │   └── quality_report.json  # [B · 생성물] 품질 보고서 (자동 생성)
│   └── raw/
│       ├── krx_listings_20261204.csv  # [B · 원본] API seed (Git 제외)
│       └── dart_financials_2025_enriched.csv  # [B · 원본] 원본 복사 (Git 제외)
├── docs/
│   ├── 00_DIRECTORY_STRUCTURE.md  # [A · 제공] 전체 파일 트리와 소유권
│   ├── 01_SRS.md  # [A · 제공] 범위 및 수용 기준
│   ├── 02_DATA_SPEC.md  # [B · 제공] 데이터·계산 기준 (C 검토)
│   ├── 03_SDS.md  # [D · 제공] 내부 인터페이스 (B/C/A 검토)
│   ├── 04_API_SPEC.md  # [D · 제공] 통합 요청·응답·예외 (A/B/C 검토)
│   ├── 05_UI_SPEC.md  # [A · 제공] 4개 화면 설계
│   ├── 06_DEVELOPMENT_PLAN.md  # [A · 제공] 파일 소유권·일정
│   ├── 07_TEST_PLAN.md  # [A · 제공] 시험 기준 (B/C/D 검토)
│   ├── 08_INTERNAL_INTERFACE_SPEC.md  # [D · 제공] 내부 함수·스키마·인수인계 (B/C 검토, A 승인)
│   ├── 09_DATABASE_SPEC.md  # [B · 제공] ERD·DDL·갱신 정책
│   ├── db/
│   │   ├── schema.sql  # [B · 제공] 실행 가능한 참조 DDL
│   │   └── verify_db.py  # [B · 제공] 실제 CSV 적재/매칭 검증 (앱 아님)
│   ├── CHANGELOG.md  # [A · 제공] 변경 이력·검증 및 한계
│   ├── contracts/
│   │   ├── api_contract.json  # [D · 제공] OpenAPI 3.1 형식 설계 계약
│   │   ├── mock_examples.json  # [D · 제공] 전체 합성 응답·오류 예시
│   │   ├── response_scenarios.json  # [D · 제공] 46개 응답 시험 시나리오
│   │   ├── currency_examples.json  # [D · 제공] 외화 독립 합성 예제
│   │   ├── validate_currency.py  # [D · 제공] 외화 계약 시험
│   │   ├── semantic_rules.py  # [D · 제공] 공통 의미 검증 참조
│   │   ├── types.ts  # [D · 제공] 프론트 wire 타입 원본
│   │   ├── validate_contract.py  # [D · 제공] 정적 계약 검증
│   │   ├── validate_negative.py  # [D · 제공] 32개 변이 검증
│   │   ├── validate_responses.py  # [D · 제공] 응답 계약 검증
│   │   ├── examples/
│   │   │   ├── internal_contract.py  # [D · 제공] 내부 모델/Protocol 참조
│   │   │   ├── internal_flow_example.py  # [D · 제공] 합성 내부 전달 예제 및 검사
│   │   │   ├── mock_fetch.ts  # [A · 제공] HTTP mock·ID 조회
│   │   │   ├── response_client.ts  # [A · 제공] 수신/매핑 참조 코드
│   │   │   ├── test_examples.cjs  # [A · 제공] Node 참조 코드 회귀
│   │   │   ├── currency_format.ts  # [A · 제공] 정밀 표시·필터 변환 참조
│   │   │   └── validator.ts  # [A · 제공] 구조 검증 어댑터·의미 규칙
│   │   └── responses/
│   │       └── *.json  # [D · 제공] 전체 HTTP 응답 본문 46개
│   └── references/
│       └── *.webp  # [A · 제공] 제공 UI 이미지 4개
├── reports/  # [전원 · 별도 관리] 담당자별 최종 시험·검증 보고서 (ZIP 제외)
│   └── <담당자별 디렉토리>/
└── frontend/
    ├── index.html  # [A · 구현] SPA entry
    ├── package-lock.json  # [A · 생성물] npm 설치 재현
    ├── package.json  # [A · 구현] Vite 및 UI/test 의존성
    ├── playwright.config.ts  # [A · 구현] E2E 서버·실행 설정
    ├── tsconfig.json  # [A · 구현] TypeScript 설정
    ├── vite.config.ts  # [A · 구현] proxy, Tailwind, Vitest 설정
    ├── e2e/
    │   └── platform.spec.ts  # [A · 구현] 탐색→상세→비교→Agent
    └── src/
        ├── App.tsx  # [A · 구현] 라우팅 및 선택 상태
        ├── main.tsx  # [A · 구현] React 진입
        ├── styles.css  # [A · 구현] Tailwind 및 테마
        ├── api/
        │   ├── client.ts  # [A · 구현] fetch/abort/error
        │   ├── mock.ts  # [A · 구현] 개발용 fixture 응답 어댑터
        │   ├── types.ts  # [A · 구현] TypeScript wire 타입
        │   ├── validator.ts  # [A · 구현] Ajv 2020-12 + 의미 검증
        │   └── fixtures/
        │       ├── api_contract.json  # [A · 구현] 필요 시 동기화 복사
        │       ├── mock_examples.json  # [A · 구현] 필요 시 복사본, 자동 검증 원본은 docs
        │       └── response_scenarios.json  # [A · 구현] 필요 시 동기화 복사
        ├── components/
        │   ├── AnalysisPanel.tsx  # [A · 구현] 분석 모드/한계/근거
        │   ├── CompanySelector.tsx  # [A · 구현] 기업 선택
        │   ├── EvidenceModal.tsx  # [A · 구현] 필수 근거 조회
        │   ├── FilterPanel.tsx  # [A · 구현] 수치 조건 및 기간
        │   ├── FinanceTable.tsx  # [A · 구현] 정밀 문자열·N/A·근거
        │   ├── Layout.tsx  # [A · 구현] 상단 내비게이션·공통 레이아웃
        │   ├── MetricCard.tsx  # [A · 구현] 수치 카드·근거
        │   ├── RequestState.tsx  # [A · 구현] 상태 공통 UI
        │   └── TrendChart.tsx  # [A · 구현] Recharts, 기간/통화 라벨
        ├── hooks/
        │   └── useApi.ts  # [A · 구현] Abort/stale/state
        ├── pages/
        │   ├── AgentPage.tsx  # [A · 구현] 채팅·응답 렌더
        │   ├── ComparePage.tsx  # [A · 구현] 2~5개 비교·분석
        │   ├── DetailPage.tsx  # [A · 구현] 기업 상세·근거
        │   └── ExplorePage.tsx  # [A · 구현] 검색·정렬·페이지·선택 / 최초 무조건 검색·페이지 재조회
        ├── tests/
        │   ├── ExplorePage.test.tsx  # [A · 구현] 초기 요청 {}, 재시도·페이지·필터·취소
        │   ├── FinanceTable.test.tsx  # [A · 구현] null/정밀 숫자/근거
        │   ├── client.test.ts  # [A · 구현] HTTP 실패/abort/응답
        │   ├── pages.test.tsx  # [A · 구현] 검색 상태/비교 제약/Agent 오류
        │   └── setup.ts  # [A · 구현] Vitest 초기화
        └── utils/
            └── formatters.ts  # [A · 구현] 수치·단위 표시
```

## 2. 담당자별 작업 범위
| 담당 | 소유 경로 | Reviewer | 완료 목표 |
|---|---|---|---|
| A · PM/Frontend | frontend 전체, README/기획/UI/일정/시험 문서 | D/C | D1 mock·초기 진입, D2 탐색/상세, D3 비교/Agent, D4 E2E, D5 발표 |
| B · Data | data, backend/app/data, backend/scripts, 데이터 fixture·테스트, docs/09_DATABASE_SPEC.md·docs/db | C | D1 loader, D2 ETL/repo, D3 실데이터 |
| C · AI | backend/app/finance, backend/app/llm, 계산·LLM 테스트 | B/D | D1 metrics, D2 조회·검색·비교, D3 generator, D4 LLM 평가 |
| D · Agent/Backend | backend/app/core·api·agent·main, 계약 원본·08 내부 명세와 API/Agent 테스트 | A/C | D1 계약/health, D2 목록·상세·근거, D3 통합, D4 성능 |

`docs/contracts/examples/`는 A의 TypeScript 참조 파일과 D의 Python 참조 파일로 소유권을 나눈다. 전체 구현 순서는 [DEVELOPMENT PLAN](06_DEVELOPMENT_PLAN.md), 테스트 순서는 [TEST PLAN](07_TEST_PLAN.md).

## 3. Git 충돌 방지
각 파일의 단일 소유자가 변경한다. 다른 담당의 파일은 직접 수정하지 말고 소유자에게 요청한다. Day1 공통 계약 먼저 병합, 변경 시 D가 계약·타입·fixture를 같은 PR에서 갱신하고 A/B/C 확인. CSV·SQLite(.db/-wal/-shm)·키는 커밋하지 않는다.

v7.5 ZIP은 설계·계약·참조 DDL/검증 스크립트만 포함한다. 기존 v7.2 ZIP에 실제 앱 파일이 없었던 것과 동일하게 팀 저장소 코드를 포함하거나 덮어쓰지 않는다. 현재 저장소에서 변경본만 선별 반영한다.
