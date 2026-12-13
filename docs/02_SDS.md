# SDS | 소프트웨어 설계 명세서

v8.1 · 2026-12-14

## 1. 시스템 아키텍처

### 1.1 전체 시스템

```mermaid
flowchart LR
    U[사용자]
    subgraph SYS[FinSight AI]
        direction LR
        FE[Frontend<br/>React]
        BE[Backend<br/>FastAPI]
        DB[(SQLite 파일)]
        FE <-->|HTTP / JSON| BE
        BE <-->|기동 시 조회·갱신| DB
    end
    KRX[KRX Open API]
    AI[OpenAI API]
    U <-->|입력 / 결과| FE
    BE <-->|상장 목록| KRX
    BE <-->|계획·분석| AI
```

SQLite는 시스템 내부 파일 저장소이다. KRX 조회는 서버 기동 시 필요한 경우 수행한다.

### 1.2 백엔드 실행 컴포넌트

```mermaid
flowchart TB
    FE[Frontend]
    subgraph BE[Backend]
        API[API handlers · D]
        AG[AgentService · D]
        ROUTER[AgentRouter · D]
        TOOLS[ToolExecutor · D]
        FIN[FinanceService · C]
        GEN[DefaultReportGenerator · C]
        REPO[SQLiteRepository · B]
        LLM[OpenAILLMClient · C]
        API <-->|질의| AG
        API <-->|조회| FIN
        API <-->|분석| GEN
        API <-->|근거 조회| REPO
        AG <-->|질의 계획| ROUTER
        AG <-->|도구 실행| TOOLS
        AG <-->|기업 조회| REPO
        ROUTER <-->|기업 검색| REPO
        TOOLS <-->|조회| FIN
        TOOLS <-->|분석| GEN
        FIN <-->|재무 조회| REPO
        ROUTER <-->|계획 생성| LLM
        GEN <-->|분석 생성| LLM
    end
    FE <-->|HTTP / JSON| API
    LLM <-->|모델 호출| EXT[OpenAI API]
    REPO <-->|기동 시 조회| DB[(SQLite)]
```

양방향 연결선은 요청과 결과 반환을 나타낸다. 일반 조회는 메모리에 적재된 재무 데이터와 검색 인덱스(`ScreenIndex`)를 사용한다. `ToolExecutor`는 Agent 요청마다 생성된다.

- 서버 기동 시 `main.py`에서 서비스 객체를 구성하고 API에 주입한다. 내부 모듈은 `core`의 공통 모델과 인터페이스를 사용하며 HTTP 객체를 전달하지 않는다.
- 기업 검색·상세·비교는 LLM 없이 처리한다. API는 입력 검증, 응답 형식 변환 및 오류 처리를 담당한다.

## 2. 서비스별 입력·처리·출력

실선: 호출·입력 / 점선: 반환·출력. 공통 AI 분석은 2.4절 참조.

### 2.1 기업 탐색 (S01)

```mermaid
sequenceDiagram
    participant U as 사용자
    participant FE as Explore / Detail
    participant API as API
    participant F as FinanceService
    participant R as SQLiteRepository
    U->>FE: 최초 진입 또는 검색 조건 입력
    FE->>API: POST /api/v1/companies/search · SearchRequest
    API->>F: screen(SearchRequest)
    Note over F: ScreenIndex로 필터·집계·정렬·페이지 처리
    F-->>API: SearchResult
    API-->>FE: 목록·전체 건수·통계·추이
    FE-->>U: 기업 목록 표시
    opt 기업 상세 선택
        U->>FE: corp_code 선택
        FE->>API: GET /api/v1/companies/{corp_code}
        API->>F: detail(corp_code)
        F->>R: get_accounts(corp_code)
        R-->>F: AccountBundle
        Note over F: 지표·추이 계산 및 상세 구성
        F-->>API: DetailResult
        API-->>FE: 3기간 계정·지표·추이·근거 ID
        FE-->>U: 기업 상세 표시
    end
```

입력 조건: 기업명·코드, 기간, 통화, 재무제표 구분, 필터, 추세, 정렬, 페이지. 최초 진입은 빈 검색 요청 `{}`를 사용한다. AI 분석 요청은 2.4절의 경로를 이용한다.

검색 결과 통계는 페이지 분할 전에 계산한다. 백엔드는 재무 지표별 평균·중앙값 및 유효 표본 수를 계산하여 API 응답으로 제공한다. 화면은 중앙값을 우선 표시하고, 중앙값이 제공되지 않으면 평균을 표시한다.

### 2.2 기업 비교 (S02)

```mermaid
sequenceDiagram
    participant U as 사용자
    participant FE as ComparePage
    participant API as API
    participant F as FinanceService
    participant R as SQLiteRepository
    U->>FE: 기업 2~5개 및 기간 선택
    FE->>API: POST /api/v1/compare · CompareRequest
    API->>F: compare(CompareRequest)
    loop 각 비교 대상 기업
        F->>R: get_accounts(corp_code) · detail 재사용
        R-->>F: AccountBundle
    end
    Note over F: 비교 기준 검증·재무 지표 및 차이 계산
    F-->>API: CompareResult
    API-->>FE: 기업별 상세·비교 지표·차이
    FE-->>U: 비교 결과 표시
```

기업 선택에는 검색 API를 재사용한다. 비교 분석 요청은 2.4절의 경로를 이용한다.

### 2.3 AI Agent (S03)

```mermaid
sequenceDiagram
    participant U as 사용자
    participant FE as AgentPage
    participant API as API
    participant A as AgentService
    participant P as AgentRouter
    participant T as ToolExecutor
    participant F as FinanceService
    participant G as DefaultReportGenerator
    U->>FE: 자연어 질문
    FE->>API: POST /api/v1/agent/query · question, context
    API->>A: run(AgentRequest)
    Note over A: 이전 문맥 검증
    A->>P: plan(question, context, deadline)
    Note over P: 기업 식별·규칙 해석·필요 시 LLM 계획
    P-->>A: QueryPlan
    Note over A: 실행 계획 검증
    A->>T: execute(plan, deadline, question)
    alt 실행 가능한 질의
        T->>F: screen / detail / compare 중 필요한 호출
        F-->>T: SearchResult / DetailResult / CompareResult
        opt 공통 AI 분석 필요 시
            T->>G: generate(AnalysisFacts, question, period, deadline)
            G-->>T: AnalysisResult
        end
    else 재질문 또는 미지원
        Note over T: 재무 도구 호출 없이 상태 및 안내 구성
    end
    T-->>A: ToolExecutionResult
    Note over A: 응답 구성 및 문맥 갱신
    A-->>API: AgentResponse
    API-->>FE: 상태·결과·추천 질문·context
    FE-->>U: 답변 및 결과 표시
    Note over FE: 채팅방별 기록과 context를 localStorage에 저장
```

**질의 처리**

- 명시적 순위 검색은 해당 지표의 유효값과 근거가 있는 기업을 대상으로 한다.
- 특정 재무 수치 조회는 상세 결과에서 요청 수치와 근거를 직접 반환할 수 있다.
- 검색 결과 분석은 현재 페이지의 앞 최대 5개 기업을 대상으로 한다.

**대화 문맥 (F14)**

프론트엔드는 채팅방별 마지막 유효 문맥(대상 기업, 마지막 질의 의도, 조회 기간 및 검색 조건)을 저장하고 다음 요청에 전달한다. 백엔드는 요청 단위로 문맥을 검증하고, 후속 질문의 조건 유지·추가·교체 및 실행 결과에 따른 문맥 갱신을 수행한다. 독립 질문에는 이전 검색 조건을 자동 적용하지 않는다. 세부 처리 규칙은 [내부 인터페이스 명세](05_INTERNAL_INTERFACE_SPEC.md)를 따른다.

허용 도구는 `search`, `detail`, `compare`, `analyze`이며 요청당 최대 4회이다. 질의 계획과 분석은 총 45초의 처리 시간과 최대 1회의 재시도를 공유한다. 임의 SQL·Python 실행, 파일 접근 및 임의 URL 호출은 허용하지 않는다.

### 2.4 공통 AI 분석 (F11)

세 서비스는 공통 AI 분석 생성기를 사용한다.

```mermaid
sequenceDiagram
    participant C as API / ToolExecutor
    participant F as FinanceService
    participant G as DefaultReportGenerator
    participant L as OpenAILLMClient
    participant X as OpenAI API
    C->>F: 분석 대상 기업의 상세 / 비교 조회
    F-->>C: DetailResult / CompareResult
    Note over C: AnalysisFacts 구성 · Agent는 기존 결과 재사용 가능
    C->>G: generate(AnalysisFacts, question, period, deadline)
    Note over G: 목적별 사실·fact_ids 구성
    opt 분석 사실·모델 설정·시간 예산 충족
        G->>L: complete_json(messages, schema, deadline)
        L->>X: 분석 메시지 및 출력 스키마
        X-->>L: 모델 응답
        L-->>G: 분석 JSON
        Note over G: 문장·fact_ids·질문 범위 검증
    end
    G-->>C: AnalysisResult · summary, sections(근거 ID 포함), mode
```

| 서비스 | 호출 주체 | 분석 입력 |
|---|---|---|
| 기업 탐색 (S01) | API handlers | 1개 기업 상세 결과, 선택 기간 |
| 기업 비교 (S02) | API handlers | 2~5개 기업 비교 결과, 선택 기간 |
| AI Agent (S03) | ToolExecutor | 질문에 맞는 상세·비교 결과 또는 검색 표본, 질문, 기간 |

재무 수치의 계산과 비교는 Python Decimal로 수행한다. AI는 서버가 구성한 재무 사실을 분석하며, 공통 생성기는 응답의 문장·질문 범위·사실 ID(`fact_ids`)를 검증하고 원천 근거 ID(`evidence_ids`)로 연결한다.

개별 모델 호출은 최대 20초로 제한하며 SDK 자동 재시도는 사용하지 않는다. 모델 호출이 불가능하거나 실패하면 가능한 규칙 기반 분석으로 대체한다. 분석할 근거가 부족하면 `unavailable`을 반환한다.

## 3. 데이터 준비 및 서버 기동

### 3.1 최초 DB 구축 (F18)

```mermaid
flowchart LR
    CSV[/DART CSV<br/>KRX seed CSV/]
    ETL[init_db.py]
    DB[(SQLite)]
    REPORT[/품질 보고서/]
    CSV -->|읽기| ETL
    ETL -->|생성·적재| DB
    ETL -->|생성| REPORT
```

`scripts/init_db.py`는 원천 CSV를 검증하고 `finsight.db`와 `quality_report.json`을 생성한다. 이미 구축된 DB는 검증 후 유지한다. 최초 구축에는 KRX API 키가 필요하지 않다.

### 3.2 서버 기동 (F17, F19)

```mermaid
flowchart LR
    MAIN[main.py] -->|저장소 준비| PREP[prepare_repository]
    PREP <-->|DB 검증| DB[(SQLite)]
    PREP -->|갱신 요청| SYNC[sync_listings]
    SYNC <-->|상장 목록 요청·응답| KRX[KRX Open API]
    SYNC <-->|조회·갱신| DB
    PREP -->|검증·갱신 후 생성| R[SQLiteRepository]
    R <-->|데이터 조회·반환| DB
    R -->|재무 데이터| F[FinanceService]
```

서버 기동 시 품질 보고서를 기준으로 DB의 데이터셋 해시·행 수와 상장 목록을 검증한다. 당일 성공한 KRX API 갱신 이력이 있으면 재호출하지 않으며, 갱신 실패 시 기존 정상 목록을 보존한다. 이후 재무 데이터를 메모리에 적재하고 검색 인덱스를 구축하여 서비스 객체를 구성한다.

데이터 준비 실패 시 `/health`와 데이터 API는 503을 반환한다. KRX 키 설정 오류는 기동을 중단한다. 기동 후 일반 요청은 메모리 데이터를 사용하며 상장 목록을 자동 갱신하지 않는다.

---

세부 명세: [SRS](01_SRS.md) · [데이터](03_DATA_SPEC.md) · [DB](04_DATABASE_SPEC.md) · [내부 인터페이스](05_INTERNAL_INTERFACE_SPEC.md) · [API](06_API_SPEC.md) · [UI](07_UI_SPEC.md).
