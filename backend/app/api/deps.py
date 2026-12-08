"""FastAPI 의존성 주입 및 준비 상태 검증 모듈.

app.state에 보관된 준비 상태와 서비스 객체를 반환하며,
미준비 또는 기동 실패 상태에서는 DataNotReadyError(503)를 발생시킨다.
"""
from dataclasses import dataclass
from typing import Annotated, Any, Protocol

from fastapi import Depends, Request

from app.core.errors import DataNotReadyError
from app.core.internal_models import AgentRequest, AgentResponse
from app.core.protocols import DataRepository, FinanceService, ReportGenerator


@dataclass(frozen=True)
class ReadyState:
    """데이터 준비 완료 상태 메타데이터."""

    dataset_hash: str
    company_count: int


class AgentServiceProtocol(Protocol):
    """AgentService 의존성 주입용 구조적 인터페이스."""

    def run(self, request: AgentRequest) -> AgentResponse: ...


def get_ready_state(request: Request) -> ReadyState:
    """준비된 데이터 상태를 반환하며, 미준비·실패 시 DATA_NOT_READY(503)를 발생시킨다."""
    if getattr(request.app.state, "startup_error", None) is not None:
        raise DataNotReadyError()
    state = getattr(request.app.state, "ready_state", None)
    if not isinstance(state, ReadyState):
        raise DataNotReadyError()
    return state


def _get_state_service(request: Request, attr_name: str) -> Any:
    if getattr(request.app.state, "startup_error", None) is not None:
        raise DataNotReadyError()
    service = getattr(request.app.state, attr_name, None)
    if service is None:
        raise DataNotReadyError()
    return service


def get_repository(
    request: Request,
    _ready: Annotated[ReadyState, Depends(get_ready_state)],
) -> DataRepository:
    """DataRepository 의존성을 반환한다."""
    return _get_state_service(request, "repository")


def get_finance_service(
    request: Request,
    _ready: Annotated[ReadyState, Depends(get_ready_state)],
) -> FinanceService:
    """FinanceService 의존성을 반환한다."""
    return _get_state_service(request, "finance_service")


def get_generator(
    request: Request,
    _ready: Annotated[ReadyState, Depends(get_ready_state)],
) -> ReportGenerator:
    """ReportGenerator 의존성을 반환한다."""
    return _get_state_service(request, "generator")


def get_agent_service(
    request: Request,
    _ready: Annotated[ReadyState, Depends(get_ready_state)],
) -> AgentServiceProtocol:
    """AgentService 의존성을 반환한다."""
    return _get_state_service(request, "agent_service")
