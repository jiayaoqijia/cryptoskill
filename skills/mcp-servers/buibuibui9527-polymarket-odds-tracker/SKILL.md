---
name: polymarket-odds-tracker
description: Track live Polymarket prediction market probabilities, 24h trading volume, liquidity depth, and mispriced macro/crypto event odds via zero-key official APIs and x402 Base USDC.
---

# Polymarket Prediction Market Odds Tracker Skill

Use this skill whenever the user asks for live Polymarket odds, event probabilities, prediction-market volume leaders, or macro/crypto consensus pricing.

## Live Zero-Key Endpoints (`https://b2b-x402-gateway.lushha21.workers.dev`)

### 1. Free Live Preview ($0)
- `GET /preview/polymarket-markets`
- `GET /preview/coingecko-trending`

### 2. Full Datasets (x402 Base USDC, Prepaid `X-API-Key`, or RapidAPI)
- **Polymarket Live Markets & Odds ($0.012)**: `GET /v1/polymarket-markets?maxItems=25`
- **360° Crypto Risk + Prediction Context ($0.250)**: `GET /v1/report-token-risk?token=BTC`
- **8-Source Enterprise Daily Snapshot ($1.000)**: `GET /v1/snapshot-enterprise-daily`
- **Credit-Card Monthly Plans**: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway

### 3. Output Format
Rank markets by 24h volume or liquidity, show explicit implied YES/NO probabilities, and highlight sharp divergences vs. spot crypto momentum.
