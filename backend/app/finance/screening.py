"""불변 재무 스냅샷을 만들고 기업 검색·필터·정렬·집계를 수행한다."""

import re
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from operator import eq, ge, gt, itemgetter, le, lt
from statistics import median
from typing import cast

from app.core.internal_models import (
    AccountBundle,
    Average,
    DetailResult,
    Filter,
    Key,
    Median,
    MetricKey,
    ScreenIndex,
    SearchRequest,
    SearchResult,
    SearchRow,
    Trend,
    Value,
)
from app.core.protocols import DataRepository
from app.core.semantic_rules import METRIC_KEYS, UNIT_WARNING
from app.finance.metrics import calculate_metrics
from app.finance.trends import build_series, matches_trend

_CODE_QUERY = re.compile(r"[0-9]{8}|[a-z0-9]{6}")
_CHART_KEYS = ("revenue", "operating_income")
_COMPARE = {"gte": ge, "lte": le, "eq": eq, "gt": gt, "lt": lt}
_AGGREGATE_CONTEXT = Context(prec=50, rounding=ROUND_HALF_UP)


def build_detail(bundle: AccountBundle) -> DetailResult:
    """상세 조회와 검색 인덱스가 같은 계정·지표·시계열을 사용하도록 조립한다."""
    metrics = calculate_metrics(bundle)
    return DetailResult(
        company=bundle.company,
        accounts=bundle.accounts,
        metrics=metrics,
        series=build_series(bundle.company.corp_code, bundle.accounts + metrics),
        warnings=bundle.warnings,
    )


def build_index(repository: DataRepository) -> ScreenIndex:
    """상장 기업의 상세를 한 번씩 계산하고 기업코드 순으로 스냅샷을 만든다."""
    companies = sorted(
        repository.list_companies(), key=lambda company: company.corp_code
    )
    return ScreenIndex(
        tuple(build_detail(repository.get_accounts(c.corp_code)) for c in companies)
    )


def search(
    index: ScreenIndex, request: SearchRequest, *, rank_only: bool = False
) -> SearchResult:
    """정규 검색 요청을 받아 전체 집계와 요청 페이지의 행을 반환한다."""
    query = request["query"].strip().casefold()
    query_is_code = _CODE_QUERY.fullmatch(query) is not None
    filters = tuple((item, Decimal(item["value"])) for item in request["filters"])
    period = request["period"]
    sort_key = request["sort"]["key"]
    excluded_missing = 0
    warnings = dict.fromkeys((UNIT_WARNING,))
    matches: list[tuple[Decimal | str | None, SearchRow]] = []

    for detail in index.details:
        company = detail.company
        if company.currency != request["currency"]:
            continue
        if request["fs_div"] is not None and company.fs_div != request["fs_div"]:
            continue
        if query_is_code:
            if query not in (company.corp_code, company.stock_code.casefold()):
                continue
        elif query not in company.corp_name.casefold():
            continue

        row = SearchRow(
            company=company,
            values=tuple(
                v for v in detail.accounts + detail.metrics if v.period == period
            ),
            series=tuple(
                series for series in detail.series if series.key in _CHART_KEYS
            ),
        )
        amounts = {value.key: _valid_amount(value) for value in row.values}
        decision = _matches_conditions(row, amounts, filters, request["trends"])
        if decision is None:
            excluded_missing += 1
        elif decision:
            rank = company.corp_name if sort_key == "corp_name" else amounts[sort_key]
            # 순위 요청은 선택 기간에 값과 출처가 모두 있는 기업만 집계·페이지 분할에 포함한다.
            if (
                rank_only
                and sort_key != "corp_name"
                and (
                    rank is None
                    or not any(
                        point.key == sort_key and point.evidence_ids
                        for point in row.values
                    )
                )
            ):
                excluded_missing += 1
                continue
            matches.append((rank, row))
            warnings.update(dict.fromkeys(detail.warnings))

    # 필터를 통과한 모든 기업이 집계 대상이다. 화면에 표시할 행은 집계한 뒤 정렬하고 자른다.
    averages, medians = _aggregate_metrics(tuple(row for _, row in matches))
    # 안정 정렬로 같은 값의 기업코드 순서를 유지하고 결측은 양 방향 모두 뒤에 둔다.
    ranked = sorted(
        (item for item in matches if item[0] is not None),
        key=itemgetter(0),
        reverse=request["sort"]["direction"] == "desc",
    )
    ordered = [row for _, row in ranked] + [
        row for rank, row in matches if rank is None
    ]
    page, page_size = request["page"], request["page_size"]
    start = (page - 1) * page_size
    return SearchResult(
        applied=request,
        universe_count=len(index.details),
        total=len(matches),
        excluded_missing=excluded_missing,
        page=page,
        page_size=page_size,
        rows=tuple(ordered[start : start + page_size]),
        averages=averages,
        warnings=tuple(warnings),
        medians=medians,
    )


def _valid_amount(point: Value) -> Decimal | None:
    """판정에 사용할 수 있는 원본 Decimal 값만 꺼낸다."""
    return point.value if point.status == "OK" else None


def _matches_conditions(
    row: SearchRow,
    amounts: dict[Key, Decimal | None],
    filters: tuple[tuple[Filter, Decimal], ...],
    trends: list[Trend],
) -> bool | None:
    """모든 조건을 AND로 평가하며 명시적 불충족을 판정 불가보다 우선한다."""
    missing = False
    for criterion, threshold in filters:
        amount = amounts[criterion["key"]]
        if amount is None:
            missing = True
        elif not _COMPARE[criterion["op"]](amount, threshold):
            return False

    series_by_key = {series.key: series for series in row.series}
    for trend in trends:
        result = matches_trend(series_by_key[trend["key"]], trend["direction"])
        if result is False:
            return False
        if result is None:
            missing = True
    return None if missing else True


def _aggregate_metrics(
    rows: tuple[SearchRow, ...],
) -> tuple[tuple[Average, ...], tuple[Median, ...]]:
    """같은 지표별 유효 표본에서 50자리 Decimal 평균과 중앙값을 구한다."""
    keys = cast(tuple[MetricKey, ...], METRIC_KEYS)
    # 평균과 중앙값은 같은 표본으로 계산한다. 기업마다 누락된 지표가 달라 표본 수는 지표별로 센다.
    samples: dict[Key, list[Decimal]] = {key: [] for key in keys}
    for row in rows:
        for point in row.values:
            amount = _valid_amount(point)
            if point.key in samples and amount is not None:
                samples[point.key].append(amount)

    averages = []
    medians = []
    # Decimal 원값을 유지한다. 짝수 표본의 중앙값을 계산할 때도 기존 집계 정밀도를 적용한다.
    with localcontext(_AGGREGATE_CONTEXT):
        for key in keys:
            values = samples[key]
            count = len(values)
            average_value = sum(values, Decimal(0)) / count if count else None
            # 홀수는 가운데 값, 짝수는 가운데 두 값의 평균이다. 표본이 없으면 None을 반환한다.
            median_value = median(values) if count else None
            averages.append(Average(key, average_value, count))
            medians.append(Median(key, median_value, count))
    return tuple(averages), tuple(medians)
