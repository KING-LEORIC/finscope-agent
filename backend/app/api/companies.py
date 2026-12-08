"""기업 탐색·상세·원본 근거 조회 HTTP API 라우터."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.api.deps import get_finance_service, get_repository
from app.core.protocols import DataRepository, FinanceService
from app.core.schemas import (
    CorpCode,
    DetailResult,
    ErrorResponse,
    Evidence,
    EvidenceId,
    SearchRequest,
    SearchResult,
    to_wire_detail_result,
    to_wire_evidence,
    to_wire_search_result,
)

router = APIRouter(prefix="/api/v1", tags=["companies"])


@router.post(
    "/companies/search",
    operation_id="searchCompanies",
    summary="기업 탐색",
    response_model=SearchResult,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def search_companies(
    payload: SearchRequest,
    finance: Annotated[FinanceService, Depends(get_finance_service)],
) -> SearchResult:
    """기본값({}) 또는 조건 기반 기업 목록을 검색한다."""
    result = finance.screen(payload.to_internal())
    return to_wire_search_result(result)


@router.get(
    "/companies/{corp_code}",
    operation_id="getCompany",
    summary="기업 상세",
    response_model=DetailResult,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        404: {"model": ErrorResponse, "description": "기업 없음"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def get_company(
    corp_code: Annotated[CorpCode, Path(description="8자리 숫자 기업코드")],
    finance: Annotated[FinanceService, Depends(get_finance_service)],
) -> DetailResult:
    """단일 기업의 3기간 재무제표·비율·시계열 상세를 조회한다."""
    detail = finance.detail(corp_code)
    return to_wire_detail_result(detail)


@router.get(
    "/evidence/{evidence_id}",
    operation_id="getEvidence",
    summary="원본 근거 조회",
    response_model=Evidence,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        404: {"model": ErrorResponse, "description": "근거 없음"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def get_evidence(
    evidence_id: Annotated[EvidenceId, Path(description="URL-safe 근거 ID (1~128자)")],
    repository: Annotated[DataRepository, Depends(get_repository)],
) -> Evidence:
    """지표·계정에 연결된 원본 재무 데이터 근거를 조회한다."""
    ev = repository.get_evidence(evidence_id)
    return to_wire_evidence(ev)
