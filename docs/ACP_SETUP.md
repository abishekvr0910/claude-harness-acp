# Using `harness-acp` from another application

`harness-acp` is an [Agent Client Protocol](https://agentclientprotocol.com) (ACP) server: the
application starts it as a child process and talks JSON-RPC to it over stdin and stdout. Nothing
listens on a network port.

## Install

```bash
uv tool install claude-harness-acp     # or: pip install claude-harness-acp
```

This provides the `harness` and `harness-acp` commands. Applications often start with a shorter
`PATH` than your terminal, so if `harness-acp` is not found, give its full path (`where harness-acp`
on Windows, `which harness-acp` elsewhere).

It needs an Anthropic API key in `ANTHROPIC_API_KEY`. API use is billed separately from a Claude
subscription.

To check that the server starts (this makes no API call and needs no real key):

```bash
echo '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":1,"clientCapabilities":{}}}' | harness-acp
```

It prints one line naming the agent `harness` and its version, then exits.

## Any ACP client

| Setting | Value |
|---|---|
| Command | `harness-acp` (no arguments) |
| Transport | stdio |
| `ANTHROPIC_API_KEY` | required |
| `HARNESS_MODEL` | `claude-opus-4-8` (default), `claude-sonnet-4-6` or `claude-haiku-4-5` |
| `HARNESS_DB` | where chats are saved (default: one per-user file, see the [README](../README.md)) |

Methods: `initialize`, `session/new`, `session/load`, `session/prompt`, `session/cancel`,
`session/close`. A client can also choose the model for one session with `_meta.modelId` in
`session/new`.

## Zed

Open the Agent Settings, choose **External Agents**, then **Add Agent** and **Add Custom Agent**,
and add this to `agent_servers` (format from
[Zed's documentation](https://zed.dev/docs/ai/external-agents)):

```json
{
  "agent_servers": {
    "claude-harness": {
      "type": "custom",
      "command": "harness-acp",
      "args": [],
      "env": { "ANTHROPIC_API_KEY": "your-key" }
    }
  }
}
```

This has not been run inside Zed.

## OpenClaw

OpenClaw runs ACP agents through its own plugin, `@openclaw/acpx`. These steps are for OpenClaw
2026.12.20, which needs Node 24.16 or newer (or 26.1 or newer). Older releases have a different
configuration format.

1. Install the plugin:

   ```bash
   openclaw plugins install @openclaw/acpx
   ```

2. Merge this into `~/.openclaw/openclaw.json`, replacing the path with the full path of your
   `harness-acp` (on Windows, `C:/.../harness-acp.exe`):

   ```json
   {
     "acp": {
       "enabled": true,
       "backend": "acpx",
       "defaultAgent": "harness",
       "allowedAgents": ["harness"]
     },
     "plugins": {
       "entries": {
         "acpx": {
           "enabled": true,
           "config": {
             "agents": {
               "harness": { "command": "/path/to/harness-acp" }
             },
             "agentProcessEnvBlock": ["OPENCLAW_GATEWAY_TOKEN"]
           }
         }
       }
     }
   }
   ```

   `allowedAgents` replaces your list, so keep the other agents you use in it.

3. Check it with `openclaw config validate`.
4. Set `ANTHROPIC_API_KEY` in the environment the Gateway runs with, then restart the Gateway.
   Agents inherit that environment, which is why the snippet keeps the Gateway token back.
5. In a chat, run `/acp doctor`, then `/acp spawn harness`.

**Permissions.** By default OpenClaw asks in the chat before `edit` or `bash` runs. When nobody can
be asked, the turn fails; set `plugins.entries.acpx.config.nonInteractivePermissions` to `"deny"`
to refuse the tool and carry on instead. Setting `permissionMode` to `"approve-all"` lets the agent
run any shell command without asking.

**What was checked.** The plugin install and the snippet were checked on OpenClaw 2026.12.20, where
`openclaw config validate` accepted the snippet and rejected a misspelled key. No chat has been run
through OpenClaw with this setup: step 5 and the permission behaviour come from
[OpenClaw's documentation](https://docs.openclaw.ai/tools/acp-agents-setup). OpenClaw agents run
outside OpenClaw's sandbox.

## Limits to know about

- **Only plain text in a message reaches the model.** File mentions and attachments (ACP resource
  links, embedded resources and images) are dropped without a warning. Name the file in your
  message instead.
- **MCP servers configured in the client are ignored.** Only the built-in tools (`read`, `edit`,
  `bash`, `glob`, `grep`) are available.
- **`read`, `glob` and `grep` never ask for permission** and can read any file your user account
  can. `edit` and `bash` ask through the client.
