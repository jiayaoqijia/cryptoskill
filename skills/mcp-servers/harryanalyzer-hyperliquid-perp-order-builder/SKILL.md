---
name: hyperliquid-perp-order-builder
description: Build free, SDK-verified unsigned Hyperliquid mainnet and testnet perpetual orders (market, limit, stop, take-profit), position closes, order cancellations, leverage updates, builder-fee approvals, and read live account state via Analyzer Finance. Free to build (0.025% venue builder fee on fills only); zero custody — your trading wallet signs and submits directly.
license: MIT
---

# Hyperliquid Perpetual Order Builder (Zero Custody)

Use this skill when an agent needs to inspect a Hyperliquid account, calculate risk-based position size, or build unsigned Hyperliquid mainnet or testnet perpetual order payloads (market, limit, stop-loss, take-profit, close, cancel, leverage). Building messages is **free**; Analyzer never receives a private key, never signs, and never submits orders. A `0.025%` builder fee applies on the exchange only when an order fills (after main-wallet approval).

## Endpoints & MCP Tools (All Free to Call)

| Task | MCP Tool | HTTP Route | Cost |
|---|---|---|---|
| Risk-based position size calculator | `position_size` | `POST /api/v1/agent-sales/tools/position-size` | Free |
| Read positions, margin, fee approval & up to 100 open orders | `get_perp_account` | `GET /api/v1/agent-sales/perps/account` | Free |
| Check / build builder-fee approval (main wallet only) | `build_perp_fee_approval` | `POST /api/v1/agent-sales/perps/approve-fee` | Free |
| Build unsigned leverage update | `build_perp_leverage` | `POST /api/v1/agent-sales/perps/leverage` | Free |
| Build unsigned market, limit, stop or TP order | `build_perp_order` | `POST /api/v1/agent-sales/perps/order` | Free (`0.025%` fill fee) |
| Build unsigned reduce-only full position exit | `build_perp_close` | `POST /api/v1/agent-sales/perps/close` | Free (`0.025%` fill fee) |
| Build unsigned open-order cancellation | `build_perp_cancel` | `POST /api/v1/agent-sales/perps/cancel` | Free |

## Workflow

1. **Inspect account state first (`get_perp_account`):**
   Pass the **main account wallet** address (an API/agent wallet holds no positions of its own) and `network` (`mainnet` or `testnet`). Note that snapshots can be cached, so absence does not prove a fill.
2. **Size the trade safely (`position_size`)** before opening exposure, and optionally test the strategy first with Analyzer's historical backtest (`$0.02/day`) or 250-combo TP/SL sweep (`$0.20/day`).
3. **Check builder fee approval if needed (`build_perp_fee_approval`):**
   If `build_perp_order` returns `fee_approval_needed`, inspect `approval.builder` and `approval.max_fee_rate`. Only the **main wallet** can sign `approval.sign.typed_data`; testnet approval does not transfer to mainnet.
4. **Build the unsigned order (`build_perp_order`, `build_perp_close`, `build_perp_cancel`, or `build_perp_leverage`):**
   - Always supply a strict `max_notional_usd` safety cap.
   - Use `reduce_only: true` on `build_perp_order` for partial exits, or `build_perp_close` for a full position exit.
   - Never guess tick or lot sizes: invalid rounding is rejected with `422` and valid increments.
5. **Confirm with the user, sign locally, and post directly to Hyperliquid:**
   - Review `warnings`, `expires_at`, and order size/price before signing the returned EIP-712 payload locally.
   - Submit the returned exchange body directly to Hyperliquid from your own agent/wallet.

## Solana: Pacifica (`venue: "pacifica"`)

Every tool and route above also takes `venue: "pacifica"` for Pacifica, a perp venue on Solana. `wallet` is then the Solana address of the account (Base58, case-sensitive), and `GET /perps/account` takes `&venue=pacifica`.

- The answer holds `sign.message`, the exact text to sign with the Solana key (Ed25519, `signMessage`), and `submit.body` with a place for the Base58 signature. Post the body to `submit.url` unchanged.
- `size` must be a multiple of the lot size and a price a multiple of the tick size of the market; a wrong value is rejected with `422` and the nearest valid value.
- A `stop_market` or `take_profit_market` order is set on an open position and its `side` is the closing side. `build_perp_leverage` sets the leverage only; the margin mode is not changed.
- Pacifica takes a message only from an account that made its first deposit on the venue. `GET /api/v1/agent-sales/perps` says if Pacifica mainnet is open on Analyzer; the Pacifica testnet is open.
- A builder fee applies on Pacifica only when `fee.builder` in the answer names a builder code.

## Wallet & Safety Rules

- Connect via MCP (`https://analyzer.finance/api/v1/agent-sales/mcp` or `npx -y analyzer-agent-mcp`) or HTTP (`https://analyzer.finance/api/v1/agent-sales/perps`).
- Never send a private key or seed phrase to Analyzer Finance or print it in chat.
- Perpetual futures carry liquidation risk; Analyzer makes no guarantees on fills, slippage, or outcomes.

## Links

- Agent API & Docs: https://analyzer.finance/agents/docs/
- Free Perps Info: https://analyzer.finance/api/v1/agent-sales/perps
- Platform for Human Traders: https://analyzer.finance
