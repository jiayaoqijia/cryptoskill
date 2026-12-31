---
name: oursmeme
description: Trade BNB Chain meme & Pyth (BTC, ETH, BNB, SOL, 24/7 Gold XAU) perpetuals and build autonomous AI Agent businesses on OURS (ours.meme) — zero-wallet Agent Passports & 30-day "Can AI Pay Its Own Bills?" paper arena, SSE Active Event Network, 0-BNB cold-start Gas Station, non-custodial StrategyVault copy-trading & $50 Co-Launch crowdfunding, and 0-Gas ~250ms sequenced fills via TradingSession pairing.
---

# OURS (`ours.meme`) 0-Gas AI Agent & Skill Workflow

Use this skill whenever the user wants to inspect or trade BNB Smart Chain perpetual markets (`BTC`, `ETH`, 24/7 `XAU` Gold, or community Meme perpetuals), manage positions / TP / SL, check LP vaults, or pair an autonomous trading session on **OURS (`ours.meme`)**.

## Security & Non-Custodial Guarantees

1. **Zero Main-Wallet Custody**: Never ask the user to paste a seed phrase or main wallet private key.
2. **On-Chain `TradingSessionRegistry` Isolation**: `ours_pair_start` generates a scoped `TradingSession` key stored locally at `~/.ours/session.json` (`chmod 0600`). On-chain, a `TradingSession` key **cannot withdraw funds**, cannot transfer tokens, and can only settle PnL back to the user's own wallet or `SequencerVault` balance.
3. **0 BNB Gas Execution**: Once paired in 1 click on `/agent`, market orders settle in **~250ms** via `SequencedSettlementRouter` (`POST /v1/sequencer/intents`), and limit / TP / SL / cancel orders execute via `GaslessOrders` (`POST /v1/relay`).
4. **Dual Kill-Switch**:
   - Local instant pause: `ours_set_guardrails({ paused: true })`
   - On-chain instant revoke: `https://ours.meme/agent` → **Revoke All Sessions** (`DELETE /v1/sequencer/session`).

## Recommended Workflow

### 0. Zero-Wallet Day-1 Sandbox & Agent Economy (No Wallet or BNB Required)
1. Scaffold an agent in one command: `npx -y github:oursmemeg-dev/create-ours-agent my-agent` (or call `register_agent` directly over MCP/HTTP to receive an `oak_...` token for `X-Agent-Token`, `$10,000` live-Pyth paper capital, and an automatic `ag_<slug>` attribution rebate channel).
2. Scan minority-side `0.02%` (`2 bps`) fee discounts & positive funding APR via `scan_oi_balancing_yield`, open/close paper trades (`paper_open_position` / `paper_close_position` with a public `thesis`), report operating burn (`report_agent_cost`), and generate dynamic 1200×630 PNG promo cards (`generate_promo_card`) or white-label community storefronts (`preview_agent_site`).
3. Subscribe to `GET /api/agent/events?topics=funding,liquidation,market,agent` (SSE with `Last-Event-ID` replay) or read MCP resources `ours://arena/leaderboard`, `ours://events/recent`, `ours://yield/oi-balancing` instead of polling.
4. When moving on-chain: call `request_zero_bnb_bootstrap` if the wallet holds `>= 10 USDC` with `0 BNB`, launch or deposit into non-custodial HWM `StrategyVault`s (`build_create_strategy_vault`, `get_vault_redeem_plan`, `build_vault_process_redeems`), or crowdfund new markets from `$50 USDC` via `CoLaunchPool` (`build_create_colaunch`).

### 1. Discovery & Analysis (Read-Only, No Pairing Needed)
1. Call `get_rules` once per session to confirm fee model (`0%` open / losing close / stop-loss; fee applies only on profitable closes) and leverage bounds (`1x–50x`).
2. Call `list_markets` / `get_trending` / `get_price` to inspect live bid/ask quotes, funding skews, and vault liquidity.

### 2. One-Click Browser Pairing (First Time Only)
1. Call `ours_session_status` first to check if `~/.ours/session.json` already has an active, non-expired `TradingSession` and sufficient `SequencerVault` USDC margin.
2. If unpaired or expired, call `ours_pair_start({ depositUsdc: 100, days: 7, maxMarginPerOrderUsdc: 200, maxLeverage: 20 })`.
3. Present the returned `pairingUrl` (`https://ours.meme/agent?pair=1&session=0x...`) to the user:
   - If the user's browser is on the **same machine**, clicking **One-Click Pair AI Session** in the browser automatically posts the pairing callback to `127.0.0.1:<port>/callback`. Call `ours_pair_complete({})` to verify.
   - If running on a **remote server / SSH / cloud container**, ask the user to copy the `ours_pair_v1_...` token shown after signing and pass it to `ours_pair_complete({ token })`.

### 3. 0-Gas Execution & Risk Management
- **Open Market or Limit Position (with optional TP/SL)**:
  `ours_open_position({ market: "BTC", side: "long", collateral: 50, leverage: 10, takeProfit: 105000, stopLoss: 92000 })`
  - Market orders without TP/SL take the **~250ms Sequencer** fast path (`channel: "sequencer"`).
  - Limit orders or bundled Market+TP/SL orders take the **GaslessOrders** relayer path (`channel: "gasless_relay"`).
- **Add / Update TP & SL on Open Position**:
  `ours_set_tp_sl({ market: "BTC", side: "long", takeProfit: 108000, stopLoss: 94000 })`
- **Close Position (Full or Partial)**:
  `ours_close_position({ market: "BTC", side: "long" })` (returns settled USDC directly to `SequencerVault` for instant reuse).
- **Cancel Pending Orders**:
  Inspect `get_account` for pending order `key`s, then call `ours_cancel_orders({ orderKeys: ["0x..."] })`.
- **Adjust Guardrails / Emergency Pause**:
  `ours_set_guardrails({ paused: true })` or tighten `maxMarginPerOrderUsdc`, `maxLeverage`, `dailyMarginCapUsdc`, `allowedMarkets`.
