# INTERNAL INTERFACE SPEC | 백엔드 모듈 간 인터페이스 및 스키마

v8.0 · 2026-12-11 · D 계약 책임 / B·C 구현 및 검토 / A 승인

**읽는 방법:** 담당 구간의 호출 표 → 해당 객체 필드 사전 → 예시 → 인수 기준 순으로 확인한다. 본 문서는 기존 v7 계약을 개발자가 쉽게 사용할 수 있도록 통합 설명한다. 기존 함수 시그니처와 외부 API는 유지하며, SDS에 이름만 있던 내부 `AgentResponse`는 v7.1 참조 코드에 추가했다. 팀 승인 및 실제 앱 이관은 별도다.

## 1. 기준 파일 및 책임

| 기준 | 위치 | 관리 범위 |
|---|---|---|
| 내부 타입 원본 | [internal_contract.py](contracts/examples/internal_contract.py) | D: 공통 Python 타입·Protocol |
| 시스템 설계 | [03_SDS.md](03_SDS.md) | D: 의존 방향, 구성, 도구 및 deadline |
| 데이터·계산 | [02_DATA_SPEC.md](02_DATA_SPEC.md) | B/C: 원본, 계정, 기간, 결측, 수식 |
| 외부 wire | [api_contract.json](contracts/api_contract.json), [04_API_SPEC.md](04_API_SPEC.md) | D: HTTP 요청·응답·오류 |
| 프론트 타입 | [types.ts](contracts/types.ts) | A/D: JSON 수신 타입 |
| 구현·시험 | [06_DEVELOPMENT_PLAN.md](06_DEVELOPMENT_PLAN.md), [07_TEST_PLAN.md](07_TEST_PLAN.md) | 전원 |

실제 앱에서는 `backend/app/core/internal_models.py`에 타입 별칭·dataclass·TypedDict를, `backend/app/core/protocols.py`에 Protocol을 이관한다. HTTP Pydantic 모델은 `backend/app/core/schemas.py`에 별도 정의한다. B/C/D는 공통 타입을 import하며 각 모듈에서 같은 이름의 타입을 다시 만들지 않는다. 내부 타입과 HTTP 타입 이름이 겹치면 import alias로 구분한다. 이 ZIP은 설계 패키지이므로 실제 앱 파일을 덮어쓰지 않는다.

```mermaid
flowchart TD
  A[React A] -->|HTTP JSON| API[FastAPI D]
  API -->|정규 요청| F[FinanceService C]
  API --> AG[AgentService D]
  AG -->|계획과 도구 실행| F
  AG -->|AnalysisFacts| G[ReportGenerator C]
  API --> G
  F -->|corp_code| R[DataRepository B]
  AG -->|resolve 및 기업 확인| R
  API -->|근거 조회| R
  R --> P[SQLite]
  G --> L[LLMClient C]
  AG --> L
```

화살표는 호출 방향이다. 반환은 역방향으로 전달된다. 수동 검색·상세·비교는 LLM을 호출하지 않는다. 내부는 함수 호출(Python 객체), 프론트 경계만 HTTP/JSON이다.

## 2. 누가 누구에게 무엇을 전달하는가

### B 제공: 데이터 조회 (C/D 호출)

구현: `backend/app/data/repository.py` (`SQLiteRepository`), 계약: `DataRepository`.

| 호출자 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| D | `resolve(query: str)` | `list[CompanyRef]` | 상장 매칭 집합 내 코드 정확 일치 우선, 이름 정확 일치 후 부분 일치; 0건 또는 복수 후보 가능 |
| C/D | `get_company(corp_code: str)` | `CompanyRef` | 미존재 또는 상장 필터 제외 COMPANY_NOT_FOUND |
| C | `get_accounts(corp_code: str)` | `AccountBundle` | 9계정×3기간 27개; 미존재 또는 상장 필터 제외 COMPANY_NOT_FOUND |
| C | `list_companies()` | `list[CompanyRef]` | corp_code 오름차순, 상장 매칭 기업 전체 |
| D | `get_evidence(evidence_id: str)` | `Evidence` | 미존재 또는 상장 필터 제외 EVIDENCE_NOT_FOUND |

B의 현재 코드: `loader.py`의 `load_csv(path: str | Path) -> pd.DataFrame`(21개 문자열 컬럼 + `source_row_id`), `sha256_file(path: str | Path) -> str`; `account_map.py`의 `ACCOUNT_MAP`, `ACCOUNT_LOOKUP`, `match_account(sj_div: str, account_id: str, account_detail: str) -> str | None`. 이들은 B 모듈 내부 보조 함수이며 C는 직접 CSV/SQLite를 읽거나 매핑을 재구현하지 않는다. Day2 Repository가 공통 모델로 변환한다. 현재 로더의 ValueError는 ETL/준비 실패 경계에서 처리하고 HTTP 객체를 B에서 생성하지 않는다.

### C 제공: 재무 계산·검색·비교 및 AI 해석 (D 호출)

| 구현 파일 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| `finance/service.py` | `detail(corp_code: str)` | `DetailResult` | 27계정, 18지표, 15시리즈 |
| `finance/screening.py` | `build_index(repository)` | `ScreenIndex` | 기동 시 1회, 기업코드 순서; SDS 함수이며 Protocol 메서드 아님 |
| `finance/screening.py` / service | `screen(request: SearchRequest)` | `SearchResult` | 정규 요청, 15값/2시리즈/6평균, 전체 집합 기준 |
| `finance/comparison.py` / service | `compare(request: CompareRequest)` | `CompareResult` | 첫 기업 기준, 동일 비교 기준, (n−1)×15 차이 |
| `llm/generator.py` | `generate(result: AnalysisFacts, question: str, period: Period, deadline: float)` | `AnalysisResult` | 검증된 사실만; llm/fallback/unavailable |
| `llm/client.py` | `complete_json(messages: list[dict[str, str]], schema: dict, deadline: float)` | `dict` | C/D 공용 SDK 어댑터; 구조화 응답 및 timeout 처리 |

`FinanceService`는 detail/screen/compare, `ReportGenerator`는 generate, `LLMClient`는 complete_json 계약을 갖는다. 계산은 Decimal, 표시 반올림은 wire 경계에서 수행한다. D는 B에서 직접 계산 데이터를 가져와 별도 재무 수식을 만들지 않는다.

### D 제공: 질문 계획·도구·Agent·HTTP 경계

| 구현 파일 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| `agent/router.py` | `plan(question: str, context: Context, deadline: float)` | `QueryPlan` | AgentPlanner Protocol, 검증된 계획만 READY |
| `agent/tools.py` | `execute(plan, deadline)` | 허용 도구 결과 | SDS 정의; 구체 반환 컨테이너 타입은 D 확정 필요 (§8) |
| `agent/service.py` | `run(request: AgentRequest)` | `AgentResponse` | SDS 정의, v7.1 내부 참조 모델 보완 |
| `api/companies.py` 등 | HTTP 요청 → 정규 입력 | Pydantic 응답 | [API SPEC](04_API_SPEC.md) 기준 7개 API 유지 |

`main.py` lifespan에서 필수 KRX_API_KEY 검증(미설정·공백 시 기동 중단) → prepare_repository(갱신 포함) → index → finance → generator → agent를 구성하고 `app.state`/`api/deps.py`를 통해 주입한다. D의 `conftest.py`는 fake repo/generator를 제공한다. 동일 deadline은 `time.monotonic()+45`이며 개별 모델 호출 최대 20초, 요청 전체 재시도 최대 1회, 상위 도구 최대 4회. 구체 예외와 정책은 SDS 4·10절을 따른다.

## 3. 공통 스칼라와 상태

- **`Period`**: `Literal['two_back', 'previous', 'current']`
- **`AccountKey`**: `Literal['assets', 'liabilities', 'equity', 'current_assets', 'current_liabilities', 'revenue', 'operating_income', 'net_income', 'operating_cash_flow']`
- **`MetricKey`**: `Literal['operating_margin', 'net_margin', 'debt_ratio', 'current_ratio', 'revenue_growth', 'roe']`
- **`Key`**: `AccountKey | MetricKey`
- **`Currency`**: `Literal['KRW', 'USD', 'CNY', 'JPY']`
- **`FsDiv`**: `Literal['CFS', 'OFS']`
- **`Status`**: `Literal['OK', 'MISSING_ACCOUNT', 'MISSING_AMOUNT', 'INVALID_AMOUNT', 'AMBIGUOUS_ACCOUNT', 'INVALID_DENOMINATOR', 'PERIOD_MISMATCH', 'UNAVAILABLE_PERIOD']`
- **`Intent`**: `Literal['SEARCH', 'DETAIL', 'COMPARE', 'ANALYZE', 'UNSUPPORTED']`
- **`AgentStatus`**: `Literal['OK', 'PARTIAL', 'NEED_CLARIFICATION', 'UNSUPPORTED']`

- `str` 코드: 기업코드 8자리 숫자, 종목코드 6자리 숫자/대문자, 공시번호 14자리 숫자. 앞자리 0 보존.
- `Decimal`: 계산 정밀도 50자리, float 금지. `None`은 결측/오류, 0은 유효값. 비율/pp는 HTTP 변환에서 소수 2자리 ROUND_HALF_UP, 금액은 기본 통화 단위 ×1 가정 및 `format(value, "f")`; 음의 0 정규화. wire 숫자 문자열 최대 128자.
- 기간 순서: `two_back → previous → current`. 사업연도와 기간 슬롯은 동일 개념이 아니다. 원본 기수명을 유지한다.
- 계정/지표 순서는 위 AccountKey/MetricKey 순서. `AccountBundle.accounts`는 계정별 3기간을 순서대로 27개 모두 포함한다.
- `Status`는 개별 Value 상태, `AgentStatus`는 HTTP 200 안의 Agent 업무 상태다. OK인 Value는 non-null 및 근거 ID 1개 이상; 나머지는 value=None. 경고 문자열은 중복 없이 전달한다.

| Status | 의미 |
|---|---|
| OK | 정상 값 (0·음수 포함) |
| MISSING_ACCOUNT | 후보 계정 없음 |
| MISSING_AMOUNT | 후보는 있으나 금액 결측 |
| INVALID_AMOUNT | 잘못된 숫자 표현 |
| AMBIGUOUS_ACCOUNT | 유효 후보 간 금액 충돌 |
| INVALID_DENOMINATOR | 계산 분모 부적합 |
| PERIOD_MISMATCH | 기수 불일치 또는 파생 계산에 필요한 라벨 불확실 |
| UNAVAILABLE_PERIOD | 전전기 ROE/성장률 등 필요한 직전 기간 부재 |

복수 실패 우선순위와 Evidence 후보 보존은 DATA SPEC 7·11절을 그대로 적용한다.

## 4. 전체 내부 스키마 필드 사전

아래 타입은 참조 Python 코드와 일치한다. **필수**는 생성 시 인자/키가 필요하다는 뜻이고, `None` 허용과 생략 가능은 다르다. dataclass는 frozen이나 자체 업무 검증기가 아니며, 내부 TypedDict도 런타임 검증을 제공하지 않는다. D가 Pydantic 및 도메인 경계에서 검사한다.

### B → C/D: 원본 데이터

#### CompanyRef

`frozen dataclass` · 8개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `corp_code` | `str` | 필수 | 기업코드 8자리 |
| `stock_code` | `str` | 필수 | 종목코드 6자리 |
| `corp_name` | `str` | 필수 | 원문 기업명 |
| `rcept_no` | `str` | 필수 | 공시번호 14자리 |
| `fs_div` | `FsDiv` | 필수 | 원본 used_fs_div |
| `currency` | `Currency` | 필수 | 원본 통화 |
| `bsns_year` | `Literal[2025]` | 필수 | 2025 정수 |
| `reprt_code` | `Literal['11011']` | 필수 | 11011 문자열 |

#### Value

`frozen dataclass` · 8개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `Key` | 필수 | 계정 또는 지표 키 |
| `period` | `Period` | 필수 | 기간 슬롯 |
| `period_label` | `str \| None` | 필수 | 원문 기수명 또는 None |
| `value` | `Decimal \| None` | 필수 | 계정/지표 원값; 오류 시 None |
| `unit` | `Currency \| Literal['%']` | 필수 | 계정=기업 통화, 지표=% |
| `status` | `Status` | 필수 | 개별 값 판정 상태 |
| `evidence_ids` | `tuple[str, ...]` | 필수 | 동일 snapshot에서 조회 가능한 근거 ID; OK이면 1개 이상 |
| `warnings` | `tuple[str, ...]` | 필수 | 중복 없는 경고 |

#### Evidence

`frozen dataclass` · 11개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `evidence_id` | `str` | 필수 | 데이터 SHA-256 기반 ID; 실제 64자리 hex |
| `company` | `CompanyRef` | 필수 | 동일 원본 기업 |
| `sj_div` | `Literal['BS', 'IS', 'CIS', 'CF']` | 필수 | 원본 재무제표 구분 |
| `account_id` | `str` | 필수 | 원본 정확 계정 ID |
| `account_nm` | `str` | 필수 | 원본 계정명 |
| `account_detail` | `Literal['-']` | 필수 | MVP는 -만 |
| `period` | `Period` | 필수 | 원본 금액 기간 |
| `period_label` | `str \| None` | 필수 | 원문 기수명 또는 None |
| `amount` | `Decimal \| None` | 필수 | 파싱된 값 또는 None |
| `raw_amount` | `str` | 필수 | 원본 금액 문자열 그대로 |
| `source_row_ids` | `tuple[int, ...]` | 필수 | 원본 레코드 번호; 1 이상, 중복 제거 및 오름차순 |

#### AccountBundle

`frozen dataclass` · 4개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `company` | `CompanyRef` | 필수 | 기업 식별 및 비교 기준 |
| `accounts` | `tuple[Value, ...]` | 필수 | 9계정×3기간 27개; 누락도 포함 |
| `evidence` | `tuple[Evidence, ...]` | 필수 | 관련 후보 근거 전체; ID 중복 금지 |
| `warnings` | `tuple[str, ...]` | 필수 | 기업/계정 묶음 경고 |

### C → D: 재무 계산

#### Series

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `corp_code` | `str` | 필수 | 기업코드 |
| `key` | `Key` | 필수 | 계정/지표 키 |
| `points` | `tuple[Value, ...]` | 필수 | 오래된 기간부터 3개 Value; 동일 key 및 기업 기준 |

#### DetailResult

`frozen dataclass` · 5개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `company` | `CompanyRef` | 필수 | 대상 기업 |
| `accounts` | `tuple[Value, ...]` | 필수 | 27개 계정 Value |
| `metrics` | `tuple[Value, ...]` | 필수 | 6지표×3기간 18개 Value |
| `series` | `tuple[Series, ...]` | 필수 | 15개 Series, 각 3개 점; accounts/metrics와 일치 |
| `warnings` | `tuple[str, ...]` | 필수 | 상세 경고 |

#### Filter

`TypedDict` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `Key` | 필수 | 수치 비교 대상 |
| `op` | `Literal['gte', 'lte', 'eq', 'gt', 'lt']` | 필수 | 비교 연산자 |
| `value` | `str` | 필수 | 검증된 DecimalString; 계산 시 Decimal(value) |

#### Trend

`TypedDict` · 2개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `Literal['revenue', 'operating_income']` | 필수 | 매출액 또는 영업이익 |
| `direction` | `Literal['increasing', 'decreasing']` | 필수 | 3기간 엄격 증가/감소 |

#### Sort

`TypedDict` · 2개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `Key \| Literal['corp_name']` | 필수 | 수치 키 또는 corp_name |
| `direction` | `Literal['asc', 'desc']` | 필수 | 오름/내림차순; null 마지막·동률 corp_code 오름차순 |

#### SearchRequest

`TypedDict` · 9개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `query` | `str` | 필수 | 검색 문자열 최대 100자; 기본 빈 문자열 |
| `currency` | `Currency` | 필수 | 기본 KRW |
| `fs_div` | `FsDiv \| None` | 필수 | 기본 None(연결/별도 전체) |
| `period` | `Period` | 필수 | 기본 current |
| `filters` | `list[Filter]` | 필수 | 최대 10개, AND; 기본 [] |
| `trends` | `list[Trend]` | 필수 | 최대 2개, key 중복 금지; 기본 [] |
| `sort` | `Sort` | 필수 | 기본 revenue desc |
| `page` | `int` | 필수 | 1~1,000,000; 기본 1 |
| `page_size` | `int` | 필수 | 1~100; 기본 20 |

#### SearchRow

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `company` | `CompanyRef` | 필수 | 검색된 기업 |
| `values` | `tuple[Value, ...]` | 필수 | 선택 기간의 15개 Value |
| `series` | `tuple[Series, ...]` | 필수 | 매출·영업이익 2개 Series |

#### Average

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `MetricKey` | 필수 | 지표 키 |
| `value` | `Decimal \| None` | 필수 | 유효 표본 평균; 표본 0이면 None |
| `count` | `int` | 필수 | 전체 통과 집합에서 해당 지표 유효 표본 수 |

#### SearchResult

`frozen dataclass` · 9개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `applied` | `SearchRequest` | 필수 | 기본값 적용된 정규 요청 |
| `universe_count` | `int` | 필수 | 상장 매칭 기업 수(통화 필터 전); 검색 대상 안내 |
| `total` | `int` | 필수 | 수치/추세 통과 기업 수; 페이지와 무관 |
| `excluded_missing` | `int` | 필수 | 명시 실패 없이 계산 불가로 제외된 수 |
| `page` | `int` | 필수 | applied.page와 동일 |
| `page_size` | `int` | 필수 | applied.page_size와 동일 |
| `rows` | `tuple[SearchRow, ...]` | 필수 | 현재 페이지 기업; 페이지 초과 시 빈 tuple |
| `averages` | `tuple[Average, ...]` | 필수 | 6지표 평균; 페이지 이전 전체 통과 집합 |
| `warnings` | `tuple[str, ...]` | 필수 | 검색 경고 |

#### ScreenIndex

`frozen dataclass` · 1개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `details` | `tuple[DetailResult, ...]` | 필수 | 기업코드 오름차순의 사전 계산 상세 결과 snapshot |

#### CompareRequest

`TypedDict` · 필수 2개, 선택 2개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `corp_codes` | `list[str]` | 필수 | 2~5개 서로 다른 기업코드, 입력 순서 유지 |
| `period` | `Period` | 필수 | 선택 기간; HTTP 생략 시 current |

#### Difference

`frozen dataclass` · 7개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `base_corp_code` | `str` | 필수 | 첫 번째 기업코드 |
| `target_corp_code` | `str` | 필수 | 비교 대상 기업코드 |
| `key` | `Key` | 필수 | 15개 계정/지표 키 중 하나 |
| `period` | `Period` | 필수 | 선택 기간 |
| `delta` | `Decimal \| None` | 필수 | 대상−기준; 누락 시 None |
| `unit` | `Currency \| Literal['pp']` | 필수 | 금액=동일 기업 통화, 비율=pp |
| `evidence_ids` | `tuple[str, ...]` | 필수 | 차이 계산에 사용한 근거 ID |

#### CompareResult

`frozen dataclass` · 4개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `period` | `Period` | 필수 | 선택 기간 |
| `companies` | `tuple[DetailResult, ...]` | 필수 | 2~5개 상세 결과, 입력 순서 |
| `differences` | `tuple[Difference, ...]` | 필수 | (n−1)×15개 차이; 대상별/키별 |
| `warnings` | `tuple[str, ...]` | 필수 | 비교 경고 |

### C ↔ D: 분석

#### AnalysisSection

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `title` | `str` | 필수 | 섹션 제목 |
| `text` | `str` | 필수 | 검증된 설명 |
| `evidence_ids` | `tuple[str, ...]` | 필수 | 근거 ID; 유효 서버 근거만 |

#### AnalysisResult

`frozen dataclass` · 6개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `mode` | `Literal['llm', 'fallback', 'unavailable']` | 필수 | llm/fallback/unavailable |
| `corp_codes` | `tuple[str, ...]` | 필수 | 실제 분석 1~5개 기업, 중복 없음 |
| `period` | `Period` | 필수 | 분석 기간 |
| `summary` | `str` | 필수 | 요약 또는 분석 불가 안내 |
| `sections` | `tuple[AnalysisSection, ...]` | 필수 | unavailable이면 빈 tuple |
| `warnings` | `tuple[str, ...]` | 필수 | 분석 경고 |

#### AnalysisFacts

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `companies` | `tuple[DetailResult, ...]` | 필수 | 최대 5개 상세 결과, 입력 순서 |
| `comparison` | `CompareResult \| None` | 생략 가능 (기본 None) | 비교 결과가 있을 때 전달 |
| `search_total` | `int \| None` | 생략 가능 (기본 None) | 검색 분석이면 전체 검색 통과 건수 |

### D: Agent

#### QueryPlan

`frozen dataclass` · 7개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `state` | `Literal['READY', 'NEED_CLARIFICATION', 'UNSUPPORTED']` | 필수 | READY/NEED_CLARIFICATION/UNSUPPORTED |
| `intent` | `Intent` | 필수 | 지원 의도 |
| `search_request` | `SearchRequest \| None` | 필수 | SEARCH READY에서 필수, 그 외 None |
| `corp_codes` | `tuple[str, ...]` | 필수 | SEARCH 및 비READY는 빈 tuple; DETAIL 1, COMPARE 2~5, ANALYZE 1~5 |
| `period` | `Period` | 필수 | 유효 기간; SEARCH는 요청 period와 동일 |
| `needs_analysis` | `bool` | 필수 | ANALYZE READY는 True; 다른 READY는 명시 분석 요청 시 True |
| `message` | `str` | 필수 | 안내/재질문 이유; 비READY 필수 |

#### Context

`TypedDict` · 필수 2개, 선택 2개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `corp_codes` | `list[str]` | 필수 | 0~5개 중복 없는 검증 코드 |
| `last_intent` | `Intent \| None` | 필수 | 마지막 의도 또는 None |
| `last_period` | `NotRequired[Period]` | 선택 | 실제 적용 기간 |
| `last_search` | `NotRequired[ContextSearch]` | 선택 | 검색 정규형에서 기간/페이지/건수 제외 |

#### AgentRequest

`TypedDict` · 2개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `question` | `str` | 필수 | 공백만 불가, 1~1000자 |
| `context` | `NotRequired[Context]` | 생략 가능 | 생략 가능, 제공 시 두 필드 필수·None 금지 |

#### AgentResponse

`frozen dataclass` · 10개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `intent` | `Intent` | 필수 | 판정 의도 |
| `status` | `AgentStatus` | 필수 | HTTP 200 내부 업무 상태 |
| `message` | `str` | 필수 | 응답/재질문/한계 안내 |
| `search` | `SearchResult \| None` | 필수 | 검색 결과 또는 None |
| `detail` | `DetailResult \| None` | 필수 | 상세 결과 또는 None |
| `comparison` | `CompareResult \| None` | 필수 | 비교 결과 또는 None |
| `analysis` | `AnalysisResult \| None` | 필수 | 분석 결과 또는 None |
| `suggestions` | `tuple[str, ...]` | 필수 | 최대 5개 추천 질문 |
| `context` | `Context` | 필수 | 다음 요청에 사용할 검증된 문맥 |
| `warnings` | `tuple[str, ...]` | 필수 | 중복 없는 경고 |

## 5. 실제 전달 예시 (합성 데이터)

### 5.1 B → C: AccountBundle

전체 27개 값을 항상 전달한다. 아래는 객체 생성 및 접근 예시이며 전체 값은 실행 가능한 [internal_flow_example.py](contracts/examples/internal_flow_example.py)에서 확인한다. 예제는 v7 mock의 값을 사용하며 원본 CSV 회귀 결과가 아니다.

```python
# 실제 앱에서 C가 사용하는 코드 (repository는 주입된 DataRepository)
from app.core.protocols import DataRepository
from app.core.internal_models import AccountBundle

def read_accounts(repository: DataRepository, corp_code: str) -> AccountBundle:
    bundle = repository.get_accounts(corp_code)
    assert len(bundle.accounts) == 27
    return bundle

# 예: value.key == "revenue" and value.period == "current"
# value.value -> Decimal 또는 None
# value.evidence_ids -> tuple[str, ...]
# repository.get_evidence(evidence_id) -> Evidence
```

Repository는 원본의 `used_fs_div`를 `CompanyRef.fs_div`로, `bsns_year` 문자열을 정수로 변환한다. 최종 운영 CSV의 `thstrm_amount` 등은 Evidence.raw_amount에 원문으로 보존하고(최초 공시 원문임을 보장하지 않음) Value.value에는 파싱 결과만 전달한다. Evidence ID는 DATA SPEC 11절 규칙(데이터 해시, sj_div, period, 정렬·중복 제거한 source_row_ids)으로 생성한다. mock ID는 합성이다.

### 5.2 C → D: 검색 및 상세

```python
# 정규 요청 (HTTP {}가 D의 요청 검증을 거쳐 변환된 형태)
request = {
    "query": "", "currency": "KRW", "fs_div": None,
    "period": "current", "filters": [], "trends": [],
    "sort": {"key": "revenue", "direction": "desc"},
    "page": 1, "page_size": 20,
}
# finance: FinanceService, D에서 의존성 주입
result = finance.screen(request)  # SearchResult
# result.rows[i].values: 선택 기간 15개
# result.rows[i].series: 매출·영업이익 2개
# result.averages: 페이지 전 전체 통과 집합의 6개 비율 평균
```

상세는 `finance.detail(corp_code)` → `DetailResult`; 비교는 `finance.compare({"corp_codes": [code_a, code_b], "period": "current"})` → `CompareResult`. 코드들은 실제 존재하고 비교 기준이 같아야 한다. 초기 검색 `{}`를 내부 `screen`에 그대로 전달하지 않는다. HTTP의 기본값을 D가 적용한다.

### 5.3 D → C: 분석

```python
from app.core.internal_models import AnalysisFacts
from time import monotonic

# 예: 검증된 단일 기업 상세 분석; Agent이면 기존 deadline을 재사용
facts = AnalysisFacts(companies=(finance.detail(corp_code),))
result = generator.generate(facts, "수익성을 설명해줘", "current", monotonic() + 45)
# result.mode: llm / fallback / unavailable
```

검색+분석은 현재 페이지 앞 최대 5개를 `finance.detail`로 구성하고 `search_total`을 전달한다. 비교+분석은 같은 비교 결과를 `comparison`에 전달한다. LLM은 계산된 사실을 바꾸지 않는다. 공급자에게 전달하는 사실의 키는 SDS 10절의 fact_id, corp_code, period, key, value, unit, evidence_ids 등이며 출력은 다음 구조로 제한한다.

```json
{"summary":"검증된 사실을 설명합니다.","sections":[{"title":"수익성","text":"주어진 사실의 설명","fact_ids":["F1"]}]}
```

F1은 서버가 해당 요청에서 부여한 ID라는 가정이다. 서버는 fact_id를 실제 Evidence ID로 치환하고 존재/숫자/기업/기간/단위를 검증한다. 실패하면 fallback, 유효 사실이 없으면 unavailable.

### 5.4 Agent 계획 및 응답

```python
# 예: 규칙 질문 '영업이익률 10% 이상'에 대한 READY 계획
from app.core.internal_models import QueryPlan
plan = QueryPlan(
    state="READY", intent="SEARCH",
    search_request={**request, "filters": [{"key": "operating_margin", "op": "gte", "value": "10"}]},
    corp_codes=(), period="current", needs_analysis=False, message="",
)
```

| intent (READY) | 검색 요청 | 기업코드 | OK/PARTIAL 필수 패널 |
|---|---|---|---|
| SEARCH | 정규 요청 필수 | 0 | search |
| DETAIL | None | 1 | detail |
| COMPARE | None | 2~5 | comparison |
| ANALYZE | None | 1~5 | analysis |

NEED_CLARIFICATION/UNSUPPORTED는 검색 요청 None, 기업코드 빈 tuple, needs_analysis=False, 이유 필수. 응답의 네 결과 패널은 모두 None. PARTIAL은 주 결과 확보 이후에만 사용한다. ANALYZE의 unavailable 결과와 관련 정책은 SDS 10절 및 API SPEC 7절을 따른다.

## 6. D ↔ A: HTTP 스키마 변환

외부 스키마 전체 39개는 [api_contract.json](contracts/api_contract.json), 필드 설명은 [04_API_SPEC.md](04_API_SPEC.md) 1~8절에 있다. 아래 표는 내부 타입과 연결 관계이며 별도 API를 추가하지 않는다.

| HTTP | 외부 입력 | 내부 호출 | 외부 출력 / 전체 예시 |
|---|---|---|---|
| GET /health | 없음 | 준비 상태 | [HealthResult](contracts/responses/health_200.json) |
| POST /api/v1/companies/search | SearchRequest (기본값 생략 가능) | FinanceService.screen(정규 SearchRequest) | [SearchResult](contracts/responses/search_initial_200.json) |
| GET /api/v1/companies/{corp_code} | path 코드 | FinanceService.detail | [DetailResult](contracts/responses/detail_200.json) |
| GET /api/v1/evidence/{evidence_id} | path ID | DataRepository.get_evidence | [Evidence](contracts/responses/evidence_200.json) |
| POST /api/v1/compare | CompareRequest | FinanceService.compare(정규 요청) | [CompareResult](contracts/responses/compare_200.json) |
| POST /api/v1/analyze | AnalyzeRequest | detail/compare → AnalysisFacts → generate | [AnalysisResult](contracts/responses/analyze_200.json) |
| POST /api/v1/agent/query | AgentRequest | AgentService.run | [AgentResponse](contracts/responses/agent_200.json) |

`AnalyzeRequest`는 HTTP 전용 모델이다(corp_codes 1~5개, period 기본 current, question 기본 빈 문자열·최대 1000자). `HealthResult`, `ErrorResponse`, `ErrorDetail`도 HTTP 전용이며 04_API_SPEC에 정의돼 있다. `AppliedSearch`는 내부의 정규 `SearchRequest`에 해당한다. `AccountBundle`, `AnalysisFacts`, `ScreenIndex`, `QueryPlan`은 외부 응답 모델이 아니다.

| 내부 | HTTP JSON | 예시 |
|---|---|---|
| Decimal 금액 | 문자열 | Decimal('123.45') → "123.45" |
| Decimal 비율/차이(pp) | 소수 두 자리 문자열 | Decimal('13.075') → "13.08" |
| None | null | 결측값, 사용하지 않는 Agent 패널 |
| tuple | 배열 | ('id1', 'id2') → ["id1", "id2"] |
| frozen dataclass | 명시적 Pydantic 응답 | 필드별 변환·검증, 임의 dict 반환 금지 |

`Decimal`을 단순 `float()`로 변환하지 않는다. 비율·평균·차이 반올림 규칙은 DATA SPEC/SDS를 따른다. 내부 구조와 wire 구조에 이름이 겹쳐도 서로 다른 계층이다. `dataclasses.asdict`만으로 wire 변환이 끝난 것으로 간주하지 않는다.

## 7. 오류·상태 전파

| 상황 | 내부 처리 | HTTP/Agent 경계 |
|---|---|---|
| 계정 누락/금액 충돌/기간 불일치 | Value.status + None + warnings, 근거 보존 | 정상 200, N/A |
| 기업 또는 근거 미존재 | 도메인 오류 | 직접 404, Agent의 기업 모호성/미존재는 재질문 |
| 비교 기준 불일치 | INCOMPATIBLE_BASIS | 직접 409, Agent는 NEED_CLARIFICATION |
| 요청 타입/범위 오류 | D의 Pydantic/의미 검사 | 422 VALIDATION_ERROR |
| 데이터 준비 실패 | DATA_NOT_READY | 503 |
| 예기치 않은 오류 | 도메인/예외 경계 | 500 INTERNAL_ERROR; 주 결과 이후 선택 분석 실패는 PARTIAL |
| LLM timeout/형식/근거 오류 | 규칙 기반 fallback, 사실 없으면 unavailable | 정상 분석/Agent 결과 규칙 유지 |

도메인 모듈에서는 HTTPException을 발생시키지 않는다. 정확한 내부 예외 클래스 이름·생성자 및 SDK 어댑터 예외 타입은 D/C가 `core/errors.py`/`llm/client.py` 구현에서 확정한다. 기존 wire 오류 코드는 변경하지 않는다.

## 8. 인수인계 및 미확정 항목

| 시점 | 전달 | 확인 기준 |
|---|---|---|
| Day1 D → B/C | internal_models.py, protocols.py | 참조 코드와 필드·시그니처 일치, 공용 import 가능 |
| Day1 B → C | loader/account_map, mini.csv, AccountBundle 계약 | 원본 보존, 9계정/3기간, fake repo 사용 합의 |
| Day2 B → C/D | Repository 및 품질 보고서 | 27개 값/근거 조회, 결측·충돌·기업 조회 테스트 |
| Day2 C → D | FinanceService | 45개 값, 15시리즈, 검색/비교 계약 |
| Day3 C/D → A | 실제 API/Agent | 48개 응답 시나리오 및 오류, 초기 목록, wire 검증 |

**D가 추가 확인할 사항:** `agent/tools.py.execute`의 반환 컨테이너/분기 표현과 실제 LLM SDK 예외 변환. 공통 도메인 예외 클래스는 사용자 제공 2026-12-08 코드에서 확인했다(아래 참조). 예컨대 execute 결과를 네 패널과 경고를 갖는 내부 컨테이너로 표현할 수 있으나 이는 제안이며 기존 계약의 확정 타입이 아니다. `AgentResponse`는 기존 wire 구조에 대응하는 내부 참조 모델을 v7.1에 추가했으므로 D가 실제 구현과 대조하여 승인한다. 담당 변경은 별도 합의 없이는 하지 않는다. 팀 최신 dev 소스는 이 ZIP에 없으므로 병합 전 대조한다.

## 9. 테스트 및 계약 변경 규칙

- B: 기존 test_loader.py 및 Day2 test_repository.py에서 27개 슬롯·모든 상태·근거 조회·동일 snapshot 재현 확인.
- C: test_service.py 및 test_screening.py/test_comparison.py에서 fake repo로 입력·반환 타입, 45개 값·15시리즈, 정규 요청, 동일 기준 및 null 처리 확인.
- D: test_router.py/test_agent.py/test_contract.py에서 계획 필드·패널 조합·오류 전파·내부 Decimal→wire 문자열·정규화 및 초기 검색을 확인.
- A: 기존 wire 타입·응답/오류 fixture 유지. 실제 Pydantic/React 연동은 별도 시험.

참조 예제 실행(저장소 루트, Python 3.11+):

```bash
python docs/contracts/examples/internal_flow_example.py
```

참조 예제는 합성 mock을 공통 Python 모델로 변환하여 B→C/D 전달 형태를 검사한다. 실제 Repository/FinanceService/Agent 구현의 시험이 아니다. 기존 외부 검증 명령은 TEST PLAN을 따른다. 변경은 D가 B/C/A와 합의한 후 내부 참조 코드·본 문서·관련 SDS/시험 및 wire 영향이 있는 경우 API 계약·타입·fixture를 함께 갱신한다. **v7.2는 기존 7개 API/39개 wire 스키마/48개 HTTP 시나리오와 내부 모델·Protocol을 유지한다.** 단위 경고/의미 검증 및 예시를 보강했다.

## v7.2 금액 단위 계약 (DATA SPEC 11절 참조)
B의 `AccountBundle.accounts` 27개 Value의 금액은 원본 ×1 Decimal 또는 None, `Value.unit == CompanyRef.currency`이다. `Evidence.raw_amount`는 원문, Evidence.amount는 해당 숫자; 새 필드 또는 별도 배율 필드를 추가하지 않는다. `AccountBundle.warnings`의 `UNIT_SCALE_UNVERIFIED`는 C/D가 검색·상세·비교·유효 분석과 해당 Agent 응답에 전파한다. C의 비율 단위 %, 차이 pp 및 동일 통화 비교 제약은 유지한다. D의 wire 변환은 숫자 문자열 정밀도 유지, A의 표시/필터 변환은 기본 통화와 표시 배율을 분리한다. 표본 기반 단위 가정이므로 전수 검증 완료라고 주장하지 않는다. 상세 책임·예외는 02/04/05 문서를 기준으로 한다.

## v7.4 B/D 인수인계 (공통 Protocol 변경 없음)
B가 `prepare_repository(data_root: str | Path, krx_api_key: str) -> SQLiteRepository`를 제공한다. D는 설정에서 검증한 필수 KRX_API_KEY를 전달하고 기존 lifespan의 repository 생성 호출만 교체한다. 미설정·공백 키는 설정 오류로 기동을 중단한다. 키 설정 후 API 호출 실패 시 마지막 정상 목록을 유지한다. B의 concrete class/SQL/초기 적재·갱신 로직은 B 내부다. 5개 DataRepository 함수의 시그니처·공통 모델·Evidence ID 알고리즘은 동일하다. `resolve/list_companies/get_company/get_accounts/get_evidence` 전부 기동 당시 동일 상장 집합 사용. C는 기존 `build_index(repository)` 그대로 사용한다. 수동 갱신은 서버 중지 → 스크립트 → 재시작이므로 C에 새 갱신 함수 요구 없음. 미매칭 기업은 원본만 보존하고 기존 도메인 미존재 오류를 사용한다. [09_DATABASE_SPEC.md](09_DATABASE_SPEC.md).

### 실제 공통 코드 확인 (2026-12-08)

`app.core.errors`에서 `CompanyNotFoundError(corp_code=...)`, `EvidenceNotFoundError(evidence_id=...)`, `DataNotReadyError(message=..., details=...)` 사용. 키 미설정은 `app.core.config.ConfigurationError` 및 `validate_krx_api_key` 사용. HTTPException을 B에서 생성하지 않는다. `CompanyRef`, `Value`, `Evidence`, `AccountBundle`은 기존 frozen dataclass이며 27슬롯 계약 유지. `DataRepository`의 5개 함수는 기존 정의 그대로 유지한다. `api/deps.py`의 `ReadyState(dataset_hash, company_count)` 및 `get_repository` 등을 변경하지 않는다. B의 기동 시점 Evidence 인덱스는 근거 단독 요청을 지원하고, C는 기존 기간 검증과 계산을 유지한다. 상세는 DATABASE SPEC 8.1 및 DATA SPEC 7·11·13절을 따른다.

## v8.0 후속 질문 공통 계약

- 전체 대화 기록이 아닌 채팅방별 마지막 유효 Context를 누적 갱신한다. 서버는 요청 단위로 실행하며 DB/새 API/전체 기록 전달을 추가하지 않는다.
- `corp_codes`, `last_intent`는 기존 필수 필드 유지. `last_period`와 `last_search`는 생략 가능하며 null은 금지한다. `last_search`가 있으면 `last_period`도 필요하다. 구버전 기록에서 기간이 없으면 current를 기본으로 사용한다.
- `ContextSearch`는 AppliedSearch의 query, currency, fs_div, filters, trends, sort를 모두 포함한다. 기간은 last_period, 페이지와 건수는 저장하지 않는다. 기존 타입·제약 재사용.
- 새 질문의 명시값 > 후속 질문에 한해 기존 문맥 > 기존 기본값. 독립 질문은 이전 검색 조건을 자동 적용하지 않는다. 명시 기업 우선. 모호한 참조는 NEED_CLARIFICATION.
- `그중`은 AND로 추가, `바꿔줘`는 해당 지표의 기존 조건만 교체(동일 지표 범위 전체); 나머지 유지. 추세 중복·모순 또는 대상 불명확 시 재질문. 합쳐진 SearchRequest 전체를 다시 검증한다. 조건/기간 변경 시 page=1, 건수 생략 시 page_size=20. 기존 최대 조건 수 및 통화/FS 정책 유지.
- OK/PARTIAL에서 유효 주 결과에 실제 적용한 기간을 기록. SEARCH는 search.applied에서 조건을 복사하고 기존 기업 저장 제한 유지. DETAIL/COMPARE/ANALYZE로 전환하면 last_search 생략. 기간은 검증된 실행 계획 및 결과 기준. 재질문/미지원은 검증된 이전 Context를 유지, HTTP 오류/취소/오래된 응답은 프론트가 기존 문맥 유지.
- 마지막 지표 저장은 제외. `그럼 당기는?`처럼 지표가 필요한 조회에서 기간만 제시하면 재질문한다. 검색 문맥에서 `그 조건 그대로 전기로`는 기존 검색 조건 유지. 전체 이력 참조 및 특정 과거 대화 복귀는 제외.
- 신규 채팅방은 기존 초기 기업 선택 정책 외 기간/검색 조건 없이 시작. 다른 방의 응답으로 현재 방 Context를 덮어쓰지 않는다. 프론트는 유효 응답 Context를 방별로 그대로 저장하고 다음 요청에 전달한다. 표시 조건은 search.applied 기준.
