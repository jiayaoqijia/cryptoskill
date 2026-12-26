# Crypto Swap — SwapBridge | Crypto Bridge, Crypto Exchange & Crypto API (MCP & AI Skill)

![SwapBridge — Crypto Swap, Crypto Bridge, Crypto Exchange MCP & Crypto API](./assets/banner.jpg)

[![Website](https://img.shields.io/badge/Website-swapbridge.app-22c55e?style=flat-square)](https://swapbridge.app)
[![Developers](https://img.shields.io/badge/Docs-swapbridge.app%2Fdevelopers-0ea5e9?style=flat-square)](https://swapbridge.app/developers)
[![MCP Server](https://img.shields.io/badge/MCP-Streamable%20HTTP-22c55e?style=flat-square)](https://swapbridge.app/mcp)
[![REST API](https://img.shields.io/badge/Crypto%20API-OpenAPI%203.1-6366f1?style=flat-square)](https://swapbridge.app/openapi.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-94a3b8?style=flat-square)](./LICENSE)

**SwapBridge** is a **non-custodial crypto swap**, **cross-chain crypto bridge**, and **non-custodial crypto exchange** offering a free, zero-auth **crypto exchange MCP server**, **crypto api** / **crypto swap api**, **crypto bridge api**, and **AI agent crypto skill**. Run an **instant crypto swap** with **no KYC to start** across **570+ coins and tokens on 50+ networks** (Bitcoin, Ethereum, Solana, Monero, USDT, USDC, TON, XRP, and more) with **no account, no API key, and no wallet connection**.

- **Web App:** [https://swapbridge.app](https://swapbridge.app)
- **Developer Portal:** [https://swapbridge.app/developers](https://swapbridge.app/developers)
- **SEO Docs Page:** [https://sagteam-dev.github.io/swapbridge/](https://sagteam-dev.github.io/swapbridge/)
- **Remote MCP Endpoint (`crypto swap mcp` / `crypto bridge mcp`):** `https://swapbridge.app/mcp` (Streamable HTTP, stateless, zero auth)
- **REST API Base URL (`crypto api` / `crypto exchange api` / `defi swap api`):** `https://swapbridge.app/api/v1` ([OpenAPI 3.1](https://swapbridge.app/openapi.json))
- **LLM Documentation:** [`llms.txt`](https://swapbridge.app/llms.txt) · [`llms-full.txt`](https://swapbridge.app/llms-full.txt)
- **Agent Skill:** [`skill.md`](https://swapbridge.app/skill.md) · [`/.well-known/agent-skills/index.json`](https://swapbridge.app/.well-known/agent-skills/index.json)
- **Contact:** [swapbridge.app/contact](https://swapbridge.app/contact)

---

## Install the AI Agent Crypto Skill

Install the SwapBridge **crypto swap** & **crypto bridge** skill into Claude Code, Cursor, Codex, Windsurf, or any Skills-compatible AI assistant:

```bash
npx skills add sagteam-dev/swapbridge
```

Or install the same skill straight from the website, which publishes it in the Agent Skills discovery format at [`/.well-known/agent-skills/index.json`](https://swapbridge.app/.well-known/agent-skills/index.json):

```bash
npx skills add https://swapbridge.app
```

Assistants that can read web pages can also load [`https://swapbridge.app/skill.md`](https://swapbridge.app/skill.md) directly.

This **AI agent crypto skill** guides assistants to quote rates, resolve multi-network tickers, validate wallet addresses, create non-custodial swap orders, and track execution via **swap by MCP** (`https://swapbridge.app/mcp`) or **swap by API** (`https://swapbridge.app/api/v1`).

---

## Connect the Remote Crypto Exchange MCP Server

SwapBridge provides a hosted, stateless **Model Context Protocol crypto** server at `https://swapbridge.app/mcp` (Streamable HTTP) supporting protocol versions `2026-07-28`, `2025-11-25`, `2025-06-18`, and `2025-03-26`. No sign-up, OAuth, or API key is required.

### Claude Code

```bash
claude mcp add --transport http swapbridge https://swapbridge.app/mcp
```

Or install the SwapBridge plugin from this repository, which adds the MCP server and the skill in one step:

```text
/plugin install swapbridge --marketplace sagteam-dev/swapbridge
```

On Claude Code versions before 2.1.275, run `/plugin marketplace add sagteam-dev/swapbridge` first, then `/plugin install swapbridge@swapbridge`.

### Claude (claude.ai and Claude Desktop)

1. Open [claude.ai/customize/connectors](https://claude.ai/customize/connectors), choose **Add**, then **Add custom connector**.
2. Enter the name `SwapBridge` and the URL `https://swapbridge.app/mcp`.
3. Choose **No sign-in** and add the connector.

The Free plan allows one custom connector. On Team and Enterprise plans, an owner adds it first under Organization settings.

### ChatGPT

1. Open [chatgpt.com/plugins](https://chatgpt.com/plugins), press the plus button and choose **Add custom MCP server**.
2. Enter a name and the URL `https://swapbridge.app/mcp`, leave authentication off, and create the plugin.

Custom MCP servers are available to Business, Enterprise and Edu workspaces on the web.

### Cursor, now Grok Build (`~/.cursor/mcp.json` or `.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "swapbridge": {
      "url": "https://swapbridge.app/mcp"
    }
  }
}
```

### Cline

Add this to `cline_mcp_settings.json` (**Configure MCP Servers** in the Cline panel). Keep `"type": "streamableHttp"`: without it Cline uses the older SSE transport, which this server does not support.

```json
{
  "mcpServers": {
    "swapbridge": {
      "type": "streamableHttp",
      "url": "https://swapbridge.app/mcp"
    }
  }
}
```

### Windsurf and other MCP clients

Add a remote Streamable HTTP server pointing to `https://swapbridge.app/mcp` (no authentication). Clients that only run local servers can connect through `mcp-remote`:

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

### VS Code with GitHub Copilot (`.mcp.json` or `~/.copilot/mcp-config.json`)

Run **MCP: Add Server** from the Command Palette, choose **HTTP**, enter `https://swapbridge.app/mcp` and the ID `swapbridge`, then choose **Copilot Global**. Or add it by hand to `.mcp.json` in the workspace root (shared with your team) or `~/.copilot/mcp-config.json` (every workspace):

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

The older `.vscode/mcp.json` format (with a `servers` key) is deprecated for new Copilot setups.

---

## Verified Live MCP Tools

All 5 tools are live on `https://swapbridge.app/mcp` and return both text and `structuredContent` JSON:

| Tool | Required Inputs | Optional Inputs | Description |
| --- | --- | --- | --- |
| `list_coins` | — | `query`, `side` (`send` or `receive`), `limit` | Search 570+ supported coins and tokens across 50+ networks and retrieve exact lowercase tickers, networks, and memo/tag requirements. |
| `get_quote` | `from`, `to` | `amount`, `receive_amount`, `fixed_rate` | Estimate a floating-rate **crypto swap** or **cross-chain crypto bridge** transfer with exchange and payout network fees included, plus min/max limits. Fixed rates are not available at the moment. |
| `validate_address` | `coin`, `address` | — | Validate that a payout or refund wallet address matches the target coin and network format before creating a swap. |
| `create_swap` | `from`, `to`, `amount`, `address` | `extra_id`, `no_extra_id`, `refund_address`, `refund_extra_id`, `fixed_rate`, `rate_id` | Create a non-custodial swap order and return a one-time deposit address, exact send amount, and live status URL (`https://swapbridge.app/tx/{id}`). Moves no funds. |
| `get_swap_status` | `id` | — | Check real-time swap status (`new`, `waiting`, `confirming`, `exchanging`, `sending`, `finished`, `failed`, `refunded`, `verifying`, `expired`) and payout transaction hash. |

---

## Crypto API & Crypto Swap API Quickstart (Swap by API)

SwapBridge's free **crypto api**, **crypto exchange api**, **crypto bridge api**, and **defi swap api** runs at `https://swapbridge.app/api/v1` with open CORS (`Access-Control-Allow-Origin: *`) and zero authentication.

### 1. List Supported Coins

```bash
curl "https://swapbridge.app/api/v1/coins?q=usdt&limit=5"
```

### 2. Get a Live Instant Crypto Swap Quote

```bash
curl "https://swapbridge.app/api/v1/quote?from=btc&to=eth&amount=0.01"
```

### 3. Validate a Wallet Address

```bash
curl "https://swapbridge.app/api/v1/validate?coin=eth&address=0x1111111111111111111111111111111111111111"
```

### 4. Create a Non-Custodial Swap Order

```bash
curl -X POST "https://swapbridge.app/api/v1/swaps" \
  -H "Content-Type: application/json" \
  -d '{
    "from": "btc",
    "to": "eth",
    "amount": "0.01",
    "address": "0x1111111111111111111111111111111111111111"
  }'
```

Replace the example `address` with the real ETH address that should receive the coins. Add `refund_address` (a BTC address) to get the deposit back if the swap fails, and `extra_id` when the receiving coin needs a memo or tag. The response holds the one-time deposit address, the exact amount to send and the `status_url`. Creating a swap moves no funds.

### 5. Track Swap Status

```bash
curl "https://swapbridge.app/api/v1/swaps/{id}"
```

---

## Why It's Good, and Why It's Safe

**Good for**

- Swapping between hundreds of coins on different networks in one step, such as BTC to XMR or USDT on Tron to SOL.
- Starting right away: no account, name, email or ID is needed to start a swap.
- Knowing the cost first: the quote already includes the exchange fee, SwapBridge's margin and the payout network fee.
- Following along: every swap has a status page, and a finished swap shows the payout transaction hash.

**What protects the user**

- No tool or API call can move their coins. The user sends the deposit from their own wallet.
- It never needs a seed phrase, private key, exchange login or wallet connection.
- There are no stored balances. Coins are only held while a swap runs, and the payout goes straight to the user's address.
- `create_swap` refuses an address that doesn't fit the receive coin, and a missing memo or tag when the coin usually needs one.
- The user can give a refund address in case the swap fails.
- Four of the five tools only read data.

**Limits to know**

- Blockchain transfers can't be reversed, so a valid but wrong address can't be undone.
- Quotes are estimates. The final amount can differ a little.
- Deposits are screened automatically, and a flagged swap can be put on hold until the sender answers questions or verifies their identity.

You can check the server's tools and quality score, and try it online, on its [Glama listing](https://glama.ai/mcp/servers/sagteam-dev/swapbridge).

---

## Rate Limits & Non-Custodial Security

- **REST API limits:** 120 read requests/minute and 12 swap creations/10 minutes per IP.
- **MCP server limits:** 300 tool calls/minute and 30 swap creations/10 minutes per IP.
- **Non-custodial architecture:** Creating a swap moves no funds and never connects to a user's wallet or requests seed phrases or private keys. Users send coins directly from their own wallet to a one-time deposit address.
- **Execution:** Swaps are executed by an instant exchange partner. Quotes include the exchange fee, SwapBridge's margin, and the payout network fee.
- **Compliance checks:** The exchange partner can pause a swap for a check (status `verifying`). The user then contacts support with the swap ID.
- **Same-coin swaps:** API and MCP swaps need two different coins. Private same-coin transfers are on the website at [swapbridge.app/private](https://swapbridge.app/private).
- **Status & Support:** Every swap has a public status page at `https://swapbridge.app/tx/{id}`. For support, visit [swapbridge.app/contact](https://swapbridge.app/contact).

---

## Supported Topics & Capabilities

`crypto swap`, `instant crypto swap`, `no kyc crypto swap`, `non-custodial crypto swap`, `crypto bridge`, `cross-chain crypto bridge`, `crypto bridge api`, `crypto bridge mcp`, `crypto exchange`, `crypto exchange api`, `crypto exchange mcp`, `non-custodial crypto exchange`, `crypto api`, `crypto swap api`, `defi swap api`, `swap by api`, `swap by mcp`, `crypto swap mcp`, `ai agent crypto skill`, `model context protocol crypto`, `mcp`, `skill`

## License

MIT — see [LICENSE](./LICENSE).
