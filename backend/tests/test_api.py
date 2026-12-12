"""7개 FastAPI 경로의 HTTP 상태·오류 envelope·CORS 및 v7.4 lifespan 통합 테스트."""

import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_finance_service, get_generator, get_ready_state
from app.core.config import ConfigurationError, Settings
from app.core.errors import DataNotReadyError
from app.core.internal_models import DetailResult, Evidence
from app.core.semantic_rules import METRIC_KEYS
from app.main import ReadyState, create_app
from tests.conftest import (
    MOCK_EXAMPLES_PATH,
    FakeFinanceService,
    FakeReportGenerator,
    FakeRepository,
    _decode_internal,
)


def _load_details_with_usd() -> tuple[list[DetailResult], dict[str, Evidence]]:
    mock_data = json.loads(MOCK_EXAMPLES_PATH.read_text(encoding="utf-8"))
    raw_details = mock_data["compare_response"]["companies"] + [
        mock_data["detail_missing_response"]
    ]
    details = [_decode_internal(DetailResult, item) for item in raw_details]
    base = details[0]
    usd_company = replace(
        base.company,
        corp_code="00000099",
        stock_code="000099",
        corp_name="외화기업",
        currency="USD",
    )
    usd_accounts = tuple(
        replace(v, unit="USD") if v.unit == "KRW" else v for v in base.accounts
    )
    usd_series = tuple(
        replace(
            s,
            corp_code="00000099",
            points=tuple(
                replace(p, unit="USD") if p.unit == "KRW" else p for p in s.points
            ),
        )
        for s in base.series
    )
    details.append(
        DetailResult(
            company=usd_company,
            accounts=usd_accounts,
            metrics=base.metrics,
            series=usd_series,
            warnings=base.warnings,
        )
    )
    evidence = {
        eid: _decode_internal(Evidence, ev)
        for eid, ev in mock_data["evidence_by_id"].items()
    }
    return details, evidence


def test_health_ready_and_unready(
    client: TestClient, unready_client: TestClient
) -> None:
    """준비 완료 시 /health 200, 미준비 시 503 ErrorResponse envelope를 반환한다."""
    ok = client.get("/health")
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ready"
    assert len(body["dataset_hash"]) == 64

    unready = unready_client.get("/health")
    assert unready.status_code == 503
    err = unready.json()["error"]
    assert err["code"] == "DATA_NOT_READY"
    assert err["request_id"]
    assert err["details"] == {}


def test_all_seven_apis_return_503_when_unready(unready_client: TestClient) -> None:
    """미준비 상태에서 7개 API 모두 503 DATA_NOT_READY를 반환한다."""
    responses = [
        unready_client.get("/health"),
        unready_client.post("/api/v1/companies/search", json={}),
        unready_client.get("/api/v1/companies/00000001"),
        unready_client.get("/api/v1/evidence/mock-00000001-operating_income-current"),
        unready_client.post(
            "/api/v1/compare", json={"corp_codes": ["00000001", "00000002"]}
        ),
        unready_client.post("/api/v1/analyze", json={"corp_codes": ["00000001"]}),
        unready_client.post("/api/v1/agent/query", json={"question": "기업 찾아줘"}),
    ]
    for res in responses:
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "DATA_NOT_READY"


def test_search_initial_empty_body_and_strict_422(client: TestClient) -> None:
    """POST {} 초기 목록은 KRW·당기·20개 기본값과 경고를 반환하고 비정상 입력은 422를 반환한다."""
    res = client.post("/api/v1/companies/search", json={})
    assert res.status_code == 200
    data = res.json()
    assert data["applied"]["currency"] == "KRW"
    assert data["applied"]["period"] == "current"
    assert data["applied"]["page"] == 1
    assert data["applied"]["page_size"] == 20
    assert "UNIT_SCALE_UNVERIFIED" in data["warnings"]
    assert len(data["medians"]) == 6
    assert {m["key"] for m in data["medians"]} == set(METRIC_KEYS)
    assert all(
        0 <= m["count"] <= data["total"] and (m["value"] is None) == (m["count"] == 0)
        for m in data["medians"]
    )

    assert client.post("/api/v1/companies/search", json={"currency": "EUR"}).status_code == 422
    assert client.post("/api/v1/companies/search", json={"unknown_key": 123}).status_code == 422
    assert client.post("/api/v1/companies/search", json={"page": "1"}).status_code == 422


def test_detail_and_evidence_endpoints_status_codes(client: TestClient) -> None:
    """상세·근거 조회 시 정상 200, 형식 오류 422, 미존재 404를 구분해 반환한다."""
    assert client.get("/api/v1/companies/00000001").status_code == 200
    assert client.get("/api/v1/companies/123").status_code == 422
    not_found = client.get("/api/v1/companies/99999999")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "COMPANY_NOT_FOUND"

    assert (
        client.get("/api/v1/evidence/mock-00000001-operating_income-current").status_code
        == 200
    )
    assert client.get("/api/v1/evidence/bad!").status_code == 422
    ev_404 = client.get("/api/v1/evidence/missing-id")
    assert ev_404.status_code == 404
    assert ev_404.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"


def test_compare_and_analyze_409_incompatible_basis_and_404() -> None:
    """비교·분석 시 통화 불일치는 409 INCOMPATIBLE_BASIS, 미존재 기업은 404를 반환한다."""
    details, _ = _load_details_with_usd()
    app = create_app(run_startup=False)
    app.dependency_overrides[get_ready_state] = lambda: ReadyState("0" * 64, len(details))
    app.dependency_overrides[get_finance_service] = lambda: FakeFinanceService(details)
    app.dependency_overrides[get_generator] = lambda: FakeReportGenerator()

    with TestClient(app) as c:
        cmp_409 = c.post(
            "/api/v1/compare", json={"corp_codes": ["00000001", "00000099"]}
        )
        assert cmp_409.status_code == 409
        assert cmp_409.json()["error"]["code"] == "INCOMPATIBLE_BASIS"

        an_409 = c.post(
            "/api/v1/analyze", json={"corp_codes": ["00000001", "00000099"]}
        )
        assert an_409.status_code == 409
        assert an_409.json()["error"]["code"] == "INCOMPATIBLE_BASIS"

        assert (
            c.post(
                "/api/v1/compare", json={"corp_codes": ["00000001", "99999999"]}
            ).status_code
            == 404
        )
        assert (
            c.post("/api/v1/analyze", json={"corp_codes": ["99999999"]}).status_code == 404
        )


def test_agent_and_500_internal_error_handling(client: TestClient) -> None:
    """Agent 200/422 및 예기치 않은 서버 오류 500 공통 ErrorResponse를 확인한다."""
    ag_ok = client.post("/api/v1/agent/query", json={"question": "연결 기업만"})
    assert ag_ok.status_code == 200
    assert ag_ok.json()["status"] == "OK"

    assert client.post("/api/v1/agent/query", json={"question": "   "}).status_code == 422
    assert (
        client.post("/api/v1/agent/query", json={"question": "가" * 1001}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/agent/query", json={"question": "테스트", "context": None}
        ).status_code
        == 422
    )
    valid_search = {
        "query": "",
        "currency": "KRW",
        "fs_div": None,
        "filters": [],
        "trends": [],
        "sort": {"key": "revenue", "direction": "desc"},
    }
    for bad_ctx in (
        {"corp_codes": [], "last_intent": "SEARCH", "last_period": None},
        {"corp_codes": [], "last_intent": "SEARCH", "last_period": "current", "last_search": None},
        {"corp_codes": [], "last_intent": "SEARCH", "last_search": valid_search},
        {
            "corp_codes": [],
            "last_intent": "SEARCH",
            "last_period": "current",
            "last_search": {**valid_search, "page": 1},
        },
    ):
        res_422 = client.post(
            "/api/v1/agent/query", json={"question": "테스트", "context": bad_ctx}
        )
        assert res_422.status_code == 422
        assert res_422.json()["error"]["code"] == "VALIDATION_ERROR"

    legacy_ok = client.post(
        "/api/v1/agent/query",
        json={
            "question": "그럼 부채비율은?",
            "context": {"corp_codes": ["00000001"], "last_intent": "DETAIL"},
        },
    )
    assert legacy_ok.status_code == 200

    class BrokenFinance(FakeFinanceService):
        def detail(self, corp_code: str) -> DetailResult:
            raise RuntimeError("secret-db-stack")

    app = create_app(run_startup=False)
    app.dependency_overrides[get_ready_state] = lambda: ReadyState("0" * 64, 1)
    app.dependency_overrides[get_finance_service] = lambda: BrokenFinance([])
    with TestClient(app, raise_server_exceptions=False) as err_client:
        r_500 = err_client.get("/api/v1/companies/00000001")
        assert r_500.status_code == 500
        err_body = r_500.json()["error"]
        assert err_body["code"] == "INTERNAL_ERROR"
        assert "secret-db-stack" not in r_500.text


def test_cors_allows_configured_frontend_origin_only(client: TestClient) -> None:
    """설정된 프론트엔드 출처만 CORS 허용하고 비허용 출처는 차단한다."""
    ok = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert ok.status_code == 200
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.get("/health", headers={"Origin": "http://evil.example"})
    assert blocked.headers.get("access-control-allow-origin") is None


@pytest.mark.parametrize("bad_key", ["", "   ", "\t\n"])
def test_lifespan_aborts_startup_when_krx_key_missing_or_blank(bad_key: str) -> None:
    """v7.4: KRX_API_KEY 미설정·공백 시 503이 아닌 ConfigurationError로 기동을 중단한다."""
    settings = Settings(_env_file=None, krx_api_key=bad_key)
    app = create_app(settings=settings, run_startup=True)
    with pytest.raises(ConfigurationError), TestClient(app):
        pass


def test_lifespan_ready_without_llm_key_and_with_valid_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """v7.4: KRX 키가 있고 스냅샷이 정상이면 LLM 키 없이도 기동·7 API 200 동작한다."""
    details, evidence = _load_details_with_usd()
    repo = FakeRepository(details, evidence)
    repo.dataset_hash = "a" * 64  # type: ignore[attr-defined]
    repo.company_count = len(details)  # type: ignore[attr-defined]

    monkeypatch.setattr("app.main.prepare_repository", lambda _root, _key: repo)
    settings = Settings(
        _env_file=None,
        krx_api_key="valid-krx-key",
        llm_api_key="",
        llm_model="",
    )
    app = create_app(settings=settings, run_startup=True)
    with TestClient(app) as c:
        assert app.state.startup_error is None
        h = c.get("/health")
        assert h.status_code == 200
        assert h.json() == {
            "status": "ready",
            "dataset_hash": "a" * 64,
            "company_count": len(details),
        }
        assert c.post("/api/v1/companies/search", json={}).status_code == 200
        an = c.post("/api/v1/analyze", json={"corp_codes": ["00000001"]})
        assert an.status_code == 200
        assert an.json()["mode"] == "fallback"
        assert c.post("/api/v1/agent/query", json={"question": "연결 기업만"}).status_code == 200


def test_lifespan_invalid_db_records_startup_error_and_returns_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """v7.4: 무효 DB/스냅샷(DataNotReadyError) 시 startup_error 보관 및 503 반환."""

    def _fail_prepare(_root, _key):
        raise DataNotReadyError("internal-db-corrupted")

    monkeypatch.setattr("app.main.prepare_repository", _fail_prepare)
    settings = Settings(_env_file=None, krx_api_key="valid-krx-key")
    app = create_app(settings=settings, run_startup=True)
    with TestClient(app) as c:
        assert isinstance(app.state.startup_error, DataNotReadyError)
        h = c.get("/health")
        assert h.status_code == 503
        assert h.json()["error"]["code"] == "DATA_NOT_READY"
        assert "internal-db-corrupted" not in h.text
        assert c.post("/api/v1/companies/search", json={}).status_code == 503
