# Security Policy

## Non-Custodial Architecture
- UnitX MCP (`https://unitxfi.com/mcp`) is **100% non-custodial**.
- Read-only research, backtesting, Φ-GDI stress testing, Sensum PIT fact-checking, and Polymarket/Hyperliquid market scanning require **zero API keys and zero wallet permissions**.
- Live execution tools (`hl.execute_order`, `poly.clob_order`, `policy.mount_executor`) require explicit user EIP-712 wallet signatures and enforce an architectural **Hard Risk Cage** (max leverage, max notional per order, daily cap, emergency kill switch) with **zero withdrawal capability**.

## Reporting a Vulnerability
Please report security issues privately via https://unitxfi.com/.well-known/security.txt or contact `security@unitxfi.com`. Do not open public issues for active security vulnerabilities.
