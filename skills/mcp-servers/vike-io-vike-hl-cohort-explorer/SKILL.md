---
name: vike-hl-cohort-explorer
description: What the Hyperliquid wallet cohorts are and how big each one is - the exact cohort names with their bounds (account-value tiers from shrimp to 4x whale, realized-PnL percentiles from 3x smart to 3x rekt, dollar PnL bands, position-size tiers), how many wallets of a cohort hold open positions and what they hold across every coin, their share in profit, unrealized PnL and leverage on their own money, the median realized PnL and 24 h volume of each cohort in one coin, and how one coin's open interest splits by position size with how much of it is near liquidation. Use when the user asks "what does smart money mean on Hyperliquid" / "how many whales are there" / "what do 3x smart wallets hold" / "how leveraged are whales" / "how is BTC open interest split by position size" / "are the biggest BTC positions long or short".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-cohort-explorer

The cohort vocabulary, and the size of each cohort right now. 1 request per call. Whether a cohort is long or short one coin now is `vike-hl-cohort-positioning`; how it moved is `vike-hl-cohort-trend`.

## Call it

Use the first of these that is available:

1. **MCP:** `hl_segments` with `view` `cohorts`, `segments` or `summary` (+ `cohort`, `axis`, `opened_within`); `hl_market` with `view: "size_breakdown"` and `symbol`; `hl_cohort_metrics` with `symbol`, `axis`, `hours`, `include`.
2. **CLI:**
   ```bash
   vike-data hl segments --view cohorts --json                                   # the exact spellings per ladder
   vike-data hl segments --view segments --json                                  # every rung with its bounds
   vike-data hl segments --view summary --axis size --cohort whale --opened-within 7d --json
   vike-data hl segments --view summary --axis pnl --cohort "3x smart" --json
   vike-data hl cohort-metrics BTC --axis pnl --hours 1 --include volume,median_pnl --json
   vike-data hl market --view size_breakdown --symbol BTC --json
   vike-data hl cohort-metrics BTC --axis tier --hours 24 --json > btc_tiers_24h.json
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token with `curl -s -X POST https://data.vike.io/v1/anon -H 'Content-Type: application/json' -d '{"source":"skill-curl"}'` and save its `token` there as `"anon_token"` (see `vike-core`).
   ```bash
   curl -s "https://data.vike.io/v1/hl-cohorts/segments" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hl-cohorts/segments/whale/summary?axis=size&openedWithin=7d" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hl-cohorts/symbols/BTC/size-breakdown" -H "X-API-KEY: $TOKEN"
   ```

## The ladders

Pass a cohort exactly as spelled here, quoted when it has a space (`"3x smart"`), with the `--axis` it belongs to.

| `size`: account value (per wallet) | | `pnl`: percentile of cumulative realized PnL (per wallet) | |
|---|---|---|---|
| `4x whale` | $10M and up | `3x smart` | top 1 % |
| `3x whale` | $5M - $10M | `2x smart` | 1 - 5 % |
| `2x whale` | $2.5M - $5M | `smart` | 5 - 10 % |
| `whale` | $1M - $2.5M | `3x winner` | 10 - 20 % |
| `2x shark` | $500k - $1M | `2x winner` | 20 - 30 % |
| `shark` | $250k - $500k | `winner` | 30 - 40 % |
| `2x dolphin` | $100k - $250k | `loser` | 40 - 60 % |
| `dolphin` | $50k - $100k | `2x loser` | 60 - 70 % |
| `2x fish` | $25k - $50k | `3x loser` | 70 - 80 % |
| `fish` | $10k - $25k | `rekt` | 80 - 90 % |
| `2x shrimp` | $1k - $10k | `2x rekt` | 90 - 95 % |
| `shrimp` | under $1k | `3x rekt` | bottom 5 % |
| | | `unknown` | fewer than 10 closed trades |

- **`pnl` is a rank, not dollars**: the percentile among wallets with at least 10 closed trades. A rung's dollar level shows in `median_realized_pnl_usd` (below): on 2026-12-02 BTC's `3x smart` holders had a median of about $184k, `smart` holders about $1.2k.
- `whale` alone is ONE rung ($1M - $2.5M); "whales" in the indices and the other skills means the four whale rungs, $1M and up. "Smart money" = `3x smart` + `2x smart` + `smart`; "rekt" = `rekt` + `2x rekt` + `3x rekt`.
- `pnl_abs`: the same realized PnL in dollar bands, `$1m+`, `$100k-$1m`, `$10k-$100k`, `$0-$10k`, `-$10k-$0`, `-$100k--$10k`, `-$1m--$100k`, `<-$1m`, `unknown`. Always today's figure: never for history.
- `tier` (`hl cohort-metrics --axis tier`; `/segments` calls it `trade_size`): each POSITION's own notional, `>$2.5m`, `$1m-$2.5m`, `$500k-$1m`, `$250k-$500k`, `$100k-$250k`, `$50k-$100k`, `$25k-$50k`, `$10k-$25k`, `$1k-$10k`, `<$1k`. A wallet can straddle tiers, so `summary` and `heatmap` refuse it.
- `pnl_unrealized` (`hl cohort-metrics` only): who is onside on open positions right now, twelve rungs; it turns over far faster than `pnl` and grades positioning, not skill.

## One cohort across every coin: `summary`

Latest 5-minute snapshot (`snapshot_ts`). `n_wallets` = wallets of the cohort holding an open position now (not every wallet ever in it), `n_positions`; `total_long_usd`, `total_short_usd`, `total_value`, `bias` (-1..+1); `pct_wallets_in_profit`, a FRACTION 0..1 despite its name; `total_unrealized_pnl`; `total_margin_used`, `total_equity`; `exposure_ratio` = notional / margin used; `perp_bias` = (long - short) / equity and `equity_exposure` = (long + short) / equity: main-dex positions over the equity of the wallets holding them, unbounded (above 1 = more than 1x their money), with `equity_covered_share` the part of the notional those counted wallets hold; `by_side.long` / `by_side.short` split value, wallets, margin and unrealized PnL. `perp_bias x total_equity` is not long minus short: the two use different equity.

`--opened-within 24h|7d|30d` keeps positions opened in that window (the equity stays the whole account): how much the cohort added lately.

## One coin, by cohort: `--include volume,median_pnl`

`hl cohort-metrics <coin> --axis size|pnl --hours 1 --include volume,median_pnl`: each cohort's `n_wallets` holding the coin, notional and `bias` for the last settled hour, plus on that hour's rows `volume_24h_usd` (what the cohort's wallets filled in the coin over 24 hours) and `median_realized_pnl_usd` (median lifetime realized PnL of the distinct wallets holding it now). Both are request-time figures and `null` on `unknown`; refused on other axes, with a `--grading` other than `realized`, with `--opened-within`, `--cursor` or a past `--end`.

## One coin, by position size: `size_breakdown`

Ten rows, largest tier first, empty ones zero-filled, from the latest snapshot: `tier`, `min_size`, `max_size`, `position_count`, `total_position_value`, `total_position_value_long` (USD), `bias`, and `value_close_to_liquidation` = notional of positions that have moved more than halfway from their entry to their liquidation price. The same tiers hour by hour: `hl cohort-metrics <coin> --axis tier --hours 24` (rows as on any axis, the tier in `cohort`; write it to a file).

## Reading

- Before calling a cohort "long", check `n_wallets` and notional: a whale rung in a small coin can be 1 to 5 wallets.
- All wallets together are always about as long as short (each long has a short on the other side), so a coin's total `bias` is near 0; only a cohort's or a tier's bias says anything.
- Money is USD, `bias` and the indices are fractions; equity ratios are multiples of equity.

## Errors

- "cohort 'smart' is on the 'pnl' ladder, not 'size'. Pass axis=pnl": add `--axis pnl`; the default axis is `size`.
- A tier label (`>$2.5m`) or `--axis tier` on `summary` or `heatmap` is refused: use `hl cohort-metrics --axis tier` or `size_breakdown`.
- An unknown label is refused; `hl segments --view cohorts` lists the accepted spellings.
- Exit code 3 (CLI) or HTTP 429 (curl): the daily limit; show the server's message and stop, do not retry.

## Answer template

> On Hyperliquid at `<snapshot_ts>` UTC, `3x smart` (the top 1 % of wallets by lifetime realized PnL) is `<n_wallets>` wallets with open positions: `$<long>` long, `$<short>` short (bias `<bias>`), `<pct x 100>` % of them in profit, `<equity_exposure>`x their equity on the main dex. Percentile ladder, not a dollar threshold.

## Anti-patterns

- Don't translate `smart` into a dollar figure: it is a percentile; quote `median_realized_pnl_usd` if dollars matter.
- Don't read `pct_wallets_in_profit` or `bias` as a percent: both are fractions.
- Don't use `pnl_abs` or today's `pnl` labels for anything historical.

## Pairs well with

- `vike-hl-cohort-positioning` (one coin now), `vike-hl-cohort-trend` (over time), `vike-hl-cohort-screener` (every coin), `vike-hl-liquidation-radar` (where the near-liquidation notional sits), `vike-hl-top-traders` (the individual wallets)
