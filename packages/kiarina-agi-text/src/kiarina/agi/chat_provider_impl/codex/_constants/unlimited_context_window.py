UNLIMITED_CONTEXT_WINDOW = 1_000_000_000
"""
The context window Codex is told, so that it never summarizes the conversation.

Codex has no switch for that: it compacts at 90% of the window at the latest. The
model's server still refuses an input over its own limit.
"""
