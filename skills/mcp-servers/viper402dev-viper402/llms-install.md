# Installing Viper402 in Cline

Viper402 is a stdio MCP server published on npm as `viper402-mcp`. Nothing needs to be cloned or built.

## Requirements

- Node.js 22 or newer (provides `npx`).

## Steps

1. Open Cline's MCP Servers settings and edit the MCP settings JSON (`cline_mcp_settings.json`).
2. Add the `viper402` entry below under `mcpServers`.
3. Save. Cline starts the server with `npx -y viper402-mcp`.

```json
{
  "mcpServers": {
    "viper402": {
      "command": "npx",
      "args": ["-y", "viper402-mcp"],
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

No API key or signup is needed. With no wallet configured, the server uses the free tier (15 calls/day).

## Optional environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `VIPER402_API_URL` | `https://api.viper402.dev` | Viper402 API base URL. |
| `SOLANA_PRIVATE_KEY` | unset | Agent wallet secret key (base58 or JSON byte array) holding USDC, used to pay per call over x402. Leave unset to use the free tier. |
| `VIPER402_MAX_PRICE_USDC` | `0.05` | Per-call spend cap in USDC. |

To pay per call, add an `env` block:

```json
"env": {
  "SOLANA_PRIVATE_KEY": "<agent wallet secret key>",
  "VIPER402_MAX_PRICE_USDC": "0.05"
}
```

## Verify

Once connected, Cline lists five tools: `preflight_token`, `batch_preflight_tokens`, `holder_risk`, `simulate_tx` and `build_safe_swap`.

More detail: [mcp-server/README.md](mcp-server/README.md).
