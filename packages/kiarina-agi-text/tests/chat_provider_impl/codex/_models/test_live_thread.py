import asyncio
import os
import sys
import tempfile
import threading
from pathlib import Path

import pytest

from kiarina.agi.chat_provider_impl.codex._models import live_thread
from kiarina.agi.chat_provider_impl.codex._models.codex_app_server_session import (
    CodexAppServerSession,
)
from kiarina.agi.chat_provider_impl.codex._models.live_thread import (
    LiveThread,
    remove_directory,
)

_SERVER = """
import sys
print('{"method": "ready"}', flush=True)
sys.stdin.read()
"""


async def _start() -> LiveThread:
    directory = tempfile.TemporaryDirectory()
    session = CodexAppServerSession(
        [sys.executable, "-c", _SERVER], env=dict(os.environ), cwd=directory.name
    )
    await session.start()
    await session.next_event()
    return LiveThread(session=session, directory=directory)


async def _wait_removed(path: Path) -> None:
    async with asyncio.timeout(5):
        while path.exists():
            await asyncio.sleep(0.01)


async def test_kill() -> None:
    live = await _start()

    # The process still runs in the directory when it is removed.
    live.kill()

    await _wait_removed(Path(live.directory.name))


async def test_close() -> None:
    live = await _start()

    await live.close()

    await _wait_removed(Path(live.directory.name))


def _join_removal() -> None:
    for thread in threading.enumerate():
        if thread.name == "kiarina-codex-remove-directory":
            thread.join(timeout=5)
            assert not thread.is_alive()


@pytest.mark.parametrize("failures", [2, None])
def test_remove_directory_in_use(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failures: int | None,
) -> None:
    monkeypatch.setattr(live_thread, "_REMOVE_TIMEOUT", 0.2)
    directory = tempfile.TemporaryDirectory()
    cleanup = directory.cleanup
    calls = 0

    def fail() -> None:
        nonlocal calls
        calls += 1

        if failures is None or calls <= failures:
            raise PermissionError("in use")

        cleanup()

    monkeypatch.setattr(directory, "cleanup", fail)

    remove_directory(directory)
    _join_removal()

    if failures is None:
        # It gives up with a warning.
        assert calls > 1
        assert "Could not remove" in caplog.text
        cleanup()
    else:
        assert calls == failures + 1
        assert not caplog.records

    assert not Path(directory.name).exists()
