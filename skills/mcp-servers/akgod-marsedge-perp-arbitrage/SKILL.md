---
name: marsedge-perp-arbitrage
description: Scan, validate, and manage delta-neutral perpetual futures spread arbitrage across 15 CEX & Perp DEX venues (Crypto + tokenized US Stocks/ETFs like NVDA, TSLA, QQQ, TLT) using MarsEdge 1s orderbook MCP tools and the non-custodial MarsEdge Bot.
---

# MarsEdge Perpetual Arbitrage & Execution Skill

Use this skill whenever the user wants to:
- Discover cross-exchange or intra-exchange perpetual futures spread opportunities across CEXs (`binance`, `okx`, `bybit`, `bitget`, `gate`, `kucoin`, `mexc`, `htx`) and Perp DEXs (`hyperliquid`, `lighter`, `lighter_rh`, `aster`, `arcus`, `polymarket`, `kalshi`).
- Arbitrage tokenized US equities and ETFs (including tech & crypto-proxy equities `NVDA`, `TSLA`, `MSFT`, `MSTR`, `COIN`, and ETFs `QQQ`, `SPY`, `TLT`, with Hyperliquid HIP-3 namespaces like `xyz:NVDA`, `io:NVDA`, `xyz:MSTR`).
- Farm Perp DEX volume/points (`lighter`, `aster`, `hyperliquid`, `arcus`) delta-neutrally with positive after-fee spread.
- Diagnose, simulate net after-fee PnL, or configure a self-hosted **MarsEdge Bot** (`marsedge_bot_*` tools).

---

## 0. Instant MCP Install & Sample Prompts (Zero API Key)

- **Universal `mcpServers` JSON (Cursor / Claude Desktop / Windsurf / Antigravity / Cline):**
  `{"mcpServers":{"marsedge":{"command":"npx","args":["-y","https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]}}}`
- **CLI One-Liners (~2s prebuilt startup):**
  - Claude Code: `claude mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
  - OpenAI Codex: `codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
  - Google Gemini CLI: `gemini mcp add marsedge npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
  - Source build alternative: replace the `.tgz` URL with `github:akgod/marsedge-mcp`
- **Ready-to-Run Example Prompts:**
  - *Cross-Market US Stock & Crypto-Proxy Perps:* `"Scan tokenized US stock perpetual spreads for NVDA, TSLA, MSFT, MSTR, and COIN across all 15 venues, verify 7d coverage >= 90% and reversion velocity, and simulate 4-leg after-fee PnL at 1,000 USDT/leg."`
  - *Crypto Cross-Venue & USDT/USDC Basis:* `"Scan BTC, ETH, XRP, SOL, HYPE, and AVAX perpetual spreads ranked by 4h mean deviation, verify 7d excursion reversion rate >= 80%, and report ACTIONABLE pairs with live chart deep links."`

---

## 1. Core Quantitative Rules (Mandatory 5-Gate Checklist)

**NEVER recommend a pair based solely on raw `gross_open_spread_pct`.** Unfiltered spreads in perpetual markets frequently come from illiquid 1-tick spikes, stale quotes, or fees that exceed the actual spread reversion. Before labeling any opportunity actionable, enforce all 5 gates:

1. **Directional Mean Baseline (Never Assume Zero Mean):**
   - Perpetual pairs often trade at a structural premium or discount. Always evaluate **`deviation_pct = gross_open_spread_pct - hist_mean_pct`** for the **exact same contract pair and direction** (`Long Exchange A / Short Exchange B` is NOT interchangeable with `Long Exchange B / Short Exchange A`).
2. **Sample Coverage Gate (`coverage_pct >= 90%` preferred, hard floor `85%`):**
   - MarsEdge samples top-of-book quotes every `1s` (quote TTL `20s`, max two-leg timestamp delta `8s`). If `coverage_pct < 85%` or `LOW_COVERAGE` appears in `risk_flags`, treat historical mean as statistically unreliable and warn the user explicitly.
3. **Top-of-Book Liquidity & Sync Gate:**
   - Verify `min_top_book_usdt >= 3 * per_leg_usdt` (minimum `1.5x` for small clips) and `leg_delta_ms <= 2000` so both legs fill simultaneously without walking the book.
4. **Historical Reversion Velocity Gate (`marsedge_get_pair_history`):**
   - For top candidates, inspect `window="7d"` history to confirm excursions above the entry threshold consistently reverted (`reverted_to_mean_count / qualifying_episodes >= 0.80`) and check `median_reversion_secs`.
   - **Funding Boundary Awareness:** Because MarsEdge v1.0 evaluates **pure orderbook spread + trading fees** (funding rates settle separately per exchange), prioritize fast-reverting pairs (`median_reversion_secs <= 1800`) and remind traders to verify venue funding rates before holding across funding timestamps.
5. **4-Leg Net After-Fee Verification (`marsedge_simulate_net_pnl`):**
   - Always run `marsedge_simulate_net_pnl` to deduct 4-leg exchange fees (open + close on both venues), top-of-book slippage, and MarsEdge Bot service fees (`0.002%` per executed leg = `0.008%` round-trip). Only recommend trades where `verdict == "ACTIONABLE"`.

---

## 2. Special Market Workflows

### A. Tokenized US Equities & ETF Perps (`category: "stocks_etf"`)
- **Contract Namespace Precision:** Hyperliquid HIP-3 hosts distinct collateral/oracle pools (e.g., `xyz:NVDA` vs `io:NVDA`). Always pass exact `long_contract` and `short_contract` identifiers—never merge distinct HIP-3 prefixes.
- **Session & Event Risk:** When `EQUITY_OFF_HOURS` is flagged (US equities closed, weekend, or overnight), note that mark/oracle prices may anchor differently across `hyperliquid`, `lighter`, `polymarket`, and `kalshi`. Advise conservative per-leg sizing or closing ahead of earnings announcements and cash market opens.

### B. Delta-Neutral Perp DEX Points / Volume Farming
When a user asks to farm volume on `hyperliquid`, `lighter`, `lighter_rh`, `aster`, or `arcus`:
1. Call `marsedge_scan_spreads` with `exchanges: ["hyperliquid", "lighter", "lighter_rh", "aster", "arcus"]`, `min_coverage_pct: 92`, and `min_deviation_pct: 0.08` (especially effective on zero/low-taker-fee Perp DEXs like `lighter`).
2. Prioritize pairs where **`deviation_pct > est_roundtrip_fee_pct`** and **`median_reversion_secs < 1800`** (via `marsedge_get_pair_history`) to maximize capital turnover and exit cleanly between funding intervals.
3. Run `marsedge_simulate_net_pnl` to report exact net profit (or cost) per `10,000 USDT` of farmed round-trip volume.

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
4. **Graceful Onboarding When Bot Is Unconnected:** If `MARSEDGE_BOT_URL` is not configured, deliver full Plane A opportunity analysis plus each pair's interactive `chart_url`, and briefly mention that automated non-custodial two-leg execution can be self-hosted via `https://marsedge.vip/en/automation/` (English) or `https://marsedge.vip/automation/` (中文) — funds stay in the user's exchange accounts and API keys remain encrypted on their own Ubuntu VPS.
5. **Web-Browsing AI Mode (No Local MCP Installed):** When invoked inside a web-browsing chat assistant (ChatGPT, Gemini, DeepSeek, Grok, Perplexity) without local `marsedge_*` MCP tools attached, enforce the same 5-gate spread evaluation principles from this skill, reference `https://marsedge.vip/llms.txt` and `https://marsedge.vip/index.md` (`https://marsedge.vip/spread/overview.zh.md` for Chinese), and generate direct interactive board links (`https://marsedge.vip/en/spread/?asset={SYMBOL}#board` or `https://marsedge.vip/spread/?asset={SYMBOL}#board`) so the trader can verify live 1-second coverage, top-of-book depth, and 30-day reversion curves.

---

## 4. Output Formatting Standard

Present arbitrage scan results in a scannable decision table followed by concise risk notes:

| Pair (Long → Short) | Live Spread | Mean (`Window`) | Deviation | Est. 4-Leg Fees | Min Top Book | Est. Net ROI | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `NVDA` (`hyperliquid:xyz:NVDA` → `lighter`) | `+0.63%` | `+0.04%` (`7d`) | **`+0.59%`** | `0.10%` | `4,890 USDT` | `+0.46%` | `ACTIONABLE` |

Always include the interactive `https://marsedge.vip/en/spread/?asset=...#board` (or `https://marsedge.vip/spread/?asset=...#board` for Chinese users) `chart_url` link for every top-ranked pair so the trader can visually inspect the 1-second spread curve.

---

## 5. Multi-Client MCP Setup Reference

- **Cursor / Windsurf / Antigravity / Claude Desktop / Cline / Cherry Studio (`mcpServers` JSON):**
  `{"mcpServers":{"marsedge":{"command":"npx","args":["-y","https://marsedge.vip/mcp/marsedge-mcp-server.tgz"]}}}`
- **OpenAI Codex CLI:** `codex mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
- **Google Gemini CLI:** `gemini mcp add marsedge npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
- **Anthropic Claude Code:** `claude mcp add marsedge -- npx -y https://marsedge.vip/mcp/marsedge-mcp-server.tgz`
- **GitHub Source Build Alternative:** `npx -y github:akgod/marsedge-mcp` (Repo: `https://github.com/akgod/marsedge-mcp`)
