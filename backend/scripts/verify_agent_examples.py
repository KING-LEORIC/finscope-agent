"""실제 SQLite로 Agent 예시 질문을 실행하고 응답을 사전 기대값과 대조한다."""

import argparse
import json
import sqlite3
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.agent.router import AgentRouter
from app.agent.service import AgentService
from app.api.deps import ReadyState
from app.core.schemas import SearchRequest
from app.data.repository import SQLiteRepository
from app.finance.screening import build_index
from app.finance.service import FinanceService
from app.llm.generator import DefaultReportGenerator
from app.main import create_app

_PANELS = ("search", "detail", "comparison", "analysis")
_PERIODS = {"current": "당기", "previous": "전기", "two_back": "전전기"}
_SEARCH_FIELDS = ("filters", "trends", "sort", "currency", "page_size")


def _filters(items):
    """십진수의 표기 차이와 조건의 순서를 무시하고 의미를 비교한다."""
    return {(item["key"], item["op"], Decimal(item["value"])) for item in items}


def _trends(items):
    return {(item["key"], item["direction"]) for item in items}


def _check_search(body, expected, finance):
    """질문에서 정한 조건과 실제 검색 결과를 동일 조건의 직접 조회와 대조한다."""
    errors = []
    if body["intent"] != "SEARCH" or not body["search"]:
        return ["검색 결과 패널이 없습니다."]
    search = body["search"]
    request = SearchRequest(
        **{key: expected[key] for key in _SEARCH_FIELDS if key in expected}
    ).to_internal()
    applied = search["applied"]
    for key, normalize, label in (
        ("filters", _filters, "필터"),
        ("trends", _trends, "추세"),
    ):
        if normalize(applied[key]) != normalize(request[key]):
            errors.append(f"{label} 조건 불일치")
    for key, label in (
        ("sort", "정렬"),
        ("currency", "통화"),
        ("page_size", "요청 건수"),
    ):
        if key in expected and applied[key] != request[key]:
            errors.append(f"{label} 불일치")
    if not errors:
        # 정렬을 묻지 않은 질문은 실제 정렬을 사용해 서로 다른 기본 정렬을 실패로 세지 않는다.
        direct_request = (
            request if "sort" in expected else {**request, "sort": applied["sort"]}
        )
        oracle = finance.screen(direct_request)
        codes = [row["company"]["corp_code"] for row in search["rows"]]
        if search["total"] != oracle.total or codes != [
            row.company.corp_code for row in oracle.rows
        ]:
            errors.append("직접 검색과 건수 또는 기업 순서 불일치")
    return errors


def _check_panels(body, expected):
    """집계·상태 외에도 상세 기업, 기간, 요청한 지표와 근거를 확인한다."""
    kind = expected["kind"]
    detail, comparison, analysis = (
        body[key] for key in ("detail", "comparison", "analysis")
    )
    errors = []
    if kind == "detail":
        if not detail or detail["company"]["stock_code"] != expected["stock"]:
            return ["요청 기업의 상세가 없습니다."]
        if metric := expected.get("metric"):
            period = expected.get("period", "current")
            point = next(
                (
                    value
                    for value in (*detail["accounts"], *detail["metrics"])
                    if value["key"] == metric and value["period"] == period
                ),
                None,
            )
            if (
                not point
                or point["status"] != "OK"
                or point["value"] is None
                or not point["evidence_ids"]
            ):
                errors.append("요청 지표·기간의 수치 또는 근거가 없습니다.")
    if kind == "analysis":
        if not detail or detail["company"]["stock_code"] != expected["stock"]:
            errors.append("분석 대상 기업 상세가 다릅니다.")
        elif analysis and analysis["corp_codes"] != [detail["company"]["corp_code"]]:
            errors.append("분석 보고서 기업이 다릅니다.")
    if kind == "comparison":
        if not comparison:
            errors.append("비교 결과 패널이 없습니다.")
        elif (
            [row["company"]["stock_code"] for row in comparison["companies"]]
            != expected["stocks"]
            or comparison["period"] != expected.get("period", "current")
            or len(comparison["differences"]) != 15 * (len(expected["stocks"]) - 1)
        ):
            errors.append("비교 대상·순서·기간 또는 비교 차이 개수 불일치")
    if kind == "analysis" or expected.get("analysis"):
        if (
            not analysis
            or analysis["mode"] == "unavailable"
            or not any(section["evidence_ids"] for section in analysis["sections"])
        ):
            return [*errors, "요청한 근거 기반 분석 보고서가 없습니다."]
        if comparison and set(analysis["corp_codes"]) != {
            row["company"]["corp_code"] for row in comparison["companies"]
        }:
            errors.append("비교 결과와 분석 보고서의 기업 집합이 다릅니다.")
        if kind == "comparison" and (metric := expected.get("metric")):
            titles = [section["title"] for section in analysis["sections"]]
            if len(titles) != 1 or not titles[0].endswith(f" · {metric}"):
                errors.append("지정한 지표만 담은 비교 분석이 아닙니다.")
        if kind == "analysis" and detail and (metric := expected.get("metric")):
            allowed = {
                ref
                for point in detail["metrics"]
                if point["key"] == metric and point["period"] == "current"
                for ref in point["evidence_ids"]
            }
            used = {
                ref
                for section in analysis["sections"]
                for ref in section["evidence_ids"]
            }
            if not used or not used <= allowed:
                errors.append("요청한 지표의 근거 범위를 벗어났습니다.")
    return errors


def _judge(status_code, body, expected, finance):
    kind = expected["kind"]
    if kind == "validation_error":
        return (
            []
            if status_code == 422
            and body.get("error", {}).get("code") == "VALIDATION_ERROR"
            else ["빈 입력은 HTTP 422 검증 오류여야 합니다."]
        )
    if status_code != 200:
        return [f"기대 HTTP 200, 실제 HTTP {status_code}"]
    if kind in ("clarification", "unsupported"):
        status = "UNSUPPORTED" if kind == "unsupported" else "NEED_CLARIFICATION"
        errors = []
        if body["status"] != status:
            errors.append(f"기대 상태 {status}, 실제 {body['status']}")
        if any(body[key] is not None for key in _PANELS):
            errors.append("차단 또는 재질문 응답에 데이터 패널이 포함됐습니다.")
        if expected.get("message", "") not in body["message"]:
            errors.append("기대 재질문 사유가 누락됐습니다.")
        for candidate in expected.get("suggestions", ()):
            if not any(
                candidate in item for item in (*body["suggestions"], body["message"])
            ):
                errors.append(f"기업 후보 {candidate}가 누락됐습니다.")
        return errors
    if body["status"] not in ("OK", "PARTIAL"):
        return [f"요청을 처리하지 못했습니다({body['status']})."]
    if kind == "search":
        errors = _check_search(body, expected, finance)
    else:
        errors = _check_panels(body, expected)
    if body["status"] != "OK":
        errors.append("완료 상태가 아닌 부분 성공입니다.")
    return errors


def _observe(status_code, body, expected):
    """재검증에 필요한 결과 필드만 남기고 전체 응답이나 환경 값은 저장하지 않는다."""
    if status_code != 200:
        return {"error": body.get("error", {}).get("code", "UNKNOWN_ERROR")}
    observed = {
        key: body[key] for key in ("status", "intent", "message", "suggestions")
    }
    if search := body["search"]:
        observed["search"] = {
            "total": search["total"],
            "excluded_missing": search["excluded_missing"],
            "applied": {key: search["applied"][key] for key in _SEARCH_FIELDS},
            "first": [row["company"]["corp_name"] for row in search["rows"][:2]],
            "shown": len(search["rows"]),
        }
    if detail := body["detail"]:
        observed["detail"] = {
            "name": detail["company"]["corp_name"],
            "stock": detail["company"]["stock_code"],
        }
        metric = expected.get("metric")
        period = expected.get("period", "current")
        for point in (*detail["accounts"], *detail["metrics"]):
            if (point["key"], point["period"]) == (metric, period):
                observed["detail"]["value"] = (
                    f"{_PERIODS[period]} {point['value']} {point['unit']}"
                )
                observed["detail"]["evidence_count"] = len(point["evidence_ids"])
    if comparison := body["comparison"]:
        observed["comparison"] = {
            "names": [row["company"]["corp_name"] for row in comparison["companies"]],
            "period": _PERIODS[comparison["period"]],
            "differences": len(comparison["differences"]),
        }
    if analysis := body["analysis"]:
        observed["analysis"] = {
            "mode": analysis["mode"],
            "sections": [row["title"] for row in analysis["sections"]],
        }
    return observed


def _run(db, fixture, *, judge=_judge, observe=_observe):
    """로컬 요청마다 대화 문맥을 비우고 실제 HTTP 라우터와 읽기 전용 도구를 실행한다."""
    with sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True) as conn:
        dataset_id, sha256 = conn.execute(
            "SELECT dataset_id, sha256 FROM datasets"
        ).fetchone()
        snapshot_dates = [
            row[0]
            for row in conn.execute("SELECT DISTINCT as_of_date FROM krx_listings")
        ]
    repository = SQLiteRepository(db, dataset_id, sha256)
    finance = FinanceService(repository, build_index(repository))
    # 기동 갱신과 외부 모델은 비활성화하고 기존 조회 전용 저장소·서비스를 주입한다.
    app = create_app(run_startup=False)
    app.state.ready_state = ReadyState(sha256, repository.company_count)
    app.state.agent_service = AgentService(
        repository, finance, DefaultReportGenerator(None), AgentRouter(repository)
    )
    cases = fixture["cases"]
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("시험 ID가 중복됐습니다.")
    outcomes = []
    with TestClient(app, raise_server_exceptions=False) as client:
        for case in cases:
            response = client.post(
                "/api/v1/agent/query", json={"question": case["question"]}
            )
            body = response.json()
            errors = judge(response.status_code, body, case["expected"], finance)
            outcomes.append(
                {
                    **case,
                    "http": response.status_code,
                    "checks": errors,
                    "observed": observe(response.status_code, body, case["expected"]),
                }
            )
    return {
        "dataset_hash": sha256,
        "company_count": repository.company_count,
        "krx_as_of": snapshot_dates,
        "http_counts": dict(Counter(row["http"] for row in outcomes)),
        "outcomes": outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[2]
    parser.add_argument("--db", type=Path, default=root / "data/processed/finsight.db")
    parser.add_argument(
        "--cases",
        type=Path,
        default=root / "reports/C/testing/agent-example-questions.json",
    )
    parser.add_argument("--output", type=Path, help="전체 시험 결과 JSON을 기록할 경로")
    args = parser.parse_args()
    report = _run(args.db, json.loads(args.cases.read_text(encoding="utf-8")))
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    failures = sum(bool(case["checks"]) for case in report["outcomes"])
    print(
        f"Checked {len(report['outcomes'])} questions: {failures} mismatches",
        file=sys.stderr,
    )
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
