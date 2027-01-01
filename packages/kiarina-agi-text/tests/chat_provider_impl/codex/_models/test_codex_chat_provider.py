import asyncio
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from kiarina.agi.chat_provider import (
    ChatProviderState,
    TokenOverflowError,
    UsageLimitError,
)
from kiarina.agi.chat_provider_impl.codex import (
    CodexChatProvider,
    CodexChatProviderSettings,
)
from kiarina.agi.chat_provider_impl.codex._instances.live_thread_pool import (
    live_thread_pool,
)
from kiarina.agi.chat_provider_impl.codex._models.codex_app_server_session import (
    CodexAppServerSession,
)
from kiarina.agi.chat_provider_impl.codex._models.codex_chat_provider import (
    _to_tool_reply,
)
from kiarina.agi.cost_record import CostRecord
from kiarina.agi.message import (
    AIMessage,
    AIMessageChunk,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from kiarina.agi.run_context import RunContext
from kiarina.agi.tool_info import create_tool_info
from kiarina.utils.file import FileBlob

_FAKE_APP_SERVER = """
import json, sys

phases = json.load(open(sys.argv[1]))
rate_limits = json.load(open(sys.argv[3]))
fork_phases = json.load(open(sys.argv[4]))
log = open(sys.argv[2], "a")
turns = 0

def send(message):
    sys.stdout.write(json.dumps(message) + "\\n")
    sys.stdout.flush()

def next_phase():
    for event in phases.pop(0) if phases else []:
        if event == "exit":
            sys.exit(1)
        send(event)

for line in sys.stdin:
    message = json.loads(line)
    log.write(line)
    log.flush()

    if "method" not in message:
        next_phase()  # a reply to a tool call request
    elif "id" not in message:
        continue
    elif message["method"] == "thread/fork":
        path = message["params"]["path"]
        log.write(json.dumps({"source": json.loads(open(path).read())}) + "\\n")
        log.flush()

        if fork_phases == "exit":
            sys.exit(1)
        elif fork_phases is None:
            send({"id": message["id"], "error": {"message": "unknown method"}})
        else:
            phases = fork_phases
            send({"id": message["id"], "result": {"thread": {"id": "fork_1"}}})
    elif message["method"] == "thread/start":
        send({"id": message["id"], "result": {"thread": {"id": "thread_1"}}})
    elif message["method"] == "turn/start":
        turns += 1
        send({"id": message["id"], "result": {"turn": {"id": f"turn_{turns}"}}})
        next_phase()
    elif message["method"] == "account/rateLimits/read":
        send({"id": message["id"], "result": rate_limits})
    else:
        send({"id": message["id"], "result": {}})
"""

_USAGE = {
    "inputTokens": 100,
    "cachedInputTokens": 40,
    "outputTokens": 10,
    "reasoningOutputTokens": 3,
    "totalTokens": 110,
}


def _raw_item(item: dict[str, Any]) -> dict[str, Any]:
    return {"method": "rawResponseItem/completed", "params": {"item": item}}


def _tool_events() -> list[Any]:
    """The order in the lab capture: items, the end of the response, then the request."""
    return [
        _raw_item({"type": "message", "role": "user", "content": []}),
        _raw_item(
            {
                "type": "function_call",
                "call_id": "call_1",
                "name": "get_weather",
                "arguments": '{"city": "Nagoya"}',
            }
        ),
        {"method": "rawResponse/completed", "params": {"usage": _USAGE}},
        {
            "id": 0,
            "method": "item/tool/call",
            "params": {"tool": "get_weather", "callId": "call_1"},
        },
    ]


def _text_events() -> list[Any]:
    return [
        {
            "method": "rawResponseItem/completed",
            "params": {
                "turnId": "turn_0",
                "item": {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Old"}],
                },
            },
        },
        {"method": "item/agentMessage/delta", "params": {"delta": "Hi"}},
        _raw_item(
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "Hi"}],
            }
        ),
        {"method": "rawResponse/completed", "params": {"usage": _USAGE}},
        {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
    ]


class _Recorder:
    def __init__(self) -> None:
        self.records: list[CostRecord] = []

    def add(self, record: CostRecord) -> None:
        self.records.append(record)


def _create_provider(
    tmp_path: Path,
    events: list[Any] | None = None,
    *,
    phases: list[list[Any]] | None = None,
    rate_limits: dict[str, Any] | None = None,
    fork_phases: list[list[Any]] | str | None = None,
    **kwargs: Any,
) -> CodexChatProvider:
    """
    A provider whose app-server sends a phase on each turn start and reply. A
    forked thread sends `fork_phases`, or is refused when there are none.
    """
    script = tmp_path / "fake_app_server.py"
    script.write_text(_FAKE_APP_SERVER)
    events_path = tmp_path / "events.json"
    events_path.write_text(json.dumps(phases if phases is not None else [events]))

    rate_limits_path = tmp_path / "rate_limits.json"
    rate_limits_path.write_text(json.dumps(rate_limits or {}))
    fork_phases_path = tmp_path / "fork_phases.json"
    fork_phases_path.write_text(json.dumps(fork_phases))

    args = [
        str(script),
        str(events_path),
        str(tmp_path / "log.jsonl"),
        str(rate_limits_path),
        str(fork_phases_path),
    ]

    kwargs.setdefault("stable_session", fork_phases is not None)
    provider = CodexChatProvider(CodexChatProviderSettings(**kwargs))
    provider.name = "codex"
    provider.create_session = lambda tmp: CodexAppServerSession(  # type: ignore[method-assign]
        [sys.executable, *args],
        env=dict(os.environ),
        cwd=str(tmp),
    )
    return provider


def _read_lines(tmp_path: Path) -> list[dict[str, Any]]:
    log = (tmp_path / "log.jsonl").read_text().splitlines()
    return [json.loads(line) for line in log]


def _read_log(tmp_path: Path) -> dict[str, Any]:
    return {
        line["method"]: line.get("params")
        for line in _read_lines(tmp_path)
        if "method" in line
    }


async def _run(
    provider: CodexChatProvider, run_context: RunContext, **kwargs: Any
) -> list[AIMessageChunk | AIMessage]:
    kwargs.setdefault("cost_recorder", _Recorder())

    return [
        ai_message
        async for ai_message in provider.run(
            [SystemMessage.create("Be brief."), HumanMessage.create("Weather?")],
            run_context=run_context,
            **kwargs,
        )
    ]


# --------------------------------------------------
# Properties and media
# --------------------------------------------------


def test_codex_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("CODEX_HOME", raising=False)
    settings = CodexChatProviderSettings

    assert CodexChatProvider(settings()).codex_home == Path.home() / ".codex"

    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    assert CodexChatProvider(settings()).codex_home == tmp_path

    provider = CodexChatProvider(settings(codex_home="~/codex"))
    assert provider.codex_home == Path.home() / "codex"


def test_to_image_content(image_file_blob: FileBlob) -> None:
    provider = CodexChatProvider(CodexChatProviderSettings())
    content = provider.to_image_content(image_file_blob.mime_blob)

    assert content is not None
    assert content["type"] == "input_image"
    assert content["image_url"].startswith("data:image/png;base64,")
    assert provider.get_capabilities().can_include("human", "image")


def test_create_session(tmp_path: Path) -> None:
    (tmp_path / "models_cache.json").write_text(
        json.dumps({"models": [{"slug": "gpt-6.2-sol"}]})
    )
    provider = CodexChatProvider(
        CodexChatProviderSettings(
            codex_home=str(tmp_path),
            codex_bin="/bin/codex",
            config_overrides=['model_provider="mock"'],
        )
    )

    session = provider.create_session(tmp_path)

    args = session._args
    assert args[0] == "/bin/codex"
    assert args[-3:] == ["app-server", "--listen", "stdio://"]
    assert args[args.index('model_provider="mock"') - 1] == "--config"
    assert (tmp_path / "models.json").is_file()


# --------------------------------------------------
# Run
# --------------------------------------------------


@pytest.mark.parametrize("streaming", [False, True])
async def test_run_tool_call(
    tmp_path: Path, streaming: bool, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, _tool_events(), reasoning_effort="medium")
    recorder = _Recorder()
    tool_info = create_tool_info(
        {"title": "get_weather", "description": "Get the weather.", "properties": {}}
    )

    ai_messages = await _run(
        provider,
        run_context,
        tool_infos=[tool_info],
        tool_choice="get_weather",
        streaming=streaming,
        cost_recorder=recorder,
    )

    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    assert [(tc.id, tc.name, tc.args) for tc in ai_message.tool_calls] == [
        ("call_1", "get_weather", {"city": "Nagoya"})
    ]

    if streaming:
        [chunk] = ai_messages[:-1]
        assert chunk.tool_call_chunks[0].index == 0  # type: ignore[union-attr]
        assert chunk.tool_call_chunks[0].args == '{"city": "Nagoya"}'  # type: ignore[union-attr]

    log = _read_log(tmp_path)
    assert log["initialize"]["capabilities"] == {"experimentalApi": True}
    assert log["thread/start"]["baseInstructions"] == "Be brief."
    assert log["thread/start"]["experimentalRawEvents"] is True
    assert log["thread/start"]["dynamicTools"][0]["name"] == "get_weather"
    assert log["thread/inject_items"]["threadId"] == "thread_1"
    assert [i["role"] for i in log["thread/inject_items"]["items"]] == [
        "user",
        "developer",
    ]
    assert log["turn/start"] == {
        "threadId": "thread_1",
        "input": [],
        "effort": "medium",
    }

    [record] = recorder.records
    # At GPT-6.2 Sol's API pricing: 60 input, 40 cached, 10 output tokens.
    assert record.microdollars == 120 + 4 + 100
    assert record.metadata == {
        "model_name": "gpt-6.2-sol",
        "input_tokens": 60,
        "cached_input_tokens": 40,
        "cache_write_tokens": 0,
        "output_tokens": 10,
        "reasoning_output_tokens": 3,
    }


@pytest.mark.parametrize("streaming", [False, True])
async def test_run_text(
    tmp_path: Path, streaming: bool, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, _text_events(), reasoning_effort=None)

    ai_messages = await _run(provider, run_context, streaming=streaming)

    assert ai_messages[-1].to_text() == "Hi"
    assert [m.to_text() for m in ai_messages[:-1]] == (["Hi"] if streaming else [])
    log = _read_log(tmp_path)
    assert "effort" not in log["turn/start"]
    assert log["thread/start"]["baseInstructions"] == "Be brief."


@pytest.mark.parametrize(
    ("events", "error_type", "match"),
    [
        (
            [
                {"method": "error", "params": {"willRetry": True, "error": {}}},
                {
                    "method": "error",
                    "params": {
                        "willRetry": False,
                        "error": {
                            "message": "too long",
                            "codexErrorInfo": "contextWindowExceeded",
                        },
                    },
                },
            ],
            TokenOverflowError,
            "872000",
        ),
        (
            [{"method": "error", "params": {"error": {"message": "usage limit"}}}],
            RuntimeError,
            "usage limit",
        ),
        (
            [{"method": "turn/completed", "params": {"turn": {"error": None}}}],
            RuntimeError,
            "without a response",
        ),
        (["exit"], RuntimeError, "exited"),
    ],
)
async def test_run_errors(
    tmp_path: Path,
    events: list[Any],
    error_type: type[Exception],
    match: str,
    run_context: RunContext,
) -> None:
    provider = _create_provider(tmp_path, events)

    with pytest.raises(error_type, match=match):
        await _run(provider, run_context)


_USAGE_LIMIT_ERROR = {
    "message": "You've hit your usage limit. Try again at 3:04 PM.",
    "codexErrorInfo": "usageLimitExceeded",
}

_FIVE_HOUR = {"usedPercent": 100, "windowDurationMins": 300, "resetsAt": 1_800_000_000}


def _limit_update(**snapshot: Any) -> dict[str, Any]:
    return {"method": "account/rateLimits/updated", "params": {"rateLimits": snapshot}}


@pytest.mark.parametrize(
    ("events", "rate_limits", "expected"),
    [
        # The updates are sparse: the second one keeps the first one's window.
        (
            [
                _limit_update(limitId="codex", primary=_FIVE_HOUR),
                _limit_update(limitId="codex", primary=None, planType="plus"),
                {
                    "method": "error",
                    "params": {"willRetry": False, "error": _USAGE_LIMIT_ERROR},
                },
            ],
            None,
            ("usage_limit", "five_hour", 1_800_000_000),
        ),
        # No update named a used-up window, so the provider asks.
        (
            [
                _limit_update(limitId="codex", primary={"usedPercent": 99}),
                {
                    "method": "turn/completed",
                    "params": {"turn": {"error": _USAGE_LIMIT_ERROR}},
                },
            ],
            {
                "rateLimits": {"limitId": "codex", "primary": {"usedPercent": 99}},
                "rateLimitsByLimitId": {
                    "codex": {"limitId": "codex", "secondary": _FIVE_HOUR}
                },
            },
            ("usage_limit", "five_hour", 1_800_000_000),
        ),
        (
            [{"method": "error", "params": {"error": _USAGE_LIMIT_ERROR}}],
            None,
            ("usage_limit", None, None),
        ),
        (
            [
                _limit_update(primary=_FIVE_HOUR),
                {
                    "method": "error",
                    "params": {
                        "error": {
                            "message": "Rate limit reached.",
                            "codexErrorInfo": "rateLimitExceeded",
                        }
                    },
                },
            ],
            None,
            ("rate_limit", None, None),
        ),
    ],
)
async def test_run_usage_limit(
    tmp_path: Path,
    events: list[Any],
    rate_limits: dict[str, Any] | None,
    expected: tuple[str, str | None, int | None],
    run_context: RunContext,
) -> None:
    provider = _create_provider(tmp_path, events, rate_limits=rate_limits)

    with pytest.raises(UsageLimitError, match="Codex failed: ") as exc_info:
        await _run(provider, run_context)

    kind, window, resets_at = expected
    error = exc_info.value
    assert (error.kind, error.window) == (kind, window)
    assert error.resets_at == (
        datetime.fromtimestamp(resets_at, tz=UTC) if resets_at else None
    )


# --------------------------------------------------
# Thread reuse
# --------------------------------------------------


def _turn_event(method: str, turn_id: str, **params: Any) -> dict[str, Any]:
    return {"method": method, "params": {"turnId": turn_id, **params}}


def _reuse_phases() -> list[list[Any]]:
    """A tool call, then its result's answer, then a second turn."""
    return [
        [
            _turn_event(
                "rawResponseItem/completed",
                "turn_1",
                item={
                    "type": "function_call",
                    "call_id": "call_1",
                    "name": "get_weather",
                    "arguments": "{}",
                },
            ),
            {
                "id": 7,
                "method": "item/tool/call",
                "params": {"turnId": "turn_1", "callId": "call_1"},
            },
            _turn_event("rawResponse/completed", "turn_1", usage=_USAGE),
        ],
        [
            _turn_event("item/agentMessage/delta", "turn_1", delta="Sunny"),
            _turn_event(
                "rawResponseItem/completed",
                "turn_1",
                item={
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Sunny"}],
                },
            ),
            _turn_event("rawResponse/completed", "turn_1", usage=_USAGE),
            {"method": "turn/completed", "params": {"turn": {"id": "turn_1"}}},
        ],
        [
            _turn_event(
                "rawResponseItem/completed",
                "turn_2",
                item={
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Bye"}],
                },
            ),
            _turn_event("rawResponse/completed", "turn_2", usage=_USAGE),
        ],
    ]


async def _run_messages(
    provider: CodexChatProvider,
    messages: list[Any],
    run_context: RunContext,
    **kwargs: Any,
) -> AIMessage:
    tool_info = create_tool_info(
        {"title": "get_weather", "description": "Get the weather.", "properties": {}}
    )
    ai_messages = [
        m
        async for m in provider.run(
            messages,
            tool_infos=[tool_info],
            cost_recorder=_Recorder(),  # type: ignore[arg-type]
            run_context=run_context,
            **kwargs,
        )
    ]
    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    return ai_message


@pytest.mark.parametrize("streaming", [False, True])
async def test_thread_reuse(
    tmp_path: Path, streaming: bool, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, phases=_reuse_phases())
    messages: list[Any] = [
        SystemMessage.create("Be brief."),
        HumanMessage.create("Weather?"),
    ]

    first = await _run_messages(provider, messages, run_context, streaming=streaming)
    state = ChatProviderState.from_message(first, "codex")
    assert state is not None
    assert state.data == {"thread_id": "thread_1"}
    assert len(live_thread_pool) == 1

    # The tool result answers the held request, and the same turn goes on.
    messages += [
        first,
        ToolMessage.create("sunny", tool_name="get_weather", tool_call_id="call_1"),
    ]
    second = await _run_messages(provider, messages, run_context, streaming=streaming)
    assert second.to_text() == "Sunny"
    assert ChatProviderState.from_message(second, "codex") is not None

    # A new message after the completed turn starts a new turn on the thread.
    messages += [second, HumanMessage.create("Thanks")]
    third = await _run_messages(provider, messages, run_context, streaming=streaming)
    assert third.to_text() == "Bye"
    assert len(live_thread_pool) == 1

    lines = _read_lines(tmp_path)
    methods = [line.get("method") for line in lines]
    assert methods.count("thread/start") == 1
    assert methods.count("turn/start") == 2
    assert {
        "id": 7,
        "result": {
            "contentItems": [{"type": "inputText", "text": "sunny"}],
            "success": True,
        },
    } in lines

    injects = [
        line["params"] for line in lines if line.get("method") == "thread/inject_items"
    ]
    assert len(injects) == 2
    assert injects[1]["items"] == [
        {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": "Thanks"}],
        }
    ]


async def test_thread_reuse_after_edit(tmp_path: Path, run_context: RunContext) -> None:
    provider = _create_provider(tmp_path, phases=_reuse_phases())
    first = await _run_messages(
        provider, [HumanMessage.create("Weather?")], run_context
    )

    live = live_thread_pool.take("thread_1")
    assert live is not None
    live_thread_pool.put(live, idle_timeout=60, max_count=4)
    directory = Path(live.directory.name)
    assert directory.exists()

    # An edited history no longer matches the hash, so a new thread starts.
    second = await _run_messages(
        provider,
        [
            HumanMessage.create("Weather in Tokyo?"),
            first,
            ToolMessage.create("sunny", tool_name="get_weather", tool_call_id="call_1"),
        ],
        run_context,
    )

    assert second.tool_calls[0].id == "call_1"
    methods = [line.get("method") for line in _read_lines(tmp_path)]
    assert methods.count("thread/start") == 2
    assert len(live_thread_pool) == 1

    async with asyncio.timeout(5):
        while directory.exists():
            await asyncio.sleep(0.01)


async def test_thread_reuse_unexpected_tail(
    tmp_path: Path, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, phases=_reuse_phases())
    messages: list[Any] = [HumanMessage.create("Weather?")]
    first = await _run_messages(provider, messages, run_context)

    # A paused turn takes only its tool results.
    await _run_messages(
        provider,
        [
            *messages,
            first,
            ToolMessage.create("sunny", tool_name="get_weather", tool_call_id="call_1"),
            HumanMessage.create("And tomorrow?"),
        ],
        run_context,
    )

    methods = [line.get("method") for line in _read_lines(tmp_path)]
    assert methods.count("thread/start") == 2


async def test_thread_reuse_after_failure(
    tmp_path: Path, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, phases=_reuse_phases())
    messages: list[Any] = [HumanMessage.create("Weather?")]
    first = await _run_messages(provider, messages, run_context)

    live = live_thread_pool.take("thread_1")
    assert live is not None
    live.session.kill()
    live_thread_pool.put(live, idle_timeout=60, max_count=4)

    # The dead thread fails before anything is yielded, so a new one starts.
    second = await _run_messages(
        provider,
        [
            *messages,
            first,
            ToolMessage.create("sunny", tool_name="get_weather", tool_call_id="call_1"),
        ],
        run_context,
    )

    assert second.tool_calls[0].id == "call_1"
    methods = [line.get("method") for line in _read_lines(tmp_path)]
    assert methods.count("thread/start") == 2


async def test_thread_reuse_usage_limit(
    tmp_path: Path, run_context: RunContext
) -> None:
    phases = _reuse_phases()
    phases[1] = [
        _turn_event("error", "turn_1", willRetry=False, error=_USAGE_LIMIT_ERROR)
    ]
    # The update arrives while the provider waits for the first turn to end.
    phases[2] = [
        {"method": "turn/completed", "params": {"turn": {"id": "turn_1"}}},
        _limit_update(primary=_FIVE_HOUR),
        {"method": "turn/completed", "params": {"turn": {"id": "turn_1"}}},
    ]
    provider = _create_provider(tmp_path, phases=phases)
    messages: list[Any] = [HumanMessage.create("Weather?")]
    first = await _run_messages(provider, messages, run_context)

    # A new thread would hit the same limit, so none starts.
    with pytest.raises(UsageLimitError):
        await _run_messages(
            provider,
            [
                *messages,
                first,
                ToolMessage.create(
                    "sunny", tool_name="get_weather", tool_call_id="call_1"
                ),
            ],
            run_context,
        )

    methods = [line.get("method") for line in _read_lines(tmp_path)]
    assert methods.count("thread/start") == 1


@pytest.mark.parametrize(
    "kwargs",
    [{"thread_reuse": False}, {"tool_choice": "get_weather"}],
)
async def test_no_thread_reuse(
    tmp_path: Path, kwargs: dict[str, Any], run_context: RunContext
) -> None:
    settings = {k: v for k, v in kwargs.items() if k == "thread_reuse"}
    run_kwargs = {k: v for k, v in kwargs.items() if k != "thread_reuse"}
    provider = _create_provider(tmp_path, phases=_reuse_phases(), **settings)

    first = await _run_messages(
        provider, [HumanMessage.create("Weather?")], run_context, **run_kwargs
    )

    assert ChatProviderState.from_message(first, "codex") is None
    assert len(live_thread_pool) == 0


# --------------------------------------------------
# Stable session
# --------------------------------------------------


def _usage_event(total: int = 110, turn_id: str = "turn_1") -> dict[str, Any]:
    return _turn_event(
        "thread/tokenUsage/updated",
        turn_id,
        tokenUsage={"total": {"totalTokens": total}, "last": _USAGE},
    )


def _message_event(text: str, turn_id: str = "turn_1") -> dict[str, Any]:
    return _turn_event(
        "item/completed", turn_id, item={"type": "agentMessage", "text": text}
    )


def _tool_call_event() -> dict[str, Any]:
    return {
        "id": 7,
        "method": "item/tool/call",
        "params": {
            "turnId": "turn_1",
            "callId": "call_1",
            "tool": "get_weather",
            "arguments": {"city": "名古屋"},
        },
    }


_BUDGET_ERROR = _turn_event(
    "error",
    "turn_1",
    error={"message": "budget reached", "codexErrorInfo": "sessionBudgetExceeded"},
)


def _methods(tmp_path: Path) -> list[Any]:
    return [line.get("method") for line in _read_lines(tmp_path)]


def _session_ids(tmp_path: Path) -> list[str]:
    return [
        line["source"]["payload"]["session_id"]
        for line in _read_lines(tmp_path)
        if "source" in line
    ]


def _track_directories(provider: CodexChatProvider) -> list[Path]:
    directories: list[Path] = []
    create_session = provider.create_session

    def create(tmp: Path) -> CodexAppServerSession:
        directories.append(tmp)
        return create_session(tmp)

    provider.create_session = create  # type: ignore[method-assign]
    return directories


@pytest.mark.parametrize("streaming", [False, True])
async def test_stable_session_tool_call(
    tmp_path: Path, streaming: bool, run_context: RunContext
) -> None:
    provider = _create_provider(
        tmp_path,
        fork_phases=[
            [
                _turn_event("item/agentMessage/delta", "turn_1", delta="Let me see"),
                _message_event("Let me see"),
                _tool_call_event(),
            ],
            # The usage comes only after the tool call is answered.
            [_usage_event(), _BUDGET_ERROR],
        ],
    )
    directories = _track_directories(provider)
    recorder = _Recorder()
    tool_info = create_tool_info(
        {"title": "get_weather", "description": "Get the weather.", "properties": {}}
    )

    ai_messages = await _run(
        provider,
        run_context,
        tool_infos=[tool_info],
        streaming=streaming,
        cost_recorder=recorder,
    )

    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    assert ai_message.contents_to_text() == "Let me see"
    assert [(tc.id, tc.name, tc.args) for tc in ai_message.tool_calls] == [
        ("call_1", "get_weather", {"city": "名古屋"})
    ]

    if streaming:
        chunk = ai_messages[1].tool_call_chunks[0]  # type: ignore[union-attr]
        assert (chunk.id, chunk.index) == ("call_1", 0)
        assert chunk.args == '{"city": "名古屋"}'

    [record] = recorder.records
    assert record.microdollars == 120 + 4 + 100

    log = _read_log(tmp_path)
    assert "thread/start" not in log
    assert log["thread/fork"]["ephemeral"] is True
    assert log["thread/fork"]["baseInstructions"] == "Be brief."
    assert log["thread/fork"]["config"]["features.rollout_budget"]["enabled"] is True
    assert log["turn/start"]["threadId"] == "fork_1"

    # The turn cannot go on, so the thread is not kept.
    assert ChatProviderState.from_message(ai_message, "codex") is None
    assert len(live_thread_pool) == 0
    assert [d.exists() for d in directories] == [False]


async def test_stable_session_keeps_thread_without_tools(
    tmp_path: Path, run_context: RunContext
) -> None:
    provider = _create_provider(
        tmp_path,
        fork_phases=[
            [
                _message_event("Hi"),
                _usage_event(),
                {"method": "turn/completed", "params": {"turn": {"id": "turn_1"}}},
            ],
            [
                # A rate limit update repeats the previous usage.
                _usage_event(110, "turn_2"),
                _message_event("Bye", "turn_2"),
                _usage_event(220, "turn_2"),
            ],
        ],
    )
    messages: list[Any] = [HumanMessage.create("Hello")]

    for text in ("Hi", "Bye"):
        ai_messages = [
            m
            async for m in provider.run(
                messages,
                cost_recorder=_Recorder(),  # type: ignore[arg-type]
                run_context=run_context,
            )
        ]
        assert ai_messages[-1].to_text() == text
        messages += [ai_messages[-1], HumanMessage.create("Thanks")]

    methods = _methods(tmp_path)
    assert (methods.count("thread/fork"), methods.count("turn/start")) == (1, 2)
    assert "features.rollout_budget" not in _read_log(tmp_path)["thread/fork"]["config"]
    assert len(live_thread_pool) == 1


async def test_stable_session_id(tmp_path: Path, run_context: RunContext) -> None:
    provider = _create_provider(
        tmp_path, fork_phases=[[_message_event("Hi"), _usage_event()]]
    )
    other = run_context.model_copy(update={"agent_id": "other"})

    for context, system, text in [
        (run_context, "Be brief.", "Hello"),
        (run_context, "Be brief.", "Something else"),
        (other, "Be brief.", "Hello"),
        (run_context, "Be long.", "Hello"),
    ]:
        messages = [SystemMessage.create(system), HumanMessage.create(text)]
        await _run_messages(provider, messages, context)

    first, second, other_agent, other_header = _session_ids(tmp_path)
    assert first == second
    assert len({first, other_agent, other_header}) == 3


@pytest.mark.parametrize("fork_phases", [None, "exit"])
async def test_stable_session_fallback(
    tmp_path: Path,
    fork_phases: str | None,
    run_context: RunContext,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider = _create_provider(
        tmp_path, _text_events(), fork_phases=fork_phases, stable_session=True
    )
    directories = _track_directories(provider)
    recorder = _Recorder()

    ai_messages = await _run(
        provider, run_context, streaming=True, cost_recorder=recorder
    )

    assert [m.to_text() for m in ai_messages] == ["Hi", "Hi"]
    assert len(recorder.records) == 1
    assert "stable session id" in caplog.text
    methods = _methods(tmp_path)
    assert (methods.count("thread/fork"), methods.count("thread/start")) == (1, 1)
    assert [d.exists() for d in directories] == [False, True]  # the second is kept


async def test_stable_session_unreadable_response(
    tmp_path: Path, run_context: RunContext, caplog: pytest.LogCaptureFixture
) -> None:
    # Codex answers a call to an unknown tool itself and sends no event for it.
    provider = _create_provider(
        tmp_path, _tool_events(), fork_phases=[[_usage_event(), _BUDGET_ERROR]]
    )
    recorder = _Recorder()

    ai_messages = await _run(provider, run_context, cost_recorder=recorder)

    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    assert ai_message.tool_calls[0].id == "call_1"
    assert "Asking again" in caplog.text
    [record] = recorder.records
    assert record.microdollars == 2 * (120 + 4 + 100)
    assert record.metadata["output_tokens"] == 20


@pytest.mark.parametrize(
    ("events", "expected_usage"),
    [
        # The response broke off: the retry would see the placeholder.
        ([_turn_event("error", "turn_1", willRetry=True, error={})], False),
        ([{"method": "turn/completed", "params": {"turn": {"id": "turn_1"}}}], False),
        ([_usage_event()], True),
    ],
)
async def test_stable_session_tool_call_end(
    tmp_path: Path, events: list[Any], expected_usage: bool, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, fork_phases=[[_tool_call_event()], events])
    recorder = _Recorder()

    ai_messages = await _run(provider, run_context, cost_recorder=recorder)

    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    assert ai_message.tool_calls[0].id == "call_1"
    assert bool(recorder.records) is expected_usage


@pytest.mark.parametrize(
    ("events", "error_type"),
    [
        ([_turn_event("error", "turn_1", error=_USAGE_LIMIT_ERROR)], UsageLimitError),
        (
            [
                _turn_event(
                    "error",
                    "turn_1",
                    error={"message": "x", "codexErrorInfo": "contextWindowExceeded"},
                )
            ],
            TokenOverflowError,
        ),
        ([_turn_event("error", "turn_1", error={"message": "no"})], RuntimeError),
        (["exit"], RuntimeError),
        # Nothing more arrives.
        ([], TimeoutError),
    ],
)
@pytest.mark.parametrize("streamed", [False, True])
async def test_stable_session_errors(
    tmp_path: Path,
    events: list[Any],
    error_type: type[Exception],
    streamed: bool,
    run_context: RunContext,
) -> None:
    delta = _turn_event("item/agentMessage/delta", "turn_1", delta="Hi")
    provider = _create_provider(
        tmp_path,
        _text_events(),
        fork_phases=[[delta, *events] if streamed else events],
        timeout=1.0 if error_type is TimeoutError else 20.0,
    )
    directories = _track_directories(provider)
    received: list[Any] = []

    with pytest.raises(error_type):
        async for item in provider.run(
            [HumanMessage.create("Hello")],
            streaming=True,
            cost_recorder=_Recorder(),  # type: ignore[arg-type]
            run_context=run_context,
        ):
            received.append(item)

    # A failure of the turn is not asked again on another thread.
    assert [item.to_text() for item in received] == (["Hi"] if streamed else [])
    assert "thread/start" not in _methods(tmp_path)
    assert [d.exists() for d in directories] == [False]


@pytest.mark.parametrize("phase", ["fork", "turn"])
async def test_stable_session_cancel(
    tmp_path: Path, phase: str, run_context: RunContext
) -> None:
    provider = _create_provider(tmp_path, _text_events(), fork_phases=[[]])
    directories = _track_directories(provider)

    if phase == "fork":

        async def hang(*args: Any) -> None:
            await asyncio.Event().wait()

        provider._fork_thread = hang  # type: ignore[assignment, method-assign]

    task = asyncio.create_task(_run(provider, run_context))
    reached = "initialized" if phase == "fork" else "turn/start"

    async with asyncio.timeout(10):
        while not (tmp_path / "log.jsonl").exists() or reached not in _methods(
            tmp_path
        ):
            await asyncio.sleep(0.02)

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert "thread/start" not in _methods(tmp_path)
    assert [d.exists() for d in directories] == [False]


def test_to_tool_reply() -> None:
    assert _to_tool_reply(
        [
            {"type": "input_text", "text": "map"},
            {"type": "input_image", "image_url": "data:image/png;base64,x"},
            {"type": "unknown"},
        ]
    ) == {
        "contentItems": [
            {"type": "inputText", "text": "map"},
            {"type": "inputImage", "imageUrl": "data:image/png;base64,x"},
        ],
        "success": True,
    }
