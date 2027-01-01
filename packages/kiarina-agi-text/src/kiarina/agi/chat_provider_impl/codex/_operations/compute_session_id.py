import uuid
from typing import Any

from kiarina.agi.chat_provider import compute_history_hash
from kiarina.agi.run_context import RunContext

_NAMESPACE = uuid.UUID("0c7a4b1e-6d0f-4e0b-9a3c-5f2f8f1f7c64")


def compute_session_id(run_context: RunContext, thread_header: dict[str, Any]) -> str:
    """
    The Codex session id shared by the requests of one agent that start with the
    same model, effort, instructions, and tools. It is made from a hash, so none
    of them can be read from it.
    """
    digest = compute_history_hash(
        {
            "organization_id": run_context.organization_id,
            "user_id": run_context.user_id,
            "agent_id": run_context.agent_id,
            "thread": thread_header,
        }
    )
    return str(uuid.uuid5(_NAMESPACE, digest))
