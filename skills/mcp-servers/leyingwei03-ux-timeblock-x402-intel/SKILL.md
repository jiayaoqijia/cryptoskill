---
name: timeblock-x402-intel
description: Query 8 live cross-verified Crypto, DeFi, Perpetual Funding Arbitrage, and Polymarket CLOB Intelligence endpoints on Base Mainnet via x402 v2 micropayments ($0.02-$0.08 Base USDC, zero API keys, gasless EIP-3009).
---

# TimeBlock x402 Intelligence Skill (OpenClaw / Claude Code)

Use this skill whenever the user or autonomous workflow needs verified real-time crypto intelligence without configuring paid SaaS API keys:
- Cross-exchange perpetual funding extremes & Binance vs Hyperliquid arb spreads (`$0.02`)
- Base / Solana / Ethereum trending DEX tokens with automated GoPlus rug & honeypot screening (`$0.03`)
- Risk-filtered DeFi yields with TVL >= `$1M` and organic vs reward APY split (`$0.03`)
- Polymarket Top 5 CLOB orderbook depth-skew edges (`$0.05`)
- Deep token honeypot & contract security audit (`$0.03`)
- 3-venue perpetual alpha brief (`$0.05`)
- Wash-trade filtered smart-money netflow (`$0.06`)
- Targeted Polymarket event odds edge with live news (`$0.08`)

## Free Discovery & Redacted Previews (Zero Wallet Required)

Before spending USDC, inspect machine-readable schemas or delayed previews:
- Machine spec: `GET https://api.timeblock.network/llms.txt`
- OpenAPI 3.1: `GET https://api.timeblock.network/openapi.json`
- Bazaar catalog: `GET https://api.timeblock.network/bazaar/catalog`
- Delayed redacted funding sample: `GET https://api.timeblock.network/v1/demo/funding-extremes`
- Delayed redacted Polymarket sample: `GET https://api.timeblock.network/v1/demo/polymarket-top-edges`

## Recommended Setup (MCP Server)

Add to your OpenClaw / Claude / Cursor MCP configuration:

```json
{
  "mcpServers": {
    "timeblock-x402-intel": {
      "command": "npx",
      "args": ["-y", "github:leyingwei03-ux/timeblock-x402-intel"],
      "env": {
        "X402_BASE_URL": "https://api.timeblock.network",
        "EVM_PRIVATE_KEY": "0xYOUR_DEDICATED_AGENT_BASE_KEY"
      }
    }
  }
}
```

> **Safety Best Practice**: Always fund a dedicated low-balance Agent wallet on Base (`eip155:8453`) with USDC only (0 ETH needed; EIP-3009 signatures are gasless). Two-phase SLA guarantees no charge on HTTP 503 upstream failure.

## Tool Selection Cheatsheet

| User Intent | Endpoint / MCP Tool | Price |
| :--- | :--- | :---: |
| "Where are funding rate arb opportunities right now?" | `funding_extremes` (`GET /v1/intel/funding-extremes`) | `$0.02` |
| "What tokens are trending on Base/Solana and aren't rugs?" | `trending_tokens` (`GET /v1/intel/trending-tokens/:chain`) | `$0.03` |
| "Best safe stablecoin DeFi yields on Base?" | `defi_yields` (`GET /v1/intel/defi-yields/:chain?stablecoinOnly=true`) | `$0.03` |
| "Find mispriced Polymarket prediction markets" | `polymarket_top_edges` (`GET /v1/intel/polymarket-top-edges`) | `$0.05` |
| "Is 0x... a honeypot or rug?" | `token_audit` (`GET /v1/intel/token-audit/:chain/:address`) | `$0.03` |
| "Give me BTC/ETH perp consensus and regime" | `alpha_brief` (`GET /v1/intel/alpha-brief/:symbol`) | `$0.05` |
| "Are smart wallets accumulating 0x...?" | `smart_money` (`GET /v1/intel/smart-money/:chain/:address`) | `$0.06` |
| "Analyze Polymarket slug X vs breaking news" | `polymarket_edge` (`GET /v1/intel/polymarket-edge/:marketSlug`) | `$0.08` |

*Not Financial Advice (NFA). Objective cross-verified data heuristics only.*
