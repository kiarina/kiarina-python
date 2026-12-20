from kiarina.agi.chat_provider_impl.anthropic._operations.to_strict_anthropic_tools import (
    to_strict_anthropic_tools,
)


def test_to_strict_anthropic_tools() -> None:
    tools = [
        {
            "name": "f",
            "description": "F.",
            "input_schema": {
                "type": "object",
                "properties": {"text": {"type": "string", "maxLength": 10}},
                "required": ["text"],
            },
            "cache_control": {"type": "ephemeral"},
        }
    ]

    (tool,) = to_strict_anthropic_tools(tools)

    assert tool["strict"] is True
    assert tool["cache_control"] == {"type": "ephemeral"}
    assert tool["input_schema"]["additionalProperties"] is False
    assert "maxLength" not in tool["input_schema"]["properties"]["text"]
    assert "strict" not in tools[0]
