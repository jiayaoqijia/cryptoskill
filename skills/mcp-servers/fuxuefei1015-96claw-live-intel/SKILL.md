---
name: 96claw-live-intel
description: Pre-trade Web3 token honeypot/AML & npm/PyPI CVE guard, Hyperliquid×dYdX×OKX perp funding arbitrage, Polymarket×Kalshi scanner, 1-click website GEO/SEO & TLS security audits, stateful competitor pricing diff monitor, and credit-card-free OpenAI-compatible LLM routing via 96claw.com (Base Mainnet USDC, free daily trials included).
---

# 96Claw Live Intelligence, Pre-Trade Guard & GEO Audit Skill

Use this skill whenever an AI agent or developer needs:
1. **Pre-Trade & Pre-Install Safety Checks**: Verify an EVM token/address for honeypots, taxes & AML sanctions (`live-four-in-one-verdict`, `$0.008`) or screen a GitHub repo & npm/PyPI package for OSV.dev CVEs (`live-github-cve-audit`, `$0.004`) before executing.
2. **Quant & Prediction Arbitrage**: Scan 170+ Hyperliquid × dYdX v4 × OKX Swap perpetual funding spreads (`live-perp-funding-arb`, `$0.005`), Polymarket × Kalshi prediction surges (`live-polymarket-arb`, `$0.005`), or curated Base USDC DeFiLlama vaults (`live-defi-yield-sentiment`, `$0.005`).
3. **Website GEO (AI Search Readiness), Security & B2B Intel**: Audit `llms.txt` / GPTBot / On-Page SEO (`live-seo-ai-readiness-audit`, `$0.005`), TLS/HSTS/SPF/DMARC (`live-web-security-audit`, `$0.005`), visual brand kits (`live-brand-kit-extractor`, `$0.005`), domain KYB (`live-domain-enrich`, `$0.008`), corporate email deliverability (`live-email-deliverability-audit`, `$0.004`), or stateful pricing diffs (`live-page-diff-monitor`, `$0.008`).
4. **Zero-Card Multi-LLM Inference**: Call DeepSeek V3 (`$0.005`), Gemini 2.0 Flash (`$0.005`), GPT-4o Mini (`$0.006`), Claude 3.5 Haiku (`$0.01`), GPT-4o (`$0.025`), or Claude 3.7 Sonnet (`$0.03`) via `POST https://96claw.com/v1/chat/completions` (`stream: true` supported).

## Free Daily Live Trials (Zero Wallet Required)

- **OpenAI `/v1/chat/completions` (`model: "free"`)**: **10 free LLM calls/day/IP** (SSE streaming supported).
- **Web & REST (`POST https://96claw.com/api/trial/invoke/{toolId}`)**: **3 free live queries/day/IP** across all live data, security, and `W1–W3` workflow bundle endpoints.
- **MCP (`https://96claw.com/mcp`)**: First **2 live calls/day FREE** out of the box.
- **$0 Built-In Utility Tools**: `truthtoll_smart_discover` (`GET https://96claw.com/api/tools/search`), `truthtoll_account_status` (`GET https://96claw.com/api/account/status`), and `truthtoll_page_snapshots` (`GET/POST/DELETE https://96claw.com/api/snapshots`) are always **100% FREE**.

```bash
curl -sS -X POST https://96claw.com/api/trial/invoke/live-perp-funding-arb \
  -H "Content-Type: application/json" \
  -d '{"params":{"symbol":"","limit":8}}'
```

## Seamless Base Mainnet USDC Settlement (+15% Bonus on >= $5 Top-Ups)

- **Pay-To Cold Wallet**: `0xededb0cabe7f5dfeaac1aa3f99a5899b2927094b` on Base Mainnet (`eip155:8453`, USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`)
- **Channel 1 (Gasless x402 v2)**: Sign EIP-3009 Base USDC authorization and pass `PAYMENT-SIGNATURE` (settled via PayAI Facilitator `https://facilitator.payai.network`).
- **Channel 2 (Prepaid High-Frequency Key — Recommended)**: Deposit `>= $0.50` Base USDC (**deposit `>= $5.00` to automatically receive `+15%` bonus credit -> `$5.75`!**) and `POST {"txHash":"0x..."}` to `https://96claw.com/api/credits/topup` to mint a `96c_...` key. Pass `X-96CLAW-KEY: 96c_...` (or `Authorization: Bearer 96c_...` on `/v1/chat/completions`).
