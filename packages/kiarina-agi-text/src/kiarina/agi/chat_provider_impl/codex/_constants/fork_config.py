from typing import Any

FORK_CONFIG: dict[str, Any] = {"features.reasoning_effort_override": False}
"""
`thread/fork` config. Without it, Codex 0.180.0 ends a forked thread's input with an
item that repeats the effort, which a started thread does not have.

The dotted keys matter: a nested `features` table replaces the features set when
the process started.
"""

SINGLE_RESPONSE_CONFIG: dict[str, Any] = {
    "features.rollout_budget": {
        "enabled": True,
        "limit_budget": 0.5,
        "reminder_at_context_start": False,
        "reminder_at_remaining_tokens": [],
    }
}
"""
`thread/fork` config that ends the turn after its first model response: any
response uses up the budget, which Codex checks before the next request. Without
reminders, the model does not see the budget.
"""
