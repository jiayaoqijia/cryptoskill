---
name: vike-hl-smart-money-index
description: The Hyperliquid smart money index (SMI) and whale-vs-shrimp index (WSI) of one coin, now and hour by hour - whether the top 10 % of wallets by realized PnL lean longer or shorter than the bottom 20 %, whether wallets worth $1M and up lean against wallets under $10k, the smart-money and whale long/short bias, how those moved over a day, a week or 30 days, and which cohort rung drives them; HIP-3 markets included. Use when the user asks "what is the smart money index on BTC" / "SMI history for ETH" / "are whales positioned against retail on SOL" / "whale vs shrimp index" / "is smart money more bearish than whales on xyz:NVDA".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-smart-money-index

Four cohort readings of ONE coin in one call: the newest 5-minute snapshot and an hourly series. 1 request per call. To rank every coin by these indices use `vike-hl-cohort-screener`; for the full cohort split behind them `vike-hl-cohort-positioning` (now) or `vike-hl-cohort-trend` (over time).

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_market` tool with `view: "indices"`, `symbol`, and the optional `hours`, `start`, `end`, `limit`.
2. **CLI:**
   ```bash
   vike-data hl market --view indices --symbol BTC --hours 24 --json       # latest + the last 24 settled hours
   vike-data hl market --view indices --symbol ETH --hours 720 --json      # 30 days of hourly smi and wsi
   vike-data hl market --view indices --symbol xyz:NVDA --start 2026-11-01T00:00:00Z --end 2026-11-30T23:00:00Z --json
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token with `curl -s -X POST https://data.vike.io/v1/anon -H 'Content-Type: application/json' -d '{"source":"skill-curl"}'` and save its `token` there as `"anon_token"` (see `vike-core`).
   ```bash
   curl -s "https://data.vike.io/v1/hl-cohorts/symbols/BTC/indices?hours=24" -H "X-API-KEY: $TOKEN"
   ```

| Flag | Default | Range |
|---|---|---|
| `--hours` | 168 | window length when `--start` is omitted, at most 8760 |
| `--start`, `--end` | the `hours` newest hours | ISO-8601 UTC; `end` is inclusive |
| `--limit` | 5000 | series rows, newest first, at most 5000; while `has_more` is true page back with `--end` = the oldest `ts` minus 1 second |

The symbol is upper-cased by the server; a HIP-3 market is `dex:TICKER` (`xyz:NVDA`).

## What comes back

```json
{"symbol": "BTC", "label_basis": "point_in_time", "data_from": "2026-04-07T00:00:00+00:00",
 "latest": {"ts": "...T01:05:00+00:00", "smi": -0.31, "wsi": -0.31, "whale_bias": -0.15, "smart_bias": -0.27, "label_basis": "current"},
 "series": [{"ts": "...T00:00:00+00:00", "smi": -0.29, "wsi": -0.24}, ...], "has_more": false}
```

| Field | Meaning |
|---|---|
| `smi` | long share of the smart wallets (`3x smart`, `2x smart`, `smart`: the top 10 % by cumulative realized PnL) minus long share of the rekt wallets (`rekt`, `2x rekt`, `3x rekt`: the bottom 20 %) |
| `wsi` | long share of the whales (`4x whale` .. `whale`: account value $1M and up) minus long share of the shrimp (`2x shrimp`, `shrimp`: under $10k) |
| `smart_bias`, `whale_bias` | (long - short) / (long + short) over the smart or the whale wallets; in `latest` only |

Long share = long notional / (long + short) notional, so every reading is notional-weighted. All four are ratios from -1 to +1, not percents (the website shows them x 100), and `null`, never 0, when a group holds no position.

- **`latest`** is the newest 5-minute snapshot and grades the PnL rungs by TODAY's realized PnL (`latest.label_basis: current`): right for "now".
- **`series`** is the settled hours, newest first, each graded as it was that hour (top-level `label_basis: point_in_time`): no look-ahead, so a change over time is honest. The hour in progress is not in it. History starts 2026-04-07 (`data_from`).

## Reading

- **SMI below 0 does not mean smart money is short.** It means the smart wallets are less long than the rekt ones. Whether smart money is net short is `smart_bias` (or `bias` of those rungs in `hl cohort-metrics`). Say both: "SMI -0.31: smart wallets are 36 % long against 67 % for rekt wallets; smart_bias -0.27".
- **A change is two `series` rows**: `series[0]` against `series[24]` of a `--hours 25` call for a day, `series[168]` of `--hours 169` for a week. Do not subtract a `series` row from `latest`: they differ in time AND in grading.
- **One rung can carry an index.** On 2026-12-02 BTC's `3x smart` rung (about 770 wallets) held about $1.0B of the smart group's $1.2B. Before saying "smart money turned", see which rung moved: `vike-data hl cohort-metrics BTC --axis pnl --hours 1 --json` (now) or `--axis pnl --label-basis point_in_time --hours 24` (over the day), and `--axis size --hours 1` for WSI. Sum notional across rungs, never average biases.
- WSI sets few wallets with most of the money against many with little: in BTC on 2026-12-02 about 290 whale wallets held $1.27B, about 33,000 shrimp wallets $105M. A "big accounts against small accounts" read, not a vote count.
- **An unknown or misspelled symbol is not an error**: it comes back with every `latest` value `null` and an empty `series`. Check the spelling (`vike-data search <name>`) before saying no cohort holds it.
- Several coins: one call each. Every coin at once, ranked: `vike-hl-cohort-screener` computes the same SMI, WSI and biases from one board.

## Live and alerts

The `hl.indices` stream sends an index of a coin when it crosses -0.10 or +0.10, and an `hl_cohort_bias` alert fires when `smi`, `wsi`, `smart_bias`, `whale_bias` or `smi_wsi_gap` crosses a level you set: see `vike-hl-cohort-positioning` (Live) and `vike-alerts-setup`.

## Errors

- A flag the view does not take (`--axis`, `--label-basis`) is refused by name: indices take only `--symbol`, `--hours`, `--start`, `--end`, `--limit`.
- `has_more: true`: the window holds more than `--limit` hours; page back as above.
- Exit code 3 (CLI) or HTTP 429 (curl): the daily limit; show the server's message and stop, do not retry.

## Answer template

> BTC on Hyperliquid, `<latest.ts>` UTC: SMI `<smi>` (smart wallets' long share minus rekt wallets'), smart_bias `<v>`; WSI `<wsi>`, whale_bias `<v>`. Over 24 h (settled hours, each graded as it was) SMI went from `<series[24].smi>` to `<series[0].smi>`, mostly `<rung>`. Ratios from -1 to +1, notional-weighted, Hyperliquid positions only: a position can be a hedge held elsewhere.

## Anti-patterns

- Don't write an index as a percent, and don't read SMI < 0 as "smart money is short".
- Don't present an index level or move as a price forecast; whether it ever led price is `vike-hl-cohort-backtest`'s question.
- Don't build a history from repeated `latest` reads: they use today's grading; use `series`.

## Pairs well with

- `vike-hl-cohort-screener` (every coin ranked), `vike-hl-cohort-trend` (the rungs behind a move), `vike-hl-cohort-positioning` (the current split and the biggest positions), `vike-hl-cohort-backtest`
