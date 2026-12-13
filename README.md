# FinSight AI | 팀 개발 킥오프

v8.1 · 2026-12-14 · 4인 / 기본 5일 + Day 6 · React + FastAPI

**설계·계약 패키지이며 실행 가능한 앱은 아니다.** v8.1은 팀 공통 개발 기준이며 기존 7개 API, 9계정·6지표·3기간, SQLite 및 KRX 갱신 정책을 유지한다. 기간·검색 조건 계승과 평균·중앙값 계약을 반영하며 Day 6에 추가 개발 및 최종 검증을 배치한다. 팀 저장소에 전체 ZIP을 덮어쓰지 말고 변경 파일만 비교 병합한다.

## 목표
기업 탐색, 상세, 비교, AI Agent. Python이 수치를 계산하고 AI는 질문을 구조화하고 검증된 결과를 해석한다. 투자 추천 서비스가 아니다.

## 읽는 순서
| 순서 | 문서 | 담당 / 용도 |
|---|---|---|
| 0 | [DIRECTORY STRUCTURE](docs/00_DIRECTORY_STRUCTURE.md) | 전원: 파일 위치·소유권 |
| 1 | [SRS](docs/01_SRS.md) | 전원: 요구사항·수용 기준 |
| 2 | [SDS](docs/02_SDS.md) | 전원: 시스템 구조·모듈 책임 |
| 3 | [DATA SPEC](docs/03_DATA_SPEC.md) | B/C: 데이터·계정·계산 |
| 4 | [DATABASE SPEC](docs/04_DATABASE_SPEC.md) | B/D: SQLite·KRX·기동 |
| 5 | [INTERNAL INTERFACE SPEC](docs/05_INTERNAL_INTERFACE_SPEC.md) | B/C/D: 내부 모델·Protocol |
| 6 | [API SPEC](docs/06_API_SPEC.md) | 전원: 외부 요청·응답·오류 |
| 7 | [UI SPEC](docs/07_UI_SPEC.md) | A/D: 화면·상태·API 연결 |
| 8 | [DEVELOPMENT PLAN](docs/08_DEVELOPMENT_PLAN.md) | 전원: 담당자별 개발 순서 |
| 9 | [TEST PLAN](docs/09_TEST_PLAN.md) | 전원: 시험·합격 기준 |
| — | [CHANGELOG](docs/CHANGELOG.md) | 변경 이력 |


## 역할
| 역할 | 단독 소유 범위 | 인터페이스 인수인계 |
|---|---|---|
| A PM / Frontend | React, 화면 테스트, Git/일정/데모 | D의 API 계약을 사용; B/C UI 직접 수정 금지 |
| B Data Engineer | 로더, ETL, SQLite 구축, KRX 수집·갱신, 계정 매핑, repository | C에게 AccountBundle/CompanyRef 전달 |
| C AI Engineer | 재무지표, 추세·비교·검색 계산, LLM 해석 | D에게 FinanceService 및 ReportGenerator 제공 |
| D Agent Engineer / Backend | 공통 모델, FastAPI, 라우팅, 도구 실행, 문맥 | A에게 API 계약서, mock 응답 제공 |

## 스택 및 결정 사항
React + TypeScript + Vite + React Router + Tailwind CSS + Recharts + fetch; Python 3.11+, FastAPI, Uvicorn, Pydantic 2, pandas, sqlite3(표준 라이브러리), requests, pytest/httpx, LLM SDK 1종; Vitest/React Testing Library, Playwright. 단일 모노레포, 로컬 개발, 단일 백엔드 워커, 로컬 SQLite + 메모리 인덱스. 외부 DB 서버, 로그인, 실시간 주가, 별도 뉴스 검색은 제외한다. 팀 환경에 맞춰 Day 1에 실제 설치 가능한 버전을 고정하고 requirements.txt/package-lock.json을 커밋한다. 프론트와 백엔드 포트는 각각 5173/8000, Vite 개발 프록시 /api 및 /health → localhost:8000.

## 착수 절차
1. 원본 CSV를 `data/raw/dart_financials_2025_enriched.csv`에 복사하고 TEST PLAN의 SHA-256과 대조한다. KRX API 수집 CSV `data/raw/krx_listings_20261204.csv`도 복사한다. CSV·DB·키는 Git 제외. 최초 DB 구축은 아래 명령 참조.
2. 전원 SRS/DATA/SDS/API 합의. D는 공통 모델을 확정하고 A/B/C는 계약과 mock으로 병렬 착수한다. Python/Node/LLM SDK·모델·Ajv 8(2020-12) 버전은 Day1 결정 후 잠금 파일에 기록한다.
3. `python -m pip install jsonschema` 후 `python docs/contracts/validate_contract.py`, `python docs/contracts/validate_responses.py`, `python docs/contracts/validate_negative.py`, `python docs/contracts/validate_currency.py`를 실행한다. TypeScript 검증 명령은 TEST PLAN 참조.
4. Day1 FastAPI 뼈대/health와 React mock, Day2 검색·상세 API 및 모듈 테스트, Day3 나머지 API 연결, Day4 필수 기능 동결 및 E2E, Day5 결과 기록과 시연. Day 6 추가 기능 및 최종 회귀는 08·09 참조.

## 기준 파일
- [API 계약서](docs/contracts/api_contract.json): wire 계약 원본 (API 계약 버전 4.3.0; 문서 버전 v8.1과 별개).
- [TypeScript](docs/contracts/types.ts), [mock](docs/contracts/mock_examples.json), [48개 응답 시나리오](docs/contracts/response_scenarios.json), `docs/contracts/responses/`: 전체 응답 body와 HTTP 상태.
- [수신 코드](docs/contracts/examples/response_client.ts): [검증기](docs/contracts/examples/validator.ts), [Mock fetch](docs/contracts/examples/mock_fetch.ts)와 함께 쓰는 참조 코드.
- [외화 합성 예제](docs/contracts/currency_examples.json), [외화 계약 검사](docs/contracts/validate_currency.py), [정밀 단위 변환 참조](docs/contracts/examples/currency_format.ts). 기존 48개 고정 HTTP mock과 별도인 통화별 독립 테스트 데이터다.
- [내부 모델·Protocol](docs/contracts/examples/internal_contract.py), [의미 검증](docs/contracts/semantic_rules.py), [비정상 계약 시험](docs/contracts/validate_negative.py).
- `docs/references/`: UI 참고 이미지 4장.

API 불일치 시 D가 원인 확인 후 API 계약서·타입·fixture·명세를 같은 PR에서 갱신하고 A는 프론트 타입 및 fixture 3개를 원본과 동기화한다. 업무 규칙은 SRS/DATA, 내부 호출·스키마는 INTERNAL INTERFACE SPEC 및 참조 코드, 아키텍처·조립은 SDS, 화면 배치 및 UX는 UI, 전체 트리는 DIRECTORY STRUCTURE, 일정·경로·담당은 DEVELOPMENT PLAN, 합격 기준은 TEST PLAN에서 관리한다. 원본 CSV, 완성된 실제 앱, 실제 LLM 실행은 포함되지 않는다. 실제 앱 코드는 팀 저장소에서 유지한다. 이번 ZIP에는 DB 참조 SQL 외 실제 앱 코드가 없다.

## Day1 합의 게이트
- B/C/D: [05_INTERNAL_INTERFACE_SPEC.md](docs/05_INTERNAL_INTERFACE_SPEC.md)에서 공통 모델·Protocol과 예제를 확인하고 `python docs/contracts/examples/internal_flow_example.py`를 실행한다. 내부 AgentResponse 보완과 미정의 도구 반환형은 D가 승인·확정한다.
- D: `api_contract.json`은 내부 저장소 파일명이다. FastAPI `/openapi.json` 자동 생성 URL 및 `/docs`는 변경하지 않는다. 계약 파일의 `openapi` 키도 표준 필드이므로 유지한다.
- B/C: 원본 해시·통화 전수 검증, 금액 스케일 표본 대조 완료. KRW=원, USD=달러, CNY=위안, JPY=엔으로 ×1을 적용한다. 전수 단위 검증은 하지 않았으므로 `UNIT_SCALE_UNVERIFIED`를 유지하고 화면의 금액 해석은 가정임을 명시한다. 단위 불일치가 확인되면 ETL 실패 처리한다. [DATA SPEC 5.1절](docs/03_DATA_SPEC.md).
- A/D: API mock/real 전환, 공통 모델, 요청 기본값 및 오류 의미를 합의하고 계약 검사를 통과한 뒤 개발한다.
- 팀 환경에서 Python 3.11+, Node LTS, Ajv 8을 설치·잠금한다. `.env.example`에 `DATA_ROOT`, `LLM_API_KEY`, `LLM_MODEL`, `FRONTEND_ORIGIN`, `KRX_API_KEY`(필수: 서버 기동 및 수동 갱신)를 기재한다. 실제 키는 서버 `.env`에만 둔다. 상세 실행 명령은 [시험 계획](docs/09_TEST_PLAN.md).

## 첫 화면 목록
React `/` 진입 시 `POST /api/v1/companies/search`에 `{}`를 보낸다. 기본 KRW/당기/매출 내림차순/20개, 조건 없음. 상장 필터는 B에서 항상 적용하며 추가 UI/요청 필드는 없다. 초기 응답은 [search_initial_200.json](docs/contracts/responses/search_initial_200.json). 별도 API 추가 없이 기존 목록·필터 검색을 재사용한다.

## 로컬 실행 (팀 저장소에서)
```bash
cd backend
python -m scripts.init_db
python -m uvicorn app.main:app --port 8000
# 수동 갱신: 서버를 종료한 뒤 실행하고 재시작
python -m scripts.sync_krx
# 당일 성공 제한만 우회: --force
# 관리자 확인 후 급변 제한도 우회: --force --allow-large-change
```
`init_db`는 원본 CSV와 KRX seed를 검증해 DB를 생성한다. 이미 생성된 DB는 기본적으로 덮어쓰지 않는다. D는 기동 시 B의 `prepare_repository(data_root, krx_api_key)`를 호출한 뒤 기존 C의 인덱스를 구축한다. `KRX_API_KEY`는 서버 기동과 수동 갱신에 필수이며, 미설정·공백이면 설정 오류로 실행을 중단한다. CSV 기반 최초 DB 구축에는 키가 필요하지 않다. 설정된 키로 API 호출이 실패하면 마지막 정상 목록을 유지한다. 양 시장 모두 빈 응답일 때만 이전 날짜를 탐색한다. 시장별 종목 추가·삭제 합계 5% 이상이면 기본적으로 갱신 중단. 휴장일 달력 및 자동 스케줄러 없음. 자세한 정책은 [DB 명세](docs/04_DATABASE_SPEC.md).

기존 데이터셋 전환 시 서버를 종료하고 기존 DB와 품질 보고서를 함께 백업한 뒤 `init_db`로 재구축한다. 기존 CSV는 별도 읽기 전용 백업으로 유지한다. 데이터셋 해시 변경으로 Evidence ID도 변경된다. `quality_report.json`은 ETL 자동 생성물이다.

## v8.1 필수 구현 및 검증 범위

- 검색: 평균·중앙값·유효 표본 수, 중앙값 우선 표시(미제공 시 평균).
- Agent: 기간·검색 조건 계승, 채팅방별 Context 저장·복원.
- Day 6: 추가 기능과 기존 데이터·API·UI 회귀 검증. 실제 시험 완료 여부는 09 기준으로 판단한다.

문서 및 참조 계약 정돈과 실제 서비스 시험은 별개다. 팀 저장소의 구현은 본 명세와 계약에 맞춘다. 실제 DB·HTTP·LLM·E2E 시험은 09에 따라 수행한다.
