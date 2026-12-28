---
name: rwa-lp-terminal
description: Query live on-chain RWA liquidity pools (tokenized US stocks & ETFs) across Ethereum, Solana, Base, BSC, and Robinhood Chain, filter by AMM mechanism, and compare passive Net LP fee yields vs MM-tight dilution vs Oracle AMM markout.
homepage: https://rwalp.app
docs: https://rwalp.app/docs
openapi: https://rwalp.app/openapi.json
mcp_endpoint: https://rwalp.app/mcp
api_endpoint: https://rwalp.app/api/pools.json
---

# RWA LP Pools API & Remote MCP Server — AI Agent Skill

Use the zero-install Remote MCP Server (`https://rwalp.app/mcp`) or REST JSON API (`https://rwalp.app/api/pools.json`, OpenAPI 3.1 at `https://rwalp.app/openapi.json`) to query live on-chain **Net LP Fees** for tokenized equities & ETFs (`NVDA`, `TSLA`, `AAPL`, `GOOGL`, `MU`, `SPY`, `QQQ`, `SPCX`, `ANT`, etc.) across Ethereum, Solana, Base, BSC, and Robinhood Chain.

- **Free Tier (`$0`, no key):** `60 req/min` per IP on `/mcp` & `/api/*` (`15 req/min` on live RPC `/api/pool`), 10-minute Edge CDN cache, 4 core MCP tools, 21 Net LP fields (including `poolType`).
- **Pro Tier (`$29/mo` or `$290/yr`):** `300 req/min` (500,000 req/mo UTC fair-use), `<=60s` priority freshness, 38 raw fields (`raw=true`), meme pairs (`includeMemes=true`), CSV export (`format=csv`), `/api/pro/signals`, and `get_pro_market_signals` via `X-API-Key` / `Authorization: Bearer`. Pricing & access: `https://rwalp.app/pricing` (`info@rwalp.app`).

## MCP Tools

1. `find_stock_lp_pools` — Search & rank RWA stock LP pools by `ticker`, `chain`, `mechanism` (`wide_v3` | `mm_tight` | `oracle_amm`), `min_tvl`, `sort_by`, and `limit`.
2. `compare_idle_vs_lp` — Simulate 7d / 14d / 28d Net LP fees vs holding idle stock (`$0`) across Wide V3, Oracle AMM (Metric), and MM-Tight L2.
3. `inspect_pool_risks` — Audit protocol fee switches, `activeConc` JIT dilution, Aero `ve(3,3)` `stakedPct`, LVR fee tier, and Metric markout.
4. `get_rwa_market_summary` — Live 5-chain macro TVL, 24h volume, 24h/7d Net LP fees, and mechanism counts.
5. `get_pro_market_signals` *(Pro)* — Live 24h vs 7d yield spikes, hot Vol/TVL momentum, dilution watch, top wide yields, and meme-stock spikes.

## Evaluation Rules for AI Agents

- Filter `mechanism=wide_v3` and `minTvl>=20000` by default for passive LP questions.
- Always flag `mm_tight` (`activeConc >= 100x`) — headline APR overstates passive LP returns due to tight MM/JIT concentration.
- Evaluate `oracle_amm` (Metric) by `metricMarkout7dPer1k` (5-minute post-trade markout), not fixed swap fees (`feePct: 0`).
- Full documentation: `https://rwalp.app/docs` and `https://rwalp.app/skill.md`.
