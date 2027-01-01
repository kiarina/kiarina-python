import asyncio
import math
import os
import re
import tempfile
from collections.abc import AsyncIterator
from typing import Any

from kiarina.agi.chat_content import ContentPart, MediaConverter, to_transcript
from kiarina.agi.chat_logger import chat_logger_registry
from kiarina.agi.chat_provider import (
    BaseChatProvider,
    ChatCapabilities,
    ChatProviderContext,
    MaxTokenError,
    SafetyError,
    TokenOverflowError,
)
from kiarina.agi.content import Content
from kiarina.agi.cost_record import CostRecord
from kiarina.agi.message import AIMessage, AIMessageChunk, ToolCallChunk
from kiarina.utils.mime import MIMEBlob

from .._constants.tool_name_prefix import MCP_SERVER_NAME, TOOL_NAME_PREFIX
from .._operations.create_child_env import create_child_env
from .._operations.from_claude_agent_sdk_messages import (
    from_claude_agent_sdk_messages,
)
from .._operations.to_sdk_mcp_tools import to_sdk_mcp_tools
from .._operations.to_usage_limit_error import to_usage_limit_error
from .._schemas.claude_code_chat_result import ClaudeCodeChatResult
from .._settings import ClaudeCodeChatProviderSettings

try:
    import claude_agent_sdk
    from claude_agent_sdk import (
        AssistantMessage,
        ClaudeAgentOptions,
        RateLimitEvent,
        RateLimitInfo,
        ResultError,
        ResultMessage,
        StreamEvent,
    )
except ImportError as exc:
    raise ImportError(
        "claude-agent-sdk is required to use ClaudeCodeChatProvider. "
        "Install it with: pip install 'kiarina-agi-text[chat-provider-claude-code]'"
    ) from exc

_SESSION_NAME = "kiarina-agi-text"
"""Naming the session stops Claude Code from sending the prompt again to name it."""


class ClaudeCodeChatProvider(BaseChatProvider, MediaConverter):
    """
    Claude Code Chat Provider Implementation

    Runs Claude Code with its own login, one new session per request. The
    conversation is sent as `<messages>` XML, one content block per message,
    Claude Code's own tools and settings are turned off, and the run stops after
    the first model turn (`max_turns=1`), so the caller runs the tool calls.
    """

    def __init__(self, settings: ClaudeCodeChatProviderSettings) -> None:
        super().__init__()

        self.settings: ClaudeCodeChatProviderSettings = settings

    def __str__(self) -> str:
        props: list[str] = [self.settings.model_name]

        if self.settings.effort:
            props.append(self.settings.effort)

        return f"{self.__class__.__name__}({', '.join(props)})"

    # --------------------------------------------------
    # Methods (ChatProvider)
    # --------------------------------------------------

    def get_capabilities(self) -> ChatCapabilities:
        return ChatCapabilities.model_validate(self.settings.model_dump())

    # --------------------------------------------------
    # Methods (MediaConverter)
    # --------------------------------------------------

    def to_image_content(self, mime_blob: MIMEBlob) -> ContentPart | None:
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": mime_blob.mime_type,
                "data": mime_blob.raw_base64_str,
            },
        }

    def to_pdf_content(
        self, mime_blob: MIMEBlob, *, display_name: str
    ) -> ContentPart | None:
        return {
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": mime_blob.raw_base64_str,
            },
        }

    # --------------------------------------------------
    # Methods (BaseChatProvider)
    # --------------------------------------------------

    async def _run(
        self, ctx: ChatProviderContext
    ) -> AsyncIterator[AIMessageChunk | AIMessage]:
        transcript = await to_transcript(
            ctx.messages,
            capabilities=ctx.capabilities,
            media_converter=self,
            run_context=ctx.run_context,
        )
        tool_infos = ctx.tool_infos or []
        system_prompt = transcript.to_system_prompt(tools_enabled=bool(tool_infos))
        # NOTE: The conversation is sent one part per message, with a cache
        # breakpoint after the last one, or the last one whose content has
        # `cache_control`, so the next request reads it from the cache. Claude Code adds three breakpoints of its own, so this is the
        # fourth and last one the API allows. Its breakpoint after this one uses
        # the 1-hour TTL, and a 5-minute one may not come before it.
        user_content = transcript.to_user_parts(
            tool_choice=ctx.tool_choice if tool_infos else None,
            cache_control={"type": "ephemeral", "ttl": "1h"},
            extra_instruction=self.settings.extra_instruction,
        )

        parallel_tool_calls = ctx.parallel_tool_calls

        if parallel_tool_calls is None:
            parallel_tool_calls = self.settings.parallel_tool_calls is not False

        chat_logger = chat_logger_registry.resolve()

        with tempfile.TemporaryDirectory(prefix="kiarina-claude-agent-sdk-") as cwd:
            options = self.create_options(
                system_prompt=system_prompt,
                tool_infos=tool_infos,
                streaming=bool(ctx.streaming),
                cwd=cwd,
            )

            if ctx.streaming:
                with chat_logger.log_chat_stream(ctx.run_context):
                    async for item in self._query(
                        user_content, options, parallel_tool_calls
                    ):
                        if isinstance(item, AIMessageChunk):
                            chat_logger.log_chat_stream_chunk(item)
                            yield item
                        else:
                            yield self._handle_result(ctx, item)
            else:
                chat_logger.log_chat_invoke_start(ctx.run_context)

                async for item in self._query(
                    user_content, options, parallel_tool_calls
                ):
                    if isinstance(item, ClaudeCodeChatResult):
                        ai_message = self._handle_result(ctx, item)
                        chat_logger.log_chat_invoke_end(ai_message, ctx.run_context)
                        yield ai_message

    # --------------------------------------------------
    # Methods
    # --------------------------------------------------

    def create_options(
        self,
        *,
        system_prompt: str,
        tool_infos: list[Any],
        streaming: bool,
        cwd: str,
    ) -> ClaudeAgentOptions:
        mcp_servers: dict[str, Any] = {}
        allowed_tools: list[str] = []

        if tool_infos:
            mcp_servers[MCP_SERVER_NAME] = claude_agent_sdk.create_sdk_mcp_server(
                name=MCP_SERVER_NAME, version="1", tools=to_sdk_mcp_tools(tool_infos)
            )
            allowed_tools = [f"{TOOL_NAME_PREFIX}{t.name}" for t in tool_infos]

        return ClaudeAgentOptions(
            model=self.settings.model_name,
            effort=self.settings.effort,
            system_prompt=system_prompt,
            tools=[],
            mcp_servers=mcp_servers,
            strict_mcp_config=True,
            setting_sources=[],
            allowed_tools=allowed_tools,
            permission_mode="bypassPermissions",
            max_turns=1,
            cwd=cwd,
            cli_path=self.settings.cli_path,
            env=create_child_env(os.environ, self.settings.env),
            extra_args={"no-session-persistence": None, "name": _SESSION_NAME},
            include_partial_messages=streaming,
        )

    # --------------------------------------------------
    # Private Methods
    # --------------------------------------------------

    async def _query(
        self,
        user_content: list[ContentPart],
        options: ClaudeAgentOptions,
        parallel_tool_calls: bool,
    ) -> AsyncIterator[AIMessageChunk | ClaudeCodeChatResult]:
        content_blocks: list[Any] = []
        result_message: ResultMessage | None = None
        assistant_errors: list[str] = []
        rate_limit_info: RateLimitInfo | None = None

        async def prompt() -> AsyncIterator[dict[str, Any]]:
            yield {
                "type": "user",
                "message": {"role": "user", "content": user_content},
                "parent_tool_use_id": None,
            }

        error: ResultError | None = None

        try:
            async with asyncio.timeout(self.settings.timeout):
                async for message in claude_agent_sdk.query(
                    prompt=prompt(), options=options
                ):
                    if isinstance(message, StreamEvent):
                        if chunk := _to_ai_message_chunk(message.event):
                            yield chunk
                    elif isinstance(message, AssistantMessage):
                        content_blocks.extend(message.content)

                        if message.error:
                            assistant_errors.append(message.error)
                    elif isinstance(message, RateLimitEvent):
                        rate_limit_info = message.rate_limit_info
                    elif isinstance(message, ResultMessage):
                        result_message = message
        except ResultError as e:
            # NOTE: The SDK raises after an error result. Reaching `max_turns` after
            # a tool call is one, and is how every tool-calling request ends.
            if result_message is None:
                raise

            error = e

        if result_message is None:
            raise RuntimeError("Claude Code ended without a result.")

        if result_message.is_error and not _is_turn_limit(result_message):
            message_text = str(result_message.result or result_message.errors or error)

            if _is_overflow(message_text):
                # NOTE: Claude Code's own refusal has no token count.
                raise TokenOverflowError(
                    _extract_overflow_token_count(message_text) or 0,
                    limit=_extract_overflow_limit(message_text),
                ) from error

            if _is_safeguard_block(message_text):
                raise SafetyError(
                    message_text,
                    category=_extract_safeguard_category(message_text),
                    request_id=_extract_request_id(message_text),
                ) from error

            failure = f"Claude Code failed ({result_message.subtype}): {message_text}"

            if limit_error := to_usage_limit_error(
                failure,
                result_message,
                assistant_errors=assistant_errors,
                rate_limit_info=rate_limit_info,
            ):
                raise limit_error from error

            raise RuntimeError(failure) from error

        yield from_claude_agent_sdk_messages(
            content_blocks, result_message, parallel_tool_calls=parallel_tool_calls
        )

    def _handle_result(
        self, ctx: ChatProviderContext, result: ClaudeCodeChatResult
    ) -> AIMessage:
        if result.usage:
            ctx.add_cost_record(self._get_cost_record(result))

        if result.stop_reason == "refusal":
            raise SafetyError()

        if result.stop_reason in ("max_tokens", "model_context_window_exceeded"):
            raise MaxTokenError()

        return result.ai_message

    def _get_cost_record(self, result: ClaudeCodeChatResult) -> CostRecord:
        """
        What the call would cost on the API, as Claude Code reports it: the
        subscription is not billed per request.
        """
        usage = result.usage
        metadata: dict[str, Any] = {
            "model_name": self.settings.model_name,
            "input_tokens": usage.get("input_tokens", 0),
            "cache_write_tokens": usage.get("cache_creation_input_tokens", 0),
            "cached_input_tokens": usage.get("cache_read_input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
        }
        microdollars = (
            math.ceil(result.total_cost_usd * 1_000_000)
            if result.total_cost_usd is not None
            else 0
        )

        return CostRecord(
            microdollars=microdollars, kind="chat", source=self.name, metadata=metadata
        )


def _is_turn_limit(result_message: ResultMessage) -> bool:
    return result_message.subtype == "error_max_turns"


def _is_overflow(message: str) -> bool:
    return "prompt is too long" in message.lower()


def _extract_overflow_token_count(message: str) -> int | None:
    match = re.search(r"prompt is too long:\s*(\d+)\s*tokens", message, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _extract_overflow_limit(message: str) -> int | None:
    match = re.search(r"tokens\s*>\s*(\d+)\s*maximum", message, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _is_safeguard_block(message: str) -> bool:
    """An API error from the model's safeguards, which the same input repeats."""
    return bool(
        re.search(r"safeguards\s+flagged|anthropic\.com/legal/aup", message, re.I)
    )


def _extract_safeguard_category(message: str) -> str | None:
    match = re.search(r"Details:\s*`?\[?([\w.-]+)\]?`?", message, re.IGNORECASE)
    return match.group(1) if match else None


def _extract_request_id(message: str) -> str | None:
    match = re.search(r"Request ID:\s*(\S+)", message, re.IGNORECASE)
    return match.group(1) if match else None


def _to_ai_message_chunk(event: dict[str, Any]) -> AIMessageChunk | None:
    """The same raw Messages API events as the Anthropic provider streams."""
    event_type = event.get("type")

    if event_type == "content_block_start":
        block = event.get("content_block") or {}

        if block.get("type") == "tool_use":
            return AIMessageChunk(
                contents=[Content(text="")],
                tool_call_chunks=[
                    ToolCallChunk(
                        id=block.get("id"),
                        name=str(block.get("name") or "").removeprefix(
                            TOOL_NAME_PREFIX
                        ),
                        args="",
                        index=event.get("index"),
                    )
                ],
            )

    if event_type == "content_block_delta":
        delta = event.get("delta") or {}

        if delta.get("type") == "text_delta":
            return AIMessageChunk(contents=[Content(text=delta.get("text", ""))])

        if delta.get("type") == "input_json_delta":
            return AIMessageChunk(
                contents=[Content(text="")],
                tool_call_chunks=[
                    ToolCallChunk(
                        args=delta.get("partial_json", ""), index=event.get("index")
                    )
                ],
            )

    return None
