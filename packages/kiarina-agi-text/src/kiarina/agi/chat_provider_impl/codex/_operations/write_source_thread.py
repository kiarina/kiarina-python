import json
from pathlib import Path
from typing import Any

_TIMESTAMP = "2027-01-01T00:00:00.000Z"


def write_source_thread(
    directory: Path,
    *,
    session_id: str,
    originator: str,
    thread_header: dict[str, Any],
) -> Path:
    """
    Write a Codex thread file with only its header line, to fork from. An
    ephemeral fork takes over its session id and dynamic tools.
    """
    meta = {
        "session_id": session_id,
        "id": session_id,
        "timestamp": _TIMESTAMP,
        "cwd": str(directory),
        "originator": originator,
        "cli_version": "0.0.0",
        "source": "vscode",
        "model_provider": "openai",
        # NOTE: Without this, Codex adds its own sub-agent tools.
        "multi_agent_version": "disabled",
        "base_instructions": {"text": thread_header["instructions"]},
        "dynamic_tools": thread_header["tools"],
    }
    line = {"timestamp": _TIMESTAMP, "type": "session_meta", "payload": meta}
    path = directory / f"rollout-2027-01-01T00-00-00-{session_id}.jsonl"
    path.write_bytes((json.dumps(line) + "\n").encode())
    return path
