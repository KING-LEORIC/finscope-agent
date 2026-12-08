"""Agent 자연어 질의 HTTP API 라우터."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AgentServiceProtocol, get_agent_service
from app.core.schemas import (
    AgentRequest,
    AgentResponse,
    ErrorResponse,
    to_wire_agent_response,
)

router = APIRouter(prefix="/api/v1", tags=["agent"])


@router.post(
    "/agent/query",
    operation_id="queryAgent",
    summary="자연어 질의",
    response_model=AgentResponse,
    responses={
        422: {"model": ErrorResponse, "description": "입력 검증 오류"},
        503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
        500: {"model": ErrorResponse, "description": "서버 오류"},
    },
)
def query_agent(
    payload: AgentRequest,
    agent_service: Annotated[AgentServiceProtocol, Depends(get_agent_service)],
) -> AgentResponse:
    """자연어 질의를 계획·도구 실행·응답 계약 검증 후 반환한다."""
    result = agent_service.run(payload.to_internal())
    return to_wire_agent_response(result)
