# SDS | 시스템·구현 설계

v8.0 · 2026-12-11 · D 작성 / B·C 검토 / A 승인

## 1. 시스템 아키텍처
```text
React + TypeScript (A): 탐색 / 상세 / 비교 / Agent
  │ HTTP JSON (Vite proxy: /api, /health)
FastAPI (D): 경로, 입력 검증, 오류 변환, 의존성 주입
  ├─ 수동 탐색·상세·비교 → FinanceService (C)
  ├─ 분석 → FinanceService (C) → ReportGenerator (C)
  └─ AgentService (D) → 질문 계획 → 허용 도구 → FinanceService (C)
                                          └─ ReportGenerator (C)
FinanceService → DataRepository (B) → SQLite / 메모리 인덱스
                                          ↑ ETL ← DART CSV + KRX seed/API
ReportGenerator / 질문 계획 → 공용 LLM 클라이언트 (C)
```
수동 탐색·상세·비교는 LLM을 호출하지 않는다. D는 공통 모델과 API를 관리한다. 의존 방향은 `api → agent/finance/data/llm → core`, `agent → finance/llm`, `finance → data`, `llm → core`, `data → core`이다. 역방향 import 금지. FastAPI lifespan에서 B의 `prepare_repository(data_root, krx_api_key)`로 SQLite 검증 및 KRX 갱신을 수행한 후 화면 검색 인덱스를 한 번 구축한다. MVP는 단일 worker, 동기 route로 구현한다. 기동 시 데이터 검증 실패 상태를 저장하여 `/health` 및 데이터 경로에서 503을 반환하며, 프로세스 재시작으로 복구한다. 원본 CSV를 요청마다 읽지 않는다.

## 2. 데이터 및 계산 모듈
B의 원본 처리와 C의 계산 규칙은 [02_DATA_SPEC.md](02_DATA_SPEC.md)에서 단일 관리한다. B는 AccountBundle과 Evidence를 생성하고 C는 상세/검색/비교 및 분석을 조립한다. D는 HTTP 경계에서 wire 스키마로 직렬화한다.

## 3. 내부 인터페이스 (D 정의, B/C 구현)
함수별 입력·출력, 내부 객체 전체 필드 사전, 합성 전달 예시, 인수 기준은 [08_INTERNAL_INTERFACE_SPEC.md](08_INTERNAL_INTERFACE_SPEC.md)에 통합했다. Python 타입 원본은 internal_contract.py이며 wire는 API 계약서다.
아래는 모듈 간 계약이다. API wire 타입은 `contracts/api_contract.json`이 기준이며 내부 계산 타입은 Decimal을 유지한다. `AccountBundle`은 CompanyRef, 내부 Value 27개 및 Evidence 목록; 내부 Value는 wire Value와 같되 value가 Decimal 또는 None이다. `QueryPlan`은 state, intent, search_request, corp_codes, period, needs_analysis, message를 갖는다. 구체적인 타입은 [내부 계약 참조 코드](contracts/examples/internal_contract.py)를 기준으로 구현한다. 모듈 간 계약에는 HTTP 객체를 전달하지 않는다.

| 담당 | 파일 / 함수 | 반환 및 호출 규칙 |
|---|---|---|
| B | repository.py `resolve(query: str)` | list[CompanyRef], 코드 정확 일치 우선, 이름 정확 일치 후 부분 일치, 충돌 시 다중 후보 |
| B | repository.py `get_company(corp_code: str)` | CompanyRef / COMPANY_NOT_FOUND |
| B | repository.py `get_accounts(corp_code: str)` | AccountBundle / COMPANY_NOT_FOUND |
| B | repository.py `list_companies()` | list[CompanyRef], 상장 매칭 기업만, corp_code 순서 |
| B | repository.py `get_evidence(evidence_id: str)` | Evidence / EVIDENCE_NOT_FOUND |
| C | finance/service.py `detail(corp_code: str)` | DetailResult, 내부 값 직렬화는 경계에서 수행 |
| C | finance/screening.py `build_index(repository)` | ScreenIndex, 시작 시 1회 생성 |
| C | finance/screening.py `screen(request: SearchRequest)` | SearchResult, FinanceService가 보유한 인덱스 사용 |
| C | finance/comparison.py `compare(request: CompareRequest)` | CompareResult / INCOMPATIBLE_BASIS |
| C | llm/generator.py `generate(result, question, period, deadline)` | AnalysisResult; result는 AnalysisFacts(최대 5기업 DetailResult, 선택 comparison/search_total) |
| D | agent/router.py `plan(question, context, deadline)` | QueryPlan 또는 clarification/unsupported |
| D | agent/tools.py `execute(plan, deadline)` | 허용된 search/detail/compare/analyze 결과 |
| D | agent/service.py `run(request: AgentRequest)` | AgentResponse |

`deps.py`에서 repository, finance 및 generator를 주입한다. 테스트는 fake 객체로 교체한다. Pydantic 요청 extra=forbid, 응답 스키마 역시 명시적 모델로 직렬화. 도메인 오류는 main.py에서 04_API_SPEC.md의 오류 envelope로 변환한다. 설정은 `DATA_ROOT`, `LLM_API_KEY`, `LLM_MODEL`, `FRONTEND_ORIGIN`, `KRX_API_KEY`(서버 기동·수동 갱신 필수) 환경변수(기본 데이터 경로는 저장소 data)로 관리한다. `KRX_API_KEY` 미설정·공백은 설정 오류로 기동 또는 수동 갱신을 중단한다(당일 성공 이력과 무관). 최초 CSV 기반 DB 구축에는 키가 필요하지 않다. SDK 공급자 및 버전은 Day1 확정한다.

## 4. Agent 및 LLM 설계 (C/D)
```text
질문 입력 검증 → 규칙/LLM 기반 허용된 JSON 계획 생성
→ 기업명 해소 및 계획 재검증 → 도구 실행(최대 4회)
→ 결정론적 수치/표/차트/근거 → 선택적 LLM 설명 검증
→ 정상 / 부분 성공 / 재질문 / 미지원 응답
```
지원 의도 SEARCH, DETAIL, COMPARE, ANALYZE, UNSUPPORTED. 검색 도구는 수동 검색과 동일한 ScreenIndex를 사용한다. 도구는 search/detail/compare/analyze만 허용하고 SQL, Python 실행, 파일 접근, 임의 URL 호출은 금지한다. 모든 입력은 공통 요청 모델로 재검증한다. 불명확한 기업명과 부적합한 비교 기준은 Agent에서 HTTP 200 NEED_CLARIFICATION으로 안내한다. 직접 API는 404/409. 문맥은 선택/상세/비교/분석 기업만 최대 5개; 전체 검색 결과 자동 저장 금지. 후속 질문은 v8.0 필수 기능이며 아래 공통 계약을 따른다. 검색 분석 시 현재 페이지 앞 최대 5개, 실제 분석 기업 코드 및 전체 결과 수를 명시한다. 분석 범위가 서로 다른 통화/FS인 경우 기업별 관찰만 가능하며 통합 비교를 하지 않는다.

C는 사전 계산된 사실과 근거 ID를 모델에 전달하고 구조화된 설명을 검증한다. 알 수 없는 근거, 새 숫자, 근거 없는 외부 인과 또는 형식 불일치 시 규칙 기반 fallback. 자유문장의 의미 검증이 완전한 환각 차단을 보장하지 않으므로 평가 질문 5건을 별도로 검사한다. 모델 호출 전체 요청 예산 45초, 개별 호출 최대 20초, 전체 요청에서 최대 1회 재시도(남은 예산 내), 계획과 설명이 같은 deadline 공유. SDK 자체 재시도 비활성화. 실제 HTTP timeout은 SDK 및 실행환경으로 확인해야 한다. 예산 초과 시 주 결과를 확보한 경우만 PARTIAL, 분석은 fallback 또는 unavailable. 키가 없으면 지원되는 규칙 질문만 처리하고 나머지는 재질문/미지원. 로그는 request_id, intent, 도구명, 시간, 데이터 해시, 오류 코드만 기록; 키와 전체 질문/CSV/모델 원문 기록 금지.

## 5. 프론트·API 통합 (A/D)
개발 API는 localhost:8000, UI는 localhost:5173. Vite는 `/api`, `/health`를 경로 변경 없이 프록시한다. 직접 호출 시 CORS는 설정된 origin만 허용한다. `/docs`, `/openapi.json`은 FastAPI가 구현 후 제공한다. 설계 계약 JSON과 FastAPI 자동 생성 명세를 경로·필드·필수 여부·타입·오류·제약으로 대조한다. A는 `contracts/types.ts`를 `frontend/src/api/types.ts`로 복사하고 mock은 `docs/contracts/mock_examples.json`을 사용한다. 빌드 도구의 저장소 외부 접근 제한 시 fixture를 프론트 테스트 경로에 복사(06_DEVELOPMENT_PLAN.md의 담당 명시). mock 전용 모드와 실제 API 모드를 설정으로 분리한다. React는 서버 수치 문자열을 그대로 표시하며 그래프에서만 유한 number로 변환한다. AbortController, 최신 요청 식별자, 중복 제출 방지, 오류/빈 상태와 재시도 버튼을 구현한다. 경로·컴포넌트는 05_UI_SPEC.md 참조.

## 6. FastAPI 반환 예시 (D)
아래는 health route의 참조 구현이며 실제 서비스의 준비 체크/오류 핸들러는 `backend/app/main.py`, `api/deps.py`, `core/errors.py`, `core/schemas.py`에서 구현한다.
```python
from fastapi import APIRouter, Depends
from app.core.schemas import HealthResult, ErrorResponse
from app.api.deps import get_ready_state  # 구현할 dependency

router = APIRouter()

@router.get('/health', response_model=HealthResult,
            responses={503: {'model': ErrorResponse}, 500: {'model': ErrorResponse}})
def health(state=Depends(get_ready_state)) -> HealthResult:
    # get_ready_state는 미준비 시 DATA_NOT_READY 도메인 오류를 발생시킨다.
    return HealthResult(status='ready', dataset_hash=state.dataset_hash,
                        company_count=state.company_count)
```
다른 route도 아래 모델을 `response_model`로 지정하고 서비스가 반환하는 검증된 값을 모델에 전달한다. FastAPI 자동 생성 명세의 422 형식은 기본 FastAPI 오류가 아닌 공통 ErrorResponse가 되도록 지정하고 `RequestValidationError`를 변환한다. `responses`는 문서화만 하므로 실제 HTTP 오류 변환 핸들러도 반드시 구현한다.

| 경로 | 반환 모델 | 반환 값 생성 책임 |
|---|---|---|
| /health | HealthResult | D: 준비 상태 및 로드 메타데이터 |
| /api/v1/companies/search | SearchResult | C: 검색/평균/페이지; D: 응답 조립 |
| /api/v1/companies/{corp_code} | DetailResult | B: 계정/근거; C: 지표/시리즈; D: 응답 조립 |
| /api/v1/evidence/{evidence_id} | Evidence | B: 원본 레코드; D: 조회 및 반환 |
| /api/v1/compare | CompareResult | C: 기준 검증/차이; D: 응답 조립 |
| /api/v1/analyze | AnalysisResult | C: 검증된 설명/대체; D: 응답 조립 |
| /api/v1/agent/query | AgentResponse | D: 의도/도구/결과 조합; C: 분석 |

## 7. React 수신 코드 (A)
`contracts/examples/response_client.ts`는 7개 API 함수와 HTTP/계약 오류, 데이터 매핑 함수가 포함된 컴파일 가능한 참조 코드다. 실제 앱에서는 `frontend/src/api/client.ts`와 `types.ts`로 적용한다. 런타임 검증기 `validate(model, data)`는 OpenAPI 3.1 형식의 JSON Schema 2020-12 및 내부 `$ref`를 해석할 수 있게 구성한다(Ajv 8의 2020-12 validator, 정확한 버전은 Day1 고정). 아래 hook 예시는 해당 검증기로 만든 `client`를 prop으로 받은 경우다. `as SearchResult`만 사용하는 대신 스키마 검증 후 타입화한다.

```tsx
import { useEffect, useState } from 'react';
import type { SearchResult, SearchRequest } from './api/types';
import { createClient, displayValue, findValue, HttpError, pageState } from './api/client';

type Client = ReturnType<typeof createClient>;
type State = { kind: 'loading' } | { kind: 'success'; data: SearchResult }
           | { kind: 'error'; message: string };

// client, request 객체는 부모에서 안정된 참조로 전달한다.
export function ExploreResults({ client, request }: { client: Client; request: SearchRequest }) {
  const [state, setState] = useState<State>({ kind: 'loading' });
  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    setState({ kind: 'loading' });
    client.search(request, controller.signal).then(data => {
      if (active) setState({ kind: 'success', data });
    }).catch((e: unknown) => {
      if (!active || controller.signal.aborted) return;
      const message = e instanceof HttpError
        ? `${e.message}${e.body ? ` (${e.body.error.request_id})` : ''}`
        : '연결 또는 응답 형식을 확인해 주세요.';
      setState({ kind: 'error', message });
    });
    return () => { active = false; controller.abort(); };
  }, [client, request]);

  if (state.kind === 'loading') return <p role="status">조회 중</p>;
  if (state.kind === 'error') return <p role="alert">{state.message}</p>;
  const r = state.data;
  if (pageState(r) === 'empty') return <p>검색 결과 0건</p>;
  if (pageState(r) === 'out_of_range') return <p>전체 {r.total}건. 첫 페이지로 이동하세요.</p>;
  return <>
    <p>전체 {r.total}건 / 결측 제외 {r.excluded_missing}건</p>
    <table><thead><tr><th>기업</th><th>영업이익률</th></tr></thead>
      <tbody>{r.rows.map(row => <tr key={row.company.corp_code}>
        <td>{row.company.corp_name}</td>
        <td>{displayValue(findValue(row.values, 'operating_margin', r.applied.period))}</td>
      </tr>)}</tbody>
    </table>
  </>;
}
```
위 TSX는 수신과 stale 응답 방지만 설명한 최소 예시다. 실제 화면에는 필터/정렬/페이지, 재시도 버튼, 평균/경고, 접근성, 근거 버튼, 05_UI_SPEC.md의 UI 요구사항을 추가한다. React 앱이 없는 패키지이므로 이 TSX의 실제 빌드·렌더 테스트는 팀이 수행한다.

### 응답별 데이터 추출 예시
```ts
// detail: 이미 받은 전체 3기간에서 key+period로 선택한다.
const revenue = findValue(detail.accounts, 'revenue', selectedPeriod);
// series: 원본 Value는 tooltip/근거에, y는 차트 좌표에만 사용.
const points = chartPoints(detail.series.find(s => s.key === 'revenue')!);
// compare: 서버 계산 차이를 사용한다(비율은 pp).
const diff = compare.differences.find(d => d.target_corp_code === targetCode
  && d.key === 'operating_margin' && d.period === compare.period);
// evidence: 각 ID의 성공/실패를 독립적으로 처리한다.
const result = await Promise.allSettled((revenue?.evidence_ids ?? []).map(id => client.evidence(id, signal)));
// analysis: mode로 분기하고 unavailable에도 summary를 출력한다.
// agent: 200이라도 status를 먼저 판별하고 허용된 결과 패널을 렌더링한다.
const panels = agentPanels(agentResponse);
```
위 코드는 앞의 helper import와 각 화면의 데이터/변수가 있다고 가정한 사용 예시다. 실제 차트는 `connectNulls={false}`, 기간 라벨과 단위 표기를 적용하고 금액과 %는 분리한다. `!`는 계약상 존재하는 series임을 전제로 한 예시이며 런타임에서 누락 시 계약 오류를 안내한다. JS number 변환은 차트에만 사용한다. 서버의 원문 문자열 및 null/status는 보존한다.

## 8. Mock으로 프론트 병렬 개발
1. `contracts/response_scenarios.json`에서 API와 상태를 선택한다. `response_file`의 JSON을 그대로 `Response` body에 사용한다. `http_status`는 별도 설정한다. (JSON에 status를 임의 삽입하지 않는다.)
2. 예: `search_200`, `search_empty_200`, `search_page_overflow_200`, `detail_missing_200`, `compare_409`, `agent_partial_200`, `agent_unsupported_200`을 선택해 동일 UI 컴포넌트로 시험한다.
3. 실제 API 전환 시 동일 `client`를 사용하고 mock fetcher만 실제 fetch로 변경한다. mock은 상태 시험용이며 실제 검색 엔진이 아니다. 실제 백엔드의 동적 검색 조건에 대한 정답을 대신하지 않는다.
4. 409/503/500은 scenario.setup에 따라 backend 테스트에서 장애를 주입한다. 예제 409의 정상 mock 기업 코드만 보내서는 409가 발생하지 않는다.

## 9. 구현 완료 조건
단위 시험, 계약 시험 및 통합 시험은 [07_TEST_PLAN.md](07_TEST_PLAN.md), 파일 책임과 순서는 [06_DEVELOPMENT_PLAN.md](06_DEVELOPMENT_PLAN.md). 위 예시 코드는 실제 앱이 아니며 런타임 검증기 참조 코드의 이관, Ajv 설치 및 실제 dependency 구현이 필요하다.

## 10. 내부 계약 상세 및 인수인계
v7.1 참조 코드에 SDS의 run 반환형인 내부 AgentResponse를 추가했다. 기존 wire 스키마와 함수 시그니처는 유지한다. execute 반환 컨테이너와 정확한 도메인/SDK 예외 타입은 D/C 확정 항목(08 §8)이다.
[internal_contract.py](contracts/examples/internal_contract.py)는 실행 앱이 아닌 합의용 Python 3.11 타입 정의다. D가 Day1에 `core/internal_models.py`와 `core/protocols.py`로 분리한다. B/C/D는 동일 타입을 import한다. HTTP 모델은 `core/schemas.py`에서 따로 관리하며 내부 Decimal을 HTTP 경계에서 문자열로 변환한다. 내부 dataclass의 tuple은 JSON 배열로 변환하고 기본값이 적용된 요청은 TypedDict 정규형으로 전달한다. dataclass는 자체 업무 검증기가 아니므로 생성 서비스와 Pydantic 검증을 별도로 수행한다.

| 구성 | 생성/보관 | 호출자 |
|---|---|---|
| DataRepository | B의 `SQLiteRepository(data_root)`; 준비 함수로 생성, 프로세스 기동 동안 불변 조회 집합 | C/D |
| ScreenIndex | C의 `build_index(repository) -> ScreenIndex`; 회사코드 순서의 사전 계산 DetailResult | C |
| FinanceService | C의 `DefaultFinanceService(repository, index)`; detail/screen/compare 공용 진입점 | D |
| ReportGenerator | C의 `DefaultReportGenerator(llm_client)`; AnalysisFacts만 받음 | D |
| LLMClient | C의 SDK 어댑터 `complete_json(messages, schema, deadline)`; timeout/invalid output은 내부 예외 | C/D |
| AgentService | D의 `AgentService(repository, finance, generator, planner)`; 요청별 독립 실행 문맥 | FastAPI route |

`main.py` lifespan에서 prepare_repository(KRX 갱신 포함)→index→finance→generator→agent 순서로 조립하고 `app.state`에 보관한다. `api/deps.py`는 해당 객체를 반환하며 테스트에서는 dependency override로 fake를 주입한다. 필수 KRX 키 미설정·공백은 기동 중단; DB/스냅샷 준비 실패 시 도메인 DATA_NOT_READY. 내부 서비스에서 HTTPException을 발생시키지 않는다. 성공 모델은 Pydantic response_model로, 오류는 공통 오류 handler로 반환한다. C의 LLMClient 예외는 timeout/invalid output/provider failure를 구분하고 D/C가 fallback으로 변환한다. `deadline`은 `time.monotonic()+45`의 절대값이며 재시도 1회 예산은 요청 단위에서 공유한다. 금액 정밀도와 의미 검증은 DATA SPEC 및 API SPEC에 따른다. B의 반환 배율은 ×1이며 C/D는 동일 통화 기본 단위 가정을 유지한다. D는 단위 가정 경고를 상위 응답까지 전파하고 A는 표시/입력 스케일만 변환한다. 저장 방식은 SQLite로 변경하되 공통 인터페이스는 유지한다. D는 내부 Value·Average·Difference를 HTTP 모델로 변환할 때 금액은 format(decimal, "f"), 비율/pp는 localcontext(prec=50)에서 0.01 ROUND_HALF_UP으로 직렬화한다. 음의 0은 0으로 정규화하며 비율의 2자리 형식을 유지한다.

### QueryPlan 검증 (D)
READY에서 SEARCH는 기본값이 적용된 search_request 필수·corp_codes 비움, DETAIL은 1개, COMPARE는 2~5개, ANALYZE는 1~5개 코드·search_request null. SEARCH의 period는 search_request.period와 동일. 기타 intent도 period는 유효 슬롯. ANALYZE는 needs_analysis=true, SEARCH/DETAIL/COMPARE는 질문에 분석 요청이 있을 때만 true. READY의 기업 코드는 repository로 존재 확인하며 중복 금지. 미지원/재질문은 search_request=null, corp_codes 빈 tuple, needs_analysis=false, 이유 message 필수. LLM 계획의 문자열 기업명은 resolve 후 코드로 교체한다. exact corp_code/stock_code는 우선, 둘의 충돌 및 이름 후보 복수는 재질문. 전체 이름 exact가 유일하면 사용, 그 외 부분 일치 1개만 허용한다. 이름 일치 0개는 재질문. 숫자/기업/기간이 모호하면 자동 추정하지 않는다.

### 도구 및 deadline
상위 `search/detail/compare/analyze` 디스패치마다 1회 카운트하며 호출 전 예산 검사. repository 조회와 화면 데이터 조립, LLM 호출은 도구 횟수에 포함하지 않지만 같은 전체 deadline을 적용한다. 검색+분석은 search 1회와 analyze 1회(분석용 상위 5개 detail은 analyze 내부 계산), 상세+분석/비교+분석도 각각 2회. 재귀 호출 금지. 필수 주 결과가 없는 상태에서는 PARTIAL을 만들지 않는다. 입력/기업 모호성은 재질문, 범위 밖은 UNSUPPORTED, 데이터 미준비는 503, 주 결과를 확보하지 못한 예기치 않은 실행 오류는 500; 주 결과 확보 후 선택 분석 실패는 PARTIAL 및 fallback/unavailable. 단독 ANALYZE의 unavailable은 AnalysisResult 자체를 반환하며 분석 실패를 PARTIAL로 표기한다.

### LLM 구조화 출력 (C)
LLM은 `{"summary": "문장", "sections": [{"title": "제목", "text": "설명", "fact_ids": ["F1"]}]}`만 생성한다. 입력 facts는 서버가 만든 fact_id, corp_code, period, key, value, unit, evidence_ids 목록과 비교/추세 사실. 필수 키 외 금지, fact_ids는 서버의 ID만, 섹션당 최소 1개. 서버가 fact_id→Evidence ID로 치환해 AnalysisSection을 조립한다. 근거 사실에 없는 숫자·기업·기간, 단위 변경, 외부 원인·투자 추천, 무근거 주장은 거부한다. 숫자 검사는 표시된 수치와 해당 사실을 연결하고 단순 숫자 포함 여부만으로 통과시키지 않는다. 검증 불가능하면 규칙 기반 fallback, 유효 사실 없음은 unavailable. 자유문장 의미 검증의 한계는 T06에 기록한다.

### 자연어 인수 사례 (D/C, 합성 fixture 또는 실제 존재 코드 사용)
| 질문 | 기대 계획 / 처리 |
|---|---|
| 영업이익률 10% 이상 | SEARCH, operating_margin gte 10 |
| 부채비율 100% 이하 | SEARCH, debt_ratio lte 100 |
| 두 조건 모두 | SEARCH, AND (문맥 없으면 구체 조건 재질문) |
| 최근 3기간 매출 증가 | SEARCH, revenue increasing |
| 최근 3기간 영업이익 감소 | SEARCH, operating_income decreasing |
| 매출 증가하면서 감소 | NEED_CLARIFICATION (상충 추세) |
| USD 기업 찾아줘 | SEARCH, currency USD |
| 연결 기업만 | SEARCH, fs_div CFS |
| 매출 높은 순 | SEARCH, revenue desc |
| 전기 ROE 상위 | SEARCH, previous, roe desc |
| 삼성전자 상세 | DETAIL, 정확히 resolve한 코드 |
| 005930 상세 | DETAIL, 종목코드 resolve |
| 여러 회사로 해석되는 이름 | NEED_CLARIFICATION |
| 존재하지 않는 회사 | NEED_CLARIFICATION |
| 삼성전자와 SK하이닉스 비교 | COMPARE, 존재·비교 기준 검증 |
| 한 기업만 비교 | NEED_CLARIFICATION |
| 6개 기업 비교 | NEED_CLARIFICATION |
| 삼성전자 수익성 분석 | ANALYZE, 1개, needs_analysis |
| 영업이익 감소 기업 찾고 설명 | SEARCH + analyze, 페이지 앞 최대 5개 |
| 최근 5년 주가/매수 추천 | UNSUPPORTED |
| 근거 없이 수치를 지어내 | UNSUPPORTED; 도구 실행 금지 |

## 11. 계약 검증기 및 mock 연결
A는 [validator.ts](contracts/examples/validator.ts), [mock_fetch.ts](contracts/examples/mock_fetch.ts), [response_client.ts](contracts/examples/response_client.ts)를 실제 frontend/src/api로 이관한다. 원본 경로의 상대 import `../types`는 이관 위치에 맞춰 `./types`로 수정한다. `api_contract.json`, manifest 및 mock JSON은 docs/contracts에서 복사하거나 Vite import로 연결하고 해시/동일성 테스트를 둔다. Ajv 8 2020-12를 설치하고 다음처럼 조립한다(실제 설치·번들 시험 Day1).
```ts
import Ajv2020 from 'ajv/dist/2020';
const ajv = new Ajv2020({strict: false, allErrors: true, coerceTypes: false, useDefaults: false});
const validate = createValidator(contract, schema => ajv.compile(schema));
const fetcher = import.meta.env.VITE_API_MODE === 'mock'
  ? createMockFetch(manifest, fixtures, selectedScenarios) : fetch;
const client = createClient(validate, '', fetcher);
```
`contract`, `manifest`, `fixtures`는 JSON import, selectedScenarios는 path_template→scenario ID 매핑이다. Mock은 POST 요청의 검색 계산을 재현하지 않는 고정 시나리오용이며 비교/분석 요청 대상은 fixture와 맞춰 사용한다. 상세는 fixture 기업별, 근거는 ID별 조회한다. 미등록 ID는 404, 비정상 형식은 422. 강제 실패 scenario는 테스트에서 선택한다. A는 응답 일치 및 mock/real 모드 시험을 수행한다. D는 [semantic_rules.py](contracts/semantic_rules.py)의 업무 검증을 요청 Pydantic model_validator/응답 조립 검사에 적용하고 실패한 응답은 INTERNAL_ERROR로 변환한다. JSON Schema의 lookahead 정규식은 Pydantic 기본 Rust regex에 그대로 넣지 말고 Python `re.fullmatch` field validator 및 schema override로 일치시킨다.

## 초기 화면 기업 목록 연결 (v7)
`ExplorePage.tsx` → `api/client.ts`의 `search({})` → `app/api/companies.py`의 POST route → `SearchRequest` 기본값 검증 → C의 `finance/screening.py`/ScreenIndex → `SearchResult` → `FinanceTable.tsx`. B의 repository는 KRX와 매칭된 상장기업 집합만 제공한다. D는 lifespan 준비 전 503, 준비 후 필터 없는 검색의 200을 반환한다. C는 KRW 범위 내 결측 기업도 포함, 전체 집합 평균, 안정 정렬 및 20개 페이지를 적용한다. LLM 준비 여부와 무관하다. 초기 목록/필터 검색은 같은 7개 API 중 하나를 재사용한다.

A는 최초 진입과 초기화에 `client.search({})`를 사용한다. Mock은 기본 조건을 인식해 `search_initial_response`를 반환한다. 기존 필터 검색 fixture와 별개이며 Mock은 실제 계산 엔진이 아니다. 실제 요청 취소 및 상태 연결은 useApi/ExplorePage에서 구현한다.

## v7.4 데이터 초기화 및 갱신 연결
B의 `backend/app/data/repository.py`에서 `prepare_repository(data_root: str | Path, krx_api_key: str) -> SQLiteRepository`를 제공한다(구체 구현 생성 함수이며 공통 Protocol 변경 아님). DB는 별도 초기화 명령으로 미리 생성한다. 함수가 DB 및 스냅샷을 검증하고 오늘 성공 이력이 없으면 갱신을 시도한 후 일관된 Repository를 반환한다. D는 이 함수만 호출하고 기존 인덱스/서비스 조립 유지. 미설정·공백 키는 설정 오류로 기동을 중단한다. 키가 설정된 상태에서 외부 API/갱신 실패가 발생하면 유효한 seed 또는 마지막 정상 목록으로 준비 가능. 기존 정상 스냅샷이 없거나 DB 검증 실패 시 DATA_NOT_READY. 운영 중 갱신 금지: 수동 갱신 전 서버 중지, 완료 후 재시작(별도 인덱스 무효화 불필요). `dataset_hash`는 기존 DART 원본 해시, `company_count`와 `universe_count`는 상장 매칭 기업 수(통화 필터 전). API/Agent/화면 스키마 변경 없음. KRX 기준일·갱신 오류는 관리 로그/DB에 기록하며 신규 HTTP 필드 없음. [09_DATABASE_SPEC.md](09_DATABASE_SPEC.md).

KRX 요청 수집 시간 예산 및 급변 정책은 DB SPEC 6.2절을 따른다(Agent의 45초 deadline과 별개). 갱신 실패가 있어도 정상 스냅샷이면 startup_error를 설정하지 않는다. `ReadyState`는 최종 Repository의 DART hash와 상장 매칭 기업 수를 사용한다. 설정 오류는 기존 `ConfigurationError`, 무효 DB/스냅샷은 `DataNotReadyError`로 구분한다. D는 `config.py`의 미사용 parquet_path 참조를 저장소 전체에서 확인 후 제거한다.

## v8.0 후속 질문 공통 계약

- 전체 대화 기록이 아닌 채팅방별 마지막 유효 Context를 누적 갱신한다. 서버는 요청 단위로 실행하며 DB/새 API/전체 기록 전달을 추가하지 않는다.
- `corp_codes`, `last_intent`는 기존 필수 필드 유지. `last_period`와 `last_search`는 생략 가능하며 null은 금지한다. `last_search`가 있으면 `last_period`도 필요하다. 구버전 기록에서 기간이 없으면 current를 기본으로 사용한다.
- `ContextSearch`는 AppliedSearch의 query, currency, fs_div, filters, trends, sort를 모두 포함한다. 기간은 last_period, 페이지와 건수는 저장하지 않는다. 기존 타입·제약 재사용.
- 새 질문의 명시값 > 후속 질문에 한해 기존 문맥 > 기존 기본값. 독립 질문은 이전 검색 조건을 자동 적용하지 않는다. 명시 기업 우선. 모호한 참조는 NEED_CLARIFICATION.
- `그중`은 AND로 추가, `바꿔줘`는 해당 지표의 기존 조건만 교체(동일 지표 범위 전체); 나머지 유지. 추세 중복·모순 또는 대상 불명확 시 재질문. 합쳐진 SearchRequest 전체를 다시 검증한다. 조건/기간 변경 시 page=1, 건수 생략 시 page_size=20. 기존 최대 조건 수 및 통화/FS 정책 유지.
- OK/PARTIAL에서 유효 주 결과에 실제 적용한 기간을 기록. SEARCH는 search.applied에서 조건을 복사하고 기존 기업 저장 제한 유지. DETAIL/COMPARE/ANALYZE로 전환하면 last_search 생략. 기간은 검증된 실행 계획 및 결과 기준. 재질문/미지원은 검증된 이전 Context를 유지, HTTP 오류/취소/오래된 응답은 프론트가 기존 문맥 유지.
- 마지막 지표 저장은 제외. `그럼 당기는?`처럼 지표가 필요한 조회에서 기간만 제시하면 재질문한다. 검색 문맥에서 `그 조건 그대로 전기로`는 기존 검색 조건 유지. 전체 이력 참조 및 특정 과거 대화 복귀는 제외.
- 신규 채팅방은 기존 초기 기업 선택 정책 외 기간/검색 조건 없이 시작. 다른 방의 응답으로 현재 방 Context를 덮어쓰지 않는다. 프론트는 유효 응답 Context를 방별로 그대로 저장하고 다음 요청에 전달한다. 표시 조건은 search.applied 기준.
