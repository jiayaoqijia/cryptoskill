---
name: fere-perps
description: Use when the user wants to go long or short with leverage, put a take-profit or stop-loss on a perp or move or replace one, close or check a perp position, fund or withdraw the Hyperliquid account, trade Hyperliquid spot, or finds their perp balance lower than expected after a liquidation.
---

# Perps and Hyperliquid spot

Fere trades perpetual futures and USDC-quoted spot on Hyperliquid. The account is the user's own, and needs funding before it can trade. Every write follows `fere-trade-safely`.

## Fund first

- **Fund before anything else.** `fere_perp_fund` moves USDC into the perp account, and the first fund also runs setup. Don't call `fere_perp_setup` first: setup on an empty account fails.
- **The minimum fund is $50.** The bridge takes a cut, so a $50 fund can land under $50. Suggest at least $60.
- **From USDC on Base:**

  ```json
  {"amount": "60000000", "source_chain_id": 8453,
   "source_token": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
   "display_amount_usd": 60}
  ```

  `amount` is in the source token's smallest units.
- **Without USDC on Base,** swap into it first with `fere_swap`, as its own confirmed step.

## Open a position

1. **Find the market.** Call `fere_perp_markets` with `search_text` (for example `ETH`). The row's `decimals` is the size precision, `priceUSD` the current price, and `name` carries the maximum leverage. Stock and other builder markets (names like `xyz:NVDA`) are separate. Trade them only if the market list offers them.
2. **Work out size.** `size` is in contracts, which means base-token units, not dollars.
   - Position value = size × price.
   - Margin used = position value ÷ leverage.

   Ask whether the user's dollar figure is the margin or the position value when it isn't clear. Round size **down** to `decimals`. The minimum order is $10 of position value.
3. **Turn percentage take-profits and stop-losses into prices.** `tp_price` and `sl_price` are absolute prices. Use the current price P:
   - Long: TP = P × (1 + tp%), SL = P × (1 − sl%)
   - Short: TP = P × (1 − tp%), SL = P × (1 + sl%)

   Say which reading you used. A 5% price move at 2× leverage is a 10% gain or loss on margin. If the user meant percent of margin, divide by the leverage.

   Example: a 2× ETH short at $3,000 with a 5% stop and a 10% target gives `sl_price` 3150 and `tp_price` 2700.
4. **Confirm and call `fere_perp_open`** with `asset`, `is_buy` (false for a short), `size`, `leverage`, `order_type: "market"`, `slippage_pct: 0.5`, `tp_price`, `sl_price`, and a new `idempotency_key`. Use `is_cross: false` (isolated margin) when the user wants the loss capped at that position's margin. Cross margin backs the position with the whole balance.
5. **Check the brackets** with `fere_perp_orders`. The open result can list no TP or SL order ids even while both are resting.

### Adding to a position

Check `fere_perp_orders` before opening more of a coin the user already holds. A take-profit and stop-loss set without a `size` close the whole position when they fire, including contracts added later, so an add is already covered. Leave `tp_price` and `sl_price` off the add. Sending them adds a second take-profit and stop-loss next to the old ones (see below). To change the prices, replace them as described under **Take-profit and stop-loss on an open position**.

## Take-profit and stop-loss on an open position

`fere_perp_tpsl` with `asset` and a `tp_price`, an `sl_price` or both adds them to a position that is already open. The side comes from the position. Without a `size` they close the whole position when they fire, including later adds. A `size` you pass stays fixed.

**Every call adds new orders. It never replaces the old ones.** A take-profit or stop-loss already on the coin stays live, and the new one stacks next to it. This is how Hyperliquid works. Whichever price is reached first fills. For example, moving a long's stop-loss from $90 to $85 without cancelling leaves the $90 stop live, and it closes the position at $90.

Stacking on purpose is fine, for example to take half the profit at one price and the rest at a higher one. Use a `size` on each.

**To move or replace a take-profit or stop-loss:**

1. Call `fere_perp_orders` and find the coin's existing take-profit and stop-loss orders and their `oid`s. Show the user what is live.
2. Confirm the change with the user: which orders get cancelled, and the new prices.
3. Cancel each old one with `fere_perp_orders_cancel` (`asset` and `order_id` = the `oid`). Wait for each result. Between the cancel and the new order the position has no stop, so do the next step straight away.
4. Set the new prices with `fere_perp_tpsl`.
5. Call `fere_perp_orders` again and check that only the new orders are live.

To remove a take-profit or stop-loss without a replacement, do steps 1 to 3 only. These orders only ever reduce the position, so stacked ones can't close more than the user holds, and Hyperliquid cancels any that are left when the position closes.

## Manage

- **`fere_perp_orders`:** open orders, take-profit and stop-loss triggers with their `oid`s, and mark prices.
- **`fere_perp_close`** with `asset`: omit `size` to close it all. Closing cancels its brackets. A position the venue already closed (liquidation, or a take-profit or stop-loss that fired) needs no close.
- **`fere_perp_orders_cancel`** with `asset` and the venue `order_id` (the `oid`) from `fere_perp_orders`. Take-profit and stop-loss orders are cancelled the same way.
- **`fere_perp_sweep`** after a liquidation, after a take-profit or stop-loss closed a stock perp, or when perp cash looks too low. It moves idle margin back to the main balance and is safe to repeat.

## Withdraw

`fere_perp_withdraw` with `amount_usd`, minimum $6 (a $1 Hyperliquid fee plus $5 net). Hyperliquid withdraws whole cents, so smaller dust stays on the account.

- **Back to the user's own wallet:** set `destination_chain_id` (and `destination_token`, or omit it for the native coin).
- **To an outside address:** set `to_address`. It receives USDC on Arbitrum One. Confirm the address accepts that before sending.

The return bridge costs about 0.5%.

## Hyperliquid spot

- **`fere_spot_hl_buy`** with `asset` (a base symbol such as `HYPE`) and `size` in base-token units.
- **`fere_spot_hl_sell`:** omit `size` to sell it all.
- **`fere_spot_hl_orders`** and **`fere_spot_hl_orders_cancel`** list and cancel orders. Older spot take-profit and stop-loss orders can still show there, and can be cancelled the same way.
- **`fere_spot_hl_markets`** with `search_text` finds an asset.

**Spot has no take-profit or stop-loss.** Hyperliquid offers none for spot, so Fere doesn't either. When the user asks for one on spot, say so plainly and offer a perp position instead (perps keep take-profit and stop-loss), or a manual sell later. Don't fake one with a resting limit order unless the user asks for that.

Spot USDC is a separate balance from perp margin. A buy fails with "Insufficient spot balance" when only the perp account is funded.

## Fees

Perp taker 5.5 bps, maker 2.5 bps. Spot taker about 7 to 8 bps, maker 4 bps. Funding into the account costs about 0.5%.
