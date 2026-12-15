# CHANGELOG | 설계 개편 이력 및 검증

v8.2 · 2026-12-15 · A 책임 / 전원 검토

## v8.2 (2026-12-15) — 결과 복사·다운로드 명세 반영

- 기준: dev 커밋 `d096b71`. 탐색 현재 페이지, 상세 3기간 재무표, 비교 요약·차이·시계열, Agent 답변, 원문 근거의 복사·MD/CSV 다운로드와 추이 차트 PNG 복사·저장 기능 반영. Agent의 CSV는 검색·비교 표가 있는 경우에만 제공한다.
- `00_DIRECTORY_STRUCTURE.md`: `exportHelpers.ts`와 관련 페이지·컴포넌트의 책임 및 README용 `docs/images/` 반영. 기존 담당자별 작업 범위와 Git 규칙 유지.
- `01_SRS.md`: F20 추가 및 제외 범위·수용 기준 갱신. `07_UI_SPEC.md`: 대상별 출력 범위·형식·조건 명시. `08_DEVELOPMENT_PLAN.md`, `09_TEST_PLAN.md`: A의 Day 6 추가 개발 및 T13 검증 기준 반영.
- 문서 6개만 갱신. 기존 F01~F19·T01~T12, B/C/D의 구현 범위, 원천 CSV, DB 스키마, 내부 인터페이스 및 API 계약 4.3.0(7경로) 유지. 변경하지 않은 문서는 v8.1 그대로 사용한다.
- 검증: 첨부 문서와 dev 소스·커밋을 정적으로 대조. 실제 브라우저의 복사·다운로드, 권한 제한 및 신규 시험은 별도 확인 대상이며 이번 문서 변경에서 실행하지 않았다.

## v8.1 (2026-12-14) — 명세 정돈 및 추가 기능 검증 기준

- 00~09 문서를 요구사항·설계·데이터·DB·내부 계약·외부 API·UI·개발·시험 책임별로 정돈. 기존 요구사항 ID 및 7개 API 유지.
- 평균·중앙값·유효 표본 수, 기간 및 검색 조건 계승, 채팅방별 Context 저장·복원을 명세에 반영. 외부 API 계약 4.3.0(`medians` 선택 필드), 내부 참조 모델 및 합성 예제 갱신.
- 기본 Day 1~5 유지, Day 6 추가 개발 및 최종 검증 단계 정의. 기존 T12와 데이터·DB 회귀 기준 복원. UI 및 채팅방 지연 응답 처리 기준을 07·08·09에 명시.
- 원본 API 계약 및 참조 TypeScript의 추세 방향을 기존 데이터·내부 명세의 네 가지 값으로 통일하고 계약 시험을 보강. LLM/규칙 기반 문맥 처리의 동일 규칙을 명시. 팀 협의가 필요한 신규 문맥 기능은 범위에 추가하지 않음.
- 원천 CSV·DB 스키마·실제 서비스 소스 변경 없음.
- 패키지 검증: 계약 1,936회, 48개 응답/2,730회, 43개 부정 변이 및 하위 호환, 외화 3개, 내부 예제 AgentResponse 10개, TypeScript strict 및 Node 172회 통과. 문서 상대 파일 링크 확인. Ajv 런타임 및 실제 DB·HTTP·LLM·E2E·서비스 시험은 별도 수행.

## v8.0 (2026-12-11) — 후속 질문 지원

- Context에 last_period 및 last_search 추가; API 계약 4.2.0. 기존 필수 필드 및 7개 경로 유지.
- 후속 질문 관련 요구사항·설계·UI·담당·시험·타입·예시 동기화. 기존 앱/데이터/DB 변경 없음.
- 전체 대화 기록 및 마지막 지표 저장 제외. 기존 정리 및 리팩토링은 v8.1로 이관.
- 정적 확인: 계약 1,862회, 응답 48개/2,688회, 기존 부정 변이 32개 및 Context 6개, 외화 3개, Python 내부 예제 10개 Agent 응답, TypeScript strict 및 Node 166회 통과. Ajv 런타임 구조 검사와 실제 앱·DB·LLM 연속 질문 시험은 미실행.

## v7.5 (2026-12-09) — 보강 데이터셋 전환 및 시험 기준 갱신

- 운영 입력: `dart_financials_2025_enriched.csv`, 503,190행/21컬럼/2,791기업, SHA-256 `807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210`. 기존 CSV 별도 백업; 추가 보강 없음.
- 기존 KRX seed 유지: 2,772종목, 2,602기업/473,201행 exact match. 별도 조사 집합 2,601개와 구분하며 특정 종목 하드코딩 없음.
- 사용자 로컬 backend 커밋 `869e26d`: 6개 파일 변경. 신규 데이터 기준 및 시험 기대값 갱신. ETL/DB 정합성 확인 및 사용자 로컬 pytest 332 passed, 5 skipped, 1 warning (17.47초). skip 사유 별도 확인; UI/E2E/실제 LLM 전체 검증 완료로 간주하지 않음.
- 기존 API/wire, 내부 Protocol, DDL, 계산·검색·근거 ID 공식, 역할·일정 및 `UNIT_SCALE_UNVERIFIED` 유지. 최종 시험·검증 보고서는 ZIP에 포함하지 않음. 품질 보고서는 ETL 자동 생성 유지.

## v7.4 (2026-12-08) — KRX 갱신 정책 확정 및 Repository 구현 명세 보강

- 사용자 실호출로 12/4~7 양 시장 정상 목록, 12/8 오전 양 시장 빈 배열, 잘못된 키 HTTP 401 확인. 휴장일 달력 제외, 양 시장 빈 응답에 한해 날짜 탐색. 14일·요청 10초·수집 30초 예산(엄격한 wall-clock 상한 아님) 및 동일 요청 재시도 없음.
- 시장별 종목코드 추가·삭제 합계 5% 이상 차단, 변경 건수 로그, 기존 목록 보호 및 관리자 수동 예외 옵션. DB 전체 재구축 또는 스키마 변경 없음.
- 실제 공통 코드의 모델·Protocol·예외·설정·의존성 확인, 계정/기간 충돌 및 Evidence 인덱스 책임 명확화. 기수명 및 중복 조사 결과 DATA SPEC 13절 기록. 공통 계약/API/화면 구조 유지.
- 사용자 로컬 확인: Loader 19, KRX Loader 22, ETL 10, 총 51 PASS; 실제 DB 502,819행/2,791기업 및 초기 KRX 2,772종목/2,602 매칭 기업/472,900행, 5개 단위 표본, 재실행 유지. ACCOUNT_MAP/공통 경로 통합 후 회귀 통과. 외부 라이브러리 경고 1건.
- 아직 미구현/미검증: 양 시장 빈 응답 구분을 위한 로더 보강, listing_sync 및 CLI, Repository 및 실제 연동/성능. 정확한 당일 API 제공 시각·과거 일별 목록 변동 전수 미검증. 14일/30초/관리자 예외는 프로젝트 운영 결정안이며 D 기동 연동 검토 필요.
- ZIP은 문서 및 기존 참조 자산만 포함한다. 팀 소스 전체·CSV·DB·키 미포함. 기존 docs/contracts, docs/db 및 이미지 원본 유지. 기존 dev와 변경 문서만 비교 병합한다.

## v7.3 (2026-12-07) — SQLite 및 현재 상장기업 필터링
- 기준: 사용자 제공 v7.2 설계 ZIP. 실제 앱 파일은 원본 ZIP에 없음; 팀 dev 코드와의 병합/실제 구현은 별도.
- SQLite 5개 테이블 + 1 View, 원본 21 TEXT 컬럼 및 전체 행 보존. KRX 코스피·코스닥 seed/API 12개 필드와 exact stock code 매칭. 자동 스케줄러 없음; 시작 시 KST 하루 1회 성공 갱신, 서버 중지 후 수동 갱신/재시작. 기존 정상 목록 유지 정책. KRX_API_KEY는 서버 기동 및 수동 갱신 필수로 수정(미설정·공백 시 설정 오류로 중단); 최초 CSV 기반 DB 구축은 키 불필요. API/갱신 실패 시 마지막 정상 목록 유지.
- 기존 7개 HTTP API/38 wire 스키마/46 시나리오/공통 모델 및 Protocol 그대로. 9계정·6지표·3기간·금액 단위 정책 유지. 다년도·업종·테마·주가 도입 미정.
- B 중심 구현; D는 필수 KRX_API_KEY 설정 검증/기동 함수 호출, C/A는 기존 계약 및 회귀 확인. 건강 상태/검색 대상 수는 통화 필터 전 상장 매칭 기업 수.
- DB 명세·실행 가능한 참조 DDL/CSV 검증 스크립트 추가. 원본 CSV/DB/키/실제 앱 미포함. 참조 결과는 아래 v7.3 검증 기록 참조.

### v7.3 실행 검증 (참조 패키지)

| 시험 | 결과 |
|---|---|
| `docs/db/verify_db.py` 실제 원본/API seed | PASS: 원본 SHA-256 일치, 502,819행·2,791기업, KRX 2,772종목, 2,602기업·472,900행 매칭, 미매칭 170종목 |
| SQLite 참조 DDL | PASS: foreign_key_check, integrity_check, 예외 시 갱신 rollback |
| 홈페이지 CSV와 API 목록 | PASS: 코스피/코스닥 2,772개 종목코드 집합 일치, DART 제외 189개(코넥스 13/전체 목록 미존재 176) |
| `validate_contract.py` | PASS: 7 endpoint, 38 schema, 81 evidence, 1,794 정적 검사 |
| `validate_responses.py` | PASS: 46 시나리오, 33 조합, 2,516 정적 검사 |
| `validate_negative.py`, `validate_currency.py` | PASS: 32 변이, 3 통화 fixture |
| `internal_flow_example.py` | PASS: 기존 내부 전달 계약 합성 예제 |
| 실제 앱/운영 DB/운영 갱신 및 E2E | 미실행: 팀 소스 미포함, KRX 키 미사용; 휴장일·최신 데이터 제공 시각 및 급변 검증 기준은 B/D 구현 전 확인 필요 |

계약/fixture/참조 코드(기존 `docs/contracts` 전체)는 v7.2와 동일하다. 과거 이력의 Parquet 및 B 코드 포함 설명은 해당 버전의 기록이며 이번 ZIP의 구성 설명이 아니다.

## v7.2 (2026-12-07) — 통화·금액 단위 및 예외 처리 보강

기준: 팀원이 수정한 `validate_negative.py`(139행, UTF-8 명시)가 포함된 최신 사용자 제공 v7.1 ZIP. 사용자가 앞서 받은 B의 loader/test/mini 파일을 기준으로 B 코드 수정본 3개를 추가했다. Parquet, 기존 내부 Protocol/타입, HTTP 경로 및 38개 스키마 정의, 기존 46개 HTTP 시나리오와 81개 원본 mock Evidence는 유지한다. API 계약 JSON의 일부 응답 **예시**만 경고 정책에 맞춰 갱신했다(스키마 구조 동일).

| 변경 범위 | 내용 |
|---|---|
| README 및 00~08 문서 | 기본 통화 단위 ×1 표본 기반 정책, 역할, 표시/필터 변환, 경고 및 예외 시험 기준 |
| backend/app/data/loader.py | 기존 문자열 로드 유지, KRW/USD/CNY/JPY 정확 일치 allowlist |
| backend/tests/test_loader.py, fixtures/mini.csv | 기존 9개 시험 유지, 10개 추가; 기존 31행을 유지하고 CNY/JPY 18행 추가(49행, 6기업) |
| contracts/semantic_rules.py, examples/validator.ts | 검색의 모든 기간 통화 검사 및 단위 경고 전파 검사 |
| contracts/validate_negative.py | 팀원 포매팅/UTF-8 및 기존 17개 시험 유지, 통화 및 경고 관련 15개 추가 |
| contracts/api_contract.json, mock_examples.json, responses/ | 유효 분석 및 데이터 패널을 가진 Agent의 단위 경고 예시 동기화; 외부 스키마·타입 불변 |
| contracts/currency_examples.json, validate_currency.py | 신규: USD/CNY/JPY 독립 합성 검색·상세·근거 및 USD 비교 시험 |
| contracts/examples/currency_format.ts, test_examples.cjs | 정밀 문자열 표시/필터 변환 참조 및 회귀(실제 프론트 코드 미변경) |

### v7.2 실행 검증

| 시험 | 결과 |
|---|---|
| 실제 원본 CSV SHA-256 및 수정 로더 | PASS: 기존 해시 일치, 502,819×22, 2,791기업·4통화 분포 일치 |
| 금액 단위 표본 | 4통화 5개 기업의 매출액 대조 일치. DATA SPEC 11절에 행 ID와 출처 기록. 전수 단위 검증 아님 |
| B 로더 pytest | PASS: 19개 |
| validate_contract.py | PASS: 7 API, 38 스키마, 81 근거, 1,794회 정적 검사 |
| validate_responses.py | PASS: 46 응답, 33 상태 조합, 2,516회 정적 검사 |
| validate_negative.py | PASS: 32개(구조 16 + 의미 16) |
| validate_currency.py | PASS: 3개 독립 통화 사례, 각 3개 상세·81개 근거 및 USD 동일 통화 비교 |
| internal_flow_example.py | PASS: 합성 내부 전달 8개 사례 |
| TypeScript strict / Node | PASS: Node 164회 참조 검사. Ajv 구조 검증 미실행 |

### 적용 및 한계

- 전체 저장소를 덮어쓰지 않는다. 변경분 ZIP은 v7.1 대비 변경된 문서/계약 및 B 수정본만 포함한다. 현재 dev의 파일과 비교하고 팀원의 별도 수정은 병합한다. 원본 CSV, 다른 담당자의 앱, DB/Parquet 생성물은 포함하지 않는다.
- B의 금액은 ×1. 공시 단위 배율은 표본 대조에만 쓰며 CSV에 다시 곱하지 않는다. 전체 계정/기업 스케일 검증이 아니므로 UNIT_SCALE_UNVERIFIED를 유지하며 기본 통화 단위 적용을 가정으로 표시한다. 알려진 스케일 불일치는 ETL 실패 처리; CSV만으로 스케일을 자동 판별할 수 없다.
- 실제 최신 dev 코드, ETL/Repository, C/D 서비스, 실제 FastAPI·React·Ajv, LLM/성능/E2E는 미검증. 외화 합성 예제는 기존 고정 mock 경로의 검색 구현을 대신하지 않는다. 실제 앱에 참조 규칙을 이관하고 시험해야 한다.
- v7.1에서 D가 확정해야 했던 도구 결과/예외 타입은 그대로 미확정이다. 기존 팀 담당 및 5일 순서는 유지한다.

## v7.1 (2026-12-07) — 내부 연동 명세 보강

기능 및 외부 API 변경 없음. 기존 v7 및 사용자 제공 최신 02_DATA_SPEC.md를 기준으로 한다. D가 계약을 소유하며 담당 변경은 하지 않았다.

| 변경 경로 | 변경 사항 |
|---|---|
| README.md, 00_DIRECTORY_STRUCTURE.md | 08/참조 예제 안내, 기존 개발 저장소 선별 병합 |
| 01_SRS.md, 05_UI_SPEC.md | 버전 갱신; SRS에 내부 명세 참조 추가, 요구/UI 유지 |
| 02_DATA_SPEC.md | 사용자 Day1 CSV 검증 기록 반영, 문서 버전 갱신; 금액 단위 미검증 유지 |
| 03_SDS.md, 04_API_SPEC.md | 내부 명세 참조, 내부 AgentResponse 보완 명시; wire 유지 |
| 06_DEVELOPMENT_PLAN.md, 07_TEST_PLAN.md | 기존 순번·담당·시험 ID 유지, D의 문서/참조 예제 및 B/C/D 인수 기준 보강 |
| 08_INTERNAL_INTERFACE_SPEC.md | 신규: 호출 방향, 입력·반환, 필드별 타입/필수/제약, 예제, 오류·인수 기준 |
| contracts/examples/internal_contract.py | 기존 타입/Protocol 유지; AgentStatus 및 내부 AgentResponse 추가 (D 승인 필요) |
| contracts/examples/internal_flow_example.py | 신규: 기존 합성 fixture의 내부 객체 전달 예제 및 검사 |
| CHANGELOG.md | 변경 및 검증 기록 |

### v7.1 검증 결과
| 검사 | 결과 |
|---|---|
| validate_contract.py | PASS: 7 API, 38 wire 스키마, 81 근거, 1,794 정적 검사 |
| validate_responses.py | PASS: 46 응답, 33 상태 조합, 2,516 정적 검사 |
| validate_negative.py | PASS: 17 변이 거부 |
| TypeScript strict / Node 참조 검사 | PASS: 124 Node 검사; Ajv 구조 검사는 미실행 |
| 내부 전달 예제 | PASS: AccountBundle 27, DetailResult 45/15, SearchResult, CompareResult, AnalysisFacts, AgentResponse 8 사례 |
| 사용자 제공 B 코드 별도 임시 환경 검증 | PASS: loader pytest 9개, 매핑 12개 및 detail/SCE 제외 확인 |
| 원본 CSV | 사용자 실행 결과: SHA-256, 기본 통계, 502,819×22 로더 결과 확인; 이번 패키지 작업에서 원본 재실행은 하지 않음 |

### 남은 합의 및 적용 주의
- D: 내부 AgentResponse를 실제 구현과 대조해 승인하고 execute 반환 컨테이너 및 내부 예외 클래스 계약을 확정한다. 이는 wire 변경이 아니다.
- B/C: 금액 단위는 미검증, Repository/FinanceService 실제 연결 및 삼성전자 회귀는 별도 시험. B가 이미 구현한 파일은 ZIP에 넣지 않았다.
- 팀 최신 dev 체크아웃, 실제 FastAPI/React 앱, Ajv 런타임, LLM/성능/E2E는 이번 검증 대상이 아니다. 실제 구현을 완료했다고 간주하지 않는다.
- 이미 개발 중인 저장소에는 변경 문서와 신규 예제를 선별 반영하고 공통 참조 파일은 D와 합의한다. 기존 코드·다른 팀원의 문서 변경을 덮어쓰지 않는다.


## 1. v5 개편 범위 (이전 이력)
v4.1 ZIP(69개 파일, Markdown 13개)을 기준으로 한다. 기능 추가 없이 중복과 참조 흐름을 정리했다. 계약 파일과 참고 이미지의 내용은 보존한다.

| 기존 | v5 위치 | 변경 |
|---|---|---|
| README | README | 저장소 루트 기준 안내 및 필독 순서 |
| 01_SRS | 01_SRS | 요구사항·완료 조건 중심 |
| 05_DATA_PROFILE + 02_SDS 데이터/계산 + 01 수식 | 02_DATA_SPEC | 원본 조사, 계정 매핑, ETL, 계산 정책 한곳에 통합 |
| 02_SDS + 10_RESPONSE_IMPLEMENTATION | 03_SDS | 모듈 인터페이스와 반환/수신 코드 통합 |
| 06_API_CONTRACT + 09_RESPONSE_SPEC + 09A_RESPONSE_FIELD_REFERENCE | 04_API_SPEC | API별 요청·응답·필드·예외·테스트·45개 예시 연결 |
| 07_UI_SPEC | 05_UI_SPEC | 화면 및 UX 중심, 필드 상세는 API 명세 참조 |
| 03_FILE_STRUCTURE + 04_EXECUTION_PLAN 일정 | 06_DEVELOPMENT_PLAN | 파일별 소유권, 순서, 5일 게이트 및 인수인계 |
| 04_EXECUTION_PLAN 시험 | 07_TEST_PLAN | 추적 매트릭스·실행 명령·합격 및 결과 기록 |
| 08_REVIEW_REPORT + 11_V4_REVIEW_REPORT | CHANGELOG | 과거 변경·검증·남은 과제 요약 |

## 2. 이전 이력 (기존 보고서에 기록된 결과)
- v2 → v3: SDS 한국어화, 7개 API 및 38개 모델, 공통 오류, TypeScript, 정적 검사 1,655회, 합성 Evidence 81개. 검색 15개 값 및 2시리즈, 비교 첫 기업 기준 차이, 분석 대상/기간, 근거 raw_amount 명시. 삼성전자 문서값 6개 지표 재계산. 원본 CSV/실제 앱은 미검증.
- v3 → v4: wire 계약 유지, 45개 완전한 응답 fixture 및 33개 endpoint/status 조합, 응답 수신 코드와 상태별 UI 가이드. 정적 검사 1,730회 및 2,350회, TypeScript strict 통과 기록. 422 예시는 API별 입력 위치에 맞게 수정.
- v4 → v4.1: 응답 가이드와 필드 사전을 분리하여 가독성 개선. v5에서는 두 문서를 별도 유지하지 않고 API 계약과 통합했다.

## 3. v5 설계 결정 (이전 이력)
- ZIP 배치를 실제 저장소 구조로 변경: README는 루트, 문서 및 계약·참고자료는 docs/ 아래. 문서 버전 v5.0, OpenAPI 버전 4.0.0 유지.
- C의 `backend/tests/test_service.py`를 신규 개발 작업으로 명시했다(실제 구현 파일 미포함). 상세 결과의 45개 값, 시리즈, 근거 및 결측 회귀 검증을 담당한다. A/D 파일 작성 시점 표현을 맞췄다.
- 기존 비교 기준(첫 기업), 내부 Decimal 50자리, 페이지 초과 시 첫 페이지 안내, 일부 근거 조회 실패 시 나머지 유지, 런타임 검증기 주입 방식은 유지한다. 팀 Day1 합의 대상.
- Python/Node/라이브러리 실제 설치 버전, LLM 공급자/모델/키, runtime schema validator 구현 방식은 아직 결정하지 않았다.
- 4인 5일 일정은 팀 역량과 실제 환경에 따라 달라진다. Day3 연동 미달 시 선택 기능부터 중단하며 필수 기능 미완료를 성공으로 기록하지 않는다.

## 4. v5 검증 결과
| 검사 | 결과 |
|---|---|
| validate_contract.py | PASS — 1,730 정적 검사 호출, 7 API / 38 스키마 / 81 근거 |
| validate_responses.py | PASS — 2,350 정적 검사 호출, 45 시나리오 / 33 조합 |
| TypeScript 수신 참조 코드 | PASS — tsc strict/noEmit |
| 문서 객체 필드명 대조 | PASS — 21개 모델 / 106개 필드 및 4개 POST 요청의 필드·필수 여부 |
| 7개 정상 응답 발췌 / 4개 POST 요청 | PASS — 전체 fixture와 값 일치 |
| 45개 시나리오 참조 | PASS — 누락 없음 |
| 상대 링크/앵커 | PASS — 133개 참조 검사 |
| 파일별 소유권 및 시험 파일명 | PASS — 91개 경로 중복 없음, 20개 시험 파일 소유권 확인 |
| 기존 contracts 및 references | PASS — 56개 파일 바이트 동일 |
| 삼성전자 6개 지표 | PASS — 문서 기록값으로 재계산: 13.07, 13.55, 29.94, 232.76, 10.88, 10.78% |

1,730 및 2,350은 기존 스크립트의 정적 검사 호출 횟수이며 독립 테스트 수나 실제 API 요청 횟수가 아니다. 검사 범위가 일부 겹친다. 추가 문서 검사는 필드명/필수 여부, 예시, 링크, 소유권 중심이며 모든 자연어 문장의 완전한 의미 검증을 보장하지 않는다.

## 5. v5 남은 검증 (v6에도 해당)
원본 CSV 해시·전수 ETL 및 DART 원문 대조, 실제 API/React·E2E, 실제 LLM·성능, 팀 환경 설치 재현은 미실행. 금액 단위 스케일과 실제 결산기간도 미확인이다. OpenAPI 전체 규격의 별도 공식 검증은 하지 않았다. 구현 후 TEST PLAN의 조건으로 시험 결과를 기록한다.

## 6. v6 수정 사항 (이번 버전)
| 대상 | 변경 | 책임 |
|---|---|---|
| 명칭 | `docs/contracts/openapi.json` → `docs/contracts/api_contract.json`; API 계약서로 통일, FastAPI `/openapi.json` URL/표준 키 유지 | D |
| API | 7개 경로, 38개 모델, 기존 정상 구조 및 45개 응답 유지; 계약 버전 4.1.0, 부정 입력·응답 제약 강화 | D |
| DATA/SDS | Decimal 내부 모델·Protocol, DI, QueryPlan, 구조화된 LLM 출력, 기간/중복/정밀도/근거 ID/단위 기준 구체화 | B/C/D |
| UI | 검증기, Mock fetch, ID별 근거, 요청 취소·응답 동일성, 공통 컴포넌트 및 상태 관리 | A/D |
| 일정 | Day1 health/React mock, Day2 검색·상세·근거, Day3 전체 연결. 누락 파일과 담당자 추가 | A/D |
| 테스트 | 구조·의미 부정 사례 17개 및 Node 참조 시험 추가 | 전원 |

## 7. v6 실제 정적/참조 검증 결과
| 시험 | 결과 |
|---|---|
| validate_contract.py | PASS — 1,730 정적 검사, 7 경로/38 스키마/81 합성 근거 |
| validate_responses.py | PASS — 2,369 정적 검사, 45 응답/33 HTTP 조합 |
| validate_negative.py | PASS — 17개 변이: 구조 11개, 의미 6개 |
| TypeScript strict | PASS — 수신 코드, Mock fetch, 검증기 |
| Node 참조 시험 | PASS — 120개 검사(의미, Mock, client; 81개 근거 ID 포함) |
| Python 내부 계약 참조 | PASS — 구문 컴파일 |
| 기존 응답 fixture/manifest/mock/참고 이미지 | PASS — 51개 파일 바이트 동일 |
| JSON 파싱 및 문서 상대 링크/앵커 | PASS — 151개 링크/앵커 |
| API 필드 및 required | PASS — 38개 모델의 기존 필드/필수 여부 보존 |

검사 호출 횟수는 독립 시험 수가 아니며 일부 중복된다. API 계약서의 JSON Schema를 Python jsonschema로 확인했고 전체 OpenAPI 규격 전용 검증기는 미설치로 미실행했다. Node에서 Ajv 실제 설치 및 구조 검증은 미실행(컴파일러 주입 부분은 참조 시험). 실제 FastAPI, React 앱, ETL, LLM, 성능 시험은 소스 앱 및 원본 CSV가 없으므로 미실행이다. 팀은 Day1 설치 환경과 원본의 단위/기수, 데이터 가정, LLM 공급자 및 키를 확정해야 한다. 검증되지 않은 원본 금액은 원문 수치 참고용으로만 표시한다. v6는 실행 가능한 앱이 아니라 설계 및 계약 참조 패키지다.

## v7 — 개발자 접근성 및 초기 목록
- 첨부 예시의 트리·파일별 소유권 형식을 채택하되 기존 React/FastAPI/Parquet 설계를 유지. `00_DIRECTORY_STRUCTURE.md` 추가. 구현 예정 파일과 제공 파일 구분.
- `06_DEVELOPMENT_PLAN.md`, `07_TEST_PLAN.md`를 A~D별 Day/구현 순서/시험 파일 기준으로 재편. 기존 파일 작업과 T01~T11 추적 ID 유지, `ExplorePage.test.tsx` 추가 계획.
- 기존 검색 API에 JSON `{}`를 전송하는 초기 목록 동작 명시. 별도 GET은 추가하지 않음. 기본 KRW/당기/매출 내림차순/20개. 초기 응답 `search_initial_200.json` 및 Mock 분기·회귀 시험 추가. 기존 45개 응답 유지.
- 계약 JSON 및 wire 타입은 변경하지 않음(4.1.0 유지). 기존 API 경로 7개, 모델 38개, 근거 81개, HTTP 상태 조합 33개.
- 검증: 계약 1,794회, 응답 46개/2,516회, 비정상 17개, TypeScript strict 및 Node 124회 통과. 검사 호출 횟수는 독립 시험 수가 아니다.
- 원본 CSV, 실제 FastAPI/React 앱, 실제 Ajv 및 LLM·성능 검증은 미실행. 초기 Mock은 합성 기업 3개의 고정 예시이며 검색 계산을 대신하지 않는다.
