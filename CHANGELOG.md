# Changelog

All notable changes to `claude-harness-acp` are documented in this file.

## [Unreleased]

### Removed
- The OpenClaw adapter (`adapters/openclaw/`). It was never published to npm. OpenClaw's own `@openclaw/acpx` plugin runs `harness-acp` directly.

### Added
- `docs/ACP_SETUP.md`: setup for OpenClaw, Zed and other ACP clients.

## [0.1.2] - 2026-12-25

### Fixed
- Chats were lost when the ACP server restarted, because it never announced `session/load`. It now does, replays the saved conversation to the client as the protocol requires, and keeps the chat's model. Before its first request after a reload, a long chat has its earlier, finished exchanges summarized; a last task that was interrupted is kept whole, so a very large one can still be over the model's limit.
- Context compression crashed with `IndexError` when the last message alone was larger than the recent-history budget.

### Changed
- Chats are no longer saved to `harness.db` in the current folder, where they could be committed by accident. The default is now one per-user file: `%LOCALAPPDATA%\claude-harness-acp\harness.db` on Windows, `~/Library/Application Support/claude-harness-acp/harness.db` on macOS, and `$XDG_STATE_HOME/claude-harness-acp/harness.db` (usually `~/.local/state`) on Linux. This applies to `harness`, `harness-acp` and `SessionStore()`.
  - `HARNESS_DB` and `--db` still override it. To continue a chat from an older version, run `harness --db harness.db --session-id <id>` in the folder where it was saved.
  - All projects now share that file, so a `--session-id` you choose yourself must be unique across projects.

## [0.1.1] - 2026-12-24

Upgrade from 0.1.0 is recommended: it has the security problems listed below.

### Security
- Over ACP, choosing "Deny" at a permission request still ran the tool. Only `allow_once` and `allow_always` approve now.
- Model text written to a terminal could use control characters to disguise the approval prompt. They are now escaped.
- `grep` could run an `rg`/`rg.exe` planted in the directory being worked on (Windows), without an approval prompt. ripgrep is now resolved from absolute `PATH` entries only, never from inside the working directory.
- The CLI approval prompt cut commands at 80 characters and hid `edit` contents. It now shows every argument in full, with control characters escaped.
- Piped stdin could answer the approval prompt when stdout was a terminal. Prompting now requires both stdin and stdout to be terminals.

### Fixed
- The ACP server ignored the session `cwd`; the built-in tools now act in it.
- `claude-haiku-4-5` (including the server's context compressor) was sent adaptive thinking, which it does not support.
- `--mcp` dropped every server with `mcp` 2.x. Both 1.x and 2.x work, and `mcp` is available as the `[mcp]` extra.
- The minimum `anthropic` version is now 0.47; 0.40 to 0.45 failed on every request.

## [0.1.0] - 2026-12-24

### Added
- **Core agent loop (`src/harness/core/`)**: Claude-first tool-calling loop with structural `tool_result` pairing under denial, cancellation, timeouts, exceptions, and interrupted sessions; iteration budget controls; tool-call argument repair and coercion; context compression at session boundaries.
- **Claude provider (`src/harness/providers/`)**: Anthropic streaming provider supporting `claude-opus-4-8`, `claude-sonnet-4-6`, and `claude-haiku-4-5` with prompt-cache breakpoint management and adaptive thinking.
- **Built-in tools (`src/harness/tools/`)**: `read`, `edit`, `bash`, `glob`, and `grep`.
- **Middleware & persistence (`src/harness/hooks/`, `src/harness/session/`)**: Tool approval hooks, cost tracking, and SQLite WAL-backed `SessionStore` with crash-resume reconciliation.
- **ACP server (`src/harness/acp/`)**: `HarnessAgent` and `harness-acp` stdio entrypoint built on `agent-client-protocol>=1.0`, implementing `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, and `session/close` with `SessionConfigOptionSelect` model selection and fail-closed `_meta` model validation.
- **CLI & MCP client (`src/harness/cli.py`, `src/harness/mcp/`)**: Standalone `harness` CLI with `--session-id`, `--model`, `--system`, `--max-iterations`, `--yes`, `--db`, and `--mcp`.
- **OpenClaw adapter (`adapters/openclaw/`)**: TypeScript `openclaw-harness-acp` plugin (`v0.1.0`) driving `harness-acp` over ACP stdio with locate-not-bundle Python resolution.
- **Packaging & CI**: `pyproject.toml` metadata, MIT `LICENSE`, `CONTRIBUTING.md`, and GitHub Actions CI covering Ubuntu and Windows across Python 3.11/3.12 and the TypeScript adapter.
