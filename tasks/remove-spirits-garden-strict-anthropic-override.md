# Remove the strict Anthropic override in Spirits Garden

**Done when:** the Spirits Garden cognition node depends on `kiarina-agi-text>=2.49.0` and its
`StrictAnthropicChatProvider` override is gone.

## Background

v2.49.0 moved the override's behavior into `AnthropicChatProvider` (and `anthropic_vertex`, which
inherits it): when a tool call is asked of a model that rejects forced tool choice, tools are sent
with `strict: true`, and a strict `400` falls back once to the plain request. Real API check
(2026-12-21): `generate_model` on `claude-opus` passed 3 of 3, `claude-haiku` (forced choice) 1 of 1.

## To do (in the Spirits Garden repository, under its own rules)

- Bump the cognition node's kiarina dependency to 2.49.0.
- Delete `projects/cognition-node/src/spirits_garden/cognition_node/impl/chat_provider_impl/anthropic/`,
  its tests, and `_setup_chat_providers` in `setup_cognition_node.py`.
- Run its tests and a small real API check (`claude-opus` structured output).
- Then delete this file and its line in `AGENTS.md`.
