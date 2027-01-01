import json
from pathlib import Path

from kiarina.agi.chat_provider_impl.codex._operations.write_source_thread import (
    write_source_thread,
)


def test_write_source_thread(tmp_path: Path) -> None:
    path = write_source_thread(
        tmp_path,
        session_id="4cd605e7-afa2-5360-b5b9-c5e9fb5c76f4",
        originator="app",
        thread_header={"instructions": "短く。\n", "tools": [{"name": "look"}]},
    )

    data = path.read_bytes()
    assert path.parent == tmp_path
    assert data.count(b"\n") == 1
    assert b"\r" not in data

    line = json.loads(data)
    assert line["type"] == "session_meta"
    payload = line["payload"]
    assert payload["id"] == payload["session_id"] == path.stem[-36:]
    assert payload["cwd"] == str(tmp_path)
    assert payload["multi_agent_version"] == "disabled"
    assert payload["base_instructions"] == {"text": "短く。\n"}
    assert payload["dynamic_tools"] == [{"name": "look"}]
