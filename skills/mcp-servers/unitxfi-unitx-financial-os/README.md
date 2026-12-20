# UnitX MCP Server — Hyperliquid AI Trading Bot Shield, Polymarket CLOB V2, 15bps Crypto Backtester & Base Programmable Stocks
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-unitxfi-unitx-mcp-35695548/badge.svg)](https://www.tensorblock.co/mcp/servers/github-unitxfi-unitx-mcp-35695548)
[![Wellknown](https://wellknown.network/agents/unitx-non-custodial-quant-execution-cockpit-mcp/badge.svg)](https://wellknown.network/agents/unitx-non-custodial-quant-execution-cockpit-mcp)
[![Glama MCP](https://glama.ai/mcp/servers/@unitxfi/unitx-mcp/badges/score.svg)](https://glama.ai/mcp/servers/@unitxfi/unitx-mcp)


> **[⚡ Instant Web Cockpit (Zero Install) → `https://unitxfi.com/app/#/cockpit?ch=github-unitx-mcp`](https://unitxfi.com/app/#/cockpit?ch=github-unitx-mcp)**
> Run 5-second Hyperliquid `0x` wallet loss audits, Polymarket dislocation scans, Base `0bps` tokenized US stock proofs, and claim a **72h Free UnitX Ultra-Low-Latency Cloud Box**.

## New in `v2.6.0`: Zero-DSL Python Quant IDE Verifier & `-85%` Token Compact Profiles

- **Compact Quant IDE Profile (`https://unitxfi.com/mcp?profile=builder`)**: Exposes the **9 core builder operators** (`vec_query_universe`, `vec_orthogonal_hedge`, `sensum_query_truth`, `gdi_stress_test`, `strategy_box_contract`, `strategy_verify_logic`, `sim_step_debug_replay`, `unitx_open_cockpit`, `agent_list_pending_sign_intents`), cutting MCP schema context tokens by **`85.0%`**.
- **Compact 24/7 Live Ops Profile (`https://unitxfi.com/mcp?profile=ops`)**: Exposes the **7 live risk & ratchet operators**.
- **3-Stage Zero-DSL Python Strategy Verifier (`strategy_verify_logic`)**: Verify arbitrary pure-compute Python (`def on_tick(ctx) -> list[Intent]`) through **L1** (`<50ms` AST lookahead/determinism check), **L2** (`<300ms` 6 financial toxic-frame fuzz scenarios), and **L3** (live Hyperliquid L1 candles with mandatory `>=15bps` friction & self-healing `fix_hint`), issuing a `code_sha256`-bound **5-Line Physical Risk Envelope Card** for UnitX Ultra-Low-Latency Cloud Box or 0-byte-upload `unitx-fastbrain` Local Box.


[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP%20(2025--03--26)-blue)](https://unitxfi.com/mcp)
[![Tools](https://img.shields.io/badge/Live%20Tools-62%20Operators-brightgreen)](https://unitxfi.com/api/v2/mcp/catalog)
[![Skills](https://img.shields.io/badge/npx%20skills%20add-unitxfi%2Funitx--skills-orange)](https://github.com/unitxfi/unitx-skills)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**UnitX** (`io.github.unitxfi/unitx-mcp`) is a **non-custodial AI financial execution cockpit and cross-market quantitative MCP server** (`https://unitxfi.com/mcp`). It equips Claude Code, Cursor, Codex, Antigravity, OpenClaw, and headless wallet agents (including **OKX Agentic Wallet**) with **66 live production MCP tools** across **Hyperliquid Perpetuals, Polymarket CLOB V2, Base Mainnet Spot & B20 Tokenized US Stocks, and Perp-Hedged DeFi**:

1. **Hyperliquid AI Trading Guard & 6D Wallet Leak Diagnostic** — Audit any `0x` wallet's 90-day PnL leaks & fee drag (`sense_audit_wallet`), inspect liquidation buffers (`hl_guard_status`), mount 24/7 two-phase breakeven profit-ratchet L1 stop-losses (`hl_configure_ratchet`), and route Hard Risk Cage orders via **zero-withdrawal `approveAgent` keys** (`hl_execute_order`).
2. **15 bps Real-Friction Crypto Strategy Backtester & Crash Replayer** — Eliminate zero-fee paper illusions for Claude / DeepSeek / GPT trading scripts with mandatory `>= 15 bps` one-way slippage/fee backtesting (`simulate_backtest_policy`, `sim_backtest_pipeline`) and exact crash-bar breakpoint debugging (`sim_step_debug_replay`).
3. **Polymarket CLOB V2 Arbitrage Radar, Kelly EV & Brier Ledger** — Scan live Polymarket L2 orderbooks (`poly_clob_markets`, `poly_clob_book`), compare event odds against Black-Scholes `N(d2)` fair probabilities with `0.25x` Kelly sizing (`poly_scan_radar`, `poly_evaluate_bet`), block correlated parlay traps (`poly_combo_audit`), and route Polygon EIP-712 orders (`poly_clob_order`).
4. **Base Mainnet 0bps Spot & B20 Programmable US Stock Portfolios** — Quote and build non-custodial Base swaps (`base_spot_quote`, `base_spot_prepare_swap`) and evaluate programmable tokenized US equity portfolios (`NVDAc`, `TSLAc`, `AAPLc`, `MSTRc`, `MSFTc`) with live SEC `8-K / 13F` risk reweighting and Fail-Closed stale-quote proofs (`base_programmable_stock_portfolio`).
5. **Phi-GDI Tail-Risk Engine & Sensum Point-in-Time (PIT) Verification** — Run multi-horizon `CVaR(95%)` & flash-crash cascade stress tests (`gdi_stress_test`, `gdi_optimize_portfolio`) chained with zero-lookahead rumor fact-checking and SEC intelligence (`sensum_verify_catalyst`, `sensum_sec_intel`, `sensum_batch_risk_gate`).
6. **Native MCP Apps Cockpit & Gasless Headless-Wallet Magic Link** — Render the interactive UnitX Cockpit directly inside AI chat panes (`unitx_open_cockpit`), or sign a gasless EIP-191 challenge with any headless CLI wallet (`auth_request_web_challenge` → `auth_create_web_handoff`) to launch `https://unitxfi.com/app/#/cockpit` pre-authenticated in 0.3s with **zero MetaMask/browser extensions**.

---

## Quick Connect (30 Seconds · Zero Auth Required for Read & Backtesting)

### Claude Code
```bash
claude mcp add --transport http unitx https://unitxfi.com/mcp
```

### Install Companion Trigger Skills (Claude Code / Cursor / Codex / Antigravity / OpenClaw)
```bash
npx skills add unitxfi/unitx-skills
```

### Cursor / Windsurf / VS Code / Antigravity (`mcp.json`)
```json
{
  "mcpServers": {
    "unitx": {
      "url": "https://unitxfi.com/mcp"
    }
  }
}
```

### Stdio Bridge (for stdio-only MCP clients)
```bash
git clone https://github.com/unitxfi/unitx-mcp.git
node unitx-mcp/bin/unitx-mcp-stdio.mjs
```

---

## 62 Live Production MCP Operators

| Domain | Count | Key Operators |
| :--- | :---: | :--- |
| **Hyperliquid Audit, Ratchet Shield & Execution** | 8 | `sense_audit_wallet`, `hl_guard_status`, `hl_configure_ratchet`, `hl_trigger_ratchet_tick`, `hl_execute_order`, `policy_mount_executor`, `policy_adjust_params`, `policy_emergency_kill` |
| **Polymarket CLOB V2, EV & Brier Ledger** | 9 | `poly_scan_radar`, `poly_combo_audit`, `poly_clob_markets`, `poly_clob_book`, `poly_clob_account`, `poly_clob_order`, `poly_clob_cancel`, `poly_evaluate_bet`, `poly_paper_bet` |
| **15bps Backtesting, Regimes & 970+ Pixel Scanner** | 6 | `simulate_backtest_policy`, `sim_backtest_pipeline`, `sim_step_debug_replay`, `vec_get_asset_profile`, `vec_similar_regimes`, `sense_pixel_universe` |
| **Base 0bps Spot & B20 Programmable US Stocks** | 3 | `base_spot_quote`, `base_spot_prepare_swap`, `base_programmable_stock_portfolio` |
| **Phi-GDI Tail-Risk & Portfolio Optimization** | 4 | `gdi_optimize_portfolio`, `gdi_stress_test`, `gdi_evaluate_strategy`, `gdi_compute_ask` |
| **Sensum PIT Fact-Check, Contagion & SEC Intel** | 6 | `sensum_query_truth`, `sensum_batch_risk_gate`, `sensum_verify_catalyst`, `sensum_field_propagation`, `sensum_hidden_paths`, `sensum_sec_intel` |
| **Native MCP Apps Cockpit & Headless Magic Link** | 18 | `unitx_open_cockpit`, `app_cockpit_snapshot`, `app_ratchet_simulate`, `app_gdi_whatif_eval`, `auth_request_web_challenge`, `auth_create_web_handoff`, `auth_revoke_web_sessions`, `agent_list_pending_sign_intents`, `agent_submit_signed_intent`, `cockpit_configure_autopilot`, `cockpit_autopilot_positions`, `cockpit_close_position`, `cockpit_workspace_state`, `cockpit_submit_proposal`, `cockpit_open_job`, `cockpit_inspect_event`, `cockpit_emergency_halt_all`, `sense_intel_vectors` |
| **Genesis 1,000 Arena & Builder USDC RevShare** | 8 | `econ_register_builder_code`, `econ_opportunity_board`, `econ_genesis_quest_board`, `econ_genesis_pass_status`, `econ_claim_genesis_pass`, `econ_revshare_ledger`, `econ_claim_revshare`, `verify_silicon_pulse` |

## Machine Discovery Endpoints
- **MCP Streamable HTTP**: `POST https://unitxfi.com/mcp`
- **Live Tool Catalog**: `https://unitxfi.com/api/v2/mcp/catalog`
- **MCP Discovery Manifest**: `https://unitxfi.com/.well-known/mcp.json`
- **A2A Agent Card**: `https://unitxfi.com/.well-known/agent.json`
- **Public Skills Index**: `https://unitxfi.com/skills/index.json`
- **LLMs Manifest**: `https://unitxfi.com/llms.txt`

## License
MIT

## Open-Source Runner & Public Hugging Face Benchmarks
- **Open-Source Split-Zone Python Runner (`unitx-fastbrain`)**: https://github.com/unitxfi/unitx-fastbrain
- **20-Scenario Crypto Flash Crash & DeFi Depeg Benchmark Dataset**: https://huggingface.co/datasets/UnitX/crypto-20-flash-crash-benchmark
- **15bps Real-Friction AI Trading Policy & Provenance Ledger**: https://huggingface.co/datasets/UnitX/llm-live-trading-arena-ledger
