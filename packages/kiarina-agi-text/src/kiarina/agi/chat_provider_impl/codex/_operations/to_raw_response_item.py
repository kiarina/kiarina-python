import json
from typing import Any


def to_raw_response_item(event: dict[str, Any]) -> dict[str, Any] | None:
    """
    The Responses API item behind an event of a forked thread, which sends no
    raw items, or `None` when the event completes no message or tool call.
    """
    params = event.get("params") or {}

    if event["method"] == "item/tool/call":
        return {
            "type": "function_call",
            "call_id": str(params["callId"]),
            "name": params["tool"],
            "arguments": json.dumps(params.get("arguments") or {}, ensure_ascii=False),
        }

    if event["method"] == "item/completed":
        item = params.get("item") or {}

        if item.get("type") == "agentMessage":
            return {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": item.get("text") or ""}],
            }

    return None
