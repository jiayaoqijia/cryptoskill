---
name: marsedge-perp-arbitrage
description: Scan, validate, and manage delta-neutral perpetual futures spread arbitrage across 15 CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs like NVDA, TSLA, QQQ, TLT) using MarsEdge 1s orderbook + bilateral funding-rate MCP tools and the non-custodial MarsEdge Bot.
---

# MarsEdge Perpetual Arbitrage & Execution Skill (v1.1)

Use this skill whenever the user wants to:
- Discover cross-exchange or intra-exchange perpetual futures spread opportunities across CEXs (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`) and Perp DEXs (`hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`).
- Arbitrage tokenized US equities and ETFs (including tech & crypto-proxy equities `NVDA`, `TSLA`, `MSFT`, `MSTR`, `COIN`, and ETFs `QQQ`, `SPY`, `TLT`, with Hyperliquid HIP-3 namespaces like `xyz:NVDA`, `io:NVDA`, `xyz:MSTR`).
- Detect and avoid **funding-rate traps (`FUNDING_TRAP`)** where a wide orderbook spread is merely pricing in an imminent adverse funding settlement.
- Farm Perp DEX volume/points (`lighter`, `aster`, `hyperliquid`, `arcus`) delta-neutrally with positive after-fee + after-funding net PnL.
- Diagnose, simulate net after-fee & funding PnL, or configure a self-hosted **MarsEdge Bot** (`marsedge_bot_*` tools).

---

## 0. Instant MCP Connect & Sample Prompts (Zero API Key, Zero Install)

- **Option A — Zero-Install Remote Streamable HTTP MCP (Fastest, No Node/npm Required):**
  - Endpoint: [https://marsedge.vip/mcp](https://marsedge.vip/mcp)
  - Universal `mcpServers` JSON (Cursor / Windsurf / Antigravity / Cline / Cherry Studio):
    `{"mcpServers":{"marsedge":{"url":"https://marsedge.vip/mcp"}}}`
  - Claude Code CLI:
    `claude mcp add --transport http marsedge https://marsedge.vip/mcp`
- **Option B — Local Stdio `npx` Package (For Private Self-Hosted Bot `MARSEDGE_BOT_URL` Control):**
  - Prebuilt Tarball: [marsedge-mcp-server.tgz](https://marsedge.vip/mcp/marsedge-mcp-server.tgz)
  - Universal Stdio JSON:
    `{"mcpServers":{"marsedge":{"command":"npx","args":["-y","https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]}}}`
  - CLI (`codex` / `gemini` / `claude`):
    `codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
- **Ready-to-Run Example Prompts:**
  - *Cross-Market US Stock & Crypto-Proxy Perps:* `"Scan tokenized US stock perpetual spreads for NVDA, TSLA, MSFT, MSTR, COIN, and QQQ across all 15 venues excluding funding traps, verify 7d coverage >= 90% and reversion velocity, and simulate 4-leg after-fee + 60m funding PnL at 1,000 USDT/leg."`
  - *Crypto Cross-Venue & USDT/USDC Basis:* `"Scan BTC, ETH, XRP, SOL, SUI, HYPE, and AVAX perpetual spreads ranked by 4h mean deviation with exclude_funding_traps=true, verify 7d excursion reversion rate >= 80%, and report ACTIONABLE pairs with direct pair chart links."`

---

## 1. Core Quantitative Rules (Mandatory 5-Gate Checklist)

**NEVER recommend a pair based solely on raw `gross_open_spread_pct`.** Unfiltered spreads in perpetual markets frequently come from imminent negative funding bombs, illiquid 1-tick spikes, stale quotes, or fees that exceed the actual spread reversion. Before labeling any opportunity actionable, enforce all 5 gates:

1. **Directional Mean Baseline (Never Assume Zero Mean):**
   - Perpetual pairs often trade at a structural premium or discount. Always evaluate **`deviation_pct = gross_open_spread_pct - hist_mean_pct`** for the **exact same contract pair and direction** (`Long Exchange A / Short Exchange B` is NOT interchangeable with `Long Exchange B / Short Exchange A`).
2. **Sample Coverage Gate (`coverage_pct >= 90%` preferred, hard floor `85%`):**
   - MarsEdge samples top-of-book quotes every `1s` (quote TTL `20s`, max two-leg timestamp delta `8s`). If `coverage_pct < 85%` or `LOW_COVERAGE` appears in `risk_flags`, treat historical mean as statistically unreliable and warn the user explicitly.
3. **Top-of-Book Liquidity & Sync Gate:**
   - Verify `min_top_book_usdt >= 3 * per_leg_usdt` (minimum `1.5x` for small clips) and `leg_delta_ms <= 2000` so both legs fill simultaneously without walking the book.
4. **Historical Reversion Velocity & Bilateral Funding Trap Gate (`marsedge_get_pair_history` + `FUNDING_TRAP`):**
   - Inspect `window="7d"` history to confirm excursions above the entry threshold consistently reverted (`top_sample_reverted_count / top_sample_count >= 0.80`) and check `median_top_event_duration_secs`.
   - **Bilateral Funding Trap Detection (v1.1+):** Check `net_funding_8h_equiv_pct`, `imminent_45m_net_funding_pct`, and `"FUNDING_TRAP"` in `risk_flags` (or pass `exclude_funding_traps: true` in `marsedge_scan_spreads`). Whenever an upcoming settlement within `<= 45m` imposes `>= 0.15%` (`15 bps`) adverse net funding or wipes out `>= 50%` of spread deviation, flag it as a **Funding Trap** and do not enter ahead of settlement.
5. **4-Leg Net After-Fee + Holding-Horizon Funding Simulation (`marsedge_simulate_net_pnl`):**
   - Always run `marsedge_simulate_net_pnl` passing `expected_holding_mins` aligned with the pair's historical reversion duration (default `60` mins). This deducts 4-leg exchange fees, top-of-book depth slippage, MarsEdge Bot service fees (`0.002%`/leg = `0.008%` round-trip), and discrete bilateral funding settlements crossed during `expected_holding_mins`. Only recommend trades where `verdict == "ACTIONABLE"`.

---

## 2. Special Market Workflows

### A. Tokenized US Equities & ETF Perps (`category: "stocks_etf"`)
- **Contract Namespace Precision:** Hyperliquid HIP-3 hosts distinct collateral/oracle pools (e.g., `xyz:NVDA` vs `io:NVDA`). Always pass exact `long_contract` and `short_contract` identifiers—never merge distinct HIP-3 prefixes.
- **Session & Event Risk:** When `EQUITY_OFF_HOURS` is flagged (US equities closed, weekend, or overnight), note that mark/oracle prices may anchor differently across `hyperliquid`, `lighter`, `polymarket`, and `kalshi`. Advise conservative per-leg sizing or closing ahead of earnings announcements and cash market opens.

### B. Delta-Neutral Perp DEX Points / Volume Farming
When a user asks to farm volume on `hyperliquid`, `lighter`, `lighter_rh`, `aster`, or `arcus`:
1. Call `marsedge_scan_spreads` with `exchanges: ["hyperliquid", "lighter", "lighter_rh", "aster", "arcus"]`, `exclude_funding_traps: true`, `min_coverage_pct: 92`, and `min_deviation_pct: 0.08` (especially effective on zero/low-taker-fee Perp DEXs like `lighter`).
2. Prioritize pairs where **`deviation_pct > est_roundtrip_fee_pct`**, **`net_funding_8h_equiv_pct >= -0.02`**, and **`median_top_event_duration_secs < 1800`** (via `marsedge_get_pair_history`) to maximize capital turnover.
3. Run `marsedge_simulate_net_pnl` (`expected_holding_mins: 30`) to report exact net profit (or cost) per `10,000 USDT` of farmed round-trip volume.

### C. Self-Hosted Bot Diagnostics (`marsedge_bot_diagnose_logs`)
When a user asks *"Why didn't my bot open trades?"* or *"Optimize my running bot"*:
1. Call `marsedge_bot_overview` and `marsedge_bot_diagnose_logs(lookback_hours=24)`.
2. Translate `block_reason_counts` into concrete fixes:
   - `TOP_BOOK_DEPTH_INSUFFICIENT` dominant -> Lower `per_leg_budget_usdt` or restrict `batch_filter.exchanges` to deeper books (`binance`, `okx`, `bybit`, `hyperliquid`, `lighter`).
   - `LEVERAGE_NOT_INITIALIZED` -> Instruct user to run one-click isolated leverage initialization in the Bot Console for that exchange.
   - `DEVIATION_BELOW_THRESHOLD` across 100% of scans -> Compare configured `open_deviation_pct` against `distribution.p90_pct` / `p99_pct` from `marsedge_get_pair_history` and propose an entry threshold that clears `est_roundtrip_fee_pct` with healthy margin.

---

## 3. Execution & Safety Guardrails (Strict Enforcement)

1. **Never Bypass Preview:** Before creating or modifying any strategy via `marsedge_bot_configure_strategy`, you **MUST** first invoke `mode: "preview"`.
2. **Present Clear Risk Summary:** Display the proposed `pair_id` (or batch scope), `per_leg_budget_usdt`, `leverage`, `open_deviation_pct`, `stop_loss_pct`, `max_holding_mins`, `max_margin_required_usdt`, and `validation_messages` to the user, and wait for explicit user approval in chat before calling `mode: "apply"` with `preview_token`.
3. **Respect Hard Ceilings:** If `status == "REJECTED_BY_HARD_LIMITS"`, never attempt workarounds. Explain that hard risk limits (`max_per_leg_usdt`, `max_concurrent_groups`, `max_leverage`) are locked inside the user's Passkey-protected Bot Web Console.
4. **Graceful Onboarding When Bot Is Unconnected:** If `MARSEDGE_BOT_URL` is not configured, deliver full Plane A opportunity analysis plus each pair's direct interactive `chart_url` (`?asset=...&long=...&short=...&range=...#board`), and briefly mention that automated non-custodial two-leg execution can be self-hosted via `https://marsedge.vip/en/automation/` (English) or `https://marsedge.vip/automation/` (中文) — funds stay in the user's exchange accounts and API keys remain encrypted on their own Ubuntu VPS.
5. **Web-Browsing AI Mode (No Local MCP Installed):** When invoked inside a web-browsing chat assistant (ChatGPT, Gemini, DeepSeek, Grok, Perplexity) without `marsedge_*` MCP tools attached, enforce the same 5-gate spread + funding evaluation principles from this skill, reference `https://marsedge.vip/llms.txt`, and generate direct interactive board links (`https://marsedge.vip/en/spread/?asset={SYMBOL}#board` or `https://marsedge.vip/spread/?asset={SYMBOL}#board`).

---

## 4. Output Formatting Standard

Present arbitrage scan results in a scannable decision table followed by concise risk notes:

| Pair (Long → Short) | Live Spread | Mean (`Window`) | Deviation | Net 8h Funding | Est. 4-Leg Fees | Min Top Book | Est. Net ROI | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `NVDA` (`hyperliquid:xyz:NVDA` → `lighter:NVDA-USDC`) | `+0.63%` | `+0.04%` (`7d`) | **`+0.59%`** | `+0.012%` | `0.10%` | `4,890 USDT` | `+0.47%` | `ACTIONABLE` |

Always include the full pair `chart_url` (`https://marsedge.vip/en/spread/?asset=...&long=...&short=...&range=...#board`) returned by the MCP tools so clicking it auto-opens the exact two-leg historical spread curve modal on MarsEdge.
