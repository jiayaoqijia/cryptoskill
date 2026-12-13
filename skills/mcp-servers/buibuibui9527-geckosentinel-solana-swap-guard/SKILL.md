---
name: geckosentinel-solana-swap-guard
description: Risk-gated autonomous Solana pre-swap safety guard & Remote MCP server verifying live CoinGecko/DEX liquidity, SPL mint/freeze authority revocation on Solana Mainnet RPC, and slippage bounds before Jupiter execution.
---

# GeckoSentinel — Autonomous Risk-Gated Solana Swap Guard & Remote MCP

Protect Solana trading agents and wallets from rug pulls, mintable/freezable SPL tokens, and thin-liquidity slippage traps in ~480ms with zero API keys.

## When to Use This Skill
- Before executing any Solana DEX swap (Jupiter, Raydium, Orca, Meteora) in an AI agent or bot.
- Auditing whether a Solana SPL token has revoked `mintAuthority` and `freezeAuthority` directly via Solana Mainnet RPC.
- Checking live token liquidity, 24h volume, and estimated trade price impact for a target USD budget.

## Zero-Key Remote MCP Configuration
```json
{
  "mcpServers": {
    "geckosentinel-solana-agent": {
      "url": "https://geckosentinel-agent.lushha21.workers.dev/mcp"
    }
  }
}
```

## Live Web Tools & Companion Ecosystem
- **GeckoSentinel Agent Console:** https://geckosentinel-agent.lushha21.workers.dev/
- **SafeSwap Check (Plain-English Safety + Solana Blink):** https://safeswap-check.lushha21.workers.dev/
- **PoolEdge Solana (LP APR vs Impermanent Loss + Perp Basis):** https://pooledge-solana.lushha21.workers.dev/
- **84-Tool Zero-Key B2B, DeFi & Security MCP Gateway:** https://b2b-x402-gateway.lushha21.workers.dev/tools
- **Open-Source Repo (MIT):** https://github.com/buibuibui9527/geckosentinel-agent

## Exposed Remote MCP Tools
| Tool Name | Purpose | Inputs |
| :--- | :--- | :--- |
| `run_risk_gated_solana_agent` | Runs full 4-step risk-gated evaluation (liquidity -> Mainnet SPL authority -> guardrails -> Jupiter route) | `goal`, `budgetUsd`, `minLiquidityUsd`, `requireRevokedMintFreeze` |
| `scan_solana_coingecko_candidates` | Scans live Solana token pools and liquidity depth | `goal` |
| `verify_solana_mint_authority` | Direct Solana Mainnet RPC `getAccountInfo` SPL authority check | `mint` |
