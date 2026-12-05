---
name: vike-hl-revisions
description: Which Hyperliquid values the API published and later changed - one row per change, by the UTC day it was first seen - leaderboard metrics, wallet cohort labels, hourly cohort positioning, a wallet's hourly realized PnL, and the past repairs the logs prove. Use when the user asks "did this number change since yesterday" / "why is a wallet's PnL different from what I saw" / "were Hyperliquid cohort hours revised" / "which data was repaired" / "can I trust a backtest on this series".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-revisions

Every night (00:20 UTC) a job compares what the API serves with what it served the night before and records each value that differs. This skill reads that record for one day, 1 request per page. It answers "did it change", not "why".

## Call it

Use the first of these that is available:

1. **MCP:** the `hl_stats` tool with `view: "revisions"`, `date` (required), and the optional `series`, `key`, `limit`, `cursor`.
2. **CLI:**
   ```bash
   vike-data hl revisions 2026-12-04 --json                                       # every change first seen that day
   vike-data hl revisions 2026-12-04 --series labels --key 0xfc667adba8d4837586078f4fdcdc29804337ca06 --json   # one wallet's label changes
   vike-data hl revisions 2026-12-04 --series bias_realized --key 2026-12-03T14:00:00Z --json   # one hour of cohort positioning
   vike-data hl revisions 2026-12-04 --series known_repair --json                 # our repairs recorded that day
   vike-data hl revisions 2026-12-04 --all --json                                 # every page
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token as `vike-core` says.
   ```bash
   curl -s "https://data.vike.io/v1/hyperliquid/revisions?date=2026-12-04&series=labels" -H "X-API-KEY: $TOKEN"
   ```

| Flag | Default | Values |
|---|---|---|
| `<date>` | required | the UTC day the changes were first seen, `YYYY-MM-DD` |
| `--series` | every series | `leaderboard`, `labels`, `bias_realized`, `bias_unrealized`, `realized_pnl`, `known_repair` |
| `--key` | every key | the keys starting with this: a wallet `0x...`, an hour `2026-12-03T14:00:00Z`, a dataset `liquidations` |
| `--limit` | 1000 | 1-10000 rows a page; `--all` follows `nextCursor` (10000 a page), each page one request |

## Reading the answer

Envelope `date`, `series`, `key`, `items`, `nextCursor`. Each item: `series`, `key`, `field`, `old_value`, `new_value` (text; numbers to 6 decimals), `first_seen_at`.

| `series` | `key` | `field` |
|---|---|---|
| `leaderboard` | `wallet\|window` | `total_realized_pnl`, `roi`, `total_volume`, `win_rate`, `trade_count` |
| `labels` | the wallet | `size_cohort`, `pnl_cohort` |
| `bias_realized`, `bias_unrealized` | `hour\|asset\|size_cohort\|pnl_cohort` (closed hours of the last 7 days) | `long_usd`, `short_usd`, `wallets` |
| `realized_pnl` | `hour\|wallet` | `realized_pnl`, `trades` (late fills correct a closed hour) |
| `known_repair` | a dataset or route, alone or with its hour | `new_value` says what was done; `[unverified: ...]` where no log proves it; a `coverage` row says from when a dataset's repairs are listed |

How to read it:

- A rolling leaderboard window moves every night, so most `leaderboard` rows are trades entering or leaving it: a key whose `trade_count` also changed traded; one whose PnL changed alone was revised.
- A value seen for the first time is not a revision, nor is a key that disappears; numbers within 1e-9 count as equal.
- An empty `items` is the answer "nothing changed that day" (or the series had no prior night to compare with).

## Limits

- From December 2026 (the job's second night). **A Free account reads the last 30 days**: an earlier `date` is a 403 that names the paid plans.
- The same rows are the archive's daily `revisions` file (`vike-hl-archive`); a day with no change has no file.

## Errors

- `HTTP 403`: the day is older than the Free plan's 30 days; show the message as it is.
- `HTTP 400` "this cursor belongs to another call": resend the same date, series and key with the cursor.
- Exit code 3 or HTTP 429: the day's requests are used up; show the server's message and stop.

## Anti-patterns

- Don't call every `leaderboard` row a correction: the window moved.
- Don't infer a cause from a row; `known_repair` is the only series that says what was done.

## Pairs well with

- `vike-hl-cohort-backtest`: whether a series you backtest on was revised after the fact
- `vike-hl-top-traders`, `vike-hl-trader-profile`: the leaderboard and labels these rows change
- `vike-hl-archive`: the `revisions` daily file
