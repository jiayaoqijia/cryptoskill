---
name: enterprise-daily-macro-brief
description: Generate an executive daily intelligence briefing combining 8 live official sources (SEC Form D, SEC 8-K, CISA KEV zero-days, EU TED tenders, World Bank, DeFiLlama TVL, Polymarket odds, and CoinGecko trending) in one API call.
---

# Executive Daily Macro, Markets & Security Briefing Skill

Use this skill whenever the user asks for a daily executive morning briefing covering startup fundraising, corporate SEC events, active zero-day vulnerabilities, government tenders, DeFi capital flows, and prediction markets.

## Single-Call Flagship Endpoint (`https://b2b-x402-gateway.lushha21.workers.dev`)

### 1. Free Live Preview ($0)
- `GET /preview/snapshot-enterprise-daily`

### 2. Full 8-Source Enterprise Snapshot ($1.00 USDC or RapidAPI Subscription)
- `GET /v1/snapshot-enterprise-daily?itemsPerSource=10`
- **Prepaid API Key Pass (1,000 credits for $5)**: `GET /v1/pass-pro`
- **Credit-Card Monthly Plans (RapidAPI)**: https://rapidapi.com/%E9%AD%AF21/api/b2b-x402-intelligence-gateway

### 3. Output Format
Structure the daily briefing into 4 clean sections: (1) Capital & M&A (SEC Form D & 8-K), (2) Active Security Risks (CISA KEV), (3) Global GovTech Deals (EU TED & World Bank), and (4) Crypto & Prediction Markets (DeFiLlama, Polymarket, CoinGecko).
