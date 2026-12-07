"""FastAPI 애플리케이션 엔트리포인트 (1차 기본 서버).

/health, 공통 ErrorResponse 오류 핸들러, CORS 및 OpenAPI 422 스키마 정렬을 제공한다.
"""
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated, Any
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.core.errors import DataNotReadyError, DomainError, ErrorCode
from app.core.schemas import ErrorDetail, ErrorResponse, HealthResult

logger = logging.getLogger("finscope.api")


@dataclass(frozen=True)
class ReadyState:
    """데이터 준비 완료 상태 메타데이터."""

    dataset_hash: str
    company_count: int


def get_ready_state(request: Request) -> ReadyState:
    """준비된 데이터 상태를 반환하며, 미준비 시 DATA_NOT_READY(503)를 발생시킨다."""
    state = getattr(request.app.state, "ready_state", None)
    if not isinstance(state, ReadyState):
        raise DataNotReadyError()
    return state


@asynccontextmanager
async def lifespan(app: FastAPI):
    """애플리케이션 시작 시 준비 상태 기본값을 초기화한다."""
    if not hasattr(app.state, "ready_state"):
        app.state.ready_state = None
    if not hasattr(app.state, "startup_error"):
        app.state.startup_error = None
    yield


def _get_request_id(request: Request) -> str:
    existing = getattr(request.state, "request_id", None)
    if isinstance(existing, str) and existing:
        return existing
    request_id = f"req-{uuid4().hex[:12]}"
    request.state.request_id = request_id
    return request_id


def _error_json_response(
    status_code: int,
    code: ErrorCode,
    message: str,
    request_id: str,
    details: dict[str, Any],
) -> JSONResponse:
    envelope = ErrorResponse(
        error=ErrorDetail(
            code=code,
            message=message,
            request_id=request_id,
            details=details,
        )
    )
    return JSONResponse(status_code=status_code, content=envelope.model_dump(mode="json"))


def create_app(settings: Settings | None = None) -> FastAPI:
    """FastAPI 앱 인스턴스를 생성하고 공통 미들웨어·핸들러·라우트를 등록한다."""
    resolved = settings or get_settings()
    app = FastAPI(title="FinSight AI API", version="4.1.0", lifespan=lifespan)

    origin = resolved.frontend_origin.strip()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin] if origin else [],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.warning(
            "domain_error request_id=%s path=%s status=%s code=%s",
            request_id,
            request.url.path,
            exc.status_code,
            exc.code,
        )
        return _error_json_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request_id=request_id,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        request_id = _get_request_id(request)
        issues: list[dict[str, Any]] = []
        for err in exc.errors():
            loc = [
                part if (isinstance(part, (str, int)) and not isinstance(part, bool)) else str(part)
                for part in err.get("loc", ())
            ]
            issues.append(
                {
                    "loc": loc,
                    "message": str(err.get("msg", "입력값이 올바르지 않습니다.")),
                }
            )
        if not issues:
            issues = [{"loc": [], "message": "입력 형식 또는 범위가 올바르지 않습니다."}]
        logger.warning(
            "validation_error request_id=%s path=%s status=422 code=VALIDATION_ERROR",
            request_id,
            request.url.path,
        )
        return _error_json_response(
            status_code=422,
            code="VALIDATION_ERROR",
            message="입력 형식 또는 범위가 올바르지 않습니다.",
            request_id=request_id,
            details={"issues": issues},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = _get_request_id(request)
        logger.error(
            "internal_error request_id=%s path=%s status=500 code=INTERNAL_ERROR exc_type=%s",
            request_id,
            request.url.path,
            type(exc).__name__,
        )
        return _error_json_response(
            status_code=500,
            code="INTERNAL_ERROR",
            message="서버 오류가 발생했습니다.",
            request_id=request_id,
            details={},
        )

    @app.get(
        "/health",
        operation_id="health",
        summary="데이터 준비 상태",
        response_model=HealthResult,
        responses={
            503: {"model": ErrorResponse, "description": "데이터 준비 실패"},
            500: {"model": ErrorResponse, "description": "서버 오류"},
        },
    )
    def health(state: Annotated[ReadyState, Depends(get_ready_state)]) -> HealthResult:
        return HealthResult(
            status="ready",
            dataset_hash=state.dataset_hash,
            company_count=state.company_count,
        )

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        schemas = schema.setdefault("components", {}).setdefault("schemas", {})
        if "ErrorResponse" not in schemas:
            err_schema = ErrorResponse.model_json_schema(
                ref_template="#/components/schemas/{model}"
            )
            defs = err_schema.pop("$defs", {})
            schemas.update(defs)
            schemas["ErrorResponse"] = err_schema
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if not isinstance(operation, dict):
                    continue
                resp_422 = operation.get("responses", {}).get("422")
                if not isinstance(resp_422, dict):
                    continue
                app_json = resp_422.get("content", {}).get("application/json")
                if isinstance(app_json, dict):
                    app_json["schema"] = {"$ref": "#/components/schemas/ErrorResponse"}
        schemas.pop("HTTPValidationError", None)
        schemas.pop("ValidationError", None)
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
