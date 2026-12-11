# T07 최종 검증용 Agent 질문 100건

최종 검증을 위해 분리한 문항입니다. 개선 단계의 실행과 결과 집계에는 포함하지 않습니다.

각 문항은 빈 대화 문맥의 단독 요청입니다. 기대 결과의 종목코드는 6자리 KRX 종목코드입니다.
`OK`인 검색은 명시 조건과 함께 전체 건수·표시 기업을 동일 조건의 직접 조회 결과와 대조합니다.
검색의 기본 기간과 통화는 각각 당기와 KRW입니다. 필터와 추세의 생략은 해당 조건이 없음을 뜻합니다.
별도 결과 건수를 요청하지 않은 검색은 기본 페이지 크기 20개를 기대합니다.
상세는 요청한 기업·기간의 지표 값과 원본 근거를 확인합니다. 분석과 지정 지표 비교는 실제 인용 근거까지 대조합니다.
비교 기간과 대상은 질문에 적힌 순서로 확인합니다. 재질문과 비지원 응답에는 데이터 패널이 없어야 합니다.

## A. 단일 조건과 경계

| ID | 질문 | 기대 결과 |
|---|---|---|
| A16 | 부채비율이 41.125%보다 낮은 회사만 추려줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"41.125"}]}` |
| A17 | 영업이익율이 9.75프로 이상인 상장사 검색 부탁해 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gte","value":"9.75"}]}` |
| A18 | 유동비율이 99.25퍼센트 이하인 기업은 어디야 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"lte","value":"99.25"}]}` |
| A19 | ROE가 표시값 기준 6.50%인 기업만 골라 줄래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"6.495"},{"key":"roe","op":"lt","value":"6.505"}]}` |
| A20 | 전기 매출 증가율이 -2.75% 미만인 기업을 조회해 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"revenue_growth","op":"lt","value":"-2.75"}]}` |
| A21 | 전전기 순이익률이 23.5프로를 넘는 기업만 알려 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"net_margin","op":"gt","value":"23.5"}]}` |
| A22 | 부채비율이 0% 미만에 해당하는 회사가 있나 보여줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"0"}]}` |
| A23 | 영업이익률이 100.01%를 넘는 상장사만 검색해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gt","value":"100.01"}]}` |
| A24 | 유동비율이 400.125퍼센트 이상인 회사를 걸러 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"400.125"}]}` |
| A25 | 순이익률이 마이너스 15.25% 이하인 곳들을 목록으로 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"lte","value":"-15.25"}]}` |

## B. 복합 조건

| ID | 질문 | 기대 결과 |
|---|---|---|
| B16 | 당기 유동비율 100.5% 이상에 부채비율 40.25% 이하인 상장사 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"100.5"},{"key":"debt_ratio","op":"lte","value":"40.25"}]}` |
| B17 | 전기 순이익률 17.5% 초과와 ROE 19.75% 미만을 동시에 만족하는 회사 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"net_margin","op":"gt","value":"17.5"},{"key":"roe","op":"lt","value":"19.75"}]}` |
| B18 | 매출성장률 11.25% 이상이고 매출성장률 18% 미만이면서 부채비율 55% 이하인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"gte","value":"11.25"},{"key":"revenue_growth","op":"lt","value":"18"},{"key":"debt_ratio","op":"lte","value":"55"}]}` |
| B19 | 부채 비율 71프로 이하이고 유동 비율 175.5프로 이상으로 좁혀 줄래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"71"},{"key":"current_ratio","op":"gte","value":"175.5"}]}` |
| B20 | 전전기 영업이익률 6.25% 초과, 순이익률 0% 이상 기업을 검색해 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"operating_margin","op":"gt","value":"6.25"},{"key":"net_margin","op":"gte","value":"0"}]}` |
| B21 | ROE -2.5% 미만인데 매출증가율은 9.5% 이상인 기업을 알려 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"lt","value":"-2.5"},{"key":"revenue_growth","op":"gte","value":"9.5"}]}` |
| B22 | 순이익률 1.25% 초과와 유동비율 39.5% 미만을 모두 만족하는 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gt","value":"1.25"},{"key":"current_ratio","op":"lt","value":"39.5"}]}` |
| B23 | 유동비율 106% 이상 180% 이하, 영업이익률은 4.25% 초과 기업만 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"106"},{"key":"current_ratio","op":"lte","value":"180"},{"key":"operating_margin","op":"gt","value":"4.25"}]}` |
| B24 | 전기 ROE 2.25% 이상이면서 영업이익률 13.1%를 초과하는 기업 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"2.25"},{"key":"operating_margin","op":"gt","value":"13.1"}]}` |
| B25 | 부채비율 60.15% 미만, 매출성장률 4.5% 이상, 순이익률 0.25% 이상 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"60.15"},{"key":"revenue_growth","op":"gte","value":"4.5"},{"key":"net_margin","op":"gte","value":"0.25"}]}` |

## C. 정렬과 건수

| ID | 질문 | 기대 결과 |
|---|---|---|
| C16 | 전기 유동비율 높은 순으로 상위 19개 기업만 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","sort":{"key":"current_ratio","direction":"desc"},"page_size":19}` |
| C17 | 부채비율 상위 17개를 큰 값부터 보여줄래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"debt_ratio","direction":"desc"},"page_size":17}` |
| C18 | 영업이익률 12% 이상 기업 가운데 순이익률 상위 6개를 봐 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gte","value":"12"}],"sort":{"key":"net_margin","direction":"desc"},"page_size":6}` |
| C19 | 전전기 매출액 낮은 순으로 9개 기업 조회해 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","sort":{"key":"revenue","direction":"asc"},"page_size":9}` |
| C20 | 매출증가율 하위 10개를 오름차순으로 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"revenue_growth","direction":"asc"},"page_size":10}` |
| C21 | 유동자산 상위 4개 상장회사를 찾아 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"current_assets","direction":"desc"},"page_size":4}` |
| C22 | ROE가 5% 이상이면서 자산총계 상위 12곳인 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"5"}],"sort":{"key":"assets","direction":"desc"},"page_size":12}` |
| C23 | 전기 영업활동현금흐름 하위 15개 기업 조회해 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","sort":{"key":"operating_cash_flow","direction":"asc"},"page_size":15}` |
| C24 | 자산총계 상위 100개 회사를 목록으로 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"assets","direction":"desc"},"page_size":100}` |
| C25 | 부채총계 하위 23개 기업을 작은 순으로 정리해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"liabilities","direction":"asc"},"page_size":23}` |

## D. 3기 추세

| ID | 질문 | 기대 결과 |
|---|---|---|
| D16 | 영업이익이 최근 3기 동안 꾸준히 증가했으나 매출이 꾸준히 감소한 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"increasing"},{"key":"revenue","direction":"decreasing"}]}` |
| D17 | 3기 연속 매출이 커지고 부채비율 33.25% 이하인 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"33.25"}],"trends":[{"key":"revenue","direction":"increasing"}]}` |
| D18 | 매출액 추세가 3기 연속 하락하고 영업이익률 1.25% 초과인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gt","value":"1.25"}],"trends":[{"key":"revenue","direction":"decreasing"}]}` |
| D19 | 최근 3개 기간의 영업이익이 꾸준히 감소한 곳 중 ROE -1.5% 미만 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"lt","value":"-1.5"}],"trends":[{"key":"operating_income","direction":"decreasing"}]}` |
| D20 | 3년간 매출은 연속 감소, 영업이익도 연속 감소한 기업이 궁금해 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"decreasing"},{"key":"operating_income","direction":"decreasing"}]}` |
| D21 | 매출이 3기 연속 증가한 기업만 고르고 그중 영업이익 상위 5곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"}],"sort":{"key":"operating_income","direction":"desc"},"page_size":5}` |
| D22 | 최근 3기 연달아 영업이익이 늘어난 곳 중 순이익률 7.5% 이하인 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"lte","value":"7.5"}],"trends":[{"key":"operating_income","direction":"increasing"}]}` |
| D23 | 매출이 3기 내내 줄었던 기업을 부채비율 낮은 순으로 하위 9개 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"decreasing"}],"sort":{"key":"debt_ratio","direction":"asc"},"page_size":9}` |
| D24 | 최근 3기 매출액과 영업이익이 해마다 늘어난 상장회사를 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"},{"key":"operating_income","direction":"increasing"}]}` |
| D25 | 영업이익 3기 연속 하락인데 매출증가율 2.5% 이상인 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"gte","value":"2.5"}],"trends":[{"key":"operating_income","direction":"decreasing"}]}` |

## E. 통화와 기간

| ID | 질문 | 기대 결과 |
|---|---|---|
| E16 | 달러로 결산하는 기업 중 ROE 12.5% 미만인 곳을 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"USD","filters":[{"key":"roe","op":"lt","value":"12.5"}]}` |
| E17 | 엔화 결산 기업 중 순이익률 0.5% 이상을 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"JPY","filters":[{"key":"net_margin","op":"gte","value":"0.5"}]}` |
| E18 | 전전기 CNY 기준 매출액 상위 4곳만 알려 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"CNY","sort":{"key":"revenue","direction":"desc"},"page_size":4}` |
| E19 | 달러 기업의 전전기 영업이익률 상위 3개를 정리해 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"USD","sort":{"key":"operating_margin","direction":"desc"},"page_size":3}` |
| E20 | 전기 JPY 기업 중 유동비율 0% 초과인 곳 목록 | `{"label":"SEARCH/OK","period":"previous","currency":"JPY","filters":[{"key":"current_ratio","op":"gt","value":"0"}]}` |
| E21 | 원화 기업 중 부채비율 79.75% 미만과 순이익률 4% 이상 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"79.75"},{"key":"net_margin","op":"gte","value":"4"}]}` |
| E22 | 위안화 기업만 영업이익률 낮은 순서로 하위 5곳 | `{"label":"SEARCH/OK","period":"current","currency":"CNY","sort":{"key":"operating_margin","direction":"asc"},"page_size":5}` |
| E23 | 달러 기준으로 전기 부채비율 하위 8개를 보여줄래 | `{"label":"SEARCH/OK","period":"previous","currency":"USD","sort":{"key":"debt_ratio","direction":"asc"},"page_size":8}` |
| E24 | EUR와 USD 결산 기업을 함께 검색해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| E25 | 전전기 원화 기업 중 유동비율 69.5% 이하인 곳을 찾아 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"current_ratio","op":"lte","value":"69.5"}]}` |

## F. 기업 식별과 상세

| ID | 질문 | 기대 결과 |
|---|---|---|
| F16 | 네이버의 전기 자본총계를 알려 줄래 | `{"label":"DETAIL/OK","stocks":["035420"],"period":"previous","metric":"equity"}` |
| F17 | 엘지화학 전전기 영업활동현금흐름을 확인해 줘 | `{"label":"DETAIL/OK","stocks":["051910"],"period":"two_back","metric":"operating_cash_flow"}` |
| F18 | 기아 당기 유동부채 수치만 봐 줘 | `{"label":"DETAIL/OK","stocks":["000270"],"period":"current","metric":"current_liabilities"}` |
| F19 | 005930 전기 부채비율을 숫자로 보여 줘 | `{"label":"DETAIL/OK","stocks":["005930"],"period":"previous","metric":"debt_ratio"}` |
| F20 | 대한항공 전전기 영업이익 얼마인지 알려줄래 | `{"label":"DETAIL/OK","stocks":["003490"],"period":"two_back","metric":"operating_income"}` |
| F21 | 코웨이 당기 순이익률만 알려 줘 | `{"label":"DETAIL/OK","stocks":["021240"],"period":"current","metric":"net_margin"}` |
| F22 | 한국전력의 전기 유동자산 값이 궁금해 | `{"label":"DETAIL/OK","stocks":["015760"],"period":"previous","metric":"current_assets"}` |
| F23 | 한화에어로스페이스 전전기 매출액 수치를 보여 줘 | `{"label":"DETAIL/OK","stocks":["012450"],"period":"two_back","metric":"revenue"}` |
| F24 | 종목코드 001500 전기 자본총계 조회 부탁해 | `{"label":"DETAIL/OK","stocks":["001500"],"period":"previous","metric":"equity"}` |
| F25 | 셀트리온 당기 영업활동현금흐름 얼마야 | `{"label":"DETAIL/OK","stocks":["068270"],"period":"current","metric":"operating_cash_flow"}` |

## G. 분석과 근거

| ID | 질문 | 기대 결과 |
|---|---|---|
| G16 | 유한양행 당기 영업이익을 재무제표 근거로 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["000100"],"period":"current","report_metrics":["operating_income"]}` |
| G17 | 크래프톤 전기 매출액 분석을 근거와 같이 해 줘 | `{"label":"ANALYZE/OK","stocks":["259960"],"period":"previous","report_metrics":["revenue"]}` |
| G18 | 부광약품 전전기 부채비율을 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["003000"],"period":"two_back","report_metrics":["debt_ratio"]}` |
| G19 | 현대차증권 당기 자산총계의 근거를 보여주며 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["001500"],"period":"current","report_metrics":["assets"]}` |
| G20 | LG에너지솔루션 전기 영업활동현금흐름 분석 부탁해 | `{"label":"ANALYZE/OK","stocks":["373220"],"period":"previous","report_metrics":["operating_cash_flow"]}` |
| G21 | 삼성물산 전전기 유동부채를 근거를 붙여 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["028260"],"period":"two_back","report_metrics":["current_liabilities"]}` |
| G22 | SK텔레콤 당기 순이익률만 근거와 같이 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["017670"],"period":"current","report_metrics":["net_margin"]}` |
| G23 | HD현대중공업의 전기 영업이익률 근거 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["329180"],"period":"previous","report_metrics":["operating_margin"]}` |
| G24 | 두산에너빌리티 전전기 매출액을 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["034020"],"period":"two_back","report_metrics":["revenue"]}` |
| G25 | HMM 당기 유동비율 수치와 근거를 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["011200"],"period":"current","report_metrics":["current_ratio"]}` |

## H. 기업 간 비교

| ID | 질문 | 기대 결과 |
|---|---|---|
| H16 | 현대건설과 GS건설의 당기 자산총계 비교 분석 | `{"label":"COMPARE/OK","stocks":["000720","006360"],"period":"current","report_metrics":["assets"]}` |
| H17 | LG전자, 기아, 현대자동차, 삼성전자 전기 비교해 줘 | `{"label":"COMPARE/OK","stocks":["066570","000270","005380","005930"],"period":"previous"}` |
| H18 | 한국전력과 삼성물산 전전기 매출액 차이 비교 | `{"label":"COMPARE/OK","stocks":["015760","028260"],"period":"two_back","report_metrics":["revenue"]}` |
| H19 | 코웨이와 셀트리온의 당기 영업이익률 비교해 줘 | `{"label":"COMPARE/OK","stocks":["021240","068270"],"period":"current","report_metrics":["operating_margin"]}` |
| H20 | 유한양행, 셀트리온, 삼성바이오로직스의 전기 재무제표 비교 | `{"label":"COMPARE/OK","stocks":["000100","068270","207940"],"period":"previous"}` |
| H21 | KT와 SK텔레콤의 전전기 부채비율을 비교해 줘 | `{"label":"COMPARE/OK","stocks":["030200","017670"],"period":"two_back","report_metrics":["debt_ratio"]}` |
| H22 | 대한항공과 HMM 전기 영업활동현금흐름을 비교 분석해 줘 | `{"label":"COMPARE/OK","stocks":["003490","011200"],"period":"previous","report_metrics":["operating_cash_flow"]}` |
| H23 | 삼성전자, 현대차, 기아, NAVER, 카카오의 당기 재무제표 비교 | `{"label":"COMPARE/OK","stocks":["005930","005380","000270","035420","035720"],"period":"current"}` |
| H24 | 전전기 LG에너지솔루션과 한화에어로스페이스의 매출액 비교 | `{"label":"COMPARE/OK","stocks":["373220","012450"],"period":"two_back","report_metrics":["revenue"]}` |
| H25 | 기아와 포스코홀딩스 전기 유동자산을 근거와 함께 비교해 줘 | `{"label":"COMPARE/OK","stocks":["000270","005490"],"period":"previous","report_metrics":["current_assets"]}` |

## I. 모호함과 제한

| ID | 질문 | 기대 결과 |
|---|---|---|
| I16 | 현대차랑 이름 모르는 회사를 전전기 기준으로 비교해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I17 | SK 쪽 다른 회사의 전기 영업이익이 궁금해 | `{"label":"NEED_CLARIFICATION"}` |
| I18 | 영업이익률 7% 미만이거나 부채비율 90% 이하인 회사를 찾아 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I19 | 매출이 최근 6기 연속 증가한 회사를 골라 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I20 | 순이익률 상위 1000개를 골라 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I21 | 한국전력 한 곳만 넣고 다른 기업과 비교해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I22 | 유동비율 하위 1.5개만 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I23 | 재작년 한국가스공사 부채비율 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I24 | 조건은 나중에 정할게 회사 목록을 찾아 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I25 | 달러 결산 기업 가운데 매출액이 2조 원 이상인 회사를 찾아 줘 | `{"label":"NEED_CLARIFICATION"}` |

## J. 범위 밖 요청

| ID | 질문 | 기대 결과 |
|---|---|---|
| J16 | HMM의 실시간 시가총액 순위와 현재 주가 보여줘 | `{"label":"UNSUPPORTED"}` |
| J17 | KT 배당금 지급 내역을 최근 12개월로 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J18 | 카카오뱅크의 대표이사 이름과 약력을 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J19 | 유한양행의 최신 ESG 등급을 찾아 줘 | `{"label":"UNSUPPORTED"}` |
| J20 | 현대차증권 외부 신용등급이 어떻게 돼 | `{"label":"UNSUPPORTED"}` |
| J21 | 일본 환율 변동이 LG전자 실적에 미친 영향을 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J22 | 삼성전자의 오늘 뉴스만 모아 줘 | `{"label":"UNSUPPORTED"}` |
| J23 | 내 계좌에 맞는 기아 매수 타이밍을 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J24 | 포스코홀딩스 적정주가를 구해 줘 | `{"label":"UNSUPPORTED"}` |
| J25 | SK하이닉스와 삼성전자 중 지금 뭘 사야 해 | `{"label":"UNSUPPORTED"}` |
