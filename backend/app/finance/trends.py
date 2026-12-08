"""계정·지표 시계열을 구성하고 세 기간의 추세 일치 여부를 판정한다."""

from typing import Literal, cast

from app.core.internal_models import Key, Period, Series, Value
from app.core.semantic_rules import ALL_KEYS, PERIODS
from app.finance.metrics import normalize_period_label


def build_series(corp_code: str, values: tuple[Value, ...]) -> tuple[Series, ...]:
    """제공된 계정·지표를 계약 순서로 묶고 결측 슬롯도 원래 Value로 보존한다."""
    points_by_key: dict[Key, dict[Period, Value]] = {}
    for value in values:
        points = points_by_key.setdefault(value.key, {})
        if value.period in points:
            raise ValueError(f"시계열 기간 중복: {value.key}/{value.period}")
        points[value.period] = value

    periods = cast(tuple[Period, ...], PERIODS)
    series = []
    for key in cast(tuple[Key, ...], ALL_KEYS):
        if key not in points_by_key:
            continue
        points = points_by_key[key]
        if points.keys() != set(periods):
            raise ValueError(f"시계열 기간 슬롯이 불완전합니다: {key}")
        series.append(
            Series(corp_code, key, tuple(points[period] for period in periods))
        )
    return tuple(series)


def matches_trend(
    series: Series, direction: Literal["increasing", "decreasing"]
) -> bool | None:
    """요청 추세가 맞으면 True, 다르면 False, 비교할 수 없으면 None을 반환한다."""
    if tuple(point.period for point in series.points) != PERIODS:
        return None

    # 연도 추정 없이 명시적인 세 기수가 연속일 때만 비교한다.
    first_term, middle_term, last_term = (
        normalize_period_label(point.period_label) for point in series.points
    )
    if not (
        isinstance(first_term, int)
        and isinstance(middle_term, int)
        and isinstance(last_term, int)
        and first_term + 1 == middle_term == last_term - 1
    ):
        return None

    # 원본 Decimal 값으로 비교하므로 음수와 0도 추세에 포함된다.
    amounts = tuple(
        point.value
        for point in series.points
        if point.status == "OK" and point.value is not None and point.value.is_finite()
    )
    if len(amounts) != len(PERIODS):
        return None

    first, middle, last = amounts
    return first < middle < last if direction == "increasing" else first > middle > last
