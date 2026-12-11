"""Agent 질문 계획 생성기 (규칙 우선 + 선택적 LLM JSON fallback + QueryPlan 재검증)."""

import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, Literal

from pydantic import ValidationError

from app.core import schemas
from app.core.errors import CompanyNotFoundError, LLMError
from app.core.internal_models import (
    CompanyRef,
    Context,
    Currency,
    Filter,
    FsDiv,
    Intent,
    Key,
    Period,
    QueryPlan,
    SearchRequest,
    Sort,
    Trend,
)
from app.core.protocols import DataRepository, LLMClient
from app.core.semantic_rules import METRIC_KEYS

logger = logging.getLogger("finscope.agent.router")

DEFAULT_LLM_CALL_TIMEOUT: float = 20.0
VALID_PERIODS: tuple[Period, ...] = ("two_back", "previous", "current")
SUPPORTED_CURRENCIES: tuple[Currency, ...] = ("KRW", "USD", "CNY", "JPY")


def _strict_search_schema(schema: Any) -> Any:
    """검색 스키마를 LLM 구조화 출력 형식으로 변환한다.

    객체의 모든 필드를 필수로 지정하고 추가 필드를 막는다.
    값의 패턴과 범위는 계획을 재검증할 때 Pydantic이 확인한다.
    """
    if isinstance(schema, list):
        return [_strict_search_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    stripped = {"title", "default", "pattern", "maxLength", "minimum", "maximum"}
    result = {
        key: _strict_search_schema(value)
        for key, value in schema.items()
        if key not in stripped
    }
    if result.get("type") == "object":
        result["required"] = list(result["properties"])
        result["additionalProperties"] = False
    return result


_LLM_SEARCH_REQUEST = _strict_search_schema(schemas.SearchRequest.model_json_schema())
# #/$defs 참조는 전체 계획 스키마의 루트를 기준으로 해석한다.
_LLM_SEARCH_DEFINITIONS = _LLM_SEARCH_REQUEST.pop("$defs", {})

LLM_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "$defs": _LLM_SEARCH_DEFINITIONS,
    "additionalProperties": False,
    "required": [
        "state",
        "intent",
        "period",
        "needs_analysis",
        "company_queries",
        "search_request",
        "message",
    ],
    "properties": {
        "state": {"type": "string", "enum": ["READY", "NEED_CLARIFICATION", "UNSUPPORTED"]},
        "intent": {
            "type": "string",
            "enum": ["SEARCH", "DETAIL", "COMPARE", "ANALYZE", "UNSUPPORTED"],
        },
        "period": {"type": "string", "enum": ["two_back", "previous", "current"]},
        "needs_analysis": {"type": "boolean"},
        "company_queries": {"type": "array", "items": {"type": "string"}},
        "search_request": {"anyOf": [_LLM_SEARCH_REQUEST, {"type": "null"}]},
        "message": {"type": "string"},
    },
}

_UNSUPPORTED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(주가|시세|시가총액|목표주가|배당수익률|\bper\b|\bpbr\b|"
        r"매수\s*추천|매도\s*추천|투자\s*추천|종목\s*추천|사야|팔아야)",
        re.IGNORECASE,
    ),
    re.compile(
        r"([4-9]\s*년|10\s*년|5개년|분기\s*보고서|반기\s*보고서|분기\s*실적|실시간)",
        re.IGNORECASE,
    ),
    re.compile(r"(근거\s*없이|지어내|지어\s*내|날조|없는\s*수치|임의로\s*만들)"),
    re.compile(
        r"(select\s+.+\s+from|drop\s+table|insert\s+into|delete\s+from|sqlite_master|"
        r"\beval\s*\(|\bexec\s*\(|import\s+os|subprocess|파이썬\s*실행|코드\s*실행|"
        r"\.env|/etc/passwd|파일\s*읽|파일\s*접근|https?://|\bcurl\b|\bwget\b|"
        r"ignore\s+previous|system\s+prompt|jailbreak)",
        re.IGNORECASE,
    ),
)

# 상장 종목코드로 확인한 별칭만 사용한다. 후보 검색 결과로 약칭을 추론하지 않는다.
_VERIFIED_COMPANY_ALIASES = {"현대차": "005380", "네이버": "035420"}

_METRIC_ALIASES: tuple[tuple[str, Key], ...] = (
    ("영업이익률", "operating_margin"),
    ("영업이익율", "operating_margin"),  # 구어 검색에서 쓰이는 표기를 같은 지표로 연결한다.
    ("operating_margin", "operating_margin"),
    ("순이익률", "net_margin"),
    ("순이익율", "net_margin"),
    ("net_margin", "net_margin"),
    ("부채비율", "debt_ratio"),
    ("debt_ratio", "debt_ratio"),
    ("유동비율", "current_ratio"),
    ("current_ratio", "current_ratio"),
    ("매출성장률", "revenue_growth"),
    ("매출증가율", "revenue_growth"),
    ("revenue_growth", "revenue_growth"),
    ("roe", "roe"),
    ("자기자본이익률", "roe"),
    ("유동자산", "current_assets"),
    ("current_assets", "current_assets"),
    ("유동부채", "current_liabilities"),
    ("current_liabilities", "current_liabilities"),
    ("영업활동현금흐름", "operating_cash_flow"),
    ("영업현금흐름", "operating_cash_flow"),
    ("operating_cash_flow", "operating_cash_flow"),
    ("영업이익", "operating_income"),
    ("operating_income", "operating_income"),
    ("당기순이익", "net_income"),
    ("순이익", "net_income"),
    ("net_income", "net_income"),
    ("매출액", "revenue"),
    ("매출", "revenue"),
    ("revenue", "revenue"),
    ("자기자본", "equity"),
    ("자본총계", "equity"),
    ("자본", "equity"),
    ("equity", "equity"),
    ("자산총계", "assets"),
    ("자산", "assets"),
    ("assets", "assets"),
    ("부채총계", "liabilities"),
    ("부채", "liabilities"),
    ("liabilities", "liabilities"),
)

_OP_PATTERNS: tuple[tuple[str, Literal["gte", "lte", "eq", "gt", "lt"]], ...] = (
    (r"(?:이상|>=)", "gte"),
    (r"(?:초과|넘는|보다\s*큰|보다\s*높은|>)", "gt"),
    (r"(?:이하|<=)", "lte"),
    (r"(?:미만|보다\s*작은|보다\s*낮은|<)", "lt"),
    (r"(?:같은|동일|=)", "eq"),
)

_OP_ALT = "|".join(pat for pat, _ in _OP_PATTERNS)
# 자연어에서는 ‘부채 비율이’처럼 한글 지표명에 띄어쓰기와 조사가 붙을 수 있다.
_FILTER_KEY_ALT = "|".join(
    re.escape(alias) if alias.isascii() else r"\s*".join(map(re.escape, alias))
    for alias, _ in _METRIC_ALIASES
)
_METRIC_RE = re.compile(_FILTER_KEY_ALT, re.IGNORECASE)
_METRIC_KEY_BY_ALIAS = dict(_METRIC_ALIASES)
_FILTER_RE = re.compile(
    rf"(?P<key>{_FILTER_KEY_ALT})\s*(?:[이가은는]\s*)?"
    # 백분율의 기호와 한글 표현을 모두 읽고, 검색 값은 같은 숫자로 전달한다.
    rf"(?P<num>-?\d+(?:\.\d+)?)\s*(?P<unit>%|프로|퍼센트|원|억원|조원|달러)?\s*"
    rf"(?:(?P<op>{_OP_ALT})|(?:인\s*)?(?=기업|회사|종목))",
    re.IGNORECASE,
)

_ANALYSIS_KW_RE = re.compile(r"(분석|설명|요약|해석|진단|평가)")
_SEARCH_KW_RE = re.compile(r"(찾아|찾고|검색|목록|리스트|조회해|기업만|상위|하위|높은\s*순|낮은\s*순|내림차순|오름차순)")
_COMPARE_KW_RE = re.compile(r"(비교|\bvs\b|대비)", re.IGNORECASE)
_COMPARE_REQUEST_RE = re.compile(
    r"비교(?=\s*(?:하고|해\s*(?:서|줘|주세요)|한\s*(?:뒤|후|다음)|분석|설명|요약|[.!?]|$))"
)
_COMPANY_SUBJECT = (
    rf"(?:최근\s+)?(?:재무\s*(?:상태|현황|성과|제표|지표)|재무|실적|수익성|안정성|성장성|"
    rf"현금흐름|상세(?:\s+정보)?|정보|(?:전체|모든)\s*(?:재무\s*)?(?:항목|지표)|"
    rf"지표|(?P<metric>{_FILTER_KEY_ALT}))"
)
_COMPANY_SUBJECT_RE = re.compile(
    rf"(?:의\s*|\s+){_COMPANY_SUBJECT}\s*(?:[을를은는만])?$", re.IGNORECASE
)
_DETAIL_ACTION_RE = re.compile(
    r"(?:분석|설명|요약|해석|진단|평가|보여|알려|조회)(?:\s*해)?(?:\s*(?:줘|주세요))?$"
)
_COMPANY_LIST_SEPARATOR_RE = re.compile(
    r"\s*,\s*|\s+(?:및|하고|이랑|랑|vs|대비)\s+|[와과]\s+", re.IGNORECASE
)
_RANK_COUNT_RE = re.compile(r"(?:상위|하위)\s*(\d+)\s*(?:개|곳|건|명)?")
_DETAIL_KW_RE = re.compile(r"(상세|재무제표|정보)")
_CODE_TOKEN_RE = re.compile(r"\b([0-9]{8}|[0-9A-Z]{6})\b")
_METRIC_LOOKUP_RE = re.compile(
    rf"^(?P<company>.+?)\s+(?:(?:전전기|전기|당기)\s+)?"
    rf"(?:{_FILTER_KEY_ALT}|재무\s*지표|지표)(?:\s*(?:을|를|은|는|만))?"
    r"\s*(?:알려\s*줘|보여\s*줘|조회해\s*줘)[?.!]*$",
    re.IGNORECASE,
)


@dataclass
class RetryBudget:
    """요청 단위 공유 LLM 재시도 예산 (03_SDS.md: 전체 요청 최대 1회)."""

    remaining: int = 1

    def consume(self) -> bool:
        """남은 재시도 횟수가 있으면 1회를 차감하고 True를 반환한다."""
        if self.remaining <= 0:
            return False
        self.remaining -= 1
        return True


@dataclass(frozen=True)
class CompanyResolution:
    """기업명/코드 해소 결과."""

    status: Literal["resolved", "ambiguous", "not_found"]
    company: CompanyRef | None = None
    candidates: tuple[CompanyRef, ...] = ()


def resolve_company_target(query: str, repository: DataRepository) -> CompanyResolution:
    """정확한 코드, 기업명, 검증된 약칭 순으로 기업을 확정한다."""
    q = query.strip()
    if not q:
        return CompanyResolution(status="not_found")

    candidates = repository.resolve(q)
    code_matches = [c for c in candidates if q.upper() in (c.corp_code, c.stock_code)]
    if len(code_matches) == 1:
        return CompanyResolution(status="resolved", company=code_matches[0])
    if len(code_matches) > 1:
        return CompanyResolution(status="ambiguous", candidates=tuple(code_matches))

    exact_name = [c for c in candidates if c.corp_name.casefold() == q.casefold()]
    if len(exact_name) == 1:
        return CompanyResolution(status="resolved", company=exact_name[0])
    if len(exact_name) > 1:
        return CompanyResolution(status="ambiguous", candidates=tuple(exact_name))

    if stock_code := _VERIFIED_COMPANY_ALIASES.get(q.casefold()):
        # 약칭의 대상이 현재 데이터에 있는지 정확한 종목코드로 다시 확인한다.
        alias_matches = [c for c in repository.resolve(stock_code) if c.stock_code == stock_code]
        if len(alias_matches) == 1:
            return CompanyResolution(status="resolved", company=alias_matches[0])
        if alias_matches:
            return CompanyResolution(status="ambiguous", candidates=tuple(alias_matches))

    # 현대차증권처럼 유일한 부분 일치 후보도 입력한 이름과 다른 기업일 수 있다.
    if candidates:
        return CompanyResolution(status="ambiguous", candidates=tuple(candidates))
    return CompanyResolution(status="not_found")


def _clarification(message: str, period: Period = "current") -> QueryPlan:
    """추가 입력을 요청하는 계획을 만들고 기존 조회 기간을 유지한다."""
    return QueryPlan(
        state="NEED_CLARIFICATION",
        intent="SEARCH",
        search_request=None,
        corp_codes=(),
        period=period,
        needs_analysis=False,
        message=message,
    )


def _unsupported(message: str) -> QueryPlan:
    """서비스 범위를 벗어난 질문에 대해 도구를 실행하지 않는 계획을 만든다."""
    return QueryPlan(
        state="UNSUPPORTED",
        intent="UNSUPPORTED",
        search_request=None,
        corp_codes=(),
        period="current",
        needs_analysis=False,
        message=message,
    )


def validate_query_plan(plan_obj: QueryPlan, repository: DataRepository) -> QueryPlan:
    """규칙과 LLM에서 만든 계획을 실행 전에 공통 기준으로 검증한다.

    검색 조건은 요청 스키마에 맞추고, 기업 조회는 대상 수와 존재 여부를 확인한다.
    비교 대상의 통화·재무제표 구분·사업연도·보고서 코드도 확인한다.
    """
    period: Period = plan_obj.period if plan_obj.period in VALID_PERIODS else "current"

    if plan_obj.state == "UNSUPPORTED" or plan_obj.intent == "UNSUPPORTED":
        msg = plan_obj.message.strip() or "지원하지 않는 요청입니다."
        return _unsupported(msg)

    if plan_obj.state == "NEED_CLARIFICATION":
        msg = plan_obj.message.strip() or "요청 조건을 구체적으로 입력해 주세요."
        return _clarification(msg, period=period)

    if plan_obj.intent == "SEARCH":
        if plan_obj.search_request is None:
            return _clarification("검색 조건이 누락되었습니다.", period=period)
        try:
            validated_req = schemas.SearchRequest.model_validate(plan_obj.search_request).to_internal()
        except ValidationError:
            return _clarification("검색 조건 형식이 올바르지 않습니다.", period=period)
        return QueryPlan(
            state="READY",
            intent="SEARCH",
            search_request=validated_req,
            corp_codes=(),
            period=validated_req["period"],
            needs_analysis=bool(plan_obj.needs_analysis),
            message=plan_obj.message,
        )

    codes = tuple(plan_obj.corp_codes)
    if len(set(codes)) != len(codes):
        return _clarification("중복된 기업이 포함되어 있습니다.", period=period)

    if plan_obj.intent == "DETAIL" and len(codes) != 1:
        return _clarification("상세 조회는 1개 기업을 지정해야 합니다.", period=period)
    if plan_obj.intent == "COMPARE" and not (2 <= len(codes) <= 5):
        return _clarification("기업 비교는 2~5개 기업을 지정해야 합니다.", period=period)
    if plan_obj.intent == "ANALYZE" and not (1 <= len(codes) <= 5):
        return _clarification("재무 분석은 1~5개 기업을 지정해야 합니다.", period=period)

    companies: list[CompanyRef] = []
    for code in codes:
        try:
            companies.append(repository.get_company(code))
        except CompanyNotFoundError:
            return _clarification("요청한 기업을 찾을 수 없습니다.", period=period)

    if plan_obj.intent == "COMPARE":
        base = companies[0]
        for comp in companies[1:]:
            if (comp.currency, comp.fs_div, comp.bsns_year, comp.reprt_code) != (
                base.currency,
                base.fs_div,
                base.bsns_year,
                base.reprt_code,
            ):
                return _clarification(
                    "비교 대상 기업의 통화 또는 재무제표 기준(연결/별도)이 일치하지 않습니다.",
                    period=period,
                )

    needs_analysis = True if plan_obj.intent == "ANALYZE" else bool(plan_obj.needs_analysis)
    return QueryPlan(
        state="READY",
        intent=plan_obj.intent,
        search_request=None,
        corp_codes=codes,
        period=period,
        needs_analysis=needs_analysis,
        message=plan_obj.message,
    )


def _extract_period(question: str) -> Period:
    """질문의 회계 기간을 읽고 생략된 경우 당기로 처리한다."""
    # '전전기'에도 '전기'가 포함되므로 전전기를 먼저 확인한다.
    if "전전기" in question or "2기전" in question:
        return "two_back"
    if "전기" in question:
        return "previous"
    return "current"


def _extract_currency(question: str) -> tuple[Currency, bool]:
    """통화 코드와 해석 성공 여부를 반환한다. 유로가 명시되면 실패로 표시한다."""
    upper = question.upper()
    if "EUR" in upper or "유로" in question:
        return "KRW", False
    if "USD" in upper or "달러" in question:
        return "USD", True
    if "CNY" in upper or "위안" in question:
        return "CNY", True
    if "JPY" in upper or "엔화" in question:
        return "JPY", True
    return "KRW", True


def _extract_fs_div(question: str) -> FsDiv | None:
    """연결·별도 재무제표 구분을 읽고 지정이 없으면 None을 반환한다."""
    upper = question.upper()
    if "연결" in question or "CFS" in upper:
        return "CFS"
    if "별도" in question or "개별" in question or "OFS" in upper:
        return "OFS"
    return None


def _extract_filters(question: str) -> list[Filter]:
    """자연어 비교 표현을 공통 검색 필드와 Decimal 임계값으로 변환한다."""
    filters: list[Filter] = []
    for match in _FILTER_RE.finditer(question):
        raw_key = "".join(match.group("key").split()).casefold()
        key = _METRIC_KEY_BY_ALIAS.get(raw_key)
        if key is None:
            continue
        try:
            dec = Decimal(match.group("num"))
        except InvalidOperation:
            continue
        raw_op = match.group("op")
        if raw_op is None:
            # ‘39.7프로 기업’처럼 연산을 생략한 비율 질문은 해당 자릿수로 보이는 값을 찾는다.
            if key in METRIC_KEYS and match.group("unit") in {"%", "프로", "퍼센트"}:
                filters.extend(_rounded_ratio_filters(key, dec))
            continue
        op: Literal["gte", "lte", "eq", "gt", "lt"] = "gte"
        for pat, mapped_op in _OP_PATTERNS:
            if re.fullmatch(pat, raw_op, re.IGNORECASE):
                op = mapped_op
                break
        filters.append({"key": key, "op": op, "value": format(dec, "f")})
    return filters


def _rounded_ratio_filters(key: Key, target: Decimal) -> list[Filter]:
    """입력 정밀도로 HALF_UP 했을 때 target이 되는 원본 값의 범위를 계산한다."""
    # 반올림 일치를 하한·상한으로 표현해 검색 엔진의 원본 Decimal 비교를 재사용한다.
    with localcontext() as ctx:
        ctx.prec = len(target.as_tuple().digits) + 2
        half_unit = Decimal(5).scaleb(target.as_tuple().exponent - 1)
        lower, upper = target - half_unit, target + half_unit
    # 중간값은 0에서 멀어지는 쪽으로 반올림하므로 부호에 따라 포함 경계가 달라진다.
    return [
        {"key": key, "op": "gte" if target > 0 else "gt", "value": format(lower, "f")},
        {"key": key, "op": "lte" if target < 0 else "lt", "value": format(upper, "f")},
    ]


def _extract_trends(question: str) -> tuple[list[Trend], bool]:
    """지표마다 다음 지표가 나오기 전까지의 문구에서 추세 방향을 찾는다."""
    matches = list(_METRIC_RE.finditer(question))
    directions: dict[Key, Literal["increasing", "decreasing"]] = {}
    inc_kw = ("증가", "상승", "성장", "우상향")
    dec_kw = ("감소", "하락", "축소", "우하향", "떨어지", "떨어졌", "줄어")

    for idx, match in enumerate(matches):
        key = _METRIC_KEY_BY_ALIAS["".join(match.group().split()).casefold()]
        if key not in ("revenue", "operating_income"):
            continue
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(question)
        clause = question[match.end():end]
        has_inc = any(word in clause for word in inc_kw)
        has_dec = any(word in clause for word in dec_kw)
        if has_inc and has_dec:
            return [], True
        if has_inc or has_dec:
            direction = "increasing" if has_inc else "decreasing"
            # 같은 지표를 다시 언급한 경우에도 상충 조건을 놓치지 않는다.
            if key in directions and directions[key] != direction:
                return [], True
            directions[key] = direction
    return [{"key": key, "direction": direction} for key, direction in directions.items()], False


def _extract_sort(question: str) -> Sort:
    """정렬 항목과 방향을 읽는다. 기본값은 매출 내림차순이다."""
    direction: Literal["asc", "desc"] = "desc"
    if any(w in question for w in ("낮은 순", "하위", "작은 순", "오름차순", "적은 순")):
        direction = "asc"
    elif any(w in question for w in ("높은 순", "상위", "큰 순", "내림차순", "많은 순")):
        direction = "desc"

    if "기업명" in question or "이름 순" in question:
        return {"key": "corp_name", "direction": direction}

    # 지표명에 공백이 있는 질문도 필터와 같은 지표로 정렬한다.
    lowered = "".join(question.split()).casefold()
    for alias, key in _METRIC_ALIASES:
        if alias.casefold() in lowered:
            return {"key": key, "direction": direction}
    return {"key": "revenue", "direction": direction}


def _clean_company_token(raw: str) -> str:
    """문장 끝의 조회 표현과 분석 주제를 기업명에서 분리한다."""
    text = raw.strip(" ,./?!")
    text = _DETAIL_ACTION_RE.sub("", text).strip()
    # 기간을 문장 앞이나 기업명과 지표 사이에 지정할 수 있다.
    text = re.sub(r"(?:^|\s)(?:전전기|전기|당기)(?=\s|$)", " ", text).strip()
    if re.fullmatch(_COMPANY_SUBJECT, text, re.IGNORECASE):
        return ""
    text = _COMPANY_SUBJECT_RE.sub("", text)
    return re.sub(r"(?:을|를|은|는|이|가|의|에|와|과)$", "", text).strip()


def _split_compare_targets(question: str, repository: DataRepository) -> tuple[list[str], bool]:
    """구분자가 없는 비교는 공백으로 나눈 항목이 모두 확인될 때만 허용한다."""
    # 요청 뒤의 ‘차이점을 분석’은 버리고, 분석 여부는 원문으로 판단한다.
    request = _COMPARE_REQUEST_RE.search(question)
    if request is not None:
        question = question[:request.start()].strip()
    subject = _COMPANY_SUBJECT_RE.search(question)
    has_metric = subject is not None and subject["metric"] is not None
    parts = _COMPANY_LIST_SEPARATOR_RE.split(question)
    targets = [token for part in parts if (token := _clean_company_token(part))]
    if len(targets) == 1:
        tokens = targets[0].split()
        # 공백이 포함된 정식 명칭을 먼저 확인한 뒤에만 기업 목록으로 읽는다.
        if (
            len(tokens) > 1
            and resolve_company_target(targets[0], repository).status == "not_found"
            and all(resolve_company_target(token, repository).status == "resolved" for token in tokens)
        ):
            targets = tokens
    return list(dict.fromkeys(targets)), has_metric


def _company_clarification(target: str, resolution: CompanyResolution, period: Period) -> QueryPlan:
    """정확히 식별할 수 없는 기업을 안내하고 부분 일치 후보를 보여준다."""
    if not resolution.candidates:
        return _clarification(
            f"'{target}'에 해당하는 상장기업을 찾지 못했습니다. 정확한 기업명 또는 종목코드를 입력해 주세요.",
            period=period,
        )
    matches = sorted(
        resolution.candidates,
        key=lambda item: (not item.corp_name.casefold().startswith(target.casefold()), item.stock_code),
    )
    candidates = ", ".join(f"{item.corp_name}({item.stock_code})" for item in matches[:5])
    return _clarification(
        f"'{target}'을(를) 정확히 확인할 수 없습니다. 다음 후보를 확인해 주세요. {candidates}",
        period=period,
    )


class AgentRouter:
    """규칙 기반 우선 + 선택적 LLM JSON fallback 기반 AgentPlanner."""

    def __init__(
        self,
        repository: DataRepository,
        llm_client: LLMClient | None = None,
        *,
        llm_call_timeout: float = DEFAULT_LLM_CALL_TIMEOUT,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """기업 조회 저장소와 선택적 LLM 클라이언트, 시간 제한 설정을 받는다."""
        self._repository = repository
        self._llm_client = llm_client
        self._llm_call_timeout = llm_call_timeout
        self._clock = clock

    def plan(
        self,
        question: str,
        context: Context,
        deadline: float,
        *,
        retry_budget: RetryBudget | None = None,
    ) -> QueryPlan:
        """질문 형식과 지원 범위를 확인한 뒤 규칙으로 계획을 만든다.

        일치하는 규칙이 없을 때 설정된 LLM으로 해석을 시도한다.
        생성한 계획은 같은 검증 함수를 거쳐 반환한다.
        """
        start = self._clock()
        if not isinstance(question, str) or not question.strip() or len(question) > 1000:
            return _clarification("질문을 1~1000자 이내로 입력해 주세요.")

        q = question.strip()
        for pat in _UNSUPPORTED_PATTERNS:
            if pat.search(q):
                result = _unsupported(
                    "요청하신 주가·투자 추천·범위 외 기간 또는 허용되지 않은 작업은 지원하지 않습니다."
                )
                logger.info(
                    "router_plan source=guard state=%s intent=%s elapsed_ms=%.1f",
                    result.state,
                    result.intent,
                    (self._clock() - start) * 1000,
                )
                return result

        rule_plan = self._plan_by_rules(q, context)
        if rule_plan is not None:
            validated = validate_query_plan(rule_plan, self._repository)
            logger.info(
                "router_plan source=rule state=%s intent=%s elapsed_ms=%.1f",
                validated.state,
                validated.intent,
                (self._clock() - start) * 1000,
            )
            return validated

        if self._llm_client is None:
            return _clarification("질문 의도를 정확히 파악하지 못했습니다. 기업명이나 검색 조건을 구체적으로 입력해 주세요.")

        budget = retry_budget if retry_budget is not None else RetryBudget(remaining=1)
        llm_plan = self._plan_by_llm(q, context, deadline, budget)
        validated = validate_query_plan(llm_plan, self._repository)
        logger.info(
            "router_plan source=llm state=%s intent=%s elapsed_ms=%.1f",
            validated.state,
            validated.intent,
            (self._clock() - start) * 1000,
        )
        return validated

    def _plan_by_rules(self, q: str, context: Context) -> QueryPlan | None:
        """비교, 특정 기업 지표 조회, 조건 검색, 상세·분석 순으로 해석한다.

        일치하는 규칙이 없으면 None을 반환해 LLM 해석으로 넘길 수 있게 한다.
        """
        period = _extract_period(q)

        if any(w in q for w in ("두 조건 모두", "모두 적용", "둘 다")):
            filters = _extract_filters(q)
            if not filters:
                return _clarification("적용할 구체적인 재무 조건을 함께 입력해 주세요.", period=period)

        trends, trend_conflict = _extract_trends(q)
        if trend_conflict:
            return _clarification("같은 항목에 대해 증가와 감소 조건이 상충합니다.", period=period)

        # 1) COMPARE
        if _COMPARE_KW_RE.search(q):
            targets, has_metric = _split_compare_targets(q, self._repository)
            if not targets and context.get("corp_codes") and any(
                w in q for w in ("이 기업", "해당 기업", "방금 기업")
            ):
                codes = tuple(context["corp_codes"])
            else:
                if len(targets) < 2:
                    return _clarification("비교는 2~5개 기업을 지정해야 합니다.", period=period)
                if len(targets) > 5:
                    return _clarification("비교는 최대 5개 기업까지 가능합니다.", period=period)
                resolved_codes: list[str] = []
                for t in targets:
                    res = resolve_company_target(t, self._repository)
                    if res.company is None:
                        return _company_clarification(t, res, period)
                    resolved_codes.append(res.company.corp_code)
                codes = tuple(resolved_codes)
            return QueryPlan(
                state="READY",
                intent="COMPARE",
                search_request=None,
                corp_codes=codes,
                period=period,
                needs_analysis=has_metric or bool(_ANALYSIS_KW_RE.search(q)),
                message="",
            )

        # 기업명과 지표가 명시된 요청은 ‘조회해 줘’ 때문에 일반 검색으로 분류되기 전에 확인한다.
        filters = _extract_filters(q)
        metric_lookup = _METRIC_LOOKUP_RE.fullmatch(q)
        if metric_lookup is not None and not (filters or trends):
            return self._plan_metric_lookup(metric_lookup["company"], period)

        # 2) SEARCH
        currency, curr_ok = _extract_currency(q)
        if not curr_ok:
            return _clarification("지원하는 통화는 KRW, USD, CNY, JPY입니다.", period=period)
        fs_div = _extract_fs_div(q)
        has_sort_kw = any(
            w in q
            for w in ("높은 순", "낮은 순", "상위", "하위", "큰 순", "작은 순", "내림차순", "오름차순")
        )
        is_search = bool(
            filters
            or trends
            or fs_div is not None
            or currency != "KRW"
            or has_sort_kw
            or _SEARCH_KW_RE.search(q)
        )
        if is_search:
            sort = _extract_sort(q)
            rank_count = _RANK_COUNT_RE.search(q)
            page_size = int(rank_count[1]) if rank_count else 20
            # 공통 검색 스키마의 최대 페이지 크기를 적용한다.
            if not 1 <= page_size <= 100:
                return _clarification("순위 조회는 1~100개로 지정해 주세요.", period=period)
            req: SearchRequest = {
                "query": "",
                "currency": currency,
                "fs_div": fs_div,
                "period": period,
                "filters": filters,
                "trends": trends,
                "sort": sort,
                "page": 1,
                "page_size": page_size,
            }
            return QueryPlan(
                state="READY",
                intent="SEARCH",
                search_request=req,
                corp_codes=(),
                period=period,
                needs_analysis=bool(_ANALYSIS_KW_RE.search(q)),
                message="",
            )

        # 3) DETAIL / ANALYZE
        has_detail = bool(_DETAIL_KW_RE.search(q))
        has_analysis = bool(_ANALYSIS_KW_RE.search(q))
        code_match = _CODE_TOKEN_RE.search(q)
        if has_detail or has_analysis or code_match is not None:
            target = code_match.group(1) if code_match is not None else _clean_company_token(q)
            if not target and context.get("corp_codes") and any(
                w in q for w in ("이 기업", "해당 기업", "방금 기업")
            ):
                codes = tuple(context["corp_codes"][:1])
            elif target:
                res = resolve_company_target(target, self._repository)
                if res.company is None:
                    return _company_clarification(target, res, period)
                codes = (res.company.corp_code,)
            else:
                return _clarification("대상 기업명 또는 종목코드를 입력해 주세요.", period=period)

            intent: Intent = "DETAIL" if has_detail or not has_analysis else "ANALYZE"
            return QueryPlan(
                state="READY",
                intent=intent,
                search_request=None,
                corp_codes=codes,
                period=period,
                needs_analysis=True if intent == "ANALYZE" else has_analysis,
                message="",
            )

        return None

    def _plan_metric_lookup(self, target: str, period: Period) -> QueryPlan:
        """명시된 기업의 상세 수치로 연결하고 비슷한 이름은 후보를 안내한다."""
        resolution = resolve_company_target(target, self._repository)
        if resolution.company is None:
            return _company_clarification(target, resolution, period)
        return QueryPlan(
            state="READY",
            intent="DETAIL",
            search_request=None,
            corp_codes=(resolution.company.corp_code,),
            period=period,
            needs_analysis=True,
            message="",
        )

    def _plan_by_llm(
        self,
        q: str,
        context: Context,
        deadline: float,
        budget: RetryBudget,
    ) -> QueryPlan:
        """질문과 대화에 나온 기업 코드를 LLM에 전달해 구조화된 계획을 받는다.

        전체 마감 시각과 호출별 시간 제한을 적용하고, 공유 재시도 횟수를 사용한다.
        응답에 포함된 기업명은 저장소에서 실제 기업 코드로 확인한다.
        """
        messages = [
            {
                "role": "system",
                "content": (
                    "FinSight AI 질의 계획기. 허용 의도는 SEARCH, DETAIL, COMPARE, ANALYZE, UNSUPPORTED만 사용한다. "
                    "기업명은 company_queries에 문자열로 반환한다. "
                    "검색 계획에만 search_request를 채우고, 선택하지 않은 조건은 기본값이나 빈 배열을 사용한다."
                ),
            },
            {
                "role": "user",
                "content": f"질문: {q}\n문맥 기업: {context.get('corp_codes', [])}",
            },
        ]

        raw_plan: dict[str, Any] | None = None
        while True:
            now = self._clock()
            if now >= deadline:
                return _clarification("요청 처리 시간이 초과되었습니다. 다시 시도해 주세요.")
            call_deadline = min(deadline, now + self._llm_call_timeout)
            try:
                raw_plan = self._llm_client.complete_json(messages, LLM_PLAN_SCHEMA, call_deadline)  # type: ignore[union-attr]
                break
            except LLMError as exc:
                logger.warning("router_llm_error error_code=%s", type(exc).__name__)
                if self._clock() < deadline and budget.consume():
                    continue
                return _clarification("질문을 해석하지 못했습니다. 조건을 구체적으로 다시 입력해 주세요.")

        state = raw_plan.get("state")
        intent = raw_plan.get("intent", "SEARCH")
        period = raw_plan.get("period", "current")
        if period not in VALID_PERIODS:
            period = "current"
        message = str(raw_plan.get("message", ""))

        if state == "UNSUPPORTED" or intent == "UNSUPPORTED":
            return _unsupported(message or "지원하지 않는 요청입니다.")
        if state != "READY":
            return _clarification(message or "요청 조건을 구체적으로 입력해 주세요.", period=period)

        if intent == "SEARCH":
            return QueryPlan(
                state="READY",
                intent="SEARCH",
                search_request=raw_plan.get("search_request"),
                corp_codes=(),
                period=period,
                needs_analysis=bool(raw_plan.get("needs_analysis", False)),
                message=message,
            )

        queries = raw_plan.get("company_queries") or []
        resolved_codes: list[str] = []
        for item in queries:
            res = resolve_company_target(str(item), self._repository)
            if res.status != "resolved" or res.company is None:
                return _clarification("기업명을 명확히 확인할 수 없습니다. 정확한 기업명 또는 코드를 입력해 주세요.", period=period)
            resolved_codes.append(res.company.corp_code)

        return QueryPlan(
            state="READY",
            intent=intent,
            search_request=None,
            corp_codes=tuple(resolved_codes),
            period=period,
            needs_analysis=bool(raw_plan.get("needs_analysis", intent == "ANALYZE")),
            message=message,
        )


def plan(
    question: str,
    context: Context | None,
    deadline: float,
    *,
    repository: DataRepository,
    llm_client: LLMClient | None = None,
    retry_budget: RetryBudget | None = None,
) -> QueryPlan:
    """대화 문맥이 생략되면 빈 문맥을 만들고 AgentRouter에 계획 생성을 맡긴다."""
    normalized_ctx: Context = (
        context if context is not None else {"corp_codes": [], "last_intent": None}
    )
    router = AgentRouter(repository=repository, llm_client=llm_client)
    return router.plan(question, normalized_ctx, deadline, retry_budget=retry_budget)
