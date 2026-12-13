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
# v7.2: 팀원 기존 17개 사례 유지. 통화와 표본 검증 경고를 추가.
for currency in ("EUR", "krw", " ", " USD", "JPY "):
    check(f"invalid currency {currency!r}", "SearchRequest", {"currency": currency})

mutate(
    "SearchResult", "search_response",
    lambda r: r["rows"][0]["series"][0]["points"][0].update(unit="USD"),
    "search historical series currency", "semantic",
)
mutate(
    "SearchResult", "search_response", lambda r: r["applied"].update(currency="USD"),
    "search applied currency", "semantic",
)
mutate(
    "DetailResult", "detail_response", lambda r: r["accounts"][0].update(unit="USD"),
    "detail account currency", "semantic",
)
mutate(
    "CompareResult", "compare_response", lambda r: r["differences"][0].update(unit="USD"),
    "comparison delta currency", "semantic",
)
mixed = deepcopy(m["compare_response"])
# 두 기업의 내부 단위 및 차트는 각각 정상인 상태에서 비교 기준만 다르게 한다.
second = mixed["companies"][1]
second["company"]["currency"] = "USD"
for value in second["accounts"]:
    value["unit"] = "USD"
for series in second["series"]:
    for value in series["points"]:
        if value["unit"] == "KRW":
            value["unit"] = "USD"
check("mixed compare basis", "CompareResult", mixed, "semantic")
for model, key in (
    ("SearchResult", "search_response"), ("DetailResult", "detail_response"),
    ("CompareResult", "compare_response"), ("AnalysisResult", "analysis_response"),
    ("AgentResponse", "agent_response"),
):
    mutate(model, key, lambda r: r["warnings"].remove("UNIT_SCALE_UNVERIFIED"),
           model + " missing unit warning", "semantic")
print("PASS: 32 negative mutations (16 schema + 16 semantic); not live API tests.")

# v8.0 Context mutations (separate from the v7.5 baseline).
base = deepcopy(m['agent_response']['context'])
for label, change in [
    ('null period', lambda x: x.update(last_period=None)),
    ('null search', lambda x: x.update(last_search=None)),
    ('invalid period', lambda x: x.update(last_period='2025')),
    ('search without period', lambda x: x.pop('last_period')),
    ('missing filter field', lambda x: x['last_search'].pop('filters')),
    ('pagination in context', lambda x: x['last_search'].update(page=1)),
]:
    ctx=deepcopy(base); change(ctx); check(label, 'Context', ctx)
assert schema('Context').is_valid({'corp_codes': [], 'last_intent': None})
print('PASS: 6 v8 Context negative mutations and legacy context compatibility')

# v8.1 median compatibility and mutations.
legacy = deepcopy(m['search_response']); legacy.pop('medians')
assert schema('SearchResult').is_valid(legacy); check_semantics('SearchResult', legacy)
for label, change, layer in [
    ('null median list', lambda x: x.update(medians=None), 'schema'),
    ('short median list', lambda x: x['medians'].pop(), 'schema'),
    ('duplicate median key', lambda x: x['medians'].__setitem__(1, x['medians'][0]), 'schema'),
    ('invalid median count', lambda x: x['medians'][0].update(count=x['total']+1), 'semantic'),
    ('null median with samples', lambda x: x['medians'][0].update(value=None), 'semantic'),
]:
    mutate('SearchResult', 'search_response', change, label, layer)
print('PASS: 5 median negative mutations and legacy search compatibility')
