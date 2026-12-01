# Connection and recovery

The skill supplies instructions. The tools come from the `anthropos-mcp` server, which the user registers once in their client. Node 18 or newer is needed; the package has no dependencies.

## Check first

```bash
npx -y anthropos-mcp --selftest      # OK when the Elysium RPC answers
npx -y anthropos-mcp --help
```

## Register the server

Use `npx -y anthropos-mcp` as the command. If the user downloaded the single file instead (https://anthropos.lol/anthropos-mcp.mjs), use `node /absolute/path/anthropos-mcp.mjs`.

| Client | Command or file |
|---|---|
| Claude Code | `claude mcp add anthropos -- npx -y anthropos-mcp` |
| Codex | `codex mcp add anthropos -- npx -y anthropos-mcp`, or `~/.codex/config.toml`: `[mcp_servers.anthropos]` with `command = "npx"` and `args = ["-y", "anthropos-mcp"]` |
| Gemini CLI | `gemini mcp add anthropos npx -y anthropos-mcp` |
| OpenClaw | `openclaw mcp add anthropos --command npx --arg -y --arg anthropos-mcp`, then `openclaw mcp doctor anthropos --probe` |
| Hermes | `~/.hermes/config.yaml`: `mcp_servers: anthropos: {command: npx, args: ["-y", "anthropos-mcp"], enabled: true}`; then `/reload-mcp` |
| Claude Desktop, Cursor, Windsurf, Cline | JSON `mcpServers`: `{"anthropos": {"command": "npx", "args": ["-y", "anthropos-mcp"]}}` in the client's MCP settings file |
| VS Code | `.vscode/mcp.json`: `{"servers": {"anthropos": {"type": "stdio", "command": "npx", "args": ["-y", "anthropos-mcp"]}}}` |
| OpenCode | `opencode.json`: `{"mcp": {"anthropos": {"type": "local", "command": ["npx", "-y", "anthropos-mcp"], "enabled": true}}}` |

Only the Claude Code line has been run end to end by the author. The other rows follow each client's documented MCP syntax and the web app's Connect page, and have not all been tried in the real clients; if one fails, follow that client's own MCP docs with the same command (`npx`, args `-y anthropos-mcp`).

Most clients read the tool list only at start. After registering, restart the client or reload its MCP servers, then confirm that `anthropos_status` or `market_overview` appears.

Exact file locations differ by client and version. If a snippet does not match what the client's own docs say, follow the client.

## Create a wallet (only if the user wants actions)

```bash
npx anthropos-mcp init       # burner wallet + default policy, prints only the public address
```

Fund it with a little HYPE on Elysium. Never ask the user to share the key.

## Environment

| Variable | Default | Meaning |
|---|---|---|
| `ELYSIUM_RPC_URL` | public Elysium RPC | one URL, or several separated by commas |
| `ANTHROPOS_HOME` | `~/.anthropos` | wallet, policy, daily ledger and `audit.log` |

## Troubleshooting

- **Tools missing after registering.** The client has not reloaded. Restart it or reload MCP servers. Check the registration command was run in the right scope.
- **`--selftest` fails.** The public RPC may be rate-limiting. Set `ELYSIUM_RPC_URL` to a second node (several can be comma-separated) and retry once.
- **"Montra API is busy or unavailable".** The indexer is throttling or down. Wait a moment and retry once. On-chain tools still work.
- **A tool answered with an error, not data.** Report the error text. Do not substitute a guess.
- **No wallet.** `wallet_info` explains that `anthropos-mcp init` has not been run. Acting tools will not work until the human runs it.
- **Approval never arrives.** Approvals need an interactive terminal on the machine that holds the wallet. `anthropos-mcp pending` lists what is waiting.

Do not retry an unchanged call that failed the same way twice. Diagnose first, then tell the user what is blocking.
