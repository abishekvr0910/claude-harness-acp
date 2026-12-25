# claude-harness-acp

A **universal ACP coding agent** — a focused, Claude-first tool-calling loop that **any
[ACP](https://agentclientprotocol.com)-capable host can drive**, and that you can also run from
the CLI or embed directly as a Python library.

The universality lives at the protocol: the agent serves standard ACP (`agent-client-protocol>=1.0`,
JSON-RPC over stdio) with **zero host coupling**, so any ACP client (such as Zed or an adapter
plugin) drives the same artifact. OpenClaw is the first adapter in
[`adapters/openclaw/`](adapters/openclaw/), not a runtime dependency.

## Quickstart

### 1. Install

```bash
pip install claude-harness-acp            # add "[mcp]" for --mcp support

# Or from source:
git clone https://github.com/abishekvr0910/claude-harness-acp.git
cd claude-harness-acp
python -m pip install -e .
```

Set your Anthropic API key:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

### 2. Run directly from the CLI

```bash
# Single task (defaults to claude-opus-4-8; aliases: opus, sonnet, haiku)
harness "Summarize the repository layout and list the main entry points"

# Choose a model, name the session, and resume it later
harness --model sonnet --session-id my-task "Inspect src/harness/cli.py and suggest tests"
harness --model sonnet --session-id my-task "Implement the first test"
# Session ids are shared by all your projects: reusing one continues that chat

# Attach external MCP tools from an mcpServers JSON file
harness --mcp mcp.json "List available MCP tools"
```

Gated tools (`edit`, `bash`) prompt interactively when stdin and stdout are both terminals, and
are denied otherwise unless `--yes` is passed. `read`, `glob` and `grep` run without a prompt and
can read any file your user account can. Run `harness --help` for all flags.

Chats are saved unencrypted in one per-user file, not in your project:
`%LOCALAPPDATA%\claude-harness-acp\harness.db` on Windows, `~/Library/Application Support/claude-harness-acp/harness.db`
on macOS, `~/.local/state/claude-harness-acp/harness.db` on Linux. Set `HARNESS_DB` or pass `--db`
to use another file.

### 3. Drive it over ACP (any ACP host)

Point any ACP-capable client at the `harness-acp` stdio command:

```bash
harness-acp
```

Implemented ACP methods: `initialize`, `session/new`, `session/load`, `session/prompt`,
`session/cancel`, and `session/close`. Per-session model selection rides in `session/new`'s
`_meta` (validated fail-closed against supported models: `claude-opus-4-8`, `claude-sonnet-4-6`,
`claude-haiku-4-5`).

For OpenClaw, see [`adapters/openclaw/README.md`](adapters/openclaw/README.md).

### 4. Embed as a Python library

```python
from harness.core.loop import Agent, AgentConfig
from harness.hooks import from_tools
from harness.providers import ClaudeProvider
from harness.session import SessionStore
from harness.tools import default_tools

tools = default_tools()                       # read, edit, bash, glob, grep
store = SessionStore("harness.db")            # SQLite + WAL
store.create_session("s1", "You are a coding agent.", model="claude-opus-4-8")

agent = Agent(AgentConfig(
    provider=ClaudeProvider(model="claude-opus-4-8"),   # needs ANTHROPIC_API_KEY
    tools=tools,
    system="You are a coding agent.",
    hooks=[from_tools(tools, approver=lambda name, args: input(f"run {name}? [y/N] ") == "y")],
    persist=store.persist_fn("s1"),
))

messages = [{"role": "user", "content": [{"type": "text", "text": "Summarize pyproject.toml"}]}]
final = agent.run(messages)
print(final.content[0].text)
```

## Design guarantees

1. **One `tool_result` per `tool_use` — always.** Denial, cancellation, timeouts, and tool
   exceptions emit a synthetic error result rather than breaking the conversation state.
2. **Prompt-cache stability.** Tool declarations are frozen per conversation, the system prompt
   is restored byte-for-byte from `SessionStore`, and cache breakpoints track the latest turns.
3. **Tool-call repair before approval.** Prose-wrapped tool calls and mis-typed arguments are
   repaired and coerced before approval hooks see the call.
4. **Crash-resume reconciliation.** Interrupted tool calls and per-turn message copies are
   isolated and reconciled on reload (`--session-id` / ACP `session/load`).

## Architecture

```
src/harness/
  core/      types, loop, budget, repair        # core loop
  providers/ claude, cache breakpoints          # model backends
  tools/     read, edit, bash, glob, grep       # built-in tools
  hooks/     approval, cost                     # middleware
  session/   SQLite store (WAL)                 # persistence
  acp/       ACP server (HarnessAgent)          # ACP stdio server
  mcp/       MCP client                         # external MCP tools
  testing.py scripted fake provider             # offline testing helper
adapters/openclaw/   TypeScript plugin spawning harness-acp over ACP
```

## Development & Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

All Python unit and invariant tests (`tests/test_invariant.py`) run offline against a scripted
fake provider with no API key or network access.

- Release history: [CHANGELOG.md](CHANGELOG.md)
- Release `v0.1.0` notes & publish runbook: [docs/RELEASE_v0.1.0.md](docs/RELEASE_v0.1.0.md)
- Contributing guidelines: [CONTRIBUTING.md](CONTRIBUTING.md)

## License

[MIT](LICENSE)
