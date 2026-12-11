"""Run the T07 cases on the real SQLite snapshot and OpenAI-backed Agent HTTP route."""

import argparse
import json
import logging
import re
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from time import monotonic

from fastapi.testclient import TestClient

from app.agent.router import AgentRouter
from app.agent.service import AgentService
from app.api.deps import ReadyState
from app.core.config import Settings
from app.core.errors import EvidenceNotFoundError, LLMError
from app.core.schemas import SearchRequest
from app.data.repository import SQLiteRepository
from app.finance.screening import build_index
from app.finance.service import FinanceService
from app.llm.client import OpenAILLMClient
from app.llm.generator import DefaultReportGenerator
from app.main import create_app
from scripts.verify_agent_500 import _points, _report_evidence
from scripts.verify_agent_examples import _filters, _trends
from scripts.verify_agent_quality import _judge, _observe_quality

ROOT = Path(__file__).resolve().parents[2]
CASE_LINE = re.compile(r"\| ((?:H-[A-J]\d{2}|Q-\d+|EN-\d{3})) \| (.+?) \| `(\{.*\})` \|")


def load_cases(path):
    """Read the expected outcomes from the Markdown used for review."""
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith(("| H-", "| Q-", "| EN-")):
            continue
        match = CASE_LINE.fullmatch(line)
        if match is None:
            raise ValueError(f"Invalid evaluation row: {line[:30]}")
        case_id, question, spec = match.groups()
        cases.append({"id": case_id, "question": question, "expected": json.loads(spec)})
    if not cases or len(cases) != len({item["id"] for item in cases}):
        raise ValueError("Empty evaluation set or duplicate ID")
    return cases


class ObservedLLM(OpenAILLMClient):
    """Observe live requests without printing credentials, prompts or upstream error bodies."""

    def __init__(self, settings, *, planner=False):
        super().__init__(settings)
        self.planner = planner
        self.calls = []

    async def _request(self, messages, schema, deadline):
        response = await super()._request(messages, schema, deadline)
        self.calls[-1]["model"] = response.model
        return response

    def complete_json(self, messages, schema, deadline):
        attempt = {}
        self.calls.append(attempt)
        try:
            payload = super().complete_json(messages, schema, deadline)
        except LLMError as error:
            attempt["error"] = type(error).__name__
            if error.__context__ is not None:
                attempt["upstream"] = type(error.__context__).__name__
                attempt["http_status"] = getattr(error.__context__, "status_code", None)
            raise
        if self.planner:
            attempt["plan"] = {
                key: value for key, value in payload.items() if key != "message"
            }
        return payload


class ObservedRouter(AgentRouter):
    """Record the validated plan that the production router returns to AgentService."""

    last_plan = None

    def plan(self, question, context, deadline, *, retry_budget=None):
        plan = super().plan(question, context, deadline, retry_budget=retry_budget)
        self.last_plan = asdict(plan)
        return plan


class RouteTrace(logging.Handler):
    """Capture plan sources and tool execution from the existing Agent logs."""

    def __init__(self):
        super().__init__(level=logging.INFO)
        self.sources = []
        self.tools = []

    def emit(self, record):
        message = record.getMessage()
        if message.startswith("router_plan source="):
            self.sources.append(message.split()[1].split("=", 1)[1])
        elif message.startswith("tool_dispatch tool="):
            self.tools.append(message.split()[1].split("=", 1)[1])


def expected_search(spec):
    """Use the normal HTTP request schema to apply the documented search defaults."""
    return SearchRequest(**{
        key: spec[key] for key in SearchRequest.model_fields if key in spec
    }).to_internal()


def check_plan(plan, spec, by_stock):
    """Check plan details independently of the final result and tool execution."""
    if plan is None:
        return ["plan: no validated plan returned"]
    label = spec["label"]
    if "/" not in label:
        return [] if plan["state"] == label else [f"plan.state: {plan['state']}"]
    issues = []
    if plan["state"] != "READY" or plan["intent"] != label.split("/")[0]:
        return [f"plan.state/intent: {plan['state']}/{plan['intent']}"]
    if plan["period"] != spec["period"]:
        issues.append(f"plan.period: {plan['period']}")
    if label != "SEARCH/OK":
        wanted = tuple(by_stock[stock] for stock in spec["stocks"])
        if tuple(plan["corp_codes"]) != wanted:
            issues.append(f"plan.companies: {','.join(plan['corp_codes'])}")
        return issues
    wanted = expected_search(spec)
    if plan["rank_only"] != spec.get("rank_only", False):
        issues.append("plan.search: rank_only differs")
    actual = plan["search_request"]
    if actual is None:
        return [*issues, "plan.search: request missing"]
    for field, normalize in (("filters", _filters), ("trends", _trends)):
        if normalize(actual[field]) != normalize(wanted[field]):
            issues.append(f"plan.search: {field} differs")
    for field in ("query", "currency", "fs_div", "period", "page", "page_size", "sort"):
        if field == "sort" and field not in spec:
            continue
        if actual[field] != wanted[field]:
            issues.append(f"plan.search: {field} differs")
    return issues


def evidence_targets(body, spec):
    """Select the displayed points named in the expectation table."""
    if spec["label"] == "SEARCH/OK" and body["search"] is not None:
        keys = {item["key"] for item in spec.get("filters", [])}
        if "sort" in spec and spec["sort"]["key"] != "corp_name":
            keys.add(spec["sort"]["key"])
        trends = {item["key"] for item in spec.get("trends", [])}
        for row in body["search"]["rows"]:
            code = row["company"]["corp_code"]
            for point in row["values"]:
                if point["key"] in keys:
                    yield code, point
            for series in row["series"]:
                if series["key"] in trends:
                    for point in series["points"]:
                        yield code, point
        return
    details = body["comparison"]["companies"] if body.get("comparison") else []
    if body.get("detail"):
        details = [body["detail"]]
    keys = spec.get("panel_metrics", [])
    if spec.get("metric"):
        keys = [*keys, spec["metric"]]
    for detail in details:
        for key in keys:
            for point in _points(detail, key, [spec["period"]]):
                yield detail["company"]["corp_code"], point


def check_evidence(repository, body, spec):
    """Resolve referenced IDs back to company and source rows in the same local snapshot."""
    refs = set()
    allowed = {}
    issues = []
    for code, point in evidence_targets(body, spec):
        if point["status"] != "OK" or not point["evidence_ids"]:
            issues.append(f"evidence: {code}/{point['key']}/{point['period']} missing")
        for ref in point["evidence_ids"]:
            refs.add(ref)
            allowed.setdefault(ref, set()).add(code)
    analysis = body.get("analysis")
    for ref in _report_evidence(analysis):
        refs.add(ref)
        allowed.setdefault(ref, set()).update(analysis["corp_codes"])
    broken = []
    for ref in sorted(refs):
        try:
            row = repository.get_evidence(ref)
        except EvidenceNotFoundError:
            broken.append(ref[:12])
            continue
        if not row.source_row_ids or row.company.corp_code not in allowed[ref]:
            broken.append(ref[:12])
    if broken:
        issues.append(f"evidence: {len(broken)} references have no matching source row/company")
    return {
        "ids_checked": len(refs),
        "broken": broken,
        "issues": sorted(set(issues)),
    }


def run(db, cases, *, offline=False):
    """Exercise the normal HTTP route without a KRX refresh, optionally without model calls."""
    settings = Settings()
    if not offline and (not settings.llm_api_key.strip() or not settings.llm_model.strip()):
        raise RuntimeError("LLM_API_KEY and LLM_MODEL are required")
    with closing(sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        dataset_id, digest = conn.execute("SELECT dataset_id, sha256 FROM datasets").fetchone()
        snapshot = [row[0] for row in conn.execute("SELECT DISTINCT as_of_date FROM krx_listings")]
    repository = SQLiteRepository(db, dataset_id, digest)
    by_stock = {item.stock_code: item.corp_code for item in repository.list_companies()}
    finance = FinanceService(repository, build_index(repository))
    planner_llm = ObservedLLM(settings, planner=True)
    report_llm = ObservedLLM(settings)
    planner = ObservedRouter(repository, llm_client=None if offline else planner_llm)
    app = create_app(run_startup=False)
    app.state.ready_state = ReadyState(digest, repository.company_count)
    app.state.agent_service = AgentService(
        repository, finance, DefaultReportGenerator(None if offline else report_llm), planner
    )
    trace = RouteTrace()
    namespaces = [logging.getLogger(f"finscope.agent.{part}") for part in ("router", "tools")]
    previous_levels = [logger.level for logger in namespaces]
    for logger in namespaces:
        logger.setLevel(logging.INFO)
        logger.addHandler(trace)
    outcomes = []
    skipped = []
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            for case in cases:
                spec = case["expected"]
                if offline and spec["routes"] == ["llm"]:
                    skipped.append(case["id"])
                    continue
                trace.sources.clear()
                trace.tools.clear()
                planner.last_plan = None
                planner_llm.calls.clear()
                report_llm.calls.clear()
                started = monotonic()
                response = client.post("/api/v1/agent/query", json={"question": case["question"]})
                seconds = monotonic() - started
                body = response.json()
                observed = _observe_quality(response.status_code, body, spec)
                route = trace.sources[-1] if trace.sources else "unobserved"
                route_issues = [] if route in spec["routes"] else [f"plan.route: {route}"]
                if route == "llm" and not any(call.get("model") for call in planner_llm.calls):
                    route_issues.append("plan.route: no completed provider response")
                tool_issues = [] if trace.tools == spec["tools"] else [f"tools: {trace.tools}"]
                evidence = check_evidence(repository, body, spec) if response.status_code == 200 else None
                issues = [
                    *route_issues,
                    *check_plan(planner.last_plan, spec, by_stock),
                    *tool_issues,
                    *_judge(response.status_code, body, spec, finance),
                    *(evidence["issues"] if evidence else []),
                ]
                outcomes.append({
                    **case, "http": response.status_code, "elapsed_seconds": round(seconds, 3),
                    "route": route, "plan": planner.last_plan, "tools": list(trace.tools),
                    "planner_calls": list(planner_llm.calls), "report_calls": list(report_llm.calls),
                    "observed": observed, "evidence": evidence, "warnings": body.get("warnings", []),
                    "issues": issues,
                })
                print(f"{case['id']} {route} {observed['label']} {seconds:.2f}s {'; '.join(issues) or 'PASS'}", flush=True)
    finally:
        for logger, level in zip(namespaces, previous_levels, strict=True):
            logger.removeHandler(trace)
            logger.setLevel(level)
    english_control = expected_search({"filters": [{"key": "debt_ratio", "op": "lt", "value": "50"}]})
    return {
        "configured_model": settings.llm_model, "offline": offline, "skipped": skipped,
        "database_sha256": digest,
        "krx_snapshot": snapshot, "company_count": repository.company_count,
        "revision": subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip(),
        "routes": dict(Counter(row["route"] for row in outcomes)),
        "direct_debt_ratio_under_50": finance.screen(english_control).total,
        "outcomes": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=ROOT / "reports/C/testing/agent-live-t07-cases.md")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--offline", action="store_true", help="omit LLM planner cases and use fallback reports")
    args = parser.parse_args()
    report = run(args.db or Settings().db_path, load_cases(args.cases), offline=args.offline)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return int(any(row["issues"] for row in report["outcomes"]))


if __name__ == "__main__":
    raise SystemExit(main())
