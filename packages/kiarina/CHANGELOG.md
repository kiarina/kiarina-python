# Changelog

All notable changes to the kiarina meta-package will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.51.0] - 2027-01-02

### Added
- **kiarina-agi-text**: The `codex` chat provider reads the prompt cache across requests that do not extend the last one, such as those that end with text for that request only (`stable_session`, on by default). With tools, it no longer keeps the thread between requests, so an agent that only extends its history waits longer for each response; set `stable_session` to `False` for it.

### Changed
- **kiarina-agi-text**: The `codex-gpt-6.2-sol` preset takes up to 800K input tokens, up from 440K, and the `codex` chat provider turns off Codex's auto-compaction, so Codex never summarizes the conversation.
- **kiarina-agi-text**: The `claude-code-opus-5-6` preset takes up to 900K input tokens, up from 872K, and the `claude_code` chat provider always sends the whole conversation: Claude Code's auto-compaction and its own limit on the prompt length are off.

### Fixed
- **kiarina-agi-text**: The `claude_code` chat provider raises `TokenOverflowError` when Claude Code refuses a long prompt without a token count, instead of `RuntimeError`.

## [2.50.2] - 2026-12-27

### Fixed
- **kiarina-agi-text**: The `claude_code` chat provider puts its cache breakpoint on the last content that has `cache_control`, instead of always at the end of the conversation. A caller that ends each request with text for that request only can mark the content before it and read the rest from the cache.

## [2.50.1] - 2026-12-24

### Fixed
- **kiarina-agi-text**: The `codex` chat provider no longer fails with `PermissionError` (`WinError 32`) on Windows when it stops a kept thread.

## [2.50.0] - 2026-12-22

### Added
- **kiarina-agi-text**: Add the `gemini-4-neon` and `gemini-helium` chat model presets, and the `gemini-neon` alias.

### Changed
- **kiarina-agi-text**: The `claude-opus`, `claude-sonnet`, `vclaude-*`, `claude-code-*`, `anthropic`, and `claude_code` aliases point to Claude Opus 5.6 and Sonnet 5.6, and `gpt-astra` and `codex-gpt-astra` to GPT-6.3 Astra. Claude Opus 5.6 needs 30-day data retention. Claude Sonnet 5.6 defaults to `medium` effort (Sonnet 5.5: `high`).
- **kiarina-agi-text**: The `google` chat provider defaults to `gemini-4-carbon`, and `claude_code` to `claude-sonnet-5-6`.
- **kiarina-agi-text**: Raise the floors of the bundled CLIs: `claude-agent-sdk>=0.2.201` and `openai-codex-cli-bin>=0.179.0`.

### Changed (BREAKING)
- **kiarina-agi-text**: Replace chat model presets with their successors: `claude-opus-5-5` and `claude-sonnet-5-5` (and their `vclaude-*` and `claude-code-*` presets) with `claude-opus-5-6` and `claude-sonnet-5-6`, `gpt-6.2-astra` and `codex-gpt-6.2-astra` with `gpt-6.3-astra` and `codex-gpt-6.3-astra`, and `gemini-4-argon` with `gemini-4-carbon`. The `gemini-argon` alias is now `gemini-carbon`. Use the new names, or the aliases of the model lines.

### Fixed
- **kiarina-agi-text**: The `anthropic` and `anthropic_vertex` chat providers no longer fail with `400` ("bound to a different conversation") on Claude Opus 5.6, Sonnet 5.6, and Fable 5.2 when the tools or the tool choice instruction differ from the request that wrote an earlier thinking block. The API drops such blocks (`prefix_mismatch_behavior: "drop_block"`).
- **kiarina-agi-text**: The `anthropic` and `anthropic_vertex` chat providers raise `RuntimeError` for the `schema_enforcement_failed` stop reason, instead of returning a tool call that may be cut off.
- **kiarina-agi-text**: Claude Sonnet cache reads are priced at $0.10 per million tokens. The Sonnet 5.5 presets recorded $0.20.

## [2.49.0] - 2026-12-21

### Changed
- **kiarina-agi-text**: The `anthropic` and `anthropic_vertex` chat providers send tools with `strict: true` when a tool call is asked for (`tool_choice` `any` or a tool's name) of a model that rejects forced tool choice (Claude Opus 5.5, Sonnet 5.5, Fable 5.1/5.2). The call's input is then held to the schema; before, Opus 5.5 could return a structured output under a wrong field name. The schema is sent in the strict form (`anthropic.transform_schema`). If the API rejects the strict request with a `400` before any output, it is sent once more without `strict`. Other requests are unchanged. `AnthropicChatProvider.create_request` takes `strict_tools` (default `True`) to build the request without it.

## [2.48.0] - 2026-12-12

### Removed
- **kiarina-lib-falkordb**: Package removed from monorepo and from PyPI. Nothing in the project used it, and its asynchronous client with `use_retry` broke on redis 8.2 ([FalkorDB/falkordb-py#299](https://github.com/FalkorDB/falkordb-py/issues/299)). The `kiarina` meta-package no longer depends on it.

### Changed
- **kiarina-agi-text**: The `openai` text embedding provider's space id ends with `:max_tokens=<max_token_count>` (`openai-text:model=text-embedding-3-small:dim=1536:norm=l2:max_tokens=8192`). Texts longer than `max_token_count` are split, so the limit changes their vectors and belongs to the space. Embeddings stored with the old id no longer match the provider's space: embed them again.

## [2.47.0] - 2026-11-29

### Added
- **kiarina-agi-text**: `UsageLimitError` (`kiarina.agi.chat_provider`), raised when the account behind a provider hit a rate limit or a usage limit of its plan. It carries `kind` (`rate_limit` or `usage_limit`), `window` (such as `five_hour`), and `resets_at`, each `None` when the vendor did not report it. It extends `RuntimeError`.
- **kiarina-agi-text**: The chat proxy carries `UsageLimitError` to the caller with its fields (`ChatProxyErrorInfo` kind `usage_limit`). Update the proxy and its callers together. The `mock` chat provider raises it for `{"type": "usage_limit_error"}`.
- **kiarina-agi-text**: `CodexChatProvider.codex_bin`, the path of the Codex the provider runs, so a caller can check it (for example with `--version`).

### Changed
- **kiarina-agi-text**: The `codex` and `claude_code` chat providers raise `UsageLimitError` instead of a plain `RuntimeError` when the subscription's limit is reached, with the same message. Codex is detected by `codexErrorInfo` (`usageLimitExceeded`, `rateLimitExceeded`) and takes the reset time from the account's rate limit snapshots; Claude Code by the assistant message's `rate_limit` error, a `429` result, or a rejected rate limit event. A `codex` thread that hits a limit no longer retries on a new thread.
- **kiarina-agi-text**: The `codex` chat provider works without `openai-codex-cli-bin`. It runs, in order, `codex_bin` of its settings, the bundled Codex when the package is installed, and `codex` on `PATH`; before, it could not be imported without the package. With the package installed, it runs the same Codex as before. The `chat-provider-codex` and `all` extras still install the bundled Codex; leave them out to use the one on the machine. When no Codex is found, creating a session raises `FileNotFoundError` that names the three ways to provide one.

### Changed (BREAKING)
- **kiarina-agi-data**: `MemoryGraph.find_adjacent_ids()` now filters the returned nodes by `memory_type`. Multi-hop searches can reach matches through intermediate nodes of other types.
- **kiarina-agi-data**: `MemoryGraph.search_ids()` now returns `MemorySearchHit` objects containing the memory ID and its cosine similarity score. Use `hit.id` where an ID is needed.

## [2.46.1] - 2026-11-18

### Changed
- **kiarina-agi-text**: Require the bundled Codex `openai-codex-cli-bin>=0.170.0` and Claude Code `claude-agent-sdk>=0.2.184`. Codex 0.163.0 listed GPT-6.2 Sol, but the server refused it with `model_not_found` for a ChatGPT account.

## [2.46.0] - 2026-11-18

### Added
- **kiarina-agi-text**: Add one chat model alias per model line that points to its latest preset: `gpt-astra`, `gpt-sol`, `gpt-terra`, `gpt-luna`, `claude-fable`, `claude-opus`, `claude-sonnet`, `claude-haiku`, the same four with `vclaude-`, `gemini-argon`, `gemini-flash`, `gemini-flash-lite`, `codex-gpt-astra`, `codex-gpt-sol`, `codex-gpt-terra`, `codex-gpt-luna`, and `claude-code-fable`, `claude-code-opus`, `claude-code-sonnet`, `claude-code-haiku`.

### Changed
- **kiarina-agi-text**: Update the chat model presets to GPT-6.2 Astra and Sol (`gpt-6.2-astra`, `gpt-6.2-sol`, `codex-gpt-6.2-astra`, `codex-gpt-6.2-sol`) and Claude Fable 5.2 (`claude-fable-5-2`, `vclaude-fable-5-2`, `claude-code-fable-5-2`), and remove the GPT-6 Astra, GPT-6.1 Sol, and Fable 5.1 presets. The `llm`, `vlm`, `openai`, and `codex` aliases and the `openai` and `codex` provider defaults move to GPT-6.2 Sol.
- **kiarina-agi-text**: The `codex` chat provider takes a model missing from `~/.codex/models_cache.json` from `codex debug models` of the Codex it runs, since an older Codex on the same machine can leave newer models out of the cache.

### Fixed
- **kiarina-agi-text**: The `anthropic` chat provider does not force a tool choice on Claude Fable 5.2, which rejects it.

## [2.45.0] - 2026-11-17

### Added
- **kiarina-agi-base**: `kiarina.agi.clock` gives one process-wide clock. `get_clock()` returns the system clock until `set_clock()` sets another (a simulated time); `set_clock(None)` goes back to the system clock.

### Changed
- **kiarina-agi-data**: `MemoryGraph` reads the time from `get_clock()` when it connects, forgets and finds adjacent memories, so decaying connections follow a replaced clock. It needs the `kiarina-agi-base` with `kiarina.agi.clock`.

## [2.44.0] - 2026-11-16

### Changed
- **kiarina-agi-text**: The `codex` and `claude_code` chat providers record what a call would cost on the API as its cost (`microdollars`), so the cost logic runs as it would with an API provider. Codex prices its tokens with the new `OpenAITokenPricing`, shared with the `openai` provider.

## [2.43.0] - 2026-11-16

### Added
- **kiarina-agi-text**: `ChatProviderContext.cost_record` and `add_cost_record()` keep the cost of one chat provider call. The request log of the call carries it as `cost` (`microdollars` and the token counts).

## [2.42.0] - 2026-11-09

### Changed (BREAKING)
- **kiarina-agi-text**: Require anthropic 2 (`anthropic>=2.6.0,<3`), which sends API version `2026-10-21`. The `anthropic` and `anthropic_vertex` chat providers drop the `temperature` setting, which that API version rejects with `400`; a configured value is ignored.

### Changed
- **kiarina-agi-text**, **kiarina-agi-audio**, **kiarina-agi-image**, **kiarina-agi-video**: Require google-genai 3 (`google-genai>=3.0.0,<4`). The Google providers keep the Gemini Developer API on `v1beta`.
- **kiarina-lib-google**: Add `get_genai_http_options()` and `GoogleSettings.gemini_api_version` (`v1beta` by default), which pin the Gemini Developer API version of Google Gen AI clients. Vertex AI clients keep the SDK default.

## [2.41.0] - 2026-11-07

### Added
- **kiarina-agi-file**: `AssetRepository.touch()` marks an asset as just used. `local` sets the file's modification time to now; other stores do nothing. `LocalRepository.touch()` does the same for a file.
- **kiarina-agi-text**: The chat proxy deletes the files in its cache not used for `cache_ttl` seconds (one day by default; `0` keeps them), at startup and hourly. The files it uses are touched. `expire_chat_proxy_cache()` does one sweep.

## [2.40.0] - 2026-11-07

### Changed (BREAKING)
- **kiarina-agi-image**: `opencv-python` is no longer a required dependency. It moves to the extras of the implementations that use it (`image-detection-provider-dfine`, `image-detection-provider-yunet`, `image-embedding-provider-qwen3-vl`, `image-embedding-provider-sface`, `image-embedding-provider-siglip2`, `image-segmentation-provider-birefnet`, `all`). `crop_align_faces` points to `image-embedding-provider-sface`.

### Changed
- **kiarina-lib-google**: Depend on `google-auth` directly instead of `google-api-python-client`, which nothing used. A project that imports `googleapiclient` must depend on `google-api-python-client` itself.

### Removed (BREAKING)
- **kiarina-agi-tool**: Remove `kiarina.agi.langchain_tool` (`LangChainTool`), which nothing used. `langchain` is no longer a dependency.

## [2.39.0] - 2026-11-07

### Changed
- **kiarina-agi-text**: The `proxy` chat provider asks the chat proxy which file hashes it lacks (`POST /v1/files/missing`, new) before a request with files, and sends contents only for those. It no longer remembers the hashes it sent, so the proxy can purge its copies at any time; a `409` from the chat request raises `ChatProxyError` instead of resending. Update the chat proxy with the provider: an older proxy has no `/v1/files/missing`.

## [2.38.0] - 2026-11-06

### Changed (BREAKING)
- **kiarina-agi-data**: Add `FileInfo.asset_hash`, the SHA-256 (hex) of the contents at `asset_uri`, and `with_asset(asset_uri, asset_hash)`. The two are set together or not at all: a FileInfo with only `asset_uri` no longer validates. `file_hash` stays the original file's hash, which differs from `asset_hash` for a resized image or a page range.
- **kiarina-agi-runner**: Set `asset_hash` with `asset_uri` when the agent prepares a file.
- **kiarina-agi-text**: The `proxy` chat provider sends a file whose `asset_hash` the chat proxy has by that hash without reading it, and the chat proxy sets `asset_hash` with the `asset_uri` it gives a file.

## [2.37.0] - 2026-11-06

### Fixed
- **kiarina-agi-runner**: Validate `generate_model` tool arguments as JSON so strict tuple and date fields accept their JSON representations; retain first-tool-call selection.

### Added
- **kiarina-agi-text**: Add the chat proxy (`kiarina.agi.chat_proxy`, `chat-proxy` extra, `kiarina-chat-proxy` command), an HTTP server that runs requests on its own chat models, and the `proxy` chat provider (`chat-provider-proxy` extra) that calls it. Messages, provider state, tool infos, cost records, and chat provider errors cross it as kiarina's own types, and media files are sent once by their SHA-256 (the proxy answers `409` with the hashes it lacks). A container can use `codex` and `claude_code` with the host's subscription logins this way.
- **kiarina-agi-data**: Add synchronous `MemoryGraph.find_ids()` (activation-time ordering) and `search_ids()` (filtered cosine search via `search_embeddings`), with explicit empty-ID scope and caller-owned embedding-space compatibility.
- **kiarina-agi-text**: Add the `gpt-6.1-terra`, `claude-haiku-5-5`, `vclaude-haiku-5-5`, and `gemini-4-argon` chat model presets.
- **kiarina-agi-text**: Add `extended_cost_threshold_tokens`, `extended_input_cost_multiplier`, and `extended_output_cost_multiplier` to the `anthropic` provider settings, to record Claude Haiku 5.5's 5x price for a prompt over 100K tokens (cache reads and writes included).
- **kiarina-agi-text**: Add the `codex-gpt-6.1-terra` and `claude-code-haiku-5-5` chat model presets, and give `codex-gpt-6.1-sol` the 500K context window of Codex's model list.
- **kiarina-agi-text**: Add `extra_instruction` to the `claude_code` provider settings: text sent at the end of the user turn, after the request to respond (`claude-code-haiku-5-5?extra_instruction=(...)`).

### Changed
- **kiarina-agi-flow**: Use the `BaseSection._resize()` extension hook with unconditional estimate invalidation, preserve provider calibration without compounding local resize budgets, exhaust empty-file views, and report fixed-section capacity failures as `TokenOverflowError`. Custom sections overriding `resize()` must migrate to `_resize()`.
- **kiarina-agi-text**: Update the provider defaults to current models, with their windows and prices: `openai` GPT-6.1 Sol, `anthropic` and `anthropic_vertex` Claude Haiku 5.5 (`temperature` omitted, and `anthropic_vertex` on `global`), `google` Gemini 4 Argon, and `codex` the 500K window. A provider used without a preset now records these prices.
- **kiarina-agi-text**: Tell the model in the `<messages>` transcript's instructions (`claude_code`) to reply in plain text, without the transcript's XML tags. Claude Haiku 4.5 sometimes ended its replies with `</ai_message>`.
- **kiarina-agi-data-builder, kiarina-agi-image**: Allow Pillow 13.
- **kiarina-agi-text**: Raise `SafetyError` instead of `RuntimeError` when Claude Code reports that the model's safeguards flagged the message (`claude_code`), with the full text, the `Details` value as `category`, and `request_id`. Add the optional `category` and `request_id` attributes to `SafetyError`.
- **kiarina-agi-text**: Send `qwen3-embedding-8b` as the model name of the `qwen3-embedding-8b-mxfp8` text embedding preset, the name kiapi serves on `/v1/embeddings`, and split its text at 4,096 tokens. Its embedding space id changes with the model name.
- **kiarina-agi-text**: Give the `claude_code` provider and the `claude-code-*` chat model presets the 1M context window of the API (`token_count_limit` 872K, as `anthropic`).
- **kiarina-agi-text**: Keep the maximum the vendor names with a context overflow (`prompt is too long: N tokens > M maximum`) on `TokenOverflowError` as the optional `limit`, and in its message (`claude_code`, `anthropic`). Only the token count was kept, so the window that refused the prompt was lost.

### Removed
- **kiarina-agi-text**: Remove the `claude-haiku-4-5`, `vclaude-haiku-4-5`, and `claude-code-haiku-4-5` chat model presets. Claude Haiku 5.5 replaces them.
- **kiarina-agi-image**: Remove the kiapi `ernie` family, which kiapi no longer provides.

## [2.36.1] - 2026-10-08

### Changed
- **kiarina-agi-text**: Show the `codex-*` and `claude-code-*` chat model presets in model lists.

## [2.36.0] - 2026-10-08

### Added
- **kiarina-agi-text**: Add the `codex` and `claude_code` chat providers, which run Codex and Claude Code with their local subscription logins as one-turn chat models (`chat-provider-codex` and `chat-provider-claude-code` extras), with hidden `codex-*` and `claude-code-*` presets and the `codex` and `claude_code` aliases. `codex` keeps its thread between requests, so Codex reads the prompt cache.
- **kiarina-agi-text**: Add `ChatProviderState`, the convention for a chat provider to keep state on its `AIMessage` and use it while the history up to that message still matches.
- **kiarina-agi-text**: Carry reasoning between turns: thinking blocks in `anthropic` and `anthropic_vertex`, encrypted reasoning items in `openai` (Responses API), and thought signatures in `google`.

### Changed
- **kiarina-agi-data**: Move `metadata` from `ToolMessage` to `BaseMessage`, so every message can keep free data.

### Changed (BREAKING)
- **kiarina-agi-text**: Rename the `google_genai` chat provider to `google`, with its settings prefix and extra (`chat-provider-google`).

## [2.35.0] - 2026-10-07

### Added
- **kiarina-agi-text**: Add the `google_genai` chat provider, which calls Gemini with the google-genai SDK directly (`chat-provider-google-genai` extra).
- **kiarina-agi-text**: Add the `anthropic` and `anthropic_vertex` chat providers, which call the Anthropic SDK directly (`chat-provider-anthropic` and `chat-provider-anthropic-vertex` extras).
- **kiarina-agi-text**: Add the `openai` chat provider, which calls the OpenAI SDK directly for the Chat Completions API and the Responses API (`chat-provider-openai` extra).
- **kiarina-agi-text**: Add `kiarina.agi.chat_content`, a LangChain-independent converter from message contents to provider content parts.

### Changed (BREAKING)
- **kiarina-agi-text**: Update the chat model presets to GPT-6 (`gpt-6-astra`, `gpt-6.1-sol`, `gpt-6-luna`), Claude Sonnet 5.5, Opus 5.5, and Fable 5.1 (with `vclaude-*` on the `global` location), and Gemini 3.8 Flash, and remove the superseded presets. Add a `qwen3.8-27b` preset.

### Changed
- **kiarina-agi-text**: Every chat model preset uses the SDK providers (`openai`, `anthropic`, `anthropic_vertex`, and `google_genai`) instead of the `lc_*` providers.

### Removed (BREAKING)
- **kiarina-agi-text**: Remove the LangChain chat providers (`lc_openai`, `lc_anthropic`, `lc_anthropic_vertex`, `lc_google_genai`), the `langchain_chat_provider` package, and the `chat-provider-lc-*` extras. `langchain` and `langchain-core` are no longer dependencies.
- **kiarina-agi-text**: Remove the `lc_google` chat provider preset, which pointed to a module that does not exist.

## [2.34.0] - 2026-09-30

### Changed (BREAKING)
- **kiarina-agi-base**: Replace `RunContext.node_id` with `runner_id`, which identifies the runner executing the agent and defaults to a new ULID instead of a setting. Remove `RunContextSettings.node_id` and `get_node_id()`.
- **kiarina-agi-data**: Make `FileInfo.node_id` optional (`str | None`, default `None`). It marks the node a file comes from and is no longer filled from settings.
- **kiarina-agi-runner**: `BaseAgent._update_file_infos` updates every file info regardless of `node_id`. Agents whose files live elsewhere should override it.

## [2.33.0] - 2026-09-24

### Changed (BREAKING)
- **kiarina-agi-text**: Replace the `qwen3.6` and `qwen3.6-fast` chat model presets with `qwen3.8-flash-next` and `qwen3.8-flash-next-fast`, which call the kiapi `qwen3.8-flash-next` model. The `local` alias now resolves to `qwen3.8-flash-next-fast`.

## [2.32.0] - 2026-09-20

### Changed (BREAKING)
- **kiarina-agi-data-builder**: Resolve file segment normalizers through a `ComponentRegistry`. `file_segment_normalizer_registry` replaces `create_file_segment_normalizer`, which is removed, and the `FileSegmentNormalizerSettings.normalizers` setting is renamed to `customs`. Normalizers can now be registered at runtime and selected with a `{name}?{config}` specifier.

### Changed
- **kiarina-agi-file**: Make asset caches non-expiring by default. `cache_ttl=0` now disables expiration, positive values retain time-based expiration, and negative values are rejected.

## [2.31.0] - 2026-09-16

### Added
- **kiarina-agi-data**: Add a general-purpose `Memory` model and an in-memory `MemoryGraph` with permanent and decaying edges for working memory.

### Changed (BREAKING)
- **kiarina-agi-data**: Replace `History.embeddings` and its embedding management methods with `History.memory_graph`.

## [2.30.1] - 2026-09-15

### Fixed
- **kiarina-lib-firebase-rtdb**: `update_data` applies the update to the given `RTDBMirror` before sending and rolls it back on failure, so `watch_data` no longer yields the caller's own write when the stream echoes it back before the response arrives.

## [2.30.0] - 2026-09-15

### Added
- **kiarina-lib-firebase-rtdb**: `RTDBMirror`, shared through a new optional `mirror` argument of `watch_data` and `update_data`, so a successful update is visible locally before the stream echoes it back, and the echo is not yielded again.

## [2.29.0] - 2026-09-15

### Changed (BREAKING)
- **kiarina-lib-firebase-rtdb**: `watch_data` yields the whole value at the path each time it changes, instead of the raw `put` and `patch` events, and `DataChangeEvent` is removed. Deletions are reflected in the next value, the value is `None` while the path does not exist, unchanged values (such as the snapshot resent on every reconnect) are skipped, and each value is an independent copy.

## [2.28.1] - 2026-09-14

### Fixed
- **kiarina-lib-firebase-rtdb**: Keep the ID token out of the `httpx.HTTPStatusError` raised by `get_data`, `update_data`, and `watch_data`, and out of the warning `watch_data` logs before retrying. The error's message, `request`, and `response` omit the `auth` query parameter, and it no longer chains the original httpx error. It is still an `httpx.HTTPStatusError` with the same status code.

## [2.28.0] - 2026-09-05

### Changed (BREAKING)
- **kiarina-agi-base**: Rename the `RunContext` and `RunContextSettings` `time_zone` field to `timezone`, rename `KIARINA_AGI_RUN_CONTEXT_TIME_ZONE` to `KIARINA_AGI_RUN_CONTEXT_TIMEZONE`, and reject unknown `RunContext` fields.

## [2.27.0] - 2026-08-21

### Added
- **kiarina-lib-firebase**: Add `create_token_manager()`, `Token.project_id`, `Token.uid`, and `TokenManager.get_token()`.

### Changed (BREAKING)
- **kiarina-lib-firebase**: Rename `TokenData` to `Token`, freeze it, and derive `project_id`, `uid`, and `expires_at` from the claims in `id_token`, so only the two tokens are stored.
- **kiarina-lib-firebase**: Narrow `TokenManager` to a `TokenStore`, replace `get_id_token()` with `get_token()`, and take a `Token` in `refresh_id_token()`.
- **kiarina-lib-firebase**: Remove the `project_id` setting, which nothing read, and rename `token_data_file_path` to `token_file_path`.
- **kiarina-lib-firebase-rtdb**: Take a `Token` instead of an ID token string in `get_data`, `update_data`, and `watch_data`.
- **kiarina-lib-firebase-firestore**: Take a `Token` instead of an ID token string in `get_document` and `list_documents`, and read the project ID from it instead of taking it as an argument.

### Removed
- **kiarina-lib-firebase**: Remove `TokenData.uid`, the `uid` argument on `TokenManager`, and the `uid` setting added in 2.26.0.

## [2.26.0] - 2026-08-21

### Added
- **kiarina-lib-firebase**: Add `TokenData.uid`, a `uid` argument on `TokenManager` that requires every token set it reads or refreshes to belong to that user, and a `uid` setting passed to the managers `token_manager_registry` builds.

## [2.25.0] - 2026-08-21

### Changed (BREAKING)
- **kiarina-lib-firebase-rtdb**: Rename the `firebase_token_manager_name` setting to `firebase_settings_key`.
- **kiarina-lib-firebase-firestore**: Rename the `firebase_token_manager_name` setting to `firebase_settings_key`.

## [2.24.0] - 2026-08-21

### Added
- **kiarina-lib-firebase**: Add `FileTokenStore`, which keeps the token set in a JSON file, and export `InMemoryTokenStore`.
- **kiarina-lib-firebase**: Add the `token_data_file_path` setting, and build a `TokenManager` from the `FirebaseSettings` of the same name in `token_manager_registry` when no instance is registered.

### Changed
- **kiarina-lib-firebase-rtdb**: Use the default of `token_manager_registry` when `firebase_token_manager_name` is not configured.
- **kiarina-lib-firebase-firestore**: Use the default of `token_manager_registry` when `firebase_token_manager_name` is not configured.

## [2.23.0] - 2026-08-20

### Added
- **kiarina-lib-firebase**: Add `token_manager_registry` for registering `TokenManager` instances by name and getting them where an ID token is needed.
- **kiarina-lib-firebase-rtdb**: Add the `firebase_token_manager_name` setting, used to get a `TokenManager` from `token_manager_registry` when no token is passed.
- **kiarina-lib-firebase-firestore**: Add the `firebase_token_manager_name` setting, used to get a `TokenManager` from `token_manager_registry` when no token is passed.

### Changed (BREAKING)
- **kiarina-lib-firebase**: Rename the `TokenDataCache` protocol to `TokenStore`, and make it the authoritative source of the token set. `TokenManager` takes a single `token_store` argument and exposes only `get_id_token()` and `refresh()`.
- **kiarina-lib-firebase**: Derive the token expiration from the `exp` claim in `id_token`, removing the `expires_in` and `issued_at` arguments from `TokenData.from_api_response()`.
- **kiarina-lib-firebase-rtdb**: Take the token as an optional keyword argument on `get_data`, `update_data`, and `watch_data`, and move `values` to the third positional argument of `update_data`.
- **kiarina-lib-firebase-firestore**: Take `id_token` as an optional keyword argument on `get_document` and `list_documents`.

## [2.22.1] - 2026-08-16

### Changed
- **kiarina-agi-text**: Set local model costs to zero instead of inheriting the non-zero provider defaults.

## [2.22.0] - 2026-08-14

### Added
- **kiarina-lib-firebase-rtdb**: Add `RTDBQuery` for REST query parameters and `update_data` for multi-path updates.

### Fixed
- **kiarina-agi-tool**: Propagate import errors raised during tool execution.
- **kiarina-lib-firebase-rtdb**: Keep watching after a failed token refresh and back off before reconnecting.

## [2.21.3] - 2026-08-12

### Changed
- **kiarina-agi-file**: Use URI patterns as the single asset access policy and always validate generated URIs.

### Removed
- **kiarina-agi-file**: Remove redundant repository URI containment settings.

## [2.21.2] - 2026-08-11

### Added
- **kiarina-agi-file**: Add repository containment policies with explicitly scoped shared URI directories.

## [2.21.1] - 2026-08-10

### Changed
- **kiarina-agi-data-builder, kiarina-agi-image**: Require Pillow 12.3.0 or later for security fixes.

## [2.21.0] - 2026-07-29

### Added
- Add remote Agent workflow request and result contracts through `kiarina-agi-runner`.

## [2.20.0] - 2026-07-28

### Added
- **kiarina-lib-firebase-firestore**: Add read-only Cloud Firestore REST client with Firebase ID token authentication.

## [2.19.0] - 2026-07-27

### Added
- **kiarina-agi-data, kiarina-agi-data-builder, kiarina-agi-text**: Add capability-aware video and PDF analysis bundles with model-specific fallbacks.

### Fixed
- **kiarina-agi-text**: Support OpenAI tiered pricing and prompt cache write costs in cost records.
- **kiarina-agi-data**: Omit unset optional values from serialized file bundle manifests.

## [2.18.0] - 2026-07-26

### Changed
- **kiarina-utils-common**: Allow runtime-checkable protocol classes to be passed to `ComponentRegistry` as `expected_type` without static type errors.

## [2.17.0] - 2026-07-26

### Changed
- **kiarina-agi-text**: Update chat model presets and aliases for current OpenAI, Anthropic, and Google models.
- **kiarina-agi-image, kiarina-agi-tool, kiarina-lib-redisearch, kiarina-utils-file**: Update type annotations for the latest Ruff and mypy releases.

### Fixed
- **kiarina-agi-text**: Omit the deprecated `temperature` parameter from Claude 5 requests.

## [2.16.0] - 2026-07-19

### Added
- **kiarina**: Add the `all` extra that installs every bundled package with its own `all` extra enabled.
- **kiarina-agi-file**: Add the `all` extra that installs every optional dependency.

## [2.15.0] - 2026-07-14

### Added
- **kiarina-agi-image**: Add kiapi image generation with Flux2, Qwen, and ERNIE families.
- **kiarina-agi-image**: Add image segmentation APIs, BiRefNet ONNX and mock providers, and a background removal helper.
- **kiarina-agi-image**: Add OCR APIs with RapidOCR and mock providers.
- **kiarina-agi-video**: Add a kiapi video generation provider with the LTX-2 family.

### Changed
- **kiarina-agi-data-builder, kiarina-agi-video**: Replace MoviePy with direct FFmpeg processing through imageio-ffmpeg.
- **kiarina-agi-audio**: Replace pydub and ffprobe-dependent TTS audio processing with direct FFmpeg processing through imageio-ffmpeg.

## [2.14.0] - 2026-07-10

### Added
- **kiarina-agi-runner**: Add the runner package to the meta-package dependencies.

## [2.13.0] - 2026-07-10

### Added
- **kiarina-agi-data-builder**: Add the data builder package to the meta-package dependencies.

## [2.12.0] - 2026-07-10

### Added
- **kiarina-agi-tool**: Add the tool package to the meta-package dependencies.

## [2.11.0] - 2026-07-09

### Added
- **kiarina-agi-flow**: Add the flow package to the meta-package dependencies.

## [2.10.0] - 2026-07-09

### Added
- **kiarina-agi-video**: Add video sources and video generation APIs for AI agents.

### Changed
- **kiarina-agi-video**: Remove the OpenAI video generation provider.

## [2.9.0] - 2026-07-09

### Added
- **kiarina-agi-audio**: Add audio sources, speech, tagging, embeddings, and voice activity APIs for AI agents.

### Changed
- **kiarina-agi-audio**: Mark model download tests explicitly, skip them on GitHub Actions, and document pytest marker usage.
- **kiarina-agi-image**: Mark local model download tests explicitly and skip them on GitHub Actions.

### Fixed
- **kiarina-agi-audio**: Add the Python 3.13 `audioop` compatibility dependency for TTS providers.
- **kiarina-agi-audio**: Skip microphone source tests when PortAudio is unavailable.
- **kiarina-agi-audio**: Avoid external credentials and missing CI assets in audio provider tests.

## [2.8.0] - 2026-07-08

### Added
- **kiarina-lib-google**: Add `get_cloud_options` helper for dynamic Google Cloud client configuration

### Changed
- **kiarina-agi-file**: Update `GCSAssetRepository` to use `get_cloud_options`
- **kiarina-agi-text**: Update `LCAnthropicVertexChatProvider` to use `get_cloud_options`
- **kiarina-agi-image**: Add concrete type annotations to package tests and remove mypy suppressions.
- **kiarina-agi-image**: Add explicit costly image test shortcuts and VS Code pytest settings.
- **kiarina-lib-google, kiarina-agi-image, kiarina-agi-text**: Centralize Google Gen AI client options in `kiarina-lib-google` and remove provider-local backend settings.

## [2.7.0] - 2026-07-06

### Added
- **kiarina-agi-text**: Add chat, logging, and text embedding APIs for AI agents.

### Changed
- **kiarina-agi-base**: Default run context identifiers to `default` and add an option to require explicit identifiers.
- **kiarina-agi-data**: Replace broad `Any` annotations in package tests with concrete types.
- **kiarina-agi-text**: Add an `all` extra and consolidate optional dependency documentation.
- **kiarina-agi-text**: Add concrete type annotations to package tests and remove file-wide mypy suppressions.
- **kiarina-agi-text**: Add the GPT-5.5 chat model preset and remove obsolete OpenAI presets.
- **kiarina-agi-text**: Select chat model helper tests through `KIARINA_AGI_TEXT_TEST_CHAT_MODEL`, default to the mock model, configure verbose parallel retries and timeouts, use a smaller text fixture, and hide unsupported chat model presets.
- **kiarina-agi-text**: Show the selected chat model in pytest output and load package test variables from `.env.vscode` in VS Code.
- **kiarina-agi-text**: Move manually run chat and token overflow checks from skipped tests to package scripts.
- **kiarina-agi-text**: Enable targeted costly tests through `KIARINA_TEST_COSTLY`, the test task, and package Make shortcuts.
- Include package `scripts` directories in formatting, linting, and type checking.
- Add opt-in pytest arguments for package tests through `packages/<package>/tests/.pytest-args`.
- Add AI agent packages to the VS Code workspace.
- Standardize package README optional dependency tables and `all` extra installation guidance.

### Fixed
- **kiarina-agi-text**: Allow chat helpers to create a run context when one is not provided.

## [2.6.0] - 2026-07-03

### Added
- **kiarina-agi-data**: Add messages, events, embeddings, file metadata, and related data models for AI agents.

### Changed
- **kiarina-agi-data**: Align internal modules and mirrored tests with Crystal Architecture responsibilities.
- **kiarina-agi-data**: Move the `kiarina.agi.data` public modules directly under `kiarina.agi`.
- **kiarina-agi-file, kiarina-agi-data**: Move the `kiarina.agi.file` public modules directly under `kiarina.agi`.
- **kiarina-agi-base, kiarina-agi-data, kiarina-agi-file**: Move the `kiarina.agi.base` public modules directly under `kiarina.agi`.
- **kiarina-agi-data**: Correct test fixture type annotations.
- Run mypy against package tests and add the required test type annotations.

## [2.5.0] - 2026-07-03

### Changed
- **kiarina-agi-file**: Make Google Cloud Storage support optional through the `asset-repository-gcs` extra.

## [2.4.0] - 2026-07-03

### Added
- Add `kiarina-agi-base` to the meta-package dependencies.

## [2.3.1] - 2026-07-02

### Changed
- Streamline the repository README files and organize the package catalog, installation, development, and documentation guidance.
- Standardize README headers so status badges appear before language links.
- Replace the duplicate Test Settings runbook with a reference to `kiarina/test-settings`.
- **kiarina**: Streamline the meta-package README and document all included packages as dependencies.
- **kiarina-currency, kiarina-lib-firebase**: Improve package documentation, comments, docstrings, and settings metadata.
- **kiarina-i18n, kiarina-utils-file**: Expand and refine package documentation and simplify comments and docstrings.
- **kiarina-lib-cloudflare-d1**: Improve documentation, comments, and docstrings, and fix lazy imports for settings from the asynchronous API.
- **kiarina-lib-firebase-rtdb**: Improve documentation, simplify comments and docstrings, and replace the obsolete `kiarina-lib-firebase-auth` dependency.
- **kiarina-lib-google**: Clarify settings metadata, streamline comments and docstrings, and document ADC credential search order and all settings fields.
- **kiarina-lib-redis**: Clarify settings metadata, streamline comments and docstrings, and document all public APIs and client behavior.
- **kiarina-lib-redisearch**: Remove empty internal package initializers, improve documentation, and add metadata to public Pydantic fields.
- **kiarina-lib-anthropic, kiarina-lib-cloudflare, kiarina-lib-falkordb, kiarina-lib-openai, kiarina-lib-slack**: Clarify settings metadata, streamline comments and docstrings, and document all public APIs and configuration behavior.

## [2.3.0] - 2026-07-01

### Changed (BREAKING)
- **kiarina-utils-common**: Rename the public `ConfigStr` type alias to `ConfigString`.

## [2.2.1] - 2026-06-25

### Added
- **kiarina-lib-google**: Add `CredentialsJSONString` and `SelfSignedJWT` type aliases to clarify string-based API contracts.

### Changed (BREAKING)
- **kiarina-lib-google**: Change the default OAuth scopes to an empty list, reuse stored user-account scopes when none are specified, and require explicit scopes for service account impersonation.

## [2.2.0] - 2026-06-24

### Added
- **kiarina-utils-common**: Add a component registry with aliases, presets, custom import paths, runtime registration, and configuration string resolution.
- **kiarina-utils-common**: Add a config registry with aliases, presets, runtime registration, immutable resolution, and Pydantic model support.
- **kiarina-utils-common**: Add an object registry with configuration-based creation, aliases, runtime registration, and cached object resolution.

### Changed
- **kiarina-utils-common**: Streamline the package README, clarify its description, and document the config, component, and object registry APIs.
- Release only packages whose version matches the release version, while always updating the `kiarina` meta-package.

## [2.1.0] - 2026-06-22

### Changed
- No changes

## [2.0.0] - 2026-06-10

### Removed
- Removed `kiarina-lib-atlassian` from dependencies
- Removed `kiarina-llm` from dependencies
- Removed `kiarina-lib-google-cloud-storage` from dependencies

## [1.37.0] - 2026-05-27

### Added
- **kiarina-utils-common**: Add `brackets` parameter to `parse_config_string` for embedding nested specifier strings

### Changed (BREAKING)
- **kiarina-utils-common**: `parse_config_string` default separators changed to `"&"` / `"="` (was `","` / `":"`)

### Fixed
- **kiarina-lib-redisearch**: Handle `SEARCH_INDEX_NOT_FOUND` error from Redis 8.2+ bundled RediSearch

## [1.36.0] - 2026-02-07

### Added
- **kiarina-lib-atlassian**: Initial release with Atlassian API configuration management

## [1.35.0] - 2026-01-31

### Added
- **kiarina-lib-firebase-auth**: Added `TokenDataCache` protocol for persistent token storage implementations
- **kiarina-lib-firebase-auth**: `TokenManager` now supports `token_data_cache` parameter for automatic token persistence

### Changed
- **kiarina-lib-firebase-auth**: `TokenManager.refresh_token` and `TokenManager.token_data` are now properties that raise `AssertionError` if accessed before initialization

## [1.34.0] - 2026-01-31

### Changed
- **kiarina-lib-firebase-auth**: BREAKING - Renamed `TokenResponse` to `TokenData` with `expires_at` field
- **kiarina-lib-firebase-auth**: BREAKING - Changed `TokenManager` to use keyword-only arguments
- **kiarina-lib-firebase-rtdb**: Updated to use `kiarina-lib-firebase-auth>=1.33.0` with new `TokenData` schema

## [1.33.1] - 2026-01-31

### Fixed
- **kiarina-utils-file**: Fixed type checking errors when reading comment-only YAML files

## [1.33.0] - 2026-01-31

### Added
- **kiarina-lib-firebase-rtdb**: Initial release with Firebase Realtime Database REST API integration and real-time data watching

## [1.32.0] - 2026-01-30

### Added
- **kiarina-lib-firebase-auth**: Initial release with Firebase authentication REST API integration and automatic token management

## [1.31.1] - 2026-01-29

### Changed
- No changes

## [1.31.0] - 2026-01-29

### Added
- **kiarina-lib-slack**: Initial release with Slack API configuration management

## [1.30.0] - 2026-01-27

### Added
- **kiarina-utils-file**: Added `MarkdownContent.from_text()` classmethod for parsing Markdown text with YAML front matter directly from strings

## [1.29.0] - 2026-01-16

### Added
- **kiarina-currency**: Added `get_system_currency()` function for automatic system currency detection from locale settings

## [1.28.0] - 2026-01-16

### Added
- **kiarina-currency**: Initial release of currency exchange rate utilities with pluggable rate provider support

## [1.27.0] - 2026-01-12

### Added
- **kiarina-lib-openai**: Added `to_client_kwargs()` method to `OpenAISettings` for easy conversion to OpenAI client initialization parameters

## [1.26.0] - 2026-01-09

### Added
- **kiarina-i18n**: Added `get_system_language()` helper function for automatic system language detection

## [1.25.1] - 2026-01-08

### Changed
- No changes

## [1.25.0] - 2026-01-08

### Added
- **kiarina-i18n**: Added `add_from_dir()` and `add_from_package()` methods to `Catalog` for loading catalogs from directories and package resources

## [1.24.0] - 2026-01-08

### Changed
- **kiarina-i18n**: **BREAKING** - Catalog management has been completely redesigned with `Catalog` service class

## [1.23.0] - 2026-01-06

### Added
- **kiarina-llm**: Added `with_metadata()` method to `RunContext` for creating new instances with updated metadata

## [1.22.1] - 2026-01-06

### Changed
- **kiarina-lib-google-auth**: Upgraded dependencies and removed unnecessary type ignore comments

## [1.22.0] - 2026-01-05

### Added
- **kiarina-i18n**: Support for translating nested I18n models in `list[I18n]` and `dict[str, I18n]` fields

## [1.21.1] - 2026-01-05

### Fixed
- **kiarina-i18n**: Fixed bug where `default_factory` was lost in `translate_pydantic_model()` during field translation

## [1.21.0] - 2025-12-30

### Added
- **kiarina-llm**: New `kiarina.llm.app_context` subpackage for application-level context management

### Changed
- **kiarina-llm**: Refactored `RunContext` to use `AppContext` for application-level settings

## [1.20.1] - 2025-12-25

### Changed
- **kiarina-i18n**: Optimized caching strategy to only cache file I/O operations

## [1.20.0] - 2025-12-19

### Removed
- **kiarina-i18n**: **BREAKING** - Removed `create_pydantic_schema()` function from `kiarina.i18n_pydantic`

## [1.19.0] - 2025-12-19

### Added
- **kiarina-i18n**: `kiarina.i18n_pydantic` subpackage with `create_pydantic_schema()` for creating translated Pydantic model schemas

## [1.18.2] - 2025-12-17

### Added
- **kiarina-i18n**: `translate_pydantic_model()` now translates model `__doc__` (docstring)

## [1.18.1] - 2025-12-16

### Added
- **kiarina-i18n**: `clear_cache()` helper function for i18n cache management

## [1.18.0] - 2025-12-16

### Added
- **kiarina-i18n**: `translate_pydantic_model()` function to translate Pydantic model field descriptions for LLM tool schemas
- **kiarina-i18n**: `get_catalog()` helper function to get translation catalog independently for custom translation logic

### Changed
- **kiarina-i18n**: **BREAKING** - `I18n` class now uses `scope` as a class parameter instead of an instance field

## [1.17.0] - 2025-12-15

### Added
- **kiarina-i18n**: Type-safe class-based I18n API with `I18n` base class and `get_i18n()` function

## [1.16.0] - 2025-12-15

### Added
- **kiarina-i18n**: Initial release of internationalization (i18n) utilities package

## [1.15.1] - 2025-12-14

### Changed
- **kiarina-llm**: Refactored internal module structure and added default values to RunContext fields

## [1.15.0] - 2025-12-13

### Added
- **kiarina-lib-google-auth**: Added API key authentication support

## [1.14.0] - 2025-12-13

### Fixed
- **kiarina-lib-google-auth**: Fixed scope application for service account credentials

## [1.13.0] - 2025-12-09

### Added
- **kiarina-llm**: Add `currency` field to `RunContext` model for currency information management

### Changed
- Update dependencies to latest versions

## [1.12.0] - 2025-12-05

### Changed
- **kiarina-lib-cloudflare-d1**: **BREAKING** - Refactored internal module structure and renamed function parameters for consistency
- **kiarina-lib-falkordb**: Refactored internal module structure following project architecture rules
- **kiarina-lib-google-auth**: Refactored internal module structure and renamed function parameters for consistency
- **kiarina-lib-google-cloud-storage**: Refactored internal module structure and renamed function parameters for consistency
- **kiarina-lib-redis**: Refactored internal module structure and unified sync/async helper implementations
- **kiarina-lib-redisearch**: Renamed function parameters for consistency

## [1.11.2] - 2025-12-02

### Added
- **kiarina-utils-common**: `ConfigStr` type alias for configuration string format documentation

## [1.11.1] - 2025-12-01

### Changed
- **kiarina-lib-anthropic**: Made `api_key` field optional to support environment variable configuration
- **kiarina-lib-openai**: Made `api_key` field optional to support environment variable configuration

## [1.11.0] - 2025-12-01

### Added
- **kiarina-lib-anthropic**: New package for Anthropic API integration with secure API key management and multi-configuration support
- **kiarina-lib-openai**: New package for OpenAI API integration with secure API key management and multi-configuration support

### Changed
- **kiarina-lib-anthropic**: Add environment variable prefix `KIARINA_LIB_ANTHROPIC_` for settings
- **kiarina-lib-cloudflare-auth**: Add environment variable prefix `KIARINA_LIB_CLOUDFLARE_AUTH_` for settings
- **kiarina-lib-cloudflare-d1**: Add environment variable prefix `KIARINA_LIB_CLOUDFLARE_D1_` for settings
- **kiarina-lib-google-cloud-storage**: Add environment variable prefix `KIARINA_LIB_GOOGLE_CLOUD_STORAGE_` for settings
- **kiarina-lib-openai**: Add environment variable prefix `KIARINA_LIB_OPENAI_` for settings

## [1.10.0] - 2025-12-01

### Added
- **kiarina-utils-common**: `import_object` function for dynamic object importing from import paths (useful for plugin systems)

## [1.9.0] - 2025-11-26

### Changed
- **kiarina-lib-redisearch**: **BREAKING** - Separated schema from settings configuration (schema now passed directly to create_redisearch_client)
- **kiarina-lib-redisearch**: Improved internal code organization by restructuring modules and removing redundant code

## [1.8.0] - 2025-10-24

### Changed
- **kiarina-lib-falkordb**: Updated `kiarina-falkordb` dependency from `>=1.2.0` to `>=1.3.0`

## [1.7.0] - 2025-10-21

### Added
- **Project**: Added coverage support to package test tasks with `--coverage` flag
- **kiarina-utils-file**: Added TypeScript MIME type mapping for `.ts` extension

### Changed
- **kiarina-lib-google-auth**: Simplified credentials retrieval and caching logic in user account credentials handling
- **kiarina-lib-cloudflare-d1**: Improved D1 tests with better error handling and added sample environment files
- **Project**: Improved package test tasks with smarter module detection
- **Dependencies**: Updated project dependencies

## [1.6.3] - 2025-10-13

### Added
- **Project**: Added `upgrade` task for dependency management with optional sync

### Changed
- **kiarina-lib-google-auth**: Improved test configuration using YAML-based settings file with pydantic-settings-manager
- **kiarina-lib-google-cloud-storage**: Converted tests from mock-based to real integration tests with multi-tenancy patterns
- **kiarina-lib-google-cloud-storage**: Simplified test settings loading using `load_user_configs`
- **All packages**: Updated `pydantic-settings-manager` dependency from `>=2.1.0` to `>=2.3.0`
- **All packages**: Refactored to use `settings_manager.get_settings` instead of deprecated `get_settings_by_key`
- **Documentation**: Improved bootstrap pattern documentation and updated development workflow with mise
- **Documentation**: Added documentation management flow playbook
- **Documentation**: Translated task list instruction to English

### Fixed
- **kiarina-lib-google-cloud-storage**: Added sample env and test settings files for easier setup

## [1.6.2] - 2025-10-10

### Changed
- **kiarina-lib-google-cloud-storage**: Improved blob name handling with `blob_name_pattern` supporting template patterns with placeholders

## [1.6.1] - 2025-10-10

### Changed
- Added `kiarina-lib-cloudflare-d1>=1.6.0` to dependencies

## [1.6.0] - 2025-10-10

### Added
- **kiarina-lib-cloudflare-d1**: Initial release with Cloudflare D1 client library

### Changed
- **kiarina-lib-google-cloud-storage**: **BREAKING** - Separated authentication configuration from storage configuration

## [1.5.0] - 2025-10-10

### Added
- **kiarina-lib-google-cloud-storage**: Initial release with Google Cloud Storage client library

## [1.4.0] - 2025-10-09

### Added
- **kiarina-lib-cloudflare-auth**: Initial release with Cloudflare authentication library
- **kiarina-lib-google-auth**: Initial release with Google Cloud authentication library
- **kiarina-utils-file**: Markdown file support with YAML front matter parsing (`read_markdown()` function and `MarkdownContent` type)

### Changed
- **kiarina-lib-cloudflare-auth**: API tokens use `SecretStr` for enhanced credential protection
- **kiarina-lib-falkordb**: **BREAKING** - Changed `url` field to use `SecretStr` for enhanced security
- **kiarina-lib-google-auth**: Credential data fields use `SecretStr` for enhanced protection
- **kiarina-lib-redis**: **BREAKING** - Changed `url` field to use `SecretStr` for enhanced security

## [1.3.0] - 2025-10-05

### Changed
- **kiarina-utils-file**: **BREAKING** - Changed MIME type detection strategy to prioritize file extensions over content analysis
- **kiarina-utils-file**: Improved `detect_mime_type()` API with `MimeDetectionOptions` TypedDict to reduce cognitive load

### Fixed
- **kiarina-utils-file**: Fixed symbolic link handling in read/write operations

## [1.2.0] - 2025-09-25

### Added
- **kiarina-llm**: Content measurement utilities for LLM-handled content

## [1.1.1] - 2025-01-15

### Changed
- **kiarina-lib-falkordb**: Switched from `falkordb` to `kiarina-falkordb` dependency for better compatibility and maintenance

## [1.1.0] - 2025-09-11

### Added
- Initial meta-package release
- Provides convenient installation of all kiarina packages via `pip install kiarina`
- Includes all core packages: kiarina-utils-common, kiarina-utils-file, kiarina-llm, kiarina-lib-redis, kiarina-lib-falkordb, kiarina-lib-redisearch
