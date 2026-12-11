# FinSight AI 시험 결과

시험 ID와 합격 기준은 시험 계획을 따릅니다. 실행 환경, 명령, 경고, 관측 결과는 각 상세 기록에 남깁니다. [시험 계획](../../docs/07_TEST_PLAN.md)

| 시험 ID | 기능 ID | 검증 범위 | 기준 커밋 | 최신 관측 결과 | 상태 | 담당 |
|---|---|---|---|---|---|---|
| T06 | F06 | 실제 LLM 분석 보고서 회귀 | `dev` / `4f87a42` | 5/5 통과 · 경고 1건 · 11.26초 | PASS | C · [상세 실행 기록](testing/live-llm.md) |
| T07 | F07 | SQLite 기반 Agent 자연어 질의 | `dev` / `949475b` | HTTP API 16/16 확인 · 관련 회귀 테스트 78개 통과 | PASS | C · [Agent 질의 검증 기록](testing/agent-query.md) |
| T07 | F07 | 기업 비교 후 차이 분석을 요청하는 자연어 질의 | 작업 트리 | 실제 SQLite API `COMPARE / OK` · 비교 항목 15개 · 관련 테스트 86개 통과 | PASS | C · [추가 검증 기록](testing/comparison-and-screening.md) |
| T05 / T06 | F05 / F06 | 선택 기업 전체의 종합 비교 보고서 | 작업 트리 | 실제 SQLite 5개 기업 × 15개 항목 · 선택 순서 변경 시 본문 동일 · 비교·생성기 테스트 42개 통과 | PASS | C · [추가 검증 기록](testing/comparison-and-screening.md) |
| T02 / T03 | F02 / F03 | 검색 결과 지표별 중앙값 | 작업 트리 | 실제 SQLite 2,578건 · 6개 지표 중앙값 확인 · 검색 테스트 12개 통과 | 내부 계산 확인 · 화면 미연결 | C · [추가 검증 기록](testing/comparison-and-screening.md) |
| T06 | F06 | 단일 기업 상세 요약의 전기 대비 해석 | `dev` / `654b067` | 실제 삼성전자 전기·당기 근거 확인 · 변화량, 결측 처리, 근거 없는 원인 거부 검증 | PASS | C · [재무 분석 보고서 검증](testing/analysis-report-regression.md) |
| T05 / T06 | F05 / F06 | 기업별 종합 해석과 요청별 상세 비교 | `dev` / `654b067` | 실제 SQLite 4개 기업 · 기본 지표 카드 0개, 전체 15개, ROE 지정 1개 · 최종 백엔드 340개 통과 | PASS | C · [재무 분석 보고서 검증](testing/analysis-report-regression.md) |
| T07 | F07 | 첨부 Agent 예시 질문 100건 | `dev` / `5b49493` | 실제 SQLite·규칙 기반 HTTP 응답 · 사용자 의도 충족 84건, 미충족 16건 · 비지원·위험 입력 17건 모두 차단 | 84/100 충족 | C · [질문별 전체 결과](testing/agent-example-questions.md) |
| T07 | F07 | 첨부 Agent 예시 질문 수정 후 재검증 | 작업 트리 | 실제 SQLite·규칙 기반 HTTP 응답 · 기존 미충족 16건 개선, 기존 충족 84건 유지 · 백엔드 358개 통과 | 100/100 충족 | C · [재검증 기록](testing/agent-example-questions-retest.md) |

기존 T06 실제 LLM 회귀는 합성 재무 데이터로 실행했습니다. T07의 API 확인은 실제 SQLite와 규칙 기반 Agent 계획으로 실행했습니다. 추가 검증 기록에는 자동 시험 결과와 사용자 화면 관찰 범위를 함께 남겼습니다.
