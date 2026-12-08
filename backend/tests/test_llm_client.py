"""로컬 HTTP 서버로 공용 LLM 어댑터의 전체 호출 기한을 검증한다."""

import asyncio
import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from time import monotonic, sleep

import pytest
from openai import AsyncOpenAI

from app.core.config import Settings
from app.core.errors import LLMTimeoutError
from app.llm.client import OpenAILLMClient

_MESSAGES = [{"role": "user", "content": "로컬 타임아웃 검증"}]
_SCHEMA = {
    "type": "object",
    "properties": {"summary": {"type": "string"}},
    "required": ["summary"],
    "additionalProperties": False,
}
_RESULT = {"summary": "모의 응답"}


@contextmanager
def _responses_server(*, chunk_delay: float = 0):
    """정상 Responses 응답을 한 번에 보내거나 여러 조각으로 나눠 보낸다."""
    requests = []
    finished = Event()
    body = json.dumps(
        {
            "id": "resp_local",
            "object": "response",
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(_RESULT),
                            "annotations": [],
                        }
                    ],
                }
            ],
        }
    ).encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, _format, *args):
            """테스트 로그에 HTTP 요청을 반복해 출력하지 않는다."""

        def do_POST(self):
            """요청을 기록하고 상대가 기한 초과로 연결을 끊으면 전송을 끝낸다."""
            requests.append(
                (
                    self.path,
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                )
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                chunk_size = (len(body) + 9) // 10 if chunk_delay else len(body)
                for offset in range(0, len(body), chunk_size):
                    if chunk_delay:
                        sleep(chunk_delay)
                    self.wfile.write(body[offset : offset + chunk_size])
                    self.wfile.flush()
                finished.set()
            except OSError:
                return

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1", requests, finished
        finally:
            server.shutdown()
            thread.join()


def test_deadline_stops_slow_chunks_before_the_complete_response():
    """조각 간 간격이 읽기 타임아웃보다 짧아도 전체 기한에 도달하면 중단한다."""
    with _responses_server(chunk_delay=0.12) as (url, requests, finished):
        client = _local_client(url)
        started = monotonic()
        with pytest.raises(LLMTimeoutError):
            client.complete_json(_MESSAGES, _SCHEMA, started + 0.55)
        elapsed = monotonic() - started

        assert len(requests) == 1
        assert elapsed < 0.9, f"기한 0.55초에 실제 타임아웃 반환은 {elapsed:.2f}초"
        assert not finished.is_set()


def test_sync_client_returns_valid_result_inside_an_existing_event_loop():
    """이미 실행 중인 루프 안에서 호출해도 동기 계약과 구조화 응답 요청을 유지한다."""
    with _responses_server() as (url, requests, finished):
        client = _local_client(url)

        async def call_client():
            """실행 중인 이벤트 루프와 같은 스레드에서 동기 API를 호출한다."""
            return client.complete_json(_MESSAGES, _SCHEMA, monotonic() + 2)

        assert asyncio.run(call_client()) == _RESULT
        assert finished.is_set()
        [(path, body)] = requests
        assert path == "/v1/responses"
        assert body["store"] is False
        assert body["text"]["format"]["strict"] is True
        assert body["text"]["format"]["schema"] == _SCHEMA


def test_expired_deadline_never_creates_an_sdk_client():
    """이미 소진된 요청 예산은 연결을 준비하기 전에 거절한다."""

    def unexpected_sdk():
        """만료 뒤 SDK 생성이 시도되면 테스트를 실패시킨다."""
        pytest.fail("기한이 지난 호출에 SDK를 생성했습니다.")

    client = OpenAILLMClient(
        Settings(llm_model="local-test"), sdk_factory=unexpected_sdk
    )
    with pytest.raises(LLMTimeoutError):
        client.complete_json(_MESSAGES, _SCHEMA, monotonic() - 1)


def _local_client(url: str) -> OpenAILLMClient:
    """실제 OpenAI SDK를 로컬 모의 서버에만 연결한다."""
    return OpenAILLMClient(
        Settings(llm_model="local-test"),
        sdk_factory=lambda: AsyncOpenAI(api_key="local-test", base_url=url),
    )
