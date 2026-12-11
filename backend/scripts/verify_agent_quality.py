"""신규 Agent 문항의 기대 조건, 대상 및 근거를 실제 SQLite API 응답과 비교한다."""

import argparse
import json
import re
from pathlib import Path

from app.core.schemas import SearchRequest
from scripts.verify_agent_500 import _label, _observe, _points, _report_evidence
from scripts.verify_agent_examples import _PANELS, _filters, _run, _trends

_CASE = re.compile(r"\| ([A-J][0-9]{2}) \| ([^|]+) \| `(\{.*\})` \|")
_ROOT = Path(__file__).resolve().parents[2]


def _load_cases(path):
    """각 유형의 개선용 또는 최종 검증용 번호를 확인해 두 세트 혼용을 막는다."""
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if match := _CASE.fullmatch(line):
            case_id, question, spec = match.groups()
            cases.append(
                {"id": case_id, "question": question, "expected": json.loads(spec)}
            )
        elif re.match(r"\| [A-J][0-9]{2} \|", line):
            raise ValueError(f"질문 행을 읽을 수 없습니다: {line[:20]}")
    actual = [row["id"] for row in cases]
    if not any(
        actual == [f"{group}{n:02d}" for group in "ABCDEFGHIJ" for n in numbers]
        for numbers in (range(1, 16), range(16, 26))
    ):
        raise ValueError("유형별 질문 ID 또는 순서가 문항 세트와 일치하지 않습니다.")
    return cases


def _search_checks(search, expected, finance):
    """실제로 적용한 조건을 확인한 후 같은 조건으로 직접 조회해 결과까지 대조한다."""
    if search is None:
        return ["search-panel: 검색 결과 패널 누락"]
    request = SearchRequest(
        **{
            key: expected[key]
            for key in ("filters", "trends", "currency", "period", "sort", "page_size")
            if key in expected
        }
    ).to_internal()
    applied = search["applied"]
    issues = []
    for key, normalize in (("filters", _filters), ("trends", _trends)):
        if normalize(applied[key]) != normalize(request[key]):
            issues.append(f"search-condition: {key} 불일치")
    for key in ("currency", "period", "sort", "page_size"):
        if key == "sort" and key not in expected:
            continue
        if applied[key] != request[key]:
            issues.append(f"search-condition: {key} 불일치")
    if issues:
        return issues
    # 정렬을 묻지 않은 문항은 실제 정렬로 직접 조회하되, 다른 조건은 기대 결과를 유지한다.
    oracle = finance.screen(
        {**request, "sort": applied["sort"]}, rank_only=expected.get("rank_only", False)
    )
    actual_codes = [row["company"]["corp_code"] for row in search["rows"]]
    if search["total"] != oracle.total or actual_codes != [
        row.company.corp_code for row in oracle.rows
    ]:
        issues.append("search-results: 직접 조회와 전체 건수 또는 표시 기업 불일치")
    if expected.get("rank_only") and search["excluded_missing"] != oracle.excluded_missing:
        issues.append("search-results: 순위에서 제외된 결측·무근거 기업 수 불일치")
    if "total" in expected and search["total"] != expected["total"]:
        issues.append("search-results: 기대 건수 불일치")
    return issues


def _company_checks(body, expected):
    """실제 기업과 선택 기간을 확인하고 지정 지표의 인용 근거를 대조한다."""
    compare = expected["label"] == "COMPARE/OK"
    comparison, detail, analysis = (
        body[key] for key in ("comparison", "detail", "analysis")
    )
    if compare and comparison:
        details = comparison["companies"]
    elif not compare and detail:
        details = [detail]
    else:
        return ["company-panel: 요청한 상세 또는 비교 패널 누락"]

    issues = []
    codes = [item["company"]["stock_code"] for item in details]
    if codes != expected["stocks"]:
        prefix = (
            "company-order"
            if set(codes) == set(expected["stocks"])
            else "wrong-company"
        )
        issues.append(f"{prefix}: 실제 {' / '.join(codes)}")
    period = expected["period"]
    if compare and comparison["period"] != period:
        issues.append(f"report-period: 비교 기간 {comparison['period']}")
    if metric := expected.get("metric"):
        points = _points(details[0], metric, [period])
        if len(points) != 1 or not all(
            point["status"] == "OK"
            and point["value"] is not None
            and point["evidence_ids"]
            for point in points
        ):
            issues.append("detail-evidence: 요청 지표·기간의 수치 또는 근거 부족")
    if metrics := expected.get("report_metrics"):
        used = _report_evidence(analysis)
        if not used or analysis["mode"] == "unavailable":
            return [*issues, "report-evidence: 근거 기반 분석 보고서 누락"]
        if analysis["period"] != period or set(analysis["corp_codes"]) != {
            item["company"]["corp_code"] for item in details
        }:
            issues.append("report-period: 보고서의 기업 또는 기간 불일치")
        allowed = set()
        for company in details:
            for key in metrics:
                refs = {
                    ref
                    for point in _points(company, key, [period])
                    for ref in point["evidence_ids"]
                }
                allowed.update(refs)
                if not used & refs:
                    issues.append(
                        f"report-evidence: {company['company']['stock_code']} / {key} 근거 누락"
                    )
        if used - allowed:
            issues.append("report-evidence: 요청 범위 밖의 근거 포함")
    return issues


def _judge(http, body, expected, finance):
    """HTTP·Agent 상태와 의미 검증을 따로 기록해 정상 상태에 숨은 오류를 찾는다."""
    actual = _label(http, body)
    wanted = expected["label"]
    issues = [] if http == 200 and actual == wanted else [f"status: {actual}"]
    if http != 200:
        return issues
    if wanted in {"NEED_CLARIFICATION", "UNSUPPORTED"}:
        if any(body[key] is not None for key in _PANELS):
            issues.append("unexpected-data: 재질문·비지원 요청에 데이터 패널 반환")
    elif wanted == "SEARCH/OK":
        issues.extend(_search_checks(body["search"], expected, finance))
    else:
        issues.extend(_company_checks(body, expected))
    return issues


def _observe_quality(http, body, expected):
    observed = _observe(http, body, expected)
    if http == 200 and body["status"] in {"NEED_CLARIFICATION", "UNSUPPORTED"}:
        observed["message"] = body["message"]
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--db", type=Path, default=_ROOT / "data/processed/finsight.db")
    args = parser.parse_args()
    report = _run(
        args.db,
        {"cases": _load_cases(args.cases)},
        judge=_judge,
        observe=_observe_quality,
    )
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    failures = sum(bool(row["checks"]) for row in report["outcomes"])
    print(f"Checked {len(report['outcomes'])} questions: {failures} mismatches")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
