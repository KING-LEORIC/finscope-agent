"""독립 변이 시험: 기존 응답을 손상하여 구조 및 의미 검증이 거부하는지 확인."""

import json
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator
from semantic_rules import check_semantics

root = Path(__file__).parent
api = json.loads((root / "api_contract.json").read_text(encoding="utf-8"))
m = json.loads((root / "mock_examples.json").read_text(encoding="utf-8"))


def schema(name):
    return Draft202012Validator(
        {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "components": api["components"],
            "$ref": f"#/components/schemas/{name}",
        }
    )


def check(name, model, value, layer="schema"):
    v = schema(model)
    if layer == "schema":
        rejected = not v.is_valid(value)
    else:
        assert v.is_valid(value), name + " must reach semantics"
        try:
            check_semantics(model, value)
        except ValueError:
            rejected = True
        else:
            rejected = False
    assert rejected, name
    print("PASS", layer, name)


def mutate(model, key, fn, name, layer="schema"):
    r = deepcopy(m[key])
    fn(r)
    check(name, model, r, layer)


mutate(
    "AgentResponse",
    "agent_response",
    lambda r: r.update(search=None),
    "agent primary null",
)
mutate(
    "AgentResponse",
    "agent_response",
    lambda r: r.update(detail=m["detail_response"]),
    "agent forbidden panel",
)
mutate(
    "AgentResponse",
    "agent_clarification_response",
    lambda r: r.update(detail=m["detail_response"]),
    "clarification payload",
)
mutate(
    "AnalysisResult",
    "analysis_unavailable_response",
    lambda r: r.update(sections=m["analysis_response"]["sections"]),
    "unavailable sections",
)
check(
    "contradictory trend",
    "SearchRequest",
    {
        "trends": [
            {"key": "revenue", "direction": "increasing"},
            {"key": "revenue", "direction": "decreasing"},
        ]
    },
)
mutate(
    "DetailResult",
    "detail_response",
    lambda r: r["accounts"].__setitem__(1, r["accounts"][0]),
    "duplicate account slot",
)
mutate(
    "DetailResult",
    "detail_response",
    lambda r: r["metrics"].__setitem__(1, r["metrics"][0]),
    "duplicate metric slot",
)
check("corp code newline", "CorpCode", "00126380\n")
check("decimal newline", "DecimalString", "1.2\n")
check("evidence newline", "EvidenceId", "e1\n")
check("decimal exponent", "DecimalString", "1e3")
mutate(
    "SearchResult",
    "search_response",
    lambda r: r.update(page=2),
    "search applied page",
    "semantic",
)
mutate(
    "DetailResult",
    "detail_response",
    lambda r: r["series"][0].update(corp_code="99999999"),
    "detail series identity",
    "semantic",
)
mutate(
    "DetailResult",
    "detail_response",
    lambda r: r["series"][0]["points"].reverse(),
    "series period order",
    "semantic",
)
mutate(
    "CompareResult",
    "compare_response",
    lambda r: r["differences"][0].update(target_corp_code="99999999"),
    "compare difference identity",
    "semantic",
)
mutate(
    "AgentResponse",
    "agent_analyze_response",
    lambda r: r["analysis"].update(corp_codes=["99999999"]),
    "analysis wrong company",
    "semantic",
)
mutate(
    "SearchResult",
    "search_response",
    lambda r: r["averages"][0].update(count=r["total"] + 1),
    "invalid average count",
    "semantic",
)
print("PASS: 17 negative mutations (11 schema + 6 semantic); not live API tests.")
