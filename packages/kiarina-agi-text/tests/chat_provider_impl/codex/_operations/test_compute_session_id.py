import uuid
from typing import Any

import pytest

from kiarina.agi.chat_provider_impl.codex._operations.compute_session_id import (
    compute_session_id,
)
from kiarina.agi.run_context import RunContext

_HEADER: dict[str, Any] = {
    "model": "gpt-6.2-sol",
    "effort": "low",
    "instructions": "Be brief.",
    "tools": [{"name": "look"}],
}


def _context(**kwargs: Any) -> RunContext:
    return RunContext(
        **{"organization_id": "org", "user_id": "user", "agent_id": "agent", **kwargs}
    )


def test_same_for_same_agent_and_header() -> None:
    session_id = compute_session_id(_context(runner_id="a"), _HEADER)

    assert str(uuid.UUID(session_id)) == session_id
    # A stable value: changing it would miss the caches of earlier versions.
    assert compute_session_id(_context(runner_id="b"), dict(_HEADER)) == session_id


@pytest.mark.parametrize("key", ["organization_id", "user_id", "agent_id"])
def test_differs_by_identity(key: str) -> None:
    assert compute_session_id(_context(**{key: "other"}), _HEADER) != (
        compute_session_id(_context(), _HEADER)
    )


@pytest.mark.parametrize("key", ["model", "effort", "instructions", "tools"])
def test_differs_by_header(key: str) -> None:
    assert compute_session_id(_context(), {**_HEADER, key: "other"}) != (
        compute_session_id(_context(), _HEADER)
    )
