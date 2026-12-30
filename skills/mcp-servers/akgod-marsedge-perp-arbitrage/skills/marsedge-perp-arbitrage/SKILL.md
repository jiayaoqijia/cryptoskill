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
