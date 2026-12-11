# Agent 영어 검색 및 T07 재검증

2026-12-11 · `dev` `c3e9692`와 이 변경분 · KRX 2026-12-10 스냅샷 · 2,600개 기업

[T07 평가표](agent-live-t07-cases.md) · [영어 평가표 82문항](agent-english-cases.md) · [변경 전 실제 LLM 결과](agent-live-t07-results.md) · [재실행 스크립트](../../../backend/scripts/verify_agent_live.py)

## 부채비율 50% 미만 재현

`Show companies with debt ratio under 50 percent`는 변경 전 실제 LLM 평가에서 `query="debt ratio under 50 percent"`와 `debt_ratio < 0.5`를 적용해 0건을 반환했습니다. 변경 후 규칙 경로는 `query=""`, `debt_ratio lt 50`, `current`, `KRW`를 적용해 **1,061건**을 반환했습니다. SQLite 직접 조회도 1,061건이었고, 응답 첫 페이지 20개 기업의 지표 근거 ID 40개를 SQLite 원본 행과 대조했습니다.

`percent`, `per cent`, `%`는 같은 퍼센트 숫자로 처리합니다. `under`는 `lt`, `at most`는 `lte`입니다. 영어 조건 검색은 질문 전체가 지원 형식과 일치할 때 규칙으로 실행합니다. 기업명이 없는 조건 검색의 `query`는 빈 문자열입니다. 영어 기업명이 있는 계획은 질문에 나온 별칭과 실제 기업 코드를 검사합니다. 영어 보고서에서도 명시된 지표의 근거 범위를 적용합니다.

## 실제 SQLite 검증

로컬 FastAPI의 `POST /api/v1/agent/query`에 요청하고, 기대 계획 경로, 상태, 도구, 연산자와 수치, 기간·통화, 정렬·표시 건수, 근거를 문항별로 대조했습니다. 아래 표는 실제 SQLite와 규칙·지원 범위 검사 경로로 확인한 결과입니다. 보고서가 필요한 규칙 경로에서는 규칙 기반 대체 응답을 사용했습니다. 외부 OpenAI 호출 요청은 승인되지 않아 모델이 필요한 문항은 실행하지 않았습니다.

| 평가 | 전체 | 실행 | 충족 | 미충족 | 실제 LLM 검증 대기 | 근거 ID 대조 횟수¹ |
|---|---:|---:|---:|---:|---:|---:|
| 기존 T07 | 26 | 20 | 15 | 5 | 6 | 559 |
| 영어 추가 | 82 | 67 | 66 | 1 | 15 | 2,089 |

¹ 문항 내부의 중복을 제거한 후 합산했습니다. Q-482와 EN-001은 같은 질문을 두 평가표에서 재확인하는 기준 문항입니다.

영어 67건에는 비율 조건, 복합 조건, 순위, 기간·통화, 확인 질문, 지원하지 않는 요청이 포함됩니다. 첫 실행 60/67에서 `per cent`를 기존 `PER` 차단 규칙이 잡는 6건을 발견했습니다. 이를 보완한 뒤 66/67로 개선됐습니다. 모델이 필요한 나머지 15건은 영어 기업 상세·비교·분석 문항 `EN-068`~`EN-082`입니다.

## 남은 문항

| 문항 | 관찰 결과 |
|---|---|
| EN-053 | 전전기 매출증가율 하위 3개를 요청했습니다. 전전기 이전의 기준 기간 값이 없어 매출증가율을 계산할 수 있었던 기업이 없었고, 정렬 결과에 근거가 없는 기업 3개가 표시됐습니다. |
| H-A19 | 표시값 기준 ROE `6.50%` 동등 조건에서 되물었습니다. |
| H-D24 | 요청한 추세와 적용한 추세가 달랐습니다. |
| H-E24 | 되물어야 할 요청에서 `SEARCH/OK`와 검색 패널을 반환했습니다. |
| H-F16 | 기대 도구 경로와 달리 `detail → analyze`를 실행했습니다. |
| H-F20 | 기업 상세·비교가 필요한 요청이 `SEARCH/OK`로 처리됐습니다. |

실제 LLM 검증을 위해 남은 T07 문항은 `Q-396`, `Q-397`, `Q-399`, `Q-403`, `Q-406`, `Q-478`입니다. 변경 전 17/26은 실제 LLM을 포함한 수치이고, 이번 15/20은 외부 호출을 생략한 수치이므로 동일한 조건에서의 전후 통과율은 산출할 수 없습니다.

## 재실행

`backend/`에서 실행합니다. `--offline`을 빼면 로컬 환경에 설정한 실제 모델을 사용합니다.

```powershell
./.venv/Scripts/python.exe -m scripts.verify_agent_live --offline --output "$env:TEMP/finscope-t07.json"
./.venv/Scripts/python.exe -m scripts.verify_agent_live --offline --cases ../reports/C/testing/agent-english-cases.md --output "$env:TEMP/finscope-english.json"
./.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q --ignore=tests/test_real_data.py
```

백엔드 회귀 **421건 통과, 실제 LLM 테스트 5건 건너뜀**, 변경 Python 파일 Ruff 통과입니다. `test_real_data.py`는 이 pytest 명령에서 제외했고, 위 두 평가표는 실제 SQLite로 별도 실행했습니다. FastAPI 텔레메트리 관련 기존 deprecation 경고 1건이 있었습니다.
