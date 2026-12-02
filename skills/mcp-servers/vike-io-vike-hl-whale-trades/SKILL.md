---
name: vike-hl-whale-trades
description: Who just made a big trade on a Hyperliquid coin, and what else has that wallet been trading? The newest fills of $50k or more on one symbol (the website's Whale Activity feed) with the wallet, buy or sell, whether it crossed the book or rested, size, price and the wallet's size and PnL cohort - then that wallet's closed round trips with entry, exit, PnL and fees, and its raw fills. Use when the user asks "who is buying HYPE in size" / "biggest BTC trades on Hyperliquid just now" / "whale activity on ETH" / "who was on the other side of that trade" / "what has this whale been trading lately".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-whale-trades

Start from one symbol's large fills, then follow a wallet. Symbols are upper case; a HIP-3 market is `dex:NAME`.

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_market` tool with `view: "large_fills"`, `symbol` and the optional `min_usd`, `hours`, `limit`; then `hl_wallet_trades` (`address`, optional `symbol`, `start`, `end`, `limit`, `cursor`) and `hl_wallet_activity` with `view: "fills"`.
2. **CLI:**
   ```bash
   vike-data hl market --view large_fills --symbol HYPE --min-usd 250000 --json      # the newest fills of $250k+, newest first
   W=0x90dbb196cacf24bd212b377a0dd62eaad5e8151b                                       # a wallet from those rows
   vike-data hl wallet-trades $W --limit 20 --json                                    # its closed round trips, newest close first
   vike-data hl wallet-activity $W --view fills --symbol HYPE --limit 50 --json       # its raw fills of that coin
   ```
3. **curl:** send `X-API-KEY: $TOKEN` (the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json`; `vike-core` says how to get an anonymous token).
   ```bash
   curl -s "https://data.vike.io/v1/hl-cohorts/symbols/HYPE/large-fills?min_usd=250000" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/wallets/$W/trades?limit=20" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/hyperliquid/wallets/$W/fills?symbol=HYPE&limit=50" -H "X-API-KEY: $TOKEN"
   ```

## Example questions

| Ask | Run |
|---|---|
| "Who is buying HYPE in size?" | `hl market --view large_fills --symbol HYPE --min-usd 250000`, keep `order_type` `market` |
| "Biggest ETH trades in the last hour" | `hl market --view large_fills --symbol ETH --hours 1` |
| "What has 0x... been trading?" | `hl wallet-trades 0x... --limit 20` |
| "Show that wallet's BTC fills today" | `hl wallet-activity 0x... --view fills --symbol BTC --start 2026-12-02T00:00:00Z` |

## Reading the large fills

Envelope: `symbol`, `min_usd`, `hours`, **`covered_from`**, **`truncated`**, `has_more`, `size_cohort_basis`. Each row: `ts`, `wallet`, `direction` (`buy` | `sell`), `size_token`, `size_usd`, `price`, `order_type`, `size_cohort` (today's), `pnl_cohort` (graded at the fill's own hour where it can be; `pnl_cohort_basis` says which).

- **Every trade shows on both sides**: a $262k taker sell is a `market` sell row AND the maker's `limit` buy row with the same `ts` and size. `order_type` `market` = crossed the book, the aggressor; `limit` = rested, the passive side. Count `market` rows for who is pushing the price; summing every row doubles the volume.
- **The feed reaches back minutes on a busy coin**: it holds the newest 200 fills of $50k+ per symbol. On 2026-12-02 BTC's reached back 20 minutes (no fill of $1M+ in it) and HYPE's about 4 hours. Quote `covered_from` and `truncated` (true = older fills may have been cut), never "today".
- `--min-usd` is at least 50000 (nothing smaller is held), `--hours` at most 24, `--limit` default 200. Liquidations are not flagged here (`vike-hl-liquidation-radar`).

## Reading one wallet

- **`hl wallet-trades`**: closed round trips, newest close first: `symbol`, `direction` (`long` | `short`), `open_ts`, `close_ts`, `duration_seconds`, `entry_price`, `exit_price`, `max_size_token`, `max_size_usd`, `volume_usd`, `realized_pnl`, `total_fee`, `fill_count`, `is_complete`, `close_observed`. A trade still open is not listed. `--start`/`--end` bound the close time; `--limit` up to 5000; page with `nextCursor`.
- **`hl wallet-activity --view fills`**: `ts`, `symbol`, `side`, `size_token`, `price`, `size_usd`, `fee` (in `fee_token`; negative = a maker rebate), `is_maker`, `crossed`, `closed_pnl`, `order_id`, `trade_id`, `dex_name`. One order fills in many pieces (a single BTC round trip of this wallet had 625 fills): group by `order_id`.
- A wallet we hold nothing for is an error, not zeros: say "no Hyperliquid history for this address".

## For a whole day, or live

- A day's every fill: the `fills` file of the Parquet archive (`vike-hl-archive`).
- As they happen: `vike-data stream hl --channel hl.fills --filter coin=BTC --filter min_usd=1000000` (`vike-stream`).

## Errors

- "hl_market view 'large_fills' needs `symbol`": add `--symbol`.
- "hours must be at most 24": the feed holds a day at most; use the archive for more.
- "... does not take [...]": the flag belongs to another `hl market` view.
- Exit code 3 or HTTP 429: the day's request limit; show the message, do not retry.

## See also

- `vike-hl-trader-profile`: the full record of a wallet you found here
- `vike-hl-cohort-positioning`: the biggest open positions of a coin (`hl market --view positions --symbol BTC --sort size`)
- `vike-hl-twaps`: size bought or sold slowly instead of in one fill
- `vike-hl-order-book`: the resting orders the next big fill would hit
