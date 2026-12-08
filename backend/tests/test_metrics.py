"""v7.3 재무지표 산식과 경계 조건을 공통 내부 모델로 검증한다."""

from dataclasses import replace
from decimal import Decimal, localcontext

import pytest

from app.core.internal_models import AccountBundle, CompanyRef, Value
from app.core.schemas import format_ratio
from app.core.semantic_rules import ACCOUNT_KEYS, METRIC_KEYS, PERIODS, UNIT_WARNING
from app.finance.metrics import calculate_metrics


@pytest.fixture
def samsung_bundle():
    """데이터 명세 6절의 삼성전자 공시 표본을 전전기부터 구성한다."""
    company = CompanyRef(
        "00126380", "005930", "삼성전자", "20260310002820", "CFS", "KRW", 2025, "11011"
    )
    # 각 행은 전전기, 전기, 당기 금액이며 1,000,000을 곱해 원 단위를 복원한다.
    amounts = (
        (455905980, 514531948, 566942110),
        (92228115, 112339878, 130621773),
        (363677865, 402192070, 436320337),
        (195936557, 227062266, 247684612),
        (75719452, 93326299, 106411348),
        (258935494, 300870903, 333605938),
        (6566976, 32725961, 43601051),
        (15487100, 34451351, 45206805),
        (44137427, 72982621, 85315148),
    )
    accounts = tuple(
        Value(
            key,
            period,
            f"제{55 + index}기",
            Decimal(amount * 1_000_000),
            "KRW",
            "OK",
            (f"{key}-{period}",),
            (),
        )
        for key, balances in zip(ACCOUNT_KEYS, amounts, strict=True)
        for index, (period, amount) in enumerate(zip(PERIODS, balances, strict=True))
    )
    return AccountBundle(company, accounts, (), (UNIT_WARNING,))


def _with_account(bundle, key, period, **changes):
    """정상 표본의 특정 계정 슬롯만 교체해 경계 값을 만든다."""
    return replace(
        bundle,
        accounts=tuple(
            replace(account, **changes)
            if (account.key, account.period) == (key, period)
            else account
            for account in bundle.accounts
        ),
    )


def _metric(bundle, key, period="current"):
    """선택한 지표와 기간의 결과를 꺼낸다."""
    return next(
        item
        for item in calculate_metrics(bundle)
        if (item.key, item.period) == (key, period)
    )


def test_samsung_reference_and_metric_order(samsung_bundle):
    metrics = calculate_metrics(samsung_bundle)

    assert [(item.key, item.period) for item in metrics] == [
        (key, period) for key in METRIC_KEYS for period in PERIODS
    ]
    assert all(item.unit == "%" for item in metrics)
    assert [
        format_ratio(item.value) for item in metrics if item.period == "current"
    ] == [
        "13.07",
        "13.55",
        "29.94",
        "232.76",
        "10.88",
        "10.78",
    ]


@pytest.mark.parametrize("key", ["revenue_growth", "roe"])
def test_two_back_is_unavailable_and_previous_uses_two_back(samsung_bundle, key):
    oldest = _metric(samsung_bundle, key, "two_back")
    previous = _metric(samsung_bundle, key, "previous")

    assert (oldest.value, oldest.status, oldest.period_label) == (
        None,
        "UNAVAILABLE_PERIOD",
        "제55기",
    )
    assert previous.status == "OK"
    assert previous.evidence_ids[-1].endswith("-two_back")
    assert (
        format_ratio(previous.value) == {"revenue_growth": "16.20", "roe": "9.00"}[key]
    )


@pytest.mark.parametrize("amount", [Decimal(0), Decimal(-1)])
@pytest.mark.parametrize(
    ("key", "account", "period"),
    [
        ("operating_margin", "revenue", "current"),
        ("net_margin", "revenue", "current"),
        ("debt_ratio", "equity", "current"),
        ("current_ratio", "current_liabilities", "current"),
        ("revenue_growth", "revenue", "previous"),
        ("roe", "equity", "current"),
        ("roe", "equity", "previous"),
    ],
)
def test_denominators_must_be_positive(samsung_bundle, amount, key, account, period):
    bundle = _with_account(samsung_bundle, account, period, value=amount)
    item = _metric(bundle, key)

    assert item.value is None
    assert item.status == "INVALID_DENOMINATOR"
    assert "INVALID_DENOMINATOR" in item.warnings


@pytest.mark.parametrize(
    ("account", "key"),
    [("operating_income", "operating_margin"), ("net_income", "roe")],
)
def test_negative_profit_is_valid(samsung_bundle, account, key):
    bundle = _with_account(samsung_bundle, account, "current", value=Decimal(-100))
    result = _metric(bundle, key)

    assert result.status == "OK"
    assert result.value < 0


def test_decimal_context_and_wire_rounding(samsung_bundle):
    bundle = _with_account(samsung_bundle, "revenue", "current", value=Decimal(300))
    bundle = _with_account(bundle, "operating_income", "current", value=Decimal(1))

    with localcontext(prec=4) as caller_context:
        item = _metric(bundle, "operating_margin")
        assert caller_context.prec == 4

    assert item.value == Decimal("0." + "3" * 50)

    tie = _with_account(bundle, "revenue", "current", value=Decimal(20))
    tie = _with_account(tie, "operating_income", "current", value=Decimal("0.201"))
    item = _metric(tie, "operating_margin")
    assert item.value == Decimal("1.005")
    assert format_ratio(item.value) == "1.01"


def test_equivalent_period_labels_and_evidence_are_preserved(samsung_bundle):
    bundle = _with_account(
        samsung_bundle,
        "net_income",
        "current",
        period_label="제 57 기",
        evidence_ids=("shared", "income"),
        warnings=(UNIT_WARNING,),
    )
    bundle = _with_account(
        bundle,
        "equity",
        "current",
        evidence_ids=("shared", "current"),
        warnings=(UNIT_WARNING,),
    )
    result = _metric(bundle, "roe")

    assert result.status == "OK"
    assert result.period_label == "제 57 기"
    assert result.evidence_ids == ("shared", "income", "current", "equity-previous")
    assert result.warnings == (UNIT_WARNING,)


@pytest.mark.parametrize(
    ("key", "account", "period", "label"),
    [
        ("net_margin", "net_income", "current", None),
        ("net_margin", "net_income", "current", "제56기"),
        ("revenue_growth", "revenue", "previous", "제55기"),
        ("revenue_growth", "revenue", "previous", "2024년"),
        ("roe", "equity", "previous", "2024년"),
    ],
)
def test_incomparable_periods_block_derived_values(
    samsung_bundle, key, account, period, label
):
    bundle = _with_account(samsung_bundle, account, period, period_label=label)
    result = _metric(bundle, key)

    assert (result.value, result.status) == (None, "PERIOD_MISMATCH")
    assert "PERIOD_MISMATCH" in result.warnings


def test_failure_priority_retains_all_reasons(samsung_bundle):
    bundle = _with_account(
        samsung_bundle,
        "net_income",
        "current",
        value=None,
        status="MISSING_AMOUNT",
    )
    bundle = _with_account(
        bundle,
        "equity",
        "current",
        value=Decimal(-1),
        period_label="제58기",
    )
    result = _metric(bundle, "roe")

    assert (result.value, result.status) == (None, "PERIOD_MISMATCH")
    assert result.warnings == (
        "PERIOD_MISMATCH",
        "MISSING_AMOUNT",
        "INVALID_DENOMINATOR",
    )


@pytest.mark.parametrize(
    ("status", "other_status"),
    [
        ("MISSING_ACCOUNT", "INVALID_AMOUNT"),
        ("INVALID_AMOUNT", "AMBIGUOUS_ACCOUNT"),
        ("AMBIGUOUS_ACCOUNT", "PERIOD_MISMATCH"),
    ],
)
def test_upstream_failure_priority(samsung_bundle, status, other_status):
    bundle = _with_account(
        samsung_bundle, "net_income", "current", value=None, status=status
    )
    bundle = _with_account(
        bundle, "revenue", "current", value=None, status=other_status
    )
    result = _metric(bundle, "net_margin")

    assert (result.value, result.status) == (None, status)
    assert result.warnings == (status, other_status)


def test_unavailable_takes_priority_over_missing_account(samsung_bundle):
    bundle = _with_account(
        samsung_bundle,
        "revenue",
        "two_back",
        value=None,
        status="MISSING_ACCOUNT",
    )
    result = _metric(bundle, "revenue_growth", "two_back")

    assert (result.value, result.status) == (None, "UNAVAILABLE_PERIOD")
    assert result.warnings == ("UNAVAILABLE_PERIOD", "MISSING_ACCOUNT")
