"""기업 상세 서비스가 공통 모델과 재무 계산을 올바르게 연결하는지 검증한다."""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.core.errors import CompanyNotFoundError
from app.core.internal_models import DetailResult
from app.core.semantic_rules import (
    ACCOUNT_KEYS,
    ALL_KEYS,
    METRIC_KEYS,
    PERIODS,
    UNIT_WARNING,
)
from app.finance.service import FinanceService


def test_detail_assembles_all_values_and_chart_series(fake_repository):
    """계정과 계산 지표를 계약 순서대로 반환하고 같은 값을 차트에도 사용한다."""
    bundle = fake_repository.get_accounts("00000001")
    result = FinanceService(fake_repository).detail(bundle.company.corp_code)

    assert isinstance(result, DetailResult)
    assert result.company == bundle.company
    assert result.accounts == bundle.accounts
    assert result.warnings == bundle.warnings
    assert UNIT_WARNING in result.warnings
    assert [(value.key, value.period) for value in result.accounts] == [
        (key, period) for key in ACCOUNT_KEYS for period in PERIODS
    ]
    assert [(value.key, value.period) for value in result.metrics] == [
        (key, period) for key in METRIC_KEYS for period in PERIODS
    ]

    by_key_period = {
        (value.key, value.period): value for value in result.accounts + result.metrics
    }
    assert [series.key for series in result.series] == list(ALL_KEYS)
    for series in result.series:
        assert series.corp_code == result.company.corp_code
        assert series.points == tuple(
            by_key_period[series.key, period] for period in PERIODS
        )

    margin = by_key_period["operating_margin", "current"]
    assert margin.value == Decimal(10)
    assert margin.unit == "%"
    assert margin.evidence_ids == (
        *by_key_period["operating_income", "current"].evidence_ids,
        *by_key_period["revenue", "current"].evidence_ids,
    )
    evidence_ids = {evidence.evidence_id for evidence in bundle.evidence}
    assert {
        ref for metric in result.metrics for ref in metric.evidence_ids
    } <= evidence_ids


def test_detail_preserves_missing_values_and_period_limits(fake_repository):
    """누락 계정과 파생 지표를 0으로 바꾸거나 차트에서 제거하지 않는다."""
    result = FinanceService(fake_repository).detail("00000003")
    series = {item.key: item for item in result.series}
    missing_equity = series["equity"].points[-1]
    debt_ratio = series["debt_ratio"].points[-1]
    oldest_roe = series["roe"].points[0]

    assert (missing_equity.value, missing_equity.status) == (None, "MISSING_AMOUNT")
    assert (debt_ratio.value, debt_ratio.status) == (None, "MISSING_AMOUNT")
    assert set(missing_equity.evidence_ids) <= set(debt_ratio.evidence_ids)
    assert (oldest_roe.value, oldest_roe.status) == (None, "UNAVAILABLE_PERIOD")


def test_detail_reports_period_mismatch_in_metrics_and_series(
    fake_repository, monkeypatch
):
    """저장소가 준 원문 기수와 근거를 유지하면서 잘못된 기수의 계산을 막는다."""
    bundle = fake_repository.get_accounts("00000001")
    updated = replace(
        bundle,
        accounts=tuple(
            replace(value, period_label="제99기")
            if (value.key, value.period) == ("revenue", "previous")
            else value
            for value in bundle.accounts
        ),
    )
    monkeypatch.setattr(fake_repository, "get_accounts", lambda _corp_code: updated)

    result = FinanceService(fake_repository).detail("00000001")
    series = {item.key: item for item in result.series}
    growth = series["revenue_growth"].points[-1]

    assert series["revenue"].points[1].period_label == "제99기"
    assert (growth.value, growth.status) == (None, "PERIOD_MISMATCH")
    assert growth.evidence_ids[-1] == "mock-00000001-revenue-previous"


def test_detail_propagates_company_not_found(fake_repository):
    """없는 기업은 API 계층에서 404로 매핑할 공통 도메인 오류로 전달한다."""
    with pytest.raises(CompanyNotFoundError) as error:
        FinanceService(fake_repository).detail("99999999")

    assert error.value.code == "COMPANY_NOT_FOUND"
    assert error.value.status_code == 404
    assert error.value.details == {"corp_code": "99999999"}
