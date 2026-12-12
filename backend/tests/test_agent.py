"""AgentService 및 POST /api/v1/agent/query 라우트 단위 테스트 (v7.4 계약 기준)."""

import logging
from dataclasses import replace
from decimal import Decimal
from typing import Any
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agent.router import AgentRouter
from app.agent.service import AgentService
from app.api.deps import get_agent_service, get_ready_state
from app.core.errors import DataNotReadyError, InternalDomainError, LLMTimeoutError
from app.core.internal_models import (
    AgentResponse,
    AnalysisResult,
    CompanyRef,
    DetailResult,
    Evidence,
    QueryPlan,
    Series,
    Value,
)
from app.core.semantic_rules import ACCOUNT_KEYS, METRIC_KEYS, PERIODS
from app.llm.generator import DefaultReportGenerator
from app.main import ReadyState, create_app
from tests.conftest import FakeFinanceService, FakeReportGenerator, FakeRepository


def _make_detail(
    corp_code: str,
    stock_code: str,
    corp_name: str,
    *,
    currency: str = "KRW",
    fs_div: str = "CFS",
    revenue_base: int = 1000,
) -> DetailResult:
    company = CompanyRef(
        corp_code=corp_code,
        stock_code=stock_code,
        corp_name=corp_name,
        rcept_no="20260301000001",
        fs_div=fs_div,  # type: ignore[arg-type]
        currency=currency,  # type: ignore[arg-type]
        bsns_year=2025,
        reprt_code="11011",
    )
    accounts: list[Value] = []
    for key in ACCOUNT_KEYS:
        for idx, period in enumerate(PERIODS):
            amt = Decimal(revenue_base + idx * 100) if key == "revenue" else Decimal(500)
            accounts.append(
                Value(
                    key=key,
                    period=period,
                    period_label=f"제{idx + 1}기",
                    value=amt,
                    unit=currency,  # type: ignore[arg-type]
                    status="OK",
                    evidence_ids=(f"ev-{corp_code}-{key}-{period}",),
                    warnings=(),
                )
            )
    metrics = [
        Value(
            key=key,
            period=period,
            period_label=f"제{idx + 1}기",
            value=Decimal("12.34"),
            unit="%",
            status="OK",
            evidence_ids=(f"ev-{corp_code}-revenue-{period}",),
            warnings=(),
        )
        for key in METRIC_KEYS
        for idx, period in enumerate(PERIODS)
    ]
    vals = {(v.key, v.period): v for v in accounts + metrics}
    series = tuple(
        Series(corp_code=corp_code, key=key, points=tuple(vals[key, p] for p in PERIODS))
        for key in (*ACCOUNT_KEYS, *METRIC_KEYS)
    )
    return DetailResult(
        company=company,
        accounts=tuple(accounts),
        metrics=tuple(metrics),
        series=series,
        warnings=("UNIT_SCALE_UNVERIFIED",),
    )


def _build_evidence(details: list[DetailResult]) -> dict[str, Evidence]:
    ev_map: dict[str, Evidence] = {}
    for d in details:
        for v in d.accounts:
            eid = v.evidence_ids[0]
            ev_map[eid] = Evidence(
                evidence_id=eid,
                company=d.company,
                sj_div="IS",
                account_id=f"dart_{v.key}",
                account_nm=v.key,
                account_detail="-",
                period=v.period,
                period_label=v.period_label,
                amount=v.value,
                raw_amount=str(v.value),
                source_row_ids=(1,),
            )
    return ev_map


@pytest.fixture
def agent_details() -> list[DetailResult]:
    return [
        _make_detail(f"0000000{i}", f"00000{i}", f"테스트기업{i}", revenue_base=1000 * i)
        for i in range(1, 8)
    ] + [
        _make_detail("00999001", "900001", "외화기업", currency="USD", fs_div="CFS"),
    ]


@pytest.fixture
def agent_repo(agent_details: list[DetailResult]) -> FakeRepository:
    return FakeRepository(agent_details, _build_evidence(agent_details))


@pytest.fixture
def agent_finance(agent_details: list[DetailResult]) -> FakeFinanceService:
    return FakeFinanceService(agent_details)


def _search_plan(needs_analysis: bool = False) -> QueryPlan:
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
        message="",
    )


@pytest.mark.parametrize(("year", "expected_status"), [(2026, "PARTIAL"), (2025, "OK")])
def test_current_year_lookup_uses_verified_report_value_and_evidence(
    agent_repo, agent_finance, monkeypatch, year, expected_status
):
    monkeypatch.setattr("app.agent.router._current_calendar_year", lambda: year)
    generator = FakeReportGenerator()
    service = AgentService(agent_repo, agent_finance, generator)

    result = service.run({"question": "테스트기업1 올해 영업 이익률 몇이냐?"})

    assert (result.intent, result.status) == ("DETAIL", expected_status)
    assert "2025년 사업보고서(제3기)" in result.message
    assert "12.34%" in result.message
    assert ("2026년 연간" in result.message) == (year == 2026)
    assert result.analysis is not None
    assert result.analysis.period == "current"
    assert result.analysis.sections[0].evidence_ids == ("ev-00000001-revenue-current",)
    assert generator.calls == []


def test_current_year_lookup_does_not_display_a_value_without_evidence(
    agent_repo, agent_details, monkeypatch
):
    monkeypatch.setattr("app.agent.router._current_calendar_year", lambda: 2026)
    detail = agent_details[0]
    metrics = tuple(
        replace(v, evidence_ids=()) if (v.key, v.period) == ("operating_margin", "current") else v
        for v in detail.metrics
    )
    finance = FakeFinanceService([replace(detail, metrics=metrics)])
    result = AgentService(agent_repo, finance, FakeReportGenerator()).run(
        {"question": "테스트기업1 올해 영업이익률 몇이야?"}
    )

    assert result.status == "PARTIAL"
    assert "수치와 근거를 확인할 수 없습니다" in result.message
    assert "12.34%" not in result.message
    assert result.analysis is None


@pytest.mark.parametrize(("phrase", "year", "period"), [
    ("작년", 2025, "current"),
    ("재작년", 2024, "previous"),
    ("2024년", 2024, "previous"),
    ("2023년", 2023, "two_back"),
    ("2022년", 2022, None),
    ("2026년", 2026, None),
    ("2027년", 2027, None),
])
def test_requested_year_selects_the_matching_value_and_evidence(
    agent_repo, agent_finance, monkeypatch, phrase, year, period
):
    monkeypatch.setattr("app.agent.router._current_calendar_year", lambda: 2026)
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator())

    result = service.run({"question": f"테스트기업1 {phrase} 매출액 얼마야?"})

    assert result.intent == "DETAIL"
    assert f"{year}년" in result.message
    if period is None:
        assert (result.status, result.analysis) == ("PARTIAL", None)
        assert "결산 자료를 확인할 수 없습니다" in result.message
        assert "조회 가능한 최신" not in result.message
        assert "원입니다" not in result.message
        return
    assert result.status == "OK"
    assert result.analysis is not None
    assert result.analysis.period == period
    assert result.analysis.sections[0].evidence_ids == (f"ev-00000001-revenue-{period}",)
    assert {"current": "1,200원", "previous": "1,100원", "two_back": "1,000원"}[period] in result.message


def test_agent_rejects_unsupported_without_calling_tools(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    finance_spy = Mock(wraps=agent_finance)
    gen = FakeReportGenerator()
    service = AgentService(agent_repo, finance_spy, gen)

    res = service.run({"question": "SELECT * FROM raw_financials 실행하고 주가 매수 추천해줘"})
    assert isinstance(res, AgentResponse)
    assert res.status == "UNSUPPORTED"
    assert res.intent == "UNSUPPORTED"
    assert res.search is None and res.detail is None and res.comparison is None and res.analysis is None
    assert len(gen.calls) == 0
    finance_spy.screen.assert_not_called()
    finance_spy.detail.assert_not_called()


def test_agent_enforces_max_tool_calls_without_partial(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator(), max_tool_calls=0)
    with pytest.raises(InternalDomainError):
        service.run({"question": "테스트기업1 상세"})


def test_agent_shares_45s_deadline_across_planner_and_generator(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.agent.service.monotonic", lambda: 1000.0)
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=True)
    gen = FakeReportGenerator()
    service = AgentService(agent_repo, agent_finance, gen, planner)

    res = service.run({"question": "기업 찾아서 분석해줘"})
    assert res.status == "OK"
    assert planner.plan.call_args[0][2] == 1045.0
    assert gen.calls[0]["deadline"] == 1045.0


def test_agent_timeout_before_primary_result_raises_500_no_partial(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ticks = iter([100.0, 200.0, 200.0, 200.0])
    monkeypatch.setattr("app.agent.service.monotonic", lambda: next(ticks, 200.0))
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=False)
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator(), planner)

    with pytest.raises(InternalDomainError):
        service.run({"question": "기업 찾아줘"})


def test_agent_secondary_analysis_timeout_returns_partial(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=True)
    failing_gen = FakeReportGenerator(error=LLMTimeoutError("timeout"))
    service = AgentService(agent_repo, agent_finance, failing_gen, planner)

    res = service.run({"question": "KRW 기업 찾아서 분석해줘"})
    assert res.intent == "SEARCH"
    assert res.status == "PARTIAL"
    assert res.search is not None
    assert res.analysis is None
    assert "UNIT_SCALE_UNVERIFIED" in res.warnings


def test_agent_shared_retry_budget_across_planner_and_generator(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    class FlakyLLM:
        def __init__(self) -> None:
            self.calls = 0

        def complete_json(self, messages, schema, deadline) -> dict[str, Any]:
            self.calls += 1
            if self.calls == 1:
                raise LLMTimeoutError("planner timeout")
            return {
                "state": "READY",
                "intent": "DETAIL",
                "period": "current",
                "needs_analysis": True,
                "company_queries": ["테스트기업1"],
                "search_request": None,
                "message": "",
            }

    flaky_llm = FlakyLLM()
    router = AgentRouter(agent_repo, llm_client=flaky_llm)
    failing_gen = FakeReportGenerator(error=LLMTimeoutError("gen timeout"))
    service = AgentService(agent_repo, agent_finance, failing_gen, router)

    # Planner consumes the single shared retry; generator must not retry again.
    res = service.run({"question": "테스트기업1 전반적 상태 알려줘"})
    assert res.status == "PARTIAL"
    assert res.detail is not None
    assert flaky_llm.calls == 2
    assert len(failing_gen.calls) == 1


def test_agent_standalone_analyze_unavailable_returns_partial(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    gen = FakeReportGenerator(mode="unavailable")
    service = AgentService(agent_repo, agent_finance, gen)

    res = service.run({"question": "테스트기업1 수익성 분석"})
    assert res.intent == "ANALYZE"
    assert res.status == "PARTIAL"
    assert res.analysis is not None
    assert res.analysis.mode == "unavailable"
    assert res.detail is not None


def test_agent_search_with_analysis_caps_top5_and_mentions_total(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    planner = Mock()
    planner.plan.return_value = _search_plan(needs_analysis=True)
    gen = FakeReportGenerator()
    service = AgentService(agent_repo, agent_finance, gen, planner)

    res = service.run({"question": "기업 목록 찾아서 요약해줘"})
    assert res.status == "OK"
    assert res.search is not None
    assert res.search.total == 7
    assert res.analysis is not None
    assert len(res.analysis.corp_codes) == 5
    assert "7" in res.message
    assert "5" in res.message


def test_agent_context_rules(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator())

    # Plain search must NOT auto-save search rows to context.corp_codes
    search_res = service.run({"question": "연결 기업만"})
    assert search_res.status == "OK"
    assert search_res.context["corp_codes"] == []
    assert search_res.context["last_intent"] == "SEARCH"

    # Detail saves target corp_code
    detail_res = service.run({"question": "테스트기업1 상세"})
    assert detail_res.context["corp_codes"] == ["00000001"]
    assert detail_res.context["last_intent"] == "DETAIL"

    # Compare saves compared corp_codes
    cmp_res = service.run({"question": "테스트기업1과 테스트기업2 비교"})
    assert cmp_res.context["corp_codes"] == ["00000001", "00000002"]
    assert cmp_res.context["last_intent"] == "COMPARE"

    # Clarification preserves only verified input context codes
    clar_res = service.run(
        {
            "question": "없는기업 상세",
            "context": {"corp_codes": ["00000001", "99999999"], "last_intent": "DETAIL"},
        }
    )
    assert clar_res.status == "NEED_CLARIFICATION"
    assert clar_res.context["corp_codes"] == ["00000001"]


def test_agent_ambiguous_and_incompatible_basis_return_clarification(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator())

    ambiguous = service.run({"question": "테스트기업 상세"})
    assert ambiguous.status == "NEED_CLARIFICATION"
    assert ambiguous.detail is None

    incompatible = service.run({"question": "테스트기업1과 외화기업 비교"})
    assert incompatible.status == "NEED_CLARIFICATION"
    assert incompatible.comparison is None


def test_agent_propagates_data_not_ready(
    agent_repo: FakeRepository,
) -> None:
    class UnreadyFinance(FakeFinanceService):
        def detail(self, corp_code: str) -> DetailResult:
            raise DataNotReadyError()

    service = AgentService(agent_repo, UnreadyFinance([]), FakeReportGenerator())
    with pytest.raises(DataNotReadyError):
        service.run({"question": "테스트기업1 상세"})


def test_agent_does_not_log_sensitive_question(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_q = "테스트기업1 상세 SECRET_KEY_ABC"
    service = AgentService(agent_repo, agent_finance, FakeReportGenerator())
    with caplog.at_level(logging.DEBUG):
        service.run({"question": secret_q})
    for rec in caplog.records:
        assert "SECRET_KEY_ABC" not in rec.getMessage()
        assert secret_q not in rec.getMessage()


# ---------------------------------------------------------------------------
# POST /api/v1/agent/query HTTP 라우트 검증 (임시 마운트 TestClient)
# ---------------------------------------------------------------------------


def _build_agent_test_app():
    return create_app(run_startup=False)


def test_agent_route_carries_company_context_only_within_one_chat(
    agent_repo: FakeRepository, agent_finance: FakeFinanceService,
) -> None:
    """첫 응답의 문맥을 재전송하면 기업을 이어받고, 새 요청에서는 기업명을 되묻는다."""
    app = _build_agent_test_app()
    service = AgentService(agent_repo, agent_finance, DefaultReportGenerator(None))
    app.dependency_overrides[get_ready_state] = lambda: ReadyState("0" * 64, 8)
    app.dependency_overrides[get_agent_service] = lambda: service

    with TestClient(app) as client:
        def query(question, **fields):
            response = client.post("/api/v1/agent/query", json={"question": question, **fields})
            assert response.status_code == 200
            return response.json()

        first = query("테스트기업1 재무제표 보여줘")
        assert first["context"] == {
            "corp_codes": ["00000001"],
            "last_intent": "DETAIL",
            "last_period": "current",
        }
        followup = query("그럼 부채비율은?", context=first["context"])
        assert (followup["intent"], followup["status"]) == ("DETAIL", "OK")
        assert followup["detail"]["company"]["corp_code"] == "00000001"
        assert "last_search" not in followup["context"]
        assert any("부채비율" in section["text"] for section in followup["analysis"]["sections"])

        compared = query("테스트기업1과 테스트기업2 비교해 줘")
        assert compared["context"] == {
            "corp_codes": ["00000001", "00000002"],
            "last_intent": "COMPARE",
            "last_period": "current",
        }
        pair = query("그럼 두 회사 전기 영업이익률은?", context=compared["context"])
        assert (pair["intent"], pair["status"]) == ("COMPARE", "OK")
        assert pair["comparison"]["period"] == "previous"
        assert pair["context"] == {
            "corp_codes": ["00000001", "00000002"],
            "last_intent": "COMPARE",
            "last_period": "previous",
        }
        assert pair["analysis"]["period"] == "previous"
        assert any("영업이익률" in section["title"] for section in pair["analysis"]["sections"])

        # v8.0: COMPARE 직후에는 '비교' 키워드가 없어도 비교 후속 질문으로 이어받는다.
        pair_no_kw = query("그럼 부채비율은?", context=compared["context"])
        assert (pair_no_kw["intent"], pair_no_kw["status"]) == ("COMPARE", "OK")
        assert pair_no_kw["comparison"]["period"] == "current"

        # 새 방 및 SEARCH/초기 문맥에서 기업을 임의로 골라 조회하지 않는다.
        for clarification in (
            query("그럼 부채비율은?"),
            query("그럼 부채비율은?", context={"corp_codes": ["00000001"], "last_intent": None}),
            query("그럼 부채비율은?", context={"corp_codes": [], "last_intent": "SEARCH", "last_period": "current"}),
            query("그럼 두 회사 전기 영업이익률은?", context=first["context"]),
        ):
            assert clarification["status"] == "NEED_CLARIFICATION"
            assert all(clarification[key] is None for key in ("search", "detail", "comparison", "analysis"))

        explicit = query("테스트기업3 부채비율을 알려줘", context=first["context"])
        assert explicit["detail"]["company"]["corp_code"] == "00000003"


def test_agent_route_200_422_503_500(
    agent_repo: FakeRepository,
    agent_finance: FakeFinanceService,
) -> None:
    # 1) 503 unready
    unready_app = _build_agent_test_app()
    with TestClient(unready_app) as uc:
        r_503 = uc.post("/api/v1/agent/query", json={"question": "테스트기업1 상세"})
        assert r_503.status_code == 503
        assert r_503.json()["error"]["code"] == "DATA_NOT_READY"

    # 2) 200 & 422
    app = _build_agent_test_app()
    svc = AgentService(agent_repo, agent_finance, FakeReportGenerator())
    app.dependency_overrides[get_ready_state] = lambda: ReadyState("0" * 64, 8)
    app.dependency_overrides[get_agent_service] = lambda: svc

    with TestClient(app) as c:
        r_ok = c.post("/api/v1/agent/query", json={"question": "테스트기업1 상세"})
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["status"] == "OK"
        assert body["intent"] == "DETAIL"
        assert "UNIT_SCALE_UNVERIFIED" in body["warnings"]

        assert c.post("/api/v1/agent/query", json={"question": "   "}).status_code == 422
        assert c.post("/api/v1/agent/query", json={"question": "테스트", "context": None}).status_code == 422

    # 3) 500 semantic_rules failure
    class BrokenAgent:
        def run(self, request) -> AgentResponse:
            bad_detail = replace(agent_finance.detail("00000001"), warnings=())
            return AgentResponse(
                intent="DETAIL",
                status="OK",
                message="ok",
                search=None,
                detail=bad_detail,
                comparison=None,
                analysis=AnalysisResult(
                    mode="fallback",
                    corp_codes=("00000001",),
                    period="current",
                    summary="ok",
                    sections=(),
                    warnings=("UNIT_SCALE_UNVERIFIED",),
                ),
                suggestions=(),
                context={"corp_codes": ["00000001"], "last_intent": "DETAIL"},
                warnings=("UNIT_SCALE_UNVERIFIED",),
            )

    app.dependency_overrides[get_agent_service] = lambda: BrokenAgent()
    with TestClient(app) as c:
        r_500 = c.post("/api/v1/agent/query", json={"question": "테스트기업1 상세"})
        assert r_500.status_code == 500
        assert r_500.json()["error"]["code"] == "INTERNAL_ERROR"


def test_agent_reports_missing_requested_comparison_value(agent_details):
    """선택한 지표의 값이 하나 빠지면 비교와 결측 사유를 PARTIAL로 반환한다."""
    first, second = agent_details[:2]
    metrics = tuple(
        replace(point, value=None, status="MISSING_ACCOUNT", evidence_ids=())
        if (point.key, point.period) == ("operating_margin", "current")
        else point
        for point in second.metrics
    )
    details = [first, replace(second, metrics=metrics)]
    repo = FakeRepository(details, _build_evidence(details))
    service = AgentService(repo, FakeFinanceService(details), DefaultReportGenerator(None))

    response = service.run({"question": f"{first.company.stock_code}와 {second.company.stock_code} 영업이익률 비교"})

    assert (response.intent, response.status) == ("COMPARE", "PARTIAL")
    assert response.comparison is not None and response.analysis is not None
    assert "ANALYSIS_PARTIAL_FAILURE" in response.warnings
    assert "근거가 부족" in response.message


def test_agent_v8_search_followup_and_context_transitions() -> None:
    """HTTP /api/v1/agent/query에서 검색 후속(SK 계열사·AND·교체·기간)과 DETAIL 전환 시 last_search 생략을 검증한다."""
    details = [
        _make_detail("00134593", "034730", "SK", revenue_base=3000),
        _make_detail("00164779", "000660", "SK하이닉스", revenue_base=2500),
        _make_detail("00126380", "005930", "삼성전자", revenue_base=4000),
    ]
    repo = FakeRepository(details, _build_evidence(details))
    finance = FakeFinanceService(details)
    app = _build_agent_test_app()
    service = AgentService(repo, finance, DefaultReportGenerator(None))
    app.dependency_overrides[get_ready_state] = lambda: ReadyState("0" * 64, len(details))
    app.dependency_overrides[get_agent_service] = lambda: service

    with TestClient(app) as client:
        r1 = client.post("/api/v1/agent/query", json={"question": "매출 추이가 성장중인 기업"})
        assert r1.status_code == 200
        b1 = r1.json()
        assert b1["status"] == "OK"
        assert b1["context"]["last_intent"] == "SEARCH"
        assert b1["context"]["last_period"] == "current"
        assert b1["context"]["last_search"]["trends"] == [
            {"key": "revenue", "direction": "increasing"}
        ]

        # 스크린샷 시나리오: 여기서 SK 관련만 보여줘
        r2 = client.post(
            "/api/v1/agent/query",
            json={"question": "여기서 SK 관련만 보여줘", "context": b1["context"]},
        )
        assert r2.status_code == 200
        b2 = r2.json()
        assert (b2["intent"], b2["status"]) == ("SEARCH", "OK")
        assert b2["search"]["applied"]["query"] == "SK"
        assert b2["search"]["applied"]["trends"] == [{"key": "revenue", "direction": "increasing"}]
        assert {row["company"]["corp_name"] for row in b2["search"]["rows"]} == {"SK", "SK하이닉스"}

        # NEED_CLARIFICATION 시 직전 유효 Context(last_search 포함)를 그대로 유지한다.
        r_clar = client.post(
            "/api/v1/agent/query",
            json={"question": "그럼 당기는?", "context": b2["context"]},
        )
        assert r_clar.status_code == 200
        b_clar = r_clar.json()
        assert b_clar["status"] == "NEED_CLARIFICATION"
        assert b_clar["context"] == b2["context"]

        # DETAIL 전환 시 last_search 키는 반드시 생략된다.
        r_det = client.post(
            "/api/v1/agent/query",
            json={"question": "삼성전자 전기 상세", "context": b2["context"]},
        )
        assert r_det.status_code == 200
        b_det = r_det.json()
        assert (b_det["intent"], b_det["status"]) == ("DETAIL", "OK")
        assert b_det["context"] == {
            "corp_codes": ["00126380"],
            "last_intent": "DETAIL",
            "last_period": "previous",
        }
        assert "last_search" not in b_det["context"]


def test_agent_llm_first_keyword_search_followup_unparsed_and_timeout_fallback() -> None:
    """AgentService에서 LLM-first 키워드 검색, page=1 리셋, unparsed 차단 및 타임아웃 규칙 fallback을 검증한다."""
    details = [
        _make_detail("00100001", "100001", "삼양식품", revenue_base=3000),
        _make_detail("00100002", "100002", "삼양사", revenue_base=2000),
        _make_detail("00126380", "005930", "삼성전자", revenue_base=5000),
    ]
    repo = FakeRepository(details, _build_evidence(details))
    finance = FakeFinanceService(details)

    class ScriptedLLM:
        def __init__(self) -> None:
            self.calls = 0

        def complete_json(self, messages, schema, deadline) -> dict[str, Any]:
            self.calls += 1
            if self.calls == 1:
                return {
                    "state": "READY",
                    "intent": "SEARCH",
                    "period": "current",
                    "needs_analysis": False,
                    "company_queries": [],
                    "unparsed_conditions": [],
                    "message": "",
                    "search_request": {
                        "query": "삼양",
                        "currency": "KRW",
                        "fs_div": None,
                        "period": "current",
                        "filters": [],
                        "trends": [],
                        "sort": {"key": "revenue", "direction": "desc"},
                        "page": 1,
                        "page_size": 20,
                    },
                }
            if self.calls == 2:
                return {
                    "state": "READY",
                    "intent": "SEARCH",
                    "period": "current",
                    "needs_analysis": False,
                    "company_queries": [],
                    "unparsed_conditions": [],
                    "message": "",
                    "search_request": {
                        "query": "삼양",
                        "currency": "KRW",
                        "fs_div": None,
                        "period": "current",
                        "filters": [{"key": "debt_ratio", "op": "lte", "value": "50"}],
                        "trends": [],
                        "sort": {"key": "revenue", "direction": "desc"},
                        "page": 2,
                        "page_size": 20,
                    },
                }
            if self.calls == 3:
                return {
                    "state": "READY",
                    "intent": "SEARCH",
                    "period": "current",
                    "needs_analysis": False,
                    "company_queries": [],
                    "unparsed_conditions": ["순이익 3기 연속 증가"],
                    "message": "",
                    "search_request": {
                        "query": "삼양",
                        "currency": "KRW",
                        "fs_div": None,
                        "period": "current",
                        "filters": [],
                        "trends": [],
                        "sort": {"key": "revenue", "direction": "desc"},
                        "page": 1,
                        "page_size": 20,
                    },
                }
            raise LLMTimeoutError("timeout")

    llm = ScriptedLLM()
    router = AgentRouter(repo, llm_client=llm)
    service = AgentService(repo, finance, FakeReportGenerator(), planner=router)

    r1 = service.run({"question": "삼양이란 이름 붙은 기업 목록"})
    assert (r1.intent, r1.status) == ("SEARCH", "OK")
    assert r1.search is not None and r1.search.total == 2
    assert r1.context["last_search"]["query"] == "삼양"

    r2 = service.run({"question": "그중 부채비율 50% 이하만", "context": r1.context})
    assert (r2.intent, r2.status) == ("SEARCH", "OK")
    assert r2.search is not None and r2.search.applied["page"] == 1
    assert r2.search.applied["query"] == "삼양"

    r3 = service.run({"question": "그중 순이익 3기 연속 증가만", "context": r2.context})
    assert r3.status == "NEED_CLARIFICATION"
    assert r3.context == r2.context

    # LLM 타임아웃(공유 재시도 1회 소진 후) 시 규칙 fallback으로 정상 검색 완료
    r4 = service.run({"question": "삼양이란 이름 붙은 기업 목록"})
    assert (r4.intent, r4.status) == ("SEARCH", "OK")
    assert r4.search is not None and r4.search.total == 2
