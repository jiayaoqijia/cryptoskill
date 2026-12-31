---
name: swaprail
version: 0.3.0
description: Non-custodial best-price token swaps and micro-priced x402 v2 DeFi endpoints across 10 EVM chains via MCP or REST. No API key. Live TxGuard pre-sign safety.
homepage: https://swaprail.txguard.app
---

# SwapRail Agent Skill

**Public address (v0.6.4):** The canonical public URL is https://swaprail.txguard.app. The previous URL https://swaprail.aiutino-sfida.workers.dev still works with the same service, prices, and credits. TxGuard is at https://txguard.app; https://txguard.aiutino-sfida.workers.dev also still works.

Use SwapRail whenever an agent or user needs live multi-chain DEX spot prices, best-price EVM token swap quotes, or TxGuard-verified unsigned swap calldata without custody or API keys.

## Quick Install (1-Click MCP)

- **Cursor (1-click):** [Install SwapRail in Cursor](cursor://anysphere.cursor-deeplink/mcp/install?name=swaprail&config=eyJ1cmwiOiJodHRwczovL3N3YXByYWlsLnR4Z3VhcmQuYXBwL21jcCJ9)
- **VS Code (1-click):** [Install SwapRail in VS Code](vscode:mcp/install?%7B%22name%22%3A%22swaprail%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A%2F%2Fswaprail.txguard.app%2Fmcp%22%7D)
- **Claude Code CLI:** `claude mcp add --transport http swaprail https://swaprail.txguard.app/mcp`
- **Remote Streamable HTTP endpoint:** `https://swaprail.txguard.app/mcp`

## Tools (Free + x402 v2)

1. `swap_chains` — Free: List all 10 supported EVM chains (`base`, `arbitrum`, `ethereum`, `optimism`, `polygon`, `bsc`, `avalanche`, `linea`, `scroll`, `zksync`).
2. `swap_quote` — Free: Best-price quote net of the 0.15% swap fee. Pass `precheck: true` for a free TxGuard token safety check.
3. `swap_build` — Free: Unsigned `{ to, data, value }` transaction + ERC-20 `approval`. Pass `precheck: true` for a free TxGuard tx simulation.
4. `swap_token_price` — **x402 ($0.002 Base USDC):** Multi-chain live DEX spot price + DeFiLlama USD value + liquidity/impact check (`POST /v1/token-price`).
5. `swap_pro_quote` — **x402 ($0.002 Base USDC):** Best-route swap quote + automatic live TxGuard safety verdict + gas USD & slippage guidance (`POST /v1/pro-quote`).
6. `swap_safe_build` — **x402 ($0.005 Base USDC):** Unsigned swap calldata + live TxGuard pre-sign tx simulation & honeypot check; automatically omits `unsignedTx` on `BLOCK` (`POST /v1/safe-build`).

## Recommended Safe-Swap Workflow

1. Call `POST /v1/token-price` ($0.002 USDC) or `POST /v1/pro-quote` ($0.002 USDC) to inspect live DEX spot price, price impact, slippage guidance, and TxGuard safety verdict.
2. Call `POST /v1/safe-build` ($0.005 USDC) with `sender` to receive verified unsigned calldata (automatically withheld if TxGuard returns `BLOCK`).
3. Sign and broadcast from the user's own wallet (SwapRail is strictly non-custodial; pay-after-success via the Coinbase CDP facilitator, with PayAI as fallback).

## Discovery
- x402 Discovery: https://swaprail.txguard.app/.well-known/x402
- x402 Guide & Catalog: https://swaprail.txguard.app/x402
- OpenAPI 3.1: https://swaprail.txguard.app/openapi.json
- APIs.json 0.18: https://swaprail.txguard.app/apis.json
- Agent Card: https://swaprail.txguard.app/.well-known/agent-card.json
- LLMs.txt: https://swaprail.txguard.app/llms.txt
- Companion Pre-Sign Firewall: https://txguard.app/llms.txt

## Prepaid Credit Pass & Agent Skills (v0.5.0)
- `POST /v1/starter-pass` ($0.10 USDC): Mint or top up a 50-credit Starter Pass (`srk_...`, 90-day TTL, `X-SwapRail-Key`, compatible with `x402-fetch` v1 default `maxValue`).
- **Buy / top up Credit Pass ($1.00 USDC = 600 credits, 90-day TTL):** `POST https://swaprail.txguard.app/v1/credit-pass`
- **Check balance:** `GET https://swaprail.txguard.app/v1/credit-balance` with `X-SwapRail-Key: srk_...`
- **Use on micro-endpoints:** send `X-SwapRail-Key: srk_...` or `Authorization: Bearer srk_...` (`/v1/encode-call`: 1 cr, `/v1/token-price`: 2 cr, `/v1/pro-quote`: 2 cr, `/v1/token-prices`: 5 cr, `/v1/safe-build`: 5 cr).
- **Install skills via skills.sh:** `npx skills add idioma/swaprail`
- **TypeScript adapters:** `adapters/agentkit-swaprail-provider.ts` (Coinbase AgentKit) & `adapters/vercel-ai-swaprail.ts` (Vercel AI SDK).
