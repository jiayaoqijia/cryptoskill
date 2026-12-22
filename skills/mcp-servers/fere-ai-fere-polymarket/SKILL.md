---
name: fere-polymarket
description: Use when the user asks about prediction markets or Polymarket, such as finding markets that close soon or are trending, checking the odds, betting on an outcome, selling or cancelling, redeeming winnings, or funding and withdrawing their Polymarket balance.
---

# Polymarket

Fere trades Polymarket from the user's own Polymarket wallet (a Safe), through 12 `fere_polymarket_*` tools. Every write follows `fere-trade-safely`.

**The Polymarket tools take no `idempotency_key`.** After a timeout or an unclear answer, read `fere_polymarket_orders_open` and `fere_polymarket_account` before sending anything again.

## Account and funding

- **Start with `fere_polymarket_account`.** It returns:
  - setup state and the deposit addresses
  - open orders and positions
  - Safe cash, realized P&L and volume

  It also finishes setup when that's pending. Call `fere_polymarket_setup` only if the account says setup is missing. `status: queued` means setup is running and can take a few minutes, so check the account again rather than calling setup twice.
- **To fund it,** send USDC to the account's `deposit_addresses`. Use `fere_polymarket_fund` (a bridge from the user's Fere wallet, `amount` as a decimal string such as `"10"`, plus `chain` and `token`) only when the user asks for that.
- **To withdraw,** use `fere_polymarket_withdraw` with `amount` and `chain`. It lands in the user's Fere wallet on that chain. Confirm both first.

## Find markets

`fere_polymarket_markets` with a `feed`:

| Feed | Use for |
|---|---|
| `closing` | Markets that end soon. `hours` sets the window, for example `hours: 2`. |
| `trending` | The most active markets. |
| `easy_wins` | Outcomes priced as near-certain. |
| `arbitrage` | Mispriced sets of outcomes. |
| `public` | The public feed. |

Narrow it with `categories` (`sports`, `politics`, `finance` and so on), `text_query`, `sort_by` and `limit`. For one event, `fere_polymarket_markets_for_event` with `event_slug` returns every outcome with live prices. `fere_polymarket_whale_data` shows large traders on one event. These discovery tools need Agent Builder access (see `fere-getting-started`).

Feed prices can be an hour old. **Always call `fere_polymarket_prices`** (up to 20 `token_ids`) for the live bid and ask before deciding or ordering.

## Order

Call `fere_polymarket_order` with:

- **`token_id`** (preferred), or `event_slug` plus `outcome` for a multi-outcome event
- **`outcome_token`:** `YES` or `NO`
- **`side`:** `BUY` to enter, `SELL` to exit a position you hold. SELL doesn't mean betting on NO.
- **`price`:** the worst price you accept, 0.01 to 0.99. BUY is a ceiling, SELL a floor. It isn't the fill price.
- **`order_type`:**
  - `FOK` fills all now or cancels. Use it for "buy now".
  - `FAK` fills what it can and cancels the rest.
  - `GTC` rests on the book; one that crosses the spread fills at once.
  - `GTD` is a `GTC` with `expiration_seconds`.
- **`amount`** for FOK and FAK: USD on BUY, shares on SELL. **`size`** for GTC and GTD: shares.
- **`take_profit_price`** (BUY only) places a GTC sell after the fill.

Rules:

- There is no market order. For an immediate fill, price at or a cent above the live best ask (BUY), or at or a cent below the best bid (SELL).
- The minimum is $5 notional. A SELL priced near 0.01 falls under it and is rejected.
- Taker fees can be several percent on some markets, sports in particular.

## "Buy the likely winner of markets closing soon"

1. Call `fere_polymarket_markets` with `feed: "closing"` and `hours` set to the user's window.
2. Call `fere_polymarket_prices` for every outcome of those markets.
3. The likely winner is the outcome with the higher live price. Show each market, the side, its live ask, and the payout per $1 (1 ÷ ask).
4. Say plainly that a 0.95 favourite pays about 5% if right and loses the whole stake if wrong.
5. After the user's yes, place one `FOK` BUY per market with `amount` set to the stake (at least `"5"`) and `price` at the live ask. Wait for each result before the next.

## Cancel and redeem

- **`fere_polymarket_order_cancel`** with `mode`:
  - `single` with `order_id`
  - `by_market` with `market_id`
  - `all`
- **`fere_polymarket_redeem`** with `event_slug` (and `outcome` for a multi-outcome event) after a market resolves. With a raw `condition_id`, also pass `negative_risk`. If redeem times out, check that the market has resolved, then retry.
