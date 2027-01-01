# Chat Providers

How the `kiarina-agi-text` chat providers are built, and the vendor behavior they depend on.

## Layers

| Layer | Responsibility |
| --- | --- |
| `kiarina.agi.chat_provider` | `ChatProvider` contract, `BaseChatProvider` (request logging, with the call's cost), `ChatCapabilities`, and the errors `TokenOverflowError`, `MaxTokenError`, `SafetyError`, and `UsageLimitError` |
| `kiarina.agi.chat_content` | Provider-independent content conversion: file bundles, metadata XML, merging text files, moving media a tool message cannot include into a following human turn, `cache_control`, and the `<messages>` XML transcript for runtimes that take one prompt |
| `kiarina.agi.chat_provider_impl.<name>` | One target each: request and response conversion in `_operations`, and logging, cost, and error mapping in the provider model |

Providers call the vendor SDKs directly. There is no LangChain layer.

`codex` and `claude_code` are different: they run the Codex and Claude Code agents with the local subscription logins, as one-turn chat models. See [Subscription Runtimes](#subscription-runtimes-codex-claude_code).

## Adding or Changing a Provider

- Name a provider after what it calls (`openai`, `anthropic`, `google`, `codex`, `claude_code`), not after its SDK or protocol. A second interface to the same target becomes a setting of that provider, as `openai` switches the Chat Completions and Responses APIs with `endpoint_type`, and `google` the Gemini API and Vertex AI. A different host of another vendor's model gets its own provider (`anthropic_vertex`).
- Settings extend `ChatCapabilities` and use `env_prefix="KIARINA_AGI_CHAT_PROVIDER_IMPL_<NAME>_"`.
- Dependencies go in a `chat-provider-<name>` extra. See [Implementation Optional Dependencies](implementation-optional-dependencies.md).
- Register the factory in `ChatProviderSettings.presets`.
- The provider is also the `MediaConverter`, returning the vendor's content part for each media type, or `None` to send only the file metadata.
- Map the vendor's stop reasons to `SafetyError` and `MaxTokenError` (`SafetyError` takes an optional `category` and `request_id` when the vendor gives them), and parse the vendor's context overflow error text into `TokenOverflowError`.
- Raise `UsageLimitError` when the account hit a rate limit or a usage limit of its plan, with `kind`, `window`, and `resets_at` when the vendor gives them. Decide from structured fields (an error code, an event type), not from the message text, and leave a failure that nothing marks as a limit as it was: a caller waits on this error, so a false one stalls it. It extends `RuntimeError`, which `codex` and `claude_code` raised for a limit before. The API providers (`openai`, `anthropic`, `google`) do not map it yet; their SDKs' own rate limit errors pass through.
- Record cost from the vendor's usage with `ctx.add_cost_record()`, once per call. It keeps the record on the context, where `BaseChatProvider` puts it in the request log as `cost`, and adds it to the cost recorder. Do not add to `ctx.cost_recorder` directly: the call's request log would miss it. Check whether the vendor counts cached tokens inside the input token total.
- Streaming yields `AIMessageChunk` items, then the final `AIMessage`. Tool call chunks and the final tool calls must share ids.

## Provider State

A provider can keep state on the `AIMessage` it returns, to continue from it in a later request: a thread to resume, or reasoning to send back.

- It is a `ChatProviderState` in `message.metadata["chat_provider"]`: the provider name, `history_hash`, and provider-specific `data`. `Message.metadata` is a free dict in kiarina-agi-data, which knows nothing about chat providers; the key is only known here.
- `history_hash` is the hash of the history up to and including that message, and the provider uses the state only while it still matches, so edits to the history (file shrinking, summaries, retries) make the provider start fresh and correctness never depends on the state:
  - A thread (`codex`): `compute_history_hash` of the history in the form the provider sends it. `find_chat_provider_state` returns the last AI message's state, and the provider continues only if the hash matches its conversion of the new history up to that message.
  - Reasoning (`anthropic`, `openai`, `google`): `compute_message_hashes`, a chained hash over the messages (type, text, tool calls, tool result fields) with the model name, computed in one pass. `collect_message_states` returns every AI message whose state still matches. An edit drops the reasoning of the AI messages after it and keeps the ones before it. Reasoning sent with a history it was not written for could rely on facts the model can no longer see, and the 5.5 Claude models keep earlier turns' thinking in context, so a mismatch sends none; the APIs accept a turn without it.
- Metadata is never sent to a model. Code that displays message metadata should skip the `chat_provider` key, whose values can be large.
- Only the final `AIMessage` of a stream carries the state.

## Chat Proxy (`proxy`)

`kiarina.agi.chat_proxy` serves the chat models of the machine it runs on over HTTP, and the `proxy` chat provider calls them. Its use is a container or another machine that needs `codex` or `claude_code` without their subscription logins. Production switches the same chat model name to an API provider by configuration.

- The wire format carries kiarina's own types (`Message`, `ToolInfo`, `RunContext`, `CostRecord`), not an OpenAI-compatible API, so nothing is lost on the way:
  - Provider state in `metadata["chat_provider"]` comes back whole, so `codex` continues its thread on the proxy. Messages are serialized without `exclude_none`, which would drop `None` values in that free dict.
  - `SafetyError`, `MaxTokenError`, `TokenOverflowError`, and `UsageLimitError` are raised again on the caller with their fields.
  - Cost records are sent after the final message, and before an error, and go into the caller's recorder.
- Media files are read where the caller runs (`asset_uri`, or `uri_or_file_path` when it has none) and sent with their SHA-256. The proxy stores them in its own asset repository under `chat_proxy/<sha256>` in the cache area and points `asset_uri` there, so the XML the model sees, which names `uri_or_file_path`, does not change, and the URI is the same on every request, which keeps `codex` threads continuing.
- The contents go only once. The history repeats every image on every request, so before a request with files the provider sends their hashes to `POST /v1/files/missing`, and the chat request carries contents only for the hashes the proxy lacks; the rest go by hash alone. The provider keeps no memory of what the proxy has: the proxy's storage is the only record, so it can purge its copies at any time and the next request sends them again. A request without files skips the check. A file with `asset_hash` (the SHA-256 of the contents at `asset_uri`, which `FileInfo.with_asset()` sets with it) is read only when the proxy lacks it; a file without an asset is read on each request to hash it. If the proxy loses a file between the check and the chat request, the chat request gets `409` with the missing hashes and the provider raises `ChatProxyError` instead of retrying, since a retry would race the purge the same way. The proxy checks that sent contents match their hash. A file the proxy lacks and the caller cannot read becomes metadata only.
- A file the caller cannot read becomes metadata only on the proxy: its path names a file on the caller's machine, and the proxy must not read its own file at that path.
- Unlike other providers, the settings do not extend `ChatCapabilities`. The capabilities are those of the proxy's chat model, read with `GET /v1/chat-models/{name}` once per provider instance.
- The `kiarina-chat-proxy` command configures the app as `kiarina/kiarina-chat-proxy`, because the asset repository needs the app's directories.
- The `chat-proxy` extra is not in `all`, so apps that use chat models do not get FastAPI and Uvicorn.
- The proxy deletes the files in its app's user cache directory not used for `cache_ttl` seconds (one day by default), at startup and hourly. Both `/v1/files/missing` and `/v1/chat` touch the files they find (`AssetRepository.touch`), so a file checked is not expired before its chat request. Only a local asset repository is touched; with GCS, expire with a bucket lifecycle rule. The whole cache directory is swept, including the providers' converted media, so run the proxy as its own app (the command does). Files are stored per `RunContext` (the caller's app and agent), so the same image used by two agents is stored twice.
- Use it only for the subscription owner's own development. Requests from other users through someone's subscription are outside what the subscriptions allow.
- Checked on 2026-11-06 with `codex` (GPT-6.1 Sol) through the proxy: a tool call, its result, and an image question over three requests continued one thread, and with a 5.9K-token history the second and third requests read 5,760 tokens from the cache. `claude_code` answered one request. An image asked about over three requests went once (5.7 KB request, then 2.3 KB and 2.9 KB), and after the proxy's copy was deleted the next request got `409` and was sent again with the image. Checked again on 2026-11-07 with a new provider for each request: the check (`POST /v1/files/missing`) took 312 bytes, the first request sent the image (5.9 KB), and the second, with the caller's copy deleted, sent only the hash (2.4 KB) and was answered.

## Testing

- Unit tests use a fake client and SDK response objects built with `model_validate`. They must pass without API keys, because CI has none.
- Costly tests call the real API with the cheapest model of the provider. Keep them few and run them only when they check something new. For high-priced models, send one short request instead of running tests. See [Update Chat Model Presets](../runbooks/update-chat-model-presets.md).
- `codex` and `claude_code` tests use a fake `codex app-server` script and a fake `claude_agent_sdk.query`. To see what a runtime really sends without using the subscription, point it at a local capture server: `config_overrides` with a `model_providers` entry for Codex, and `env` with `ANTHROPIC_BASE_URL` and a dummy `ANTHROPIC_API_KEY` for Claude Code.
- A capture server accepts whatever it gets, so it cannot catch what the real API rejects. A 1-hour cache breakpoint after a 5-minute one passed the capture server and failed live with `400`.
- The chat proxy and the `proxy` provider are tested together in one process: the provider gets FastAPI's `TestClient` for the capabilities and an `httpx.AsyncClient` on `ASGITransport` for chats.
- A host without quota can be checked through a relay: give the SDK client an HTTP transport that forwards its requests to another endpoint. `test_relay_to_anthropic_api` relays Vertex AI requests to the Anthropic API.

## Vendor Notes

Checked on 2026-10-08. Recheck when a request fails in a way these notes do not explain.

### OpenAI (`openai`)

- Responses API requests use `store=False`, so reasoning is kept only by asking for `include=["reasoning.encrypted_content"]`. The encrypted reasoning items are kept as provider state and sent back before their message's items (`carry_reasoning`). A model that does not reason on a request, such as GPT-6 Luna on an easy tool call, returns none.
- Chat Completions serves OpenAI-compatible local servers such as kiapi. `extra_body` passes server-specific options.
- A single message string is limited to 10,485,760 characters, which a huge prompt hits before the token limit.
- GPT-6 Astra rejects a custom `temperature`. Set `temperature` to `None` to omit it (the GPT-6.2 Astra preset omits it too).
- GPT-6 Astra and GPT-6.1 Sol call tools only through the Responses API, so the GPT-6 presets use it. GPT-6.2 was checked only through it.

### Anthropic (`anthropic`, `anthropic_vertex`)

- API version `2026-10-21` (anthropic SDK 2) rejects `temperature`, `top_p`, and `top_k` with `400`, even at their defaults, so the providers have no sampling settings.
- `usage.input_tokens` excludes cache reads and cache writes. Cache writes are split into 5-minute and 1-hour TTLs.
- Claude Haiku 5.5 prices a request whose prompt (uncached input, cache writes, and cache reads) is over 100K tokens at 5x, for all of the request. `extended_cost_threshold_tokens` and the two `extended_*_cost_multiplier` settings record it, as the OpenAI provider's settings of the same names do. They are separate from `context_1m_*`, which also sends the 1M-context beta header of earlier models.
- A refusal is `stop_reason: "refusal"`. `model_context_window_exceeded` stops the output like `max_tokens`.
- Claude Sonnet 5.5 and 5.6, Opus 5.5 and 5.6, Fable 5.1, and Fable 5.2 reject `tool_choice` of type `any` or `tool`, and nothing replaces it. The provider sends `auto` and asks for a tool call in the last user turn.
- With `auto`, a tool call's input is not held to the schema: Opus 5.5 once named the only field of a structured output model `parameter` instead of `text` (1 of 4 calls, 2026-12-21). When a call is asked for (`any` or a tool's name) of these models, the provider sends the tools with `strict: true` and the schema in the strict form (the SDK's `transform_schema`, which closes objects and moves unsupported constraints such as `maxLength` into the description). A strict request rejected with `400` before any output is sent once more without `strict`. Turns that do not ask for a call, and models that accept forced choice, are sent without `strict`. `anthropic_vertex` inherits the request building and the run path, so it behaves the same.
- Thinking blocks (`thinking`, `redacted_thinking`) are kept as provider state and sent back unchanged at the start of their turn. The 5.5 models think adaptively, with `display: "omitted"` by default: a block has an empty `thinking` field and a signature that carries the encrypted thinking. On an easy request the model may not think, and no block comes back. Modified blocks are rejected with `400`.
- Claude Opus 5.6, Sonnet 5.6, and Fable 5.2 also reject a thinking block with `400` ("bound to a different conversation") when `system`, `tools`, or an earlier message changed after it was written. The history hash covers the messages only, and the request that asks for a tool call adds an instruction to the last user turn (and strict tools) that the next request does not have. When thinking blocks are sent to these models, the provider sets `thinking.block_binding.prefix_mismatch_behavior` to `drop_block` (beta `thinking-binding-controls-2026-08-01`), so the API drops the blocks that no longer match. Checked with Sonnet 5.6 (2026-12-22): a turn after `tool_choice` `any` got the `400` without it and an answer with it. Not checked on Vertex AI.
- Output that never matches a strict schema ends with `stop_reason` `schema_enforcement_failed` on Opus 5.6 and Sonnet 5.6, and may hold a cut-off tool call. The provider raises `RuntimeError` and returns no message.
- The SDK uses `httpx2`. A custom `http_client` must be an `httpx2` client.
- Token counting never retries, because a failed count only skips the overflow check.

### Claude on Vertex AI (`anthropic_vertex`)

- `AsyncAnthropicVertex` needs the project when the client is created. The provider takes it from the Google settings, the credentials, or the default credentials (`GOOGLE_CLOUD_PROJECT`).
- The Claude 5 series is served from `global`, `us`, and `eu`, not `us-east5`.
- Each model is enabled in the console with an access request form and a Cloud Marketplace agreement. Fable models also need the Advanced AI Safety Addendum.
- A new project has a Claude quota of 0 and cannot request an increase until it has usage history.

### Gemini (`google`)

- Gemini 3 rejects replayed function calls without a `thought_signature` (`400 INVALID_ARGUMENT`). The signatures on function call parts (by tool call id) and on the text are kept as provider state and put back on their parts. A first function call of a model turn in the active loop with no kept signature carries `skip_thought_signature_validator` instead. The value is assigned after the `Part` is built, so it is sent as a string.
- Function calls and function responses carry the tool call id, because Gemini matches them by id and name.
- Function calls arrive whole in one stream chunk. Usage in a stream is cumulative, so the last chunk holds the total.
- Thought tokens are billed as output.
- `temperature` is deprecated for Gemini 3 and ignored.
- google-genai 3 defaults the Gemini Developer API to `v1`, which lacks some model aliases and preview features. The Google providers pin it to `v1beta` through `GoogleSettings.gemini_api_version`. Vertex AI keeps the SDK default (`v1beta1`).

### Subscription Runtimes (`codex`, `claude_code`)

Checked with Codex 0.160.1 and Claude Agent SDK 0.2.164 (Claude Code 2.1.292). The experiments, captures, and measurements are in the [agent-runtimes-as-llm-api lab](https://github.com/kiarina/labs/tree/main/2026/10/07/agent-runtimes-as-llm-api).

- Each request starts a new process and session, which adds a few seconds, except when `codex` continues a kept thread (below).
- `codex` runs, in order, `codex_bin` of its settings, the Codex bundled in `openai-codex-cli-bin` when that is installed, and `codex` on `PATH` (`find_codex_bin`). `codex_cli_bin` is imported only there, so the provider loads without the package, and an app can ship without the bundled Codex (about 400 MB) and use the one on the machine. The bundled one comes before `PATH` so that installing Codex on a machine does not change what an existing setup runs. The provider does not check the version: the caller reads `CodexChatProvider.codex_bin` and decides. The tests and the presets are checked with the bundled one only.
- Claude Code gets the conversation as `<messages>` XML (`to_transcript`), one content block per message, with how to read it in the system prompt. Codex gets it as raw Responses API items through `thread/inject_items`, as the API would, and the turn starts with no input.
- The runtime's own tools, instructions, settings, and MCP servers are turned off, so the model sees only the caller's instructions, tools, and transcript. Claude Code still adds one line naming the SDK and a short environment section.
- The run must stop after the first model turn without running the tools and without a second model request:
  - Claude Code runs with `max_turns=1`. It calls the tool handlers before it stops, so they return a placeholder. Stopping the stream at `message_stop` does not work: Claude Code sends the interrupted tool results to the model. A PreToolUse hook returning `defer` stops it too, but reports only one tool call. The SDK raises `ResultError` after the `error_max_turns` result, which is expected.
  - Claude Code sends each tool use of a turn as its own assistant message, and starts the first handler before the second arrives.
  - Codex requests one tool call at a time and waits for each reply. The provider holds the request instead of running the tool. With `experimentalRawEvents`, every response item arrives as `rawResponseItem/completed` before any tool runs, and `rawResponse/completed` ends the response with its usage. The provider stops there, and closes or keeps the process.
  - Codex sends app tools with `parallel_tool_calls: false`. `supports_parallel_tool_calls` is an MCP server setting and does not change it.
- New Codex models call tools only from inside a JavaScript cell (`tool_mode: code_mode_only` in `~/.codex/models_cache.json`). Neither features nor `thread/start` config change it. The provider copies the model entry with the tool mode cleared into its own `model_catalog_json`. Codex updates can change these fields.
- `~/.codex/models_cache.json` holds the list of whichever Codex fetched it last, and an older Codex running on the same machine (the desktop app, Homebrew's) drops newer models from it (2026-11-18: Codex 0.163 had no GPT-6.2). When the cache lacks the model, the provider takes the entry from `codex debug models` of the Codex it runs.
- Codex config (`features.*`, `model_catalog_json`) takes effect only as `--config` when the process starts. `baseInstructions` is sent as a developer message.
- The Claude Agent SDK passes the parent environment to Claude Code. An inherited `ANTHROPIC_API_KEY` would bill the API, and a host Claude Code session's `CLAUDE_CODE_*` variables would lend its login, so the provider sets them to empty strings, which Claude Code treats as unset. `--name` stops Claude Code from sending the whole prompt again to name the session.
- Prompt caching, measured with two requests that share a 5K-token history:
  - Claude caches block by block, so a transcript in one text block never matches the next request (773 of about 5,100 input tokens read from the cache). With one block per message and a breakpoint on the last one, the second request read 4,508 tokens and wrote 588.
  - Claude Code adds three breakpoints (two in the system prompt, one on the environment section it appends after the user turn), so the provider's is the fourth and last the API allows. Claude Code's use the 1-hour TTL, and a 5-minute breakpoint may not come before a 1-hour one (`400`), so the provider's uses 1 hour too.
  - A cache entry is written only at a breakpoint, and the next request looks back at most 20 blocks from its own. A caller that ends every request with text for that request only (a state note, a reminder) must therefore put the breakpoint before that text: set `cache_control` on the content before it. The provider uses the last content that has one, and the end of the conversation when none has. `HistorySection` marks the last human or tool message, so such text must not be part of what it marks. Text, each tool call, each tool result, and each media file count as one block. Any change earlier in the conversation, such as a file body that `HistorySection` moves to its latest mention or refreshes, rewrites everything after it once. The request after one that added an image writes that image again; the cause is not known. With the breakpoint after a changing tail, a Spirits Garden agent wrote 25K to 73K tokens again on almost every request (2026-12-26). To find a miss, list `cached_input_tokens` and `cache_write_tokens` per request: reads that stay at one value while writes grow mean the breakpoint is never matched.
  - Codex reads the cache across threads only when they share a session id (the `session-id` header and `prompt_cache_key`). A started thread gets a new one, and read nothing at 3K and 12K tokens, with the history in one message or as items. Within one thread a resumed turn read 11,520 of 11,697 tokens at 12K, and nothing at 3.3K. Codex reports no cache writes either way.
- `codex` keeps the process and thread after a response (`thread_reuse`), and records the thread id and the history hash as `ChatProviderState` on the returned message. When the next request extends that history, a paused turn gets the tool results as replies to its held requests, and a completed turn gets the new messages injected and a new turn. Anything else, including an edited history, a forced tool choice, or a dead process, starts a new thread. Kept threads live in a per-process pool (`thread_idle_timeout`, `max_live_threads`) and end with the program, because their stdin closes. Through the provider with a 12K history, the resumed request read 11,392 tokens from the cache and took 2.5 seconds instead of 4.2. With `stable_session` (the default), only threads without tools are kept (below).
- `codex` gives new threads a stable session id (`stable_session`), for callers that end each request with text for that request only, whose requests never extend the last one. Checked with Codex 0.179.0 and 0.180.0 on a local API, and 0.180.0 live (2027-01-01).
  - `thread/start` has no parameter for the session id, and a `session-id` header in the config loses to Codex's own. Only an ephemeral `thread/fork` takes over the session id of its source. The provider writes a source thread file with only its header line into the process's temporary directory, and forks it by `path`, which Codex marks unstable. The conversation is injected as before.
  - The id is computed from `organization_id`, `user_id`, and `agent_id` of the `RunContext` and the thread header (model, effort, instructions, tools), through a hash, so none of them can be read from it (`compute_session_id`). A caller cannot set it.
  - The source header needs `multi_agent_version: disabled`, or Codex adds its sub-agent tools. The fork needs `features.reasoning_effort_override` off, or Codex 0.180.0 ends the input with a `configuration_update` item that repeats the effort, which a started thread does not have (in 0.179.0 a started thread has it too). `test_codex_chat_provider_with_codex.py` runs the bundled Codex against a local API and compares the whole request of both forms.
  - In `thread/fork`'s `config`, write features as dotted keys. A nested `features` table replaces the ones given when the process started, and brings Codex's own tools back.
  - A fork has no `experimentalRawEvents`, so the answer is built from `item/completed`, `item/tool/call`, and `thread/tokenUsage/updated`. Codex sends the usage only after the tool calls are answered, and a tool call arrives before the response is complete. Interrupting the turn at the tool call loses the usage (an API that sends everything at once hides this). The provider answers the call with a placeholder and limits the turn to one response with `features.rollout_budget`, which Codex checks before the next request. The budget's reminders are off, so the model sees nothing of it.
  - Because of that, a forked thread with tools ends after each response and is not kept: a correct cost record matters more than the kept thread. Without tools there is no budget, and the thread is kept as above.
  - Codex sends no event for a call to an unknown tool or with broken arguments, and answers it itself. The provider then asks again on a started thread, which shows the call, and records the cost of both requests.
  - When a fork cannot start, the provider logs a warning and starts a thread as before. Once the turn has started, a failure is raised as it is, never asked again.
  - Measured live with GPT-6.2 Sol, an 11K-token history, and one conversation per row. Each row leaves out its first request, which read nothing:

    | Requests | Form | Read from the cache | Seconds per request |
    | --- | --- | --- | --- |
    | Text for that request only at the end, with a tool call and its result | `stable_session` | 95–97% | 2.5–3.8 |
    | Only extending the last one, with a tool call and its result | `stable_session` | over 99% | 2.8–3.2 |
    | The same | `stable_session=False` (kept thread) | over 99% | 1.0–1.4 |
    | Only extending the last one, no tools | `stable_session` (kept thread) | over 99% | 1.3–1.6 |

  - So a caller that has tools and only extends its history gets the same cache but waits longer, and can set `stable_session=False`. Starting the process and forking take only about 0.1 seconds of it.
- A kept thread that cannot continue is killed without waiting, because the event loop may not be usable then. Its temporary directory is the working directory of the process, and Windows does not remove that until the process has exited (`WinError 32`, 6 to 10 ms after the kill with a stand-in process). `remove_directory` therefore retries in a background thread and never raises: cleanup must not fail a request. Do not call `TemporaryDirectory.cleanup()` directly here.
- On the live server, Codex's tool call request (`item/tool/call`) arrives before `rawResponse/completed`. Injected items are echoed with `turnId: "auto-compact-0"`, and `turn/completed` carries its turn id in `turn.id`.
- A call records what it would cost on the API as its cost, though the subscription is not billed per request: the cost logic then runs as it would in production, where the same chat model name goes to an API provider. Codex prices its tokens with the OpenAI API pricing in its settings (`OpenAITokenPricing`, shared with the `openai` provider; the `codex-*` presets carry each model's pricing). Claude Code reports the cost itself (`total_cost_usd`). Codex's `inputTokens` includes cached tokens.
- The subscription context window can be smaller than the API's. Codex's model list gives GPT-6.2 Sol and GPT-6.1 Terra 500K, and the other GPT-6 models 272K. Claude Code takes more than 200K without the `[1m]` suffix (a 305K-token prompt with `claude-opus-5-5`, 2026-10-30), so the `claude-code-*` presets use the API's 1M window.
- `run_prompt` estimates a prompt before sending it and stops at `token_count_limit` × `token_scale_factor`. A prompt that cannot be resized raises `TokenOverflowError` with the estimate and no `limit`, so the vendor never saw it. With a `limit`, the vendor refused it.
- A block by the model's safeguards (seen with Claude Opus 5.5) is not a `refusal` stop reason. Claude Code ends with an error result whose text says the safeguards flagged the message, with a `Details` line such as `[reasoning_extraction]` and a `Request ID`. The provider raises `SafetyError` with the full text, `category` (the Details value), and `request_id`, matching on "safeguards flagged" or the AUP link, because no structured field marks it. Every request sends the whole history, so the same history fails again; the provider does not retry.
- A limit of the subscription raises `UsageLimitError`. Read from the runtimes' types (the `codex app-server` schema of Codex 0.170.0, `claude_agent_sdk` 0.2.184), with made-up events in the tests: no limit was hit on purpose, so the order and presence of these events on a real limit is not checked.
  - Codex: a turn error (the `error` notification, or `turn.error` of `turn/completed`) carries `codexErrorInfo`: `usageLimitExceeded` (`kind="usage_limit"`) or `rateLimitExceeded` (`kind="rate_limit"`). The error has a message ("... Try again at ...") but no reset time. The provider keeps the `account/rateLimits/updated` snapshots the process sends (sparse: a missing value does not clear an earlier one) and takes `resets_at` and `window` from the window with `usedPercent` at 100 that resets last (`windowDurationMins` 300 is `five_hour`, 10080 is `seven_day`). When no snapshot names one, it asks once with `account/rateLimits/read`. Depleted credits have no window, so `resets_at` stays `None`. A continued thread that hits a limit does not retry on a new thread.
  - Claude Code: an error result counts as a limit when an assistant message has `error == "rate_limit"`, the result has `api_error_status == 429`, or the last `rate_limit_event` is `rejected` with no overage allowed. A `rejected` event gives `kind="usage_limit"`, `window` (`rate_limit_type`: `five_hour`, `seven_day`, `seven_day_opus`, `seven_day_sonnet`, `overage`), and `resets_at`; without one, `kind` is `None`. The result text ("You've hit your session limit · resets 3pm" and its variants) is not read: it changes between versions and has no date.
  - Neither runtime marks anything else as a limit, so an overloaded server (`serverOverloaded`, `529`) stays a `RuntimeError`.
- `claude_code` sends the conversation as XML text in one user turn, so there is nowhere to send thinking blocks back; it keeps no reasoning state.
- `claude_code` starts a new session for every request, on purpose. The Claude Agent SDK could keep one (`ClaudeSDKClient`), with tool handlers held like Codex's requests, but Anthropic caches by content across sessions, so the cache already works; keeping it would save only the startup seconds, against the cost of a session pool and unverified handler timeouts.
- Claude tends to point out contradictions in the transcript, including its own earlier messages, even when not asked.
- Claude Haiku 4.5 copies the transcript's tags into its replies: replayed from a real conversation, 2 of 3 replies ended with `</ai_message>` or `</message>` (Claude Opus 5.5: none of 6). The format instructions tell it not to write them, but that is not enough for Haiku: with them, 2 of 5 replies still ended with a tag (`</ai_message>`, and `</final_message>`, which the transcript does not have).
- `extra_instruction` adds a caller's text after the request to respond, at the end of the user turn, where the model reads it last. With "Reply in plain text. Do not end your reply with a closing tag such as </ai_message>." there, Haiku 4.5 wrote no tag in 5 replies, at the same point. Claude Haiku 5.5 wrote none in 5 replies without it. It is empty by default; set it per model with the specifier (`claude-code-haiku-5-5?extra_instruction=(...)`, brackets keep `&` and `=` in the text).
- These runtimes are for the user's own login. Whether they may serve other people under a subscription depends on each vendor's terms, which keep changing.
