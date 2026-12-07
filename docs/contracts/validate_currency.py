"""v7.2 외화 합성 계약: 기존 46개 HTTP scenario와 독립. 실제 API/환율 시험이 아니다."""
import json
from pathlib import Path
from decimal import Decimal
from jsonschema import Draft202012Validator
from semantic_rules import check_semantics

root = Path(__file__).parent
load = lambda name: json.loads((root / name).read_text(encoding="utf-8"))
api, examples, original = load("api_contract.json"), load("currency_examples.json"), load("mock_examples.json")


def validate(model, obj):
    Draft202012Validator({"$schema": "https://json-schema.org/draft/2020-12/schema", "components": api["components"], "$ref": f"#/components/schemas/{model}"}).validate(obj)
    check_semantics(model, obj)


for currency, case in examples["cases"].items():
    validate("SearchRequest", case["search_request"])
    result = case["search_response"]
    validate("SearchResult", result)
    defaults = {k: v["default"] for k, v in api["components"]["schemas"]["SearchRequest"]["properties"].items()}
    assert result["applied"] == {**defaults, **case["search_request"]}
    details = {d["company"]["corp_code"]: d for d in case["details"]}
    source = original["compare_response"]["companies"] + [original["detail_missing_response"]]
    evidence = case["evidence_by_id"]
    for eid, e in evidence.items():
        validate("Evidence", e)
        assert eid == e["evidence_id"] and e["company"]["currency"] == currency
        assert e["company"] == details[e["company"]["corp_code"]]["company"]
        assert e["amount"] is None or Decimal(e["amount"]) == Decimal(e["raw_amount"])
    for d, old in zip(case["details"], source):
        validate("DetailResult", d)
        assert d["company"]["currency"] == currency
        # 합성 숫자는 환율 적용 없이 원문 그대로 유지.
        assert [v["value"] for v in d["accounts"] + d["metrics"]] == [v["value"] for v in old["accounts"] + old["metrics"]]
        for v in d["accounts"] + d["metrics"]:
            for eid in v["evidence_ids"]:
                e = evidence[eid]
                assert e["company"] == d["company"]
                if v["unit"] != "%":
                    assert e["period"] == v["period"] and e["amount"] == v["value"]
    for row in result["rows"]:
        d = details[row["company"]["corp_code"]]
        assert row["company"] == d["company"]
        assert row["values"] == [v for v in d["accounts"] + d["metrics"] if v["period"] == result["applied"]["period"]]
        assert all(s in d["series"] for s in row["series"])
    if "compare_response" in case:
        validate("CompareRequest", case["compare_request"])
        compare = case["compare_response"]
        validate("CompareResult", compare)
        assert case["compare_request"]["corp_codes"] == [d["company"]["corp_code"] for d in compare["companies"]]
        assert case["compare_request"]["period"] == compare["period"]
        assert all(d == details[d["company"]["corp_code"]] for d in compare["companies"])
        assert [d["delta"] for d in compare["differences"]] == [d["delta"] for d in original["compare_response"]["differences"]]
    print(f"PASS: {currency} search, 3 details, {len(evidence)} evidence records" + (", same-currency compare" if "compare_response" in case else ""))
print("PASS: 3 currency fixtures (not live API tests).")
