# marsedge-mcp — Crypto & Tokenized Stock Perpetual Spread & Funding Rate Arbitrage MCP Server

**English** | **[简体中文 (README.zh-CN.md)](./README.zh-CN.md)** · **[Live 3-Min Market Briefing (`live.md`)](https://marsedge.vip/en/spread/live.md)** · **[中文实时套利简报](https://marsedge.vip/spread/live.md)**

[![Glama MCP Server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![Glama MCP Connector](https://glama.ai/mcp/connectors/vip.marsedge/marsedge/badges/score.svg)](https://glama.ai/mcp/connectors/vip.marsedge/marsedge)
[![Agent-Native Services](https://img.shields.io/badge/Agent--Native-URL_Onboarding_%E2%AD%90-10B981)](https://theagentnative.com/services/marsedge-mcp/)
[![Add to Claude](https://img.shields.io/badge/Add_to-Claude-D97757?logo=claude&logoColor=white)](https://claude.ai/customize/connectors?modal=add-custom-connector&connectorName=MarsEdge&connectorUrl=https%3A%2F%2Fmarsedge.vip%2Fmcp)
[![Install in Cursor](https://img.shields.io/badge/Install_in-Cursor-000000?logo=cursor&logoColor=white)](cursor://anysphere.cursor-deeplink/mcp/install?name=marsedge&config=eyJ1cmwiOiJodHRwczovL21hcnNlZGdlLnZpcC9tY3AifQ%3D%3D)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/akgod/marsedge-mcp/blob/main/notebooks/marsedge_perpetual_arbitrage_colab.ipynb)
[![MCP Protocol](https://img.shields.io/badge/MCP-2025--06--18-blue)](https://modelcontextprotocol.io)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6)](./src)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

Open-source **TypeScript Model Context Protocol (MCP) server** (`v1.2.0`, published on the Official MCP Registry as `vip.marsedge/marsedge`, supporting both `StdioServerTransport` and stateless `StreamableHTTPServerTransport`) implementing real-time cross-venue perpetual futures spread pairing, 13-venue delta-neutral funding-rate carry APR & `FUNDING_TRAP` detection, directional mean-reversion statistics, 4-leg fee/slippage/funding net PnL simulation, native MCP Resources & Prompts, and optional local REST diagnostics for a self-hosted execution daemon.

Built on `@modelcontextprotocol/sdk` and `zod`, running locally on Node.js `>= 20`, Docker, or zero-install Streamable HTTP (`https://marsedge.vip/mcp`) and OpenAPI `3.0.3` (`https://marsedge.vip/openapi.json`) — **100% free forever (`$0`), with zero API keys, zero signup, and zero `x402` micropayments required** for market analysis.

---

## Live Web Dashboard & Quantitative Guides

Explore the real-time web interface, methodology references, and self-hosted execution documentation on **MarsEdge**:

- **[Crypto Perpetual Spread Arbitrage Dashboard](https://marsedge.vip/en/spread/)** — Live 1-second order-book spread scanner, bilateral funding rates & 1h–30d historical mean deviations ([BTC](https://marsedge.vip/en/spread/?asset=BTC#board) · [ETH](https://marsedge.vip/en/spread/?asset=ETH#board) · [SOL](https://marsedge.vip/en/spread/?asset=SOL#board) · [NVDA](https://marsedge.vip/en/spread/?asset=NVDA#board) · [TSLA](https://marsedge.vip/en/spread/?asset=TSLA#board) · [AAPL](https://marsedge.vip/en/spread/?asset=AAPL#board) · [QQQ](https://marsedge.vip/en/spread/?asset=QQQ#board))
- **[One-Click Google Colab & Jupyter Pandas Arbitrage Research Notebook (`notebooks/marsedge_perpetual_arbitrage_colab.ipynb`)](./notebooks/marsedge_perpetual_arbitrage_colab.ipynb)** — Load 15-venue 1s spreads, 13-venue `clock_mismatch` funding carry & 30d ClickHouse `p10–p99` percentiles in US Colab/Kaggle VMs with zero `fapi.binance.com` `HTTP 451` or Bybit `403` blocks ([Web Colab Guide](https://marsedge.vip/en/spread/google-colab-jupyter-perpetual-arbitrage/))
- **[LangChain, PydanticAI, CrewAI, OpenAI Agents SDK & Mastra Guide (`$0`, No `x402` Paywall)](./docs/LANGCHAIN_CREWAI_PYDANTICAI_AGENTS.md)** · **[Vercel AI SDK (`@ai-sdk/mcp`), Next.js Edge & Cloudflare Workers Streamable HTTP Guide](./docs/VERCEL_AI_SDK_CLOUDFLARE_WORKERS_MCP.md)** · **[VIP Fee Tiers, `BNB/BNFCR` (10% Futures) & `HYPE` Staking vs. `0%`-Fee Lighter](https://marsedge.vip/en/spread/vip-fee-tiers-bnb-hype-staking-arbitrage/)** · **[`PAXG` vs. `XAUT` Weekend COMEX-Closed Gold Arbitrage](https://marsedge.vip/en/spread/paxg-xaut-weekend-gold-arbitrage/)** · **[`BFUSD` / `LDUSDT` / `USDe` Yield-Bearing Margin Stacking](https://marsedge.vip/en/spread/yield-bearing-margin-bfusd-usde-arbitrage/)**
- **[All-Weather Bear-Market & Negative-Funding Playbook](https://marsedge.vip/en/spread/bear-market-low-funding-perpetual-arbitrage/)** · **[`COIN-M` Inverse (`1/P` Convexity) vs. Linear `USDT/USDC` Arbitrage](https://marsedge.vip/en/spread/coin-m-inverse-vs-usdt-linear-perpetual-arbitrage/)** · **[Dated Quarterly Delivery Futures (`07:30–08:00 UTC` TWAP) vs. Perpetual Arbitrage](https://marsedge.vip/en/spread/quarterly-delivery-futures-vs-perpetual-arbitrage/)** · **[API Key, `Hyperliquid Agent Wallet` & WebAuthn Passkey Security](https://marsedge.vip/en/spread/arbitrage-bot-api-key-security-hyperliquid-agent-wallet/)** · **[Cross-Chain `USDC/USDT` Arbitrum · Hyperliquid · Lighter Rebalancing](https://marsedge.vip/en/spread/cross-chain-usdc-usdt-arbitrum-hyperliquid-lighter-rebalancing/)**
- **[2027 AI Crypto Arbitrage Master Prompt Library (`Claude` · `ChatGPT` · `Gemini` · `Grok` · `DeepSeek` · `Doubao` · `Qwen`)](./docs/AI_AGENT_ARBITRAGE_PROMPT_LIBRARY.md)** ([Web Playbook](https://marsedge.vip/en/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/)) · **[Institutional Delta-Neutral Fund Risk, Depeg Circuit Breakers & 3-Tier Emergency Unwind](https://marsedge.vip/en/spread/delta-neutral-arbitrage-fund-counterparty-depeg-emergency-unwind/)**
- **[CoinGlass vs. Loris Tools vs. FundingView vs. Hummingbot vs. MarsEdge (2026–2027 Stack Matrix)](./docs/COINGLASS_VS_LORIS_TOOLS_VS_FUNDINGVIEW_VS_HUMMINGBOT_VS_MARSEDGE.md)** ([Web Matrix](https://marsedge.vip/en/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/)) · **[AWS Tokyo (`ap-northeast-1`) VPS Latency & Colocation Matrix (`1.5–7 ms` RTT)](https://marsedge.vip/en/spread/aws-tokyo-vps-latency-colocation-perpetual-arbitrage/)** · **[7-Venue Perp DEX Arbitrage (`EdgeX` · `Paradex` · `GRVT` · `Variational` · `Aster` · `Hyperliquid` · `Lighter`)](https://marsedge.vip/en/spread/edgex-paradex-grvt-variational-aster-perp-dex-arbitrage/)**
- **[Crypto Funding Rate & Perpetual Spread Arbitrage MCP / OpenAPI Comparison](./docs/crypto-funding-rate-arbitrage-mcp-comparison-vs-profunding-kukapay.md)** — Head-to-head comparison across `kukapay/funding-rates-mcp`, `ProFunding MCP`, `x402` pay-per-call MCPs (`PerpSpread`/`Usenami`), and MarsEdge Zero-Key MCP + OpenAPI 3.0.3 (`EN` + `简体中文`)
- **[Binance vs. Hyperliquid Arbitrage, 24/7 Tokenized Gold (`PAXG`/`XAUT`/`TLT`), Hyperliquid HIP-3 & `FUNDING_TRAP` Defense Guide](./docs/binance-vs-hyperliquid-funding-arbitrage-gold-paxg-xaut-and-hip3-guide.md)** — `8h vs 1h` carry normalization (vs. Loris/HyperLens/Otomato/CoinAnk), weekend gold/Treasury RWA perps, HIP-3 multi-builder pools, and `<=45m` settlement-trap defense (`EN` + `简体中文`)
- **[Negative Funding & Short-Squeeze Arbitrage, Maker-Taker Legging Defense, Pre-Market (`Hyperps`) & Zero-Key OpenAPI 3.0.3 (`Coze` / `Bailian` / `ChatGPT Actions`) Guide](./docs/negative-funding-squeeze-maker-taker-premarket-and-coze-bailian-openapi.md)** — Zero-spot-borrow negative funding carry, Post-Only + IOC 5-layer orphan-leg defense, TGE pre-market convergence, and geo-block-free OpenAPI 3.0.3 import (`EN` + `简体中文`)
- **[4-Leg Arbitrage Fee & Funding Rate APR Calculator](https://marsedge.vip/en/spread/calculator/)** · **[Binance vs. Hyperliquid CEX–DEX Scanner](https://marsedge.vip/en/spread/binance-hyperliquid-arbitrage/)** · **[24/7 Gold (`PAXG`/`XAUT`) & RWA Perps](https://marsedge.vip/en/spread/gold-rwa-perpetuals/)** · **[Hyperliquid HIP-3 Arbitrage](https://marsedge.vip/en/spread/hyperliquid-hip3-arbitrage/)** · **[Live `FUNDING_TRAP` Radar](https://marsedge.vip/en/spread/funding-trap-defense/)**
- **[Claude, ChatGPT, Gemini, Grok, DeepSeek, Doubao & Qwen Zero-Key MCP Connect Guide](./docs/claude-chatgpt-gemini-grok-deepseek-doubao-qwen-mcp-guide.md)** — Ready-to-run configs for OpenAI Responses API, ChatGPT Custom GPT Actions (`https://marsedge.vip/openapi.json`), Claude Connectors, Gemini CLI, Qwen-Agent, Coze/Doubao, Cherry Studio, and LobeChat (`EN` + `简体中文`) · **[Web Multi-LLM MCP Hub](https://marsedge.vip/en/spread/mcp/)**
- **[8h-Normalized Funding Rate Arbitrage & Hyperliquid vs. Lighter Execution Guide](./docs/funding-rate-arbitrage-8h-apr-and-hyperliquid-lighter-guide.md)** — `1h/4h/8h` → `8h Spread APR` math, `FUNDING_TRAP` defense, Spot-Perp vs. Perp-Perp carry, and 0-fee Lighter/Hyperliquid/Aster 4-leg fee breakeven (`EN` + `简体中文`) · **[Live 8h Funding Matrix](https://marsedge.vip/en/spread/funding-rate-arbitrage/)**
- **[Perpetual Arbitrage Scanners, Hyperliquid vs. Lighter & Funding MCP Comparison](./docs/perpetual-arbitrage-tools-comparison.md)** — Quantitative comparison across CoinGlass, Loris Tools, ArbitrageScanner, Hummingbot, `funding-rates-mcp`, and MarsEdge (`EN` + `简体中文`) · **[Web Comparison Hub](https://marsedge.vip/en/spread/compare/)**
- **[Tokenized US Stock Perpetuals (`NVDA`, `TSLA`, `AAPL`, `QQQ`) & Non-Custodial Self-Hosted Bot Guide](./docs/tokenized-us-stock-perpetuals-and-self-hosted-bot.md)** — 24/7 Hyperliquid HIP-3 vs. Lighter USDC/USDG vs. CEX equity perp arbitrage mechanics & zero-trust Docker VPS execution (`EN` + `简体中文`) · **[Live US Stock Perps Hub](https://marsedge.vip/en/spread/us-stock-perpetuals/)**
- **[Self-Hosted Non-Custodial Perpetual Arbitrage Bot on Ubuntu VPS (Docker vs. Hummingbot, Freqtrade & Cloud Bots)](./docs/self-hosted-perpetual-arbitrage-bot-docker-vps-vs-hummingbot-freqtrade.md)** — Low-latency VPS placement, withdrawal-disabled API/sub-wallet isolation, Passkey auth, and zero-trust MCP commits (`EN` + `简体中文`) · **[Official Bot Installer](https://marsedge.vip/en/automation/)**
- **[Hyperliquid vs. Lighter 0-Fee Arbitrage Hub](https://marsedge.vip/en/spread/hyperliquid-lighter-arbitrage/)** · **[On-Chain Perp DEX Triangle (Hyperliquid · Lighter · Aster)](https://marsedge.vip/en/spread/perp-dex-arbitrage/)** · **[USDT vs. USDC Perpetual Basis Scanner](https://marsedge.vip/en/spread/usdt-usdc-basis-arbitrage/)** · **[Claude & Cursor MCP Hub](https://marsedge.vip/en/spread/mcp/)** · **[10 Core Arbitrage Formulas & Glossary](https://marsedge.vip/en/spread/glossary/)**
- **[Perpetual Arbitrage Strategy Matrix](https://marsedge.vip/en/spread/markets/#comparison)** — Compare Cross-Exchange Crypto Spreads, Same-Exchange USDT/USDC Perpetual Basis, and Tokenized US Stock/ETF Perpetual Arbitrage
- **[1-Second Spread & Sample Coverage Methodology](https://marsedge.vip/en/spread/methodology/#net-pnl)** — Gross entry spread formulas, directional window means, and leg-skew filters
- **[Self-Hosted Perp Arbitrage Bot & MCP Setup](https://marsedge.vip/en/automation/#mcp)** — Non-custodial Docker deployment on Ubuntu VPS + multi-agent MCP configs
- **[Universal Quant Skill (`SKILL.md`)](https://marsedge.vip/SKILL.md)** · **[LLM Index (`llms.txt`)](https://marsedge.vip/llms.txt) · [Full Technical & Formula Spec (`llms-full.txt`)](https://marsedge.vip/llms-full.txt)** · **[MarsEdge 中文官网](https://marsedge.vip/)**

---

## Source Code & Repository Structure

All MCP protocol handling, contract pairing, bilateral funding-carry APR & trap detection, corporate-action filtering, distribution percentile math, and 4-leg PnL simulations are implemented directly in TypeScript under [`src/`](./src):

| File | Responsibility |
| :--- | :--- |
| [`src/index.ts`](./src/index.ts) | MCP `StdioServerTransport` entrypoint (`createMarsEdgeMcpServer`), registering 8 Zod-typed tools, 2 MCP Resources, 3 MCP Prompts, and `--self-test` CLI verification. |
| [`src/httpServer.ts`](./src/httpServer.ts) | Stateless MCP `StreamableHTTPServerTransport` server (`createMarsEdgeHttpServer`) exposing the 4 zero-key public market & funding analysis tools plus MCP Resources & Prompts over HTTP `POST /mcp` and discovery metadata over `GET /mcp`. |
| [`src/openapi.ts`](./src/openapi.ts) | Zero-key OpenAPI `3.0.3` specification (`/openapi.json`) & REST gateway (`/api/agent/v1/{spreads,funding-carry,pair-history,simulate-pnl,venues}`) for ChatGPT Custom GPT Actions, Coze (扣子), Alibaba Bailian (百炼), and Dify. |
| [`src/cloudClient.ts`](./src/cloudClient.ts) | Local orderbook & funding pairing engine: pairs live L1 quotes, baselines, and 13-venue funding snapshots for both mean-reversion spread discovery (`scanSpreads`) and delta-neutral funding carry (`scanFundingCarry`), computes weighted spread percentiles (`p10`–`p99`) & z-scores, simulates 4-leg + holding-horizon net PnL, and generates exact pair modal deep links. |
| [`src/funding.ts`](./src/funding.ts) | Pure quantitative funding module: resolves cross-venue contract suffixes (including HIP-3 namespaces and `-USDG` stock perps), normalizes mixed `1h`/`4h`/`8h` intervals into 8h bilateral net carry & annualized APR, computes 4-leg fee breakeven hours, flags imminent (`<= 45m`) `FUNDING_TRAP` settlements, and projects discrete settlements across `expected_holding_mins`. |
| [`src/botClient.ts`](./src/botClient.ts) | Optional local REST client for a user's self-hosted Docker bot (`127.0.0.1:8787`), implementing SHA-256 hash-locked two-phase `preview` → `apply` strategy commits without exposing exchange credentials to the LLM. |
| [`src/fees.ts`](./src/fees.ts) | Venue ID normalization, default public tier-0 taker fee models (bps) across 15 CEX & Perp DEX venues, and 4-leg round-trip cost calculation. |
| [`src/types.ts`](./src/types.ts) | TypeScript interfaces for raw L1 orderbooks, funding tuples, baseline routes, historical buckets/events, and normalized MCP tool outputs. |
| [`test/mcp-server.test.mjs`](./test/mcp-server.test.mjs) | Automated unit, funding-carry/trap math, MCP Resource/Prompt, `InMemoryTransport`, and `StreamableHTTPClientTransport` protocol tests (`npm test`). |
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

# Optional: verify live public market feed + funding carry/trap pairing & PnL calculation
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

## Registered MCP Tools (8 Tools), Resources & Prompts

### Public Market & Funding Analysis Tools (Zero Auth — Both Remote HTTP & Local Stdio)
1. **`marsedge_scan_spreads`** — Scans live 1-second top-of-book `Ask1`/`Bid1` spreads across 15 CEX and Perp DEX venues (crypto + tokenized US equities/ETFs like `NVDA`, `TSLA`, `AAPL`, `QQQ`), ranked by deviation above `1h`–`30d` directional historical mean with bilateral funding rates, `FUNDING_TRAP` detection (`exclude_funding_traps`), sample coverage, and direct pair modal deep links.
2. **`marsedge_scan_funding_carry`** — Scans delta-neutral positive funding-rate carry opportunities across 13 executable CEX and Perp DEX venues, ranking pairs by annualized 8h-normalized net funding APR (`annualized_carry_apr_pct`) while enforcing live orderbook entry spread floors and maximum 4-leg fee breakeven holding hours (`breakeven_hold_hours`).
3. **`marsedge_get_pair_history`** — Computes weighted historical spread percentiles (`p10`, `p50`, `p90`, `p99`), standard deviation, live z-score, sample coverage ratio, live bilateral `funding_snapshot` (incl. annualized APR), and historical excursion/reversion durations.
4. **`marsedge_simulate_net_pnl`** — Simulates round-trip net profit in USDT for a target per-leg notional size and `expected_holding_mins` (default `60`), deducting 4-leg exchange fees, top-of-book depth overflow slippage, execution costs, and discrete funding settlements crossed before exit.

### Optional Local Self-Hosted Daemon Tools (`MARSEDGE_BOT_URL`, Local Stdio Only)
5. **`marsedge_bot_overview`** — Reads daemon health, connected venue names (never API secrets), active hedged rounds, local hard risk ceilings, and realized PnL summary.
6. **`marsedge_bot_diagnose_logs`** — Aggregates runtime trade-blocker counts from local SQLite execution logs.
7. **`marsedge_bot_configure_strategy`** — Enforces two-phase SHA-256 hash-locked `preview` → human confirmation → `apply` strategy configuration bounded by local Passkey risk ceilings.
8. **`marsedge_bot_set_run_state`** — Pauses new openings (`pause_opening` / `close_only`) or resumes the local daemon.

### Native MCP Resources & Prompts
- **Resources:** `marsedge://skill/perp-arbitrage` (5-Gate Quant Checklist `SKILL.md`) and `marsedge://market/venues-fees` (15-venue default taker fee & execution schedule).
- **Prompts:** `scan-actionable-perp-spreads`, `scan-delta-neutral-funding-carry`, and `audit-tokenized-us-stock-perps`.

---

## Online Inspection & Quality Score (Glama)

[![akgod/marsedge-mcp MCP server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![MarsEdge MCP connector](https://glama.ai/mcp/connectors/vip.marsedge/marsedge/badges/score.svg)](https://glama.ai/mcp/connectors/vip.marsedge/marsedge)

Inspect MarsEdge (**Rated A**) on Glama before installing:
- **Open-Source Stdio Package:** [glama.ai/mcp/servers/akgod/marsedge-mcp](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
- **Hosted Streamable HTTP Connector:** [glama.ai/mcp/connectors/vip.marsedge/marsedge](https://glama.ai/mcp/connectors/vip.marsedge/marsedge)
- Test live market & funding discovery online in the [Glama MCP Inspector](https://glama.ai/mcp/inspector).

---

## Rate Limits, Quotas & Pricing

- **Public Web Scanner, Streamable HTTP MCP (`/mcp`), OpenAPI `3.0.3` REST (`/api/agent/v1/*`), and Live Markdown (`/en/spread/live.md`, `/skill.md`, `/llms-full.txt`)**:
  - **Cost & Quota**: **100% Free (`$0`)**, zero API key or account registration, **no daily or monthly request quota cap**.
  - **Fair-Use Rate Limits**: **`25 req/s` (`burst 50`) per IP** across `/mcp`, `/openapi.json`, `/api/agent/v1/*`, and public web routes (`HTTP 429` returns JSON `{"error":"rate_limited"}` with `Retry-After: 10`). Server-side memory caching (`2s–30s` TTL) absorbs burst traffic smoothly.
- **Optional Non-Custodial Self-Hosted Execution Bot (`MarsEdge Bot`, Docker on your own Ubuntu VPS)**:
  - **Subscription**: **`$0 / month`** (no fixed monthly SaaS subscription; dry-run inspection and MCP read-only diagnostics are `$0`).
  - **Pay-As-You-Execute Metering**: **`0.002%` (`0.2 bps`) per verified executed Bot leg turnover** (`0.008%` / `0.8 bps` across a complete 4-leg open+close round trip — e.g., `$100 USDT` per leg × 4 legs = `0.008 MarsEdge Tokens`, where `1 MarsEdge Token = 1 USDT`). Full details: [OpenAPI Rate Limits & Pricing](https://marsedge.vip/en/spread/openapi/#rate-limits-pricing) and [Self-Hosted Bot Operations](https://marsedge.vip/en/automation/#operate).

---

## License

Released under the [MIT License](./LICENSE).
