"""T01: CSV 로더의 원본 보존 및 유효성 검증."""

import csv
from pathlib import Path

import pandas as pd
import pytest
from app.data.loader import load_csv, sha256_file

MINI_CSV = Path(__file__).parent / "fixtures" / "mini.csv"
RAW_COLUMNS = [
    "rcept_no",
    "reprt_code",
    "bsns_year",
    "corp_code",
    "sj_div",
    "sj_nm",
    "account_id",
    "account_nm",
    "account_detail",
    "thstrm_nm",
    "thstrm_amount",
    "frmtrm_nm",
    "frmtrm_amount",
    "bfefrmtrm_nm",
    "bfefrmtrm_amount",
    "ord",
    "currency",
    "corp_name",
    "stock_code",
    "used_fs_div",
    "thstrm_add_amount",
]


def test_load_csv_preserves_original_rows():
    df = load_csv(MINI_CSV)
    with MINI_CSV.open(encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))

    assert list(df.columns) == RAW_COLUMNS + ["source_row_id"]
    assert len(df) == len(expected) == 31
    assert df[RAW_COLUMNS].to_dict("records") == expected
    assert df["source_row_id"].tolist() == list(range(1, 32))
    assert pd.api.types.is_integer_dtype(df["source_row_id"])


def test_codes_and_amounts_remain_strings():
    df = load_csv(MINI_CSV)
    assert set(df["corp_code"]) == {"00000001", "00000002", "00000003", "00000004"}
    assert {"000001", "0068Y0"} <= set(df["stock_code"])
    assert {"", "0", "-20.50", "not-a-number", "9007199254740993.25"} <= set(
        df["thstrm_amount"]
    )
    assert not df[RAW_COLUMNS].isna().any().any()
    assert df["thstrm_add_amount"].eq("").all()


@pytest.fixture
def raw_df():
    return pd.read_csv(MINI_CSV, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def test_rejects_missing_column(raw_df, tmp_path):
    path = tmp_path / "missing.csv"
    raw_df.drop(columns="corp_code").to_csv(path, index=False, encoding="utf-8-sig")
    with pytest.raises(ValueError):
        load_csv(path)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("bsns_year", "2024"),
        ("reprt_code", "11012"),
        ("rcept_no", "20260301009999"),
        ("used_fs_div", "OFS"),
        ("currency", "USD"),
    ],
)
def test_rejects_inconsistent_data(raw_df, tmp_path, column, value):
    path = tmp_path / "invalid.csv"
    raw_df.loc[0, column] = value
    raw_df.to_csv(path, index=False, encoding="utf-8-sig")
    with pytest.raises(ValueError):
        load_csv(path)


def test_sha256_file(tmp_path):
    path = tmp_path / "hash.txt"
    path.write_bytes(b"abc")
    assert sha256_file(path) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )
