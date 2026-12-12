---
name: hyperliquid-funding-arbitrage
description: Monitor live Hyperliquid perpetual futures funding rates (hourly & annualized APR), open interest, and 24h volume across BTC, ETH, SOL, and 150+ perps to spot funding-rate arbitrage and crowded trades.
---

# Hyperliquid Funding Rate & Perp Arbitrage Skill

Use this skill whenever the user asks for crypto perpetual funding rates, Hyperliquid open interest, delta-neutral carry yields, or crowded long/short signals.

## Live Zero-Key Endpoints (`https://b2b-x402-gateway.lushha21.workers.dev`)

### 1. Free Live Preview ($0)
- Top markets by funding APR: `GET /preview/hyperliquid-funding?sortBy=funding`
- Specific ticker (e.g. BTC/ETH/SOL): `GET /preview/hyperliquid-funding?coin=BTC`

### 2. Full Structured Feeds (x402 Base USDC, Prepaid `X-API-Key`, or RapidAPI)
- **Hyperliquid Perp Funding & OI (up to 50 markets, $0.015)**: `GET /v1/hyperliquid-funding?sortBy=funding&maxItems=30`
- **DeFi Macro & Liquidity Bundle ($0.045)**: `GET /v1/bundle-defi-macro`
- **360° Crypto Token Risk & Momentum Report ($0.250)**: `GET /v1/report-token-risk?token=SOL`
- **Prepaid API Key Pass (1,000 credits for $5)**: `GET /v1/pass-pro`

### 3. RapidAPI Credit-Card Option
No crypto wallet? Subscribe Free ($0) / Pro ($9) / Ultra ($29) at https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway.

### 4. Analysis Output
Always present: top 5 highest positive APR markets (`longs_pay_shorts` carry opportunity), top 5 most negative APR markets (`shorts_pay_longs`), Open Interest USD, and 24h volume context.
