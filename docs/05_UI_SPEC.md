# UI SPEC | 화면 및 컴포넌트 설계

v8.0 · 2026-12-11 · A 책임 / D API 검토

## 화면 구성
| 화면 | 경로 | 참고 | Must | Should/제외 |
|---|---|---|---|---|
| 기업 탐색 | / | [탐색 이미지](references/01_explore.webp) | 상단 메뉴, 자연어 검색, 이름·코드, 재무 필터, 통화/FS, 결과 수, 표/정렬/페이지, 선택 후 비교 | 스파크라인·CSV export 선택; 업종/시가총액 제외 |
| 기업 상세 | /companies/:corpCode | [상세 이미지](references/02_detail.webp) | 기업명/코드/공시/FS/통화, 계정 카드, 비율 카드, 3슬롯 차트, 재무제표 핵심계정 표, AI 분석 요청/근거 | 상세 모달 선택; 기업 소개·홈페이지·로고 제외 |
| 기업 비교 | /compare | [비교 이미지](references/03_compare.webp) | 2~5개 선택/삭제, 기간 선택, 비교표, 차트, AI 분석, 부적합 기준 안내 | 순위 배지/단일 종합평점 제외 |
| AI Agent | /agent | [Agent 이미지](references/04_agent.webp) | 입력/대화 이력(세션 메모리), 답변/표/차트/근거, 검색/조회/비교/분석, 실패 상태 | 추천 질문 |

## 화면별 상호작용 및 API
**탐색:** `/` 진입 즉시 `client.search({}, signal)`을 호출하고, 응답 수신 후 기업 목록을 표시한다(검색 버튼 불필요). 기본 KRW, 당기, 매출 내림차순; 이름 입력·필터 적용 시 `/api/v1/companies/search`, 페이지 1 리셋. AI 자연어 검색은 `/api/v1/agent/query`, SEARCH 결과를 동일 표로 표시하고 적용 조건은 `search.applied`와 응답 설명으로 안내. 다른 intent는 Agent 화면에서 안내. 평균 KPI는 선택된 필터 결과 유효 표본 수와 함께 표시. 2~5개 선택 후 비교 이동. 기업명 클릭 → 상세.

**상세:** `/api/v1/companies/{corp_code}`. 자산/부채/매출/영업이익 및 6비율 카드, 기간 선택, 3개 기간 표/선·막대 그래프. 카드·표 셀의 근거 버튼 `/api/v1/evidence/{evidence_id}`. 분석 버튼 `/api/v1/analyze` (1기업) 호출. 화면 상단에 기수 및 기본 통화 단위 적용(표본 검증, 전체 단위 미확인) 안내.

**비교:** 탐색에서 넘어온 선택 상태 또는 검색 후 추가. `/api/v1/compare`에 corp_codes, period. 기준 불일치 시 409 안내 및 수정 가능. 비교표는 지표 행 × 기업 열, 차트는 지표별 2~5개 선. 첫 기업 대비 `differences`를 표시하고 null은 N/A로 처리한다. `/api/v1/analyze`로 수익성/성장성/안정성 근거 기반 설명. 임의 종합 순위 금지.

**Agent:** 질의 입력 → `/api/v1/agent/query`, message 및 결과 유형에 맞는 공통 컴포넌트 표시. search → 기업 표·선택/상세 링크; detail → 카드/차트; comparison → 비교표/차트; analysis → 근거 설명. 요청 중 입력 중복 전송 차단, 오류 재시도. 과거 질의/응답은 탭 세션 메모리에만 저장. 검색 결과가 많은 경우 1페이지와 전체 건수, 분석한 부분집합(`analysis.corp_codes`, period) 명시.

## UI 정책
- 데스크톱 1280px 우선, 상단 메뉴 3개(탐색·비교·Agent), 상세는 탐색의 하위 경로. 흰색/회색 배경과 파랑 또는 보라 포인트의 일관된 테마. 이미지의 수치는 예시일 뿐 사용하지 않는다.
- 표는 서버 정렬/페이지, 표시 값은 Decimal 문자열, 값 없음 N/A 및 사유. 차트는 숫자로 표현 가능한 값만 변환, null 연결 금지, 통화 및 기간 라벨 표시. 비율·금액의 혼합 축은 분리. 색 외 부호·텍스트로 변화 구분.
- 4종 공통 상태: loading, empty, error, success. 분석 fallback/unavailable, Agent PARTIAL/NEED_CLARIFICATION/UNSUPPORTED는 별도 표시. HTTP 오류와 혼동하지 않는다. 키보드 포커스, 입력 레이블, 표 가로 스크롤, 좁은 화면 1열 카드.
- Day2 탐색/상세 mock, Day3 비교/Agent mock+실 API, Day4 E2E 우선. 픽셀 일치보다 API 정확성과 정보 계층 우선.

## API 연결 점검
초기 준비 상태는 `/health`로 확인할 수 있다. 검색·상세·비교의 데이터 미준비 503은 ETL/서버 확인을 안내하고 재시도 가능하게 한다. 모든 카드와 표의 근거 버튼은 evidence_ids를 순회해 원문 금액(raw_amount), 계정, 기간, 원본 행 번호를 표시한다. 비교 선택을 바꾸면 이전 결과와 진행 중 요청을 폐기한다.

## 컴포넌트 개발 기준
| 컴포넌트/화면 | 수신 필드 | 상태 처리 |
|---|---|---|
| ExplorePage / FinanceTable | total, rows[].company, rows[].values, averages, applied | 빈 결과와 초과 페이지 구분; 평균 표본 count 표시 |
| DetailPage / TrendChart | company, accounts, metrics, series | key+period 매핑; null 단절, N/A 사유; 기간 선택은 로컬 |
| 근거 모달 | Evidence 전체 필드 | ID별 로딩/실패; 일부 성공 유지 |
| ComparePage | period, companies, differences | 첫 기업 기준; 409 선택 수정; 선택 변경 시 결과 폐기 |
| AnalysisPanel | mode, summary, sections, corp_codes, period, warnings | fallback/unavailable 배지; 기존 재무 화면 유지 |
| AgentPage | status, message, intent, search/detail/comparison/analysis, context | 결과 조합 허용 규칙; 재질문/미지원; HTTP 오류 분리 |

전체 필드별 매핑·상태별 JSON은 [04_API_SPEC.md](04_API_SPEC.md)에 한 번만 정의한다. 수신 코드와 mock 교체는 [03_SDS.md](03_SDS.md), 시험은 [07_TEST_PLAN.md](07_TEST_PLAN.md).

## v6 공통 상태·컴포넌트 구현 위치
| 위치 | 책임 |
|---|---|
| `src/components/RequestState.tsx` | idle/loading/success/empty/out_of_range/error, 재시도, aria-live |
| `src/components/MetricCard.tsx` | 원문 Decimal, 단위, N/A 및 상태, 근거 버튼 |
| `src/components/EvidenceModal.tsx` | ID별 요청, 일부 실패 유지, 원문·행 번호·공시·기수 표시 |
| `src/components/CompanySelector.tsx` | 2~5개 선택, 코드 중복 방지, 통화/FS 안내 |
| `src/hooks/useApi.ts` | AbortController, stale 응답 폐기, 중복 제출 방지 |
| `src/utils/formatters.ts` | 문자열 정밀도 보존, 기수/단위/경고; 차트 외 JS number 금지 |
| `src/api/validator.ts` | API 구조/의미 오류 구분, 검증 통과 후만 렌더 |

Day1에는 네 page 파일의 뼈대를 생성하고 ExplorePage에서 초기 Mock 목록 호출 및 간단한 기업명 표시까지 시험한다. Day2 탐색·상세를 완성하고 Day3 비교·Agent를 완성한다. 이전 검색·상세·비교 결과는 새 요청 시 이전 결과임을 명시하거나 비우며 선택/기간 변경으로 무효화된 응답은 폐기한다. 근거 모달은 필수이며 상세 팝업(선택 기능)과 구분한다. `UNIT_SCALE_UNVERIFIED`를 '기본 통화 단위 적용(표본 검증, 전체 단위 미확인)'으로 카드·표·비교·분석·근거 화면에 표시한다. Mock/실제 모드 표시와 fixture가 실제 수치가 아니라는 안내를 개발 화면에 포함한다.

## 초기 기업 목록 구현 (v7)
| 시점 | A 구현 동작 |
|---|---|
| 최초 진입 | `ExplorePage.tsx`에서 useApi와 AbortController로 `client.search({})` 실행, 로딩 표시 |
| HTTP 200 | rows로 표, total로 건수/페이지, averages로 KPI, applied로 조건 UI 동기화. 20개 미만은 실제 수만 표시 |
| 초기화 | 이름·필터·추세·페이지를 기본값으로 복원하고 `{}` 재요청 |
| 필터/정렬/페이지 | 변경 조건으로 동일 API 재호출(필터·정렬 변경 시 page=1); 페이지 변경 시 나머지 조건 유지 |
| 오류/빈 목록 | 503/500은 재시도, total=0은 빈 결과, 페이지 초과는 첫 페이지 복귀 안내 |
| 화면 이탈/중복 요청 | 이전 요청 취소, 최신 요청 응답만 렌더. 개발 StrictMode 중복 효과에도 stale 응답 미반영 |

초기 목록은 LLM이나 Agent API와 무관하다. `/health`는 선택적인 준비 상태 표시이며 검색 요청을 대신하지 않는다. Mock은 초기 전용 `search_initial_200` 시나리오를 사용한다. 실제 기업 수는 하드코딩하지 않는다.

## v7.2 통화 선택·표시·필터 (A)

| 선택 | 기본 단위 | 100000000을 억 단위로 표시 |
|---|---|---|
| KRW | 원 | 1억 원 |
| USD | 달러 | 1억 달러 |
| CNY | 위안 | 1억 위안 |
| JPY | 엔 | 1억 엔 |

기본 원문 정밀도 유지, 선택적 만(10^4)·억(10^8)·조(10^12) 표시(소수 최대 2자리 HALF_UP). 표/카드·차트 축에 통화와 표시 단위를 명시하고 툴팁/근거에 원문 수치와 통화를 표시한다. `Number`로 금액을 파싱하여 표시 또는 필터를 계산하지 않는다. 문자열/BigInt/Decimal 기반 정확 연산 사용. 차트 렌더용 number 변환만 허용하며 표현 불가 값은 N/A 처리하고 원문 보존. `null`은 N/A, 0은 0, 음수 부호 유지.

금액 필터는 통화 선택과 단위 선택(base/만/억/조)을 제공한다. 예: KRW 100억 → API `"10000000000"`. 반올림하지 않고 128자 wire 제약에 맞춰 전송하며 단위 또는 통화가 잘못된 입력은 제출 전 안내한다. 통화 변경 시 금액 필터 및 비교 선택 초기화(또는 명시적 재입력); 비율 필터는 % 그대로. 혼합 통화 비교는 선택 단계에서 막고 서버 409도 처리한다. 통화 환산은 하지 않는다.

[정밀 표시/필터 변환 TypeScript 참조](contracts/examples/currency_format.ts)는 기존 `frontend/src/utils/formatters.ts` 및 FilterPanel에 선별 반영한다. 현재 UI 코드의 변경본은 포함하지 않는다.


## v7.4 화면 호환성
화면 및 API 요청/응답 구조는 그대로 사용한다. 목록·검색·비교 선택·Agent 결과는 백엔드의 상장 매칭 기업 집합으로 제한된다. `company_count`, `universe_count`는 통화 필터 전 분석 대상 수이며 기존 fixture는 합성 예시다. 상장 필터 UI 또는 KRX 직접 호출은 추가하지 않는다. 기존 404/503 상태를 재사용한다. “현재”는 마지막 정상 KRX 기준일의 상장 목록을 뜻하며 거래 가능성을 보장하지 않는다. 별도 최신성 표시 필드는 이번 범위 밖이다.

## v8.0 후속 질문

[공통 계약](04_API_SPEC.md#v80-후속-질문-공통-계약)을 적용한다. 기존 기능 및 기타 리팩토링은 범위 밖이다.
