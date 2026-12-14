"""OpenAPI /openapi.json, 46개 fixture, 32개 변이, 외화 계약 및 Decimal 직렬화 검증."""

import json
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from jsonschema import ValidationError as JsonSchemaValidationError
from pydantic import ValidationError

from app.core import schemas
from app.core.errors import InternalDomainError
from app.core.internal_models import DetailResult, Median
from app.core.semantic_rules import METRIC_KEYS, check_semantics
from app.finance.screening import build_index as build_screen_index
from app.finance.screening import search as run_screen_search
from tests.conftest import MOCK_EXAMPLES_PATH, _decode_internal

ROOT_DIR = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = ROOT_DIR / "docs" / "contracts"
API_CONTRACT = json.loads(
    (CONTRACTS_DIR / "api_contract.json").read_text(encoding="utf-8")
)
SCENARIOS = json.loads(
    (CONTRACTS_DIR / "response_scenarios.json").read_text(encoding="utf-8")
)["scenarios"]
MOCK_EXAMPLES = json.loads(MOCK_EXAMPLES_PATH.read_text(encoding="utf-8"))
CURRENCY_EXAMPLES = json.loads(
    (CONTRACTS_DIR / "currency_examples.json").read_text(encoding="utf-8")
)

MODEL_BY_PATH = {
    "/health": "HealthResult",
    "/api/v1/companies/search": "SearchResult",
    "/api/v1/companies/{corp_code}": "DetailResult",
    "/api/v1/evidence/{evidence_id}": "Evidence",
    "/api/v1/compare": "CompareResult",
    "/api/v1/analyze": "AnalysisResult",
    "/api/v1/agent/query": "AgentResponse",
}


def _validate_schema(model_name: str, payload: object) -> None:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "components": API_CONTRACT["components"],
        "$ref": f"#/components/schemas/{model_name}",
    }
    Draft202012Validator(schema).validate(payload)


@pytest.mark.parametrize("direction", ["any_decrease", "no_decrease"])
def test_search_and_agent_contract_accept_counted_decline_trends(direction):
    trend = {"key": "operating_income", "direction": direction}
    payload = {"trends": [trend]}
    _validate_schema("SearchRequest", payload)
    assert schemas.SearchRequest.model_validate(payload).to_internal()["trends"] == [trend]

    response = deepcopy(MOCK_EXAMPLES["agent_response"])
    response["search"]["applied"]["trends"] = [trend]
    _validate_schema("AgentResponse", response)
    assert schemas.SearchResult.model_validate(response["search"]).applied.trends[0].direction == direction


def test_fastapi_openapi_matches_contract_paths_operations_and_422_schema(
    client: TestClient,
) -> None:
    """FastAPI /openapi.json이 7개 경로·operationId·상태코드 및 422 ErrorResponse를 일치시킨다."""
    spec_res = client.get("/openapi.json")
    assert spec_res.status_code == 200
    spec = spec_res.json()
    live_paths = spec["paths"]

    for path, methods in API_CONTRACT["paths"].items():
        assert path in live_paths, f"누락된 경로: {path}"
        for method, contract_op in methods.items():
            assert method in live_paths[path], f"누락된 메서드: {method.upper()} {path}"
            live_op = live_paths[path][method]
            assert live_op["operationId"] == contract_op["operationId"]
            for status_code in contract_op["responses"]:
                assert status_code in live_op["responses"]
            if "422" in live_op["responses"]:
                ref = live_op["responses"]["422"]["content"]["application/json"]["schema"]
                assert ref == {"$ref": "#/components/schemas/ErrorResponse"}

    live_schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in live_schemas
    assert "ValidationError" not in live_schemas


def test_all_48_response_fixtures_match_contract_and_semantics() -> None:
    """docs/contracts/responses/*.json 48개 전체가 스키마 및 의미 규칙을 통과한다."""
    assert len(SCENARIOS) == 48
    responses_dir = CONTRACTS_DIR / "responses"
    for sc in SCENARIOS:
        body = json.loads(
            (responses_dir / Path(sc["response_file"]).name).read_text(encoding="utf-8")
        )
        model = (
            MODEL_BY_PATH[sc["path_template"]]
            if sc["http_status"] == 200
            else "ErrorResponse"
        )
        _validate_schema(model, body)
        if sc["http_status"] == 200:
            check_semantics(model, body)


def test_32_negative_mutations_rejected(client: TestClient) -> None:
    """validate_negative.py의 32개 변이(구조 16 + 의미 16)가 계약 및 Pydantic/HTTP에서 거부된다."""
    # 1) 구조 변이: 요청 422 및 스키마 거부
    with pytest.raises(JsonSchemaValidationError):
        _validate_schema(
            "SearchRequest",
            {
                "trends": [
                    {"key": "revenue", "direction": "increasing"},
                    {"key": "revenue", "direction": "decreasing"},
                ]
            },
        )
    assert (
        client.post(
            "/api/v1/companies/search",
            json={
                "trends": [
                    {"key": "revenue", "direction": "increasing"},
                    {"key": "revenue", "direction": "decreasing"},
                ]
            },
        ).status_code
        == 422
    )
    assert client.get("/api/v1/companies/00126380%0A").status_code == 422
    assert (
        client.post(
            "/api/v1/companies/search",
            json={"filters": [{"key": "operating_margin", "op": "gte", "value": "1e3"}]},
        ).status_code
        == 422
    )
    for bad_curr in ("EUR", "krw", " ", " USD", "JPY "):
        assert (
            client.post(
                "/api/v1/companies/search", json={"currency": bad_curr}
            ).status_code
            == 422
        )

    # 2) 응답 구조·의미 변이: Pydantic 모델 검증 거부 (런타임에서는 500 INTERNAL_ERROR)
    bad_agent = deepcopy(MOCK_EXAMPLES["agent_response"])
    bad_agent["search"] = None
    with pytest.raises(ValidationError):
        schemas.AgentResponse.model_validate(bad_agent)

    bad_page = deepcopy(MOCK_EXAMPLES["search_response"])
    bad_page["page"] = 2
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(bad_page)

    bad_series = deepcopy(MOCK_EXAMPLES["search_response"])
    bad_series["rows"][0]["series"][0]["points"][0]["unit"] = "USD"
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(bad_series)

    for model_cls, key in (
        (schemas.SearchResult, "search_response"),
        (schemas.DetailResult, "detail_response"),
        (schemas.CompareResult, "compare_response"),
        (schemas.AnalysisResult, "analysis_response"),
        (schemas.AgentResponse, "agent_response"),
    ):
        mutated = deepcopy(MOCK_EXAMPLES[key])
        mutated["warnings"].remove("UNIT_SCALE_UNVERIFIED")
        with pytest.raises(ValidationError):
            model_cls.model_validate(mutated)


def test_v72_currency_examples_contract() -> None:
    """v7.2 외화(USD/CNY/JPY) 검색·상세·근거·동일 통화 비교 계약을 검증한다."""
    for currency, case in CURRENCY_EXAMPLES["cases"].items():
        _validate_schema("SearchRequest", case["search_request"])
        _validate_schema("SearchResult", case["search_response"])
        check_semantics("SearchResult", case["search_response"])
        for detail in case["details"]:
            _validate_schema("DetailResult", detail)
            check_semantics("DetailResult", detail)
            assert detail["company"]["currency"] == currency
        for ev in case["evidence_by_id"].values():
            _validate_schema("Evidence", ev)
            assert ev["company"]["currency"] == currency
        if "compare_response" in case:
            _validate_schema("CompareRequest", case["compare_request"])
            _validate_schema("CompareResult", case["compare_response"])
            check_semantics("CompareResult", case["compare_response"])


def test_internal_decimal_serialization_and_missing_warning_raises_500() -> None:
    """Decimal → 문자열 직렬화(정밀도·음의 0 정규화) 및 UNIT_SCALE_UNVERIFIED 누락 시 500 변환."""
    assert schemas.format_amount(Decimal("-0")) == "0"
    assert schemas.format_amount(Decimal("1234500.50")) == "1234500.50"
    assert schemas.format_ratio(Decimal("13.075")) == "13.08"
    assert schemas.format_ratio(Decimal("-0.001")) == "0.00"

    raw_detail = MOCK_EXAMPLES["detail_response"]
    internal_detail = _decode_internal(DetailResult, raw_detail)
    wire_detail = schemas.to_wire_detail_result(internal_detail)
    assert "UNIT_SCALE_UNVERIFIED" in wire_detail.warnings

    broken_detail = replace(internal_detail, warnings=())
    with pytest.raises(InternalDomainError) as exc_info:
        schemas.to_wire_detail_result(broken_detail)
    assert exc_info.value.status_code == 500
    assert exc_info.value.code == "INTERNAL_ERROR"


def test_live_client_7_apis_conform_to_api_contract(client: TestClient) -> None:
    """실제 TestClient의 7개 API 200 응답 전체가 api_contract.json 및 의미 검증을 통과한다."""
    checks = [
        ("HealthResult", client.get("/health")),
        ("SearchResult", client.post("/api/v1/companies/search", json={})),
        ("DetailResult", client.get("/api/v1/companies/00000001")),
        (
            "Evidence",
            client.get("/api/v1/evidence/mock-00000001-operating_income-current"),
        ),
        (
            "CompareResult",
            client.post(
                "/api/v1/compare",
                json={"corp_codes": ["00000001", "00000002"], "period": "current"},
            ),
        ),
        (
            "AnalysisResult",
            client.post(
                "/api/v1/analyze",
                json={"corp_codes": ["00000001"], "period": "current"},
            ),
        ),
        (
            "AgentResponse",
            client.post(
                "/api/v1/agent/query",
                json={"question": "연결 기업만"},
            ),
        ),
    ]
    for model, res in checks:
        assert res.status_code == 200, (model, res.text)
        data = res.json()
        _validate_schema(model, data)
        check_semantics(model, data)
        if model == "SearchResult":
            assert len(data["medians"]) == 6
        elif model == "AgentResponse" and data["search"] is not None:
            assert len(data["search"]["medians"]) == 6


def test_v8_context_negative_mutations_and_serialization(client: TestClient) -> None:
    """v8.0 Context 부정 변이 6종 422 거부, 구버전 호환, 미설정 키 생략 및 stale search 차단을 검증한다."""
    base_ctx = deepcopy(MOCK_EXAMPLES["agent_response"]["context"])
    mutations = [
        ("null period", lambda x: x.update(last_period=None)),
        ("null search", lambda x: x.update(last_search=None)),
        ("invalid period", lambda x: x.update(last_period="2025")),
        ("search without period", lambda x: x.pop("last_period")),
        ("missing filter field", lambda x: x["last_search"].pop("filters")),
        ("pagination in context", lambda x: x["last_search"].update(page=1)),
    ]
    for label, fn in mutations:
        mutated = deepcopy(base_ctx)
        fn(mutated)
        with pytest.raises(JsonSchemaValidationError):
            _validate_schema("Context", mutated)
        with pytest.raises(ValidationError):
            schemas.Context.model_validate(mutated)
        res = client.post(
            "/api/v1/agent/query",
            json={"question": "부채비율 50% 이하", "context": mutated},
        )
        assert res.status_code == 422, f"{label} must return 422"

    # 구버전 Context(last_period/last_search 생략)는 200 정상 허용
    legacy_res = client.post(
        "/api/v1/agent/query",
        json={
            "question": "그럼 부채비율은?",
            "context": {"corp_codes": ["00000001"], "last_intent": "DETAIL"},
        },
    )
    assert legacy_res.status_code == 200
    body = legacy_res.json()
    assert "last_search" not in body["context"]
    assert body["context"]["last_period"] == "current"
    assert body["search"] is None and body["comparison"] is None

    # 비-SEARCH 응답에 stale last_search가 포함되면 의미 검증이 차단한다.
    stale_detail = deepcopy(MOCK_EXAMPLES["agent_detail_response"])
    stale_detail["context"]["last_search"] = deepcopy(base_ctx["last_search"])
    with pytest.raises(ValidationError):
        schemas.AgentResponse.model_validate(stale_detail)


def test_search_result_medians_serialization_omission_and_negative_mutations() -> None:
    """SearchResult.medians 직렬화(ROUND_HALF_UP·-0.00 정규화), 미설정 키 생략 및 부정 변이 차단을 검증한다."""
    assert schemas.to_wire_median(Median("operating_margin", Decimal("13.075"), 2)).value == "13.08"
    assert schemas.to_wire_median(Median("operating_margin", Decimal("-0.001"), 1)).value == "0.00"
    assert schemas.to_wire_median(Median("roe", None, 0)).value is None

    # v8.1 mock_examples["search_response"]는 medians를 포함하며 계약·직렬화를 통과한다.
    v81_search = deepcopy(MOCK_EXAMPLES["search_response"])
    assert "medians" in v81_search
    _validate_schema("SearchResult", v81_search)
    wire_v81 = schemas.SearchResult.model_validate(v81_search)
    assert [m["key"] for m in wire_v81.model_dump(mode="json")["medians"]] == list(METRIC_KEYS)

    # 구버전(medians 생략) 응답도 하위 호환으로 유효하며, 직렬화 시 키 자체를 생략한다.
    legacy_search = deepcopy(MOCK_EXAMPLES["search_response"])
    legacy_search.pop("medians", None)
    assert "medians" not in legacy_search
    _validate_schema("SearchResult", legacy_search)
    wire_legacy = schemas.SearchResult.model_validate(legacy_search)
    assert "medians" not in wire_legacy.model_dump(mode="json")

    # 1) 명시적 null 차단
    null_medians = deepcopy(legacy_search)
    null_medians["medians"] = None
    with pytest.raises(JsonSchemaValidationError):
        _validate_schema("SearchResult", null_medians)
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(null_medians)

    # 2) 지표 키 누락·중복 차단
    dup_medians = deepcopy(legacy_search)
    dup_medians["medians"] = deepcopy(legacy_search["averages"])
    dup_medians["medians"][-1]["key"] = "operating_margin"
    with pytest.raises(JsonSchemaValidationError):
        _validate_schema("SearchResult", dup_medians)
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(dup_medians)

    # 3) count > total 및 (value is None) != (count == 0) 모순 차단
    bad_count = deepcopy(legacy_search)
    bad_count["medians"] = deepcopy(legacy_search["averages"])
    bad_count["medians"][0]["count"] = bad_count["total"] + 1
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(bad_count)
    with pytest.raises(ValueError):
        check_semantics("SearchResult", bad_count)

    bad_null_pair = deepcopy(legacy_search)
    bad_null_pair["medians"] = deepcopy(legacy_search["averages"])
    bad_null_pair["medians"][0]["value"] = None
    bad_null_pair["medians"][0]["count"] = 1
    with pytest.raises(ValidationError):
        schemas.SearchResult.model_validate(bad_null_pair)


def test_screening_to_wire_search_result_medians_integration(fake_repository) -> None:
    """실제 screening.py 계산 결과가 schemas.to_wire_search_result() 및 계약 검증을 통과한다."""
    index = build_screen_index(fake_repository)
    internal_res = run_screen_search(index, schemas.SearchRequest().to_internal())
    wire_res = schemas.to_wire_search_result(internal_res)
    payload = wire_res.model_dump(mode="json")

    _validate_schema("SearchResult", payload)
    check_semantics("SearchResult", payload)
    assert [m["key"] for m in payload["medians"]] == list(METRIC_KEYS)

    # 0건 검색에서도 6개 medians(value=None, count=0)가 계약을 통과해야 한다.
    empty_internal = run_screen_search(index, schemas.SearchRequest(currency="JPY").to_internal())
    empty_payload = schemas.to_wire_search_result(empty_internal).model_dump(mode="json")
    _validate_schema("SearchResult", empty_payload)
    check_semantics("SearchResult", empty_payload)
    assert all(m["value"] is None and m["count"] == 0 for m in empty_payload["medians"])
