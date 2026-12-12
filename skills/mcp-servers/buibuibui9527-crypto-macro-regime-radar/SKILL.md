---
name: crypto-macro-regime-radar
description: Real-time crypto market regime classification combining Fear & Greed, Bitcoin mempool fees, Hyperliquid perpetual funding arbitrage, Polymarket prediction odds, and DeFiLlama TVL via zero-key official APIs and Remote MCP.
---

# Crypto Macro Regime & Cross-Venue Alpha Radar

Equip quant trading agents, research analysts, and DeFi portfolio bots with real-time macro regime classification, cross-exchange perpetual funding spreads, and live prediction-market implied probabilities—zero upstream API keys required.

## When to Use This Skill
- Generating a morning crypto macro briefing (Risk-On vs Risk-Off regime, Fear & Greed trend, Bitcoin network congestion, and total DeFi TVL momentum).
- Spotting extreme Hyperliquid vs dYdX v4 annualized perpetual funding rate spreads for delta-neutral basis or funding-rate arbitrage.
- Tracking real-money Polymarket event probabilities alongside CoinGecko trending momentum and DeFiLlama stablecoin inflows.

## Zero-Key MCP Configuration
```json
{
  "mcpServers": {
    "b2b-x402-gateway": {
      "command": "npx",
      "args": ["-y", "github:buibuibui9527/b2b-x402-mcp-gateway"]
    }
  }
}
```

## Core Tools & Parameters

| Tool Name | Data Sources | Parameters | Signal Delivered |
| :--- | :--- | :--- | :--- |
| `crypto_market_regime` | Fear & Greed + BTC Mempool + Hyperliquid OI + DeFiLlama TVL | *(none required)* | Unified macro regime label, sentiment trend, fee pressure & funding bias |
| `perp_funding_arbitrage` | Hyperliquid + dYdX v4 | `minSpreadPct`, `maxItems` | Cross-venue annualized funding spread (%), basis bps & long/short legs |
| `bundle_polymarket_alpha` | Polymarket + Hyperliquid + DeFiLlama Stablecoins + CoinGecko | `maxItems` | 4-source sentiment composite in a single structured call |
| `defi_protocol_hacks` | DeFiLlama Hacks & Exploits | `maxItems`, `minLossUsd` | Historical bridge/protocol exploit patterns and technique risks |

## Recommended Quant Briefing Workflow
1. **Classify the Macro Tape**: Start with `crypto_market_regime` to establish whether leverage is overheated (high positive funding + greedy sentiment) or washed out.
2. **Locate Extreme Funding Spreads**: Call `perp_funding_arbitrage` and highlight markets with `|annualizedPct| >= 50%` alongside open interest depth.
3. **Cross-Check Event Catalysts**: Pull `bundle_polymarket_alpha` to align macro event probabilities with stablecoin liquidity expansion or contraction.

## Live Sandboxes, Bots & Production Access
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/crypto-market-regime
- **Live Telegram Signal Bot**: https://t.me/b2b_x402_alpha_bot (`/funding`, `/polymarket`)
- **RapidAPI Dedicated Storefronts**:
  - https://rapidapi.com/%E9%AD%AF21/api/hyperliquid-funding-rates-defi-macro-api
  - https://rapidapi.com/%E9%AD%AF21/api/polymarket-live-prediction-markets-event-odds-api
- **Self-Hosted Starter Kits ($29 on Contra)**: https://contra.com/21_e0hjgh0a/products
