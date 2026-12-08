"""KRX 상장 종목 CSV 및 API 데이터 수집·검증."""

import csv
import re
from datetime import date, datetime
from pathlib import Path
from time import monotonic

import requests

FIELD_MAP = {
    "ISU_CD": "isin",
    "ISU_SRT_CD": "stock_code",
    "ISU_NM": "stock_name",
    "ISU_ABBRV": "stock_abbr",
    "ISU_ENG_NM": "stock_name_en",
    "LIST_DD": "listed_at",
    "MKT_TP_NM": "market",
    "SECUGRP_NM": "security_type",
    "SECT_TP_NM": "section_name",
    "KIND_STKCERT_TP_NM": "stock_type",
    "PARVAL": "par_value",
    "LIST_SHRS": "listed_shares",
}

WEBSITE_COLUMNS = [
    "표준코드",
    "단축코드",
    "한글 종목명",
    "한글 종목약명",
    "영문 종목명",
    "상장일",
    "시장구분",
    "증권구분",
    "소속부",
    "주식종류",
    "액면가",
    "상장주식수",
]

WEBSITE_MAP = dict(zip(WEBSITE_COLUMNS, FIELD_MAP))
MARKETS = frozenset({"KOSPI", "KOSDAQ"})

API_ENDPOINTS = {
    "KOSPI": "https://data-dbg.krx.co.kr/svc/apis/sto/stk_isu_base_info",
    "KOSDAQ": "https://data-dbg.krx.co.kr/svc/apis/sto/ksq_isu_base_info",
}

API_TIMEOUT = 10


class NoListingsAvailableError(ValueError):
    """양 시장의 상장 목록이 모두 제공되지 않은 상태."""


def _request_timeout(deadline: float | None) -> float:
    """남은 수집 시간에 맞춰 요청 타임아웃을 반환한다."""
    if deadline is None:
        return API_TIMEOUT

    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("KRX 데이터 수집 시간 예산을 초과했습니다.")

    return min(API_TIMEOUT, remaining)


def parse_as_of_date(value: str) -> date:
    """KRX 데이터 기준일을 검증한다."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("기준일은 YYYY-MM-DD 형식이어야 합니다.")

    return date.fromisoformat(value)


def parse_listed_at(value: str) -> date:
    """상장일을 날짜 객체로 변환한다."""
    formats = {
        r"[0-9]{8}": "%Y%m%d",
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}": "%Y-%m-%d",
        r"[0-9]{4}/[0-9]{2}/[0-9]{2}": "%Y/%m/%d",
    }

    for pattern, fmt in formats.items():
        if re.fullmatch(pattern, value):
            return datetime.strptime(value, fmt).date()

    raise ValueError("올바르지 않은 상장일 형식입니다.")


def normalize_market(value: str) -> str:
    """KOSDAQ GLOBAL을 KOSDAQ으로 정규화한다."""
    return "KOSDAQ" if value == "KOSDAQ GLOBAL" else value


def normalize_listings(
    rows: list[dict[str, str]], as_of_date: str
) -> list[dict[str, str]]:
    """KRX 원본 필드를 변환하고 종목 목록의 유효성을 검증한다."""
    reference_date = parse_as_of_date(as_of_date)

    if not rows:
        raise ValueError("KRX 데이터가 비어 있습니다.")

    listings = []
    stock_codes = set()
    isins = set()

    for raw in rows:
        if not isinstance(raw, dict) or any(
            not isinstance(raw.get(field), str) for field in FIELD_MAP
        ):
            raise ValueError("KRX 필수 필드가 누락되었거나 올바르지 않습니다.")

        row = {target: raw[source] for source, target in FIELD_MAP.items()}
        code = row["stock_code"]
        isin = row["isin"]
        market = normalize_market(row["market"])
        listed_at = parse_listed_at(row["listed_at"])

        if not re.fullmatch(r"[0-9A-Z]{6}", code):
            raise ValueError("올바르지 않은 종목코드입니다.")
        if not re.fullmatch(r"[0-9A-Z]{12}", isin):
            raise ValueError("올바르지 않은 ISIN입니다.")
        if not row["stock_name"].strip():
            raise ValueError("종목명이 누락되었습니다.")
        if market not in MARKETS:
            raise ValueError("지원하지 않는 시장입니다.")
        if listed_at > reference_date:
            raise ValueError("상장일이 데이터 기준일보다 늦습니다.")
        if code in stock_codes or isin in isins:
            raise ValueError("중복 종목코드 또는 ISIN이 존재합니다.")

        stock_codes.add(code)
        isins.add(isin)
        row["market"] = market
        row["listed_at"] = listed_at.isoformat()
        listings.append(row)

    if {row["market"] for row in listings} != MARKETS:
        raise ValueError("KOSPI와 KOSDAQ 데이터가 모두 필요합니다.")

    return listings


def load_krx_csv(
    path: str | Path, as_of_date: str, *, website: bool = False
) -> list[dict[str, str]]:
    """KRX CSV를 읽고 정규화된 상장 종목 목록을 반환한다."""
    encoding = "cp949" if website else "utf-8-sig"
    columns = WEBSITE_COLUMNS if website else list(FIELD_MAP)

    with Path(path).open(encoding=encoding, newline="") as f:
        reader = csv.DictReader(f)

        if reader.fieldnames != columns:
            raise ValueError("KRX CSV 컬럼 또는 순서가 명세와 다릅니다.")

        rows = []
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError("KRX CSV 행 구조가 올바르지 않습니다.")

            if website:
                row = {WEBSITE_MAP[key]: value for key, value in row.items()}
                if row["MKT_TP_NM"] == "KONEX":
                    continue

            rows.append(row)

    return normalize_listings(rows, as_of_date)


def fetch_krx_listings(
    api_key: str, as_of_date: str, *, deadline: float | None = None
) -> list[dict[str, str]]:
    """동일 기준일의 KOSPI·KOSDAQ 상장 종목을 수집한다."""
    if not api_key or not api_key.strip():
        raise ValueError("KRX API 키가 설정되지 않았습니다.")

    reference_date = parse_as_of_date(as_of_date)
    rows = []
    empty_markets = []

    for market, url in API_ENDPOINTS.items():
        timeout = _request_timeout(deadline)

        try:
            response = requests.get(
                url,
                headers={"AUTH_KEY": api_key},
                params={"basDd": reference_date.strftime("%Y%m%d")},
                timeout=timeout,
                allow_redirects=False,
            )
        except requests.RequestException:
            raise RuntimeError(f"KRX {market} API 요청 실패.") from None

        if response.status_code != 200:
            raise RuntimeError(
                f"KRX {market} API 응답 오류: HTTP {response.status_code}"
            )

        try:
            payload = response.json()
        except ValueError:
            raise ValueError(f"KRX {market} JSON 응답 오류.") from None

        if not isinstance(payload, dict):
            raise ValueError("올바르지 않은 KRX API 응답입니다.")

        market_rows = payload.get("OutBlock_1")
        if not isinstance(market_rows, list):
            raise ValueError(f"KRX {market} 응답 구조가 올바르지 않습니다.")
        if not market_rows:
            empty_markets.append(market)
            continue

        for row in market_rows:
            if not isinstance(row, dict) or any(
                not isinstance(row.get(field), str) for field in FIELD_MAP
            ):
                raise ValueError("올바르지 않은 KRX 종목 데이터입니다.")
            if normalize_market(row["MKT_TP_NM"]) != market:
                raise ValueError("KRX API 요청 시장과 응답 시장이 다릅니다.")

        rows.extend(market_rows)

    _request_timeout(deadline)

    if len(empty_markets) == len(MARKETS):
        raise NoListingsAvailableError(
            f"KRX {as_of_date} 상장 목록이 제공되지 않았습니다."
        )
    if empty_markets:
        raise ValueError("KRX 일부 시장의 상장 목록이 누락되었습니다.")

    listings = normalize_listings(rows, as_of_date)
    _request_timeout(deadline)
    return listings
