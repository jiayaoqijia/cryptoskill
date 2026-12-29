---
name: marsedge-perp-arbitrage
description: Scan, validate, and manage delta-neutral perpetual futures spread & funding-carry arbitrage across 15 CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs like NVDA, TSLA, AAPL, QQQ, TLT) using MarsEdge 1s orderbook + bilateral funding-rate MCP tools and the non-custodial MarsEdge Bot.
---

# MarsEdge Perpetual Arbitrage & Execution Skill (v1.2)

Use this skill whenever the user wants to:
- Discover cross-exchange or intra-exchange perpetual futures **mean-reversion spread** opportunities (`marsedge_scan_spreads`) across CEXs (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`) and Perp DEXs (`hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`).
- Scan delta-neutral **positive funding-rate carry** opportunities (`marsedge_scan_funding_carry`) ranked by annualized 8h-normalized net APR and 4-leg fee breakeven holding hours.
- Arbitrage tokenized US equities and ETFs (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `MSTR`, `COIN`, `QQQ`, `SPY`, `TLT`, including Hyperliquid HIP-3 pools `xyz:NVDA` / `io:NVDA` and Lighter RH `-USDG` contracts like `AAPL-USDG`).
- Detect and avoid **funding-rate traps (`FUNDING_TRAP`)** where a wide orderbook spread is merely pricing in an imminent adverse funding settlement.
- Diagnose, simulate net after-fee & funding PnL, or configure a self-hosted **MarsEdge Bot** (`marsedge_bot_*` tools).

---

## 0. Instant MCP Connect & Sample Prompts (Zero API Key, Zero Install)

- **Option A — Zero-Install Remote Streamable HTTP MCP (Fastest, 4 Public Tools + Resources + Prompts):**
  - Endpoint: [https://marsedge.vip/mcp](https://marsedge.vip/mcp)
  - Universal `mcpServers` JSON (Cursor / Windsurf / Antigravity / Cline / Cherry Studio):
    `{"mcpServers":{"marsedge":{"url":"https://marsedge.vip/mcp"}}}`
  - Claude Code CLI:
    `claude mcp add --transport http marsedge https://marsedge.vip/mcp`
- **Option B — Local Stdio `npx` Package (All 8 Tools incl. Self-Hosted Bot `MARSEDGE_BOT_URL` Control):**
  - Prebuilt Tarball: [marsedge-mcp-server.tgz](https://marsedge.vip/mcp/marsedge-mcp-server.tgz)
  - Universal Stdio JSON:
    `{"mcpServers":{"marsedge":{"command":"npx","args":["-y","https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]}}}`
  - CLI (`codex` / `gemini` / `claude`):
    `codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`

---

## 1. Core Quantitative Rules (Mandatory 5-Gate Checklist)

**NEVER recommend a pair based solely on raw `gross_open_spread_pct` or a single-leg headline funding APR.** Unfiltered opportunities frequently come from imminent negative funding bombs, deep negative entry spreads, illiquid 1-tick spikes, or fees that exceed reversion. Enforce all 5 gates:

1. **Directional Mean Baseline (Never Assume Zero Mean):**
   - Evaluate **`deviation_pct = gross_open_spread_pct - hist_mean_pct`** for the **exact same contract pair and direction** (`Long Exchange A / Short Exchange B` is NOT interchangeable with `Long Exchange B / Short Exchange A`).
2. **Sample Coverage Gate (`coverage_pct >= 90%` preferred, hard floor `85%`):**
   - MarsEdge samples top-of-book quotes every `1s` (quote TTL `20s`, max two-leg timestamp delta `8s`). Warn explicitly whenever `coverage_pct < 85%` or `LOW_COVERAGE` appears in `risk_flags`.
3. **Top-of-Book Liquidity & Sync Gate:**
   - Verify `min_top_book_usdt >= 3 * per_leg_usdt` (minimum `1.5x` for small clips) and `leg_delta_ms <= 2000`.
4. **Historical Reversion Velocity & Bilateral Funding Trap Gate (`marsedge_get_pair_history` + `FUNDING_TRAP`):**
   - Inspect `window="7d"` history to confirm excursions consistently reverted (`top_sample_reverted_count / top_sample_count >= 0.80`) and check `median_top_event_duration_secs`.
   - **Bilateral Funding Trap & Carry Check (v1.2+):** Check `net_funding_8h_equiv_pct`, `imminent_45m_net_funding_pct`, and `"FUNDING_TRAP"` in `risk_flags` (or pass `exclude_funding_traps: true`). For funding-carry trades (`marsedge_scan_funding_carry`), verify `breakeven_hold_hours <= 24` so 4-leg fees minus live entry spread are paid back swiftly.
5. **4-Leg Net After-Fee + Holding-Horizon Funding Simulation (`marsedge_simulate_net_pnl`):**
   - Always run `marsedge_simulate_net_pnl` passing `expected_holding_mins` aligned with expected holding duration (`60` mins for fast spread reversion; `480` mins for 8h funding carry). Only recommend trades where `verdict == "ACTIONABLE"`.

---

## 2. Special Market Workflows

### A. Tokenized US Equities & ETF Perps (`category: "stocks_etf"`)
- **Contract Namespace Precision:** Pass exact `long_contract` and `short_contract` identifiers (e.g. Hyperliquid HIP-3 `xyz:NVDA` vs `io:NVDA`, Lighter RH `AAPL-USDG` vs KuCoin `AAPLUSDTM`).
- **Session & Event Risk:** When `EQUITY_OFF_HOURS` is flagged (US equities closed, weekend, or overnight), advise conservative sizing or closing ahead of earnings announcements and cash market opens.

### B. Delta-Neutral Funding Carry (`marsedge_scan_funding_carry`)
1. Call `marsedge_scan_funding_carry` with `min_net_8h_funding_pct: 0.03` (`~32.85% APR`), `max_breakeven_hold_hours: 24`, and `min_coverage_pct: 85`.
2. Prioritize pairs with `breakeven_hold_hours == 0` (`gross_open_spread_pct >= est_roundtrip_fee_pct`, earning positive entry spread AND positive funding carry simultaneously!).
3. Simulate `expected_holding_mins: 480` via `marsedge_simulate_net_pnl` before presenting final net ROI.

### C. Self-Hosted Bot Diagnostics & Guardrailed Execution (`marsedge_bot_*`)
- Always invoke `marsedge_bot_configure_strategy` with `mode: "preview"` first, present full sizing/risk validation to the user, and wait for explicit confirmation before calling `mode: "apply"` with `preview_token`.
- If `MARSEDGE_BOT_URL` is unconfigured, deliver full Plane A analysis with each pair's interactive `chart_url` (`?asset=...&long=...&short=...&range=...#board`) and mention non-custodial self-hosting at `https://marsedge.vip/en/automation/` (`https://marsedge.vip/automation/` for Chinese).
