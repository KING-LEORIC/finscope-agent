"""KRX 상장 종목 CSV 및 API 로더 검증."""

import csv
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.data import krx_loader

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "krx_mini.csv"
AS_OF_DATE = "2026-12-04"


@pytest.fixture
def raw_rows():
    """KRX 테스트 원본을 반환한다."""
    with FIXTURE_PATH.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, columns):
    """테스트용 CSV를 생성한다."""
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_load_krx_csv():
    rows = krx_loader.load_krx_csv(FIXTURE_PATH, AS_OF_DATE)

    assert len(rows) == 6
    assert rows[0] == {
        "isin": "KR0000000011",
        "stock_code": "000001",
        "stock_name": "테스트기업A",
        "stock_abbr": "테스트A",
        "stock_name_en": "Test A",
        "listed_at": "2020-01-01",
        "market": "KOSPI",
        "security_type": "주권",
        "section_name": "",
        "stock_type": "보통주",
        "par_value": "500",
        "listed_shares": "1000000",
    }
    assert rows[1]["stock_code"] == "0068Y0"
    assert rows[4]["market"] == "KOSDAQ"
    assert sum(r["market"] == "KOSPI" for r in rows) == 3
    assert sum(r["market"] == "KOSDAQ" for r in rows) == 3


def test_rejects_missing_column(tmp_path, raw_rows):
    columns = [c for c in raw_rows[0] if c != "ISU_CD"]
    path = write_csv(tmp_path / "invalid.csv", raw_rows, columns)

    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(path, AS_OF_DATE)


@pytest.mark.parametrize(
    "field, value",
    [
        ("ISU_SRT_CD", "12345"),
        ("ISU_SRT_CD", "0068y0"),
        ("ISU_SRT_CD", "000 01"),
        ("ISU_CD", "KR123"),
        ("LIST_DD", "20200230"),
        ("LIST_DD", "20261205"),
        ("MKT_TP_NM", "KONEX"),
    ],
)
def test_rejects_invalid_field(tmp_path, raw_rows, field, value):
    raw_rows[0][field] = value
    path = write_csv(tmp_path / "invalid.csv", raw_rows, raw_rows[0])

    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(path, AS_OF_DATE)


@pytest.mark.parametrize("field", ["ISU_CD", "ISU_SRT_CD"])
def test_rejects_duplicate(tmp_path, raw_rows, field):
    raw_rows[1][field] = raw_rows[0][field]
    path = write_csv(tmp_path / "duplicate.csv", raw_rows, raw_rows[0])

    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(path, AS_OF_DATE)


def test_rejects_empty_csv(tmp_path, raw_rows):
    path = write_csv(tmp_path / "empty.csv", [], raw_rows[0])

    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(path, AS_OF_DATE)


def test_rejects_single_market(tmp_path, raw_rows):
    rows = [r for r in raw_rows if r["MKT_TP_NM"] == "KOSPI"]
    path = write_csv(tmp_path / "partial.csv", rows, raw_rows[0])

    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(path, AS_OF_DATE)


@pytest.mark.parametrize("as_of_date", ["2026-02-30", "20261204", ""])
def test_rejects_invalid_as_of_date(as_of_date):
    with pytest.raises(ValueError):
        krx_loader.load_krx_csv(FIXTURE_PATH, as_of_date)


def mock_api(monkeypatch, kospi, kosdaq):
    """시장별 KRX API 응답을 재현한다."""

    def mock_get(url, *, headers, params, timeout, allow_redirects):
        assert headers["AUTH_KEY"] == "test-key"
        assert params["basDd"] == "20261204"
        assert 0 < timeout <= 10
        assert allow_redirects is False

        if url.endswith("/stk_isu_base_info"):
            payload = kospi
        elif url.endswith("/ksq_isu_base_info"):
            payload = kosdaq
        else:
            pytest.fail("잘못된 KRX API endpoint")

        return SimpleNamespace(status_code=200, json=lambda: payload)

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)


def test_fetch_krx_listings(monkeypatch, raw_rows):
    kospi = [r for r in raw_rows if r["MKT_TP_NM"] == "KOSPI"]
    kosdaq = [r for r in raw_rows if r["MKT_TP_NM"] != "KOSPI"]
    mock_api(monkeypatch, {"OutBlock_1": kospi}, {"OutBlock_1": kosdaq})

    rows = krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)

    assert len(rows) == 6
    assert {r["market"] for r in rows} == {"KOSPI", "KOSDAQ"}
    assert {r["stock_code"] for r in rows} == {r["ISU_SRT_CD"] for r in raw_rows}


@pytest.mark.parametrize(
    "payload", [{}, {"OutBlock_1": []}, {"OutBlock_1": None}, {"OutBlock_1": [{}]}]
)
def test_rejects_invalid_api_response(monkeypatch, raw_rows, payload):
    kospi = [r for r in raw_rows if r["MKT_TP_NM"] == "KOSPI"]
    mock_api(monkeypatch, {"OutBlock_1": kospi}, payload)

    with pytest.raises(ValueError) as error:
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)

    assert not isinstance(error.value, krx_loader.NoListingsAvailableError)


def test_rejects_api_market_mismatch(monkeypatch, raw_rows):
    kospi = [r for r in raw_rows if r["MKT_TP_NM"] == "KOSPI"]
    kosdaq = [r for r in raw_rows if r["MKT_TP_NM"] != "KOSPI"]
    kosdaq[0]["MKT_TP_NM"] = "KOSPI"
    mock_api(monkeypatch, {"OutBlock_1": kospi}, {"OutBlock_1": kosdaq})

    with pytest.raises(ValueError):
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)


def test_both_markets_unavailable(monkeypatch):
    mock_api(monkeypatch, {"OutBlock_1": []}, {"OutBlock_1": []})

    with pytest.raises(krx_loader.NoListingsAvailableError):
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)


def test_first_market_unavailable(monkeypatch, raw_rows):
    kosdaq = [r for r in raw_rows if r["MKT_TP_NM"] != "KOSPI"]
    mock_api(monkeypatch, {"OutBlock_1": []}, {"OutBlock_1": kosdaq})

    with pytest.raises(ValueError) as error:
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)

    assert not isinstance(error.value, krx_loader.NoListingsAvailableError)


@pytest.mark.parametrize("status", [401, 403, 302, 500])
def test_rejects_http_error(monkeypatch, status):
    calls = []

    def mock_get(url, **kwargs):
        calls.append(url)
        return SimpleNamespace(status_code=status)

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)

    with pytest.raises(RuntimeError, match=f"HTTP {status}") as error:
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)

    assert len(calls) == 1
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    "exception",
    [
        krx_loader.requests.exceptions.Timeout,
        krx_loader.requests.exceptions.ConnectionError,
    ],
)
def test_rejects_request_error(monkeypatch, exception):
    def mock_get(*args, **kwargs):
        raise exception("test-key")

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)

    with pytest.raises(RuntimeError) as error:
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)

    assert "test-key" not in str(error.value)


def test_rejects_invalid_json(monkeypatch):
    def invalid_json():
        raise ValueError("invalid JSON")

    def mock_get(*args, **kwargs):
        return SimpleNamespace(status_code=200, json=invalid_json)

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)

    with pytest.raises(ValueError, match="JSON"):
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE)


@pytest.mark.parametrize("elapsed", [2, 4])
def test_request_deadline(monkeypatch, raw_rows, elapsed):
    clock = [100.0]
    timeouts = []
    monkeypatch.setattr(krx_loader, "monotonic", lambda: clock[0])

    def mock_get(url, *, timeout, **kwargs):
        timeouts.append(timeout)
        clock[0] += elapsed
        market = "KOSPI" if url.endswith("/stk_isu_base_info") else "KOSDAQ"
        rows = [
            row
            for row in raw_rows
            if krx_loader.normalize_market(row["MKT_TP_NM"]) == market
        ]
        return SimpleNamespace(status_code=200, json=lambda: {"OutBlock_1": rows})

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)

    if elapsed == 2:
        rows = krx_loader.fetch_krx_listings("test-key", AS_OF_DATE, deadline=106.0)
        assert len(rows) == 6
    else:
        with pytest.raises(TimeoutError):
            krx_loader.fetch_krx_listings("test-key", AS_OF_DATE, deadline=106.0)

    assert timeouts == [6.0, 6.0 - elapsed]


def test_expired_deadline(monkeypatch):
    monkeypatch.setattr(krx_loader, "monotonic", lambda: 100.0)

    def mock_get(*args, **kwargs):
        pytest.fail("시간 예산 소진 후 API를 호출했습니다.")

    monkeypatch.setattr(krx_loader.requests, "get", mock_get)

    with pytest.raises(TimeoutError):
        krx_loader.fetch_krx_listings("test-key", AS_OF_DATE, deadline=100.0)
