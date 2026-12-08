"""SQLite 데이터베이스 최초 구축 CLI."""

from pathlib import Path

from app.data.etl import build_database

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"

DART_PATH = DATA_ROOT / "raw" / "dart_financials_2025_all.csv"
KRX_PATH = DATA_ROOT / "raw" / "krx_listings_20261204.csv"
DB_PATH = DATA_ROOT / "processed" / "finsight.db"
REPORT_PATH = DATA_ROOT / "processed" / "quality_report.json"

AS_OF_DATE = "2026-12-04"

EXPECTED_SHA256 = "e60bb9896888cf0cb669f574268ad809c7dc1e3b1fed8fdf493b352ac2c1e684"

UNIT_SAMPLES = [
    {
        "corp_code": "00126380",
        "source_row_id": 340866,
        "currency": "KRW",
        "disclosed_amount": "333605938",
        "disclosed_multiplier": 1000000,
    },
    {
        "corp_code": "00164779",
        "source_row_id": 116570,
        "currency": "KRW",
        "disclosed_amount": "97146675",
        "disclosed_multiplier": 1000000,
    },
    {
        "corp_code": "01032486",
        "source_row_id": 29926,
        "currency": "USD",
        "disclosed_amount": "6181806",
        "disclosed_multiplier": 1000,
    },
    {
        "corp_code": "01170962",
        "source_row_id": 63,
        "currency": "CNY",
        "disclosed_amount": "4943342767",
        "disclosed_multiplier": 1,
    },
    {
        "corp_code": "01041828",
        "source_row_id": 286966,
        "currency": "JPY",
        "disclosed_amount": "34026611684",
        "disclosed_multiplier": 1,
    },
]


def main() -> None:
    """초기 데이터베이스를 구축하고 품질 검증 결과를 출력한다."""
    exists = DB_PATH.exists() and REPORT_PATH.exists()

    print("기존 DB 검증 시작" if exists else "SQLite DB 구축 시작")

    report = build_database(
        dart_path=DART_PATH,
        krx_path=KRX_PATH,
        db_path=DB_PATH,
        report_path=REPORT_PATH,
        as_of_date=AS_OF_DATE,
        expected_sha256=EXPECTED_SHA256,
        unit_samples=UNIT_SAMPLES,
    )

    krx = report["krx_seed"]

    print(f"SHA-256: {report['sha256']}")
    print(f"DART 원본 행: {report['row_count']:,}")
    print(f"DART 기업: {report['company_count']:,}")
    print(f"통화 분포: {report['currency_distribution']}")
    print(f"단위 검증 표본: {len(report['unit_policy']['verified_samples'])}")

    print(f"KRX 초기 기준일: {krx['as_of_date']}")
    print(f"KRX 종목: {krx['record_count']:,}")
    print(f"매칭 기업: {krx['matched_companies']:,}")
    print(f"매칭 행: {krx['matched_rows']:,}")
    print(f"DART 미매칭 기업: {krx['unmatched_companies']:,}")
    print(f"KRX 미매칭 종목: {krx['unmatched_listings']:,}")

    print(f"DB: {DB_PATH}")
    print(f"품질 보고서: {REPORT_PATH}")
    print("PASS: 기존 DB 유지" if exists else "PASS: 초기 DB 구축 완료")


if __name__ == "__main__":
    main()
