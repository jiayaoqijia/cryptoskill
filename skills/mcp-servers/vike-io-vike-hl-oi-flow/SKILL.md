---
name: vike-hl-oi-flow
description: What moved a Hyperliquid perp's open interest - new longs, new shorts, long and short closes and liquidations per hour, 4 hours or day from 2026-09-30, read from every fill and set beside Hyperliquid's own open-interest figure - which Hyperliquid perps (HIP-3 included) saw their open interest rise or fall most over the last 1h, 4h or 24h, the open-interest board of every perp, where a perp's open positions were entered, who just opened, added, cut or closed a big position, and limit against market orders per bucket. Use when the user asks "is BTC open interest rising on new longs or new shorts" / "what drove the ETH open interest drop" / "were longs closing or getting liquidated" / "which Hyperliquid coins had the biggest open interest jump" / "open interest movers on Hyperliquid" / "at what prices were BTC longs opened" / "who just added to a big ETH position" / "are market buyers or sellers in control of HYPE".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-oi-flow

Two reads, 1 request each (with `--all`, one per page). `oi-flow` splits one perp's open-interest change into who opened and who closed, from fills that each carry the position its wallet held before; `oi-movers` ranks every perp by how far its open interest moved. Hyperliquid only: open interest per CEX venue and the CEX movers are `vike-perp-open-interest`.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_market` tool with `view: "oi_flow"` and `symbol` (optional `start`, `end`, `interval`, `limit`, `cursor`, `include`), `view: "oi_movers"` (optional `window`, `min_oi_usd`, `limit`), `view: "oi_board"` (optional `min_oi_usd`, `sort`, `order`, `limit`), `view: "entry_profile"` (`symbol`, `at`, `snapshots`), `view: "position_changes"` (`symbol`, `window`, `min_usd`, `top`, `limit`, `at`) or `view: "orderflow"` (`symbol`, `interval`, `start`, `end`, `limit`, `cursor`).
2. **CLI:**
   ```bash
   vike-data hl oi-flow BTC --json                                          # the last 7 days, hourly, oldest first
   vike-data hl oi-flow ETH --interval 1d --start 2026-11-01 --all --json   # per day since Nov 1, every page
   vike-data hl oi-flow xyz:SP500 --interval 4h --json                      # a HIP-3 market
   vike-data hl oi-movers --window 4h --limit 10 --json                     # the 10 biggest risers and fallers over 4 hours
   vike-data hl oi-movers --window 24h --min-oi-usd 0 --json                # every market, thin ones included
   vike-data hl oi-flow BTC --include holders --json                        # adds HLP, whales, smart and other wallets' longs and shorts per bucket
   vike-data hl market --view oi_board --sort change_24h --json             # every perp's open interest and its 1h/4h/24h change
   vike-data hl market --view entry_profile --symbol BTC --json             # open interest by entry price, per holder group and side
   vike-data hl market --view position_changes --symbol ETH --window 1h --json   # the biggest positions and position changes
   vike-data hl market --view orderflow --symbol HYPE --interval 15m --json # limit against market orders per bucket, the last 24 hours
   ```
   The `oi-flow` table shows the USD columns; `--json` keeps the coin units, `volume` and the fill counts. The `oi-movers` table is `rising` then `falling`, each row marked by its `side`.
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token as `vike-core` says.
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/symbols/BTC/oi-flow?interval=1h&start=2026-12-01" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/oi-movers?window=4h&limit=10" -H "X-API-KEY: $TOKEN"
   ```
   Also `/v1/hyperliquid/oi-board`, `/symbols/{symbol}/entry-profile`, `/symbols/{symbol}/position-changes`, `/symbols/{symbol}/orderflow`.

| `oi-flow` flag | Default | Values |
|---|---|---|
| `<symbol>` | required | `BTC`, `ETH`, a HIP-3 market `xyz:SP500`; case is ignored |
| `--interval` | `1h` | `1h`, `4h`, `1d` (4h and 1d start at 00:00 UTC) |
| `--start`, `--end` | the 7 days before the end of the bucket in progress | ISO-8601 or unix seconds, floored to the interval; `end` exclusive; from 2026-09-30 |
| `--limit` | 168 | 1-1000 buckets a page; `--all` follows `nextCursor` to the last page (1000 a page), each page one request |

`oi-movers`: `--window` `1h` (default), `4h` or `24h`; `--min-oi-usd` leaves out markets with less open interest (default 10,000,000; `0` = every market); `--limit` 1-500 a side (default 20).

## Reading oi-flow

Envelope: `symbol`, `interval`, `start`, `end`, `history_from` (the oldest hour this credential may read), `items` oldest first, `nextCursor` (null on the last page). Per bucket (`ts` its start):

- `new_longs`, `new_shorts`: positions opened (a flip's new side included); `long_closes`, `short_closes`: closed by their owner; `long_liquidations`, `short_liquidations`: closed by a liquidation. In units of the coin; each with `_usd` at every fill's price.
- **`net_change`** = new longs + new shorts - closes - liquidations: the open-interest change the fills account for (`net_change_usd` the same in USD).
- `open_interest`, `open_interest_usd` (at `mid_price`) and **`venue_change`**: Hyperliquid's own figure, its last reading of the bucket (`null` without one or across a gap). It differs from `net_change` by a few percent an hour because the venue's reading lags its stamp by minutes; the fills are exact.
- `volume`, `volume_usd` (each trade once), `fills`, `unsplit_fills` (fills without the position before them; none since 2026-09-30).
- `--include holders`: who held it at each bucket's last stored hour (HLP, whales, smart and other wallets, longs and shorts); `--include oi_fills`: a HIP-3 market's open interest counted from the fills, walked back from the newest reading, so a past bucket can move a little as hours land. The table keeps its columns; `--json` has these.

How to read it:

- Name the largest flow. Open interest rising on `new_shorts_usd` while `long_closes_usd` stay small: shorts are opening into longs that hold. Falling on `long_liquidations_usd`: forced selling; on `long_closes_usd`: longs leaving by choice.
- Hyperliquid's open interest is longs plus shorts (each side holds half of it), so it is not the one-side `oi_usd` of `md oi`.
- A whole day: `--interval 1d`; one move: `--interval 1h` around it.

## Reading oi-movers

Envelope: `window`, `min_oi_usd`, `as_of` (the newest 5-minute reading), `markets` (how many clear the floor), `rising` (largest rise first), `falling` (largest fall first). Per market: `symbol`, `dex` (the HIP-3 builder DEX, `null` for a main perp), `open_interest`, `open_interest_usd`, `change`, `change_usd`, **`change_pct` (a fraction: 0.11 = +11 %)**, `change_source` (`venue`: between two Hyperliquid readings; `fills`: a HIP-3 market, the net of the positions opened and closed in the fills of the last complete hours), `mid_price`, `funding_rate` (hourly; positive = longs pay), `volume_24h_usd`, `oi_to_volume` (open interest over that volume).

## Reading the hl market views

- **`oi_board`** (`items`, one per perp, from its newest 5-minute reading): `symbol`, `dex`, `open_interest`, `open_interest_usd`, `price_change_24h` (a fraction), `funding_rate` (hourly) and `funding_rate_annualized`, `volume_24h_usd`, `oi_to_volume`, `change_1h`/`change_4h`/`change_24h` (fractions; null without a reading then) with `_usd`; `markets` and `as_of`. `--sort oi_usd` (default) | `change_1h` | `change_4h` | `change_24h` | `price_change_24h` | `funding` | `volume_24h`, `--order`, `--min-oi-usd` (default none), `--limit` (default 500, max 1000).
- **`entry_profile`** (`--symbol` required): `snapshots`, oldest first, each `hour`, `step` (the price width of a row), `mark_price`, `rows` (lowest price first: `price_low`, `price_high`, the USD of open longs and shorts entered there per holder group, `hlp_long_usd` ... `other_short_usd`, `long_n`, `short_n`) and `beyond` (entered more than 35 % from the mark). Groups: `hlp`, `whale`, `smart`, `other`. `--at` (the newest stored hour at or before it), `--snapshots` 1-7, 4 hours apart. A symbol or hour with none is a 404.
- **`position_changes`** (`--symbol` required): one 5-minute position batch (`as_of`, `mark_price`): `groups` (`hlp`, `whale`, `smart`, `other`: `long_usd`, `short_usd`, `positions`), `tiers`, `top` (the biggest positions with `size_before` per window) and `changes` over `--window 15m|1h|4h|24h` (default 1h), largest first: `wallet`, `action` (`open`, `add`, `reduce`, `close`, `flip`), `side`, `size_before`, `size_now`, `change_usd`, `size_usd_now`, `leverage`, `group`. `--min-usd` (default 100,000, at least 10,000), `--top` (default 12), `--limit` (default 15). `window_seen: false` = the earlier batch was not recorded, so no change is listed. Labels are today's, also for a past `--at`.
- **`orderflow`** (`--symbol` required; `items`, oldest first, buckets with fills only): `ts`, `limit_buy_n`/`limit_sell_n`, `limit_buy_usd`/`limit_sell_usd` (resting orders filled), `delta_usd` (buy minus sell), `market_buy_n`/`market_sell_n` (crossing fills), `market_usd`. `--interval 5m|15m|1h` (default 1h), default the last 24 hours; page with `--cursor`. A trade is two fills: the taker's buy is a maker's sell.
- `entry_profile`, `position_changes` and `orderflow`: a Free account reads the last 30 days.

## Limits

- `oi-flow` from 2026-09-30. **A Free account reads the last 30 days**: a default window stops there, and an explicit `--start` before it is a 403 that names the paid plans; paid plans read every hour from 2026-09-30.
- A symbol Hyperliquid never listed is a 404.
- Units are the coin's: compare coins in USD.

## Errors

- `HTTP 403: Free accounts get the last 30 days of the open-interest flow (from ...)`: start at or after that time, or the history needs a paid plan; show the message as it is.
- `HTTP 400` "this cursor belongs to another call": resend the same symbol, interval, start and end with the cursor.
- Exit code 3 or HTTP 429: the day's requests are used up; show the server's message and stop.

## Anti-patterns

- Don't say "longs piled in" from rising open interest alone: read `new_longs` against `new_shorts` and the closes.
- Don't add `net_change` and `venue_change`: they measure the same change two ways.
- Don't compare `oi-movers` `change_pct` (a fraction) with `md oi-movers` `chg_4h_pct` (a percent).
- Don't present a flow as a forecast.

## Pairs well with

- `vike-perp-open-interest` for the CEX venues and their movers (`md oi-movers`)
- `vike-hl-liquidation-radar` for where the next liquidations sit
- `vike-hl-cohort-positioning` for which cohorts hold the open interest
- `vike-hl-market-stats` for the venue-wide open interest and the funding board
- `vike-hl-archive` for the same rows as daily files (`oi_flow_hourly`)
