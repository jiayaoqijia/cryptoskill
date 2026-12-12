---
name: crypto-token-risk-auditor
description: Audit any EVM or Solana crypto token for honeypot/rug-pull contract risks, live Hyperliquid funding rates, DEX liquidity, stablecoin flows, and Polymarket odds using zero-key official APIs and x402 Base USDC.
---

# Crypto Token Risk & Funding Auditor Skill

Use this skill whenever the user asks to audit a token, check if a smart contract is a honeypot/rug-pull, inspect Hyperliquid perpetual funding rates, or compile a 360-degree crypto risk briefing.

## Zero-Key Live Endpoints (No Signup Required)

Base URL: `https://b2b-x402-gateway.lushha21.workers.dev`

### Step 1: Fast Free Live Preview (HTTP 200, $0)
Start by testing or previewing live data with zero auth:
- Smart Contract Rug/Honeypot Check: `GET /preview/token-security-audit?chainId=8453&address=<0xCONTRACT>`
- Hyperliquid Perp Funding Rates: `GET /preview/hyperliquid-funding?coin=BTC`
- CoinGecko Trending Momentum: `GET /preview/coingecko-trending`
- Polymarket Live Prediction Odds: `GET /preview/polymarket-markets`

### Step 2: Full Structured Data (x402 Base USDC, Prepaid `X-API-Key`, or RapidAPI)
- **Single-Call 360° Crypto Risk Report ($0.25 USDC — combines 6 live feeds)**:
  `GET /v1/report-token-risk?token=SOL&chain=solana`
- **GoPlus EVM Honeypot & Tax Scanner ($0.020 USDC)**:
  `GET /v1/token-security-audit?chainId=8453&address=<0xCONTRACT>`
- **Hyperliquid Perpetual Funding Rates ($0.015 USDC)**:
  `GET /v1/hyperliquid-funding?sortBy=funding&maxItems=20`
- **DeFi Macro Liquidity Bundle ($0.045 USDC)**:
  `GET /v1/bundle-defi-macro`

### Step 3: Payment Options
1. **Autonomous x402 v2 (Base Mainnet USDC)**: Handle HTTP `402` via `PAYMENT-REQUIRED` header (zero signup).
2. **Prepaid API Key Pass (Best for high volume)**: Pay once via `GET /v1/pass-pro` ($5 = 1,000 credits, `$0.005/credit`) and send `X-API-Key: b2b_live_...`.
3. **Credit Card Monthly Plans (No Wallet)**: Subscribe at https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway.

### Step 4: Output Format
Always report:
1. Contract Risk Score (`0-100`) & Flags (`HONEYPOT`, `HIGH_SELL_TAX`, `MINTABLE`, `UNVERIFIED_SOURCE`).
2. Liquidity & Volume metrics (DEX reserves, 24h volume, funding APR).
3. Clear verdict: `LOW RISK`, `MEDIUM CAUTION`, or `CRITICAL AVOID`.
