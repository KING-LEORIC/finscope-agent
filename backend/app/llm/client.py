"""공용 LLMClient 계약의 OpenAI Responses API 어댑터."""

import json
import time
from typing import Any, NoReturn, cast

from jsonschema.exceptions import SchemaError, ValidationError
from jsonschema.validators import validator_for
from openai import APIError, APIResponseValidationError, APITimeoutError, OpenAI
from openai.types.responses import Response, ResponseInputParam

from app.core.config import Settings
from app.core.errors import LLMInvalidOutputError, LLMProviderError, LLMTimeoutError

_MAX_CALL_SECONDS = 20.0


class OpenAILLMClient:
    """재무 분석 생성기와 Agent 계획기가 함께 쓰는 구조화 응답 클라이언트."""

    def __init__(self, settings: Settings, *, sdk: OpenAI | None = None) -> None:
        """모델과 키를 설정에서 읽고, 설정이 없으면 호출 시 오류로 전달한다."""
        self._model = settings.llm_model.strip()
        api_key = settings.llm_api_key.strip()
        self._sdk = sdk
        if self._sdk is None and api_key and self._model:
            self._sdk = OpenAI(api_key=api_key)

    def complete_json(
        self, messages: list[dict[str, str]], schema: dict, deadline: float
    ) -> dict:
        """공유 기한 안에서 한 번 호출하고 JSON 객체를 요청 스키마로 재검증한다."""
        call_deadline = min(deadline, time.monotonic() + _MAX_CALL_SECONDS)
        _remaining_seconds(call_deadline)
        if self._sdk is None or not self._model:
            raise LLMProviderError("LLM API 키 또는 모델이 설정되지 않았습니다.")

        validator = validator_for(schema)
        try:
            validator.check_schema(schema)
        except SchemaError:
            raise LLMInvalidOutputError(
                "LLM 출력 스키마가 올바르지 않습니다."
            ) from None

        try:
            # 재시도 예산은 호출자가 공유하므로 SDK는 여기서 재시도하지 않는다.
            response = self._sdk.with_options(max_retries=0).responses.create(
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
                timeout=_remaining_seconds(call_deadline),
            )
        except APITimeoutError:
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
