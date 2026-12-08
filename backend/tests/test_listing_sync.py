"""KRX 일일 갱신 정책 및 트랜잭션 검증."""

import sqlite3
from datetime import datetime

import pytest
from app.core.config import ConfigurationError
from app.core.errors import DataNotReadyError
from app.data import listing_sync as sync
from app.data.database import connect_db, initialize_schema, transaction

TODAY = "2026-12-08"
SEED_DATE = "2026-12-04"
API_KEY = "test-key"


def make_row(n, market):
    """테스트용 정규화 종목을 생성한다."""
    return dict(
        zip(
            sync.FIELDS,
            (
                f"KR{n:010d}",
                f"{n:06d}",
                f"기업{n}",
                f"기업{n}",
                f"Company {n}",
                "2020-01-01",
                market,
                "주권",
                "",
                "보통주",
                "500",
                "1000",
            ),
        )
    )


@pytest.fixture
def seed(tmp_path, monkeypatch):
    """시장별 100종목과 정상 CSV 적재 이력을 구성한다."""
    path = tmp_path / "test.db"

    rows = [make_row(n, "KOSPI" if n <= 100 else "KOSDAQ") for n in range(1, 201)]

    now = datetime.fromisoformat(TODAY + "T10:00:00+09:00")
    monkeypatch.setattr(sync, "now_kst", lambda: now)

    companies = [("00000001", "기업1", "000001"), ("00000002", "기업301", "000301")]

    with connect_db(path, create=True) as conn:
        initialize_schema(conn)

        with transaction(conn):
            conn.executemany("INSERT INTO companies VALUES (?, ?, ?)", companies)

            conn.execute(
                """
                INSERT INTO datasets
                VALUES (1, 'mini.csv', ?, 2025, 1, ?)
                """,
                ("a" * 64, now.isoformat()),
            )

            raw_fields = [
                r[1] for r in conn.execute("PRAGMA table_info(raw_financials)")
            ]

            raw = dict.fromkeys(raw_fields, "")
            raw.update(
                dataset_id=1, source_row_id=1, corp_code="00000001", thstrm_amount="100"
            )

            conn.execute(
                f"""
                INSERT INTO raw_financials ({", ".join(raw_fields)})
                VALUES ({", ".join("?" for _ in raw_fields)})
                """,
                tuple(raw.values()),
            )

            conn.execute(
                """
                INSERT INTO sync_history
                VALUES (1, 'CSV', ?, ?, ?, 'SUCCESS', 200, NULL)
                """,
                (SEED_DATE, now.isoformat(), now.isoformat()),
            )

            columns = (*sync.FIELDS, "corp_code", "as_of_date", "sync_id")

            conn.executemany(
                f"""
                INSERT INTO krx_listings ({", ".join(columns)})
                VALUES ({", ".join("?" for _ in columns)})
                """,
                [
                    (
                        *(r[k] for k in sync.FIELDS),
                        "00000001" if r["stock_code"] == "000001" else None,
                        SEED_DATE,
                        1,
                    )
                    for r in rows
                ],
            )

    return path, rows


def mock_fetch(monkeypatch, responses):
    """날짜별 수집 결과와 호출 이력을 재현한다."""
    calls = []

    def fetch(key, day, *, deadline):
        assert key == API_KEY
        calls.append(day)
        response = responses[day]

        if isinstance(response, Exception):
            raise response

        return response

    monkeypatch.setattr(sync, "fetch_krx_listings", fetch)

    return calls


def table(path, name):
    """테이블 내용을 순서대로 반환한다."""
    with connect_db(path) as conn:
        return [tuple(r) for r in conn.execute(f"SELECT * FROM {name} ORDER BY 1")]


def test_daily_success_and_force(seed, monkeypatch):
    path, rows = seed
    calls = mock_fetch(monkeypatch, {TODAY: rows})

    original = {
        name: table(path, name) for name in ("datasets", "companies", "raw_financials")
    }

    assert sync.sync_listings(path, API_KEY).status == "SUCCESS"
    assert sync.sync_listings(path, API_KEY).status == "SKIPPED"
    assert calls == [TODAY]

    assert sync.sync_listings(path, API_KEY, force=True).status == "SUCCESS"

    assert calls == [TODAY, TODAY]

    with connect_db(path) as conn:
        assert conn.execute(
            "SELECT DISTINCT as_of_date, sync_id FROM krx_listings"
        ).fetchone()[:] == (TODAY, 3)

    assert all(table(path, name) == old for name, old in original.items())


@pytest.mark.parametrize("empty_today", [False, True])
def test_date_fallback(seed, monkeypatch, empty_today):
    path, rows = seed
    yesterday = "2026-12-07"

    calls = mock_fetch(
        monkeypatch,
        {
            TODAY: sync.NoListingsAvailableError() if empty_today else rows,
            yesterday: rows,
        },
    )

    result = sync.sync_listings(path, API_KEY)

    assert result.status == "SUCCESS"
    assert result.as_of_date == (yesterday if empty_today else TODAY)
    assert calls == ([TODAY, yesterday] if empty_today else [TODAY])


def test_weekend(seed, monkeypatch):
    path, rows = seed
    day = "2026-12-06"

    monkeypatch.setattr(
        sync, "now_kst", lambda: datetime.fromisoformat(day + "T10:00:00+09:00")
    )

    calls = mock_fetch(monkeypatch, {day: rows})

    assert sync.sync_listings(path, API_KEY).as_of_date == day
    assert calls == [day]


@pytest.mark.parametrize("available", [True, False])
def test_lookback_boundary(seed, monkeypatch, available):
    path, rows = seed
    oldest = "2026-11-24"

    with connect_db(path) as conn, transaction(conn):
        conn.execute("UPDATE krx_listings SET as_of_date = ?", (oldest,))
        conn.execute("UPDATE sync_history SET as_of_date = ?", (oldest,))

    calls = []

    def fetch(key, day, *, deadline):
        calls.append(day)

        if available and day == oldest:
            return rows

        raise sync.NoListingsAvailableError()

    monkeypatch.setattr(sync, "fetch_krx_listings", fetch)

    assert sync.sync_listings(path, API_KEY).status == (
        "SUCCESS" if available else "FAILED"
    )

    assert len(calls) == 15
    assert calls[-1] == oldest


def test_same_date_allowed_but_older_rejected(seed, monkeypatch):
    path, rows = seed
    calls = []

    def fetch(key, day, *, deadline):
        calls.append(day)
        raise sync.NoListingsAvailableError()

    monkeypatch.setattr(sync, "fetch_krx_listings", fetch)

    assert sync.sync_listings(path, API_KEY).status == "FAILED"
    assert calls[-1] == SEED_DATE
    assert len(calls) == 5

    monkeypatch.setattr(
        sync,
        "fetch_krx_listings",
        lambda key, day, **kw: rows if day == SEED_DATE else fetch(key, day, **kw),
    )

    result = sync.sync_listings(path, API_KEY)

    assert result.status == "SUCCESS"
    assert result.as_of_date == SEED_DATE


@pytest.mark.parametrize("count", [4, 5, 6])
def test_change_boundary(seed, monkeypatch, count):
    path, rows = seed
    before = table(path, "krx_listings")

    new = rows + [make_row(n, "KOSPI") for n in range(301, 301 + count)]

    mock_fetch(monkeypatch, {TODAY: new})

    result = sync.sync_listings(path, API_KEY)

    assert result.status == ("SUCCESS" if count == 4 else "FAILED")
    assert result.changes["KOSPI"]["added"] == count

    if count >= 5:
        assert table(path, "krx_listings") == before
        assert table(path, "sync_history")[-1][5] == "FAILED"
    else:
        with connect_db(path) as conn:
            assert (
                conn.execute(
                    """
                SELECT corp_code
                FROM krx_listings
                WHERE stock_code = '000301'
                """
                ).fetchone()[0]
                == "00000002"
            )

            assert (
                conn.execute("SELECT COUNT(*) FROM v_listed_companies").fetchone()[0]
                == 2
            )


def test_replacement_and_market_move(seed):
    _, rows = seed

    new = rows[3:] + [make_row(n, "KOSPI") for n in range(301, 304)]

    changes = sync.compare_listings(rows, new)

    assert changes["KOSPI"]["added"] == 3
    assert changes["KOSPI"]["removed"] == 3
    assert sync.has_large_change(changes)

    moved = [
        dict(r, market="KOSDAQ") if r["stock_code"] == "000001" else r for r in rows
    ]

    changes = sync.compare_listings(rows, moved)

    assert changes["KOSPI"]["removed"] == 1
    assert changes["KOSDAQ"]["added"] == 1


def test_information_changes(seed, monkeypatch):
    path, rows = seed

    new = [dict(r, listed_shares="2000") for r in rows]

    mock_fetch(monkeypatch, {TODAY: new})

    result = sync.sync_listings(path, API_KEY)

    assert result.status == "SUCCESS"
    assert result.changes["KOSPI"]["changed"] == 100


def test_allow_large_change(seed, monkeypatch):
    path, rows = seed
    new = rows[10:]

    calls = mock_fetch(monkeypatch, {TODAY: new})

    with pytest.raises(ValueError):
        sync.sync_listings(path, API_KEY, allow_large_change=True)

    assert calls == []

    assert sync.sync_listings(path, API_KEY, force=True).status == "FAILED"

    assert (
        sync.sync_listings(path, API_KEY, force=True, allow_large_change=True).status
        == "SUCCESS"
    )

    with connect_db(path) as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM v_listed_companies").fetchone()[0] == 0
        )

        assert conn.execute("SELECT COUNT(*) FROM raw_financials").fetchone()[0] == 1


@pytest.mark.parametrize(
    "error",
    [
        ValueError("부분 시장 누락"),
        RuntimeError("HTTP 401"),
        RuntimeError("test-key 요청 실패"),
    ],
)
def test_failure_and_retry(seed, monkeypatch, error):
    path, rows = seed
    before = table(path, "krx_listings")

    calls = mock_fetch(monkeypatch, {TODAY: error})

    result = sync.sync_listings(path, API_KEY)

    assert result.status == "FAILED"
    assert calls == [TODAY]
    assert API_KEY not in result.error_message
    assert table(path, "krx_listings") == before

    mock_fetch(monkeypatch, {TODAY: rows})

    assert sync.sync_listings(path, API_KEY).status == "SUCCESS"


@pytest.mark.parametrize(
    "error", [RuntimeError("검증 실패"), sqlite3.IntegrityError("FK 실패")]
)
def test_rollback(seed, monkeypatch, error):
    path, rows = seed

    before = table(path, "krx_listings")
    history = table(path, "sync_history")

    mock_fetch(monkeypatch, {TODAY: rows})

    def fail(conn):
        raise error

    monkeypatch.setattr(sync, "validate_database", fail)

    assert sync.sync_listings(path, API_KEY).status == "FAILED"

    assert table(path, "krx_listings") == before
    assert table(path, "sync_history")[:-1] == history
    assert table(path, "sync_history")[-1][5] == "FAILED"


@pytest.mark.parametrize("empty", [True, False])
def test_deadline(seed, monkeypatch, empty):
    path, rows = seed

    clock = [100.0]
    calls = []
    before = table(path, "krx_listings")

    monkeypatch.setattr(sync, "monotonic", lambda: clock[0])

    def fetch(key, day, *, deadline):
        assert deadline == 130.0
        calls.append(day)
        clock[0] = deadline

        if empty:
            raise sync.NoListingsAvailableError()

        return rows

    monkeypatch.setattr(sync, "fetch_krx_listings", fetch)

    assert sync.sync_listings(path, API_KEY).status == "FAILED"
    assert calls == [TODAY]
    assert table(path, "krx_listings") == before


@pytest.mark.parametrize("key", ["", " "])
def test_missing_key(seed, monkeypatch, key):
    path, rows = seed

    mock_fetch(monkeypatch, {TODAY: rows})
    sync.sync_listings(path, API_KEY)

    with pytest.raises(ConfigurationError):
        sync.sync_listings(path, key)


def test_invalid_snapshot(seed, monkeypatch):
    path, rows = seed

    calls = mock_fetch(monkeypatch, {TODAY: rows})

    with connect_db(path) as conn, transaction(conn):
        conn.execute("DELETE FROM krx_listings WHERE market = 'KOSPI'")

    with pytest.raises(DataNotReadyError):
        sync.sync_listings(path, API_KEY, force=True, allow_large_change=True)

    assert calls == []
