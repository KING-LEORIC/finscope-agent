"""SQLite 초기 데이터 적재 및 품질 보고서 생성."""

import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from .database import connect_db, initialize_schema, transaction, validate_database
from .krx_loader import FIELD_MAP, load_krx_csv
from .loader import RAW_COLUMNS, load_csv, sha256_file

KST = timezone(timedelta(hours=9))

AMOUNT_COLUMNS = [
    "thstrm_amount",
    "frmtrm_amount",
    "bfefrmtrm_amount",
    "thstrm_add_amount",
]

AMOUNT_PATTERN = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")

STANDARD_ACCOUNTS = {
    "assets": ("ifrs-full_Assets", ("BS",)),
    "liabilities": ("ifrs-full_Liabilities", ("BS",)),
    "equity": ("ifrs-full_Equity", ("BS",)),
    "current_assets": ("ifrs-full_CurrentAssets", ("BS",)),
    "current_liabilities": ("ifrs-full_CurrentLiabilities", ("BS",)),
    "revenue": ("ifrs-full_Revenue", ("IS", "CIS")),
    "operating_income": ("dart_OperatingIncomeLoss", ("IS", "CIS")),
    "net_income": ("ifrs-full_ProfitLoss", ("IS", "CIS")),
    "operating_cash_flow": (
        "ifrs-full_CashFlowsFromUsedInOperatingActivities",
        ("CF",),
    ),
}


def now_kst() -> str:
    """현재 KST 시각을 ISO8601 문자열로 반환한다."""
    return datetime.now(KST).isoformat()


def parse_amount(value: str) -> Decimal | None:
    """유효한 고정소수 표기 금액을 Decimal로 변환한다."""
    if not AMOUNT_PATTERN.fullmatch(value):
        return None

    amount = Decimal(value)

    if len(format(amount, "f")) > 128:
        return None

    return amount


def validate_unit_samples(df, samples: list[dict]) -> list[dict]:
    """공시 표본 금액과 CSV 원본 금액의 단위 일치를 검증한다."""
    if not samples:
        raise ValueError("금액 단위 검증 표본이 필요합니다.")

    indexed = df.set_index("source_row_id")
    verified = []

    for sample in samples:
        row_id = sample["source_row_id"]

        if row_id not in indexed.index:
            raise ValueError("단위 검증 표본의 원본 행이 없습니다.")

        row = indexed.loc[row_id]

        if (
            row["corp_code"] != sample["corp_code"]
            or row["currency"] != sample["currency"]
            or row["account_id"] != "ifrs-full_Revenue"
            or row["sj_div"] not in ("IS", "CIS")
            or row["account_detail"] != "-"
        ):
            raise ValueError("단위 검증 표본 정보가 일치하지 않습니다.")

        raw_amount = parse_amount(row["thstrm_amount"])
        disclosed = parse_amount(str(sample["disclosed_amount"]))
        multiplier = sample["disclosed_multiplier"]

        if (
            raw_amount is None
            or disclosed is None
            or type(multiplier) is not int
            or multiplier <= 0
        ):
            raise ValueError("단위 검증 표본의 금액이 올바르지 않습니다.")

        with localcontext() as ctx:
            ctx.prec = 50
            expected = disclosed * Decimal(multiplier)

        if raw_amount != expected:
            raise ValueError("공시 표본과 원본 CSV의 금액 단위가 불일치합니다.")

        verified.append(
            {**sample, "raw_amount": row["thstrm_amount"], "verified": True}
        )

    return verified


def collect_amount_statistics(df) -> dict:
    """금액 컬럼별 결측값 및 비정상 금액 수를 집계한다."""
    statistics = {}

    for column in AMOUNT_COLUMNS:
        values = df[column]
        nonempty = values[values.ne("")]

        statistics[column] = {
            "missing": int(values.eq("").sum()),
            "invalid": sum(parse_amount(value) is None for value in nonempty),
        }

    return statistics


def collect_account_statistics(df) -> dict:
    """표준 계정별 기업 커버리지와 중복·금액 충돌을 집계한다."""
    statistics = {}
    candidates = df[df["account_detail"].eq("-")]
    company_count = int(df["corp_code"].nunique())

    for key, (account_id, statements) in STANDARD_ACCOUNTS.items():
        rows = candidates[
            candidates["account_id"].eq(account_id)
            & candidates["sj_div"].isin(statements)
        ]

        covered = int(rows["corp_code"].nunique())

        result = {
            "covered_companies": covered,
            "missing_companies": company_count - covered,
            "duplicate_candidate_groups": int(
                rows.groupby("corp_code").size().gt(1).sum()
            ),
            "conflicting_amount_groups": {},
        }

        for column in AMOUNT_COLUMNS[:3]:
            amounts = rows[column].map(parse_amount)

            conflicts = (
                amounts.groupby(rows["corp_code"]).nunique(dropna=True).gt(1).sum()
            )

            result["conflicting_amount_groups"][column] = int(conflicts)

        statistics[key] = result

    return statistics


def make_quality_report(
    df,
    dart_path: Path,
    digest: str,
    samples: list[dict],
    listings: list[dict],
    as_of_date: str,
) -> dict:
    """원본 데이터와 초기 KRX 목록의 품질 통계를 구성한다."""
    companies = df.drop_duplicates("corp_code")
    listed_codes = {row["stock_code"] for row in listings}

    matched = companies["stock_code"].isin(listed_codes)
    matched_count = int(matched.sum())

    return {
        "filename": dart_path.name,
        "sha256": digest,
        "row_count": len(df),
        "company_count": len(companies),
        "columns": RAW_COLUMNS,
        "storage": "sqlite_text",
        "currency_distribution": df["currency"].value_counts().to_dict(),
        "currency_company_distribution": (
            companies["currency"].value_counts().to_dict()
        ),
        "fs_distribution": df["used_fs_div"].value_counts().to_dict(),
        "amount_statistics": collect_amount_statistics(df),
        "account_coverage": collect_account_statistics(df),
        "unit_policy": {
            "policy": "base_currency_assumed",
            "multiplier": 1,
            "all_accounts_verified": False,
            "verified_samples": samples,
            "warning": "UNIT_SCALE_UNVERIFIED",
        },
        "krx_seed": {
            "as_of_date": as_of_date,
            "record_count": len(listings),
            "matched_companies": matched_count,
            "matched_rows": int(df["stock_code"].isin(listed_codes).sum()),
            "unmatched_companies": len(companies) - matched_count,
            "unmatched_listings": len(listings) - matched_count,
            "market_distribution": {
                market: sum(row["market"] == market for row in listings)
                for market in ("KOSPI", "KOSDAQ")
            },
        },
        "created_at": now_kst(),
    }


def insert_dataset(conn, df, dart_path: Path, digest: str) -> dict:
    """데이터셋, 기업 및 원본 재무제표를 적재한다."""
    company_columns = ["corp_code", "corp_name", "stock_code"]
    companies = df[company_columns].drop_duplicates()

    if companies["corp_code"].duplicated().any():
        raise ValueError("기업별 회사명 또는 종목코드가 일치하지 않습니다.")

    conn.execute(
        """
        INSERT INTO datasets
            (dataset_id, filename, sha256, bsns_year, row_count, imported_at)
        VALUES (1, ?, ?, ?, ?, ?)
        """,
        (dart_path.name, digest, 2025, len(df), now_kst()),
    )

    conn.executemany(
        """
        INSERT INTO companies (corp_code, corp_name, stock_code)
        VALUES (?, ?, ?)
        """,
        companies.itertuples(index=False, name=None),
    )

    columns = ["source_row_id", *RAW_COLUMNS]
    placeholders = ", ".join(["?"] * len(columns))

    conn.executemany(
        f"""
        INSERT INTO raw_financials
            (dataset_id, {", ".join(columns)})
        VALUES (1, {placeholders})
        """,
        df[columns].itertuples(index=False, name=None),
    )

    return dict(zip(companies["stock_code"], companies["corp_code"]))


def insert_krx_seed(
    conn, listings: list[dict], company_codes: dict, as_of_date: str
) -> None:
    """KRX 초기 상장 목록과 성공 이력을 적재한다."""
    timestamp = now_kst()

    cursor = conn.execute(
        """
        INSERT INTO sync_history
            (source, as_of_date, started_at, finished_at,
             status, record_count, error_message)
        VALUES ('CSV', ?, ?, ?, 'SUCCESS', ?, NULL)
        """,
        (as_of_date, timestamp, timestamp, len(listings)),
    )

    sync_id = cursor.lastrowid
    fields = list(FIELD_MAP.values())
    columns = [*fields, "corp_code", "as_of_date", "sync_id"]
    placeholders = ", ".join(["?"] * len(columns))

    conn.executemany(
        f"""
        INSERT INTO krx_listings ({", ".join(columns)})
        VALUES ({placeholders})
        """,
        (
            (
                *(row[field] for field in fields),
                company_codes.get(row["stock_code"]),
                as_of_date,
                sync_id,
            )
            for row in listings
        ),
    )


def validate_dataset(conn, report: dict, digest: str) -> None:
    """데이터셋 메타데이터와 품질 보고서 및 실제 행 수를 대조한다."""
    datasets = conn.execute(
        "SELECT dataset_id, sha256, bsns_year, row_count FROM datasets"
    ).fetchall()

    if len(datasets) != 1:
        raise ValueError("데이터셋 개수가 명세와 다릅니다.")

    dataset = datasets[0]

    raw_count = conn.execute("SELECT COUNT(*) FROM raw_financials").fetchone()[0]

    company_count = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]

    if (
        dataset["sha256"] != digest
        or report.get("sha256") != digest
        or dataset["bsns_year"] != 2025
        or dataset["row_count"] != raw_count
        or report.get("row_count") != raw_count
        or report.get("company_count") != company_count
        or report.get("columns") != RAW_COLUMNS
    ):
        raise ValueError("DB와 원본 또는 품질 보고서가 일치하지 않습니다.")

    validate_database(conn)


def validate_seed(conn, report: dict) -> None:
    """초기 KRX 적재 결과와 상장기업 View를 검증한다."""
    seed = report["krx_seed"]

    listing_count = conn.execute("SELECT COUNT(*) FROM krx_listings").fetchone()[0]

    matched_count = conn.execute("SELECT COUNT(*) FROM v_listed_companies").fetchone()[
        0
    ]

    matched_rows = conn.execute(
        """
        SELECT COUNT(*)
        FROM raw_financials
        JOIN v_listed_companies USING (corp_code)
        """
    ).fetchone()[0]

    unmatched_count = conn.execute(
        "SELECT COUNT(*) FROM krx_listings WHERE corp_code IS NULL"
    ).fetchone()[0]

    if (
        listing_count != seed["record_count"]
        or matched_count != seed["matched_companies"]
        or matched_rows != seed["matched_rows"]
        or unmatched_count != seed["unmatched_listings"]
    ):
        raise ValueError("KRX 초기 적재 결과가 품질 보고서와 다릅니다.")


def build_database(
    *,
    dart_path: str | Path,
    krx_path: str | Path,
    db_path: str | Path,
    report_path: str | Path,
    as_of_date: str,
    expected_sha256: str,
    unit_samples: list[dict],
) -> dict:
    """검증된 임시 DB와 품질 보고서를 생성하고 기존 데이터셋을 보호한다."""
    dart_path = Path(dart_path)
    krx_path = Path(krx_path)
    db_path = Path(db_path)
    report_path = Path(report_path)

    digest = sha256_file(dart_path)

    if digest != expected_sha256:
        raise ValueError("DART 원본 SHA-256이 일치하지 않습니다.")

    if db_path.exists() != report_path.exists():
        raise ValueError("DB와 품질 보고서의 파일 상태가 일치하지 않습니다.")

    if db_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))

        with connect_db(db_path) as conn:
            validate_dataset(conn, report, digest)

        return report

    df = load_csv(dart_path)
    listings = load_krx_csv(krx_path, as_of_date)
    samples = validate_unit_samples(df, unit_samples)

    report = make_quality_report(df, dart_path, digest, samples, listings, as_of_date)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with (
        TemporaryDirectory(dir=db_path.parent) as db_tmp,
        TemporaryDirectory(dir=report_path.parent) as report_tmp,
    ):
        temp_db = Path(db_tmp) / db_path.name
        temp_report = Path(report_tmp) / report_path.name

        with connect_db(temp_db, create=True) as conn:
            initialize_schema(conn)

            with transaction(conn):
                company_codes = insert_dataset(conn, df, dart_path, digest)
                insert_krx_seed(conn, listings, company_codes, as_of_date)

            validate_dataset(conn, report, digest)
            validate_seed(conn, report)

        if sha256_file(dart_path) != digest:
            raise ValueError("ETL 실행 중 DART 원본이 변경되었습니다.")

        temp_report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        temp_db.replace(db_path)
        temp_report.replace(report_path)

    return report
