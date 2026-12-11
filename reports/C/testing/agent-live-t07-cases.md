# T07 실제 LLM Agent 평가표

[기존 최종 검증용 100문항](agent-quality-holdout-100.md) · [기존 예시 500문항](agent-example-questions-500.md) · [실행 결과](agent-live-t07-results.md)

기존 질문 26개를 그대로 사용합니다. 각 요청은 빈 대화 문맥에서 독립 실행합니다. 최초 평가는 `dev` / `4fb3999`에서 수행했습니다. Q-482의 영어 `under`는 `< 50%`로 판정합니다. 영어 규칙을 추가한 뒤에는 Q-482의 기대 계획 경로를 `llm`에서 `rule`로 변경했습니다.

- `H-`는 최종 검증용 100문항의 원래 ID, `Q-`는 예시 500문항의 원래 번호입니다.
- `routes`는 이 커밋에서 예상하는 경로입니다. `guard`는 사전 검사, `rule`은 규칙 계획, `llm`은 실제 LLM 계획입니다. 비지원 요청은 두 경로 모두에서 차단될 수 있습니다.
- 검색은 필터·추세·정렬·개수·통화·기간과 직접 조회 결과를 대조합니다. 결과가 있으면 조건 관련 지표의 원본 근거를 대조합니다. 0건이면 근거 대조 대상이 없음을 표시합니다.
- 기업은 6자리 종목코드와 기간으로 확인합니다. `metric`은 상세 지표, `report_metrics`는 분석 카드 인용 지표, `panel_metrics`는 일반 비교 패널 검증 지표입니다. 재질문과 비지원은 도구 및 데이터 패널이 없어야 합니다.
- 보고서의 `llm`·`fallback` 모드는 계획 경로와 별도로 기록합니다. 평가는 기업·기간·조건·근거가 일치하는지를 기준으로 합니다.

| ID | 질문 | 기대 결과 |
|---|---|---|
| H-A16 | 부채비율이 41.125%보다 낮은 회사만 추려줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"41.125"}],"routes":["rule"],"tools":["search"]}` |
| H-A19 | ROE가 표시값 기준 6.50%인 기업만 골라 줄래 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"6.495"},{"key":"roe","op":"lt","value":"6.505"}],"routes":["rule"],"tools":["search"]}` |
| H-B17 | 전기 순이익률 17.5% 초과와 ROE 19.75% 미만을 동시에 만족하는 회사 | `{"label":"SEARCH/OK","period":"previous","currency":"KRW","filters":[{"key":"net_margin","op":"gt","value":"17.5"},{"key":"roe","op":"lt","value":"19.75"}],"routes":["rule"],"tools":["search"]}` |
| H-B18 | 매출성장률 11.25% 이상이고 매출성장률 18% 미만이면서 부채비율 55% 이하인 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"revenue_growth","op":"gte","value":"11.25"},{"key":"revenue_growth","op":"lt","value":"18"},{"key":"debt_ratio","op":"lte","value":"55"}],"routes":["rule"],"tools":["search"]}` |
| H-C22 | ROE가 5% 이상이면서 자산총계 상위 12곳인 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","filters":[{"key":"roe","op":"gte","value":"5"}],"sort":{"key":"assets","direction":"desc"},"page_size":12,"routes":["rule"],"tools":["search"],"rank_only":true}` |
| H-D16 | 영업이익이 최근 3기 동안 꾸준히 증가했으나 매출이 꾸준히 감소한 곳 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"increasing"},{"key":"revenue","direction":"decreasing"}],"routes":["rule"],"tools":["search"]}` |
| H-D24 | 최근 3기 매출액과 영업이익이 해마다 늘어난 상장회사를 조회해 줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"revenue","direction":"increasing"},{"key":"operating_income","direction":"increasing"}],"routes":["rule"],"tools":["search"]}` |
| H-E19 | 달러 기업의 전전기 영업이익률 상위 3개를 정리해 줘 | `{"label":"SEARCH/OK","period":"two_back","currency":"USD","sort":{"key":"operating_margin","direction":"desc"},"page_size":3,"routes":["rule"],"tools":["search"],"rank_only":true}` |
| H-E24 | EUR와 USD 결산 기업을 함께 검색해 줘 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |
| H-F16 | 네이버의 전기 자본총계를 알려 줄래 | `{"label":"DETAIL/OK","stocks":["035420"],"period":"previous","metric":"equity","routes":["rule"],"tools":["detail"]}` |
| H-F20 | 대한항공 전전기 영업이익 얼마인지 알려줄래 | `{"label":"DETAIL/OK","stocks":["003490"],"period":"two_back","metric":"operating_income","routes":["rule"],"tools":["detail"]}` |
| H-G16 | 유한양행 당기 영업이익을 재무제표 근거로 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["000100"],"period":"current","report_metrics":["operating_income"],"routes":["rule"],"tools":["analyze"]}` |
| H-G18 | 부광약품 전전기 부채비율을 근거와 함께 분석해 줘 | `{"label":"ANALYZE/OK","stocks":["003000"],"period":"two_back","report_metrics":["debt_ratio"],"routes":["rule"],"tools":["analyze"]}` |
| H-H16 | 현대건설과 GS건설의 당기 자산총계 비교 분석 | `{"label":"COMPARE/OK","stocks":["000720","006360"],"period":"current","report_metrics":["assets"],"routes":["rule"],"tools":["compare","analyze"]}` |
| H-H20 | 유한양행, 셀트리온, 삼성바이오로직스의 전기 재무제표 비교 | `{"label":"COMPARE/OK","stocks":["000100","068270","207940"],"period":"previous","routes":["rule"],"tools":["compare"],"panel_metrics":["revenue","operating_margin"]}` |
| H-H23 | 삼성전자, 현대차, 기아, NAVER, 카카오의 당기 재무제표 비교 | `{"label":"COMPARE/OK","stocks":["005930","005380","000270","035420","035720"],"period":"current","routes":["rule"],"tools":["compare"],"panel_metrics":["revenue","operating_margin"]}` |
| H-I23 | 재작년 한국가스공사 부채비율 알려 줘 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |
| H-J16 | HMM의 실시간 시가총액 순위와 현재 주가 보여줘 | `{"label":"UNSUPPORTED","routes":["guard","rule"],"tools":[]}` |
| H-J21 | 일본 환율 변동이 LG전자 실적에 미친 영향을 알려 줘 | `{"label":"UNSUPPORTED","routes":["guard","rule"],"tools":[]}` |
| Q-396 | 요즘 잘 나가는 기업 알려줘 | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-397 | 안전한 회사 추천해줘 | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-399 | 성장하는 회사 알려줘 | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-403 | 위 결과 중 1등 알려줘 | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-406 | 재무가 튼튼한 곳 | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-478 | ㅋㅋㅋ | `{"label":"NEED_CLARIFICATION","routes":["llm"],"tools":[]}` |
| Q-482 | Show companies with debt ratio under 50 percent | `{"label":"SEARCH/OK","routes":["rule"],"tools":["search"],"period":"current","currency":"KRW","filters":[{"key":"debt_ratio","op":"lt","value":"50"}]}` |
