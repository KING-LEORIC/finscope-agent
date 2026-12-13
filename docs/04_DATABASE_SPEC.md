# DATABASE SPEC | DB 구축 및 상장 목록 관리 명세

v8.1 · 2026-12-14 · B 책임 / D 기동 연동

## 1. DB 구성 (F18, F19)

SQLite와 Python `sqlite3`를 사용한다. 별도 DB 서버나 ORM은 사용하지 않는다. DART 원본 전체를 보존하고 KRX 코스피·코스닥 상장 목록과 매칭된 기업만 서비스에 제공한다. 데이터의 의미와 계산 기준은 [데이터 명세](03_DATA_SPEC.md)를 따른다.

| 경로 (`DATA_ROOT` 기준) | 역할 |
|---|---|
| `raw/dart_financials_2025_enriched.csv` | 읽기 전용 재무 원천 |
| `raw/krx_listings_20261204.csv` | 최초 상장 목록(seed) |
| `processed/finsight.db` | 재무 원본 및 현재 상장 목록 |
| `processed/quality_report.json` | 최초 구축 시 생성하는 품질 보고서 |

기본 `DATA_ROOT`는 저장소 루트의 `data`이다. 상대 경로 설정은 backend 기준으로 해석한다. DB에는 현재 한 개의 2025년 사업보고서 데이터셋만 적재한다. 재무 데이터의 자동 갱신은 지원하지 않는다.

## 2. DB 스키마

### 2.1 ERD

```mermaid
erDiagram
    datasets ||--o{ raw_financials : contains
    companies ||--o{ raw_financials : owns
    companies o|--o{ krx_listings : matches
    sync_history ||--o{ krx_listings : supplies
    datasets {
        INTEGER dataset_id PK
        TEXT sha256 UK
        INTEGER row_count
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
        TEXT account_id
    }
    krx_listings {
        TEXT stock_code PK
        TEXT corp_code FK
        TEXT isin UK
        TEXT market
        INTEGER sync_id FK
    }
    sync_history {
        INTEGER sync_id PK
        TEXT source
        TEXT status
        TEXT as_of_date
    }
```

대표 컬럼만 표시하였다. 전체 DDL 및 제약조건의 기준은 `backend/app/data/schema.sql`이다. 스키마 버전(`PRAGMA user_version`)은 1이다.

### 2.2 테이블 및 View

| 구성 | 컬럼 및 제약 |
|---|---|
| `datasets` | `dataset_id` INTEGER PK, `filename`, `sha256` TEXT UNIQUE(64자리 소문자 16진수), `bsns_year`, `row_count` INTEGER(양수), `imported_at` TEXT |
| `companies` | `corp_code` TEXT PK(8자리 숫자), `corp_name` TEXT, `stock_code` TEXT UNIQUE(6자리 숫자·대문자) |
| `raw_financials` | `dataset_id` FK, `source_row_id` INTEGER(양수), 복합 PK(`dataset_id`, `source_row_id`), `corp_code` FK. 데이터 명세 2.1절의 원본 21개 컬럼 모두 TEXT NOT NULL |
| `krx_listings` | 4.1절의 12개 TEXT 필드(`stock_code` PK, `isin` UNIQUE), `corp_code` nullable FK, `as_of_date` TEXT, `sync_id` INTEGER FK |
| `sync_history` | `sync_id` INTEGER PK, `source`(CSV/API), `as_of_date`, `started_at`, `finished_at`, `status`(SUCCESS/FAILED), `record_count` INTEGER, `error_message`. 성공 시 기준일·양수 건수 필요, 오류 메시지는 NULL |
| `v_listed_companies` | `companies` 중 `krx_listings`에 기업코드와 종목코드가 모두 일치하는 기업을 반환하는 일반 View. 별도 데이터 저장 없음 |

`raw_financials`는 빈 문자열과 금액 원문을 그대로 보존한다. KRX 미매칭 종목의 `corp_code`는 NULL이다. `sync_history`의 기준일·건수·오류 메시지는 실패 시 NULL일 수 있으며, 시각은 KST ISO8601로 기록한다.

### 2.3 인덱스 및 연결

| 인덱스 | 컬럼 |
|---|---|
| `idx_raw_corp` | `raw_financials(corp_code, dataset_id)` |
| `idx_krx_corp` | `krx_listings(corp_code)` |
| `idx_sync_success` | `sync_history(source, status, finished_at)` |

PK·UNIQUE 자동 인덱스도 사용한다. 작업별 독립 연결을 열고 종료하며 `foreign_keys=ON`, `busy_timeout=5000`(ms)를 적용한다. 쓰기는 `BEGIN IMMEDIATE`로 시작하고 성공 시 commit, 예외 시 rollback한다. SQL 값은 매개변수로 전달한다. 사용자 자유 SQL 실행은 허용하지 않는다.

## 3. DB 구축 및 검증 (F18)

### 3.1 최초 구축

backend에서 `python -m scripts.init_db`를 실행한다. 최초 CSV 구축에는 KRX API 키가 필요하지 않다.

1. DART 원본 해시와 파일 상태를 검증한다.
2. DART·KRX CSV를 읽고 금액 단위 표본을 검증한다.
3. 임시 DB에 스키마를 생성하고 데이터셋·기업·재무 원본·KRX seed 및 CSV 성공 이력을 단일 적재 트랜잭션으로 저장한다.
4. DB 무결성 및 품질 보고서와의 일치 여부를 검증한다.
5. DART 원본 해시를 다시 확인하고 임시 DB와 품질 보고서를 최종 경로로 교체한다.

두 파일의 교체는 하나의 원자 연산이 아니다. 한쪽만 존재하거나 불일치하면 준비 실패로 처리한다.

### 3.2 검증 기준

| 대상 | 기준 |
|---|---|
| DART 원본 | SHA-256 `807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210` (기존 운영 입력 기준) |
| CSV 구조 | UTF-8-sig, 정확한 21개 컬럼과 순서, 비어 있지 않은 정상 행 구조. `dtype=str`, `keep_default_na=False` |
| 보고서 | `bsns_year=2025`, `reprt_code=11011`, 기업별 공시번호·FS·통화 단일값 및 필수 정보 누락 방지. 통화 KRW/USD/CNY/JPY만 허용 |
| 기업 | 기업코드별 기업명·종목코드 일관성, DB 식별자 제약 충족 |
| 원본 행 ID | 헤더 제외 데이터 레코드 순서에 따라 1부터 `source_row_id` 부여 |
| 금액 | 원문 보존. 결측·비정상 금액은 통계로 기록하며 일괄 삭제하지 않음 |
| 단위 표본 | 표본의 원본 행·기업·통화·매출 계정 일치, 공시 금액 × 양의 정수 배율 = 원본 금액(Decimal) |
| 구축 DB | 단일 데이터셋, 해시·사업연도·실제 행 수·보고서 행/기업 수·컬럼 목록 일치, `integrity_check`, `foreign_key_check` |
| KRX seed | 4절 검증 및 목록 수·매칭 기업 수·매칭 행 수·미매칭 종목 수와 품질 보고서 일치 |

기존 운영 원천은 503,190행, 2,791기업이며 seed는 2,772종목, 초기 매칭은 2,602기업이다. 이는 기존 입력에 대한 관측값으로, 운영 중 현재 상장 기업 수를 고정하는 기준이 아니다.

단위 표본은 하나 이상 필요하다. 표본 일치는 전수 단위 검증을 의미하지 않는다. 금액 단위 가정과 계정 처리 기준은 03을 따른다.

### 3.3 품질 보고서

`etl.py`에서 자동 생성하는 내부 JSON 파일이며 HTTP 응답 계약이 아니다.

| 키 | 내용 |
|---|---|
| `filename`, `sha256`, `row_count`, `company_count`, `columns` | 원천 파일과 데이터 규모·컬럼 |
| `storage` | `sqlite_text` |
| `currency_distribution`, `currency_company_distribution`, `fs_distribution` | 통화별 행·기업 수, FS별 행 수 |
| `amount_statistics` | 금액 4개 컬럼별 `missing`, `invalid` |
| `account_coverage` | 계정별 `covered_companies`, `missing_companies`, `duplicate_candidate_groups`, `conflicting_amount_groups`(3기간) |
| `unit_policy` | `policy=base_currency_assumed`, `multiplier=1`, `all_accounts_verified=false`, `verified_samples`, `warning=UNIT_SCALE_UNVERIFIED` |
| `krx_seed` | `as_of_date`, `record_count`, `matched_companies`, `matched_rows`, `unmatched_companies`, `unmatched_listings`, `market_distribution` |
| `created_at` | 생성 시각(KST ISO8601) |

`verified_samples`에는 입력 표본 정보와 `raw_amount`, `verified=true`를 기록한다. 계정 커버리지는 원본 전체 기업의 표준 계정 후보 존재 여부이며 유효값 비율이나 지표 산출률이 아니다. 초기 `krx_seed` 통계는 이후 갱신으로 수정하지 않는다. 최신 목록과 이력은 DB에서 확인한다. 보고서는 직접 편집하지 않는다.

## 4. KRX 상장 목록 관리 (F19)

### 4.1 필드 매핑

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

API seed는 UTF-8-sig, 홈페이지 CSV는 CP949(`website=True`)로 읽는다. 정확한 컬럼과 순서를 검증하며 홈페이지 CSV의 KONEX는 제외한다. KOSDAQ GLOBAL은 KOSDAQ으로 정규화한다. 상장일은 YYYY-MM-DD로 저장하고 액면가·상장주식수는 문자열로 보존하며 재무 계산에는 사용하지 않는다.

### 4.2 기업 매칭 및 정상 목록 검증

- DART `stock_code`와 KRX `stock_code`의 정확 일치로만 기업을 연결한다. 기업명으로 강제 매칭하지 않으며 원본 DART 기업명을 유지한다.
- 우선주·스팩의 별도 제외 또는 동일 법인 매핑은 없다. 미매칭 기업의 재무 원본은 삭제하지 않는다. 미매칭을 상장폐지로 단정하지 않는다.
- 양 시장 모두 비어 있지 않아야 하며 기준일·성공 `sync_id`가 하나로 일치하고 마지막 성공 이력의 `record_count`와 실제 목록 수가 일치해야 한다.
- 수집 데이터의 필수 12개 필드는 문자열이어야 한다. 종목코드 6자리 및 ISIN 12자리 숫자·대문자, 중복 없음, 비공란 종목명, 유효 상장일(기준일 이하), 대상 시장을 검증한다.
- DB 검증 시 기업 매칭 및 View 건수 일치를 확인한다. 미래 기준일은 서버 준비 및 갱신 시 거부한다.

### 4.3 API 요청

| 시장 | GET endpoint |
|---|---|
| KOSPI | `https://data-dbg.krx.co.kr/svc/apis/sto/stk_isu_base_info` |
| KOSDAQ | `https://data-dbg.krx.co.kr/svc/apis/sto/ksq_isu_base_info` |

헤더 `AUTH_KEY`, query `basDd=YYYYMMDD`, 응답 JSON의 `OutBlock_1` 배열을 사용한다. 리다이렉트는 허용하지 않는다. 두 시장의 서비스 이용 승인이 필요하며 키는 서버에서만 관리한다.

### 4.4 갱신 조건

| 항목 | 정책 |
|---|---|
| 자동 실행 | 서버 기동 시 KST 당일 API 성공 이력이 없을 때 시도 |
| 성공 이력 | `source=API`, `status=SUCCESS`, `finished_at` 기준. CSV 성공은 제외 |
| 기준일 탐색 | 오늘부터 14일 이전까지 포함. 기존 정상 기준일보다 과거로 진행하지 않음 |
| 이전 날짜 탐색 조건 | 양 시장 모두 HTTP 200 및 정상 JSON의 빈 배열인 경우에만 |
| 실패 조건 | 일부 시장만 빈 목록, HTTP·통신·JSON 오류, 필드·시장·날짜 검증 실패 등은 즉시 중단 |
| 정상 후보 | 동일 기준일 양 시장 데이터가 모두 존재하고 검증 성공 |
| 요청 시간 | 요청당 최대 10초, 동일 요청 재시도 없음 |
| 수집 예산 | `monotonic()` 기준 30초, 요청 timeout은 10초와 잔여 시간 중 작은 값. 예산 소진 후 신규 요청·목록 교체 시작 금지 |
| 기준일 | 기존과 같은 날짜 재수집 허용. 과거·미래 기준일 반영 금지 |

10초·30초·14일은 프로젝트 정책이다. requests timeout은 엄격한 전체 실행 시간 상한이 아니며 DB 검증·커밋 시간은 별도이다. `as_of_date`는 데이터 기준일, `finished_at`은 갱신 완료 시각이다. 별도 스케줄러나 일반 요청 중 갱신은 없다.

**급변 방지:** 시장별 기존 종목코드 집합과 새 집합을 비교하여 `100 × (추가 수 + 삭제 수) >= 5 × 기존 종목 수`이면 반영하지 않는다. 시장 이동은 각 시장의 추가·삭제로 집계한다. 공통 종목의 12개 정규화 필드 차이는 정보 변경 수로만 집계한다. 5%는 프로젝트 방어 기준이며 KRX 공식 기준이 아니다.

### 4.5 갱신 및 실패 처리

1. 양 시장 데이터를 메모리에서 수집·정규화·검증하고 변경 건수를 계산한다.
2. 단일 쓰기 트랜잭션에서 API 성공 이력 생성, 기존 목록 전체 삭제 및 신규 목록 적재, 목록·View·DB 무결성 검증을 수행한다.
3. 성공 이력의 완료 시각을 갱신하고 commit한다. 동일 목록이어도 기준일·이력은 새 성공 기록으로 교체한다.
4. 수집 또는 저장 실패 시 기존 정상 목록을 유지한다. 쓰기 실패는 rollback하고 실패 이력을 별도 트랜잭션에 기록한다. 실패 이력 기록 자체가 불가능하면 서버 로그에 남긴다.

실패 메시지는 API 키를 제거하고 최대 500자로 제한한다. 실패는 당일 성공으로 간주하지 않는다. 정상 목록이 없는 경우 필터를 우회하지 않고 `DATA_NOT_READY`로 처리한다. `krx_listings`는 마지막 정상 목록만 보관하며 `sync_history`는 실행 이력이지 과거 목록 전체가 아니다.

## 5. 데이터 조회 및 근거 관리 (F12, F18)

### 5.1 Repository

`SQLiteRepository`는 기동 시 View의 상장 매칭 기업을 `corp_code` 오름차순으로 조회한다. 해당 데이터셋·기업의 원본 행을 `source_row_id` 순으로 읽고 기업 메타데이터를 검증한다. 보고서 코드, FS(CFS/OFS), 통화, 14자리 공시번호 및 원본 기업 정보가 유효해야 한다.

기업별 9계정 × 3기간 슬롯의 `AccountBundle`과 모든 관련 근거를 생성하여 기업·계정·근거 인덱스에 보관한다. 계정 선택 및 상태 판정은 03을 따른다. 일반 요청에서는 DB를 다시 조회하지 않는다. 근거 인덱스는 기동 시 완성하므로 계정 선조회가 필요하지 않다.

공개 Repository 함수와 모델은 [내부 인터페이스 명세](05_INTERNAL_INTERFACE_SPEC.md)를 따른다. 조회 범위 밖 기업과 근거는 각각 `COMPANY_NOT_FOUND`, `EVIDENCE_NOT_FOUND`로 처리한다. 기업 수는 통화 필터 전 상장 매칭 기업 수이며 KRX 미매칭을 검색 결측 제외 건수에 포함하지 않는다.

### 5.2 근거 ID

같은 기업·기간의 후보 중 `sj_div`, `account_id`, `account_nm`, `account_detail`, 원본 기수명, 원본 금액 문자열이 모두 같은 행만 하나의 Evidence로 묶는다. IS/CIS 및 원문이 다른 금액은 별도 근거로 보존한다.

```python
payload = json.dumps(
    [dataset_hash, sj_div, period, sorted(set(row_ids))],
    ensure_ascii=False,
    separators=(",", ":"),
).encode("utf-8")
evidence_id = hashlib.sha256(payload).hexdigest()
```

`dataset_hash`는 DART CSV SHA-256이며 `row_ids`는 원본 행 ID이다. 근거 ID는 별도 DB 테이블에 저장하지 않는다. KRX 목록만 변경되면 동일 원본의 ID는 유지되지만 제외 기업의 근거는 조회할 수 없다. 원천 파일이 바뀌면 해시와 근거 ID도 바뀐다. 근거의 원문은 최종 입력 CSV 기준이며 최초 공시 원문과 동일하다고 단정하지 않는다.

## 6. 운영 및 복구

### 6.1 서버 기동

`prepare_repository`는 다음 순서로 실행한다. 전체 기동 흐름은 [SDS](02_SDS.md) 3절을 따른다.

1. `KRX_API_KEY`의 미설정·빈값·공백 여부 검증(설정 오류 시 기동 중단).
2. DB 및 품질 보고서 읽기, 무결성 확인, 단일 데이터셋·사업연도·해시·실제 행 수 대조.
3. 현재 정상 목록 검증 후 필요한 KRX 갱신 수행.
4. 갱신 후 목록 재검증 및 Repository 생성.

갱신에 실패해도 기존 목록이 정상이라면 기동을 계속한다. DB·보고서·정상 목록 준비 실패는 `DATA_NOT_READY`(503)로 처리한다. 기동 중 원천 CSV 재해시 또는 재적재는 하지 않는다. 이후 FinanceService가 사용할 검색 인덱스는 기동 과정에서 구축한다.

### 6.2 수동 갱신 및 재구축

| 작업 | 절차 |
|---|---|
| 수동 갱신 | 서버 종료 후 backend에서 `python -m scripts.sync_krx` |
| 당일 성공 제한 우회 | `python -m scripts.sync_krx --force` |
| 급변 제한 추가 우회 | 실제 변동을 확인한 관리자가 `python -m scripts.sync_krx --force --allow-large-change` 실행 |
| 동일 원본으로 초기 구축 재실행 | 원본 해시와 기존 DB·보고서 검증 후 종료. 기존 KRX 목록 유지 |
| 다른 원본 또는 DB·보고서 불일치 | 서버 종료, 두 파일 함께 백업, 관리자 확인 후 초기 구축 재실행 |

`--allow-large-change` 단독 사용은 허용하지 않는다. 수동 갱신에도 키·기준일·필드·양 시장·무결성 검증을 적용한다. 갱신 성공 여부를 확인한 뒤 서버를 재시작한다. 현재 목록 자체에 대한 검증은 서버 기동 및 갱신에서 별도로 수행한다.

단일 worker 운영을 전제로 하며 동시에 여러 구축·갱신 작업을 실행하지 않는다. 서버 실행 중 외부 DB 갱신이나 재구축은 금지한다(메모리 인덱스와 DB 불일치 방지). 원천 CSV, DB 및 관련 임시 파일, 인증키는 Git에 포함하지 않는다.

---

구현 기준: `app/data/schema.sql`, `database.py`, `loader.py`, `etl.py`, `krx_loader.py`, `listing_sync.py`, `repository.py`, `app/core/config.py`. CLI 절차는 기존 DB 명세에서 유지하였다. 시험 절차는 [시험 계획](09_TEST_PLAN.md)을 따른다.
