---
name: crypto-token-risk-check
description: Check an EVM, Arc or Solana token for honeypot signs, buy/sell taxes, impersonator risk and DEX liquidity ($0.02), screen a recipient EVM or Solana wallet address ($0.01), inspect another x402 seller before paying ($0.01), or get a free LI.FI swap/bridge quote with built-in receiving-token risk warnings via Analyzer Finance. Free validation and swap quotes; risk checks are paid per call over x402 v2 (9 mainnet chains) or X-Credit-Token.
license: MIT
---

# Crypto Token, Wallet & Seller Risk Check

Use this skill before an agent swaps a token, transfers funds to an unknown EVM or Solana address, or pays another x402 seller. Analyzer Finance returns objective findings and a `warning_level` (`none`, `warning`, `severe`) — it warns and the caller decides. It never guarantees a token or address is safe and never submits transactions on your behalf.

## Endpoints & MCP Tools

| Task | MCP Tool | HTTP Route | Price |
|---|---|---|---|
| Token scam-risk & DEX liquidity (EVM, Arc, Solana) | `buy_token_security` | `GET /api/v1/agent-sales/x402/token-security` | `$0.02` |
| EVM or Solana wallet address risk (GoPlus sanctions/phishing/scam) | `buy_address_risk` | `GET /api/v1/agent-sales/x402/address-risk` | `$0.01` |
| Inspect another x402 seller before paying it | `buy_seller_check` | `GET /api/v1/agent-sales/x402/seller-check` | `$0.01` |
| Free LI.FI swap/bridge quote + token check (Relay paused) | `quote_swap` | `POST /api/v1/agent-sales/swap/quote` | Free (`35 bps` swap fee) |
| Free validation & live prices | `list_offers`, `validate_input` | `GET /api/v1/agent-sales/catalog` | Free |

## Workflow

1. **Check prices and validate inputs for free:**
   ```bash
   curl -s https://analyzer.finance/api/v1/agent-sales/catalog | jq '{prices: {token_security: .prices.token_security, address_risk: .prices.address_risk, seller_check: .prices.seller_check}}'
   ```
2. **Tell the user the exact price (`$0.01`–`$0.02`) before spending** unless within a pre-approved budget.
3. **Run the check** via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`), `X-Credit-Token`, or standard `x402 v2` across 9 mainnet chains (Base, Solana, BSC, Arbitrum, Polygon, Avalanche, Robinhood Chain, Arc + Circle Gateway, X Layer):
   ```text
   GET https://analyzer.finance/api/v1/agent-sales/x402/token-security?chain=base&token_address=0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913
   GET https://analyzer.finance/api/v1/agent-sales/x402/address-risk?chain=base&address=0x...
   GET https://analyzer.finance/api/v1/agent-sales/x402/seller-check?url=https://example.com/x402/resource
   ```
4. **Report every finding honestly.** A `warning_level` of `none` means no warning was found in checked sources — never tell the user a token or address is "safe". Every delivered token check also returns a shareable public card under `card`.
5. **For swaps (`quote_swap`):** inspect `token_check` warnings with the user before setting `acknowledge_risk: true`. Never sign or broadcast without explicit user approval.

## Wallet & Safety Rules

- Read keys (`EVM_PRIVATE_KEY`, `SOLANA_PRIVATE_KEY`) or `ANALYZER_CREDIT_TOKEN` from environment variables only; never print secrets or ask for a main-wallet seed phrase.
- Supported token-check chains: `ethereum`, `base`, `arbitrum`, `bsc`, `polygon`, `optimism`, `avalanche`, `linea`, `robinhood`, `arc`, and `solana` (Solana mints are case-sensitive).
- Do not include secrets or API keys in URLs passed to `seller_check`.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Catalog: https://analyzer.finance/api/v1/agent-sales/catalog
- Platform for Human Traders: https://analyzer.finance
