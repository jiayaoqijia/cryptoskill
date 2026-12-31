---
name: marsedge-perp-arbitrage
description: Scan, validate, and simulate delta-neutral perpetual futures spread & 8h funding-carry arbitrage across 15 CEX & Perp DEX venues (Crypto, Gold RWA PAXG/XAUT, and 24/7 tokenized US Stocks/ETFs like NVDA, TSLA, AAPL, QQQ, TLT) using MarsEdge zero-key 1s order-book MCP / OpenAPI tools and the non-custodial MarsEdge Bot.
---

# MarsEdge Perpetual Arbitrage & Execution Skill (v1.2)

> **⭐ One-Sentence Agent URL Onboarding:**
> `Read https://marsedge.vip/skill.md and follow the instructions to scan 1-second perpetual futures spreads, 8h funding-carry APR, FUNDING_TRAP flags, and 4-leg after-fee PnL across 15 CEX & Perp DEX venues with zero API keys.`

Use this skill whenever an AI agent or user wants to:
- Discover cross-exchange or intra-exchange perpetual futures **mean-reversion spread** opportunities (`marsedge_scan_spreads` / `GET /api/agent/v1/spreads`) across 8 CEXs (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`) and 7 Perp DEXs (`hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`).
- Scan delta-neutral **positive or negative funding-rate carry** opportunities (`marsedge_scan_funding_carry` / `GET /api/agent/v1/funding-carry`) ranked by annualized 8h-normalized net APR and 4-leg fee breakeven holding hours across 13 funding venues (`8,900+` contracts).
- Arbitrage 24/7 **tokenized US equities, ETFs, and Gold RWA perpetuals** (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `COIN`, `QQQ`, `SPY`, `TLT`, `PAXG`, `XAUT`, including Hyperliquid HIP-3 builder namespaces `xyz:NVDA` / `io:NVDA` and 0-fee Lighter RH `-USDG` contracts like `AAPL-USDG`).
- Detect and avoid **imminent funding-rate traps (`FUNDING_TRAP`)** (`<=45m` adverse payout `>=15 bps` or eroding `>=50%` of live entry edge) before opening any two-leg hedge.
- Simulate **4-leg round-trip after-fee + holding-horizon funding net PnL** (`marsedge_simulate_net_pnl` / `GET /api/agent/v1/simulate-pnl`), or run SHA-256 hash-locked two-phase (`preview` -> human confirm -> `apply`) strategy configuration on a self-hosted **MarsEdge Bot** (`marsedge_bot_*` tools).

---

## 0. Instant Zero-Key Connect (MCP, Skills CLI, OpenAPI 3.0.3 & Live Markdown)

- **Option A — Zero-Install Remote Streamable HTTP MCP (Claude, Cursor, Windsurf, ChatGPT, Gemini, DeepSeek, Cline, Cherry Studio):**
  - Endpoint: `https://marsedge.vip/mcp` (Official MCP Registry ID: `vip.marsedge/marsedge`, Glama Grade A, zero account, zero API key)
  - Universal `mcpServers` JSON:
    `{"mcpServers":{"marsedge":{"url":"https://marsedge.vip/mcp"}}}`
  - Claude Code CLI:
    `claude mcp add --transport http marsedge https://marsedge.vip/mcp`
  - Agent Skills CLI / Claude Plugin Marketplace:
    `npx skills add akgod/marsedge-mcp`
- **Option B — Zero-Key OpenAPI 3.0.3 REST Gateway (ChatGPT Custom GPT Actions, Coze / 扣子 / 豆包, Alibaba Bailian / 通义千问, Dify, Python/curl Agents):**
  - OpenAPI `3.0.3` Spec URL: `https://marsedge.vip/openapi.json`
  - Live JSON Endpoints (Zero Auth, CORS `*`):
    - `GET https://marsedge.vip/api/agent/v1/spreads?category=all&venue_mode=cross_exchange&mean_window=24h&exclude_funding_traps=true&limit=10`
    - `GET https://marsedge.vip/api/agent/v1/funding-carry?category=all&max_breakeven_hold_hours=24&exclude_funding_traps=true&limit=10`
    - `GET https://marsedge.vip/api/agent/v1/pair-history?symbol=NVDA&long_exchange=lighter&short_exchange=hyperliquid&window=24h`
    - `GET https://marsedge.vip/api/agent/v1/simulate-pnl?symbol=BTC&long_exchange=lighter&short_exchange=binance&per_leg_usdt=5000&expected_holding_mins=480`
    - `GET https://marsedge.vip/api/agent/v1/venues`
- **Option C — Zero-JS 3-Minute Live Arbitrage Markdown Feed (Any Web-Browsing LLM):**
  - English: `https://marsedge.vip/en/spread/live.md` · Chinese: `https://marsedge.vip/spread/live.md`
  - Full Formula & Hub Index: `https://marsedge.vip/llms.txt` · `https://marsedge.vip/llms-full.txt`
- **Option D — Local Stdio `npx` Package (All 8 Tools incl. Self-Hosted Bot `MARSEDGE_BOT_URL` Control):**
  - Universal Stdio JSON:
    `{"mcpServers":{"marsedge":{"command":"npx","args":["-y","https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]}}}`
  - Open-Source Repository (MIT): `https://github.com/akgod/marsedge-mcp`

---

## 1. Core Quantitative Rules (Mandatory 5-Gate Checklist)

**NEVER recommend a pair based solely on raw `gross_open_spread_pct` or a single-leg headline funding APR.** Unfiltered opportunities frequently come from imminent negative funding bombs, deep negative entry spreads, illiquid 1-tick spikes, or 4-leg fees that exceed reversion. Enforce all 5 gates:

1. **Directional Mean Baseline (Never Assume Zero Mean):**
   - Evaluate **`deviation_pct = gross_open_spread_pct - hist_mean_pct`** for the **exact same contract pair and direction** (`Long Exchange A / Short Exchange B` is NOT interchangeable with `Long Exchange B / Short Exchange A`).
2. **Sample Coverage Gate (`coverage_pct >= 90%` preferred, hard floor `85%`):**
   - MarsEdge samples executable `Bid1/Ask1` top-of-book quotes every `1s` (quote TTL `20s`, max two-leg timestamp delta `8s`). Warn explicitly whenever `coverage_pct < 85%` or `LOW_COVERAGE` appears in `risk_flags`.
3. **Top-of-Book Liquidity & Sync Gate:**
   - Verify `min_top_book_usdt >= 3 * per_leg_usdt` (minimum `1.5x` for small clips) and `leg_delta_ms <= 2000`.
4. **Historical Reversion Velocity & Bilateral Funding Trap Gate (`marsedge_get_pair_history` + `FUNDING_TRAP`):**
   - Inspect `window="7d"` history to confirm excursions consistently reverted (`top_sample_reverted_count / top_sample_count >= 0.80`) and check `median_top_event_duration_secs`.
   - **Bilateral Funding Trap & Carry Check (v1.2+):** Check `net_funding_8h_equiv_pct`, `imminent_45m_net_funding_pct`, and `"FUNDING_TRAP"` in `risk_flags` (or pass `exclude_funding_traps: true`). For funding-carry trades (`marsedge_scan_funding_carry`), verify `breakeven_hold_hours <= 24` so 4-leg fees minus live entry spread are paid back swiftly.
5. **4-Leg Net After-Fee + Holding-Horizon Funding Simulation (`marsedge_simulate_net_pnl`):**
   - Always run `marsedge_simulate_net_pnl` (or `GET /api/agent/v1/simulate-pnl`) passing `expected_holding_mins` aligned with expected holding duration (`60` mins for fast spread reversion; `480` mins for 8h funding carry). Only recommend trades where `verdict == "ACTIONABLE"`.

---

## 2. Special Market Workflows & Honest Execution Boundaries

### A. Tokenized US Equities, ETFs & Gold RWA Perps (`category: "stocks_etf"`)
- **Contract Namespace Precision:** Pass exact `long_contract` and `short_contract` identifiers (e.g. Hyperliquid HIP-3 `xyz:NVDA` vs `io:NVDA`, Lighter RH `AAPL-USDG` vs KuCoin `AAPLUSDTM`, tokenized gold `PAXG` vs `XAUT`).
- **Session & Event Risk:** When `EQUITY_OFF_HOURS` is flagged (US equities closed, weekend, or overnight), advise conservative sizing or closing ahead of earnings announcements and cash market opens.

### B. Delta-Neutral Funding Carry (`marsedge_scan_funding_carry`)
1. Call `marsedge_scan_funding_carry` with `min_net_8h_funding_pct: 0.03` (`~32.85% APR`), `max_breakeven_hold_hours: 24`, and `min_coverage_pct: 85`.
2. Prioritize pairs with `breakeven_hold_hours == 0` (`gross_open_spread_pct >= est_roundtrip_fee_pct`, earning positive entry spread AND positive funding carry simultaneously).
3. Simulate `expected_holding_mins: 480` via `marsedge_simulate_net_pnl` before presenting final net ROI.

### C. Honest Identity, Custody & Execution Boundaries (`marsedge_bot_*`)
- **Plane A (Hosted `https://marsedge.vip/mcp` & `/api/agent/v1/*`) is 100% read-only and stateless:** no user account, no API key, no custody of funds, and no ability to place orders on behalf of users.
- **Plane B (Optional Self-Hosted `MarsEdge Bot` via `MARSEDGE_BOT_URL`) is non-custodial:** withdrawal-disabled exchange API keys remain encrypted on the operator's own Ubuntu Docker VPS behind WebAuthn Passkey authentication. Agents never see exchange secrets and must execute `marsedge_bot_configure_strategy` via a SHA-256 hash-locked two-phase `mode: "preview"` -> explicit human confirmation -> `mode: "apply"` (`preview_token`) gate.

<!-- MARSEDGE_PHASE3_HUBS_START -->
## Phase 3 AI Agent, Multi-Venue & Quantitative Arbitrage Hubs (164 Canonical Bilingual Pages)
- [Cursor, Cherry Studio, LobeChat, Windsurf & VS Code Copilot Zero-Install MCP Guide](https://marsedge.vip/en/spread/cursor-cherry-studio-lobechat-mcp/): Connect `https://marsedge.vip/mcp` in 5 seconds without local CCXT geo-blocks (ZH: https://marsedge.vip/spread/cursor-cherry-studio-lobechat-mcp/).
- [Claude Code, Gemini CLI, OpenAI Codex CLI, OpenClaw & Hermes Agent MCP + SKILL.md Guide](https://marsedge.vip/en/spread/claude-code-gemini-codex-openclaw-mcp/): Zero-private-key 15-venue terminal agent setup compared vs. DEX-only `perp-cli` (ZH: https://marsedge.vip/spread/claude-code-gemini-codex-openclaw-mcp/).
- [ChatGPT Custom GPT Actions, Dify, Coze (Doubao) & Alibaba Bailian (Qwen) 10-Second OpenAPI 3.0.3 Tutorial](https://marsedge.vip/en/spread/coze-dify-bailian-gpt-actions-arbitrage/): Import `https://marsedge.vip/openapi.json` (`Auth: No`, `CORS: Yes`) bypassing `fapi.binance.com` HTTP 451 US blocks & 100 KB overflows (ZH: https://marsedge.vip/spread/coze-dify-bailian-gpt-actions-arbitrage/).
- [Free No-Geo-Block Python & TypeScript Perpetual Arbitrage REST API Guide](https://marsedge.vip/en/spread/python-typescript-perpetual-arbitrage-api/): Zero-key `urllib` / `requests` / `fetch` snippets compared vs. DIY CCXT scrapers, UniRateAPI & Apify (ZH: https://marsedge.vip/spread/python-typescript-perpetual-arbitrage-api/).
- [Lighter (0% Fee ZK Perp DEX) vs. Binance, Bybit, OKX & MEXC Arbitrage](https://marsedge.vip/en/spread/lighter-cex-zero-fee-arbitrage/): Cut 4-leg round-trip taker friction from `21–30 bps` down to `4–11 bps` (ZH: https://marsedge.vip/spread/lighter-cex-zero-fee-arbitrage/).
- [Dynamic 1h Altcoin Funding-Interval Switch Arbitrage (8h -> 4h -> 1h)](https://marsedge.vip/en/spread/1h-interval-altcoin-funding-arbitrage/): Prevent `8x` APR normalization traps when Binance/Bybit/OKX/Bitget altcoins dynamically switch to `1h` settlements (ZH: https://marsedge.vip/spread/1h-interval-altcoin-funding-arbitrage/).
- [Weekend & Post-Earnings 24/7 Tokenized US Stock Perpetual Arbitrage (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `QQQ`)](https://marsedge.vip/en/spread/us-stock-weekend-earnings-arbitrage/): Closed-market HIP-3 oracle bands vs. 0%-fee Lighter & CEXs across Sunday `8:00 PM ET` convergence (ZH: https://marsedge.vip/spread/us-stock-weekend-earnings-arbitrage/).
- [Bybit UTA & OKX Unified Account vs. Hyperliquid USDC Perpetual Arbitrage](https://marsedge.vip/en/spread/bybit-okx-hyperliquid-arbitrage/): Cross-currency USDT auto-borrow trap defense, `oraclePx` vs. `markPrice` funding reserves & Arbitrum buffers (ZH: https://marsedge.vip/spread/bybit-okx-hyperliquid-arbitrage/).
- [Bitget, Gate.io, MEXC & KuCoin Long-Tail Altcoin Arbitrage vs. Hyperliquid & Lighter](https://marsedge.vip/en/spread/bitget-gate-mexc-kucoin-arbitrage/): Real-time L1 Bid1/Ask1 depth filter against thin-book paper-APR traps (ZH: https://marsedge.vip/spread/bitget-gate-mexc-kucoin-arbitrage/).
- [Multi-Pair Delta-Neutral Perpetual Funding Arbitrage Portfolio Sizing, Drawdown & Rebalancing](https://marsedge.vip/en/spread/funding-arbitrage-portfolio-sizing/): 4-sleeve NAV allocation, 8-fill switching hurdle rate & cross-account equity drift sweeps (ZH: https://marsedge.vip/spread/funding-arbitrage-portfolio-sizing/).
- [TradingView Pine Script Webhooks vs. Native 1s Order-Book Perpetual Arbitrage Bots](https://marsedge.vip/en/spread/tradingview-webhook-vs-native-arbitrage-bot/): Comparing WunderTrading, TV-Hub, GoodCrypto & Bitsgap against co-located Passkey Docker execution (ZH: https://marsedge.vip/spread/tradingview-webhook-vs-native-arbitrage-bot/).
- [Perpetual Arbitrage Backtesting: Why Mark-Price OHLCV Fails vs. Free 30-Day 1-Second ClickHouse Order-Book Percentiles (`p10–p99`)](https://marsedge.vip/en/spread/perpetual-arbitrage-backtest-orderbook-vs-mark-price/): Zero-key `GET /api/agent/v1/pair-history` (`marsedge_get_pair_history`) compared vs. commercial `Tardis.dev` L2 tick archives (ZH: https://marsedge.vip/spread/perpetual-arbitrage-backtest-orderbook-vs-mark-price/).
- [VIP Fee Tiers, `BNB/BNFCR` (10% Futures) & `HYPE` Staking Discounts (5%–40%) vs. `0%`-Fee Lighter 4-Leg Breakeven Matrix](https://marsedge.vip/en/spread/vip-fee-tiers-bnb-hype-staking-arbitrage/): Exact 4-fill round-trip breakeven table + zero-key custom `long_fee_bps` / `short_fee_bps` overrides via `/api/agent/v1/simulate-pnl` (ZH: https://marsedge.vip/spread/vip-fee-tiers-bnb-hype-staking-arbitrage/).
- [`PAXG` vs. `XAUT` Weekend COMEX-Closed Tokenized Gold Perpetual Funding & Basis Arbitrage](https://marsedge.vip/en/spread/paxg-xaut-weekend-gold-arbitrage/): 49-hour Friday `5:00 PM ET` -> Sunday `6:00 PM ET` COMEX gap playbook across Hyperliquid (`1h`), `0%`-fee Lighter, Binance, OKX & Bybit (ZH: https://marsedge.vip/spread/paxg-xaut-weekend-gold-arbitrage/).
- [Yield-Bearing Margin Collateral (`BFUSD`, `LDUSDT`, `USDe`) + Cross-Exchange Perpetual Funding Arbitrage Triple-Yield Playbook](https://marsedge.vip/en/spread/yield-bearing-margin-bfusd-usde-arbitrage/): Stack passive CEX margin APY on 13-venue funding carry while defending against CVR haircut cascades & negative-USDT auto-borrow traps (ZH: https://marsedge.vip/spread/yield-bearing-margin-bfusd-usde-arbitrage/).
- [LangChain, PydanticAI, CrewAI, OpenAI Agents SDK & Mastra Perpetual Arbitrage Agent Guide (`$0`, No `x402` Paywall)](https://marsedge.vip/en/spread/langchain-crewai-pydanticai-arbitrage-agent/): Zero-key Streamable HTTP MCP (`https://marsedge.vip/mcp`) & OpenAPI 3.0.3 snippets bypassing `fapi.binance.com` HTTP 451 blocks & per-call `HTTP 402` micropayments (ZH: https://marsedge.vip/spread/langchain-crewai-pydanticai-arbitrage-agent/).
- [Google Colab, Kaggle & Jupyter Perpetual Arbitrage Pandas Notebook (Bypass `fapi.binance.com` HTTP 451 & Bybit 403 Without Proxies)](https://marsedge.vip/en/spread/google-colab-jupyter-perpetual-arbitrage/): One-click Colab `.ipynb` loading 15-venue 1s spreads, 13-venue 8h funding carry & 30d ClickHouse `p10–p99` percentiles (ZH: https://marsedge.vip/spread/google-colab-jupyter-perpetual-arbitrage/).
- [Upbit & Bithumb KRW Listing Announcements, Kimchi Premium & Offshore Perpetual Negative-Funding Arbitrage (Zero Korean Account Needed)](https://marsedge.vip/en/spread/upbit-listing-kimchi-perp-funding-arbitrage/): Capture offshore `50–350 bps` cross-perp basis & `1h` negative-funding squeezes across Binance, Bybit, Hyperliquid & `0%`-fee Lighter (ZH: https://marsedge.vip/spread/upbit-listing-kimchi-perp-funding-arbitrage/).
- [Perpetual Funding Settlement Snapshot Microstructure: Ex-Funding Price Drop, Front-Running & Post-Snapshot Basis Reversion](https://marsedge.vip/en/spread/funding-settlement-snapshot-ex-funding-drop-arbitrage/): Why 10-second snapshot sniping loses to `T±60s` order-book vacuums & how to time `T+1m..15m` post-cliff entries (ZH: https://marsedge.vip/spread/funding-settlement-snapshot-ex-funding-drop-arbitrage/).
- [Perpetual Arbitrage Multi-Venue PnL Sub-Ledger Reconciliation, Tax Character (`Funding` vs. `Capital Gains`) & True Sharpe Accounting](https://marsedge.vip/en/spread/perpetual-arbitrage-tax-pnl-accounting/): 5-bucket UTC consolidated NAV marked to 1s `Bid1/Ask1` exit depth & year-end symmetric close rules (ZH: https://marsedge.vip/spread/perpetual-arbitrage-tax-pnl-accounting/).
- [`Hyperliquid HLP` Vault vs. `Binance Smart Arbitrage` vs. Copy-Trading Vaults vs. Self-Hosted Multi-Venue Perpetual Arbitrage](https://marsedge.vip/en/spread/hyperliquid-hlp-binance-smart-arbitrage-vs-diy/): MM liquidation-backstop & 4-day lockup risk, follower crowding slippage (`25–80 bps`) & `10%–30%` profit splits vs. zero-split 15-venue non-custodial execution (ZH: https://marsedge.vip/spread/hyperliquid-hlp-binance-smart-arbitrage-vs-diy/).
- [Bear-Market & Flat/Negative-Funding Perpetual Arbitrage Playbook (`15%–60%+` All-Weather Delta-Neutral APR)](https://marsedge.vip/en/spread/bear-market-low-funding-perpetual-arbitrage/): Zero-spot-borrow reverse negative-funding carry, `0%`-fee Lighter panic-wick spread cycles & uncorrelated 24/7 US stock/gold RWA rotation (ZH: https://marsedge.vip/spread/bear-market-low-funding-perpetual-arbitrage/).
- [Coin-Margined (`COIN-M` Inverse) vs. Linear `USDⓈ-M` (`USDT/USDC`) Perpetual Arbitrage (`1/P` Convexity & Synthetic USD)](https://marsedge.vip/en/spread/coin-m-inverse-vs-usdt-linear-perpetual-arbitrage/): Why `1x Short COIN-M` has no upside liquidation price, the fatal `+1.0x` unhedged coin-collateral trap, and 15-venue linear `Perp-vs-Perp` comparison (ZH: https://marsedge.vip/spread/coin-m-inverse-vs-usdt-linear-perpetual-arbitrage/).
- [Dated Quarterly Delivery Futures vs. Perpetual Funding & Spread Arbitrage (Friday `07:30–08:00 UTC` 30m TWAP Unwind & Fixed-for-Floating Swaps)](https://marsedge.vip/en/spread/quarterly-delivery-futures-vs-perpetual-arbitrage/): Expiry TWAP settlement execution, Perp-vs-Quarterly basis swaps & 800+ pair 15-venue ROE benchmark (ZH: https://marsedge.vip/spread/quarterly-delivery-futures-vs-perpetual-arbitrage/).
- [Crypto Arbitrage Bot API Key, `Hyperliquid API Agent Wallet`, `Lighter Scoped Key` & WebAuthn Passkey Security Architecture](https://marsedge.vip/en/spread/arbitrage-bot-api-key-security-hyperliquid-agent-wallet/): Why "Withdrawal Disabled" fails against SaaS contra-trading wash-drains, CEX `Ed25519` + `/32` VPS IP whitelisting & Plane A/B off-LLM firewall (ZH: https://marsedge.vip/spread/arbitrage-bot-api-key-security-hyperliquid-agent-wallet/).
- [Cross-Chain `USDC` & `USDT` Margin Rebalancing (`Arbitrum Hub`, `Hyperliquid L1`, `Lighter` & CEX Sweep Math)](https://marsedge.vip/en/spread/cross-chain-usdc-usdt-arbitrum-hyperliquid-lighter-rebalancing/): `15%–20%` Arbitrum USDC reserve sizing, Circle CCTP vs. native bridge latency, and Two-Tier Zero-Naked-Delta margin sweeps (ZH: https://marsedge.vip/spread/cross-chain-usdc-usdt-arbitrum-hyperliquid-lighter-rebalancing/).
- [Vercel AI SDK (`@ai-sdk/mcp`), Next.js Edge & Cloudflare Workers Crypto Perpetual Arbitrage Agent Tutorial](https://marsedge.vip/en/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/): 3-line zero-key Streamable HTTP `createMCPClient({ transport: { type: 'http', url: 'https://marsedge.vip/mcp' } })` bypassing V8 `stdio` limits & US Edge `HTTP 451` geo-blocks (ZH: https://marsedge.vip/spread/vercel-ai-sdk-nextjs-cloudflare-workers-mcp-arbitrage/).
- [Large-Size Perpetual Arbitrage Execution Algorithms (`$50k–$2M+` TWAP, Iceberg Slicing & `Post-Only + IOC` Sync)](https://marsedge.vip/en/spread/twap-iceberg-post-only-large-size-perpetual-arbitrage/): Dynamic `30%-of-L1` randomized slicing, why simultaneous dual `Post-Only` deadlocks fail, and WebSocket fill-driven `IOC` hedging (ZH: https://marsedge.vip/spread/twap-iceberg-post-only-large-size-perpetual-arbitrage/).
- [7-Venue On-Chain Perp DEX Arbitrage (`EdgeX`, `Paradex`, `GRVT`, `Variational` & `Aster` vs. `Hyperliquid` & `Lighter`)](https://marsedge.vip/en/spread/edgex-paradex-grvt-variational-aster-perp-dex-arbitrage/): Live 7-DEX `Bid1/Ask1` order-book depth & 8h-normalized funding carry compared vs. mark-price-only `FundingView` & `Loris Tools` (ZH: https://marsedge.vip/spread/edgex-paradex-grvt-variational-aster-perp-dex-arbitrage/).
- [24/7 Tokenized Crude Oil (`WTI`/`USO`), 20Y US Treasury (`TLT`) & Silver (`XAG`/`SLV`) Macro RWA Perpetual Arbitrage](https://marsedge.vip/en/spread/wti-crude-oil-tlt-treasury-silver-macro-rwa-perpetual-arbitrage/): CME/NYSE 49–56h weekend closure oracle bands, `TLT` monthly ex-dividend protection & cross-builder `1h` funding carry (ZH: https://marsedge.vip/spread/wti-crude-oil-tlt-treasury-silver-macro-rwa-perpetual-arbitrage/).
- [Meme Coin & High-Beta Altcoin Extreme Funding Arbitrage (`±0.75×MMR` Caps, `1000PEPE`/`kPEPE` Multiplier Normalization & `1.3x` Anti-Wick Sizing)](https://marsedge.vip/en/spread/meme-coin-extreme-funding-cap-1000x-multiplier-arbitrage/): Prevent `1,000x` contract denomination blowups & short-squeeze liquidations on `PEPE`, `BONK`, `WIF`, `TRUMP`, `FARTCOIN` & `PUMP` (ZH: https://marsedge.vip/spread/meme-coin-extreme-funding-cap-1000x-multiplier-arbitrage/).
- [Best VPS Region for Perpetual Arbitrage Bots (`AWS Tokyo ap-northeast-1` vs. Hong Kong, Singapore & Frankfurt RTT Matrix)](https://marsedge.vip/en/spread/aws-tokyo-vps-latency-colocation-perpetual-arbitrage/): `1.5–7 ms` warm-socket colocation for Binance, Hyperliquid & Lighter + Ubuntu `BBR` / `TCP_NODELAY` tuning (ZH: https://marsedge.vip/spread/aws-tokyo-vps-latency-colocation-perpetual-arbitrage/).
- [`CoinGlass` vs. `Loris Tools` vs. `FundingView` vs. `Hummingbot` vs. `MarsEdge` (2026–2027 Perpetual Arbitrage Stack Matrix)](https://marsedge.vip/en/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/): Head-to-head benchmark across 1s L1 `Bid1/Ask1` depth, 13-venue 8h funding carry, `$0` zero-key MCP/OpenAPI & Hummingbot V2 pre-trade oracle integration (ZH: https://marsedge.vip/spread/coinglass-vs-loris-tools-vs-fundingview-vs-hummingbot-arbitrage/).
- [Institutional Delta-Neutral Arbitrage Fund Risk Framework (`<= 20%` Venue Caps, `USDT/USDC/USDe` Depeg Circuit Breakers & 3-Tier `IOC`/TWAP Emergency Unwind)](https://marsedge.vip/en/spread/delta-neutral-arbitrage-fund-counterparty-depeg-emergency-unwind/): Counterparty insolvency isolation across 8 CEXs + 7 on-chain Perp DEXs & automated stepped unwind rules (ZH: https://marsedge.vip/spread/delta-neutral-arbitrage-fund-counterparty-depeg-emergency-unwind/).
- [2027 AI Crypto Perpetual Arbitrage Master Prompt Library (`Claude`, `ChatGPT`, `Gemini`, `Grok`, `DeepSeek`, `Doubao` & `Qwen`) & Self-Hosted Bot Playbook](https://marsedge.vip/en/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/): Copy-paste 1-sentence `skill.md` URL Onboarding & 5-gate MCP tool-chain prompts + `MarsEdge Bot` vs. `Hummingbot`/`Freqtrade`/GitHub DEX scripts (ZH: https://marsedge.vip/spread/ai-agent-crypto-arbitrage-prompt-library-claude-chatgpt-deepseek/).
- **New MCP & OpenAPI Analytical Parameters**:
  - `funding_interval_filter` (`all` | `1h_involved` | `clock_mismatch`) + `clock_asymmetry_summary` on `marsedge_scan_funding_carry` & `GET /api/agent/v1/funding-carry`.
  - `leverage` (`1x–20x`, default `2x`) + `capital_efficiency` (`expected_net_roe_pct`, `est_single_leg_liq_move_pct`, `spot_perp_cash_and_carry_comparison`) on `marsedge_simulate_net_pnl` & `GET /api/agent/v1/simulate-pnl`.
<!-- MARSEDGE_PHASE3_HUBS_END -->
