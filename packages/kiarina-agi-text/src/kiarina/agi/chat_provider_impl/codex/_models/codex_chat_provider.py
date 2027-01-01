import asyncio
import contextlib
import json
import logging
import os
import subprocess
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from kiarina.agi.chat_content import ContentPart, MediaConverter
from kiarina.agi.chat_logger import chat_logger_registry
from kiarina.agi.chat_provider import (
    BaseChatProvider,
    ChatCapabilities,
    ChatProviderContext,
    ChatProviderState,
    TokenOverflowError,
    UsageLimitError,
    compute_history_hash,
    find_chat_provider_state,
)
from kiarina.agi.content import Content
from kiarina.agi.cost_record import CostRecord
from kiarina.agi.message import AIMessage, AIMessageChunk, Message, ToolCallChunk
from kiarina.agi.tool_info import ToolChoice, ToolInfo
from kiarina.utils.mime import MIMEBlob

from .._constants.fork_config import FORK_CONFIG, SINGLE_RESPONSE_CONFIG
from .._exceptions.unreadable_response_error import UnreadableResponseError
from .._instances.live_thread_pool import live_thread_pool
from .._operations.compute_session_id import compute_session_id
from .._operations.create_config_overrides import create_config_overrides
from .._operations.create_model_catalog import create_model_catalog
from .._operations.find_codex_bin import find_codex_bin
from .._operations.from_raw_response_items import from_raw_response_items
from .._operations.to_dynamic_tools import to_dynamic_tools
from .._operations.to_raw_response_item import to_raw_response_item
from .._operations.to_thread_items import to_thread_items
from .._operations.to_usage_limit_error import to_usage_limit_error
from .._operations.write_source_thread import write_source_thread
from .._schemas.codex_chat_result import CodexChatResult
from .._schemas.codex_request import CodexRequest
from .._settings import CodexChatProviderSettings
from .codex_app_server_session import CodexAppServerSession
from .live_thread import LiveThread, remove_directory

logger = logging.getLogger(__name__)

_CLIENT_INFO = {"name": "kiarina-agi-text", "title": "kiarina-agi-text", "version": "1"}

_DEFAULT_INSTRUCTIONS = "You are a helpful assistant."
"""Without base instructions, Codex would send its own."""

_RATE_LIMITS_READ_TIMEOUT = 5.0

_PLACEHOLDER_REPLY = {
    "contentItems": [{"type": "inputText", "text": "The caller runs this tool."}],
    "success": True,
}
"""The answer to a forked thread's tool calls. The turn ends before the model sees it."""


class CodexChatProvider(BaseChatProvider, MediaConverter):
    """
    Codex Chat Provider Implementation

    Runs `codex app-server` with its own login, with a process and ephemeral
    thread per conversation. The conversation is injected into the thread as raw
    Responses API items, as the API would get it, and the turn starts with no
    input. Codex's own tools and instructions are turned off. A request ends when
    the model response completes, with its tool call requests held unanswered,
    so the caller runs the tools.

    Codex sends app tools with `parallel_tool_calls: false`, so a turn has at most
    one tool call.

    With `thread_reuse`, the process and thread are kept after a response, and a
    `ChatProviderState` on the returned `AIMessage` records the thread and the
    history hash. When the next request extends that history, a paused turn gets
    the tool results as answers to its held requests, or a completed turn gets
    the new messages and a new turn. Any mismatch or failure starts a new thread
    instead.

    Codex picks the prompt cache by session id, and a new thread gets a new one.
    With `stable_session`, a thread is therefore forked from an empty source
    thread whose session id is computed from the agent and the thread header. A
    forked thread sends no raw events, and its usage only after its tool calls are
    answered, so they get a placeholder and the turn is limited to one response.
    Such a thread is not kept. Without tools, it is kept as above.
    """

    def __init__(self, settings: CodexChatProviderSettings) -> None:
        super().__init__()

        self.settings: CodexChatProviderSettings = settings

    def __str__(self) -> str:
        props: list[str] = [self.settings.model_name]

        if self.settings.reasoning_effort:
            props.append(self.settings.reasoning_effort)

        return f"{self.__class__.__name__}({', '.join(props)})"

    # --------------------------------------------------
    # Properties
    # --------------------------------------------------

    @property
    def codex_home(self) -> Path:
        home = self.settings.codex_home or os.environ.get("CODEX_HOME")
        return Path(home).expanduser() if home else Path.home() / ".codex"

    @property
    def codex_bin(self) -> str:
        env = {**os.environ, **self.settings.env}
        return find_codex_bin(self.settings.codex_bin, env)[0]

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
            "type": "input_image",
            "image_url": f"data:{mime_blob.mime_type};base64,{mime_blob.raw_base64_str}",
        }

    # --------------------------------------------------
    # Methods (BaseChatProvider)
    # --------------------------------------------------

    async def _run(
        self, ctx: ChatProviderContext
    ) -> AsyncIterator[AIMessageChunk | AIMessage]:
        tool_infos = ctx.tool_infos or []
        request = await self._convert(
            ctx, ctx.messages, ctx.tool_choice if tool_infos else None
        )
        thread_header = self._thread_header(request, tool_infos)
        chat_logger = chat_logger_registry.resolve()
        response: tuple[CodexChatResult, LiveThread] | None = None

        if ctx.streaming:
            with chat_logger.log_chat_stream(ctx.run_context):
                async for item in self._respond(ctx, request, thread_header):
                    if isinstance(item, AIMessageChunk):
                        chat_logger.log_chat_stream_chunk(item)
                        yield item
                    else:
                        response = item
        else:
            chat_logger.log_chat_invoke_start(ctx.run_context)

            async for item in self._respond(ctx, request, thread_header):
                if not isinstance(item, AIMessageChunk):
                    response = item

        if response is None:  # pragma: no cover
            raise AssertionError("Empty response")

        result, live = response

        try:
            ai_message = self._handle_result(ctx, result)
            await self._keep_thread(ctx, request, thread_header, live, ai_message)
        except BaseException:
            await live.close()
            raise

        if not ctx.streaming:
            chat_logger.log_chat_invoke_end(ai_message, ctx.run_context)

        yield ai_message

    # --------------------------------------------------
    # Methods
    # --------------------------------------------------

    def create_session(self, tmp: Path) -> CodexAppServerSession:
        codex_home = self.codex_home
        env = {**os.environ, **self.settings.env}
        codex_bin, path_dir = find_codex_bin(self.settings.codex_bin, env)

        if path_dir:
            env["PATH"] = os.pathsep.join([str(path_dir), env.get("PATH", "")])

        catalog_path = create_model_catalog(
            codex_home,
            self.settings.model_name,
            tmp / "models.json",
            list_models=lambda: self._list_models(codex_bin, codex_home, env),
        )

        args = [codex_bin]

        for override in [
            *create_config_overrides(codex_home, catalog_path),
            *self.settings.config_overrides,
        ]:
            args += ["--config", override]

        args += ["app-server", "--listen", "stdio://"]

        return CodexAppServerSession(args, env=env, cwd=str(tmp))

    # --------------------------------------------------
    # Private Methods
    # --------------------------------------------------

    def _list_models(
        self, codex_bin: str, codex_home: Path, env: dict[str, str]
    ) -> list[dict[str, Any]]:
        result = subprocess.run(
            [codex_bin, "debug", "models"],
            env={**env, "CODEX_HOME": str(codex_home)},
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        models: list[dict[str, Any]] = json.loads(result.stdout).get("models", [])
        return models

    async def _convert(
        self,
        ctx: ChatProviderContext,
        messages: list[Message],
        tool_choice: ToolChoice | None,
    ) -> CodexRequest:
        return await to_thread_items(
            messages,
            tool_choice=tool_choice,
            capabilities=ctx.capabilities,
            media_converter=self,
            run_context=ctx.run_context,
        )

    def _thread_header(
        self, request: CodexRequest, tool_infos: list[ToolInfo]
    ) -> dict[str, Any]:
        """What a thread is started with. A thread is continued only if it matches."""
        return {
            "model": self.settings.model_name,
            "effort": self.settings.reasoning_effort,
            "instructions": request.instructions or _DEFAULT_INSTRUCTIONS,
            "tools": to_dynamic_tools(tool_infos),
        }

    async def _respond(
        self,
        ctx: ChatProviderContext,
        request: CodexRequest,
        thread_header: dict[str, Any],
    ) -> AsyncIterator[AIMessageChunk | tuple[CodexChatResult, LiveThread]]:
        async with asyncio.timeout(self.settings.timeout):
            if live := self._take_live_thread(ctx.messages, request, thread_header):
                yielded = False

                try:
                    async for item in self._resume(live):
                        yielded = yielded or isinstance(item, AIMessageChunk)
                        yield item

                    return
                except Exception as e:
                    await live.close()

                    # NOTE: A new thread would hit the same limit.
                    if yielded or isinstance(e, UsageLimitError):
                        raise

                    logger.info(
                        "Could not continue Codex thread %s; starting a new one.",
                        live.thread_id,
                        exc_info=True,
                    )

            discarded_usage: dict[str, Any] = {}

            if self.settings.stable_session and (
                live := await self._start_forked_thread(ctx, request, thread_header)
            ):
                try:
                    async for item in self._read_response(live):
                        yield item

                    return
                except UnreadableResponseError as e:
                    # NOTE: Nothing has been yielded. A thread with raw events
                    # shows what the model sent.
                    await live.close()
                    discarded_usage = e.usage
                    logger.warning("%s Asking again on a new Codex session.", e)
                except BaseException:
                    await live.close()
                    raise

            live = self._new_live_thread()

            try:
                await self._start_thread(live, request, thread_header)

                async for item in self._read_response(live):
                    if not isinstance(item, AIMessageChunk):
                        item[0].discarded_usage = discarded_usage

                    yield item
            except BaseException:
                await live.close()
                raise

    def _take_live_thread(
        self,
        messages: list[Message],
        request: CodexRequest,
        thread_header: dict[str, Any],
    ) -> LiveThread | None:
        """The kept thread the request continues, ready to resume, if any."""
        if not self.settings.thread_reuse:
            return None

        found = find_chat_provider_state(messages, self.name)

        if found is None:
            return None

        index, state = found
        thread_id = state.data.get("thread_id")
        live = live_thread_pool.take(thread_id) if isinstance(thread_id, str) else None

        if live is None:
            return None

        end = request.item_ends[index]
        tail = request.items[end:]
        history_hash = _hash_history(thread_header, request.items[:end])

        if not (state.history_hash == live.history_hash == history_hash) or not tail:
            live.kill()
            return None

        if live.pending_call_ids:
            # NOTE: A paused turn takes only the results of its tool calls.
            call_ids = [item.get("call_id") for item in tail]

            if (
                request.instruction_item is not None
                or any(item.get("type") != "function_call_output" for item in tail)
                or sorted(map(str, call_ids)) != sorted(live.pending_call_ids)
            ):
                live.kill()
                return None

            live.outputs = {
                str(item["call_id"]): _to_tool_reply(item.get("output"))
                for item in tail
            }
        else:
            live.next_items = (
                [*tail, request.instruction_item] if request.instruction_item else tail
            )

        return live

    def _new_live_thread(self) -> LiveThread:
        directory = tempfile.TemporaryDirectory(prefix="kiarina-codex-app-server-")

        try:
            session = self.create_session(Path(directory.name))
        except BaseException:
            remove_directory(directory)
            raise

        return LiveThread(session=session, directory=directory)

    async def _start_forked_thread(
        self,
        ctx: ChatProviderContext,
        request: CodexRequest,
        thread_header: dict[str, Any],
    ) -> LiveThread | None:
        """A thread with a stable session id and its turn started, or `None` if Codex refuses."""
        live = self._new_live_thread()

        try:
            await self._initialize(live)
            await self._fork_thread(live, ctx, thread_header)
            await self._start_first_turn(live, request)
            return live
        except Exception:
            await live.close()
            logger.warning(
                "Could not start a Codex thread with a stable session id; starting "
                "one with a new id. Set stable_session to False to skip this.",
                exc_info=True,
            )
            return None
        except BaseException:
            await live.close()
            raise

    async def _fork_thread(
        self,
        live: LiveThread,
        ctx: ChatProviderContext,
        thread_header: dict[str, Any],
    ) -> None:
        source_path = write_source_thread(
            Path(live.directory.name),
            session_id=compute_session_id(ctx.run_context, thread_header),
            originator=_CLIENT_INFO["name"],
            thread_header=thread_header,
        )
        params: dict[str, Any] = {
            "threadId": "",
            "path": str(source_path),
            "cwd": live.directory.name,
            "ephemeral": True,
            "excludeTurns": True,
            "approvalPolicy": "never",
            "sandbox": "read-only",
            "baseInstructions": thread_header["instructions"],
            "model": thread_header["model"],
            "config": FORK_CONFIG,
        }

        if thread_header["tools"]:
            params["config"] = {**FORK_CONFIG, **SINGLE_RESPONSE_CONFIG}
            live.single_response = True

        thread = await live.session.request("thread/fork", params)
        live.thread_id = thread["thread"]["id"]
        live.forked = True

    async def _initialize(self, live: LiveThread) -> None:
        await live.session.start()
        await live.session.request(
            "initialize",
            {"clientInfo": _CLIENT_INFO, "capabilities": {"experimentalApi": True}},
        )
        await live.session.notify("initialized", None)

    async def _start_thread(
        self,
        live: LiveThread,
        request: CodexRequest,
        thread_header: dict[str, Any],
    ) -> None:
        await self._initialize(live)
        thread = await live.session.request(
            "thread/start",
            {
                "cwd": live.directory.name,
                "ephemeral": True,
                "approvalPolicy": "never",
                "sandbox": "read-only",
                "baseInstructions": thread_header["instructions"],
                "model": thread_header["model"],
                "dynamicTools": thread_header["tools"],
                "experimentalRawEvents": True,
            },
        )
        live.thread_id = thread["thread"]["id"]
        await self._start_first_turn(live, request)

    async def _start_first_turn(self, live: LiveThread, request: CodexRequest) -> None:
        if request.injected_items:
            await live.session.request(
                "thread/inject_items",
                {"threadId": live.thread_id, "items": request.injected_items},
            )

        await self._start_turn(live)

    async def _start_turn(self, live: LiveThread) -> None:
        params: dict[str, Any] = {"threadId": live.thread_id, "input": []}

        if self.settings.reasoning_effort:
            params["effort"] = self.settings.reasoning_effort

        turn = await live.session.request("turn/start", params)
        live.turn_id = turn["turn"]["id"]
        live.turn_completed = False
        live.held_requests = {}
        live.pending_call_ids = []

    async def _resume(
        self, live: LiveThread
    ) -> AsyncIterator[AIMessageChunk | tuple[CodexChatResult, LiveThread]]:
        if live.pending_call_ids:
            # NOTE: Answer the held requests. Codex asks for one tool call at a
            # time, so the rest are answered as they arrive.
            for call_id, request_id in list(live.held_requests.items()):
                if call_id in live.outputs:
                    await live.session.respond(request_id, live.outputs.pop(call_id))
                    del live.held_requests[call_id]

            live.pending_call_ids = []
        else:
            await self._wait_turn_completed(live)
            await live.session.request(
                "thread/inject_items",
                {"threadId": live.thread_id, "items": live.next_items},
            )
            live.next_items = []
            await self._start_turn(live)

        async for item in self._read_response(live):
            yield item

    async def _wait_turn_completed(self, live: LiveThread) -> None:
        while not live.turn_completed:
            event = await live.session.next_event()
            method = event["method"]
            params = event.get("params") or {}

            if method == "turn/completed" and _event_turn_id(params) == live.turn_id:
                live.turn_completed = True
            elif method == "account/rateLimits/updated":
                _merge_rate_limits(live, params.get("rateLimits"))
            elif method == "_closed":
                raise RuntimeError("codex app-server exited.")

    async def _read_response(
        self, live: LiveThread
    ) -> AsyncIterator[AIMessageChunk | tuple[CodexChatResult, LiveThread]]:
        """Read the turn's next model response, answering known tool calls."""
        if live.forked:
            async for chunk_or_result in self._read_forked_response(live):
                yield chunk_or_result

            return

        session = live.session
        items: list[dict[str, Any]] = []

        while True:
            event = await session.next_event()
            method = event["method"]
            params = event.get("params") or {}

            if "id" in event:
                # NOTE: A request from the server. A tool call is answered with
                # a known result, or held, which keeps Codex from going on.
                if method == "item/tool/call":
                    call_id = str(params.get("callId"))

                    if call_id in live.outputs:
                        await session.respond(event["id"], live.outputs.pop(call_id))
                    else:
                        live.held_requests[call_id] = event["id"]

                continue

            if _event_turn_id(params) not in (None, live.turn_id):
                continue

            if method == "item/agentMessage/delta":
                if delta := params.get("delta"):
                    yield AIMessageChunk(contents=[Content(text=delta)])

            elif method == "rawResponseItem/completed":
                item = params.get("item") or {}
                items.append(item)

                if item.get("type") == "function_call":
                    index = sum(i.get("type") == "function_call" for i in items)
                    yield _to_tool_call_chunk(item, index=index - 1)

            elif method == "rawResponse/completed":
                # NOTE: The model response is complete. Its tool calls wait for
                # results from the caller.
                result = from_raw_response_items(items, params.get("usage"))
                live.pending_call_ids = [tc.id for tc in result.ai_message.tool_calls]
                yield result, live
                return

            else:
                await self._handle_turn_event(live, method, params)

    async def _read_forked_response(
        self, live: LiveThread
    ) -> AsyncIterator[AIMessageChunk | tuple[CodexChatResult, LiveThread]]:
        """Read the turn's next model response from the events of a forked thread."""
        items: list[dict[str, Any]] = []
        tool_call_count = 0
        streamed = False

        while True:
            event = await live.session.next_event()
            method = event["method"]
            params = event.get("params") or {}

            if _event_turn_id(params) not in (None, live.turn_id):
                continue

            if item := to_raw_response_item(event):
                items.append(item)

                if item["type"] == "function_call":
                    yield _to_tool_call_chunk(item, index=tool_call_count)
                    tool_call_count += 1
                    # NOTE: Codex reports the usage only after the tool calls
                    # are answered. Interrupting the turn instead can lose it.
                    await live.session.respond(event["id"], _PLACEHOLDER_REPLY)

            elif method == "item/agentMessage/delta":
                if delta := params.get("delta"):
                    streamed = True
                    yield AIMessageChunk(contents=[Content(text=delta)])

            elif method == "thread/tokenUsage/updated":
                token_usage = params["tokenUsage"]
                total_tokens = token_usage["total"]["totalTokens"]

                # NOTE: A rate limit update repeats the previous usage.
                if total_tokens <= live.total_tokens:
                    continue

                live.total_tokens = total_tokens

                if not items and not streamed:
                    raise UnreadableResponseError(token_usage["last"])

                yield from_raw_response_items(items, token_usage["last"]), live
                return

            elif method == "error" and params.get("willRetry") and tool_call_count:
                # NOTE: The response broke off after its tool call. The retry
                # would show the model the placeholder as the result.
                logger.warning("Codex did not report the usage of a tool call.")
                yield from_raw_response_items(items, None), live
                return

            elif (
                method == "turn/completed"
                and items
                and not (params.get("turn") or {}).get("error")
            ):
                live.turn_completed = True
                yield from_raw_response_items(items, None), live
                return

            else:
                await self._handle_turn_event(live, method, params)

    async def _handle_turn_event(
        self, live: LiveThread, method: str, params: dict[str, Any]
    ) -> None:
        """Keep the rate limits, and raise when the turn ends without a response."""
        if method == "account/rateLimits/updated":
            _merge_rate_limits(live, params.get("rateLimits"))

        elif method == "error" and not params.get("willRetry"):
            await self._raise_turn_error(live, params.get("error") or {})

        elif method == "turn/completed":
            live.turn_completed = True
            await self._raise_turn_error(
                live,
                (params.get("turn") or {}).get("error")
                or {"message": "The turn ended without a response."},
            )

        elif method == "_closed":
            raise RuntimeError(
                f"codex app-server exited. stderr: {live.session.stderr_tail[-2000:]}"
            )

    async def _keep_thread(
        self,
        ctx: ChatProviderContext,
        request: CodexRequest,
        thread_header: dict[str, Any],
        live: LiveThread,
        ai_message: AIMessage,
    ) -> None:
        """Keep the thread for the next request, or close it."""
        if (
            not self.settings.thread_reuse
            or live.single_response
            or request.instruction_item is not None
        ):
            # NOTE: A forced tool choice stays in the thread as a developer
            # message, which a later turn should not see.
            await live.close()
            return

        ai_items = (await self._convert(ctx, [ai_message], None)).items
        live.history_hash = _hash_history(thread_header, [*request.items, *ai_items])
        ChatProviderState(
            name=self.name,
            history_hash=live.history_hash,
            data={"thread_id": live.thread_id},
        ).write_to(ai_message)
        live_thread_pool.put(
            live,
            idle_timeout=self.settings.thread_idle_timeout,
            max_count=self.settings.max_live_threads,
        )

    async def _raise_turn_error(self, live: LiveThread, error: dict[str, Any]) -> None:
        if error.get("codexErrorInfo") == "contextWindowExceeded":
            # NOTE: The error has no token count.
            raise TokenOverflowError(self.settings.context_window)

        message = f"Codex failed: {error.get('message') or error}"

        if limit_error := to_usage_limit_error(
            message, error, list(live.rate_limits.values())
        ):
            if limit_error.kind == "usage_limit" and limit_error.resets_at is None:
                await self._read_rate_limits(live)
                limit_error = (
                    to_usage_limit_error(
                        message, error, list(live.rate_limits.values())
                    )
                    or limit_error
                )

            raise limit_error

        raise RuntimeError(message)

    async def _read_rate_limits(self, live: LiveThread) -> None:
        """Ask for the account's rate limits, for when no update has named a used-up window."""
        with contextlib.suppress(Exception):
            async with asyncio.timeout(_RATE_LIMITS_READ_TIMEOUT):
                result = await live.session.request("account/rateLimits/read", None)

            _merge_rate_limits(live, result.get("rateLimits"))

            for snapshot in (result.get("rateLimitsByLimitId") or {}).values():
                _merge_rate_limits(live, snapshot)

    def _handle_result(
        self, ctx: ChatProviderContext, result: CodexChatResult
    ) -> AIMessage:
        if usages := [u for u in (result.discarded_usage, result.usage) if u]:
            ctx.add_cost_record(self._get_cost_record(usages))

        return result.ai_message

    def _get_cost_record(self, usages: list[dict[str, Any]]) -> CostRecord:
        """What the call would cost on the OpenAI API: the subscription is not billed per request."""
        microdollars = 0
        tokens = {
            "input_tokens": 0,
            "cached_input_tokens": 0,
            "cache_write_tokens": 0,
            "output_tokens": 0,
            "reasoning_output_tokens": 0,
        }

        for usage in usages:
            cached_input_tokens = usage.get("cachedInputTokens") or 0
            cache_write_tokens = usage.get("cacheWriteInputTokens") or 0
            input_tokens = (
                (usage.get("inputTokens") or 0)
                - cached_input_tokens
                - cache_write_tokens
            )
            output_tokens = usage.get("outputTokens") or 0

            microdollars += self.settings.compute_cost(
                input_tokens=input_tokens,
                cache_write_tokens=cache_write_tokens,
                cached_input_tokens=cached_input_tokens,
                output_tokens=output_tokens,
            )
            tokens["input_tokens"] += input_tokens
            tokens["cached_input_tokens"] += cached_input_tokens
            tokens["cache_write_tokens"] += cache_write_tokens
            tokens["output_tokens"] += output_tokens
            tokens["reasoning_output_tokens"] += usage.get("reasoningOutputTokens") or 0

        return CostRecord(
            microdollars=microdollars,
            kind="chat",
            source=self.name,
            metadata={"model_name": self.settings.model_name, **tokens},
        )


def _to_tool_call_chunk(item: dict[str, Any], *, index: int) -> AIMessageChunk:
    """A function call arrives whole."""
    arguments = item.get("arguments")

    return AIMessageChunk(
        contents=[Content(text="")],
        tool_call_chunks=[
            ToolCallChunk(
                id=item.get("call_id"),
                name=item.get("name"),
                args=arguments if isinstance(arguments, str) else "",
                index=index,
            )
        ],
    )


def _merge_rate_limits(live: LiveThread, snapshot: Any) -> None:
    """Updates are sparse: a missing value does not clear an earlier one."""
    if not isinstance(snapshot, dict):
        return

    known = live.rate_limits.setdefault(str(snapshot.get("limitId") or ""), {})
    known.update({k: v for k, v in snapshot.items() if v is not None})


def _hash_history(thread_header: dict[str, Any], items: list[dict[str, Any]]) -> str:
    return compute_history_hash({"thread": thread_header, "items": items})


def _event_turn_id(params: dict[str, Any]) -> str | None:
    turn_id = params.get("turnId") or (params.get("turn") or {}).get("id")
    return str(turn_id) if turn_id else None


def _to_tool_reply(output: Any) -> dict[str, Any]:
    """A `function_call_output` as the reply to a dynamic tool call request."""
    if isinstance(output, str):
        return {
            "contentItems": [{"type": "inputText", "text": output}],
            "success": True,
        }

    content_items: list[dict[str, Any]] = []

    for part in output or []:
        if part.get("type") == "input_text":
            content_items.append({"type": "inputText", "text": part.get("text", "")})
        elif part.get("type") == "input_image":
            content_items.append(
                {"type": "inputImage", "imageUrl": part.get("image_url", "")}
            )

    return {"contentItems": content_items, "success": True}
