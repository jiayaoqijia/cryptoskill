# Install SwapRail (remote MCP server)

**Public address (v0.6.3):** The canonical public URL is https://swaprail.txguard.app. The previous URL https://swaprail.aiutino-sfida.workers.dev still works with the same service, prices, and credits. TxGuard is at https://txguard.app; https://txguard.aiutino-sfida.workers.dev also still works.

SwapRail is hosted. There is nothing to clone or build and no API key.

Remote endpoint (Streamable HTTP): `https://swaprail.txguard.app/mcp`

## 1-Click Install
- **Cursor:** [Install in Cursor](cursor://anysphere.cursor-deeplink/mcp/install?name=swaprail&config=eyJ1cmwiOiJodHRwczovL3N3YXByYWlsLnR4Z3VhcmQuYXBwL21jcCJ9)
- **VS Code:** [Install in VS Code](vscode:mcp/install?%7B%22name%22%3A%22swaprail%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A%2F%2Fswaprail.txguard.app%2Fmcp%22%7D)
- **Claude Code:** `claude mcp add --transport http swaprail https://swaprail.txguard.app/mcp`

## Manual JSON Config (Cline, Cursor, Windsurf, Claude Desktop)

```json
{
  "mcpServers": {
    "swaprail": {
      "url": "https://swaprail.txguard.app/mcp",
      "type": "streamableHttp"
    }
  }
}
```

Tools: `swap_quote` (best-price quote, optional `precheck: true` via TxGuard), `swap_build` (unsigned swap tx + ERC-20 approval, optional `precheck: true` via TxGuard), `swap_chains` (list 10 EVM chains).
Verify: POST an MCP `initialize` request to the endpoint; it answers with `serverInfo.name = "swaprail"`.
