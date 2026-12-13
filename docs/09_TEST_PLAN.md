# TEST PLAN | 담당자별 파일 시험 순서

v8.1 · A 취합 / 담당자가 작성·실행 / [개발 순서](08_DEVELOPMENT_PLAN.md)

각 담당 섹션을 위에서 아래로 실행한다. 시험은 구현과 동시에 작성하고 Day4~5 회귀하며 Day 6은 추가 기능 및 최종 검증 단계다. T01~T11은 기존 SRS 추적 ID 유지. 파일은 저장소 루트 기준이다. 내부 데이터 전달 계약은 [05_INTERNAL_INTERFACE_SPEC.md](05_INTERNAL_INTERFACE_SPEC.md)를 참고한다. 기존 T01~T11과 T12(연속 질문)를 유지한다.

## A · PM / Frontend

| 순서 | Day | 테스트 파일 | ID | 합격 기준 |
|---:|---|---|---|---|
| 01 | 1 | `docs/contracts/examples/test_examples.cjs` | T08/T09 | 48개 응답 중 200 의미 검증, 초기/필터 Mock, 81개 근거, 취소·오류; Ajv 실제 설치 후 구조 검증 |
| 02 | 2 | `frontend/src/tests/client.test.ts` | T09 | 정상/422/404/409/503/500, JSON 오류, abort/stale, 요청-응답 ID, 해당 계약 버전의 전체 변이 |
| 03 | 2 | `frontend/src/tests/FinanceTable.test.tsx` | T08 | Decimal 문자열, N/A와 0, 근거·단위 표시 |
| 04 | 2 | `frontend/src/tests/ExplorePage.test.tsx` | T02/T08/T09 | 최초 진입 자동 POST {}, loading→rows/KPI/total, 0건·503/500·재시도, 초기화·페이지·필터·취소, StrictMode stale |
| 05 | 3 | `frontend/src/tests/pages.test.tsx` | T08/T11 | 4화면·라우팅·키보드·차트·비교 제한·분석 상태·Agent 패널; 선택 기능 구현 시 추가 |
| 06 | 4 | `frontend/e2e/platform.spec.ts` | T08/T09 | 실제 API 초기 목록(LLM 없이)→검색→상세→근거→비교→Agent, mock/real 전환, 장애 |
| 07 | 5 | 시험 결과 확인 | T01~T11 | npm build·회귀 결과, 환경·미실행·발표 제한 기록 |
| 08 | 6 | `frontend/src/tests/client.test.ts` | T09/T12 | 중앙값 생략·명시 null 거부, Context 필드 전달, 계약 4.3.0 및 fixture 3개 동기화, 4개 추세 방향 |
| 09 | 6 | `frontend/src/tests/ExplorePage.test.tsx` | T02/T08 | 중앙값 우선·평균 대체, 유효 수와 N/A/0, 잘못된 필터 오류 및 Agent 이동 |
| 10 | 6 | `frontend/src/tests/pages.test.tsx` | T08/T11/T12 | 채팅방 저장/복원·격리, 구버전 기록, 방 전환·새 채팅·삭제 시 취소 및 지연 응답의 기록/Context/활성 방 변경 방지, 비교 제약·후보 경합·Agent 추이·기간 표시·오류 재시도 및 접근성 확인 |
| 11 | 6 | `frontend/e2e/platform.spec.ts` | T08/T09/T12 | 실제 API로 연속 질문 6개 사례 및 기존 화면 회귀 |

**실행:** frontend에서 `npm run test -- --run`, `npm run build`, `npx playwright test`.

## B · Data Engineer

| 순서 | Day | 테스트 파일 | ID | 합격 기준 |
|---:|---|---|---|---|
| 01 | 1 | `backend/tests/test_loader.py` | T01 | 21컬럼, 앞자리 0, 영문, 결측, 원본 해시·문자열, 4통화 허용, 잘못된 6개 통화 거부(19개 테스트) |
| 02 | 2 | `backend/tests/test_etl.py` | T01 | SQLite raw TEXT 보존, 원자적 저장, 알려진 단위 불일치 ETL 실패, 품질 보고서(×1 정책·표본 범위·해시) |
| 02a | 2 | `backend/tests/test_krx_loader.py` | T01 | seed/API 12필드, 정확 코드, 시장, 중복·CSV 빈/부분 거부, API 양쪽 빈 응답 명시 구분 및 부분 거부 |
| 02b | 2 | `backend/tests/test_listing_sync.py` | T01 | 하루 1회 성공, 날짜 탐색·시간 예산, 시장별 5% 경계, 트랜잭션 rollback, 이전 정상 목록 유지 |
| 03 | 2 | `backend/tests/test_repository.py` | T01/T04 | 상장 매칭 조회 범위·기업 인덱스·AccountBundle 27슬롯·Decimal/None·통화 ×1·경고·근거 참조 및 ID 재현성, 중복·IS/CIS 라벨 충돌·기간명 공란·복수 실패 |
| 04 | 3 | `backend/tests/test_real_data.py` | T04 | 실제 삼성전자 9계정·6지표·전전기 ROE N/A·원문 행; C 검토 |
| 05 | 4~5 | `backend/tests/test_real_data.py` | T01/T04 | 원본 해시/단위 재현·데이터 예외 회귀 |
| 06 | 6 | `backend/tests/test_loader.py`, `test_etl.py`, `test_real_data.py` | T01/T04 | 고정 해시·원본 보존·실제 계정/근거 및 품질 보고서 회귀(아래 기준) |
| 07 | 6 | `backend/tests/test_krx_loader.py`, `test_listing_sync.py`, `test_repository.py` | T01/T04 | 정상 seed/갱신 실패 보존·동일 상장 집합/근거·재실행 |

**실행:** backend에서 `python -m pytest tests/<해당 파일명>.py -q --tb=short` (실데이터/LLM/성능은 아래 마커 사용).

## C · AI Engineer

| 순서 | Day | 테스트 파일 | ID | 합격 기준 |
|---:|---|---|---|---|
| 01 | 1 | `backend/tests/test_metrics.py` | T03/T04 | Decimal 50자리, 0/음수 분모, 반올림, ROE, 원문 단위 |
| 02 | 2 | `backend/tests/test_trends.py` | T03 | 4개 추세 방향, 동일값·결측·기수·부호; 두 구간 모두 판정 가능해야 함 |
| 03 | 2 | `backend/tests/test_service.py` | T04 | 공통 모델과 fake repo로 45개 값·15시리즈, 근거, 결측 상태·기간 |
| 04 | 2 | `backend/tests/test_screening.py` | T02/T03 | 초기 {}: 기본 KRW, 20개·전체 total/평균, 결측 포함, null 마지막·동률 코드, AND·외화·페이지 경계·제외 수 |
| 05 | 2 | `backend/tests/test_comparison.py` | T05 | 2~5개, 중복 금지, 통화/FS/기간/보고서 불일치, 차이·N/A·단위 경고 |
| 06 | 3 | `backend/tests/test_generator.py` | T06 | 없는 근거·외부 원인·새 숫자 거절, fact_id/기업/기간 연결, fallback·unavailable·deadline |
| 07 | 4 | `backend/tests/test_live_llm.py` | T06/T07 | 실제 질문 5건, SDS 21개 사례는 C/D 공동 단위 회귀, 키 없으면 SKIP |
| 08 | 5 | `backend/tests/test_metrics.py` | T03/T04 | 전체 수식·실데이터 회귀, B와 확인 |
| 09 | 6 | `backend/tests/test_screening.py` | T02/T03 | 동일 필터 전체의 반올림 전 평균/중앙값, 홀수·짝수·빈 표본·0/음수·null 및 유효 수; 페이지 독립 |
| 10 | 6 | `backend/tests/test_generator.py`, `test_metrics.py`, `test_comparison.py` | T03/T05/T06 | 기간별 근거·수치 일치, 기존 계산/비교·fallback 회귀 |
| 11 | 6 | `backend/tests/test_live_llm.py` | T06/T07/T12 | 실제 LLM 기간 변경 및 후속 질문, 근거 확인(D 공동) |

**실행:** backend에서 `python -m pytest tests/<해당 파일명>.py -q --tb=short` (실데이터/LLM/성능은 아래 마커 사용).

## D · Agent Engineer / Backend

| 순서 | Day | 테스트 파일 | ID | 합격 기준 |
|---:|---|---|---|---|
| 01 | 1 | `docs/contracts/validate_contract.py` | T09 | 7 API, 계약 모델 전체, 81 근거, 기본값 및 fixture |
| 02 | 1 | `docs/contracts/validate_responses.py` | T09 | 48개 fixture·33 상태 조합, 요청 기본값과 applied 일치 |
| 03 | 1 | `docs/contracts/validate_negative.py` | T09 | 해당 계약 버전의 전체 변이 거부 |
| 03a | 1 | `docs/contracts/examples/internal_flow_example.py` | T04/T09 | 합성 AccountBundle 27개, 상세·검색·비교·분석 사실·AgentResponse 8개 사례; 실제 앱 검사와 별개 |
| 04 | 2 | `backend/tests/test_router.py` | T07 | SDS 21개 사례, 의도·조건·문맥·금지 입력 |
| 05 | 3 | `backend/tests/test_agent.py` | T07/T11 | 최대 4도구, injection, timeout 전후·공유 재시도·부분 성공·미지원; 선택 기능 |
| 06 | 3 | `backend/tests/test_api.py` | T09/T02 | health 200/503/500, POST {} 초기 목록과 기본값, 준비 전 503, LLM 없이 200, 7 API 정상/422/404/409/503/500, CORS |
| 07 | 3 | `backend/tests/test_contract.py` | T09 | FastAPI /openapi.json 의미 대조, 48개 fixture·해당 계약 버전의 전체 변이(요청 422/응답 500), 배열·참조·ID·decimal/null, 공통 내부 모델 → wire 필드 변환 및 Agent 패널 |
| 08 | 4 | `backend/tests/test_performance.py` | T10 | 실데이터 warm 검색/상세 각 20회 p95 ≤ 2.0초, 환경 기록 |
| 09 | 5 | `backend/tests/test_api.py` | T09 | 실제 API·장애 및 회귀 |
| 10 | 6 | `docs/contracts/validate_contract.py`, `validate_responses.py`, `validate_negative.py`, `validate_currency.py` | T09 | 계약 4.3.0 (7경로·40모델·48응답·43부정 사례), 4개 추세 방향의 요청·응답·Context 계약, 중앙값 생략/명시 null·중복·유효 수 |
| 11 | 6 | `backend/tests/test_contract.py` | T09/T12 | 실제 wire·Context 직렬화/부정 입력, 이전 계약 호환 |
| 12 | 6 | `backend/tests/test_router.py`, `test_english_finance.py` | T07/T12 | 조건 추가/교체·기간 계승, 독립 질의·충돌·영문 조건; LLM/규칙 경로 동일 문맥 규칙 |
| 13 | 6 | `backend/tests/test_agent.py`, `test_api.py` | T07/T09/T12 | T12 사례, 실패 시 문맥 유지, 직접 API/Agent 결과 대조, 7 API 회귀 |
| 14 | 6 | `backend/tests/test_performance.py`, `test_live_llm.py` | T10/T12 | 기존 p95 및 실제 LLM 통합 회귀 |

**실행:** backend에서 `python -m pytest tests/<해당 파일명>.py -q --tb=short` (실데이터/LLM/성능은 아래 마커 사용).

## 실행 명령 (개발 파일 구현 후)
저장소 루트에서 최초 1회 CSV를 복사한다. 팀이 Python/Node 버전을 고정한 후 다음 명령을 README에 검증해 반영한다.
```bash
cd backend
python -m venv .venv
# OS에 맞게 .venv 활성화
python -m pip install -r requirements.txt
python -m scripts.init_db
python -m pytest -m 'not real_data and not live_llm and not performance' -q
python -m pytest -m real_data -q
python -m uvicorn app.main:app --port 8000
```
다른 터미널에서:
```bash
cd frontend
npm ci
npm run test -- --run
npm run build
npx playwright install chromium
npx playwright test
```
수동 시연용 `npm run dev`는 별도 터미널에서 실행한다. Playwright는 A가 webServer를 설정하되 이미 서버가 실행된 경우 재사용한다.
Day4에는 백엔드에서 `python -m pytest -m performance -q` 및 키가 있을 때 `python -m pytest -m live_llm -q` 실행. npm scripts와 Playwright webServer/환경 구성은 A가 구현한다. live_llm은 단위 테스트 기본 경로에서 제외한다. 테스트 로그의 통과/실패/skip/실행환경/시간을 확인한다.

## 시연 순서
1. 기업 탐색: 첫 화면에 기본 기업 목록이 자동으로 표시되는지 확인 → 부채비율 100% 이하 및 영업이익률 10% 이상 검색 → 결과 수/정렬/근거 확인.
2. 상세: 삼성전자 코드 005930 → 3기간 차트와 당기 영업이익률 13.07%, 부채비율 29.94% 확인.
3. 비교: 동일 KRW/CFS인 삼성전자와 SK하이닉스(실제 데이터 확인 후 선택) → 비교표/차트/AI 요약.
4. Agent: “최근 3기간 영업이익이 계속 감소한 기업을 찾아줘” → 필터·표·차트·근거·한계 표시. “최근 5년” 요청에는 미지원 안내.
5. 장애 시연: LLM 실패, N/A, 비교 기준 불일치 중 하나를 재현.


## 설계 패키지 자체 검증 (구현 전)
저장소 루트에서:
```bash
python -m pip install jsonschema
python docs/contracts/validate_contract.py
python docs/contracts/validate_responses.py
python docs/contracts/validate_negative.py
python docs/contracts/validate_currency.py
python docs/contracts/examples/internal_flow_example.py
tsc --strict --noEmit --target ES2022 --lib ES2022,DOM --module commonjs docs/contracts/examples/*.ts
# Node 참조 시험 (별도 임시 디렉터리로 컴파일)
tsc --strict --target ES2022 --lib ES2022,DOM --module commonjs --outDir /tmp/finsight-contract-ts docs/contracts/examples/*.ts
node docs/contracts/examples/test_examples.cjs /tmp/finsight-contract-ts
```
TypeScript는 팀 설치 환경에서 실행한다. 전체 OpenAPI 규격 검증 도구 및 실제 HTTP 시험은 별도다.


## 기능별 인수 테스트
| 대상 | 필수 사례 | 담당 |
|---|---|---|
| health | ready/503/500, LLM 키와 별개 | D/A |
| search | 최초 POST `{}` · KRW 첫 페이지 최대 20개 · 전체 total/평균 및 중앙값(확장 계약) · 15개 값·2시리즈·6평균/6중앙값, 0건/페이지 초과, 제외 수, 입력 422 | C/D/A |
| detail | 27계정+18지표, 15시리즈, 누락/404, 기간 교차 일치 | B/C/D/A |
| evidence | 원문/ID/행/스냅샷, 404 및 일부 근거 실패 유지 | B/D/A |
| compare | 2~5개, 차이 (n−1)×15, 409, 선택 변경 시 이전 응답 폐기 | C/D/A |
| analyze | llm/fallback/unavailable, 근거 검증, 기존 표 유지 | C/D/A |
| agent | SEARCH/DETAIL/COMPARE/ANALYZE, PARTIAL/재질문/미지원, 최대 4도구 | D/C/A |

48개 fixture 전체는 [API 명세](06_API_SPEC.md)와 [manifest](contracts/response_scenarios.json)로 추적한다. 각 409/503/500의 setup을 테스트에서 별도로 재현한다.

## 공동 검증 원칙
Day1 정적 계약과 참조 코드 시험, Day3 실제 FastAPI와 React 계약 시험, Day4 실데이터/E2E/LLM/성능. Ajv 8 2020-12를 설치 후 48개 fixture 및 해당 계약 버전의 전체 변이 전체에 createValidator를 적용한다. Node 참조 시험은 Ajv 없이 의미 검증만 수행한다. FastAPI 자동 명세는 기준 API 계약서와 의미 비교하며 Pydantic custom 검증은 실제 요청/응답 시험을 별도로 수행한다. 409/503/500은 각각 setup을 재현한다. 원본·실제 앱·LLM 미실행은 SKIP이며 mock 통과로 대체하지 않는다.

## 통화·금액 회귀 상세 (기존 T01/T02/T03/T04/T05/T08/T09)
| 담당/ID | 시험 | 합격 기준 |
|---|---|---|
| B/T01 | 기존 mini 31행 + 18행 | 49행, 21+1컬럼, 6기업, 4통화. 원래 31행/행 순번 유지. 기존 9개 및 추가 10개 pytest 통과 |
| B/T01 | EUR, krw, 공백, 빈값, 앞/뒤 공백 및 기업 내부 혼재 | 같은 기업 전체가 잘못된 통화여도 실패, 정정/추정하지 않음 |
| B/T01/T04 | 원본 해시, 4통화 전수 검사와 표본 금액 재현 | 분포와 표본 매출 일치. 전수 스케일 검증으로 간주하지 않음; 품질 보고서와 경고 확인 |
| C/T02/T03/T05 | KRW/USD/CNY/JPY, 동일 통화 필터·비교 및 혼합 비교 | ×1 Decimal 그대로, 같은 통화만 정렬/비교, 혼합 비교 409/Agent 재질문, %와 pp 구분 |
| D/A/T09 | 의미 검증 | 모든 검색 차트 기간 단위, 상세/비교 단위, 요청 통화, 상위·중첩 결과의 경고; 통화 및 중첩 결과 부정 검사 |
| D/A/T09 | `contracts/currency_examples.json` 및 `validate_currency.py` | USD/CNY/JPY 독립 검색·각 3개 상세, 81개 근거씩, USD 비교. 기존 48개 HTTP mock은 별도 유지 |
| A/T08 | `currency_format.ts` 참조 테스트 및 실제 UI 이관 | 원/달러/위안/엔, N/A/0/음수, 2^53 초과 소수, 표시 HALF_UP, 정확한 필터 문자열, 입력 오류 및 128자 제한 |

실제 FastAPI/React/Ajv 및 C/D 구현 테스트는 별도로 수행한다. 참조 코드 통과를 실제 앱 완료로 기록하지 않는다.


## SQLite·KRX 필수 회귀 (기존 T01/T02/T04/T07/T09)
| 담당 | 시험 | 기대 결과 |
|---|---|---|
| B | 실제 CSV 초기 적재·재실행 | 503,190행/2,791기업 및 21 TEXT 원문·1기반 행 ID·03 DATA SPEC의 신규 SHA-256 보존; 중복 적재 없음 |
| B | KRX seed 매칭 | 2026-12-04 기준 2,772종목·2,602기업·473,201행; 미매칭 189기업/170종목 보존; 다른 기준일에는 관측값 기록 |
| B | 매칭 정책 | 앞자리 0/영문, 복수 종목에도 기업 중복 없음, KONEX 제외, 미매칭을 상장폐지로 단정하지 않음 |
| B | 갱신 | KST 날짜별 성공 1회; 실패 후 재기동 재시도; 양 시장 성공만 반영; 양 시장 빈 응답만 이전 날짜 탐색, 잘못된/부분/이전 기준일 응답 실패; 실패 로그와 이전 데이터 유지 |
| B | 조회 | 목록/resolve/get_company/get_accounts/get_evidence 모두 같은 상장 집합, 제외는 기존 오류, 동일 원문 Evidence ID 유지 |
| D | lifespan | KRX_API_KEY 미설정·빈 문자열·공백이면 설정 오류로 기동 중단(당일 성공 이력이 있어도 동일); 설정된 키 전달 후 B 준비 및 C 인덱스 생성; API 실패 시 정상 seed/목록으로 기동; 무효 DB/스냅샷 503; 수동 갱신 후 재시작 반영; 7 API 동일 |
| B/D | CLI 및 설정 | CSV 기반 init_db는 키 없이 가능; sync_krx --force는 키 필수(누락·공백 시 비정상 종료 및 DB 미변경); 인증/권한 오류 401/403은 API 실패 처리, 이전 정상 목록 유지; 키·인증 헤더 로그 금지 |
| C/A | 회귀 | KRW 기본 목록/검색 집계·평균·비교·Agent는 상장 후보만; 합성 mock 수치/스키마 그대로 |

참조 DDL/CSV 매칭 검증(실제 앱과 별도): `python docs/db/verify_db.py --dart data/raw/dart_financials_2025_enriched.csv --krx data/raw/krx_listings_20261204.csv` (저장소 루트). 실제 앱 구현·라이브 KRX 갱신·성능·E2E는 별도 시험이며 참조 통과로 완료 처리하지 않는다.

### DB 세부 시험 (기존 T01/T04/T09에 포함)

| 파일 | 필수 사례 | 기대 결과 |
|---|---|---|
| test_krx_loader.py | 양 시장 HTTP 200 빈 배열 / 한 시장 빈 배열 / 필드 누락 / 401·403 / timeout / JSON 오류 | 양쪽 빈 배열만 별도 미제공 신호; 나머지 실패, 키 노출 없음; 기존 CSV 빈 목록 거부 유지 |
| test_listing_sync.py | 오늘 양쪽 빈 배열 → 전일 정상; 주말 정상; 14일 경계; monotonic 30초 예산; 요청 timeout≤10초 | 휴장일 달력 없음, 날짜 감소는 미제공만, 새 요청 및 반영 예산 제한; 모의 시간으로 검증 |
| test_listing_sync.py | CSV 이력만 있음, KST 오늘 API 성공, 실패 후 재기동, 같은/과거 기준일 | 최초 API 시도, 당일 성공만 생략, 실패 재시도, 동일 기준일 성공, 과거 거부 |
| test_listing_sync.py | 시장별 기존 100개에서 추가·삭제 합계 4/5/6개, 총 수 동일 교체, 시장 이동 | 4% 허용, 5/6% 차단, 코드 교체 감지, 이동은 양 시장별 집계; 정보 변경만으로 차단하지 않음 |
| test_listing_sync.py | 급변, 일부 시장, 적재 중 예외, FK 오류 | 기존 목록/원본 유지, 실패 기록; SUCCESS/교체 동일 트랜잭션; 실패 이력 별도 |
| sync_krx.py | 일반/force/force+allow-large-change/allow-large-change 단독 | 하루 제한만 또는 급변 제한까지 우회; 단독 거부; 나머지 검증 유지, 실패 비정상 종료 |
| test_repository.py | 27 슬롯, 정확한 계정·기간 순서, Decimal 표현 차이, IS/CIS 근거 분리, 결측·충돌·복수 실패 | 03 DATA SPEC 3·5절 및 04 DATABASE SPEC 5절 판정 및 warnings, 원문 보존, 동일 ID 재현 |
| test_repository.py | get_accounts 호출 전 get_evidence, 제외 기업/근거, 정렬/검색, 준비 실패/갱신 실패 | 선호출 없이 근거 조회; 기존 도메인 오류; 정상 스냅샷으로 fallback, 무효 DB는 DATA_NOT_READY |
| test_real_data.py | 원본 503,190행/2,791기업, 5개 단위 표본, 초기 2,602기업/473,201행 및 C 계산 | 원본 고정값 유지, 초기 목록 기준 수치만 고정; 갱신 이후는 현재 View에서 계산 |


## 실제 데이터 회귀 기대값 (T01/T03/T04)

기업코드 `00126380`, 종목코드 `005930`, 공시번호 `20260310002820`, 사업연도 2025, 연결 CFS, KRW. 당기 제57기 / 전기 제56기 / 전전기 제55기. 금액은 CSV 원문 숫자이다. 매출은 아래 공시 표본 대조에서 KRW 기본 단위와 일치했으며 나머지 계정 전체의 단위는 검증하지 않았다.

| 계정 | 당기 (제57기) | 전기 (제56기) | 전전기 (제55기) |
|---|---:|---:|---:|
| 자산총계 (BS) | 566,942,110,000,000 | 514,531,948,000,000 | 455,905,980,000,000 |
| 부채총계 (BS) | 130,621,790,000,000 | 112,339,878,000,000 | 92,228,115,000,000 |
| 자본총계 (BS) | 436,320,337,000,000 | 402,192,070,000,000 | 363,677,865,000,000 |
| 유동자산 (BS) | 247,684,612,000,000 | 227,062,266,000,000 | 195,936,557,000,000 |
| 유동부채 (BS) | 106,411,348,000,000 | 93,326,299,000,000 | 75,719,452,000,000 |
| 매출액 (IS) | 333,605,938,000,000 | 300,870,903,000,000 | 258,935,494,000,000 |
| 영업이익 (IS) | 43,601,051,000,000 | 32,725,961,000,000 | 6,566,976,000,000 |
| 당기순이익 (IS/CIS 동일) | 45,206,805,000,000 | 34,451,351,000,000 | 15,487,100,000,000 |
| 영업활동현금흐름 (CF) | 85,315,148,000,000 | 72,982,621,000,000 | 44,137,427,000,000 |

| 당기 지표 | Decimal 계산 후 2자리 반올림 |
|---|---:|
| 영업이익률 | 13.07% |
| 순이익률 | 13.55% |
| 부채비율 | 29.94% |
| 유동비율 | 232.76% |
| 매출증가율 | 10.88% |
| ROE | 10.78% |

위 금액 및 지표는 고정 CSV의 회귀 시험 기대값이다.


- 고정 CSV SHA-256: `807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210`. 전전기 ROE 및 매출증가율 N/A. DB 무결성(FK/integrity)과 원자적 rollback 확인. 표본 일치는 전수 단위 검증을 의미하지 않는다.

### 통화별 매출 표본 (T01/T04)

| 기업 (기업코드) | CSV 원본 행 ID | 통화 | 당기 매출 CSV | 공시 수치 × 공시 배율 | 대조 자료 |
|---|---:|---|---:|---|---|
| 삼성전자 (00126380) | 340866 | KRW | 333605938000000 | 333605938 × 1000000 | [삼성전자 제57기 연결 손익계산서](https://www.samsung.com/sec/ir/reports-disclosures/public-disclosure/3737/) |
| SK하이닉스 (00164779) | 116570 | KRW | 97146675000000 | 97146675 × 1000000 | [제78기 감사보고서, KRX](https://kind.krx.co.kr/external/2026/03/05/001287/20260305002969/00591.htm) |
| 두산밥캣 (01032486) | 29926 | USD | 6181806000 | 6181806 × 1000 | [2025 연결 손익계산서, PDF 9쪽](https://www.doosanbobcat.com/kr/investment/finance/financeFile/view/225#page=9) |
| GRT (01170962) | 63 | CNY | 4943342767 | 4943342767 × 1 | [제13기 연결 손익계산서, KRX](https://kind.krx.co.kr/external/2025/10/02/000480/20251002001203/00591.htm) |
| JTC (01041828) | 286966 | JPY | 34026611684 | 34026611684 × 1 | [제32기 감사보고서 제31기 비교수치, KRX](https://kind.krx.co.kr/external/2026/05/13/000780/20260513001750/00591.htm) |

원본 CSV 금액과 Repository 반환값을 대조한다. 공시 배율을 CSV에 다시 곱하지 않는다.

## Day 6 — T12 연속 질문 인수 시험

별도 표시가 없는 질문은 같은 채팅방에서 순서대로 입력합니다.

| 번호 | 질문 흐름 | 기대 결과 |
|---|---|---|
| 1 | `삼성전자 전기 매출액 알려줘` → `그럼 부채비율은?` | 삼성전자 **전기 부채비율**을 조회하고 전기 근거를 표시합니다. |
| 2 | `삼성전자와 SK하이닉스 전기 영업이익률 비교해 줘` → `그럼 당기 영업이익률은?` | 같은 두 기업을 **당기 영업이익률**로 비교합니다. |
| 3 | `부채비율 40% 이하 기업 보여줘` → `그중 ROE 10% 이상만` | **부채비율 ≤ 40% AND ROE ≥ 10%**를 적용합니다. |
| 4 | 3번에 이어 `부채비율 기준을 50% 이하로 바꿔줘` → `그 조건 그대로 전기로 봐줘` | **부채비율 ≤ 50% AND ROE ≥ 10%**를 유지하고 마지막 요청에서 기간만 전기로 바꿉니다. |
| 5 | 4번 뒤 **새 방을 열고** `그중 ROE 10% 이상만` | 이전 방의 기간과 필터가 전달되지 않습니다. 어떤 검색에 조건을 추가할지 되묻습니다. |
| 6 | 단일 기업 문맥이 저장된 **구버전 채팅 기록**을 열고 `그럼 부채비율은?` | 저장된 기업을 이어받습니다. 기간 기록이 없으므로 **당기**를 사용합니다. |

재질문이 필요한 경우에는 데이터 패널 없이 확인 요청을 반환합니다. 조건을 추가하거나 변경한 뒤 `OK`가 나오면 모든 조건이 `search.applied`에 반영됐는지도 확인합니다.


추가: 잘못된 ContextSearch/null/기간 누락은 422, 합친 조건이 부적합하면 재질문, 실패·취소·방 전환 시 기존 문맥 보존, 독립 질문에서 기존 조건 미적용. 모든 기존 회귀 유지.

## Day 6 실행 및 추가 시험 확인

아래 시험 함수를 기준으로 기존 시험을 확인하고 누락된 경우 작성한다. 파일/함수 존재는 합격을 의미하지 않는다.

| 파일 | 필수 검증을 추적할 함수 |
|---|---|
| `test_agent.py` | `test_agent_context_rules`, `test_agent_route_carries_company_context_only_within_one_chat`, `test_agent_v8_search_followup_and_context_transitions`, `test_agent_llm_first_keyword_search_followup_unparsed_and_timeout_fallback` |
| `test_contract.py` | `test_v8_context_negative_mutations_and_serialization`, `test_search_result_medians_serialization_omission_and_negative_mutations`, `test_screening_to_wire_search_result_medians_integration` |
| `test_english_finance.py` | `test_english_condition_keeps_original_percent_and_operator`, `test_english_compound_condition_retains_currency_and_period`, `test_english_paraphrases_keep_requested_constraints`, `test_english_parser_never_executes_only_a_supported_fragment`, `test_english_metric_names_are_not_split_into_shorter_aliases` |
| `test_router.py` | `test_english_compare_uses_question_to_determine_analysis`, `test_v8_t12_followup_scenarios_and_screenshot_sk_filter`, `test_value_lookup_does_not_hijack_spoken_followup_metric_questions`, `test_llm_first_keyword_search_and_v8_followup_page_reset_and_contradiction` |
| `test_screening.py` | `test_median_uses_filtered_unrounded_samples_across_pages` |

추가 확인/시험 보강: A는 중앙값 표시 및 평균 대체, 방 전환 지연 응답·비교 후보 경합·입력 오류·Agent 추이(07 확인 항목)를 기존 프론트 시험과 대조하고 누락 사례를 추가한다. C/D는 중앙값의 빈/짝수 표본 및 실제 API 문맥 호환 사례가 기존 시험에 없는 경우 추가한다. B는 실데이터와 CLI 시험을 실제 저장소에서 확인한다.

Day 6에는 위 실행 명령의 전체 회귀, 계약 검증, 실데이터·성능·LLM·E2E를 다시 실행하고 결과를 확인한다. 미실행 필수 시험은 완료 처리하지 않는다.
