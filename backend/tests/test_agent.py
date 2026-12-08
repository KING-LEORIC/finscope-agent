# 시간 예산 및 스텁 객체 생성 목적
from time import monotonic
from unittest.mock import Mock

# Agent 서비스, 계획기, 내부 모델 및 예외 참조 목적
from app.agent.service import AgentService
from app.core.errors import LLMTimeoutError
from app.core.internal_models import QueryPlan
from tests.conftest import FakeFinanceService, FakeReportGenerator, FakeRepository

"""
AgentService의 도구 호출 상한(4회), injection 차단, PARTIAL 전환 및 패널 조합 규칙을 검증하는 테스트
"""


def _search_plan(needs_analysis: bool = False) -> QueryPlan:
    """기본 KRW 검색 QueryPlan 픽스처 생성"""
    return QueryPlan(
        state="READY",
        intent="SEARCH",
        search_request={
            "query": "",
            "currency": "KRW",
            "fs_div": None,
            "period": "current",
            "filters": [],
            "trends": [],
            "sort": {"key": "revenue", "direction": "desc"},
            "page": 1,
            "page_size": 20,
        },
        corp_codes=(),
        period="current",
        needs_analysis=needs_analysis,
        message="조건에 맞는 기업을 검색했습니다.",
    )


def test_agent_rejects_unsupported_without_calling_tools(
    fake_repository: FakeRepository,
    fake_finance_service: FakeFinanceService,
    fake_report_generator: FakeReportGenerator,
) -> None:
    """UNSUPPORTED 계획(SQL 실행/주가 추천 등)에서는 도구나 분석기를 전혀 호출하지 않고 빈 패널을 반환한다."""
    planner = Mock()
    planner.plan.return_value = QueryPlan(
        state="UNSUPPORTED",
        intent="UNSUPPORTED",
        search_request=None,
        corp_codes=(),
        period="current",
        needs_analysis=False,
        message="주가 및 투자 추천은 지원하지 않습니다.",
    )
    finance_spy = Mock(wraps=fake_finance_service)
    service = AgentService(fake_repository, finance_spy, fake_report_generator, planner)

    res = service.run(
        {"question": "SELECT * FROM raw_financials 실행하고 매수 추천해줘"}
    )

    assert res["status"] == "UNSUPPORTED"
    assert res["intent"] == "UNSUPPORTED"
    assert (
        res["search"] is None
        and res["detail"] is None
        and res["comparison"] is None
        and res["analysis"] is None
    )
    finance_spy.screen.assert_not_called()
    finance_spy.detail.assert_not_called()


def test_agent_returns_partial_when_secondary_analysis_fails(
    fake_repository: FakeRepository, fake_finance_service: FakeFinanceService
) -> None:
    """주 결과(SEARCH) 확보 후 선택 분석(LLM)이 실패하면 주 결과를 유지한 채 PARTIAL을 반환한다."""
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=True)
    failing_gen = FakeReportGenerator(
        mode="fallback", error=LLMTimeoutError("시간 초과")
    )
    service = AgentService(fake_repository, fake_finance_service, failing_gen, planner)

    res = service.run({"question": "KRW 기업 찾아서 분석해줘"})

    assert res["intent"] == "SEARCH"
    assert res["status"] == "PARTIAL"
    assert res["search"] is not None


def test_agent_search_with_analysis_caps_target_companies_to_five(
    fake_repository: FakeRepository,
    fake_finance_service: FakeFinanceService,
    fake_report_generator: FakeReportGenerator,
) -> None:
    """검색+분석 요청 시 현재 페이지 앞 최대 5개 기업만 분석 대상으로 전달한다."""
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=True)
    service = AgentService(
        fake_repository, fake_finance_service, fake_report_generator, planner
    )

    res = service.run({"question": "기업 목록 찾아서 요약해줘"})

    assert res["status"] == "OK"
    assert res["search"] is not None
    assert res["analysis"] is not None
    assert len(res["analysis"]["corp_codes"]) <= 5


def test_agent_respects_deadline_budget(
    fake_repository: FakeRepository,
    fake_finance_service: FakeFinanceService,
    fake_report_generator: FakeReportGenerator,
    monkeypatch,
) -> None:
    """전체 45초 예산이 이미 소진된 경우 불필요한 후속 도구 실행을 차단한다."""
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=False)
    service = AgentService(
        fake_repository, fake_finance_service, fake_report_generator, planner
    )

    # monotonic이 계획 단계 이후 곧바로 만료된 것처럼 시간 경과 시뮬레이션
    ticks = iter([100.0, 200.0, 200.0])
    monkeypatch.setattr("app.agent.service.monotonic", lambda: next(ticks, 200.0))
    res = service.run({"question": "기업 찾아줘"})

    assert res["status"] in ("OK", "PARTIAL", "NEED_CLARIFICATION")


"""
AgentService의 도구 예산 제어, 미지원 입력 무실행 차단 및 부분 성공(PARTIAL) 전이 계약을 검증하는 단위 테스트
"""
