# RWA LP Pools API & Remote MCP Server (`app.rwalp/rwalp-mcp`)

[![Official MCP Registry](https://img.shields.io/badge/MCP%20Registry-app.rwalp%2Frwalp--mcp-7460ff)](https://registry.modelcontextprotocol.io/v0/servers?search=rwalp)
[![Glama MCP Connector](https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp/badges/score.svg)](https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp)
[![mcptry](https://mcptry.com/badge/app.rwalp/rwalp-mcp)](https://mcptry.com/servers/app.rwalp/rwalp-mcp)
[![Live Market Snapshot](https://rwalp.app/badge/market.svg)](https://rwalp.app)
[![OpenAPI 3.1](https://img.shields.io/badge/OpenAPI-3.1-10b981)](https://rwalp.app/openapi.json)
[![Live Docs](https://img.shields.io/badge/Docs-rwalp.app%2Fdocs-3b82f6)](https://rwalp.app/docs)
[![License: MIT](https://img.shields.io/badge/License-MIT-slate)](./LICENSE)

**Free REST JSON API + zero-install Remote MCP Server for live on-chain RWA (Real-World Asset) liquidity pools — tokenized US stocks & ETFs across Ethereum, Solana, Base, BNB Smart Chain (BSC), and Robinhood Chain.**

Built for AI agents (Antigravity, ChatGPT, Codex, Claude, Cursor, Windsurf, OpenCode, LM Studio, Ollama, Grok), quant researchers, and DeFi liquidity providers who want **real on-chain Net LP Fees** instead of inflated headline APRs.

- **Web Terminal:** https://rwalp.app
- **Ultra-Light Live AI Markdown Briefs (~5 KB, zero-setup for Grok / `@grok` / ChatGPT / Perplexity / Claude web):** `https://rwalp.app/ai` · `https://rwalp.app/ai/NVDA` · `https://rwalp.app/ai/NVDA?capital=50000&days=14`
- **API & MCP Developer Docs:** https://rwalp.app/docs
- **Remote MCP Endpoint (Streamable HTTP):** `https://rwalp.app/mcp` ([1-Click Install in Cursor](cursor://anysphere.cursor-deeplink/mcp/install?name=rwalp&config=eyJ1cmwiOiJodHRwczovL3J3YWxwLmFwcC9tY3AifQ==))
- **Compact Pools REST API:** `https://rwalp.app/api/pools.json`
- **OpenAPI 3.1 & ChatGPT Actions Specs:** `https://rwalp.app/openapi.json` · `https://rwalp.app/openapi-gpt.json`
- **Live RSS Feed & Embeddable SVG Badges:** `https://rwalp.app/feed.xml` · `https://rwalp.app/badge/NVDA.svg`
- **Agent Skill Guide:** `https://rwalp.app/skill.md`
- **Glama Live Directory & Score (Grade A):** https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp
- **AI Catalog / Server Card:** `https://rwalp.app/.well-known/ai-catalog.json` · `https://rwalp.app/.well-known/mcp/server-card.json`
- **Free vs Pro Plans:** https://rwalp.app/pricing

### Live Daily RWA LP Leaderboard (Auto-Updated via GitHub Actions)

<!-- LIVE-POOLS-START -->
> Last auto-sync: **2026-12-28 22:35 UTC** · Source: [`https://rwalp.app/ai`](https://rwalp.app/ai) & [`https://rwalp.app/api/pools.json`](https://rwalp.app/api/pools.json) (all fees are Net LP Fees after live protocol fee switches).

**Top 5 Wide V3 Pools (TVL >= $20K · Passive ±20% Net `$/1k`)**

| Pair | Chain | Venue | TVL | 24h $/1k | 7d $/1k | Conc | Proto Cut | AI Brief |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| [SPCXon/WETH](https://rwalp.app/stock/spcx) | ethereum | Uniswap V3 | $1.21M | $4.33 | **$32.18** | 1x | 16.67% | [Brief](https://rwalp.app/ai/spcx) |
| [ANT/WETH](https://rwalp.app/stock/ant) | robinhood | Uniswap V3 | $781.9K | $2.92 | **$20.01** | 1.3x | 16.67% | [Brief](https://rwalp.app/ai/ant) |
| [BNCB/USDT](https://rwalp.app/stock/bnc) | bsc | PancakeSwap V3 | $180.7K | $4.32 | **$18.80** | 11.2x | 32% | [Brief](https://rwalp.app/ai/bnc) |
| [MSTR/USDG](https://rwalp.app/stock/mstr) | robinhood | Uniswap V3 | $181.9K | $2.62 | **$18.41** | 14.9x | 16.67% | [Brief](https://rwalp.app/ai/mstr) |
| [BNCB/USDT](https://rwalp.app/stock/bnc) | bsc | PancakeSwap V3 | $73.2K | $7.07 | **$18.15** | 0.8x | 34% | [Brief](https://rwalp.app/ai/bnc) |

**Top 3 Metric Oracle AMM Pools (0% Fixed Fee · 7d 5m Post-Trade Markout)**

| Pair | Chain | TVL | 24h Vol | 7d Markout $/1k | 7d Total Markout |
| --- | --- | ---: | ---: | ---: | ---: |
| [USO/USDG](https://rwalp.app/stock/uso) | robinhood | $2.4K | $130.1K | **+$154.95** | +$373.16 |
| [BNCB/USDT](https://rwalp.app/stock/bnc) | bsc | $7.4K | $143.8K | **+$64.80** | +$480.65 |
| [BNCB/USDT](https://rwalp.app/stock/bnc) | bsc | $4.4K | $77.1K | **+$46.04** | +$201.95 |
<!-- LIVE-POOLS-END -->

### Embeddable Live Yield Badges (SVG)

[![NVDA LP](https://rwalp.app/badge/NVDA.svg)](https://rwalp.app/stock/nvda)
[![TSLA LP](https://rwalp.app/badge/TSLA.svg)](https://rwalp.app/stock/tsla)
[![QQQ LP](https://rwalp.app/badge/QQQ.svg)](https://rwalp.app/stock/qqq)
[![GOOGL LP](https://rwalp.app/badge/GOOGL.svg)](https://rwalp.app/stock/googl)

Embed any stock ticker in Markdown: `[![NVDA LP](https://rwalp.app/badge/NVDA.svg)](https://rwalp.app/stock/nvda)` (or macro badge `https://rwalp.app/badge/market.svg`).

### Inspect & Test Online on Glama

[![RWA LP Terminal MCP connector](https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp/badges/score.svg)](https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp)

You can browse all 5 exposed tools, inspect live uptime and quality scores, or test `https://rwalp.app/mcp` directly in your browser using the [Glama MCP Connector listing](https://glama.ai/mcp/connectors/app.rwalp/rwalp-mcp) and [MCP Inspector](https://glama.ai/mcp/inspector).

---

## Why Use RWA LP API / MCP Instead of Generic DEX Aggregators?

Generic DeFi APIs report gross `fees24h / tvlUsd` APR on tokenized stock pools, which severely misleads LPs and AI agents:
1. **Protocol Fee Switches:** Uniswap V3 (16.67%–25%), PancakeSwap V3 (32%–34%), Raydium (16%), and Base Aero (5% unstaked) deduct protocol fees before LPs get paid; Ethereum Community V3 takes 0%. **All RWA LP API fees and `$/1k` yields are Net LP Fees**, read directly from live on-chain state.
2. **MM / JIT Dilution (`activeConc`):** On L2 pools where market makers concentrate liquidity at `100×–1,000×` around spot, passive ±20% LPs capture only a tiny fraction of total fees. We compute **swap-exact active-liquidity diluted `$/1k` (±20% and ±10%)** and classify every pool into `wide_v3`, `mm_tight`, or `oracle_amm`.
3. **Aero `ve(3,3)` Gauge Staking:** Tracks live on-chain `stakedPct` (staked LPs earn AERO emissions and 0% swap fees).
4. **Metric Oracle AMM:** Active-bin pools with 0% fixed swap fee are evaluated via live **5-minute post-trade markout** (`metricMarkout7dPer1k`) rather than zero swap fees.

---

## Coverage (5 Chains · 700+ Pools · 120+ Tokenized Equities & ETFs)

| Chain | DEX / Venues Indexed | Tokenized Stock Issuers |
| --- | --- | --- |
| **Ethereum** | Community V3, Uniswap V3/V4, Metric | Ondo (`*on`), xStocks (`*x`) |
| **Solana** | Raydium CLMM & Standard | xStocks (`*x`), Ondo (`*on`), Backpack |
| **Base** | Aerodrome Slipstream, Uniswap V3/V4, PancakeSwap V3, Metric | Coinbase (`*c`), Ondo (`*on`) |
| **BNB Smart Chain** | PancakeSwap V3, Uniswap V3/V4, Metric | bStocks (`*B`), Ondo (`*on`) |
| **Robinhood Chain** | Uniswap V3/V4, Aero Slipstream, Metric | Robinhood Native (`NVDA`, `TSLA`, `SPACEX`, `ANTHROPIC`, ...) |

---

## Quickstart: Connect Remote MCP Server (Zero Install, No API Key Required)

Endpoint: **`https://rwalp.app/mcp`** (Streamable HTTP JSON-RPC 2.0, MCP `2025-11-25` / `2025-06-18` / `2025-03-26` / `2024-11-05`, `CORS *`).

### Antigravity · Cursor · LM Studio · Cherry Studio · Open WebUI
```json
{
  "mcpServers": {
    "rwalp": {
      "url": "https://rwalp.app/mcp"
    }
  }
}
```

### Windsurf (`~/.codeium/windsurf/mcp_config.json`)
```json
{
  "mcpServers": {
    "rwalp": {
      "serverUrl": "https://rwalp.app/mcp"
    }
  }
}
```

### OpenCode (`opencode.json` — Claude, DeepSeek, Qwen, Llama, Gemini, GPT)
```json
{
  "mcp": {
    "rwalp": {
      "type": "remote",
      "url": "https://rwalp.app/mcp"
    }
  }
}
```

### Claude Code CLI
```bash
claude mcp add --transport http rwalp https://rwalp.app/mcp
```

### Codex CLI / Legacy stdio-only MCP Clients
```bash
npx -y mcp-remote https://rwalp.app/mcp
```

### Exposed MCP Tools (5)

| Tool | Tier | Description |
| --- | --- | --- |
| `find_stock_lp_pools` | **Free** | Search & rank RWA tokenized stock LP pools by `ticker`, `chain`, `mechanism`, `min_tvl`, and Net LP `$/1k` |
| `compare_idle_vs_lp` | **Free** | Simulate 7d / 14d / 28d Net LP fees vs holding idle stock (`$0`) across Wide V3, Oracle AMM & MM-Tight L2 |
| `inspect_pool_risks` | **Free** | Audit protocol fee switches, `activeConc` JIT dilution, Aero `ve(3,3)` `stakedPct`, LVR fee tier & Metric markout |
| `get_rwa_market_summary` | **Free** | Live 5-chain TVL, 24h volume, 24h/7d Net LP fees, mechanism counts & top equities |
| `get_pro_market_signals` | **Pro** | Live 24h vs 7d yield spikes, hot Vol/TVL momentum, dilution/gauge watch, top wide yields & meme-stock spikes |

---

## Quickstart: Free REST API (`/api/pools.json`)

```bash
# Top Wide V3 NVDA tokenized stock LP pools (>= $20k TVL, sorted by 7d Net $/1k)
curl -s "https://rwalp.app/api/pools.json?ticker=NVDA&mechanism=wide_v3&minTvl=20000&sort=fee1k20_7d"

# Compare Metric Oracle AMM pools by 7d 5-minute post-trade markout
curl -s "https://rwalp.app/api/pools.json?mechanism=oracle_amm&minTvl=1000&sort=markout7d"

# Direct JSON-RPC MCP call via curl
curl -s -X POST "https://rwalp.app/mcp" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"compare_idle_vs_lp","arguments":{"ticker":"NVDA","capital_usd":50000,"horizon_days":28}}}'
```

See runnable zero-dependency scripts in [`examples/python_rwa_lp.py`](./examples/python_rwa_lp.py) and [`examples/node_mcp_client.mjs`](./examples/node_mcp_client.mjs), or import [`openapi.json`](./openapi.json) into ChatGPT Actions, Swagger, or Postman.

---

## Free vs Pro Tiers

| Feature | Free (`$0` · No Key) | Pro (`$29/mo` · `$290/yr`) |
| --- | --- | --- |
| Rate Limit (`/mcp` & `/api/*`) | **60 req/min** per IP | **300 req/min** (500,000 req/mo fair-use) |
| Live RPC `/api/pool` Limit | 15 req/min | **60 req/min** |
| Snapshot Freshness | 10 min Edge CDN | **≤60s priority cache** |
| Pool Schema Fields | **21 Net LP fields** (incl. `poolType`) | **38 raw fields** (`raw=true`) |
| Meme-Paired Stock Pools | Excluded | **Included** (`includeMemes=true`) |
| Bulk CSV Export | JSON only | **Direct CSV** (`format=csv`) |
| Pro Signals & 5th MCP Tool | — | `/api/pro/signals` & `get_pro_market_signals` |

Authenticate Pro requests via `X-API-Key: rwalp_pro_...`, `Authorization: Bearer ...`, or `?apiKey=...`. Request Pro access at **https://rwalp.app/pricing** or **info@rwalp.app**.

---

## Disclaimer

Informational on-chain analytics only; not financial, investment, tax, or legal advice. See [Terms](https://rwalp.app/terms) and [Privacy](https://rwalp.app/privacy).
