---
name: vike-cex-trade-flow
description: Who is buying and who is selling a coin on the centralised exchanges - buy and sell volume, delta and cumulative delta per bucket from every trade, the trades of $10,000 or more one by one with their size tier, volume by price level, buys and sells per size tier, the buckets where venues' net flow parted most, which coins whales trade at which hour, spot or perpetuals, plus one perp's price on each venue over time. Use when the user asks "are buyers or sellers in control of BTC on Binance" / "cumulative volume delta for ETH today" / "biggest BTC trades in the last hour" / "where did whales trade SOL" / "volume profile of BTC this week" / "is one exchange buying while another sells" / "when do whales trade" / "BTC perp price on each exchange".
allowed-tools: Bash(vike-data:*)
---

# vike-cex-trade-flow

The exchanges' own trade feeds, summed. 1 request per call. Spot by default; `--market perp` reads the same venues' perpetual futures (mexc and kucoin are not served for perps). Pass the base asset (`BTC`, not `BTCUSDT`); venues are lower case. Each answer's `notes` name the venues, the large-trade tiers and how far back each market is kept: read them before naming a venue or a start date. Hyperliquid's own order flow is `vike-hl-oi-flow` (`hl market --view orderflow`); liquidations are `vike-perp-liquidations`.

## Call it

Use the first of these that is available:

1. **MCP:** the `cex_trades` tool with `view` `orderflow` (default), `trades`, `volume_profile`, `tiers`, `divergences`, `whale_heatmap` or `perp_prices`, and the optional `symbol`, `market`, `exchange`, `start`, `end`, `interval`, `by`, `min_usd`, `min_tier`, `bins`, `min_spread`, `limit`, `cursor`.
2. **CLI:**
   ```bash
   vike-data md orderflow BTC --interval 1h --json                         # buys vs sells per hour, the last 24 hours, every venue
   vike-data md orderflow ETH --interval 15m --by exchange --json          # one series per venue
   vike-data md orderflow BTC --market perp --exchange binance --json      # Binance BTC perpetual
   vike-data md trades BTC --min-tier whale --json                         # trades of $500,000 or more, newest first
   vike-data md trades --min-usd 1000000 --json                            # $1M+ trades of every coin (at most 7 days a window)
   vike-data md volume-profile BTC --bins 40 --start 2026-12-01 --json     # large-trade volume by price level
   vike-data md tiers SOL --json                                           # buys and sells per size tier
   vike-data md divergences BTC --interval 5m --min-spread 250000 --json   # buckets where venues' net flow parted
   vike-data md whale-heatmap --json                                       # $500k+ trades per coin and UTC hour, the last 7 days
   vike-data md perp-prices BTC --interval 1h --json                       # the perp's price on each venue per hour
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token as `vike-core` says.
   ```bash
   curl -s "https://data.vike.io/v1/marketdata/spot/orderflow?symbol=BTC&interval=1h" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/marketdata/spot/trades?symbol=BTC&min_tier=whale" -H "X-API-KEY: $TOKEN"
   ```
   Also `/v1/marketdata/spot/volume-profile`, `/spot/tiers`, `/spot/divergences`, `/spot/whale-heatmap` and `/v1/marketdata/perp/prices`; every `/spot/*` route takes `market=perp`.

| Flag | Default | Values |
|---|---|---|
| `<symbol>` | required (optional on `trades`; none on `whale-heatmap`) | base asset: `BTC`, `ETH` |
| `--market` | `spot` | `spot`, `perp` (not on `perp-prices`, which is perps) |
| `--exchange` | every venue | lower case, e.g. `binance` (not on `divergences`) |
| `--start`, `--end` | the last 24 hours (`whale-heatmap`, `perp-prices`: 7 days) | ISO-8601 or unix seconds, UTC; `end` exclusive; `volume-profile`, `tiers`, `divergences`, `whale-heatmap` at most 31 days |
| `--interval` | `1h` (`divergences`: `5m`) | `1m`, `5m`, `15m`, `1h`, `4h`, `1d` (`orderflow`, `divergences`, `perp-prices`) |
| `--by` | one series | `exchange` (`orderflow`) |
| `--min-usd`, `--min-tier` | every stored trade | `trades`: USD floor, or `small` ($10k), `medium` ($50k), `large` ($100k), `whale` ($500k), `mega` ($1M) and up; `whale-heatmap`: `--min-usd` default 500000 |
| `--bins` | 40 | `volume-profile`: price levels, 5-200 |
| `--min-spread` | 50000 | `divergences`: smallest gap, USD |
| `--limit`, `--cursor` | 100 | `trades`: 1-1000 a page, newest first; `--cursor` is the answer's `next_cursor` (shown with `--json`) |

## Reading the answer

- **`orderflow`** (`rows`, oldest first, a bucket without a trade has no row): `ts` (the bucket's start, unix seconds), `buy_count`, `sell_count` (by the taker's side), `buy_usd`, `sell_usd`, **`delta_usd`** (buys minus sells), `delta_count`, **`cum_delta_usd`** (the running sum from `start`; per venue with `--by exchange`), and the trades of $10,000 or more apart: `large_buy_count`, `large_sell_count`, `large_buy_usd`, `large_sell_usd`. At most 10,000 buckets a call (2,000 with `--by exchange`).
- **`trades`** (`trades`, newest first): `ts`, `exchange`, `symbol`, `side` (the taker's: `buy` or `sell`), `price`, `qty` (coins), `usd_value`, `size_tier`. Only trades of $10,000 or more are stored. A page ends on a whole millisecond, so it can hold a few more than `--limit`.
- **`volume-profile`** (`levels`, lowest price first): `price` (the level's lower bound), `buy_usd`, `sell_usd`, `count`, from the large trades only, not every trade.
- **`tiers`** (`tiers`, largest first): `tier`, `buy_usd`, `sell_usd`, `delta_usd`, `buy_count`, `sell_count`.
- **`divergences`** (`buckets`, the 50 newest above `--min-spread`): `ts`, `buyer_exchange`, `buyer_delta` (the venue buying most), `seller_exchange`, `seller_delta` (the venue selling most), `spread` = buyer_delta - seller_delta, USD.
- **`whale-heatmap`** (`cells`): `symbol`, `hour` (0-23, UTC hour of the day), `buy_usd`, `sell_usd`, `delta_usd`, `count`, summed over the window's days.
- **`perp-prices`** (`prices`, oldest first): `ts`, `exchange`, `price` (the venue's last ticker reading in the bucket, read about once a minute), kept 6 months; at most 10,000 buckets with `--exchange`, 2,000 across every venue.

How to read it:

- **Delta is the taker's side**: positive `delta_usd` means takers bought more than they sold; every trade has a maker on the other side. Say "taker buying", not "money flowing in".
- Compare `delta_usd` with the price over the same buckets (`candles` for Hyperliquid, `perp-prices` for CEX perps): buying that does not lift the price is absorbed by resting sellers.
- `large_*` beside the totals says whether the size came from big tickets or many small ones.
- A divergence is two venues' takers leaning opposite ways in one bucket; it says nothing about who is right.

Report the window, the market (spot or perp) and the venues with each number, e.g. "BTC spot, the 24 hours to 14:00 UTC, every venue in `notes`: taker delta -$X".

## Limits

- **A Free account reads the last 30 days** (from 00:00 UTC 30 days back): an earlier `--start` is a 403 that says so; a paid plan reads all that is kept (`notes` says how far per market).
- `trades`, `volume-profile`, `tiers` and `whale-heatmap` are built from the trades of $10,000 or more; `orderflow` counts every trade.
- No order book, no candles from the exchanges here.

## Errors

- A 400 names the fix (an unknown interval, a window over the cap, `trades` without a symbol over 7 days): fix the flag, don't retry as is.
- `unknown query parameter` (curl): the route takes only its own parameters (`divergences` takes no `exchange`).
- Exit code 3 or HTTP 429: the day's requests are used up; show the server's message and stop.

## Anti-patterns

- Don't call positive delta "inflow" or "accumulation": it is takers crossing the spread.
- Don't add `cum_delta_usd` across windows with different `--start`: it restarts at each `start`.
- Don't read the volume profile as every trade's volume: it is the large trades only.
- Don't present a delta or a divergence as a forecast.

## Pairs well with

- `vike-perp-liquidations` for forced buying and selling in the same window
- `vike-perp-open-interest` for whether the trading opened positions or churned them (`md oi-participation`)
- `vike-perp-spread-history` for the price gap between two venues over time
- `vike-hl-oi-flow` for Hyperliquid's own limit-against-market order flow and open-interest flow
