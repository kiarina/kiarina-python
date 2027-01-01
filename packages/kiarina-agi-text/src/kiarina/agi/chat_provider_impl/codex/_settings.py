from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic_settings_manager import SettingsManager

from kiarina.agi.chat_provider import ChatCapabilities, OpenAITokenPricing
from kiarina.agi.file_info import FileType


class CodexChatProviderSettings(ChatCapabilities, OpenAITokenPricing, BaseSettings):
    """
    Runs `codex app-server` with its own login (a ChatGPT subscription), with a new
    process and thread for each request that does not continue a kept thread.

    The subscription is not billed per request, but a call records what it would
    cost on the OpenAI API with the pricing, so the cost can be tried as if it were.
    """

    model_config = SettingsConfigDict(
        env_prefix="KIARINA_AGI_CHAT_PROVIDER_IMPL_CODEX_",
        extra="ignore",
    )

    model_name: str = "gpt-6.2-sol"

    reasoning_effort: (
        Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"] | None
    ) = "low"

    context_window: int = 872_000
    """The subscription's largest window in Codex's model list (`max_context_window`)."""

    token_count_limit: int = 800_000

    image_file_count_limit: int = 100

    input_enabled: dict[FileType, bool] = {
        "image": True,
    }

    output_enabled: dict[FileType, bool] = {
        "image": True,
    }

    # The API pricing of the default model.
    input_cost_microdollars_per_1k_tokens: int = 2_000

    cached_input_cost_microdollars_per_1k_tokens: int = 100

    output_cost_microdollars_per_1k_tokens: int = 10_000

    cache_write_cost_multiplier: float = 1.25

    extended_cost_threshold_tokens: int | None = 272_000

    extended_input_cost_multiplier: float = 2.0

    extended_output_cost_multiplier: float = 1.5

    timeout: float | None = 600.0

    thread_reuse: bool = True
    """
    Keep the process and thread after a response, and continue them when the next
    request extends the same history. With `stable_session`, only threads without
    tools are kept.
    """

    stable_session: bool = True
    """
    Give the threads of one agent the same session id while the model, effort,
    instructions, and tools stay the same, so a new thread can read the prompt cache
    of earlier ones. It uses an unstable Codex interface; when a thread cannot start
    that way, a warning is logged and the request runs with a new session id, which
    reads the cache only within a thread. An agent that has tools and only extends
    its history gets faster responses, and the same cache, when this is off.
    """

    thread_idle_timeout: float = 600.0
    """Seconds a kept thread waits for the next request before it is stopped."""

    max_live_threads: int = 4
    """Kept threads per process. The oldest is stopped beyond this."""

    codex_bin: str | None = None
    """
    Codex to run. When unset, the one bundled in `openai-codex-cli-bin` if that is
    installed, or else `codex` on `PATH`.
    """

    codex_home: str | None = None
    """Codex's home with the login and model list. `CODEX_HOME` or `~/.codex` when unset."""

    config_overrides: list[str] = []
    """Extra `--config key=value` overrides, applied after the provider's own."""

    env: dict[str, str] = {}
    """Extra environment variables for Codex."""


settings_manager = SettingsManager(CodexChatProviderSettings)
