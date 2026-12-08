"""검증된 재무 사실로 LLM 보고서 또는 규칙 기반 대체 요약을 만든다."""

import re
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from decimal import Decimal
from time import monotonic
from typing import Any, Literal

from jsonschema import Draft202012Validator, ValidationError

from app.core.errors import LLMError, LLMInvalidOutputError, LLMTimeoutError
from app.core.internal_models import (
    AnalysisFacts,
    AnalysisResult,
    AnalysisSection,
    CompanyRef,
    DetailResult,
    Key,
    Period,
)
from app.core.protocols import LLMClient
from app.core.schemas import format_amount, format_ratio
from app.core.semantic_rules import UNIT_WARNING
from app.finance.trends import matches_trend
from app.llm.prompts import (
    ANALYSIS_CAUSE_LIMITATION,
    ANALYSIS_NEUTRAL_SUMMARY,
    ANALYSIS_NEUTRAL_TITLE,
    build_analysis_messages,
    build_analysis_schema,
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
_QUERY_KEYS.update({"매출": "revenue", "순이익": "net_income"})
# 긴 항목명을 먼저 매칭해 영업이익률을 영업이익으로도 읽는 일을 막는다.
_KEY_PATTERN = re.compile(
    "|".join(re.escape(label) for label in sorted(_QUERY_KEYS, key=len, reverse=True))
)
_TREND_CUES = (
    "추세",
    "전전기부터",
    "세 기간",
    "3기간",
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
        facts = {
            f"F{index}": fact
            for index, fact in enumerate(_collect_facts(result, period), 1)
        }
        warnings = dict.fromkeys(
            warning for detail in result.companies for warning in detail.warnings
        )
        if result.comparison is not None and result.comparison.period == period:
            warnings.update(dict.fromkeys(result.comparison.warnings))
        scoped_facts = _question_facts(tuple(facts.values()), question)
        if not scoped_facts:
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
        if self._llm_client is not None and monotonic() < deadline:
            schema = build_analysis_schema(facts)
            messages = build_analysis_messages(
                question,
                period,
                [
                    {"fact_id": fact_id, **asdict(fact)}
                    for fact_id, fact in facts.items()
                ],
                search_total=result.search_total,
            )
            try:
                payload = self._llm_client.complete_json(messages, schema, deadline)
                if monotonic() >= deadline:
                    raise LLMTimeoutError("분석 응답이 요청 기한을 넘겼습니다.")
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
                return AnalysisResult(
                    "llm",
                    tuple(companies),
                    period,
                    summary,
                    sections,
                    _result_warnings(warnings, used_facts),
                )

        warnings["LLM_FALLBACK"] = None
        sections, used_facts = _fallback_sections(companies, scoped_facts, question)
        return AnalysisResult(
            "fallback",
            tuple(companies),
            period,
            ANALYSIS_NEUTRAL_SUMMARY,
            sections,
            _result_warnings(warnings, used_facts),
        )


def _collect_facts(result: AnalysisFacts, period: Period) -> Iterator[_Fact]:
    """선택 기간의 정량 사실과 검증된 전 기간 추세, 비교 차이를 차례로 수집한다."""
    for detail in result.companies:
        yield from _company_facts(detail, period)

    if result.comparison is None or result.comparison.period != period:
        return
    companies = {
        detail.company.corp_code: detail.company for detail in result.companies
    }
    for difference in result.comparison.differences:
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


def _company_facts(detail: DetailResult, period: Period) -> Iterator[_Fact]:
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
        sentence = (
            f"{company_label}의 {_PERIOD_NAMES[period]} {label} 값은 {display}입니다."
        )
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
    try:
        Draft202012Validator(schema).validate(payload)
    except ValidationError:
        raise LLMInvalidOutputError("분석 응답 구조가 올바르지 않습니다.") from None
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
    wanted = {_QUERY_KEYS[match.group()] for match in _KEY_PATTERN.finditer(query)}
    if not wanted:
        return facts
    wants_trend = _asks_for_trend(query)
    return tuple(
        fact
        for fact in facts
        if fact.key in wanted and (wants_trend or fact.period != "all_periods")
    )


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
