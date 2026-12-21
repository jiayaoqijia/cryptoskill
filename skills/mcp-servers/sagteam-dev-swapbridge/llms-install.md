# Install the SwapBridge Crypto Swap MCP Server

SwapBridge is a remote MCP server. There is nothing to download, build or run locally, and it needs no API key or account.

- **URL:** `https://swapbridge.app/mcp`
- **Transport:** Streamable HTTP (stateless). The server does not speak the older SSE transport, so set the transport type explicitly where the client asks for one.
- **Auth:** none
- **Tools:** `list_coins`, `get_quote`, `validate_address`, `create_swap`, `get_swap_status`

## Cline

Add this to `cline_mcp_settings.json` (open it with **Configure MCP Servers** in the Cline panel). Keep `"type": "streamableHttp"`: without it Cline falls back to SSE and the connection fails.

```json
{
  "mcpServers": {
    "swapbridge": {
      "type": "streamableHttp",
      "url": "https://swapbridge.app/mcp",
      "disabled": false
    }
  }
}
```

## Claude Code

```bash
claude mcp add --transport http swapbridge https://swapbridge.app/mcp
```

Or install the plugin, which adds the server and the SwapBridge skill:

```text
/plugin install swapbridge --marketplace sagteam-dev/swapbridge
```

On Claude Code versions before 2.1.275, run `/plugin marketplace add sagteam-dev/swapbridge` first, then `/plugin install swapbridge@swapbridge`.

## Claude (claude.ai and Claude Desktop)

Open [claude.ai/customize/connectors](https://claude.ai/customize/connectors), choose **Add**, then **Add custom connector**. Enter the name `SwapBridge` and the URL `https://swapbridge.app/mcp`, choose **No sign-in**, and add it.

## ChatGPT

Open [chatgpt.com/plugins](https://chatgpt.com/plugins), press the plus button and choose **Add custom MCP server**. Enter the URL `https://swapbridge.app/mcp`, leave authentication off, and create the plugin. Available to Business, Enterprise and Edu workspaces on the web.

## Cursor, now Grok Build

Add to `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project):

```json
{
  "mcpServers": {
    "swapbridge": {
      "url": "https://swapbridge.app/mcp"
    }
  }
}
```

## VS Code with GitHub Copilot

Add to `.mcp.json` in the workspace root or to `~/.copilot/mcp-config.json`:

```json
{
  "mcpServers": {
    "swapbridge": {
      "type": "http",
      "url": "https://swapbridge.app/mcp",
      "tools": ["*"]
    }
  }
}
```

## Clients that only run local servers

Bridge the remote server through `mcp-remote`:

```json
{
  "mcpServers": {
    "swapbridge": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://swapbridge.app/mcp"]
    }
  }
}
```

## Agent skill (optional)

The skill teaches the assistant the swap flow and the safety rules (tickers, address checks, memos, confirmation before creating a swap):

```bash
npx skills add https://swapbridge.app
```

It is the same file as `skills/swapbridge/SKILL.md` in this repository and [`https://swapbridge.app/skill.md`](https://swapbridge.app/skill.md).

## Check the connection

After connecting, call `get_quote` with `from: "btc"`, `to: "eth"`, `amount: "0.01"`. A working server returns `ok: true` with `receive_amount` and `min_amount`. Creating a swap moves no funds: it only returns a deposit address that the user pays from their own wallet.

Docs: [swapbridge.app/docs/mcp](https://swapbridge.app/docs/mcp)
