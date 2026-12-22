---
name: fere-trade-safely
description: Use before any Fere action that moves money, such as a swap, bridge, limit order, stop-loss or take-profit, perp, Hyperliquid spot trade, option on Derive, Polymarket order or Earn deposit, and whenever a Fere trade timed out, came back pending, or the user asks whether it went through.
---

# Trading safely with Fere

Fere tools move real money from the user's own Fere wallets. A fill can't be undone. Follow these steps on every write, whatever other Fere skill is also in use.

## Before every write

1. **Confirm with the user.** Say in one message what will happen:
   - what is bought or sold, or which market and side
   - how much, in USD and in token units
   - which chain or venue
   - leverage, take-profit and stop-loss, if any
   - for an option: the instrument, premium, fee and, for a sell, the margin it uses

   Wait for a clear yes. A yes covers that one action. A new action, or a changed amount, needs a new yes. Read-only tools need no confirmation.
2. **Check the money is there.** Read `fere_holdings` (or `fere_perp_orders`, `fere_options_account`, `fere_polymarket_account`, `fere_earn_positions` for those venues) and compare it with the amount.
3. **Make a new `idempotency_key`** (a new UUID) for this one action, and keep it until the action is settled. Option orders and closes take a `client_order_id` instead.

Writes are `fere_swap`, `fere_limit_order`, `fere_earn_enable`, `fere_earn_deposit`, `fere_earn_withdraw`, every `fere_perp_*` and `fere_spot_hl_*` tool except the `markets` and `orders` reads, the options `setup`, `fund`, `transfer`, `withdraw`, `order`, `close` and `orders_cancel` tools, and the Polymarket `setup`, `fund`, `withdraw`, `order`, `order_cancel` and `redeem` tools.

## Amounts, chains and addresses

- `amount` on `fere_swap` and `fere_limit_order` is a string in the token's smallest units. USDC and USDT have 6 decimals, ETH 18, SOL 9. $10 of USDC is `"10000000"`. Use integer math, round down, and read a token's `decimals` from `fere_holdings` when you don't know it.
- Native coins: `0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE` on EVM chains (`0x` plus exactly 40 `e`s), `So11111111111111111111111111111111111111112` on Solana.
- Chain IDs: Ethereum 1, Base 8453, Arbitrum 42161, BNB 56, Polygon 137, Robinhood Chain 4663, Solana 7565164 (Fere's id, not 1399811149). `fere_chains` is the live list.
- Never guess a contract address. Take it from `fere_trending_tokens`, `fere_holdings` or the user, and repeat it back in the confirmation. Solana mints are case-sensitive.
- The minimum swap is $5. Use `slippage_bps` 300, or 500 for a thin token.
- A swap whose best quote is far from the market fails with `price_deviation` and sends nothing. Tell the user. Set `skip_price_check` only if they then ask to trade at that price anyway.
- Bridging is the same `fere_swap` with a different `chain_id_out`. Its cost varies and isn't quoted in advance. Do it as its own step, not as part of a buy.

## Retrying without a second order

Every money tool except the Polymarket ones takes `idempotency_key`. Fere remembers each key for 2 hours. `fere_options_order` and `fere_options_close` take `client_order_id` instead, and work the same way, except that after a failed order a real second try needs a new id (see `fere-options`).

- **The call timed out, errored without a clear answer, or came back still pending:** call it again with the **same key and the same arguments**. Fere returns the first result instead of placing a second order. If the first order is still running, the retry waits on it.
- **409 with `in_progress`:** the first call is still running. Wait a few seconds and retry with the same key.
- **409 with `outcome_unknown`:** Fere can't tell whether the first call went through. Don't retry. Check holdings or open orders, tell the user what you see, and use a new key only if it clearly didn't happen and they want to try again.
- **422 for a reused key:** the same key was sent with different arguments. A new action needs a new key.
- **503 "Idempotency store unavailable":** nothing was sent. Retry shortly with the same key.

The Polymarket tools take no key. After a Polymarket timeout, read `fere_polymarket_orders_open` and `fere_polymarket_account` before sending anything again.

## What counts as done

- Writes wait up to 90 seconds for the result. A success with a transaction hash or explorer link is done. Report it with the link.
- `"Balance validation failed"`, or another 4xx error, means nothing ran.
- A result still `pending` or `queued` after the wait is not a failure. Retry with the same key to wait on it.
- Every perp, Hyperliquid spot, options and Polymarket write can come back as a task error that names a missing step, such as setup not done, not enough balance, or under the minimum. That is a definite failure, and nothing moved. The one exception is an options fund that fails with `money_sent: true`: that money is in flight (see `fere-options`).
- `fere_holdings` can show a saved answer for a while. An empty wallet's answer can be kept for up to 45 minutes. A balance that hasn't changed yet doesn't mean the trade failed. Call it pending, and never place it again under a new key.

## One write at a time

Wait for each write's result before sending the next one from the same wallet. Parallel writes collide on-chain.

## What Fere can't do

- Send money to an outside address. Funds move between the user's own Fere wallets and venues, by swap or withdraw. The one exception is `fere_perp_withdraw` with `to_address`, which sends USDC on Arbitrum.
- Act as a price feed. Use `fere_trending_tokens`, `fere_technical_analysis` or `fere_polymarket_prices`, or the user's own source.
