# Release `v0.1.0` — Notes & Publish Runbook

> **Historical record; do not run it again.** `0.1.0` was published to PyPI and later yanked, and its `v0.1.0` tag was never created. The OpenClaw plugin planned with it was never published and has been removed; see [ACP setup](ACP_SETUP.md).

## Release Notes (copy-ready for GitHub Release)

`claude-harness-acp v0.1.0` is the initial alpha release of the Claude-first Agent Client Protocol (ACP) coding agent.

### Highlights
- **Universal ACP stdio server (`harness-acp`)**: Compatible with `agent-client-protocol>=1.0` (`PROTOCOL_VERSION=1`), implementing `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`, and `session/close`.
- **Standalone CLI (`harness`) & embeddable Python API (`harness`)**: Supports `claude-opus-4-8` (`opus`), `claude-sonnet-4-6` (`sonnet`), and `claude-haiku-4-5` (`haiku`), SQLite WAL session persistence (`--session-id`, `--db`), MCP tool loading (`--mcp`), and non-interactive gating (`--yes`).
- **Structural reliability guarantees**: Guaranteed `tool_result` per `tool_use` across cancellation, denial, timeout, and errors; per-turn message deepcopy isolation; crash-resume reconciliation; frozen tool declarations with sliding prompt-cache breakpoints.

### Verification Status Before Publish
- Offline test suite (`python -m pytest -q`) and Python wheel/sdist build + `twine check` are verified in CI and locally.
- Live Anthropic API smoke test (`harness "say hello"` with `ANTHROPIC_API_KEY`) and the PyPI package name availability check are credential-gated and must be run at publish time.

---

## One-Shot Publish Runbook (Windows PowerShell)

Run from the repository root (`claude-harness-acp`) on a clean `main` checkout:

```powershell
# 0. Confirm clean main and up-to-date checkout
git status
git pull origin main

# 1. Optional live Anthropic API smoke test (requires ANTHROPIC_API_KEY)
$env:ANTHROPIC_API_KEY = "<your-anthropic-api-key>"
harness --model haiku "say hello"

# 2. Build and verify Python artifacts
if (Test-Path dist) { Remove-Item -Recurse -Force dist }
uv build
uv run --with twine twine check dist\*

# 3. Upload Python package to PyPI (requires PyPI API token via ~/.pypirc or TWINE_PASSWORD)
uv run --with twine twine upload dist\*

# 4. Tag v0.1.0 and create the GitHub Release
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0
gh release create v0.1.0 --title "v0.1.0" --notes-file docs\RELEASE_v0.1.0.md
```
