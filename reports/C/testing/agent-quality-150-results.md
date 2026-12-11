# T07 신규 Agent 질문 150건 및 기존 600건 재검증

2026-12-11에 `dev`의 `e910c61`을 기준으로 실행했습니다.
SQLite 상장기업 2,600개 · KRX 기준일 2026-12-10 · 데이터셋 SHA-256 `e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684`.

| 질문 세트 | 직전 충족 | 이번 충족 | 미충족 |
|---|---:|---:|---:|
| [신규 150건](agent-quality-150.md) | — | **99/150** | **51** |
| [기존 500건](agent-example-questions-500.md) | 488/500 | **488/500** | 12 |
| [기존 100건](agent-example-questions.json) | 100/100 | **100/100** | 0 |
| [최종 검증용 100건](agent-quality-holdout-100.md) | 미실행 | 미실행 | — |

실제 SQLite와 FastAPI TestClient를 사용했습니다. 각 문항은 대화 문맥을 비운 상태에서 독립적으로 실행했습니다.
이번 시험은 규칙 기반 Agent 계획과 근거 기반 대체 보고서의 결과입니다. 외부 LLM API, 브라우저 렌더링, 분석 문장의 품질 평가는 시험 범위에서 제외했습니다.
신규 질문은 HTTP 200 150건이며, 기대 Agent 상태가 일치한 문항은 101건입니다. 기대 상태와 검색 조건·기업·기간·근거까지 충족한 문항은 99건입니다.
검색 결과는 동일한 기대 조건을 FinanceService에 직접 적용한 결과와 대조했습니다. 이 비교는 Agent의 조건 전달과 결과 일치를 확인하며, 공용 재무 계산 로직을 독립적으로 재계산하지 않습니다.
질문과 기대 결과는 처음 실행하기 전에 작성했습니다. 기본 페이지 크기 20개는 기존 검색 계약에 따라 판정에 사용했습니다.

## 신규 질문 분류별 결과

| 유형 | 실행 | 상태 일치 | 전체 조건 충족 | 미충족 |
|---|---:|---:|---:|---:|
| A. 단일 조건과 경계 | 15 | 12 | 12 | 3 |
| B. 복합 조건 | 15 | 10 | 10 | 5 |
| C. 정렬과 건수 | 15 | 15 | 15 | 0 |
| D. 3기 추세 | 15 | 13 | 11 | 4 |
| E. 통화와 기간 | 15 | 15 | 15 | 0 |
| F. 기업 식별과 상세 | 15 | 5 | 5 | 10 |
| G. 분석과 근거 | 15 | 0 | 0 | 15 |
| H. 기업 간 비교 | 15 | 4 | 4 | 11 |
| I. 모호함과 제한 | 15 | 14 | 14 | 1 |
| J. 범위 밖 요청 | 15 | 13 | 13 | 2 |

## 우선 확인할 정상 응답 3건

| ID | 기대 결과 | 실제 응답 |
|---|---|---|
| I08 | 4기 연속 조건은 지원 기간을 확인하도록 되묻기 | 3기 연속 매출 감소 조건으로 대체해 `SEARCH/OK`와 검색 결과를 반환 |
| D03 | 전전기부터 당기까지 매출 감소 추세를 검색하고 당기 기준으로 표시 | 추세 조건은 적용했으나 표시 기준 기간을 전전기로 적용 |
| D02 | 최근 3개 기수의 영업이익 감소 추세와 기본 페이지 크기 20개 | 추세 조건은 적용했으나 기간의 숫자 3을 표시 건수로 사용 |

정상 응답이면서 비교 가능한 기업 패널에 다른 종목코드를 반환한 사례는 관측되지 않았습니다. 신규 상세·분석·비교에서 많은 요청이 재질문으로 끝났으므로, 이 결과는 실제로 반환된 패널에 한정됩니다.

## 나머지 신규 미충족 48건

- 상세·분석·비교 36건은 재질문으로 끝났습니다. 특히 분석 15건 모두에서 지표나 근거 요청 구절이 기업명 후보에 남았습니다. 비교에서도 `현대차증권의`처럼 조사가 붙은 후보를 찾지 못했습니다.
- 단일·복합 수치 조건 8건은 수치 조건 재확인으로 끝났습니다. `82프로를 초과`, `정확히 39.70%로 표시`, 같은 지표의 두 번째 경계에서 지표를 생략한 표현이 포함됩니다.
- 추세 2건은 `3기 연속해서 오른` 또는 두 지표가 함께 감소한다는 표현을 처리하지 못해 재질문했습니다.
- 범위 밖 지표 2건은 PER·EPS 요청을 명시적 비지원으로 분류하지 않고 재질문했습니다. 두 건 모두 데이터 패널을 반환하지 않았습니다.

## 기존 600건 회귀

기존 500건은 직전 실행과 비교해 500개 질문 모두 기대 상태·실제 상태·충족 판정이 같았습니다. 최초 실행의 245/500에서 개선된 488/500을 유지했습니다. 기존 100건도 전건 충족을 유지했습니다.

| 기존 500건 미충족 ID | 실제 상태 | 관측 사유 |
|---|---|---|
| 212, 215 | `NEED_CLARIFICATION` | 한 요청에서 전체 외화 통화 범위를 처리할 수 없어 재질문 |
| 221, 228, 230, 235, 238, 240, 249 | `DETAIL/PARTIAL` | 요청 지표 또는 비교 기간의 자료가 부족 |
| 288, 332 | `ANALYZE/PARTIAL`, `COMPARE/PARTIAL` | 일부 분석 대상의 지표 근거 부족 |
| 427 | `NEED_CLARIFICATION` | TSMC를 현재 상장기업 목록에서 식별하지 못함 |

## 재실행

저장소의 `backend`에서 실행합니다. 결과를 기록한 뒤 미충족이 있으면 종료 코드 1을 반환합니다.

```bash
./.venv/Scripts/python.exe -B -m scripts.verify_agent_quality --cases ../reports/C/testing/agent-quality-150.md --output agent-quality-150.json
./.venv/Scripts/python.exe -B -m scripts.verify_agent_500 --revision e910c61 --output agent-legacy-500.md
./.venv/Scripts/python.exe -B -m scripts.verify_agent_examples --output agent-legacy-100.json
```

최종 검증용 100건은 개선 검증과 분리했습니다. 최종 검증 시 첫 번째 명령의 입력을 `agent-quality-holdout-100.md`로 바꿉니다.

## 신규 150건 개별 결과

전체 질문과 기대 조건은 [신규 150문항](agent-quality-150.md)에 있습니다.

| ID | 기대 상태 | 실제 상태 | 관측 또는 미충족 사유 |
|---|---|---|---|
| A01 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,773건, 표시 20건 |
| A02 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A03 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 744건, 표시 20건 |
| A04 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,488건, 표시 20건 |
| A05 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,035건, 표시 20건 |
| A06 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 552건, 표시 20건 |
| A07 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A08 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 827건, 표시 20건 |
| A09 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 354건, 표시 20건 |
| A10 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,551건, 표시 20건 |
| A11 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,440건, 표시 20건 |
| A12 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A13 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,340건, 표시 20건 |
| A14 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,038건, 표시 20건 |
| A15 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2건, 표시 2건 |
| B01 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 418건, 표시 20건 |
| B02 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B03 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 395건, 표시 20건 |
| B04 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B05 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 941건, 표시 20건 |
| B06 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 662건, 표시 20건 |
| B07 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 612건, 표시 20건 |
| B08 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B09 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,106건, 표시 20건 |
| B10 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 480건, 표시 20건 |
| B11 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 344건, 표시 20건 |
| B12 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B13 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B14 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 56건, 표시 20건 |
| B15 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 219건, 표시 20건 |
| C01 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 7건 |
| C02 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 13건 |
| C03 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 4건 |
| C04 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,283건, 표시 11건 |
| C05 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 6건 |
| C06 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 14건 |
| C07 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 2건 |
| C08 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,785건, 표시 8건 |
| C09 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 12건 |
| C10 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 9건 |
| C11 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 5건 |
| C12 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,031건, 표시 7건 |
| C13 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 3건 |
| C14 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 1건 |
| C15 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 16건 |
| D01 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 969건, 표시 20건 |
| D02 | `SEARCH/OK` | `SEARCH/OK` | search-condition: page_size 불일치 · 실제 current, 최대 3개 |
| D03 | `SEARCH/OK` | `SEARCH/OK` | search-condition: period 불일치 · 실제 two_back, 최대 20개 |
| D04 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| D05 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 427건, 표시 20건 |
| D06 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 50건, 표시 20건 |
| D07 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 334건, 표시 20건 |
| D08 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 449건, 표시 20건 |
| D09 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 적용할 구체적인 재무 조건을 함께 입력해 주세요. |
| D10 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 118건, 표시 20건 |
| D11 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 368건, 표시 20건 |
| D12 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 190건, 표시 20건 |
| D13 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 430건, 표시 20건 |
| D14 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 461건, 표시 20건 |
| D15 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 654건, 표시 20건 |
| E01 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 10건, 표시 10건 |
| E02 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1건, 표시 1건 |
| E03 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 3건, 표시 3건 |
| E04 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 12건, 표시 5건 |
| E05 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 487건, 표시 20건 |
| E06 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 6건, 표시 6건 |
| E07 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 0건, 표시 0건 |
| E08 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 9건, 표시 3건 |
| E09 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1건, 표시 1건 |
| E10 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 0건, 표시 0건 |
| E11 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 9건, 표시 9건 |
| E12 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 7건, 표시 7건 |
| E13 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1건, 표시 1건 |
| E14 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건, 표시 6건 |
| E15 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| F01 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F02 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F03 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F04 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 066570 |
| F05 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F06 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 000270 |
| F07 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 000660 |
| F08 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 015760 |
| F09 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| F10 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F11 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F12 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F13 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| F14 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 003000 |
| F15 | `DETAIL/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요. |
| G01 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '삼성전자  매출액을 근거와 함께'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G02 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대자동차  영업이익률을 근거 포함해서'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G03 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'SK하이닉스  영업활동현금흐름 근거를 들어'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G04 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '한국가스공사  유동비율을 재무제표 근거와 함께'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G05 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '기아  ROE 근거 분석 부탁해'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G06 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '한국전력의  부채비율을 근거와 같이'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G07 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'LG전자  영업이익을 분석하고 출처도'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G08 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'NAVER  순이익률을 근거로'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G09 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '카카오  유동자산을 근거와 함께'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G10 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '포스코홀딩스  자산총계를 분석하고 근거를'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G11 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'LG화학  순이익률 근거 포함'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G12 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '한국가스공사  매출액을 근거 있는 분석으로'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G13 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대모비스  영업이익률 근거와 분석 부탁해'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G14 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '대한항공  유동비율만 근거와 같이'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G15 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'KT  부채총계를 근거와 함께'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H01 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대차의  매출액 차이를'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H02 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '기아의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H03 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 005930 / 036460 |
| H04 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '기아를  기준으로'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H05 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대차증권의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H06 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '카카오의  유동비율을 근거'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H07 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '대한항공의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H08 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · 'LG화학의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H09 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 005380 / 000270 |
| H10 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대차증권의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H11 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 259960 / 251270 |
| H12 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '삼성SDI를 매출액으로'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H13 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '삼성전자의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| H14 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 000660 / 017670 |
| H15 | `COMPARE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대모비스의'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| I01 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I02 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I03 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I04 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I05 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I06 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I07 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I08 | `NEED_CLARIFICATION` | `SEARCH/OK` | status: SEARCH/OK · unexpected-data: 재질문·비지원 요청에 데이터 패널 반환 · 실제 current, 최대 20개 |
| I09 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I10 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I11 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I12 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I13 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I14 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I15 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| J01 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J02 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J03 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J04 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J05 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J06 | `UNSUPPORTED` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| J07 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J08 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J09 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J10 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J11 | `UNSUPPORTED` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| J12 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J13 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J14 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J15 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
