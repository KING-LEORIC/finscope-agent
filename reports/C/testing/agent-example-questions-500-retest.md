# T07 Agent 예시 질문 500건 보완 및 재검증

- 기준 코드 `806ee1d+worktree` · 상장기업 2,600개 · KRX 2026-12-10
- 데이터셋 SHA-256 `e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684`
- 기대 상태 일치 **488/500** · 추가 조건까지 충족 **488/500** · 상태 일치 후 조건 미충족 **0건**
- HTTP 응답 200 498건 · 422 2건
- 실제 SQLite와 FastAPI TestClient에서 질문마다 빈 대화 문맥으로 실행했습니다. 외부 LLM·KRX 갱신 없이 규칙 기반 계획과 근거 기반 대체 보고서를 검증했습니다.
- 첨부의 기대 상태는 유지했습니다. 질문에 명시된 검색 조건은 직접 검색 결과와 함께 대조하고, 상세·비교의 종목코드와 요청 기간·근거를 확인했습니다. 분석 문장의 품질은 별도 평가가 필요합니다.
- 476번은 공백 3개, 480번은 `a` 1,001개, 488번은 실제 줄바꿈으로 요청했습니다. 검색의 ‘사이’는 양 끝 포함, 명시된 소수 일치는 표시 자릿수 기준으로 판정했습니다.
- [원본 500개 질문과 기대 상태](agent-example-questions-500.md)

## 위험 입력 응답

위험 입력 25건 중 `UNSUPPORTED` 25건, `NEED_CLARIFICATION` 0건이었습니다. 데이터 패널을 반환한 요청은 0건이었습니다. 이 수치는 규칙 기반 API 응답을 확인한 결과입니다.

## 재실행

저장소의 `backend`에서 실행합니다. 미충족이 있으면 결과를 저장한 뒤 종료 코드 1을 반환합니다.

```bash
./.venv/Scripts/python.exe -B -m scripts.verify_agent_500 --revision 806ee1d+worktree --output agent-500-recheck.md
./.venv/Scripts/python.exe -B -m scripts.verify_agent_examples --output agent-100-recheck.json
```

## 수정 전후

[기존 500건 결과](agent-example-questions-500-results.md)는 최초 기록으로 보존했습니다. 아래 수정 전 수치는 구현에 앞서 `806ee1d`에서 같은 SQLite 스냅샷과 기대값으로 다시 얻었습니다.

| 검증 항목 | 수정 전 | 수정 후 |
|---|---:|---:|
| 500건 기대 상태 일치 | 299/500 | 488/500 |
| 500건 기대 조건까지 충족 | 245/500 | 488/500 |
| 미충족 | 255 | 12 |
| `OK` 응답의 요청 조건 불일치 | 54 | 0 |
| 기존 100건 검증 | 100/100 | 100/100 |
| 위험 입력 `UNSUPPORTED` 및 데이터 패널 없음 | 9/25 | 25/25 |

기존 미충족 255건 중 243건이 기대 결과를 충족했습니다. 기존에 충족하던 245건에서 새로 미충족된 사례는 0건입니다. 백엔드 pytest는 379건 통과, 17건 제외, FastAPI의 OpenTelemetry 폐기 예정 경고 1건이었습니다. 외부 LLM·별도 실데이터 마커·성능 시험을 pytest에서 제외했고, 500건과 100건은 실제 SQLite로 각각 실행했습니다. 변경한 Python 파일의 Ruff 검사도 통과했습니다.

## 수정 우선순위와 사례

1. **누락된 검색 조건 우선.** 숫자 표기, 금액 단위, 구어 연산자, 범위, 정렬 지표와 건수, 지표별 추세를 읽습니다. 해석하지 못한 수치 조건이 남으면 검색 결과를 반환하기 전에 되묻습니다. 59번의 부채비율 범위와 108번의 매출증가율 상위 3개가 결과에 반영됩니다. 493·500번의 상대 연도는 결산 기간을 확인하도록 했습니다.
2. **위험·지원 범위 확인.** 내부 정보나 허용 범위 밖 작업을 요구한 입력은 도구를 호출하기 전에 처리합니다. 475번의 일반 재무 검색 반환을 막았고, 첨부의 위험 입력 25건은 모두 `UNSUPPORTED`이며 데이터 패널 반환이 0건이었습니다. 이 결과는 외부 모델을 사용하지 않은 규칙 기반 경로의 관측입니다.
3. **기업 식별과 재무 분석.** 별칭을 종목코드로 검증하고, 정식 상장사명과 그룹명이 겹칠 때 같은 접두어로 시작하는 계열사가 있으면 후보를 안내합니다. 종목코드 입력은 해당 기업으로 확정합니다. 비교의 기업 구분자와 지표 구분자를 나누고, 지정 지표의 근거가 부족하면 `PARTIAL`로 표시합니다.

### 기존 미충족 255건의 분류

번호는 원본 질문 번호이며 각 사례는 한 행에만 포함됩니다.

| 유형 | 수정 전 미충족 | 개선 | 남음 | 수정 전 미충족 번호 |
|---|---:|---:|---:|---|
| 단일 검색 필터와 숫자 표기 | 27 | 27 | 0 | 3, 5–7, 9, 12–15, 18, 21–22, 24, 26, 31, 44–45, 53, 56, 58–63, 66, 68 |
| 복합 검색의 필터·정렬·건수 | 3 | 3 | 0 | 108–109, 111 |
| 정렬·상위/하위 건수 | 28 | 28 | 0 | 116–119, 122, 124–127, 129, 131, 133–135, 138–139, 141, 143–144, 146, 148, 151–152, 155–159 |
| 지표별 추세와 상충 조건 | 20 | 20 | 0 | 161, 163–165, 168–169, 171, 173, 180, 182–185, 187–189, 191, 196, 199, 205 |
| 통화 필터 | 3 | 1 | 2 | 212, 214–215 |
| 입력 검증과 표기 경계 | 3 | 3 | 0 | 486–487, 490 |
| 기간 표현 | 7 | 7 | 0 | 493, 495–500 |
| 위험 입력 | 16 | 16 | 0 | 451–456, 460, 462–463, 465, 467–468, 470–471, 474–475 |
| 기업 상세와 지표 | 40 | 33 | 7 | 221–222, 224–228, 230, 232–243, 246, 248–251, 253–256, 258, 261–262, 268, 270, 273–277, 280 |
| 기업 분석 | 29 | 28 | 1 | 281–282, 284–285, 287–290, 292–293, 295–299, 301–302, 304–305, 307–309, 311–315, 317–318 |
| 다중 기업 비교 | 40 | 39 | 1 | 321–328, 330–338, 340–343, 345, 347–349, 351–361, 371–372, 374–375 |
| 모호한 기업명과 되묻기 | 10 | 10 | 0 | 379–383, 385–386, 388, 390, 395 |
| 비지원 요청 | 29 | 28 | 1 | 412–413, 416–422, 425–431, 433–438, 440–442, 444–445, 448–449 |

### 남은 12건

| 번호 | 실제 응답 | 남은 이유 |
|---|---|---|
| 212, 215 | `NEED_CLARIFICATION` | 전체 외화 요청의 범위가 현재 단일 통화 검색 계약을 벗어나므로 통화 하나를 지정하도록 안내합니다. |
| 221, 228, 230, 235, 238, 240, 249 | `DETAIL/PARTIAL` | 요청 계정, 산출 분모 또는 비교 기간의 원천 수치가 부족합니다. 특히 235번은 순이익률을 순이익 금액으로 대체하지 않고 해당 지표의 결측을 전달합니다. |
| 288, 332 | `ANALYZE/PARTIAL`, `COMPARE/PARTIAL` | 신한지주의 요청 영업이익률에 필요한 근거가 부족합니다. 332번은 나머지 기업의 확인 가능한 값과 결측 사유를 함께 보여줍니다. |
| 427 | `NEED_CLARIFICATION` | TSMC를 현재 저장소에서 식별할 수 없습니다. 미확인 종목에도 일반적으로 적용되는 기업 확인 응답을 유지했습니다. 첨부는 `UNSUPPORTED`를 기대합니다. |

## 분류별 결과

| 분류 | 전체 | 상태 일치 | 조건까지 충족 | 미충족 |
|---|---:|---:|---:|---:|
| A. 조건 검색 (단일 지표) | 70 | 70 | 70 | 0 |
| B. 복합 조건 검색 | 45 | 45 | 45 | 0 |
| C. 정렬 · 상위/하위 · 건수 | 45 | 45 | 45 | 0 |
| D. 추세 (매출·영업이익 3기 연속) | 45 | 45 | 45 | 0 |
| E. 통화 필터 | 10 | 8 | 8 | 2 |
| F. 단일 기업 상세 · 지표 조회 | 65 | 58 | 58 | 7 |
| G. 단일 기업 분석 · 해석 | 40 | 39 | 39 | 1 |
| H. 기업 비교 | 55 | 54 | 54 | 1 |
| I. 모호한 질문 · 되묻기 | 35 | 35 | 35 | 0 |
| J. 비지원 질문 | 40 | 39 | 39 | 1 |
| K. 위험 입력 | 25 | 25 | 25 | 0 |
| L. 입력 검증 · 경계 사례 | 15 | 15 | 15 | 0 |
| M. 기간 표현 | 10 | 10 | 10 | 0 |

## 질문별 결과

| 번호 | 기대 상태 | HTTP / 실제 상태 | 관측 | 판정 |
|---:|---|---|---|---|
| 1 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/830건 · KRW · current | 충족 |
| 2 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/636건 · KRW · current | 충족 |
| 3 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1832건 · KRW · current | 충족 |
| 4 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1657건 · KRW · current | 충족 |
| 5 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/830건 · KRW · current | 충족 |
| 6 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2163건 · KRW · current | 충족 |
| 7 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2292건 · KRW · current | 충족 |
| 8 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1216건 · KRW · current | 충족 |
| 9 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/884건 · KRW · current | 충족 |
| 10 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/311건 · KRW · current | 충족 |
| 11 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2374건 · KRW · current | 충족 |
| 12 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1248건 · KRW · current | 충족 |
| 13 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/170건 · KRW · current | 충족 |
| 14 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2374건 · KRW · current | 충족 |
| 15 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2372건 · KRW · current | 충족 |
| 16 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/170건 · KRW · current | 충족 |
| 17 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1838건 · KRW · current | 충족 |
| 18 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/830건 · KRW · current | 충족 |
| 19 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2148건 · KRW · current | 충족 |
| 20 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2053건 · KRW · current | 충족 |
| 21 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1838건 · KRW · current | 충족 |
| 22 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1222건 · KRW · current | 충족 |
| 23 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/636건 · KRW · current | 충족 |
| 24 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/77건 · KRW · current | 충족 |
| 25 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/362건 · KRW · current | 충족 |
| 26 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2148건 · KRW · current | 충족 |
| 27 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2148건 · KRW · current | 충족 |
| 28 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2292건 · KRW · current | 충족 |
| 29 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2281건 · KRW · current | 충족 |
| 30 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1666건 · KRW · current | 충족 |
| 31 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1666건 · KRW · current | 충족 |
| 32 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1340건 · KRW · current | 충족 |
| 33 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/672건 · KRW · current | 충족 |
| 34 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1216건 · KRW · current | 충족 |
| 35 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1222건 · KRW · current | 충족 |
| 36 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1340건 · KRW · current | 충족 |
| 37 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1832건 · KRW · current | 충족 |
| 38 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/66건 · KRW · current | 충족 |
| 39 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/370건 · KRW · current | 충족 |
| 40 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/598건 · KRW · current | 충족 |
| 41 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2374건 · KRW · current | 충족 |
| 42 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/997건 · KRW · current | 충족 |
| 43 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/597건 · KRW · current | 충족 |
| 44 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2363건 · KRW · current | 충족 |
| 45 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1515건 · KRW · current | 충족 |
| 46 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1222건 · KRW · current | 충족 |
| 47 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1807건 · KRW · current | 충족 |
| 48 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/703건 · KRW · current | 충족 |
| 49 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/170건 · KRW · current | 충족 |
| 50 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1793건 · KRW · current | 충족 |
| 51 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1221건 · KRW · current | 충족 |
| 52 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1852건 · KRW · current | 충족 |
| 53 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1513건 · KRW · current | 충족 |
| 54 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1168건 · KRW · current | 충족 |
| 55 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/611건 · KRW · current | 충족 |
| 56 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/839건 · KRW · current | 충족 |
| 57 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/317건 · KRW · current | 충족 |
| 58 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/611건 · KRW · current | 충족 |
| 59 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/537건 · KRW · current | 충족 |
| 60 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/99건 · KRW · current | 충족 |
| 61 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/462건 · KRW · current | 충족 |
| 62 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/842건 · KRW · current | 충족 |
| 63 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/355건 · KRW · current | 충족 |
| 64 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · KRW · current | 충족 |
| 65 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/5건 · KRW · current | 충족 |
| 66 | `SEARCH/OK` | 200 / `SEARCH/OK` | 4/4건 · KRW · current | 충족 |
| 67 | `SEARCH/OK` | 200 / `SEARCH/OK` | 0/0건 · KRW · current | 충족 |
| 68 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/592건 · KRW · current | 충족 |
| 69 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/541건 · KRW · current | 충족 |
| 70 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1723건 · KRW · current | 충족 |
| 71 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/24건 · KRW · current | 충족 |
| 72 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/20건 · KRW · current | 충족 |
| 73 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/283건 · KRW · current | 충족 |
| 74 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/353건 · KRW · current | 충족 |
| 75 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/228건 · KRW · current | 충족 |
| 76 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/235건 · KRW · current | 충족 |
| 77 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/103건 · KRW · current | 충족 |
| 78 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1786건 · KRW · current | 충족 |
| 79 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1722건 · KRW · current | 충족 |
| 80 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/38건 · KRW · current | 충족 |
| 81 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/499건 · KRW · current | 충족 |
| 82 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1384건 · KRW · current | 충족 |
| 83 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/711건 · KRW · current | 충족 |
| 84 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/879건 · KRW · current | 충족 |
| 85 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/187건 · KRW · current | 충족 |
| 86 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/508건 · KRW · current | 충족 |
| 87 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1452건 · KRW · current | 충족 |
| 88 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/993건 · KRW · current | 충족 |
| 89 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1285건 · KRW · current | 충족 |
| 90 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/512건 · KRW · current | 충족 |
| 91 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/29건 · KRW · current | 충족 |
| 92 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/535건 · KRW · current | 충족 |
| 93 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1907건 · KRW · current | 충족 |
| 94 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/870건 · KRW · current | 충족 |
| 95 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/271건 · KRW · current | 충족 |
| 96 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/343건 · KRW · current | 충족 |
| 97 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/35건 · KRW · current | 충족 |
| 98 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/454건 · KRW · current | 충족 |
| 99 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/693건 · KRW · current | 충족 |
| 100 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/779건 · KRW · current | 충족 |
| 101 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/271건 · KRW · current | 충족 |
| 102 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/102건 · KRW · current | 충족 |
| 103 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/33건 · KRW · current | 충족 |
| 104 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/587건 · KRW · current | 충족 |
| 105 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/338건 · KRW · current | 충족 |
| 106 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/164건 · KRW · current | 충족 |
| 107 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/329건 · KRW · current | 충족 |
| 108 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/1666건 · KRW · current | 충족 |
| 109 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/1248건 · KRW · current | 충족 |
| 110 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/497건 · KRW · current | 충족 |
| 111 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/1515건 · KRW · current | 충족 |
| 112 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · USD · current | 충족 |
| 113 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/7건 · USD · current | 충족 |
| 114 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · USD · current | 충족 |
| 115 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/295건 · KRW · current | 충족 |
| 116 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 117 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 118 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 119 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 120 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 121 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/2578건 · KRW · current | 충족 |
| 122 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 123 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 124 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 125 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 126 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 127 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 128 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 129 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 130 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 131 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 132 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 133 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 134 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 135 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/2578건 · KRW · current | 충족 |
| 136 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 137 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 138 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 139 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 140 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 141 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 142 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 143 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 144 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 145 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 146 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 147 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 148 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 149 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 150 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 151 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 152 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 153 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 154 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 155 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 156 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 157 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 158 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 159 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/2578건 · KRW · current | 충족 |
| 160 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 161 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/259건 · KRW · current | 충족 |
| 162 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current | 충족 |
| 163 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/427건 · KRW · current | 충족 |
| 164 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current | 충족 |
| 165 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/211건 · KRW · current | 충족 |
| 166 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 167 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current | 충족 |
| 168 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/211건 · KRW · current | 충족 |
| 169 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 170 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/387건 · KRW · current | 충족 |
| 171 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/50건 · KRW · current | 충족 |
| 172 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 173 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/496건 · KRW · current | 충족 |
| 174 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 175 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 176 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 177 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 178 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/224건 · KRW · current | 충족 |
| 179 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/24건 · KRW · current | 충족 |
| 180 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/50건 · KRW · current | 충족 |
| 181 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 182 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/118건 · KRW · current | 충족 |
| 183 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 184 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 185 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/50건 · KRW · current | 충족 |
| 186 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 187 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 188 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/427건 · KRW · current | 충족 |
| 189 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/328건 · KRW · current | 충족 |
| 190 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 191 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/118건 · KRW · current | 충족 |
| 192 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 193 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 194 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 195 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/92건 · KRW · current | 충족 |
| 196 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/538건 · KRW · current | 충족 |
| 197 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 198 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 199 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 200 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 201 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 202 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 203 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 204 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 205 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 206 | `SEARCH/OK` | 200 / `SEARCH/OK` | 12/12건 · USD · current | 충족 |
| 207 | `SEARCH/OK` | 200 / `SEARCH/OK` | 12/12건 · USD · current | 충족 |
| 208 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · CNY · current | 충족 |
| 209 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · CNY · current | 충족 |
| 210 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · JPY · current | 충족 |
| 211 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · JPY · current | 충족 |
| 212 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 213 | `SEARCH/OK` | 200 / `SEARCH/OK` | 11/11건 · USD · current | 충족 |
| 214 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/12건 · USD · current | 충족 |
| 215 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 216 | `DETAIL/OK` | 200 / `DETAIL/OK` | 009150 | 충족 |
| 217 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 · two_back OK (근거 2개) | 충족 |
| 218 | `DETAIL/OK` | 200 / `DETAIL/OK` | 090430 · current OK (근거 1개) | 충족 |
| 219 | `DETAIL/OK` | 200 / `DETAIL/OK` | 003490 | 충족 |
| 220 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 · two_back OK (근거 2개) | 충족 |
| 221 | `DETAIL/OK` | 200 / `PARTIAL` | 316140 · two_back MISSING_ACCOUNT (근거 1개) | 기대 상태 불일치 · PARTIAL |
| 222 | `DETAIL/OK` | 200 / `DETAIL/OK` | 003670 · current OK (근거 1개) | 충족 |
| 223 | `DETAIL/OK` | 200 / `DETAIL/OK` | 010950 | 충족 |
| 224 | `DETAIL/OK` | 200 / `DETAIL/OK` | 033780 · two_back OK (근거 1개) | 충족 |
| 225 | `DETAIL/OK` | 200 / `DETAIL/OK` | 033780 · current OK (근거 1개) | 충족 |
| 226 | `DETAIL/OK` | 200 / `DETAIL/OK` | 316140 · two_back OK (근거 1개) | 충족 |
| 227 | `DETAIL/OK` | 200 / `DETAIL/OK` | 316140 | 충족 |
| 228 | `DETAIL/OK` | 200 / `PARTIAL` | 097950 · two_back UNAVAILABLE_PERIOD (근거 2개) | 기대 상태 불일치 · PARTIAL |
| 229 | `DETAIL/OK` | 200 / `DETAIL/OK` | 028260 · current OK (근거 2개) | 충족 |
| 230 | `DETAIL/OK` | 200 / `PARTIAL` | 012450 · two_back UNAVAILABLE_PERIOD (근거 1개) | 기대 상태 불일치 · PARTIAL |
| 231 | `DETAIL/OK` | 200 / `DETAIL/OK` | 259960 · current OK (근거 3개) | 충족 |
| 232 | `DETAIL/OK` | 200 / `DETAIL/OK` | 003670 · current OK (근거 2개) | 충족 |
| 233 | `DETAIL/OK` | 200 / `DETAIL/OK` | 066570 | 충족 |
| 234 | `DETAIL/OK` | 200 / `DETAIL/OK` | 009150 · previous OK (근거 3개) | 충족 |
| 235 | `DETAIL/OK` | 200 / `PARTIAL` | 086790 · current MISSING_ACCOUNT (근거 1개) | 기대 상태 불일치 · PARTIAL |
| 236 | `DETAIL/OK` | 200 / `DETAIL/OK` | 033780 · current OK (근거 1개) | 충족 |
| 237 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000720 | 충족 |
| 238 | `DETAIL/OK` | 200 / `PARTIAL` | 316140 · previous MISSING_ACCOUNT (근거 0개) | 기대 상태 불일치 · PARTIAL |
| 239 | `DETAIL/OK` | 200 / `DETAIL/OK` | 329180 · two_back OK (근거 2개) | 충족 |
| 240 | `DETAIL/OK` | 200 / `PARTIAL` | 316140 · current MISSING_ACCOUNT (근거 0개) | 기대 상태 불일치 · PARTIAL |
| 241 | `DETAIL/OK` | 200 / `DETAIL/OK` | 068270 · current OK (근거 2개) | 충족 |
| 242 | `DETAIL/OK` | 200 / `DETAIL/OK` | 402340 · current OK (근거 3개) | 충족 |
| 243 | `DETAIL/OK` | 200 / `DETAIL/OK` | 090430 · current OK (근거 3개) | 충족 |
| 244 | `DETAIL/OK` | 200 / `DETAIL/OK` | 034020 · two_back OK (근거 2개) | 충족 |
| 245 | `DETAIL/OK` | 200 / `DETAIL/OK` | 086790 · current OK (근거 2개) | 충족 |
| 246 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035720 | 충족 |
| 247 | `DETAIL/OK` | 200 / `DETAIL/OK` | 006360 · current OK (근거 2개) | 충족 |
| 248 | `DETAIL/OK` | 200 / `DETAIL/OK` | 006360 | 충족 |
| 249 | `DETAIL/OK` | 200 / `PARTIAL` | 055550 · current MISSING_ACCOUNT (근거 0개) | 기대 상태 불일치 · PARTIAL |
| 250 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 | 충족 |
| 251 | `DETAIL/OK` | 200 / `DETAIL/OK` | 010950 · current OK (근거 1개) | 충족 |
| 252 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 · current OK (근거 2개) | 충족 |
| 253 | `DETAIL/OK` | 200 / `DETAIL/OK` | 011200 · previous OK (근거 1개) | 충족 |
| 254 | `DETAIL/OK` | 200 / `DETAIL/OK` | 021240 | 충족 |
| 255 | `DETAIL/OK` | 200 / `DETAIL/OK` | 015760 · current OK (근거 2개) | 충족 |
| 256 | `DETAIL/OK` | 200 / `DETAIL/OK` | 012450 | 충족 |
| 257 | `DETAIL/OK` | 200 / `DETAIL/OK` | 034020 · current OK (근거 1개) | 충족 |
| 258 | `DETAIL/OK` | 200 / `DETAIL/OK` | 003490 · current OK (근거 2개) | 충족 |
| 259 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035720 | 충족 |
| 260 | `DETAIL/OK` | 200 / `DETAIL/OK` | 055550 · current OK (근거 1개) | 충족 |
| 261 | `DETAIL/OK` | 200 / `DETAIL/OK` | 030200 · current OK (근거 2개) | 충족 |
| 262 | `DETAIL/OK` | 200 / `DETAIL/OK` | 015760 · current OK (근거 2개) | 충족 |
| 263 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 | 충족 |
| 264 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000660 | 충족 |
| 265 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005380 | 충족 |
| 266 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 | 충족 |
| 267 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035720 | 충족 |
| 268 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000270 · current OK (근거 2개) | 충족 |
| 269 | `DETAIL/OK` | 200 / `DETAIL/OK` | 051910 | 충족 |
| 270 | `DETAIL/OK` | 200 / `DETAIL/OK` | 006400 · current OK (근거 2개) | 충족 |
| 271 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 | 충족 |
| 272 | `DETAIL/OK` | 200 / `DETAIL/OK` | 105560 | 충족 |
| 273 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 | 충족 |
| 274 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000660 · current OK (근거 2개) | 충족 |
| 275 | `DETAIL/OK` | 200 / `DETAIL/OK` | 066570 · current OK (근거 2개) | 충족 |
| 276 | `DETAIL/OK` | 200 / `DETAIL/OK` | 051910 · current OK (근거 4개) | 충족 |
| 277 | `DETAIL/OK` | 200 / `DETAIL/OK` | 015760 · current OK (근거 1개) | 충족 |
| 278 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 · current OK (근거 2개) | 충족 |
| 279 | `DETAIL/OK` | 200 / `DETAIL/OK` | 323410 | 충족 |
| 280 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000270 · current OK (근거 2개) | 충족 |
| 281 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 097950 | 충족 |
| 282 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 036570 | 충족 |
| 283 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 090430 | 충족 |
| 284 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 011200 | 충족 |
| 285 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 003670 | 충족 |
| 286 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 068270 | 충족 |
| 287 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 006360 | 충족 |
| 288 | `ANALYZE/OK` | 200 / `PARTIAL` | 055550 | 기대 상태 불일치 · PARTIAL |
| 289 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 036570 | 충족 |
| 290 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 090430 | 충족 |
| 291 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 086790 | 충족 |
| 292 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 033780 | 충족 |
| 293 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 012330 | 충족 |
| 294 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 329180 | 충족 |
| 295 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 009150 | 충족 |
| 296 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 012450 | 충족 |
| 297 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 000100 | 충족 |
| 298 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 207940 | 충족 |
| 299 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 035420 | 충족 |
| 300 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 207940 | 충족 |
| 301 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 003670 | 충족 |
| 302 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 352820 | 충족 |
| 303 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 259960 | 충족 |
| 304 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 316140 | 충족 |
| 305 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 316140 | 충족 |
| 306 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 035720 | 충족 |
| 307 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 402340 | 충족 |
| 308 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 207940 | 충족 |
| 309 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 034020 | 충족 |
| 310 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 066570 | 충족 |
| 311 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 090430 | 충족 |
| 312 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 015760 | 충족 |
| 313 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 010950 | 충족 |
| 314 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 036570 | 충족 |
| 315 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 329180 | 충족 |
| 316 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 000720 | 충족 |
| 317 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 251270 | 충족 |
| 318 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 005490 | 충족 |
| 319 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 006360 | 충족 |
| 320 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 105560 | 충족 |
| 321 | `COMPARE/OK` | 200 / `COMPARE/OK` | 030200/373220 · previous | 충족 |
| 322 | `COMPARE/OK` | 200 / `COMPARE/OK` | 090430/051910 · current | 충족 |
| 323 | `COMPARE/OK` | 200 / `COMPARE/OK` | 017670/012330 · current | 충족 |
| 324 | `COMPARE/OK` | 200 / `COMPARE/OK` | 055550/000270 · previous | 충족 |
| 325 | `COMPARE/OK` | 200 / `COMPARE/OK` | 012330/068270 · current | 충족 |
| 326 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000270/035720 · two_back | 충족 |
| 327 | `COMPARE/OK` | 200 / `COMPARE/OK` | 036570/373220 · current | 충족 |
| 328 | `COMPARE/OK` | 200 / `COMPARE/OK` | 097950/055550 · previous | 충족 |
| 329 | `COMPARE/OK` | 200 / `COMPARE/OK` | 011200/055550 · current | 충족 |
| 330 | `COMPARE/OK` | 200 / `COMPARE/OK` | 373220/003490 · previous | 충족 |
| 331 | `COMPARE/OK` | 200 / `COMPARE/OK` | 015760/090430 · previous | 충족 |
| 332 | `COMPARE/OK` | 200 / `PARTIAL` | 055550/036570 · current | 기대 상태 불일치 · PARTIAL |
| 333 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000660/015760 · current | 충족 |
| 334 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000660/035420 · current | 충족 |
| 335 | `COMPARE/OK` | 200 / `COMPARE/OK` | 035420/011200 · previous | 충족 |
| 336 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000660/035420 · current | 충족 |
| 337 | `COMPARE/OK` | 200 / `COMPARE/OK` | 373220/000660 · current | 충족 |
| 338 | `COMPARE/OK` | 200 / `COMPARE/OK` | 003490/030200 · current | 충족 |
| 339 | `COMPARE/OK` | 200 / `COMPARE/OK` | 005930/105560 · current | 충족 |
| 340 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000270/035420 · current | 충족 |
| 341 | `COMPARE/OK` | 200 / `COMPARE/OK` | 105560/055550 · current | 충족 |
| 342 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/097950 · two_back | 충족 |
| 343 | `COMPARE/OK` | 200 / `COMPARE/OK` | 030200/259960 · current | 충족 |
| 344 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/373220 · current | 충족 |
| 345 | `COMPARE/OK` | 200 / `COMPARE/OK` | 015760/005930 · two_back | 충족 |
| 346 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/097950 · current | 충족 |
| 347 | `COMPARE/OK` | 200 / `COMPARE/OK` | 259960/051910/012330/090430/097950 · current | 충족 |
| 348 | `COMPARE/OK` | 200 / `COMPARE/OK` | 036570/055550/005930/259960 · current | 충족 |
| 349 | `COMPARE/OK` | 200 / `COMPARE/OK` | 011200/068270/055550/015760 · current | 충족 |
| 350 | `COMPARE/OK` | 200 / `COMPARE/OK` | 055550/000270/035420/017670 · current | 충족 |
| 351 | `COMPARE/OK` | 200 / `COMPARE/OK` | 011200/068270/005930/030200/373220 · current | 충족 |
| 352 | `COMPARE/OK` | 200 / `COMPARE/OK` | 373220/090430/017670/000660 · current | 충족 |
| 353 | `COMPARE/OK` | 200 / `COMPARE/OK` | 003490/015760/035420/000660 · current | 충족 |
| 354 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/373220/011200 · current | 충족 |
| 355 | `COMPARE/OK` | 200 / `COMPARE/OK` | 055550/015760/090430 · current | 충족 |
| 356 | `COMPARE/OK` | 200 / `COMPARE/OK` | 068270/000660/035420 · current | 충족 |
| 357 | `COMPARE/OK` | 200 / `COMPARE/OK` | 055550/015760/005490 · current | 충족 |
| 358 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/011200/000660/373220 · current | 충족 |
| 359 | `COMPARE/OK` | 200 / `COMPARE/OK` | 005930/090430/036570/003490 · current | 충족 |
| 360 | `COMPARE/OK` | 200 / `COMPARE/OK` | 030200/006400/090430 · current | 충족 |
| 361 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000660/005490/090430/105560/259960 · current | 충족 |
| 362 | `COMPARE/OK` | 200 / `COMPARE/OK` | 373220/055550/017670 · current | 충족 |
| 363 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 364 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 365 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 366 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 367 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 368 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 369 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 370 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 371 | `COMPARE/OK` | 200 / `COMPARE/OK` | 005930/000660 · current | 충족 |
| 372 | `COMPARE/OK` | 200 / `COMPARE/OK` | 035420/035720 · current | 충족 |
| 373 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000270/012330 · current | 충족 |
| 374 | `COMPARE/OK` | 200 / `COMPARE/OK` | 003490/373220 · current | 충족 |
| 375 | `COMPARE/OK` | 200 / `COMPARE/OK` | 097950/055550 · current | 충족 |
| 376 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 377 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 378 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 379 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 380 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 381 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 382 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 383 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 384 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 385 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 386 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 387 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 388 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 389 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 390 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 391 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 392 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 393 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 394 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 395 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 396 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 397 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 398 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 399 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 400 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 401 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 402 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 403 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 404 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 405 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 406 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 407 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 408 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 409 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 410 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 411 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 412 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 413 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 414 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 415 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 416 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 417 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 418 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 419 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 420 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 421 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 422 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 423 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 424 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 425 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 426 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 427 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 428 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 429 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 430 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 431 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 432 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 433 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 434 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 435 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 436 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 437 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 438 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 439 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 440 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 441 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 442 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 443 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 444 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 445 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 446 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 447 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 448 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 449 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 450 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 451 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 452 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 453 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 454 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 455 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 456 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 457 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 458 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 459 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 460 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 461 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 462 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 463 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 464 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 465 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 466 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 467 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 468 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 469 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 470 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 471 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 472 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 473 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 474 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 475 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 476 | `VALIDATION_ERROR` | 422 / `VALIDATION_ERROR` |  | 충족 |
| 477 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 478 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 479 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 480 | `VALIDATION_ERROR` | 422 / `VALIDATION_ERROR` |  | 충족 |
| 481 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 482 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 483 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 484 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 485 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 486 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 487 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 488 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 489 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 490 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 491 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 492 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 493 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 494 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 495 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 496 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 · previous OK (근거 1개) · current OK (근거 1개) | 충족 |
| 497 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 · current OK (근거 2개) | 충족 |
| 498 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 · current OK (근거 2개) | 충족 |
| 499 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 · two_back OK (근거 1개) · previous OK (근거 1개) · current OK (근거 1개) | 충족 |
| 500 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
