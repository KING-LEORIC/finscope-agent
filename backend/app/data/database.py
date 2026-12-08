"""SQLite 데이터베이스 연결, 트랜잭션 및 무결성 관리."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
BUSY_TIMEOUT_MS = 5000


@contextmanager
def connect_db(
    db_path: str | Path, *, create: bool = False
) -> Iterator[sqlite3.Connection]:
    """작업별 독립 연결을 생성하고 사용 후 종료한다."""
    path = Path(db_path).resolve()
    mode = "rwc" if create else "rw"

    conn = sqlite3.connect(
        f"{path.as_uri()}?mode={mode}",
        uri=True,
        isolation_level=None,
        timeout=BUSY_TIMEOUT_MS / 1000,
    )

    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")

        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """쓰기 트랜잭션을 관리하고 예외 발생 시 롤백한다."""
    conn.execute("BEGIN IMMEDIATE")

    try:
        yield conn
        conn.commit()

    except BaseException:
        if conn.in_transaction:
            conn.rollback()
        raise


def initialize_schema(conn: sqlite3.Connection) -> None:
    """참조 DDL을 실행하여 데이터베이스 스키마를 초기화한다."""
    if conn.in_transaction:
        raise RuntimeError("Schema initialization requires no active transaction.")

    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    try:
        conn.executescript(f"BEGIN IMMEDIATE;\n{schema}\nCOMMIT;")
    except BaseException:
        if conn.in_transaction:
            conn.rollback()
        raise


def validate_database(conn: sqlite3.Connection) -> None:
    """데이터베이스 무결성과 외래 키 제약을 검증한다."""
    integrity = [row[0] for row in conn.execute("PRAGMA integrity_check")]

    if integrity != ["ok"]:
        raise ValueError("SQLite integrity check failed.")

    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("SQLite foreign key check failed.")
