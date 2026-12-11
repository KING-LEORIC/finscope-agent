"""영어 재무 지표명과 명시적인 검색 조건을 해석한다."""

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Literal

from app.core.internal_models import Currency, Filter, Key, Period, SearchRequest, Sort
from app.core.semantic_rules import METRIC_KEYS

_METRICS: dict[str, Key] = {
    "debt to equity ratio": "debt_ratio",
    "debt ratios": "debt_ratio",
    "debt ratio": "debt_ratio",
    "operating profit margins": "operating_margin",
    "operating profit margin": "operating_margin",
    "operating margins": "operating_margin",
    "operating margin": "operating_margin",
    "net profit margins": "net_margin",
    "net profit margin": "net_margin",
    "net margins": "net_margin",
    "net margin": "net_margin",
    "current ratio": "current_ratio",
    "revenue growth rate": "revenue_growth",
    "revenue growth": "revenue_growth",
    "return on equity": "roe",
    "roe": "roe",
    "operating cash flow": "operating_cash_flow",
    "cash flow from operations": "operating_cash_flow",
    "operating income": "operating_income",
    "operating profit": "operating_income",
    "net income": "net_income",
    "net profit": "net_income",
    "total revenue": "revenue",
    "revenue": "revenue",
    "sales": "revenue",
    "total assets": "assets",
    "assets": "assets",
    "total liabilities": "liabilities",
    "liabilities": "liabilities",
    "total equity": "equity",
    "equity": "equity",
    "current assets": "current_assets",
    "current liabilities": "current_liabilities",
}
_OPERATORS: dict[str, Literal["gte", "lte", "eq", "gt", "lt"]] = {
    "at least": "gte",
    "no less than": "gte",
    "not less than": "gte",
    ">=": "gte",
    "≥": "gte",
    "at most": "lte",
    "no more than": "lte",
    "not more than": "lte",
    "less than or equal to": "lte",
    "up to": "lte",
    "<=": "lte",
    "≤": "lte",
    "greater than or equal to": "gte",
    "over": "gt",
    "above": "gt",
    "greater than": "gt",
    "more than": "gt",
    "exceeds": "gt",
    ">": "gt",
    "under": "lt",
    "below": "lt",
    "less than": "lt",
    "lower than": "lt",
    "<": "lt",
    "exactly": "eq",
    "equal to": "eq",
    "=": "eq",
}
_PERIODS: dict[str, Period] = {
    "current period": "current",
    "current fiscal year": "current",
    "this period": "current",
    "previous period": "previous",
    "prior period": "previous",
    "previous fiscal year": "previous",
    "last fiscal year": "previous",
    "last year": "previous",
    "two periods ago": "two_back",
    "two fiscal periods ago": "two_back",
}
_CURRENCIES: dict[str, Currency] = {
    "krw": "KRW",
    "korean won": "KRW",
    "usd": "USD",
    "us dollars": "USD",
    "jpy": "JPY",
    "japanese yen": "JPY",
    "cny": "CNY",
    "chinese yuan": "CNY",
}


def _alternatives(words: Iterable[str]) -> str:
    return "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))


_METRIC = _alternatives(_METRICS)
_METRIC_RE = re.compile(rf"\b(?:{_METRIC})\b")
_PERIOD = _alternatives(_PERIODS)
_PERIOD_PREFIX = re.compile(rf"^(?:in|for) (?:the )?(?P<period>{_PERIOD}),? ")
_PERIOD_SUFFIX = re.compile(rf" (?:in |for |during )?(?:the )?(?P<period>{_PERIOD})$")
_CURRENCY = _alternatives(_CURRENCIES)
_CURRENCY_SUFFIX = re.compile(
    rf" (?:in|reporting in|denominated in) (?P<currency>{_CURRENCY})$"
)
_ACTION = (
    r"(?:(?:could you )?(?:(?:show|list|find)(?: me)?|screen(?: me| for)?|give me) )?"
)
_COMPANIES = r"(?:companies|firms|stocks|businesses)"
_FILTER_HEAD = re.compile(
    rf"^(?:{_ACTION}(?:all )?(?:listed )?(?:(?P<currency>{_CURRENCY}) )?"
    rf"{_COMPANIES} (?:with|where|whose|that have) |which {_COMPANIES} (?:have|had|report|reported) "
    rf"|(?:are there )?any {_COMPANIES} )"
)
_NUMBER = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
_METRIC_TERM = rf"(?:a |an |the )?(?P<metric>{_METRIC})"
_THRESHOLD = rf"(?P<op>{_alternatives(_OPERATORS)})\s*(?P<value>{_NUMBER})\s*(?:%|percent|per cent)"
_FILTER = re.compile(rf"{_METRIC_TERM}\s*(?:is\s+|of\s+)?{_THRESHOLD}")
# 'below 50% on debt ratio'도 같은 세 필드로 읽고, on 뒤의 지표까지 일치해야 한다.
_REVERSED_FILTER = re.compile(rf"{_THRESHOLD} on {_METRIC_TERM}")
_RANK = re.compile(
    rf"{_ACTION}(?:the )?(?P<direction>top|bottom) (?P<count>\d+) "
    rf"(?:(?P<currency>{_CURRENCY}) )?{_COMPANIES} by (?P<metric>{_METRIC})"
)


def _normalize(text: str) -> str:
    """Match spacing and hyphen variants without changing numbers or comparison operators."""
    text = re.sub(r"(?<=[a-z])[-–](?=[a-z])", " ", text.casefold())
    return " ".join(text.replace("−", "-").split())


def english_metric_keys(question: str) -> set[Key]:
    """Match the longest English metric name, including overlapping terms such as revenue growth."""
    return {
        _METRICS[match.group()] for match in _METRIC_RE.finditer(_normalize(question))
    }


def english_search_request(question: str) -> SearchRequest | None:
    """Parse complete English ratio and ranking requests, leaving other forms to the planner."""
    text = (
        _normalize(question)
        .rstrip(".!?")
        .removeprefix("please ")
        .removesuffix(", please")
        .removesuffix(" please")
    )
    # 상대 연도는 달력 연도가 아니라 데이터에서 선택한 회계 기간으로 해석한다.
    period: Period = "current"
    if prefix := _PERIOD_PREFIX.match(text):
        period = _PERIODS[prefix["period"]]
        text = text[prefix.end() :]
    currency_suffix = _CURRENCY_SUFFIX.search(text)
    if currency_suffix:
        text = text[: currency_suffix.start()]
    if suffix := _PERIOD_SUFFIX.search(text):
        if prefix and _PERIODS[prefix["period"]] != _PERIODS[suffix["period"]]:
            return None
        period = _PERIODS[suffix["period"]]
        text = text[: suffix.start()]
    if currency_suffix is None and (currency_suffix := _CURRENCY_SUFFIX.search(text)):
        text = text[: currency_suffix.start()]

    filters: list[Filter] = []
    sort: Sort = {"key": "revenue", "direction": "desc"}
    page_size = 20
    if rank := _RANK.fullmatch(text):
        currency_prefix = rank["currency"]
        page_size = int(rank["count"]) if len(rank["count"]) <= 3 else 0
        sort = {
            "key": _METRICS[rank["metric"]],
            "direction": "asc" if rank["direction"] == "bottom" else "desc",
        }
    elif head := _FILTER_HEAD.match(text):
        currency_prefix = head["currency"]
        for clause in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", text[head.end() :]):
            match = _FILTER.fullmatch(clause) or _REVERSED_FILTER.fullmatch(clause)
            if match is None or (key := _METRICS[match["metric"]]) not in METRIC_KEYS:
                return None
            # 퍼센트는 0~1 비율로 바꾸지 않는다. 각 비교 연산자도 원문에 맞춘다.
            filters.append(
                {
                    "key": key,
                    "op": _OPERATORS[match["op"]],
                    "value": format(Decimal(match["value"]), "f"),
                }
            )
    else:
        return None
    prefix_currency = _CURRENCIES[currency_prefix] if currency_prefix else None
    suffix_currency = (
        _CURRENCIES[currency_suffix["currency"]] if currency_suffix else None
    )
    # 이름과 코드가 같은 통화면 허용하고, 명시한 두 통화가 다르면 검색을 확정하지 않는다.
    if prefix_currency and suffix_currency and prefix_currency != suffix_currency:
        return None
    return {
        # 이 문법은 전체 기업 스크리닝이며 조건 문구를 회사명 검색에 사용하지 않는다.
        "query": "",
        "currency": prefix_currency or suffix_currency or "KRW",
        "fs_div": None,
        "period": period,
        "filters": filters,
        "trends": [],
        "sort": sort,
        "page": 1,
        "page_size": page_size,
    }
