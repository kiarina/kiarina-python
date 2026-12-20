from typing import Any

import httpx2
import pytest
from anthropic import BadRequestError
from anthropic.types import Message as AnthropicMessage
from pydantic import BaseModel

from kiarina.agi.chat_provider_impl.anthropic import (
    AnthropicChatProvider,
    AnthropicChatProviderSettings,
)
from kiarina.agi.cost_recorder import CostRecorder
from kiarina.agi.message import AIMessage, HumanMessage
from kiarina.agi.run_context import RunContext
from kiarina.agi.tool_info import create_tool_info


class Motion(BaseModel):
    """A motion."""

    text: str


class _FakeStream:
    def __init__(self, message: AnthropicMessage) -> None:
        self.message = message

    async def __aenter__(self) -> "_FakeStream":
        return self

    async def __aexit__(self, *args: Any) -> None:
        pass

    def __aiter__(self) -> "_FakeStream":
        return self

    async def __anext__(self) -> Any:
        raise StopAsyncIteration

    async def get_final_message(self) -> AnthropicMessage:
        return self.message


class _FakeMessages:
    """
    The Messages API as Claude Opus 5.5 answered (2026-12-21): with `auto` and no
    strict tool, the only field came back named `parameter`.
    """

    def __init__(self, *, reject_strict: bool = False) -> None:
        self.reject_strict = reject_strict
        self.requests: list[dict[str, Any]] = []

    def _answer(self, request: dict[str, Any]) -> AnthropicMessage:
        self.requests.append(request)
        tools = request.get("tools") or []

        if self.reject_strict and any(tool.get("strict") for tool in tools):
            raise BadRequestError(
                "Schema is too complex for compilation.",
                response=httpx2.Response(
                    400, request=httpx2.Request("POST", "https://api.anthropic.com")
                ),
                body=None,
            )

        held = (
            any(tool.get("strict") for tool in tools)
            or request["tool_choice"]["type"] != "auto"
        )
        return AnthropicMessage.model_validate(
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": request["model"],
                "content": [
                    {
                        "type": "tool_use",
                        "id": "toolu_1",
                        "name": tools[0]["name"],
                        "input": {"text" if held else "parameter": "wave"},
                    }
                ],
                "stop_reason": "tool_use",
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 5},
            }
        )

    async def create(self, **request: Any) -> AnthropicMessage:
        return self._answer(request)

    def stream(self, **request: Any) -> _FakeStream:
        return _FakeStream(self._answer(request))

    async def count_tokens(self, **kwargs: Any) -> Any:
        raise RuntimeError("not counted")


class _FakeClient:
    def __init__(self, messages: _FakeMessages) -> None:
        self.messages = messages

    def with_options(self, **kwargs: Any) -> "_FakeClient":
        return self


def _create_provider(model_name: str, messages: _FakeMessages) -> AnthropicChatProvider:
    provider = AnthropicChatProvider(
        AnthropicChatProviderSettings(model_name=model_name)
    )
    provider.name = "anthropic"
    provider._client = _FakeClient(messages)
    return provider


async def _call(
    provider: AnthropicChatProvider,
    *,
    tool_choice: Any,
    streaming: bool,
    cost_recorder: CostRecorder,
    run_context: RunContext,
) -> AIMessage:
    ai_messages = [
        ai_message
        async for ai_message in provider.run(
            [HumanMessage.create("Turn around and wave.")],
            tool_infos=[create_tool_info(Motion)],
            tool_choice=tool_choice,
            streaming=streaming,
            cost_recorder=cost_recorder,
            run_context=run_context,
        )
    ]
    ai_message = ai_messages[-1]
    assert isinstance(ai_message, AIMessage)
    return ai_message


@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("tool_choice", ["any", "Motion"])
async def test_forced_choice_rejected_sends_strict_tools(
    streaming: bool,
    tool_choice: str,
    cost_recorder: CostRecorder,
    run_context: RunContext,
) -> None:
    api = _FakeMessages()
    provider = _create_provider("claude-opus-5-5", api)

    ai_message = await _call(
        provider,
        tool_choice=tool_choice,
        streaming=streaming,
        cost_recorder=cost_recorder,
        run_context=run_context,
    )

    assert Motion.model_validate(ai_message.tool_calls[0].args).text == "wave"
    (request,) = api.requests
    assert request["tool_choice"]["type"] == "auto"
    (tool,) = request["tools"]
    assert tool["strict"] is True
    assert tool["input_schema"]["additionalProperties"] is False


@pytest.mark.parametrize("streaming", [False, True])
async def test_strict_rejected_falls_back_once(
    streaming: bool, cost_recorder: CostRecorder, run_context: RunContext
) -> None:
    api = _FakeMessages(reject_strict=True)
    provider = _create_provider("claude-opus-5-5", api)

    ai_message = await _call(
        provider,
        tool_choice="any",
        streaming=streaming,
        cost_recorder=cost_recorder,
        run_context=run_context,
    )

    assert ai_message.tool_calls[0].args == {"parameter": "wave"}
    assert [bool(r["tools"][0].get("strict")) for r in api.requests] == [True, False]
    assert "additionalProperties" not in api.requests[1]["tools"][0]["input_schema"]
    instruction = "You must respond by calling one of the provided tools."
    assert [
        part.get("text") for part in api.requests[1]["messages"][-1]["content"]
    ].count(instruction) == 1


@pytest.mark.parametrize("tool_choice", [None, "auto"])
async def test_no_call_asked_is_unchanged(
    tool_choice: str | None, cost_recorder: CostRecorder, run_context: RunContext
) -> None:
    api = _FakeMessages()
    provider = _create_provider("claude-opus-5-5", api)

    await _call(
        provider,
        tool_choice=tool_choice,
        streaming=False,
        cost_recorder=cost_recorder,
        run_context=run_context,
    )

    assert "strict" not in api.requests[0]["tools"][0]


async def test_forced_choice_accepted_is_unchanged(
    cost_recorder: CostRecorder, run_context: RunContext
) -> None:
    api = _FakeMessages()
    provider = _create_provider("claude-opus-4-8", api)

    ai_message = await _call(
        provider,
        tool_choice="any",
        streaming=False,
        cost_recorder=cost_recorder,
        run_context=run_context,
    )

    assert Motion.model_validate(ai_message.tool_calls[0].args).text == "wave"
    (request,) = api.requests
    assert request["tool_choice"]["type"] == "any"
    assert "strict" not in request["tools"][0]
