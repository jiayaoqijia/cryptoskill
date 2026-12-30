---
name: polymarket-kalshi-price-gaps
description: "Search open Polymarket and Kalshi markets ($0.01), scan cross-venue price gaps, YES+NO mispricings and 24-hour movers ($0.05), and build unsigned Polymarket CLOB EIP-712 orders ($0.02) via Analyzer Finance. Zero custody: the buyer signs and submits orders directly. Paid calls settle over x402 v2 (9 mainnet chains) or X-Credit-Token."
license: MIT
---

# Polymarket & Kalshi Price Gaps & Unsigned Order Builder

Use this skill when an agent wants to discover open Polymarket and Kalshi prediction markets, compare cross-venue spreads or 24-hour movers, or prepare an unsigned Polymarket CLOB order payload. Analyzer Finance is strictly non-custodial: it never holds keys, never checks wallet balances, and never posts orders to Polymarket or Kalshi.

## Endpoints & MCP Tools

| Task | MCP Tool | HTTP Route | Price |
|---|---|---|---|
| Search open Polymarket & Kalshi markets by topic | `buy_prediction_search` | `GET /api/v1/agent-sales/x402/prediction-search` | `$0.01` |
| Cross-venue spreads (`top_arb`), `movers`, or filtered `search` | `buy_prediction_arb` | `GET /api/v1/agent-sales/x402/prediction-arb` | `$0.05` |
| Build unsigned Polymarket EIP-712 order & CLOB POST body | `buy_predict_order` | `GET /api/v1/agent-sales/x402/predict-order` | `$0.02` |
| Free catalog & input validation | `list_offers`, `validate_input` | `GET /api/v1/agent-sales/catalog` | Free |

## Workflow

1. **Discover markets or scan gaps** (tell the user the price first unless within a pre-approved budget):
   ```text
   GET https://analyzer.finance/api/v1/agent-sales/x402/prediction-search?query=fed+rate&limit=5
   GET https://analyzer.finance/api/v1/agent-sales/x402/prediction-arb?mode=top_arb&min_liquidity_usd=1000&limit=20
   GET https://analyzer.finance/api/v1/agent-sales/x402/prediction-arb?mode=movers&limit=20
   ```
   Always verify settlement rules and expiry on both venues before treating any cross-venue spread as equivalent.
2. **Build an unsigned Polymarket order (`$0.02`, optional):**
   Use the outcome `token_id` from `buy_prediction_search`, enforce `price * size <= max_cost_usd`, and set `signature_type` (`0` EOA, `1` Proxy, `2` Safe, `3` Deposit Wallet; GTD `expiration` must be at least 180 seconds in the future):
   ```text
   GET https://analyzer.finance/api/v1/agent-sales/x402/predict-order?token_id=...&side=buy&price=0.52&size=10&max_cost_usd=6&maker=0x...
   ```
3. **Inspect `warnings`, then sign and submit locally:**
   - Review `warning_level` and `warnings` before signing `sign.typed_data` locally.
   - Attach the signature to `submit.body.order.signature` (append `sign.check.signature_suffix` for `signature_type=3`), add CLOB API credentials, and submit `submit.body` directly from an eligible jurisdiction.
   - The `$0.02` build fee applies even if you choose not to sign or submit the order.

## Wallet & Safety Rules

- Connect via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`), `X-Credit-Token`, or standard `x402 v2` across 9 mainnet chains.
- Keep private keys, CLOB API secrets, and `ANALYZER_CREDIT_TOKEN` in environment variables only; never print them.
- Buyers are responsible for Polymarket/Kalshi eligibility and jurisdictional compliance.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Catalog: https://analyzer.finance/api/v1/agent-sales/catalog
- Platform for Human Traders: https://analyzer.finance
