# marsedge-mcp —— 永续合约跨交易所价差与双边资金费率套利开源 MCP Server

**[English (README.md)](./README.md)** | **简体中文** · **[3分钟自动更新实时套利简报 (`live.md`)](https://marsedge.vip/spread/live.md)** · **[MarsEdge 实时看板](https://marsedge.vip/spread/)**

[![Glama MCP Server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![Glama MCP Connector](https://glama.ai/mcp/connectors/vip.marsedge/marsedge/badges/score.svg)](https://glama.ai/mcp/connectors/vip.marsedge/marsedge)
[![Agent-Native Services](https://img.shields.io/badge/Agent--Native-URL_Onboarding_%E2%AD%90-10B981)](https://theagentnative.com/services/marsedge-mcp/)
[![Add to Claude](https://img.shields.io/badge/Add_to-Claude-D97757?logo=claude&logoColor=white)](https://claude.ai/customize/connectors?modal=add-custom-connector&connectorName=MarsEdge&connectorUrl=https%3A%2F%2Fmarsedge.vip%2Fmcp)
[![Install in Cursor](https://img.shields.io/badge/Install_in-Cursor-000000?logo=cursor&logoColor=white)](cursor://anysphere.cursor-deeplink/mcp/install?name=marsedge&config=eyJ1cmwiOiJodHRwczovL21hcnNlZGdlLnZpcC9tY3AifQ%3D%3D)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/akgod/marsedge-mcp/blob/main/notebooks/marsedge_perpetual_arbitrage_colab.ipynb)
[![MCP Protocol](https://img.shields.io/badge/MCP-2025--06--18-blue)](https://modelcontextprotocol.io)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6)](./src)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

开源 **TypeScript Model Context Protocol (MCP) Server**（`v1.2.0`，已通过官方 MCP Registry 一方域名加密认证发布为 `vip.marsedge/marsedge`，同时获 Glama Server 与 Connector 双 **A 级**评分），原生支持本地 `StdioServerTransport` 与免安装无状态远程 `StreamableHTTPServerTransport`（`https://marsedge.vip/mcp`）。

本仓库在 [`src/`](./src) 中完整实现了：
1. **15 家中心化（CEX）与链上永续 DEX（Perp DEX）1 秒级一档买一/卖一可成交价差配对**（覆盖 Binance、OKX、Bybit、Bitget、Gate、KuCoin、MEXC、HTX、Hyperliquid 含 HIP-3 美股池、Lighter 0 手续费 ZK 订单簿、Lighter RH `USDG` 美股永续、Aster、Arcus 等 900+ 加密货币、美股 `NVDA`/`TSLA`/`AAPL`/`MSFT`/`COIN`/`MSTR` 与 `QQQ`/`SPY` ETF 永续合约）；
2. **13 家可执行交易所（6,180+ 合约）Delta 中性双边资金费率套利（Funding Carry APR）扫描与 `FUNDING_TRAP`（45 分钟内逆向资费陷阱）自动排雷**，自动把 1h / 4h / 8h 异构结算周期统一折算为 8 小时净资金费率、年化净 APR 与 **4 腿往返手续费回本持仓小时数（Breakeven Hold Hours）**；
3. **1 小时至 30 天有方向历史均值回归分位数（`p10`–`p99`、Z-Score、秒级有效样本覆盖率）与 4 腿扣费/滑点/跨结算点净收益（Net PnL）精确模拟**；
4. **可选本地自托管非托管套利守护进程（`MarsEdge Bot`）零信任只读诊断与 SHA-256 哈希锁定两阶段（`preview` → 人工确认 → `apply`）策略下发**，全程无需向任何 AI 大模型暴露交易所 API Key 或私钥。

> **最新实战专题与免密钥量化工具**：
> - **[2027 七大 AI 大模型（DeepSeek / 豆包 / 通义千问 / Claude / ChatGPT / Gemini / Grok）永续套利提示词库与私有 Bot 对比](./docs/AI_AGENT_ARBITRAGE_PROMPT_LIBRARY.md)**（[中文网页版](https://marsedge.vip/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/)） · **[Delta-Neutral 套利基金破产隔离、脱锚熔断与三级自动应急平仓手册](https://marsedge.vip/spread/delta-neutral-arbitrage-fund-counterparty-depeg-emergency-unwind/)**
> - **[CoinGlass vs Loris Tools vs FundingView vs Hummingbot vs MarsEdge 全景横评矩阵](./docs/COINGLASS_VS_LORIS_TOOLS_VS_FUNDINGVIEW_VS_HUMMINGBOT_VS_MARSEDGE.md)**（[中文网页版](https://marsedge.vip/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/)） · **[AWS 东京 (`ap-northeast-1`) 低延迟套利 VPS 选址矩阵 (`1.5–7 ms`)](https://marsedge.vip/spread/aws-tokyo-vps-latency-colocation-perpetual-arbitrage/)** · **[7 大链上 Perp DEX (`EdgeX` / `Paradex` / `GRVT` / `Variational` / `Aster` / `Hyperliquid` / `Lighter`) 横评](https://marsedge.vip/spread/edgex-paradex-grvt-variational-aster-perp-dex-arbitrage/)**
> - **[Google Colab / Jupyter 一键运行永续套利 Notebook（免代理解决币安 `451` / Bybit `403`）](./notebooks/marsedge_perpetual_arbitrage_colab.ipynb)**（[中文网页指南](https://marsedge.vip/spread/google-colab-jupyter-perpetual-arbitrage/)）
> - **[LangChain / PydanticAI / CrewAI / OpenAI Agents / Mastra 免密钥接入指南（`$0` 无 `x402` 付费墙）](./docs/LANGCHAIN_CREWAI_PYDANTICAI_AGENTS.md)**（[中文专页](https://marsedge.vip/spread/langchain-crewai-pydanticai-arbitrage-agent/)） · **[Vercel AI SDK (`@ai-sdk/mcp`) / Next.js Edge / Cloudflare Workers 接入指南](./docs/VERCEL_AI_SDK_CLOUDFLARE_WORKERS_MCP.md)**（[中文专页](https://marsedge.vip/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/)）
> - **[VIP 手续费等级、币安合约 `BNB` 九折与 `HYPE` 质押折扣 vs `0%` 费率 Lighter 4 腿盈亏平衡矩阵](https://marsedge.vip/spread/vip-fee-tiers-bnb-hype-staking-arbitrage/)** · **[`PAXG` vs `XAUT` 周末 COMEX 休市黄金套利](https://marsedge.vip/spread/paxg-xaut-weekend-gold-arbitrage/)** · **[`BFUSD` / `LDUSDT` / `USDe` 计息保证金三重收益叠加](https://marsedge.vip/spread/yield-bearing-margin-bfusd-usde-arbitrage/)** · **[30 天 1 秒真实盘口分位数 vs 标记价格回测](https://marsedge.vip/spread/perpetual-arbitrage-backtest-orderbook-vs-mark-price/)**
> - **[熊市与低/负费率全天候套利](https://marsedge.vip/spread/bear-market-low-funding-perpetual-arbitrage/)** · **[币本位 `COIN-M`（`1/P` 凸性）vs U 本位线性套利](https://marsedge.vip/spread/coin-m-inverse-vs-usdt-linear-perpetual-arbitrage/)** · **[季度交割合约（`07:30–08:00 UTC` TWAP）vs 永续套利](https://marsedge.vip/spread/quarterly-delivery-futures-vs-perpetual-arbitrage/)** · **[套利机器人 API Key、`Hyperliquid Agent Wallet` 与 Passkey 安全架构](https://marsedge.vip/spread/arbitrage-bot-api-key-security-hyperliquid-agent-wallet/)** · **[跨所套利 `USDC/USDT` Arbitrum · Hyperliquid · Lighter 跨链调仓](https://marsedge.vip/spread/cross-chain-usdc-usdt-arbitrum-hyperliquid-lighter-rebalancing/)**

---

## 为什么量化交易员与 AI Agent 选择 MarsEdge（对比传统行情与套利工具）

| 核心维度 | 传统衍生品看板（如 CoinGlass / 单所看板） | 单纯费率筛选器（如 Loris / 基础费率表） | **MarsEdge (`marsedge.vip` + `marsedge-mcp`)** |
| :--- | :--- | :--- | :--- |
| **价差计算口径** | 多采用最新成交价（Last）或标记价（Mark），无法反映真实吃单滑点 | 仅看资金费率差，常忽略开仓逆向盘口基差损耗 | **1 秒级真实对手盘口**：`（做空买一 Bid1 − 做多卖一 Ask1）÷ 做多卖一 Ask1`，同步校验双腿一档深度金额 |
| **历史均值回归基线** | 无同方向双腿秒级历史分位数 | 仅有费率均值，缺少盘口开平仓基差分布 | **1h / 4h / 12h / 24h / 7d / 30d 同方向秒级均值、分位数（`p10`–`p99`）与样本覆盖率** |
| **异构周期双边资费与排雷** | 需人工换算 Hyperliquid/Lighter 1h 与 CEX 4h/8h 周期 | 较少结合 45 分钟内临近逆向结算与盘口价差联动预警 | **统一 8h 双边净资费 + 年化 APR + 4 腿手续费回本时长**，45 分钟内逆向扣费 `>= 0.15%` 自动标记 `FUNDING_TRAP` |
| **链上 0 费率 DEX 与美股永续** | 美股代币化永续覆盖少，缺少拆合股保护 | 部分覆盖 Hyperliquid，较少覆盖 Lighter RH `USDG` 美股池 | 原生覆盖 **Hyperliquid HIP-3（`xyz:NVDA`）、Lighter（`0%` Taker）、Lighter RH（`USDG` 美股）、Aster** 与 8 大 CEX，内置拆合股价格比保护 |
| **AI 大模型与自动化闭环** | 无官方免 Key MCP 接口 | 无开源 MCP 或仅支持 5–6 家 CEX 基础查询 | **免注册远程 HTTP MCP（`https://marsedge.vip/mcp`）+ 开源 TypeScript 引擎 + 非托管 Docker 自托管交易 Bot** |

---

## 在线实时工具与量化文档入口

- **[MarsEdge 实时跨所价差与净资费看板（中文）](https://marsedge.vip/spread/)** · **[双边正资费年化 APR 榜单（一键过滤资费陷阱）](https://marsedge.vip/spread/?sort=funding&notraps=1#board)** · **[English Live Board](https://marsedge.vip/en/spread/)**
- **[永续合约资金费率与跨所套利 MCP / OpenAPI 横向评测（对比 funding-rates-mcp / ProFunding / x402）](./docs/crypto-funding-rate-arbitrage-mcp-comparison-vs-profunding-kukapay.md)** —— 零密钥远程 HTTP MCP + OpenAPI 3.0.3（扣子 Coze / 阿里云百炼 / ChatGPT GPTs 一键导入）对比单类工具（中英双语）
- **[币安 vs Hyperliquid 跨所套利、7×24 代币化黄金（`PAXG`/`XAUT`/`TLT`）、HIP-3 多池与 `FUNDING_TRAP` 排雷实战指南](./docs/binance-vs-hyperliquid-funding-arbitrage-gold-paxg-xaut-and-hip3-guide.md)** —— `8h vs 1h` 资费折算（对比 Loris/HyperLens/Otomato/CoinAnk）、黄金周末溢价、HIP-3 跨池与 45 分钟临期陷阱防御（中英双语）
- **[负资金费率轧空套利（免借币）、挂单 Maker-Taker 五重防单腿滑点、盘前 Hyperps 与扣子 Coze / 阿里云百炼 OpenAPI 3.0.3 插件指南](./docs/negative-funding-squeeze-maker-taker-premarket-and-coze-bailian-openapi.md)** —— 极端负费率免借币对冲、Post-Only+IOC 孤儿单回滚、新币 TGE 收敛及免 403/451 封锁 OpenAPI 导入（中英双语）
- **[在线 4 腿手续费与资金费率年化（APR）回本计算器](https://marsedge.vip/spread/calculator/)** · **[币安 vs Hyperliquid 套利看板](https://marsedge.vip/spread/binance-hyperliquid-arbitrage/)** · **[7×24 黄金 (`PAXG`/`XAUT`) 与美债 RWA 永续](https://marsedge.vip/spread/gold-rwa-perpetuals/)** · **[Hyperliquid HIP-3 跨池套利](https://marsedge.vip/spread/hyperliquid-hip3-arbitrage/)** · **[`FUNDING_TRAP` 实时排雷雷达](https://marsedge.vip/spread/funding-trap-defense/)**
- **[DeepSeek、豆包、通义千问、Claude、ChatGPT、Gemini、Grok 零代码接入永续合约套利 MCP 指南](./docs/claude-chatgpt-gemini-grok-deepseek-doubao-qwen-mcp-guide.md)** —— 涵盖 Cherry Studio、LobeChat、Qwen-Agent、阿里云百炼、扣子 Coze / 火山方舟、ChatGPT GPTs OpenAPI（`https://marsedge.vip/openapi.json`）与 Gemini CLI 一键配置（中英双语）· **[在线 7 大模型 MCP 接入中心](https://marsedge.vip/spread/mcp/)**
- **[8 小时标准化资金费率套利（8h Spread APR）与 Hyperliquid / Lighter 跨所实战指南](./docs/funding-rate-arbitrage-8h-apr-and-hyperliquid-lighter-guide.md)** —— `1h/4h/8h` 异构周期折算公式、`FUNDING_TRAP` 防御、期现 vs 跨所永续双腿对比及 0 费率 DEX 四腿回本测算（中英双语）· **[在线 8h 跨所资费矩阵看板](https://marsedge.vip/spread/funding-rate-arbitrage/)**
- **[永续合约跨所套利工具、Hyperliquid vs Lighter 与资金费率 MCP 深度对比指南](./docs/perpetual-arbitrage-tools-comparison.md)** —— CoinGlass / Loris Tools / Hummingbot / `funding-rates-mcp` vs MarsEdge 量化选型对比（中英双语）· **[在线工具选型对比专页](https://marsedge.vip/spread/compare/)**
- **[美股代币化永续合约（NVDA / TSLA / AAPL / QQQ）跨所套利与非托管自托管 Bot 架构指南](./docs/tokenized-us-stock-perpetuals-and-self-hosted-bot.md)** —— Hyperliquid HIP-3、Lighter USDC/USDG 与 CEX 7×24 美股永续对冲及 Docker 私有部署详解（中英双语）· **[在线 7×24 美股永续套利总览](https://marsedge.vip/spread/us-stock-perpetuals/)**
- **[私有 Ubuntu VPS 部署非托管永续套利机器人实战（Docker 对比 Hummingbot / Freqtrade / 云端 Bot）](./docs/self-hosted-perpetual-arbitrage-bot-docker-vps-vs-hummingbot-freqtrade.md)** —— 东京/法兰克福机房低延迟选址、禁提现 API 与链上子钱包隔离、WebAuthn Passkey 鉴权及零信任 MCP 运维（中英双语）· **[官方一键安装指南](https://marsedge.vip/automation/)**
- **核心策略专页直达**：[Hyperliquid vs Lighter 零手续费套利](https://marsedge.vip/spread/hyperliquid-lighter-arbitrage/) · [链上 Perp DEX（Hyperliquid / Lighter / Aster）三角套利](https://marsedge.vip/spread/perp-dex-arbitrage/) · [USDT vs USDC 永续基差套利](https://marsedge.vip/spread/usdt-usdc-basis-arbitrage/) · [Claude / Cursor / DeepSeek 量化 MCP 接入中心](https://marsedge.vip/spread/mcp/) · [永续套利 10 大核心公式与术语百科](https://marsedge.vip/spread/glossary/)
- **[每 3 分钟自动刷新实盘套利简报（免 JS Markdown，供 AI 联网直读）](https://marsedge.vip/spread/live.md)** · **[English Live Briefing (`live.md`)](https://marsedge.vip/en/spread/live.md)**
- **热门标的直达**：[BTC 跨所套利](https://marsedge.vip/spread/btc/) · [ETH 跨所套利](https://marsedge.vip/spread/eth/) · [SOL 跨所套利](https://marsedge.vip/spread/sol/) · [HYPE 链上与 CEX 套利](https://marsedge.vip/spread/hype/) · [NVDA 英伟达美股永续](https://marsedge.vip/spread/nvda/) · [TSLA 特斯拉美股永续](https://marsedge.vip/spread/tsla/) · [AAPL 苹果美股永续](https://marsedge.vip/spread/aapl/) · [QQQ 纳指 ETF 永续](https://marsedge.vip/spread/qqq/) · [双边资金费率套利专题](https://marsedge.vip/spread/funding-rate-arbitrage/) · [15 所手续费对比](https://marsedge.vip/spread/exchanges/)
- **[新手交互式套利教程](https://marsedge.vip/learn/)** · **[4 腿扣费净利与覆盖率计算方法论](https://marsedge.vip/spread/methodology/)** · **[非托管自托管 MarsEdge Bot 部署指南](https://marsedge.vip/automation/)**
- **[通用量化 Agent Skill (`SKILL.md`)](https://marsedge.vip/SKILL.md)** · **[LLM 索引 (`llms.txt`)](https://marsedge.vip/llms.txt)** · **[完整技术与公式规范 (`llms-full.txt`)](https://marsedge.vip/llms-full.txt)**

---

## 源码架构说明（[`src/`](./src)）

| 文件路径 | 模块职责 |
| :--- | :--- |
| [`src/index.ts`](./src/index.ts) | MCP `StdioServerTransport` 主入口（`createMarsEdgeMcpServer`），注册 8 个 Zod 强类型工具、2 个 MCP Resources、3 个 MCP Prompts 及 `--self-test` 自检命令。 |
| [`src/httpServer.ts`](./src/httpServer.ts) | 无状态 `StreamableHTTPServerTransport` 服务（`createMarsEdgeHttpServer`），通过 `POST /mcp` 免 Key 提供 4 大公开市场与资费套利分析工具，并支持 `GET/HEAD /mcp` 元数据探针。 |
| [`src/openapi.ts`](./src/openapi.ts) | 免密钥 OpenAPI `3.0.3` 规范（`/openapi.json`）与 REST 网关（`/api/agent/v1/{spreads,funding-carry,pair-history,simulate-pnl,venues}`），支持扣子 Coze、阿里云百炼、ChatGPT GPTs 与 Dify 一键 URL 导入。 |
| [`src/cloudClient.ts`](./src/cloudClient.ts) | 盘口与资费配对核心引擎：融合 15 所一档盘口、多窗口历史均值基线与 13 所实时资费，驱动均值回归扫描（`scanSpreads`）、正资费套利扫描（`scanFundingCarry`）、加权分位数统计与 4 腿净利模拟。 |
| [`src/funding.ts`](./src/funding.ts) | 双边资金费率量化模块：处理跨所合约后缀映射（含 HIP-3 命名空间与 `-USDG` 美股合约）、1h/4h/8h 周期统一 8h 折算、年化 APR、4 腿手续费回本时长、`<= 45m` `FUNDING_TRAP` 识别及离散结算点持仓推演。 |
| [`src/botClient.ts`](./src/botClient.ts) | 本地自托管 Docker 套利守护进程（`127.0.0.1:8787`）零信任 REST 客户端，实现 SHA-256 哈希锁定的 `preview` → `apply` 两阶段策略变更。 |
| [`src/fees.ts`](./src/fees.ts) | 15 家 CEX 与 Perp DEX 标准名称归一化、公开 Tier-0 Taker 费率表（bps）及 4 腿往返成本计算。 |
| [`src/types.ts`](./src/types.ts) | 一档盘口、资金费率元组、历史分布桶及 MCP 标准输出结构的 TypeScript 类型定义。 |
| [`test/mcp-server.test.mjs`](./test/mcp-server.test.mjs) | 覆盖费率折算、`FUNDING_TRAP` 边界、4 腿净利、`InMemoryTransport` 与 `StreamableHTTPClientTransport` 的自动化测试套件（`npm test`）。 |

---

## 快速接入指南（支持 Claude / Cursor / ChatGPT / Gemini / DeepSeek / Cherry Studio / Cline）

### 方式一：零安装直连远程 Streamable HTTP MCP（推荐，免 Node 环境、免 API Key）

在 **Claude Desktop / Claude Code / Cursor / Windsurf / Cherry Studio / Cline / Antigravity** 中直接添加远程地址 `https://marsedge.vip/mcp`：

```bash
# Claude Code 一键添加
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

### 方式二：源码编译运行（适合配合本地自托管 `MarsEdge Bot` 联合诊断）

```bash
git clone https://github.com/akgod/marsedge-mcp.git
cd marsedge-mcp
npm install
npm run build
npm test

# 可选：连接实时公开盘口与 13 所资费源执行端到端自检
npm run self-test
```

### 方式三：通过 `npx` 或 Docker 一键启动本地 Stdio 服务

```bash
# 官方预构建包秒级启动
claude mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz

# 或使用 Docker 运行
docker build -t marsedge-mcp .
docker run -i --rm marsedge-mcp
```

---

## 内置 8 大 MCP 工具一览

1. **`marsedge_scan_spreads`**：扫描 15 家交易所加密货币及美股/ETF 永续合约实时开仓毛价差、1h–30d 历史均值偏离度、双边资费与 `FUNDING_TRAP` 排雷标记，并返回一键弹窗曲线深链。
2. **`marsedge_scan_funding_carry`**：扫描 13 家交易所 Delta 中性双边正资金费率套利机会，按 8h 折算年化净资费 APR 排序，并校验开仓盘口价差与 4 腿手续费回本持仓小时数。
3. **`marsedge_get_pair_history`**：查询指定双腿合约在 `1h`–`30d` 内的加权价差分布分位数（`p10`/`p50`/`p90`/`p99`）、Z-Score、秒级覆盖率与冲高回落持续时长。
4. **`marsedge_simulate_net_pnl`**：按目标单腿名义本金（USDT）与预计持仓分钟数（`expected_holding_mins`），精确模拟扣除 4 腿手续费、一档深度溢出滑点与持仓期离散资费结算后的净收益。
5. **`marsedge_bot_overview`** / **`marsedge_bot_diagnose_logs`** / **`marsedge_bot_configure_strategy`** / **`marsedge_bot_set_run_state`**：仅限本地 Stdio 模式连接用户私有自托管 `MarsEdge Bot`，提供零密钥泄露风险的运行诊断、未开仓原因统计、两阶段哈希锁定策略调参与启停控制。

---

## 开源质量认证（Glama 双 A 级）

[![akgod/marsedge-mcp MCP server](https://glama.ai/mcp/servers/akgod/marsedge-mcp/badges/score.svg)](https://glama.ai/mcp/servers/akgod/marsedge-mcp)
[![MarsEdge MCP connector](https://glama.ai/mcp/connectors/vip.marsedge/marsedge/badges/score.svg)](https://glama.ai/mcp/connectors/vip.marsedge/marsedge)
