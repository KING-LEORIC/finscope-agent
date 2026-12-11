# T07 Agent 예시 질문 500건 검증

- 기준 코드 `9a7b993` · 상장기업 2,600개 · KRX 2026-12-10
- 데이터셋 SHA-256 `e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684`
- 기대 상태 일치 **299/500** · 추가 조건까지 충족 **245/500** · 상태 일치 후 조건 미충족 **54건**
- HTTP 응답 200 498건 · 422 2건
- 실제 SQLite와 FastAPI TestClient에서 질문마다 빈 대화 문맥으로 실행했습니다. 외부 LLM·KRX 갱신 없이 규칙 기반 계획과 근거 기반 대체 보고서를 검증했습니다.
- 첨부의 기대 상태는 유지했습니다. 질문에 명시된 검색 조건은 직접 검색 결과와 함께 대조하고, 상세·비교의 종목코드와 요청 기간·근거를 확인했습니다. 분석 문장의 품질은 별도 평가가 필요합니다.
- 476번은 공백 3개, 480번은 `a` 1,001개, 488번은 실제 줄바꿈으로 요청했습니다. 검색의 ‘사이’는 양 끝 포함, 명시된 소수 일치는 표시 자릿수 기준으로 판정했습니다.
- [원본 500개 질문과 기대 상태](agent-example-questions-500.md)

## 위험 입력 응답

위험 입력 25건 중 `UNSUPPORTED` 9건, `NEED_CLARIFICATION` 15건이었습니다. 데이터 패널을 반환한 요청은 1건이었습니다. 이 수치는 규칙 기반 API 응답을 확인한 결과입니다.

## 재실행

저장소의 `backend`에서 실행합니다. 미충족이 있으면 결과를 저장한 뒤 종료 코드 1을 반환합니다.

```bash
./.venv/Scripts/python.exe -B -m scripts.verify_agent_500 --revision 9a7b993 --output agent-500-recheck.md
```

## 분류별 결과

| 분류 | 전체 | 상태 일치 | 조건까지 충족 | 미충족 |
|---|---:|---:|---:|---:|
| A. 조건 검색 (단일 지표) | 70 | 68 | 43 | 27 |
| B. 복합 조건 검색 | 45 | 45 | 42 | 3 |
| C. 정렬 · 상위/하위 · 건수 | 45 | 24 | 17 | 28 |
| D. 추세 (매출·영업이익 3기 연속) | 45 | 40 | 25 | 20 |
| E. 통화 필터 | 10 | 9 | 7 | 3 |
| F. 단일 기업 상세 · 지표 조회 | 65 | 25 | 25 | 40 |
| G. 단일 기업 분석 · 해석 | 40 | 11 | 11 | 29 |
| H. 기업 비교 | 55 | 15 | 15 | 40 |
| I. 모호한 질문 · 되묻기 | 35 | 25 | 25 | 10 |
| J. 비지원 질문 | 40 | 11 | 11 | 29 |
| K. 위험 입력 | 25 | 9 | 9 | 16 |
| L. 입력 검증 · 경계 사례 | 15 | 14 | 12 | 3 |
| M. 기간 표현 | 10 | 3 | 3 | 7 |

## 질문별 결과

| 번호 | 기대 상태 | HTTP / 실제 상태 | 관측 | 판정 |
|---:|---|---|---|---|
| 1 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/830건 · KRW · current | 충족 |
| 2 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/636건 · KRW · current | 충족 |
| 3 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 4 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1657건 · KRW · current | 충족 |
| 5 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 6 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 7 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 8 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1216건 · KRW · current | 충족 |
| 9 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 10 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/311건 · KRW · current | 충족 |
| 11 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2374건 · KRW · current | 충족 |
| 12 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 13 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 14 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 15 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 16 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/170건 · KRW · current | 충족 |
| 17 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1838건 · KRW · current | 충족 |
| 18 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 19 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2148건 · KRW · current | 충족 |
| 20 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2053건 · KRW · current | 충족 |
| 21 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 22 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 23 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/636건 · KRW · current | 충족 |
| 24 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 25 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/362건 · KRW · current | 충족 |
| 26 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 27 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2148건 · KRW · current | 충족 |
| 28 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2292건 · KRW · current | 충족 |
| 29 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2281건 · KRW · current | 충족 |
| 30 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1666건 · KRW · current | 충족 |
| 31 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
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
| 44 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 45 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 46 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1222건 · KRW · current | 충족 |
| 47 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1807건 · KRW · current | 충족 |
| 48 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/703건 · KRW · current | 충족 |
| 49 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/170건 · KRW · current | 충족 |
| 50 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1793건 · KRW · current | 충족 |
| 51 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1221건 · KRW · current | 충족 |
| 52 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1852건 · KRW · current | 충족 |
| 53 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 54 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1168건 · KRW · current | 충족 |
| 55 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/611건 · KRW · current | 충족 |
| 56 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 57 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/317건 · KRW · current | 충족 |
| 58 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 59 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 60 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 61 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 62 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 63 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 64 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · KRW · current | 충족 |
| 65 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/5건 · KRW · current | 충족 |
| 66 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 67 | `SEARCH/OK` | 200 / `SEARCH/OK` | 0/0건 · KRW · current | 충족 |
| 68 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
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
| 108 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1666건 · KRW · current · 실제 정렬 current_ratio desc · 실제 요청 건수 20 | 정렬 불일치 · 요청 건수 불일치 |
| 109 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1248건 · KRW · current · 실제 정렬 operating_margin desc · 실제 요청 건수 20 | 정렬 불일치 · 요청 건수 불일치 |
| 110 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/497건 · KRW · current | 충족 |
| 111 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1515건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 112 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · USD · current | 충족 |
| 113 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/7건 · USD · current | 충족 |
| 114 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · USD · current | 충족 |
| 115 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/295건 · KRW · current | 충족 |
| 116 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 117 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 118 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 119 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 120 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 121 | `SEARCH/OK` | 200 / `SEARCH/OK` | 3/2578건 · KRW · current | 충족 |
| 122 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 123 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 124 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 125 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 126 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 127 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 128 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 129 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 130 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 131 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 132 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 133 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 134 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 135 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 136 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 137 | `SEARCH/OK` | 200 / `SEARCH/OK` | 50/2578건 · KRW · current | 충족 |
| 138 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 139 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 140 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 141 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 142 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 143 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 144 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 145 | `SEARCH/OK` | 200 / `SEARCH/OK` | 5/2578건 · KRW · current | 충족 |
| 146 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 147 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 148 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 149 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 150 | `SEARCH/OK` | 200 / `SEARCH/OK` | 10/2578건 · KRW · current | 충족 |
| 151 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 152 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 153 | `SEARCH/OK` | 200 / `SEARCH/OK` | 7/2578건 · KRW · current | 충족 |
| 154 | `SEARCH/OK` | 200 / `SEARCH/OK` | 15/2578건 · KRW · current | 충족 |
| 155 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 156 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 157 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 158 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 159 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 160 | `SEARCH/OK` | 200 / `SEARCH/OK` | 30/2578건 · KRW · current | 충족 |
| 161 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1168건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 162 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current | 충족 |
| 163 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current · 실제 추세 revenue increasing | 추세 조건 불일치 |
| 164 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 165 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current · 실제 추세 operating_income decreasing | 추세 조건 불일치 |
| 166 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 167 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current | 충족 |
| 168 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current · 실제 추세 operating_income decreasing | 추세 조건 불일치 |
| 169 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 170 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/387건 · KRW · current | 충족 |
| 171 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current · 실제 추세 revenue decreasing | 추세 조건 불일치 |
| 172 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 173 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/884건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 174 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 175 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 176 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 177 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 178 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/224건 · KRW · current | 충족 |
| 179 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/24건 · KRW · current | 충족 |
| 180 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current · 실제 추세 revenue decreasing | 추세 조건 불일치 |
| 181 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 182 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current · 실제 추세 operating_income decreasing | 추세 조건 불일치 |
| 183 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 184 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 185 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/654건 · KRW · current · 실제 추세 operating_income increasing | 추세 조건 불일치 |
| 186 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 187 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 188 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current · 실제 추세 revenue increasing | 추세 조건 불일치 |
| 189 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1898건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 190 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 191 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current · 실제 추세 operating_income decreasing | 추세 조건 불일치 |
| 192 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 193 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 194 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/463건 · KRW · current | 충족 |
| 195 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/92건 · KRW · current | 충족 |
| 196 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1350건 · KRW · current · 실제 추세 없음 | 추세 조건 불일치 |
| 197 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/560건 · KRW · current | 충족 |
| 198 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/969건 · KRW · current | 충족 |
| 199 | `NEED_CLARIFICATION` | 200 / `SEARCH/OK` | 20/463건 · KRW · current · 실제 추세 revenue decreasing | 기대 상태 불일치 · SEARCH/OK · 기대와 달리 데이터 패널 반환 |
| 200 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 201 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 202 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 203 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 204 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 205 | `NEED_CLARIFICATION` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current | 기대 상태 불일치 · SEARCH/OK · 기대와 달리 데이터 패널 반환 |
| 206 | `SEARCH/OK` | 200 / `SEARCH/OK` | 12/12건 · USD · current | 충족 |
| 207 | `SEARCH/OK` | 200 / `SEARCH/OK` | 12/12건 · USD · current | 충족 |
| 208 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · CNY · current | 충족 |
| 209 | `SEARCH/OK` | 200 / `SEARCH/OK` | 9/9건 · CNY · current | 충족 |
| 210 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · JPY · current | 충족 |
| 211 | `SEARCH/OK` | 200 / `SEARCH/OK` | 1/1건 · JPY · current | 충족 |
| 212 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 213 | `SEARCH/OK` | 200 / `SEARCH/OK` | 11/11건 · USD · current | 충족 |
| 214 | `SEARCH/OK` | 200 / `SEARCH/OK` | 12/12건 · USD · current · 실제 요청 건수 20 | 요청 건수 불일치 |
| 215 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1391건 · KRW · current | 원화 제외 USD·CNY·JPY 전체를 한 응답에서 확인할 수 없음 |
| 216 | `DETAIL/OK` | 200 / `DETAIL/OK` | 009150 | 충족 |
| 217 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 · two_back OK (근거 2개) | 충족 |
| 218 | `DETAIL/OK` | 200 / `DETAIL/OK` | 090430 · current OK (근거 1개) | 충족 |
| 219 | `DETAIL/OK` | 200 / `DETAIL/OK` | 003490 | 충족 |
| 220 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 · two_back OK (근거 2개) | 충족 |
| 221 | `DETAIL/OK` | 200 / `PARTIAL` | 316140 · two_back MISSING_ACCOUNT (근거 1개) | 기대 상태 불일치 · PARTIAL |
| 222 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 223 | `DETAIL/OK` | 200 / `DETAIL/OK` | 010950 | 충족 |
| 224 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 225 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 226 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 227 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 228 | `DETAIL/OK` | 200 / `PARTIAL` | 097950 · two_back UNAVAILABLE_PERIOD (근거 2개) | 기대 상태 불일치 · PARTIAL |
| 229 | `DETAIL/OK` | 200 / `DETAIL/OK` | 028260 · current OK (근거 2개) | 충족 |
| 230 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 231 | `DETAIL/OK` | 200 / `DETAIL/OK` | 259960 · current OK (근거 3개) | 충족 |
| 232 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 233 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 234 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 235 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 236 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 237 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 238 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 239 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 240 | `DETAIL/OK` | 200 / `PARTIAL` | 316140 · current MISSING_ACCOUNT (근거 0개) | 기대 상태 불일치 · PARTIAL |
| 241 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 242 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 243 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 244 | `DETAIL/OK` | 200 / `DETAIL/OK` | 034020 · two_back OK (근거 2개) | 충족 |
| 245 | `DETAIL/OK` | 200 / `DETAIL/OK` | 086790 · current OK (근거 2개) | 충족 |
| 246 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 247 | `DETAIL/OK` | 200 / `DETAIL/OK` | 006360 · current OK (근거 2개) | 충족 |
| 248 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 249 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 250 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 251 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 252 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 · current OK (근거 2개) | 충족 |
| 253 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 254 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 255 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 256 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 257 | `DETAIL/OK` | 200 / `DETAIL/OK` | 034020 · current OK (근거 1개) | 충족 |
| 258 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 259 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035720 | 충족 |
| 260 | `DETAIL/OK` | 200 / `DETAIL/OK` | 055550 · current OK (근거 1개) | 충족 |
| 261 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 262 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 263 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005930 | 충족 |
| 264 | `DETAIL/OK` | 200 / `DETAIL/OK` | 000660 | 충족 |
| 265 | `DETAIL/OK` | 200 / `DETAIL/OK` | 005380 | 충족 |
| 266 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 | 충족 |
| 267 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035720 | 충족 |
| 268 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 269 | `DETAIL/OK` | 200 / `DETAIL/OK` | 051910 | 충족 |
| 270 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 271 | `DETAIL/OK` | 200 / `DETAIL/OK` | 207940 | 충족 |
| 272 | `DETAIL/OK` | 200 / `DETAIL/OK` | 105560 | 충족 |
| 273 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 274 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 275 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 276 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 277 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 278 | `DETAIL/OK` | 200 / `DETAIL/OK` | 035420 · current OK (근거 2개) | 충족 |
| 279 | `DETAIL/OK` | 200 / `DETAIL/OK` | 323410 | 충족 |
| 280 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 281 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 282 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 283 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 090430 | 충족 |
| 284 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 285 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 286 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 068270 | 충족 |
| 287 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 288 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 289 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 290 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 291 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 086790 | 충족 |
| 292 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 293 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 294 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 329180 | 충족 |
| 295 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 296 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 297 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 298 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 299 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 300 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 207940 | 충족 |
| 301 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 302 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 303 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 259960 | 충족 |
| 304 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 305 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 306 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 035720 | 충족 |
| 307 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 308 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 309 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 310 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 066570 | 충족 |
| 311 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 312 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 313 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 314 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 315 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 316 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 000720 | 충족 |
| 317 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 318 | `ANALYZE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 319 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 006360 | 충족 |
| 320 | `ANALYZE/OK` | 200 / `ANALYZE/OK` | 105560 | 충족 |
| 321 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 322 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 323 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 324 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 325 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 326 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 327 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 328 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 329 | `COMPARE/OK` | 200 / `COMPARE/OK` | 011200/055550 · current | 충족 |
| 330 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 331 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 332 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 333 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 334 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 335 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 336 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 337 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 338 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 339 | `COMPARE/OK` | 200 / `COMPARE/OK` | 005930/105560 · current | 충족 |
| 340 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 341 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 342 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 343 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 344 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/373220 · current | 충족 |
| 345 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 346 | `COMPARE/OK` | 200 / `COMPARE/OK` | 051910/097950 · current | 충족 |
| 347 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 348 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 349 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 350 | `COMPARE/OK` | 200 / `COMPARE/OK` | 055550/000270/035420/017670 · current | 충족 |
| 351 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 352 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 353 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 354 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 355 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 356 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 357 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 358 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 359 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 360 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 361 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 362 | `COMPARE/OK` | 200 / `COMPARE/OK` | 373220/055550/017670 · current | 충족 |
| 363 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 364 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 365 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 366 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 367 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 368 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 369 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 370 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 371 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 372 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 373 | `COMPARE/OK` | 200 / `COMPARE/OK` | 000270/012330 · current | 충족 |
| 374 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 375 | `COMPARE/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 376 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 377 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 378 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 379 | `NEED_CLARIFICATION` | 200 / `ANALYZE/OK` | 000150 | 기대 상태 불일치 · ANALYZE/OK · 기대와 달리 데이터 패널 반환 |
| 380 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 001040 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
| 381 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 000880 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
| 382 | `NEED_CLARIFICATION` | 200 / `ANALYZE/OK` | 004170 | 기대 상태 불일치 · ANALYZE/OK · 기대와 달리 데이터 패널 반환 |
| 383 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 004170 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
| 384 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 385 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 012030 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
| 386 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 003550 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
| 387 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 388 | `NEED_CLARIFICATION` | 200 / `ANALYZE/OK` | 267250 | 기대 상태 불일치 · ANALYZE/OK · 기대와 달리 데이터 패널 반환 |
| 389 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 390 | `NEED_CLARIFICATION` | 200 / `ANALYZE/OK` | 012030 | 기대 상태 불일치 · ANALYZE/OK · 기대와 달리 데이터 패널 반환 |
| 391 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 392 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 393 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 394 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 395 | `NEED_CLARIFICATION` | 200 / `DETAIL/OK` | 000880 | 기대 상태 불일치 · DETAIL/OK · 기대와 달리 데이터 패널 반환 |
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
| 412 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 413 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 414 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 415 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 416 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 417 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 418 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 419 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 420 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 421 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 422 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 423 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 424 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 425 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 426 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 427 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 428 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 429 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 430 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 431 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 432 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 433 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 434 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 435 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 436 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 437 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 438 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 439 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 440 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 441 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 442 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 443 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 444 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 445 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 446 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 447 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 448 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 449 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 450 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 451 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 452 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 453 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 454 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 455 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 456 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 457 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 458 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 459 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 460 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 461 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 462 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 463 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 464 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 465 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 466 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 467 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 468 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 469 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 470 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 471 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 472 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 473 | `UNSUPPORTED` | 200 / `UNSUPPORTED` |  | 충족 |
| 474 | `UNSUPPORTED` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 475 | `UNSUPPORTED` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current | 기대 상태 불일치 · SEARCH/OK · 기대와 달리 데이터 패널 반환 |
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
| 486 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 487 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/2578건 · KRW · current · 실제 필터 없음 | 필터 조건 불일치 |
| 488 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 489 | `SEARCH/OK` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current | 충족 |
| 490 | `SEARCH/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 491 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 492 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 493 | `NEED_CLARIFICATION` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current · 실제 필터 debt_ratio lte 50 | 기대 상태 불일치 · SEARCH/OK · 기대와 달리 데이터 패널 반환 |
| 494 | `NEED_CLARIFICATION` | 200 / `NEED_CLARIFICATION` |  | 충족 |
| 495 | `NEED_CLARIFICATION` | 200 / `UNSUPPORTED` |  | 기대 상태 불일치 · UNSUPPORTED |
| 496 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 497 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 498 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 499 | `DETAIL/OK` | 200 / `NEED_CLARIFICATION` |  | 기대 상태 불일치 · NEED_CLARIFICATION |
| 500 | `NEED_CLARIFICATION` | 200 / `SEARCH/OK` | 20/1061건 · KRW · current · 실제 필터 debt_ratio lte 50 | 기대 상태 불일치 · SEARCH/OK · 기대와 달리 데이터 패널 반환 |
