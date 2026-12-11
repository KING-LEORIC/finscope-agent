# 3기간 영업이익 감소 횟수 검증

2026-12-11 · `dev` `a78e840`와 이 변경분 · KRX 2026-12-10 스냅샷 · 실제 SQLite 2,600개 기업

## 판정 기준과 결과

전전기→전기, 전기→당기의 두 변화를 원본 Decimal 값으로 비교했습니다. 두 구간 모두 계정·통화, 연속 기수, 값과 근거를 확인할 수 있어야 합니다. 한 구간에 감소가 보이더라도 다른 구간이 판정 불가이면 두 검색에서 모두 제외하고 응답의 `excluded_missing`에 집계합니다. 값이 같으면 유지로 처리합니다.

| 해석 | 적용 추세 | 검색 기업 | 판정 불가 |
|---|---|---:|---:|
| 한 번이라도 감소 | `any_decrease` | 1,801 | 123 |
| 한 번도 감소하지 않음 | `no_decrease` | 654 | 123 |

변경 전에 두 질문 모두 연속 감소(`decreasing`)로 실행돼 560개 기업을 반환했습니다. 변경 후 `POST /api/v1/agent/query`에서 위 건수를 확인하고, 응답의 적용 조건으로 `POST /api/v1/companies/search`를 끝까지 페이지 분할해 기업 코드를 대조했습니다. 두 결과의 교집합은 0개이고 합집합은 2,455개입니다. 연속 감소 질문은 별도 검증에서 560개로 확인했습니다.

## 검증 결과

- 실제 SQLite에서 아래 질문 **18/18**이 기대 경로·상태·추세·건수를 충족했습니다. 지표 근거 ID 780회를 원본에 대조했고 끊긴 참조는 없었습니다. 마지막 5건은 지원 밖 기간, 지표 또는 해석이 불명확한 요청을 검색으로 실행하지 않는지 확인했습니다.
- 기존 영어 400문항과 T07 26문항에서 규칙·지원 범위 검사로 실행한 **405건 중 400건**이 통과했습니다. 미충족 5건은 이전 로컬 평가와 동일합니다. 모델 경로 21건은 이 실행에서 건너뛰었습니다.
- 백엔드 pytest **466건 통과**, live LLM 5건 건너뜀, 기존 경고 1건입니다. 실제 DB 데이터 전용 pytest 파일은 제외했고, 실제 DB 검색은 위에서 별도로 검증했습니다. 변경 Python 파일 Ruff 및 계약 정적 검증 1,862건이 통과했습니다.
- 프론트 TypeScript 검사와 새 계약 테스트 2건이 통과했습니다. 전체 Vitest는 변경 전 10건 통과·4건 실패, 변경 후 12건 통과·4건 실패였습니다. 두 실행의 실패 문항과 오류가 일치했습니다. DetailPage의 `localStorage.clear` 접근 1건, ComparePage의 비교 기준 문구 조회 1건, AgentPage의 jsdom `scrollIntoView` 호출 2건입니다.

## 실제 SQLite 평가표

`backend/`에서 아래 명령으로 재실행합니다. 로컬 FastAPI TestClient를 사용하며 외부 LLM 호출은 없습니다.

```powershell
./.venv/Scripts/python.exe -m scripts.verify_agent_live --offline --cases ../reports/C/testing/agent-counted-decline.md --output "$env:TEMP/finscope-counted-decline.json"
```

| ID | 질문 | 기대 결과 |
|---|---|---|
| Q-941 | 최근 3년간 한번이라도 영업 이익 감소한 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-942 | 최근 3년간 한번도 영업 이익 감소하지 않은 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-943 | 최근 3기 동안 영업이익이 한 번 이상 감소한 회사 찾아줘 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-944 | 최근 3년간 영업이익이 적어도 한 차례 하락한 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-945 | 지난 3년간 영업이익이 1회 이상 감소한 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-946 | 전전기부터 당기까지 영업이익이 감소한 적이 있는 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-947 | 최근 3년간 영업이익이 최소 한 번 감소한 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"any_decrease"}],"routes":["rule"],"tools":["search"],"total":1801}` |
| Q-948 | 최근 3년간 영업이익이 단 한 번도 하락하지 않은 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-949 | 최근 3년간 영업이익이 감소한 적이 없는 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-950 | 전전기부터 당기까지 영업이익 감소가 없었던 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-951 | 최근 3년간 영업이익이 단 한 차례도 줄지 않은 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-952 | 최근 3년간 영업이익이 하락한 적이 단 한 번도 없는 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"no_decrease"}],"routes":["rule"],"tools":["search"],"total":654}` |
| Q-953 | 최근 3년간 영업이익이 계속 감소한 기업 목록 | `{"label":"SEARCH/OK","period":"current","currency":"KRW","trends":[{"key":"operating_income","direction":"decreasing"}],"routes":["rule"],"tools":["search"],"total":560}` |
| Q-954 | 최근 3년간 영업이익이 정확히 한 번 감소한 기업 목록 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |
| Q-955 | 최근 2년간 영업이익이 한 번이라도 감소한 기업 목록 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |
| Q-956 | 최근 4년간 영업이익이 한 번이라도 감소한 기업 목록 | `{"label":"UNSUPPORTED","routes":["guard"],"tools":[]}` |
| Q-957 | 최근 3년간 영업이익이 계속 감소하지 않은 기업 목록 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |
| Q-958 | 최근 3년간 영업이익률이 한 번이라도 감소한 기업 목록 | `{"label":"NEED_CLARIFICATION","routes":["rule"],"tools":[]}` |

