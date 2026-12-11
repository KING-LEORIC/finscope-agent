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
        report_facts, "당기 매출액과 영업이익을 알려줘", "current", monotonic() + 10
    )

    assert result.mode == "llm"
    assert result.sections[0].evidence_ids == (
        "mock-00000001-revenue-current",
        "mock-00000001-operating_income-current",
    )


@pytest.fixture
def detail_change_facts(report_facts):
    """한 기업의 전기·당기 금액과 비율에 구별 가능한 근거를 부여한다."""
    detail = report_facts.companies[0]
    amounts = {
        "revenue": ("100", "120"),
        "operating_margin": ("10.87", "13.07"),
        "operating_income": ("10.87", "15.684"),
        "operating_cash_flow": ("8", "5"),
        "debt_ratio": ("60", "50"),
        "current_ratio": ("150", "150"),
    }

    def assign(point):
        if point.key not in amounts or point.period == "two_back":
            return point
        current = point.period == "current"
        return replace(
            point,
            value=Decimal(amounts[point.key][int(current)]),
            status="OK",
            period_label="제 57 기" if current else "제 56 기",
            evidence_ids=(f"{point.key}-{point.period}",),
        )

    return AnalysisFacts(
        (
            replace(
                detail,
                accounts=tuple(map(assign, detail.accounts)),
                metrics=tuple(map(assign, detail.metrics)),
            ),
        )
    )


@pytest.mark.parametrize("use_llm", [False, True])
def test_oldest_detail_groups_compact_values_and_cites_only_selected_period(
    report_facts, use_llm
):
    """전전기 요약은 모델 사용 여부와 관계없이 선택 기의 근거만 표시한다."""
    detail = report_facts.companies[0]
    accounts = tuple(
        replace(point, value=Decimal(44_555_995_000_000), status="OK")
        if point.key == "revenue" and point.period == "two_back"
        else point
        for point in detail.accounts
    )
    llm = Mock(spec=LLMClient) if use_llm else None
    if llm is not None:
        llm.complete_json.side_effect = lambda messages, _schema, _deadline: _response(
            _find_fact(messages, "revenue")
        )

    report = DefaultReportGenerator(llm).generate(
        AnalysisFacts((replace(detail, accounts=accounts),)),
        "",
        "two_back",
        monotonic() + 10,
    )

    assert report.mode == ("llm" if use_llm else "fallback")
    assert "앞선 기간의 자료는 제공되지 않습니다" in report.summary
    # 요약에는 수치를 반복하지 않고, 카드에서 표시 단위와 근거 기간을 확인한다.
    assert "44조" not in report.summary
    growth = next(
        section for section in report.sections if section.title == "매출과 수익성"
    )
    assert "매출액 44조 5,559억 9,500만원" in growth.text
    assert "mock-00000001-revenue-two_back" in growth.evidence_ids
    assert all(
        ref.endswith("-two_back")
        for section in report.sections
        for ref in section.evidence_ids
    )


def test_detail_summary_explains_change_and_cites_both_periods(detail_change_facts):
    """대체 모드에서도 금액, 비율, 보합과 지표 간 관계를 근거와 함께 표시한다."""
    report = DefaultReportGenerator(None).generate(
        detail_change_facts, "", "current", monotonic() + 10
    )
    assert report.mode == "fallback"
    growth, cash, stability = report.sections
    assert "20원 증가했습니다(전기 100원 → 당기 120원)" in growth.text
    assert "2.20%p 증가했습니다(전기 10.87% → 당기 13.07%)" in growth.text
    assert "같은 방향" in growth.text
    assert set(growth.evidence_ids) == {
        "revenue-previous",
        "revenue-current",
        "operating_margin-previous",
        "operating_margin-current",
    }
    assert "서로 다른 방향" in cash.text
    assert "변화가 없었습니다(150.00%)" in stability.text


@pytest.mark.parametrize(
    ("previous", "selected", "expected"),
    [
        (
            "32725961000000",
            "43601051000000",
            "10조 8,750억 9,000만원 증가했습니다(전기 32조 7,259억 6,100만원 → 당기 43조 6,010억 5,100만원)",
        ),
        ("-10000.25", "0", "1만 0.25원 증가했습니다(전기 -1만 0.25원 → 당기 0원)"),
    ],
)
def test_detail_summary_formats_won_without_rounding(
    detail_change_facts, previous, selected, expected
):
    """상세 문장이 원화 금액과 변화량의 정확한 값을 짧은 단위로 보존한다."""
    detail = detail_change_facts.companies[0]
    values = {"previous": Decimal(previous), "current": Decimal(selected)}
    accounts = tuple(
        replace(point, value=values[point.period])
        if point.key == "operating_income" and point.period in values
        else point
        for point in detail.accounts
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts((replace(detail, accounts=accounts),)),
        "",
        "current",
        monotonic() + 10,
    )
    cash = report.sections[1]
    assert expected in cash.text
    assert {"operating_income-previous", "operating_income-current"} <= set(
        cash.evidence_ids
    )


@pytest.mark.parametrize(
    "mutation",
    [
        None,
        "reverse_directions",
        "wrong_relationship",
        "unknown_fact",
        "other_company",
        "other_period",
        "unverified_cause",
        "duplicate_claim",
        "empty_claims",
    ],
)
def test_detail_summary_validates_relationship_before_rendering(
    detail_change_facts, mutation
):
    """정상 해석에 두 기간 근거를 붙이고 변조된 해석은 기존 응답으로 대체한다."""
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        fact = next(fact for fact in facts if fact["title"] == "이익과 현금흐름")
        first, second = fact["metrics"]
        assert (fact["corp_code"], first["previous_period"], fact["period"]) == (
            "00000001",
            "previous",
            "current",
        )
        assert (first["key"], first["delta"]) == ("operating_income", "4.814")
        assert (second["key"], second["delta"]) == ("operating_cash_flow", "-3")
        claim = {
            "fact_id": fact["fact_id"],
            "first_direction": "increase",
            "second_direction": "decrease",
            "relationship": "opposite_direction",
        }
        changes = {
            "reverse_directions": {
                "first_direction": "decrease",
                "second_direction": "increase",
            },
            "wrong_relationship": {"relationship": "same_direction"},
            "unknown_fact": {"fact_id": "F999"},
            "other_company": {"corp_code": "00000002"},
            "other_period": {"period": "two_back"},
            "unverified_cause": {"text": "원자재 가격이 상승했기 때문입니다."},
        }
        claim.update(changes.get(mutation, {}))
        if mutation == "empty_claims":
            return {"claims": []}
        if mutation == "duplicate_claim":
            return {"claims": [claim, dict(claim)]}
        return {"claims": [claim]}

    llm.complete_json.side_effect = complete
    report = DefaultReportGenerator(llm).generate(
        detail_change_facts, "재무 상태를 요약해줘", "current", monotonic() + 10
    )
    assert len(report.sections) == 3
    assert all("원자재" not in section.text for section in report.sections)
    if mutation is not None:
        assert report.mode == "fallback"
        assert "LLM_FALLBACK" in report.warnings
        fallback = DefaultReportGenerator(None).generate(
            detail_change_facts, "재무 상태를 요약해줘", "current", monotonic() + 10
        )
        assert report == fallback
    else:
        assert report.mode == "llm"
        assert report.sections[0].title == "이익과 현금흐름"
        assert (
            "영업이익은 증가했고 영업활동현금흐름은 감소했습니다" in report.sections[0].text
        )
        assert "영업 현금 창출의 변화 방향이 서로 달랐습니다" in report.sections[0].text
        assert set(report.sections[0].evidence_ids) == {
            "operating_income-previous",
            "operating_income-current",
            "operating_cash_flow-previous",
            "operating_cash_flow-current",
        }


def test_detail_summary_excludes_pairs_with_different_fiscal_periods(detail_change_facts):
    """각 지표는 연속 두 기간이어도 지표끼리 기수가 다르면 묶지 않는다."""
    detail = detail_change_facts.companies[0]
    labels = {"previous": "제 60 기", "current": "제 61 기"}
    accounts = tuple(
        replace(point, period_label=labels[point.period])
        if point.key == "operating_cash_flow" and point.period in labels
        else point
        for point in detail.accounts
    )
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        assert all(fact["title"] != "이익과 현금흐름" for fact in facts)
        growth = next(fact for fact in facts if fact["title"] == "성장과 수익성")
        return {
            "claims": [
                {
                    "fact_id": growth["fact_id"],
                    "first_direction": "increase",
                    "second_direction": "increase",
                    "relationship": "same_direction",
                }
            ]
        }

    llm.complete_json.side_effect = complete
    report = DefaultReportGenerator(llm).generate(
        AnalysisFacts((replace(detail, accounts=accounts),)), "", "current", monotonic() + 10
    )
    assert report.mode == "llm"
    cash = next(section for section in report.sections if section.title == "이익과 현금흐름")
    assert "기수 기준이 달라" in cash.text


@pytest.mark.parametrize(
    "invalid",
    [
        {"status": "MISSING_AMOUNT", "value": None},
        {"period_label": "제 54 기"},
        {"evidence_ids": ()},
    ],
)
def test_detail_summary_withholds_unverified_change(detail_change_facts, invalid):
    """전기의 값·기수·근거 중 하나가 부족하면 해당 지표의 변화만 보류한다."""
    detail = detail_change_facts.companies[0]
    metrics = tuple(
        replace(point, **invalid)
        if (point.key, point.period) == ("operating_margin", "previous")
        else point
        for point in detail.metrics
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts((replace(detail, metrics=metrics),)),
        "",
        "current",
        monotonic() + 10,
    )
    growth = report.sections[0]
    assert "20원 증가" in growth.text
    assert "영업이익률 항목은 두 기간의 근거 또는 비교 기준이 부족" in growth.text
    assert "2.20%p" not in growth.text
    assert growth.evidence_ids == ("revenue-previous", "revenue-current")


@pytest.mark.parametrize("question", ["당기 영업이익률을 알려줘", "당기만 요약해줘"])
def test_detail_summary_keeps_explicit_single_period_scope(
    detail_change_facts, question
):
    """일반 상세 요약에 추가한 변화가 특정 지표나 단일 기간 질문에 섞이지 않는다."""
    report = DefaultReportGenerator(None).generate(
        detail_change_facts, question, "current", monotonic() + 10
    )
    assert len(report.sections) == 1
    assert "2.20%p" not in report.sections[0].text
    assert all("-previous" not in ref for ref in report.sections[0].evidence_ids)
    if "영업이익률" in question:
        assert report.sections[0].evidence_ids == ("operating_margin-current",)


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
    def complete(messages, _schema, _deadline):
        """새 형식의 응답을 반환해도 요청 기한을 넘으면 버리는지 확인한다."""
        sources = json.loads(messages[1]["content"])["facts"]
        fact = next(source for source in sources if source["title"] == "성장과 수익성")
        first, second = (metric["direction"] for metric in fact["metrics"])
        return {
            "claims": [
                {
                    "fact_id": fact["fact_id"],
                    "first_direction": first,
                    "second_direction": second,
                    "relationship": "same_direction",
                }
            ]
        }

    llm.complete_json.side_effect = complete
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


@pytest.mark.parametrize(
    ("question", "expected_count"),
    [
        ("", 0),
        ("선택한 기업들의 재무 상태를 종합적으로 비교해 줘", 0),
        ("전체 항목 보여줘", 15),
    ],
)
def test_group_comparison_covers_every_company_and_item_in_both_modes(
    report_facts, question, expected_count
):
    """선택 순서나 모델이 선택한 문장 수와 관계없이 모든 비교 항목을 노출한다."""
    original = report_facts.companies[0]
    companies = {}
    # 매출과 영업이익률을 반대 순서로 배치해 규모와 수익성의 순위 차이가 드러나게 한다.
    for index in range(1, 6):
        code = f"{index:08d}"
        accounts = tuple(
            replace(
                point, value=Decimal(index) * 10**12, evidence_ids=(f"{code}-revenue",)
            )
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
            question,
            "current",
            monotonic() + 10,
        )

    fallback = generate(list(companies), None)
    reversed_fallback = generate(list(reversed(companies)), None)
    assert fallback.sections == reversed_fallback.sections

    # 기본 요약은 기업별 선택을 검증한다. 전체 요청은 기존 모델 응답 형식을 사용한다.
    llm = Mock(spec=LLMClient)

    def highlight_last(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        if expected_count:
            return _response(facts[-1])
        return _comparison_selections(facts)

    llm.complete_json.side_effect = highlight_last
    modeled = generate(list(reversed(companies)), llm)
    assert (fallback.mode, modeled.mode) == ("fallback", "llm")
    assert set(fallback.sections) == set(modeled.sections)
    expected_first = "00000005" if expected_count else "00000001"
    assert modeled.sections[0].title.endswith(f"({expected_first})")
    assert fallback.summary == modeled.summary
    assert "00000005" not in modeled.summary
    if expected_count:
        assert f"{expected_count}개" in modeled.summary
    else:
        assert "5개 기업" in modeled.summary and "순위" not in modeled.summary

    company_sections = fallback.sections[:5]
    metric_sections = fallback.sections[5:]
    assert len(metric_sections) == expected_count
    labels = {section.title.split(" · ")[-1] for section in metric_sections}
    assert len(labels) == expected_count
    assert all(section.title.startswith("종합 해석 · ") for section in company_sections)
    if expected_count:
        assert "5조원 (1위)" in metric_sections[0].text
        margin = next(
            section
            for section in metric_sections
            if section.title.endswith(" · 영업이익률")
        )
        # 상세 카드는 전체를 요청했을 때만 나오고 각 기업의 값과 근거를 보존한다.
        for code in companies:
            assert all(
                section.text.count(f"({code})") == 1 for section in metric_sections
            )
            assert f"{code}-revenue" in metric_sections[0].evidence_ids
            assert f"{code}-margin" in margin.evidence_ids
    assert (
        "매출 규모는 나머지 비교 기업의 중앙값보다 작지만 영업이익률은 2.50%p 높아"
        in company_sections[0].text
    )
    assert (
        "매출 규모는 나머지 비교 기업의 중앙값보다 크지만 영업이익률은 2.50%p 낮아"
        in company_sections[-1].text
    )
    expected_refs = {
        f"{code}-{key}" for code in companies for key in ("revenue", "margin")
    }
    assert all(
        set(section.evidence_ids) == expected_refs
        for section in (company_sections[0], company_sections[-1])
    )


def _comparison_selections(facts, *, topic_by_company=None):
    """기본 사실을 하나씩 고르되 테스트가 지정한 기업은 다른 관찰을 선택한다."""
    choices = {}
    topic_by_company = topic_by_company or {}
    for fact in facts:
        code = fact["corp_code"]
        selection = {"corp_code": code, "fact_id": fact["fact_id"]}
        choices.setdefault(code, selection)
        if fact["topic"] == topic_by_company.get(code):
            choices[code] = selection
    return {"selections": list(choices.values())}


@pytest.fixture
def comparison_interpretation_facts(report_facts):
    """세 기업의 규모·마진·현금흐름에 구분 가능한 근거를 부여한다."""
    original = report_facts.companies[0]
    values_by_company = (
        {"revenue": 300, "operating_margin": 5, "operating_income": 20, "operating_cash_flow": -10},
        {"revenue": 100, "operating_margin": 15, "operating_income": 15, "operating_cash_flow": 10},
        {"revenue": 200, "operating_margin": 10, "operating_income": 20, "operating_cash_flow": 11},
    )
    def point_with_evidence(point, values, code):
        if point.period != "current" or point.key not in values:
            return point
        return replace(
            point,
            value=Decimal(values[point.key]),
            status="OK",
            period_label="제 57 기",
            evidence_ids=(f"{code}-{point.key}",),
        )

    companies = {}
    for number, values in enumerate(values_by_company, start=1):
        code = f"{number:08d}"
        companies[code] = replace(
            original,
            company=replace(original.company, corp_code=code),
            accounts=tuple(point_with_evidence(point, values, code) for point in original.accounts),
            metrics=tuple(point_with_evidence(point, values, code) for point in original.metrics),
        )
    return companies


@pytest.mark.parametrize("change", [None, "wrong_company", "omitted", "duplicate", "unknown_fact", "extra_text"])
def test_basic_comparison_applies_verified_selection_or_falls_back(comparison_interpretation_facts, change):
    """기업별 선택은 본문과 근거를 함께 바꾸며 범위를 어기면 대체 응답을 사용한다."""
    companies = comparison_interpretation_facts
    comparison = compare_financials(
        {"corp_codes": list(companies), "period": "current"}, companies.__getitem__
    )
    data = AnalysisFacts(comparison.companies, comparison)
    question = "선택 기업의 차이를 분석해줘"
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        payload = _comparison_selections(facts, topic_by_company={"00000001": "revenue"})
        selections = payload["selections"]
        assert len(selections) == 3
        if change == "wrong_company":
            selections[0]["fact_id"], selections[1]["fact_id"] = (
                selections[1]["fact_id"], selections[0]["fact_id"]
            )
        elif change == "omitted":
            selections.pop()
        elif change == "duplicate":
            selections.append(dict(selections[0]))
        elif change == "unknown_fact":
            selections[0]["fact_id"] = "F999"
        elif change == "extra_text":
            selections[0]["text"] = "실적 차이는 원자재 가격 때문입니다."
        return payload

    llm.complete_json.side_effect = complete
    report = DefaultReportGenerator(llm).generate(data, question, "current", monotonic() + 10)
    fallback = DefaultReportGenerator(None).generate(data, question, "current", monotonic() + 10)
    assert len(report.sections) == len(companies)
    assert [item.title for item in report.sections] == [item.title for item in fallback.sections]
    assert "장부상 영업흑자에도 영업에서 현금이 순유출" in fallback.sections[0].text
    if change is not None:
        assert report == fallback
        assert "LLM_FALLBACK" in report.warnings
    else:
        assert report.mode == "llm"
        assert "중앙값보다 크지만 영업이익률은" in report.sections[0].text
        assert set(report.sections[0].evidence_ids) == {
            f"{code}-{key}" for code in companies for key in ("revenue", "operating_margin")
        }


def test_basic_comparison_keeps_company_without_comparable_evidence(comparison_interpretation_facts):
    """비교할 수 없는 기업은 모델에 넘기지 않고 사유를 표시한다."""
    companies = comparison_interpretation_facts
    last = companies["00000003"]

    def missing(point):
        return replace(point, value=None, evidence_ids=(), status="MISSING_AMOUNT")

    companies["00000003"] = replace(
        last, accounts=tuple(map(missing, last.accounts)), metrics=tuple(map(missing, last.metrics))
    )
    comparison = compare_financials(
        {"corp_codes": list(companies), "period": "current"}, companies.__getitem__
    )
    llm = Mock(spec=LLMClient)

    def complete(messages, _schema, _deadline):
        facts = json.loads(messages[1]["content"])["facts"]
        assert all(fact["corp_code"] != "00000003" for fact in facts)
        return _comparison_selections(facts)

    llm.complete_json.side_effect = complete
    report = DefaultReportGenerator(llm).generate(
        AnalysisFacts(comparison.companies, comparison), "", "current", monotonic() + 10
    )
    assert report.mode == "llm"
    last_section = report.sections[-1]
    assert last_section.title.endswith("(00000003)")
    assert "비교 근거가 부족" in last_section.text
    assert not last_section.evidence_ids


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
        "전체 항목 보여줘",
        "current",
        monotonic() + 10,
    )
    revenue = next(
        section.text
        for section in report.sections
        if section.title.endswith(" · 매출액")
    )
    assert revenue.count("(1위)") == 2
    assert "(00000003) 확인 불가(금액 누락)" in revenue


@pytest.mark.parametrize(
    ("cash_term", "expected"),
    [("제 57 기", True), ("제 56 기", False)],
)
def test_group_overview_cites_only_same_term_profit_and_cash_for_cash_divergence(
    report_facts, cash_term, expected
):
    """이익과 현금이 엇갈리는 관찰은 같은 기수의 두 원문 행으로만 뒷받침한다."""
    original = report_facts.companies[0]
    points = {
        "operating_income": ("제 57 기", Decimal(400)),
        "operating_cash_flow": (cash_term, Decimal(-100)),
    }
    accounts = tuple(
        replace(
            point,
            value=points[point.key][1],
            status="OK",
            period_label=points[point.key][0],
            evidence_ids=(f"source-{point.key}",),
        )
        if point.period == "current" and point.key in points
        else point
        for point in original.accounts
    )
    companies = {
        "00000001": replace(original, accounts=accounts),
        "00000002": replace(
            original, company=replace(original.company, corp_code="00000002")
        ),
    }
    comparison = compare_financials(
        {"corp_codes": list(companies), "period": "current"}, companies.__getitem__
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts(comparison.companies, comparison),
        "",
        "current",
        monotonic() + 10,
    )
    overview = next(
        section
        for section in report.sections
        if section.title.startswith("종합 해석") and "00000001" in section.title
    )
    assert (
        "영업이익과 영업활동현금흐름이 500원 벌어져, 장부상 영업흑자에도 영업에서 현금이 순유출됐습니다."
        in overview.text
    ) is expected
    if expected:
        assert overview.evidence_ids == (
            "source-operating_income",
            "source-operating_cash_flow",
        )
    assert len(report.sections) == 2  # 기본 응답은 기업별 해석만 표시한다.


@pytest.mark.parametrize(
    ("question", "key", "label"),
    [
        ("ROE 비교해 줘", "roe", "ROE"),
        ("전체 항목 말고 영업 이익률만 비교해 줘", "operating_margin", "영업이익률"),
    ],
)
def test_group_comparison_focused_metric_keeps_all_companies_and_its_evidence(
    report_facts,
    question,
    key,
    label,
):
    """지정한 지표만 표시하며 결측 기업도 사유와 함께 같은 카드에 남긴다."""
    original = report_facts.companies[0]
    companies = {}
    for index in range(1, 4):
        code = f"{index:08d}"
        # 3번째 기업의 지표는 누락 상태지만 해당 계정을 추적할 수 있는 근거는 남아 있다.
        metrics = tuple(
            replace(
                point,
                value=Decimal(index) if index < 3 else None,
                status="OK" if index < 3 else "MISSING_AMOUNT",
                evidence_ids=(f"{code}-{key}",),
            )
            if (point.key, point.period) == (key, "current")
            else point
            for point in original.metrics
        )
        companies[code] = replace(
            original, company=replace(original.company, corp_code=code), metrics=metrics
        )

    comparison = compare_financials(
        {"corp_codes": list(companies), "period": "current"}, companies.__getitem__
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts(comparison.companies, comparison),
        question,
        "current",
        monotonic() + 10,
    )
    assert report.corp_codes == tuple(companies)
    (metric,) = report.sections
    assert metric.title.endswith(f" · {label}")
    assert all(f"({code})" in metric.text for code in companies)
    assert "(00000003) 확인 불가(금액 누락)" in metric.text
    assert set(metric.evidence_ids) == {f"{code}-{key}" for code in companies}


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


def test_period_prefix_does_not_change_net_margin_to_income(report_facts):
    """당기 순이익률을 선택하고 순이익 금액으로 질문 범위를 넓히지 않는다."""
    detail = report_facts.companies[0]
    point = next(point for point in detail.metrics if (point.key, point.period) == ("net_margin", "current"))
    report = DefaultReportGenerator(None).generate(report_facts, "당기 순이익률은?", "current", monotonic() + 10)

    assert report.mode == "fallback"
    assert "순이익률" in report.sections[0].text
    assert report.sections[0].evidence_ids == point.evidence_ids


def test_explicit_period_change_uses_only_requested_metric(detail_change_facts):
    """두 기간의 비교에 사용한 영업이익 근거만 반환한다."""
    report = DefaultReportGenerator(None).generate(
        detail_change_facts, "지난해 대비 영업이익 변화", "current", monotonic() + 10
    )

    assert report.mode == "fallback"
    assert len(report.sections) == 1
    assert report.sections[0].evidence_ids == ("operating_income-previous", "operating_income-current")


def test_explicit_period_change_requires_prior_value(detail_change_facts):
    """전기 값이 없으면 당기 값으로 변화 요청을 완료하지 않는다."""
    detail = detail_change_facts.companies[0]
    accounts = tuple(
        replace(point, value=None, status="MISSING_AMOUNT")
        if (point.key, point.period) == ("operating_income", "previous")
        else point
        for point in detail.accounts
    )
    report = DefaultReportGenerator(None).generate(
        AnalysisFacts((replace(detail, accounts=accounts),)),
        "지난해 대비 영업이익 변화", "current", monotonic() + 10,
    )

    assert report.mode == "unavailable"
