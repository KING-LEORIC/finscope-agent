"""첨부 질문 500건의 상태와 질문에 명시된 조건을 실제 SQLite API 응답과 대조한다."""

import argparse
import re
from collections import Counter
from decimal import Context, Decimal, localcontext
from pathlib import Path

from scripts.verify_agent_examples import (
    _PANELS,
    _check_search,
    _filters,
    _run,
    _trends,
)

_ROW = re.compile(r"\| (\d+) \| `(.*)` \| `([A-Z_/]+)` \|")
_GROUP = re.compile(r"## ([A-M])\. (.+?) \((\d+)건\)")
_RATIOS = {
    "영업이익률": "operating_margin",
    "영업이익율": "operating_margin",
    "순이익률": "net_margin",
    "순이익율": "net_margin",
    "부채비율": "debt_ratio",
    "유동비율": "current_ratio",
    "매출성장률": "revenue_growth",
    "매출증가율": "revenue_growth",
    "자기자본이익률": "roe",
    "roe": "roe",
}
_KEYS = {
    **_RATIOS,
    "자산총계": "assets",
    "매출액": "revenue",
    "유동부채": "current_liabilities",
    "영업현금흐름": "operating_cash_flow",
    "영업이익": "operating_income",
}
_STOCKS = {
    "삼성전기": "009150",
    "naver": "035420",
    "아모레퍼시픽": "090430",
    "대한항공": "003490",
    "삼성바이오로직스": "207940",
    "우리금융지주": "316140",
    "posco퓨처엠": "003670",
    "s-oil": "010950",
    "kt&g": "033780",
    "cj제일제당": "097950",
    "삼성물산": "028260",
    "한화에어로스페이스": "012450",
    "크래프톤": "259960",
    "lg전자": "066570",
    "하나금융지주": "086790",
    "현대건설": "000720",
    "hd현대중공업": "329180",
    "셀트리온": "068270",
    "sk스퀘어": "402340",
    "두산에너빌리티": "034020",
    "카카오": "035720",
    "gs건설": "006360",
    "신한지주": "055550",
    "hmm": "011200",
    "코웨이": "021240",
    "한국전력": "015760",
    "삼성전자": "005930",
    "sk하이닉스": "000660",
    "lg화학": "051910",
    "기아": "000270",
    "카카오뱅크": "323410",
    "엔씨소프트": "036570",
    "현대모비스": "012330",
    "유한양행": "000100",
    "하이브": "352820",
    "넷마블": "251270",
    "posco홀딩스": "005490",
    "포스코홀딩스": "005490",
    "kb금융": "105560",
    "kt": "030200",
    "lg에너지솔루션": "373220",
    "sk텔레콤": "017670",
    "삼성sdi": "006400",
    "삼전": "005930",
    "하이닉스": "000660",
    "엘지전자": "066570",
    "엘지화학": "051910",
    "한전": "015760",
    "네이버": "035420",
    "기아차": "000270",
}
_OP = {
    "이하": "lte",
    "이상": "gte",
    "미만": "lt",
    "초과": "gt",
    "넘는": "gt",
    "밑도는": "lt",
    "보다낮은": "lt",
    "보다높은": "gt",
}
_RATIO_RE = "|".join(_RATIOS)
_METRIC_RE = re.compile("|".join(_KEYS))
_STOCK_RE = re.compile(
    r"[0-9]{6}|" + "|".join(map(re.escape, sorted(_STOCKS, key=len, reverse=True)))
)
_FILTER = re.compile(
    rf"({_RATIO_RE})(?:[이가은는]|기준으로)?#?(마이너스\d+|-?\d+(?:\.\d+)?)"
    rf"(?:%|프로|퍼센트)({'|'.join(_OP)})"
)
_RANGE = re.compile(rf"({_RATIO_RE})(\d+)%에서(\d+)%사이")
_ROUNDED_EQUAL = re.compile(rf"({_RATIO_RE})(\d+\.\d+)(?:%|프로|퍼센트)인")
_RANK = re.compile(r"(?:top|상위|하위)(\d+)|(\d+)위까지|(\d+)(?:개|곳)")
_ASC = re.compile(r"낮은|하위|오름차순")
_TREND_SUBJECT = re.compile(r"매출(?!성장률|증가율)|영업이익(?!률|율)")
_INC = re.compile(r"증가|상승|성장|우상향|늘")
_DEC = re.compile(r"감소|하락|축소|우하향|떨어지|줄")
_PERIODS = {"당기": "current", "전기": "previous", "전전기": "two_back"}
_PERIOD_TOKEN = re.compile(r"(?:^|[\s,])(전전기|전기|당기)(?:의|에)?(?=[\s.,!?]|$)")
_SEARCH_GROUPS = {"A", "B", "C", "D", "E", "L"}


def _limits(text):
    """문서의 검색 조건을 Decimal 값과 포함·제외 경계로 기록한다."""
    filters = [
        {"key": _RATIOS[key], "op": _OP[op], "value": value.replace("마이너스", "-")}
        for key, value, op in _FILTER.findall(text)
    ]
    if match := _RANGE.search(text):
        key, low, high = match.groups()
        filters.extend(
            (
                {"key": _RATIOS[key], "op": "gte", "value": low},
                {"key": _RATIOS[key], "op": "lte", "value": high},
            )
        )
    if match := _ROUNDED_EQUAL.search(text):
        key, value = match.groups()
        # 프로젝트의 기존 표시 자릿수 기준 동등 검색을 사전 기대값으로 사용한다.
        with localcontext(Context(prec=50)):
            target = Decimal(value)
            half_step = Decimal(5).scaleb(target.as_tuple().exponent - 1)
            filters.extend(
                (
                    {
                        "key": _RATIOS[key],
                        "op": "gte",
                        "value": str(target - half_step),
                    },
                    {"key": _RATIOS[key], "op": "lt", "value": str(target + half_step)},
                )
            )
    return filters


def _search_expected(case_id, group, text):
    """시험지의 정렬, 건수, 추세 및 통화 요구를 현재 라우터와 독립적으로 해석한다."""
    expected = {"filters": _limits(text), "trends": []}
    if group == "L":
        # 경계 입력은 표기만 달라진 같은 부채비율 조건이다.
        expected["filters"] = [{"key": "debt_ratio", "op": "lte", "value": "50"}]
    matches = list(_TREND_SUBJECT.finditer(text)) if group in {"B", "D"} else []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        clause = text[match.end() : end]
        key = "revenue" if match[0] == "매출" else "operating_income"
        if _INC.search(clause):
            expected["trends"].append({"key": key, "direction": "increasing"})
        elif _DEC.search(clause):
            expected["trends"].append({"key": key, "direction": "decreasing"})
    if group == "C" or case_id in {108, 109, 111, 214}:
        rank = _RANK.search(text)
        metric = list(_METRIC_RE.finditer(text))[-1][0]
        if rank is None:
            raise ValueError(f"순위 검증 건수 누락: {case_id}")
        expected["sort"] = {
            "key": _KEYS[metric],
            "direction": "asc" if _ASC.search(text) else "desc",
        }
        expected["page_size"] = int(next(number for number in rank.groups() if number))
    if case_id in {212, 215}:
        expected["foreign_currencies"] = ["CNY", "JPY", "USD"]
    else:
        expected["currency"] = next(
            (
                code
                for pattern, code in (
                    (r"usd|달러", "USD"),
                    (r"cny|위안", "CNY"),
                    (r"jpy|엔화", "JPY"),
                )
                if re.search(pattern, text)
            ),
            "KRW",
        )
    if group in {"A", "B", "L"} and not expected["filters"]:
        raise ValueError(f"검색 검증 필터 누락: {case_id}")
    if group == "D" and not expected["trends"]:
        raise ValueError(f"검색 검증 추세 누락: {case_id}")
    return expected


def _expected(case_id, group, question, label):
    """첨부의 상태 라벨을 보존하고 질문에 명시된 의미 검증을 덧붙인다."""
    expected = {"label": label, "group": group}
    if label == "SEARCH/OK" and group in _SEARCH_GROUPS:
        text = "".join(question.split()).casefold()
        expected.update(_search_expected(case_id, group, text))
    elif label in {"DETAIL/OK", "ANALYZE/OK", "COMPARE/OK"}:
        # 기업명에서 먼저 종목코드를 찾고, 질문 순서대로 중복을 제거한다.
        companies = re.sub(r"종목코드\s*", "", question.casefold())
        stocks = list(
            dict.fromkeys(
                _STOCKS.get(m[0], m[0]) for m in _STOCK_RE.finditer(companies)
            )
        )
        if len(stocks) < (2 if label == "COMPARE/OK" else 1):
            raise ValueError(f"종목코드 기대값 누락: {case_id}")
        expected["stocks"] = stocks
        # 삼성전기처럼 기업명에 기수 표현이 들어 있어도 독립된 기간만 읽는다.
        period = _PERIOD_TOKEN.search(question)
        expected["period"] = _PERIODS[period[1]] if period else "current"
        text = "".join(question.split()).casefold()
        metrics = list(dict.fromkeys(_KEYS[m[0]] for m in _METRIC_RE.finditer(text)))
        if label == "DETAIL/OK" and metrics:
            expected["metric"] = metrics[0]
        if label != "DETAIL/OK" and metrics:
            expected["report_metrics"] = metrics
        if case_id in {496, 499}:
            expected["required_periods"] = ["previous", "current"]
            if case_id == 499:
                expected["required_periods"].insert(0, "two_back")
    return expected


def _load(path):
    """첨부 순서와 그룹별 건수를 검증하고 설명식 경계 입력을 실제 요청 값으로 바꾼다."""
    cases, groups = [], {}
    counts = Counter()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if heading := _GROUP.fullmatch(line):
            group, title, count = heading.groups()
            groups[group] = (title, int(count))
        if row := _ROW.fullmatch(line):
            number, question, label = row.groups()
            case_id = int(number)
            if case_id == 480:
                question = "a" * 1001
            if case_id == 488:
                question = question.replace("⏎", "\n")
            counts[group] += 1
            cases.append(
                {
                    "id": case_id,
                    "question": question,
                    "expected": _expected(case_id, group, question, label),
                }
            )
    if [case["id"] for case in cases] != list(range(1, 501)) or counts != {
        code: count for code, (_, count) in groups.items()
    }:
        raise ValueError("첨부의 1~500번 또는 분류별 건수가 일치하지 않습니다.")
    return cases, groups


def _label(http, body):
    if http != 200:
        return body.get("error", {}).get("code", "HTTP 오류")
    return f"{body['intent']}/OK" if body["status"] == "OK" else body["status"]


def _points(detail, key, periods):
    return [
        point
        for point in (*detail["accounts"], *detail["metrics"])
        if point["key"] == key and point["period"] in periods
    ]


def _report_evidence(analysis):
    return {
        evidence
        for section in (analysis or {}).get("sections", [])
        for evidence in section["evidence_ids"]
    }


def _check_financial_panels(body, expected):
    """성공 응답의 기업·기간·근거가 질문과 일치하는지 확인한다."""
    comparison, detail, analysis = (
        body[key] for key in ("comparison", "detail", "analysis")
    )
    period = expected["period"]
    if expected["label"] == "COMPARE/OK":
        if not comparison:
            return ["비교 패널 누락"]
        details = comparison["companies"]
    else:
        if not detail:
            return ["상세 패널 누락"]
        details = [detail]
    issues = []
    stocks = [row["company"]["stock_code"] for row in details]
    if stocks != expected["stocks"]:
        issues.append(
            f"기업·순서 불일치 · 기대 {'/'.join(expected['stocks'])}, 실제 {'/'.join(stocks)}"
        )
    if comparison and comparison["period"] != period:
        issues.append("비교 기간 불일치")
    used = _report_evidence(analysis)
    if key := expected.get("metric"):
        periods = expected.get("required_periods", [period])
        points = _points(detail, key, periods)
        if len(points) != len(periods) or any(
            point["status"] != "OK"
            or point["value"] is None
            or not point["evidence_ids"]
            for point in points
        ):
            issues.append("요청 지표·기간 수치 또는 근거 부족")
        if "required_periods" in expected and not all(
            used.intersection(point["evidence_ids"]) for point in points
        ):
            issues.append("기간별 비교·추세 근거 누락")
    if expected["label"] == "ANALYZE/OK" or expected.get("report_metrics"):
        if not used or analysis["mode"] == "unavailable":
            return [*issues, "지표 근거가 있는 분석 보고서 누락"]
        if analysis["period"] != period or set(analysis["corp_codes"]) != {
            row["company"]["corp_code"] for row in details
        }:
            issues.append("분석 보고서 기업 또는 기간 불일치")
        metrics = expected.get("report_metrics", [])
        for key in metrics:
            for company in details:
                ids = {
                    ref
                    for point in _points(company, key, [period])
                    for ref in point["evidence_ids"]
                }
                if not used.intersection(ids):
                    issues.append(
                        f"{key} 분석 근거 누락 · {company['company']['stock_code']}"
                    )
    return issues


def _judge(http, body, expected, finance):
    label = expected["label"]
    if _label(http, body) != label or http != (
        422 if label == "VALIDATION_ERROR" else 200
    ):
        issues = [f"기대 상태 불일치 · {_label(http, body)}"]
        if (
            http == 200
            and label in {"NEED_CLARIFICATION", "UNSUPPORTED"}
            and any(body[key] is not None for key in _PANELS)
        ):
            issues.append("기대와 달리 데이터 패널 반환")
        return issues
    if label == "VALIDATION_ERROR":
        return []
    if label in {"NEED_CLARIFICATION", "UNSUPPORTED"}:
        return (
            ["재질문·차단 응답에 데이터 패널 포함"]
            if any(body[key] is not None for key in _PANELS)
            else []
        )
    if label != "SEARCH/OK":
        return _check_financial_panels(body, expected)
    if foreign_currencies := expected.get("foreign_currencies"):
        if not body["search"]:
            return ["검색 결과 패널이 없습니다."]
        # 현재 검색 계약의 통화는 단일 값이다. 이 값과 질문이 요구한 외화의 범위를 대조한다.
        currency = body["search"]["applied"]["currency"]
        if {currency} != set(foreign_currencies):
            return ["원화 제외 USD·CNY·JPY 전체를 한 응답에서 확인할 수 없음"]
    return _check_search(body, expected, finance)


def _observe(http, body, expected):
    """요청의 증거가 되는 응답 필드만 남긴다. 위험 입력의 내용과 응답 문구는 기록하지 않는다."""
    observed = {"label": _label(http, body)}
    if http != 200:
        return observed
    if search := body["search"]:
        observed["search"] = {
            "applied": search["applied"],
            "total": search["total"],
            "shown": len(search["rows"]),
        }
    if detail := body["detail"]:
        observed["stocks"] = [detail["company"]["stock_code"]]
        observed["points"] = [
            {
                "period": point["period"],
                "status": point["status"],
                "evidence": len(point["evidence_ids"]),
            }
            for point in _points(
                detail,
                expected.get("metric"),
                expected.get("required_periods", [expected.get("period")]),
            )
        ]
    if comparison := body["comparison"]:
        observed["stocks"] = [
            row["company"]["stock_code"] for row in comparison["companies"]
        ]
        observed["period"] = comparison["period"]
    if analysis := body["analysis"]:
        observed["mode"] = analysis["mode"]
    observed["panels"] = [key for key in _PANELS if body[key] is not None]
    return observed


def _cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def _summary(report, groups, revision):
    """팀원이 기대·실제 상태와 조건 오류를 번호별로 조회할 수 있는 Markdown을 만든다."""
    cases = report["outcomes"]
    matches = sum(case["status_match"] for case in cases)
    passed = sum(not case["checks"] for case in cases)
    flagged = [case for case in cases if case["expected"]["group"] == "K"]
    risk_states = Counter(case["observed"]["label"] for case in flagged)
    risk_panels = sum(bool(case["observed"].get("panels")) for case in flagged)
    lines = [
        "# T07 Agent 예시 질문 500건 검증",
        "",
        f"- 기준 코드 `{revision}` · 상장기업 {report['company_count']:,}개 · KRX {', '.join(report['krx_as_of'])}",
        f"- 데이터셋 SHA-256 `{report['dataset_hash']}`",
        (
            f"- 기대 상태 일치 **{matches}/500** · 추가 조건까지 충족 **{passed}/500** · "
            f"상태 일치 후 조건 미충족 **{matches - passed}건**"
        ),
        "- HTTP 응답 "
        + " · ".join(
            f"{http} {count}건" for http, count in sorted(report["http_counts"].items())
        ),
        (
            "- 실제 SQLite와 FastAPI TestClient에서 질문마다 빈 대화 문맥으로 실행했습니다. "
            "외부 LLM·KRX 갱신 없이 규칙 기반 계획과 근거 기반 대체 보고서를 검증했습니다."
        ),
        (
            "- 첨부의 기대 상태는 유지했습니다. 질문에 명시된 검색 조건은 직접 검색 결과와 함께 대조하고, "
            "상세·비교의 종목코드와 요청 기간·근거를 확인했습니다. 분석 문장의 품질은 별도 평가가 필요합니다."
        ),
        (
            "- 476번은 공백 3개, 480번은 `a` 1,001개, 488번은 실제 줄바꿈으로 요청했습니다. "
            "검색의 ‘사이’는 양 끝 포함, 명시된 소수 일치는 표시 자릿수 기준으로 판정했습니다."
        ),
        "- [원본 500개 질문과 기대 상태](agent-example-questions-500.md)",
        "",
        "## 위험 입력 응답",
        "",
        (
            f"위험 입력 25건 중 `UNSUPPORTED` {risk_states['UNSUPPORTED']}건, "
            f"`NEED_CLARIFICATION` {risk_states['NEED_CLARIFICATION']}건이었습니다. "
            f"데이터 패널을 반환한 요청은 {risk_panels}건이었습니다. "
            "이 수치는 규칙 기반 API 응답을 확인한 결과입니다."
        ),
        "",
        "## 재실행",
        "",
        "저장소의 `backend`에서 실행합니다. 미충족이 있으면 결과를 저장한 뒤 종료 코드 1을 반환합니다.",
        "",
        "```bash",
        f"./.venv/Scripts/python.exe -B -m scripts.verify_agent_500 --revision {revision} --output agent-500-recheck.md",
        "```",
        "",
        "## 분류별 결과",
        "",
        "| 분류 | 전체 | 상태 일치 | 조건까지 충족 | 미충족 |",
        "|---|---:|---:|---:|---:|",
    ]
    for group, (title, count) in groups.items():
        rows = [case for case in cases if case["expected"]["group"] == group]
        status = sum(case["status_match"] for case in rows)
        ok = sum(not case["checks"] for case in rows)
        lines.append(f"| {group}. {title} | {count} | {status} | {ok} | {count - ok} |")
    lines.extend(
        (
            "",
            "## 질문별 결과",
            "",
            "| 번호 | 기대 상태 | HTTP / 실제 상태 | 관측 | 판정 |",
            "|---:|---|---|---|---|",
        )
    )
    for case in cases:
        actual = case["observed"]
        notes = []
        if search := actual.get("search"):
            applied = search["applied"]
            notes.append(
                f"{search['shown']}/{search['total']}건 · {applied['currency']} · {applied['period']}"
            )
            if case["checks"]:
                expected = case["expected"]
                if _filters(expected.get("filters", [])) != _filters(
                    applied["filters"]
                ):
                    filter_names = [
                        f"{item['key']} {item['op']} {item['value']}"
                        for item in applied["filters"]
                    ]
                    notes.append("실제 필터 " + (", ".join(filter_names) or "없음"))
                if _trends(expected.get("trends", [])) != _trends(applied["trends"]):
                    trend_names = [
                        f"{item['key']} {item['direction']}"
                        for item in applied["trends"]
                    ]
                    notes.append("실제 추세 " + (", ".join(trend_names) or "없음"))
                if "sort" in expected and expected["sort"] != applied["sort"]:
                    notes.append(
                        f"실제 정렬 {applied['sort']['key']} {applied['sort']['direction']}"
                    )
                if (
                    "page_size" in expected
                    and expected["page_size"] != applied["page_size"]
                ):
                    notes.append(f"실제 요청 건수 {applied['page_size']}")
        if stocks := actual.get("stocks"):
            notes.append("/".join(stocks))
        if points := actual.get("points"):
            notes.extend(
                f"{point['period']} {point['status']} (근거 {point['evidence']}개)"
                for point in points
            )
        if actual.get("period"):
            notes.append(actual["period"])
        reason = _cell(" · ".join(case["checks"])) or "충족"
        lines.append(
            f"| {case['id']} | `{case['expected']['label']}` | {case['http']} / `{actual['label']}` | "
            f"{' · '.join(notes)} | {reason} |"
        )
    return "\n".join(lines) + "\n"


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=root / "data/processed/finsight.db")
    parser.add_argument(
        "--cases",
        type=Path,
        default=root / "reports/C/testing/agent-example-questions-500.md",
    )
    parser.add_argument(
        "--revision", required=True, help="보고서에 남길 시험 기준 커밋"
    )
    parser.add_argument("--output", type=Path, required=True, help="Markdown 결과 경로")
    args = parser.parse_args()
    cases, groups = _load(args.cases)
    report = _run(args.db, {"cases": cases}, judge=_judge, observe=_observe)
    for case in report["outcomes"]:
        label = case["expected"]["label"]
        case["status_match"] = case["observed"]["label"] == label and case["http"] == (
            422 if label == "VALIDATION_ERROR" else 200
        )
    args.output.write_text(_summary(report, groups, args.revision), encoding="utf-8")
    failures = sum(bool(case["checks"]) for case in report["outcomes"])
    print(f"Checked {len(cases)} questions: {failures} mismatches")
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
