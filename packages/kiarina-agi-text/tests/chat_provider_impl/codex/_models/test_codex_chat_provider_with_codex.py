"""The provider on the bundled Codex, against a local Responses API. No login is used."""

import json
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from kiarina.agi.chat_provider_impl.codex import (
    CodexChatProvider,
    CodexChatProviderSettings,
)
from kiarina.agi.cost_record import CostRecord
from kiarina.agi.file_info import ImageFileInfo
from kiarina.agi.message import AIMessage, HumanMessage, SystemMessage, ToolMessage
from kiarina.agi.run_context import RunContext
from kiarina.agi.tool_info import ToolInfo

pytest.importorskip("codex_cli_bin")

_USAGE = {
    "input_tokens": 100,
    "input_tokens_details": {"cached_tokens": 40},
    "output_tokens": 10,
    "output_tokens_details": {"reasoning_tokens": 3},
    "total_tokens": 110,
}

_COMPLETED_DELAY = 0.2
"""Codex runs a tool call when it arrives, before the response and its usage are complete."""

_THREAD_KEYS = {
    "id",
    "turn_id",
    "internal_chat_message_metadata_passthrough",
    "client_metadata",
    "prompt_cache_key",
}


class _ResponsesApi(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.replies: list[dict[str, Any]] = []
        self.usage: dict[str, Any] = _USAGE
        self.requests: list[tuple[str, dict[str, Any]]] = []


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # Codex retries a 426 in HTTP/1.0 for seconds.

    server: _ResponsesApi

    def log_message(self, *args: Any) -> None:
        pass

    def do_GET(self) -> None:
        # Codex tries a WebSocket first, and uses HTTP after a 426.
        self.send_response(426 if self.headers.get("Upgrade") else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))

        if not self.path.endswith("/responses"):
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        requests = self.server.requests
        requests.append((self.headers["session-id"], json.loads(body)))
        number = len(requests)
        item = {"id": f"item_{number}", **self.server.replies.pop(0)}

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self._send({"type": "response.created", "response": {"id": f"r_{number}"}})
        self._send({"type": "response.output_item.done", "item": item})
        time.sleep(_COMPLETED_DELAY)
        response = {"id": f"r_{number}", "usage": self.server.usage}
        self._send({"type": "response.completed", "response": response})

    def _send(self, event: dict[str, Any]) -> None:
        data = f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
        self.wfile.write(data.encode())
        self.wfile.flush()


class _Recorder:
    def __init__(self) -> None:
        self.records: list[CostRecord] = []

    def add(self, record: CostRecord) -> None:
        self.records.append(record)


@pytest.fixture
def api() -> Iterator[_ResponsesApi]:
    server = _ResponsesApi()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def _without_thread_keys(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: _without_thread_keys(v)
            for k, v in value.items()
            if k not in _THREAD_KEYS
        }

    return (
        [_without_thread_keys(v) for v in value] if isinstance(value, list) else value
    )


async def test_stable_session(
    api: _ResponsesApi,
    tmp_path: Path,
    image_file_info: ImageFileInfo,
    run_context: RunContext,
) -> None:
    """The model gets the same input as on a started thread, and the answers are the same."""
    (tmp_path / "auth.json").write_text(
        json.dumps({"auth_mode": "apikey", "OPENAI_API_KEY": "dummy"})
    )
    look = ToolInfo(
        name="look",
        description="Look around.",
        args_schema={"type": "object", "properties": {"where": {"type": "string"}}},
    )
    results: list[list[Any]] = []

    for stable_session in (False, True):
        api.replies = [
            {
                "type": "function_call",
                "call_id": "call_1",
                "name": "look",
                "arguments": '{"where": "窓", "far": true}',
            },
            *[
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": text}],
                }
                for text in ("The sea.", "Bye.")
            ],
        ]
        provider = CodexChatProvider(
            CodexChatProviderSettings(
                codex_home=str(tmp_path),
                env={"CODEX_HOME": str(tmp_path)},
                config_overrides=[
                    f'openai_base_url="http://127.0.0.1:{api.server_port}/v1"'
                ],
                stable_session=stable_session,
                timeout=20,
            )
        )
        provider.name = "codex"
        recorder = _Recorder()
        history: list[Any] = [SystemMessage.create("Be brief.")]
        answers: list[Any] = []

        for index, message in enumerate(
            [
                HumanMessage.create("What is there?", files=[image_file_info]),
                ToolMessage.create(
                    "sea",
                    [image_file_info],
                    tool_call_id="call_1",
                    tool_name="look",
                ),
                HumanMessage.create("Thanks."),
            ]
        ):
            history.append(message)
            # Text for this request only: the next one does not extend this one.
            tail = HumanMessage.create(f"Note {index}")
            ai_message = [
                m
                async for m in provider.run(
                    [*history, tail],
                    tool_infos=[look],
                    cost_recorder=recorder,  # type: ignore[arg-type]
                    run_context=run_context,
                )
            ][-1]
            assert isinstance(ai_message, AIMessage)
            history.append(ai_message)
            answers.append(
                (
                    ai_message.contents_to_text(),
                    [(tc.id, tc.name, tc.args) for tc in ai_message.tool_calls],
                )
            )

        assert answers == [
            ("", [("call_1", "look", {"where": "窓", "far": True})]),
            ("The sea.", []),
            ("Bye.", []),
        ]
        results.append([(r.microdollars, r.metadata) for r in recorder.records])

    assert results[0] == results[1]
    assert len(results[0]) == 3

    # One model request per call: the turn ends after the tool call.
    assert len(api.requests) == 6
    started, forked = api.requests[:3], api.requests[3:]
    assert len({session_id for session_id, _ in started}) == 3
    assert len({session_id for session_id, _ in forked}) == 1
    assert len({body["prompt_cache_key"] for _, body in forked}) == 1
    assert [_without_thread_keys(body) for _, body in started] == [
        _without_thread_keys(body) for _, body in forked
    ]
    assert not (tmp_path / "sessions").exists()


@pytest.mark.parametrize("has_tools", [False, True])
@pytest.mark.parametrize("stable_session", [False, True])
async def test_no_auto_compaction(
    api: _ResponsesApi,
    tmp_path: Path,
    run_context: RunContext,
    stable_session: bool,
    has_tools: bool,
) -> None:
    """Codex never summarizes a long conversation, whatever the user's config says."""
    (tmp_path / "auth.json").write_text(
        json.dumps({"auth_mode": "apikey", "OPENAI_API_KEY": "dummy"})
    )
    (tmp_path / "config.toml").write_text(
        "model_context_window = 2000\nmodel_auto_compact_token_limit = 1000\n"
        "model_post_turn_compact_threshold_percent = 50\n"
    )
    api.usage = {**_USAGE, "input_tokens": 2_000_000, "total_tokens": 2_000_010}
    texts = ["One.", "Two.", "Three."]
    message_replies = [
        {
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": text}],
        }
        for text in texts
    ]
    call_reply = {
        "type": "function_call",
        "call_id": "call_1",
        "name": "look",
        "arguments": "{}",
    }
    api.replies = [call_reply, *message_replies] if has_tools else message_replies
    look = ToolInfo(
        name="look",
        description="Look around.",
        args_schema={"type": "object", "properties": {}},
    )
    provider = CodexChatProvider(
        CodexChatProviderSettings(
            codex_home=str(tmp_path),
            env={"CODEX_HOME": str(tmp_path)},
            config_overrides=[
                f'openai_base_url="http://127.0.0.1:{api.server_port}/v1"'
            ],
            stable_session=stable_session,
            timeout=20,
        )
    )
    provider.name = "codex"
    first_text = "sea " * 20_000
    messages: list[Any] = [HumanMessage.create(first_text)]

    if has_tools:
        messages.append(
            ToolMessage.create("sea", tool_call_id="call_1", tool_name="look")
        )

    messages += [HumanMessage.create("And?"), HumanMessage.create("Then?")]
    messages = messages[:3]
    history: list[Any] = []

    for message in messages:
        history.append(message)
        ai_message = [
            m
            async for m in provider.run(
                history,
                tool_infos=[look] if has_tools else None,
                cost_recorder=_Recorder(),  # type: ignore[arg-type]
                run_context=run_context,
            )
        ][-1]
        assert isinstance(ai_message, AIMessage)
        history.append(ai_message)

    assert len(api.requests) == len(messages)

    for _, body in api.requests:
        assert first_text in json.dumps(body["input"])
