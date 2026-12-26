---
name: 96claw-live-intel
description: Real-time pay-per-call Web3 security audit, Hyperliquid×dYdX perp funding arbitrage, Polymarket×Kalshi odds scanner, US stock/SEC EDGAR filings, competitor pricing diff monitor, and OpenAI-compatible LLM routing via 96claw.com (Base Mainnet USDC, 1 free live trial/day).
---

# 96Claw Live Intelligence & x402 Skill

Use this skill whenever the user asks for live crypto/DeFi risk audits, Hyperliquid or dYdX perpetual funding rates, Polymarket/Kalshi prediction market arbitrage, US stock quotes with SEC EDGAR filings, domain/company enrichment, competitor pricing-page change monitoring, or pay-per-call LLM routing without API keys.

## Free Daily Live Trial (No Wallet Needed — 1/day/IP)

```bash
curl -sS -X POST https://96claw.com/api/trial/invoke/live-perp-funding-arb \
  -H "Content-Type: application/json" \
  -d '{"params":{"symbol":"","limit":8}}'
```

Replace the tool ID with any of the 9 zero-key feeds:
- `live-perp-funding-arb` (`$0.005`) — Hyperliquid × dYdX funding arbitrage
- `live-polymarket-arb` (`$0.005`) — Polymarket × Kalshi volume surges & spreads
- `live-four-in-one-verdict` (`$0.008`) — DexScreener + GoPlus honeypot/AML verdict + shareable SVG card
- `live-us-stock-sec` (`$0.008`) — Yahoo Finance + SEC EDGAR 10-K/10-Q/8-K
- `live-domain-enrich` (`$0.008`) — RDAP domain age + DNS/MX/SPF + GoPlus anti-phishing
- `live-page-diff-monitor` (`$0.008`) — Competitor pricing/changelog snapshot diff
- `live-web-tech-intel` (`$0.004`) — Jina clean Markdown webpage reader & HackerNews intel
- `live-crypto-macro-pulse` (`$0.003`) — CoinGecko quotes + Fear & Greed Index
- `live-wallet-portfolio-audit` (`$0.005`) — Base + Ethereum balance & GoPlus AML audit + SVG card

## Paid High-Frequency Calls (Base Mainnet USDC)

- **MCP Endpoint**: `https://96claw.com/mcp`
- **OpenAI-Compatible LLM Gateway**: `POST https://96claw.com/v1/chat/completions` (`$0.005–$0.03` per call for DeepSeek V3, Gemini 2.0 Flash, GPT-4o Mini, Claude 3.5 Haiku, GPT-4o, Claude 3.7 Sonnet)
- **Payment Channels**:
  1. Standard gasless x402 v2 (`PAYMENT-SIGNATURE` via PayAI Facilitator `https://facilitator.payai.network`)
  2. Direct Base Mainnet USDC (`X-PAYMENT-TX: 0x...` to `0xededb0cabe7f5dfeaac1aa3f99a5899b2927094b`)
  3. Prepaid USDC key (`POST https://96claw.com/api/credits/topup` -> `Authorization: Bearer 96c_...` or `X-96CLAW-KEY`)
