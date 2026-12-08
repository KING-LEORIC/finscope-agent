"""공용 LLMClient 계약의 OpenAI Responses API 어댑터."""

import asyncio
import json
import time
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from typing import Any, NoReturn, cast

from jsonschema.exceptions import SchemaError, ValidationError
from jsonschema.validators import validator_for
from openai import APIError, APIResponseValidationError, APITimeoutError, AsyncOpenAI
from openai.types.responses import Response, ResponseInputParam

from app.core.config import Settings
from app.core.errors import LLMInvalidOutputError, LLMProviderError, LLMTimeoutError

_MAX_CALL_SECONDS = 20.0


class OpenAILLMClient:
    """재무 분석 생성기와 Agent 계획기가 함께 쓰는 구조화 응답 클라이언트."""

    def __init__(
        self,
        settings: Settings,
        *,
        sdk_factory: Callable[[], AsyncOpenAI] | None = None,
    ) -> None:
        """모델과 키를 설정에서 읽고 필요하면 테스트용 SDK 팩터리를 받는다."""
        self._model = settings.llm_model.strip()
        self._api_key = settings.llm_api_key.strip()
        self._sdk_factory = sdk_factory

    def complete_json(
        self, messages: list[dict[str, str]], schema: dict, deadline: float
    ) -> dict:
        """공유 기한 안에서 한 번 호출하고 JSON 객체를 요청 스키마로 재검증한다."""
        call_deadline = min(deadline, time.monotonic() + _MAX_CALL_SECONDS)
        _remaining_seconds(call_deadline)
        if not self._model or (self._sdk_factory is None and not self._api_key):
            raise LLMProviderError("LLM API 키 또는 모델이 설정되지 않았습니다.")

        validator = validator_for(schema)
        try:
            validator.check_schema(schema)
        except SchemaError:
            raise LLMInvalidOutputError(
                "LLM 출력 스키마가 올바르지 않습니다."
            ) from None

        try:
            response = _run_request(self._request(messages, schema, call_deadline))
        except (APITimeoutError, TimeoutError):
            raise LLMTimeoutError("LLM 호출 시간이 초과되었습니다.") from None
        except (APIResponseValidationError, json.JSONDecodeError):
            raise LLMInvalidOutputError("LLM 응답 형식이 올바르지 않습니다.") from None
        except APIError:
            raise LLMProviderError("LLM 공급자 호출에 실패했습니다.") from None

        _remaining_seconds(call_deadline)
        result = _read_response(response)
        try:
            validator(schema).validate(result)
        except ValidationError:
            raise LLMInvalidOutputError(
                "LLM 응답이 요청 스키마와 일치하지 않습니다."
            ) from None
        _remaining_seconds(call_deadline)
        return result

    async def _request(
        self, messages: list[dict[str, str]], schema: dict, deadline: float
    ) -> Response:
        """전체 기한에 도달하면 HTTP 요청을 취소하고 SDK 연결을 정리한다."""
        # SDK의 개별 읽기 타임아웃은 조각이 올 때마다 갱신되므로 호출 전체를 감싼다.
        async with asyncio.timeout(_remaining_seconds(deadline)):
            sdk = (
                self._sdk_factory()
                if self._sdk_factory is not None
                else AsyncOpenAI(api_key=self._api_key)
            )
            # 호출마다 같은 이벤트 루프에서 SDK를 열고 닫아 연결의 루프 간 재사용을 피한다.
            async with sdk:
                # 요청 전체의 재시도 예산은 상위 호출자가 관리한다.
                return await sdk.with_options(max_retries=0).responses.create(
                    model=self._model,
                    input=cast(ResponseInputParam, messages),
                    text={
                        "format": {
                            "type": "json_schema",
                            "name": "finsight_response",
                            "strict": True,
                            "schema": schema,
                        }
                    },
                    store=False,
                    timeout=_remaining_seconds(deadline),
                )


def _run_request(request: Coroutine[Any, Any, Response]) -> Response:
    """동기 계약을 유지하며 현재 스레드의 루프가 이미 실행 중이면 별도 루프를 사용한다."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(request)
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(asyncio.run, request).result()


def _remaining_seconds(deadline: float) -> float:
    """절대 monotonic 기한에서 실제로 사용할 수 있는 시간을 구한다."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise LLMTimeoutError("LLM 호출 시간이 초과되었습니다.")
    return remaining


def _read_response(response: Response) -> dict[str, Any]:
    """완료된 모델 결과에서 거절 및 비표준 JSON을 제외하고 객체를 읽는다."""
    if not isinstance(response, Response):
        raise LLMInvalidOutputError("LLM 응답 형식이 올바르지 않습니다.")
    if response.status == "failed":
        raise LLMProviderError("LLM 공급자 호출에 실패했습니다.")
    if response.status != "completed":
        raise LLMInvalidOutputError("LLM 응답이 완료되지 않았습니다.")

    try:
        if any(
            content.type == "refusal"
            for item in response.output
            if item.type == "message"
            for content in item.content
        ):
            raise LLMInvalidOutputError("LLM이 구조화 응답을 반환하지 않았습니다.")
        result = json.loads(
            response.output_text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except (AttributeError, TypeError, ValueError):
        raise LLMInvalidOutputError("LLM 응답을 JSON으로 읽을 수 없습니다.") from None
    if not isinstance(result, dict):
        raise LLMInvalidOutputError("LLM 응답은 JSON 객체여야 합니다.")
    return result


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """같은 키의 이전 값을 덮어쓰는 모호한 JSON 응답을 거부한다."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("JSON 객체에 중복 키가 있습니다.")
    return result


def _reject_constant(_constant: str) -> NoReturn:
    """JSON 표준에 없는 NaN과 Infinity를 거부한다."""
    raise ValueError("JSON 객체에 유효하지 않은 숫자가 있습니다.")
