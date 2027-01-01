import asyncio
import logging
import tempfile
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from .codex_app_server_session import CodexAppServerSession

logger = logging.getLogger(__name__)

_REMOVE_TIMEOUT = 5.0

_REMOVE_INTERVAL = 0.02


@dataclass
class LiveThread:
    """
    A `codex app-server` process kept alive with its thread, so the next request
    can continue it instead of starting a new thread, and read the prompt cache.
    """

    session: CodexAppServerSession

    directory: tempfile.TemporaryDirectory[str]
    """The process's working directory, which holds its model catalog."""

    thread_id: str = ""

    forked: bool = False
    """Forked from a source thread for a stable session id. It sends no raw events."""

    single_response: bool = False
    """The turn ends after one model response, and the thread cannot be continued."""

    total_tokens: int = 0
    """The tokens a forked thread has used, to tell a new response's usage from a repeat."""

    turn_id: str = ""

    turn_completed: bool = False

    held_requests: dict[str, Any] = field(default_factory=dict)
    """Tool call requests left unanswered: call id to request id."""

    pending_call_ids: list[str] = field(default_factory=list)
    """The tool calls of the last response. The turn waits for their results."""

    outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    """Tool call results to answer with: call id to the reply."""

    next_items: list[dict[str, Any]] = field(default_factory=list)
    """Items to inject before the next turn, when the last turn completed."""

    rate_limits: dict[str, dict[str, Any]] = field(default_factory=dict)
    """The account's rate limit snapshots the process has sent, by limit id."""

    history_hash: str = ""
    """The history hash of the AI message this thread can continue from."""

    expires_at: float = 0.0

    loop: asyncio.AbstractEventLoop | None = None

    def is_usable(self) -> bool:
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:  # pragma: no cover
            return False

        return self.loop is running and time.monotonic() < self.expires_at

    async def close(self) -> None:
        try:
            await self.session.close()
        finally:
            remove_directory(self.directory)

    def kill(self) -> None:
        self.session.kill()
        remove_directory(self.directory)


def remove_directory(directory: tempfile.TemporaryDirectory[str]) -> None:
    """Remove the directory without raising, in the background if it is in use."""
    # NOTE: Windows refuses to remove the working directory of a process until
    # the process has exited, which is shortly after it is killed.
    try:
        directory.cleanup()
    except OSError:
        threading.Thread(
            target=_retry_remove_directory,
            args=(directory,),
            name="kiarina-codex-remove-directory",
        ).start()


def _retry_remove_directory(directory: tempfile.TemporaryDirectory[str]) -> None:
    deadline = time.monotonic() + _REMOVE_TIMEOUT

    while True:
        time.sleep(_REMOVE_INTERVAL)

        try:
            directory.cleanup()
            return
        except OSError as e:
            if time.monotonic() >= deadline:
                logger.warning("Could not remove %s: %s", directory.name, e)
                return
