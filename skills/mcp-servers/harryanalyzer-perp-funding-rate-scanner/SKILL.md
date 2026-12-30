---
name: perp-funding-rate-scanner
description: Compare perpetual funding rates, open interest, basis, and 7d/30d net carry spreads after fees across 7 venues (Binance, Bybit, OKX, Bitget, Hyperliquid, dYdX, Lighter) for one coin ($0.01) or the whole market ($0.05) via Analyzer Finance. Free catalog and input validation; paid calls settle over x402 v2 (9 mainnet chains) or X-Credit-Token.
license: MIT
---

# 7-Venue Perpetual Funding Rate & Carry Scanner

Use this skill when an agent needs to compare live perpetual funding rates, inspect basis and open interest across venues, or find the largest net long/short funding-rate spreads after estimated fees. Funding rates change continuously and historical averages are not guaranteed future returns.

## Endpoints & MCP Tools

| Task | MCP Tool | HTTP Route | Price |
|---|---|---|---|
| Current funding rate of one coin across 7 venues | `buy_funding` | `GET /api/v1/agent-sales/x402/funding` | `$0.01` |
| Full 7-venue funding, basis, OI, 7d/30d averages & `top_arb` scanner | `buy_derivatives` | `GET /api/v1/agent-sales/x402/derivatives` | `$0.05` |
| Free catalog, validation & pricing | `list_offers`, `validate_input` | `GET /api/v1/agent-sales/catalog` | Free |

Covered venues (7): `Binance USDT-M`, `Bybit`, `OKX`, `Bitget`, `Hyperliquid`, `dYdX`, and `Lighter`.

## Workflow

1. **Choose the smallest route for the question:**
   - Single coin current rates & spread -> `buy_funding` (`$0.01`):
     ```text
     GET https://analyzer.finance/api/v1/agent-sales/x402/funding?symbol=BTC/USDT
     ```
   - Full single-coin basis/OI/historical averages OR market-wide top arbitrage pairs -> `buy_derivatives` (`$0.05`):
     ```text
     GET https://analyzer.finance/api/v1/agent-sales/x402/derivatives?symbol=BTC/USDT
     GET https://analyzer.finance/api/v1/agent-sales/x402/derivatives?mode=top_arb&limit=20
     ```
2. **Validate inputs and show the exact price before paying** (unless inside a pre-approved spending limit).
3. **Pay** via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`), prepaid `X-Credit-Token`, or standard `x402 v2` across 9 mainnet chains (Base, Solana, BSC, Arbitrum, Polygon, Avalanche, Robinhood Chain, Arc + Circle Gateway, X Layer).
4. **Report clearly:** list the lowest and highest funding venues, annualized spread, 7d/30d averages where available (note when sparse history leaves averages null), and estimated fee break-even. Never present a carry spread as risk-free profit.

## Wallet & Safety Rules

- Keep keys (`EVM_PRIVATE_KEY`, `SOLANA_PRIVATE_KEY`) and `ANALYZER_CREDIT_TOKEN` in environment variables only.
- Read-only market data; Analyzer never opens positions or holds funds.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Catalog: https://analyzer.finance/api/v1/agent-sales/catalog
- Platform for Human Traders: https://analyzer.finance
