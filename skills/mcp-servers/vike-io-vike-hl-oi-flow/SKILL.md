---
name: vike-hl-oi-flow
description: What moved a Hyperliquid perp's open interest - new longs, new shorts, long and short closes and liquidations per hour, 4 hours or day from 2026-09-30, read from every fill and set beside Hyperliquid's own open-interest figure - and which Hyperliquid perps (HIP-3 included) saw their open interest rise or fall most over the last 1h, 4h or 24h. Use when the user asks "is BTC open interest rising on new longs or new shorts" / "what drove the ETH open interest drop" / "were longs closing or getting liquidated" / "which Hyperliquid coins had the biggest open interest jump" / "open interest movers on Hyperliquid".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-oi-flow

Two reads, 1 request each (with `--all`, one per page). `oi-flow` splits one perp's open-interest change into who opened and who closed, from fills that each carry the position its wallet held before; `oi-movers` ranks every perp by how far its open interest moved. Hyperliquid only: open interest per CEX venue and the CEX movers are `vike-perp-open-interest`.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_market` tool with `view: "oi_flow"` and `symbol` (optional `start`, `end`, `interval`, `limit`, `cursor`), or `view: "oi_movers"` (optional `window`, `min_oi_usd`, `limit`).
2. **CLI:**
   ```bash
   vike-data hl oi-flow BTC --json                                          # the last 7 days, hourly, oldest first
   vike-data hl oi-flow ETH --interval 1d --start 2026-11-01 --all --json   # per day since Nov 1, every page
   vike-data hl oi-flow xyz:SP500 --interval 4h --json                      # a HIP-3 market
   vike-data hl oi-movers --window 4h --limit 10 --json                     # the 10 biggest risers and fallers over 4 hours
   vike-data hl oi-movers --window 24h --min-oi-usd 0 --json                # every market, thin ones included
   ```
   The `oi-flow` table shows the USD columns; `--json` keeps the coin units, `volume` and the fill counts. The `oi-movers` table is `rising` then `falling`, each row marked by its `side`.
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token as `vike-core` says.
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/symbols/BTC/oi-flow?interval=1h&start=2026-12-01" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/oi-movers?window=4h&limit=10" -H "X-API-KEY: $TOKEN"
   ```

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

How to read it:

- Name the largest flow. Open interest rising on `new_shorts_usd` while `long_closes_usd` stay small: shorts are opening into longs that hold. Falling on `long_liquidations_usd`: forced selling; on `long_closes_usd`: longs leaving by choice.
- Hyperliquid's open interest is longs plus shorts (each side holds half of it), so it is not the one-side `oi_usd` of `md oi`.
- A whole day: `--interval 1d`; one move: `--interval 1h` around it.

## Reading oi-movers

Envelope: `window`, `min_oi_usd`, `as_of` (the newest 5-minute reading), `markets` (how many clear the floor), `rising` (largest rise first), `falling` (largest fall first). Per market: `symbol`, `dex` (the HIP-3 builder DEX, `null` for a main perp), `open_interest`, `open_interest_usd`, `change`, `change_usd`, **`change_pct` (a fraction: 0.11 = +11 %)**, `change_source` (`venue`: between two Hyperliquid readings; `fills`: a HIP-3 market, the net of the positions opened and closed in the fills of the last complete hours), `mid_price`, `funding_rate` (hourly; positive = longs pay), `volume_24h_usd`, `oi_to_volume` (open interest over that volume).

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
