"""영어 재무 검색의 조건·경계와 지표명 인식을 검증한다."""

from time import monotonic

import pytest

from app.agent.router import AgentRouter
from app.core.english_finance import english_metric_keys, english_search_request


@pytest.mark.parametrize(
    ("expression", "operator", "value"),
    [
        ("under 50 percent", "lt", "50"),
        ("less than or equal to 50%", "lte", "50"),
        ("at least 50%", "gte", "50"),
        ("above 50 percent", "gt", "50"),
        ("exactly 50 per cent", "eq", "50"),
        ("<= -.5%", "lte", "-0.5"),
    ],
)
def test_english_condition_keeps_original_percent_and_operator(
    expression, operator, value
):
    """금융 API의 퍼센트 단위와 미만·이하 경계를 그대로 넘긴다."""
    request = english_search_request(
        f"Show companies with debt-to-equity ratio {expression}"
    )

    assert request is not None
    assert request["query"] == ""
    assert request["filters"] == [{"key": "debt_ratio", "op": operator, "value": value}]


def test_english_compound_condition_retains_currency_and_period():
    """같은 질문에서 통화, 기간, 조건 둘을 모두 보존한다."""
    request = english_search_request(
        "In the previous fiscal year, list USD companies with current ratio at least 100% and debt ratio under 50%"
    )

    assert request is not None
    assert (request["currency"], request["period"]) == ("USD", "previous")
    assert request["filters"] == [
        {"key": "current_ratio", "op": "gte", "value": "100"},
        {"key": "debt_ratio", "op": "lt", "value": "50"},
    ]


@pytest.mark.parametrize(
    ("question", "period", "currency", "operator", "value"),
    [
        ("Any companies below 50% on debt ratio?", "current", "KRW", "lt", "50"),
        (
            "List firms with debt ratio under 25% last year",
            "previous",
            "KRW",
            "lt",
            "25",
        ),
        (
            "Which companies had a debt ratio of less than 13.25% in the prior period?",
            "previous",
            "KRW",
            "lt",
            "13.25",
        ),
        (
            "Could you list companies with debt ratio of at most 95% in KRW?",
            "current",
            "KRW",
            "lte",
            "95",
        ),
        (
            "Find Japanese yen companies with debt ratio above 30% in JPY",
            "current",
            "JPY",
            "gt",
            "30",
        ),
        (
            "Screen for companies with debt ratio at least 5%",
            "current",
            "KRW",
            "gte",
            "5",
        ),
        ("Find companies with debt ratio ≥ 60%", "current", "KRW", "gte", "60"),
        (
            "List firms with debt ratio ≤ 30% in Chinese yuan",
            "current",
            "CNY",
            "lte",
            "30",
        ),
    ],
)
def test_english_paraphrases_keep_requested_constraints(
    question, period, currency, operator, value
):
    """어순이나 표현이 바뀌어도 검색 도구에 넘길 조건은 동일하다."""
    request = english_search_request(question)

    assert request is not None
    assert (request["period"], request["currency"], request["query"]) == (
        period,
        currency,
        "",
    )
    assert request["filters"] == [{"key": "debt_ratio", "op": operator, "value": value}]


@pytest.mark.parametrize(
    "question",
    [
        "Show companies with debt ratio under 50% and mystery margin above 5%",
        "Show companies with debt ratio under 50% or net margin above 5%",
        "List USD companies with debt ratio under 50% in JPY",
        "List Japanese yen companies with debt ratio under 50% in USD",
        "In the current fiscal year, list companies with debt ratio below 40% last year",
        "Any companies below 50% on debt ratio and above 5% on mystery margin?",
        "List companies with total assets above 50%",
    ],
)
def test_english_parser_never_executes_only_a_supported_fragment(question):
    """읽지 못한 조건이나 통화 충돌이 있으면 부분 검색 요청을 만들지 않는다."""
    assert english_search_request(question) is None


def test_english_metric_names_are_not_split_into_shorter_aliases():
    """비교 보고서의 지표 범위에 매출액과 마진의 원계정이 섞이지 않는다."""
    assert english_metric_keys(
        "Compare revenue growth and operating profit margins"
    ) == {"revenue_growth", "operating_margin"}


def test_agent_does_not_confuse_per_cent_with_per(fake_repository):
    """지원하는 영어 비율 검색은 통과시키고 주가수익비율은 계속 차단한다."""
    router = AgentRouter(fake_repository)
    context = {"corp_codes": [], "last_intent": None}
    result = router.plan(
        "Find firms with debt ratio under 50 per cent", context, monotonic() + 10
    )
    blocked = router.plan("Show companies with PER under 10", context, monotonic() + 10)

    assert result.state == "READY"
    assert result.search_request is not None
    assert result.search_request["filters"] == [
        {"key": "debt_ratio", "op": "lt", "value": "50"}
    ]
    assert blocked.state == "UNSUPPORTED"
