# 정밀 금액 비교 및 SHA-256 근거 ID 검증 목적
import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

# HTTP 모의 및 도메인 예외 검증 목적
import pytest
import requests
from app.core.errors import CompanyNotFoundError, EvidenceNotFoundError
from app.data.repository import prepare_repository

"""
SQLiteRepository의 상장사 필터링, resolve 우선순위, 27개 계정 상태 판정 및 Evidence ID 재현성을 검증하는 테스트
"""

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "docs" / "db" / "schema.sql"
KST = timezone(timedelta(hours=9))


def _make_evidence_id(
    dataset_sha: str, sj_div: str, period: str, row_ids: list[int]
) -> str:
    """02_DATA_SPEC.md 11절 규칙과 동일한 결정론적 Evidence ID 생성"""
    payload = json.dumps(
        [dataset_sha, sj_div, period, sorted(set(row_ids))],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _seed_repository_db(data_root: Path) -> tuple[str, Path]:
    """상장사 1개(삼성전자, IS/CIS·결측·소수점 포함)와 비상장사 1개(99999999)를 담은 테스트 DB 구축"""
    processed = data_root / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    db_path = processed / "finsight.db"
    dataset_sha = hashlib.sha256(b"v7.3-repo-test").hexdigest()
    now_kst = datetime.now(KST).isoformat(timespec="seconds")
    today_str = datetime.now(KST).strftime("%Y-%m-%d")

    rows = [
        # 1: 삼성전자 매출액 (IS)
        (
            1,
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
        # 2: 삼성전자 당기순이익 (IS)
        (
            2,
            "20260310002820",
            "11011",
            "2025",
            "00126380",
            "IS",
            "손익계산서",
            "ifrs-full_ProfitLoss",
            "당기순이익",
            "-",
            "제57기",
            "45206805000000",
            "제56기",
            "34451351000000",
            "제55기",
            "15487100000000",
            "2",
            "KRW",
            "삼성전자",
            "005930",
            "CFS",
            "",
        ),
        # 3: 삼성전자 당기순이익 (CIS - IS와 동일 금액·기수지만 재무제표 구분이 달라 별개 Evidence 유지)
        (
            3,
            "20260310002820",
            "11011",
            "2025",
            "00126380",
            "CIS",
            "포괄손익계산서",
            "ifrs-full_ProfitLoss",
            "당기순이익(손실)",
            "-",
            "제57기",
            "45206805000000",
            "제56기",
            "34451351000000",
            "제55기",
            "15487100000000",
            "3",
            "KRW",
            "삼성전자",
            "005930",
            "CFS",
            "",
        ),
        # 4: 삼성전자 유동자산 (기수명 공란 경계 사례)
        (
            4,
            "20260310002820",
            "11011",
            "2025",
            "00126380",
            "BS",
            "재무상태표",
            "ifrs-full_CurrentAssets",
            "유동자산",
            "-",
            "",
            "247684612000000",
            "제56기",
            "227062266000000",
            "제55기",
            "195936557000000",
            "4",
            "KRW",
            "삼성전자",
            "005930",
            "CFS",
            "",
        ),
        # 5: 비상장/KRX 미매칭 기업(99999999) - v_listed_companies에서 제외되어야 함
        (
            5,
            "20260310000001",
            "11011",
            "2025",
            "99999999",
            "IS",
            "손익계산서",
            "ifrs-full_Revenue",
            "매출액",
            "-",
            "제10기",
            "1000",
            "제9기",
            "900",
            "제8기",
            "800",
            "1",
            "KRW",
            "비상장테스트",
            "999999",
            "OFS",
            "",
        ),
    ]

    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.execute(
            "INSERT INTO datasets (dataset_id, filename, sha256, bsns_year, row_count, imported_at) "
            "VALUES (1, ?, ?, 2025, ?, ?)",
            ("dart_financials_2025_all.csv", dataset_sha, len(rows), now_kst),
        )
        conn.execute(
            "INSERT INTO companies VALUES (?, ?, ?)", ("00126380", "삼성전자", "005930")
        )
        conn.execute(
            "INSERT INTO companies VALUES (?, ?, ?)",
            ("99999999", "비상장테스트", "999999"),
        )
        for r in rows:
            conn.execute(
                "INSERT INTO raw_financials VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                r,
            )
        conn.execute(
            "INSERT INTO sync_history VALUES (1, ?, ?, ?, ?, ?, 1, NULL)",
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
                today_str,
                1,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    (processed / "quality_report.json").write_text(
        json.dumps({"dataset_sha256": dataset_sha, "row_count": len(rows)}),
        encoding="utf-8",
    )
    return dataset_sha, db_path


def test_repository_filters_unlisted_and_resolves_priority(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """KRX 미매칭 기업은 목록·조회에서 제외되고, resolve는 코드 정확 일치를 우선한다."""
    _seed_repository_db(tmp_path)
    monkeypatch.setattr(requests, "get", lambda *a, **kw: None)
    repo = prepare_repository(tmp_path, "valid-krx-key")

    companies = repo.list_companies()
    assert [c.corp_code for c in companies] == ["00126380"]

    assert repo.resolve("005930")[0].corp_code == "00126380"
    assert repo.resolve("삼성")[0].corp_code == "00126380"

    with pytest.raises(CompanyNotFoundError):
        repo.get_company("99999999")


def test_accounts_bundle_decimal_evidence_and_blank_period_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """27개 계정 슬롯, Decimal 정밀도, 기수명 공란 보존, IS/CIS 분리 근거 및 결정론적 Evidence ID를 검증한다."""
    dataset_sha, _ = _seed_repository_db(tmp_path)
    monkeypatch.setattr(requests, "get", lambda *a, **kw: None)
    repo = prepare_repository(tmp_path, "valid-krx-key")

    bundle = repo.get_accounts("00126380")
    assert len(bundle.accounts) == 27
    assert "UNIT_SCALE_UNVERIFIED" in bundle.warnings

    # 매출액 당기 값 Decimal 정밀도 및 SHA-256 Evidence ID 재현성 확인
    rev_cur = next(
        v for v in bundle.accounts if v.key == "revenue" and v.period == "current"
    )
    assert rev_cur.status == "OK"
    assert rev_cur.value == Decimal(333605938000000)
    expected_ev_id = _make_evidence_id(dataset_sha, "IS", "current", [1])
    assert expected_ev_id in rev_cur.evidence_ids

    ev = repo.get_evidence(expected_ev_id)
    assert ev.raw_amount == "333605938000000"
    assert ev.source_row_ids == (1,)

    # IS와 CIS에 동일 금액 순이익이 존재하면 각 재무제표별 Evidence를 분리 보존해야 함
    ni_cur = next(
        v for v in bundle.accounts if v.key == "net_income" and v.period == "current"
    )
    assert ni_cur.status == "OK"
    assert len(ni_cur.evidence_ids) == 2

    # 기수명 공란인 유동자산 당기 슬롯은 period_label=None으로 보존되어야 함
    ca_cur = next(
        v
        for v in bundle.accounts
        if v.key == "current_assets" and v.period == "current"
    )
    assert ca_cur.status == "OK"
    assert ca_cur.period_label is None

    # 미존재 계정은 MISSING_ACCOUNT 상태 유지
    liab_cur = next(
        v for v in bundle.accounts if v.key == "liabilities" and v.period == "current"
    )
    assert liab_cur.status == "MISSING_ACCOUNT"
    assert liab_cur.value is None

    with pytest.raises(EvidenceNotFoundError):
        repo.get_evidence("0" * 64)


"""
SQLiteRepository가 v7.3 상장 필터, 27개 계정 슬롯, IS/CIS 근거 분리 및 결정론적 Evidence ID 규칙을 준수하는지 검증
"""
