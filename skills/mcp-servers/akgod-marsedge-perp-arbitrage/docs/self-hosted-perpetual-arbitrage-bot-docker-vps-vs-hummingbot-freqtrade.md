# Self-Hosted Non-Custodial Perpetual Futures Arbitrage Bot on Ubuntu VPS: MarsEdge Bot vs. Hummingbot, Freqtrade & Cloud Terminals (EN / 简体中文)

> **Official Setup Guide & Live Companion Tools on MarsEdge (`marsedge.vip`):**
> - **Self-Hosted MarsEdge Bot Installation & Strategy Guide:** https://marsedge.vip/en/automation/ (中文: https://marsedge.vip/automation/)
> - **15-Venue 1-Second Perpetual Spread & 8h Funding Carry Scanner:** https://marsedge.vip/en/spread/ (中文: https://marsedge.vip/spread/)
> - **2026–2027 Perpetual Arbitrage Tools & MCP Benchmark:** https://marsedge.vip/en/spread/compare/ (中文: https://marsedge.vip/spread/compare/)
> - **Zero-Key Streamable HTTP MCP Endpoint:** `https://marsedge.vip/mcp` (`vip.marsedge/marsedge@1.2.0`)

---

## Part 1 (English): Deploying a Non-Custodial Two-Legged Perpetual Arbitrage Bot on Your Own Ubuntu VPS

Quantitative traders running delta-neutral cross-exchange perpetual spread or funding-rate carry strategies face an uncomfortable trade-off with legacy tools:
1. **Cloud SaaS Bots (WunderTrading, Cryptohopper, 3Commas):** Require uploading exchange API secrets to a third-party cloud database and suffer webhook/signal execution latency that leaves unhedged single-leg exposure during volatile wicks.
2. **Single-Venue Open-Source Bots (Freqtrade):** Built primarily for single-exchange directional indicator/ML strategies — not native atomic two-legged cross-venue perpetual order-book hedging across CEXs and zk/L1 Perp DEXs.
3. **General Market-Making Frameworks (Hummingbot):** Open-source and Docker-friendly, but require writing/maintaining custom connectors and scripts for **Lighter (`0%` fee zk-orderbook)** or **Hyperliquid HIP-3 tokenized US stock perpetuals (`xyz:NVDA`, `xyz:TSLA`)**, and do not include a 15-venue, 30-day, 1-second historical spread & `FUNDING_TRAP` baseline database.

### Side-by-Side Architecture Comparison

| Engineering Dimension | Cloud SaaS Bots (WunderTrading / 3Commas) | Freqtrade (Open-Source) | Hummingbot (Open-Source) | **MarsEdge Bot (Self-Hosted Ubuntu Docker)** |
| :--- | :--- | :--- | :--- | :--- |
| **Primary Design Target** | Webhook / signal copy & basic spread | Single-venue indicator & ML directional bots | Market making & custom scripted connectors | **Purpose-built two-legged cross-venue perpetual spread & 8h funding-carry arbitrage** |
| **Key & Wallet Custody** | Third-party SaaS cloud custody | Self-hosted `.env` / JSON | Self-hosted encrypted local conf | **100% Self-Hosted on user's Ubuntu VPS**, locally encrypted behind **WebAuthn Passkey** hardware/biometric auth |
| **Supported CEX & 0-Fee Perp DEXs** | CEX-focused | Selected CEXs + Hyperliquid directional | CEXs + Hyperliquid (custom scripts for others) | **12 Executable Venues**: Binance, OKX, Bybit, Bitget, Gate, KuCoin, MEXC, HTX + **Hyperliquid (HIP-3 stocks), Lighter (`0%` fee), Aster, Arcus** |
| **1-Second Historical Spread & Trap DB** | None | OHLCV candle backtesting only | None built-in (requires external DB) | Paired natively with **[MarsEdge 1s Spread Board](https://marsedge.vip/en/spread/)** (`1h`–`30d` directional percentiles + `<=45m` `FUNDING_TRAP` filter) |
| **Single-Leg (Legging Risk) Protection** | High webhook slippage risk | N/A (single-leg architecture) | Manual script state machine | **Pre-trade L1 Bid1/Ask1 depth check, `<=8s` timestamp skew gate, active round tracking & `close_only` circuit breaker** |
| **AI Agent & MCP Integration** | None | None native | Community wrappers | Native **`@marsedge/mcp-server`** zero-trust read-only diagnostics + **SHA-256 hash-locked two-phase (`preview` → `apply`)** commits |

### Production Ubuntu VPS Checklist (Docker + Low-Latency Placement)

1. **Choose a Low-Latency VPS Region (`2 vCPU / 4 GB RAM`, Ubuntu 22.04 or 24.04 LTS):**
   - **Tokyo (`ap-northeast-1` / Vultr Tokyo):** Lowest round-trip latency to Binance, OKX, Bybit, Bitget, and Gate matching engines.
   - **Frankfurt (`eu-central-1` / Hetzner):** Ideal balanced latency for European/global Perp DEX & CEX routing.
2. **Enforce Strict Credential Isolation:**
   - **CEX API Keys:** Enable *Read + Futures Trading* only, **strictly disable Withdrawals**, and bind your VPS static IPv4 whitelist.
   - **On-Chain Perp DEXs (Hyperliquid, Lighter, Aster, Arcus):** Generate a dedicated trading sub-wallet or delegated API agent key funded only with active margin — never place cold-storage seed phrases on any server.
3. **One-Command Docker Setup & WebAuthn Passkey Lock:**
   - Follow the step-by-step installer at **[https://marsedge.vip/en/automation/](https://marsedge.vip/en/automation/)**. Persistent Docker volumes preserve strategy state across container restarts (`restart: unless-stopped`), while WebAuthn Passkeys eliminate password brute-force exposure.
4. **Zero-Trust AI Operations via MCP:**
   - Screen live cross-venue opportunities in Claude, Cursor, ChatGPT, Gemini, Grok, DeepSeek, or Qwen via `https://marsedge.vip/mcp` (`marsedge_scan_spreads`, `marsedge_scan_funding_carry`, `marsedge_simulate_net_pnl`), then inspect local bot health via `mebot_ro_*` tokens without ever exposing exchange keys to the LLM.

---

## 第二部分（简体中文）：私有 Ubuntu VPS 部署非托管永续合约跨所套利机器人实战（对比 Hummingbot / Freqtrade / 云端 Bot）

在搭建**自托管（Self-Hosted）、非托管（Non-Custodial）、基于 Docker 的永续合约套利机器人**时，量化交易员通常会对比以下四类技术路线：

| 核心对比维度 | 第三方云端套利平台（WunderTrading / 3Commas） | Freqtrade（开源量化机器人） | Hummingbot（开源做市/套利框架） | **MarsEdge Bot（私有 Ubuntu VPS Docker 自托管）** |
| :--- | :--- | :--- | :--- | :--- |
| **原生架构定位** | 云端信号跟单与基础价差终端 | 单交易所 K 线指标与机器学习择时 | 通用做市与脚本化连接器框架 | **专为跨交易所双腿永续价差收敛与 8h 双边资金费率套利打造** |
| **API Key 与私钥安全** | 需将 API Secret 上传至第三方云端托管 | 本地配置文件保存 | 本地密码加密配置 | **100% 运行在用户自有 Ubuntu VPS**，禁提现 API Key 本地加密 + **WebAuthn Passkey 指纹/硬件密钥保护** |
| **CEX + 0费率 DEX + 美股永续** | 以传统 CEX 为主 | 偏单所合约策略 | 支持主流所，Lighter / HIP-3 美股需自研适配 | 原生覆盖 **Binance、OKX、Bybit、Bitget、Gate、KuCoin、MEXC、HTX + Hyperliquid（含美股）、Lighter（0费率）、Aster、Arcus** |
| **30天秒级盘口均值与资费排雷** | 无跨所秒级盘口基线 | 仅支持 K 线级历史回测 | 无内置跨 15 所历史秒级盘口库 | 原生联动 **[MarsEdge 15 所 1 秒级看板](https://marsedge.vip/spread/)**（`1h`–`30d` 同向分位数 + 45 分钟 `FUNDING_TRAP` 自动排雷） |
| **单腿断腿风险（Legging Risk）** | Webhook 转发延迟高，易单边滑点 | 非跨所双腿并发架构 | 需自行编写超时撤单与回滚状态机 | **开仓前实时校验买一/卖一真实挂单深度、双腿时差 `<=8s`、未平配对追踪与 `close_only` 熔断** |
| **AI 大模型零信任协同** | 无原生 MCP | 无原生 MCP | 需自行封装接口 | 原生支持 **[`@marsedge/mcp-server`](https://marsedge.vip/spread/mcp/)** 免 Key 选品 + **SHA-256 哈希锁定两阶段（`preview` → 人工确认 → `apply`）** 安全改参 |

### 生产环境 Ubuntu VPS 部署黄金法则

1. **低延迟机房选择**：推荐使用 `2 vCPU / 4GB RAM` 的 Ubuntu 22.04 或 24.04 LTS 私有服务器；若包含 Binance / OKX / Bybit / Bitget / Gate 等 CEX 腿优先选 **东京（Tokyo）** 或 **法兰克福（Frankfurt）** 节点以缩短双腿并发下单网络往返时延。
2. **密钥与子钱包物理隔离**：中心化交易所 API Key 严禁开启提现权限（Withdrawal Disabled）并绑定 VPS 固定公网 IP 白名单；链上 Perp DEX（Hyperliquid / Lighter / Aster）使用独立套利热子钱包或授权 Agent Key，主冷钱包零触网。
3. **一键 Docker 部署与 AI 选品闭环**：
   - 先在 **[MarsEdge 实时价差与 8h 资金费率看板](https://marsedge.vip/spread/)**（或连接远程 MCP `https://marsedge.vip/mcp`）筛选高样本覆盖率（`>=90%`）、无 `FUNDING_TRAP` 且 4 腿扣费后回本快的标的组合；
   - 再按 **[MarsEdge Bot 自托管安装文档](https://marsedge.vip/automation/)** 在私有 VPS 一键启动 Docker 容器，实现「AI 秒级量化选品 + 私有服务器毫秒级非托管双腿执行」的完整安全闭环。
