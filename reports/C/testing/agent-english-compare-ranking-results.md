# 영어 비교 및 근거 기반 순위 재검증

2026-12-11 · `dev` `45987a8`와 이 변경분 · KRX 2026-12-10 스냅샷 · SQLite 기업 2,600개

[영어 82문항](agent-english-cases.md) · [영어 추가 318문항](agent-english-expanded-cases.md) · [T07 26문항](agent-live-t07-cases.md) · [변경 전 결과](agent-english-rerun-results.md)

## 수정한 동작

- 영어 비교 계획에서 특정 지표나 분석 의도가 있으면 비교 결과와 근거 보고서를 제공합니다. 단순 비교는 비교 표만 제공합니다. 서버가 질문에서 분석 필요 여부를 정하므로 모델의 `needs_analysis` 응답이 달라도 같은 질문에 같은 도구가 실행됩니다.
- Agent에서 명시적으로 재무 지표의 상위·하위 순위를 물으면, 선택한 기간의 유효한 값과 근거 ID가 있는 기업만 순위에 포함합니다. 해당 지표를 계산할 수 없거나 근거가 없으면 `excluded_missing`에 집계하고 결과 건수·통계·페이지에서 제외합니다. 일반 탐색 정렬에서는 결측값이 마지막에 표시됩니다.

## 실제 SQLite와 OpenAI 재검증

426문항을 로컬 FastAPI에서 빈 문맥으로 각각 실행했습니다. 검색에서는 계획과 적용 요청의 기간·통화·연산자·순위 여부, 직접 조회 결과 및 근거를 대조했습니다. 비교에서는 대상 기업, 기간, 호출 도구, 요청 지표의 근거를 확인했습니다.

| 평가 | 이전 실제 LLM 활성화 | 이번 실제 LLM 활성화 | 이번 로컬 규칙·범위 검사 |
|---|---:|---:|---:|
| 영어 400문항 | 394/400 | **400/400** | 385/385 |
| T07 26문항 | 19/26 | **20/26** | 15/20 |
| 전체 | 413/426 | **420/426** | 400/405 |

실제 LLM 활성화 실행에서 계획 경로는 규칙 397건, 지원 범위 검사 8건, 모델 계획 21건이었습니다. 모델 계획 21회와 보고서 생성 11회의 응답 모델은 모두 `gpt-6-luna`였습니다. 최종 보고서 모드는 영어 5건 `llm`·2건 `fallback`, T07 2건 `llm`·2건 `fallback`이었습니다. 근거 ID는 문항 내 중복을 제거한 뒤 총 12,011회 SQLite 원본 행과 대조했으며 끊긴 참조는 없었습니다.

| 영어 재검증 문항 | 확인 결과 |
|---|---|
| EN-053 · 전전기 매출증가율 하위 3개 | 결과 0건, 표시 0건. 원화 후보 2,578개를 순위에서 제외했습니다. |
| EN-075 · 당기 영업이익률 비교 | `compare → analyze`, `llm`, 근거 ID 4개 |
| EN-076 · 전기 매출액 비교 | `compare → analyze`, `llm`, 근거 ID 2개 |
| EN-077 · 당기 부채비율 비교 | `compare → analyze`, `llm`, 근거 ID 4개 |
| EN-078 · 선택 기업 3곳의 당기 재무제표 단순 비교 | `compare`만 실행, 비교 표 근거 ID 6개 대조 |
| EN-079 · 전전기 영업활동현금흐름 비교 | `compare → analyze`, `llm`, 근거 ID 2개 |

## 미충족 T07 6건

| 문항 | 최종 실행에서 확인된 차이 |
|---|---|
| H-A19 | 표시값 기준 ROE 동등 조건에 추가 확인을 요청했습니다. |
| H-D24 | 적용한 추세가 기대 조건과 달랐습니다. |
| H-E24 | 추가 확인이 필요한 질문에 검색 결과를 반환했습니다. |
| H-F16 | 상세 조회에 분석 도구를 추가 실행했습니다. |
| H-F20 | 기업 상세·비교가 필요한 질문에 검색을 실행했습니다. |
| Q-478 | 추가 확인 기대 문항이 지원하지 않는 요청으로 분류됐습니다. |

Q-399는 이번 모델 실행에서 추가 확인으로 처리돼 통과했습니다. 질문의 영어 비교나 순위 정책과 별개인 모델 판단이므로 이를 이번 수정의 효과로 집계하지 않습니다.

## 재실행

`backend/`에서 다음 스크립트를 실행합니다. 외부 모델 없이 규칙 경로를 재검증하려면 `--offline`을 추가합니다.

```powershell
./.venv/Scripts/python.exe -m scripts.verify_agent_live --cases ../reports/C/testing/agent-english-cases.md --output "$env:TEMP/finscope-english-82.json"
./.venv/Scripts/python.exe -m scripts.verify_agent_live --cases ../reports/C/testing/agent-english-expanded-cases.md --output "$env:TEMP/finscope-english-318.json"
./.venv/Scripts/python.exe -m scripts.verify_agent_live --output "$env:TEMP/finscope-t07-26.json"
./.venv/Scripts/python.exe -m pytest -p no:cacheprovider -q --ignore=tests/test_real_data.py
```

별도 백엔드 회귀는 442건 통과, live LLM pytest 5건 건너뜀, 기존 의존성 경고 1건입니다. 실제 SQLite와 OpenAI 검증은 위 426문항 실행으로 수행했습니다. 변경 Python 파일은 Ruff 검사를 통과했습니다.
