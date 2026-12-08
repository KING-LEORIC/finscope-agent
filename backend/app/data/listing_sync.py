"""KRX 상장 목록 일일 갱신 및 기존 스냅샷 보호."""

import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import monotonic
from typing import Literal

from app.core.config import validate_krx_api_key
from app.core.errors import DataNotReadyError

from .database import connect_db, transaction, validate_database
from .krx_loader import (
    FIELD_MAP,
    MARKETS,
    NoListingsAvailableError,
    fetch_krx_listings,
    parse_as_of_date,
)

KST = timezone(timedelta(hours=9))
MAX_LOOKBACK_DAYS = 14
COLLECTION_BUDGET = 30
CHANGE_LIMIT_PERCENT = 5
FIELDS = tuple(FIELD_MAP.values())

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncResult:
    """상장 목록 갱신 결과를 전달한다."""

    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    as_of_date: str | None
    record_count: int | None
    changes: dict[str, dict[str, int]] = field(default_factory=dict)
    error_message: str | None = None


def now_kst() -> datetime:
    """현재 KST 시각을 반환한다."""
    return datetime.now(KST)


def validate_snapshot(conn: sqlite3.Connection) -> tuple[str, list[dict]]:
    """현재 목록과 성공 이력 및 기업 매칭의 일치 여부를 검증한다."""
    rows = [dict(row) for row in conn.execute("SELECT * FROM krx_listings")]

    if not rows or {r["market"] for r in rows} != MARKETS:
        raise DataNotReadyError("정상 KRX 양 시장 목록이 없습니다.")

    dates = {r["as_of_date"] for r in rows}
    sync_ids = {r["sync_id"] for r in rows}

    if len(dates) != 1 or len(sync_ids) != 1:
        raise DataNotReadyError("KRX 목록의 기준일 또는 이력이 일치하지 않습니다.")

    as_of_date = dates.pop()

    try:
        parse_as_of_date(as_of_date)
    except ValueError:
        raise DataNotReadyError("KRX 목록의 기준일이 올바르지 않습니다.") from None

    history = conn.execute(
        """
        SELECT sync_id, as_of_date, record_count
        FROM sync_history
        WHERE status = 'SUCCESS'
        ORDER BY sync_id DESC
        LIMIT 1
        """
    ).fetchone()

    if history is None or (
        history["sync_id"],
        history["as_of_date"],
        history["record_count"],
    ) != (sync_ids.pop(), as_of_date, len(rows)):
        raise DataNotReadyError("KRX 목록과 마지막 성공 이력이 일치하지 않습니다.")

    companies = dict(conn.execute("SELECT stock_code, corp_code FROM companies"))

    if any(r["corp_code"] != companies.get(r["stock_code"]) for r in rows):
        raise DataNotReadyError("KRX 기업 매칭 정보가 일치하지 않습니다.")

    expected = len({r["corp_code"] for r in rows if r["corp_code"] is not None})

    actual = conn.execute("SELECT COUNT(*) FROM v_listed_companies").fetchone()[0]

    if actual != expected:
        raise DataNotReadyError("상장기업 View가 목록과 일치하지 않습니다.")

    return as_of_date, rows


def compare_listings(old: list[dict], new: list[dict]) -> dict[str, dict[str, int]]:
    """시장별 종목 추가·삭제·정보 변경 건수를 집계한다."""
    changes = {}

    for market in sorted(MARKETS):
        before = {r["stock_code"]: r for r in old if r["market"] == market}

        after = {r["stock_code"]: r for r in new if r["market"] == market}

        changes[market] = {
            "previous": len(before),
            "current": len(after),
            "added": len(after.keys() - before.keys()),
            "removed": len(before.keys() - after.keys()),
            "changed": sum(
                any(before[code][key] != after[code][key] for key in FIELDS)
                for code in before.keys() & after.keys()
            ),
        }

    return changes


def has_large_change(changes: dict[str, dict[str, int]]) -> bool:
    """시장별 종목코드 변동률이 5% 이상인지 판단한다."""
    return any(
        100 * (c["added"] + c["removed"]) >= CHANGE_LIMIT_PERCENT * c["previous"]
        for c in changes.values()
    )


def _has_success_today(conn: sqlite3.Connection, now: datetime) -> bool:
    """KST 오늘의 API 성공 이력이 있는지 확인한다."""
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)

    return (
        conn.execute(
            """
        SELECT 1
        FROM sync_history
        WHERE source = 'API'
          AND status = 'SUCCESS'
          AND finished_at >= ?
          AND finished_at < ?
        LIMIT 1
        """,
            (start.isoformat(), end.isoformat()),
        ).fetchone()
        is not None
    )


def _replace_listings(conn, listings, as_of_date, started_at):
    """성공 이력과 신규 목록을 동일 트랜잭션에 적재한다."""
    companies = dict(conn.execute("SELECT stock_code, corp_code FROM companies"))

    sync_id = conn.execute(
        """
        INSERT INTO sync_history
            (source, as_of_date, started_at, finished_at,
             status, record_count)
        VALUES ('API', ?, ?, ?, 'SUCCESS', ?)
        """,
        (as_of_date, started_at, now_kst().isoformat(), len(listings)),
    ).lastrowid

    columns = (*FIELDS, "corp_code", "as_of_date", "sync_id")
    placeholders = ", ".join("?" for _ in columns)

    conn.execute("DELETE FROM krx_listings")

    conn.executemany(
        f"""
        INSERT INTO krx_listings ({", ".join(columns)})
        VALUES ({placeholders})
        """,
        (
            (
                *(r[key] for key in FIELDS),
                companies.get(r["stock_code"]),
                as_of_date,
                sync_id,
            )
            for r in listings
        ),
    )

    validate_snapshot(conn)
    validate_database(conn)

    conn.execute(
        "UPDATE sync_history SET finished_at = ? WHERE sync_id = ?",
        (now_kst().isoformat(), sync_id),
    )


def _record_failure(conn, as_of_date, started_at, count, message):
    """실패 이력을 별도 트랜잭션에 저장한다."""
    try:
        with transaction(conn):
            conn.execute(
                """
                INSERT INTO sync_history
                    (source, as_of_date, started_at, finished_at,
                     status, record_count, error_message)
                VALUES ('API', ?, ?, ?, 'FAILED', ?, ?)
                """,
                (as_of_date, started_at, now_kst().isoformat(), count, message),
            )
    except sqlite3.Error:
        logger.error("KRX 실패 이력을 DB에 기록하지 못했습니다.")


def sync_listings(
    db_path: str | Path,
    api_key: str,
    *,
    force: bool = False,
    allow_large_change: bool = False,
) -> SyncResult:
    """정상 스냅샷을 보호하면서 최신 KRX 목록을 수집하고 반영한다."""
    api_key = validate_krx_api_key(api_key)

    if allow_large_change and not force:
        raise ValueError("급변 허용은 force 옵션과 함께 사용해야 합니다.")

    now = now_kst()
    started_at = now.isoformat()
    today = now.date()

    changes = {}
    candidate_date = None
    count = None

    with connect_db(db_path) as conn:
        old_date, old = validate_snapshot(conn)

        if parse_as_of_date(old_date) > today:
            raise DataNotReadyError("기존 KRX 기준일이 미래입니다.")

        if not force and _has_success_today(conn, now):
            return SyncResult("SKIPPED", old_date, len(old))

        try:
            deadline = monotonic() + COLLECTION_BUDGET

            for offset in range(MAX_LOOKBACK_DAYS + 1):
                day = (today - timedelta(days=offset)).isoformat()

                if day < old_date:
                    raise ValueError("기존 KRX 기준일보다 과거로 갱신할 수 없습니다.")

                if monotonic() >= deadline:
                    raise TimeoutError("KRX 데이터 수집 시간 예산을 초과했습니다.")

                candidate_date = day

                try:
                    listings = fetch_krx_listings(api_key, day, deadline=deadline)
                    break
                except NoListingsAvailableError:
                    continue
            else:
                raise ValueError("탐색 범위에 정상 KRX 목록이 없습니다.")

            count = len(listings)
            changes = compare_listings(old, listings)

            logger.info("KRX 기준일=%s, 변경 통계=%s", candidate_date, changes)

            if has_large_change(changes) and not allow_large_change:
                raise ValueError("KRX 상장 종목 목록 급변 감지 (5% 이상).")

            with transaction(conn):
                if monotonic() >= deadline:
                    raise TimeoutError("KRX 데이터 수집 시간 예산을 초과했습니다.")

                _replace_listings(conn, listings, candidate_date, started_at)

        except (
            ValueError,
            RuntimeError,
            TimeoutError,
            sqlite3.Error,
            DataNotReadyError,
        ) as exc:
            message = str(exc).replace(api_key, "[REDACTED]")[:500]

            _record_failure(conn, candidate_date, started_at, count, message)

            logger.warning("KRX 갱신 실패: %s", message)

            return SyncResult("FAILED", candidate_date, count, changes, message)

    return SyncResult("SUCCESS", candidate_date, count, changes)
