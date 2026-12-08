"""v7.3 기업 비교의 기준, 차이 계산, 근거 및 오류 계약을 검증한다."""

from dataclasses import replace
from decimal import Decimal, localcontext
from unittest.mock import Mock

import pytest

from app.core.errors import (
    CompanyNotFoundError,
    IncompatibleBasisError,
    ValidationDomainError,
)
from app.core.protocols import DataRepository
from app.core.schemas import format_ratio
from app.core.semantic_rules import ALL_KEYS, UNIT_WARNING
from app.finance.service import FinanceService


def _repository(*bundles):
    """특정 기준과 금액을 담은 테스트용 계정 묶음을 제공한다."""
    repository = Mock(spec=DataRepository)
    repository.get_accounts.side_effect = {
        bundle.company.corp_code: bundle for bundle in bundles
    }.__getitem__
    return repository


def _update_account(bundle, key, period, **changes):
    """비교 예시를 구성할 때 한 계정 슬롯만 교체한다."""
    return replace(
        bundle,
        accounts=tuple(
            replace(point, **changes)
            if (point.key, point.period) == (key, period)
            else point
            for point in bundle.accounts
        ),
    )


def _change_currency(bundle, currency):
    """기업 통화와 원본 계정의 단위를 같이 교체한다."""
    return replace(
        bundle,
        company=replace(bundle.company, currency=currency),
        accounts=tuple(replace(point, unit=currency) for point in bundle.accounts),
    )


def test_compare_uses_selected_period_and_preserves_difference_evidence(
    fake_repository,
):
    """첫 기업의 값을 빼고 금액과 비율 차이를 서로 다른 단위로 반환한다."""
    base = fake_repository.get_accounts("00000001")
    target = fake_repository.get_accounts("00000002")
    base = _update_account(
        base,
        "revenue",
        "previous",
        value=Decimal(1000),
        evidence_ids=("shared", "base-revenue"),
    )
    base = _update_account(base, "operating_income", "previous", value=Decimal(100))
    target = _update_account(
        target,
        "revenue",
        "previous",
        value=Decimal(1200),
        evidence_ids=("shared", "target-revenue"),
    )
    target = _update_account(target, "operating_income", "previous", value=Decimal(144))
    service = FinanceService(_repository(base, target))

    result = service.compare(
        {"corp_codes": ["00000001", "00000002"], "period": "previous"}
    )
    differences = {item.key: item for item in result.differences}

    assert result.period == "previous"
    assert list(differences) == list(ALL_KEYS)
    assert (
        differences["operating_margin"].delta,
        differences["operating_margin"].unit,
    ) == (Decimal(2), "pp")
    assert (differences["revenue"].delta, differences["revenue"].unit) == (
        Decimal(200),
        "KRW",
    )
    assert differences["revenue"].evidence_ids == (
        "shared",
        "base-revenue",
        "target-revenue",
    )
    assert all(item.period == "previous" for item in result.differences)
    assert set(result.warnings) == {
        "MOCK_DATA",
        UNIT_WARNING,
        "PERIOD_BASIS_UNVERIFIED",
    }
    assert len(result.warnings) == 3

    reversed_result = service.compare(
        {"corp_codes": ["00000002", "00000001"], "period": "previous"}
    )
    reversed_deltas = {item.key: item.delta for item in reversed_result.differences}
    assert reversed_deltas["operating_margin"] == Decimal(-2)
    assert reversed_deltas["revenue"] == Decimal(-200)


def test_compare_five_companies_keeps_input_and_difference_order(fake_repository):
    """기준 기업 뒤에 나오는 순서대로 최대 60개 차이를 구성한다."""
    sample = fake_repository.get_accounts("00000001")
    codes = ["00000005", "00000002", "00000004", "00000001", "00000003"]
    bundles = tuple(
        replace(sample, company=replace(sample.company, corp_code=code))
        for code in codes
    )

    result = FinanceService(_repository(*bundles)).compare(
        {"corp_codes": codes, "period": "current"}
    )

    assert [item.company.corp_code for item in result.companies] == codes
    assert [
        (item.base_corp_code, item.target_corp_code, item.key)
        for item in result.differences
    ] == [(codes[0], code, key) for code in codes[1:] for key in ALL_KEYS]


@pytest.mark.parametrize(
    "codes", [[], ["00000001"], ["00000001"] * 2, [f"{n:08d}" for n in range(1, 7)]]
)
def test_compare_rejects_invalid_company_selection_before_reading(codes):
    """범위를 벗어난 개수 및 중복 코드는 저장소 조회 전에 거부한다."""
    repository = Mock(spec=DataRepository)

    with pytest.raises(ValidationDomainError) as error:
        FinanceService(repository).compare({"corp_codes": codes, "period": "current"})

    assert error.value.code == "VALIDATION_ERROR"
    assert error.value.status_code == 422
    assert error.value.details["issues"][0]["loc"] == ["corp_codes"]
    repository.get_accounts.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("currency", "USD"),
        ("fs_div", "OFS"),
        ("bsns_year", 2024),
        ("reprt_code", "11012"),
    ],
)
def test_compare_rejects_incompatible_basis(fake_repository, field, value):
    """통화, 재무제표 구분, 연도, 보고서가 다르면 불일치 필드를 반환한다."""
    base = fake_repository.get_accounts("00000001")
    target = fake_repository.get_accounts("00000002")
    modified = replace(target, company=replace(target.company, **{field: value}))
    if field == "currency":
        modified = _change_currency(modified, value)

    with pytest.raises(IncompatibleBasisError) as error:
        FinanceService(_repository(base, modified)).compare(
            {"corp_codes": ["00000001", "00000002"], "period": "current"}
        )

    assert error.value.code == "INCOMPATIBLE_BASIS"
    assert error.value.status_code == 409
    assert error.value.details == {
        "base_corp_code": "00000001",
        "mismatches": [{"corp_code": "00000002", "fields": [field]}],
    }


@pytest.mark.parametrize("codes", [["00000001", "00000003"], ["00000003", "00000001"]])
def test_compare_keeps_null_for_either_side_of_missing_amount(fake_repository, codes):
    """기준 또는 대상에 결측이 있으면 차이는 비워 두고 양쪽 근거는 유지한다."""
    result = FinanceService(fake_repository).compare(
        {"corp_codes": codes, "period": "current"}
    )
    differences = {item.key: item for item in result.differences}

    assert differences["equity"].delta is None
    assert differences["equity"].evidence_ids == tuple(
        f"mock-{code}-equity-current" for code in codes
    )
    assert differences["debt_ratio"].delta is None
    assert differences["debt_ratio"].unit == "pp"


def test_compare_keeps_unavailable_two_back_metrics(fake_repository):
    """직전 관측값이 없는 전전기 ROE와 매출증가율은 차이도 계산하지 않는다."""
    result = FinanceService(fake_repository).compare(
        {"corp_codes": ["00000001", "00000002"], "period": "two_back"}
    )
    differences = {item.key: item for item in result.differences}

    assert differences["roe"].delta is None
    assert differences["revenue_growth"].delta is None
    assert differences["revenue"].delta is not None


def test_compare_uses_unrounded_decimals_and_keeps_foreign_currency(fake_repository):
    """외화 금액 차이는 해당 통화로 표시하고 지표 차이는 표시 반올림 전에 구한다."""
    base, target = (
        _change_currency(fake_repository.get_accounts(code), "USD")
        for code in ("00000001", "00000002")
    )
    base = _update_account(base, "revenue", "current", value=Decimal("1000.001"))
    base = _update_account(
        base, "operating_income", "current", value=Decimal("100.03010003")
    )
    target = _update_account(target, "revenue", "current", value=Decimal("1000.002"))
    target = _update_account(
        target, "operating_income", "current", value=Decimal("100.07020014")
    )

    with localcontext(prec=3):
        result = FinanceService(_repository(base, target)).compare(
            {"corp_codes": ["00000001", "00000002"], "period": "current"}
        )
    differences = {item.key: item for item in result.differences}

    assert (differences["revenue"].delta, differences["revenue"].unit) == (
        Decimal("0.001"),
        "USD",
    )
    assert differences["operating_margin"].delta == Decimal("0.004")
    assert format_ratio(differences["operating_margin"].delta) == "0.00"


def test_compare_propagates_company_not_found(fake_repository):
    """조회되지 않는 기업에 대해 저장소가 반환한 공통 오류를 전달한다."""
    with pytest.raises(CompanyNotFoundError) as error:
        FinanceService(fake_repository).compare(
            {"corp_codes": ["00000001", "99999999"], "period": "current"}
        )

    assert error.value.code == "COMPANY_NOT_FOUND"
    assert error.value.details == {"corp_code": "99999999"}
