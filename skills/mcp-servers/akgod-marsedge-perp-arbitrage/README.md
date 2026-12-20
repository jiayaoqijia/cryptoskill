# marsedge-mcp

[![Glama MCP Server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![MCP Protocol](https://img.shields.io/badge/MCP-2025--06--18-blue)](https://modelcontextprotocol.io)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6)](./src)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

Open-source **TypeScript Model Context Protocol (MCP) server** implementing real-time cross-venue perpetual futures spread pairing, directional mean-reversion statistics, 4-leg fee and orderbook-slippage net PnL simulation, and optional local REST diagnostics for a self-hosted execution daemon.

Built on `@modelcontextprotocol/sdk` (`StdioServerTransport`) and `zod`, running locally on Node.js `>= 20` or Docker with **zero API keys required** for market analysis.

---

## Live Web Dashboard & Quantitative Guides

Explore the real-time web interface, methodology references, and self-hosted execution documentation on **MarsEdge**:

- **[Crypto Perpetual Spread Arbitrage Dashboard](https://marsedge.vip/en/spread/)** — Live 1-second order-book spread scanner & 1h–30d historical mean deviations ([BTC](https://marsedge.vip/en/spread/?asset=BTC) · [ETH](https://marsedge.vip/en/spread/?asset=ETH) · [SOL](https://marsedge.vip/en/spread/?asset=SOL) · [NVDA](https://marsedge.vip/en/spread/?asset=NVDA) · [TSLA](https://marsedge.vip/en/spread/?asset=TSLA) · [QQQ](https://marsedge.vip/en/spread/?asset=QQQ))
- **[Perpetual Arbitrage Strategy Matrix](https://marsedge.vip/en/spread/markets/#comparison)** — Compare Cross-Exchange Crypto Spreads, Same-Exchange USDT/USDC Perpetual Basis, and Tokenized US Stock/ETF Perpetual Arbitrage
- **[1-Second Spread & Sample Coverage Methodology](https://marsedge.vip/en/spread/methodology/)** — Gross entry spread formulas, directional window means, and leg-skew filters
- **[Self-Hosted Perp Arbitrage Bot & MCP Setup](https://marsedge.vip/en/automation/#mcp)** — Non-custodial Docker deployment on Ubuntu VPS + multi-agent MCP configs
- **[Universal Quant Skill (`SKILL.md`)](https://marsedge.vip/SKILL.md)** · **[LLM Index (`llms.txt`)](https://marsedge.vip/llms.txt)** · **[MarsEdge 中文官网](https://marsedge.vip/)**

---

## Source Code & Repository Structure

All MCP protocol handling, contract pairing, corporate-action filtering, distribution percentile math, and fee/slippage calculations are implemented directly in TypeScript under [`src/`](./src):

| File | Responsibility |
| :--- | :--- |
| [`src/index.ts`](./src/index.ts) | MCP `StdioServerTransport` entrypoint (`createMarsEdgeMcpServer`), registering all 7 Zod-typed tools plus `--self-test` CLI verification. |
| [`src/cloudClient.ts`](./src/cloudClient.ts) | Local orderbook pairing engine: fetches public L1 quote & baseline JSON snapshots (with in-memory TTL deduplication), filters expired/skewed quotes and equity split corporate actions, computes weighted spread percentiles (`p10`–`p99`) & z-scores, and simulates 4-leg net PnL. |
| [`src/botClient.ts`](./src/botClient.ts) | Optional local REST client for a user's self-hosted Docker bot (`127.0.0.1:8787`), implementing SHA-256 hash-locked two-phase `preview` → `apply` strategy commits without exposing exchange credentials to the LLM. |
| [`src/fees.ts`](./src/fees.ts) | Venue ID normalization, default public tier-0 taker fee models (bps) across 15 CEX & Perp DEX venues, and 4-leg round-trip cost calculation. |
| [`src/types.ts`](./src/types.ts) | TypeScript interfaces for raw L1 orderbooks, baseline tuples, historical buckets/events, and normalized MCP tool outputs. |
| [`test/mcp-server.test.mjs`](./test/mcp-server.test.mjs) | Automated unit & MCP `InMemoryTransport` protocol tests (`npm test`). |
| [`Dockerfile`](./Dockerfile) | Multi-stage `node:22-alpine` build for containerized MCP hosts and automated sandboxes. |
| [`SKILL.md`](./SKILL.md) | Companion Agent Skill specification encoding 5-gate quantitative spread verification rules. |

---

## Installation & Running from Source

### Option 1: Clone & Build Locally from Source (Recommended)

```bash
git clone https://github.com/akgod/marsedge-mcp.git
cd marsedge-mcp
npm install
npm run build
npm test

# Optional: verify live public market feed pairing & PnL calculation
npm run self-test
```

Configure **Claude Desktop / Cursor / Windsurf** (`mcp_config.json`) to run your local build:

```json
{
  "mcpServers": {
    "marsedge": {
      "command": "node",
      "args": ["/absolute/path/to/marsedge-mcp/dist/index.js"]
    }
  }
}
```

### Option 2: Instant 2-Second `npx` via Official Prebuilt Tarball (No Clone Required)

```bash
# Claude Code / OpenAI Codex / Gemini CLI
claude mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz
codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz
gemini mcp add marsedge npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz
```

```json
{
  "mcpServers": {
    "marsedge": {
      "command": "npx",
      "args": ["-y", "https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]
    }
  }
}
```

### Option 2b: Run Directly from GitHub Source via `npx`

Because [`package.json`](./package.json) defines `"prepare": "npm run build"`, `npx` compiles TypeScript from source automatically:

```bash
# Claude Code
claude mcp add marsedge -- npx -y github:akgod/marsedge-mcp
```

```json
{
  "mcpServers": {
    "marsedge": {
      "command": "npx",
      "args": ["-y", "github:akgod/marsedge-mcp"]
    }
  }
}
```

### Option 3: Run via Docker

```bash
docker build -t marsedge-mcp .
docker run -i --rm marsedge-mcp
```

---

## Registered MCP Tools (7 Tools)

### Market Analysis Tools (No Authentication Required)
1. **`marsedge_scan_spreads`** — Pairs live 1-second top-of-book `Ask1`/`Bid1` quotes across up to 15 CEX and Perp DEX venues (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`, `hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`), covering crypto and tokenized US equities/ETFs (`NVDA`, `TSLA`, `QQQ`, `TLT`). Ranks pairs by deviation from `1h`–`30d` directional historical mean, filtering by valid 1s sample coverage and minimum 1st-level book depth.
2. **`marsedge_get_pair_history`** — Computes weighted historical spread percentiles (`p10`, `p50`, `p90`, `p99`), standard deviation, live z-score, sample coverage ratio, and historical excursion/reversion durations for a directional contract pair.
3. **`marsedge_simulate_net_pnl`** — Simulates round-trip net profit in USDT for a target per-leg notional size after deducting 4-leg exchange fees (open + close on both venues), estimated top-of-book depth overflow slippage, and execution costs.

### Optional Local Self-Hosted Daemon Tools (`MARSEDGE_BOT_URL`)
When `MARSEDGE_BOT_URL` is unset, these tools return a deterministic `{ "configured": false }` status object without making network calls:
4. **`marsedge_bot_overview`** — Reads daemon health, connected venue names (never API secrets), active hedged rounds, local hard risk ceilings, and realized PnL summary.
5. **`marsedge_bot_diagnose_logs`** — Aggregates runtime trade-blocker counts (e.g., insufficient top-of-book depth, slippage guard, uninitialized isolated leverage) from local SQLite execution logs.
6. **`marsedge_bot_configure_strategy`** — Enforces two-phase SHA-256 hash-locked `preview` → human confirmation → `apply` strategy configuration bounded by local hard leverage and position limits.
7. **`marsedge_bot_set_run_state`** — Pauses new openings (`pause_opening` / `close_only`) on the local daemon. Raw single-leg order placement is intentionally excluded to prevent prompt-injection directional exposure.

---

## Configuration (Optional Environment Variables)

No environment variables are needed for market discovery, historical distribution stats, or net PnL simulation.

| Variable | Default | Description |
| :--- | :--- | :--- |
| `MARSEDGE_API_URL` | `https://marsedge.vip/spread/api` | Public JSON feed base URL for L1 quotes, catalog, and baselines. |
| `MARSEDGE_BOT_URL` | *(unset)* | Optional local/SSH-tunneled URL of a self-hosted MarsEdge Bot daemon (e.g. `http://127.0.0.1:8787`). |
| `MARSEDGE_BOT_TOKEN` | *(unset)* | Optional scoped bearer token (`mebot_ro_*` read-only or `mebot_rw_*` strategy config) for `MARSEDGE_BOT_URL`. |

---

## Example Prompts

- *"Scan cross-exchange perpetual spreads across `hyperliquid`, `lighter`, `aster`, and `binance` against a 24h mean with >=90% sample coverage and >=1,000 USDT top-of-book depth."*
- *"Check 7-day historical spread percentiles and simulate 4-leg after-fee net PnL for 1,500 USDT/leg on `NVDA` (`stocks_etf` category)."*
- *"Diagnose my local bot runtime logs over the past 24 hours and summarize the top block reasons."*

---

## Online Inspection & Quality Score (Glama)

[![akgod/marsedge-mcp MCP server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)

You can inspect `akgod/marsedge-mcp` on the [Glama MCP Server Directory](https://glama.ai/mcp/servers/akgod/marsedge-mcp) before installing it locally:
- Browse all 7 registered tools, input schemas, and check the repository's automated quality & security score.
- Test live market discovery online using the [Glama MCP Inspector](https://glama.ai/mcp/inspector).

---

## License

Released under the [MIT License](./LICENSE).
