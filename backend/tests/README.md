# FinSight AI 백엔드 테스트 가이드 (`backend/tests/`)

이 문서는 `backend/tests/` 내 19개 테스트 파일의 **실행 순서, 선행 구현 파일, 필요 상태, 검증 목적**을 정리한 안내서입니다.  
전체 시험 합격 기준과 결과 양식은 [docs/07\_TEST\_PLAN.md](https://www.google.com/search?q=..%2F..%2Fdocs%2F07_TEST_PLAN.md)를 따릅니다.

---

## 1. 실행 전 공통 준비

반드시 `backend/` 폴더로 이동하고 `.venv` 가상환경을 활성화한 뒤 실행합니다.

```powershell
Set-Location C:\workspace\finscope-agent\backend
.\.venv\Scripts\Activate.ps1
```

- 공용 픽스처(`FakeRepository`, `FakeFinanceService`, `FakeReportGenerator`, `client`, `unready_client`)는 `conftest.py`에서 제공합니다.
- 합성 CSV 픽스처는 `fixtures/mini.csv`(DART 49행·4통화)와 `fixtures/krx_mini.csv`(KRX 상장 seed)를 사용합니다.

---

## 2. 구현 및 테스트 실행 순서 (의존성 순)

### 1단계 · 데이터 수집 · DB · 저장소 계층 (B)
하위 로더와 SQLite 저장소가 통과해야 상위 재무 계산과 API 테스트가 안정적으로 동작합니다.

| 순서 | 테스트 파일 | 먼저 구현할 파일 | 실행 전제 상태 | 검증 목적 |
|---:|---|---|---|---|
| 1 | `test_loader.py` | `app/data/loader.py`, `account_map.py` | `fixtures/mini.csv` (실DB 불필요) | 21개 컬럼, 앞자리 0·영문 종목코드 보존, 4통화 허용 및 6종 오타 통화 거부, SHA-256 |
| 2 | `test_krx_loader.py` | `app/data/krx_loader.py` | `fixtures/krx_mini.csv` (외부 API는 mock) | KRX 12필드 매핑, KOSDAQ GLOBAL 정규화, 양 시장 빈 응답 구분 및 부분 응답 거부 |
| 3 | `test_etl.py` | `app/data/database.py`, `etl.py`, `schema.sql` | 임시 `tmp_path` SQLite DB 자동 생성 | raw TEXT 원문 보존, `integrity_check`/`foreign_key_check`, 원자적 교체, `quality_report.json` |
| 4 | `test_listing_sync.py` | `app/data/listing_sync.py`, `repository.py` | 임시 DB + `requests` mock (실키 불필요) | 빈 `KRX_API_KEY` 거부, KST 일 1회 생략, 14일/30초 예산, 시장별 5% 급변 차단, 실패 시 기존 목록 유지 |
| 5 | `test_repository.py` | `app/data/repository.py` | 임시 DB + `requests` mock | KRX 상장사 필터링, `resolve` 우선순위, 27개 계정 슬롯, IS/CIS 근거 분리, `get_evidence` 단독 조회 및 ID 재현성 |

```powershell
python -m pytest tests/test_loader.py tests/test_krx_loader.py tests/test_etl.py tests/test_listing_sync.py tests/test_repository.py -q --tb=short
```

---

### 2단계 · 재무 계산 · 비교 · LLM 생성 계층 (C)
`FakeRepository` 기반으로 동작하므로 B의 실DB 완성 전에도 병렬로 검증할 수 있습니다.

| 순서 | 테스트 파일 | 먼저 구현할 파일 | 실행 전제 상태 | 검증 목적 |
|---:|---|---|---|---|
| 6 | `test_metrics.py` | `app/finance/metrics.py` | `conftest.py` fake 데이터 | Decimal 50자리 정밀도, 분모 0/음수 거부, 전전기 ROE·성장률 N/A, 기수 불일치 차단 |
| 7 | `test_trends.py` | `app/finance/trends.py` | `conftest.py` fake 데이터 | 엄격 부등식 기반 3기간 연속 증가·감소, 동일값 제외, 15개 시계열 순서 |
| 8 | `test_service.py` | `app/finance/service.py` | `FakeRepository` | 단일 기업 27계정+18지표(45개 값)·15시리즈 조립, 결측 상태 전파 |
| 9 | `test_screening.py` | `app/finance/screening.py` | `FakeRepository` | 초기 `{}` 기본값(KRW/당기/20개), AND 필터, 결측 제외 건수, null 마지막·동률 `corp_code` 정렬 |
| 10 | `test_comparison.py` | `app/finance/comparison.py`, `service.py` | `FakeRepository` | 2~5개 동일 통화/FS/연도 검증(409), 첫 기업 기준 `(n-1)*15` 차이, `pp`/통화 단위, null 전파 |
| 11 | `test_llm_client.py` | `app/llm/client.py` | OpenAI SDK mock (실키 불필요) | `complete_json` 타임아웃(20초)·재시도·SDK 예외 매핑, 키/원문 로그 미노출 |
| 12 | `test_generator.py` | `app/llm/prompts.py`, `generator.py` | 스텁 `LLMClient` | `fact_id`→`evidence_id` 서버 치환, 미등록 ID·외부 원인·투자 추천 환각 차단, `fallback`/`unavailable` 전환 |

```powershell
python -m pytest tests/test_metrics.py tests/test_trends.py tests/test_service.py tests/test_screening.py tests/test_comparison.py tests/test_llm_client.py tests/test_generator.py -q --tb=short
```

---

### 3단계 · Agent · HTTP API · OpenAPI 계약 계층 (D)
공통 스키마(`app/core/`)와 각 라우터가 `app/main.py`에 연결된 상태에서 실행합니다.

| 순서 | 테스트 파일 | 먼저 구현할 파일 | 실행 전제 상태 | 검증 목적 |
|---:|---|---|---|---|
| 13 | `test_router.py` | `app/agent/router.py` | `FakeRepository` | SDS 21개 자연어 사례 의도 분류(`SEARCH`/`DETAIL`/`COMPARE`/`ANALYZE`), 모호성 재질문·미지원 차단 |
| 14 | `test_agent.py` | `app/agent/tools.py`, `service.py` | `FakeRepository`/`FakeFinanceService`/`FakeReportGenerator` | 상위 도구 최대 4회·45초 예산, SQL/프롬프트 인젝션 무실행 차단, `PARTIAL` 패널 조합 |
| 15 | `test_api.py` | `app/main.py`, `api/companies.py`, `analysis.py`, `agent.py` | `conftest.py`의 `client`/`unready_client` | `/health`(200/503), `POST {}` 초기 목록, 7개 경로 정상 및 422/404/409/503/500, CORS |
| 16 | `test_contract.py` | `app/main.py` 및 7개 API 라우트 전체 | `docs/contracts/` 계약 파일 | FastAPI `/openapi.json` 경로 대조, 46개 응답 픽스처·실제 응답 스키마/의미 검증, 부정 변이 422 |

```powershell
python -m pytest tests/test_router.py tests/test_agent.py tests/test_api.py tests/test_contract.py -q --tb=short
```

---

### 4단계 · 실데이터 · 라이브 LLM · 성능 게이트 (통합 완료 후)
평소 단위 테스트에서는 `-m "not real_data and not live_llm and not performance"`로 제외하며, 통합 검증 시 마커별로 단독 실행합니다.

| 순서 | 테스트 파일 | 마커 | 실행 전제 상태 | 검증 목적 |
|---:|---|---|---|---|
| 17 | `test_real_data.py` | `real_data` | `python -m scripts.init_db` 완료(`finsight.db` 존재) + `KRX_API_KEY` | 실제 503,190행·상장 매칭 DB에서 삼성전자(`00126380`) 9계정·6지표(`ROE 10.78%` 등) 회귀 |
| 18 | `test_live_llm.py` | `live_llm` | `backend/.env`에 `LLM_API_KEY`, `LLM_MODEL` 설정 | 실제 LLM 질의 5건이 근거 ID 매핑·`UNIT_SCALE_UNVERIFIED`를 유지하고 외부 원인을 지어내지 않는지 확인 |
| 19 | `test_performance.py` | `performance` | `finsight.db` 구축 완료 + `KRX_API_KEY` | warm 상태 검색·상세 조회 각 20회 `p95 <= 2.0초` 달성 여부 측정 |

```powershell
# 실데이터 회귀
python -m pytest -m real_data -q --tb=short

# 라이브 LLM 평가 (키가 있을 때만)
python -m pytest -m live_llm -q --tb=short

# warm p95 성능 측정
python -m pytest -m performance -q --tb=short
```

---

## 3. 일상 개발용 전체 단위 테스트 한 줄 명령

```powershell
python -m pytest -m "not real_data and not live_llm and not performance" -q --tb=short
```
