# Send strict tools on Anthropic models that reject forced tool choice

**Done when:** the `anthropic` provider sends `strict: true` on its tools whenever a tool call is
asked for (`tool_choice` is `any` or a tool's name) but the model rejects forced tool choice, a
release carries it, and the downstream override described below is removed.

## Background

Claude Opus 5.5, Sonnet 5.5, Fable 5.1/5.2 and Mythos 5.1/5.2 reject `tool_choice` `any` and
`tool` with a 400, whatever the thinking settings
(https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools, "Forcing tool use").
For these models the `anthropic` provider sends `auto` and asks for the call in the last user turn
(`append_tool_choice_instruction`). The tools are sent without `strict`, so the call's input is
not held to the schema.

This broke structured output in practice (2026-12-21): with `generate_model` and a Pydantic model
whose only field is `text`, Opus 5.5 returned `{"parameter": "..."}` in 1 of 4 real API calls,
and validation failed. The same documentation page recommends strict tool use for "tool inputs
that match your schema" on these models.

A downstream app (the Spirits Garden cognition node) works around it with its own provider,
registered through `chat_provider_registry`: `StrictAnthropicChatProvider`, a subclass of
`AnthropicChatProvider`. With it, real API calls passed 8 of 8 on `claude-opus` and 8 of 8 on
`gpt-sol` (unaffected), and 8 strict requests covering every downstream schema, the largest
with 10 tools, were accepted.

The override depends on private methods of `AnthropicChatProvider` (`_run_stream`, `_run_invoke`,
`_check_token_overflow`), so it can break silently when this package changes. This task moves
the behavior here so the override can go.

## What the override does (move it into `AnthropicChatProvider`)

- Only when tools are sent, the caller asked for a call (`ctx.tool_choice` is not `None` or
  `auto`), and the request falls back to `tool_choice` `auto` (the model rejects forced choice),
  send every tool with `strict: true`.
- Convert each tool's `input_schema` to the strict form with the Anthropic SDK's
  `transform_schema` (it sets `additionalProperties: false` and moves unsupported constraints such
  as `maxLength` into the description). Pydantic validation on our side still checks them.
- If the API rejects the strict request with a 400 before any output, log a warning and send
  the same request once more without `strict`, as today.
- Leave every other request unchanged: turns that do not ask for a call, and models that still
  accept forced choice.

The natural place is `create_request` (setting `strict` and the schema) plus the run path (the
one retry without `strict`).

## To do

- Implement the above in `packages/kiarina-agi-text` (`chat_provider_impl/anthropic`).
- Tests with a fake API that, without `strict` and without forced choice, returns the call's
  input under a wrong field name (as Opus 5.5 did). Check that they fail when the change is
  removed. Also cover: a strict 400 falls back once; requests that do not ask for a call, and
  models that accept forced choice, are sent unchanged.
- One real API check per model family, kept small: an Opus 5.5 `generate_model` round trip, and
  a model that accepts forced choice to confirm it is untouched.
- Release, add the change to `CHANGELOG.md`.
- Downstream: bump the dependency in the Spirits Garden cognition node and delete its override
  (`impl/chat_provider_impl/anthropic/` and `_setup_chat_providers` in `setup_cognition_node.py`),
  then run its tests and a small real API check. That repository's own rules apply to that step.

## Out of scope

Switching structured output to JSON outputs (`output_config.format`) and separating it from the
chat model are in [structured-output-via-json-output.md](structured-output-via-json-output.md).
This task only promotes the strict tools fix that is already proven downstream.

## Notes

- `anthropic_vertex` is not covered by the downstream override. Decide whether to apply the same
  change there; it shares the request building.
- Downstream report with the real API runs and the list of affected call sites (gesture
  translation, dreams, episode consolidation, reflection, the sleep phases): Spirits Garden
  `reports/2026-12-21-anthropic-strict-structured-output.md`.
