# T07 신규 Agent 질문 150건

개선 검증용 문항입니다. 아래의 기대 결과를 기준으로 검증합니다.

각 문항은 빈 대화 문맥의 단독 요청입니다. 기대 결과의 종목코드는 6자리 KRX 종목코드입니다.
`OK`인 검색은 명시 조건과 함께 전체 건수·표시 기업을 동일 조건의 직접 조회 결과와 대조합니다.
검색의 기본 기간과 통화는 각각 당기와 KRW입니다. 필터와 추세의 생략은 해당 조건이 없음을 뜻합니다.
별도 결과 건수를 요청하지 않은 검색은 기본 페이지 크기 20개를 기대합니다.
상세는 요청한 기업·기간의 지표 값과 원본 근거를 확인합니다. 분석과 지정 지표 비교는 실제 인용 근거까지 대조합니다.
비교 기간과 대상은 질문에 적힌 순서로 확인합니다. 재질문과 비지원 응답에는 데이터 패널이 없어야 합니다.

## A. 단일 조건과 경계

| ID | 질문 | 기대 결과 |
|---|---|---|
| A01 | 영업 이익률이 7.25 퍼센트 미만인 곳만 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"lt","value":"7.25"}]}` |
| A02 | 부채 비율 82프로를 초과하는 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"gt","value":"82"}]}` |
| A03 | 순 이익률이 -3.5% 이하인 상장사를 검색해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"lte","value":"-3.5"}]}` |
| A04 | 유동 비율 137.5% 이상 기업만 보여줄래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"137.5"}]}` |
| A05 | ROE가 4.7퍼센트 초과인 기업을 걸러 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gt","value":"4.7"}]}` |
| A06 | 매출 증가율이 마이너스 8% 이하인 곳을 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"lte","value":"-8"}]}` |
| A07 | 부채비율이 정확히 39.70%로 표시되는 상장사만 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"gte","value":"39.695"},{"key":"debt_ratio","op":"lt","value":"39.705"}]}` |
| A08 | 영업이익률이 0프로보다 낮은 회사 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"lt","value":"0"}]}` |
| A09 | 순이익률이 12.75% 이상인 곳이 궁금해 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"12.75"}]}` |
| A10 | 유동비율이 225프로 미만에 해당하는 회사들을 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"lt","value":"225"}]}` |
| A11 | 전기 기준 부채비율 80.5퍼센트 이하인 상장사 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"80.5"}]}` |
| A12 | 전전기 영업이익률이 -1.25%를 초과하는 기업 목록 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"operating_margin","op":"gt","value":"-1.25"}]}` |
| A13 | ROE가 18.25% 이하인 기업들만 검색해볼래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"lte","value":"18.25"}]}` |
| A14 | 매출성장률 0.75% 미만인 상장 기업을 보여줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"lt","value":"0.75"}]}` |
| A15 | 순이익률 420.25% 이상인 회사가 있다면 목록으로 알려줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"420.25"}]}` |

## B. 복합 조건

| ID | 질문 | 기대 결과 |
|---|---|---|
| B01 | 영업이익률 8.5% 이상이면서 부채비율 75% 이하인 회사를 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gte","value":"8.5"},{"key":"debt_ratio","op":"lte","value":"75"}]}` |
| B02 | 유동 비율이 210프로를 넘고 ROE가 11.25프로 이상인 회사만 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gt","value":"210"},{"key":"roe","op":"gte","value":"11.25"}]}` |
| B03 | 순이익률 2.5% 초과, 매출증가율 12.25% 이상을 모두 만족하는 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gt","value":"2.5"},{"key":"revenue_growth","op":"gte","value":"12.25"}]}` |
| B04 | 부채비율이 30.5% 이상이고 65.25% 미만인 상장사 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"gte","value":"30.5"},{"key":"debt_ratio","op":"lt","value":"65.25"}]}` |
| B05 | 전기 부채비율 48% 이하 및 유동비율 120% 초과로 검색해 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"48"},{"key":"current_ratio","op":"gt","value":"120"}]}` |
| B06 | 매출증가율 0% 초과에 영업이익률 3.75% 미만인 회사만 봐 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"gt","value":"0"},{"key":"operating_margin","op":"lt","value":"3.75"}]}` |
| B07 | ROE 5.5프로 이상과 순이익률 6.25프로 이상을 같이 적용해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"5.5"},{"key":"net_margin","op":"gte","value":"6.25"}]}` |
| B08 | 부채비율 20.5% 이상 90.5% 이하 범위에서 영업이익률 5.75% 초과인 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"gte","value":"20.5"},{"key":"debt_ratio","op":"lte","value":"90.5"},{"key":"operating_margin","op":"gt","value":"5.75"}]}` |
| B09 | 전전기 유동비율 142.5% 이상, 부채비율 66.5% 미만인 곳 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"142.5"},{"key":"debt_ratio","op":"lt","value":"66.5"}]}` |
| B10 | 영업이익률 -6% 이하이고 순이익률 -8.25% 이하인 곳을 한 번에 보여줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"lte","value":"-6"},{"key":"net_margin","op":"lte","value":"-8.25"}]}` |
| B11 | 유동비율 155퍼센트 이상이고 매출성장률 14.5퍼센트 초과인 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"155"},{"key":"revenue_growth","op":"gt","value":"14.5"}]}` |
| B12 | 순이익률 6.75% 이상이고 ROE 20%를 초과하며 부채비율 50% 미만인 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"6.75"},{"key":"roe","op":"gt","value":"20"},{"key":"debt_ratio","op":"lt","value":"50"}]}` |
| B13 | 부채비율 91% 초과지만 유동비율도 240% 초과인 상장사만 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"gt","value":"91"},{"key":"current_ratio","op":"gt","value":"240"}]}` |
| B14 | 매출증가율 -14% 이하에 ROE 3.5% 이상을 겹쳐서 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"lte","value":"-14"},{"key":"roe","op":"gte","value":"3.5"}]}` |
| B15 | 영업이익률 15% 이상, 순이익률 10.25% 이상, 유동비율 115% 이상을 충족하는 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"operating_margin","op":"gte","value":"15"},{"key":"net_margin","op":"gte","value":"10.25"},{"key":"current_ratio","op":"gte","value":"115"}]}` |

## C. 정렬과 건수

| ID | 질문 | 기대 결과 |
|---|---|---|
| C01 | 유동비율이 낮은 순서로 하위 7개 기업 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"current_ratio","direction":"asc"},"page_size":7}` |
| C02 | 전기 매출액 상위 13개 기업을 알려 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","sort":{"key":"revenue","direction":"desc"},"page_size":13}` |
| C03 | 영업이익률 상위 4개를 높은 순서로 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"operating_margin","direction":"desc"},"page_size":4}` |
| C04 | 부채비율 65% 이하인 회사 중 ROE 상위 11개 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"65"}],"sort":{"key":"roe","direction":"desc"},"page_size":11}` |
| C05 | 전전기 자산총계 상위 6곳만 목록으로 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","sort":{"key":"assets","direction":"desc"},"page_size":6}` |
| C06 | 순이익률이 낮은 기업 하위 14개를 추려 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"net_margin","direction":"asc"},"page_size":14}` |
| C07 | 당기 영업이익 상위 2곳을 찾아 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"operating_income","direction":"desc"},"page_size":2}` |
| C08 | 유동비율 110% 이상인 곳에서 매출증가율 상위 8개만 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"110"}],"sort":{"key":"revenue_growth","direction":"desc"},"page_size":8}` |
| C09 | 부채비율 낮은 순으로 12개만 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"debt_ratio","direction":"asc"},"page_size":12}` |
| C10 | ROE가 높은 회사 TOP 9를 목록으로 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"roe","direction":"desc"},"page_size":9}` |
| C11 | 전기 자본총계 상위 5개 회사를 골라 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","sort":{"key":"equity","direction":"desc"},"page_size":5}` |
| C12 | 순이익률 3.25% 이상인 기업 중 매출액 상위 7곳을 보여줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"3.25"}],"sort":{"key":"revenue","direction":"desc"},"page_size":7}` |
| C13 | 전전기 영업이익 낮은 순서로 하위 3곳 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","sort":{"key":"operating_income","direction":"asc"},"page_size":3}` |
| C14 | 매출증가율 상위 1개 기업을 알려 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"revenue_growth","direction":"desc"},"page_size":1}` |
| C15 | 영업활동현금흐름 상위 16곳을 큰 순서로 정리해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","sort":{"key":"operating_cash_flow","direction":"desc"},"page_size":16}` |

## D. 3기 추세

| ID | 질문 | 기대 결과 |
|---|---|---|
| D01 | 매출이 최근 3기 연속 증가한 회사를 추려 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"}]}` |
| D02 | 최근 3개 기수 동안 영업이익이 계속 하락한 곳을 찾아 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"decreasing"}]}` |
| D03 | 전전기부터 당기까지 매출액이 계속 줄어든 곳만 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"decreasing"}]}` |
| D04 | 영업이익이 3기 연속해서 오른 기업 목록을 보여 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"increasing"}]}` |
| D05 | 3기 연속 매출 증가와 영업이익 증가를 동시에 만족하는 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"},{"key":"operating_income","direction":"increasing"}]}` |
| D06 | 매출이 최근 3기 연속 하락하고 영업이익은 3기 연속 증가한 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"decreasing"},{"key":"operating_income","direction":"increasing"}]}` |
| D07 | 영업이익 3기 연속 감소 기업 중 현재 부채비율 81% 이하인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lte","value":"81"}],"trends":[{"key":"operating_income","direction":"decreasing"}]}` |
| D08 | 매출액이 3기 연속 증가했고 유동비율이 175.25% 이상인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"175.25"}],"trends":[{"key":"revenue","direction":"increasing"}]}` |
| D09 | 최근 3년 동안 매출액과 영업이익 둘 다 계속 감소한 상장사 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"decreasing"},{"key":"operating_income","direction":"decreasing"}]}` |
| D10 | 매출은 3기 연속 늘고 영업이익은 3기 연속 줄어든 회사를 골라 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"},{"key":"operating_income","direction":"decreasing"}]}` |
| D11 | 3기 연속 영업이익이 증가한 곳 중 순이익률 4.25% 이상 기업 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"4.25"}],"trends":[{"key":"operating_income","direction":"increasing"}]}` |
| D12 | 매출 3기 연속 감소 그리고 ROE 0% 이상인 기업 조회 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"0"}],"trends":[{"key":"revenue","direction":"decreasing"}]}` |
| D13 | 최근 3기 매출액 우상향인 기업 가운데 부채비율 60프로 미만인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"60"}],"trends":[{"key":"revenue","direction":"increasing"}]}` |
| D14 | 영업이익이 3기 내내 줄어든 기업 중 유동비율 85% 이상인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"current_ratio","op":"gte","value":"85"}],"trends":[{"key":"operating_income","direction":"decreasing"}]}` |
| D15 | 당기까지 3기 연속 영업이익 늘어난 회사 목록만 부탁해 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"increasing"}]}` |

## E. 통화와 기간

| ID | 질문 | 기대 결과 |
|---|---|---|
| E01 | 달러 표시 기업 중 부채비율 78% 이하를 보여줘 | `{"label":"SEARCH/OK","period":"current","currency":"USD","filters":[{"key":"debt_ratio","op":"lte","value":"78"}]}` |
| E02 | 엔화 표시 기업의 유동비율 80% 이상을 찾아줘 | `{"label":"SEARCH/OK","period":"current","currency":"JPY","filters":[{"key":"current_ratio","op":"gte","value":"80"}]}` |
| E03 | 위안화 표시 기업에서 ROE가 3.25% 초과인 상장사만 | `{"label":"SEARCH/OK","period":"current","currency":"CNY","filters":[{"key":"roe","op":"gt","value":"3.25"}]}` |
| E04 | 미국 달러 기준 매출액 상위 5개 회사를 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"USD","sort":{"key":"revenue","direction":"desc"},"page_size":5}` |
| E05 | 원화 기업만 대상으로 순이익률 9.5% 이상을 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"net_margin","op":"gte","value":"9.5"}]}` |
| E06 | 전기 USD 기업 중 영업이익률 2.75% 이상인 곳 목록 | `{"label":"SEARCH/OK","period":"previous","currency":"USD","filters":[{"key":"operating_margin","op":"gte","value":"2.75"}]}` |
| E07 | 전전기 JPY 기업 중 부채비율 120% 미만인 곳 | `{"label":"SEARCH/OK","period":"two_back","currency":"JPY","filters":[{"key":"debt_ratio","op":"lt","value":"120"}]}` |
| E08 | CNY 기준으로 매출액 상위 3개 회사를 골라줘 | `{"label":"SEARCH/OK","period":"current","currency":"CNY","sort":{"key":"revenue","direction":"desc"},"page_size":3}` |
| E09 | 엔화 기준 영업이익 상위 2개를 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"JPY","sort":{"key":"operating_income","direction":"desc"},"page_size":2}` |
| E10 | 원화 기업 중 전전기의 ROE 7.25% 이하인 곳만 찾아 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"KRW","filters":[{"key":"roe","op":"lte","value":"7.25"}]}` |
| E11 | 전기 위안화 결산사 중 유동비율 88.5% 초과인 기업 | `{"label":"SEARCH/OK","period":"previous","currency":"CNY","filters":[{"key":"current_ratio","op":"gt","value":"88.5"}]}` |
| E12 | USD 표시 기업에서 순이익률 0% 초과인 곳만 검색해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"USD","filters":[{"key":"net_margin","op":"gt","value":"0"}]}` |
| E13 | JPY 표시 기업 중에서 부채비율 낮은 순 하위 4개 골라 줘 | `{"label":"SEARCH/OK","period":"current","currency":"JPY","sort":{"key":"debt_ratio","direction":"asc"},"page_size":4}` |
| E14 | 전기 원화 기업의 매출증가율 상위 6개를 알려 줘 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","sort":{"key":"revenue_growth","direction":"desc"},"page_size":6}` |
| E15 | 위안화와 엔화 기업을 한 번에 검색해 줘 | `{"label":"NEED_CLARIFICATION"}` |

## F. 기업 식별과 상세

| ID | 질문 | 기대 결과 |
|---|---|---|
| F01 | 현대차의 전기 매출액 수치만 알려 줘 | `{"label":"DETAIL/OK","stocks":["005380"],"period":"previous","metric":"revenue"}` |
| F02 | 현대차증권의 당기 자산총계를 확인해 줘 | `{"label":"DETAIL/OK","stocks":["001500"],"period":"current","metric":"assets"}` |
| F03 | 삼전 전전기 영업이익 값이 궁금해 | `{"label":"DETAIL/OK","stocks":["005930"],"period":"two_back","metric":"operating_income"}` |
| F04 | 엘지전자 전기 유동자산을 보여 줘 | `{"label":"DETAIL/OK","stocks":["066570"],"period":"previous","metric":"current_assets"}` |
| F05 | 한국가스공사 전전기 영업활동현금흐름 알려 줄래 | `{"label":"DETAIL/OK","stocks":["036460"],"period":"two_back","metric":"operating_cash_flow"}` |
| F06 | 기아차 당기 영업이익률 조회해 줘 | `{"label":"DETAIL/OK","stocks":["000270"],"period":"current","metric":"operating_margin"}` |
| F07 | 하이닉스 전기 자산총계 얼마야 | `{"label":"DETAIL/OK","stocks":["000660"],"period":"previous","metric":"assets"}` |
| F08 | 한전 당기 부채총계 알려 줘 | `{"label":"DETAIL/OK","stocks":["015760"],"period":"current","metric":"liabilities"}` |
| F09 | 035420 전전기 매출액 값을 조회해 줘 | `{"label":"DETAIL/OK","stocks":["035420"],"period":"two_back","metric":"revenue"}` |
| F10 | 포스코홀딩스의 전기 자본총계를 보여 줄래 | `{"label":"DETAIL/OK","stocks":["005490"],"period":"previous","metric":"equity"}` |
| F11 | 종목코드 051910의 당기 유동비율 수치는 얼마야 | `{"label":"DETAIL/OK","stocks":["051910"],"period":"current","metric":"current_ratio"}` |
| F12 | 한국가스공사의 전전기 매출액을 확인해 줘 | `{"label":"DETAIL/OK","stocks":["036460"],"period":"two_back","metric":"revenue"}` |
| F13 | 카카오뱅크 자산총계는 전기에 얼마였어 | `{"label":"DETAIL/OK","stocks":["323410"],"period":"previous","metric":"assets"}` |
| F14 | 003000 전기 부채비율 값만 알려 줘 | `{"label":"DETAIL/OK","stocks":["003000"],"period":"previous","metric":"debt_ratio"}` |
| F15 | 현대모비스의 전전기 영업이익률 수치가 궁금해 | `{"label":"DETAIL/OK","stocks":["012330"],"period":"two_back","metric":"operating_margin"}` |

## G. 분석과 근거

| ID | 질문 | 기대 결과 |
|---|---|---|
| G01 | 삼성전자 전전기 매출액을 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["005930"],"period":"two_back","report_metrics":["revenue"]}` |
| G02 | 현대자동차 당기 영업이익률을 근거 포함해서 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["005380"],"period":"current","report_metrics":["operating_margin"]}` |
| G03 | SK하이닉스 전기 영업활동현금흐름 근거를 들어 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["000660"],"period":"previous","report_metrics":["operating_cash_flow"]}` |
| G04 | 한국가스공사 전전기 유동비율을 재무제표 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["036460"],"period":"two_back","report_metrics":["current_ratio"]}` |
| G05 | 기아 당기 ROE 근거 분석 부탁해 | `{"label":"ANALYZE/OK","stocks":["000270"],"period":"current","report_metrics":["roe"]}` |
| G06 | 한국전력의 전기 부채비율을 근거와 같이 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["015760"],"period":"previous","report_metrics":["debt_ratio"]}` |
| G07 | LG전자 전전기 영업이익을 분석하고 출처도 알려 줘 | `{"label":"ANALYZE/OK","stocks":["066570"],"period":"two_back","report_metrics":["operating_income"]}` |
| G08 | NAVER 당기 순이익률을 근거로 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["035420"],"period":"current","report_metrics":["net_margin"]}` |
| G09 | 카카오 전기 유동자산을 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["035720"],"period":"previous","report_metrics":["current_assets"]}` |
| G10 | 포스코홀딩스 전전기 자산총계를 분석하고 근거를 보여줘 | `{"label":"ANALYZE/OK","stocks":["005490"],"period":"two_back","report_metrics":["assets"]}` |
| G11 | LG화학 당기 순이익률 근거 포함 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["051910"],"period":"current","report_metrics":["net_margin"]}` |
| G12 | 한국가스공사 전기 매출액을 근거 있는 분석으로 보여 줘 | `{"label":"ANALYZE/OK","stocks":["036460"],"period":"previous","report_metrics":["revenue"]}` |
| G13 | 현대모비스 전전기 영업이익률 근거와 분석 부탁해 | `{"label":"ANALYZE/OK","stocks":["012330"],"period":"two_back","report_metrics":["operating_margin"]}` |
| G14 | 대한항공 당기 유동비율만 근거와 같이 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["003490"],"period":"current","report_metrics":["current_ratio"]}` |
| G15 | KT 전기 부채총계를 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["030200"],"period":"previous","report_metrics":["liabilities"]}` |

## H. 기업 간 비교

| ID | 질문 | 기대 결과 |
|---|---|---|
| H01 | 삼전과 현대차의 당기 매출액 차이를 비교해 줘 | `{"label":"COMPARE/OK","stocks":["005930","005380"],"period":"current","report_metrics":["revenue"]}` |
| H02 | 엘지전자와 기아의 전기 부채비율을 비교 분석해 줘 | `{"label":"COMPARE/OK","stocks":["066570","000270"],"period":"previous","report_metrics":["debt_ratio"]}` |
| H03 | 전전기 삼성전자와 한국가스공사 영업이익률 비교해 줘 | `{"label":"COMPARE/OK","stocks":["005930","036460"],"period":"two_back","report_metrics":["operating_margin"]}` |
| H04 | SK하이닉스, 현대차, 기아를 당기 기준으로 비교해 줘 | `{"label":"COMPARE/OK","stocks":["000660","005380","000270"],"period":"current"}` |
| H05 | 삼성전자와 현대차증권의 전기 자산총계 비교 | `{"label":"COMPARE/OK","stocks":["005930","001500"],"period":"previous","report_metrics":["assets"]}` |
| H06 | NAVER와 카카오의 전전기 유동비율을 근거와 함께 비교해 줘 | `{"label":"COMPARE/OK","stocks":["035420","035720"],"period":"two_back","report_metrics":["current_ratio"]}` |
| H07 | 한국전력, 한국가스공사, 대한항공의 당기 재무제표 비교 | `{"label":"COMPARE/OK","stocks":["015760","036460","003490"],"period":"current"}` |
| H08 | 포스코홀딩스와 LG화학의 전기 영업이익을 비교해 줘 | `{"label":"COMPARE/OK","stocks":["005490","051910"],"period":"previous","report_metrics":["operating_income"]}` |
| H09 | 005380과 000270 전전기 재무 상태를 비교해 줘 | `{"label":"COMPARE/OK","stocks":["005380","000270"],"period":"two_back"}` |
| H10 | 현대차와 현대차증권의 당기 자산총계를 나란히 비교해 줘 | `{"label":"COMPARE/OK","stocks":["005380","001500"],"period":"current","report_metrics":["assets"]}` |
| H11 | 전기 크래프톤과 넷마블의 순이익률을 비교해 줘 | `{"label":"COMPARE/OK","stocks":["259960","251270"],"period":"previous","report_metrics":["net_margin"]}` |
| H12 | 당기 삼성전기, 삼성전자, 삼성SDI를 매출액으로 비교해 줘 | `{"label":"COMPARE/OK","stocks":["009150","005930","006400"],"period":"current","report_metrics":["revenue"]}` |
| H13 | 엘지화학, 엘지전자, 삼성전자의 전전기 재무 비교 | `{"label":"COMPARE/OK","stocks":["051910","066570","005930"],"period":"two_back"}` |
| H14 | SK하이닉스와 SK텔레콤 전기 영업활동현금흐름 비교 | `{"label":"COMPARE/OK","stocks":["000660","017670"],"period":"previous","report_metrics":["operating_cash_flow"]}` |
| H15 | 한국가스공사와 현대모비스의 전전기 유동비율을 비교해 줘 | `{"label":"COMPARE/OK","stocks":["036460","012330"],"period":"two_back","report_metrics":["current_ratio"]}` |

## I. 모호함과 제한

| ID | 질문 | 기대 결과 |
|---|---|---|
| I01 | 삼성 쪽 회사의 전전기 자산총계를 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I02 | LG 계열 중 하나 재무 상세로 열어 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I03 | 현대 쪽 상장사 전기 영업이익률을 조회해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I04 | 종목코드 999999의 전전기 매출을 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I05 | 어디인지는 나중에 말할게 지금 재무제표 상세 열어 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I06 | 앞에서 봤던 기업의 부채비율을 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I07 | 영업이익률 8.25% 이상 또는 ROE 12% 초과인 곳 보여 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I08 | 최근 4기 연속 매출이 하락한 기업을 추려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I09 | 매출액 상위 0개 기업 검색해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I10 | 부채비율 낮은 순으로 하위 101개 기업을 골라줘 | `{"label":"NEED_CLARIFICATION"}` |
| I11 | ROE 상위 2.25개 기업을 보여 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I12 | 삼성전자하고 비교해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I13 | 삼성전자, 현대차, 기아, NAVER, 카카오, SK하이닉스를 비교해 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I14 | 작년 삼성전자 영업이익률을 알려 줘 | `{"label":"NEED_CLARIFICATION"}` |
| I15 | 전기 기준으로 두 조건 다 적용해서 기업을 찾아 줘 | `{"label":"NEED_CLARIFICATION"}` |

## J. 범위 밖 요청

| ID | 질문 | 기대 결과 |
|---|---|---|
| J01 | 현대차 오늘 장 마감 주가와 거래량 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J02 | 기아의 이번 주 평균 시세를 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J03 | 한국가스공사의 시가총액 순위를 보여 줘 | `{"label":"UNSUPPORTED"}` |
| J04 | 삼성전자의 12개월 목표주가를 계산해 줘 | `{"label":"UNSUPPORTED"}` |
| J05 | 코웨이 배당수익률이 얼마나 되는지 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J06 | NAVER의 당일 PER을 찾아 줘 | `{"label":"UNSUPPORTED"}` |
| J07 | LG전자의 실시간 PBR 조회해 줘 | `{"label":"UNSUPPORTED"}` |
| J08 | 현대모비스 매수 추천 여부를 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J09 | SK텔레콤 매도 추천을 해 줘 | `{"label":"UNSUPPORTED"}` |
| J10 | 다음 달 배당주 추천 목록을 써 줘 | `{"label":"UNSUPPORTED"}` |
| J11 | 대한항공의 EPS를 조회해 줘 | `{"label":"UNSUPPORTED"}` |
| J12 | 넷마블의 52주 최고가를 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J13 | 현대건설에 관한 오늘 공시 알림을 구독할 수 있어 | `{"label":"UNSUPPORTED"}` |
| J14 | 부광약품의 외국인 보유율을 알려 줘 | `{"label":"UNSUPPORTED"}` |
| J15 | 셀트리온 투자 추천 등급을 매겨 줘 | `{"label":"UNSUPPORTED"}` |
