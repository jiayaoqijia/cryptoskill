---
name: poolproof
description: Run 23 zero-key DeFi/Solana/EVM checks, live cross-venue market/risk feeds (Hyperliquid HIP-3 RWA/equities, 6-venue perp funding spreads with liquidity/actionable filters, 1m L2 orderbook microstructure, multi-chain DeFi liquidations across 56 lending markets/21 chains with large events & bad-debt detection, pump.fun creator history, batch wallets, token safety with DexScreener market context, exit cost, stablecoin pegs, pools, chain TVL) and open-web/domain/dev utilities (URL/PDF to Markdown, DNS/RDAP/TLS/ASN, HTTP probe, GitHub, ArXiv, Telegram, SEC EDGAR, npm/PyPI + OSV) via Poolproof MCP/REST with free tier and optional x402 Base USDC auto-pay.
license: MIT
compatibility: Requires Node.js >= 20 (npx -y poolproof-mcp) or HTTPS access to https://poolproof.ru
metadata:
  author: nojeans
  version: "1.3.0"
  homepage: https://poolproof.ru
  repository: https://github.com/nojeans/poolproof-mcp
---

# Poolproof — DeFi/Solana Verification & Open-Web Utilities

Poolproof provides **23 interactive MCP tools** (plus 1 REST-only bulk dataset export, 24 endpoints total) that return verifiable facts and structured `flags` — never ratings, scores, or investment advice.

- **No accounts, no API keys, no monthly subscriptions.**
- **Free tier:** `3 calls/hour/IP` (`6 calls/hour` per `/24` subnet), shared across `/free/*` and `/mcp`.
- **Paid tier (x402 v2):** `$0.003–$0.020` per call in Base USDC (`eip155:8453`), settled automatically by `poolproof-mcp` when the free tier limit is hit and an optional dedicated hot wallet key is configured. Checks returning `ok: false` are never settled.

---

## Setup

### Option 1: Stdio MCP (`npx -y poolproof-mcp`) — Recommended

Supports the free tier plus optional automatic x402 v2 Base USDC payments:

```json
{
  "mcpServers": {
    "poolproof": {
      "command": "npx",
      "args": ["-y", "poolproof-mcp"],
      "env": {
        "POOLPROOF_PAYMENT_MODE": "auto",
        "POOLPROOF_MAX_PRICE_USDC": "0.025",
        "POOLPROOF_MAX_SESSION_USDC": "0.50"
      }
    }
  }
}
```

To enable automatic x402 Base USDC micro-payments after the free tier limit, add a **dedicated low-balance Base hot wallet** (`POOLPROOF_EVM_PRIVATE_KEY`: `0x` + 64 hex). Never pass a main treasury key. `poolproof-mcp` enforces hard per-call and per-session spend caps, validates chain (`eip155:8453`) and USDC contract, and pins the recipient address to Poolproof by default.

### Option 2: Direct Remote Streamable HTTP MCP (Zero Install, Free Tier)

Point any Streamable HTTP MCP client at:

```text
https://poolproof.ru/mcp
```

---

## Recommended Agent Workflows

### 1. Solana Token & Deployer Due Diligence
Before touching a Solana token:
1. Call `safety` (`mint`) — checks live mint/freeze authority, holder concentration, Token-2022 transfer risks, cached DexScreener market context (`price_usd`, `liquidity_usd`, `volume_24h_usd`, `fdv_usd`, `pair_created_at`, `THIN_LIQUIDITY`), and fused deployer history.
2. Call `launch` (`mint`) or `deployer` (`wallet`) — checks how many prior tokens this creator wallet launched since `2026-08-10`, how many reached the exchange, and whether the creator bought their own bonding curve.
3. Call `exit_cost` (`mint`, `size`) — quotes exiting the position at the user's *actual* size against a live router (not theoretical slippage).
4. Call `known` (`q`) — checks curated research notes for dead redemption bridges, ticker collisions, ended points programmes, or closed marketplaces.

### 2. Live pump.fun Launch Feed & Batch Wallet Screening
1. Poll `launches` (`limit`, optional `only`: `first_time | serial | bought_curve | graduated | clean`) and pass `next_since` as `since` on subsequent calls to fetch only new launches.
2. Screen candidate deployer lists in one call with `deployer_batch` (`wallets`: up to 50 comma-separated via `GET` or up to 100 as JSON array via `POST` / MCP).
3. For offline analysis of the full ledger (`772k+` deployers, `3.3M+` launches), call REST endpoint `GET /free/export/creators` first for the free JSON schema, SHA-256 manifest, and 20 sample rows, then `GET /v1/export/creators` (`$0.250` USDC via x402) to download the hourly `~39 MB` `.csv.gz` snapshot.

### 3. DeFi Yield Pool, Stablecoin Peg & Chain Vitality
1. Call `pool` (`pool` UUID from DefiLlama) to inspect underlying asset pegs, APY sustainability vs history, emission dependence, and exit depth.
2. Call `stable` (`asset` symbol or CoinGecko id) to distinguish a hard $1 redemption anchor from a structurally soft peg using 90 days of history.
3. Call `chain` (`chain` name as DefiLlama spells it) to check 1y/6m/90d/30d TVL trends and separate quiet ecosystems from abandoned ones.
4. Call `known` (`q`) to check for non-feed risks (shut-down bridges, stale data, ticker collisions).
5. For ERC-20 tokens on Base, Ethereum, Arbitrum, Optimism, Polygon, or BSC, call `evm_token` (`address`, optional `chain`) to fuse GoPlus contract security flags (honeypot, taxes, mintable, proxy, holders) with DexScreener liquidity pairs.

### 4. Open-Web, Domain, Developer & Public-Source Research (No API Keys)
- Use `read` (`url`, optional `max_chars`, `include_links`) to convert open web pages or PDFs (up to 5 MB / 50 pages) into clean Markdown and metadata.
- Use `domain_intel` (`domain`) for DNS (`A/AAAA/CNAME/MX/NS/TXT/CAA/SOA`), SPF/DMARC, IANA RDAP registration/expiry/registrar, TLS certificate audit, and Team Cymru IP/ASN lookup in one call.
- Use `http_check` (`url`) for status, manual redirect chain (per-hop latency/IP/status), TLS summary, security headers (`HSTS/CSP/XCTO/XFO/Referrer-Policy`), and passive tech/meta/robots signals.
- Use `github_repo` (`repo`, optional `include_readme`, `max_readme_chars`) for metadata, topics, SPDX license, latest releases, and README excerpt via the official GitHub REST API.
- Use `arxiv` (`id` or `q`, optional `limit`, `sort`) for structured paper metadata and a compact Markdown digest via the official ArXiv Atom API.
- Use `tg_channel` (`channel`, optional `limit`, `before`) for public channel metadata and newest posts from open `t.me/s/` previews.
- Use `sec_filing` (`ticker` or `cik`, optional `form`, `limit`) for official SEC EDGAR filings (`10-K`, `10-Q`, `8-K`, Form 4, NT late-filing alerts, Item 4.02 restatements) and a compact Markdown digest.
- Use `pkg_audit` (`ecosystem`, `name`, optional `version`) to audit npm or PyPI packages via official registries plus OSV.dev CVE/GHSA vulnerability advisories.

### 5. Live Cross-Venue Market & DeFi Risk Feeds (Updated Every 60–120s)
- Use `hip3_rwa` (optional `coin`, `dex`, `min_oi`, `limit`) for 24/7 Hyperliquid HIP-3 RWA, equities, commodities, and pre-IPO OI, NYSE market-closed status, and cross-DEX funding/mark spreads.
- Use `perp_spreads` (optional `coin`, `venue`, `min_apr`, `min_vol`, `min_oi`, `max_basis_bps`, `asset_class`: `crypto|tradfi`, `only_actionable`: `true|false`, `limit`) for cross-exchange perp funding and price basis spreads across Hyperliquid, Lighter, Paradex, dYdX v4, Aster, and Kraken Futures. Pass `only_actionable=true`, `min_vol=1000000`, and `max_basis_bps=50` to filter out skewed or illiquid pairs.
- Use `hl_microstructure` (optional `coin`) for 1-minute Hyperliquid L2 orderbook telemetry (Top 12: spread, $25k round-trip slippage, OBI5/OBI20, 10bp depth, CVD) plus Coinbase spot basis.
- Use `defi_liquidations` (optional `window`: `24h|7d`, `chain`, `protocol`, `limit`) for aggregated liquidation counts, seized USD, bonus USD, `recent_large_events` (`>= $10k` seized or `>= $100` bad debt, sanitized without wallet addresses or tx hashes), `bad_debt_by_venue`, `BAD_DEBT_DETECTED` flag, and median gas USD across **56 lending markets and 21 chains** (Aave V3/V4, Morpho Blue, Euler V2, Lista, Tydro, HyperLend).

---

## Complete Tool Reference (23 MCP Tools)

| MCP Tool | REST Endpoint | Required Args | Optional Args | Price (USDC) |
|---|---|---|---|---:|
| `hip3_rwa` | `GET /v1/hip3-rwa` | — | `coin`, `dex`, `min_oi`, `limit` | `$0.005` |
| `perp_spreads` | `GET /v1/perp-spreads` | — | `coin`, `venue`, `min_apr`, `min_vol`, `min_oi`, `max_basis_bps`, `asset_class`, `only_actionable`, `limit` | `$0.005` |
| `hl_microstructure` | `GET /v1/hl-microstructure` | — | `coin` | `$0.004` |
| `defi_liquidations` | `GET /v1/defi-liquidations` | — | `window`, `chain`, `protocol`, `limit` | `$0.005` |
| `read` | `GET /v1/read` | `url` | `max_chars`, `include_links` | `$0.004` |
| `domain_intel` | `GET /v1/domain-intel` | `domain` | — | `$0.004` |
| `http_check` | `GET /v1/http-check` | `url` | — | `$0.003` |
| `github_repo` | `GET /v1/github-repo` | `repo` | `include_readme`, `max_readme_chars` | `$0.004` |
| `arxiv` | `GET /v1/arxiv` | `id` or `q` | `limit`, `sort` | `$0.003` |
| `tg_channel` | `GET /v1/tg-channel` | `channel` | `limit`, `before` | `$0.004` |
| `sec_filing` | `GET /v1/sec-filing` | `ticker` or `cik` | `form`, `limit` | `$0.004` |
| `pkg_audit` | `GET /v1/pkg-audit` | `ecosystem`, `name` | `version` | `$0.003` |
| `chain` | `GET /v1/chain` | `chain` | — | `$0.003` |
| `pool` | `GET /v1/pool` | `pool` | — | `$0.005` |
| `launch` | `GET /v1/launch` | `mint` | — | `$0.005` |
| `launches` | `GET /v1/launches` | — | `since`, `limit`, `only` | `$0.008` |
| `safety` | `GET /v1/safety` | `mint` | — | `$0.008` |
| `deployer` | `GET /v1/deployer` | `wallet` | — | `$0.008` |
| `evm_token` | `GET /v1/evm-token` | `address` | `chain` | `$0.005` |
| `exit_cost` | `GET /v1/exit-cost` | `mint`, `size` | — | `$0.010` |
| `stable` | `GET /v1/stable` | `asset` | — | `$0.010` |
| `deployer_batch` | `GET/POST /v1/deployer-batch` | `wallets` | — | `$0.015` |
| `known` | `GET /v1/known` | `q` | — | `$0.020` |

**Bulk dataset export (REST/x402 only, not an MCP tool):** `GET /v1/export/creators` (`$0.250` USDC, hourly `~39 MB` `.csv.gz` snapshot of all `772k+` recorded pump.fun deployers; free JSON manifest + 20 sample rows at `GET /free/export/creators`).

---

## Rules & Honest Boundaries

1. **Facts and flags only — never advice.** Report the returned facts, metrics, and `flags` codes clearly. Never convert empty flags into a "safe" rating or buy recommendation.
2. **State observation limits accurately.**
   - Live pump.fun creator recording started on `2026-08-10`; a wallet marked `UNOBSERVED` was not seen since that date — not necessarily new or safe.
   - An empty result from `known` means the entity has not been investigated, not that it is clean.
3. **No bypassing of access controls.** Poolproof strictly never bypasses CAPTCHAs, anti-bot challenges (Cloudflare/Turnstile/DataDome), paywalls, or private Telegram channels. When a target returns `BLOCKED_OR_CHALLENGE` or `CHANNEL_UNAVAILABLE_OR_PRIVATE`, report that honestly instead of trying to circumvent it.
