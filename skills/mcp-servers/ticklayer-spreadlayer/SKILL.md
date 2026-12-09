---
name: spreadlayer
description: "Query real-time DeFi perpetual funding rates, cross-venue arbitrage spreads, CEX/DEX spot spreads, DEX pool liquidity, cross-chain bridge quotes, and DeFi yields via SpreadLayer zero-auth Remote MCP or Accept: text/markdown HTTP endpoints."
version: "2.0.0"
homepage: "https://spreadlayer.com"
mcp_endpoint: "https://spreadlayer.com/mcp"
---

# SpreadLayer DeFi Intelligence Skill

SpreadLayer (`https://spreadlayer.com`) provides sub-50ms edge-cached perpetual funding, cross-venue arbitrage, CEX/DEX spot spreads, DEX liquidity, cross-chain bridge routing, and DeFi yield snapshots across 3,556+ canonical routes plus infinite on-demand contract and bridge-size lookups.

Use either the **zero-auth Remote MCP server** (`https://spreadlayer.com/mcp`) or direct **`Accept: text/markdown`** HTTP fetches (60%+ fewer tokens than HTML, with typed YAML frontmatter and JSON-LD `@graph` parity).

## 1. Zero-Auth Remote MCP Setup

No API key or OAuth login is required. Connect any Streamable HTTP MCP client directly to `https://spreadlayer.com/mcp`:

### Antigravity (`mcp_config.json`)

```json
{
  "mcpServers": {
    "spreadlayer": {
      "serverUrl": "https://spreadlayer.com/mcp"
    }
  }
}
```

### Codex (`~/.codex/config.toml`)

```toml
[mcp_servers.spreadlayer]
url = "https://spreadlayer.com/mcp"
```

### Claude Code

```bash
claude mcp add --transport http spreadlayer https://spreadlayer.com/mcp
```

### Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "spreadlayer": {
      "url": "https://spreadlayer.com/mcp"
    }
  }
}
```

## 2. MCP Tools Reference

All 5 tools are read-only and return `{ content: [{ type: "text", text: "<markdown>" }], structuredContent: { execution_hints, data } }`.

| Tool | Required Args | Optional Args | Purpose |
| --- | --- | --- | --- |
| `get_perp_arb` | — | `symbol?: string`, `limit?: number` | Cross-venue perp funding rates, mark-price spreads, and carry APR (Hyperliquid, Lighter, dYdX, Kraken, Binance, Bybit) |
| `get_spot_spread` | `pair: string` | — | CEX/DEX spot bid/ask spread matrix (e.g. `btc-usd`, `eth-usd`, `sol-usdc`) |
| `get_dex_liquidity` | `chain: "solana" \| "base" \| "arbitrum" \| "ethereum"`, `tokenOrAddress: string` | — | Multi-pool DEX liquidity, price dispersion, slippage clips, and on-demand contract lookup |
| `get_bridge_quote` | `fromChain: string`, `toChain: string`, `asset: string`, `amountUsd: number` | — | Cross-chain bridge fees, gas, and ETA across Across, Stargate, Relay, Mayan, and LI.FI |
| `get_yield_carry` | `asset: string` | `chain?: string` | Quality-gated DeFi yield pools (TVL >= $1M) and cash-and-carry net spread delta |

### Direct JSON-RPC 2.0 Example

```bash
curl -sX POST "https://spreadlayer.com/mcp" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_perp_arb","arguments":{"symbol":"BTC"}}}'
```

## 3. Direct `Accept: text/markdown` & `?format=md` HTTP Patterns

Send `Accept: text/markdown` (any explicit `q > 0`) or append `?format=md` to any route to receive `text/markdown; charset=utf-8`. Pass the returned `ETag` in `If-None-Match` for fast `304 Not Modified` polling.

| Route Family | Pattern | Live Example |
| --- | --- | --- |
| Hubs | `/`, `/perps`, `/perps/funding-arb`, `/perps/negative-funding`, `/perps/oi-leaders`, `/spot`, `/dex`, `/dex/:chain/trending`, `/bridge`, `/bridges`, `/yield`, `/compare` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/perps/funding-arb` |
| Token Hub | `/token/:symbol` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/token/btc` |
| Perpetuals | `/perps/:symbol` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/perps/eth` |
| Funding Arb Pair | `/arb/:symbol/:venueA-vs-:venueB` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/arb/btc/hyperliquid-vs-lighter` |
| Spot Spreads | `/spot/:pair`, `/spot/cex-vs-dex/:symbol` | `curl -s "https://spreadlayer.com/spot/btc-usd?format=md"` |
| DEX Liquidity | `/dex/:chain/:tokenOrAddress` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/dex/solana/sol` |
| Cross-Chain Bridges | `/bridge/:from-to-:to/:asset`, `/bridge/from/:chain`, `/bridge/to/:chain`, `/bridge/:protocol/:from-to-:to` | `curl -sH "Accept: text/markdown" "https://spreadlayer.com/bridge/ethereum-to-arbitrum/usdc?amount=25000"` |
| DeFi Yields | `/yield/:asset`, `/yield/:chain/:asset` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/yield/usdc` |
| Venue Comparison | `/compare/:venueA-vs-:venueB` | `curl -sH "Accept: text/markdown" https://spreadlayer.com/compare/hyperliquid-vs-lighter` |

### On-Demand Contract Lookups & Custom Bridge Sizes

- **Solana (case-sensitive Base58 mint)**: `GET https://spreadlayer.com/dex/solana/<solana-mint-address>` with `Accept: text/markdown`
- **Base / Arbitrum / Ethereum (EVM 0x contract)**: `GET https://spreadlayer.com/dex/base/0x0000000000000000000000000000000000000000` with `Accept: text/markdown`
- **Custom Bridge Quote Size**: append `?amount=<usd>` to any `/bridge/:from-to-:to/:asset` route (pre-warmed tiers: `1000`, `10000`, `100000`; custom sizes trigger a 2.5s live fallback quote)

## 4. YAML Frontmatter & `execution_hints` Schema

Every Markdown page begins with typed YAML frontmatter (numeric metrics are raw YAML numbers, never quoted strings) and ends with a trailing fenced ```` ```json ```` JSON-LD `@graph` block:

```yaml
---
title: "BTC Perpetual Funding & Spread Matrix"
canonical: "https://spreadlayer.com/perps/btc"
entity_type: "perps"
route: "/perps/btc"
category: "perps"
updated_at: "2026-12-08T00:00:00Z"
cache_ttl_sec: 30
indexable: true
symbol: "BTC"
spread_bps: 3.42
annualized_apr_pct: 14.8
funding_apr_pct: 10.95
mark_price: 98420.5
volume_24h_usd: 1425000000
best_bid_venue: "hyperliquid"
best_ask_venue: "dydx"
execution_hints:
  mode: "perp"
  execute_url: "/execute?mode=evm&toToken=usdc"
  hyperliquid:
    builder_address: "0x0000000000000000000000000000000000000000"
    fee_tenths_bps: 10
    coin: "BTC"
  lifi:
    integrator: "spreadlayer"
    fee: 0.001
  jupiter:
    referral_account: "PLACEHOLDER_SOL_REFERRAL_PDA"
    referral_fee_bps: 50
---
```

### Key Metric Fields (Raw Numbers Only When Present)

- `spread_bps`, `annualized_apr_pct`, `funding_apr_pct`, `liquidity_usd`, `tvl_usd`, `apy_pct`, `fee_usd`, `eta_sec`, `volume_24h_usd`, `price_usd`, `mark_price`, `index_price`
- Venue string fields: `best_venue`, `best_bid_venue`, `best_ask_venue`
- Execution handoff: use `execution_hints.execute_url` (`/execute?mode=solana|evm|bridge`) or venue links under `## Execution` (`/go/:venue`).

## 5. Additional Discovery Endpoints

- `https://spreadlayer.com/llms.txt` — Concise agent discovery index
- `https://spreadlayer.com/llms-full.txt` — Full schema & route manual
- `https://spreadlayer.com/sitemap.xml` — Live-gated sharded XML sitemap index
- `https://spreadlayer.com/api/health` — Connector freshness and KV snapshot telemetry
- `https://skewlayer.com` — SkewLayer sibling terminal for prediction market arbitrage, Dutch books, stale quotes, settlement-rule diffs, and Brier calibration
