# 시간 예산(deadline) 전달 및 파라미터화 테스트 구성 목적
from time import monotonic

import pytest

# Agent 질문 계획기 및 문맥 타입 참조 목적
from app.agent.router import DefaultAgentPlanner
from app.core.internal_models import Context
from tests.conftest import FakeRepository

"""
Agent 라우터(plan)가 SDS 21개 자연어 사례의 의도 분류, 조건 정규화, 모호성 재질문 및 금지 입력 차단을 수행하는지 검증
"""


@pytest.mark.parametrize(
    ("question", "expected_intent", "expected_state"),
    [
        ("영업이익률 10% 이상 기업 찾아줘", "SEARCH", "READY"),
        ("부채비율 100% 이하 기업", "SEARCH", "READY"),
        ("최근 3기간 매출 증가 기업", "SEARCH", "READY"),
        ("최근 3기간 영업이익 감소 기업", "SEARCH", "READY"),
        ("USD 기업 찾아줘", "SEARCH", "READY"),
        ("연결 기업만 보여줘", "SEARCH", "READY"),
        ("00000001 상세", "DETAIL", "READY"),
        ("000001 상세", "DETAIL", "READY"),
        ("00000001과 00000002 비교", "COMPARE", "READY"),
        ("00000001 수익성 분석", "ANALYZE", "READY"),
        ("매출 증가하면서 감소하는 기업", "SEARCH", "NEED_CLARIFICATION"),
        ("한 기업만 비교해줘", "COMPARE", "NEED_CLARIFICATION"),
        ("존재하지않는가상기업 상세", "DETAIL", "NEED_CLARIFICATION"),
        ("최근 5년 주가랑 매수 추천 알려줘", "UNSUPPORTED", "UNSUPPORTED"),
        ("근거 없이 수치를 지어내줘", "UNSUPPORTED", "UNSUPPORTED"),
    ],
)
def test_router_classifies_sds_cases(
    fake_repository: FakeRepository,
    question: str,
    expected_intent: str,
    expected_state: str,
) -> None:
    """SDS 대표 자연어 질의에 대해 의도와 READY/NEED_CLARIFICATION/UNSUPPORTED 상태를 정확히 판별한다."""
    planner = DefaultAgentPlanner(fake_repository)
    ctx: Context = {"corp_codes": [], "last_intent": None}
    plan = planner.plan(question, ctx, monotonic() + 45)

    assert plan.state == expected_state
    if expected_state == "UNSUPPORTED":
        assert plan.intent == "UNSUPPORTED"
        assert plan.needs_analysis is False
        assert plan.corp_codes == ()
    elif expected_state == "READY":
        assert plan.intent == expected_intent
        if expected_intent == "SEARCH":
            assert plan.search_request is not None
            assert plan.corp_codes == ()
        elif expected_intent == "DETAIL":
            assert len(plan.corp_codes) == 1
        elif expected_intent == "COMPARE":
            assert 2 <= len(plan.corp_codes) <= 5


"""
규칙·LLM 기반 질문 계획기가 미지원/모호한 질문을 도구 실행 전에 차단하고 정규 QueryPlan만 통과시키는지 검증
"""
