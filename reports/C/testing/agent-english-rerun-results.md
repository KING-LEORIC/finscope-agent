# 영어 검색 되묻기 수정 및 실제 LLM 재검증

2026-12-11 · `dev` `61e09ec`와 이 변경분 · KRX 2026-12-10 스냅샷 · 실제 SQLite 기업 2,600개

[기존 영어 82문항](agent-english-cases.md) · [추가 영어 318문항](agent-english-expanded-cases.md) · [T07 26문항](agent-live-t07-cases.md) · [이전 결과](agent-english-results.md)

## 되묻기 42건 수정

지표 앞에 비교 조건을 두는 영어 어순과 `Which companies had …`, `Could you list …`, `Screen for …` 표현을 추가했습니다. `last year`는 데이터의 전기(`previous`), `Japanese yen`은 `JPY`, `≥`는 이상(`gte`)으로 적용합니다. `under`는 미만(`lt`), `at most`는 이하(`lte`)입니다. 통화 이름과 코드가 같은 경우는 허용하고, 서로 다른 통화나 기간을 지정하면 규칙 검색을 확정하지 않습니다. 각 조건절이 전부 일치해야 검색합니다.

| 추가 영어 평가 | 수정 전 요구 충족 | 수정 후 요구 충족 |
|---|---:|---:|
| 지표·연산자·수치 표기·기간 조합 270건 | 270 | 270 |
| 영어 표현 변형 48건 | 6 | 48 |

지난 실행에서 되물었던 42건 모두 올바른 기간·통화·비교 조건으로 검색했습니다. 아래 결과 건수는 같은 조건의 직접 조회와 일치했습니다.

| 문항 | 적용 기간 | 통화 | 적용 부채비율 | 전체 건수 |
|---|---|---|---|---:|
| EN-371 · below 50% on debt ratio | 당기 | KRW | < 50% | 1,061 |
| EN-372 · under 25 percent last year | 전기 | KRW | < 25% | 563 |
| EN-374 · at most 95% in KRW | 당기 | KRW | ≤ 95% | 1,626 |
| EN-375 · Japanese yen … above 30% | 당기 | JPY | > 30% | 1 |
| EN-377 · ≥ 60% | 당기 | KRW | ≥ 60% | 1,350 |

## 전체 재검증

실제 SQLite에 연결한 로컬 FastAPI에 426문항을 각각 새 문맥으로 요청했습니다. 계획 경로·도구·조건, 결과 건수와 표시 기업, 요청 지표의 근거를 기대값과 대조했습니다. LLM을 활성화한 전체 실행에서 라우터는 규칙 397건, 지원 범위 검사 8건, 실제 모델 계획 21건을 사용했습니다. 모든 요청은 HTTP 200이었고, 통과 여부는 의미 검증으로 판정했습니다.

| 평가 | 로컬 규칙·지원 범위 검사 충족 / 실행 | 실제 LLM 활성화 충족 / 실행 |
|---|---:|---:|
| 영어 400문항 | 384 / 385 | 394 / 400 |
| T07 26문항 | 15 / 20 | 19 / 26 |
| 전체 | 399 / 405 | 413 / 426 |

실제 모델 계획 경로에서 영어는 **10/15**, T07은 **4/6**이 기대를 충족했습니다. 실제 응답 모델은 계획 21회와 보고서 8회 모두 `gpt-6-luna`였습니다. 최종 보고서는 영어 `llm` 1건과 `fallback` 3건, T07 `llm` 2건과 `fallback` 2건이었습니다. 영어 분석 3건은 대체 응답에서 요청 지표의 근거를 충족했습니다. 영문 비교 EN-078은 세 기업과 기간이 맞았지만, 기대 도구에는 없던 분석을 추가 실행했습니다.

전체 실행에서 근거 ID 12,003회를 SQLite 원본 행과 대조했습니다. 조회한 ID는 모두 원본 행과 기업이 일치했습니다. 근거 자체가 응답에 빠진 EN-053과 영어 비교 4건은 별도로 미충족 처리했습니다. 기존 T07 실제 실행은 17/26이었으나, Q-482의 기대 계획 경로가 규칙으로 바뀌었고 모델 응답은 실행마다 달라질 수 있어 전체 차이를 이번 파서 변경의 효과로 해석하지 않습니다.

## 미충족 13건

| 문항 | 관찰 결과 |
|---|---|
| EN-053 | 전전기 매출증가율의 기준 기간이 없어 증가율을 계산할 수 없었고, 하위 순위에 지표 근거가 없는 기업 3개가 포함됐습니다. |
| EN-075·076·077·079 | 기업과 기간은 일치했습니다. 계획의 `needs_analysis`가 꺼져 비교 표만 반환했고, 요청 지표를 다루는 근거 보고서가 없었습니다. |
| EN-078 | 기업과 기간은 일치했습니다. 비교 표 요청에 분석 도구를 추가 실행했습니다. |
| H-A19 | 표시값 기준 ROE 동등 검색에서 추가 확인을 요청했습니다. |
| H-D24 | 요청한 추세와 적용한 추세가 달랐습니다. |
| H-E24 | 추가 확인이 필요한 요청에서 검색 결과를 반환했습니다. |
| H-F16 | 상세 조회에 분석 도구를 추가 실행했습니다. |
| H-F20 | 상세·비교 기대 문항에서 검색을 실행했습니다. |
| Q-399 | 성장 지표를 확인해야 하는 질문을 매출 증가로 가정해 검색했습니다. |
| Q-478 | 추가 확인 기대 문항이 지원하지 않는 요청으로 분류됐습니다. |

## 재실행

`backend/`에서 세 평가표를 같은 스크립트로 실행합니다. 외부 호출 없이 실행할 때는 명령에 `--offline`을 추가합니다.

```powershell
./.venv/Scripts/python.exe -m scripts.verify_agent_live --cases ../reports/C/testing/agent-english-cases.md --output "$env:TEMP/finscope-english-82.json"
./.venv/Scripts/python.exe -m scripts.verify_agent_live --cases ../reports/C/testing/agent-english-expanded-cases.md --output "$env:TEMP/finscope-english-318.json"
./.venv/Scripts/python.exe -m scripts.verify_agent_live --output "$env:TEMP/finscope-t07-26.json"
./.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q --ignore=tests/test_real_data.py
```

별도 백엔드 회귀는 **432건 통과, live LLM pytest 5건 건너뜀**, 기존 의존성 경고 1건이었습니다. 위 426문항 검증에서는 실제 SQLite와 OpenAI를 사용했습니다. 변경 Python 파일은 Ruff 검사를 통과했습니다.
