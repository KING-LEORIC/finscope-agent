# DATABASE SPEC | SQLite 및 KRX 상장 필터

v7.3 · 2026-12-07 · B 설계/구현 · D 기동 연동 · A/C 검토

## 1. 범위와 변경 원칙

- 원천: 기존 2025년 사업보고서 CSV 그대로. 21개 컬럼/502,819행/2,791기업 전량 보존. 당기/전기/전전기, 9계정·6지표, Decimal 및 원본 해시/Evidence 계약 유지.
- SQLite 파일 `data/processed/finsight.db`. 별도 DB 서버/ORM 불필요, Python `sqlite3`. 기존 loader/계정 매핑 사용. DB 내부 변경은 B 소유이며 C/D는 기존 5개 조회 함수 사용.
- 마지막 정상 KRX 코스피·코스닥 상장 종목 목록으로만 기본 조회 범위 제한. KONEX 제외, KOSDAQ GLOBAL은 KOSDAQ에 포함. 재무 데이터가 없는 종목을 임의 생성하지 않는다. 현재 거래 가능/거래정지 여부는 판정하지 않는다.
- 다년도 보고서 도입, 계정/지표 확대, 업종·테마·주가·가치평가 모두 미정. 여러 CSV를 식별할 수 있는 키만 마련하고 이번 로더는 여전히 2025/11011 한 데이터셋만 허용한다. 다년도 수치 선택 정책이나 연도 기반 분석은 구현하지 않는다.
- 본 ZIP은 설계 패키지이다. `docs/db/schema.sql`은 실행 가능한 참조 DDL, `docs/db/verify_db.py`는 실제 CSV 검증용이다. 아래 앱 파일은 팀 저장소에서 구현할 대상이다.

## 2. 실제 데이터 근거

| 파일 | 기준 | 관측값 |
|---|---|---|
| `dart_financials_2025_all.csv` | 기존 원본 | 21컬럼, 502,819행, 2,791기업, SHA-256 `e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684` |
| `krx_listings_20261204.csv` | API 2026-12-04 | 12컬럼, KOSPI 935, KOSDAQ 1,837, 합계 2,772종목 |
| `data_4234_20261207.csv` | 홈페이지 2026-12-07 | 2,879종목(KONEX 107 포함); 대상 2,772종목과 API의 종목코드 집합 일치 |

정확한 종목코드 교집합 기준 2,602기업/472,900행(기업 기준 93.23%), DART 미매칭 189기업(코넥스 13, 전체 목록 미존재 176), KRX 미매칭 170종목. KRX 시장별 KOSPI 824/935, KOSDAQ 1,778/1,837. 매칭 수치는 기준일의 관측 결과로, 운영 중 상수로 사용하지 않는다. 재무 원본 189기업을 삭제하지 않는다. 미매칭 종목 중 우선주 및 신규 상장 등이 존재하나 모든 미매칭 사유를 확정하지 않는다. 회사명/종목약명은 서로 다를 수 있으므로 이름으로 강제 매칭하지 않는다. 종목코드 변경·재사용에 따른 동일 법인 여부는 미검증이다. 필요 시 DART 고유번호 등 근거를 별도 확보한다.

## 3. ERD (5개 테이블 + 1 View)

```mermaid
erDiagram
    datasets ||--o{ raw_financials : contains
    companies ||--o{ raw_financials : owns
    companies o|--o{ krx_listings : matches
    sync_history ||--o{ krx_listings : supplies
    datasets {
        INTEGER dataset_id PK
        TEXT filename
        TEXT sha256 UK
        INTEGER bsns_year
        INTEGER row_count
        TEXT imported_at
    }
    companies {
        TEXT corp_code PK
        TEXT corp_name
        TEXT stock_code UK
    }
    raw_financials {
        INTEGER dataset_id PK,FK
        INTEGER source_row_id PK
        TEXT corp_code FK
        TEXT bsns_year
        TEXT rcept_no
        TEXT account_id
        TEXT thstrm_amount
    }
    krx_listings {
        TEXT stock_code PK
        TEXT corp_code FK
        TEXT isin UK
        TEXT market
        TEXT as_of_date
        INTEGER sync_id FK
    }
    sync_history {
        INTEGER sync_id PK
        TEXT source
        TEXT as_of_date
        TEXT started_at
        TEXT finished_at
        TEXT status
        INTEGER record_count
        TEXT error_message
    }
```

ERD의 raw_financials/krx_listings는 대표 필드만 표시한다. 전체 컬럼/제약은 [schema.sql](db/schema.sql)이 기준이다. KRX의 기업 FK는 NULL 허용이며 현재 버전은 DART의 대표 종목코드 exact match만 연결한다. 우선주를 동일 법인으로 연결하는 별도 매핑은 구현하지 않는다. `v_listed_companies`는 `companies`와 `krx_listings`의 매칭 집합을 반환하는 일반 VIEW(데이터 중복 저장 없음)이다.

| 테이블 | 컬럼/제약 및 역할 |
|---|---|
| `datasets` | dataset_id PK, filename, sha256 UNIQUE, bsns_year, row_count, imported_at; v7.3 한 데이터셋만 적재 |
| `companies` | corp_code TEXT PK(8자리), corp_name, stock_code TEXT UNIQUE(6자리 숫자/대문자); DART 전량 |
| `raw_financials` | DATA SPEC 2절의 21개 원본 컬럼 전부 TEXT NOT NULL(원본 빈 문자열 보존) + dataset_id FK + source_row_id INTEGER; 복합 PK(dataset_id, source_row_id), corp_code FK |
| `krx_listings` | 아래 12개 원본 대응 필드 + corp_code nullable FK + as_of_date + sync_id FK; stock_code PK, isin UNIQUE |
| `sync_history` | sync_id PK, source(CSV/API), as_of_date(실패 시 NULL 가능), started_at/finished_at(KST ISO8601), status(SUCCESS/FAILED), record_count, error_message(키/민감 정보 제거) |

인덱스: `raw_financials(corp_code,dataset_id)`, `krx_listings(corp_code)`, `sync_history(source,status,finished_at)` 및 PK/UNIQUE 자동 인덱스. 실제 조회 성능은 구현 후 시험한다. 모든 연결에서 `PRAGMA foreign_keys=ON`, 요청별/작업별 독립 연결 사용(기본 thread 제한 유지), 쓰기 트랜잭션 및 적정 busy_timeout 적용. SQL은 매개변수 바인딩, 사용자 자유 SQL 금지.

## 4. KRX 필드 매핑 (원본 12개 전부 보존)

| 홈페이지 CSV | API 필드 | DB 필드 (TEXT) |
|---|---|---|
| 표준코드 | ISU_CD | isin |
| 단축코드 | ISU_SRT_CD | stock_code |
| 한글 종목명 | ISU_NM | stock_name |
| 한글 종목약명 | ISU_ABBRV | stock_abbr |
| 영문 종목명 | ISU_ENG_NM | stock_name_en |
| 상장일 | LIST_DD | listed_at |
| 시장구분 | MKT_TP_NM | market |
| 증권구분 | SECUGRP_NM | security_type |
| 소속부 | SECT_TP_NM | section_name |
| 주식종류 | KIND_STKCERT_TP_NM | stock_type |
| 액면가 | PARVAL | par_value |
| 상장주식수 | LIST_SHRS | listed_shares |

위 필드를 정규화하여 저장한다(상장일 YYYY-MM-DD, 시장 KOSDAQ GLOBAL→KOSDAQ; 홈페이지 원본 CSV는 별도 보존). 수치 필드의 문자열을 보존하고 현재 계산에 사용하지 않는다. 홈페이지 CSV는 CP949, API seed는 UTF-8-sig로 읽는다. 원본 CSV의 실제 컬럼명을 확인하고 명시적 매핑, 결측/스키마 오류를 무시하지 않는다. 현재 서비스는 KOSPI/KOSDAQ 전체 종목 목록을 저장한 뒤 DART와 일치하는 기업만 조회한다. 우선주/스팩 등 별도 제외 정책은 이번에 추가하지 않는다.

## 5. 로컬 구축 및 배포

```text
data/raw/dart_financials_2025_all.csv
        krx_listings_20261204.csv
data/processed/finsight.db          # 자동 생성, Git 제외
               quality_report.json # 자동 생성
```

- 팀원에게 원본 CSV 두 개와 구축 스크립트를 별도 전달한다. ZIP에는 원본 CSV/DB/키를 포함하지 않는다. `.gitignore`: 원본 CSV, `*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal`, 임시 파일, `.env` 제외.
- 최초 구축: backend에서 `python -m scripts.init_db`. 원본 해시·행·스키마 및 단위/통화 정책은 DATA SPEC에 따른다. B의 `loader.py` 출력에서 원본 문자열과 source_row_id를 보존한다. `datasets` 및 `companies` 구축 후 원본 행 적재, KRX seed 검증/매칭 후 SUCCESS 기록 및 목록 적재. 품질 보고서에는 기존 원천 통계·해시·단위 정책 유지, seed 기준일과 초기 매칭 수 추가(초기 관측값임을 명시; 최신 갱신은 sync_history/DB 조회).
- 임시 DB에서 일괄 트랜잭션 후 `integrity_check`, `foreign_key_check`, 행/기업/원본 해시 대조, view 결과 확인. 연결 종료 후 파일 교체. 품질 보고서도 임시 파일 후 교체; 두 파일 교체는 단일 원자 연산이 아니므로 서버는 해시/행 수 불일치 감지 시 DATA_NOT_READY. 같은 원본으로 재실행 시 검증 후 no-op(기존 KRX 목록 유지); 다른 원본 또는 기존 DB 불일치 시 실패, 명시적 관리자 복구/재구축 필요. 서버 실행 중 DB 재구축 금지.
- 서버 기동 시 DB/품질 보고서 준비 확인; 자동으로 원본 재적재하지 않는다. KRX 갱신은 재무제표·datasets/companies/raw_financials·Evidence를 변경하지 않는다.

## 6. KRX API 및 갱신

실제 사용자 테스트에서 코스피·코스닥 호출 및 통합 CSV 생성 성공(2026-12-04). 인증키 하나, 서비스별 이용 승인 필요. `backend/.env`의 `KRX_API_KEY`는 서버 기동 및 수동 갱신에 필수이며 서버 측에서만 사용한다. 최초 CSV 기반 DB 구축에는 키가 필요하지 않다. requests의 타임아웃을 설정하고 키/인증 헤더를 로그에 출력하지 않는다.

| 시장 | GET endpoint |
|---|---|
| KOSPI | `https://data-dbg.krx.co.kr/svc/apis/sto/stk_isu_base_info` |
| KOSDAQ | `https://data-dbg.krx.co.kr/svc/apis/sto/ksq_isu_base_info` |

헤더 `AUTH_KEY`, query `basDd=YYYYMMDD`, JSON `OutBlock_1` 배열. 공식 출처 [KRX OPEN API](https://openapi.krx.co.kr/) 및 [정보데이터시스템](https://data.krx.co.kr/). API 사용 조건 준수; 교육용 사용과 상업적 재배포 권한은 별도 검토.

### 6.1 실행 정책

| 경우 | 처리 |
|---|---|
| 첫 DB 구축 | seed CSV로 마지막 정상 목록 초기화 (source=CSV) |
| FastAPI 기동 | 필수 키 검증 후 KST 오늘 API SUCCESS 기록 없을 때 한 번 갱신 시도; 성공 이력 있으면 생략 |
| 키 미설정·빈 문자열·공백 | 설정 오류로 서버 기동 또는 수동 갱신 중단(당일 성공 이력/seed 유무와 무관); DB 미변경, 키 원문 로그 금지 |
| 키 설정 후 API/갱신 실패 | 이전 정상 목록 유지, 실패 이력 기록, 다음 기동에서 재시도 |
| 성공한 날 재기동 | 자동 갱신 생략 |
| 장기간 켜둔 서버 | 자동 갱신하지 않음; 별도 스케줄러 없음 |
| 수동 갱신 | 서버 종료 후 필수 키 검증 및 `python -m scripts.sync_krx --force`; 성공 여부 확인 후 재시작 |
| 정상 스냅샷 없음 | DATA_NOT_READY/503; 필터 우회 금지 |

“하루 1회”는 KST 기준 **성공한 API 갱신**을 의미한다. 실패는 성공으로 간주하지 않으며 CSV 적재도 API 성공으로 계산하지 않는다. `as_of_date`(KRX 데이터 기준일)와 `finished_at`(수집 시각)을 구분한다. 요청 시 API를 호출하지 않는다. 거래정지/실시간 상장 변경은 보장하지 않는다.

### 6.2 기준일과 정상 응답 검증

설계 제안: KST 오늘부터 이전 최대 14일 이내(휴장 포함)에서 양 시장 동일 기준일의 최신 정상 목록을 탐색. 오늘 데이터 미제공이 확인되는 경우에만 이전 날짜를 시도한다. 인증/권한 오류(401/403), timeout, 비정상 응답/일부 시장만 존재하는 경우는 실패로 처리하며 해당 날짜의 한 시장만 교체하지 않는다. 동일 기준일의 양 시장 유효 응답이 필요하며 저장된 기준일보다 과거면 갱신하지 않는다. 동일 기준일 재수집은 정상 확인 후 성공 처리 가능. 데이터 미제공 응답 형태와 실제 제공 시각은 아직 검증 전이므로 구현 시 휴장일/최신 날짜 테스트 필요. 시도 횟수 및 전체 기동 시간 상한을 B/D가 정해 무한 대기를 방지한다.

정상 판정: HTTP 성공, JSON/필수 12필드, 양 시장 nonempty, 각 시장 값 일치, 종목코드 `^[0-9A-Z]{6}$`/ISIN 12자리 및 중복 없음, 날짜·기준일 검증. 기존 목록과 비교해 건수/코드 급변·불완전 의심 시 자동 반영 금지하고 관리자 검토(정량 기준은 구현 전 B 합의; 2,772를 고정 정상값으로 사용 금지). API 제공 목록의 완전성은 필드 검증만으로 증명되지 않는다. 불확실한 종목은 이전 정상 목록을 유지한 채 재검증한다.

### 6.3 원자적 갱신

1. 두 시장 데이터를 메모리/임시 staging에서 수집·정규화·검증한다. 코드 exact match로 corp_code를 연결하고 미매칭은 NULL.
2. 단일 쓰기 트랜잭션에서 SUCCESS sync_history 행 생성, 기존 krx_listings 전체 교체, FK/행 수/View 결과 확인, commit. 둘 중 한 시장 실패 또는 저장 실패 시 rollback. 실패 이력은 rollback 이후 별도 트랜잭션에 기록(실패 로그 기록 자체가 불가능한 DB 장애는 파일/서버 로그).
3. 목록에 없는 기업은 조회에서 제외될 뿐 raw 데이터는 유지한다. 이 목록은 최신 스냅샷 전용이며, 이전 KRX 목록 전체를 이력으로 보존하지 않는다(sync_history에는 실행 이력만). 누락을 상장폐지로 확정하지 않는다. 과거 상장 상태/백테스트는 범위 밖.
4. MVP 단일 worker 및 서버 정지 후 수동 갱신을 전제로 한다. 동시에 여러 구축/갱신 프로세스 실행 금지(쓰기 lock/관리자 절차). 서버가 실행 중일 때 DB를 외부 갱신하지 않아 C 인덱스와 일치하도록 한다.

## 7. 조회와 기존 계약

```sql
SELECT * FROM v_listed_companies ORDER BY corp_code;
-- 원본은 유지하고 기업 조회 범위만 제한
SELECT r.* FROM raw_financials r
JOIN v_listed_companies c USING(corp_code)
WHERE r.dataset_id = ? AND r.corp_code = ?;
```

`resolve`, `get_company`, `get_accounts`, `list_companies`, `get_evidence`는 모두 같은 조회 집합을 사용한다. 제외 기업은 resolve 결과 없음 및 기존 COMPANY_NOT_FOUND, 근거는 EVIDENCE_NOT_FOUND. 기업 수는 종목 수가 아닌 distinct corp_code. C의 `build_index(repository)` 기존 구현을 그대로 사용한다. `health.company_count`/`SearchResult.universe_count`는 상장 매칭 기업 수(통화 필터 전); `total`/평균은 기존 조건 통과 집합, `excluded_missing`은 결측 제외 수로 상장 미매칭을 포함하지 않는다. `dataset_hash`와 Evidence ID는 DART 원본 SHA-256 기반이며 상장 목록만 바뀌어도 같은 원본 근거 ID는 동일하다. 기존 API/JSON 모델에 KRX 필드를 추가하지 않는다. 갱신 상태와 기준일은 DB·관리 로그에서 확인한다.

## 8. 담당 파일 및 인수 기준

| 담당 | 파일 | 역할 |
|---|---|---|
| B | `backend/app/data/schema.sql`, `database.py` | DDL, 연결/검증/트랜잭션 |
| B | `backend/app/data/loader.py`, `account_map.py` | 기존 계약/정밀도 정책 유지 |
| B | `backend/app/data/etl.py`, `backend/scripts/init_db.py` | 초기 DB 구축/품질 보고서 |
| B | `backend/app/data/krx_loader.py`, `listing_sync.py`, `backend/scripts/sync_krx.py` | seed/API 수집, 검증, 갱신/CLI |
| B | `backend/app/data/repository.py` | SQLiteRepository 및 준비 함수, 필터 적용 |
| B | `backend/tests/test_etl.py`, `test_krx_loader.py`, `test_listing_sync.py`, `test_repository.py`, `test_real_data.py` | 기존 회귀 + DB/KRX 검증 |
| D | `backend/app/core/config.py`, `.env.example`, `requirements.txt`, `app/main.py` | 필수 KRX_API_KEY 설정 검증, requests 설치, B 준비 함수 호출 및 기존 초기화 |
| A/C/D | 기존 UI/계산/Agent 및 테스트 | 계약 유지, 변경 대상 수 및 오류 회귀 확인; 신규 기능 구현 불필요 |

B 제공 `prepare_repository(data_root: str | Path, krx_api_key: str) -> SQLiteRepository`. 구체 초기화 함수이며 공통 Protocol은 바꾸지 않는다. D는 미설정·공백 키를 설정 오류로 처리하고 서버 기동을 중단한다. B의 준비 함수 및 수동 갱신 CLI에서도 빈 키를 거부한다. 실제 API 실패 시 마지막 정상 목록 유지 정책을 적용하며, B는 DB/정상 목록 준비 실패에 기존 DATA_NOT_READY 도메인 경계를 적용한다. D는 `prepare_repository` 반환 후 기존 `build_index`와 서비스 조립을 수행한다. 수동 갱신은 재시작으로 반영한다. 실제 앱 변경 전 B/D가 키 전달 및 준비 실패 정책을 확인한다.

## 9. 검증 및 남은 위험

참조 DDL과 실제 CSV를 임시 DB에 적재하여 검증하는 명령(저장소 루트):

```bash
python docs/db/verify_db.py --dart data/raw/dart_financials_2025_all.csv --krx data/raw/krx_listings_20261204.csv
```

참조 시험: 실제 원본 502,819행, 2,791기업, KRX 2,772종목, 2,602 매칭 기업, 472,900 매칭 행, 170 KRX 미매칭, FK/integrity 검사 및 갱신 중 예외 rollback 재현 PASS. 참조 스크립트는 실제 앱/운영 DB를 생성하지 않으며 임시 DB를 제거한다. DART 원본 전체 값의 기존 로더 회귀, KRX API 운영 갱신·휴장일·타임아웃, Repository 실제 구현, UI/LLM E2E, 성능은 별도 검증 대상이다. 원본과 DB/키를 ZIP에 포함하지 않았다.
