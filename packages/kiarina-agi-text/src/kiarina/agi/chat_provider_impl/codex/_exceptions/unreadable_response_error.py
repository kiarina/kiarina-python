from typing import Any


class UnreadableResponseError(Exception):
    """
    A forked thread's response had no message or tool call in its events, such as
    a call to a tool that does not exist, which Codex answers by itself.
    """

    def __init__(self, usage: dict[str, Any]) -> None:
        super().__init__("The response had no readable message or tool call.")

        self.usage: dict[str, Any] = usage
