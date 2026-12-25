# Contributing to `claude-harness-acp`

Contributions to the Python ACP agent (`src/harness/`) are welcome.

## Prerequisites

- **Python 3.11+** (tested on 3.11 and 3.12)

## Local Setup

```bash
git clone https://github.com/abishekvr0910/claude-harness-acp.git
cd claude-harness-acp
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

python -m pip install -e ".[dev]"
```

## Running Tests

All default checks run **100% offline ($0, no `ANTHROPIC_API_KEY` required)**.

```bash
# Full offline suite (against scripted FakeProvider)
python -m pytest -q

# Critical invariant & cache-prefix regression checks
python -m pytest tests/test_invariant.py tests/test_cache_stability.py -q
```

Notes:
- `tests/test_mcp_live.py` spawns `tests/_mcp_echo_server.py` (which uses the optional `mcp` SDK) and skips cleanly if `mcp` is not installed.
- Optional lint check (configured under `[tool.ruff]` in `pyproject.toml`, line length 100, `py311`):
  ```bash
  ruff check src tests
  ```

### Optional live Anthropic smoke test (opt-in, billed)

```bash
# Needs ANTHROPIC_API_KEY
harness --model haiku "say hello"
```

Never commit `.env`, `*.token.json`, or API keys.

## Core Invariants to Preserve

Every change must uphold the harness's structural guarantees:

1. **One `tool_result` per `tool_use` (always):** Denial, cancellation, timeout, or tool exception must still emit a synthetic `is_error` `tool_result`. Never weaken `tests/test_invariant.py`.
2. **Prompt-cache discipline & turn isolation:** Tool declarations stay frozen per conversation, restored system prompts remain byte-identical, and per-turn hooks/injectors receive a deep copy (`tests/test_cache_stability.py`).
3. **Fail-closed boundaries:** Unknown model IDs passed via ACP `session/new` `_meta` must be rejected loudly (`tests/test_acp_server.py`); persistence must fail closed and reconcile interrupted tool calls on resume (`tests/test_hardening_resume.py`, `tests/test_hardening_acp_recovery.py`).
4. **No host coupling in core:** `src/harness/` speaks standard ACP/MCP and must not depend on OpenClaw-specific code.
5. **Version alignment:** Keep `pyproject.toml` and `src/harness/__init__.py` (`__version__`) in sync (`src/harness/acp/server.py` reads `__version__` dynamically).

## Submitting a Pull Request

1. Open an issue first for breaking protocol, schema, or provider-contract changes.
2. Keep PRs focused, use clear commit messages (Conventional Commits preferred: `feat:`, `fix:`, `docs:`, `test:`, `chore:`), and keep local AI-assistant notes out of tracked files (`.gitignore` excludes them).
3. Ensure `python -m pytest -q` passes before requesting review.
