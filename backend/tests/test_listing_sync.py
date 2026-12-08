# KST 기준 일자 계산 및 임시 SQLite DB 검증 목적
# - datetime, timezone, timedelta : 오늘 KST 기준일 및 sync_history 기록 생성
# - json, hashlib, sqlite3, Path : 임시 DB·품질 보고서 구성 및 DDL 제약 검증
import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

# HTTP 호출 모의 및 예외 검증 목적
import pytest
import requests

# v7.3 공용 저장소 초기화 함수 및 도메인 오류 참조 목적
from app.core.errors import DataNotReadyError
from app.data.repository import prepare_repository

"""
KRX 상장 목록의 빈 키 거부, 일 1회(KST) 갱신 생략, API 실패 시 기존 정상 목록 유지 및 SQLite DDL 무결성을 검증하는 테스트
"""

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "docs" / "db" / "schema.sql"
KST = timezone(timedelta(hours=9))


def _seed_valid_db(data_root: Path, *, api_success_today: bool = False) -> Path:
    """schema.sql 기반으로 정상 datasets·companies·krx_listings·quality_report.json을 임시 생성"""
    processed = data_root / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    db_path = processed / "finsight.db"
    dataset_sha = hashlib.sha256(b"v7.3-seed-dataset").hexdigest()

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        now_kst = datetime.now(KST).isoformat(timespec="seconds")
        today_str = datetime.now(KST).strftime("%Y-%m-%d")

        conn.execute(
            "INSERT INTO datasets (dataset_id, filename, sha256, bsns_year, row_count, imported_at) "
            "VALUES (1, ?, ?, 2025, 1, ?)",
            ("dart_financials_2025_all.csv", dataset_sha, now_kst),
        )
        conn.execute(
            "INSERT INTO companies (corp_code, corp_name, stock_code) VALUES (?, ?, ?)",
            ("00126380", "삼성전자", "005930"),
        )
        conn.execute(
            "INSERT INTO raw_financials VALUES "
            "(1, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "20260310002820",
                "11011",
                "2025",
                "00126380",
                "IS",
                "손익계산서",
                "ifrs-full_Revenue",
                "매출액",
                "-",
                "제57기",
                "333605938000000",
                "제56기",
                "300870903000000",
                "제55기",
                "258935494000000",
                "1",
                "KRW",
                "삼성전자",
                "005930",
                "CFS",
                "",
            ),
        )
        conn.execute(
            "INSERT INTO sync_history (sync_id, source, as_of_date, started_at, finished_at, status, record_count, error_message) "
            "VALUES (1, ?, ?, ?, ?, ?, 1, NULL)",
            ("CSV", "2026-12-04", now_kst, now_kst, "SUCCESS"),
        )
        if api_success_today:
            conn.execute(
                "INSERT INTO sync_history (sync_id, source, as_of_date, started_at, finished_at, status, record_count, error_message) "
                "VALUES (2, ?, ?, ?, ?, ?, 1, NULL)",
                ("API", today_str, now_kst, now_kst, "SUCCESS"),
            )
        conn.execute(
            "INSERT INTO krx_listings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "005930",
                "00126380",
                "KR7005930003",
                "삼성전자보통주",
                "삼성전자",
                "Samsung Electronics",
                "1975-06-11",
                "KOSPI",
                "주권",
                "유가증권시장",
                "보통주",
                "100",
                "5969782550",
                today_str if api_success_today else "2026-12-04",
                2 if api_success_today else 1,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # 서버 기동 시 DB와 해시·행 수 교차 검증을 통과하기 위한 quality_report.json 생성
    (processed / "quality_report.json").write_text(
        json.dumps({"dataset_sha256": dataset_sha, "row_count": 1}), encoding="utf-8"
    )
    return db_path


def test_blank_krx_api_key_is_rejected(tmp_path: Path) -> None:
    """KRX_API_KEY가 빈 문자열이나 공백이면 설정 오류로 기동을 중단하고 DB를 건드리지 않는다."""
    _seed_valid_db(tmp_path)
    with pytest.raises(Exception):
        prepare_repository(tmp_path, "   ")


def test_missing_db_raises_data_not_ready(tmp_path: Path) -> None:
    """finsight.db 또는 quality_report.json이 없으면 DataNotReadyError를 발생시킨다."""
    with pytest.raises(DataNotReadyError):
        prepare_repository(tmp_path, "valid-krx-key")


def test_skips_krx_api_when_today_kst_success_exists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """오늘(KST) API SUCCESS 이력이 이미 있으면 외부 KRX API를 호출하지 않는다."""
    _seed_valid_db(tmp_path, api_success_today=True)
    called = False

    def _fail_if_called(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("당일 API 성공 이력이 있는데 requests.get이 호출됨")

    monkeypatch.setattr(requests, "get", _fail_if_called)
    repo = prepare_repository(tmp_path, "valid-krx-key")

    assert called is False
    assert [c.corp_code for c in repo.list_companies()] == ["00126380"]


def test_api_failure_preserves_previous_listings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """KRX API 호출이 실패하더라도 기존 정상 상장 목록을 유지해 서비스 가용성을 보장한다."""
    _seed_valid_db(tmp_path, api_success_today=False)

    def _raise_timeout(*args, **kwargs):
        raise requests.Timeout("KRX API 응답 지연")

    monkeypatch.setattr(requests, "get", _raise_timeout)
    repo = prepare_repository(tmp_path, "valid-krx-key")

    # 실패 이력이 남더라도 기존 seed 상장 기업(삼성전자)은 그대로 조회 가능해야 함
    listed = repo.list_companies()
    assert len(listed) == 1
    assert listed[0].corp_code == "00126380"


"""
KRX 키 검증, 일 1회 갱신 제어 및 외부 API 장애 시 기존 상장 스냅샷 보존 정책을 검증하는 DB 동기화 테스트
"""
