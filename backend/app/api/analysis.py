"""기업 비교·AI 재무 분석 HTTP API 라우터."""

import logging
import time
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_finance_service, get_generator
from app.core.errors import LLMError
from app.core.internal_models import (
    AnalysisFacts,
)
from app.core.internal_models import (
    AnalysisResult as InternalAnalysisResult,
)
from app.core.protocols import FinanceService, ReportGenerator
from app.core.schemas import (
    AnalysisResult,
    AnalyzeRequest,
    CompareRequest,
    CompareResult,
    ErrorResponse,
    to_wire_analysis_result,
    to_wire_compare_result,
)

logger = logging.getLogger("finscope.api.analysis")

ANALYZE_REQUEST_BUDGET_SECONDS: float = 45.0

router = APIRouter(prefix="/api/v1", tags=["analysis"])


@router.post(
    "/compare",
    operation_id="compareCompanies",
    summary="기업 비교",
    response_model=CompareResult,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        404: {"model": ErrorResponse, "description": "기업 없음"},
        409: {"model": ErrorResponse, "description": "비교 기준 불일치"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def compare_companies(
    payload: CompareRequest,
    finance: Annotated[FinanceService, Depends(get_finance_service)],
) -> CompareResult:
    """동일 기준(통화·FS·연도·보고서) 2~5개 기업의 재무 지표를 비교한다."""
    result = finance.compare(payload.to_internal())
    return to_wire_compare_result(result)


@router.post(
    "/analyze",
    operation_id="analyzeCompanies",
    summary="재무 분석",
    response_model=AnalysisResult,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        404: {"model": ErrorResponse, "description": "기업 없음"},
        409: {"model": ErrorResponse, "description": "비교 기준 불일치"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def analyze_companies(
    payload: AnalyzeRequest,
    finance: Annotated[FinanceService, Depends(get_finance_service)],
    generator: Annotated[ReportGenerator, Depends(get_generator)],
) -> AnalysisResult:
    """선택된 1~5개 기업의 검증된 재무 사실 기반 AI 분석 보고서를 생성한다."""
    deadline = time.monotonic() + ANALYZE_REQUEST_BUDGET_SECONDS
    if len(payload.corp_codes) == 1:
        detail = finance.detail(payload.corp_codes[0])
        facts = AnalysisFacts(companies=(detail,))
    else:
        comparison = finance.compare(
            {"corp_codes": list(payload.corp_codes), "period": payload.period}
        )
        facts = AnalysisFacts(
            companies=comparison.companies,
            comparison=comparison,
        )

    try:
        result = generator.generate(facts, payload.question, payload.period, deadline)
    except LLMError as exc:
        logger.warning("analyze_llm_error error_code=%s", type(exc).__name__)
        result = InternalAnalysisResult(
            mode="unavailable",
            corp_codes=tuple(payload.corp_codes),
            period=payload.period,
            summary="분석을 생성할 수 없습니다.",
            sections=(),
            warnings=("LLM_UNAVAILABLE",),
        )

    return to_wire_analysis_result(result)
