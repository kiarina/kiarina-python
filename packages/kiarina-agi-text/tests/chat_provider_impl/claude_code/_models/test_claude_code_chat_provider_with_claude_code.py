"""The provider on the bundled Claude Code, against a local Messages API. No login is used."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from kiarina.agi.chat_provider_impl.claude_code import (
    ClaudeCodeChatProvider,
    ClaudeCodeChatProviderSettings,
)
from kiarina.agi.cost_record import CostRecord
from kiarina.agi.message import AIMessage, HumanMessage
from kiarina.agi.run_context import RunContext

_USAGE = {
    "input_tokens": 990_000,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0,
    "output_tokens": 1,
}


class _MessagesApi(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[dict[str, Any]] = []


class _Handler(BaseHTTPRequestHandler):
    server: _MessagesApi

    def log_message(self, *args: Any) -> None:
        pass

    def _send_not_found(self) -> None:
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_HEAD = _send_not_found

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))

        if self.path.split("?")[0] != "/v1/messages":
            self._send_not_found()
            return

        request = json.loads(body)
        self.server.requests.append(request)
        message = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": request["model"],
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": _USAGE,
        }
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        for event in (
            {"type": "message_start", "message": message},
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
            {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "text_delta", "text": "Hi."},
            },
            {"type": "content_block_stop", "index": 0},
            {
                "type": "message_delta",
                "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                "usage": _USAGE,
            },
            {"type": "message_stop"},
        ):
            data = f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
            self.wfile.write(data.encode())


class _Recorder:
    def add(self, record: CostRecord) -> None:
        pass


@pytest.fixture
def api() -> Iterator[_MessagesApi]:
    server = _MessagesApi()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


async def test_whole_conversation(
    api: _MessagesApi, tmp_path: Path, run_context: RunContext
) -> None:
    """Claude Code sends a conversation near the 1M window as it is, in one request."""
    provider = ClaudeCodeChatProvider(
        ClaudeCodeChatProviderSettings(
            model_name="claude-opus-5-6",
            env={
                "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{api.server_port}",
                "ANTHROPIC_API_KEY": "dummy",
                "CLAUDE_CONFIG_DIR": str(tmp_path),
            },
            timeout=25,
        )
    )
    provider.name = "claude_code"
    text = "The boat left the harbor at dawn. " * 120_000

    ai_message = [
        m
        async for m in provider.run(
            [HumanMessage.create(text)],
            cost_recorder=_Recorder(),  # type: ignore[arg-type]
            run_context=run_context,
        )
    ][-1]

    assert isinstance(ai_message, AIMessage)
    assert ai_message.contents_to_text() == "Hi."
    [request] = api.requests
    assert text.strip() in json.dumps(request["messages"])
