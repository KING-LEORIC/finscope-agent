# 계약 파일 로드 및 OpenAPI 3.1 / JSON Schema 2020-12 검증 목적
import importlib.util
import json
from pathlib import Path

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, RefResolver

"""
FastAPI 자동 생성 /openapi.json, 46개 응답 픽스처 및 실제 TestClient 응답을 v7.3 api_contract.json과 대조 검증하는 테스트
"""

ROOT_DIR = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = ROOT_DIR / "docs" / "contracts"
API_CONTRACT = json.loads(
    (CONTRACTS_DIR / "api_contract.json").read_text(encoding="utf-8")
)
SCENARIOS = json.loads(
    (CONTRACTS_DIR / "response_scenarios.json").read_text(encoding="utf-8")
)["scenarios"]

# docs/contracts/semantic_rules.py 동적 로드로 계약 원본과 동일한 의미 검증 수행
_spec = importlib.util.spec_from_file_location(
    "docs_semantic_rules", CONTRACTS_DIR / "semantic_rules.py"
)
assert _spec and _spec.loader
_semantic_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_semantic_mod)
check_semantics = _semantic_mod.check_semantics


def _validate_schema(model_name: str, payload: object) -> None:
    """api_contract.json의 특정 스키마($ref)로 Draft 2020-12 구조 검증 수행"""
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "components": API_CONTRACT["components"],
        "$ref": f"#/components/schemas/{model_name}",
    }
    resolver = RefResolver.from_schema(schema)
    Draft202012Validator(schema, resolver=resolver).validate(payload)


def test_fastapi_openapi_contains_all_contract_paths_and_methods(
    client: TestClient,
) -> None:
    """FastAPI /openapi.json이 api_contract.json의 7개 경로와 HTTP 메서드를 빠짐없이 제공하는지 확인한다."""
    spec_res = client.get("/openapi.json")
    assert spec_res.status_code == 200
    live_paths = spec_res.json()["paths"]

    for path, methods in API_CONTRACT["paths"].items():
        assert path in live_paths, f"누락된 경로: {path}"
        for method in methods:
            assert method in live_paths[path], f"누락된 메서드: {method.upper()} {path}"


def test_all_46_response_fixtures_match_contract_and_semantics() -> None:
    """docs/contracts/responses/*.json 46개 전체가 v7.3 스키마 및 업무 의미 규칙을 통과한다."""
    responses_dir = CONTRACTS_DIR / "responses"
    model_by_path = {
        "/health": "HealthResult",
        "/api/v1/companies/search": "SearchResult",
        "/api/v1/companies/{corp_code}": "DetailResult",
        "/api/v1/evidence/{evidence_id}": "Evidence",
        "/api/v1/compare": "CompareResult",
        "/api/v1/analyze": "AnalysisResult",
        "/api/v1/agent/query": "AgentResponse",
    }

    for sc in SCENARIOS:
        body = json.loads(
            (responses_dir / Path(sc["response_file"]).name).read_text(encoding="utf-8")
        )
        model = (
            model_by_path[sc["path_template"]]
            if sc["http_status"] == 200
            else "ErrorResponse"
        )
        _validate_schema(model, body)
        if sc["http_status"] == 200:
            check_semantics(model, body)


def test_live_client_responses_conform_to_api_contract(client: TestClient) -> None:
    """실제 TestClient가 반환하는 JSON 응답이 api_contract.json 구조 및 의미 검증을 통과한다."""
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
    ]
    for model, res in checks:
        assert res.status_code == 200
        data = res.json()
        _validate_schema(model, data)
        check_semantics(model, data)


def test_request_rejects_exponent_decimal_and_newline_corp_code(
    client: TestClient,
) -> None:
    """지수 표기 Decimal('1e5') 및 개행 포함 기업코드 요청을 422 ErrorResponse로 거부한다."""
    bad_decimal = client.post(
        "/api/v1/companies/search",
        json={"filters": [{"key": "operating_margin", "op": "gte", "value": "1e5"}]},
    )
    assert bad_decimal.status_code == 422
    _validate_schema("ErrorResponse", bad_decimal.json())

    bad_corp = client.post(
        "/api/v1/compare", json={"corp_codes": ["00000001\n", "00000002"]}
    )
    assert bad_corp.status_code == 422
    _validate_schema("ErrorResponse", bad_corp.json())


"""
FastAPI 런타임 명세, 46개 계약 픽스처 및 부정 입력 거부가 v7.3 OpenAPI 계약서와 일치하는지 교차 검증하는 테스트
"""
