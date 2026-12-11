"""Agent 오케스트레이션 서비스 (질문 계획 → 허용 도구 실행 → 응답 조합)."""

import inspect
import logging
from collections.abc import Callable
from time import monotonic

from pydantic import ValidationError

from app.agent.router import AgentRouter, RetryBudget, validate_query_plan
from app.agent.tools import (
    MAX_TOOL_CALLS,
    ToolExecutionError,
    ToolExecutionResult,
    ToolExecutor,
)
from app.core import schemas
from app.core.errors import (
    CompanyNotFoundError,
    DataNotReadyError,
    DomainError,
    InternalDomainError,
    LLMError,
)
from app.core.internal_models import (
    AgentRequest,
    AgentResponse,
    AnalysisFacts,
    AnalysisResult,
    Context,
    ContextSearch,
    Intent,
    Period,
    QueryPlan,
    SearchRequest,
)
from app.core.protocols import (
    AgentPlanner,
    DataRepository,
    FinanceService,
    ReportGenerator,
)
from app.core.semantic_rules import UNIT_WARNING

logger = logging.getLogger("finscope.agent.service")

AGENT_REQUEST_BUDGET_SECONDS: float = 45.0
MAX_CONTEXT_CORP_CODES: int = 5
VALID_PERIODS: tuple[Period, ...] = ("two_back", "previous", "current")
VALID_INTENTS: tuple[Intent, ...] = ("SEARCH", "DETAIL", "COMPARE", "ANALYZE", "UNSUPPORTED")


class _BudgetedReportGenerator:
    """요청 단위 공유 RetryBudget(최대 1회)을 적용하는 ReportGenerator 래퍼."""

    def __init__(
        self,
        inner: ReportGenerator,
        retry_budget: RetryBudget,
        clock: Callable[[], float],
    ) -> None:
        self._inner = inner
        self._budget = retry_budget
        self._clock = clock

    def generate(
        self,
        result: AnalysisFacts,
        question: str,
        period: Period,
        deadline: float,
    ) -> AnalysisResult:
        while True:
            try:
                return self._inner.generate(result, question, period, deadline)
            except LLMError:
                if self._clock() < deadline and self._budget.consume():
                    continue
                raise


class AgentService:
    """요청별 독립 문맥과 45초 예산을 관리하는 Agent 오케스트레이터."""

    def __init__(
        self,
        repository: DataRepository,
        finance: FinanceService,
        generator: ReportGenerator,
        planner: AgentPlanner | None = None,
        *,
        request_budget_seconds: float = AGENT_REQUEST_BUDGET_SECONDS,
        max_tool_calls: int = MAX_TOOL_CALLS,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._repository = repository
        self._finance = finance
        self._generator = generator
        self._planner: AgentPlanner = (
            planner if planner is not None else AgentRouter(repository=repository)
        )
        self._request_budget_seconds = request_budget_seconds
        self._max_tool_calls = max_tool_calls
        self._clock = clock

    def run(self, request: AgentRequest) -> AgentResponse:
        now_fn = self._clock if self._clock is not None else monotonic
        start = now_fn()
        deadline = start + self._request_budget_seconds
        retry_budget = RetryBudget(remaining=1)

        safe_ctx = self._sanitize_context(request.get("context"))
        question = request.get("question", "")
        if not isinstance(question, str) or not question.strip() or len(question) > 1000:
            return AgentResponse(
                intent="SEARCH",
                status="NEED_CLARIFICATION",
                message="질문을 1~1000자 이내로 입력해 주세요.",
                search=None,
                detail=None,
                comparison=None,
                analysis=None,
                suggestions=(),
                context=safe_ctx,
                warnings=(),
            )

        try:
            raw_plan = self._call_planner(question, safe_ctx, deadline, retry_budget)
        except DataNotReadyError:
            raise
        except LLMError as exc:
            logger.warning("agent_planner_llm_error error_code=%s", type(exc).__name__)
            return AgentResponse(
                intent="SEARCH",
                status="NEED_CLARIFICATION",
                message="질문을 해석하지 못했습니다. 기업명이나 조건을 구체적으로 입력해 주세요.",
                search=None,
                detail=None,
                comparison=None,
                analysis=None,
                suggestions=(),
                context=safe_ctx,
                warnings=(),
            )

        validated_plan = validate_query_plan(raw_plan, self._repository)
        budgeted_generator = _BudgetedReportGenerator(
            self._generator, retry_budget, now_fn
        )
        executor = ToolExecutor(
            finance=self._finance,
            generator=budgeted_generator,
            max_tool_calls=self._max_tool_calls,
            clock=now_fn,
        )

        try:
            exec_res = executor.execute(validated_plan, deadline, question=question)
        except DataNotReadyError:
            raise
        except ToolExecutionError as exc:
            logger.error("agent_tool_execution_error error_code=%s", type(exc).__name__)
            raise InternalDomainError(
                message="요청 처리 시간이 초과되었거나 실행 제한에 도달했습니다."
            ) from exc
        except DomainError:
            raise
        except Exception as exc:
            logger.error("agent_unexpected_error error_code=%s", type(exc).__name__)
            raise InternalDomainError() from exc

        response = self._assemble_response(validated_plan, exec_res, safe_ctx)
        logger.info(
            "agent_run intent=%s status=%s tools=%s elapsed_ms=%.1f",
            response.intent,
            response.status,
            ",".join(exec_res.executed_tools),
            (now_fn() - start) * 1000,
        )
        return response

    def _sanitize_context(self, raw_ctx: Context | None) -> Context:
        """입력 문맥의 기업코드·의도·기간·검색 조건을 검증하고 불완전한 항목은 안전 제거한다."""
        if not raw_ctx:
            return {"corp_codes": [], "last_intent": None}
        verified: list[str] = []
        for code in raw_ctx.get("corp_codes", []):
            if not isinstance(code, str) or code in verified:
                continue
            try:
                self._repository.get_company(code)
            except CompanyNotFoundError:
                continue
            verified.append(code)
            if len(verified) >= MAX_CONTEXT_CORP_CODES:
                break

        raw_intent = raw_ctx.get("last_intent")
        last_intent: Intent | None = raw_intent if raw_intent in VALID_INTENTS else None
        sanitized: Context = {
            "corp_codes": verified,
            "last_intent": last_intent,
        }

        raw_period = raw_ctx.get("last_period")
        if raw_period in VALID_PERIODS:
            sanitized["last_period"] = raw_period
            raw_search = raw_ctx.get("last_search")
            # dependentRequired: last_period가 유효할 때만 last_search를 검증해 보존한다.
            if raw_search is not None:
                try:
                    validated = schemas.ContextSearch.model_validate(raw_search)
                except ValidationError:
                    pass
                else:
                    sanitized["last_search"] = validated.to_internal()

        return sanitized

    def _call_planner(
        self,
        question: str,
        context: Context,
        deadline: float,
        retry_budget: RetryBudget,
    ) -> QueryPlan:
        if isinstance(self._planner, AgentRouter) or (
            "retry_budget" in inspect.signature(self._planner.plan).parameters
        ):
            return self._planner.plan(
                question, context, deadline, retry_budget=retry_budget
            )  # type: ignore[call-arg]
        return self._planner.plan(question, context, deadline)

    def _assemble_response(
        self,
        plan: QueryPlan,
        exec_res: ToolExecutionResult,
        safe_ctx: Context,
    ) -> AgentResponse:
        if exec_res.status == "UNSUPPORTED":
            intent: Intent = "UNSUPPORTED"
        elif exec_res.status == "NEED_CLARIFICATION" and exec_res.intent == "UNSUPPORTED":
            intent = "SEARCH"
        else:
            intent = exec_res.intent

        message = _build_message(plan, exec_res)
        next_ctx = _build_context(plan, intent, exec_res, safe_ctx)
        suggestions = _build_suggestions(intent, exec_res)

        if exec_res.status in ("NEED_CLARIFICATION", "UNSUPPORTED"):
            warnings: tuple[str, ...] = ()
        else:
            merged = list(dict.fromkeys(exec_res.warnings))
            has_data = any(
                x is not None
                for x in (exec_res.search, exec_res.detail, exec_res.comparison)
            ) or (
                exec_res.analysis is not None and exec_res.analysis.mode != "unavailable"
            )
            if has_data and UNIT_WARNING not in merged:
                merged.append(UNIT_WARNING)
            warnings = tuple(merged)

        return AgentResponse(
            intent=intent,
            status=exec_res.status,
            message=message,
            search=exec_res.search,
            detail=exec_res.detail,
            comparison=exec_res.comparison,
            analysis=exec_res.analysis,
            suggestions=suggestions,
            context=next_ctx,
            warnings=warnings,
        )


def _build_message(plan: QueryPlan, exec_res: ToolExecutionResult) -> str:
    if exec_res.status in ("NEED_CLARIFICATION", "UNSUPPORTED"):
        return exec_res.message or plan.message or "요청을 확인해 주세요."

    if exec_res.intent == "SEARCH" and exec_res.search is not None:
        total = exec_res.search.total
        if exec_res.analysis is not None:
            analyzed = list(exec_res.analysis.corp_codes)
            return (
                f"전체 {total}건 중 상위 {len(analyzed)}개 기업"
                f"({', '.join(analyzed)})을 분석했습니다."
            )
        if exec_res.status == "PARTIAL":
            return f"전체 {total}건 검색 결과를 조회했으나 선택 분석에 실패했습니다."
        return f"조건에 맞는 기업 {total}건을 조회했습니다."

    if exec_res.intent == "DETAIL" and exec_res.detail is not None:
        if exec_res.message:
            return exec_res.message
        name = exec_res.detail.company.corp_name
        if exec_res.status == "PARTIAL":
            if exec_res.analysis is None:
                return f"{name} 상세 데이터를 조회했으나 선택 분석에 실패했습니다."
            if exec_res.analysis.mode == "unavailable":
                return f"{name} 상세 데이터를 조회했습니다. {exec_res.analysis.summary}"
        return f"{name} 상세 재무 정보를 조회했습니다."

    if exec_res.intent == "COMPARE" and exec_res.comparison is not None:
        count = len(exec_res.comparison.companies)
        if exec_res.status == "PARTIAL":
            if exec_res.analysis is None:
                return f"{count}개 기업 비교 결과를 조회했으나 선택 분석에 실패했습니다."
            return f"{count}개 기업을 조회했습니다. 일부 요청 지표의 비교 근거가 부족합니다."
        return f"{count}개 기업의 재무 지표를 비교했습니다."

    if exec_res.intent == "ANALYZE" and exec_res.analysis is not None:
        if exec_res.analysis.mode == "unavailable":
            return exec_res.analysis.summary
        return f"{len(exec_res.analysis.corp_codes)}개 기업 재무 분석을 완료했습니다."

    return plan.message or "요청을 처리했습니다."


def _copy_context_search(src: ContextSearch) -> ContextSearch:
    """요청 간 mutable list/dict 공유로 인한 문맥 오염을 막기 위해 깊은 복사한다."""
    return {
        "query": src["query"],
        "currency": src["currency"],
        "fs_div": src["fs_div"],
        "filters": [dict(f) for f in src["filters"]],  # type: ignore[misc]
        "trends": [dict(t) for t in src["trends"]],  # type: ignore[misc]
        "sort": dict(src["sort"]),  # type: ignore[typeddict-item]
    }


def _extract_context_search(applied: SearchRequest) -> ContextSearch:
    """SearchResult.applied에서 기간·페이지 정보를 제외한 6개 검색 조건을 복사한다."""
    return {
        "query": applied["query"],
        "currency": applied["currency"],
        "fs_div": applied["fs_div"],
        "filters": [dict(f) for f in applied["filters"]],  # type: ignore[misc]
        "trends": [dict(t) for t in applied["trends"]],  # type: ignore[misc]
        "sort": dict(applied["sort"]),  # type: ignore[typeddict-item]
    }


def _build_context(
    plan: QueryPlan,
    intent: Intent,
    exec_res: ToolExecutionResult,
    safe_ctx: Context,
) -> Context:
    """실행 결과 상태와 의도에 따라 다음 요청으로 넘길 v8.0 Context를 조립한다.

    - NEED_CLARIFICATION/UNSUPPORTED: 직전 검증된 safe_ctx(last_period/last_search 포함) 유지.
    - OK/PARTIAL + SEARCH: applied에서 last_period와 last_search(6필드)를 복사.
    - OK/PARTIAL + DETAIL/COMPARE/ANALYZE: last_search 키를 반드시 생략하고 실제 기간만 기록.
    """
    if exec_res.status in ("NEED_CLARIFICATION", "UNSUPPORTED"):
        preserved: Context = {
            "corp_codes": list(safe_ctx["corp_codes"])[:MAX_CONTEXT_CORP_CODES],
            "last_intent": safe_ctx["last_intent"],
        }
        if "last_period" in safe_ctx:
            preserved["last_period"] = safe_ctx["last_period"]
        if "last_search" in safe_ctx:
            preserved["last_search"] = _copy_context_search(safe_ctx["last_search"])
        return preserved

    if intent == "SEARCH" and exec_res.search is not None:
        applied = exec_res.search.applied
        corp_codes = (
            list(exec_res.analysis.corp_codes)[:MAX_CONTEXT_CORP_CODES]
            if exec_res.analysis is not None
            else []
        )
        return {
            "corp_codes": corp_codes,
            "last_intent": "SEARCH",
            "last_period": applied["period"],
            "last_search": _extract_context_search(applied),
        }

    # DETAIL/COMPARE/ANALYZE 전환 시에는 last_search 키를 의도적으로 생략해
    # 이후 후속 질문이 이전 검색 조건을 잘못 이어받는 stale search를 차단한다.
    if intent == "DETAIL" and exec_res.detail is not None:
        period = exec_res.analysis.period if exec_res.analysis is not None else plan.period
        return {
            "corp_codes": [exec_res.detail.company.corp_code],
            "last_intent": "DETAIL",
            "last_period": period,
        }

    if intent == "COMPARE" and exec_res.comparison is not None:
        return {
            "corp_codes": [c.company.corp_code for c in exec_res.comparison.companies][
                :MAX_CONTEXT_CORP_CODES
            ],
            "last_intent": "COMPARE",
            "last_period": exec_res.comparison.period,
        }

    if intent == "ANALYZE" and exec_res.analysis is not None:
        return {
            "corp_codes": list(exec_res.analysis.corp_codes)[:MAX_CONTEXT_CORP_CODES],
            "last_intent": "ANALYZE",
            "last_period": exec_res.analysis.period,
        }

    return {"corp_codes": [], "last_intent": intent, "last_period": plan.period}


def _build_suggestions(intent: Intent, exec_res: ToolExecutionResult) -> tuple[str, ...]:
    if exec_res.status in ("NEED_CLARIFICATION", "UNSUPPORTED"):
        return ()
    if intent == "SEARCH" and exec_res.search is not None and exec_res.search.rows:
        first_name = exec_res.search.rows[0].company.corp_name
        return (f"{first_name} 상세", f"{first_name} 수익성 분석")
    if intent == "DETAIL" and exec_res.detail is not None:
        name = exec_res.detail.company.corp_name
        return (f"{name} 수익성 분석",)
    return ()
