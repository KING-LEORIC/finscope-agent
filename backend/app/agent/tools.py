"""Agent 허용 도구(search/detail/compare/analyze) 디스패처 및 예산·재귀 가드."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypeVar

from pydantic import TypeAdapter, ValidationError

from app.core import schemas
from app.core.errors import (
    CompanyNotFoundError,
    DataNotReadyError,
    IncompatibleBasisError,
    LLMError,
)
from app.core.internal_models import (
    AnalysisFacts,
    AnalysisResult,
    AnalysisSection,
    CompareResult,
    DetailResult,
    Intent,
    QueryPlan,
    SearchResult,
)
from app.core.protocols import FinanceService, ReportGenerator
from app.core.semantic_rules import UNIT_WARNING

logger = logging.getLogger("finscope.agent.tools")

ALLOWED_TOOLS: frozenset[str] = frozenset({"search", "detail", "compare", "analyze"})
MAX_TOOL_CALLS: int = 4
MAX_SEARCH_ANALYSIS_COMPANIES: int = 5

_CORP_CODE_ADAPTER = TypeAdapter(schemas.CorpCode)
_T = TypeVar("_T")

ToolOutcomeStatus = Literal["OK", "PARTIAL", "NEED_CLARIFICATION", "UNSUPPORTED"]


class ToolExecutionError(Exception):
    """도구 실행 가드 위반 기본 예외."""


class DisallowedToolError(ToolExecutionError):
    """허용되지 않은 도구 호출 차단."""


class ToolCallLimitError(ToolExecutionError):
    """요청당 최대 도구 호출 횟수(4회) 초과."""


class ToolDeadlineExceededError(ToolExecutionError):
    """요청 전체 deadline 초과."""


class ToolRecursionError(ToolExecutionError):
    """도구 실행 중 재귀 호출 차단."""


@dataclass(frozen=True)
class ToolExecutionResult:
    """08_INTERNAL_INTERFACE_SPEC.md 8절 기준 Agent 도구 실행 결과 컨테이너."""

    intent: Intent
    status: ToolOutcomeStatus
    search: SearchResult | None = None
    detail: DetailResult | None = None
    comparison: CompareResult | None = None
    analysis: AnalysisResult | None = None
    executed_tools: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    message: str = ""


class ToolRunContext:
    """단일 요청 내 도구 허용 목록·최대 호출 횟수·deadline을 강제한다."""

    def __init__(
        self,
        *,
        max_calls: int = MAX_TOOL_CALLS,
        deadline: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_calls = max_calls
        self._deadline = deadline
        self._clock = clock
        self._executed: list[str] = []

    @property
    def executed_tools(self) -> tuple[str, ...]:
        return tuple(self._executed)

    def dispatch(self, tool_name: str, fn: Callable[[], _T]) -> _T:
        if tool_name not in ALLOWED_TOOLS:
            raise DisallowedToolError(f"허용되지 않은 도구입니다: {tool_name}")
        if len(self._executed) >= self._max_calls:
            raise ToolCallLimitError("도구 호출 횟수 상한(4회)을 초과했습니다.")
        if self._clock() >= self._deadline:
            raise ToolDeadlineExceededError("요청 처리 제한 시간(deadline)을 초과했습니다.")

        call_index = len(self._executed) + 1
        self._executed.append(tool_name)
        started = self._clock()
        result = fn()
        logger.info(
            "tool_dispatch tool=%s call_index=%d elapsed_ms=%.1f",
            tool_name,
            call_index,
            (self._clock() - started) * 1000,
        )
        return result


def _collect_warnings(
    *,
    search: SearchResult | None = None,
    detail: DetailResult | None = None,
    comparison: CompareResult | None = None,
    analysis: AnalysisResult | None = None,
    extra: tuple[str, ...] = (),
) -> tuple[str, ...]:
    merged: list[str] = []
    for src in (
        search.warnings if search is not None else (),
        detail.warnings if detail is not None else (),
        comparison.warnings if comparison is not None else (),
        analysis.warnings if analysis is not None else (),
        extra,
    ):
        for w in src:
            if w and w not in merged:
                merged.append(w)
    has_data = any(x is not None for x in (search, detail, comparison)) or (
        analysis is not None and analysis.mode != "unavailable"
    )
    if has_data and UNIT_WARNING not in merged:
        merged.append(UNIT_WARNING)
    return tuple(merged)


def _value_lookup_result(
    plan: QueryPlan, detail: DetailResult, executed_tools: tuple[str, ...]
) -> ToolExecutionResult:
    """조회한 수치와 원본 근거로 답하고, 없는 연도와 참고 결산을 구분한다."""
    lookup = plan.value_lookup
    assert lookup is not None
    company = detail.company
    report_period = lookup.period_in(company.bsns_year)
    requested_year = lookup.requested_year
    intro = ""
    if requested_year is not None and report_period is None:
        intro = (
            f"현재 자료에서는 {company.corp_name}의 {requested_year}년 연간 "
            "결산 자료를 확인할 수 없습니다."
        )
        # ‘올해’의 최신 결산 안내만 유지하고, 그 외 요청에는 다른 연도 지표를 붙이지 않는다.
        if not (lookup.allow_latest_fallback and requested_year > company.bsns_year):
            return ToolExecutionResult(
                intent="DETAIL", status="PARTIAL", detail=detail, executed_tools=executed_tools,
                message=intro, warnings=_collect_warnings(detail=detail),
            )
    period = report_period or plan.period
    point = next(
        (value for value in detail.accounts + detail.metrics
         if (value.key, value.period) == (lookup.key, period)),
        None,
    )
    report = f"{company.bsns_year}년 사업보고서"
    # 전기·전전기 값의 결산 연도를 자료를 담은 사업보고서의 연도와 함께 표시한다.
    if report_period in ("previous", "two_back"):
        report += f"에 수록된 {requested_year}년 결산"
    if point is not None and point.period_label:
        report += f"({point.period_label})"
    if point is None or point.status != "OK" or point.value is None or not point.evidence_ids:
        return ToolExecutionResult(
            intent="DETAIL", status="PARTIAL", detail=detail, executed_tools=executed_tools,
            message=f"{intro} {report}에서 요청한 {lookup.label} 수치와 근거를 확인할 수 없습니다.".strip(),
            warnings=_collect_warnings(detail=detail),
        )

    basis = "연결" if company.fs_div == "CFS" else "별도"
    formatted_value = (
        f"{schemas.format_ratio(point.value)}%"
        if point.unit == "%"
        else f"{point.value:,f}{'원' if point.unit == 'KRW' else ' ' + point.unit}"
    )
    source = f"조회 가능한 최신 {report}" if intro else report
    sentence = (
        f"{source} 기준 {company.corp_name}의 {basis} {lookup.label} 값은 "
        f"{formatted_value}입니다."
    )
    # 기존 근거 패널에 해당 지표의 ID만 전달해 금액과 비율 모두 원본을 열 수 있게 한다.
    analysis = AnalysisResult(
        mode="fallback", corp_codes=(company.corp_code,), period=period,
        summary="요청 지표의 공시 근거를 확인할 수 있습니다.",
        sections=(AnalysisSection(lookup.label, sentence, point.evidence_ids),),
        warnings=_collect_warnings(detail=detail, extra=(UNIT_WARNING,)),
    )
    return ToolExecutionResult(
        intent="DETAIL", status="PARTIAL" if intro else "OK",
        detail=detail, analysis=analysis, executed_tools=executed_tools,
        warnings=_collect_warnings(detail=detail, analysis=analysis),
        message=f"{intro} {sentence}".strip(),
    )


class ToolExecutor:
    """QueryPlan을 검증된 허용 도구 호출로 실행한다."""

    def __init__(
        self,
        finance: FinanceService,
        generator: ReportGenerator,
        *,
        max_tool_calls: int = MAX_TOOL_CALLS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._finance = finance
        self._generator = generator
        self._max_tool_calls = max_tool_calls
        self._clock = clock
        self._executing = False

    def execute(
        self,
        plan: QueryPlan,
        deadline: float,
        *,
        question: str = "",
    ) -> ToolExecutionResult:
        if self._executing:
            raise ToolRecursionError("도구 실행 중 재귀 호출은 허용되지 않습니다.")

        self._executing = True
        try:
            return self._execute_inner(plan, deadline, question=question)
        finally:
            self._executing = False

    def _execute_inner(
        self,
        plan: QueryPlan,
        deadline: float,
        *,
        question: str,
    ) -> ToolExecutionResult:
        if plan.state == "UNSUPPORTED" or plan.intent == "UNSUPPORTED":
            return ToolExecutionResult(
                intent="UNSUPPORTED",
                status="UNSUPPORTED",
                message=plan.message,
            )
        if plan.state == "NEED_CLARIFICATION":
            return ToolExecutionResult(
                intent=plan.intent,
                status="NEED_CLARIFICATION",
                message=plan.message,
            )

        ctx = ToolRunContext(
            max_calls=self._max_tool_calls,
            deadline=deadline,
            clock=self._clock,
        )

        if plan.intent == "SEARCH":
            return self._run_search(plan, ctx, deadline, question)
        if plan.intent == "DETAIL":
            return self._run_detail(plan, ctx, deadline, question)
        if plan.intent == "COMPARE":
            return self._run_compare(plan, ctx, deadline, question)
        if plan.intent == "ANALYZE":
            return self._run_analyze(plan, ctx, deadline, question)
        return ToolExecutionResult(
            intent="UNSUPPORTED",
            status="UNSUPPORTED",
            message="지원하지 않는 의도입니다.",
        )

    def _run_optional_analysis(
        self,
        ctx: ToolRunContext,
        facts: AnalysisFacts,
        question: str,
        plan: QueryPlan,
        deadline: float,
    ) -> tuple[AnalysisResult | None, tuple[str, ...]]:
        try:
            schemas.AnalyzeRequest(
                corp_codes=[c.company.corp_code for c in facts.companies],
                period=plan.period,
                question=question[:1000],
            )
        except ValidationError:
            return None, ("ANALYSIS_PARTIAL_FAILURE",)

        try:
            res = ctx.dispatch(
                "analyze",
                lambda: self._generator.generate(facts, question, plan.period, deadline),
            )
            return res, ()
        except (ToolDeadlineExceededError, LLMError) as exc:
            logger.warning("optional_analysis_failed error_code=%s", type(exc).__name__)
            return None, ("LLM_TIMEOUT",)
        except DataNotReadyError:
            raise
        except ToolRecursionError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("optional_analysis_error error_code=%s", type(exc).__name__)
            return None, ("ANALYSIS_PARTIAL_FAILURE",)

    def _run_search(
        self,
        plan: QueryPlan,
        ctx: ToolRunContext,
        deadline: float,
        question: str,
    ) -> ToolExecutionResult:
        try:
            req = schemas.SearchRequest.model_validate(plan.search_request).to_internal()
        except ValidationError:
            return ToolExecutionResult(
                intent="SEARCH",
                status="NEED_CLARIFICATION",
                message="검색 조건 형식이 올바르지 않습니다.",
            )

        search_res = ctx.dispatch(
            "search", lambda: self._finance.screen(req, rank_only=plan.rank_only)
        )
        analysis_res: AnalysisResult | None = None
        extra_warnings: tuple[str, ...] = ()
        status: ToolOutcomeStatus = "OK"

        if plan.needs_analysis and search_res.rows:
            top_details = tuple(
                self._finance.detail(row.company.corp_code)
                for row in search_res.rows[:MAX_SEARCH_ANALYSIS_COMPANIES]
            )
            facts = AnalysisFacts(companies=top_details, search_total=search_res.total)
            analysis_res, extra_warnings = self._run_optional_analysis(
                ctx, facts, question, plan, deadline
            )
            if analysis_res is None or analysis_res.mode == "unavailable":
                status = "PARTIAL"

        return ToolExecutionResult(
            intent="SEARCH",
            status=status,
            search=search_res,
            analysis=analysis_res,
            executed_tools=ctx.executed_tools,
            warnings=_collect_warnings(
                search=search_res,
                analysis=analysis_res,
                extra=extra_warnings,
            ),
        )

    def _run_detail(
        self,
        plan: QueryPlan,
        ctx: ToolRunContext,
        deadline: float,
        question: str,
    ) -> ToolExecutionResult:
        if len(plan.corp_codes) != 1:
            return ToolExecutionResult(
                intent="DETAIL",
                status="NEED_CLARIFICATION",
                message="상세 조회는 1개 기업을 지정해야 합니다.",
            )
        try:
            corp_code = _CORP_CODE_ADAPTER.validate_python(plan.corp_codes[0])
        except ValidationError:
            return ToolExecutionResult(
                intent="DETAIL",
                status="NEED_CLARIFICATION",
                message="기업코드 형식이 올바르지 않습니다.",
            )

        try:
            detail_res = ctx.dispatch("detail", lambda: self._finance.detail(corp_code))
        except CompanyNotFoundError:
            return ToolExecutionResult(
                intent="DETAIL",
                status="NEED_CLARIFICATION",
                executed_tools=ctx.executed_tools,
                message="요청한 기업을 찾을 수 없습니다.",
            )

        if plan.value_lookup is not None:
            return _value_lookup_result(plan, detail_res, ctx.executed_tools)

        analysis_res: AnalysisResult | None = None
        extra_warnings: tuple[str, ...] = ()
        status: ToolOutcomeStatus = "OK"

        if plan.needs_analysis:
            facts = AnalysisFacts(companies=(detail_res,))
            analysis_res, extra_warnings = self._run_optional_analysis(
                ctx, facts, question, plan, deadline
            )
            if analysis_res is None or analysis_res.mode == "unavailable":
                status = "PARTIAL"

        return ToolExecutionResult(
            intent="DETAIL",
            status=status,
            detail=detail_res,
            analysis=analysis_res,
            executed_tools=ctx.executed_tools,
            warnings=_collect_warnings(
                detail=detail_res,
                analysis=analysis_res,
                extra=extra_warnings,
            ),
        )

    def _run_compare(
        self,
        plan: QueryPlan,
        ctx: ToolRunContext,
        deadline: float,
        question: str,
    ) -> ToolExecutionResult:
        try:
            req = schemas.CompareRequest(
                corp_codes=list(plan.corp_codes),
                period=plan.period,
            ).to_internal()
        except ValidationError:
            return ToolExecutionResult(
                intent="COMPARE",
                status="NEED_CLARIFICATION",
                message="비교는 중복 없는 2~5개 기업코드를 지정해야 합니다.",
            )

        try:
            compare_res = ctx.dispatch("compare", lambda: self._finance.compare(req))
        except (CompanyNotFoundError, IncompatibleBasisError):
            return ToolExecutionResult(
                intent="COMPARE",
                status="NEED_CLARIFICATION",
                executed_tools=ctx.executed_tools,
                message="비교 대상 기업의 통화 또는 재무제표 기준이 일치하지 않습니다.",
            )

        analysis_res: AnalysisResult | None = None
        extra_warnings: tuple[str, ...] = ()
        status: ToolOutcomeStatus = "OK"

        if plan.needs_analysis:
            facts = AnalysisFacts(
                companies=compare_res.companies,
                comparison=compare_res,
            )
            analysis_res, extra_warnings = self._run_optional_analysis(
                ctx, facts, question, plan, deadline
            )
            if (
                analysis_res is None
                or analysis_res.mode == "unavailable"
                or "ANALYSIS_PARTIAL_FAILURE" in analysis_res.warnings
            ):
                status = "PARTIAL"

        return ToolExecutionResult(
            intent="COMPARE",
            status=status,
            comparison=compare_res,
            analysis=analysis_res,
            executed_tools=ctx.executed_tools,
            warnings=_collect_warnings(
                comparison=compare_res,
                analysis=analysis_res,
                extra=extra_warnings,
            ),
        )

    def _run_analyze(
        self,
        plan: QueryPlan,
        ctx: ToolRunContext,
        deadline: float,
        question: str,
    ) -> ToolExecutionResult:
        try:
            req = schemas.AnalyzeRequest(
                corp_codes=list(plan.corp_codes),
                period=plan.period,
                question=question[:1000],
            )
        except ValidationError:
            return ToolExecutionResult(
                intent="ANALYZE",
                status="NEED_CLARIFICATION",
                message="분석 대상은 중복 없는 1~5개 기업이어야 합니다.",
            )

        detail_res: DetailResult | None = None
        compare_res: CompareResult | None = None
        try:
            if len(req.corp_codes) == 1:
                detail_res = self._finance.detail(req.corp_codes[0])
                facts = AnalysisFacts(companies=(detail_res,))
            else:
                compare_res = self._finance.compare(
                    {"corp_codes": list(req.corp_codes), "period": req.period}
                )
                facts = AnalysisFacts(
                    companies=compare_res.companies,
                    comparison=compare_res,
                )
        except (CompanyNotFoundError, IncompatibleBasisError):
            return ToolExecutionResult(
                intent="ANALYZE",
                status="NEED_CLARIFICATION",
                message="분석 대상 기업의 존재 여부 또는 비교 기준을 확인해 주세요.",
            )

        try:
            analysis_res = ctx.dispatch(
                "analyze",
                lambda: self._generator.generate(facts, question, plan.period, deadline),
            )
        except LLMError:
            analysis_res = AnalysisResult(
                mode="unavailable",
                corp_codes=tuple(req.corp_codes),
                period=req.period,
                summary="분석을 생성할 수 없습니다.",
                sections=(),
                warnings=("LLM_UNAVAILABLE",),
            )

        status: ToolOutcomeStatus = "PARTIAL" if analysis_res.mode == "unavailable" else "OK"
        return ToolExecutionResult(
            intent="ANALYZE",
            status=status,
            detail=detail_res,
            comparison=compare_res,
            analysis=analysis_res,
            executed_tools=ctx.executed_tools,
            warnings=_collect_warnings(
                detail=detail_res,
                comparison=compare_res,
                analysis=analysis_res,
            ),
        )


def execute(
    plan: QueryPlan,
    deadline: float,
    *,
    finance: FinanceService,
    generator: ReportGenerator,
    question: str = "",
    max_tool_calls: int = MAX_TOOL_CALLS,
    clock: Callable[[], float] = time.monotonic,
) -> ToolExecutionResult:
    """QueryPlan을 실행해 ToolExecutionResult를 반환한다."""
    executor = ToolExecutor(
        finance=finance,
        generator=generator,
        max_tool_calls=max_tool_calls,
        clock=clock,
    )
    return executor.execute(plan, deadline, question=question)
