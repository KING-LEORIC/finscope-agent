# INTERNAL INTERFACE SPEC | 백엔드 내부 인터페이스 명세서

v8.1 · 2026-12-14 · D 계약 책임 / B·C 구현 및 검토 / A 승인

## 1. 공통 계약 및 기본 타입

B는 데이터 조회, C는 재무 계산과 AI 분석, D는 Agent와 HTTP 경계를 제공한다. 각 모듈은 공통 타입과 Protocol을 import하며 동일 타입을 재정의하지 않는다.

| 기준 파일 (`backend/app/` 기준) | 역할 |
|---|---|
| `core/internal_models.py` | 내부 타입, dataclass, TypedDict |
| `core/protocols.py` | 모듈 간 호출 계약 (5개 Protocol) |
| `core/semantic_rules.py` | 정규 요청 및 문맥의 의미 검증 |
| `core/errors.py` | 공통 내부 예외 |
| `core/schemas.py` | HTTP 전용 검증·변환 모델 |

참조 코드는 `contracts/examples/internal_contract.py`, `contracts/examples/internal_flow_example.py`이다. 내부 모델과 참조 Python 코드는 본 계약을 따르며 HTTP 경계에서는 06의 외부 계약으로 변환한다. 호출 구조는 [SDS](02_SDS.md), 계산 정책은 [데이터 명세](03_DATA_SPEC.md), 저장·기동 정책은 [DB 명세](04_DATABASE_SPEC.md)를 따른다.

필수는 생성 시 인자 또는 키가 필요하다는 의미이다. `None` 허용과 생략 가능은 다르다. frozen dataclass와 TypedDict는 자체 업무 검증기가 아니므로 경계에서 검증한다.

- **`Period`**: `Literal['two_back', 'previous', 'current']`
- **`AccountKey`**: `Literal['assets', 'liabilities', 'equity', 'current_assets', 'current_liabilities', 'revenue', 'operating_income', 'net_income', 'operating_cash_flow']`
- **`MetricKey`**: `Literal['operating_margin', 'net_margin', 'debt_ratio', 'current_ratio', 'revenue_growth', 'roe']`
- **`Key`**: `AccountKey | MetricKey`
- **`Currency`**: `Literal['KRW', 'USD', 'CNY', 'JPY']`
- **`FsDiv`**: `Literal['CFS', 'OFS']`
- **`Status`**: `Literal['OK', 'MISSING_ACCOUNT', 'MISSING_AMOUNT', 'INVALID_AMOUNT', 'AMBIGUOUS_ACCOUNT', 'INVALID_DENOMINATOR', 'PERIOD_MISMATCH', 'UNAVAILABLE_PERIOD']`
- **`Intent`**: `Literal['SEARCH', 'DETAIL', 'COMPARE', 'ANALYZE', 'UNSUPPORTED']`
- **`AgentStatus`**: `Literal['OK', 'PARTIAL', 'NEED_CLARIFICATION', 'UNSUPPORTED']`

- **`TrendDirection`**: `Literal['increasing', 'decreasing', 'any_decrease', 'no_decrease']`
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

복수 실패 우선순위와 Evidence 후보 보존은 [데이터 명세](03_DATA_SPEC.md)을 그대로 적용한다.

## 2. 데이터 조회 인터페이스 (B)

### 2.1 DataRepository (C/D 호출)

구현: `backend/app/data/repository.py` (`SQLiteRepository`), 계약: `DataRepository`.

| 호출자 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| D | `resolve(query: str)` | `list[CompanyRef]` | 상장 매칭 집합 내 코드 정확 일치 우선, 이름 정확 일치 후 부분 일치; 0건 또는 복수 후보 가능 |
| C/D | `get_company(corp_code: str)` | `CompanyRef` | 미존재 또는 상장 필터 제외 COMPANY_NOT_FOUND |
| C | `get_accounts(corp_code: str)` | `AccountBundle` | 9계정×3기간 27개; 미존재 또는 상장 필터 제외 COMPANY_NOT_FOUND |
| C | `list_companies()` | `list[CompanyRef]` | corp_code 오름차순, 상장 매칭 기업 전체 |
| D | `get_evidence(evidence_id: str)` | `Evidence` | 미존재 또는 상장 필터 제외 EVIDENCE_NOT_FOUND |

`prepare_repository(data_root: str | Path, krx_api_key: str) -> SQLiteRepository`는 D가 기동 시 사용하는 구체 저장소 생성 함수이며 Protocol 메서드는 아니다. C는 CSV·SQLite에 직접 접근하지 않는다. 저장소의 다섯 메서드는 동일 기동 시점 상장 집합을 사용한다.

`AccountBundle`의 27개 금액은 원본 ×1 Decimal 또는 None이다. `Value.unit`은 기업 통화와 일치한다. `Evidence.raw_amount`는 운영 CSV 원문이며 ID 생성 기준은 [DB 명세](04_DATABASE_SPEC.md)를 따른다.

### 2.2 데이터 모델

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

## 3. 재무 계산 인터페이스 (C)

### 3.1 FinanceService (D 호출)

| 구현 파일 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| `finance/service.py` | `detail(corp_code: str)` | `DetailResult` | 27계정, 18지표, 15시리즈 |
| `finance/screening.py` | `build_index(repository)` | `ScreenIndex` | 기동 시 1회, 기업코드 순서; SDS 함수이며 Protocol 메서드 아님 |
| `finance/screening.py` / service | `screen(request: SearchRequest, *, rank_only: bool = False)` | `SearchResult` | 정규 요청, 15값/2시리즈/6평균/6중앙값, 전체 집합 기준 |
| `finance/comparison.py` / service | `compare(request: CompareRequest)` | `CompareResult` | 첫 기업 기준, 동일 비교 기준, (n−1)×15 차이 |

`build_index`는 기동용 함수이며 Protocol 메서드가 아니다. `rank_only`는 Agent 내부 순위 조회에서만 전달하며 일반 HTTP 검색의 입력 필드는 아니다. 통계·비교·정렬 계산 기준은 [데이터 명세](03_DATA_SPEC.md)를 따른다.

### 3.2 재무 모델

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
| `direction` | `TrendDirection` | 필수 | 4가지 추세 조건; 03_DATA_SPEC 참조 |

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

#### Median

`frozen dataclass` · 3개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `MetricKey` | 필수 | 지표 키 |
| `value` | `Decimal \| None` | 필수 | 유효 표본 중앙값; 표본 0이면 None |
| `count` | `int` | 필수 | 전체 통과 집합에서 해당 지표 유효 표본 수 |

#### SearchResult

`frozen dataclass` · 10개 필드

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
| `medians` | `tuple[Median, ...]` | 생략 가능 (기본 `()`) | 6지표 중앙값 및 유효 표본 수; 빈 tuple이면 HTTP 키 생략 |

#### ScreenIndex

`frozen dataclass` · 1개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `details` | `tuple[DetailResult, ...]` | 필수 | 기업코드 오름차순의 사전 계산 상세 결과 snapshot |

#### CompareRequest

`TypedDict` · 필수 2개 필드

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

### 3.3 호출 예시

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
# result.averages / result.medians: 페이지 전 전체 통과 집합의 6개 지표 통계
```

상세는 `finance.detail(corp_code)` → `DetailResult`; 비교는 `finance.compare({"corp_codes": [code_a, code_b], "period": "current"})` → `CompareResult`. 코드들은 실제 존재하고 비교 기준이 같아야 한다. 초기 검색 `{}`를 내부 `screen`에 그대로 전달하지 않는다. HTTP의 기본값을 D가 적용한다.

## 4. AI 분석 인터페이스 (C)

### 4.1 ReportGenerator / LLMClient

| 구현 파일 | 함수 (입력) | 반환 | 계약 규칙 |
|---|---|---|---|
| `llm/generator.py` | `generate(result: AnalysisFacts, question: str, period: Period, deadline: float)` | `AnalysisResult` | 검증된 사실만; llm/fallback/unavailable |
| `llm/client.py` | `complete_json(messages: list[dict[str, str]], schema: dict, deadline: float)` | `dict` | C/D 공용 SDK 어댑터; 구조화 응답 및 timeout 처리 |

`deadline`은 monotonic 기준 절대 시각이다. Agent의 계획·분석은 같은 시간 예산을 공유한다. 개별 호출 및 재시도 정책은 [SDS](02_SDS.md)를 따른다.

### 4.2 분석 모델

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

### 4.3 호출 예시

```python
from app.core.internal_models import AnalysisFacts
from time import monotonic

# 예: 검증된 단일 기업 상세 분석; Agent이면 기존 deadline을 재사용
facts = AnalysisFacts(companies=(finance.detail(corp_code),))
result = generator.generate(facts, "수익성을 설명해줘", "current", monotonic() + 45)
# result.mode: llm / fallback / unavailable
```

검색+분석은 현재 페이지 앞 최대 5개를 `finance.detail`로 구성하고 `search_total`을 전달한다. 비교+분석은 같은 비교 결과를 `comparison`에 전달한다. LLM은 계산된 사실을 바꾸지 않는다. 공급자에게 전달하는 사실의 키는 SDS 2.4절의 fact_id, corp_code, period, key, value, unit, evidence_ids 등이며 출력은 다음 구조로 제한한다.

```json
{"summary":"검증된 사실을 설명합니다.","sections":[{"title":"수익성","text":"주어진 사실의 설명","fact_ids":["F1"]}]}
```

F1은 서버가 해당 요청에서 부여한 ID라는 가정이다. 서버는 fact_id를 실제 Evidence ID로 치환하고 존재/숫자/기업/기간/단위를 검증한다. 실패하면 fallback, 유효 사실이 없으면 unavailable.

## 5. Agent 인터페이스 (D)

### 5.1 호출 계약

| 구현 파일 | 함수 | 반환 |
|---|---|---|
| `agent/router.py` | `plan(question: str, context: Context, deadline: float)` | `QueryPlan` |
| `agent/tools.py` | `ToolExecutor.execute(plan: QueryPlan, deadline: float, *, question: str = "")` | `ToolExecutionResult` |
| `agent/service.py` | `run(request: AgentRequest)` | `AgentResponse` |

`AgentPlanner`는 Protocol이며 나머지 두 호출은 구체 클래스의 메서드이다. 도구 허용 목록, 호출 한도 및 실행 흐름은 SDS 참조.

### 5.2 계획 및 응답 모델

#### ValueLookup

`dataclass`

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `key` | `Key` | 필수 | 조회할 계정·지표 |
| `label` | `str` | 필수 | 사용자 응답용 지표명 |
| `requested_year` | `int \| None` | 생략 가능 (기본 `None`) | 요청한 결산연도 |
| `allow_latest_fallback` | `bool` | 생략 가능 (기본 `False`) | 최신 기간 대체 허용 여부 |

#### QueryPlan

`frozen dataclass` · 9개 필드

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `state` | `Literal['READY', 'NEED_CLARIFICATION', 'UNSUPPORTED']` | 필수 | READY/NEED_CLARIFICATION/UNSUPPORTED |
| `intent` | `Intent` | 필수 | 지원 의도 |
| `search_request` | `SearchRequest \| None` | 필수 | SEARCH READY에서 필수, 그 외 None |
| `corp_codes` | `tuple[str, ...]` | 필수 | SEARCH 및 비READY는 빈 tuple; DETAIL 1, COMPARE 2~5, ANALYZE 1~5 |
| `period` | `Period` | 필수 | 유효 기간; SEARCH는 요청 period와 동일 |
| `needs_analysis` | `bool` | 필수 | ANALYZE READY는 True; 다른 READY는 명시 분석 요청 시 True |
| `message` | `str` | 필수 | 안내/재질문 이유; 비READY 필수 |
| `rank_only` | `bool` | 생략 가능 (기본 False) | 명시적 순위 검색의 유효값·근거 제한 |
| `value_lookup` | `ValueLookup \| None` | 생략 가능 (기본 None) | 직접 수치 조회 정보 |

#### ContextSearch

`TypedDict`

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `query` | `str` | 필수 | 기업 검색 문자열 |
| `currency` | `Currency` | 필수 | 통화 |
| `fs_div` | `FsDiv \| None` | 필수 | 재무제표 구분 |
| `filters` | `list[Filter]` | 필수 | 수치 조건 |
| `trends` | `list[Trend]` | 필수 | 추세 조건 |
| `sort` | `Sort` | 필수 | 정렬 조건 |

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

#### ToolExecutionResult

`dataclass`

| 필드 | Python 타입 | 필수 여부 | 의미 및 제약 |
|---|---|---|---|
| `intent` | `Intent` | 필수 | 실행 의도 |
| `status` | `ToolOutcomeStatus` | 필수 | 도구 업무 상태 |
| `search` | `SearchResult \| None` | 생략 가능 (기본 `None`) | 검색 결과 |
| `detail` | `DetailResult \| None` | 생략 가능 (기본 `None`) | 상세 결과 |
| `comparison` | `CompareResult \| None` | 생략 가능 (기본 `None`) | 비교 결과 |
| `analysis` | `AnalysisResult \| None` | 생략 가능 (기본 `None`) | 분석 결과 |
| `executed_tools` | `tuple[str, ...]` | 생략 가능 (기본 `()`) | 실행한 도구 이름 순서 |
| `warnings` | `tuple[str, ...]` | 생략 가능 (기본 `()`) | 실행 경고 |
| `message` | `str` | 생략 가능 (기본 `''`) | 안내 메시지 |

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

`ValueLookup.period_in(report_year: int) -> Period | None`은 요청 결산연도와 보고연도의 차이를 기간 슬롯으로 변환한다. 실제 결산연도 확인 및 대체 여부는 조회 처리에서 검증한다.

`ToolOutcomeStatus`는 `Literal['OK', 'PARTIAL', 'NEED_CLARIFICATION', 'UNSUPPORTED']`이며 `agent/tools.py`에 정의된다.

### 5.3 계획 예시 및 결과 조합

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

NEED_CLARIFICATION/UNSUPPORTED는 검색 요청 None, 기업코드 빈 tuple, needs_analysis=False, 이유 필수. 응답의 네 결과 패널은 모두 None. PARTIAL은 주 결과 확보 이후에만 사용한다. ANALYZE의 unavailable 결과와 관련 정책은 [SDS](02_SDS.md) 및 [API 명세](06_API_SPEC.md)을 따른다.

### 5.4 후속 질문 처리 (F14)

- 전체 대화 기록이 아닌 채팅방별 마지막 유효 Context를 누적 갱신한다. 서버는 요청 단위로 실행하며 DB/새 API/전체 기록 전달을 추가하지 않는다.
- `corp_codes`, `last_intent`는 기존 필수 필드 유지. `last_period`와 `last_search`는 생략 가능하며 null은 금지한다. `last_search`가 있으면 `last_period`도 필요하다. 구버전 기록에서 기간이 없으면 current를 기본으로 사용한다.
- `ContextSearch`는 AppliedSearch의 query, currency, fs_div, filters, trends, sort를 모두 포함한다. 기간은 last_period, 페이지와 건수는 저장하지 않는다. 기존 타입·제약 재사용.
- 새 질문의 명시값 > 후속 질문에 한해 기존 문맥 > 기존 기본값. 독립 질문은 이전 검색 조건을 자동 적용하지 않는다. 명시 기업 우선. 모호한 참조는 NEED_CLARIFICATION.
- `그중`은 AND로 추가, `바꿔줘`는 해당 지표의 기존 조건만 교체(동일 지표 범위 전체); 나머지 유지. 동일 추세 조건은 중복 추가하지 않으며 상충하는 방향 또는 대상 불명확 시 재질문. 합쳐진 SearchRequest 전체를 다시 검증한다. 조건/기간 변경 시 page=1, 건수 생략 시 page_size=20. 기존 최대 조건 수 및 통화/FS 정책 유지.
- LLM 해석 및 규칙 기반 처리에 동일한 문맥 계승·교체 규칙을 적용한다. 실행 전 명시 조건과 계승 대상의 누락·충돌을 검증하고, 안전하게 해석할 수 없으면 재질문한다.
- OK/PARTIAL에서 유효 주 결과에 실제 적용한 기간을 기록. SEARCH는 search.applied에서 조건을 복사하고 기존 기업 저장 제한 유지. DETAIL/COMPARE/ANALYZE로 전환하면 last_search 생략. 기간은 검증된 실행 계획 및 결과 기준. 재질문/미지원은 검증된 이전 Context를 유지, HTTP 오류/취소/오래된 응답은 프론트가 기존 문맥 유지.
- 마지막 지표 저장은 제외. `그럼 당기는?`처럼 지표가 필요한 조회에서 기간만 제시하면 재질문한다. 검색 문맥에서 `그 조건 그대로 전기로`는 기존 검색 조건 유지. 전체 이력 참조 및 특정 과거 대화 복귀는 제외.
- 신규 채팅방은 기존 초기 기업 선택 정책 외 기간/검색 조건 없이 시작. 방 전환·새 채팅·삭제 시 이전 요청을 취소·무효화한다. 취소 또는 무효화된 응답은 기록·Context·활성 방을 변경하지 않는다. 프론트는 유효 응답 Context를 방별로 그대로 저장하고 다음 요청에 전달한다. 표시 조건은 search.applied 기준.

검색 성공 시 `corp_codes`는 분석 결과가 있으면 그 대상 최대 5개를 보관하며, 분석이 없으면 빈 리스트이다.

## 6. 오류 처리 및 HTTP 경계

### 6.1 내부 예외 및 상태

| 상황 | 내부 처리 | HTTP/Agent 경계 |
|---|---|---|
| 계정 누락/금액 충돌/기간 불일치 | Value.status + None + warnings, 근거 보존 | 정상 200, N/A |
| 기업 또는 근거 미존재 | 도메인 오류 | 직접 404, Agent의 기업 모호성/미존재는 재질문 |
| 비교 기준 불일치 | INCOMPATIBLE_BASIS | 직접 409, Agent는 NEED_CLARIFICATION |
| 요청 타입/범위 오류 | D의 Pydantic/의미 검사 | 422 VALIDATION_ERROR |
| 데이터 준비 실패 | DATA_NOT_READY | 503 |
| 예기치 않은 오류 | 도메인/예외 경계 | 500 INTERNAL_ERROR; 주 결과 이후 선택 분석 실패는 PARTIAL |
| LLM timeout/형식/근거 오류 | 규칙 기반 fallback, 사실 없으면 unavailable | 정상 분석/Agent 결과 규칙 유지 |

| 내부 예외 (`core/errors.py`) | 코드 |
|---|---|
| `ValidationDomainError` | VALIDATION_ERROR |
| `CompanyNotFoundError` | COMPANY_NOT_FOUND |
| `EvidenceNotFoundError` | EVIDENCE_NOT_FOUND |
| `IncompatibleBasisError` | INCOMPATIBLE_BASIS |
| `DataNotReadyError` | DATA_NOT_READY |
| `InternalDomainError` | INTERNAL_ERROR |
| `LLMTimeoutError`, `LLMInvalidOutputError`, `LLMProviderError` | LLMError 계열; fallback 처리 대상 |

도메인 모듈은 HTTPException을 직접 생성하지 않는다. `DomainError`의 code, status_code, message, details를 HTTP 경계에서 공통 오류 응답으로 변환한다. `UNIT_SCALE_UNVERIFIED` 등 경고는 관련 계산·분석 및 응답에 전달한다.

### 6.2 HTTP 변환

외부 스키마는 [api_contract.json](contracts/api_contract.json), 필드 설명은 [06_API_SPEC.md](06_API_SPEC.md)에 있다. 아래 표는 내부 타입과 연결 관계이며 별도 API를 추가하지 않는다.

| HTTP | 외부 입력 | 내부 호출 | 외부 출력 / 전체 예시 |
|---|---|---|---|
| GET /health | 없음 | 준비 상태 | [HealthResult](contracts/responses/health_200.json) |
| POST /api/v1/companies/search | SearchRequest (기본값 생략 가능) | FinanceService.screen(정규 SearchRequest) | [SearchResult](contracts/responses/search_initial_200.json) |
| GET /api/v1/companies/{corp_code} | path 코드 | FinanceService.detail | [DetailResult](contracts/responses/detail_200.json) |
| GET /api/v1/evidence/{evidence_id} | path ID | DataRepository.get_evidence | [Evidence](contracts/responses/evidence_200.json) |
| POST /api/v1/compare | CompareRequest | FinanceService.compare(정규 요청) | [CompareResult](contracts/responses/compare_200.json) |
| POST /api/v1/analyze | AnalyzeRequest | detail/compare → AnalysisFacts → generate | [AnalysisResult](contracts/responses/analyze_200.json) |
| POST /api/v1/agent/query | AgentRequest | AgentService.run | [AgentResponse](contracts/responses/agent_200.json) |

`AnalyzeRequest`는 HTTP 전용 모델이다(corp_codes 1~5개, period 기본 current, question 기본 빈 문자열·최대 1000자). `HealthResult`, `ErrorResponse`, `ErrorDetail`도 HTTP 전용이며 06_API_SPEC에 정의돼 있다. `AppliedSearch`는 내부의 정규 `SearchRequest`에 해당한다. `AccountBundle`, `AnalysisFacts`, `ScreenIndex`, `QueryPlan`은 외부 응답 모델이 아니다.

| 내부 | HTTP JSON | 예시 |
|---|---|---|
| Decimal 금액 | 문자열 | Decimal('123.45') → "123.45" |
| Decimal 비율/차이(pp) | 소수 두 자리 문자열 | Decimal('13.075') → "13.08" |
| None | null | 결측값, 사용하지 않는 Agent 패널 |
| tuple | 배열 | ('id1', 'id2') → ["id1", "id2"] |
| frozen dataclass | 명시적 Pydantic 응답 | 필드별 변환·검증, 임의 dict 반환 금지 |

`Decimal`을 단순 `float()`로 변환하지 않는다. 비율·평균·중앙값·차이 반올림 규칙은 DATA SPEC/SDS를 따른다. 내부 구조와 wire 구조에 이름이 겹쳐도 서로 다른 계층이다. `dataclasses.asdict`만으로 wire 변환이 끝난 것으로 간주하지 않는다.

`ToolExecutionResult`, `ValueLookup`은 내부 실행 모델이다. `ContextSearch`는 Context를 통해 HTTP 경계를 오간다. HTTP 필드 상세 및 예시는 06_API_SPEC에서 관리한다. 외부 계약의 중앙값 필드는 06_API_SPEC을 따른다.

계약 변경 시 관련 담당자와 합의하고 참조 코드, 영향받는 명세 및 시험을 함께 갱신한다. 시험 기준은 [시험 계획](09_TEST_PLAN.md)을 따른다.
