---
name: fere-options
description: Use when the user wants to trade crypto options on Derive, such as buying or selling (writing) calls and puts, looking up expiries, strikes, an option chain, implied volatility or greeks, closing an option position or cancelling an option order, or funding, moving or withdrawing options collateral.
---

# Options on Derive

Fere trades crypto options on [Derive](https://www.derive.xyz): calls and puts on ETH, BTC and other assets, with limit or market orders. Each user gets their own Derive account, owned by their Fere wallet. Every write follows `fere-trade-safely`.

## How Derive is organised

- **Risk universes.** Collateral is USDC, held per universe. PRIME trades ETH and BTC options. Other underlyings sit in other universes (such as MIDCAP, ALT and RWA). `fere_options_universes` lists them, which underlyings each trades, the minimum first deposit, and whether the user has a funded account in each.
- **Collateral in one universe backs only that universe.** USDC in PRIME doesn't back a position elsewhere. Margin and liquidation are checked per universe.
- **Instruments** are named `CUR-YYYYMMDD-STRIKE-C|P`, for example `ETH-20270625-4000-C` (C = call, P = put). Options expire at **08:00 UTC** on that date and settle in cash.
- **`amount` is in contracts.** One contract is one unit of the underlying. Prices are the premium in USDC per contract. Both are strings, such as `"0.1"` and `"85.5"`.

## Fund first

1. **Check the account.** `fere_options_account` shows collateral, free collateral and margin per universe. `fere_options_setup_status` shows which universes are set up.
2. **Fund the instrument's universe** with `fere_options_fund`: `universe` (such as `"PRIME"`), `amount` in USDC's smallest units (6 decimals: `"20000000"` is $20), `display_amount_usd`, and a new `idempotency_key`. It takes USDC from the user's Base wallet.
   - The first deposit into a universe opens its account. Each deposit must be at least **$15** after swap and bridge costs, so suggest $20 or more.
   - Without USDC on Base, swap into it first with `fere_swap`, as its own confirmed step.
3. **Wait until the universe is active.** A deposit usually lands in a few minutes. While it's `creating`, follow the `next_step` from `fere_options_setup_status` (`live: true` shows money Derive already holds for it). Don't fund that universe again until it's active.

Funding rules:

- **One top-up at a time.** While an earlier deposit is still being credited, another is refused with "Another deposit to your options account is still being credited". Nothing moved. Try again in a few minutes.
- **"Options funding not confirmed yet" with `money_sent: true`** means the money is in flight, not lost. Fere keeps checking and the action turns into a success once Derive credits it. Don't fund again. With `money_sent: false`, nothing left the wallet.
- **Money already in another universe:** move it with `fere_options_transfer` (`from_universe`, `to_universe`, `amount_usdc`) instead of a new deposit. Only collateral not needed as margin can move.
- **`fere_options_setup`** repairs an unfinished setup. Call it only when `fere_options_setup_status` shows an error or its `next_step` asks for it. It sends no new money.

Note the units: `fere_options_fund` takes `amount` in smallest units, but `fere_options_transfer` and `fere_options_withdraw` take `amount_usdc` in plain USDC (`"10"` is $10), or `"all"`.

## Trade

1. **Find the instrument.** `fere_options_markets` with `currency` (such as `"ETH"`) lists expiries and instruments. `fere_options_chain` with `currency` and `expiry` (YYYYMMDD) shows the mark price, best bid and ask, implied volatility and greeks per strike. Narrow it with `strike_min`, `strike_max` and `type` (`"call"` or `"put"`). When the user names a day ("Friday", "end of month"), pick the matching expiry and say the date.
2. **Show the price.** Give the mark and the bid and ask for the instrument before proposing an order.
3. **Quote it.** `fere_options_quote` with `instrument_name`, `direction`, `amount`, `order_type` and `limit_price` returns the fee and the margin before and after, without placing anything. **Always quote a sell** and show the user the margin it uses.
4. **Confirm.** Name the instrument (underlying, expiry date, strike, call or put), buy or sell, contracts, limit or market and the price, the premium in USD (contracts × price), the fee, and for a sell the margin it uses.
5. **Place it** with `fere_options_order`: `instrument_name`, `direction`, `amount`, `order_type`, `limit_price` (for a limit), and a new `client_order_id`. Limit orders rest until filled or cancelled (`time_in_force` defaults to `gtc`). Market orders fill now within a small slippage limit, or are cancelled.

### Reading the result

- **`status: success`** means Derive took the order. Its state is in `order_status`: `open`, `filled`, `cancelled`, `expired` or `rejected`. A market order Derive cancelled unfilled is `success` with `order_status: cancelled` and `filled_amount: 0`. Nothing traded, so say so.
- **`status: unconfirmed`** means Derive didn't answer in time. The order may be live. Check `fere_options_orders` and `fere_options_positions` before doing anything else.
- **`universe_unfunded`:** the instrument's universe has no collateral. Name the universe and offer the two ways in: `fere_options_fund`, or `fere_options_transfer` from another universe.
- **Size, price step and expiry limits:** Derive sets a minimum size and price step per instrument, and refuses an instrument too close to expiry. Relay the message and suggest a valid size or a later expiry.
- **Region:** Derive isn't available in some countries. If the error says so, tell the user. Nothing was sent.
- **`Restricted Access only for now`** (`restricted_access`): options aren't open to this account yet. Say so and stop.

### Retrying an order

`fere_options_order` and `fere_options_close` take `client_order_id` instead of `idempotency_key`. Sending the same order again with the same id never places a second one: it returns the first order's result (`status: replay`). If the first order **failed**, the repeat fails the same way, so a real second try needs a new `client_order_id`, and a new yes.

## Selling options

Selling (writing) a call or put collects the premium up front, but the loss can be much larger than the premium.

- A sold option needs margin in its universe. Quote it first and show the margin before and after.
- Say plainly that a short option can lose more than the premium received.
- If a universe's collateral falls below its maintenance margin, Derive liquidates positions there, with a fee. Suggest keeping spare collateral, and check `margin_warning` on `fere_options_account`.

## Manage

- **`fere_options_positions`:** side, contracts, average and mark price, unrealized PnL, greeks and liquidation price, by universe.
- **`fere_options_orders`:** open orders across universes.
- **`fere_options_close`** with `instrument_name`: a reduce-only order in the opposite direction (a long is sold, a short bought back). Omit `amount` to close it all. It's a market order unless you pass `order_type: "limit"` and `limit_price`. Use this, not a new opposite `fere_options_order`.
- **`fere_options_orders_cancel`** with `order_id` or `client_order_id` from `fere_options_orders`. **With no id it cancels every open order** (in `universe` if given, otherwise everywhere), so leave the id out only when the user asked to cancel everything.
- An option that reaches expiry settles in cash at 08:00 UTC. There is nothing to close.

## Withdraw

`fere_options_withdraw` with `amount_usdc` (plain USDC, or `"all"`) and a new `idempotency_key`. Omit `universe` to withdraw from every universe. Collateral that open positions or orders use can't be withdrawn.

- The result has `status: submitted` once Derive takes the withdrawal. Derive settles withdrawals in batches, so the USDC can take up to about two hours to land back in the user's Base wallet. Say that it's on its way, not that it has arrived.
- Derive takes a small withdrawal fee from the amount.
