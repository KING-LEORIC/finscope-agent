"""계정·지표의 시계열, 직전 기 대비 변화, 세 기간 추세를 다룬다."""

from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from typing import cast

from app.core.internal_models import Key, Period, Series, TrendDirection, Value
from app.core.semantic_rules import ALL_KEYS, PERIODS
from app.finance.metrics import normalize_period_label

_CHANGE_CONTEXT = Context(prec=50, rounding=ROUND_HALF_UP)


def adjacent_change(previous: Value, selected: Value) -> Decimal | None:
    """같은 항목의 연속 기수와 양쪽 근거가 확인되면 직전 기 대비 차이를 구한다."""
    if (
        previous.key != selected.key
        or previous.unit != selected.unit
        or (previous.period, selected.period)
        not in (("two_back", "previous"), ("previous", "current"))
    ):
        return None

    # 슬롯 순서만으로 회계기간을 추정하지 않는다. 원문의 기수도 연속이어야 한다.
    first = normalize_period_label(previous.period_label)
    last = normalize_period_label(selected.period_label)
    if not (isinstance(first, int) and isinstance(last, int) and last == first + 1):
        return None

    before, after = previous.value, selected.value
    if (
        previous.status != "OK"
        or selected.status != "OK"
        or before is None
        or after is None
        or not before.is_finite()
        or not after.is_finite()
        or not previous.evidence_ids
        or not selected.evidence_ids
    ):
        return None
    with localcontext(_CHANGE_CONTEXT):
        return after - before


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


def matches_trend(series: Series, direction: TrendDirection) -> bool | None:
    """요청 추세가 맞으면 True, 다르면 False, 비교할 수 없으면 None을 반환한다."""
    if tuple(point.period for point in series.points) != PERIODS:
        return None

    if direction in ("any_decrease", "no_decrease"):
        first, middle, last = series.points
        earlier = adjacent_change(first, middle)
        latest = adjacent_change(middle, last)
        # 한쪽에서 감소를 확인했더라도 다른 구간을 검증할 수 없으면 판정 불가다.
        if earlier is None or latest is None:
            return None
        declined = earlier < 0 or latest < 0
        return declined if direction == "any_decrease" else not declined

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
