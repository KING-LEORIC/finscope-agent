# FinSight AI

**공시 기반 기업 재무 탐색·비교·분석 AI Agent**

## 목차

- [목차](#목차)
- [1. 프로젝트 소개](#1-프로젝트-소개)
- [2. 주요 기능](#2-주요-기능)
- [3. 서비스 화면](#3-서비스-화면)
- [4. 시스템 아키텍처](#4-시스템-아키텍처)
- [5. 기술 스택](#5-기술-스택)
- [6. 데이터 구축 및 검증](#6-데이터-구축-및-검증)
- [7. 실행 방법](#7-실행-방법)
- [8. 프로젝트 구조](#8-프로젝트-구조)
- [9. 테스트](#9-테스트)
- [10. 팀 구성](#10-팀-구성)
- [11. 프로젝트 문서](#11-프로젝트-문서)

## 1. 프로젝트 소개

FinSight AI는 금융감독원 DART 재무제표와 한국거래소 KRX 상장 목록을 활용하여 기업의 재무 상태를 탐색하고 비교하는 서비스입니다. 공시 기반의 신뢰할 수 있는 재무 분석이 필요한 실무자와 개인 분석가를 대상으로 설계했습니다.

재무 조건 검색과 자연어 질의를 지원하며, 재무 수치의 계산은 Python에서 수행하고 AI는 검증된 재무 데이터를 바탕으로 분석 결과를 제공합니다. 재무 수치와 AI 분석 결과의 원천 근거를 확인할 수 있습니다.

주가 예측이나 투자 추천이 아닌, 객관적인 재무 데이터를 기반으로 기업의 재무 상태를 파악하고 비교하는 것을 목적으로 합니다.

## 2. 주요 기능

| 서비스 | 기능 |
| --- | --- |
| **기업 탐색** | 기업명·코드 및 재무 조건 검색, 검색 결과 통계(평균·중앙값), 기업 상세 조회, 재무 추이 및 AI 분석 |
| **기업 비교** | 2~5개 기업의 재무 수치와 지표 비교, 기준 기업 대비 차이 및 AI 분석 |
| **AI Agent** | 자연어 기반 기업 검색·상세 조회·비교·분석, 이전 검색 조건과 기간을 활용한 후속 질문, 채팅 기록 관리 |

재무 수치와 분석 결과의 원천 근거를 조회할 수 있으며, 서로 다른 통화나 재무제표 구분의 수치를 혼합하여 비교하지 않습니다.

### 2.1 AI Agent 질문 예시

- 영업이익률 10% 이상인 기업을 찾아줘.
- 그중 부채비율이 100% 이하인 기업만 보여줘.
- 삼성전자의 재무 상태를 분석해줘.
- 삼성전자와 SK하이닉스의 ROE를 비교해줘.

## 3. 서비스 화면

### 3.1 기업 탐색

재무 조건에 맞는 기업을 검색하고, 검색 결과의 주요 재무 지표와 통계를 확인합니다.

![기업 탐색 화면](docs/images/explore.png)

### 3.2 기업 상세

기업의 핵심 재무 지표, 기간별 재무 추이 및 근거 기반 AI 분석을 확인합니다.

![기업 상세 화면](docs/images/detail.png)

### 3.3 기업 비교

선택한 기업들의 재무 수치와 기준 기업 대비 차이를 비교하고 AI 분석 결과를 확인합니다.

![기업 비교 화면](docs/images/compare.png)

### 3.4 AI Agent

자연어로 재무 조건을 입력하여 기업을 검색하고, 후속 질문으로 검색 조건을 구체화합니다.

![AI Agent 화면](docs/images/agent.png)

## 4. 시스템 아키텍처

```mermaid
flowchart TB
    UI[React Frontend] <-->|HTTP API| API
    subgraph Backend[FastAPI Backend]
        API[API Router]
        Agent[AI Agent]
        Finance[Finance Service]
        Report[Report Generator]
        Repo[Data Repository]
        LLM[LLM Client]
        API --> Agent
        API --> Finance
        API --> Report
        API --> Repo
        Agent --> Finance
        Agent --> Report
        Agent --> Repo
        Agent --> LLM
        Finance --> Repo
        Report --> LLM
    end
    Repo --> DB[(SQLite)]
    LLM --> Model[OpenAI API]
```

- **Frontend / API**: 사용자 요청을 전달하고 기업 조회, 비교 및 분석 결과를 화면에 표시합니다.
- **Finance / Data Repository**: 재무 데이터를 조회하고 지표·추이·검색 통계를 계산합니다.
- **AI Agent / LLM**: 자연어 질의를 해석하고 필요한 도구를 실행하며, 조회된 재무 사실을 바탕으로 분석 결과를 생성합니다.

## 5. 기술 스택

| 구분 | 기술 |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Data / Database | pandas, SQLite, OpenDART, KRX Open API |
| AI Agent | OpenAI SDK, 규칙 기반 질의 처리, 도구 실행 |
| Test | pytest, Vitest, Playwright |
| Collaboration | Git, GitHub |

## 6. 데이터 구축 및 검증

2025년 사업보고서의 당기·전기·전전기 재무 데이터를 사용합니다. 재무제표 구분과 통화, 결산기간을 고려하며, 결측값을 임의로 0으로 대체하지 않습니다.

| 항목 | 내용 |
| --- | --- |
| 원천 데이터 | 2,791개 기업 · 503,190행 · 21개 컬럼 |
| 조회 대상 | 마지막 정상 KRX 코스피·코스닥 상장 목록과 매칭된 기업 |
| 재무 계정 | 자산총계, 부채총계, 자본총계, 유동자산, 유동부채, 매출액, 영업이익, 당기순이익, 영업활동현금흐름 |
| 재무 지표 | 영업이익률, 순이익률, 부채비율, 유동비율, 매출증가율, ROE |
| 데이터베이스 | 테이블 5개, 상장기업 조회용 View 1개 |

DART 원문 및 대체 계정 확인을 통해 핵심 계정의 결측값을 보강했습니다. 최초 DB 구축 시 보강된 재무 CSV와 KRX 상장 목록 CSV를 검증하고 SQLite에 적재합니다. 이후 서버 기동 시 KRX Open API로 상장 목록을 갱신하며, 당일 성공 이력이 있으면 생략하고 갱신 실패 시 마지막 정상 목록을 유지합니다. 실제 조회 기업 수는 상장 목록 갱신 및 검색 조건에 따라 달라집니다.

### 6.1 검증 결과

| 검증 항목 | 결과 |
| --- | --- |
| 전체 원천 데이터 핵심 계정 결측 | 2,007개 → 1,290개 (717개 복구) |
| 전체 원천 데이터 핵심 계정 결측률 | 2.66% → 1.71% |
| Agent 예시 질문 500건 개선 전후 | 의도 및 조건 충족 245건 → 488건 |
| Agent 별도 최종 검증 질문 100건 | 90건 충족 |

Agent 결과는 지정된 질문 집합에 대한 시험 기록이며, 일반적인 AI 정확도나 전체 기능의 검증 완료를 의미하지 않습니다.

- [데이터 보강·검증 보고서](reports/B/DATA_VALIDATION_REPORT.md)
- [AI 및 재무 계산 시험 결과](reports/C/TEST_RESULTS.md)

## 7. 실행 방법

### 7.1 프로젝트 다운로드

Python 3.13(의존성 파일 기준), Node.js LTS 및 Git이 설치되어 있어야 합니다.

```bash
git clone -b dev https://github.com/KING-LEORIC/finscope-agent.git
cd finscope-agent
```

현재 개발 코드가 있는 `dev` 브랜치를 기준으로 설명합니다.

### 7.2 데이터 준비

다음 두 CSV 파일을 별도로 확보하여 저장소 루트의 `data/raw/`에 배치합니다.

```text
data/
└── raw/
    ├── dart_financials_2025_enriched.csv
    └── krx_listings_20261204.csv
```

원천 CSV와 SQLite DB는 Git에 포함되지 않습니다. 초기 DB 구축에는 지정된 보강 데이터셋이 필요하며, 일반 DART 다운로드 파일로 그대로 대체할 수 없습니다. 데이터 형식 및 검증 기준은 [데이터 명세서](docs/03_DATA_SPEC.md)를 참고합니다.

### 7.3 백엔드 설정 및 실행

아래 명령은 Windows Git Bash 기준입니다. macOS/Linux에서는 가상환경 활성화 명령을 `source .venv/bin/activate`로 변경합니다.

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

`backend/.env`에 환경 변수를 설정합니다.

```dotenv
DATA_ROOT=../data
KRX_API_KEY=
LLM_API_KEY=
LLM_MODEL=
FRONTEND_ORIGIN=http://localhost:5173
```

- `KRX_API_KEY`: 서버 기동 및 상장 목록 갱신에 필요합니다. CSV 기반 초기 DB 구축에는 필요하지 않습니다.
- `LLM_API_KEY`, `LLM_MODEL`: 실제 LLM 사용 시 함께 설정합니다. 미설정 시 지원 범위 내에서 규칙 기반 처리 및 fallback으로 동작합니다.

```bash
python -m scripts.init_db
python -m uvicorn app.main:app --port 8000
```

DB와 데이터 품질 보고서는 `data/processed/`에 생성됩니다.

- API 문서: <http://localhost:8000/docs>
- 상태 확인: <http://localhost:8000/health>

### 7.4 프론트엔드 실행

저장소 루트에서 새 터미널을 열고 실행합니다.

```bash
cd frontend
npm ci
npm run dev
```

서비스 접속: <http://localhost:5173>

### 7.5 Mock 모드

원천 데이터와 API 키 없이도 프론트엔드의 예제 응답을 확인할 수 있습니다. 실제 재무 검색이나 LLM 실행이 아닌 고정 fixture 기반 모드입니다. 저장소 루트에서 실행합니다.

```bash
cd frontend
npm ci
VITE_API_MODE=mock npm run dev
```

## 8. 프로젝트 구조

```text
finscope-agent/
├── backend/
│   ├── app/
│   │   ├── api/          # HTTP API
│   │   ├── core/         # 공통 모델·설정·인터페이스
│   │   ├── data/         # 데이터 적재·DB·상장 목록·Repository
│   │   ├── finance/      # 재무 지표·검색·비교·추이 계산
│   │   ├── agent/        # 자연어 질의 처리·도구 실행
│   │   └── llm/          # LLM 연동·분석 결과 생성
│   ├── scripts/          # DB 구축·상장 목록 갱신·검증
│   └── tests/            # 백엔드 테스트
├── frontend/
│   ├── src/              # 화면·컴포넌트·API 연동
│   └── e2e/              # 브라우저 통합 테스트
├── docs/                 # 요구사항·설계·API 계약·시험 계획
└── reports/              # 데이터 검증 및 기능 시험 결과
```

## 9. 테스트

백엔드 단위 및 계약 테스트 (`backend/`):

```bash
python -m pytest -m "not real_data and not live_llm and not performance" -q
```

프론트엔드 테스트 및 빌드 (`frontend/`):

```bash
npm run test -- --run
npm run build
```

실데이터·라이브 LLM·성능 및 E2E 시험의 실행 조건과 절차는 [시험 계획서](docs/09_TEST_PLAN.md) 및 [백엔드 테스트 안내](backend/tests/README.md)를 참고합니다.

## 10. 팀 구성

4인 팀 프로젝트로, 모듈별 책임과 공통 인터페이스를 정의하여 병렬 개발을 진행했습니다.

| 이름 | 역할 | 담당 업무 |
| --- | --- | --- |
| 김주영 | PM / Frontend | 프로젝트 관리, UI·UX, React 화면 구현, API 연동 |
| 박효진 | Data Engineer | 재무 데이터 보강·검증, ETL, SQLite, KRX 갱신, Repository |
| 고진석 | AI Engineer | 재무 계산 엔진 및 근거 기반 LLM 분석 설계 및 프롬프트 엔지니어링 |
| 박범준 | Agent Engineer / Backend | FastAPI, 공통 모델, Agent 라우팅·도구 실행·문맥 처리 |

## 11. 프로젝트 문서

| 문서 | 내용 |
| --- | --- |
| [SRS](docs/01_SRS.md) | 요구사항 명세서 |
| [SDS](docs/02_SDS.md) | 시스템 설계서 |
| [Data Spec](docs/03_DATA_SPEC.md) | 재무 데이터 및 계산 기준 |
| [Database Spec](docs/04_DATABASE_SPEC.md) | DB 구조 및 상장 목록 갱신 |
| [Internal Interface Spec](docs/05_INTERNAL_INTERFACE_SPEC.md) | 내부 인터페이스 및 모델 |
| [API Spec](docs/06_API_SPEC.md) | API 요청·응답 명세 |
| [UI Spec](docs/07_UI_SPEC.md) | 화면 및 사용자 인터랙션 |
| [Development Plan](docs/08_DEVELOPMENT_PLAN.md) · [Test Plan](docs/09_TEST_PLAN.md) | 개발 및 시험 계획 |
| [Directory Structure](docs/00_DIRECTORY_STRUCTURE.md) · [Changelog](docs/CHANGELOG.md) | 상세 파일 구조 및 변경 이력 |

---

본 프로젝트는 공시 기반 재무 분석을 지원하는 서비스입니다.
