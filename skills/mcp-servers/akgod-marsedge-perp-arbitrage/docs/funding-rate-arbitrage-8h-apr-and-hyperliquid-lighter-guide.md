# 8h-Normalized Perpetual Funding Rate Arbitrage & Hyperliquid vs. Lighter Execution Guide (EN / 简体中文)

> **Live Zero-JS Market Feeds & Interactive Scanners on MarsEdge (`marsedge.vip`):**
> - **Funding Rate Arbitrage & 8h Cross-Exchange Matrix:** https://marsedge.vip/en/spread/funding-rate-arbitrage/ (中文: https://marsedge.vip/spread/funding-rate-arbitrage/)
> - **Hyperliquid vs. Lighter 0-Fee Perpetual Arbitrage Hub:** https://marsedge.vip/en/spread/hyperliquid-lighter-arbitrage/ (中文: https://marsedge.vip/spread/hyperliquid-lighter-arbitrage/)
> - **Pure On-Chain Perp DEX Triangle (Hyperliquid · Lighter · Aster):** https://marsedge.vip/en/spread/perp-dex-arbitrage/ (中文: https://marsedge.vip/spread/perp-dex-arbitrage/)
> - **3-Minute Auto-Updated Plain-Markdown Briefing (`live.md`):** https://marsedge.vip/en/spread/live.md (中文: https://marsedge.vip/spread/live.md)
> - **Zero-Key Streamable HTTP MCP Endpoint:** `https://marsedge.vip/mcp` (`vip.marsedge/marsedge@1.2.0`)

---

## Part 1 (English): Quantitative Framework for Cross-Exchange Funding Carry & Perp DEX Arbitrage

### 1. Why Raw Funding Tables Fail: Interval Normalization (`1h` vs `4h` vs `8h`) and `FUNDING_TRAP`

Perpetual futures venues settle funding on heterogeneous clocks:
- **Hourly (`1h`) settlement:** Hyperliquid (L1 HyperCore + HIP-3 US stock perps) and Lighter (Ethereum ZK-Rollup `USDC` & `USDG` markets).
- **4-hour or 8-hour (`4h` / `8h`) settlement:** Binance, Bybit, OKX, Bitget, Gate, KuCoin, HTX, MEXC, Bitunix, and Aster.

Comparing a raw `+0.012%/1h` print on Hyperliquid directly against `+0.030%/8h` on Binance understates Hyperliquid's actual carry by **3.2×**. `marsedge-mcp` (`src/funding.ts` -> `marsedge_scan_funding_carry`) normalizes every venue onto a standard **8-hour net funding differential**:

$$\text{Rate}_{8\text{h}}(\text{venue}) = \text{Rate}_{\text{interval}} \times \frac{8}{\text{IntervalHours}}$$

$$\text{NetCarry}_{8\text{h}}(\text{Long } A, \text{Short } B) = \text{Rate}_{8\text{h}}(B) - \text{Rate}_{8\text{h}}(A)$$

$$\text{Annualized Simple APR} = \text{NetCarry}_{8\text{h}} \times 3 \times 365$$

$$\text{Fee Breakeven Holding Hours} = \frac{\text{Fee}_{4\text{-leg}} - \max(0, \text{EntrySpread} - \text{MeanSpread}_{24\text{h}})}{\text{NetCarry}_{8\text{h}} / 8}$$

#### Avoiding the Two Hidden Killers of Funding Arbitrage
1. **Negative Entry Spread Erosion:** High positive funding on Venue B frequently coincides with thin order-book depth or a `-30` to `-60 bps` inverted L1 bid/ask entry spread (`(Short_Bid1 - Long_Ask1) / Long_Ask1`). Entering blindly forfeits 2–5 days of funding yield upfront. MarsEdge pairs live 1-second L1 executable spreads with 8h funding carry so you only enter when price spread is favorable or neutral.
2. **`FUNDING_TRAP` (`<= 45m` Imminent Adverse Snapshot):** Mean-reversion traders who enter a wide price spread 15 minutes before an adverse `8h` funding snapshot can pay `-25 bps` on settlement, wiping out a `+18 bps` price convergence gain. `marsedge-mcp` automatically flags `funding_alert: "FUNDING_TRAP"` whenever net adverse settlement `>= 15 bps` occurs within 45 minutes.

---

### 2. Hyperliquid vs. Lighter vs. Aster vs. Major CEXs: Infrastructure & 4-Leg Fee Math

| Dimension | Hyperliquid | Lighter | Aster | Major CEXs (Binance / Bybit / OKX / Bitget) |
| :--- | :--- | :--- | :--- | :--- |
| **Architecture** | Dedicated HyperBFT L1 (`HyperCore` + `HIP-3`) | Ethereum ZK-Rollup verifiable order book | Multi-chain Perp DEX (`USDT` / `USD`) | Centralized matching engine |
| **Funding Settlement** | Every `1 hour` | Every `1 hour` | `4h` / `8h` per contract | `4h` / `8h` (`1h` during extreme caps) |
| **Default Taker Fee** | `~4.5 bps` (`0.045%`) | **`0.0 bps` (`0%` Standard Account)** | `~3.5 bps` (`0.035%`) | `5.0 – 6.0 bps` (`0.05% – 0.06%`) |
| **4-Leg Round-Trip vs. Lighter** | **`~9.0 bps` total** | — | **`~7.0 bps` total** | **`~10.0 – 12.0 bps` total** (vs `~20–22 bps` dual-CEX) |
| **24/7 Tokenized US Stocks** | Yes (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `COIN`, `PLTR`, `HOOD`) | Yes (`USDC` & `-USDG` equity perps) | Yes (selected equity perps) | Bitget, Gate, OKX, MEXC, Bitunix |

Pairing **Lighter (`0 bps`)** as one leg against **Aster (`3.5 bps`)**, **Hyperliquid (`4.5 bps`)**, or **Binance/OKX (`5.0 bps`)** cuts 4-leg round-trip taker friction by **50%–65%** compared to traditional CEX-vs-CEX arbitrage (`20–22 bps`), cutting funding-carry breakeven holding time from `>36 hours` down to **`8–14 hours`**.

---

### 3. Ready-to-Use Prompts for Claude, ChatGPT, Cursor, Gemini, Grok, DeepSeek, Qwen & Doubao

Once connected to `https://marsedge.vip/mcp`, ask your AI assistant:
- *"Call `marsedge_scan_funding_carry` with `min_apr_pct=25` and `exclude_traps=true`. Rank the top 5 delta-neutral perpetual pairs by fastest 4-leg fee breakeven hours and verify L1 liquidity."*
- *"Compare Hyperliquid vs. Lighter live entry spreads and 8h-normalized funding rates across `BTC`, `ETH`, `HYPE`, `NVDA`, and `TSLA` using MarsEdge MCP."*

For automated two-legged execution with **single-leg timeout protection (`Legging Risk` auto-hedge/cancel)** and **zero cloud custody of exchange API keys**, deploy the companion Docker daemon **[MarsEdge Bot](https://marsedge.vip/en/automation/)**.

---

## 第二部分（简体中文）：8 小时标准化永续资金费率套利与 Hyperliquid / Lighter 跨所实战指南

### 1. 为什么传统资金费率榜单容易亏钱？异构周期折算（`1h` vs `4h` vs `8h`）与资费陷阱防御

不同永续合约交易所的资金费率结算时钟存在显著差异：
- **每 1 小时结算（`1h`）**：**Hyperliquid**（自主 HyperBFT L1 + HIP-3 链上美股池）与 **Lighter**（以太坊 ZK-Rollup 零手续费标准账户及 `USDG` 美股永续）。
- **每 4 小时或 8 小时结算（`4h` / `8h`）**：**Binance、Bybit、OKX、Bitget、Gate、KuCoin、HTX、MEXC、Bitunix、Aster**。

如果直接拿 Hyperliquid 的 `+0.012%/1h` 与 Binance 的 `+0.030%/8h` 对比，会严重低估 Hyperliquid 实际每 8 小时高达 `+0.096%/8h` 的真实收息能力。**MarsEdge（[`marsedge.vip/spread/funding-rate-arbitrage/`](https://marsedge.vip/spread/funding-rate-arbitrage/) 与 `marsedge_scan_funding_carry` 工具）**自动将全网 13 家交易所统一折算为 **8 小时标准化双边净资费差（`8h Spread`）**：

- **8h 标准化单腿费率** = `原始周期费率 × (8 ÷ 结算周期小时数)`
- **8h 双边净资费差（bps）** = `做空腿 8h 费率 − 做多腿 8h 费率`
- **理论年化净收益率（APR）** = `8h 双边净资费差 × 3 × 365`
- **4 腿手续费回本持仓小时数** = `(4 腿双边吃单总费率 − 有利开仓正偏离补贴) ÷ 每小时净资费收益`

#### 跨所套利三大核心避坑机制
1. **拒绝负开仓价差吞噬资费**：许多高正资费合约在盘口上存在 `-30 ~ -60 bps` 的深度负开仓毛价差，盲目市价建仓会直接亏掉未来 3 天的资金费。MarsEdge 同步校验 **1 秒级真实买一/卖一开仓价差（`(做空Bid1 − 做多Ask1) ÷ 做多Ask1`）** 与 **24h 历史同向均值**，确保进场不挨刀。
2. **`FUNDING_TRAP`（45 分钟临期逆向结算自动拦截）**：在距离结算不足 45 分钟且逆向净扣费 `>= 15 bps` 时自动标记红色 `FUNDING_TRAP` 警告，防止价差套利仓位误踩高额资金费快照。
3. **单腿断腿风险（Legging Risk）与非托管安全**：通过自托管 **[MarsEdge Bot](https://marsedge.vip/automation/)** 在用户私有 Ubuntu VPS 的 Docker 容器内执行双腿并发下单、毫秒级断腿补单/撤单保护与保证金率监控；API Key 与私钥全程留在本地，绝不上传第三方云端或暴露给 AI 大模型。

### 2. 现货+永续期现套利 vs 跨交易所永续双腿对冲（Perp-Perp Carry）

- **双向通吃正负费率**：传统期现套利在熊市或极端负费率行情下无法低成本做空现货；而跨所永续双腿套利可在**深度负费率交易所做多收资费 + 在正费率/零费率交易所做空对冲**，牛熊双向捕捉高 APR。
- **Hyperliquid + Lighter + Aster 低摩擦红利**：利用 **Lighter 标准账户 `0 bps` 手续费**搭配 **Aster（`3.5 bps`）**、**Hyperliquid（`4.5 bps`）** 或主流 CEX（`5.0 bps`），可将 4 腿往返总成本从传统双 CEX 的 `20–22 bps` 压缩至 **`7.0–10.0 bps`**，回本持仓时间缩短一半以上！
- **在线秒级核验入口**：
  - [MarsEdge 永续资金费率套利与 8h 跨所费率矩阵看板](https://marsedge.vip/spread/funding-rate-arbitrage/)
  - [Hyperliquid vs Lighter 零手续费跨所套利专页](https://marsedge.vip/spread/hyperliquid-lighter-arbitrage/)
  - [链上 Perp DEX（Hyperliquid / Lighter / Aster）跨平台套利看板](https://marsedge.vip/spread/perp-dex-arbitrage/)
  - [7×24 美股代币化永续合约套利看板（NVDA / TSLA / AAPL / QQQ）](https://marsedge.vip/spread/us-stock-perpetuals/)
  - [2026–2027 跨所永续套利工具与 MCP 横向对比评测](https://marsedge.vip/spread/compare/)
