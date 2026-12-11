"""검증된 재무 사실로 LLM 보고서 또는 규칙 기반 대체 요약을 만든다."""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from statistics import median
from time import monotonic
from typing import Any, Literal

from jsonschema import Draft202012Validator, ValidationError

from app.core.english_finance import english_metric_keys
from app.core.errors import LLMError, LLMInvalidOutputError, LLMTimeoutError
from app.core.internal_models import (
    AnalysisFacts,
    AnalysisResult,
    AnalysisSection,
    CompanyRef,
    CompareResult,
    DetailResult,
    Key,
    Period,
    Value,
)
from app.core.protocols import LLMClient
from app.core.schemas import format_amount, format_ratio
from app.core.semantic_rules import UNIT_WARNING
from app.finance.comparison import RankedValue, rank_comparison
from app.finance.metrics import normalize_period_label
from app.finance.trends import adjacent_change, matches_trend
from app.llm.prompts import (
    ANALYSIS_CAUSE_LIMITATION,
    ANALYSIS_NEUTRAL_SUMMARY,
    ANALYSIS_NEUTRAL_TITLE,
    build_analysis_messages,
    build_analysis_schema,
    build_comparison_overview_schema,
    build_detail_relationship_schema,
)

_LABELS: dict[Key, str] = {
    "assets": "자산총계",
    "liabilities": "부채총계",
    "equity": "자본총계",
    "current_assets": "유동자산",
    "current_liabilities": "유동부채",
    "revenue": "매출액",
    "operating_income": "영업이익",
    "net_income": "당기순이익",
    "operating_cash_flow": "영업활동현금흐름",
    "operating_margin": "영업이익률",
    "net_margin": "순이익률",
    "debt_ratio": "부채비율",
    "current_ratio": "유동비율",
    "revenue_growth": "매출증가율",
    "roe": "ROE",
}
_QUERY_KEYS: dict[str, Key] = {label.casefold(): key for key, label in _LABELS.items()}
_QUERY_KEYS.update(
    {
        "매출": "revenue",
        "순이익": "net_income",
        "순이익율": "net_margin",
        "영업이익율": "operating_margin",
        "매출성장률": "revenue_growth",
        "영업현금흐름": "operating_cash_flow",
    }
)
# 긴 항목명을 먼저 매칭해 영업이익률을 영업이익으로도 읽는 일을 막는다.
_KEY_PATTERN = re.compile(
    "|".join(
        # '당기 순이익률'은 기간이 붙은 비율이다. 순이익 금액으로 범위를 바꾸지 않는다.
        re.escape(label) + (r"(?![률율])" if label == "당기순이익" else "")
        for label in sorted(_QUERY_KEYS, key=len, reverse=True)
    )
)
_TREND_CUES = (
    "추세",
    "전전기부터",
    "세 기간",
    "3기간",
    "최근 3개년",
    "증가했",
    "감소했",
    "늘었",
    "줄었",
)
_PERIOD_NAMES: dict[Period, str] = {
    "two_back": "전전기",
    "previous": "전기",
    "current": "당기",
}
_PRIORITY = {
    key: index
    for index, key in enumerate(
        (
            "revenue",
            "operating_income",
            "operating_margin",
            "net_income",
            "revenue_growth",
            "roe",
        )
    )
}
_COMPARISON_GROUPS: tuple[tuple[str, tuple[Key, ...]], ...] = (
    ("규모와 성장", ("revenue", "assets", "equity", "revenue_growth")),
    (
        "이익과 수익성",
        ("operating_income", "net_income", "operating_margin", "net_margin", "roe"),
    ),
    (
        "재무 안정성과 유동성",
        (
            "liabilities",
            "debt_ratio",
            "current_assets",
            "current_liabilities",
            "current_ratio",
        ),
    ),
    ("현금 창출", ("operating_cash_flow",)),
)
_PEER_COMPARISON_KEYS: tuple[Key, ...] = (
    "revenue",
    "operating_margin",
    "debt_ratio",
    "current_ratio",
)
_REPORT_CALCULATION = Context(prec=50, rounding=ROUND_HALF_UP)
_ALL_COMPARISON_KEYS = frozenset(_LABELS)
_ALL_COMPARISON_REQUEST = re.compile(
    r"(?:전체|모든|전s*항목|15s*개)\s*(?:(?:재무\s*)?(?:항목|지표))?(?!\s*(?:말고|제외|빼고))"
    r"(?=\s*(?:[을를도]?\s*(?:다\s*|모두\s*)?(?:보여|비교|분석|정리|알려)|[.!?]|$))|빠짐없이"
)
_DIFFERENCE_REQUEST = re.compile(r"차이|격차|대비|%\s*p", re.IGNORECASE)
_MISSING_REASONS = {
    "MISSING_ACCOUNT": "계정 누락",
    "MISSING_AMOUNT": "금액 누락",
    "INVALID_AMOUNT": "유효하지 않은 금액",
    "AMBIGUOUS_ACCOUNT": "계정 식별 불가",
    "INVALID_DENOMINATOR": "분모 조건 불충족",
    "PERIOD_MISMATCH": "기간 기준 불일치",
    "UNAVAILABLE_PERIOD": "해당 기간 자료 없음",
}
_DETAIL_CHANGE_GROUPS: tuple[tuple[str, tuple[Key, Key]], ...] = (
    ("성장과 수익성", ("revenue", "operating_margin")),
    ("이익과 현금흐름", ("operating_income", "operating_cash_flow")),
    ("부채와 유동성", ("debt_ratio", "current_ratio")),
)
_PRIOR_PERIOD: dict[Period, Period] = {"current": "previous", "previous": "two_back"}
_DETAIL_CHANGE_SUMMARY = (
    "선택한 기간을 직전 기와 비교해 주요 재무지표의 변화 방향을 정리했습니다."
)
_OLDEST_DETAIL_SUMMARY = (
    "전전기 주요 재무지표를 정리했습니다. 그보다 앞선 기간의 자료는 제공되지 않습니다."
)
_SINGLE_PERIOD_ONLY = re.compile(r"(?:당기|전기|전전기)\s*(?:만|(?:수치|값)만)")


@dataclass(frozen=True)
class _Fact:
    """기간·단위·근거가 하나의 재무 주장과 연결된 서버 생성 사실."""

    corp_code: str
    period: Period | Literal["all_periods"]
    key: Key
    value: str
    unit: str | None
    evidence_ids: tuple[str, ...]
    title: str
    sentence: str
    base_corp_code: str | None = None


@dataclass(frozen=True)
class _MetricChange:
    """같은 지표의 확인된 두 관측값과 반올림 전 차이."""

    previous: Value
    selected: Value
    delta: Decimal

    @property
    def direction(self) -> str:
        """표시용 반올림을 하기 전의 차이로 방향을 결정한다."""
        if self.delta > 0:
            return "increase"
        if self.delta < 0:
            return "decrease"
        return "unchanged"

    def prompt_value(self) -> dict[str, object]:
        """모델에 비교 기간과 검증된 값, 변화 방향을 함께 전달한다."""
        return {
            "key": self.selected.key,
            "label": _LABELS[self.selected.key],
            "previous_period": self.previous.period,
            "previous_value": self.previous.value,
            "selected_value": self.selected.value,
            "unit": self.selected.unit,
            "delta": self.delta,
            "direction": self.direction,
        }


class DefaultReportGenerator:
    """검증된 상세 결과만 입력받는 공통 ReportGenerator 구현."""

    def __init__(self, llm_client: LLMClient | None) -> None:
        """공용 LLM 어댑터를 주입하고 모델 없는 대체 요약도 지원한다."""
        self._llm_client = llm_client

    def generate(
        self, result: AnalysisFacts, question: str, period: Period, deadline: float
    ) -> AnalysisResult:
        """사용 가능한 근거와 모델 결과에 따라 llm, fallback, unavailable을 반환한다."""
        companies = {
            detail.company.corp_code: detail.company for detail in result.companies
        }
        comparison = result.comparison
        group_sections: tuple[AnalysisSection, ...] = ()
        is_group_overview = False
        comparison_summary = ""
        missing_comparison_values = False
        detail_facts: tuple[_Fact, ...] = ()
        detail_pairs: dict[_Fact, tuple[_MetricChange, _MetricChange]] = {}
        detail_summary = _DETAIL_CHANGE_SUMMARY
        detail_gaps: tuple[AnalysisSection, ...] = ()
        requested = _requested_keys(question)
        wants_trend = _asks_for_trend(question.casefold())
        wants_period_change = bool(re.search(r"(?:지난해|전년)\s*대비.*변화", question))
        # 기간 추세는 기존 시계열 경로로 처리한다. 같은 기간의 기업 비교는 카드 범위만 바꾼다.
        if comparison is not None and comparison.period == period and not wants_trend:
            full = bool(_ALL_COMPARISON_REQUEST.search(question))
            focused = bool(requested) and not full
            # 기본 보고서는 종합 해석만 제공한다. 명시적으로 요청한 경우에만 지표 카드를 만든다.
            keys = _ALL_COMPARISON_KEYS if full else frozenset(requested)
            is_group_overview = not keys
            # 지표를 지정했을 때는 일부 기업의 값이 비어 있는지도 완료 상태에 반영한다.
            missing_comparison_values = focused and any(
                point.value is None
                for detail in comparison.companies
                for point in (*detail.accounts, *detail.metrics)
                if point.key in keys and point.period == period
            )
            differences = (
                tuple(
                    fact
                    for fact in _collect_comparison_differences(result, comparison)
                    if fact.key in keys
                )
                if focused and _DIFFERENCE_REQUEST.search(question)
                else ()
            )
            group_sections, source_facts = _group_comparison_report(
                comparison,
                question,
                keys,
                focused=focused,
                differences=differences,
            )
            if keys:
                scope = "전체 재무 항목" if full else "요청한 재무 항목"
                comparison_summary = f"선택한 기업을 {scope} {len(keys)}개로 비교했습니다. 순위는 값이 큰 순서입니다."
            else:
                comparison_summary = f"선택한 {len(comparison.companies)}개 기업의 핵심 재무 차이를 정리했습니다."
        else:
            prior = _PRIOR_PERIOD.get(period)
            if (
                comparison is None
                and result.search_total is None
                and len(result.companies) == 1
                and (not requested or wants_period_change)
                and not wants_trend
                and not _SINGLE_PERIOD_ONLY.search(question)
            ):
                detail = result.companies[0]
                if prior is not None:
                    detail_facts, detail_gaps, detail_pairs = _detail_change_facts(
                        detail, prior, period, requested
                    )
                elif not question.strip():
                    # 가장 오래된 기는 선택 기의 값과 원본 근거만으로 요약한다.
                    detail_facts = _oldest_detail_facts(detail)
                    detail_summary = _OLDEST_DETAIL_SUMMARY
            # 두 기간을 요구한 질문을 한 기간의 수치만으로 완료하지 않는다.
            source_facts = (
                detail_facts
                if wants_period_change and comparison is None and len(result.companies) == 1
                else detail_facts or tuple(_collect_facts(result, period))
            )
        facts = {f"F{index}": fact for index, fact in enumerate(source_facts, 1)}
        warnings = dict.fromkeys(
            warning for detail in result.companies for warning in detail.warnings
        )
        if result.comparison is not None and result.comparison.period == period:
            warnings.update(dict.fromkeys(result.comparison.warnings))
        if missing_comparison_values:
            warnings["ANALYSIS_PARTIAL_FAILURE"] = None
        # 비교 사실은 카드를 만들기 전에 이미 요청한 항목으로 제한했다.
        scoped_facts = (
            source_facts if group_sections else _question_facts(source_facts, question)
        )
        # 종합 순위를 만들 수 없어도 항목별 비교 불가 사유는 보고서에 남길 수 있다.
        if not scoped_facts and not group_sections:
            warnings["LLM_UNAVAILABLE"] = None
            return AnalysisResult(
                "unavailable",
                tuple(companies),
                period,
                "분석에 사용할 수 있는 근거가 부족합니다.",
                (),
                tuple(warnings),
            )

        warnings[UNIT_WARNING] = None
        if facts and self._llm_client is not None and monotonic() < deadline:
            # 관계 해석에는 요청 범위에 속하고 두 기간을 검증한 지표 쌍만 전달한다.
            relationship_facts = {
                fact_id: fact
                for fact_id, fact in facts.items()
                if fact in detail_pairs and fact in scoped_facts
            }
            if is_group_overview:
                schema = build_comparison_overview_schema(
                    {fact_id: fact.corp_code for fact_id, fact in facts.items()}
                )
                prompt_facts = [
                    {
                        "fact_id": fact_id,
                        "corp_code": fact.corp_code,
                        "period": fact.period,
                        "topic": fact.key,
                        "observation": fact.sentence,
                    }
                    for fact_id, fact in facts.items()
                ]
            elif relationship_facts:
                schema = build_detail_relationship_schema(relationship_facts)
                prompt_facts = [
                    {
                        "fact_id": fact_id,
                        "corp_code": fact.corp_code,
                        "period": fact.period,
                        "title": fact.title,
                        "metrics": [change.prompt_value() for change in detail_pairs[fact]],
                    }
                    for fact_id, fact in relationship_facts.items()
                ]
            else:
                schema = build_analysis_schema(facts)
                prompt_facts = [
                    {"fact_id": fact_id, **asdict(fact)} for fact_id, fact in facts.items()
                ]
            messages = build_analysis_messages(
                question,
                period,
                prompt_facts,
                search_total=result.search_total,
                detail_relationships=bool(relationship_facts),
                comparison_overview=is_group_overview,
            )
            try:
                payload = self._llm_client.complete_json(messages, schema, deadline)
                if monotonic() >= deadline:
                    raise LLMTimeoutError("분석 응답이 요청 기한을 넘겼습니다.")
                interpretations = {}
                if is_group_overview:
                    used_facts = _validate_comparison_overview(payload, schema, facts)
                    summary, sections = comparison_summary, group_sections
                elif relationship_facts:
                    interpretations = _validate_detail_relationships(
                        payload, schema, relationship_facts, detail_pairs
                    )
                    summary, sections, used_facts = (
                        detail_summary,
                        (),
                        tuple(interpretations),
                    )
                else:
                    summary, sections, used_facts = _validate_report(payload, schema, facts)
                if not set(used_facts).issubset(scoped_facts):
                    raise LLMInvalidOutputError(
                        "분석 응답에 요청 범위 밖의 사실이 포함되어 있습니다."
                    )
                if monotonic() >= deadline:
                    raise LLMTimeoutError("분석 응답 검증이 요청 기한을 넘겼습니다.")
            except LLMError:
                # 계획기와 공유하는 재시도 예산을 여기서 별도로 늘리지 않는다.
                pass
            else:
                if detail_facts:
                    # 검증된 해석을 먼저 표시하고 나머지 항목과 근거는 서버가 채운다.
                    sections = _detail_sections(
                        (*used_facts, *detail_facts), detail_gaps, question, interpretations
                    )
                    summary = detail_summary
                elif detail_gaps:
                    sections = (*sections, *detail_gaps)
                if is_group_overview:
                    # 기업 카드 순서는 유지하고, 선택된 관찰의 문장과 근거를 함께 교체한다.
                    selected = {fact.title: fact for fact in used_facts}
                    sections = tuple(
                        AnalysisSection(section.title, fact.sentence, fact.evidence_ids)
                        if (fact := selected.get(section.title)) is not None
                        else section
                        for section in group_sections
                    )
                elif group_sections:
                    # 전체·특정 지표 요청에서는 기존 카드와 근거를 그대로 사용한다.
                    priority = {
                        fact.title: index for index, fact in enumerate(used_facts)
                    }
                    sections = tuple(
                        sorted(
                            group_sections,
                            key=lambda section: priority.get(
                                section.title, len(priority)
                            ),
                        )
                    )
                    summary = comparison_summary
                return AnalysisResult(
                    "llm",
                    tuple(companies),
                    period,
                    summary,
                    sections,
                    _result_warnings(warnings, used_facts),
                )

        warnings["LLM_FALLBACK"] = None
        if detail_facts:
            return AnalysisResult(
                "fallback",
                tuple(companies),
                period,
                detail_summary,
                _detail_sections(detail_facts, detail_gaps, question),
                tuple(warnings),
            )
        if group_sections:
            return AnalysisResult(
                "fallback",
                tuple(companies),
                period,
                comparison_summary,
                group_sections,
                tuple(warnings),
            )
        sections, used_facts = _fallback_sections(companies, scoped_facts, question)
        return AnalysisResult(
            "fallback",
            tuple(companies),
            period,
            ANALYSIS_NEUTRAL_SUMMARY,
            (*sections, *detail_gaps),
            _result_warnings(warnings, used_facts),
        )


def _detail_change_facts(
    detail: DetailResult, prior: Period, period: Period, requested: set[Key]
) -> tuple[
    tuple[_Fact, ...],
    tuple[AnalysisSection, ...],
    dict[_Fact, tuple[_MetricChange, _MetricChange]],
]:
    """검증된 두 기간에서 기업 상세가 해석할 수 있는 항목을 구성한다."""
    values = {
        (point.key, point.period): point for point in detail.accounts + detail.metrics
    }
    facts = []
    gaps = []
    pairs = {}
    groups = tuple((_LABELS[key], (key,)) for key in sorted(requested)) if requested else _DETAIL_CHANGE_GROUPS
    for title, keys in groups:
        changes = []
        unavailable = []
        for key in keys:
            previous, selected = values.get((key, prior)), values.get((key, period))
            delta = (
                adjacent_change(previous, selected) if previous and selected else None
            )
            if delta is None or previous is None or selected is None:
                unavailable.append(_LABELS[key])
            else:
                changes.append(_MetricChange(previous, selected, delta))

        limitation = f"{'·'.join(unavailable)} 항목은 두 기간의 근거 또는 비교 기준이 부족해 판단을 보류합니다."
        if not changes:
            gaps.append(AnalysisSection(title, limitation, ()))
            continue

        sentences = [_metric_change_sentence(change) for change in changes]
        if unavailable:
            sentences.append(limitation)
        elif len(changes) == 2:
            sentences.append(_change_relationship(*changes))
        # 한 문장의 비교 근거에는 사용한 지표의 이전 기와 선택 기 원본을 모두 포함한다.
        evidence = tuple(
            dict.fromkeys(
                ref
                for change in changes
                for point in (change.previous, change.selected)
                for ref in point.evidence_ids
            )
        )
        fact = _Fact(
            detail.company.corp_code,
            period,
            changes[0].selected.key,
            ", ".join(str(change.delta) for change in changes),
            None,
            evidence,
            title,
            " ".join(sentences).strip(),
        )
        facts.append(fact)
        # 각 변화는 연속 기수 검증을 거쳤다. 두 지표의 선택 기수도 같아야 쌍으로 해석한다.
        if len(changes) == 2 and _same_change_period(*changes):
            pairs[fact] = (changes[0], changes[1])
    return tuple(facts), tuple(gaps), pairs


def _oldest_detail_facts(detail: DetailResult) -> tuple[_Fact, ...]:
    """선택 기의 확인된 핵심 값을 주제별로 묶어 본문 반복을 줄인다."""
    values = {
        fact.key: fact for fact in _company_facts(detail, "two_back", compact=True)
    }
    facts = []
    for title, keys in _DETAIL_CHANGE_GROUPS:
        # 카드의 근거는 본문에 표시한 지표에서만 모은다.
        selected = [values[key] for key in keys if key in values]
        if not selected:
            continue
        facts.append(
            _Fact(
                detail.company.corp_code,
                "two_back",
                selected[0].key,
                ", ".join(fact.value for fact in selected),
                None,
                _evidence_ids(selected),
                "매출과 수익성" if title == "성장과 수익성" else title,
                " · ".join(fact.sentence for fact in selected),
            )
        )
    return tuple(facts)


def _metric_change_sentence(change: _MetricChange) -> str:
    """방향은 원값으로 결정하고, 금액 차이와 비율 차이의 단위를 구분한다."""
    previous, selected = change.previous, change.selected
    assert previous.value is not None and selected.value is not None
    after = _format_report_amount(selected.value, selected.unit)
    label = _LABELS[selected.key]
    if change.delta == 0:
        return f"{label}은 두 기간에 변화가 없었습니다({after})."

    before = _format_report_amount(previous.value, previous.unit)
    periods = f"{_PERIOD_NAMES[previous.period]} {before} → {_PERIOD_NAMES[selected.period]} {after}"
    unit = "pp" if selected.unit == "%" else selected.unit
    difference = _format_report_amount(change.delta.copy_abs(), unit)
    if unit == "pp" and difference == "0.00%p":
        difference = "0.01%p 미만"
    direction = "증가" if change.delta > 0 else "감소"
    return f"{label}은 {difference} {direction}했습니다({periods})."


def _format_report_amount(value: Decimal, unit: str) -> str:
    """보고서의 원화 금액을 원값 그대로 조·억·만 단위로 표현한다."""
    if unit != "KRW":
        return _format_fact_value(value, unit)[1]

    # 원값을 반올림하지 않고 네 자리씩 나눈다. '원' 표기를 사용해 화면의 통화 코드 변환을 건너뛴다.
    amount = format_amount(value.copy_abs())
    assert amount is not None
    integer, _, fractional = amount.partition(".")
    remaining = int(integer)
    parts = []
    for factor, label in ((10**12, "조"), (10**8, "억"), (10**4, "만")):
        count, remaining = divmod(remaining, factor)
        if count:
            parts.append(f"{count:,}{label}")
    fractional = fractional.rstrip("0")
    if remaining or fractional or not parts:
        remainder = f"{remaining:,}.{fractional}" if fractional else f"{remaining:,}"
        parts.append(remainder)
    sign = "-" if value < 0 else ""
    return f"{sign}{' '.join(parts)}원"


def _same_change_period(first: _MetricChange, second: _MetricChange) -> bool:
    """독립적으로 검증한 두 지표가 같은 회계 기수 쌍을 쓰는지 확인한다."""
    return normalize_period_label(first.selected.period_label) == normalize_period_label(
        second.selected.period_label
    )


def _change_relationship(first: _MetricChange, second: _MetricChange) -> str:
    """같은 기수의 두 지표가 함께 움직였는지 대체 응답에 표시한다."""
    if not _same_change_period(first, second):
        return "두 지표의 기수 기준이 달라 변화 방향을 함께 판단하기 어렵습니다."
    if not first.delta or not second.delta:
        return ""  # 보합인 지표의 방향은 위 개별 문장에서 설명한다.
    relationship = "같은" if (first.delta > 0) == (second.delta > 0) else "서로 다른"
    return f"두 지표는 {relationship} 방향으로 움직였습니다."


def _detail_sections(
    facts: tuple[_Fact, ...],
    gaps: tuple[AnalysisSection, ...],
    question: str,
    interpretations: dict[_Fact, str] | None = None,
) -> tuple[AnalysisSection, ...]:
    """선택된 사실을 먼저 배치하고 각 섹션의 근거와 비교 불가 안내를 보존한다."""
    interpretations = interpretations or {}
    sections = [
        AnalysisSection(
            fact.title, interpretations.get(fact, fact.sentence), fact.evidence_ids
        )
        for fact in dict.fromkeys(facts)
    ]
    if "원인" in question or "때문" in question:
        sections.append(AnalysisSection("해석 범위", ANALYSIS_CAUSE_LIMITATION, ()))
    return (*sections, *gaps)


def _group_comparison_report(
    comparison: CompareResult,
    question: str,
    keys: frozenset[Key],
    *,
    focused: bool,
    differences: tuple[_Fact, ...],
) -> tuple[tuple[AnalysisSection, ...], tuple[_Fact, ...]]:
    """선택 기업을 유지하면서 요청 범위만큼의 지표와 원본 근거를 표시한다."""
    rankings = rank_comparison(comparison)
    overview_facts = (
        () if focused else _group_overview(rankings, comparison.period, expanded=not keys)
    )
    # 프론트가 섹션별로 카드를 그리므로 기업별 해석과 지표별 비교를 각각 섹션으로 전달한다.
    sections = []
    if not focused:
        overview_by_code: dict[str, _Fact] = {}
        # 대체 응답에는 기업별로 서버 우선순위가 가장 높은 사실 하나를 표시한다.
        for fact in overview_facts:
            overview_by_code.setdefault(fact.corp_code, fact)
        for detail in sorted(
            comparison.companies, key=lambda item: item.company.corp_code
        ):
            company = detail.company
            fact = overview_by_code.get(company.corp_code)
            if fact is None:
                sections.append(
                    AnalysisSection(
                        f"종합 해석 · {_company_label(company)}",
                        "지표를 함께 해석할 수 있는 비교 근거가 부족합니다.",
                        (),
                    )
                )
            else:
                sections.append(
                    AnalysisSection(fact.title, fact.sentence, fact.evidence_ids)
                )
    if "원인" in question or "때문" in question:
        sections.append(AnalysisSection("해석 범위", ANALYSIS_CAUSE_LIMITATION, ()))
    name_counts = Counter(detail.company.corp_name for detail in comparison.companies)
    metric_facts = []
    for group, group_keys in _COMPARISON_GROUPS:
        for key in group_keys:
            if key not in keys:
                continue
            rows = rankings[key]
            title = f"{group} · {_LABELS[key]}"
            body = _ranking_sentence(rows, name_counts)
            cited = tuple(fact for fact in differences if fact.key == key)
            # 차이를 명시적으로 요청하면 해당 지표 카드에 기존 기준 기업 대비 차이를 함께 표시한다.
            text = " ".join((body, *(fact.sentence for fact in cited)))
            evidence = tuple(
                dict.fromkeys(
                    (
                        *_evidence_ids(cited),
                        *(ref for row in rows for ref in row.point.evidence_ids),
                    )
                )
            )
            sections.append(AnalysisSection(title, text, evidence))
            if focused and evidence and any(row.value is not None for row in rows):
                metric_facts.append(
                    _Fact(
                        rows[0].company.corp_code,
                        comparison.period,
                        key,
                        body,
                        None,
                        evidence,
                        title,
                        f"{_LABELS[key]} · {body}",
                    )
                )
    return tuple(sections), (*overview_facts, *metric_facts, *differences)


def _group_overview(
    rankings: dict[Key, tuple[RankedValue, ...]], period: Period, *, expanded: bool
) -> tuple[_Fact, ...]:
    """기업별 비교 사실과 원본 근거를 기존 우선순위에 따라 구성한다."""
    keys = (
        *_PEER_COMPARISON_KEYS,
        "revenue_growth",
        "operating_income",
        "operating_cash_flow",
    )
    companies = sorted(
        (row.company for row in rankings["revenue"]),
        key=lambda company: company.corp_code,
    )
    by_key = {key: {row.company: row for row in rankings[key]} for key in keys}
    facts = []
    for company in companies:
        rows = {key: by_key[key][company] for key in keys}
        cash_observation = _cash_flow_observation(
            rows["operating_income"], rows["operating_cash_flow"]
        )
        observations = []
        if cash_observation:
            observations.append((cash_observation, ("operating_income", "operating_cash_flow")))
        if expanded or not observations:
            observations.extend(_peer_observations(rows, rankings, expanded=expanded))
        for text, cited_keys in observations if expanded else observations[:1]:
            # 중앙값 비교에는 대상과 다른 기업들이, 기업 자체의 변화에는 해당 기업만 근거가 된다.
            local_keys = ("operating_income", "operating_cash_flow", "revenue_growth")
            sources = tuple(
                row
                for key in cited_keys
                for row in ((rows[key],) if key in local_keys else rankings[key])
            )
            if expanded and not _consistent_observation_periods(sources):
                continue
            evidence = tuple(dict.fromkeys(ref for row in sources for ref in row.point.evidence_ids))
            name = _company_label(company)
            facts.append(
                _Fact(
                    company.corp_code,
                    period,
                    cited_keys[0],
                    text,
                    None,
                    evidence,
                    f"종합 해석 · {name}",
                    f"{name} · {_PERIOD_NAMES[period]} · {text}",
                )
            )
    return tuple(facts)


def _consistent_observation_periods(sources: tuple[RankedValue, ...]) -> bool:
    """한 기업 안에서 지표의 기수를 맞춘다. 기업마다 기수 번호는 다를 수 있다."""
    terms: dict[str, int | str] = {}
    for row in sources:
        term = normalize_period_label(row.point.period_label)
        if term is None or term != terms.setdefault(row.company.corp_code, term):
            return False
    return True


def _cash_flow_observation(income: RankedValue, cash: RankedValue) -> str | None:
    """같은 기수에서 영업이익과 영업현금흐름의 부호가 반대인 경우를 설명한다."""
    if income.value is None or cash.value is None:
        return None
    income_term = normalize_period_label(income.point.period_label)
    if income_term is None or income_term != normalize_period_label(
        cash.point.period_label
    ):
        return None
    if not (income.value > 0 > cash.value or cash.value > 0 > income.value):
        return None

    # 두 값의 차이를 원값에서 계산하고, 영업손익과 실제 영업 현금의 결과가 엇갈렸음을 설명한다.
    if income.point.unit != cash.point.unit:
        return None
    with localcontext(_REPORT_CALCULATION):
        gap = (income.value - cash.value).copy_abs()
    difference = _format_report_amount(gap, income.point.unit)
    if income.value > 0:
        return f"영업이익과 영업활동현금흐름이 {difference} 벌어져, 장부상 영업흑자에도 영업에서 현금이 순유출됐습니다."
    return f"영업손익과 영업활동현금흐름이 {difference} 벌어져, 장부상 영업적자에도 영업에서 현금이 순유입됐습니다."


def _peer_observations(
    rows: dict[Key, RankedValue],
    rankings: dict[Key, tuple[RankedValue, ...]],
    *,
    expanded: bool,
) -> Iterator[tuple[str, tuple[Key, ...]]]:
    """다른 선택 기업을 기준으로 규모·마진·성장·재무구조의 관계를 설명한다."""
    with localcontext(_REPORT_CALCULATION):
        gaps = {
            key: _gap_to_peers(rows[key], rankings[key])
            for key in _PEER_COMPARISON_KEYS
        }
    sales, margin = gaps["revenue"], gaps["operating_margin"]
    if sales is not None and margin is not None:
        if sales < 0 < margin:
            yield (
                f"매출 규모는 나머지 비교 기업의 중앙값보다 작지만 영업이익률은 {_gap_percent(margin)} 높아, 매출에서 영업이익으로 남긴 비중은 더 큽니다.",
                ("revenue", "operating_margin"),
            )
        elif margin < 0 < sales:
            yield (
                f"매출 규모는 나머지 비교 기업의 중앙값보다 크지만 영업이익률은 {_gap_percent(margin)} 낮아, 큰 매출에도 매출당 영업 수익성은 상대적으로 낮았습니다.",
                ("revenue", "operating_margin"),
            )

    debt, liquidity = gaps["debt_ratio"], gaps["current_ratio"]
    if debt is not None and liquidity is not None and debt < 0 < liquidity:
        yield (
            f"나머지 비교 기업의 중앙값보다 부채비율은 {_gap_percent(debt)} 낮고 유동비율은 {_gap_percent(liquidity)} 높아, 자본 대비 부채 부담이 낮고 단기부채 대비 유동자산 비중은 높습니다.",
            ("debt_ratio", "current_ratio"),
        )

    growth = rows["revenue_growth"].value
    if growth is not None and margin is not None and growth < 0 and margin < 0:
        yield (
            f"직전 기보다 매출이 {_gap_percent(growth, unit='%')} 줄어 외형이 축소된 가운데, 매출에서 영업이익으로 남긴 비중도 나머지 비교 기업의 중앙값을 {_gap_percent(margin)} 밑돌았습니다.",
            ("revenue_growth", "operating_margin"),
        )
    if sales is not None and margin is not None:
        if sales > 0 and margin > 0:
            yield (
                f"매출 규모가 나머지 비교 기업의 중앙값을 웃돌고 영업이익률도 {_gap_percent(margin)} 높아, 상대적으로 큰 매출에서 이익으로 남긴 비중도 컸습니다.",
                ("revenue", "operating_margin"),
            )
        elif sales < 0 and margin < 0:
            yield (
                f"매출 규모가 나머지 비교 기업의 중앙값을 밑돌고 영업이익률도 {_gap_percent(margin)} 낮아, 매출 규모와 매출당 수익성이 함께 낮았습니다.",
                ("revenue", "operating_margin"),
            )
    if not expanded:
        return

    if debt is not None and liquidity is not None:
        if liquidity < 0 < debt:
            yield (
                f"나머지 비교 기업의 중앙값보다 부채비율은 {_gap_percent(debt)} 높고 유동비율은 {_gap_percent(liquidity)} 낮아, 자본 대비 부채 부담은 더 크고 단기부채 대비 유동자산 비중은 더 낮습니다.",
                ("debt_ratio", "current_ratio"),
            )
        elif debt > 0 and liquidity > 0:
            yield (
                f"나머지 비교 기업의 중앙값보다 부채비율은 {_gap_percent(debt)} 높지만 유동비율도 {_gap_percent(liquidity)} 높아, 상대적으로 높은 부채 부담과 높은 단기 유동성이 함께 나타납니다.",
                ("debt_ratio", "current_ratio"),
            )
        elif debt < 0 and liquidity < 0:
            yield (
                f"나머지 비교 기업의 중앙값보다 부채비율은 {_gap_percent(debt)} 낮지만 유동비율도 {_gap_percent(liquidity)} 낮아, 자본 대비 부채 부담이 낮아도 단기부채 대비 유동자산 비중은 낮습니다.",
                ("debt_ratio", "current_ratio"),
            )
    if growth is not None and growth > 0 and margin is not None:
        if margin < 0:
            yield (
                f"직전 기보다 매출은 {_gap_percent(growth, unit='%')} 늘었지만, 영업이익률은 나머지 비교 기업의 중앙값을 {_gap_percent(margin)} 밑돌았습니다.",
                ("revenue_growth", "operating_margin"),
            )
        elif margin > 0:
            yield (
                f"직전 기보다 매출이 {_gap_percent(growth, unit='%')} 늘었고, 영업이익률도 나머지 비교 기업의 중앙값을 {_gap_percent(margin)} 웃돌았습니다.",
                ("revenue_growth", "operating_margin"),
            )
    if sales is not None and margin is not None and (sales == 0 or margin == 0):
        sales_position = "같고" if sales == 0 else "크고" if sales > 0 else "작고"
        margin_position = (
            "같습니다"
            if margin == 0
            else f"{_gap_percent(margin)} 높습니다"
            if margin > 0
            else f"{_gap_percent(margin)} 낮습니다"
        )
        yield (
            f"나머지 비교 기업의 중앙값과 비교하면 매출 규모는 {sales_position}, 영업이익률은 {margin_position}.",
            ("revenue", "operating_margin"),
        )


def _gap_to_peers(
    selected: RankedValue, cohort: tuple[RankedValue, ...]
) -> Decimal | None:
    """본인을 비교 기준에서 빼고, 결측으로 비교 집단이 달라지면 차이를 만들지 않는다."""
    if selected.value is None:
        return None
    others = [
        row.value
        for row in cohort
        if row.company != selected.company and row.value is not None
    ]
    if not others or len(others) != len(cohort) - 1:
        return None
    return selected.value - median(others)


def _gap_percent(gap: Decimal, unit: str = "pp") -> str:
    """비율 자체와 비율 간 차이를 구분하고 작은 비영점 값을 보존한다."""
    amount = _format_report_amount(gap.copy_abs(), unit)
    return (
        amount.replace("0.00", "0.01", 1) + " 미만"
        if gap and amount in ("0.00%", "0.00%p")
        else amount
    )


def _ranking_sentence(rows: tuple[RankedValue, ...], name_counts: Counter[str]) -> str:
    """항목별로 모든 기업의 값과 순위 또는 비교가 어려운 사유를 보여준다."""
    entries = []
    for row in rows:
        name = row.company.corp_name
        company = _company_label(row.company) if name_counts[name] > 1 else name
        if row.value is None:
            reason = _MISSING_REASONS.get(row.point.status, "검증 가능한 근거 부족")
            entries.append(f"{company} 확인 불가({reason})")
            continue
        value = _format_report_amount(row.value, row.point.unit)
        position = (
            f"({row.rank}위)" if row.rank is not None else "(비교 가능한 기업이 1개)"
        )
        entries.append(f"{company} {value} {position}")
    return " / ".join(entries)


def _collect_facts(result: AnalysisFacts, period: Period) -> Iterator[_Fact]:
    """선택 기간의 정량 사실과 검증된 전 기간 추세, 비교 차이를 차례로 수집한다."""
    for detail in result.companies:
        yield from _company_facts(detail, period)

    if result.comparison is None or result.comparison.period != period:
        return
    yield from _collect_comparison_differences(result, result.comparison)


def _collect_comparison_differences(
    result: AnalysisFacts, comparison: CompareResult
) -> Iterator[_Fact]:
    """FinanceService가 검증한 차이와 기준·대상 기업을 원래 근거 그대로 전달한다."""
    companies = {
        detail.company.corp_code: detail.company for detail in result.companies
    }
    period = comparison.period
    for difference in comparison.differences:
        base = companies.get(difference.base_corp_code)
        target = companies.get(difference.target_corp_code)
        value = difference.delta
        if not (
            base is not None
            and target is not None
            and difference.period == period
            and value is not None
            and value.is_finite()
            and difference.evidence_ids
        ):
            continue
        amount, display = _format_fact_value(value, difference.unit)
        label = _LABELS[difference.key]
        sentence = (
            f"{_company_label(target)}의 {_PERIOD_NAMES[period]} {label}은 "
            f"{_company_label(base)} 대비 {display} 차이가 났습니다."
        )
        yield _Fact(
            target.corp_code,
            period,
            difference.key,
            amount,
            difference.unit,
            difference.evidence_ids,
            "기업 비교",
            sentence,
            base.corp_code,
        )


def _company_facts(
    detail: DetailResult, period: Period, *, compact: bool = False
) -> Iterator[_Fact]:
    """기업별로 근거가 있는 수치와 매출·영업이익 추세를 문장으로 구성한다."""
    company = detail.company
    company_label = _company_label(company)
    for point in detail.accounts + detail.metrics:
        value = point.value
        if not (
            point.period == period
            and point.status == "OK"
            and value is not None
            and value.is_finite()
            and point.evidence_ids
        ):
            continue
        amount, display = _format_fact_value(value, point.unit)
        label = _LABELS[point.key]
        if compact:
            sentence = f"{label} {_format_report_amount(value, point.unit)}"
        else:
            sentence = f"{company_label}의 {_PERIOD_NAMES[period]} {label} 값은 {display}입니다."
        yield _Fact(
            company.corp_code,
            period,
            point.key,
            amount,
            point.unit,
            point.evidence_ids,
            label,
            sentence,
        )

    if compact:
        return  # 한 기간을 표시하는 카드에는 세 기간 추세를 넘기지 않는다.

    for series in detail.series:
        if series.key not in ("revenue", "operating_income") or not all(
            point.evidence_ids for point in series.points
        ):
            continue
        if matches_trend(series, "increasing"):
            direction = "increasing"
            display_direction = "증가"
        elif matches_trend(series, "decreasing"):
            direction = "decreasing"
            display_direction = "감소"
        else:
            continue
        evidence = tuple(
            dict.fromkeys(ref for point in series.points for ref in point.evidence_ids)
        )
        label = _LABELS[series.key]
        sentence = f"{company_label}의 {label}은 전전기부터 당기까지 세 기간에 걸쳐 {display_direction}했습니다."
        yield _Fact(
            company.corp_code,
            "all_periods",
            series.key,
            direction,
            None,
            evidence,
            "추세",
            sentence,
        )


def _company_label(company: CompanyRef) -> str:
    """동일하거나 유사한 기업명의 주장도 코드로 구별할 수 있게 표시한다."""
    return f"{company.corp_name}({company.corp_code})"


def _format_fact_value(value: Decimal, unit: str) -> tuple[str, str]:
    """표시 반올림 정책을 재사용하고 금액, 비율, 퍼센트포인트를 구별한다."""
    if unit in ("%", "pp"):
        amount = format_ratio(value)
        suffix = "%" if unit == "%" else "%p"
    else:
        amount = format_amount(value)
        suffix = f" {unit}"
    assert amount is not None
    return amount, f"{amount}{suffix}"


def _validate_report(
    payload: dict[str, Any], schema: dict[str, Any], facts: dict[str, _Fact]
) -> tuple[str, tuple[AnalysisSection, ...], tuple[_Fact, ...]]:
    """형식과 전체 문장을 검증하고 참조 ID를 실제 근거 ID로 치환한다."""
    _validate_output_schema(payload, schema)
    if not payload["sections"]:
        raise LLMInvalidOutputError("분석 응답에 검증할 섹션이 없습니다.")

    sections = []
    used: dict[str, _Fact] = {}
    for section in payload["sections"]:
        cited = {fact_id: facts[fact_id] for fact_id in section["fact_ids"]}
        if len(cited) != len(section["fact_ids"]) or _referenced_ids(
            section["text"], cited
        ) != set(cited):
            raise LLMInvalidOutputError("분석 문장과 참조한 사실이 일치하지 않습니다.")
        if section["title"] != ANALYSIS_NEUTRAL_TITLE and section["title"] not in {
            fact.title for fact in cited.values()
        }:
            raise LLMInvalidOutputError("분석 제목이 참조한 사실과 일치하지 않습니다.")
        sections.append(
            AnalysisSection(
                section["title"], section["text"].strip(), _evidence_ids(cited.values())
            )
        )
        used.update(cited)

    summary = payload["summary"].strip()
    if summary not in (
        ANALYSIS_NEUTRAL_SUMMARY,
        ANALYSIS_CAUSE_LIMITATION,
    ) and not _referenced_ids(summary, used):
        raise LLMInvalidOutputError("분석 요약에 근거가 없습니다.")
    return summary, tuple(sections), tuple(used.values())


def _validate_output_schema(payload: dict[str, Any], schema: dict[str, Any]) -> None:
    """모델 응답을 읽기 전에 항목과 허용된 값의 범위를 확인한다."""
    try:
        Draft202012Validator(schema).validate(payload)
    except ValidationError:
        raise LLMInvalidOutputError("분석 응답 구조가 올바르지 않습니다.") from None


def _validate_comparison_overview(
    payload: dict[str, Any], schema: dict[str, Any], facts: dict[str, _Fact]
) -> tuple[_Fact, ...]:
    """현재 비교에서 근거가 있는 기업의 해석을 하나씩 검증한다."""
    _validate_output_schema(payload, schema)
    by_company: dict[str, _Fact] = {}
    for selection in payload["selections"]:
        code = selection["corp_code"]
        fact = facts[selection["fact_id"]]
        if code != fact.corp_code or code in by_company:
            raise LLMInvalidOutputError("비교 응답의 기업과 참조한 사실이 일치하지 않습니다.")
        by_company[code] = fact
    if by_company.keys() != {fact.corp_code for fact in facts.values()}:
        raise LLMInvalidOutputError("비교 응답에 근거가 있는 기업의 해석이 누락되었습니다.")
    return tuple(by_company.values())


def _validate_detail_relationships(
    payload: dict[str, Any],
    schema: dict[str, Any],
    facts: dict[str, _Fact],
    pairs: dict[_Fact, tuple[_MetricChange, _MetricChange]],
) -> dict[_Fact, str]:
    """현재 요청의 지표 쌍과 일치하는 해석만 근거가 연결된 문장으로 변환한다."""
    _validate_output_schema(payload, schema)
    interpretations = {}
    for claim in payload["claims"]:
        # 요청별 ID에 기업과 기수가 묶여 있다. 모델이 반환한 ID로 원본 지표만 다시 읽는다.
        fact = facts[claim["fact_id"]]
        first, second = pairs[fact]
        relationship = _relationship_type(first.direction, second.direction)
        if (
            fact in interpretations
            or claim["first_direction"] != first.direction
            or claim["second_direction"] != second.direction
            or claim["relationship"] != relationship
        ):
            raise LLMInvalidOutputError("지표 해석이 검증된 변화 방향과 일치하지 않습니다.")
        interpretations[fact] = " ".join(
            (
                _relationship_sentence(fact.title, first, second, relationship),
                _metric_change_sentence(first),
                _metric_change_sentence(second),
            )
        )
    return interpretations


def _relationship_type(first: str, second: str) -> str:
    """검증된 방향에서 두 지표의 관계를 계산한다."""
    if first == second:
        return "both_unchanged" if first == "unchanged" else "same_direction"
    return "one_unchanged" if "unchanged" in (first, second) else "opposite_direction"


def _relationship_sentence(
    title: str, first: _MetricChange, second: _MetricChange, relationship: str
) -> str:
    """지표 방향을 주제와 연결하되 관계의 외부 원인을 단정하지 않는다."""
    subjects = {
        "성장과 수익성": "매출 규모와 영업 수익성",
        "이익과 현금흐름": "영업이익과 영업 현금 창출",
        "부채와 유동성": "부채 부담과 단기 유동성",
    }
    subject = subjects[title]
    interpretations = {
        "same_direction": f"{subject}의 변화 방향이 같았습니다.",
        "opposite_direction": f"{subject}의 변화 방향이 서로 달랐습니다.",
        "one_unchanged": f"{subject} 중 한 지표만 달라졌습니다.",
        "both_unchanged": f"{subject} 모두 변화가 없었습니다.",
    }
    directions = {"increase": "증가했", "decrease": "감소했", "unchanged": "그대로였"}
    first_label, second_label = _LABELS[first.selected.key], _LABELS[second.selected.key]
    return (
        f"{_PERIOD_NAMES[first.previous.period]} 대비 {first_label}은 {directions[first.direction]}고 "
        f"{second_label}은 {directions[second.direction]}습니다. {interpretations[relationship]}"
    )


def _referenced_ids(text: str, allowed: dict[str, _Fact]) -> set[str]:
    """서버 문장 전체를 맞춰 기업·기간·수치·단위를 함께 검증한다."""
    sentences: dict[str, str | None] = {
        fact.sentence: fact_id for fact_id, fact in allowed.items()
    }
    # 한계 안내는 금융 사실을 주장하지 않으므로 문장만 허용하고 근거 집계에서는 제외한다.
    sentences[ANALYSIS_CAUSE_LIMITATION] = None
    remaining = text.strip()
    references: set[str] = set()
    while remaining:
        for sentence, fact_id in sentences.items():
            tail = remaining.removeprefix(sentence)
            if tail != remaining and (not tail or tail[0].isspace()):
                if fact_id is not None:
                    references.add(fact_id)
                remaining = tail.lstrip()
                break
        else:
            raise LLMInvalidOutputError("검증된 사실과 일치하지 않는 문장이 있습니다.")
    return references


def _question_facts(facts: tuple[_Fact, ...], question: str) -> tuple[_Fact, ...]:
    """명시된 지표 질문에는 해당 사실만 사용하고 요청되지 않은 추세를 제외한다."""
    query = question.casefold()
    wanted = _requested_keys(question)
    if _SINGLE_PERIOD_ONLY.search(query):
        facts = tuple(fact for fact in facts if fact.period != "all_periods")
    if not wanted:
        return facts
    wants_trend = _asks_for_trend(query)
    return tuple(
        fact
        for fact in facts
        if fact.key in wanted and (wants_trend or fact.period != "all_periods")
    )


def _requested_keys(question: str) -> set[Key]:
    """전체 비교 요청과 특정 항목 비교 요청을 구분한다."""
    # ‘영업 이익률’처럼 한글 지표명이 띄어 쓰여도 긴 항목명부터 인식한다.
    query = re.sub(r"(?<=[가-힣])\s+(?=[가-힣])", "", question.casefold())
    return {_QUERY_KEYS[match.group()] for match in _KEY_PATTERN.finditer(query)} | english_metric_keys(question)


def _asks_for_trend(query: str) -> bool:
    """선택 기간의 단일값 질문과 여러 기간의 변화 질문을 구분한다."""
    return any(cue in query for cue in _TREND_CUES)


def _fallback_sections(
    companies: dict[str, CompanyRef], facts: tuple[_Fact, ...], question: str
) -> tuple[tuple[AnalysisSection, ...], tuple[_Fact, ...]]:
    """질문 관련 사실을 우선해 기업마다 최대 세 개의 근거 문장을 제공한다."""
    query = question.casefold()
    wants_trend = _asks_for_trend(query)
    asks_for_cause = "원인" in query or "때문" in query
    sections = []
    used = []

    def rank(fact: _Fact) -> tuple[bool, bool, int]:
        """범위가 정해진 사실에서 요청된 추세와 비교 차이를 먼저 보여준다."""
        return (
            not (wants_trend and fact.period == "all_periods"),
            fact.base_corp_code is None,
            _PRIORITY.get(fact.key, len(_PRIORITY)),
        )

    for corp_code, company in companies.items():
        candidates = [fact for fact in facts if fact.corp_code == corp_code]
        selected = sorted(candidates, key=rank)[:3]
        if selected:
            sentences = [fact.sentence for fact in selected]
            if asks_for_cause and not sections:
                sentences.append(ANALYSIS_CAUSE_LIMITATION)
            sections.append(
                AnalysisSection(
                    _company_label(company),
                    " ".join(sentences),
                    _evidence_ids(selected),
                )
            )
            used.extend(selected)
    return tuple(sections), tuple(used)


def _evidence_ids(facts: Iterable[_Fact]) -> tuple[str, ...]:
    """섹션의 원본 근거를 입력 순서대로 합치고 중복을 제거한다."""
    return tuple(dict.fromkeys(ref for fact in facts for ref in fact.evidence_ids))


def _result_warnings(
    warnings: dict[str, None], used: tuple[_Fact, ...]
) -> tuple[str, ...]:
    """보고서가 세 기간 추세를 사용했으면 기간 범위 경고를 덧붙인다."""
    if any(fact.period == "all_periods" for fact in used):
        return tuple(dict.fromkeys((*warnings, "TREND_ALL_PERIODS")))
    return tuple(warnings)
