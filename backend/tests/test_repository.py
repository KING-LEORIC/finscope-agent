"""SQLite Repository의 조회 계약 및 준비 상태 검증."""

import hashlib
import json
from decimal import Decimal

import pytest
from app.core.config import ConfigurationError
from app.core.errors import (
    CompanyNotFoundError,
    DataNotReadyError,
    EvidenceNotFoundError,
)
from app.data import listing_sync as sync
from app.data.account_map import ACCOUNT_MAP
from app.data.database import connect_db, initialize_schema, transaction
from app.data.repository import prepare_repository

API_KEY = "test-key"

SAMSUNG = "00126380"
OTHER = "00000002"
UNLISTED = "99999999"

PERIODS = ("two_back", "previous", "current")


def make_evidence_id(dataset_hash, sj_div, period, row_ids):
    """DATA SPEC의 근거 ID 공식을 독립적으로 재현한다."""
    payload = json.dumps(
        [dataset_hash, sj_div, period, sorted(set(row_ids))],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def make_row(row_id, sj_div, account_id, account_nm, amount, **overrides):
    """테스트용 DART 원본 행을 생성한다."""
    row = {
        "dataset_id": 1,
        "source_row_id": row_id,
        "rcept_no": "20260310002820",
        "reprt_code": "11011",
        "bsns_year": "2025",
        "corp_code": SAMSUNG,
        "sj_div": sj_div,
        "sj_nm": sj_div,
        "account_id": account_id,
        "account_nm": account_nm,
        "account_detail": "-",
        "thstrm_nm": "제57기",
        "thstrm_amount": amount,
        "frmtrm_nm": "제56기",
        "frmtrm_amount": "100",
        "bfefrmtrm_nm": "제55기",
        "bfefrmtrm_amount": "90",
        "ord": str(row_id),
        "currency": "KRW",
        "corp_name": "삼성전자",
        "stock_code": "005930",
        "used_fs_div": "CFS",
        "thstrm_add_amount": "",
    }

    row.update(overrides)
    return row


def insert_raw(conn, row):
    """DART 원본 행을 컬럼명 기준으로 삽입한다."""
    conn.execute(
        f"""
        INSERT INTO raw_financials ({", ".join(row)})
        VALUES ({", ".join("?" for _ in row)})
        """,
        tuple(row.values()),
    )


def insert_listing(conn, stock_code, corp_code, isin, name, market, today):
    """테스트용 KRX 상장 종목을 삽입한다."""
    conn.execute(
        """
        INSERT INTO krx_listings (
            stock_code, corp_code, isin,
            stock_name, stock_abbr, stock_name_en,
            listed_at, market, security_type,
            section_name, stock_type, par_value,
            listed_shares, as_of_date, sync_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            stock_code,
            corp_code,
            isin,
            name,
            name,
            "Test Company",
            "2020-01-01",
            market,
            "주권",
            "",
            "보통주",
            "100",
            "1000000",
            today,
            1,
        ),
    )


@pytest.fixture
def seed(tmp_path, monkeypatch):
    """양 시장의 상장기업과 미매칭 데이터를 포함한 DB를 생성한다."""
    processed = tmp_path / "processed"
    processed.mkdir()

    db_path = processed / "finsight.db"
    report_path = processed / "quality_report.json"

    dataset_hash = hashlib.sha256(b"v7.4-repository-test").hexdigest()

    now = sync.now_kst()
    today = now.date().isoformat()

    monkeypatch.setattr(sync, "now_kst", lambda: now)

    def unexpected_api(*args, **kwargs):
        pytest.fail("당일 성공 이력이 있는데 API를 호출했습니다.")

    monkeypatch.setattr(sync, "fetch_krx_listings", unexpected_api)

    rows = [
        make_row(
            1,
            "IS",
            "ifrs-full_Revenue",
            "매출액",
            "333605938000000",
            frmtrm_amount="300870903000000",
            bfefrmtrm_amount="258935494000000",
        ),
        make_row(
            2,
            "IS",
            "ifrs-full_ProfitLoss",
            "당기순이익",
            "45206805000000",
            frmtrm_amount="34451351000000",
            bfefrmtrm_amount="15487100000000",
        ),
        make_row(
            3,
            "CIS",
            "ifrs-full_ProfitLoss",
            "당기순이익(손실)",
            "45206805000000",
            frmtrm_amount="34451351000000",
            bfefrmtrm_amount="15487100000000",
        ),
        make_row(
            4,
            "BS",
            "ifrs-full_CurrentAssets",
            "유동자산",
            "247684612000000",
            thstrm_nm="",
        ),
        make_row(
            5,
            "IS",
            "ifrs-full_Revenue",
            "매출액",
            "1234.56789",
            corp_code=OTHER,
            corp_name="삼성전자테스트",
            stock_code="0068Y0",
            rcept_no="20260310000002",
            currency="USD",
            used_fs_div="OFS",
        ),
        make_row(
            6,
            "IS",
            "ifrs-full_Revenue",
            "매출액",
            "1000",
            corp_code=UNLISTED,
            corp_name="비상장테스트",
            stock_code="999999",
            rcept_no="20260310000003",
        ),
    ]

    with connect_db(db_path, create=True) as conn:
        initialize_schema(conn)

        with transaction(conn):
            conn.execute(
                """
                INSERT INTO datasets
                    (dataset_id, filename, sha256, bsns_year,
                     row_count, imported_at)
                VALUES (1, ?, ?, 2025, ?, ?)
                """,
                (
                    "dart_financials_2025_enriched.csv",
                    dataset_hash,
                    len(rows),
                    now.isoformat(),
                ),
            )

            conn.executemany(
                "INSERT INTO companies VALUES (?, ?, ?)",
                [
                    (SAMSUNG, "삼성전자", "005930"),
                    (OTHER, "삼성전자테스트", "0068Y0"),
                    (UNLISTED, "비상장테스트", "999999"),
                ],
            )

            for row in rows:
                insert_raw(conn, row)

            conn.execute(
                """
                INSERT INTO sync_history (
                    sync_id, source, as_of_date,
                    started_at, finished_at,
                    status, record_count, error_message
                )
                VALUES (1, 'API', ?, ?, ?, 'SUCCESS', 3, NULL)
                """,
                (today, now.isoformat(), now.isoformat()),
            )

            insert_listing(
                conn,
                "005930",
                SAMSUNG,
                "KR7005930003",
                "삼성전자보통주",
                "KOSPI",
                today,
            )

            insert_listing(
                conn, "0068Y0", OTHER, "KR0000000022", "다른종목명", "KOSDAQ", today
            )

            insert_listing(
                conn, "888888", None, "KR0000000033", "KRX미매칭", "KOSDAQ", today
            )

    report_path.write_text(
        json.dumps(
            {"sha256": dataset_hash, "row_count": len(rows), "company_count": 3}
        ),
        encoding="utf-8",
    )

    return tmp_path, db_path, dataset_hash


def get_value(bundle, key, period="current"):
    """지정한 계정 및 기간 슬롯을 반환한다."""
    return next(v for v in bundle.accounts if v.key == key and v.period == period)


def update_raw(db_path, row_id, **changes):
    """테스트용 원본 행의 경계 사례를 구성한다."""
    with connect_db(db_path) as conn, transaction(conn):
        conn.execute(
            f"""
            UPDATE raw_financials
            SET {", ".join(f"{key} = ?" for key in changes)}
            WHERE dataset_id = 1 AND source_row_id = ?
            """,
            (*changes.values(), row_id),
        )


def test_filters_and_resolve(seed):
    root, _, dataset_hash = seed
    repo = prepare_repository(root, API_KEY)

    assert repo.dataset_hash == dataset_hash
    assert repo.company_count == 2

    assert [c.corp_code for c in repo.list_companies()] == [OTHER, SAMSUNG]

    assert repo.get_company(SAMSUNG).corp_name == "삼성전자"
    assert repo.resolve("005930")[0].corp_code == SAMSUNG
    assert repo.resolve("00126380")[0].corp_code == SAMSUNG
    assert repo.resolve("0068y0")[0].corp_code == OTHER

    assert [c.corp_code for c in repo.resolve(" 삼성전자 ")] == [SAMSUNG]

    assert [c.corp_code for c in repo.resolve("삼성")] == [OTHER, SAMSUNG]

    assert repo.resolve("") == []
    assert repo.resolve("00593") == []
    assert repo.resolve("999999") == []
    assert repo.resolve("비상장테스트") == []
    assert repo.resolve("KRX미매칭") == []
    assert repo.resolve("다른종목명") == []

    with pytest.raises(CompanyNotFoundError):
        repo.get_company(UNLISTED)

    with pytest.raises(CompanyNotFoundError):
        repo.get_accounts(UNLISTED)


def test_accounts_and_evidence(seed):
    root, _, dataset_hash = seed
    repo = prepare_repository(root, API_KEY)

    evidence_id = make_evidence_id(dataset_hash, "IS", "current", [1])

    # get_accounts 호출 없이 근거 조회가 가능해야 한다.
    evidence = repo.get_evidence(evidence_id)

    assert evidence.raw_amount == "333605938000000"
    assert evidence.source_row_ids == (1,)
    assert evidence.amount == Decimal(333605938000000)

    bundle = repo.get_accounts(SAMSUNG)

    assert len(bundle.accounts) == 27
    assert "UNIT_SCALE_UNVERIFIED" in bundle.warnings

    assert [(v.key, v.period) for v in bundle.accounts] == [
        (key, period) for key in ACCOUNT_MAP for period in PERIODS
    ]

    revenue = get_value(bundle, "revenue")

    assert revenue.status == "OK"
    assert revenue.unit == "KRW"
    assert revenue.value == Decimal(333605938000000)
    assert revenue.evidence_ids == (evidence_id,)

    net_income = get_value(bundle, "net_income")

    assert net_income.status == "OK"
    assert net_income.value == Decimal(45206805000000)
    assert len(net_income.evidence_ids) == 2

    assert {repo.get_evidence(i).sj_div for i in net_income.evidence_ids} == {
        "IS",
        "CIS",
    }

    current_assets = get_value(bundle, "current_assets")

    assert current_assets.status == "OK"
    assert current_assets.period_label is None
    assert "PERIOD_LABEL_UNVERIFIED" in current_assets.warnings

    liabilities = get_value(bundle, "liabilities")

    assert liabilities.status == "MISSING_ACCOUNT"
    assert liabilities.value is None
    assert liabilities.evidence_ids == ()

    # 비상장 원본 행의 근거도 외부 조회에서는 제외한다.
    unlisted_id = make_evidence_id(dataset_hash, "IS", "current", [6])

    with pytest.raises(EvidenceNotFoundError):
        repo.get_evidence(unlisted_id)

    with pytest.raises(EvidenceNotFoundError):
        repo.get_evidence("0" * 64)

    # 모든 Value의 근거 참조가 실제 Evidence와 일치해야 한다.
    for value in bundle.accounts:
        for ref in value.evidence_ids:
            assert repo.get_evidence(ref) in bundle.evidence


@pytest.mark.parametrize("currency", ["KRW", "USD", "CNY", "JPY"])
def test_currency_and_decimal(seed, currency):
    root, db_path, _ = seed

    update_raw(db_path, 5, currency=currency)

    repo = prepare_repository(root, API_KEY)
    value = get_value(repo.get_accounts(OTHER), "revenue")

    assert value.status == "OK"
    assert value.unit == currency
    assert value.value == Decimal("1234.56789")


@pytest.mark.parametrize(
    "first, second, label, status, amount",
    [
        ("100.0", "100", "제57기", "OK", "100"),
        ("0", "0", "제57기", "OK", "0"),
        ("-10", "-10", "제57기", "OK", "-10"),
        ("100", "", "제57기", "OK", "100"),
        ("", "", "제57기", "MISSING_AMOUNT", None),
        ("NaN", "100", "제57기", "INVALID_AMOUNT", None),
        ("1e3", "100", "제57기", "INVALID_AMOUNT", None),
        ("1,000", "100", "제57기", "INVALID_AMOUNT", None),
        ("9" * 129, "100", "제57기", "INVALID_AMOUNT", None),
        ("100", "200", "제57기", "AMBIGUOUS_ACCOUNT", None),
        ("100", "100", "제58기", "PERIOD_MISMATCH", None),
        ("100", "100", " 제 57 기 ", "OK", "100"),
        ("100", "100", "", "OK", "100"),
        ("100", "100", "확인불가", "OK", "100"),
    ],
)
def test_account_status(seed, first, second, label, status, amount):
    root, db_path, _ = seed

    update_raw(db_path, 2, thstrm_amount=first)
    update_raw(db_path, 3, thstrm_amount=second, thstrm_nm=label)

    repo = prepare_repository(root, API_KEY)
    bundle = repo.get_accounts(SAMSUNG)

    value = get_value(bundle, "net_income")

    assert value.status == status
    assert value.value == (Decimal(amount) if amount is not None else None)

    assert len(value.evidence_ids) == 2

    assert {repo.get_evidence(i).raw_amount for i in value.evidence_ids} == {
        first,
        second,
    }

    if first and not second and status == "OK":
        assert "EMPTY_CANDIDATE" in value.warnings

    if label in {"", "확인불가"}:
        assert "PERIOD_LABEL_UNVERIFIED" in value.warnings
        assert value.period_label is None


@pytest.mark.parametrize(
    "first, second, expected",
    [
        ("NaN", "100", "INVALID_AMOUNT"),
        ("100", "200", "AMBIGUOUS_ACCOUNT"),
        ("", "", "PERIOD_MISMATCH"),
    ],
)
def test_status_priority(seed, first, second, expected):
    root, db_path, _ = seed

    update_raw(db_path, 2, thstrm_amount=first)
    update_raw(db_path, 3, thstrm_amount=second, thstrm_nm="제58기")

    repo = prepare_repository(root, API_KEY)

    value = get_value(repo.get_accounts(SAMSUNG), "net_income")

    assert value.status == expected
    assert value.value is None
    assert "PERIOD_MISMATCH" in value.warnings
    assert expected in value.warnings


def test_duplicate_evidence_and_exact_mapping(seed):
    root, db_path, dataset_hash = seed

    with connect_db(db_path) as conn, transaction(conn):
        original = dict(
            conn.execute(
                """
                SELECT * FROM raw_financials
                WHERE dataset_id = 1 AND source_row_id = 1
                """
            ).fetchone()
        )

        # 동일 재무제표·계정·원문 금액·기수는 하나의 근거.
        insert_raw(conn, dict(original, source_row_id=7, ord="7"))

        # 계정 상세가 다르면 분석 후보에서 제외.
        insert_raw(
            conn,
            dict(
                original, source_row_id=8, account_detail="별도 상세", thstrm_amount="1"
            ),
        )

        # 표준 계정 ID가 다르면 이름이 같아도 제외.
        insert_raw(
            conn,
            dict(
                original,
                source_row_id=9,
                account_id="-표준계정코드 미사용-",
                thstrm_amount="2",
            ),
        )

        conn.execute("UPDATE datasets SET row_count = 9")

    report = root / "processed" / "quality_report.json"
    payload = json.loads(report.read_text(encoding="utf-8"))
    payload["row_count"] = 9

    report.write_text(json.dumps(payload), encoding="utf-8")

    repo = prepare_repository(root, API_KEY)

    expected_id = make_evidence_id(dataset_hash, "IS", "current", [1, 7])

    value = get_value(repo.get_accounts(SAMSUNG), "revenue")

    assert value.status == "OK"
    assert value.evidence_ids == (expected_id,)

    evidence = repo.get_evidence(expected_id)

    assert evidence.source_row_ids == (1, 7)

    reopened = prepare_repository(root, API_KEY)

    assert reopened.get_evidence(expected_id) == evidence


@pytest.mark.parametrize(
    "problem",
    [
        "missing_db",
        "missing_report",
        "invalid_json",
        "wrong_hash",
        "wrong_row_count",
        "actual_row_count",
        "missing_market",
        "wrong_sync_count",
        "invalid_metadata",
    ],
)
def test_preparation_failure(seed, problem):
    root, db_path, _ = seed
    report = root / "processed" / "quality_report.json"

    if problem == "missing_db":
        db_path.unlink()

    elif problem == "missing_report":
        report.unlink()

    elif problem == "invalid_json":
        report.write_text("{", encoding="utf-8")

    elif problem in {"wrong_hash", "wrong_row_count"}:
        payload = json.loads(report.read_text(encoding="utf-8"))

        if problem == "wrong_hash":
            payload["sha256"] = "0" * 64
        else:
            payload["row_count"] += 1

        report.write_text(json.dumps(payload), encoding="utf-8")

    else:
        with connect_db(db_path) as conn, transaction(conn):
            if problem == "actual_row_count":
                conn.execute(
                    """
                    DELETE FROM raw_financials
                    WHERE source_row_id = 6
                    """
                )

            elif problem == "missing_market":
                conn.execute(
                    """
                    DELETE FROM krx_listings
                    WHERE market = 'KOSDAQ'
                    """
                )

            elif problem == "wrong_sync_count":
                conn.execute(
                    """
                    UPDATE sync_history
                    SET record_count = 10
                    """
                )

            elif problem == "invalid_metadata":
                conn.execute(
                    """
                    UPDATE raw_financials
                    SET currency = 'USD'
                    WHERE source_row_id = 2
                    """
                )

    with pytest.raises(DataNotReadyError):
        prepare_repository(root, API_KEY)


@pytest.mark.parametrize("key", [None, "", " "])
def test_missing_key(seed, key):
    root, _, _ = seed

    with pytest.raises(ConfigurationError):
        prepare_repository(root, key)


def test_failed_refresh_preserves_repository(seed, monkeypatch):
    root, db_path, dataset_hash = seed

    with connect_db(db_path) as conn, transaction(conn):
        conn.execute("UPDATE sync_history SET source = 'CSV'")

    calls = []

    def failed_fetch(key, day, *, deadline):
        calls.append(day)
        raise RuntimeError("HTTP 401")

    monkeypatch.setattr(sync, "fetch_krx_listings", failed_fetch)

    repo = prepare_repository(root, API_KEY)

    assert len(calls) == 1
    assert repo.company_count == 2

    evidence_id = make_evidence_id(dataset_hash, "IS", "current", [1])

    assert repo.get_evidence(evidence_id).source_row_ids == (1,)

    with connect_db(db_path) as conn:
        history = conn.execute(
            """
            SELECT status
            FROM sync_history
            ORDER BY sync_id
            """
        ).fetchall()

        assert [r["status"] for r in history] == ["SUCCESS", "FAILED"]


def test_startup_refresh_and_evidence_stability(seed, monkeypatch):
    root, db_path, dataset_hash = seed

    with connect_db(db_path) as conn, transaction(conn):
        conn.execute("UPDATE sync_history SET source = 'CSV'")

        listings = [
            {key: row[key] for key in sync.FIELDS}
            for row in conn.execute("SELECT * FROM krx_listings")
        ]

    calls = []

    def fetch(key, day, *, deadline):
        calls.append(day)
        return listings

    monkeypatch.setattr(sync, "fetch_krx_listings", fetch)

    first = prepare_repository(root, API_KEY)
    second = prepare_repository(root, API_KEY)

    assert len(calls) == 1
    assert first.company_count == second.company_count == 2

    evidence_id = make_evidence_id(dataset_hash, "IS", "current", [1])

    assert first.get_evidence(evidence_id) == (second.get_evidence(evidence_id))
