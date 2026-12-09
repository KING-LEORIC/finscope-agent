"""실제 재무 데이터와 Repository 및 재무 지표 회귀 검증."""

import csv
import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal, localcontext

import pytest
from app.core.config import get_settings
from app.core.errors import CompanyNotFoundError, EvidenceNotFoundError
from app.data import repository
from app.data.database import connect_db
from app.data.loader import sha256_file

pytestmark = pytest.mark.real_data

DATASET_HASH = "807dedd44e1d0055487765532c75f4c912e5b76fc36aa71d7e6798334d891210"

ROW_COUNT = 503190
COMPANY_COUNT = 2791
SAMSUNG = "00126380"

PERIODS = ("two_back", "previous", "current")

PERIOD_COLUMNS = {
    "two_back": ("bfefrmtrm_nm", "bfefrmtrm_amount"),
    "previous": ("frmtrm_nm", "frmtrm_amount"),
    "current": ("thstrm_nm", "thstrm_amount"),
}

PERIOD_LABELS = {"two_back": "제55기", "previous": "제56기", "current": "제57기"}

# DATA SPEC 5절: 전전기, 전기, 당기 순서.
EXPECTED_ACCOUNTS = {
    "assets": ("455905980000000", "514531948000000", "566942110000000"),
    "liabilities": ("92228115000000", "112339878000000", "130621773000000"),
    "equity": ("363677865000000", "402192070000000", "436320337000000"),
    "current_assets": ("195936557000000", "227062266000000", "247684612000000"),
    "current_liabilities": ("75719452000000", "93326299000000", "106411348000000"),
    "revenue": ("258935494000000", "300870903000000", "333605938000000"),
    "operating_income": ("6566976000000", "32725961000000", "43601051000000"),
    "net_income": ("15487100000000", "34451351000000", "45206805000000"),
    "operating_cash_flow": ("44137427000000", "72982621000000", "85315148000000"),
}

EXPECTED_METRICS = {
    "operating_margin": "13.07",
    "net_margin": "13.55",
    "debt_ratio": "29.94",
    "current_ratio": "232.76",
    "revenue_growth": "10.88",
    "roe": "10.78",
}

# DATA SPEC 11절: 기업코드, 원본 행 ID, 통화, 매출 원문.
UNIT_SAMPLES = [
    ("00126380", 340866, "KRW", "333605938000000"),
    ("00164779", 116570, "KRW", "97146675000000"),
    ("01032486", 29926, "USD", "6181806000"),
    ("01170962", 63, "CNY", "4943342767"),
    ("01041828", 286966, "JPY", "34026611684"),
]

EXPECTED_CURRENCIES = {"KRW": 499550, "USD": 1885, "CNY": 1395, "JPY": 360}

EXPECTED_CURRENCY_COMPANIES = {"KRW": 2768, "USD": 12, "CNY": 9, "JPY": 2}


@pytest.fixture(scope="module")
def settings():
    """실제 데이터 파일 및 DB 경로를 검증한다."""
    settings = get_settings()

    for path in (settings.raw_csv_path, settings.db_path, settings.quality_report_path):
        assert path.is_file(), f"필수 파일 없음: {path}"

    return settings


@pytest.fixture(scope="module")
def report(settings):
    """실제 품질 보고서를 반환한다."""
    return json.loads(settings.quality_report_path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def repo(settings):
    """현재 DB 스냅샷을 갱신하지 않고 Repository를 생성한다."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(repository, "sync_listings", lambda *args, **kwargs: None)

        return repository.prepare_repository(
            settings.resolved_data_root, "real-data-test-key"
        )


@pytest.fixture(scope="module")
def bundle(repo):
    """삼성전자의 실제 계정 묶음을 반환한다."""
    return repo.get_accounts(SAMSUNG)


@pytest.fixture(scope="module")
def source_rows(settings, bundle):
    """검증 대상 근거와 단위 표본의 CSV 원문을 추출한다."""
    target_ids = {
        row_id for evidence in bundle.evidence for row_id in evidence.source_row_ids
    }

    target_ids.update(row_id for _, row_id, _, _ in UNIT_SAMPLES)

    rows = {}

    with settings.raw_csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        for row_id, row in enumerate(reader, start=1):
            if row_id in target_ids:
                rows[row_id] = row

            if len(rows) == len(target_ids):
                break

    assert set(rows) == target_ids

    return rows


def evidence_id(sj_div, period, row_ids):
    """명세의 결정론적 Evidence ID를 독립적으로 계산한다."""
    payload = json.dumps(
        [DATASET_HASH, sj_div, period, sorted(set(row_ids))],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def get_value(values, key, period="current"):
    """지정 계정 또는 지표의 기간 슬롯을 반환한다."""
    return next(
        value for value in values if value.key == key and value.period == period
    )


def test_source_integrity(settings, report):
    """원본 해시와 SQLite 전체 행·기업·통화 분포를 검증한다."""
    assert sha256_file(settings.raw_csv_path) == DATASET_HASH

    assert report["sha256"] == DATASET_HASH
    assert report["row_count"] == ROW_COUNT
    assert report["company_count"] == COMPANY_COUNT
    assert len(report["columns"]) == 21

    with connect_db(settings.db_path) as conn:
        datasets = conn.execute(
            """
            SELECT filename, sha256, bsns_year, row_count
            FROM datasets
            """
        ).fetchall()

        assert len(datasets) == 1
        assert tuple(datasets[0]) == (
            "dart_financials_2025_enriched.csv",
            DATASET_HASH,
            2025,
            ROW_COUNT,
        )

        assert (
            conn.execute("SELECT COUNT(*) FROM raw_financials").fetchone()[0]
            == ROW_COUNT
        )

        assert (
            conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
            == COMPANY_COUNT
        )

        currencies = dict(
            conn.execute(
                """
                SELECT currency, COUNT(*)
                FROM raw_financials
                GROUP BY currency
                """
            )
        )

        currency_companies = dict(
            conn.execute(
                """
                SELECT currency, COUNT(DISTINCT corp_code)
                FROM raw_financials
                GROUP BY currency
                """
            )
        )

    assert currencies == EXPECTED_CURRENCIES
    assert currency_companies == EXPECTED_CURRENCY_COMPANIES


def test_quality_report(report):
    """초기 적재 통계와 단위 정책이 유지되는지 검증한다."""
    assert report["storage"] == "sqlite_text"

    policy = report["unit_policy"]

    assert policy["policy"] == "base_currency_assumed"
    assert policy["multiplier"] == 1
    assert policy["all_accounts_verified"] is False
    assert policy["warning"] == "UNIT_SCALE_UNVERIFIED"
    assert len(policy["verified_samples"]) == 5

    seed = report["krx_seed"]

    assert seed["as_of_date"] == "2026-12-04"
    assert seed["record_count"] == 2772
    assert seed["matched_companies"] == 2602
    assert seed["matched_rows"] == 473201
    assert seed["unmatched_companies"] == 189
    assert seed["unmatched_listings"] == 170


def test_current_listed_snapshot(settings, repo):
    """현재 상장기업 조회 범위와 제외 기업을 검증한다."""
    with connect_db(settings.db_path) as conn:
        expected = [
            tuple(row)
            for row in conn.execute(
                """
                SELECT c.corp_code, c.stock_code
                FROM companies c
                JOIN krx_listings k
                  ON c.corp_code = k.corp_code
                 AND c.stock_code = k.stock_code
                ORDER BY c.corp_code
                """
            )
        ]

        view = [
            tuple(row)
            for row in conn.execute(
                """
                SELECT corp_code, stock_code
                FROM v_listed_companies
                ORDER BY corp_code
                """
            )
        ]

        matched_rows = conn.execute(
            """
            SELECT COUNT(*)
            FROM raw_financials r
            JOIN v_listed_companies c
              ON r.corp_code = c.corp_code
            """
        ).fetchone()[0]

        snapshot = conn.execute(
            """
            SELECT DISTINCT h.source, k.as_of_date
            FROM krx_listings k
            JOIN sync_history h ON k.sync_id = h.sync_id
            """
        ).fetchall()

        assert len(snapshot) == 1

        if tuple(snapshot[0]) == ("CSV", "2026-12-04"):
            assert len(expected) == 2602
            assert matched_rows == 473201

        excluded = conn.execute(
            """
            SELECT c.corp_code, c.stock_code
            FROM companies c
            WHERE NOT EXISTS (
                SELECT 1
                FROM v_listed_companies v
                WHERE v.corp_code = c.corp_code
            )
            ORDER BY c.corp_code
            LIMIT 1
            """
        ).fetchone()

    actual = [(c.corp_code, c.stock_code) for c in repo.list_companies()]

    assert actual == expected == view
    assert repo.dataset_hash == DATASET_HASH
    assert repo.company_count == len(expected)
    assert 0 < repo.company_count <= COMPANY_COUNT
    assert repo.company_count <= matched_rows <= ROW_COUNT

    if excluded is not None:
        corp_code, stock_code = excluded

        assert repo.resolve(stock_code) == []

        with pytest.raises(CompanyNotFoundError):
            repo.get_company(corp_code)

        with pytest.raises(CompanyNotFoundError):
            repo.get_accounts(corp_code)

    print(f"\n현재 상장 매칭: {repo.company_count:,}기업 / {matched_rows:,}행")


@pytest.mark.parametrize(
    "corp_code, row_id, currency, amount",
    UNIT_SAMPLES,
    ids=["Samsung", "SKHynix", "Bobcat", "GRT", "JTC"],
)
def test_unit_sample(settings, repo, source_rows, corp_code, row_id, currency, amount):
    """공시 대조 표본의 원문 금액과 반환 배율을 검증한다."""
    raw = source_rows[row_id]

    assert raw["corp_code"] == corp_code
    assert raw["currency"] == currency
    assert raw["thstrm_amount"] == amount
    assert raw["account_id"] == "ifrs-full_Revenue"

    with connect_db(settings.db_path) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM raw_financials
            WHERE dataset_id = 1 AND source_row_id = ?
            """,
            (row_id,),
        ).fetchone()

    assert row is not None

    for key, value in raw.items():
        assert row[key] == value

    # 현재 상장 매칭 기업인 경우 Repository 반환값까지 검증.
    listed = {company.corp_code for company in repo.list_companies()}

    if corp_code in listed:
        accounts = repo.get_accounts(corp_code)
        revenue = get_value(accounts.accounts, "revenue")

        assert revenue.status == "OK"
        assert revenue.unit == currency
        assert revenue.value == Decimal(amount)
        assert "UNIT_SCALE_UNVERIFIED" in accounts.warnings
    else:
        with pytest.raises(CompanyNotFoundError):
            repo.get_accounts(corp_code)


def test_samsung_accounts(repo, bundle):
    """삼성전자 메타데이터 및 27개 계정 슬롯을 검증한다."""
    company = repo.get_company(SAMSUNG)

    assert company == bundle.company
    assert company.corp_name == "삼성전자"
    assert company.stock_code == "005930"
    assert company.rcept_no == "20260310002820"
    assert company.fs_div == "CFS"
    assert company.currency == "KRW"
    assert company.bsns_year == 2025
    assert company.reprt_code == "11011"

    assert repo.resolve("005930") == [company]
    assert repo.resolve(SAMSUNG) == [company]
    assert repo.resolve("삼성전자") == [company]

    assert len(bundle.accounts) == 27
    assert "UNIT_SCALE_UNVERIFIED" in bundle.warnings

    assert [(value.key, value.period) for value in bundle.accounts] == [
        (key, period) for key in EXPECTED_ACCOUNTS for period in PERIODS
    ]

    for key, expected in EXPECTED_ACCOUNTS.items():
        for period, amount in zip(PERIODS, expected):
            value = get_value(bundle.accounts, key, period)

            assert value.status == "OK"
            assert isinstance(value.value, Decimal)
            assert value.value == Decimal(amount)
            assert value.unit == "KRW"

            assert "".join(value.period_label.split()) == (PERIOD_LABELS[period])

            assert value.evidence_ids


def test_samsung_evidence(settings, repo, bundle, source_rows):
    """실제 CSV·SQLite 원문과 근거 ID 및 참조를 검증한다."""
    evidence_map = {evidence.evidence_id: evidence for evidence in bundle.evidence}

    assert len(evidence_map) == len(bundle.evidence)

    referenced = {ref for value in bundle.accounts for ref in value.evidence_ids}

    assert referenced == set(evidence_map)

    with connect_db(settings.db_path) as conn:
        for evidence in bundle.evidence:
            assert repo.get_evidence(evidence.evidence_id) == evidence

            assert evidence.company == bundle.company

            assert evidence.source_row_ids
            assert evidence.source_row_ids == tuple(
                sorted(set(evidence.source_row_ids))
            )

            assert evidence.evidence_id == evidence_id(
                evidence.sj_div, evidence.period, evidence.source_row_ids
            )

            label_column, amount_column = PERIOD_COLUMNS[evidence.period]

            for row_id in evidence.source_row_ids:
                raw = source_rows[row_id]

                stored = conn.execute(
                    """
                    SELECT *
                    FROM raw_financials
                    WHERE dataset_id = 1 AND source_row_id = ?
                    """,
                    (row_id,),
                ).fetchone()

                assert stored is not None

                for key, value in raw.items():
                    assert stored[key] == value

                assert raw["corp_code"] == SAMSUNG
                assert raw["sj_div"] == evidence.sj_div
                assert raw["account_id"] == evidence.account_id
                assert raw["account_nm"] == evidence.account_nm
                assert raw["account_detail"] == evidence.account_detail

                assert evidence.period_label == (raw[label_column] or None)

                assert evidence.raw_amount == raw[amount_column]
                assert evidence.amount == Decimal(raw[amount_column])

    revenue = get_value(bundle.accounts, "revenue")

    assert any(
        340866 in evidence_map[ref].source_row_ids for ref in revenue.evidence_ids
    )

    net_income = get_value(bundle.accounts, "net_income")

    assert {evidence_map[ref].sj_div for ref in net_income.evidence_ids} == {
        "IS",
        "CIS",
    }

    with pytest.raises(EvidenceNotFoundError):
        repo.get_evidence("0" * 64)


def test_finance_metrics(repo, bundle):
    """C 담당 FinanceService의 실제 지표와 시리즈를 검증한다."""
    from app.finance.screening import build_index
    from app.finance.service import FinanceService

    index = build_index(repo)
    finance = FinanceService(repo, index)

    detail = finance.detail(SAMSUNG)

    assert detail.company == bundle.company
    assert detail.accounts == bundle.accounts

    assert len(detail.accounts) == 27
    assert len(detail.metrics) == 18
    assert len(detail.series) == 15
    assert "UNIT_SCALE_UNVERIFIED" in detail.warnings

    assert {(value.key, value.period) for value in detail.metrics} == {
        (key, period) for key in EXPECTED_METRICS for period in PERIODS
    }

    valid_evidence = {evidence.evidence_id for evidence in bundle.evidence}

    for key, expected in EXPECTED_METRICS.items():
        value = get_value(detail.metrics, key)

        assert value.status == "OK"
        assert value.unit == "%"
        assert isinstance(value.value, Decimal)
        assert value.evidence_ids
        assert set(value.evidence_ids) <= valid_evidence

        with localcontext() as ctx:
            ctx.prec = 50

            rounded = value.value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        assert rounded == Decimal(expected)

    for key in ("roe", "revenue_growth"):
        value = get_value(detail.metrics, key, "two_back")

        assert value.status == "UNAVAILABLE_PERIOD"
        assert value.value is None

    assert {series.key for series in detail.series} == (
        set(EXPECTED_ACCOUNTS) | set(EXPECTED_METRICS)
    )

    for series in detail.series:
        assert series.corp_code == SAMSUNG

        assert tuple(point.period for point in series.points) == PERIODS

        values = detail.accounts + detail.metrics

        assert series.points == tuple(
            get_value(values, series.key, period) for period in PERIODS
        )
