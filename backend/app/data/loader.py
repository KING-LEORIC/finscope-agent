"""원본 재무제표 CSV 읽기 및 유효성 검증."""

import hashlib
from pathlib import Path

import pandas as pd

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


SUPPORTED_CURRENCIES = frozenset({"KRW", "USD", "CNY", "JPY"})


def sha256_file(path: str | Path) -> str:
    """파일의 SHA-256 해시를 반환한다."""
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_csv(path: str | Path) -> pd.DataFrame:
    """원본 문자열을 보존하고 검증 후 1부터 시작하는 행 ID를 부여한다."""
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)

    if list(df.columns) != RAW_COLUMNS:
        raise ValueError("원본 CSV의 21개 컬럼 또는 순서가 명세와 다릅니다.")
    if df.empty or not isinstance(df.index, pd.RangeIndex):
        raise ValueError("CSV 데이터가 비어 있거나 행 구조가 올바르지 않습니다.")
    if not df["bsns_year"].eq("2025").all():
        raise ValueError("사업연도(bsns_year)는 2025여야 합니다.")
    if not df["reprt_code"].eq("11011").all():
        raise ValueError("보고서 코드(reprt_code)는 11011이어야 합니다.")

    group_columns = ["rcept_no", "used_fs_div", "currency"]
    if df[["corp_code", *group_columns]].eq("").any().any():
        raise ValueError("기업 식별 또는 공시·FS·통화 정보가 누락되었습니다.")
    if not df["currency"].isin(SUPPORTED_CURRENCIES).all():
        raise ValueError("지원하지 않는 통화 코드입니다. (KRW/USD/CNY/JPY)")
    if df.groupby("corp_code")[group_columns].nunique().ne(1).any().any():
        raise ValueError("기업별 공시번호·FS 구분·통화가 일치하지 않습니다.")

    df["source_row_id"] = range(1, len(df) + 1)
    return df
