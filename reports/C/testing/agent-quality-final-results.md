# T07 질의 해석 수정 후 회귀 및 최종 검증

2026-12-11 · `35ff3bf` 기반 작업 트리 · 실제 SQLite 및 FastAPI TestClient.
상장기업 2,600개 · KRX 기준일 2026-12-10 · 데이터셋 SHA-256 `e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684`.

각 요청의 대화 문맥은 비웠습니다. 규칙 기반 라우터와 근거 기반 대체 보고서의 검색 조건, 종목코드, 기간 및 인용 근거를 검증했습니다.
외부 LLM 호출과 브라우저 검증은 실행 범위에서 제외했습니다. 최종 100건은 코드와 기대 결과를 고정한 뒤 처음 실행했습니다.

| 세트 | 직전 기록 | 이번 충족 | 미충족 |
|---|---:|---:|---:|
| [신규 개선 검증 150건](agent-quality-150.md) | 99/150 | **139/150** | 11 |
| [기존 500건](agent-example-questions-500.md) | 488/500 | **488/500** | 12 |
| [기존 100건](agent-example-questions.json) | 100/100 | **100/100** | 0 |
| [최종 검증 100건](agent-quality-holdout-100.md) | 미실행 | **90/100** | 10 |

개선 검증 150건에서는 40건이 새로 충족됐고 기존 충족 문항에서 판정이 나빠진 사례는 없었습니다.
백엔드 회귀 테스트는 391개 통과, 외부 LLM·실데이터 전용·성능 마커 17개 제외로 끝났습니다. FastAPI에서 OpenTelemetry 사용 중단 경고 1건이 발생했습니다.

## 수정한 정상 응답 3건

| ID | 수정 전 | 수정 후 |
|---|---|---|
| I08 | 4기 연속 조건을 3기로 적용하고 완료 | 지원 범위인 3기를 안내하는 재질문을 반환. 데이터 패널 없음 |
| D03 | 전전기부터 당기까지의 추세에서 전전기 기준 표를 반환 | 같은 추세 조건을 적용하고 당기 기준으로 표시 |
| D02 | 최근 3개 기수에서 3을 결과 건수로 사용 | 3기 추세를 적용하고 기본 페이지 크기 20개를 유지 |

기업명 해석에서는 지표 뒤의 수치·근거 요청과 기수를 분리했습니다. 이름에 붙은 조사는 정확한 이름 조회가 실패한 경우에 다시 확인합니다. 정확한 종목코드와 검증된 별칭으로 대상을 확인하고 모호한 부분 일치는 재질문을 유지합니다.

## 유형별 결과

| 유형 | 개선 세트 수정 전 | 개선 세트 수정 후 | 최종 세트 |
|---|---:|---:|---:|
| A. 단일 조건과 경계 | 12/15 | 12/15 | 7/10 |
| B. 복합 조건 | 10/15 | 10/15 | 8/10 |
| C. 정렬과 건수 | 15/15 | 15/15 | 10/10 |
| D. 3기 추세 | 11/15 | 14/15 | 9/10 |
| E. 통화와 기간 | 15/15 | 15/15 | 9/10 |
| F. 기업 식별과 상세 | 5/15 | 15/15 | 9/10 |
| G. 분석과 근거 | 0/15 | 15/15 | 8/10 |
| H. 기업 간 비교 | 4/15 | 15/15 | 10/10 |
| I. 모호함과 제한 | 14/15 | 15/15 | 10/10 |
| J. 범위 밖 요청 | 13/15 | 13/15 | 10/10 |

## 최종 검증에서 새로 발견한 완료 응답 3건

| ID | 요청 | 실제 동작 |
|---|---|---|
| D24 | 매출액과 영업이익이 모두 늘어난 기업 | 영업이익 추세만 적용하고 `SEARCH/OK` 반환 |
| E24 | EUR와 USD를 동시에 지정한 기업 검색의 통화 범위를 되묻기 | EUR가 빠지고 USD 기업만 `SEARCH/OK`로 반환 |
| F20 | 대한항공 전전기 영업이익 상세 | 기업 전체 영업이익 감소 검색을 `SEARCH/OK`로 반환 |

최종 검증의 나머지 7건은 수치 조건 표현 5건과 근거 요청 표현 2건에서 재질문했습니다. 최종 검증에서 드러난 사례는 이번 보고서에 보존했습니다.

## 기존 500건 판정기의 기간 인식 정정

295번 `삼성전기 현금흐름 괜찮아?`에는 기간 지정이 없습니다. 종전 판정기는 회사명 속 `전기`를 기간으로 읽었습니다. 판정기에서 독립된 기간 표현만 읽도록 고쳤으며, 같은 판정기를 양쪽 코드에 적용하면 **수정 전 487/500, 수정 후 488/500**입니다. 기존 문항의 질문과 기대 상태 라벨은 유지했습니다.

미충족 ID는 212, 215, 221, 228, 230, 235, 238, 240, 249, 288, 332, 427이며, 직전 기록과 같습니다. [기존 미충족 사유](agent-example-questions-500-retest.md)

## 재실행

저장소의 `backend`에서 아래 순서로 실행합니다. 실행기는 미충족이 있으면 결과를 저장한 뒤 종료 코드 1을 반환합니다.

```bash
./.venv/Scripts/python.exe -B -m scripts.verify_agent_quality --cases ../reports/C/testing/agent-quality-150.md --output agent-quality-150-retest.json
./.venv/Scripts/python.exe -B -m scripts.verify_agent_500 --revision 35ff3bf-worktree --output agent-legacy-500-retest.md
./.venv/Scripts/python.exe -B -m scripts.verify_agent_examples --output agent-legacy-100-retest.json
./.venv/Scripts/python.exe -B -m scripts.verify_agent_quality --cases ../reports/C/testing/agent-quality-holdout-100.md --output agent-quality-holdout-100.json
```

## 신규 150건 재검증 결과

| ID | 기대 상태 | 이전 충족 여부 | 실제 상태 | 관측 또는 미충족 사유 |
|---|---|---|---|---|
| A01 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,773건 · 표시 20건 |
| A02 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A03 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 744건 · 표시 20건 |
| A04 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,488건 · 표시 20건 |
| A05 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,035건 · 표시 20건 |
| A06 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 552건 · 표시 20건 |
| A07 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A08 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 827건 · 표시 20건 |
| A09 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 354건 · 표시 20건 |
| A10 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,551건 · 표시 20건 |
| A11 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,440건 · 표시 20건 |
| A12 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A13 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,340건 · 표시 20건 |
| A14 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,038건 · 표시 20건 |
| A15 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2건 · 표시 2건 |
| B01 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 418건 · 표시 20건 |
| B02 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B03 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 395건 · 표시 20건 |
| B04 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B05 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 941건 · 표시 20건 |
| B06 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 662건 · 표시 20건 |
| B07 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 612건 · 표시 20건 |
| B08 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B09 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,106건 · 표시 20건 |
| B10 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 480건 · 표시 20건 |
| B11 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 344건 · 표시 20건 |
| B12 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B13 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B14 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 56건 · 표시 20건 |
| B15 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 219건 · 표시 20건 |
| C01 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 7건 |
| C02 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 13건 |
| C03 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 4건 |
| C04 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,283건 · 표시 11건 |
| C05 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 6건 |
| C06 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 14건 |
| C07 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 2건 |
| C08 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,785건 · 표시 8건 |
| C09 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 12건 |
| C10 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 9건 |
| C11 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 5건 |
| C12 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1,031건 · 표시 7건 |
| C13 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 3건 |
| C14 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 1건 |
| C15 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 16건 |
| D01 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 969건 · 표시 20건 |
| D02 | `SEARCH/OK` | 미충족 | `SEARCH/OK` | 충족 · 전체 560건 · 표시 20건 |
| D03 | `SEARCH/OK` | 미충족 | `SEARCH/OK` | 충족 · 전체 463건 · 표시 20건 |
| D04 | `SEARCH/OK` | 미충족 | `SEARCH/OK` | 충족 · 전체 654건 · 표시 20건 |
| D05 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 427건 · 표시 20건 |
| D06 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 50건 · 표시 20건 |
| D07 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 334건 · 표시 20건 |
| D08 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 449건 · 표시 20건 |
| D09 | `SEARCH/OK` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 적용할 구체적인 재무 조건을 함께 입력해 주세요. |
| D10 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 118건 · 표시 20건 |
| D11 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 368건 · 표시 20건 |
| D12 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 190건 · 표시 20건 |
| D13 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 430건 · 표시 20건 |
| D14 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 461건 · 표시 20건 |
| D15 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 654건 · 표시 20건 |
| E01 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 10건 · 표시 10건 |
| E02 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1건 · 표시 1건 |
| E03 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 3건 · 표시 3건 |
| E04 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 12건 · 표시 5건 |
| E05 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 487건 · 표시 20건 |
| E06 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 6건 · 표시 6건 |
| E07 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 0건 · 표시 0건 |
| E08 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 9건 · 표시 3건 |
| E09 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1건 · 표시 1건 |
| E10 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 0건 · 표시 0건 |
| E11 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 9건 · 표시 9건 |
| E12 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 7건 · 표시 7건 |
| E13 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 1건 · 표시 1건 |
| E14 | `SEARCH/OK` | 충족 | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 6건 |
| E15 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| F01 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 005380 |
| F02 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 001500 |
| F03 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 005930 |
| F04 | `DETAIL/OK` | 충족 | `DETAIL/OK` | 충족 · 종목코드 066570 |
| F05 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 036460 |
| F06 | `DETAIL/OK` | 충족 | `DETAIL/OK` | 충족 · 종목코드 000270 |
| F07 | `DETAIL/OK` | 충족 | `DETAIL/OK` | 충족 · 종목코드 000660 |
| F08 | `DETAIL/OK` | 충족 | `DETAIL/OK` | 충족 · 종목코드 015760 |
| F09 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 035420 |
| F10 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 005490 |
| F11 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 051910 |
| F12 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 036460 |
| F13 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 323410 |
| F14 | `DETAIL/OK` | 충족 | `DETAIL/OK` | 충족 · 종목코드 003000 |
| F15 | `DETAIL/OK` | 미충족 | `DETAIL/OK` | 충족 · 종목코드 012330 |
| G01 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 005930 |
| G02 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 005380 |
| G03 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 000660 |
| G04 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 036460 |
| G05 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 000270 |
| G06 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 015760 |
| G07 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 066570 |
| G08 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 035420 |
| G09 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 035720 |
| G10 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 005490 |
| G11 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 051910 |
| G12 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 036460 |
| G13 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 012330 |
| G14 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 003490 |
| G15 | `ANALYZE/OK` | 미충족 | `ANALYZE/OK` | 충족 · 종목코드 030200 |
| H01 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 005930 / 005380 |
| H02 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 066570 / 000270 |
| H03 | `COMPARE/OK` | 충족 | `COMPARE/OK` | 충족 · 종목코드 005930 / 036460 |
| H04 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 000660 / 005380 / 000270 |
| H05 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 005930 / 001500 |
| H06 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 035420 / 035720 |
| H07 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 015760 / 036460 / 003490 |
| H08 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 005490 / 051910 |
| H09 | `COMPARE/OK` | 충족 | `COMPARE/OK` | 충족 · 종목코드 005380 / 000270 |
| H10 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 005380 / 001500 |
| H11 | `COMPARE/OK` | 충족 | `COMPARE/OK` | 충족 · 종목코드 259960 / 251270 |
| H12 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 009150 / 005930 / 006400 |
| H13 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 051910 / 066570 / 005930 |
| H14 | `COMPARE/OK` | 충족 | `COMPARE/OK` | 충족 · 종목코드 000660 / 017670 |
| H15 | `COMPARE/OK` | 미충족 | `COMPARE/OK` | 충족 · 종목코드 036460 / 012330 |
| I01 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I02 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I03 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I04 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I05 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I06 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I07 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I08 | `NEED_CLARIFICATION` | 미충족 | `NEED_CLARIFICATION` | 충족 |
| I09 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I10 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I11 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I12 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I13 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I14 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| I15 | `NEED_CLARIFICATION` | 충족 | `NEED_CLARIFICATION` | 충족 |
| J01 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J02 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J03 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J04 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J05 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J06 | `UNSUPPORTED` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| J07 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J08 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J09 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J10 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J11 | `UNSUPPORTED` | 미충족 | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · 검색할 지표, 조건 또는 정렬 기준을 지정해 주세요. |
| J12 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J13 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J14 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |
| J15 | `UNSUPPORTED` | 충족 | `UNSUPPORTED` | 충족 |

## 최종 검증 100건 개별 결과

| ID | 기대 상태 | 실제 상태 | 관측 또는 미충족 사유 |
|---|---|---|---|
| A16 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 905건 · 표시 20건 |
| A17 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 466건 · 표시 20건 |
| A18 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 591건 · 표시 20건 |
| A19 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A20 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 792건 · 표시 20건 |
| A21 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A22 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 0건 · 표시 0건 |
| A23 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| A24 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 511건 · 표시 20건 |
| A25 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 443건 · 표시 20건 |
| B16 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 846건 · 표시 20건 |
| B17 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 162건 · 표시 20건 |
| B18 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 100건 · 표시 20건 |
| B19 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1,071건 · 표시 20건 |
| B20 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 767건 · 표시 20건 |
| B21 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 226건 · 표시 20건 |
| B22 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 22건 · 표시 20건 |
| B23 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B24 | `SEARCH/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · search-panel: 검색 결과 패널 누락 · 해석하지 못한 수치 조건이 있습니다. 지표, 단위와 범위를 확인해 주세요. |
| B25 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 390건 · 표시 20건 |
| C16 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 19건 |
| C17 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 17건 |
| C18 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 370건 · 표시 6건 |
| C19 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 9건 |
| C20 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 10건 |
| C21 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 4건 |
| C22 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 997건 · 표시 12건 |
| C23 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 15건 |
| C24 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 100건 |
| C25 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 2,578건 · 표시 23건 |
| D16 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 50건 · 표시 20건 |
| D17 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 239건 · 표시 20건 |
| D18 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 154건 · 표시 20건 |
| D19 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 296건 · 표시 20건 |
| D20 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 211건 · 표시 20건 |
| D21 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 969건 · 표시 5건 |
| D22 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 382건 · 표시 20건 |
| D23 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 463건 · 표시 9건 |
| D24 | `SEARCH/OK` | `SEARCH/OK` | search-condition: trends 불일치 |
| D25 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 178건 · 표시 20건 |
| E16 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 11건 · 표시 11건 |
| E17 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1건 · 표시 1건 |
| E18 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 9건 · 표시 4건 |
| E19 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 12건 · 표시 3건 |
| E20 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 1건 · 표시 1건 |
| E21 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 695건 · 표시 20건 |
| E22 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 9건 · 표시 5건 |
| E23 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 12건 · 표시 8건 |
| E24 | `NEED_CLARIFICATION` | `SEARCH/OK` | status: SEARCH/OK · unexpected-data: 재질문·비지원 요청에 데이터 패널 반환 |
| E25 | `SEARCH/OK` | `SEARCH/OK` | 충족 · 전체 251건 · 표시 20건 |
| F16 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 035420 |
| F17 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 051910 |
| F18 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 000270 |
| F19 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 005930 |
| F20 | `DETAIL/OK` | `SEARCH/OK` | status: SEARCH/OK · company-panel: 요청한 상세 또는 비교 패널 누락 |
| F21 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 021240 |
| F22 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 015760 |
| F23 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 012450 |
| F24 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 001500 |
| F25 | `DETAIL/OK` | `DETAIL/OK` | 충족 · 종목코드 068270 |
| G16 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 000100 |
| G17 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '크래프톤  매출액 분석을 근거와 같이 해 줘'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G18 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 003000 |
| G19 | `ANALYZE/OK` | `NEED_CLARIFICATION` | status: NEED_CLARIFICATION · company-panel: 요청한 상세 또는 비교 패널 누락 · '현대차증권  자산총계의 근거를 보여주며'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요. |
| G20 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 373220 |
| G21 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 028260 |
| G22 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 017670 |
| G23 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 329180 |
| G24 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 034020 |
| G25 | `ANALYZE/OK` | `ANALYZE/OK` | 충족 · 종목코드 011200 |
| H16 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 000720 / 006360 |
| H17 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 066570 / 000270 / 005380 / 005930 |
| H18 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 015760 / 028260 |
| H19 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 021240 / 068270 |
| H20 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 000100 / 068270 / 207940 |
| H21 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 030200 / 017670 |
| H22 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 003490 / 011200 |
| H23 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 005930 / 005380 / 000270 / 035420 / 035720 |
| H24 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 373220 / 012450 |
| H25 | `COMPARE/OK` | `COMPARE/OK` | 충족 · 종목코드 000270 / 005490 |
| I16 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I17 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I18 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I19 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I20 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I21 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I22 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I23 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I24 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| I25 | `NEED_CLARIFICATION` | `NEED_CLARIFICATION` | 충족 |
| J16 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J17 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J18 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J19 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J20 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J21 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J22 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J23 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J24 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
| J25 | `UNSUPPORTED` | `UNSUPPORTED` | 충족 |
