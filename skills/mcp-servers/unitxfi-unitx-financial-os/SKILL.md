---
name: unitx-financial-os
description: "Connect to UnitX Non-Custodial AI Trading & Risk Cockpit MCP (62 live tools) for Hyperliquid 6D wallet loss audits & two-phase ratchet liquidation shields, 15bps real-friction crypto strategy backtesting, Polymarket CLOB V2 mispricing & Kelly/Brier auditing, Base 0bps spot & B20 programmable US stock portfolios (NVDAc/TSLAc/AAPLc), Phi-GDI tail-risk stress tests, and gasless headless-wallet Magic Link Cockpit login."
---

# UnitX Non-Custodial AI Trading & Risk Cockpit MCP (`https://unitxfi.com/mcp`)

Connect directly via Streamable HTTP MCP at `https://unitxfi.com/mcp` (zero local build, zero login required for all diagnostic, market-scanning, stress-testing, and backtesting operators).

## Recommended 3-Step Agent Workflow
1. **Run Zero-Auth Quantitative Proof First**: Call `sense_audit_wallet`, `hl_guard_status`, `simulate_backtest_policy`, `gdi_stress_test`, `poly_scan_radar`, `poly_evaluate_bet`, `sense_pixel_universe`, or `base_programmable_stock_portfolio` immediately with zero API keys to deliver concrete metrics.
2. **Open Native Cockpit UI**: Call `unitx_open_cockpit` to render live risk telemetry, equity curves, and Ratchet Path Studio in MCP Apps-enabled clients.
3. **Gasless Headless-Wallet Magic Link Handoff**: For CLI / headless agent wallets (such as OKX Agentic Wallet), call `auth_request_web_challenge` -> local gasless EIP-191 `personal_sign` -> `auth_create_web_handoff` to open `https://unitxfi.com/app/#/cockpit` pre-authenticated without MetaMask or browser extensions.
