# Update Chat Model Presets

Procedure for updating the `kiarina-agi-text` chat model presets.

## Scope

The primary files are:

- `packages/kiarina-agi-text/src/kiarina/agi/chat_model/_settings.py`
- `packages/kiarina-agi-text/src/kiarina/agi/chat_model/_types/chat_model_specifier.py`

When a preset is replaced, also move the provider implementations' standalone defaults (`chat_provider_impl/*/_settings.py`) that name the old model to its successor. Do not move a default to a different model line unless explicitly requested. Do not change public APIs or settings schemas solely for a preset update.

## Procedure

### 1. Research official information

Confirm the following from each provider's primary documentation:

- model ID used by the API
- availability and preview, deprecated, or shutdown status
- context window and maximum output tokens
- standard input, cached input, cache write, and output prices
- image, audio, video, and PDF support
- tool calling, built-in tool, and endpoint constraints
- successor models and migration paths

Record the date checked and source URLs in the working notes. Do not rely only on search results or comparison articles; cross-check the provider's model, pricing, deprecation, and migration documentation.

Primary references:

- [OpenAI Models](https://developers.openai.com/api/docs/models)
- [Anthropic Models Overview](https://platform.claude.com/docs/en/about-claude/models/overview)
- [Gemini Latest Models](https://ai.google.dev/gemini-api/docs/latest-model)
- [Gemini Deprecations](https://ai.google.dev/gemini-api/docs/deprecations)

### 2. Select the preset set

Review the role of existing presets instead of only adding new models.

An older model can be removed when a newer model meets all of these conditions:

- the provider identifies it as the successor or migration target
- its standard price is the same or lower
- its primary performance is the same or better
- it does not lose context, output, modality, or tool capabilities
- it has equivalent or better availability

Keep an older model when it retains a distinct role such as lower price, lower latency, or a unique modality. Do not retain preview, invite-only, or specialized models when a current general-purpose model replaces their unique capability.

Assign aliases only to stable presets intended for normal use. Ensure no alias refers to a removed preset.

Each model line has an alias that points to its latest preset (`gpt-sol`, `claude-opus`, `vclaude-opus`, `gemini-flash`, `codex-gpt-sol`, `claude-code-opus`, and so on). Move the line's alias to a new version when it replaces the old one, so callers that name the line follow without changes.

### 3. Update settings

Register the model-specific values in `ChatModelSettings.presets`.

| Field | Rule |
| --- | --- |
| `model_name` | Official model ID sent to the API |
| `context_window` | Context limit documented by the provider. For `claude-code-*` and `codex-*`, what the runtime accepts, which can differ from the API's (`docs/concepts/chat-providers.md`) |
| `max_output_tokens` | Output limit documented by the provider |
| `token_count_limit` | Input limit that reserves output and operational headroom |
| cost fields | Standard prices in microdollars per 1K tokens |
| `input_enabled` | Enable only modalities accepted by the provider |
| `endpoint_type` | Select the endpoint required by the model |
| `vertex_ai_location` | A location where the Vertex AI model is served, such as `global` |
| `visible` | Consider `False` for preview, specialized, or fallback-constrained models |

Multiply `$/MTok` by 1,000 to convert it to microdollars per 1K tokens. For example, `$3/MTok` becomes `3_000`.

Enable settings representing long-context surcharges only when the model actually has an additional charge. Do not enable them when the full context uses standard pricing.

For OpenAI GPT-6 presets, prompts over 272K input tokens apply a 2x input and 1.5x output multiplier to the full request. Cache writes cost 1.25x the uncached input rate. Use input tokens including cache reads and cache writes when evaluating the threshold.

Search for references to removed presets in types and documentation.

```bash
rg 'old-model-name' packages/kiarina-agi-text docs
```

### 4. Do not add settings tests

Do not add tests that only fix the preset values of `ChatModelSettings`. Such tests duplicate the settings values and require both declarations to change for every model update.

Verify API compatibility for new presets through the addition-only API tests. When changing provider logic such as cost calculation, test the provider behavior instead of the settings values.

### 5. Run addition-only API tests

With every model update, raise the floors of the bundled CLIs in `kiarina-agi-text` to their latest releases: `openai-codex-cli-bin` (Codex) and `claude-agent-sdk` (Claude Code), and upgrade them in `uv.lock` (`uv lock --upgrade-package openai-codex-cli-bin --upgrade-package claude-agent-sdk`). An older bundled CLI can list a new model and still be refused: Codex 0.163.0 listed GPT-6.2 Sol, but the server answered `model_not_found` ("not supported when using Codex with a ChatGPT account"), and 0.170.0 was accepted. The subscription presets run the bundled CLI unless `codex_bin` or `cli_path` is set, so the Codex or Claude Code installed on the machine does not prove that a preset works.

For a new `codex-*` preset, check that the bundled Codex lists the model, and take the context window and default reasoning effort from that list.

```bash
.venv/lib/python3.12/site-packages/codex_cli_bin/bin/codex debug models | jq '.models[] | {slug, context_window, max_context_window, default_reasoning_level}'
```

For a Claude model, check once whether it accepts forced tool choice (`test_info_any`) and add it to `NO_FORCED_TOOL_CHOICE_MODEL_PREFIXES` when it answers 400.

Run the costly chat model helper tests for each new preset only when adding that preset. Do not run them for price-only changes or routine regression tests.

For high-priced presets (such as GPT-6 Astra or Claude Fable), do not run the helper tests. Send one request with a few output tokens to confirm the model ID and settings are accepted, and test behavior with a cheaper model of the same provider and provider path.

```bash
KIARINA_AGI_TEXT_TEST_CHAT_MODEL=<preset-name> \
mise run test kiarina-agi-text --no-pytest-args --costly --path tests/chat_model/_helpers/
```

`--no-pytest-args` ignores the package's entire `.pytest-args` file. This also disables `--reruns`, preventing pointless retries of compatibility errors from newly added models.

When multiple presets are added, run the command separately for every preset. Run them sequentially by default to avoid unnecessary API load and rate limits.

This test covers the invoke, stream, tool calling, parallel tool calling, supported file input, and simulated file output paths.

On macOS, run the `claude-code-*` tests from a desktop session. Claude Code keeps its login in the login keychain, which an SSH session cannot read, so every test fails with "Not logged in" there.

If credentials are unavailable, resolve authentication separately before evaluating the model settings. Do not treat a pre-authentication failure as a model compatibility result. Never store secrets in the repository or test output.

Billing and quota failures are not model results either: the Gemini API answers `402 RESOURCE_EXHAUSTED` when its prepayment credits are depleted, and Vertex AI answers `429` when the project has no quota for the base model. Check another preset of the same provider to tell them apart. The `anthropic_vertex` provider retries a `429` up to `max_retry_count` times, which keeps a run going for many minutes; set `KIARINA_AGI_CHAT_PROVIDER_IMPL_ANTHROPIC_VERTEX_MAX_RETRY_COUNT=0` for these tests.

See [Pytest Markers](../playbooks/pytest-markers.md) for the costly marker and [External Service Tests](../playbooks/external-service-tests.md) for external API tests and authentication.

### 6. Run package and repository checks

After the costly tests, run the regular package tests and repository checks.

```bash
mise run test kiarina-agi-text
make
git diff --check
```

The costly tests are addition-only, but run the regular package tests and `make` for model additions, removals, and price changes.

### 7. Review the final diff

Before completion, confirm that:

- researched values match the configured values
- lower-cost models with a distinct role were not removed accidentally
- deprecated or superseded presets are gone
- every alias resolves to an existing preset
- no provider implementation default names a replaced model, and none moved to a different model line unintentionally
- public APIs and settings schemas have no unnecessary changes
- addition-only API tests succeeded for every new preset
- package tests and `make` succeeded
- the floors of `openai-codex-cli-bin` and `claude-agent-sdk` are their latest releases, and `uv.lock` resolves them

An application that uses the subscription presets pins the bundled CLIs in its own lockfile, so a raised floor reaches it only when it upgrades them. Upgrade both packages in the application's lockfile together with the `kiarina-agi-text` upgrade and redeploy it.

## Current Preset Set

Checked on 2026-12-22.

- OpenAI: GPT-6.3 Astra (top tier), GPT-6.2 Sol (`llm`, `vlm`, and `openai` aliases), GPT-6.1 Terra (between Sol and Luna), and GPT-6 Luna (lowest cost). GPT-6.3 Astra replaced GPT-6.2 Astra at the same price. GPT-6 Luna replaced GPT-5.4 Mini and Nano.
- Anthropic: Claude Sonnet 5.6 (`anthropic` alias), Opus 5.6 (they replaced Sonnet 5.5 and Opus 5.5 at the same prices; Opus 5.6 needs 30-day data retention), Fable 5.2 (hidden; it replaced Fable 5.1 at a lower price), and Haiku 5.5 (lower cost; it replaced Haiku 4.5), each also as a hidden `vclaude-*` preset on the `global` location. Haiku 5.5 is priced 5x for a prompt over 100K tokens (cache reads and writes included), set with `extended_cost_threshold_tokens`; the other presets set it to `None`.
- Google: Gemini 4 Carbon (top tier; it replaced Gemini 4 Argon, which is deprecated and routed to Carbon), Gemini 4 Neon (between Carbon and Helium), Gemini Helium, Gemini 3.8 Flash (`google` and `omni` aliases), and Gemini 3.5 Flash-Lite (lower cost). Gemini 3.8 Flash has an introductory price until the end of December 2026; the preset uses the regular price after it. Gemini 4 Hydrogen (the price of Helium, which is newer) and Gemini 3.6 Flash (an earlier Flash at the same price) are not presets. From 2027-01-12, cache writes of all Gemini 4 models cost 1.25x the input price; the `google` provider does not record cache writes yet.
- local: Qwen3.8-Flash-Next with and without thinking (`local` alias), Qwen3.8-27B, and Qwen3-Omni on kiapi, at zero cost.
- Subscriptions, all shown, at zero cost (they use the subscription quota instead, and need the local Codex and Claude Code logins): `codex-gpt-6.3-astra`, `codex-gpt-6.2-sol`, `codex-gpt-6.1-terra`, and `codex-gpt-6-luna` (Codex, with Codex's default reasoning effort for each; `codex` alias on GPT-6.2 Sol), then `claude-code-sonnet-5-6`, `claude-code-opus-5-6`, `claude-code-fable-5-2`, and `claude-code-haiku-5-5` (Claude Code; `claude_code` alias on Opus 5.6). They mirror the API presets of the same models. Their context windows are the subscription's, not the API's: Codex's model list (`codex debug models`) gives GPT-6.1 Terra 500K and the other GPT-6 models 272K by default. GPT-6.2 Sol uses its `max_context_window` of 872K, measured up to 860K (`docs/concepts/chat-providers.md`).
- Provider defaults (the settings of a provider used without a preset) follow one current model each: `openai` GPT-6.2 Sol (its endpoint and temperature defaults stay, since the local presets rely on them), `anthropic` and `anthropic_vertex` Haiku 5.5 (`global`), `google` Gemini 4 Carbon, `codex` GPT-6.2 Sol, and `claude_code` Sonnet 5.6.
- GPT-6.2 Sol and Astra fail `test_tool_infos_parallel` on the API too: asked for the weather and the news with no place, they call only `get_news` (GPT-6.1 Sol called both). Read it as the model's judgment.
- The addition-only helper tests fail `test_tool_infos_not_parallel` on every `claude-code-*` preset (the forced tool choice is only an instruction, and the model calls both tools) and `test_tool_infos_parallel` on every `codex-*` preset (Codex calls one tool per turn). Read these two as provider behavior, not a model incompatibility.
- Prices are list prices. Temporary promotional prices are not used.
