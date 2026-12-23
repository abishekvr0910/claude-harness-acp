# Changelog

All notable changes to `claude-harness-acp` are documented in this file.

## [0.1.0] - Unreleased (prepared for initial release)

### Added
- **Core agent loop (`src/harness/core/`)**: Claude-first tool-calling loop with structural `tool_result` pairing under denial, cancellation, timeouts, exceptions, and interrupted sessions; iteration budget controls; tool-call argument repair and coercion; context compression at session boundaries.
- **Claude provider (`src/harness/providers/`)**: Anthropic streaming provider supporting `claude-opus-4-8`, `claude-sonnet-4-6`, and `claude-haiku-4-5` with prompt-cache breakpoint management and adaptive thinking.
- **Built-in tools (`src/harness/tools/`)**: `read`, `edit`, `bash`, `glob`, and `grep`.
- **Middleware & persistence (`src/harness/hooks/`, `src/harness/session/`)**: Tool approval hooks, cost tracking, and SQLite WAL-backed `SessionStore` with crash-resume reconciliation.
- **ACP server (`src/harness/acp/`)**: `HarnessAgent` and `harness-acp` stdio entrypoint built on `agent-client-protocol>=1.0`, implementing `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, and `session/close` with `SessionConfigOptionSelect` model selection and fail-closed `_meta` model validation.
- **CLI & MCP client (`src/harness/cli.py`, `src/harness/mcp/`)**: Standalone `harness` CLI with `--session-id`, `--model`, `--system`, `--max-iterations`, `--yes`, `--db`, and `--mcp`.
- **OpenClaw adapter (`adapters/openclaw/`)**: TypeScript `openclaw-harness-acp` plugin (`v0.1.0`) driving `harness-acp` over ACP stdio with locate-not-bundle Python resolution.
- **Packaging & CI**: `pyproject.toml` metadata, MIT `LICENSE`, `CONTRIBUTING.md`, and GitHub Actions CI covering Ubuntu and Windows across Python 3.11/3.12 and the TypeScript adapter.
