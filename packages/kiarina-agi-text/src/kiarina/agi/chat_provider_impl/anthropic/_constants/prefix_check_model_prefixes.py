PREFIX_CHECK_MODEL_PREFIXES: tuple[str, ...] = (
    "claude-fable-5-2",
    "claude-opus-5-6",
    "claude-sonnet-5-6",
)
"""
Models that reject a thinking block with a 400 when `system`, `tools`, or an earlier
message changed after it was written.
"""
