# API SPEC | 요청·응답 통합 명세

v8.1 · 2026-12-14 · D 계약 / B·C 생성 로직 / A 화면 연결

**사용 방법:** 필요한 API 하나를 선택한다. 요청 → 내부 처리 → 응답 예시 → 전체 필드 → 예외·시험 순서로 읽는다. 중첩 객체는 같은 문서의 공통 모델 링크로 이동한다. 큰 JSON 예시는 발췌이며 실제 구현에는 전체 fixture를 사용한다.

내부 Python 계약과 HTTP 변환은 [05_INTERNAL_INTERFACE_SPEC.md](05_INTERNAL_INTERFACE_SPEC.md), 데이터 및 계산 기준은 [03_DATA_SPEC.md](03_DATA_SPEC.md), 조회 범위는 [04_DATABASE_SPEC.md](04_DATABASE_SPEC.md)를 참고한다. 이 문서는 외부 HTTP 요청·응답 계약을 정의한다.

## 빠른 찾기
| Method | Path | 요청 | 응답 | HTTP 오류 |
|---|---|---|---|---|
| GET | `/health` | 없음 | HealthResult | 503,500 |
| POST | `/api/v1/companies/search` | SearchRequest | SearchResult | 422,503,500 |
| GET | `/api/v1/companies/{corp_code}` | corp_code | DetailResult | 422,404,503,500 |
| GET | `/api/v1/evidence/{evidence_id}` | evidence_id | Evidence | 422,404,503,500 |
| POST | `/api/v1/compare` | CompareRequest | CompareResult | 422,404,409,503,500 |
| POST | `/api/v1/analyze` | AnalyzeRequest | AnalysisResult | 422,404,409,503,500 |
| POST | `/api/v1/agent/query` | AgentRequest | AgentResponse | 422,503,500 |

- [1. 서버 준비 상태](#1-서버-준비-상태)
- [2. 기업 검색](#2-기업-검색)
- [3. 기업 상세](#3-기업-상세)
- [4. 재무 데이터 근거 조회](#4-재무-데이터-근거-조회)
- [5. 기업 비교](#5-기업-비교)
- [6. AI 재무 분석](#6-ai-재무-분석)
- [7. Agent 자연어 질의](#7-agent-자연어-질의)

## 공통 HTTP 계약
계약 기준은 [API 계약서](contracts/api_contract.json)(OpenAPI 3.1 형식, 7개 경로)이다. 파일 이름과 FastAPI의 자동 생성 URL `/openapi.json`은 구분한다. `contracts/types.ts`는 동일 스키마의 TypeScript 타입, `contracts/mock_examples.json`은 전체 합성 응답과 오류 예시다. JSON 예시를 실제 재무 수치로 사용하지 않는다. 구현 후 FastAPI `/openapi.json`과 설계 계약을 대조한다. 불일치는 D 주관 합의 후 모든 파일에 함께 반영한다.

- Base URL: 개발 `http://localhost:8000`; `/health` 외 모든 업무 경로는 `/api/v1`. 요청/응답 `application/json`(UTF-8), GET은 body 없음, POST는 JSON 객체 body 필수. 성공 200은 응답 객체 자체이며 `data` 래퍼 없음. 인증 없음(로컬 MVP). 오류는 공통 envelope.
- 요청 객체의 정의되지 않은 키 금지, 타입 강제 변환 금지(정수는 JSON 정수, 금액/필터는 문자열). DecimalString 정규식 `^-?(0|[1-9][0-9]*)(\.[0-9]+)?(?![\s\S])`, 최대 128자. 쉼표, 지수, NaN, Infinity 금지. 결과 수치와 null은 구분. 비율 10%는 `"10"` 또는 `"10.00"`.
- 기업코드 8자리 숫자 문자열, 종목코드 6자리 영숫자 문자열, 공시번호 14자리 숫자 문자열. 통화 KRW/USD/CNY/JPY, FS CFS/OFS, 기간 current/previous/two_back. 결산일 추정 금지. 금액은 기본 통화 단위 ×1 가정이며 표본 검증 한계 및 비교 결산기간 미검증은 warnings에 표시. 종목코드는 대문자 영숫자만 허용한다.
- 모델의 정확한 필드·enum·필수 여부·배열 개수는 API 계약서 기준. 검색 요청은 기본값이 적용된 전체 조건을 응답 applied로 반환한다. nullable은 명시된 필드만 허용. 명시적으로 선택인 필드(`medians`, Context의 `last_period`, `last_search`)를 제외한 응답 필드는 필수이며 배열은 허용되는 경우에만 `[]`를 반환한다(고정 개수 배열은 결측 슬롯도 유지).

### 통화·금액 연동
- 통화는 KRW/USD/CNY/JPY 정확 일치만 허용(그 외 422). 최초 검색 `{}`은 KRW, 외화는 `{"currency":"USD"}` 등으로 명시한다. 통화 변경 시 기존 금액 필터 및 기업 비교 선택을 초기화하거나 명시적으로 재입력한다. 혼합 통화 비교는 409, Agent는 NEED_CLARIFICATION.
- API 금액은 기본 통화 단위 문자열(×1), 원화 100억 원 이상은 `{"currency":"KRW","filters":[{"key":"revenue","op":"gte","value":"10000000000"}]}`. 외화도 선택 통화로 동일한 표시 배율을 적용할 수 있으나 환율 환산은 하지 않는다. 비율 필터는 기존 % 기준이며 단위 배율을 적용하지 않는다.
- `UNIT_SCALE_UNVERIFIED`는 현재 원본의 표본 기반 단위 가정 한계를 나타낸다. 검색(빈 결과 포함), 상세, 비교, 유효 분석 및 해당 Agent 패널의 상위 응답에 반드시 포함한다. unavailable 단독·재질문·미지원은 예외. Evidence·Health는 기존 구조상 warnings가 없어 추가하지 않는다. 프론트는 근거 모달에도 공통 단위 가정 안내를 적용한다.
- 48개 HTTP 시나리오 외의 [외화 독립 합성 예제](contracts/currency_examples.json)는 USD/CNY/JPY 검색·상세, USD 동일 통화 비교 및 각각의 근거를 포함한다. 실제 외화 회사 및 실제 검색 엔진의 결과는 아니다. [외화 검사](contracts/validate_currency.py)와 기존 [부정 검사](contracts/validate_negative.py)를 실행한다.

### 공통 조회 범위
검색·상세·비교·분석·Agent 모두 B의 동일 상장 매칭 집합을 사용한다. 제외된 기업의 직접 상세/비교/분석은 기존 COMPANY_NOT_FOUND(404), Agent는 기존 미존재/재질문 정책, 제외 근거는 EVIDENCE_NOT_FOUND(404). 검색 `excluded_missing`은 상장 후보 내 기존 결측 의미를 유지하며 상장 제외 기업을 포함하지 않는다. 마지막 정상 목록이 있으면 KRX 장애만으로 503을 반환하지 않는다. 정상 목록이 없거나 DB가 미준비면 기존 503. JSON 예제는 합성 데이터이며 실제 기업 수를 강제하지 않는다. 거래정지·실시간 상장 확인 및 KRX 갱신일 UI 필드는 제공하지 않는다. [04_DATABASE_SPEC.md](04_DATABASE_SPEC.md).

## 1. 서버 준비 상태

React 앱 시작 시 서버가 데이터를 로드했는지 확인한다.

**① 요청 (React → FastAPI)**

`GET /health`

요청 body 없음.

경로 변수 및 query parameter 없음.

**백엔드 처리**

로드된 메타데이터 반환. ETL/메타데이터 실패 503; LLM 키는 별개.

**② 응답 (FastAPI → React) · HTTP 200**

```json
{
  "status": "ready",
  "dataset_hash": "0000000000000000000000000000000000000000000000000000000000000000",
  "company_count": 3
}
```

[전체 응답 JSON 열기](contracts/responses/health_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### HealthResult
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `status` | `ready` | — | 준비 완료 상태; ready만 반환 |
| `dataset_hash` | `string` | 정규식: ^[a-f0-9]{64}(?![\s\S]) | 현재 로드된 DART 원본 CSV SHA-256; 개발 진단 (KRX 갱신과 독립) |
| `company_count` | `integer` | 최솟값 0 | 상장 매칭 분석 대상 기업 수(통화 필터 전); 상태 배너 |

> 화면: 데이터 준비 완료 · 기업 3개

**④ 예외 및 구현 주의**

503이면 준비 실패 안내 및 재시도. LLM 준비 여부를 판단하는 응답은 아니다.

**⑤ 담당 및 테스트**

D: main.py, api/deps.py → 준비 상태; A: App.tsx  
D: test_api.py, test_contract.py / A: client.test.ts

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| health_200 | 200 | [JSON](contracts/responses/health_200.json) | 준비 완료 및 기업 수 |
| health_503 | 503 | [JSON](contracts/responses/health_503.json) | 준비 실패 및 재시도 |
| health_500 | 500 | [JSON](contracts/responses/health_500.json) | 서버 오류·request_id 표시 |

---

## 2. 기업 검색

영업이익이 3기간 연속 감소한 기업을 찾는다.

**① 요청 (React → FastAPI)**

`POST /api/v1/companies/search`

```json
{"currency": "KRW", "trends": [{"key": "operating_income", "direction": "decreasing"}]}
```

**요청 필드 — SearchRequest**

| 필드 | 타입 | 필수 | 기본값 | 제한 / 의미 |
|---|---|---|---|---|
| `query` | `string` | 선택 | `""` | 최대 길이 100; 이름 부분일치/코드 정확일치 |
| `currency` | `Currency` | 선택 | `"KRW"` | 단일 통화 |
| `fs_div` | `FsDiv` / `null` | 선택 | `null` | null이면 연결/별도 모두 탐색 |
| `period` | `Period` | 선택 | `"current"` | 선택 기간 슬롯 |
| `filters` | [Filter](#filter)[] | 선택 | `[]` | 최대 개수 10; AND 수치 조건 |
| `trends` | [Trend](#trend)[] | 선택 | `[]` | 최대 개수 2; 중복 금지; 3기간 엄격 증가·감소; 같은 key 중복 금지 |
| `sort` | [Sort](#sort) | 선택 | `{"key":"revenue","direction":"desc"}` | 정렬 기준 |
| `page` | `integer` | 선택 | `1` | 최솟값 1; 최댓값 1000000; 페이지 번호 |
| `page_size` | `integer` | 선택 | `20` | 최솟값 1; 최댓값 100; 페이지 크기 |

필터·추세·정렬 중첩 타입: [Filter](#filter), [Trend](#trend), [Sort](#sort).

**메인 화면 초기 조회 (v7)**

`POST /api/v1/companies/search`에 JSON 객체 `{}`를 보내면 모든 기본값을 적용하여 무필터 첫 페이지를 반환한다. 요청 body 자체 생략은 계약이 아니며 Content-Type은 application/json이다. 기본 KRW 범위에서 20개까지 반환하고 `total`은 전체 통과 기업 수, `rows`는 현재 페이지, `averages`와 `medians`는 페이지 이전 전체 집합을 사용한다. 누락 재무값만으로 기업을 제외하지 않는다. 별도 목록 GET API는 추가하지 않는다. 실제 결과는 [초기 응답 예시](contracts/responses/search_initial_200.json)와 동일 구조이나 기업/건수는 원본 데이터에 따라 달라진다. 예시에는 합성 기업 3개만 있다.

**백엔드 처리**

요청 기본값 정규화 → ScreenIndex 검색 → 필터/추세 AND → 정렬/평균·중앙값/페이지 → applied 포함 반환. 상세 규칙은 [데이터 명세 6.1절](03_DATA_SPEC.md#61-검색-및-통계-f03-f04-f06).

**② 응답 (FastAPI → React) · HTTP 200**

아래는 핵심 필드만 발췌한 구조 설명용 JSON이다. 실제 반환은 전체 파일을 사용한다.

```json
{
  "applied": {
    "query": "",
    "currency": "KRW",
    "fs_div": null,
    "period": "current",
    "filters": [],
    "trends": [{"key": "operating_income", "direction": "decreasing"}],
    "sort": {"key": "revenue", "direction": "desc"},
    "page": 1,
    "page_size": 20
  },
  "universe_count": 3,
  "total": 3,
  "excluded_missing": 0,
  "page": 1,
  "page_size": 20,
  "rows": [
    {
      "company": {"corp_code": "00000001", "corp_name": "예시기업 1"},
      "values": [
        {
          "key": "operating_margin",
          "period": "current",
          "period_label": "제3기",
          "value": "10.00",
          "unit": "%",
          "status": "OK",
          "evidence_ids": ["mock-00000001-operating_income-current", "mock-00000001-revenue-current"],
          "warnings": []
        }
      ]
    }
  ],
  "averages": [
    {"key": "operating_margin", "value": "9.00", "count": 3},
    {"key": "debt_ratio", "value": "57.14", "count": 2}
  ],
  "medians": [
    {"key": "operating_margin", "value": "9.00", "count": 3},
    {"key": "debt_ratio", "value": "57.14", "count": 2}
  ],
  "warnings": ["MOCK_DATA", "UNIT_SCALE_UNVERIFIED", "TREND_ALL_PERIODS"]
}
```

[전체 응답 JSON 열기](contracts/responses/search_200.json)

**③ 응답 전체 필드 및 화면 사용처** (`medians`만 선택)

#### SearchResult
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `applied` | [AppliedSearch](#appliedsearch) | — | 기본값까지 반영한 조건; 필터 UI 동기화 |
| `universe_count` | `integer` | 최솟값 0 | 상장 매칭 분석 대상 기업 수(통화 필터 전); 검색 대상 안내 |
| `total` | `integer` | 최솟값 0 | 필터 통과 전체 기업 수; 페이지 계산 |
| `excluded_missing` | `integer` | 최솟값 0 | 결측으로 제외된 기업 수; 안내 |
| `page` | `integer` | 최솟값 1 | 응답 페이지 번호 |
| `page_size` | `integer` | 최솟값 1, 최댓값 100 | 응답 페이지 크기 |
| `rows` | [SearchRow](#searchrow)[] | 최대 개수 100 | 현재 페이지 기업 목록; 빈 배열 허용 |
| `averages` | [Average](#average)[] | 정확히 6개 | 전체 통과 기업의 6개 비율 평균 |
| `medians` | [Median](#median)[] | 선택, 제공 시 정확히 6개, null 금지 | 전체 통과 기업의 6개 비율 중앙값 |
| `warnings` | `Warning[]` | 중복 금지 | 검색/혼합 FS/단위/추세 한계 안내 |

**화면 예시 (합성 데이터)**

검색 3건 · 중앙값 영업이익률 9.00% (3개) · 중앙값 부채비율 57.14% (2개)

| 기업명 | 매출액(KRW) | 영업이익률 | 부채비율 |
|---|---:|---:|---:|
| 예시기업 1 | 100 | 10.00% | 57.14% |
| 예시기업 2 | 100 | 9.00% | 57.14% |
| 예시기업 3 | 100 | 8.00% | N/A |

**④ 예외 및 구현 주의**

`rows`는 기업당 values 15개와 series 2개를 포함한다. 평균·중앙값은 페이지와 무관하게 전체 통과 기업의 유효 원값으로 계산하고 wire 변환 시 소수 둘째 자리까지 반올림한다. 중앙값은 홀수 표본의 가운데 값, 짝수 표본의 가운데 두 값의 평균이다. 통계별 표본 수가 0이면 value=null, count=0이다. UI는 medians가 제공되면 중앙값, 생략되면 averages를 표시한다. total=0이면 빈 결과; 페이지 초과 시 total과 두 통계는 유지하고 1페이지 이동한다. 결측을 0으로 바꾸지 않는다.

`excluded_missing`은 기본 조건을 통과하고 명시적인 필터 실패 없이 결측으로 제외된 수. `TREND_ALL_PERIODS` 경고를 표시한다.

**⑤ 담당 및 테스트**

C: finance/screening.py → D: api/companies.py → A: ExplorePage.tsx  
C: test_screening.py / D: test_api.py, test_contract.py / A: pages.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| search_initial_200 | 200 | [JSON](contracts/responses/search_initial_200.json) | 최초 접속, 필터 없음, 첫 페이지 |
| search_200 | 200 | [JSON](contracts/responses/search_200.json) | 기업 목록·중앙값·페이지 |
| search_empty_200 | 200 | [JSON](contracts/responses/search_empty_200.json) | 전체 0건, 중앙값 N/A, 빈 결과 안내 |
| search_page_overflow_200 | 200 | [JSON](contracts/responses/search_page_overflow_200.json) | 전체 3건 유지, 현재 페이지 비어 있음, 1페이지 이동 |
| search_422 | 422 | [JSON](contracts/responses/search_422.json) | 입력 수정 안내 |
| search_503 | 503 | [JSON](contracts/responses/search_503.json) | 준비 실패 및 재시도 |
| search_500 | 500 | [JSON](contracts/responses/search_500.json) | 서버 오류·request_id 표시 |

---

## 3. 기업 상세

검색 결과의 기업 코드를 선택하면 해당 기업의 3기간 재무 데이터를 반환한다.

**① 요청 (React → FastAPI)**

`GET /api/v1/companies/00000001`

요청 body 없음.

경로 변수: `corp_code` 필수, [CorpCode](#공통-스칼라-및-코드) (8자리 숫자 문자열). query parameter 없음.

**백엔드 처리**

기업 조회 → 9계정×3기간 및 6지표×3기간 → 15개 시리즈. 기업 부재만 404; 계정 결측은 200. 키 순서는 공통 코드, 기간은 two_back→previous→current.

**② 응답 (FastAPI → React) · HTTP 200**

아래는 핵심 필드만 발췌한 구조 설명용 JSON이다. 실제 반환은 전체 파일을 사용한다.

```json
{
  "company": {"corp_code": "00000001", "corp_name": "예시기업 1"},
  "accounts": [
    {
      "key": "operating_income",
      "period": "current",
      "period_label": "제3기",
      "value": "10",
      "unit": "KRW",
      "status": "OK",
      "evidence_ids": ["mock-00000001-operating_income-current"],
      "warnings": []
    }
  ],
  "metrics": [
    {
      "key": "operating_margin",
      "period": "current",
      "period_label": "제3기",
      "value": "10.00",
      "unit": "%",
      "status": "OK",
      "evidence_ids": ["mock-00000001-operating_income-current", "mock-00000001-revenue-current"],
      "warnings": []
    }
  ],
  "series": [
    {
      "key": "operating_income",
      "points": [
        {"period": "two_back", "value": "30", "unit": "KRW"},
        {"period": "previous", "value": "20", "unit": "KRW"},
        {"period": "current", "value": "10", "unit": "KRW"}
      ]
    }
  ],
  "warnings": ["MOCK_DATA", "UNIT_SCALE_UNVERIFIED"]
}
```

[전체 응답 JSON 열기](contracts/responses/detail_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### DetailResult
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `company` | [CompanyRef](#companyref) | — | 기업 헤더와 식별 정보 |
| `accounts` | [Value](#value)[] | 최소 개수 27, 최대 개수 27 | 9계정 × 3기간; 재무제표 |
| `metrics` | [Value](#value)[] | 최소 개수 18, 최대 개수 18 | 6비율 × 3기간; 지표 카드 |
| `series` | [Series](#series)[] | 최소 개수 15, 최대 개수 15 | 15개 지표별 3기간; 차트 |
| `warnings` | `Warning[]` | 중복 금지 | 기업 단위 한계 및 경고 |

**화면 예시**

예시기업 1 · 당기 영업이익률 10.00%

| 영업이익(KRW) | 전전기 | 전기 | 당기 |
|---|---:|---:|---:|
| 값 | 30 | 20 | 10 |

차트도 같은 `series`의 값으로 30 → 20 → 10을 표시한다.

**④ 예외 및 구현 주의**

별도 분석 결과는 상세 응답에 덧붙이지 않고 AnalysisResult 상태로 관리한다. 기간 선택은 수신 데이터 안에서 처리하며 GET에 기간 파라미터를 추가하지 않는다. 값은 배열 위치가 아니라 key + period로 찾는다. period_label이 null이면 당기/전기/전전기 사용. 근거 ID가 있으면 근거 버튼 활성화.

**⑤ 담당 및 테스트**

B: data/repository.py → C: finance/service.py → D: api/companies.py → A: DetailPage.tsx  
B: test_repository.py, test_real_data.py / D: test_api.py, test_contract.py / A: pages.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| detail_200 | 200 | [JSON](contracts/responses/detail_200.json) | 재무 카드·표·차트 |
| detail_missing_200 | 200 | [JSON](contracts/responses/detail_missing_200.json) | 결측 셀 N/A, 다른 값 유지 |
| detail_422 | 422 | [JSON](contracts/responses/detail_422.json) | 입력 수정 안내 |
| detail_404 | 404 | [JSON](contracts/responses/detail_404.json) | 대상 없음 안내 |
| detail_503 | 503 | [JSON](contracts/responses/detail_503.json) | 준비 실패 및 재시도 |
| detail_500 | 500 | [JSON](contracts/responses/detail_500.json) | 서버 오류·request_id 표시 |

---

## 4. 재무 데이터 근거 조회

지표의 evidence_ids에 포함된 ID를 하나씩 조회한다.

**① 요청 (React → FastAPI)**

`GET /api/v1/evidence/mock-00000001-operating_income-current`

요청 body 없음.

경로 변수: `evidence_id` 필수, [EvidenceId](#공통-스칼라-및-코드) (URL-safe 1~128자). query parameter 없음.

**백엔드 처리**

동일 데이터 스냅샷의 ID로 원본 행을 조회. IS/CIS는 별도 근거, 없는 ID 404.

**② 응답 (FastAPI → React) · HTTP 200**

```json
{
  "evidence_id": "mock-00000001-operating_income-current",
  "company": {
    "corp_code": "00000001",
    "stock_code": "000001",
    "corp_name": "예시기업 1",
    "rcept_no": "20260301000001",
    "fs_div": "CFS",
    "currency": "KRW",
    "bsns_year": 2025,
    "reprt_code": "11011"
  },
  "sj_div": "IS",
  "account_id": "dart_OperatingIncomeLoss",
  "account_nm": "영업이익",
  "account_detail": "-",
  "period": "current",
  "period_label": "제3기",
  "amount": "10",
  "raw_amount": "10",
  "source_row_ids": [7]
}
```

[전체 응답 JSON 열기](contracts/responses/evidence_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### Evidence
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `evidence_id` | `EvidenceId` | — | 근거 ID; 요청 ID와 일치 |
| `company` | [CompanyRef](#companyref) | — | 근거가 속한 기업과 공시 기준 |
| `sj_div` | `BS / IS / CIS / CF` | — | 재무제표 구분(BS/IS/CIS/CF) |
| `account_id` | `string` | — | 원본 계정 ID |
| `account_nm` | `string` | — | 원본 계정명 |
| `account_detail` | `-` | — | 원본 상세 계정 구분(현재 -) |
| `period` | `Period` | — | 기간 슬롯 |
| `period_label` | `string / null` | — | 원본 기간 라벨 또는 null |
| `amount` | `DecimalString / null` | — | 정규화 원본 금액; null 허용 |
| `raw_amount` | `string` | — | 원본 금액 문자열; 빈값도 그대로 |
| `source_row_ids` | `integer[]` | 최소 개수 1, 중복 금지 | 헤더 제외 1기반 원본 레코드 번호; 물리 파일 줄 번호 아님 |

> 근거 모달: 예시기업 1 / 손익계산서(IS) / 영업이익 / 제3기 / 10 KRW / 원천 레코드 7

**④ 예외 및 구현 주의**

ID를 URL 인코딩한다. raw_amount가 빈 문자열이면 원문 빈값을 표시한다. 여러 근거 중 하나가 실패해도 나머지는 유지하고 실패한 ID만 재시도한다. source_row_ids는 CSV 헤더 제외 1기반 레코드 번호이며 물리 줄 번호가 아니다. 합성 예시 번호를 실제 CSV 근거로 사용하지 않는다. 원문은 운영 입력 CSV 문자열이며 최초 공시 원문임을 보장하지 않는다.

**⑤ 담당 및 테스트**

B: data/repository.py → D: api/companies.py → A: FinanceTable.tsx  
B: test_repository.py / D: test_api.py, test_contract.py / A: FinanceTable.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| evidence_200 | 200 | [JSON](contracts/responses/evidence_200.json) | 근거 모달 |
| evidence_422 | 422 | [JSON](contracts/responses/evidence_422.json) | 입력 수정 안내 |
| evidence_404 | 404 | [JSON](contracts/responses/evidence_404.json) | 대상 없음 안내 |
| evidence_503 | 503 | [JSON](contracts/responses/evidence_503.json) | 준비 실패 및 재시도 |
| evidence_500 | 500 | [JSON](contracts/responses/evidence_500.json) | 서버 오류·request_id 표시 |

---

## 5. 기업 비교

2~5개 기업을 선택해 같은 기간의 지표를 비교한다.

**① 요청 (React → FastAPI)**

`POST /api/v1/compare`

```json
{"corp_codes": ["00000001", "00000002"], "period": "current"}
```

**요청 필드 — CompareRequest**

| 필드 | 타입 | 필수 | 기본값 | 제한 / 의미 |
|---|---|---|---|---|
| `corp_codes` | `CorpCode`[] | 필수 | — | 최소 개수 2; 최대 개수 5; 중복 금지; 고유 기업코드 배열; 입력 순서 유지 |
| `period` | `Period` | 선택 | `"current"` | 선택 기간 슬롯 |

**백엔드 처리**

2~5개 고유 기업 상세 조회 → currency/FS/bsns_year/reprt_code 일치 확인(불일치 409) → 첫 기업 기준 차이(대상−기준)와 한계 경고.

**② 응답 (FastAPI → React) · HTTP 200**

아래는 핵심 필드만 발췌한 구조 설명용 JSON이다. 실제 반환은 전체 파일을 사용한다.

```json
{
  "period": "current",
  "companies": [
    {
      "company": {"corp_code": "00000001", "corp_name": "예시기업 1"},
      "metrics": [{"key": "operating_margin", "period": "current", "value": "10.00", "unit": "%"}]
    },
    {
      "company": {"corp_code": "00000002", "corp_name": "예시기업 2"},
      "metrics": [{"key": "operating_margin", "period": "current", "value": "9.00", "unit": "%"}]
    }
  ],
  "differences": [
    {
      "base_corp_code": "00000001",
      "target_corp_code": "00000002",
      "key": "operating_margin",
      "period": "current",
      "delta": "-1.00",
      "unit": "pp"
    }
  ],
  "warnings": ["MOCK_DATA", "UNIT_SCALE_UNVERIFIED", "PERIOD_BASIS_UNVERIFIED"]
}
```

[전체 응답 JSON 열기](contracts/responses/compare_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### CompareResult
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `period` | `Period` | — | 비교 선택 기간 |
| `companies` | [DetailResult](#detailresult)[] | 최소 개수 2, 최대 개수 5 | 입력 순서의 2~5개 전체 상세 응답 |
| `differences` | [Difference](#difference)[] | 최소 개수 15, 최대 개수 60 | 첫 기업 기준 대상별 15개 차이 |
| `warnings` | `Warning[]` | 중복 금지 | 비교 결산기간 및 단위 한계 |

| 지표 | 예시기업 1 (기준) | 예시기업 2 | 차이(대상 − 기준) |
|---|---:|---:|---:|
| 영업이익률 | 10.00% | 9.00% | -1.00%p |

**④ 예외 및 구현 주의**

실제 companies에는 각 기업의 전체 상세 응답이 포함된다. 차이 개수는 (기업 수−1)×15. 화면에서 반올림된 수치를 빼서 차이를 재계산하지 않는다. 기준 불일치 409면 기업 선택을 수정한다. 이전 비교 결과를 새 선택의 결과로 표시하지 않는다.

**⑤ 담당 및 테스트**

C: finance/comparison.py → D: api/analysis.py → A: ComparePage.tsx  
C: test_comparison.py / D: test_api.py, test_contract.py / A: pages.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| compare_200 | 200 | [JSON](contracts/responses/compare_200.json) | 비교표·차이·그래프 |
| compare_422 | 422 | [JSON](contracts/responses/compare_422.json) | 입력 수정 안내 |
| compare_404 | 404 | [JSON](contracts/responses/compare_404.json) | 대상 없음 안내 |
| compare_409 | 409 | [JSON](contracts/responses/compare_409.json) | 비교 기준 수정 안내 |
| compare_503 | 503 | [JSON](contracts/responses/compare_503.json) | 준비 실패 및 재시도 |
| compare_500 | 500 | [JSON](contracts/responses/compare_500.json) | 서버 오류·request_id 표시 |

---

## 6. AI 재무 분석

선택 기업의 재무 수치로 분석 보고서를 생성한다.

**① 요청 (React → FastAPI)**

`POST /api/v1/analyze`

```json
{"corp_codes": ["00000001"], "period": "current", "question": "영업이익 추세 분석"}
```

**요청 필드 — AnalyzeRequest**

| 필드 | 타입 | 필수 | 기본값 | 제한 / 의미 |
|---|---|---|---|---|
| `corp_codes` | `CorpCode`[] | 필수 | — | 최소 개수 1; 최대 개수 5; 중복 금지; 고유 기업코드 배열; 입력 순서 유지 |
| `period` | `Period` | 선택 | `"current"` | 선택 기간 슬롯 |
| `question` | `string` | 선택 | `""` | 최대 길이 1000; 자연어 질문 |

**백엔드 처리**

서버에서 상세/비교 재산출(다기업 기준 검증 409) → 검증된 사실로 설명 생성 → 근거 검증 → llm/fallback/unavailable. 외부 이유 및 투자 추천 금지.

**② 응답 (FastAPI → React) · HTTP 200**

```json
{
  "mode": "fallback",
  "summary": "예시기업 1의 영업이익이 세 기간에 걸쳐 감소했습니다.",
  "sections": [
    {
      "title": "수익성",
      "text": "영업이익 감소가 관찰됩니다. 외부 원인은 확인할 수 없습니다.",
      "evidence_ids": [
        "mock-00000001-operating_income-two_back",
        "mock-00000001-operating_income-previous",
        "mock-00000001-operating_income-current"
      ]
    }
  ],
  "warnings": ["MOCK_DATA", "UNIT_SCALE_UNVERIFIED"],
  "corp_codes": ["00000001"],
  "period": "current"
}
```

[전체 응답 JSON 열기](contracts/responses/analyze_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### AnalysisResult
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `mode` | `llm / fallback / unavailable` | — | llm/fallback/unavailable 배지 및 표시 분기 |
| `corp_codes` | `CorpCode[]` | 최소 개수 1, 최대 개수 5, 중복 금지 | 실제 분석 대상 코드; unavailable은 요청 대상 |
| `period` | `Period` | — | 분석 대상 기간 |
| `summary` | `string` | — | 요약 또는 분석 불가 이유 |
| `sections` | [AnalysisSection](#analysissection)[] | — | 제목·설명·근거 섹션; unavailable은 빈 배열 |
| `warnings` | `Warning[]` | 중복 금지 | 분석 한계 및 실패 경고 |

> 규칙 기반 분석 · 예시기업 1의 영업이익이 세 기간에 걸쳐 감소했습니다.
> 수익성: 영업이익 감소가 관찰됩니다. 외부 원인은 확인할 수 없습니다.

**④ 예외 및 구현 주의**

fallback은 대체 분석, unavailable은 불가 안내와 빈 sections. 기존 재무표를 지우지 않는다. 분석 본문은 HTML이 아닌 React 텍스트로 표시한다.

**⑤ 담당 및 테스트**

C: llm/generator.py → D: api/analysis.py → A: AnalysisPanel.tsx  
C: test_generator.py, test_live_llm.py / D: test_api.py, test_contract.py / A: pages.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| analyze_200 | 200 | [JSON](contracts/responses/analyze_200.json) | 규칙 기반 분석 배지·근거 |
| analyze_llm_200 | 200 | [JSON](contracts/responses/analyze_llm_200.json) | LLM 분석 표시 (합성) |
| analyze_unavailable_200 | 200 | [JSON](contracts/responses/analyze_unavailable_200.json) | 분석 불가 안내, 기존 재무 화면 유지 |
| analyze_422 | 422 | [JSON](contracts/responses/analyze_422.json) | 입력 수정 안내 |
| analyze_404 | 404 | [JSON](contracts/responses/analyze_404.json) | 대상 없음 안내 |
| analyze_409 | 409 | [JSON](contracts/responses/analyze_409.json) | 비교 기준 수정 안내 |
| analyze_503 | 503 | [JSON](contracts/responses/analyze_503.json) | 준비 실패 및 재시도 |
| analyze_500 | 500 | [JSON](contracts/responses/analyze_500.json) | 서버 오류·request_id 표시 |

---

## 7. Agent 자연어 질의

질문의 의도를 판정하고 해당 화면에 필요한 결과 객체를 반환한다.

**① 요청 (React → FastAPI)**

`POST /api/v1/agent/query`

```json
{"question": "최근 3기간 영업이익이 감소한 기업을 찾아줘"}
```

**요청 필드 — AgentRequest**

| 필드 | 타입 | 필수 | 기본값 | 제한 / 의미 |
|---|---|---|---|---|
| `question` | `string` | 필수 | — | 최소 길이 1; 최대 길이 1000; 공백만 입력 금지; 자연어 질문 |
| `context` | [Context](#context) | 선택 | — | 선택 문맥; corp_codes·last_intent 필수, last_period·last_search 선택 |

문맥 타입: [Context](#context). context는 생략 가능하지만 null은 허용하지 않는다. 문맥에서 사용한 코드도 검증하며 불명확하면 재질문한다.

**백엔드 처리**

질문/문맥 검증 → 계획 → 기업 해소 → 최대 4회 허용 도구(총 45초) → 허용된 결과 모델 조합. 불명확/비교 기준 불일치는 재질문; 데이터 미준비 503, 주 결과 없는 내부 장애 500.

**② 응답 (FastAPI → React) · HTTP 200**

아래는 핵심 필드만 발췌한 구조 설명용 JSON이다. 실제 반환은 전체 파일을 사용한다.

```json
{
  "intent": "SEARCH",
  "status": "OK",
  "message": "합성 데이터 3개 기업 검색 결과입니다.",
  "search": {"total": 3, "page": 1, "page_size": 20},
  "detail": null,
  "comparison": null,
  "analysis": null,
  "suggestions": ["예시기업 1을 분석해줘"],
  "context": {"corp_codes": [], "last_intent": "SEARCH", "last_period": "current", "last_search": {"query": "", "currency": "KRW", "fs_div": null, "filters": [], "trends": [{"key": "operating_income", "direction": "decreasing"}], "sort": {"key": "revenue", "direction": "desc"}}},
  "warnings": ["MOCK_DATA", "UNIT_SCALE_UNVERIFIED"]
}
```

[전체 응답 JSON 열기](contracts/responses/agent_200.json)

**③ 응답 전체 필드 및 화면 사용처** (모든 필드 필수)

#### AgentResponse
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `intent` | `Intent` | — | 판정 의도; 주 결과 유형 |
| `status` | `OK / PARTIAL / NEED_CLARIFICATION / UNSUPPORTED` | — | HTTP 200 내부 업무 상태 |
| `message` | `string` | — | 사용자에게 표시할 답변/재질문/한계 |
| `search` | [SearchResult](#searchresult) / null | — | 검색 표 및 적용 조건 또는 null |
| `detail` | [DetailResult](#detailresult) / null | — | 상세 카드/차트 또는 null |
| `comparison` | [CompareResult](#compareresult) / null | — | 비교표/차트 또는 null |
| `analysis` | [AnalysisResult](#analysisresult) / null | — | 분석 패널 또는 null |
| `suggestions` | `string[]` | 최대 개수 5 | 추천 질문; 선택 시 새 요청 |
| `context` | [Context](#context) | — | 서버가 반환한 다음 요청 문맥 |
| `warnings` | `Warning[]` | 중복 금지 | Agent 및 분석 제한 안내 |

**intent별 패널 (OK/PARTIAL일 때)**

| intent | 필수 패널 | 추가 가능 패널 |
|---|---|---|
| SEARCH | 검색 | 분석 |
| DETAIL | 상세 | 분석 |
| COMPARE | 비교 | 분석 |
| ANALYZE | 분석 | 상세 또는 비교 (둘 중 하나) |
| UNSUPPORTED | 없음 | 없음 |

예시 화면: “합성 데이터 3개 기업 검색 결과입니다.” + 2번 검색 화면. null인 패널은 렌더링하지 않는다.

| status | 처리 |
|---|---|
| OK | 주 결과 및 선택 결과 표시 |
| PARTIAL | 주 결과 유지, 실패/제한 메시지 표시 |
| NEED_CLARIFICATION | 재질문만 표시, 결과 4개 null |
| UNSUPPORTED | 범위 안내, 결과 4개 null |

**④ 예외 및 구현 주의**

HTTP 200이어도 status 확인 필수. SEARCH+analysis는 현재 페이지 최대 5개이며 analysis.corp_codes가 실제 분석 범위다. 요청 실패/취소 시 기존 문맥 유지. 사용되지 않는 패널은 계약에 따라 null이다.

NEED_CLARIFICATION / UNSUPPORTED에서는 결과 4개가 모두 null. PARTIAL은 확보된 주 결과를 유지하고 요청한 일부 분석 실패 이유를 표시한다. ANALYZE의 추가 detail/comparison은 대상 수에 맞는 하나만 허용한다. 규칙으로 완전한 검색을 수행했으면 OK 가능. 검색 결과의 context에는 단순 검색 시 빈 corp_codes, 상세/비교/분석한 기업만 포함한다. 재질문에서는 검증된 입력 문맥만 유지한다.

### 후속 질문 문맥 계약

- 전체 대화 기록이 아닌 채팅방별 마지막 유효 Context를 누적 갱신한다. 서버는 요청 단위로 실행하며 DB/새 API/전체 기록 전달을 추가하지 않는다.
- `corp_codes`, `last_intent`는 기존 필수 필드 유지. `last_period`와 `last_search`는 생략 가능하며 null은 금지한다. `last_search`가 있으면 `last_period`도 필요하다. 구버전 기록에서 기간이 없으면 current를 기본으로 사용한다.
- `ContextSearch`는 AppliedSearch의 query, currency, fs_div, filters, trends, sort를 모두 포함한다. 기간은 last_period, 페이지와 건수는 저장하지 않는다. 기존 타입·제약 재사용.
- 새 질문의 명시값 > 후속 질문에 한해 기존 문맥 > 기존 기본값. 독립 질문은 이전 검색 조건을 자동 적용하지 않는다. 명시 기업 우선. 모호한 참조는 NEED_CLARIFICATION.
- `그중`은 AND로 추가, `바꿔줘`는 해당 지표의 기존 조건만 교체(동일 지표 범위 전체); 나머지 유지. 동일 추세 조건은 중복 추가하지 않으며 상충하는 방향 또는 대상 불명확 시 재질문. 합쳐진 SearchRequest 전체를 다시 검증한다. 조건/기간 변경 시 page=1, 건수 생략 시 page_size=20. 기존 최대 조건 수 및 통화/FS 정책 유지.
- LLM 해석 및 규칙 기반 처리에 동일한 문맥 계승·교체 규칙을 적용한다. 실행 전 명시 조건과 계승 대상의 누락·충돌을 검증하고, 안전하게 해석할 수 없으면 재질문한다.
- OK/PARTIAL에서 유효 주 결과에 실제 적용한 기간을 기록. SEARCH는 search.applied에서 조건을 복사하고 기존 기업 저장 제한 유지. DETAIL/COMPARE/ANALYZE로 전환하면 last_search 생략. 기간은 검증된 실행 계획 및 결과 기준. 재질문/미지원은 검증된 이전 Context를 유지, HTTP 오류/취소/오래된 응답은 프론트가 기존 문맥 유지.
- 마지막 지표 저장은 제외. `그럼 당기는?`처럼 지표가 필요한 조회에서 기간만 제시하면 재질문한다. 검색 문맥에서 `그 조건 그대로 전기로`는 기존 검색 조건 유지. 전체 이력 참조 및 특정 과거 대화 복귀는 제외.
- 신규 채팅방은 기존 초기 기업 선택 정책 외 기간/검색 조건 없이 시작. 방 전환·새 채팅·삭제 시 이전 요청을 취소·무효화한다. 취소 또는 무효화된 응답은 기록·Context·활성 방을 변경하지 않는다. 프론트는 유효 응답 Context를 방별로 그대로 저장하고 다음 요청에 전달한다. 표시 조건은 search.applied 기준.

**⑤ 담당 및 테스트**

D: agent/router.py, tools.py, service.py, api/agent.py → A: AgentPage.tsx; C: 분석  
D: test_router.py, test_agent.py, test_api.py, test_contract.py / A: pages.test.tsx

아래 모든 시나리오의 status, body 및 기대 화면을 검증한다. 장애 주입 조건 및 정확한 요청은 [시나리오 원본](contracts/response_scenarios.json).

| 시나리오 | HTTP | 전체 JSON | 기대 화면 |
|---|---:|---|---|
| agent_200 | 200 | [JSON](contracts/responses/agent_200.json) | SEARCH 표·메시지 |
| agent_detail_200 | 200 | [JSON](contracts/responses/agent_detail_200.json) | 상세 카드·표 |
| agent_compare_200 | 200 | [JSON](contracts/responses/agent_compare_200.json) | 비교표·차이 |
| agent_analyze_200 | 200 | [JSON](contracts/responses/agent_analyze_200.json) | 분석 및 상세 |
| agent_partial_200 | 200 | [JSON](contracts/responses/agent_partial_200.json) | 상세 유지·분석 불가 표시 |
| agent_clarification_200 | 200 | [JSON](contracts/responses/agent_clarification_200.json) | 재질문 메시지, 결과 없음 |
| agent_unsupported_200 | 200 | [JSON](contracts/responses/agent_unsupported_200.json) | 미지원 메시지, 결과 없음 |
| agent_search_analysis_200 | 200 | [JSON](contracts/responses/agent_search_analysis_200.json) | 검색 표와 실제 분석 대상 표시 |
| agent_422 | 422 | [JSON](contracts/responses/agent_422.json) | 입력 수정 안내 |
| agent_503 | 503 | [JSON](contracts/responses/agent_503.json) | 준비 실패 및 재시도 |
| agent_500 | 500 | [JSON](contracts/responses/agent_500.json) | 서버 오류·request_id 표시 |

---

## 8. 공통 객체 모델

모든 필드는 필수이며 명시된 null만 허용한다. 아래 모델은 각 API에서 공유한다.

#### CompanyRef
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `corp_code` | `CorpCode` | — | 기업 식별/상세 URL 및 React key; 앞자리 0 유지 |
| `stock_code` | `string` | 정규식: ^[0-9A-Z]{6}(?![\s\S]) | 종목코드 표시; 숫자로 변환 금지 |
| `corp_name` | `string` | 최소 길이 1 | 기업명 표시 |
| `rcept_no` | `string` | 정규식: ^[0-9]{14}(?![\s\S]) | 공시 식별번호; 근거 모달 |
| `fs_div` | `FsDiv` | — | 연결(CFS)/별도(OFS) 기준 배지 |
| `currency` | `Currency` | — | 금액 통화 및 비교 조건 |
| `bsns_year` | `2025` | — | 사업보고서 기준 연도; 개별 기수의 달력연도 아님 |
| `reprt_code` | `11011` | — | 사업보고서 코드; 비교 기준 |

#### Value
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `Key` | — | 계정/지표 식별자; 키로 셀 선택 |
| `period` | `Period` | — | 기간 슬롯; 키+기간으로 선택 |
| `period_label` | `string / null` | — | 원본 기수 라벨; null이면 슬롯 이름 사용 |
| `value` | `DecimalString / null` | — | 서버 계산 금액/비율 문자열; null이면 N/A |
| `unit` | `KRW / USD / CNY / JPY / %` | — | 통화 기본 단위(×1 가정) 또는 %; 환율 변환 금지 |
| `status` | `Status` | — | 유효/결측/실패 상태; null 사유 |
| `evidence_ids` | `EvidenceId[]` | 중복 금지 | 근거 버튼에 사용할 모든 ID |
| `warnings` | `Warning[]` | 중복 금지 | 해당 값의 경고; 셀 또는 툴팁 |

#### Series
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `corp_code` | `CorpCode` | — | 차트 계열의 기업 식별자 |
| `key` | `Key` | — | 차트 지표 식별자 |
| `points` | [Value](#value)[] | 최소 개수 3, 최대 개수 3 | 오래된→최신 3개 Value; null 점 유지 |

#### Filter
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `Key` | — | 필터 대상 계정/지표 |
| `op` | `gte / lte / eq / gt / lt` | — | 비교 연산자 |
| `value` | `DecimalString` | — | 필터 기준 Decimal 문자열 |

#### Trend
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `revenue / operating_income` | — | 3기간 추세 대상 |
| `direction` | `increasing / decreasing / any_decrease / no_decrease` | — | 엄격 증가 / 엄격 감소 / 한 구간 이상 감소 / 두 구간 모두 비감소(동일 포함); 03의 기간·유효값 조건 적용 |

#### Sort
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `assets / liabilities / equity / current_assets / current_liabilities / revenue / operating_income / net_income / operating_cash_flow / operating_margin / net_margin / debt_ratio / current_ratio / revenue_growth / roe / corp_name` | — | 서버 정렬 키 |
| `direction` | `asc / desc` | — | 정렬 방향 |

#### AppliedSearch
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `query` | `string` | 최대 길이 100 | 실제 적용 검색어 |
| `currency` | `Currency` | — | 실제 적용 통화 |
| `fs_div` | `FsDiv / null` | — | 실제 적용 FS; null은 전체 |
| `period` | `Period` | — | 선택 기간 |
| `filters` | [Filter](#filter)[] | 최대 개수 10 | 적용 수치 필터 |
| `trends` | [Trend](#trend)[] | 최대 개수 2, 중복 금지 | 적용 3기간 추세 조건 |
| `sort` | [Sort](#sort) | — | 실제 정렬 조건 |
| `page` | `integer` | 최솟값 1, 최댓값 1000000 | 현재 페이지 |
| `page_size` | `integer` | 최솟값 1, 최댓값 100 | 페이지 크기 |

#### SearchRow
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `company` | [CompanyRef](#companyref) | — | 기업 식별 및 상세 링크 |
| `values` | [Value](#value)[] | 최소 개수 15, 최대 개수 15 | 선택 기간의 15개 계정/지표; 표 셀 |
| `series` | [Series](#series)[] | 최소 개수 2, 최대 개수 2 | 매출/영업이익 2개 3기간 시리즈 |

#### Average
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `MetricKey` | — | 평균 대상 비율 |
| `value` | `DecimalString / null` | — | 전체 통과 집합 유효값 평균; null이면 N/A |
| `count` | `integer` | 최솟값 0 | 유효 표본 수; 페이지 크기와 무관 |

#### Median
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `key` | `MetricKey` | — | 중앙값 대상 비율 |
| `value` | `DecimalString / null` | — | 전체 통과 집합 유효값 중앙값; null이면 N/A |
| `count` | `integer` | 최솟값 0 | 유효 표본 수; 페이지 크기와 무관 |

#### Difference
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `base_corp_code` | `CorpCode` | — | 첫 기업 코드; 기준 열 |
| `target_corp_code` | `CorpCode` | — | 대상 기업 코드; 비교 열 |
| `key` | `Key` | — | 비교 계정/비율 키 |
| `period` | `Period` | — | 선택 기간 |
| `delta` | `DecimalString / null` | — | 대상−기준 서버 계산 문자열; null이면 N/A |
| `unit` | `KRW / USD / CNY / JPY / pp` | — | 금액 통화 또는 pp(퍼센트포인트) |
| `evidence_ids` | `EvidenceId[]` | 중복 금지 | 양쪽 값에 대한 근거 ID 합집합 |

#### AnalysisSection
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `title` | `string` | — | 섹션 제목 |
| `text` | `string` | — | 검증된 사실 중심 설명; 텍스트로 표시 |
| `evidence_ids` | `EvidenceId[]` | 중복 금지 | 설명에 연결된 근거 ID |

#### Context
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `corp_codes` | `CorpCode[]` | 최소 개수 0, 최대 개수 5, 중복 금지 | 검증된 후속 질문 대상 코드 최대 5개 |
| `last_intent` | `Intent / null` | — | 마지막 의도 또는 null |
| `last_period` | `Period` | 선택, null 금지 | 마지막 실제 적용 기간 |
| `last_search` | `ContextSearch` | 선택, null 금지 | AppliedSearch 중 query/currency/fs_div/filters/trends/sort (모두 필수); last_period 필요 |

#### ErrorResponse
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `error` | [ErrorDetail](#errordetail) | — | 업무 오류 envelope; 성공 응답에는 없음 |

#### ErrorDetail
| 필드 | wire 타입 | 제한 | 의미 / UI |
|---|---|---|---|
| `code` | `ErrorCode` | — | 오류 코드로 분기 |
| `message` | `string` | — | 사용자에게 표시할 오류 메시지 |
| `request_id` | `string` | — | 로그 문의용 식별자 |
| `details` | `object` | — | 추가 구조화 정보; 422는 issues 필수 |

### 공통 스칼라 및 코드
- **DecimalString**: `string`; 최대 길이 128, 정규식: ^-?(0\|[1-9][0-9]*)(\.[0-9]+)?(?![\s\S]).
- **CorpCode**: `string`; 정규식: ^[0-9]{8}(?![\s\S]).
- **EvidenceId**: `string`; 정규식: ^[A-Za-z0-9_-]{1,128}(?![\s\S]).
- **Period**: `current / previous / two_back`; —.
- **Currency**: `KRW / USD / CNY / JPY`; —.
- **FsDiv**: `CFS / OFS`; —.
- **AccountKey**: `assets / liabilities / equity / current_assets / current_liabilities / revenue / operating_income / net_income / operating_cash_flow`; —.
- **MetricKey**: `operating_margin / net_margin / debt_ratio / current_ratio / revenue_growth / roe`; —.
- **Key**: `assets / liabilities / equity / current_assets / current_liabilities / revenue / operating_income / net_income / operating_cash_flow / operating_margin / net_margin / debt_ratio / current_ratio / revenue_growth / roe`; —.
- **Status**: `OK / MISSING_ACCOUNT / MISSING_AMOUNT / INVALID_AMOUNT / AMBIGUOUS_ACCOUNT / INVALID_DENOMINATOR / PERIOD_MISMATCH / UNAVAILABLE_PERIOD`; —.
- **Intent**: `SEARCH / DETAIL / COMPARE / ANALYZE / UNSUPPORTED`; —.
- **Warning**: `string`; 최소 길이 1.
- **ErrorCode**: `VALIDATION_ERROR / COMPANY_NOT_FOUND / EVIDENCE_NOT_FOUND / INCOMPATIBLE_BASIS / DATA_NOT_READY / INTERNAL_ERROR`; —.

Value status 안내: OK=유효, MISSING_ACCOUNT=계정 없음, MISSING_AMOUNT=금액 누락, INVALID_AMOUNT=금액 형식 오류, AMBIGUOUS_ACCOUNT=중복/충돌, INVALID_DENOMINATOR=분모 부적합, PERIOD_MISMATCH=기간 불일치, UNAVAILABLE_PERIOD=직전 기간 미지원. OK는 non-null 값과 근거 ID 1개 이상, 나머지는 null. 숫자 0은 유효값이다.

### 공통 의미 제약
AccountKey 순서: assets, liabilities, equity, current_assets, current_liabilities, revenue, operating_income, net_income, operating_cash_flow. MetricKey 순서: operating_margin, net_margin, debt_ratio, current_ratio, revenue_growth, roe.

- CompanyRef: corp_code, stock_code, corp_name, rcept_no, fs_div, currency, bsns_year, reprt_code. Value: key, period, period_label, value, unit, status, evidence_ids, warnings. Series: corp_code, key, points(3개). 계정 단위는 기업 통화, 지표는 `%`. OK는 non-null 값 및 하나 이상 근거, 그 외 status는 null. `period_label`은 원본 라벨 또는 null. 모든 ID는 동일 스냅샷에서 조회 가능해야 한다.
- 상태: OK(유효), MISSING_ACCOUNT(계정 없음), MISSING_AMOUNT(금액 누락), INVALID_AMOUNT(파싱 실패), AMBIGUOUS_ACCOUNT(금액 충돌), INVALID_DENOMINATOR(분모 0/음수), PERIOD_MISMATCH(기간 불일치), UNAVAILABLE_PERIOD(직전 기간 없음). 누락을 0으로 대체하지 않는다.
- 권장 경고 코드: UNIT_SCALE_UNVERIFIED, PERIOD_BASIS_UNVERIFIED, TREND_ALL_PERIODS, PERIOD_LABEL_UNVERIFIED, EMPTY_CANDIDATE, MIXED_FS, LLM_FALLBACK, LLM_UNAVAILABLE, MOCK_DATA. 복수 경고는 중복 없이 반환. 경고 코드는 UI에서 한국어 안내로 변환한다. 알 수 없는 코드는 원문 표시.
- API 계약서는 키/기간 슬롯 중복, 추세 키 중복, Agent 패널 조합, unavailable sections를 검사한다. series 교차 일치, evidence 참조 무결성, 비교 기준·delta, 검색 카운트·평균·중앙값 표본 정합성, Agent 대상 일치는 추가 의미 검증이 필요하다. [의미 검증기](contracts/semantic_rules.py)와 [프론트 검증기](contracts/examples/validator.ts)를 참고하고 09_TEST_PLAN.md의 도메인·API 시험으로 검증한다.

## 9. 공통 오류 명세
```json
{"error":{"code":"VALIDATION_ERROR","message":"입력 형식 또는 범위가 올바르지 않습니다.","request_id":"req-123","details":{"issues":[{"loc":["body","page"],"message":"1 이상이어야 합니다."}]}}}
```
| HTTP | code | 조건 / 프론트 처리 |
|---|---|---|
| 422 | VALIDATION_ERROR | 잘못된 타입, 필수 필드, 범위/enum, 중복 코드 등. details.issues 배열의 loc(문자열/정수 경로) 및 message, 수정 안내 |
| 404 | COMPANY_NOT_FOUND / EVIDENCE_NOT_FOUND | 존재하지 않는 코드/근거, 대상 확인 |
| 409 | INCOMPATIBLE_BASIS | 다기업 통화·FS·보고연도·보고서 코드 불일치, 기업 선택 수정. details에 불일치 필드 및 기업 코드 제공 권장 |
| 503 | DATA_NOT_READY | 데이터 로드/검증 실패, 서버 재시작/ETL 안내 |
| 500 | INTERNAL_ERROR | 예기치 않은 내부 실패, 재시도 및 request_id 전달 |

request_id는 서버에서 발급하고 로그와 연결한다. details는 항상 객체, 정보 없으면 {}. 키/스택/원본 모델 응답/개인정보 금지. FastAPI RequestValidationError를 커스텀 핸들러로 변환한다. 존재하지 않는 경로/메서드 등 프레임워크 수준 오류는 위 업무 API 계약과 별개이며 프론트는 일반 오류로 처리한다. HTTP 오류와 Agent 200 상태 및 분석 mode를 구분한다.

422 전체 예시: [search_422.json](contracts/responses/search_422.json). `details.issues`는 입력 위치와 메시지를 포함한다.

`fetch()`는 HTTP 4xx/5xx에서 자동 reject되지 않는다. res.ok 검사 후 오류 envelope를 읽는다. 200의 PARTIAL/fallback/unavailable/빈 결과는 HTTP 오류가 아니다. 200인데 JSON이 아니거나 필수 필드가 없으면 계약 오류로 처리하고 원시 응답을 화면에 노출하지 않는다. 네트워크 실패, JSON 파싱 실패, AbortError는 HTTP 업무 오류와 구분한다. 취소 및 이전 요청 응답은 현재 UI에 반영하지 않는다. 새 요청 시 loading; 같은 화면의 기존 결과를 유지한다면 이전 결과임을 명시한다. 비교 선택 변경 시 이전 결과 폐기.

## 10. 계약 참조 파일 및 검증
[02_SDS.md](02_SDS.md)의 시스템 설계와 [09_TEST_PLAN.md](09_TEST_PLAN.md)를 사용한다. API 계약서가 HTTP JSON(wire) 기준이며 문서와 타입·fixture는 같은 변경 PR에서 동기화한다. TypeScript 단언만으로 런타임 검증되지 않는다. 실제 FastAPI 자동 생성 명세와 기준 API 계약서를 대조하고 48개 시나리오를 실행한다. 정적 fixture 검증은 실제 API/React 통합 테스트를 대체하지 않는다.

- `api_contract.json`: OpenAPI 3.1 형식의 저장소 내부 API 계약서(버전 4.3.0). FastAPI `/openapi.json`은 자동 생성 URL 그대로 유지. 7개 경로·40개 모델·48개 응답 fixture (기존 46개 및 후속 질문 2개). Context 선택 필드와 중앙값 선택 필드의 하위 호환성을 유지한다.
- 구조 제약: 문자열 끝 개행 금지, 추세 키별 최대 1개, 상세 계정/기간 조합 각 1개, 시리즈 기간 및 키 커버리지, 검색 평균·중앙값/값/시리즈 키, Agent 상태별 패널, unavailable의 빈 sections.
- 의미 제약: [semantic_rules.py](contracts/semantic_rules.py), [validator.ts](contracts/examples/validator.ts). 원본 근거 존재/공식/반올림 전 수치는 서버에서 검증. 프론트는 구조 및 응답 내부 의미를 확인하되 서버 수치를 재계산하지 않는다. 단위 정책은 DATA SPEC 5.1절에 따른다. 기본 통화 단위 ×1을 적용하되 전수 미검증 경고는 필수이며 모든 검색 차트 기간의 금액 통화는 해당 기업 통화와 일치해야 한다.
- 구조 검증 후 Pydantic model_validator/field_validator를 적용한다. JSON Schema lookahead는 Python `re.fullmatch`로 구현 후 자동 생성 명세에 동등한 제약을 표시한다. OpenAPI 표현 차이와 Pydantic custom validator의 차이는 유효·비유효 fixture 실행 결과로 비교한다. 
- [역검증 스크립트](contracts/validate_negative.py)의 43개 사례를 `test_api.py`와 `client.test.ts`에도 반영한다. 요청의 대상 코드/순서/기간과 응답 일치도 검증한다. 응답 위반은 500 및 request_id, 프론트에서는 ContractError로 처리한다.
