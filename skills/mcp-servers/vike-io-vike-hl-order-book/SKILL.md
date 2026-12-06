---
name: vike-hl-order-book
description: Where are the big resting orders on a Hyperliquid coin, are they real, and is a squeeze building? The order book at any 5-minute point since July 2026 (perp or spot), order walls of $1M+ and what became of each (filled, or pulled before price got there), whether one wallet keeps pulling its walls, resting orders, take-profits and stops clustered by price, which wallet cohorts own the bids and asks, the squeeze map of stops and liquidations against a thin book (with stop-losses and take-profits apart), and resting stops per price hour by hour. Use when the user asks "where are the big orders on BTC" / "is this wall on ETH real or a spoof" / "is a short squeeze building on HYPE" / "who is bidding SOL, whales or small wallets" / "show the Hyperliquid order book at 14:00 yesterday" / "does this wallet spoof" / "where did BTC stop-losses sit over the last day".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-order-book

One command, `hl orders`, in nine views. All read Hyperliquid's own order snapshots (every 5 minutes since 2026-10-23, the price-level book since 2026-11-13; about every 12 minutes before), so an order that lived less than a snapshot can be missing. Symbols are upper case; a HIP-3 market is `dex:NAME`; a spot pair is `HYPE/USDC` with `--market spot`.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_orders` tool with `view` (`book`, `walls`, `order_stats`, `squeeze`, `stop_history`, `clusters`, `book_cohorts`, `open`, `wallet`) and that view's parameters, named as the CLI flags in snake case (`--min-usd` -> `min_usd`).
2. **CLI:**
   ```bash
   S=BTC
   vike-data hl orders --view book --symbol $S --levels 20 --json                  # the book now, price levels best first
   vike-data hl orders --view walls --symbol $S --json                             # orders of $1M+ last seen in the past 24 h, with outcome
   vike-data hl orders --view walls --symbol $S --outcome pulled --json            # only the ones pulled with no fill (page on, see below)
   vike-data hl orders --view order_stats --address 0x31dea2516beee92135b96f464eeec3cf292a13f2 --json   # one wallet's walls of $100k+ over 7 days
   vike-data hl orders --view squeeze --symbol $S --json                           # per price bucket: book, stops, liquidations, pressure
   vike-data hl orders --view squeeze --symbol $S --detail full --json             # the same with stop-losses and take-profits apart
   vike-data hl orders --view stop_history --symbol $S --json                      # resting stops per stored hour and price, the last 12 hours
   vike-data hl orders --view clusters --symbol ETH --range-pct 5 --step-bps 50 --json   # resting orders, take-profits and stops by price
   vike-data hl orders --view book_cohorts --symbol $S --json                      # which cohorts own the book within 2 % of the mid, per hour
   vike-data hl orders --view open --symbol ETH --cohort-axis size --cohort "4x whale" --limit 50 --json   # one cohort's resting orders
   ```
   A past moment: `--at 2026-12-01T14:00:00Z` on `book`, `open`, `clusters` and `squeeze` (floored to 5 minutes; not before 2026-07-29, `book` 2026-07-28; within the last 7 days `book` and `open` answer that moment itself, `source` `l4_tick`). Spot: `--market spot --symbol HYPE/USDC` on `book`, `open`, `clusters`, `walls`, `book_cohorts` and `order_stats` (`squeeze` is perp only).
3. **curl:** send `X-API-KEY: $TOKEN` (the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json`; `vike-core` says how to get an anonymous token). Query parameters are the snake-case names.
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/symbols/BTC/book?levels=20" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/walls?symbol=BTC&outcome=pulled" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/symbols/BTC/squeeze-map" -H "X-API-KEY: $TOKEN"
   ```
   The other views: `/v1/hyperliquid/symbols/{symbol}/squeeze-map?detail=full`, `/symbols/{symbol}/stop-history`, `/v1/hyperliquid/wallets/{address}/order-stats`, `/symbols/{symbol}/order-clusters`, `/symbols/{symbol}/book-cohorts`, `/orders?symbol=`, `/wallets/{address}/orders`.

## Example questions

| Ask | Run |
|---|---|
| "Where are the big orders on BTC?" | `--view walls --symbol BTC` (or `--view clusters` for the shape) |
| "Is that ETH wall a spoof?" | `--view walls --symbol ETH --outcome pulled`, then `--view order_stats --address <owner>` |
| "Is a squeeze building on HYPE?" | `--view squeeze --symbol HYPE` |
| "Where did BTC stops sit overnight?" | `--view stop_history --symbol BTC --from 2026-12-01T00:00:00Z` |
| "Are whales or small wallets bidding SOL?" | `--view book_cohorts --symbol SOL` |
| "BTC order book yesterday at 14:00" | `--view book --symbol BTC --at 2026-12-01T14:00:00Z` |

## Reading each view

- **`book`**: `bids` highest first, `asks` lowest first, each `px`, `sz` (in the base asset, not USD) and `n` orders; `snapshotTs` is the snapshot's own time, `source` `l4_tick` | `l4_5m` | `state_12m`. Untriggered stops and take-profits are not in the book. `--levels` up to 1000 a side, `--side bid|ask`.
- **`walls`** (default at least $1M, `--min-usd` from 100000; window `--from`/`--to`, default the 24 h before the newest snapshot, at most 7 days): one row per large order whose last sighting falls in the window, newest first: `wallet`, `side`, `kind` (`resting` limit order or `trigger` stop/take-profit, `--kind` filters), `limit_px` / `trigger_px`, `size_usd` (price x original size when first seen), `placed_at`, `first_seen`, `last_seen`, `lifetime_s`, `filled_usd`, the owner's `size_cohort`, `pnl_cohort`, `pnl_cum_usd`, and:
  - `outcome`: `filled`, `partially_filled`, `pulled` (left the book with no fill: a cancel, expiry or margin cancel look the same), `open` (still resting), `unknown` (left the book, fills not stored yet: ask again a few minutes later).
  - `near_touch`: the other side of the book was within `--touch-bps` (default 10) of its price when it was last seen. **`pulled` with `near_touch` true = pulled as the price came close, the spoofing pattern.** `null` before 2026-11-13 08:40 UTC.
  - `lifetime_s` 300 = seen in one 5-minute snapshot only.
- **`order_stats`** (one wallet, default $100k+ walls over the 7 days before the newest snapshot): `n_walls`, `n_open`, `n_filled`, `n_partial`, `n_pulled`, `n_unknown`, `pulled_share` (pulled / walls that left with a known outcome), `cancel_to_fill_ratio` (pulled / filled; null with no fill), `pulled_near_touch_share` (over its newest 1,000 pulled walls, `n_pulled_touch_checked`), `median_lifetime_s`, `total_wall_usd`, `filled_usd`, and `by_symbol` for its 20 busiest symbols.
- **`squeeze`** (perp only, around `mid`, buckets of `--step-bps` 25 over +-`--range-pct` 8 %): per bucket `price_low`, `price_high`, the resting book (`bid_sz`/`ask_sz` in the base asset, `bid_usd`/`ask_usd`), the stops that would fire into it (`stop_sell_usd` from longs, `stop_buy_usd` from shorts), the positions that would be liquidated into it (`liq_long_usd`, `liq_short_usd`), and **`pressure`**: below the mid (stop sells + long liquidations) / bids, above it (stop buys + short liquidations) / asks. **Above 1, more would be forced through the bucket than rests in it: a squeeze if price gets there.** `null` = an empty book with something to hit it, 0 = nothing would. `sources` gives each part's own snapshot time. `--cohort-axis` + `--cohort` keep one cohort's stops and liquidations. **`--detail full`** adds per bucket `sl_sell_*`, `sl_buy_*` (stop-losses) and `tp_sell_*`, `tp_buy_*` (take-profits), each as `_usd`, `_sz`, `_n` (orders) and `_pos_sz` (the whole-position TP/SL part), the liquidation sizes and counts, and `levels_step` with `levels`: the stop-clusters-vs-book rows.
- **`stop_history`** (`--symbol` required; `--from`/`--to` floored to the hour, default the 12 hours before now, at most 7 days; stored from 2026-10-24; a Free account reads the last 30 days): `items`, oldest hour then lowest price first, each `hour`, `price_low`, `price_high` (0.1 % buckets, `log_step`), `sl_sell_usd`, `sl_buy_usd`, `tp_sell_usd`, `tp_buy_usd` by the side the orders trade when they fire; `marks` (the mid every 5 minutes); `hours` with rows. Only buckets near the mid are stored; an hour with no row is one the recorder missed, not an hour without stops.
- **`clusters`**: `reference_price`, `best_bid`, `best_ask` and `buckets` with four lists, `bid` and `ask` (resting orders by limit price) and `tp` and `sl` (untriggered take-profits and stop-losses by trigger price), each bucket `price_low`, `price_high`, `n_orders`, `n_wallets`, `n_position_tpsl`, `cluster_size` (base asset), `cluster_notional` (USD). Whole-position TP/SL orders have no size until they fire: counted in `n_orders`, 0 in size. Trailing stops are left out.
- **`book_cohorts`** (`--band-bps` 50, 200 default or 1000 around the mid; `--interval` 5m, 1h default or 1d; `--cohort-axis size|pnl`; default the last 24 h, at most 7 days; from November 2026): `points` each with `ts`, `n_snapshots` (12 in a full hour), the band's `bid_usd`/`ask_usd`, and per cohort `bid_usd`, `ask_usd`, `bid_share`, `ask_share`, `n_wallets_bid`, `n_wallets_ask` (averaged over the snapshots, so fractional). Each owner is labelled as of that snapshot.
- **`open`** (`--symbol` and/or `--wallet` required): `orders` in key order, not by size, with camel-case fields `oid`, `wallet`, `side`, `orderType`, `limitPx`, `triggerPx`, `isTrigger`, `isPositionTpsl`, `reduceOnly`, `origSz`, `sz`, `placedAt`, `firstSeen`, `lastSeen`, `builder`, `sizeCohort`, `pnlCohort`, `pnlCumUsd`. Narrow with `--order-type`, `--created-from`/`--created-to`, `--oid`, `--cohort-axis` + `--cohort`.

## Traps

- **A filtered `walls` page can be EMPTY and still carry `nextCursor`**: `--outcome` and `--kind` filter after the read. Resend the same flags with `--cursor <nextCursor>` until `nextCursor` is null (2026-12-02: the first two pages of `--outcome pulled` on BTC were empty, the third held 25 walls).
- **A market maker looks like a spoofer on `pulled_share` alone.** It requotes every few minutes, and each new order is a new wall: on 2026-12-02 one wallet had 240,708 walls in 7 days, `pulled_share` 0.99995 and `cancel_to_fill_ratio` 24,057, yet `pulled_near_touch_share` 0.031 (it rarely pulled as price came close). Read `pulled_near_touch_share` and `median_lifetime_s` before saying "spoof"; `total_wall_usd` sums every requote and is not money at risk at once.
- Read a squeeze bucket's distance from `mid` beside its `pressure`: a pressure of 65 at +6 % is a scenario; 3 at +0.5 % is near.
- Liquidation prices move with margin, funding and price; stops can be cancelled. The squeeze map is one snapshot, not a forecast.
- Rows filtered by cohort use current labels without `--at`, the labels of the hour before the snapshot with it.

## Errors

- "hl_orders view 'book' needs `symbol`": add `--symbol` (or `--address` for `order_stats` and `wallet`).
- "hl_orders view 'book' does not take ['min_usd']; it takes [...]": that flag belongs to another view; the message lists what this one takes.
- "... must be at most 1000 ... (page with `cursor`)": lower `--limit`/`--levels` and page.
- A window over 7 days (`walls`, `order_stats`, `book_cohorts`) or an `--at` before the data starts or in the future is refused: narrow it.
- Exit code 3 or HTTP 429: the day's request limit; show the message, do not retry.

## See also

- `vike-hl-liquidation-radar`: the liquidation heatmap and liquidation risk by symbol
- `vike-hl-trader-profile`: what became of one wallet's orders (`hl orders --view wallet --address <a>`)
- `vike-hl-asset-briefing`: the book next to funding, open interest and cohorts for one symbol
- `vike-stream`: walls as they appear, the `hl.order_walls` channel of `vike-data stream hl`; the whole book live, order
  by order with owners, the `hl.book` channel
