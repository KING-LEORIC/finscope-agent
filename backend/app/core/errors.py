"""도메인 및 LLM 어댑터 내부 예외 정의.

HTTPException을 직접 발생시키지 않고, API 경계(main.py)에서 공통 ErrorResponse로 변환한다.
"""
from typing import Any, Literal

ErrorCode = Literal[
    "VALIDATION_ERROR",
    "COMPANY_NOT_FOUND",
    "EVIDENCE_NOT_FOUND",
    "INCOMPATIBLE_BASIS",
    "DATA_NOT_READY",
    "INTERNAL_ERROR",
]


class DomainError(Exception):
    """HTTP 오류 envelope로 변환되는 도메인 기반 예외."""

    def __init__(
        self,
        code: ErrorCode,
        status_code: int,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.status_code: int = status_code
        self.message: str = message
        self.details: dict[str, Any] = dict(details) if details is not None else {}


class ValidationDomainError(DomainError):
    """요청·경계 입력 검증 실패 (HTTP 422)."""

    def __init__(
        self,
        message: str = "입력 형식 또는 범위가 올바르지 않습니다.",
        issues: list[dict[str, Any]] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if issues is not None:
            merged["issues"] = list(issues)
        elif not merged.get("issues"):
            merged["issues"] = [{"loc": [], "message": message}]
        super().__init__(
            code="VALIDATION_ERROR",
            status_code=422,
            message=message,
            details=merged,
        )


class CompanyNotFoundError(DomainError):
    """존재하지 않는 기업코드 조회 (HTTP 404)."""

    def __init__(
        self,
        corp_code: str | None = None,
        message: str = "요청한 기업을 찾을 수 없습니다.",
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if corp_code is not None:
            merged.setdefault("corp_code", corp_code)
        super().__init__(
            code="COMPANY_NOT_FOUND",
            status_code=404,
            message=message,
            details=merged,
        )


class EvidenceNotFoundError(DomainError):
    """존재하지 않는 근거 ID 조회 (HTTP 404)."""

    def __init__(
        self,
        evidence_id: str | None = None,
        message: str = "요청한 근거 데이터를 찾을 수 없습니다.",
        details: dict[str, Any] | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if evidence_id is not None:
            merged.setdefault("evidence_id", evidence_id)
        super().__init__(
            code="EVIDENCE_NOT_FOUND",
            status_code=404,
            message=message,
            details=merged,
        )


class IncompatibleBasisError(DomainError):
    """다기업 비교 기준(통화·FS·연도·보고서) 불일치 (HTTP 409)."""

    def __init__(
        self,
        message: str = "비교 대상 기업의 기준이 일치하지 않습니다.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="INCOMPATIBLE_BASIS",
            status_code=409,
            message=message,
            details=details,
        )


class DataNotReadyError(DomainError):
    """데이터 로드 또는 준비 상태 미완료 (HTTP 503)."""

    def __init__(
        self,
        message: str = "데이터가 준비되지 않았습니다.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="DATA_NOT_READY",
            status_code=503,
            message=message,
            details=details,
        )


class InternalDomainError(DomainError):
    """예기치 않은 내부 처리 또는 계약 직렬화 실패 (HTTP 500)."""

    def __init__(
        self,
        message: str = "서버 오류가 발생했습니다.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code="INTERNAL_ERROR",
            status_code=500,
            message=message,
            details=details,
        )


class LLMError(Exception):
    """LLM 어댑터 공용 내부 예외 (fallback 변환 대상)."""


class LLMTimeoutError(LLMError):
    """LLM 호출 제한 시간 초과."""


class LLMInvalidOutputError(LLMError):
    """LLM 구조화 출력 파싱·스키마 검증 실패."""


class LLMProviderError(LLMError):
    """LLM 공급자 호출 오류 또는 키 미설정."""
