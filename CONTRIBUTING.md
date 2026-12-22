# Contributing to `claude-harness-acp`

Contributions are welcome for both the Python ACP agent (`src/harness/`) and the flagship OpenClaw adapter (`adapters/openclaw/`).

## Prerequisites

- **Python 3.11+** (tested on 3.11 and 3.12)
- **Node.js 22.19+** (only required when working on `adapters/openclaw/`)

## Local Setup

### Python package (`src/harness/`)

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

### OpenClaw adapter (`adapters/openclaw/`)

```bash
cd adapters/openclaw
npm ci
```

*(If you update dependencies in `adapters/openclaw/package.json`, refresh `adapters/openclaw/package-lock.json` with `npm install --package-lock-only` in the same PR so `npm ci` stays reproducible.)*

## Running Tests & Probes

All default checks run **100% offline ($0, no `ANTHROPIC_API_KEY` required)**.

### Python test suite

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

### OpenClaw adapter typecheck, build, and wire probes

Run from `adapters/openclaw/` (with the repo's Python virtualenv active or `python` on `PATH` with `claude-harness-acp` installed):

```bash
npm run typecheck             # tsc --noEmit against OpenClaw + ACP SDK types
npm run build                 # tsc -p tsconfig.build.json -> dist/
node probe-python-resolve.mjs # pure unit probe for Python resolution ($0)
node probe.mjs                # no-key ACP initialize + session/new handshake ($0)
node probe-roundtrip-fake.mjs # wire round-trip #1-#7 via HARNESS_PROVIDER=fake ($0)
```

### Optional live Anthropic smoke probe (opt-in, billed)

```bash
# Skips with exit 0 if ANTHROPIC_API_KEY is not set; uses claude-haiku-4-5
node probe-roundtrip.mjs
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
3. Ensure `python -m pytest -q` and, if touching `adapters/openclaw/` or `src/harness/acp/`, `npm run typecheck`, `npm run build`, and all three offline probes pass before requesting review.
