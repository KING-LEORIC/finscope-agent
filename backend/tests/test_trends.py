"""재무 시계열과 3기간 검색 추세의 판정 기준을 검증한다."""

from dataclasses import replace
from decimal import Decimal

import pytest

from app.core.internal_models import Series, Value
from app.core.semantic_rules import ALL_KEYS, METRIC_KEYS, PERIODS
from app.finance.trends import build_series, matches_trend


def _points(key, amounts, labels=("제55기", "제 56 기", "제57기")):
    """공통 Value 모델로 전전기·전기·당기 관측값을 만든다."""
    return tuple(
        Value(
            key=key,
            period=period,
            period_label=label,
            value=Decimal(amount) if amount is not None else None,
            unit="%" if key in METRIC_KEYS else "KRW",
            status="OK" if amount is not None else "MISSING_AMOUNT",
            evidence_ids=(f"{key}-{period}",),
            warnings=("MISSING_AMOUNT",) if amount is None else (),
        )
        for period, amount, label in zip(PERIODS, amounts, labels, strict=True)
    )


@pytest.mark.parametrize(
    ("key", "amounts", "increasing", "decreasing"),
    [
        ("revenue", (100, 120, 140), True, False),
        ("revenue", (140, 120, 100), False, True),
        ("revenue", (100, 100, 140), False, False),
        ("revenue", (140, 100, 100), False, False),
        ("revenue", (100, 120, 110), False, False),
        ("revenue", (100, 80, 110), False, False),
        ("operating_income", (-120, -100, -80), True, False),
        ("operating_income", (-120, 0, 80), True, False),
        ("operating_income", (80, 0, -120), False, True),
        ("revenue", ("100.001", "100.002", "100.003"), True, False),
    ],
)
def test_strict_trend_uses_original_values(key, amounts, increasing, decreasing):
    series = Series("00126380", key, _points(key, amounts))

    assert matches_trend(series, "increasing") is increasing
    assert matches_trend(series, "decreasing") is decreasing


@pytest.mark.parametrize(
    "labels",
    [
        ("제55기", None, "제57기"),
        ("제55기", "제55기", "제57기"),
        ("제55기", "제57기", "제58기"),
        ("제55기", "제56기", "제58기"),
        ("2023년", "2024년", "2025년"),
    ],
)
def test_unverified_terms_make_trend_unavailable(labels):
    series = Series("00126380", "revenue", _points("revenue", (100, 120, 140), labels))

    assert matches_trend(series, "increasing") is None
    assert matches_trend(series, "decreasing") is None


def test_trend_requires_three_values_and_the_correct_period_slots():
    missing = _points("revenue", (100, None, 140))
    complete = _points("revenue", (100, 120, 140))
    invalid = (complete[0], replace(complete[1], status="INVALID_AMOUNT"), complete[2])

    for points in (missing, invalid, complete[1:], complete[::-1]):
        result = matches_trend(Series("00126380", "revenue", points), "increasing")
        assert result is None


@pytest.mark.parametrize(
    ("amounts", "any_decrease", "no_decrease"),
    [
        ((100, 80, 110), True, False),
        ((100, 120, 110), True, False),
        ((100, 90, 80), True, False),
        ((100, 100, 140), False, True),
        ((-0, 0, 0), False, True),
        ((-10, -20, 0), True, False),
        ((100, 80, None), None, None),
        ((None, 80, 70), None, None),
    ],
)
def test_decline_counts_use_both_adjacent_periods(amounts, any_decrease, no_decrease):
    series = Series("00126380", "operating_income", _points("operating_income", amounts))

    assert matches_trend(series, "any_decrease") is any_decrease
    assert matches_trend(series, "no_decrease") is no_decrease


@pytest.mark.parametrize("change", [{"evidence_ids": ()}, {"period_label": "제54기"}, {"unit": "USD"}])
def test_decline_count_is_indeterminate_when_an_interval_cannot_be_verified(change):
    first, middle, last = _points("operating_income", (100, 80, 70))
    series = Series("00126380", "operating_income", (replace(first, **change), middle, last))

    assert matches_trend(series, "any_decrease") is None
    assert matches_trend(series, "no_decrease") is None


def test_build_series_orders_all_15_keys_and_preserves_missing_points():
    values = tuple(
        point for key in ALL_KEYS for point in _points(key, (100, None, 140))
    )

    series = build_series("00126380", values[::-1])

    assert [item.key for item in series] == list(ALL_KEYS)
    assert all(item.corp_code == "00126380" for item in series)
    for index, item in enumerate(series):
        expected = values[index * 3 : (index + 1) * 3]
        assert item.points == expected
        assert item.points[1].value is None
        assert item.points[1].warnings == ("MISSING_AMOUNT",)


def test_build_series_rejects_duplicate_or_absent_period_slots():
    points = _points("revenue", (100, 120, 140))

    with pytest.raises(ValueError, match="중복"):
        build_series("00126380", (*points, points[0]))
    with pytest.raises(ValueError, match="슬롯"):
        build_series("00126380", points[:-1])
