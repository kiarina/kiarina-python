from typing import Any

from anthropic import transform_schema


def to_strict_anthropic_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Tools with `strict: true`, so the API holds a call's input to its schema.

    `transform_schema` closes objects with `additionalProperties: false` and moves
    constraints strict tool use does not take (such as `maxLength`) into the
    description.
    """
    return [
        {**tool, "input_schema": transform_schema(tool["input_schema"]), "strict": True}
        for tool in tools
    ]
