"""KRX 상장 종목 목록 수동 갱신 CLI."""

import argparse
import logging
import sqlite3

from app.core.config import ConfigurationError, get_settings
from app.core.errors import DataNotReadyError
from app.data.listing_sync import sync_listings


def main(argv: list[str] | None = None) -> int:
    """KRX 상장 목록을 갱신하고 종료 상태를 반환한다."""
    parser = argparse.ArgumentParser(description="KRX 상장 종목 목록 갱신")
    parser.add_argument(
        "--force", action="store_true", help="당일 갱신 성공 여부와 관계없이 갱신"
    )
    parser.add_argument(
        "--allow-large-change",
        action="store_true",
        help="시장별 5%% 급변 제한 해제 (--force 필요)",
    )

    args = parser.parse_args(argv)

    if args.allow_large_change and not args.force:
        parser.error("--allow-large-change는 --force와 함께 사용해야 합니다.")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        settings = get_settings()
        api_key = settings.require_krx_api_key()

        result = sync_listings(
            db_path=settings.db_path,
            api_key=api_key,
            force=args.force,
            allow_large_change=args.allow_large_change,
        )

    except ConfigurationError:
        logging.error("KRX_API_KEY 설정을 확인해 주세요.")
        return 1

    except DataNotReadyError as exc:
        logging.error("%s", exc.message)
        return 1

    except (sqlite3.Error, OSError):
        logging.error("SQLite 데이터베이스 접근에 실패했습니다.")
        return 1

    if result.status == "FAILED":
        print("FAILED: KRX 갱신 실패, 기존 목록 유지")
        return 1

    print(f"KRX 기준일: {result.as_of_date}")
    print(f"전체 종목: {result.record_count:,}")

    for market, changes in result.changes.items():
        print(
            f"{market}: "
            f"{changes['previous']:,} → {changes['current']:,}종목 "
            f"(추가 {changes['added']}, "
            f"삭제 {changes['removed']}, "
            f"변경 {changes['changed']})"
        )

    if result.status == "SKIPPED":
        print("SKIPPED: 당일 갱신 완료")
    else:
        print("SUCCESS: KRX 상장 목록 갱신 완료")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
