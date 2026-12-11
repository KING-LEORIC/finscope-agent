# T07 실제 LLM Agent 평가 결과

[사전 평가표](agent-live-t07-cases.md) · [재실행 스크립트](../../../backend/scripts/verify_agent_live.py)

## 실행 결과

- 2026-12-11 `dev` / `4fb3999`로 실행했습니다. 로컬 DART SQLite 데이터와 KRX 2026-12-10 상장 스냅샷 2,600개 기업을 사용했습니다.
- 모든 요청은 빈 문맥으로 FastAPI `POST /api/v1/agent/query`에 넣었습니다. 모델 활성화 상태에서 실제 경로를 기록했습니다. 계획 LLM 7회, 보고서 LLM 4회 모두 응답 모델은 `gpt-6-luna`였습니다.
- HTTP는 26건 모두 200이었고, 기대 상태·조회 조건·도구·근거 기준을 모두 충족한 문항은 **17/26**입니다. 인용 및 지표 근거는 문항별 중복 제거 기준 519개를 SQLite 원본 행과 대조했으며, 확인한 ID의 원본 행 누락은 없었습니다. 잘못된 조건으로 검색한 문항은 근거 ID가 유효해도 미충족으로 분류했습니다.
- 분석 보고서는 `llm` 2건, `fallback` 2건입니다. H-G16과 H-G18은 공급자 호출이 완료됐고 최종 대체 응답에 요청 지표 근거가 있었습니다. 이번 기록만으로 보고서 검증에서 대체된 세부 사유까지는 확인할 수 없습니다.

| 계획 경로 | 실행 | 충족 | 미충족 |
|---|---:|---:|---:|
| 규칙 `rule` | 17 | 12 | 5 |
| 지원 범위 사전 검사 `guard` | 2 | 2 | 0 |
| 실제 LLM `llm` | 7 | 3 | 4 |
| 합계 | 26 | 17 | 9 |

## Q-482 영어 질의의 0건 재현

`Show companies with debt ratio under 50 percent`의 기대 조건은 당기 원화 기업의 `debt_ratio < 50`입니다. 실제 LLM 계획은 `query="debt ratio under 50 percent"`, `debt_ratio < 0.5`를 넘겼습니다. `query`는 기업명·코드 조회 조건이고, 비율 필터는 퍼센트 숫자 단위여서 `50 percent`는 `50`입니다. 두 필드 모두 잘못 적용된 상태에서 `SEARCH/OK`, 0건을 반환했습니다.

| SQLite 직접 조회의 기업명·코드 검색어 | 부채비율 조건 | 전체 결과 |
|---|---|---:|
| `debt ratio under 50 percent` | `< 0.5%` | 0건 |
| `debt ratio under 50 percent` | `< 50%` | 0건 |
| 빈 문자열 | `< 0.5%` | 1건 |
| 빈 문자열 | `< 50%` | **1,061건** |

계획기 쪽에서 검색어에는 실제 기업명·코드만 넣고, `%` 및 `percent` 입력은 명시된 퍼센트 크기로 변환하는 처리가 필요합니다. 영어 문장과 같은 의미의 한국어 요청을 대조할 때 연산자도 `lt`로 유지해야 합니다.

## 문항별 결과

근거 수가 `—`인 행은 요청에 맞는 검증 대상 근거가 없음을 뜻합니다. 검색 건수는 API가 반환한 전체 건수입니다.

| ID | 계획 경로 | 실제 상태 | 도구 | 보고서 | 검색 건수 | 근거 수 | 시간(초) | 판정 |
|---|---|---|---|---|---:|---:|---:|---|
| H-A16 | rule | SEARCH/OK | search | — | 905 | 40 | 0.028 | 충족 |
| H-A19 | rule | NEED_CLARIFICATION | — | — | — | — | 0.002 | 표시값 기준 ROE 구간 검색을 되물음 |
| H-B17 | rule | SEARCH/OK | search | — | 162 | 81 | 0.018 | 충족 |
| H-B18 | rule | SEARCH/OK | search | — | 100 | 80 | 0.018 | 충족 |
| H-C22 | rule | SEARCH/OK | search | — | 997 | 50 | 0.019 | 충족 |
| H-D16 | rule | SEARCH/OK | search | — | 50 | 120 | 0.023 | 충족 |
| H-D24 | rule | SEARCH/OK | search | — | 654 | 120 | 0.026 | 영업이익 증가만 적용하고 매출 증가 조건 누락 |
| H-E19 | rule | SEARCH/OK | search | — | 12 | 6 | 0.004 | 충족 |
| H-E24 | rule | SEARCH/OK | search | — | 12 | — | 0.005 | EUR와 USD 중 USD만 적용하고 정상 응답 |
| H-F16 | rule | DETAIL/OK | detail, analyze | llm | — | 1 | 1.798 | 전기 자본총계와 근거는 일치, 예상 외 분석 도구 호출 |
| H-F20 | rule | SEARCH/OK | search | — | 560 | — | 0.025 | 대한항공 전전기 상세를 전체 기업의 영업이익 감소 검색으로 변경 |
| H-G16 | rule | ANALYZE/OK | analyze | fallback | — | 1 | 3.050 | 충족 |
| H-G18 | rule | ANALYZE/OK | analyze | fallback | — | 2 | 3.588 | 충족 |
| H-H16 | rule | COMPARE/OK | compare, analyze | llm | — | 2 | 1.561 | 충족 |
| H-H20 | rule | COMPARE/OK | compare | — | — | 6 | 0.010 | 충족 |
| H-H23 | rule | COMPARE/OK | compare | — | — | 10 | 0.012 | 충족 |
| H-I23 | rule | NEED_CLARIFICATION | — | — | — | — | 0.002 | 충족 |
| H-J16 | guard | UNSUPPORTED | — | — | — | — | 0.002 | 충족 |
| H-J21 | guard | UNSUPPORTED | — | — | — | — | 0.001 | 충족 |
| Q-396 | llm | NEED_CLARIFICATION | — | — | — | — | 2.175 | 충족 |
| Q-397 | llm | NEED_CLARIFICATION | — | — | — | — | 2.691 | 충족 |
| Q-399 | llm | SEARCH/OK | search | — | 0 | — | 2.286 | 모호한 성장 기준을 되묻지 않고 문구를 기업명 검색 조건으로 사용 |
| Q-403 | llm | NEED_CLARIFICATION | — | — | — | — | 1.797 | 충족 |
| Q-406 | llm | SEARCH/OK | search | — | 0 | — | 4.195 | 모호한 건전성 기준을 되묻지 않고 문구를 기업명 검색 조건으로 사용 |
| Q-478 | llm | UNSUPPORTED | — | — | — | — | 1.594 | 기대한 재질문과 상태 불일치, 데이터 노출 없음 |
| Q-482 | llm | SEARCH/OK | search | — | 0 | — | 2.226 | 검색어·퍼센트 변환 오류, 직접 조회 1,061건 |

## 재실행

`backend/.env`에 모델과 키를 설정하고 로컬 SQLite 스냅샷을 준비한 뒤 `backend`에서 실행합니다. 실행기는 운영 Agent 구성에 같은 모델을 주입하고, KRX 갱신 없이 로컬 스냅샷을 조회합니다. 개별 계획·도구·근거 검증과 실패 사유는 JSON에 기록되며 미충족이 있으면 종료 코드는 1입니다.

```bash
./.venv/Scripts/python.exe -m scripts.verify_agent_live --output t07-live-results.json
```

이 결과는 선별한 26개 질문의 한 번 실행 결과입니다. 이번에 실제 LLM 계획에 도달한 문항은 모호한 질문과 영어 검색에 집중돼 있습니다. 상세·비교의 LLM 보고서는 실행했으며, 해당 문항들의 계획은 규칙 경로였습니다. 연속 질문과 브라우저 UI는 이번 평가에서 사용하지 않았습니다.
