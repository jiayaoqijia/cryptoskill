# marsedge-mcp

[![Glama MCP Server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![MCP Protocol](https://img.shields.io/badge/MCP-2025--06--18-blue)](https://modelcontextprotocol.io)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6)](./src)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

Open-source **TypeScript Model Context Protocol (MCP) server** (`v1.1.0`, supporting both `StdioServerTransport` and stateless `StreamableHTTPServerTransport`) implementing real-time cross-venue perpetual futures spread pairing, 13-venue bilateral funding-rate carry & `FUNDING_TRAP` detection, directional mean-reversion statistics, 4-leg fee/slippage/funding net PnL simulation, and optional local REST diagnostics for a self-hosted execution daemon.

Built on `@modelcontextprotocol/sdk` and `zod`, running locally on Node.js `>= 20`, Docker, or zero-install Streamable HTTP (`https://marsedge.vip/mcp`) with **zero API keys required** for market analysis.

---

## Live Web Dashboard & Quantitative Guides

Explore the real-time web interface, methodology references, and self-hosted execution documentation on **MarsEdge**:

- **[Crypto Perpetual Spread Arbitrage Dashboard](https://marsedge.vip/en/spread/)** — Live 1-second order-book spread scanner, bilateral funding rates & 1h–30d historical mean deviations ([BTC](https://marsedge.vip/en/spread/?asset=BTC#board) · [ETH](https://marsedge.vip/en/spread/?asset=ETH#board) · [SOL](https://marsedge.vip/en/spread/?asset=SOL#board) · [NVDA](https://marsedge.vip/en/spread/?asset=NVDA#board) · [TSLA](https://marsedge.vip/en/spread/?asset=TSLA#board) · [QQQ](https://marsedge.vip/en/spread/?asset=QQQ#board))
- **[Hyperliquid, Lighter & Aster vs. CEX 4-Leg Fee & Spread Guide](https://marsedge.vip/en/spread/markets/#venues)** — Why pairing 0-fee / low-fee on-chain Perp DEX legs with CEX order books cuts 4-leg round-trip friction in half ([HYPE](https://marsedge.vip/en/spread/?asset=HYPE#board) · [0G](https://marsedge.vip/en/spread/?asset=0G#board))
- **[Perpetual Arbitrage Strategy Matrix](https://marsedge.vip/en/spread/markets/#comparison)** — Compare Cross-Exchange Crypto Spreads, Same-Exchange USDT/USDC Perpetual Basis, and Tokenized US Stock/ETF Perpetual Arbitrage
- **[1-Second Spread & Sample Coverage Methodology](https://marsedge.vip/en/spread/methodology/#net-pnl)** — Gross entry spread formulas, directional window means, and leg-skew filters
- **[Self-Hosted Perp Arbitrage Bot & MCP Setup](https://marsedge.vip/en/automation/#mcp)** — Non-custodial Docker deployment on Ubuntu VPS + multi-agent MCP configs
- **[Universal Quant Skill (`SKILL.md`)](https://marsedge.vip/SKILL.md)** · **[LLM Index (`llms.txt`)](https://marsedge.vip/llms.txt) · [Full Technical & Formula Spec (`llms-full.txt`)](https://marsedge.vip/llms-full.txt)** · **[MarsEdge 中文官网](https://marsedge.vip/)**

---

## Source Code & Repository Structure

All MCP protocol handling, contract pairing, bilateral funding-rate trap detection, corporate-action filtering, distribution percentile math, and 4-leg PnL simulations are implemented directly in TypeScript under [`src/`](./src):

| File | Responsibility |
| :--- | :--- |
| [`src/index.ts`](./src/index.ts) | MCP `StdioServerTransport` entrypoint (`createMarsEdgeMcpServer`), registering all 7 Zod-typed tools plus `--self-test` CLI verification. |
| [`src/httpServer.ts`](./src/httpServer.ts) | Stateless MCP `StreamableHTTPServerTransport` server (`createMarsEdgeHttpServer`) exposing the 3 zero-key public market analysis tools over HTTP `POST /mcp` and discovery metadata over `GET /mcp`. |
| [`src/cloudClient.ts`](./src/cloudClient.ts) | Local orderbook & funding pairing engine: fetches public L1 quote, baseline, and 13-venue funding JSON snapshots (with in-memory TTL deduplication), filters expired/skewed quotes and equity split corporate actions, computes weighted spread percentiles (`p10`–`p99`) & z-scores, simulates 4-leg + holding-horizon net PnL, and generates exact pair modal deep links. |
| [`src/funding.ts`](./src/funding.ts) | Pure quantitative funding module: normalizes mixed `1h`/`4h`/`8h` funding intervals into 8-hour bilateral net carry, flags imminent (`<= 45m`) adverse `FUNDING_TRAP` settlements (`>= 15 bps` or `>= 50%` edge erosion), projects discrete settlements across `expected_holding_mins`, and formats `?asset=&long=&short=&range=#board` deep links. |
| [`src/botClient.ts`](./src/botClient.ts) | Optional local REST client for a user's self-hosted Docker bot (`127.0.0.1:8787`), implementing SHA-256 hash-locked two-phase `preview` → `apply` strategy commits without exposing exchange credentials to the LLM. |
| [`src/fees.ts`](./src/fees.ts) | Venue ID normalization, default public tier-0 taker fee models (bps) across 15 CEX & Perp DEX venues, and 4-leg round-trip cost calculation. |
| [`src/types.ts`](./src/types.ts) | TypeScript interfaces for raw L1 orderbooks, funding tuples, baseline routes, historical buckets/events, and normalized MCP tool outputs. |
| [`test/mcp-server.test.mjs`](./test/mcp-server.test.mjs) | Automated unit, funding-trap math, `InMemoryTransport`, and `StreamableHTTPClientTransport` protocol tests (`npm test`). |
| [`Dockerfile`](./Dockerfile) | Multi-stage `node:22-alpine` build for containerized MCP hosts and automated sandboxes. |
| [`SKILL.md`](./SKILL.md) | Companion Agent Skill specification encoding 5-gate quantitative spread & funding verification rules. |

---

## Installation & Quick Connect

### Option 0: Zero-Install Remote Streamable HTTP MCP (No Local Node/npm Needed)

Connect any Streamable-HTTP MCP client directly to the stateless public endpoint (`https://marsedge.vip/mcp`, zero auth required):

```bash
# Claude Code
claude mcp add --transport http marsedge https://marsedge.vip/mcp
```

```json
{
  "mcpServers": {
    "marsedge": {
      "url": "https://marsedge.vip/mcp"
    }
  }
}
```

### Option 1: Clone & Build Locally from Source (Recommended for Self-Hosted Bot Integration)

```bash
git clone https://github.com/akgod/marsedge-mcp.git
cd marsedge-mcp
npm install
npm run build
npm test

# Optional: verify live public market feed + funding pairing & PnL calculation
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

### Option 2: Instant `npx` via Official Prebuilt Tarball or GitHub Source

```bash
# Official prebuilt tarball (fastest stdio startup)
claude mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz
codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz
gemini mcp add marsedge npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz

# Or build directly from GitHub source via npx
claude mcp add marsedge -- npx -y github:akgod/marsedge-mcp
```

### Option 3: Run via Docker

```bash
docker build -t marsedge-mcp .
docker run -i --rm marsedge-mcp
```

---

## Registered MCP Tools (7 Tools)

### Market Analysis Tools (No Authentication Required — Available on Both Remote HTTP & Local Stdio)
1. **`marsedge_scan_spreads`** — Pairs live 1-second top-of-book `Ask1`/`Bid1` quotes across up to 15 CEX and Perp DEX venues (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`, `hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`), covering crypto and tokenized US equities/ETFs (`NVDA`, `TSLA`, `QQQ`, `TLT`). Ranks pairs by deviation from `1h`–`30d` directional historical mean, enriches legs with real-time funding rates, countdowns, and 8h-normalized net carry (`net_funding_8h_equiv_pct`), flags or excludes imminent `FUNDING_TRAP` pairs (`exclude_funding_traps`), and returns direct pair chart modal deep links.
2. **`marsedge_get_pair_history`** — Computes weighted historical spread percentiles (`p10`, `p50`, `p90`, `p99`), standard deviation, live z-score, sample coverage ratio, live bilateral `funding_snapshot`, and historical excursion/reversion durations for a directional contract pair.
3. **`marsedge_simulate_net_pnl`** — Simulates round-trip net profit in USDT for a target per-leg notional size and `expected_holding_mins` (default `60`), deducting 4-leg exchange fees, estimated top-of-book depth overflow slippage, execution costs, and discrete funding settlements crossed before exit (returning `verdict = "FUNDING_TRAP"` when imminent adverse funding flips a seemingly wide spread negative).

### Optional Local Self-Hosted Daemon Tools (`MARSEDGE_BOT_URL`, Local Stdio Only)
When `MARSEDGE_BOT_URL` is unset, these tools return a deterministic `{ "configured": false }` status object without making network calls:
4. **`marsedge_bot_overview`** — Reads daemon health, connected venue names (never API secrets), active hedged rounds, local hard risk ceilings, and realized PnL summary.
5. **`marsedge_bot_diagnose_logs`** — Aggregates runtime trade-blocker counts (e.g., insufficient top-of-book depth, slippage guard, uninitialized isolated leverage) from local SQLite execution logs.
6. **`marsedge_bot_configure_strategy`** — Enforces two-phase SHA-256 hash-locked `preview` → human confirmation → `apply` strategy configuration bounded by local hard leverage and position limits.
7. **`marsedge_bot_set_run_state`** — Pauses new openings (`pause_opening` / `close_only`) on the local daemon. Raw single-leg order placement is intentionally excluded to prevent prompt-injection directional exposure.

---

## Configuration (Optional Environment Variables)

No environment variables are needed for market discovery, funding-trap analysis, historical distribution stats, or net PnL simulation.

| Variable | Default | Description |
| :--- | :--- | :--- |
| `MARSEDGE_API_URL` | `https://marsedge.vip/spread/api` | Public JSON feed base URL for L1 quotes, funding rates, catalog, and baselines. |
| `MARSEDGE_BOT_URL` | *(unset)* | Optional local/SSH-tunneled URL of a self-hosted MarsEdge Bot daemon (e.g. `http://127.0.0.1:8787`). |
| `MARSEDGE_BOT_TOKEN` | *(unset)* | Optional scoped bearer token (`mebot_ro_*` read-only or `mebot_rw_*` strategy config) for `MARSEDGE_BOT_URL`. |

---

## Example Prompts

- *"Scan cross-exchange perpetual spreads across `hyperliquid`, `lighter`, `aster`, and `binance` against a 24h mean with `exclude_funding_traps=true`, >=90% sample coverage, and >=1,000 USDT top-of-book depth."*
- *"Check 7-day historical spread percentiles and simulate 4-leg after-fee + 60-minute funding net PnL for 1,500 USDT/leg on `NVDA` (`stocks_etf` category)."*
- *"Diagnose my local bot runtime logs over the past 24 hours and summarize the top block reasons."*

---

## Online Inspection & Quality Score (Glama)

[![akgod/marsedge-mcp MCP server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)

You can inspect `akgod/marsedge-mcp` on the [Glama MCP Server Directory](https://glama.ai/mcp/servers/akgod/marsedge-mcp) before installing it locally:
- Browse all 7 registered tools, input schemas, and check the repository's automated quality & security score (**Rated A**).
- Test live market discovery online using the [Glama MCP Inspector](https://glama.ai/mcp/inspector).

---

## License

Released under the [MIT License](./LICENSE).
