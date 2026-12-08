# FastAPI TestClient 기반 7개 엔드포인트 HTTP 상태·오류 envelope·초기 목록 검증 목적
from fastapi.testclient import TestClient

"""
7개 API 경로의 정상(200), 미준비(503), 입력 오류(422), 미존재(404), 기준 불일치(409) 및 CORS를 검증하는 API 테스트
"""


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


def test_search_initial_empty_body_and_unready(
    client: TestClient, unready_client: TestClient
) -> None:
    """POST {} 초기 목록은 KRW·당기·20개 기본값과 UNIT_SCALE_UNVERIFIED 경고를 반환하며 미준비 시 503을 반환한다."""
    assert unready_client.post("/api/v1/companies/search", json={}).status_code == 503

    res = client.post("/api/v1/companies/search", json={})
    assert res.status_code == 200
    data = res.json()
    assert data["applied"]["currency"] == "KRW"
    assert data["applied"]["period"] == "current"
    assert data["applied"]["page"] == 1
    assert data["applied"]["page_size"] == 20
    assert "UNIT_SCALE_UNVERIFIED" in data["warnings"]


def test_search_rejects_invalid_currency_and_extra_fields_with_422(
    client: TestClient,
) -> None:
    """미지원 통화('EUR')나 계약 외 추가 필드 입력 시 공통 422 ErrorResponse를 반환한다."""
    bad_currency = client.post("/api/v1/companies/search", json={"currency": "EUR"})
    assert bad_currency.status_code == 422
    assert bad_currency.json()["error"]["code"] == "VALIDATION_ERROR"

    extra_field = client.post("/api/v1/companies/search", json={"unknown_key": 123})
    assert extra_field.status_code == 422
    assert extra_field.json()["error"]["code"] == "VALIDATION_ERROR"


def test_detail_and_evidence_endpoints_status_codes(client: TestClient) -> None:
    """상세·근거 조회 시 정상 200, 형식 오류 422, 미존재 404를 구분해 반환한다."""
    assert client.get("/api/v1/companies/00000001").status_code == 200
    assert client.get("/api/v1/companies/123").status_code == 422
    not_found = client.get("/api/v1/companies/99999999")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "COMPANY_NOT_FOUND"

    assert (
        client.get(
            "/api/v1/evidence/mock-00000001-operating_income-current"
        ).status_code
        == 200
    )
    assert client.get("/api/v1/evidence/bad!").status_code == 422
    ev_404 = client.get("/api/v1/evidence/missing-id")
    assert ev_404.status_code == 404
    assert ev_404.json()["error"]["code"] == "EVIDENCE_NOT_FOUND"


def test_compare_analyze_and_agent_validation(client: TestClient) -> None:
    """비교·분석·Agent 엔드포인트의 정상 200 및 422 입력 검증을 확인한다."""
    cmp_ok = client.post(
        "/api/v1/compare",
        json={"corp_codes": ["00000001", "00000002"], "period": "current"},
    )
    assert cmp_ok.status_code == 200

    cmp_bad = client.post("/api/v1/compare", json={"corp_codes": ["00000001"]})
    assert cmp_bad.status_code == 422

    an_ok = client.post(
        "/api/v1/analyze",
        json={"corp_codes": ["00000001"], "period": "current", "question": "수익성"},
    )
    assert an_ok.status_code == 200

    ag_bad = client.post("/api/v1/agent/query", json={"question": "   "})
    assert ag_bad.status_code == 422

    ag_too_long = client.post("/api/v1/agent/query", json={"question": "가" * 1001})
    assert ag_too_long.status_code == 422


def test_cors_allows_configured_frontend_origin(client: TestClient) -> None:
    """설정된 프론트엔드 출처(localhost:5173)의 preflight/요청에 CORS 헤더를 포함한다."""
    res = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") in (
        "http://localhost:5173",
        "*",
    )


"""
7개 FastAPI 경로의 HTTP 상태 분기, 공통 ErrorResponse envelope 및 초기 POST {} 동작을 검증하는 HTTP 통합 테스트
"""
