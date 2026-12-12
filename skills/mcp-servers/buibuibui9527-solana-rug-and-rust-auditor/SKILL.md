---
name: solana-rug-and-rust-auditor
description: Multi-chain Solana & EVM token rug-pull auditing plus 4-ecosystem open-source supply-chain security scanning (Rust Cargo, Python PyPI, npm, Go modules) via zero-key live official APIs and Remote MCP.
---

# Solana Token Rug-Pull & Multi-Language Supply-Chain Auditor

Protect trading bots, Web3 protocols, and engineering pipelines in one unified skill—combining live on-chain token risk audits (`Solana` + `Base`/`ETH`/`Arbitrum`/`BSC`) with 4-language open-source CVE and maintainer health audits (`Rust`, `Python`, `Node.js`, `Go`).

## When to Use This Skill
- Auditing a new Solana SPL token mint before buying or integrating liquidity (checking RugCheck risk flags, LP locks, and DexScreener depth).
- Verifying an EVM smart contract on Base, Ethereum, Arbitrum, or BSC (Sourcify exact source verification + GoPlus + Honeypot.is dual-provider tax/honeypot checks).
- Scanning `Cargo.toml`, `requirements.txt`, `package.json`, or `go.mod` dependencies against Google `deps.dev`, `OSV.dev`, and `RustSec` before production deployment.

## Zero-Key MCP Configuration
```json
{
  "mcpServers": {
    "b2b-x402-gateway": {
      "command": "npx",
      "args": ["-y", "github:buibuibui9527/b2b-x402-mcp-gateway"]
    }
  }
}
```

## Core Tools & Parameters

| Tool Name | Upstream Sources | Parameters | Output Highlight |
| :--- | :--- | :--- | :--- |
| `solana_token_audit` | RugCheck.xyz + DexScreener | `mint` (Solana SPL mint address) | 0–100 risk score, LP lock %, mint/freeze flags, live DEX liquidity |
| `smart_contract_verification` | Sourcify v2 + GoPlus + Honeypot.is + DexScreener | `chain` (`base`/`ethereum`/`arbitrum`/`bsc`), `address` | Source match verification + honeypot/tax audit + 0–100 risk score |
| `rust_crate_security` | Crates.io + Google deps.dev + OSV.dev/RustSec | `crateName` (e.g. `tokio`) | Downloads, latest release, CVE/RustSec advisories, 0–100 risk score |
| `pypi_package_security` | PyPI + Google deps.dev + OSV.dev | `packageName` (e.g. `langchain`) | Python AI package vulnerability count & severity score |
| `npm_package_security` | npm Registry + Google deps.dev + OSV.dev | `packageName` (e.g. `express`) | Weekly downloads, OSV advisories, supply-chain risk score |
| `go_module_security` | Go Proxy + Google deps.dev + OSV.dev | `modulePath` (e.g. `github.com/gin-gonic/gin`) | Go module version integrity & CVE report |

## Recommended Agent Audit Workflow
1. **On-Chain Token Pre-Trade Check**: Run `solana_token_audit` (for Solana mints) or `smart_contract_verification` (for EVM contracts). Flag any token with `riskScore >= 60`, active honeypot flag, or liquidity `< $10,000`.
2. **Codebase Dependency Check**: Parse the user's manifest (`Cargo.toml` / `package.json` / `requirements.txt` / `go.mod`) and invoke the corresponding security tool to list critical CVEs with exact upgrade recommendations.
3. **Deep 360° Escalation**: For high-stakes tokens, invoke `report_token_risk` (`$0.25 USDC` x402) for a multi-source executive risk brief.

## Live Sandboxes, Kits & Production Access
- **Live Browser Sandbox**: https://b2b-x402-gateway.lushha21.workers.dev/tools/solana-token-audit
- **Live Telegram Bot**: https://t.me/b2b_x402_alpha_bot (`/rug`)
- **Self-Hosted Multi-Chain Scanner Starter Kit ($29 Instant ZIP)**: https://contra.com/products/7TrvMeur-multi-chain-rug-pull-and-hyperliquid-funding-scanner-kit
- **PayAPI Market (32+ Base USDC Endpoints)**: https://payapi.market/provider/lushha21
