# Changelog

All notable changes to the kiarina-agi-text package will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.51.0] - 2027-01-02

### Added
- Add `stable_session` to `CodexChatProviderSettings`, on by default. The `codex` chat provider gives the requests of one agent with the same model, effort, instructions, and tools the same Codex session id, so a new thread reads the prompt cache of earlier ones. Before, a request that did not extend the last one, such as when each ends with text for that request only, usually read nothing. When Codex refuses, the provider logs a warning and starts a thread as before.

### Changed
- With `stable_session`, the `codex` chat provider keeps the thread between requests (`thread_reuse`) only when the request has no tools. An agent that has tools and only extends its history reads the same cache but waits longer for each response (about 3 seconds instead of 1.2 in one measurement). Set `stable_session` to `False` to keep its thread.
- The `codex-gpt-6.2-sol` preset and the `codex` provider's defaults use a context window of 872K and a `token_count_limit` of 800K, up from 500K and 440K.
- The `codex` chat provider turns off Codex's auto-compaction, so Codex never summarizes the conversation. The `model_context_window` and `model_auto_compact_token_limit` of the user's `config.toml` no longer apply to it.
- The `claude-code-opus-5-6` preset has a `token_count_limit` of 900K, up from 872K.
- The `claude_code` chat provider turns off Claude Code's auto-compaction and its own limit on the prompt length, so a long conversation always reaches the model as it is.

### Fixed
- The `claude_code` chat provider raises `TokenOverflowError` (with a `token_count` of 0) when Claude Code refuses a long prompt without a token count. Before, it was a `RuntimeError`.

## [2.50.2] - 2026-12-27

### Fixed
- The `claude_code` chat provider puts its cache breakpoint on the last content that has `cache_control`, instead of always at the end of the conversation. When a request ended with text for that request only, nothing before it was read from the cache by the next request. Without any `cache_control`, the breakpoint stays at the end. The provider's 1-hour TTL is used whatever the content asks for.
- `to_transcript` keeps a content's `cache_control` on the last part of its message, and `Transcript.to_user_parts(cache_control=...)` sets it on the last such part, or on the last part when none has one.

## [2.50.1] - 2026-12-24

### Fixed
- The `codex` chat provider no longer fails with `PermissionError` (`WinError 32`) on Windows when it stops a kept thread. The process's temporary directory is removed in the background once the process has exited, and a failure to remove it is logged instead of raised.

## [2.50.0] - 2026-12-22

### Added
- Add the `gemini-4-neon` and `gemini-helium` chat model presets, and the `gemini-neon` alias.

### Changed
- The `claude-opus`, `claude-sonnet`, `vclaude-*`, `claude-code-*`, `anthropic`, and `claude_code` aliases point to Claude Opus 5.6 and Sonnet 5.6, and `gpt-astra` and `codex-gpt-astra` to GPT-6.3 Astra. Claude Opus 5.6 needs 30-day data retention. Claude Sonnet 5.6 defaults to `medium` effort (Sonnet 5.5: `high`).
- The `google` chat provider defaults to `gemini-4-carbon`, and `claude_code` to `claude-sonnet-5-6`.
- Raise the floors of the bundled CLIs: `claude-agent-sdk>=0.2.201` and `openai-codex-cli-bin>=0.179.0`.

### Changed (BREAKING)
- Replace chat model presets with their successors: `claude-opus-5-5` and `claude-sonnet-5-5` (and their `vclaude-*` and `claude-code-*` presets) with `claude-opus-5-6` and `claude-sonnet-5-6`, `gpt-6.2-astra` and `codex-gpt-6.2-astra` with `gpt-6.3-astra` and `codex-gpt-6.3-astra`, and `gemini-4-argon` with `gemini-4-carbon`. The `gemini-argon` alias is now `gemini-carbon`. Use the new names, or the aliases of the model lines.

### Fixed
- The `anthropic` and `anthropic_vertex` chat providers no longer fail with `400` ("bound to a different conversation") on Claude Opus 5.6, Sonnet 5.6, and Fable 5.2 when the tools or the tool choice instruction differ from the request that wrote an earlier thinking block. The API drops such blocks (`prefix_mismatch_behavior: "drop_block"`).
- The `anthropic` and `anthropic_vertex` chat providers raise `RuntimeError` for the `schema_enforcement_failed` stop reason, instead of returning a tool call that may be cut off.
- Claude Sonnet cache reads are priced at $0.10 per million tokens. The Sonnet 5.5 presets recorded $0.20.

## [2.49.0] - 2026-12-21

### Changed
- The `anthropic` and `anthropic_vertex` chat providers send tools with `strict: true` when a tool call is asked for (`tool_choice` `any` or a tool's name) of a model that rejects forced tool choice (Claude Opus 5.5, Sonnet 5.5, Fable 5.1/5.2). The call's input is then held to the schema; before, Opus 5.5 could return a structured output under a wrong field name. The schema is sent in the strict form (`anthropic.transform_schema`). If the API rejects the strict request with a `400` before any output, it is sent once more without `strict`. Other requests are unchanged. `AnthropicChatProvider.create_request` takes `strict_tools` (default `True`) to build the request without it.

## [2.48.0] - 2026-12-12

### Changed
- The `openai` text embedding provider's space id ends with `:max_tokens=<max_token_count>` (`openai-text:model=text-embedding-3-small:dim=1536:norm=l2:max_tokens=8192`). Texts longer than `max_token_count` are split, so the limit changes their vectors and belongs to the space. Embeddings stored with the old id no longer match the provider's space: embed them again.

## [2.47.0] - 2026-11-29

### Added
- `UsageLimitError` (`kiarina.agi.chat_provider`), raised when the account behind a provider hit a rate limit or a usage limit of its plan. It carries `kind` (`rate_limit` or `usage_limit`), `window` (such as `five_hour`), and `resets_at`, each `None` when the vendor did not report it. It extends `RuntimeError`.
- The chat proxy carries `UsageLimitError` to the caller with its fields (`ChatProxyErrorInfo` kind `usage_limit`). Update the proxy and its callers together. The `mock` chat provider raises it for `{"type": "usage_limit_error"}`.
- `CodexChatProvider.codex_bin`, the path of the Codex the provider runs, so a caller can check it (for example with `--version`).

### Changed
- The `codex` and `claude_code` chat providers raise `UsageLimitError` instead of a plain `RuntimeError` when the subscription's limit is reached, with the same message. Codex is detected by `codexErrorInfo` (`usageLimitExceeded`, `rateLimitExceeded`) and takes the reset time from the account's rate limit snapshots; Claude Code by the assistant message's `rate_limit` error, a `429` result, or a rejected rate limit event. A `codex` thread that hits a limit no longer retries on a new thread.
- The `codex` chat provider works without `openai-codex-cli-bin`. It runs, in order, `codex_bin` of its settings, the bundled Codex when the package is installed, and `codex` on `PATH`; before, it could not be imported without the package. With the package installed, it runs the same Codex as before. The `chat-provider-codex` and `all` extras still install the bundled Codex; leave them out to use the one on the machine. When no Codex is found, creating a session raises `FileNotFoundError` that names the three ways to provide one.

## [2.46.1] - 2026-11-18

### Changed
- Require the bundled Codex `openai-codex-cli-bin>=0.170.0` and Claude Code `claude-agent-sdk>=0.2.184`. Codex 0.163.0 listed GPT-6.2 Sol, but the server refused it with `model_not_found` for a ChatGPT account.

## [2.46.0] - 2026-11-18

### Added
- Add one chat model alias per model line that points to its latest preset: `gpt-astra`, `gpt-sol`, `gpt-terra`, `gpt-luna`, `claude-fable`, `claude-opus`, `claude-sonnet`, `claude-haiku`, the same four with `vclaude-`, `gemini-argon`, `gemini-flash`, `gemini-flash-lite`, `codex-gpt-astra`, `codex-gpt-sol`, `codex-gpt-terra`, `codex-gpt-luna`, and `claude-code-fable`, `claude-code-opus`, `claude-code-sonnet`, `claude-code-haiku`.

### Changed
- Update the chat model presets to GPT-6.2 Astra and Sol (`gpt-6.2-astra`, `gpt-6.2-sol`, `codex-gpt-6.2-astra`, `codex-gpt-6.2-sol`) and Claude Fable 5.2 (`claude-fable-5-2`, `vclaude-fable-5-2`, `claude-code-fable-5-2`), and remove the GPT-6 Astra, GPT-6.1 Sol, and Fable 5.1 presets. The `llm`, `vlm`, `openai`, and `codex` aliases and the `openai` and `codex` provider defaults move to GPT-6.2 Sol.
- The `codex` chat provider takes a model missing from `~/.codex/models_cache.json` from `codex debug models` of the Codex it runs, since an older Codex on the same machine can leave newer models out of the cache.

### Fixed
- The `anthropic` chat provider does not force a tool choice on Claude Fable 5.2, which rejects it.

## [2.44.0] - 2026-11-16

### Added
- `OpenAITokenPricing`: OpenAI's per-token API pricing and its `compute_cost()`. The `openai` and `codex` provider settings take it.

### Changed
- The `codex` chat provider records what a call would cost on the OpenAI API as its cost (`microdollars`), priced with its settings. The `codex-*` presets carry the pricing of the same model's `openai` preset.
- The `claude_code` chat provider records the cost Claude Code reports (`total_cost_usd`) as its cost (`microdollars`), in place of the `api_cost_microdollars` metadata.

## [2.43.0] - 2026-11-16

### Added
- `ChatProviderContext.cost_record` and `add_cost_record()`: a chat provider records the cost of one call there, which also adds it to the cost recorder. A second record raises `RuntimeError`. All chat providers record cost this way.
- The request log of a chat provider call carries `cost` (`microdollars` and the cost record's metadata, such as the token counts) when the call recorded one, on success and on error.

## [2.42.0] - 2026-11-09

### Changed (BREAKING)
- Require anthropic 2 (`anthropic>=2.6.0,<3`), which sends API version `2026-10-21`. The `anthropic` and `anthropic_vertex` chat providers drop the `temperature` setting, which that API version rejects with `400` even at its default; a configured value is ignored.

### Changed
- Require google-genai 3 (`google-genai>=3.0.0,<4`) and kiarina-lib-google 2.42.0. The `google` chat and text embedding providers keep the Gemini Developer API on `v1beta` (google-genai 3 defaults to `v1`).

## [2.41.0] - 2026-11-07

### Added
- The chat proxy deletes the files in its app's user cache directory not used for `cache_ttl` seconds (one day by default; `0` keeps them), at startup and hourly. `/v1/files/missing` and `/v1/chat` touch the files they find. `expire_chat_proxy_cache()` does one sweep.

### Changed
- Require `kiarina-agi-file>=2.41.0` for `AssetRepository.touch()`.

## [2.39.0] - 2026-11-07

### Changed
- Ask the chat proxy which file hashes it lacks (`POST /v1/files/missing`, new) before a request with files, and send contents only for those (`proxy`). The provider no longer remembers the hashes it sent, so the proxy can purge its copies at any time; a `409` from the chat request now raises `ChatProxyError` instead of resending. Update the chat proxy with the provider: an older proxy has no `/v1/files/missing`.

## [2.38.0] - 2026-11-06

### Changed
- Send a file whose `asset_hash` the chat proxy has by that hash, without reading it (`proxy`), and set `asset_hash` with the `asset_uri` the chat proxy gives a file.

## [2.37.0] - 2026-11-06

### Added
- Add the chat proxy (`kiarina.agi.chat_proxy`, `chat-proxy` extra, `kiarina-chat-proxy` command), an HTTP server that runs requests on its own chat models, and the `proxy` chat provider (`chat-provider-proxy` extra) that calls it. Messages, provider state, tool infos, cost records, and chat provider errors cross it as kiarina's own types, and media files are sent once by their SHA-256 (the proxy answers `409` with the hashes it lacks). A container can use `codex` and `claude_code` with the host's subscription logins this way.
- Add the `gpt-6.1-terra`, `claude-haiku-5-5`, `vclaude-haiku-5-5`, and `gemini-4-argon` chat model presets.
- Add `extended_cost_threshold_tokens`, `extended_input_cost_multiplier`, and `extended_output_cost_multiplier` to the `anthropic` provider settings, to record Claude Haiku 5.5's 5x price for a prompt over 100K tokens (cache reads and writes included).
- Add the `codex-gpt-6.1-terra` and `claude-code-haiku-5-5` chat model presets, and give `codex-gpt-6.1-sol` the 500K context window of Codex's model list.
- Add `extra_instruction` to the `claude_code` provider settings: text sent at the end of the user turn, after the request to respond (`claude-code-haiku-5-5?extra_instruction=(...)`).

### Changed
- Update the provider defaults to current models, with their windows and prices: `openai` GPT-6.1 Sol, `anthropic` and `anthropic_vertex` Claude Haiku 5.5 (`temperature` omitted, and `anthropic_vertex` on `global`), `google` Gemini 4 Argon, and `codex` the 500K window. A provider used without a preset now records these prices.
- Tell the model in the `<messages>` transcript's instructions (`claude_code`) to reply in plain text, without the transcript's XML tags. Claude Haiku 4.5 sometimes ended its replies with `</ai_message>`.
- Raise `SafetyError` instead of `RuntimeError` when Claude Code reports that the model's safeguards flagged the message (`claude_code`), with the full text, the `Details` value as `category`, and `request_id`. Add the optional `category` and `request_id` attributes to `SafetyError`.
- Send `qwen3-embedding-8b` as the model name of the `qwen3-embedding-8b-mxfp8` text embedding preset, the name kiapi serves on `/v1/embeddings`. Its embedding space id changes with the model name.
- Split text at 4,096 tokens in the `qwen3-embedding-8b-mxfp8` text embedding preset. Long inputs slow down faster than their length on kiapi.
- Give the `claude_code` provider and the `claude-code-*` chat model presets the 1M context window of the API (`token_count_limit` 872K, as `anthropic`). The subscription's Claude Code took a 305K-token prompt with the plain `claude-opus-5-5`, but the presets stopped prompts over 112K before sending them.
- Keep the maximum the vendor names with a context overflow (`prompt is too long: N tokens > M maximum`) on `TokenOverflowError` as the optional `limit`, and in its message (`claude_code`, `anthropic`). Only the token count was kept, so the window that refused the prompt was lost.

### Removed
- Remove the `claude-haiku-4-5`, `vclaude-haiku-4-5`, and `claude-code-haiku-4-5` chat model presets. Claude Haiku 5.5 replaces them.

## [2.36.1] - 2026-10-08

### Changed
- Show the `codex-*` and `claude-code-*` chat model presets in model lists.

## [2.36.0] - 2026-10-08

### Added
- Add the `codex` chat provider (`kiarina.agi.chat_provider_impl.codex`), which runs `codex app-server` with the local Codex login (a ChatGPT subscription). Install it with the `chat-provider-codex` extra.
  - Each request starts a new process and ephemeral thread, injects the conversation as raw Responses API items (`thread/inject_items`), and turns off Codex's own tools, instructions, and MCP servers.
  - The request ends when the first model response completes, with tool call requests left unanswered, so the caller runs the tools and the model gets no second request.
  - With `thread_reuse` (default on), the process and thread are kept after a response, and the next request that extends the same history continues them, answering the held tool call requests or starting a new turn. Codex reads the prompt cache only within a thread. `thread_idle_timeout` and `max_live_threads` limit the kept threads.
  - The model entry is copied from Codex's cached model list with direct tool calls, because new models otherwise call tools only from a JavaScript cell.
- Add the `claude_code` chat provider (`kiarina.agi.chat_provider_impl.claude_code`), which runs Claude Code through the Claude Agent SDK with the local Claude login (a Claude subscription). Install it with the `chat-provider-claude-code` extra.
  - Each request starts a new session, sends the conversation as `<messages>` XML with one content block per message, turns off Claude Code's own tools and settings, and stops after the first model turn (`max_turns=1`).
  - A cache breakpoint on the last message lets the next request, which only appends, read the conversation from the prompt cache.
  - Inherited `ANTHROPIC_*` and `CLAUDE_CODE_*` environment variables are cleared, so an API key or a host Claude Code session does not take over the login.
- Add hidden chat model presets for the two providers, which record zero cost: `codex-gpt-6-astra`, `codex-gpt-6.1-sol`, and `codex-gpt-6-luna`, and `claude-code-sonnet-5-5`, `claude-code-opus-5-5`, `claude-code-fable-5-1`, and `claude-code-haiku-4-5`. The `codex` and `claude_code` aliases point to `codex-gpt-6.1-sol` and `claude-code-opus-5-5`.
- Add `ChatProviderState`, `find_chat_provider_state`, `collect_message_states`, `compute_history_hash`, `compute_message_hashes`, and `CHAT_PROVIDER_STATE_KEY` to `kiarina.agi.chat_provider`: the convention for a chat provider to keep state on the `AIMessage` it returns (in `metadata["chat_provider"]`), with the hash of the history up to that message, and to use it only while the history still matches.
- `anthropic` and `anthropic_vertex` keep thinking blocks and send them back unchanged with their turn, as the models with thinking always on ask for.
- `openai` (Responses API) asks for encrypted reasoning items and sends them back with their turn. `carry_reasoning` turns it off.
- `google` keeps the thought signatures of function calls and text and sends them back, instead of the signature bypass where one was kept.
- Add `to_transcript` and `Transcript` to `kiarina.agi.chat_content`, which flatten messages into a system prompt and `<messages>` XML, as one text or as one part per message.

### Changed
- Require `kiarina-agi-data>=2.36.0`, for `BaseMessage.metadata`.

### Changed (BREAKING)
- Rename the `google_genai` chat provider to `google` (`kiarina.agi.chat_provider_impl.google`, `GoogleChatProvider`, `GoogleChatProviderSettings`, `create_google_chat_provider`), its settings prefix to `KIARINA_AGI_CHAT_PROVIDER_IMPL_GOOGLE_`, and its extra to `chat-provider-google`, so chat providers are named after what they call, like the `google` text embedding provider.

## [2.35.0] - 2026-10-07

### Added
- Add the `qwen3.8-27b` chat model preset for the kiapi Qwen3.8-27B model (without thinking).
- Add the `google_genai` chat provider (`kiarina.agi.chat_provider_impl.google_genai`), which calls Gemini with the google-genai SDK directly instead of LangChain, through the Gemini API or Vertex AI, with the same settings as `lc_google_genai`. Install it with the `chat-provider-google-genai` extra.
  - `SAFETY`, `PROHIBITED_CONTENT`, `BLOCKLIST`, `SPII`, `RECITATION`, and image safety finish reasons, and blocked prompts, raise `SafetyError`. `lc_google_genai` only checked for `safety` in the finish reason.
  - Function calls replayed to Gemini 3 carry the thought signature bypass, as `lc_google_genai` did, because `AIMessage` does not keep signatures.
  - Function calls and function responses carry the tool call id, as Gemini requires them to match by id and name.
- Add the `anthropic` chat provider (`kiarina.agi.chat_provider_impl.anthropic`), which calls the Anthropic SDK directly instead of LangChain, with the same settings as `lc_anthropic`. Install it with the `chat-provider-anthropic` extra.
  - A `refusal` stop reason raises `SafetyError`. `lc_anthropic` checked for a `safety` stop reason, which the API does not return.
  - A `model_context_window_exceeded` stop reason raises `MaxTokenError`.
  - Retries are left to the SDK (`max_retry_count`), so a failed stream is no longer restarted after chunks were yielded. The token count check is never retried.
  - For models that reject forced tool choice (Claude Sonnet 5.5, Opus 5.5, and Fable 5.1), a `tool_choice` of `any` or a tool name falls back to `auto`, and the last user turn asks the model to call a tool.
- Add the `anthropic_vertex` chat provider (`kiarina.agi.chat_provider_impl.anthropic_vertex`), which calls Claude on Vertex AI with the Anthropic SDK. Install it with the `chat-provider-anthropic-vertex` extra.
  - Token counting goes through Vertex AI, so no Anthropic API key is needed. `token_count_model_name` defaults to `model_name`.
  - The project comes from `kiarina.lib.google` settings, the credentials, or the default credentials and `GOOGLE_CLOUD_PROJECT`.
- Add the `openai` chat provider (`kiarina.agi.chat_provider_impl.openai`), which calls the OpenAI SDK directly instead of LangChain. It supports the Chat Completions API and the Responses API through `endpoint_type`, with the same settings as `lc_openai` except `tiktoken_model_name`. Install it with the `chat-provider-openai` extra.
  - The endpoint follows `endpoint_type` only. Unlike `lc_openai`, a PDF input does not switch Chat Completions requests to the Responses API; Chat Completions sends PDFs as `file` parts.
  - Responses API requests detect `max_output_tokens` and `content_filter` incompletions and raise `MaxTokenError` and `SafetyError`.
  - `temperature` accepts `None` to omit it, for models that reject a custom temperature such as GPT-6 Astra.
- Add `kiarina.agi.chat_content`, which converts message contents and files into provider content parts without depending on LangChain. It provides `MediaConverter`, `ContentPart`, `ContentParts`, and `from_contents`.

### Changed (BREAKING)
- Update the chat model presets to the current models (checked 2026-10-07). Removed presets: `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.4-mini`, `gpt-5.4-nano`, `claude-sonnet-5`, `claude-opus-5`, `claude-fable-5`, `vclaude-sonnet-5`, `vclaude-opus-5`, `vclaude-fable-5`, and `gemini-3.6-flash`.
  - OpenAI: `gpt-6-astra`, `gpt-6.1-sol`, and `gpt-6-luna`. `gpt-6-luna` is the named successor of `gpt-5.4-nano`, which is deprecated. GPT-6 has no Terra tier, and `gpt-6-luna` is cheaper than `gpt-5.4-mini` with a larger context.
  - Anthropic: `claude-sonnet-5-5`, `claude-opus-5-5`, and `claude-fable-5-1`, and the same models as `vclaude-*`. Claude Sonnet 5 pricing is corrected to $2/$10 per MTok.
  - Google: `gemini-3.8-flash`, which replaces `gemini-3.6-flash` (retired on Vertex AI on 2026-11-19) at the same list price.
  - `claude-haiku-4-5` and `vclaude-haiku-4-5` allow 64K output tokens.
  - The `vclaude-*` presets use the `global` Vertex AI location, because the Claude 5 series is not served from `us-east5`.
  - The `llm`, `vlm`, and `openai` aliases resolve to `gpt-6.1-sol`, `anthropic` to `claude-sonnet-5-5`, and `omni` and `google` to `gemini-3.8-flash`.

### Changed
- Every chat model preset uses the SDK providers (`openai`, `anthropic`, `anthropic_vertex`, and `google_genai`) instead of the `lc_*` providers.

### Removed (BREAKING)
- Remove the LangChain chat providers `lc_openai`, `lc_anthropic`, `lc_anthropic_vertex`, and `lc_google_genai`, the `kiarina.agi.langchain_chat_provider` package (including `LangChainMediaConverter`), and the `chat-provider-lc-*` extras. Use the `openai`, `anthropic`, `anthropic_vertex`, and `google_genai` providers instead. `langchain` and `langchain-core` are no longer dependencies.
- Remove the `lc_google` chat provider preset, which pointed to a module that does not exist.

## [2.33.0] - 2026-09-24

### Changed (BREAKING)
- Replace the `qwen3.6` and `qwen3.6-fast` chat model presets with `qwen3.8-flash-next` and `qwen3.8-flash-next-fast`. Both call the kiapi `qwen3.8-flash-next` model (Qwen3.8-Flash-Next), with and without thinking. The `local` alias now resolves to `qwen3.8-flash-next-fast`. kiapi is dropping `qwen3.6-27b`.

## [2.28.0] - 2026-09-05

### Changed
- Support OpenAI Python 3.x.
- Support Anthropic Python 1.x.

## [2.22.1] - 2026-08-16

### Changed
- Set the `qwen3.6`, `qwen3.6-fast`, and `qwen3-omni` costs to zero. Local models incur no API charge, and the `lc_openai` provider defaults are not zero.

## [2.19.0] - 2026-07-27

### Added
- Add prefix text for converted file bundle media in chat messages.

### Fixed
- Support OpenAI tiered pricing and prompt cache write costs in cost records.

## [2.17.0] - 2026-07-26

### Changed
- Update chat model presets and aliases for current OpenAI, Anthropic, and Google models.

### Fixed
- Omit the deprecated `temperature` parameter from Claude 5 requests.

## [2.8.0] - 2026-07-08

### Changed
- Update `LCAnthropicVertexChatProvider` to use `get_cloud_options` from `kiarina-lib-google`.
- Use `kiarina-lib-google` to resolve Google Gen AI client options for Google chat and text embedding providers.

## [2.7.0] - 2026-07-06

### Added
- Add the `kiarina-agi-text` package.

### Changed
- Expand the package README with dependencies, installation, usage, configuration, and public API references.
- Add an `all` extra and consolidate optional dependency documentation.
- Add concrete type annotations to package tests and remove file-wide mypy suppressions.
- Add the GPT-5.5 chat model preset and remove obsolete OpenAI presets.
- Select chat model helper tests through `KIARINA_AGI_TEXT_TEST_CHAT_MODEL`, default to the mock model, configure verbose parallel retries and timeouts, use a smaller text fixture, and hide unsupported chat model presets.
- Show the selected chat model in pytest output and load package test variables from `.env.vscode` in VS Code.
- Move manually run chat and token overflow checks from skipped tests to package scripts.
- Enable targeted costly tests through `KIARINA_TEST_COSTLY`, the test task, and package Make shortcuts.

### Fixed
- Allow chat helpers to create a run context when one is not provided.

## [2.6.0] - 2026-07-03

### Added
- Add chat logging, chat models, chat providers, and text embedding APIs.
- Add optional Anthropic, Google, OpenAI, and mock implementations.
