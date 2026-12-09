# DATA SPEC | 데이터·재무 계산 명세

v7.5 · 2026-12-09 · B 데이터 / C 계산

**운영 데이터셋:** `data/raw/dart_financials_2025_enriched.csv` (읽기 전용). 기존 v7.4 계정 매핑·계산·상태·저장 정책 유지. 기존 4개 통화·5개 매출 표본에 따른 기본 통화 단위(×1) 및 `UNIT_SCALE_UNVERIFIED`를 유지한다.

## 1. 데이터셋 정의 및 범위
2026-12-09 고정 보강 CSV를 단일 운영 입력으로 사용한다. 최초 원본은 별도 읽기 전용 백업으로 보존한다. 추가 보강 및 KRX 재조사는 하지 않는다. 조사 과정·공시 출처·보강 이력은 담당자별 `reports/`에서 별도 관리한다. 개발 시 보고서는 필수 입력이 아니다.

| 항목 | 관측 결과 |
|---|---:|
| 파일 크기 | 127,345,761 bytes |
| 인코딩 | UTF-8-sig로 읽기 성공 |
| 행 | 503,190 |
| 컬럼 | 21 |
| 고유 기업코드 / 기업명 / 종목코드 | 각각 2,791 |
| 고유 공시번호 | 2,791 |
| 완전히 동일한 행 | 0 |
| 사업연도 (`bsns_year`) | 2025만 존재 |
| 보고서 코드 (`reprt_code`) | 11011만 존재 |
| 공시번호 앞 8자리 최소~최대 | 20250529~20261201 |
| 기업별 고유 공시번호/FS 구분/통화 | 각각 1개 |

SHA-256: `807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210`

재현용 예시:
```python
import pandas as pd
from pathlib import Path
import hashlib
p = Path('data/raw/dart_financials_2025_enriched.csv')
df = pd.read_csv(p, encoding='utf-8-sig', dtype=str, keep_default_na=False)
print(df.shape, df.corp_code.nunique(), df.duplicated().sum())
print(df.groupby('used_fs_div').size())
print(df[['corp_code', 'currency']].drop_duplicates().currency.value_counts())
print(df[['thstrm_amount','frmtrm_amount','bfefrmtrm_amount']].eq('').sum())
with p.open('rb') as f:
    print(hashlib.file_digest(f, 'sha256').hexdigest())
```

## 2. 데이터 사전 (원본 21개 컬럼)
원본 CSV 로딩 및 SQLite 저장 시 모든 원본 컬럼은
문자열로 유지한다. 아래 자료형은 정규화 및 계산
단계에서 적용하는 논리적 자료형이다.

| 컬럼 | 의미 | 구현 규칙 |
|---|---|---|
| rcept_no | 공시 접수번호 | 문자열, 근거 키 |
| reprt_code | 보고서 코드 | 문자열, 11011 |
| bsns_year | 보고서 사업연도 | 정수, 2025 |
| corp_code | 기업 고유코드 | 8자리 문자열 |
| sj_div | 재무제표 코드 | BS, IS, CIS, CF, SCE |
| sj_nm | 재무제표명 | 원문 |
| account_id | 계정 ID | 표준 ID 우선 |
| account_nm | 계정명 | 원문, 검증된 경우만 이름 매핑 |
| account_detail | 계정 상세 | MVP는 '-'만 조회 |
| thstrm_nm | 당기 명칭 | 실제 기수명 표시 |
| thstrm_amount | 당기 금액 | Decimal / None |
| frmtrm_nm | 전기 명칭 | 원문 / None |
| frmtrm_amount | 전기 금액 | Decimal / None |
| bfefrmtrm_nm | 전전기 명칭 | 원문 / None |
| bfefrmtrm_amount | 전전기 금액 | Decimal / None |
| ord | 계정 순서 | 원본 정수값, 중복 판정 근거로 단독 사용 금지 |
| currency | 통화 | KRW/USD/CNY/JPY |
| corp_name | 기업명 | 문자열 |
| stock_code | 종목코드 | 6자리 문자열, 일부 영문 포함 |
| used_fs_div | 실제 사용 재무제표 구분 | CFS/OFS |
| thstrm_add_amount | 당기 추가 금액 | 전체 결측, 사용하지 않음 |

## 3. 실제 분포와 설계 영향
| 재무제표 구분 | 행 수 |
|---|---:|
| BS 재무상태표 | 119,800 |
| IS 손익계산서 | 3,657 |
| CIS 포괄손익계산서 | 68,882 |
| CF 현금흐름표 | 127,872 |
| SCE 자본변동표 | 182,979 |

IS와 CIS를 함께 고려해야 하며, SCE는 전체 원본의 약 36%이지만 MVP 분석에서 제외한다. `account_detail='-'`는 320,211행으로, 위 4개 표(BS/IS/CIS/CF) 행 수 합계와 같다.

| 구분 | 기업 수 | 행 수 |
|---|---:|---:|
| CFS 연결 | 2,219 | 431,058 |
| OFS 별도 | 572 | 72,132 |
| KRW | 2,768 | 499,550 |
| USD | 12 | 1,885 |
| CNY | 9 | 1,395 |
| JPY | 2 | 360 |

| 결측 컬럼 | 빈값 수 |
|---|---:|
| thstrm_amount | 27,738 |
| frmtrm_amount | 30,539 |
| bfefrmtrm_amount | 34,354 |
| frmtrm_nm | 1,790 |
| bfefrmtrm_nm | 4,701 |
| thstrm_add_amount | 503,190 |

계정 ID 미사용 표시(`-표준계정코드 미사용-`)는 41,899행이다. 완전 동일행은 없지만 `account_detail='-'`에서 `(corp_code,rcept_no,used_fs_div,sj_div,account_id,account_nm,account_detail,currency)` 조합이 반복되는 후보 행은 836행(중복 그룹의 모든 행을 센 값)이다. 이는 836건의 오류를 의미하지 않으며 계정값 충돌 여부를 별도 검사해야 한다. 또한 IS/CIS 사이에 동일 계정이 존재할 수 있다.

당기 금액 중 빈값·정수 형식이 아닌 행은 144개(예: 기본주당이익 2.58)이며 전기 140개, 전전기 124개다. 따라서 모든 금액을 int로 강제 변환하거나 float로 처리하지 않는다. 종목코드 예: `005930`, `0068Y0`, 기업코드 예: `00126380`. 앞자리 0과 영문 모두 보존한다.

## 4. 핵심 표준 계정의 기업별 커버리지
필터: `account_detail='-'`, 7절의 재무제표 및 정확한 account_id. 기업별 9계정×3기간의 비공란 금액 존재를 슬롯당 한 번 집계한다. 실제 0은 결측이 아니다. 지표 계산 성공률 또는 공시 정확도와 구분한다.

| 계정 | 표준 ID 존재 기업 | 당기 결측 | 전기 결측 | 전전기 결측 |
|---|---:|---:|---:|---:|
| 자산총계 | 2,791 | 1 | 24 | 57 |
| 부채총계 | 2,791 | 1 | 24 | 57 |
| 자본총계 | 2,791 | 1 | 24 | 57 |
| 유동자산 | 2,714 | 78 | 101 | 134 |
| 유동부채 | 2,714 | 78 | 104 | 138 |
| 매출액 | 2,789 | 4 | 53 | 91 |
| 영업이익 | 2,791 | 1 | 24 | 62 |
| 당기순이익 | 2,791 | 1 | 24 | 62 |
| 영업활동현금흐름 | 2,791 | 1 | 24 | 64 |
| 합계 | — | 166 | 402 | 722 |

| 범위 | 기업 | 전체 슬롯 | 금액 확보 | 결측 | 27개 모두 확보 |
|---|---:|---:|---:|---:|---:|
| 원천 전체 | 2,791 | 75,357 | 74,067 | 1,290 | 2,638 |
| 초기 KRX exact match | 2,602 | 70,254 | 69,202 | 1,052 | 2,488 |
| 초기 KRX 미매칭 | 189 | 5,103 | 4,865 | 238 | 150 |

별도 조사 집합(473000 제외, 2,601기업)의 결측 1,050개는 금융업 표시 구조(55기업), 전기·전전기 기수명 미제공(24기업), 전전기 기수명 미제공(30기업), 기타 예외(4기업)로 분류된다. 초기 seed에 남은 473000의 전전기 유동부채·매출 결측 2개를 포함하면 운영 기준 결측은 1,052개이다. 분류는 관측 현황이며 신규 상태 또는 기업별 구현 예외가 아니다. 기존 7~11절 정책을 적용하고 공란의 0 대체, 임의 합산 및 기업별 하드코딩은 금지한다.

## 5. 실제 데이터 회귀 기준: 삼성전자
기업코드 `00126380`, 종목코드 `005930`, 공시번호 `20260310002820`, 사업연도 2025, 연결 CFS, KRW. 당기 제57기 / 전기 제56기 / 전전기 제55기. 금액은 CSV 원문 숫자이다. 매출은 11절의 공시 표본 대조에서 KRW 기본 단위와 일치했으며 나머지 계정 전체의 단위는 검증하지 않았다.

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

## 6. 관측 사실과 설계 가정의 구분
- 관측: CSV에 단일 사업연도와 보고서 코드, 3개 기간 금액 및 기수명이 존재한다. 설계: 이를 한 사업연도 보고서의 비교수치로 취급하고 달력연도는 단정하지 않는다.
- 관측: 업종, 주가, 결산일, 금액 단위 스케일, 외부 뉴스 컬럼이 없다. 설계: 주가/업종 비교/환율 변환/이익 변화 원인 추정을 제외한다.
- 관측: 기업별 하나의 재무제표 유형·통화가 있다. 설계: 제공된 구분을 그대로 유지한다. 연결과 별도 간 데이터 보충을 금지한다.
- 관측: 핵심 계정 일부가 누락된다. 설계: 표준 ID 우선, 엄격한 이름 매핑, N/A 정책. 전 기업에서 모든 지표를 산출할 수 있다고 보장하지 않는다.
- 미검증: 전체 DART 공시 원문·정정 이력·전 계정 의미와 단위·회계기간 길이 및 실제 LLM 품질. 프로젝트 Day 1~5의 시험 범위에서 필요한 항목을 검증한다.

## 7. ETL·계정 매핑·근거 생성 (B)
원본은 저장소 루트 `data/raw/dart_financials_2025_enriched.csv`이며 읽기 전용이다. 경로는 `config.py`의 `resolved_data_root` 기준으로 해석한다(기본 저장소 루트 data). ETL은 기존 `ACCOUNT_MAP`의 `(statements, account_id)` 순서 및 exact 매핑을 재사용한다. UTF-8-sig, `dtype=str, keep_default_na=False`로 로드하고 2절의 21개 컬럼, 2025/11011, 기업당 단일 공시·FS·통화 및 정확한 통화 코드 KRW/USD/CNY/JPY를 검증한다. 누락·공백·소문자·지원 외 코드 및 공백을 붙인 코드는 보정하지 않고 거부한다. 불일치 시 ETL을 실패 처리한다. 1부터 시작하는 CSV 데이터 레코드 순번(헤더 제외)을 `source_row_id`로 부여한다. 원본 문자열을 보존하고 금액은 정규화 시 Decimal로 파싱한다. 빈값과 잘못된 숫자를 구분하며 float 변환을 금지한다. `etl.py`는 SQLite 초기 구축 및 `quality_report.json` 생성을 담당한다. 원본 21개 TEXT 컬럼 + dataset_id/source_row_id를 보존한다. 임시 DB를 검증 후 교체하고 보고서 불일치 시 준비 실패 처리한다. 품질 보고서에는 원본 SHA-256, 행/기업 수, 컬럼 목록, 통화/FS 분포, 누락·비정상 금액 수, 중복/충돌 및 계정 커버리지를 기록한다. DB datasets 메타데이터/실제 행 수와 품질 보고서 해시·행 수가 일치해야 준비 완료로 처리한다. 재무 데이터 갱신·다년도 분석은 이번 범위 밖이다. KRX 상장 목록만 독립 갱신한다. 상세는 [09_DATABASE_SPEC.md](09_DATABASE_SPEC.md).

| 내부 키 | 재무제표 | 정확한 account_id |
|---|---|---|
| assets | BS | ifrs-full_Assets |
| liabilities | BS | ifrs-full_Liabilities |
| equity | BS | ifrs-full_Equity |
| current_assets | BS | ifrs-full_CurrentAssets |
| current_liabilities | BS | ifrs-full_CurrentLiabilities |
| revenue | IS/CIS | ifrs-full_Revenue |
| operating_income | IS/CIS | dart_OperatingIncomeLoss |
| net_income | IS/CIS | ifrs-full_ProfitLoss |
| operating_cash_flow | CF | ifrs-full_CashFlowsFromUsedInOperatingActivities |

기업·보고서·FS·통화가 같은 그룹에서 `account_detail='-'` 및 표준 ID를 사용한다. IS/CIS 모두 검사하고 CF/SCE의 동명 계정을 혼용하지 않는다. 승인된 별도 매핑 없이는 계정명 fallback을 사용하지 않는다. 기간 슬롯 `current/previous/two_back`은 원본 `thstrm/frmtrm/bfefrmtrm`에 대응하며 `thstrm_add_amount`는 제외한다. 원본 기수명을 보존하고 실제 날짜로 추정하지 않는다. 기간명 비교는 공백 제거 및 명확한 기수 정규화만 허용한다. 명시적 기수 불일치는 PERIOD_MISMATCH, 비교 불가능한 라벨은 경고와 함께 파생 계산을 제한한다. 동일 계정 후보 판단 순서: 후보 없음 MISSING_ACCOUNT → 잘못된 비어 있지 않은 금액 INVALID_AMOUNT → 유효 후보의 금액 충돌 AMBIGUOUS_ACCOUNT → 명시적인 기수 충돌 PERIOD_MISMATCH → 전부 빈값 MISSING_AMOUNT → 일치 값 OK. 유효값과 빈값이 함께 있으면 유효값 사용 및 경고. 근거는 모든 관련 후보를 보존한다. 동일 재무제표·account_id·account_nm·account_detail·금액·라벨·원문 값인 후보만 하나의 Evidence로 묶는다. IS/CIS는 별개 Evidence로 관리한다. 근거 ID는 데이터셋 SHA-256 및 재무제표/슬롯/정렬한 행 ID로 만든 SHA-256 문자열이며 동일 스냅샷에서 안정적이다.

Evidence의 원문은 최종 입력 CSV 문자열이며 최초 공시 원문과 동일하다고 단정하지 않는다. 보강·수정 출처는 담당자 보고서에 보존한다. 기존 공시번호·근거 ID 공식·스키마는 유지한다.

## 8. 재무 지표 정의 및 비교 정책
| 지표 | 계산 방식 | 조건 |
|---|---|---|
| operating_margin | 영업이익/매출×100 | 매출 양수 |
| net_margin | 전체 순이익/매출×100 | 매출 양수 |
| debt_ratio | 부채/자본×100 | 자본 양수 |
| current_ratio | 유동자산/유동부채×100 | 유동부채 양수 |
| revenue_growth | (당해 매출−직전 매출)/직전 매출×100 | 직전 매출 양수, 전전기 N/A |
| roe | 전체 순이익/((당해 자본+직전 자본)/2)×100 | 양쪽 자본 양수, 전전기 N/A |

ROE는 전체 순이익/평균 전체 자본 기준의 프로젝트 정의이며 지배주주 기준 ROE와 다를 수 있다. 이익 음수는 유효, 분모 비정상/누락은 N/A. 비율 변화는 %p, 금액 증감률은 기준값 양수일 때만 사용하고 적자 전환/흑자 전환은 별도 문구. 기간 추세는 오래된→최근 순서에서 세 유효값이 모두 엄격 부등식으로 증가/감소해야 한다(동일값 제외). 두 번의 전년 대비 변화, 3개 관측점으로 표시.

비교는 동일 통화/FS/사업연도/보고서 유형의 동일 기간 슬롯을 전제로 한다. 실제 결산기간은 확인 불가하므로 정확한 회계기간·업종 비교로 단정 금지. 통화 혼합 금액 정렬/필터는 통화 선택 필요. KRW 기본, 외화 선택 가능. 환율 환산 없음. 금액은 기본 통화 단위 ×1이라는 표본 기반 가정을 적용한다. 동일 통화 내 원문 수치 계산·비교 및 표시 변환은 가능하지만 전수 검증되지 않았으므로 `UNIT_SCALE_UNVERIFIED` 경고를 유지한다. 실제 결산기간과 경제적 규모의 확정적 비교는 제한한다.

## 9. 계산 및 검색 구현 규칙 (C)
8절의 6개 산식을 사용한다. 내부 Decimal 문맥 정밀도는 50자리, ROUND_HALF_UP, 비율·비율 평균·비율 차이의 wire 표현은 소수 2자리로 반올림한다. 금액은 원문 수치 정밀도를 유지한다. 필터·정렬·평균·차이는 표시 반올림 전 내부 값으로 계산한다. 분모 0/음수는 INVALID_DENOMINATOR, 전전기 성장률/ROE는 UNAVAILABLE_PERIOD. 누락·충돌한 입력은 해당 상태를 전파한다(복수 실패 시 7절 판정 순서, 전전기 미지원 우선). 파생 지표에 사용한 모든 원본 Evidence ID를 중복 없이 포함한다. 기업별 9계정×3슬롯, 6지표×3슬롯, 15 시리즈를 생성하고 누락도 배열에서 제외하지 않는다.

검색은 query/currency/FS를 먼저 적용하고 수치·추세 조건 AND를 적용한다. 수치 조건의 명시적 실패가 하나라도 있으면 제외; 실패 없이 하나 이상 계산 불가이면 excluded_missing에 포함한다. 추세는 선택 기간과 관계없이 기수 정합성이 확인된 세 유효값을 오래된→최신 순서로 엄격 비교한다. 정렬에서 null은 방향과 무관하게 마지막, 동일값은 corp_code 오름차순. 이름 정렬은 원문 문자열 순서, 검색은 양 끝 공백 제거 및 casefold 부분 일치, 코드 형태는 정확 일치. 페이지 초과는 빈 배열과 전체 건수를 반환한다. 평균은 페이지 이전 전체 통과 집합의 비율별 유효 표본만 사용한다. 비교는 동일 통화·FS·보고연도·보고서 코드가 필요하며, 첫 번째 기업을 기준으로 나머지 기업의 각 15개 지표 차이(대상−기준)를 서버에서 계산한다. 비율은 %p, 금액은 동일 통화 기본 단위(원본 ×1 가정); 누락 시 차이 null. 결산기간과 금액 스케일 미검증 경고를 유지하며 종합 순위는 산출하지 않는다.

## 10. 인수 기준
B는 해시, 품질 보고서 및 계정/근거 검증(T01/T04)을 기록한다. C는 수식, 정밀도, 필터·정렬·비교(T03/T05)를 검증한다. 전전기 ROE·성장률 N/A. [07_TEST_PLAN.md](07_TEST_PLAN.md) 참조.

## 11. 경계 사례 및 저장 정책 (B/C)
| 상황 | 처리 |
|---|---|
| 단일 계정의 금액 유효, 기수명 공란 | 계정 OK, period_label=null 및 경고; 해당 값이 필요한 파생 지표는 PERIOD_MISMATCH, 추세는 N/A |
| 동일 슬롯의 여러 입력 기수명 | 공백 제거 후 동일 또는 `제57기`처럼 명확한 기수 정규화 결과 동일해야 함. 비교 불가/누락이 섞이면 계정 원문은 보존하고 파생 계산 제한. 명백한 서로 다른 기수는 PERIOD_MISMATCH |
| IS/CIS 동일 금액, 계정명 상이 | 정확한 표준 ID가 같고 기수 일치면 금액 사용, 각 Evidence 분리 및 경고. 기수 불일치는 충돌 정책 적용 |
| 전기/전전기 기수 | 같은 보고서의 슬롯이며 실제 달력연도 단정 금지. 명확한 연속 기수 검증이 안 되면 성장률/ROE/추세 계산 제한 |
| 복수 실패 | UNAVAILABLE_PERIOD(전전기 성장/ROE) → MISSING_ACCOUNT → INVALID_AMOUNT → AMBIGUOUS_ACCOUNT → PERIOD_MISMATCH → MISSING_AMOUNT → INVALID_DENOMINATOR. 원인 모두 warnings에 남김. 계정 자체 판정은 7절 순서 |
| 유효 숫자 | `Decimal` 파싱 전 원문 보존. 부호·소수점이 있는 고정소수 표기만 허용, 빈값은 결측. NaN/Infinity/지수/쉼표는 INVALID_AMOUNT. 내부 연산 localcontext(prec=50); 원본 숫자는 반올림하지 않는다. 최대 128자 wire 표현 불가 값은 품질 경고 및 INVALID_AMOUNT 처리 |
| SQLite | 원본 21컬럼 TEXT 및 dataset_id/source_row_id INTEGER 저장, 금액 원문 유지 후 repository에서 Decimal 파싱. REAL/float 변환 금지. 품질 보고서에 저장 방식과 원본 해시 기록 |
| 금액 단위 | CSV에 스케일 컬럼 없음. v7.2 기본 통화 단위 ×1 가정 적용(아래 표본 근거). B는 원문 문자열/Decimal 유지, C는 같은 통화·단위 가정 내에서 계산, D는 원본 정밀도 및 통화 전달, A는 표시/입력 변환만 수행. `UNIT_SCALE_UNVERIFIED`를 유지한다. 단위 불일치가 확인되면 ETL을 실패 처리하고 기준 재합의; 추측 배율이나 환율을 적용하지 않는다. |

Evidence ID 재현: `json.dumps([dataset_sha256, sj_div, period, sorted(source_row_ids)], ensure_ascii=False, separators=(',', ':')).encode('utf-8')`의 SHA-256 소문자 64자리 hex. 행 ID는 양의 정수, 중복 제거 후 오름차순. 동일 snapshot의 동일 원본 후보 묶음은 동일 ID. mock의 기존 합성 ID는 이 규칙의 실제 해시라고 주장하지 않는다. `finsight.db`와 `quality_report.json` 로드시 datasets 해시·행 수와 실제 행 수를 대조하여 부분 교체를 감지한다. KRX 갱신은 DART 원본 해시·원본 행 ID 및 동일 근거 ID를 바꾸지 않는다. 데이터셋 해시 변경으로 기존 Evidence ID를 재사용하지 않는다.
Evidence 생성 및 SQLite 저장 정책은 구현 후 테스트한다.

### 금액·통화 정책 (v7.2, 기준 원본 SHA-256 고정)

| 코드 | 기본 단위 | B 저장/반환 배율 | 기업 수 | 행 수 |
|---|---|---:|---:|---:|
| KRW | 원 | ×1 | 2,768 | 499,550 |
| USD | 미국 달러 | ×1 | 12 | 1,885 |
| CNY | 중국 위안 | ×1 | 9 | 1,395 |
| JPY | 일본 엔 | ×1 | 2 | 360 |

2026-12-09 보강 CSV 503,190행에서 누락·미지원 통화·기업별 혼재가 없음을 재확인했다. 9개 표준 금액 계정에 기본 단위 ×1 정책을 적용한다. 원본 전체 컬럼과 근거 원문은 그대로 보존한다. 아래 표는 단위 가정에 대한 표본 검증이며 전체 계정의 단위 및 공시 수치 정확성의 검증이 아니다.

| 기업 (기업코드) | CSV 원본 행 ID | 통화 | 당기 매출 CSV | 공시 수치 × 공시 배율 | 대조 자료 |
|---|---:|---|---:|---|---|
| 삼성전자 (00126380) | 340866 | KRW | 333605938000000 | 333605938 × 1000000 | [삼성전자 제57기 연결 손익계산서](https://www.samsung.com/sec/ir/reports-disclosures/public-disclosure/3737/) |
| SK하이닉스 (00164779) | 116570 | KRW | 97146675000000 | 97146675 × 1000000 | [제78기 감사보고서, KRX](https://kind.krx.co.kr/external/2026/03/05/001287/20260305002969/00591.htm) |
| 두산밥캣 (01032486) | 29926 | USD | 6181806000 | 6181806 × 1000 | [2025 연결 손익계산서, PDF 9쪽](https://www.doosanbobcat.com/kr/investment/finance/financeFile/view/225#page=9) |
| GRT (01170962) | 63 | CNY | 4943342767 | 4943342767 × 1 | [제13기 연결 손익계산서, KRX](https://kind.krx.co.kr/external/2025/10/02/000480/20251002001203/00591.htm) |
| JTC (01041828) | 286966 | JPY | 34026611684 | 34026611684 × 1 | [제32기 감사보고서 제31기 비교수치, KRX](https://kind.krx.co.kr/external/2026/05/13/000780/20260513001750/00591.htm) |

공시의 백만원·천 달러 표기 배율은 대조에만 사용한다. CSV 숫자는 이미 대조 결과와 일치하므로 다시 곱하지 않는다. 해당 출처는 매출 규모와 스케일을 확인하기 위한 것이며 원본 전체의 공시 접수번호와 정정 이력을 검증한 것이 아니다.

- B: SQLite 원문 문자열 저장, Repository에서 Decimal 또는 None 및 통화 반환. `quality_report.json`에 통화별 분포, 정책 `base_currency_assumed`, 배율 1, 원본 해시, 5개 매출 표본 검증과 전수 미검증 사실을 기록한다. `AccountBundle.warnings`에 `UNIT_SCALE_UNVERIFIED` 포함. 원본 해시가 바뀌면 표본 근거 재검토. 확인된 스케일 불일치는 ETL 실패; 단순한 통화 코드 검사만으로 스케일을 판정하지 않는다.
- C: 동일 통화·FS·보고연도·보고서 코드 정책 유지. 금액 필터/정렬/차이 및 지표 계산은 원문 Decimal 값(×1 가정). 비율 `%`, 비율 차이 `pp`; 통화 간 환율 환산·통합 비교 금지. 단위 가정을 분석에서 확정 사실로 기술하지 않는다.
- D: 기존 wire 형식 유지. SearchResult(빈 결과 포함), DetailResult, CompareResult, 유효 분석(AnalysisResult.mode != unavailable), 해당 패널을 가진 AgentResponse에 `UNIT_SCALE_UNVERIFIED`를 필수 전파. 중첩 결과도 각자의 경고 유지. unavailable 단독/재질문/미지원/오류 및 warnings 필드가 없는 Evidence·Health는 예외. Evidence에는 기업 통화와 원문 숫자 보존.
- A: 원/달러/위안/엔 및 선택적 만·억·조 표시만 허용. 필터 입력은 같은 통화의 기본 단위 문자열로 정확히 변환한다. 가정 안내는 “기본 통화 단위 적용(표본 검증, 전체 단위 미확인)”으로 표시. 표시 반올림을 계산이나 필터에 재사용하지 않는다.

### 초기 목록 (v7)
검색 요청 `{}`의 정규 조건은 기본 KRW, fs_div=null, 당기, filters/trends=[], 매출 내림차순, page=1, page_size=20이다. 기본 통화 범위 내에서 재무값 결측만으로 기업을 누락하지 않으며 null 정렬은 마지막, 동률은 corp_code 오름차순이다. 평균은 전체 통과 집합의 유효 지표 기준이다.

## 12. v7.4 SQLite 및 KRX 상장 대상
원천 통계(2,791기업/503,190행)는 필터 전 수치로 유지한다. 기존 KRX API 2026-12-04 seed를 그대로 사용하며(최신성 재조사 없음), 원천과 exact code 매칭 시 2,602기업/473,201행이 조회 후보이다. 189기업은 조회 후보에서 제외; 원본은 삭제하지 않는다. KRX에만 있는 170종목은 재무 기업을 임의 생성하지 않는다. 숫자와 대문자 6자리 코드로 비교하며 이름 유사도 조인은 금지한다. 수치는 스냅샷 관측값이며 하드코딩하지 않는다. ERD·12개 KRX 필드·갱신·스키마 및 구현 명령은 [09_DATABASE_SPEC.md](09_DATABASE_SPEC.md)를 따른다.

## 13. 품질 보고서 구조

7·11절의 방어적 상태 판정, Decimal 비교 및 Evidence 그룹 규칙은 유지한다. 추가 기수명 추정/복잡한 우선순위는 도입하지 않는다. B는 계정 자체 충돌을 검사하고 C의 `metrics.py`(기간 라벨 정규화 및 지표 계산), `trends.py`는 파생 계산의 기간 정합성을 담당한다. Evidence ID 공식은 11절 그대로 사용한다. 동일 값의 표현 차이(100/100.0)는 Decimal 기준으로 비교하되 원문이 다른 Evidence는 분리한다.

현재 `etl.py` 구현의 품질 보고서 키(내부 생성물, HTTP 계약 아님):

| 키 | 의미 |
|---|---|
| filename, sha256, row_count, company_count, columns | DART 원본 및 행/기업 수, 21개 원본 컬럼 |
| storage | sqlite_text |
| currency_distribution, currency_company_distribution, fs_distribution | 통화별 행/기업, FS별 행 |
| amount_statistics | 금액 4개 컬럼별 missing/invalid |
| account_coverage | 9개 계정별 covered_companies/missing_companies, duplicate_candidate_groups, conflicting_amount_groups(3기간) |
| unit_policy | policy=base_currency_assumed, multiplier=1, all_accounts_verified=false, verified_samples(5개 공시 표본), warning=UNIT_SCALE_UNVERIFIED |
| krx_seed | as_of_date, record_count, matched_companies, matched_rows, unmatched_companies, unmatched_listings, market_distribution |
| created_at | KST ISO8601 |

커버리지는 원본 전체 기업에 대한 후보 존재 기준으로 유효값/지표 산출률이 아니다. 초기 krx_seed는 초기 적재 기록이며 최신 갱신으로 보고서를 수정하지 않는다. 최신 목록 통계와 이력은 DB에서 확인한다. 파일 크기는 고정 수용 기준이 아니다. 실제 입력 기준으로 자동 생성하며 생성물을 직접 편집하지 않는다. 전환 시 기존 DB 및 품질 보고서를 함께 백업 후 재구축한다.
