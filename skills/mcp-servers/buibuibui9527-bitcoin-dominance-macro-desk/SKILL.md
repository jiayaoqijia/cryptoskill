---
name: bitcoin-dominance-macro-desk
description: Real-time Bitcoin L1 mempool fee/difficulty telemetry, global crypto market cap & BTC/ETH/SOL dominance, Ethereum live gas gwei, and Hyperliquid perpetual funding bias via zero-key official APIs and Remote MCP.
---

# Bitcoin Network & Crypto Global Dominance Macro Desk

Give quant trading agents, market research copilots, and crypto alert bots an instant Layer-1 + global dominance macro dashboard with zero upstream API keys.

## When to Use This Skill
- Checking live Bitcoin mempool fee pressure (`fastestFee` / `halfHourFee` sat/vB), difficulty retarget countdown, and recent mining pool block cadence before broadcasting high-value BTC transactions.
- Classifying BTC Dominance vs Altseason rotation using live global market cap, 24h spot volume, BTC/ETH/SOL/USDT/USDC dominance percentages, and Ethereum Mainnet gas gwei.
- Combining Layer-1 congestion with Hyperliquid funding APR and Fear & Greed for automated morning desk reports.

## Zero-Key Remote MCP Setup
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
Or Streamable HTTP endpoint: `https://b2b-x402-gateway.lushha21.workers.dev/mcp`

## Core Tools & Parameters

| Tool Name | Upstream Sources | Parameters | Key Signal |
| :--- | :--- | :--- | :--- |
| `crypto_global_dominance` | CoinGecko Global + Blockscout ETH | *(none)* | Total mcap, BTC/ETH/SOL/USDT dominance %, altseason regime, ETH gas gwei |
| `bitcoin_mempool_network` | Mempool.space API | `maxBlocks` (`1–10`) | Recommended fees (sat/vB), congestion regime, difficulty retarget %, recent blocks |
| `crypto_market_regime` | Fear & Greed + Mempool + Hyperliquid + DeFiLlama | `coin` | Unified macro regime label & contrarian bias |
| `hyperliquid_funding` | Hyperliquid Perps API | `coin`, `maxItems` | Extreme annualized funding APR (%) & open interest |

## Recommended 3-Step Desk Workflow
1. **Macro Tape & Dominance**: Call `crypto_global_dominance` to check `dominanceRegime` (`BTC_DOMINANCE_HIGH` vs `ALTSEASON_ROTATION`) and live Ethereum gas load.
2. **Bitcoin L1 Congestion**: Call `bitcoin_mempool_network` to read recommended sat/vB fees and difficulty retarget % change.
3. **Derivatives Confirmation**: Call `crypto_market_regime` or `hyperliquid_funding` to check whether spot dominance aligns with perp funding skew.

## Live Sandboxes, Direct Shop & Monthly Plans
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/crypto-global-dominance
- **Live Telegram Alpha Bot**: https://t.me/b2b_x402_alpha_bot
- **Direct Base x402 Starter Kits ($19 USDC, 0% Fee)**: https://b2b-x402-gateway.lushha21.workers.dev/shop
- **RapidAPI DeFi Macro Storefront ($0–$99/mo)**: https://rapidapi.com/%E9%AD%AF21/api/hyperliquid-funding-rates-defi-macro-api
