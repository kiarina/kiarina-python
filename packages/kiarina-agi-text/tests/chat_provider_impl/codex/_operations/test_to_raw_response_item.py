from typing import Any

import pytest

from kiarina.agi.chat_provider_impl.codex._operations.to_raw_response_item import (
    to_raw_response_item,
)


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (
            {
                "id": 1,
                "method": "item/tool/call",
                "params": {"callId": "c1", "tool": "look", "arguments": {"b": "窓"}},
            },
            {
                "type": "function_call",
                "call_id": "c1",
                "name": "look",
                "arguments": '{"b": "窓"}',
            },
        ),
        (
            {
                "method": "item/completed",
                "params": {"item": {"type": "agentMessage", "text": "Hi"}},
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": "Hi"}],
            },
        ),
        ({"method": "item/completed", "params": {"item": {"type": "reasoning"}}}, None),
        ({"method": "turn/started"}, None),
    ],
)
def test_to_raw_response_item(
    event: dict[str, Any], expected: dict[str, Any] | None
) -> None:
    assert to_raw_response_item(event) == expected
