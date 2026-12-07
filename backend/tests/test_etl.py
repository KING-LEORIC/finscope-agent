"""SQLite 초기 적재 및 품질 보고서 검증."""

import json
import sqlite3
from pathlib import Path

import pytest
from app.data import etl
from app.data.loader import RAW_COLUMNS, load_csv, sha256_file

FIXTURES = Path(__file__).parent / "fixtures"
DART_PATH = FIXTURES / "mini.csv"
KRX_PATH = FIXTURES / "krx_mini.csv"
AS_OF_DATE = "2026-12-04"


@pytest.fixture
def build_args(tmp_path):
    """ETL 테스트용 경로와 단위 검증 표본을 구성한다."""
    df = load_csv(DART_PATH)

    sample = df[
        df["account_id"].eq("ifrs-full_Revenue")
        & df["sj_div"].isin(["IS", "CIS"])
        & df["account_detail"].eq("-")
        & df["thstrm_amount"].str.fullmatch(r"[0-9]+")
    ].iloc[0]

    return {
        "dart_path": DART_PATH,
        "krx_path": KRX_PATH,
        "db_path": tmp_path / "finsight.db",
        "report_path": tmp_path / "quality_report.json",
        "as_of_date": AS_OF_DATE,
        "expected_sha256": sha256_file(DART_PATH),
        "unit_samples": [
            {
                "corp_code": sample["corp_code"],
                "source_row_id": int(sample["source_row_id"]),
                "currency": sample["currency"],
                "disclosed_amount": sample["thstrm_amount"],
                "disclosed_multiplier": 1,
            }
        ],
    }


@pytest.fixture
def built_db(build_args):
    """테스트용 SQLite DB를 초기 구축한다."""
    etl.build_database(**build_args)
    return build_args


def test_preserves_raw_rows(built_db):
    df = load_csv(DART_PATH)

    with sqlite3.connect(built_db["db_path"]) as conn:
        columns = ", ".join(RAW_COLUMNS)

        rows = conn.execute(
            f"SELECT {columns} FROM raw_financials ORDER BY source_row_id"
        ).fetchall()

        assert rows == list(df[RAW_COLUMNS].itertuples(index=False, name=None))

        schema = {
            row[1]: row[2] for row in conn.execute("PRAGMA table_info(raw_financials)")
        }

        assert all(schema[col] == "TEXT" for col in RAW_COLUMNS)

        row_ids = conn.execute(
            "SELECT source_row_id FROM raw_financials ORDER BY source_row_id"
        ).fetchall()

        assert row_ids == [(i,) for i in range(1, 50)]


def test_listing_matches(built_db):
    with sqlite3.connect(built_db["db_path"]) as conn:
        assert conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0] == 6

        assert conn.execute("SELECT COUNT(*) FROM krx_listings").fetchone()[0] == 6

        assert (
            conn.execute("SELECT COUNT(*) FROM v_listed_companies").fetchone()[0] == 5
        )

        assert (
            conn.execute(
                "SELECT corp_code FROM krx_listings WHERE stock_code = '0068Y0'"
            ).fetchone()[0]
            == "00000002"
        )

        assert (
            conn.execute(
                "SELECT corp_code FROM krx_listings WHERE stock_code = '999999'"
            ).fetchone()[0]
            is None
        )

        assert (
            conn.execute(
                "SELECT COUNT(*) FROM raw_financials WHERE corp_code = '00000006'"
            ).fetchone()[0]
            > 0
        )


def test_dataset_metadata(built_db):
    with sqlite3.connect(built_db["db_path"]) as conn:
        rows = conn.execute(
            "SELECT filename, sha256, bsns_year, row_count FROM datasets"
        ).fetchall()

        assert rows == [(DART_PATH.name, sha256_file(DART_PATH), 2025, 49)]


def test_seed_sync_history(built_db):
    with sqlite3.connect(built_db["db_path"]) as conn:
        rows = conn.execute(
            "SELECT source, as_of_date, status, record_count FROM sync_history"
        ).fetchall()

        assert rows == [("CSV", AS_OF_DATE, "SUCCESS", 6)]


def test_database_integrity(built_db):
    with sqlite3.connect(built_db["db_path"]) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]

        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_quality_report(built_db):
    report = json.loads(built_db["report_path"].read_text(encoding="utf-8"))

    assert report["sha256"] == sha256_file(DART_PATH)
    assert report["row_count"] == 49
    assert report["company_count"] == 6
    assert report["columns"] == RAW_COLUMNS

    df = load_csv(DART_PATH)

    assert report["currency_distribution"] == (df["currency"].value_counts().to_dict())

    policy = report["unit_policy"]

    assert policy["policy"] == "base_currency_assumed"
    assert policy["multiplier"] == 1
    assert policy["all_accounts_verified"] is False
    assert len(policy["verified_samples"]) == 1

    krx = report["krx_seed"]

    assert krx["as_of_date"] == AS_OF_DATE
    assert krx["record_count"] == 6
    assert krx["matched_companies"] == 5
    assert krx["unmatched_listings"] == 1


def test_rejects_unit_mismatch(build_args):
    build_args["unit_samples"][0]["disclosed_multiplier"] = 1000

    with pytest.raises(ValueError, match="단위"):
        etl.build_database(**build_args)

    assert not build_args["db_path"].exists()
    assert not build_args["report_path"].exists()


def test_atomic_build_failure(build_args, monkeypatch):
    def fail_validation(conn):
        raise RuntimeError("validation failure")

    monkeypatch.setattr(etl, "validate_database", fail_validation)

    with pytest.raises(RuntimeError, match="validation failure"):
        etl.build_database(**build_args)

    assert not build_args["db_path"].exists()
    assert not build_args["report_path"].exists()


def test_same_dataset_is_noop(built_db):
    with sqlite3.connect(built_db["db_path"]) as conn:
        conn.execute("DELETE FROM krx_listings WHERE stock_code = '999999'")

    db_before = built_db["db_path"].read_bytes()
    report_before = built_db["report_path"].read_bytes()

    etl.build_database(**built_db)

    assert built_db["db_path"].read_bytes() == db_before
    assert built_db["report_path"].read_bytes() == report_before


def test_rejects_inconsistent_report(built_db):
    path = built_db["report_path"]
    report = json.loads(path.read_text(encoding="utf-8"))

    report["row_count"] = 1
    path.write_text(json.dumps(report), encoding="utf-8")

    with pytest.raises(ValueError):
        etl.build_database(**built_db)
