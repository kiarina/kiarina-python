from typing import Literal, TypeAlias

AnthropicStopReason: TypeAlias = Literal[
    "stop", "max_tokens", "refusal", "schema_enforcement_failed"
]
"""Why the model stopped, narrowed to what the provider acts on."""
