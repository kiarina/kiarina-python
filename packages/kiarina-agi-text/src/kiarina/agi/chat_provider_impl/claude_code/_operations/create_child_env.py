from collections.abc import Mapping

_CLEARED_PREFIXES = ("ANTHROPIC_", "CLAUDE_CODE_")

_KEPT_KEYS = frozenset({"CLAUDE_CODE_ENTRYPOINT"})
"""Set by the SDK itself."""

_WHOLE_CONVERSATION = {
    "DISABLE_AUTO_COMPACT": "1",
    "CLAUDE_CODE_BLOCKING_LIMIT_OVERRIDE": "1000000000",
}
"""
Claude Code neither summarizes the conversation nor refuses a long one by its own
estimate (about 3.1M characters). The API still refuses an input over its limit.
"""


def create_child_env(
    inherited: Mapping[str, str], overrides: Mapping[str, str]
) -> dict[str, str]:
    """
    Environment for Claude Code, which the SDK merges over the inherited one.

    Inherited `ANTHROPIC_*` and `CLAUDE_CODE_*` variables are cleared, so Claude
    Code uses its own login. Otherwise an API key would bill the API, and a host
    Claude Code session would lend its credentials. The whole conversation is always
    sent. `overrides` are applied last.
    """
    env = {
        key: ""
        for key in inherited
        if key.startswith(_CLEARED_PREFIXES) and key not in _KEPT_KEYS
    }
    env.update(_WHOLE_CONVERSATION)
    env.update(overrides)
    return env
