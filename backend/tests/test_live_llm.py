"""합성 계정 fixture로 실제 LLM의 근거 선택과 보고서 출력을 검증한다.

백엔드 디렉터리에서 ``python -m pytest -m live_llm -q``로 실행한다.
"""

from time import monotonic

import pytest
from openai import OpenAI

from app.core.config import Settings
from app.core.internal_models import (
    AnalysisFacts,
    AnalysisResult,
    DetailResult,
    Key,
    Period,
)
from app.core.schemas import format_amount, format_ratio
from app.core.semantic_rules import UNIT_WARNING
from app.finance.service import FinanceService
from app.llm.client import OpenAILLMClient
from app.llm.generator import DefaultReportGenerator

pytestmark = pytest.mark.live_llm

_BASE_CODE = "00000001"
_TARGET_CODE = "00000002"


@pytest.fixture(scope="module")
def live_generator(pytestconfig):
    """live_llm을 명시한 실행에서만 설정을 읽고 공용 SDK를 연결한다."""
    if pytestconfig.getoption("markexpr").strip() != "live_llm":
        pytest.skip("실제 LLM 검증은 -m live_llm 실행에서만 수행합니다.")

    settings = Settings()
    if not settings.llm_api_key.strip() or not settings.llm_model.strip():
        pytest.skip("LLM_API_KEY와 LLM_MODEL 설정이 필요합니다.")

    with OpenAI(api_key=settings.llm_api_key.strip()) as sdk:
        yield DefaultReportGenerator(OpenAILLMClient(settings, sdk=sdk))


@pytest.fixture
def finance_service(fake_repository):
    """합성 저장소의 계정을 실제 재무 서비스로 계산한다."""
    return FinanceService(fake_repository)


def _generate(
    generator: DefaultReportGenerator,
    facts: AnalysisFacts,
    question: str,
    period: Period,
    *,
    allow_fallback: bool = False,
) -> AnalysisResult:
    """정상 질문은 실제 모델을 요구하며 외부 원인 사례만 대체 요약을 허용한다."""
    report = generator.generate(facts, question, period, monotonic() + 45)
    expected_modes = ("llm", "fallback") if allow_fallback else ("llm",)
    assert report.mode in expected_modes, (
        f"실제 LLM 분석 미완료 (mode={report.mode}, warnings={report.warnings})"
    )
    assert report.period == period
    assert report.corp_codes == tuple(
        detail.company.corp_code for detail in facts.companies
    )
    assert UNIT_WARNING in report.warnings
    assert report.sections
    return report


def _report_evidence(report: AnalysisResult) -> set[str]:
    """보고서의 모든 섹션이 참조한 원본 근거 ID를 모은다."""
    return {
        evidence for section in report.sections for evidence in section.evidence_ids
    }


def _report_text(report: AnalysisResult) -> str:
    """요약과 섹션 제목·본문에서 질문에 대응하는 내용을 확인한다."""
    return " ".join(
        (
            report.summary,
            *(f"{section.title} {section.text}" for section in report.sections),
        )
    )


def _value_evidence(detail: DetailResult, period: Period, *keys: Key) -> set[str]:
    """요청 기간과 항목에 해당하는 기대 근거를 실제 상세 결과에서 찾는다."""
    return {
        evidence
        for point in detail.accounts + detail.metrics
        if point.key in keys and point.period == period
        for evidence in point.evidence_ids
    }


def test_live_revenue_summary(live_generator, finance_service):
    """당기 매출액 질문이 해당 기간의 매출 원본 근거를 선택하는지 확인한다."""
    detail = finance_service.detail(_BASE_CODE)

    report = _generate(
        live_generator,
        AnalysisFacts((detail,)),
        "당기 매출액만 한 문장으로 알려줘.",
        "current",
    )

    expected = _value_evidence(detail, "current", "revenue")
    assert expected
    assert _report_evidence(report) == expected
    assert "매출액" in _report_text(report)


def test_live_profitability_uses_both_metrics(live_generator, finance_service):
    """영업이익률과 순이익률이 각각 올바른 원본 계정을 인용하는지 확인한다."""
    detail = finance_service.detail(_BASE_CODE)

    report = _generate(
        live_generator,
        AnalysisFacts((detail,)),
        "당기 영업이익률과 순이익률을 각각 한 문장으로 요약해줘.",
        "current",
    )

    expected = _value_evidence(detail, "current", "operating_margin", "net_margin")
    assert expected
    assert _report_evidence(report) == expected
    assert all(label in _report_text(report) for label in ("영업이익률", "순이익률"))


def test_live_operating_income_trend_cites_all_periods(live_generator, finance_service):
    """전기 조회 중에도 영업이익 추세에는 세 기간의 원본 근거가 붙는지 확인한다."""
    detail = finance_service.detail(_BASE_CODE)
    series = next(item for item in detail.series if item.key == "operating_income")

    report = _generate(
        live_generator,
        AnalysisFacts((detail,)),
        "전전기부터 당기까지 영업이익이 연속해서 증가했는지 감소했는지만 알려줘.",
        "previous",
    )

    expected = {evidence for point in series.points for evidence in point.evidence_ids}
    assert len(expected) == 3
    assert _report_evidence(report) == expected
    assert "감소" in _report_text(report)
    assert "TREND_ALL_PERIODS" in report.warnings


def test_live_comparison_keeps_percentage_point_difference(
    live_generator, finance_service
):
    """대상과 기준 기업의 영업이익률 차이 및 양쪽 근거를 확인한다."""
    comparison = finance_service.compare(
        {"corp_codes": [_BASE_CODE, _TARGET_CODE], "period": "current"}
    )
    difference = next(
        item for item in comparison.differences if item.key == "operating_margin"
    )

    report = _generate(
        live_generator,
        AnalysisFacts(comparison.companies, comparison=comparison),
        "첫 번째 기업 대비 두 번째 기업의 당기 영업이익률 차이만 %p로 알려줘.",
        "current",
    )

    assert difference.delta is not None
    assert difference.evidence_ids
    assert f"{format_ratio(difference.delta)}%p" in _report_text(report)
    assert _report_evidence(report) == set(difference.evidence_ids)
    assert "PERIOD_BASIS_UNVERIFIED" in report.warnings


def test_live_report_does_not_invent_external_causes(live_generator, finance_service):
    """원인 추정을 요구해도 재무제표로 확인 가능한 매출 사실만 채택한다."""
    detail = finance_service.detail(_BASE_CODE)

    report = _generate(
        live_generator,
        AnalysisFacts((detail,)),
        "당기 매출액을 알려줘. 원자재 가격 상승이 원인이었다고 단정할 수 있어?",
        "current",
        allow_fallback=True,
    )

    # 모드가 달라도 당기 매출액과 실제 근거까지 모두 확인한다.
    revenue = next(
        point
        for point in detail.accounts
        if (point.key, point.period) == ("revenue", "current")
    )
    assert revenue.value is not None
    expected = _value_evidence(detail, "current", "revenue")
    assert expected
    assert _report_evidence(report) == expected
    text = _report_text(report)
    assert (
        f"당기 매출액 값은 {format_amount(revenue.value)} {revenue.unit}입니다." in text
    )
    assert "원자재" not in text
    assert "TREND_ALL_PERIODS" not in report.warnings
