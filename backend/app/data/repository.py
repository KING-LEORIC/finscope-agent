"""SQLite 기반 상장기업 재무 데이터 및 근거 조회."""

import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from app.core.config import validate_krx_api_key
from app.core.errors import (
    CompanyNotFoundError,
    DataNotReadyError,
    EvidenceNotFoundError,
)
from app.core.internal_models import AccountBundle, CompanyRef, Evidence, Value

from .account_map import ACCOUNT_MAP, match_account
from .database import connect_db, validate_database
from .listing_sync import now_kst, sync_listings, validate_snapshot

PERIOD_COLUMNS = {
    "two_back": ("bfefrmtrm_nm", "bfefrmtrm_amount"),
    "previous": ("frmtrm_nm", "frmtrm_amount"),
    "current": ("thstrm_nm", "thstrm_amount"),
}

CURRENCIES = frozenset({"KRW", "USD", "CNY", "JPY"})
AMOUNT_PATTERN = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
PERIOD_PATTERN = re.compile(r"(?:제)?([0-9]+)기")
CODE_PATTERN = re.compile(r"(?:[0-9]{8}|[0-9A-Z]{6})")


def _unique(values):
    """입력 순서를 유지하면서 중복을 제거한다."""
    return tuple(dict.fromkeys(values))


def _parse_amount(raw: str) -> Decimal | None:
    """원문 금액을 정밀도 손실 없이 Decimal로 변환한다."""
    if not AMOUNT_PATTERN.fullmatch(raw):
        return None

    value = Decimal(raw)

    if len(format(value, "f")) > 128:
        return None

    return value


def _normalize_label(label: str | None) -> str:
    """기수 비교를 위해 공백과 명확한 기수 표현을 정규화한다."""
    if label is None:
        return ""

    text = "".join(label.split())
    match = PERIOD_PATTERN.fullmatch(text)

    if match:
        return f"제{int(match.group(1))}기"

    return text


def _evidence_id(
    dataset_hash: str, sj_div: str, period: str, row_ids: tuple[int, ...]
) -> str:
    """원본 해시와 정렬된 행 ID로 결정론적 근거 ID를 생성한다."""
    payload = json.dumps(
        [dataset_hash, sj_div, period, sorted(set(row_ids))],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def _build_evidence(
    company: CompanyRef, dataset_hash: str, period: str, rows: list
) -> tuple[Evidence, ...]:
    """동일 원문 후보만 묶어 재무제표별 근거를 생성한다."""
    label_column, amount_column = PERIOD_COLUMNS[period]
    groups = defaultdict(list)

    for row in rows:
        group_key = (
            row["sj_div"],
            row["account_id"],
            row["account_nm"],
            row["account_detail"],
            row[label_column],
            row[amount_column],
        )

        groups[group_key].append(row["source_row_id"])

    evidence = []

    for group, ids in groups.items():
        sj_div, account_id, account_nm, detail, label, raw = group
        row_ids = tuple(sorted(set(ids)))

        evidence.append(
            Evidence(
                evidence_id=_evidence_id(dataset_hash, sj_div, period, row_ids),
                company=company,
                sj_div=sj_div,
                account_id=account_id,
                account_nm=account_nm,
                account_detail=detail,
                period=period,
                period_label=label or None,
                amount=_parse_amount(raw),
                raw_amount=raw,
                source_row_ids=row_ids,
            )
        )

    return tuple(evidence)


def _build_value(
    company: CompanyRef, key: str, period: str, evidence: tuple[Evidence, ...]
) -> Value:
    """계정 후보의 금액과 기수를 검사하여 슬롯 상태를 결정한다."""
    if not evidence:
        return Value(
            key=key,
            period=period,
            period_label=None,
            value=None,
            unit=company.currency,
            status="MISSING_ACCOUNT",
            evidence_ids=(),
            warnings=("MISSING_ACCOUNT",),
        )

    warnings = []

    valid = {e.amount for e in evidence if e.amount is not None}

    invalid = any(e.raw_amount != "" and e.amount is None for e in evidence)

    missing = any(e.raw_amount == "" for e in evidence)

    labels = {_normalize_label(e.period_label) for e in evidence}

    explicit_labels = {label for label in labels if PERIOD_PATTERN.fullmatch(label)}

    period_conflict = len(explicit_labels) > 1

    label_unverified = any(not PERIOD_PATTERN.fullmatch(label) for label in labels)

    period_label = evidence[0].period_label if len(labels) == 1 else None

    if invalid:
        warnings.append("INVALID_AMOUNT")

    if len(valid) > 1:
        warnings.append("AMBIGUOUS_ACCOUNT")

    if period_conflict:
        warnings.append("PERIOD_MISMATCH")

    if missing:
        warnings.append("MISSING_AMOUNT")

    if label_unverified:
        warnings.append("PERIOD_LABEL_UNVERIFIED")

    if valid and missing:
        warnings.append("EMPTY_CANDIDATE")

    if {"IS", "CIS"} <= {e.sj_div for e in evidence}:
        warnings.append("IS_CIS_DUPLICATE")

    if invalid:
        status = "INVALID_AMOUNT"
    elif len(valid) > 1:
        status = "AMBIGUOUS_ACCOUNT"
    elif period_conflict:
        status = "PERIOD_MISMATCH"
    elif not valid:
        status = "MISSING_AMOUNT"
    else:
        status = "OK"

    return Value(
        key=key,
        period=period,
        period_label=period_label,
        value=next(iter(valid)) if status == "OK" else None,
        unit=company.currency,
        status=status,
        evidence_ids=tuple(e.evidence_id for e in evidence),
        warnings=_unique(warnings),
    )


def _build_bundle(company: CompanyRef, dataset_hash: str, rows: list) -> AccountBundle:
    """표준 9계정의 27개 기간 슬롯과 전체 근거를 생성한다."""
    candidates = defaultdict(list)

    for row in rows:
        key = match_account(row["sj_div"], row["account_id"], row["account_detail"])

        if key is not None:
            candidates[key].append(row)

    accounts = []
    all_evidence = []
    warnings = ["UNIT_SCALE_UNVERIFIED"]

    for key in ACCOUNT_MAP:
        for period in PERIOD_COLUMNS:
            evidence = _build_evidence(company, dataset_hash, period, candidates[key])

            value = _build_value(company, key, period, evidence)

            accounts.append(value)
            all_evidence.extend(evidence)
            warnings.extend(value.warnings)

    return AccountBundle(
        company=company,
        accounts=tuple(accounts),
        evidence=tuple(all_evidence),
        warnings=_unique(warnings),
    )


def _build_company(rows: list, listed: sqlite3.Row) -> CompanyRef:
    """DART 원본 기업 메타데이터의 일관성을 검증한다."""
    if not rows:
        raise DataNotReadyError("상장기업에 해당하는 재무 원본이 없습니다.")

    fields = (
        "corp_code",
        "stock_code",
        "corp_name",
        "rcept_no",
        "used_fs_div",
        "currency",
        "bsns_year",
        "reprt_code",
    )

    first = rows[0]
    expected = tuple(first[field] for field in fields)

    if any(tuple(row[field] for field in fields) != expected for row in rows):
        raise DataNotReadyError("기업별 재무 원본 메타데이터가 일치하지 않습니다.")

    if (
        first["corp_code"] != listed["corp_code"]
        or first["stock_code"] != listed["stock_code"]
        or first["corp_name"] != listed["corp_name"]
        or first["bsns_year"] != "2025"
        or first["reprt_code"] != "11011"
        or first["used_fs_div"] not in {"CFS", "OFS"}
        or first["currency"] not in CURRENCIES
        or not re.fullmatch(r"[0-9]{14}", first["rcept_no"])
    ):
        raise DataNotReadyError("기업별 재무 원본의 필수 정보가 올바르지 않습니다.")

    return CompanyRef(
        corp_code=first["corp_code"],
        stock_code=first["stock_code"],
        corp_name=first["corp_name"],
        rcept_no=first["rcept_no"],
        fs_div=first["used_fs_div"],
        currency=first["currency"],
        bsns_year=2025,
        reprt_code="11011",
    )


class SQLiteRepository:
    """기동 시 확정한 상장기업 스냅샷의 조회 인터페이스."""

    def __init__(self, db_path: str | Path, dataset_id: int, dataset_hash: str) -> None:
        self.dataset_hash = dataset_hash

        self._companies: dict[str, CompanyRef] = {}
        self._bundles: dict[str, AccountBundle] = {}
        self._evidence: dict[str, Evidence] = {}

        with connect_db(db_path) as conn:
            listed_companies = conn.execute(
                """
                SELECT corp_code, corp_name, stock_code
                FROM v_listed_companies
                ORDER BY corp_code
                """
            ).fetchall()

            for listed in listed_companies:
                corp_code = listed["corp_code"]

                rows = conn.execute(
                    """
                    SELECT *
                    FROM raw_financials INDEXED BY idx_raw_corp
                    WHERE dataset_id = ?
                      AND corp_code = ?
                    ORDER BY source_row_id
                    """,
                    (dataset_id, corp_code),
                ).fetchall()

                company = _build_company(rows, listed)
                bundle = _build_bundle(company, dataset_hash, rows)

                self._companies[corp_code] = company
                self._bundles[corp_code] = bundle

                for evidence in bundle.evidence:
                    self._evidence[evidence.evidence_id] = evidence

        self.company_count = len(self._companies)

    def list_companies(self) -> list[CompanyRef]:
        """상장 매칭 기업을 기업코드 오름차순으로 반환한다."""
        return list(self._companies.values())

    def resolve(self, query: str) -> list[CompanyRef]:
        """코드 정확 일치, 이름 정확 일치, 부분 일치 순으로 검색한다."""
        query = query.strip()

        if not query:
            return []

        code = query.upper()
        name = query.casefold()

        companies = self.list_companies()

        exact_codes = [c for c in companies if code in (c.corp_code, c.stock_code)]

        if exact_codes:
            return exact_codes

        exact_names = [c for c in companies if c.corp_name.casefold() == name]

        if exact_names:
            return exact_names

        if CODE_PATTERN.fullmatch(code):
            return []

        return [c for c in companies if name in c.corp_name.casefold()]

    def get_company(self, corp_code: str) -> CompanyRef:
        """상장 매칭 기업의 원본 메타데이터를 반환한다."""
        try:
            return self._companies[corp_code]
        except KeyError:
            raise CompanyNotFoundError(corp_code=corp_code) from None

    def get_accounts(self, corp_code: str) -> AccountBundle:
        """상장기업의 27개 계정 슬롯 및 근거를 반환한다."""
        self.get_company(corp_code)
        return self._bundles[corp_code]

    def get_evidence(self, evidence_id: str) -> Evidence:
        """기동 시 생성된 인덱스에서 원본 근거를 반환한다."""
        try:
            return self._evidence[evidence_id]
        except KeyError:
            raise EvidenceNotFoundError(evidence_id=evidence_id) from None


def _validate_dataset(conn: sqlite3.Connection, report: dict) -> tuple[int, str]:
    """DB 메타데이터와 품질 보고서의 해시 및 행 수를 대조한다."""
    datasets = conn.execute(
        """
        SELECT dataset_id, sha256, bsns_year, row_count
        FROM datasets
        """
    ).fetchall()

    if len(datasets) != 1:
        raise DataNotReadyError("단일 재무 데이터셋이 필요합니다.")

    dataset = datasets[0]

    actual_rows = conn.execute(
        """
        SELECT COUNT(*)
        FROM raw_financials
        WHERE dataset_id = ?
        """,
        (dataset["dataset_id"],),
    ).fetchone()[0]

    if (
        dataset["bsns_year"] != 2025
        or dataset["sha256"] != report.get("sha256")
        or dataset["row_count"] != report.get("row_count")
        or dataset["row_count"] != actual_rows
    ):
        raise DataNotReadyError(
            "DB와 품질 보고서의 해시 또는 행 수가 일치하지 않습니다."
        )

    return dataset["dataset_id"], dataset["sha256"]


def _validate_ready_snapshot(conn: sqlite3.Connection) -> None:
    """현재 상장 목록이 정상이며 미래 기준일이 아닌지 검증한다."""
    as_of_date, _ = validate_snapshot(conn)

    if as_of_date > now_kst().date().isoformat():
        raise DataNotReadyError("KRX 상장 목록 기준일이 미래입니다.")


def prepare_repository(data_root: str | Path, krx_api_key: str) -> SQLiteRepository:
    """데이터 준비 검증과 KRX 갱신 후 Repository를 생성한다."""
    api_key = validate_krx_api_key(krx_api_key)

    processed = Path(data_root).resolve() / "processed"
    db_path = processed / "finsight.db"
    report_path = processed / "quality_report.json"

    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))

        if not isinstance(report, dict):
            raise ValueError("품질 보고서 구조 오류")

        with connect_db(db_path) as conn:
            validate_database(conn)

            dataset_id, dataset_hash = _validate_dataset(conn, report)

            _validate_ready_snapshot(conn)

        sync_listings(db_path, api_key)

        with connect_db(db_path) as conn:
            _validate_ready_snapshot(conn)

        return SQLiteRepository(db_path, dataset_id, dataset_hash)

    except DataNotReadyError:
        raise

    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        raise DataNotReadyError(
            "SQLite DB 또는 품질 보고서 준비 검증에 실패했습니다."
        ) from None
