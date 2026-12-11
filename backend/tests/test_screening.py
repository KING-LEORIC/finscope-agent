"""v7.3 기업 검색의 필터·정렬·집계 계약을 검증한다."""

from dataclasses import replace
from decimal import Decimal
from unittest.mock import Mock, call

import pytest

from app.core.protocols import DataRepository
from app.core.schemas import SearchRequest, format_ratio
from app.core.semantic_rules import ALL_KEYS, METRIC_KEYS, PERIODS, UNIT_WARNING
from app.finance.screening import build_index
from app.finance.service import FinanceService


@pytest.fixture
def bundle_factory(fake_repository):
    """계약 fixture에서 통화, 기수별 매출, 결측을 바꾼 기업을 만든다."""
    base = fake_repository.get_accounts("00000001")

    def make(
        corp_code,
        revenue=(100, 120, 140),
        *,
        name=None,
        stock_code=None,
        currency="KRW",
        fs_div="CFS",
        operating_income=14,
        current_assets=50,
        revenue_evidence=True,
    ):
        company = replace(
            base.company,
            corp_code=corp_code,
            corp_name=name or f"기업 {corp_code}",
            stock_code=stock_code or corp_code[-6:],
            currency=currency,
            fs_div=fs_div,
        )
        rerouted = dict(zip(PERIODS, revenue, strict=True))
        values = {
            **{("revenue", period): amount for period, amount in rerouted.items()},
            ("operating_income", "current"): operating_income,
            ("current_assets", "current"): current_assets,
        }
        accounts = []
        for point in base.accounts:
            amount = values.get((point.key, point.period), point.value)
            accounts.append(
                replace(
                    point,
                    value=Decimal(amount) if amount is not None else None,
                    status="OK" if amount is not None else "MISSING_AMOUNT",
                    unit=currency,
                    evidence_ids=(
                        ()
                        if point.key == "revenue" and not revenue_evidence
                        else point.evidence_ids
                    ),
                )
            )
        return replace(base, company=company, accounts=tuple(accounts))

    return make


def _repository(*bundles):
    """정렬되지 않은 목록을 반환하는 저장소로 기동 시 정렬을 검증한다."""
    repository = Mock(spec=DataRepository)
    repository.list_companies.return_value = [bundle.company for bundle in bundles]
    repository.get_accounts.side_effect = {
        bundle.company.corp_code: bundle for bundle in bundles
    }.__getitem__
    return repository


def _screen(repository, **fields):
    """HTTP 계층이 기본값을 채운 정규 요청으로 실제 서비스 메서드를 호출한다."""
    return FinanceService(repository).screen(SearchRequest(**fields).to_internal())


def _codes(result):
    return [row.company.corp_code for row in result.rows]


def test_default_search_and_one_snapshot_for_all_pages(bundle_factory):
    # KRW 22개 중 마지막 1개는 당기 매출 누락, USD 1개는 기본 목록에서 제외된다.
    bundles = [bundle_factory(f"{n:08d}", (100, 120, 140 + n)) for n in range(1, 22)]
    bundles.append(bundle_factory("00000022", (100, 120, None)))
    bundles.append(bundle_factory("00000023", currency="USD"))
    repository = _repository(*reversed(bundles))
    index = build_index(repository)
    service = FinanceService(repository, screen_index=index)

    result = service.screen(SearchRequest().to_internal())
    second = service.screen(SearchRequest(page=2).to_internal())
    overflow = service.screen(SearchRequest(page=3).to_internal())

    assert [detail.company.corp_code for detail in index.details] == [
        f"{n:08d}" for n in range(1, 24)
    ]
    assert repository.get_accounts.call_args_list == [
        call(f"{n:08d}") for n in range(1, 24)
    ]
    assert repository.list_companies.call_count == 1
    assert result.applied == SearchRequest().to_internal()
    assert (result.universe_count, result.total, result.excluded_missing) == (23, 22, 0)
    assert _codes(result) == [f"{n:08d}" for n in range(21, 1, -1)]
    assert (result.page, result.page_size) == (1, 20)
    assert _codes(second) == ["00000001", "00000022"]
    assert overflow.rows == ()
    assert overflow.total == result.total
    assert UNIT_WARNING in result.warnings
    assert [average.key for average in result.averages] == list(METRIC_KEYS)
    assert result.averages[0].count == 21
    assert overflow.averages == second.averages == result.averages


def test_sort_keeps_null_last_and_corp_code_ties_in_both_directions(bundle_factory):
    bundles = [
        bundle_factory("00000004", (100, 120, 200), name="Zulu"),
        bundle_factory("00000003", (100, 120, 200), name="Zulu"),
        bundle_factory("00000002", (100, 120, None), name="alpha"),
        bundle_factory("00000001", (100, 120, 100), name="Bravo"),
    ]
    repository = _repository(*bundles)
    service = FinanceService(repository)

    descending = service.screen(SearchRequest().to_internal())
    ascending = service.screen(
        SearchRequest(sort={"key": "revenue", "direction": "asc"}).to_internal()
    )
    names = service.screen(
        SearchRequest(sort={"key": "corp_name", "direction": "asc"}).to_internal()
    )

    assert _codes(descending) == ["00000003", "00000004", "00000001", "00000002"]
    assert _codes(ascending) == ["00000001", "00000003", "00000004", "00000002"]
    assert _codes(names) == ["00000001", "00000003", "00000004", "00000002"]
    assert repository.list_companies.call_count == 1


@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_rank_excludes_missing_value_and_missing_evidence_before_paging(
    bundle_factory, direction
):
    service = FinanceService(
        _repository(
            bundle_factory("00000001", (100, 120, None)),
            bundle_factory("00000002", (100, 120, 900), revenue_evidence=False),
            bundle_factory("00000003", (100, 120, 100)),
        )
    )
    request = SearchRequest(
        sort={"key": "revenue", "direction": direction}, page_size=1
    ).to_internal()

    ranked = service.screen(request, rank_only=True)
    second = service.screen({**request, "page": 2}, rank_only=True)
    browsing = service.screen(request)

    assert (ranked.total, ranked.excluded_missing, _codes(ranked)) == (
        1,
        2,
        ["00000003"],
    )
    assert ranked.averages[0].count == ranked.medians[0].count == 1
    assert second.rows == ()
    assert (browsing.total, browsing.excluded_missing) == (3, 0)


def test_oldest_revenue_growth_has_no_rankable_companies(bundle_factory):
    service = FinanceService(_repository(bundle_factory("00000001")))
    request = SearchRequest(
        period="two_back", sort={"key": "revenue_growth", "direction": "asc"}
    ).to_internal()

    ranked = service.screen(request, rank_only=True)

    assert (ranked.total, ranked.excluded_missing, ranked.rows) == (0, 1, ())


def test_query_currency_and_statement_basis_filters(bundle_factory):
    repository = _repository(
        bundle_factory(
            "00000001",
            name="Straße 그룹",
            stock_code="12345A",
            currency="USD",
            fs_div="OFS",
        ),
        bundle_factory("00000002", name="STRASSE 12345A 보유", currency="USD"),
        bundle_factory("00000003", name="Straße 한국"),
    )
    service = FinanceService(repository)

    company_name = service.screen(
        SearchRequest(query="  strasse  ", currency="USD").to_internal()
    )
    stock_code = service.screen(
        SearchRequest(query="12345a", currency="USD").to_internal()
    )
    company_code = service.screen(
        SearchRequest(query="00000002", currency="USD").to_internal()
    )
    separated = service.screen(
        SearchRequest(query="strasse", currency="USD", fs_div="OFS").to_internal()
    )

    assert company_name.universe_count == 3
    assert _codes(company_name) == ["00000001", "00000002"]
    assert _codes(stock_code) == _codes(separated) == ["00000001"]
    assert _codes(company_code) == ["00000002"]
    assert all(
        point.unit == "USD"
        for series in stock_code.rows[0].series
        for point in series.points
    )
    assert all(value.unit in {"USD", "%"} for value in stock_code.rows[0].values)


def test_filters_and_trends_distinguish_false_from_missing(bundle_factory):
    repository = _repository(
        bundle_factory("00000001"),
        bundle_factory("00000002", (100, None, 140)),
        bundle_factory("00000003", (100, None, 140), current_assets=40),
        bundle_factory("00000004", (160, 150, 140), current_assets=None),
        bundle_factory("00000005", (100, 120, None)),
    )

    result = _screen(
        repository,
        filters=[
            {"key": "current_assets", "op": "gte", "value": "50"},
            {"key": "revenue", "op": "gt", "value": "130"},
        ],
        trends=[{"key": "revenue", "direction": "increasing"}],
    )

    assert _codes(result) == ["00000001"]
    assert (result.total, result.excluded_missing) == (1, 2)


@pytest.mark.parametrize(
    ("operation", "threshold", "matches"),
    [
        ("gte", "9007199254740993", True),
        ("gt", "9007199254740993", False),
        ("eq", "9007199254740993", True),
        ("lte", "9007199254740993", True),
        ("lt", "9007199254740994", True),
        ("eq", "9007199254740992", False),
    ],
)
def test_decimal_filters_use_the_requested_period(
    bundle_factory, operation, threshold, matches
):
    repository = _repository(
        bundle_factory("00000001", (100, 9007199254740993, 9007199254740994))
    )
    result = _screen(
        repository,
        period="previous",
        filters=[{"key": "revenue", "op": operation, "value": threshold}],
    )

    assert result.total == int(matches)
    if matches:
        row = result.rows[0]
        assert [value.key for value in row.values] == list(ALL_KEYS)
        assert {value.period for value in row.values} == {"previous"}
        assert [series.key for series in row.series] == ["revenue", "operating_income"]
        assert all(
            tuple(point.period for point in series.points) == PERIODS
            for series in row.series
        )


def test_average_uses_all_unrounded_values_and_empty_results_keep_warning(
    bundle_factory,
):
    repository = _repository(
        bundle_factory("00000001", (100, 150, 200), operating_income="15.008"),
        bundle_factory("00000002", (101, 200, 400), operating_income="15.016"),
    )
    service = FinanceService(repository)
    result = service.screen(SearchRequest(page_size=1).to_internal())
    empty = service.screen(SearchRequest(currency="JPY").to_internal())

    assert _codes(result) == ["00000002"]
    assert (result.averages[0].value, result.averages[0].count) == (Decimal("5.629"), 2)
    assert format_ratio(result.averages[0].value) == "5.63"
    assert (empty.universe_count, empty.total, empty.excluded_missing) == (2, 0, 0)
    assert empty.rows == ()
    assert all(
        average.value is None and average.count == 0 for average in empty.averages
    )
    assert UNIT_WARNING in empty.warnings


def test_median_uses_filtered_unrounded_samples_across_pages(bundle_factory):
    """극단값, 결측, 필터 탈락 기업이 섞여도 유효한 전체 검색 표본으로 계산한다."""
    # KRW 기업 가운데 유효 영업이익률은 3개다. 매출 필터를 적용하면 극단값이 빠져 2개가 남는다.
    repository = _repository(
        bundle_factory("00000001", (100, 150, 200), operating_income="15.008"),
        bundle_factory("00000002", (101, 200, 400), operating_income="15.016"),
        bundle_factory("00000003", (1, 1, 1), operating_income=100),
        bundle_factory("00000004", (100, 150, 200), operating_income=None),
        bundle_factory("00000005", currency="USD"),
    )
    service = FinanceService(repository)
    all_results = service.screen(SearchRequest().to_internal())
    filters = [{"key": "revenue", "op": "gte", "value": "200"}]
    first = service.screen(SearchRequest(filters=filters, page_size=1).to_internal())
    last = service.screen(
        SearchRequest(filters=filters, page_size=1, page=3).to_internal()
    )
    empty = service.screen(SearchRequest(currency="JPY").to_internal())

    assert [item.key for item in all_results.medians] == list(METRIC_KEYS)
    assert (all_results.medians[0].value, all_results.medians[0].count) == (
        Decimal("7.504"),
        3,
    )
    assert all_results.averages[0].value != all_results.medians[0].value
    assert first.total == 3
    assert (first.medians[0].value, first.medians[0].count) == (Decimal("5.629"), 2)
    # 첫 페이지와 끝 페이지의 기업은 달라도 집계 표본과 중앙값은 동일해야 한다.
    assert first.rows != last.rows
    assert first.medians == last.medians
    assert all(item.value is None and item.count == 0 for item in empty.medians)
