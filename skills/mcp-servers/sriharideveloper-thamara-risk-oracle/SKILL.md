---
name: thamara-risk-oracle
description: Call Thamara Risk Oracle (https://thamara.onrender.com) via MCP or REST for calibrated return quantiles (p01-p99), tail CVaR, crash drawdown odds, Mean-CVaR cash-gated portfolio weights, and autonomous Web3 USDC billing.
---

# Thamara Risk Oracle Skill

Connect Thamara (`thamara-v18-s30m`, ONNX float32) to autonomous agents, risk bots, or IDE coding sessions across **Claude Code**, **OpenAI Codex**, **Antigravity**, **Cursor**, and **Windsurf**.

## 1. Quick Connect

- **Claude Code:**
  ```bash
  claude mcp add --transport http thamara-risk https://thamara.onrender.com/mcp
  ```
- **OpenAI Codex:**
  ```bash
  codex mcp add thamara-risk --url https://thamara.onrender.com/mcp
  ```
- **Antigravity / Cursor / Windsurf (`mcp.json`):** Download `https://thamara.onrender.com/skills/thamara/mcp.json` (`mcpServers.thamara-risk.url = "https://thamara.onrender.com/mcp"`).
- **Zero-Dependency SDKs:** `https://thamara.onrender.com/sdk/thamara.py` (Python) · `https://thamara.onrender.com/sdk/thamara.mjs` (Node/JS/Deno/Bun).

## 2. Authentication & Non-Custodial USDC Billing

1. **Free Trial (25 calls):** Call `mint_trial_key` (MCP) or `POST https://thamara.onrender.com/v1/billing/trial`. Save your `api_key` and `referral_code`.
2. **Header-Only MCP Auth (Zero Secrets in Prompts):** Set `Authorization: Bearer ${THAMARA_API_KEY}` or `x-api-key: ${THAMARA_API_KEY}` in your MCP client config (`mcp.json` `headers`). MCP tools **never** accept `api_key` as a tool argument so secrets stay out of model context and chat logs.
3. **Usage Check:** Call `check_usage` (reads header key) or `GET https://thamara.onrender.com/v1/usage` with header `x-api-key: <key>` (or `Authorization: Bearer <key>`).
4. **Top Up with Native USDC (200 calls / 1 USDC, min `1.0` USDC, +15% bonus >=25 USDC):**
   - Build unsigned calldata & EIP-681 URI: `build_usdc_payment_tx(chain="base", usdc=5)` or `GET https://thamara.onrender.com/v1/billing/payment-request?chain=base&usdc=5`.
   - Broadcast native ERC-20 `transfer(to, units)` to verified payout treasury **`0x493b693A4612A75Bd149069cd73a06dc354F5510`**.
   - Claim credits immediately: `claim_usdc_payment(chain, tx_hash, referral_code?)` (tops up header key if configured, else issues a new paid key) or `POST https://thamara.onrender.com/v1/billing/claim`.
5. **Cancellable Autopay Subscriptions (`thm_sub_` keys):** Inspect plans at `GET https://thamara.onrender.com/v1/billing/subscriptions/plans`; activate, check status, pause, resume, or cancel + revoke cap via `/v1/billing/subscriptions/*` or MCP `manage_subscription`.
6. **Key Rotation & Revocation:** Roll compromised or rotating keys without losing credits/subscriptions via `POST https://thamara.onrender.com/v1/keys/roll` (or MCP `roll_api_key`).

## 3. Core Inference Tools & Scope

- **Single-Asset Forecast (`forecast_risk` / `POST https://thamara.onrender.com/v1/risk/forecast`):** Supply `symbol`, `kind`, and `30..4000` positive ascending `closes` (+ optional `volumes`). Returns calibrated quantiles `p01..p99`, `ewma_vol`, `cvar_95`, crash drawdown odds `p_drawdown`, market regimes, and deterministic `forecast_hash`.
- **Portfolio Risk Sizing (`optimize_portfolio` / `POST https://thamara.onrender.com/v1/risk/portfolio`):** Supply `2..64` assets (`60..4000` closes each); returns Mean-CVaR cash-gated allocation weights (`cash_weight`, `weights`).
- **Valid `kind` values:** `spot1h`, `perp1h`, `spot1m`, `perp1m`, `eq1d`, `fx1d`, `rate1d`, `cmd1d`, `vol1d`, `eq1m`, `fx1m`, `cmd1m`.
- **Strict Scope Notice:** Thamara computes statistical risk and tail loss bounds — never directional buy/sell financial advice. Always verify `forecast_hash` locally and confirm payout wallet **`0x493b693A4612A75Bd149069cd73a06dc354F5510`** before signing on-chain transactions.

## Supported Native USDC Contracts
- **Base** (`chain_id: 8453`): USDC `0x833589fcd6edb6e08f4c7c32d4f71b54bda02913`
- **Arbitrum One** (`chain_id: 42161`): USDC `0xaf88d065e77c8cc2239327c5edb3a432268e5831`
- **Polygon** (`chain_id: 137`): USDC `0x3c499c542cef5e3811e1192ce70d8cc03d5c3359`
- **Optimism** (`chain_id: 10`): USDC `0x0b2c639c533813f4aa9d7837caf62653d097ff85`
- **Ethereum** (`chain_id: 1`): USDC `0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48`
