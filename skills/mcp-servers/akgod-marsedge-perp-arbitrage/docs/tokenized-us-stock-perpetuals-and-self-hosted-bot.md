# Tokenized US Stock Perpetuals Arbitrage (`NVDA`, `TSLA`, `AAPL`, `QQQ`) & Non-Custodial Self-Hosted Bot Architecture (EN / 简体中文)

> Practical engineering & quantitative guide for 24/7 cross-exchange arbitrage on tokenized single-stock & ETF perpetual futures across Hyperliquid HIP-3 (`xyz:*`), Lighter (`USDC`), Lighter RH (`USDG`), OKX, Bitget, Gate, Bybit, MEXC, and Aster — paired with non-custodial Docker execution and AI MCP verification.

- **Live US Stock & Crypto Perpetual Spread Scanner**: [https://marsedge.vip/en/spread/](https://marsedge.vip/en/spread/) · [中文实时看板](https://marsedge.vip/spread/)
- **Live 3-Minute Markdown Market Feed (`live.md`)**: [https://marsedge.vip/en/spread/live.md](https://marsedge.vip/en/spread/live.md) · [中文实时简报](https://marsedge.vip/spread/live.md)
- **Self-Hosted Non-Custodial Bot & MCP Setup**: [https://marsedge.vip/en/automation/](https://marsedge.vip/en/automation/) · [中文自托管 Bot 指南](https://marsedge.vip/automation/)
- **Dedicated Ticker Spread & Funding Hubs**: [NVDA](https://marsedge.vip/en/spread/nvda/) · [TSLA](https://marsedge.vip/en/spread/tsla/) · [AAPL](https://marsedge.vip/en/spread/aapl/) · [MSFT](https://marsedge.vip/en/spread/msft/) · [COIN](https://marsedge.vip/en/spread/coin/) · [MSTR](https://marsedge.vip/en/spread/mstr/) · [QQQ](https://marsedge.vip/en/spread/qqq/) · [SPY](https://marsedge.vip/en/spread/spy/)

---

## Part 1 (English): Tokenized US Stock Perpetuals Cross-Venue Arbitrage (`NVDA`, `TSLA`, `AAPL`, `QQQ`)

### 1. Where 24/7 Tokenized US Stock Perpetuals Trade Today

Single-stock and ETF perpetual futures now trade 24/7 across multiple independent order books with distinct collateral currencies, taker fees, and funding intervals:

| Venue | Market Architecture | US Stock Quote / Margin | Default Taker Fee | Funding Settlement | Example Ticker Format |
| :--- | :--- | :--- | ---: | :--- | :--- |
| **Hyperliquid (HIP-3)** | On-Chain L1 Order Book (`xyz` / `io` pools) | `USDC` | `4.5 bps` (`0.045%`) | Every `1h` | `xyz:NVDA`, `xyz:TSLA`, `xyz:AAPL`, `xyz:PLTR` |
| **Lighter** | ZK Rollup Order Book DEX | `USDC` | `0.0 bps` (`0.000%`) | Every `1h` | `NVDA-USDC`, `TSLA-USDC`, `AAPL-USDC`, `SPY-USDC` |
| **Lighter RH** | ZK Rollup Equity Perp Pool | `USDG` / `USDC` | `0.0 bps` (`0.000%`) | Every `1h` | `AAPL-USDG`, `PLTR-USDG`, `GOOGL-USDG`, `SMCI-USDG` |
| **Bitget / Gate / OKX / MEXC** | Centralized Derivatives Order Books | `USDT` | `2.0–6.0 bps` | `1h` / `4h` / `8h` | `NVDAUSDT`, `NVDA-USDT-SWAP`, `TESLA_USDT` |
| **Aster / Arcus** | On-Chain Perp DEX | `USDT` / `USDC` | `3.5–5.0 bps` | `1h` / `8h` | `SPYUSDT`, `NVDAUSD` |

### 2. Three High-Conviction Equity Perp Arbitrage Strategies

1. **Cross-Venue Executable Spread Convergence (Hyperliquid HIP-3 ↔ Lighter / CEX)**:
   - During Nasdaq after-hours, weekends, or earnings volatility, retail order flow fragments across Hyperliquid HIP-3, Lighter, and CEX USDT books.
   - Instead of relying on last-traded or oracle mark prices, MarsEdge samples **`(Short_Bid1 - Long_Ask1) / Long_Ask1`** every 1 second and compares it against the pair's own `24h` and `7d` directional historical mean (`marsedge_scan_spreads` with `category="stocks_etf"`).
   - Pairing **Hyperliquid HIP-3 (`4.5 bps`)** with **Lighter / Lighter RH (`0.0 bps`)** requires only **`9.0 bps` (`0.090%`)** in 4-leg exchange taker fees.
2. **Delta-Neutral Hourly Funding Carry on High-Beta Tech Stocks**:
   - Retail leverage on `NVDA`, `TSLA`, `MSTR`, and `COIN` frequently drives annualized perpetual funding rates above `30%–120% APR`.
   - Using `marsedge_scan_funding_carry`, traders and AI agents rank cross-venue equity perp pairs by **8h-normalized bilateral net carry APR** and verify exact **4-leg fee breakeven holding hours** while excluding imminent `<= 45m` `FUNDING_TRAP` payouts.
3. **Corporate-Action & Stock-Split Protection**:
   - Stock splits, reverse splits, or dividend adjustments can temporarily desynchronize contract multipliers across exchanges. MarsEdge enforces automatic price-ratio circuit breakers (`corporate-actions`) so neither AI scanners nor automated bots mistake a split multiplier gap for an arbitrage spread.

---

## Part 2 (English): Non-Custodial Self-Hosted Perpetual Arbitrage Bot Architecture

Unlike custodial cloud trading platforms that require uploading exchange API keys to third-party servers, **MarsEdge Bot** ([https://marsedge.vip/en/automation/](https://marsedge.vip/en/automation/)) combines institutional spread discovery with strict self-hosted isolation:

1. **100% Non-Custodial Docker Deployment on Your Own Ubuntu VPS**:
   - Capital remains inside your own CEX accounts and on-chain DEX wallets (`Hyperliquid`, `Lighter`, `Aster`, `Binance`, `OKX`, `Bybit`, `Bitget`, `Gate`, `KuCoin`, `MEXC`, `HTX`).
   - Withdrawal-disabled CEX API keys and on-chain delegated Agent keys are encrypted exclusively on your local VPS disk and gated by **WebAuthn Passkey** hardware/biometric authentication.
2. **Two-Leg Hedged Execution & Leg-Risk Protection**:
   - Evaluates live `Bid1`/`Ask1` depth, 4-leg fee thresholds, and bilateral funding countdowns before firing paired orders, with automatic leg-imbalance monitoring and close-only safety states.
3. **Zero-Trust Local MCP Diagnostics (`mebot_ro_*` / `mebot_rw_*`)**:
   - Pair your local `@marsedge/mcp-server` stdio instance with `127.0.0.1:8787` to inspect active hedged rounds, aggregate SQLite trade-blocker logs (`marsedge_bot_diagnose_logs`), and stage SHA-256 hash-locked `preview` → human confirmation → `apply` parameter updates — without ever exposing API secrets to the LLM.

---

## 第三部分（简体中文）：美股永续合约（NVDA / TSLA / AAPL / QQQ）跨交易所套利与自托管非托管 Bot 实战指南

### 1. 美股代币化永续合约跨所套利核心痛点与解决方案

随着 **Hyperliquid（HIP-3 `xyz:NVDA` / `xyz:TSLA`）**、**Lighter（`0%` 吃单手续费 USDC 美股永续）**、**Lighter RH（`0%` 手续费 `USDG` 美股永续）** 以及 **Bitget、OKX、Gate、MEXC、Aster** 等平台上线 7×24 小时美股与 ETF 永续合约，跨所价差与资金费率套利面临三大实操难题：

1. **盘后与周末点差虚高（最新价 ≠ 可成交价）**：
   - 美股休市时段部分平台盘口变薄，最新成交价（Last Price）往往滞后数分钟。MarsEdge（[marsedge.vip/spread/](https://marsedge.vip/spread/)）每 1 秒直接采集 15 家交易所真实 **卖一（Ask1）/ 买一（Bid1）对手盘口与一档深度金额**，对比同一多空方向 24h / 7d / 30d 秒级历史均值与有效样本覆盖率，精准过滤“有价无市”的虚假价差。
2. **跨所合约命名异构与拆合股风险**：
   - 不同平台对同一美股采用 `xyz:NVDA`、`NVDA-USDC`、`NVDA-USDG`、`NVDAUSDT`、`NVDASTOCK_USDT` 等不同命名及 `1h` / `4h` / `8h` 不同资费周期。MarsEdge 自动完成跨所标的归一、8 小时等效双边净资费年化 APR 折算、45 分钟内 `FUNDING_TRAP` 逆向资费拦截，以及美股拆合股价格比熔断保护。
3. **极低成本双腿路线（Hyperliquid + Lighter 仅 `9.0 bps` 四腿总成本）**：
   - 利用 Lighter / Lighter RH 的 `0.0 bps` 吃单费配对 Hyperliquid HIP-3（`4.5 bps`）或低费率 CEX，可将开多、开空、平多、平空共 4 腿的交易所手续费压缩至 **`0.04%–0.11%`**，大幅提升美股永续均值回归与正资费套利的净胜率。

### 2. 非托管自托管永续套利机器人（MarsEdge Bot）安全架构

针对不想将交易所 API Key 托管给任何第三方 SaaS 网站的交易员，**[MarsEdge Bot](https://marsedge.vip/automation/)** 提供开箱即用的自托管方案：

- **私有 Ubuntu VPS + Docker 容器化部署**：一行脚本部署在用户自己的云服务器上（推荐东京/新加坡等低延迟节点），资金 100% 留在用户本人交易所与链上账户。
- **WebAuthn 通行密钥（Passkey）与零提现权限隔离**：仅使用关闭提现权限的交易 API Key 与链上授权子密钥（Agent Key），本地加密存储。
- **AI Agent 零信任协同**：通过开源 [`@marsedge/mcp-server`](https://github.com/akgod/marsedge-mcp) 连接本地守护进程，既能让 Claude / Cursor / DeepSeek 自动诊断未开仓原因与模拟 4 腿净收益，又通过 SHA-256 哈希锁定的 `preview` → `apply` 两阶段机制杜绝 AI 越权改参或接触任何密钥。
