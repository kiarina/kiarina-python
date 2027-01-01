from dataclasses import dataclass, field
from typing import Any

from kiarina.agi.message import AIMessage


@dataclass
class CodexChatResult:
    ai_message: AIMessage

    usage: dict[str, Any] = field(default_factory=dict)
    """`TokenUsageBreakdown` of the response. `inputTokens` includes the cached tokens."""

    discarded_usage: dict[str, Any] = field(default_factory=dict)
    """The usage of a response that could not be read and was asked for again."""
