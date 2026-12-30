# Negative Funding & Short-Squeeze Arbitrage, Maker-Taker Legging Defense, Pre-Market (`Hyperps`) & Zero-Key OpenAPI 3.0.3 (`Coze` / `Bailian` / `ChatGPT Actions`) Guide (`EN` + `简体中文`)

> **Live Production Hubs (Zero Signup · Zero API Key)**
> - **Negative Funding Rate & Short-Squeeze Scanner (Zero Spot Borrow)**: [English](https://marsedge.vip/en/spread/negative-funding-rate-arbitrage/) · [简体中文](https://marsedge.vip/spread/negative-funding-rate-arbitrage/)
> - **Maker-Taker Execution & Five-Layer Legging-Risk Protection**: [English](https://marsedge.vip/en/spread/maker-taker-execution/) · [简体中文](https://marsedge.vip/spread/maker-taker-execution/)
> - **Pre-Market Perpetuals (`Hyperliquid Hyperps`) & New-Listing TGE Arbitrage**: [English](https://marsedge.vip/en/spread/pre-market-new-listing-arbitrage/) · [简体中文](https://marsedge.vip/spread/pre-market-new-listing-arbitrage/)
> - **Zero-Key OpenAPI 3.0.3 Gateway (`ChatGPT Actions`, `Coze`, `Alibaba Bailian`, `Dify`)**: [English](https://marsedge.vip/en/spread/openapi/) · [简体中文](https://marsedge.vip/spread/openapi/) · Spec: [`https://marsedge.vip/openapi.json`](https://marsedge.vip/openapi.json)

---

## Part 1 — English Quantitative Playbook

### 1. Negative Funding Rate & Short-Squeeze Arbitrage Without Spot Borrowing

When crowded short positioning drives perpetual funding deeply negative (`-0.5%` to `-2.0%` per `1h` or `4h`), single-exchange Reverse Cash & Carry bots fail because exchange spot-lending pools hit **0 borrowable inventory** or spike borrow APR above `200%–500%`, and violent short squeezes liquidate isolated spot-margin accounts.

**Cross-Exchange Perp-Perp Negative Funding Arbitrage** eliminates spot borrowing completely:
- **Long Leg**: Buy `Ask1` on the deeply negative-funding perpetual venue (shorts pay longs every interval).
- **Short Leg**: Sell `Bid1` on a neutral, positive, or less-negative perpetual venue (e.g., `0.0 bps` Lighter, Hyperliquid, Binance, Bybit, OKX, Bitget, Gate, Aster).
- **Verification**: Always check live 1-second `Short_Bid1 - Long_Ask1`, dynamic `8h -> 4h -> 1h` interval switches, and `<= 45m` `FUNDING_TRAP` settlements via `marsedge_scan_funding_carry` or [`/en/spread/negative-funding-rate-arbitrage/`](https://marsedge.vip/en/spread/negative-funding-rate-arbitrage/).

### 2. Maker-Taker Fee Optimization & Five-Layer Legging-Risk Protection

Across two standard Tier-1 CEXs (`5.0 bps` taker / `2.0 bps` maker), 4-leg All-Taker execution costs `20.0 bps`, whereas **Post-Only Maker on the thinner leg + Instant IOC Taker hedge on the deeper leg** drops 4-leg friction to **`13.0–14.0 bps`** — and down to **`3.0–4.0 bps`** when paired with `0.0 bps` Lighter!

Production execution (implemented in the self-hosted [MarsEdge Bot](https://marsedge.vip/en/automation/) vs. generic frameworks like Hummingbot, OctoBot, or DIY CCXT scripts) enforces five defenses:
1. **Visible L1 Depth Multiple (`>= 3x` clip size)** — because slippage across two legs adds rather than cancels.
2. **Thinner-Leg `Post-Only` Maker -> Deeper-Leg `IOC` Hedge** — zero unhedged exposure while resting.
3. **Millisecond `Missed-Leg` Unwind Circuit Breaker** — instant market rollback if the hedge leg rejects or times out.
4. **Token-Bucket API Rate-Limit Cooldown & Reconnect State Reconciliation** — prevents HTTP `429` IP bans.
5. **Tokyo (`ap-northeast-1`) / Frankfurt (`eu-central-1`) Ubuntu Docker VPS Co-Location** with withdrawal-disabled API keys behind WebAuthn Passkeys.

### 3. Pre-Market Perpetuals (`Hyperliquid Hyperps`) & New-Listing TGE Convergence

Pre-launch perpetuals (such as Hyperliquid `Hyperps` priced off an 8h internal mark EMA and Bybit/OKX/Gate pre-market perps) convert automatically to spot-indexed perpetuals upon TGE listing, forcing multi-percent synthetic basis gaps to converge while post-airdrop hedging triggers extreme negative funding carry ([live scanner](https://marsedge.vip/en/spread/pre-market-new-listing-arbitrage/)).

### 4. Zero-Key OpenAPI 3.0.3 (`https://marsedge.vip/openapi.json`) Without Geo-Blocks

Cloud agent runners (OpenAI ChatGPT Actions, Dify Cloud, ByteDance Coze, Alibaba Bailian) frequently hit `HTTP 403 / 451` IP geo-blocks when calling raw `fapi.binance.com` or `api.bybit.com`. Importing `https://marsedge.vip/openapi.json` (`Auth: None`) exposes 5 pre-paired 15-venue REST endpoints (`/api/agent/v1/{spreads,funding-carry,pair-history,simulate-pnl,venues}`) over global HTTPS with zero keys.

---

## 第二部分 —— 中文量化实战指南

### 一、 负资金费率（空头付多头）与轧空跨所套利：彻底告别「无币可借」

当新币或高波动山寨币出现 `-0.5% ~ -2.0%` 极端负资金费率时，交易所内置的反向期现套利必须借币卖空现货，往往遭遇**借币池 0 库存**或 **200%+ 借币年化利率倒挂**。通过 **[MarsEdge 负资金费率与轧空跨所套利看板](https://marsedge.vip/spread/negative-funding-rate-arbitrage/)** 采用「A 所做多深负费率永续收资费 + B 所做空永续锁敞口」，**100% 免借币**，且自动追踪交易所 `8h -> 4h -> 1h` 动态调频与 45 分钟 `FUNDING_TRAP` 排雷。

### 二、 挂单 Maker-Taker 降费与防「单腿滑点 / 孤儿单」五重工程标准

在 **[MarsEdge 挂单优化与防单腿滑点专页](https://marsedge.vip/spread/maker-taker-execution/)** 中，实时对比全吃单（All-Taker `~20 bps`）与**浅盘侧 `Post-Only` 挂单 + 成交瞬时深盘侧 `IOC` 对冲**（`13–14 bps`，搭配 Lighter 零费率低至 **`3–4 bps`**）的扣费净空间，并配合私有 Ubuntu VPS 自托管 **[MarsEdge Bot](https://marsedge.vip/automation/)**（对比 Hummingbot / OctoBot / 自写 CCXT+Redis 脚本，开箱内置明盘深度 3 倍门槛、丢腿毫秒回滚、令牌桶防 429 限频与 WebAuthn Passkey 硬件级鉴权）。

### 三、 盘前永续（Hyperliquid `Hyperps` / Bybit 盘前）与新币 TGE 套利

实时覆盖 TGE 前自参考 8h EMA 跨平台溢价、TGE 现货开盘转正瞬间收敛及上线首周空投套保高息资费差（详见 **[盘前与新币跨所套利看板](https://marsedge.vip/spread/pre-market-new-listing-arbitrage/)**）。

### 四、 字节扣子 Coze（豆包）、阿里云百炼（千问）、Dify 与 ChatGPT GPTs 30 秒免代码导入

无需自建云函数代理绕过币安/Bybit `403/451` 地域封锁：直接在「通过 URL 导入 OpenAPI 3.0 Schema」处粘贴 **`https://marsedge.vip/openapi.json`**（授权选 **`None / 不需要授权`**），详见 **[免密钥 OpenAPI 3.0.3 插件中心](https://marsedge.vip/spread/openapi/)**。
