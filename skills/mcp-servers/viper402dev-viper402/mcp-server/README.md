# viper402-mcp

MCP server for the [Viper402](https://viper402.dev) x402 Solana + Base pre-trade safety, holder-risk, pre-sign transaction firewall & safe-swap API. It exposes six tools to AI agents over stdio, and the same six tools are available with zero install from the hosted remote Streamable HTTP endpoint at `https://api.viper402.dev/mcp`: `preflight_token`, `batch_preflight_tokens`, `holder_risk`, `simulate_tx`, `build_safe_swap` (Solana) and `base_preflight_token` (Base ERC-20).

- Website: https://viper402.dev
- Source: https://github.com/viper402dev/viper402
- npm: https://www.npmjs.com/package/viper402-mcp

## Try it on Glama

[![viper402dev/viper402 MCP server](https://glama.ai/mcp/servers/viper402dev/viper402/badges/score.svg)](https://glama.ai/mcp/servers/viper402dev/viper402)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-viper402dev-viper402-bf8f42bd/badge.svg)](https://www.tensorblock.co/mcp/servers/github-viper402dev-viper402-bf8f42bd)
[![x402-list](https://x402-list.com/badge/viper402.svg)](https://x402-list.com/services/viper402)
[![mcptry](https://mcptry.com/badge/dev.viper402/viper402-mcp)](https://mcptry.com/servers/dev.viper402/viper402-mcp)

Viper402 is listed in the [Glama MCP directory](https://glama.ai/mcp/servers). There you can:

- browse the server's tools and check its quality score
- test the server online using [MCP Inspector](https://glama.ai/mcp/inspector)

## Hosted remote MCP (zero install, Streamable HTTP)

Prefer not to run anything locally? Connect directly to the hosted Streamable HTTP endpoint:

- **https://api.viper402.dev/mcp**
- **https://viper402.dev/mcp** (same server, proxied from the website)

It exposes the same six tools listed below.

**Remote config** (Claude Code, Cursor, and other clients that support remote MCP servers)

```json
{
  "mcpServers": {
    "viper402": {
      "url": "https://api.viper402.dev/mcp"
    }
  }
}
```

**Claude Code**

```bash
claude mcp add --transport http viper402 https://api.viper402.dev/mcp
```

- `initialize`, `ping` and `tools/list` are free.
- `tools/call` automatically uses the 15 free calls/day per IP free tier. No API key or wallet is needed.
- When the daily free tier is used up, the hosted endpoint returns payment instructions. For more calls, pay per call with x402 V2 USDC on Solana or Base through the REST API, or run the local stdio server below with `SOLANA_PRIVATE_KEY` set so it can pay per call.
- Discovery: [`https://api.viper402.dev/.well-known/mcp.json`](https://api.viper402.dev/.well-known/mcp.json) (also at [`https://viper402.dev/.well-known/mcp.json`](https://viper402.dev/.well-known/mcp.json)).

The costs in the Tools table are the per-call x402 prices of the underlying API endpoints; on the hosted endpoint, tool calls draw from the free tier instead.

## Install / run (local stdio)

No install needed. Run it straight from npm:

```bash
npx -y viper402-mcp
```

Requires Node.js 22 or newer.

## Configure your MCP client

Works with Claude Code, Cursor, Codex, elizaOS, and any MCP-compatible host.

**Claude Code**

```bash
claude mcp add viper402 -e VIPER402_API_URL=https://api.viper402.dev -- npx -y viper402-mcp
```

**Claude Desktop / Cursor** (`mcp.json`)

```json
{
  "mcpServers": {
    "viper402": {
      "command": "npx",
      "args": ["-y", "viper402-mcp"],
      "env": {
        "VIPER402_API_URL": "https://api.viper402.dev",
        "SOLANA_PRIVATE_KEY": "<optional: agent wallet secret key, base58 or JSON array>"
      }
    }
  }
}
```

**Codex** (`~/.codex/config.toml`)

```toml
[mcp_servers.viper402]
command = "npx"
args = ["-y", "viper402-mcp"]

[mcp_servers.viper402.env]
VIPER402_API_URL = "https://api.viper402.dev"
```

## Tools

| Tool | Cost | What it does |
| --- | --- | --- |
| `preflight_token` | $0.01 USDC | Before buying or selling a Solana token, get a SAFE / CAUTION / BLOCK verdict, risk score and flags (mint/freeze authority, Token-2022 extensions, holder concentration, launch bundles), plus live Jupiter price impact, recommended slippage and priority fee. |
| `batch_preflight_tokens` | $0.04 USDC | Preflight a whole watchlist of 1-10 Solana mints in one call (`POST /v1/batch-preflight`). Returns a full preflight result per mint plus `safeCount` / `cautionCount` / `blockCount` / `errorCount`. A mint that fails comes back as verdict `ERROR` without failing the batch. |
| `holder_risk` | $0.025 USDC | Top-holder, whale and LP concentration for one mint (`POST /v1/holder-risk`). Resolves the top 20 holders on-chain, labels DEX pools / bonding curves / protocol vaults so they are not counted as whales, and returns top1/5/10/20 concentration (raw and EOA-only), HHI, whale counts, LP share, the top 10 holders and a SAFE / CAUTION / BLOCK verdict. |
| `simulate_tx` | $0.02 USDC | Fail-closed pre-sign transaction firewall (`POST /v1/simulate-tx`). Send the base64 unsigned transaction (optional `signer`, `expectedProgramIds`, `maxSolOut`); returns drainer / takeover instruction flags (System Assign, SPL SetAuthority, delegate approvals, foreign CloseAccount), labeled programs, mainnet-simulated signer SOL & token deltas and a SAFE / CAUTION / BLOCK verdict. Any simulation error => BLOCK. Never sign BLOCK. |
| `build_safe_swap` | $0.015 USDC | Runs the safety gate (refuses BLOCK tokens), builds a Jupiter swap with computed slippage and priority fee, simulates it, and returns an **unsigned** base64 transaction. It never signs or sends swaps. |
| `base_preflight_token` | $0.01 USDC | **Base (eip155:8453) ERC-20** pre-trade safety (`POST /v1/base/preflight`). Send `{ address: "0x...", amountUsd? }`; returns a SAFE / CAUTION / BLOCK verdict and risk score from GoPlus contract permissions (honeypot, buy/sell tax, proxy, mintable, blacklist, pausable, owner balance control), Honeypot.is live buy/sell simulation and DexScreener Base liquidity, plus holder concentration and a price-impact / slippage hint. Paid in Solana USDC by this server (the API also accepts Base USDC). Never buy BLOCK. |

## Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `VIPER402_API_URL` | `https://api.viper402.dev` | Viper402 API base URL. |
| `SOLANA_PRIVATE_KEY` | unset | Optional agent wallet secret key (base58 or JSON byte array) holding USDC. Without it, the server opts in to the 15 calls/day free tier (sends `X-Viper402-Free-Tier: 1`). |
| `VIPER402_MAX_PRICE_USDC` | `0.05` | Per-call spend cap for x402 payments. |
| `SOLANA_RPC_URL` | x402 default | Optional RPC used by the x402 client to build payments. |

Payments use x402 V2 (exact scheme, USDC on Solana) and only happen when `SOLANA_PRIVATE_KEY` is set. Unpaid `/v1/*` requests get HTTP 402 by default; the free tier is opt-in via `X-Viper402-Free-Tier: 1` or `?free=1`, which this server sends automatically when no wallet is configured.

## License

MIT
