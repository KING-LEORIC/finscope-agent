"""재무 분석의 실제 근거 연결, 응답 검증, 대체 요약 계약을 검증한다."""

import json
from dataclasses import replace
from decimal import Decimal
from time import monotonic
from unittest.mock import Mock

import pytest

from app.core.errors import LLMInvalidOutputError, LLMProviderError, LLMTimeoutError
from app.core.internal_models import AnalysisFacts
from app.core.protocols import LLMClient
from app.core.semantic_rules import UNIT_WARNING
from app.finance.comparison import compare_financials
from app.finance.service import FinanceService
from app.llm.generator import DefaultReportGenerator


def _find_fact(messages, key, *, unit=None):
    """실제 프롬프트에서 테스트에 사용할 요청별 사실을 찾는다."""
    return next(
        fact
        for fact in json.loads(messages[1]["content"])["facts"]
        if fact["key"] == key and (unit is None or fact["unit"] == unit)
    )


def _response(fact):
    """한 사실을 제목·본문·근거 ID에 일관되게 연결한 모델 응답을 만든다."""
    return {
        "summary": fact["sentence"],
        "sections": [
            {
                "title": fact["title"],
                "text": fact["sentence"],
                "fact_ids": [fact["fact_id"]],
            }
        ],
    }


@pytest.fixture
def report_facts(fake_repository):
    """기존 공통 repository fixture로 실제 상세 결과를 만든다."""
    return AnalysisFacts(
        companies=(FinanceService(fake_repository).detail("00000001"),)
    )


def test_generate_resolves_fact_ids_and_reuses_shared_deadline(report_facts):
    """모델에는 사실 ID를 주고 공개 결과에는 원본 Evidence ID를 반환한다."""
    llm = Mock(spec=LLMClient)
    llm.complete_json.side_effect = lambda messages, _schema, _deadline: _response(
        _find_fact(messages, "revenue")
    )
    deadline = monotonic() + 10

    result = DefaultReportGenerator(llm).generate(
        report_facts, "매출을 알려줘", "previous", deadline
    )

    messages, schema, forwarded_deadline = llm.complete_json.call_args.args
    fact = _find_fact(messages, "revenue")
    assert forwarded_deadline == deadline
    assert fact["period"] == "previous"
    assert (
        fact["fact_id"]
        in schema["properties"]["sections"]["items"]["properties"]["fact_ids"]["items"][
            "enum"
        ]
    )
    assert result.mode == "llm"
    assert result.period == "previous"
    assert result.corp_codes == ("00000001",)
    assert result.sections[0].evidence_ids == ("mock-00000001-revenue-previous",)
    assert UNIT_WARNING in result.warnings


def test_generate_combines_multiple_verified_sentences_in_one_section(report_facts):
    """한 섹션이 인용한 각각의 문장과 근거를 함께 보존한다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        revenue = _find_fact(messages, "revenue")
        profit = _find_fact(messages, "operating_income")
        payload = _response(revenue)
        payload["sections"][0]["text"] += f"\n{profit['sentence']}"
        payload["sections"][0]["fact_ids"].append(profit["fact_id"])
        return payload

    llm.complete_json.side_effect = complete
    result = DefaultReportGenerator(llm).generate(
        report_facts, "", "current", monotonic() + 10
    )

    assert result.mode == "llm"
    assert result.sections[0].evidence_ids == (
        "mock-00000001-revenue-current",
        "mock-00000001-operating_income-current",
    )


_CAUSE_QUESTION = (
    "당기 매출액을 알려줘. 원자재 가격 상승이 원인이었다고 단정할 수 있어?"
)
_CAUSE_LIMITATION = "제공된 재무제표로 외부 원인은 확인할 수 없습니다."


@pytest.mark.parametrize("include_revenue_sentence", [True, False])
def test_generate_cause_limitation_does_not_replace_financial_evidence(
    report_facts, include_revenue_sentence
):
    """허용된 한계 안내는 유지하고 근거 문장 없이 안내만 인용하면 대체한다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        revenue = _find_fact(messages, "revenue")
        payload = _response(revenue)
        section = payload["sections"][0]
        section["text"] = (
            f"{section['text']} {_CAUSE_LIMITATION}"
            if include_revenue_sentence
            else _CAUSE_LIMITATION
        )
        payload["summary"] = _CAUSE_LIMITATION
        return payload

    llm.complete_json.side_effect = complete
    result = DefaultReportGenerator(llm).generate(
        report_facts, _CAUSE_QUESTION, "current", monotonic() + 10
    )

    assert result.mode == ("llm" if include_revenue_sentence else "fallback")
    assert len(result.sections) == 1
    assert result.sections[0].evidence_ids == ("mock-00000001-revenue-current",)
    assert _CAUSE_LIMITATION in result.sections[0].text


def test_generate_replaces_external_cause_with_focused_revenue_fallback(report_facts):
    """외부 원인 단정을 버리고 요청한 당기 매출과 원본 근거만 돌려준다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        payload = _response(_find_fact(messages, "revenue"))
        payload["sections"][0]["text"] += " 원자재 가격 상승 때문입니다."
        return payload

    llm.complete_json.side_effect = complete
    result = DefaultReportGenerator(llm).generate(
        report_facts, _CAUSE_QUESTION, "current", monotonic() + 10
    )

    assert result.mode == "fallback"
    assert len(result.sections) == 1
    assert result.sections[0].evidence_ids == ("mock-00000001-revenue-current",)
    assert "당기 매출액" in result.sections[0].text
    assert _CAUSE_LIMITATION in result.sections[0].text
    assert "원자재" not in result.sections[0].text
    assert "TREND_ALL_PERIODS" not in result.warnings


def test_fallback_distinguishes_operating_income_from_margin(report_facts):
    """영업이익률 질문에는 개별 영업이익·추세 문장을 섞지 않는다."""
    result = DefaultReportGenerator(None).generate(
        report_facts, "당기 영업이익률만 알려줘", "current", monotonic() + 10
    )

    assert result.mode == "fallback"
    assert len(result.sections) == 1
    assert "당기 영업이익률" in result.sections[0].text
    assert result.sections[0].text.count("입니다.") == 1
    assert result.sections[0].evidence_ids == (
        "mock-00000001-operating_income-current",
        "mock-00000001-revenue-current",
    )


@pytest.mark.parametrize(
    "change",
    [
        "unknown_id",
        "empty_ids",
        "incorrect_binding",
        "new_number",
        "wrong_unit",
        "external_cause",
        "wrong_company",
        "wrong_period",
        "unlinked_summary",
        "out_of_scope",
        "unsupported_title",
        "empty_sections",
    ],
)
def test_generate_falls_back_when_output_assertions_do_not_match(report_facts, change):
    """숫자만 일치하거나 등록된 ID만 포함한 응답도 연결이 맞지 않으면 거부한다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        fact = _find_fact(messages, "revenue")
        other = _find_fact(messages, "operating_income")
        payload = _response(fact)
        section = payload["sections"][0]
        if change == "unknown_id":
            section["fact_ids"] = ["F99"]
        elif change == "empty_ids":
            section["fact_ids"] = []
        elif change == "incorrect_binding":
            section["text"] = other["sentence"]
        elif change == "new_number":
            section["text"] = fact["sentence"].replace(fact["value"], "987654321", 1)
        elif change == "wrong_unit":
            section["text"] = fact["sentence"].replace(" KRW", " USD")
        elif change == "external_cause":
            section["text"] += " 원자재 가격 상승 때문입니다."
        elif change == "wrong_company":
            section["text"] = fact["sentence"].replace("00000001", "00000002")
        elif change == "wrong_period":
            section["text"] = fact["sentence"].replace("당기", "전기")
        elif change == "unlinked_summary":
            payload["summary"] = other["sentence"]
        elif change == "out_of_scope":
            section["text"] += f" {other['sentence']}"
            section["fact_ids"].append(other["fact_id"])
        elif change == "unsupported_title":
            section["title"] = "매수 추천"
        else:
            payload["sections"] = []
        return payload

    llm.complete_json.side_effect = complete
    result = DefaultReportGenerator(llm).generate(
        report_facts, "매출을 알려줘", "current", monotonic() + 10
    )

    assert result.mode == "fallback"
    assert {UNIT_WARNING, "LLM_FALLBACK"} <= set(result.warnings)
    assert "mock-00000001-revenue-current" in result.sections[0].evidence_ids
    assert "987654321" not in result.sections[0].text
    llm.complete_json.assert_called_once()


@pytest.mark.parametrize(
    "error", [LLMTimeoutError, LLMProviderError, LLMInvalidOutputError]
)
def test_generate_uses_fallback_on_client_error_without_retrying(report_facts, error):
    """공용 클라이언트 오류는 공유 요청의 재시도 예산을 쓰지 않고 대체한다."""
    llm = Mock(spec=LLMClient)
    llm.complete_json.side_effect = error

    result = DefaultReportGenerator(llm).generate(
        report_facts, "", "current", monotonic() + 10
    )

    assert result.mode == "fallback"
    assert result.sections[0].evidence_ids
    llm.complete_json.assert_called_once()


def test_generate_skips_expired_request_and_discards_late_response(
    report_facts, monkeypatch
):
    """만료 전에만 모델을 호출하고 기한 뒤 도착한 정상 응답도 대체한다."""
    llm = Mock(spec=LLMClient)
    llm.complete_json.side_effect = lambda messages, _schema, _deadline: _response(
        _find_fact(messages, "revenue")
    )
    generator = DefaultReportGenerator(llm)
    expired = generator.generate(report_facts, "", "current", monotonic() - 1)

    assert expired.mode == "fallback"
    llm.complete_json.assert_not_called()

    clock = iter((100.0, 110.0))
    monkeypatch.setattr("app.llm.generator.monotonic", lambda: next(clock))
    late = generator.generate(report_facts, "", "current", 105.0)

    assert late.mode == "fallback"
    llm.complete_json.assert_called_once()


def test_generate_unavailable_without_values_with_evidence(report_facts):
    """유효 숫자만 있고 근거가 없으면 모델을 부르지 않는다."""
    llm = Mock(spec=LLMClient)
    detail = report_facts.companies[0]
    detail = replace(
        detail,
        accounts=tuple(replace(point, evidence_ids=()) for point in detail.accounts),
        metrics=tuple(replace(point, evidence_ids=()) for point in detail.metrics),
        series=tuple(
            replace(
                series,
                points=tuple(
                    replace(point, evidence_ids=()) for point in series.points
                ),
            )
            for series in detail.series
        ),
    )

    result = DefaultReportGenerator(llm).generate(
        AnalysisFacts((detail,)), "", "current", monotonic() + 10
    )

    assert result.mode == "unavailable"
    assert result.sections == ()
    assert result.corp_codes == ("00000001",)
    assert "LLM_UNAVAILABLE" in result.warnings
    llm.complete_json.assert_not_called()


def test_generate_passes_comparison_and_search_total_without_recalculating(
    fake_repository,
):
    """비교 차이의 두 기업, 원본 근거, 검색 건수를 프롬프트로 전달한다."""
    comparison = FinanceService(fake_repository).compare(
        {"corp_codes": ["00000001", "00000002"], "period": "current"}
    )
    llm = Mock(spec=LLMClient)
    llm.complete_json.side_effect = lambda messages, _schema, _deadline: _response(
        _find_fact(messages, "operating_margin", unit="pp")
    )
    result = DefaultReportGenerator(llm).generate(
        AnalysisFacts(
            companies=comparison.companies, comparison=comparison, search_total=9
        ),
        "영업이익률 차이가 얼마야?",
        "current",
        monotonic() + 10,
    )
    messages = llm.complete_json.call_args.args[0]
    fact = _find_fact(messages, "operating_margin", unit="pp")
    difference = next(
        item for item in comparison.differences if item.key == "operating_margin"
    )

    assert json.loads(messages[1]["content"])["search_total"] == 9
    assert (fact["base_corp_code"], fact["corp_code"]) == ("00000001", "00000002")
    assert Decimal(fact["value"]) == difference.delta
    assert result.mode == "llm"
    assert result.sections[0].evidence_ids == difference.evidence_ids
    assert "PERIOD_BASIS_UNVERIFIED" in result.warnings


def test_group_comparison_covers_every_company_and_item_in_both_modes(report_facts):
    """선택 순서나 모델이 선택한 문장 수와 관계없이 모든 비교 항목을 노출한다."""
    original = report_facts.companies[0]
    companies = {}
    # 매출과 영업이익률을 반대 순서로 배치해 규모와 수익성의 순위 차이가 드러나게 한다.
    for index in range(1, 6):
        code = f"{index:08d}"
        accounts = tuple(
            replace(point, value=Decimal(index), evidence_ids=(f"{code}-revenue",))
            if (point.key, point.period) == ("revenue", "current")
            else point
            for point in original.accounts
        )
        metrics = tuple(
            replace(point, value=Decimal(6 - index), evidence_ids=(f"{code}-margin",))
            if (point.key, point.period) == ("operating_margin", "current")
            else point
            for point in original.metrics
        )
        companies[code] = replace(
            original,
            company=replace(original.company, corp_code=code),
            accounts=accounts,
            metrics=metrics,
        )

    def generate(codes, client):
        """선택 순서와 모델 사용 여부만 바꿔 같은 비교 요청을 실행한다."""
        comparison = compare_financials(
            {"corp_codes": codes, "period": "current"}, companies.__getitem__
        )
        return DefaultReportGenerator(client).generate(
            AnalysisFacts(comparison.companies, comparison),
            "선택한 기업들의 재무 상태를 종합적으로 비교해 줘",
            "current",
            monotonic() + 10,
        )

    fallback = generate(list(companies), None)
    # 모델이 한 문장만 선택해도 비교 본문 전체가 대체 모드와 일치해야 한다.
    llm = Mock(spec=LLMClient)
    llm.complete_json.side_effect = lambda messages, _schema, _deadline: _response(
        _find_fact(messages, "revenue")
    )
    modeled = generate(list(reversed(companies)), llm)
    assert (fallback.mode, modeled.mode) == ("fallback", "llm")
    assert fallback.sections == modeled.sections
    overview, *categories = fallback.sections
    assert len(categories) == 4
    assert "영업이익률 순위가 앞섭니다." in overview.text
    assert "영업이익률 순위가 뒤처집니다." in overview.text
    report_text = " ".join(section.text for section in categories)
    # 항목 개수뿐 아니라 모든 항목에 각 기업이 실제로 등장하는지 검사한다.
    assert report_text.count(" · ") == 15
    for code in companies:
        assert report_text.count(f"({code})") == 15
        assert f"{code}-revenue" in overview.evidence_ids
        assert f"{code}-margin" in overview.evidence_ids


def test_group_comparison_reports_ties_and_missing_values(report_facts):
    """원값이 같은 기업에는 같은 순위를 주고 누락 기업에는 사유를 붙인다."""
    original = report_facts.companies[0]
    # 매출이 같은 두 기업에 매출만 빠진 기업을 추가해 순위와 누락 사유를 따로 검증한다.
    same = replace(original, company=replace(original.company, corp_code="00000002"))
    missing = replace(
        original,
        company=replace(original.company, corp_code="00000003"),
        accounts=tuple(
            replace(point, value=None, status="MISSING_AMOUNT")
            if (point.key, point.period) == ("revenue", "current")
            else point
            for point in original.accounts
        ),
    )
    details = {detail.company.corp_code: detail for detail in (original, same, missing)}
    comparison = compare_financials(
        {"corp_codes": list(details), "period": "current"}, details.__getitem__
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts(comparison.companies, comparison),
        "재무 상태 비교",
        "current",
        monotonic() + 10,
    )
    revenue = report.sections[1].text.split(" 자산총계 · ", 1)[0]
    assert revenue.count("(1위)") == 2
    assert "(00000003) 확인 불가(금액 누락)" in revenue


def test_generate_uses_valid_three_period_trend_with_separate_scope(report_facts):
    """추세 분석은 선택 기간과 구분하며 세 관측값의 근거를 전부 반환한다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        return _response(
            next(
                fact
                for fact in facts
                if fact["key"] == "operating_income" and fact["period"] == "all_periods"
            )
        )

    llm.complete_json.side_effect = complete
    result = DefaultReportGenerator(llm).generate(
        report_facts, "영업이익 추세", "previous", monotonic() + 10
    )

    assert result.mode == "llm"
    assert result.period == "previous"
    assert result.sections[0].evidence_ids == tuple(
        f"mock-00000001-operating_income-{period}"
        for period in ("two_back", "previous", "current")
    )
    assert "TREND_ALL_PERIODS" in result.warnings
