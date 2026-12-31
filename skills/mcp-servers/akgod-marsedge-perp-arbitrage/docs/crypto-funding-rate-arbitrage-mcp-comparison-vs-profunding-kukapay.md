# Crypto Funding Rate & Perpetual Spread Arbitrage MCP Servers Compared (2026–2027)
# 加密货币永续合约资金费率与跨所价差套利 MCP Server 横向对比（2026–2027）

When connecting **Claude, ChatGPT (OpenAI Responses API & Custom GPT Actions), Gemini CLI, Grok, DeepSeek (Cherry Studio / LobeChat), Doubao (豆包 / Coze), Qwen (通义千问 / Alibaba Bailian), or Cursor** to live perpetual futures arbitrage data, four distinct classes of MCP / OpenAPI tools exist:

1. **MarsEdge MCP & OpenAPI (`vip.marsedge/marsedge` v1.2.0, Glama Grade A, `theagentnative.com` ⭐ URL Onboarding)** — Zero-key Streamable HTTP MCP (`https://marsedge.vip/mcp`) + Zero-key OpenAPI 3.0.3 REST Gateway (`https://marsedge.vip/openapi.json`) + Single-sentence Agent Onboarding (`Read https://marsedge.vip/skill.md ...`) + 3-minute zero-JS Markdown feed (`https://marsedge.vip/en/spread/live.md`) + optional self-hosted Ubuntu Docker execution (`MarsEdge Bot`).
2. **`kukapay/funding-rates-mcp`** — Open-source local Python (`uv`) stdio MCP script comparing headline funding rates across 6 centralized exchanges.
3. **Single-Focus / DeFi Funding MCPs (`ProFunding` / `profunding.pro`, `PerpMetric`, `Coinfuty`)** — Funding-rate screeners or DeFi-only terminals tracking subsets of venues without unified 15-venue `Bid1/Ask1` 30-day ClickHouse percentiles + zero-key OpenAPI 3.0.3 + RWA equity/commodity perps.
4. **Commercial / Pay-Per-Call `x402` Arbitrage MCPs (`PerpSpread`, `RDX Data MCP`, `Arbitron`, `Usenami`, `Namixai/funding-mcp`)** — Analytical MCP endpoints often gated behind on-chain Base `x402` micro-payments, commercial SaaS tiers, or closed-source hosted backends.

---

## 1. Side-by-Side Technical Comparison (English)

| Feature / Dimension | `kukapay/funding-rates-mcp` | ProFunding MCP (`profunding.pro`) | `x402` Pay-Per-Call MCPs (`PerpSpread` / `Usenami`) | **MarsEdge MCP & OpenAPI (`marsedge.vip`)** |
| :--- | :--- | :--- | :--- | :--- |
| **Access & Pricing** | Free open-source (requires local Python + `uv` clone) | Platform account / terminal integration | Often pay-per-call via Base `x402` crypto micro-payments | **100% Free, Zero API Key, Zero Local Install** (`https://marsedge.vip/mcp` & `https://marsedge.vip/openapi.json`) |
| **Transport & Ecosystem Support** | Local Python `stdio` only | MCP endpoint | MCP / `x402` HTTP | **Streamable HTTP MCP + OpenAPI 3.0.3 REST + Local `npx` Stdio + `.claude-plugin` + `live.md`** (works in Claude, ChatGPT GPTs, Coze, Alibaba Bailian, Dify, Gemini, Grok, DeepSeek, Cursor) |
| **CEX + Perp DEX Coverage** | 6 CEXs only (no Hyperliquid, no Lighter, no Aster) | DeFi Perp DEXs or single-metric subsets (`ProFunding` / `PerpMetric` / `Coinfuty`) | Mixed CEX/DEX subsets (`PerpSpread` / `RDX Data` / `Arbitron`) | **Unified 15 CEX & Perp DEX order books (8 CEX + 7 Perp DEX: Binance, OKX, Bybit, Bitget, Gate, KuCoin, MEXC, HTX + Hyperliquid, Lighter, Aster, EdgeX, GRVT, Variational, Paradex) & 8,900+ contracts** |
| **Live 1-Second Executable `Bid1/Ask1` Orderbook Spreads** | No (funding rate table only) | Entry estimate on DEX legs | Snapshot analytics | **1-second top-of-book `Short_Bid1 - Long_Ask1` + visible L1 USD depth** |
| **1h–30d Historical Mean-Reversion Baselines** | None | Historical funding APR | 7d/30d settled funding | **1h, 4h, 12h, 24h, 7d & 30d directional spread percentiles (`p10–p99`), Z-score & 1s sample coverage %** |
| **Imminent `<= 45m` Funding-Trap Defense** | None | Settlement countdown | Signal warning | **Automatic `FUNDING_TRAP` detection (`<= 45m` adverse payout `>= 15 bps` or eroding `>= 50%` of gross spread)** |
| **24/7 Tokenized US Stock & ETF Perpetuals** | None | Partial DEX synthetics | HIP-3 subsets | **Full cross-venue canonical mapping (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `COIN`, `MSTR`, `QQQ`, `SPY`) across Hyperliquid HIP-3, Lighter USDC/USDG, Bitget, Gate, OKX & Aster** |
| **4-Leg Fee & Discrete Settlement Simulator** | None | Fee-adjusted APR | Slippage audit | **`marsedge_simulate_net_pnl` + Free Web Calculator (`https://marsedge.vip/en/spread/calculator/`)** |
| **Execution Custody Model** | Read-only | Server-side Autopilot / delegated keys | Mostly analytical | **100% Self-Hosted Ubuntu Docker (`MarsEdge Bot`) locked by WebAuthn Passkeys + Zero-Trust SHA-256 2-phase MCP config** |

---

## 2. 中文横向对比：主流永续合约资金费率与跨所套利 MCP / OpenAPI 工具怎么选？

在把 **Claude、ChatGPT（GPTs Actions / Responses API）、DeepSeek（Cherry Studio / LobeChat）、豆包（扣子 Coze / 火山方舟）、通义千问（`Qwen-Agent` / 阿里云百炼）、Gemini CLI 或 Cursor** 接入实时永续套利数据时，常见四类方案对比如下：

| 核心对比维度 | `kukapay/funding-rates-mcp` | ProFunding MCP (`profunding.pro`) | 按次付费 `x402` 套利 MCP（`PerpSpread` 等） | **MarsEdge MCP + OpenAPI（`marsedge.vip`）** |
| :--- | :--- | :--- | :--- | :--- |
| **接入门槛与费用** | 免费开源，但需本地安装 Python/`uv` 并克隆仓库 | 依赖其交易终端账号体系 | 常见按次链上 `x402` 微支付计费 | **零注册、零 API Key、零本地安装**（远程 MCP `https://marsedge.vip/mcp` + OpenAPI `https://marsedge.vip/openapi.json`） |
| **国内与海外大模型兼容性** | 仅限本地桌面端 Stdio | MCP 客户端 | MCP / `x402` 客户端 | **全协议通吃**：Streamable HTTP MCP + **OpenAPI 3.0.3（扣子 Coze / 阿里云百炼 / Dify / ChatGPT GPTs 一键 URL 导入）** + 3 分钟免 JS 简报 `live.md` |
| **CEX + 链上 DEX 跨界覆盖** | 仅 6 家 CEX（无 Hyperliquid / Lighter） | 纯链上 DEX（无币安 / OKX / Bybit 对冲腿） | 部分跨所快照 | **15 所实盘盘口 + 13 所资费（8,900+ 合约）**：同时打通 **Binance / OKX / Bybit / Bitget / Gate** 与 **Hyperliquid / Lighter(0费率) / Aster** |
| **1 秒级买一/卖一可成交价差** | 无（仅展示静态费率表） | 链上腿估算 | 快照分析 | **1 秒级 `做空买一 Bid1 - 做多卖一 Ask1` 真实吃单价差 + 一档挂单深度** |
| **45 分钟临期逆向资费排雷** | 无 | 倒计时提示 | 信号提示 | **自动标记并一键剔除 `FUNDING_TRAP`（45 分钟内逆向扣费 `>= 15 bps`）** |
| **7×24 美股永续与在线计算器** | 无 | 部分链上合成资产 | 部分 HIP-3 | **原生标准化对齐 `NVDA`/`TSLA`/`AAPL`/`QQQ` 跨所合约 + 免费在线 [4腿手续费与年化计算器](https://marsedge.vip/spread/calculator/)** |

---

## 3. Zero-Key Quickstart (MCP + OpenAPI 3.0.3 + Live Markdown)

- **Streamable HTTP MCP (Claude / Cursor / Cherry Studio / Qwen-Agent / Gemini CLI)**:
  ```bash
  claude mcp add --transport http marsedge https://marsedge.vip/mcp
  ```
- **Claude Code Plugin Marketplace**:
  ```text
  /plugin marketplace add akgod/marsedge-mcp
  ```
- **1-Click OpenAPI 3.0.3 Import URL (ChatGPT Custom GPT Actions / 豆包扣子 Coze / 阿里云百炼 / Dify)**:
  - Schema URL (`Auth: None`): `https://marsedge.vip/openapi.json`
  - Live Spreads REST: `https://marsedge.vip/api/agent/v1/spreads?limit=5&exclude_funding_traps=true`
  - Live Funding Carry APR REST: `https://marsedge.vip/api/agent/v1/funding-carry?limit=5`
- **Live Web Dashboards & Calculators**:
  - Live 1s Spread & Funding Board: [https://marsedge.vip/en/spread/](https://marsedge.vip/en/spread/) ([中文看板](https://marsedge.vip/spread/))
  - 4-Leg Fee & Funding APR Calculator: [https://marsedge.vip/en/spread/calculator/](https://marsedge.vip/en/spread/calculator/) ([中文计算器](https://marsedge.vip/spread/calculator/))
  - Binance vs. Hyperliquid Arbitrage Hub: [https://marsedge.vip/en/spread/binance-hyperliquid-arbitrage/](https://marsedge.vip/en/spread/binance-hyperliquid-arbitrage/) ([币安 vs Hyperliquid 专页](https://marsedge.vip/spread/binance-hyperliquid-arbitrage/))
  - Full Tools Comparison Matrix: [https://marsedge.vip/en/spread/compare/](https://marsedge.vip/en/spread/compare/) ([中文选型对比](https://marsedge.vip/spread/compare/))
