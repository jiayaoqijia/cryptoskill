---
name: vike-polymarket-smart-money
description: Smart-money signals on Polymarket, plus a one-pass market overview. Four modes — flows (markets with largest net cohort inflow), mispricings (markets where the cohort bought meaningfully below the current mid), feed (the cohort's trades one by one, newest first) and unusual (the hourly unusual-bets board - positions that looked unusual before the outcome was known); the overview combines flows and mispricings with trending markets. Use when the user asks "what is smart money buying on Polymarket", "show the smart-money trades of the last hour", "any unusual bets on Polymarket", "any prediction-market alpha", "give me a Polymarket overview" or "what's happening in prediction markets today".
allowed-tools: Bash(vike-data:*)
---

# vike-polymarket-smart-money

The "smart-money cohort" is the set of wallets with at least $1,000 of realized PnL, at least 5 resolved markets and at least $5,000 of volume. The tool reports what that cohort is doing **in markets**. It does not return a list of top traders: for one trader use `vike-polymarket-trader`.

## Command

```bash
vike-data polymarket smart-money --mode flows|mispricings [--hours N] [--category C] [--limit N] [--json]
# --hours 1-720 (default 24); --limit default 10, max 20; category names are exact
vike-data pm smart-money --mode feed --from-ms <ms> [--to-ms <ms>] [--side BUY|SELL] [--category C] [--min-trade-usd N] [--min-pnl N] [--limit N] [--cursor C] [--json]
vike-data pm smart-money --mode unusual [--block open|resolved|groups|accuracy] [--wallet 0x...] [--condition-id 0x...] [--json]
```

A flag left out is not sent, so each mode keeps the server's default. MCP: `polymarket_smart_money` with `mode` and the same parameters in snake case. REST: `/v1/polymarket/smart_money/trades` (feed) and `/v1/polymarket/unusual_bets` (unusual).

## Mode A — flows (default)

```bash
vike-data polymarket smart-money --mode flows --hours 24 --category all
```

Markets with the largest **net buy** from cohort wallets in the last N hours. `net_inflow = buy_inflow − sell_outflow`, in dollars (not shares). Useful for "where is smart money concentrating today".

Output: `condition_id`, `title`, `slug`, `smart_wallets` (cohort count), `buy_inflow`, `sell_outflow`, `net_inflow`, `trades`, `last_ts`, `yes_mid` (null when the market has no recorded mid: absent data, not zero). Best first by `net_inflow`.

## Mode B — mispricings

```bash
vike-data polymarket smart-money --mode mispricings --hours 24 --category Crypto
```

Markets where cohort wallets recently bought meaningfully **below** the current mid — the market has since moved toward the cohort's entry. A market appears only if the cohort put in at least $500 and the mid is at least 0.03 in their favour.

Output: `condition_id`, `title`, `slug`, `smart_wallets`, `last_buy_ts`, `total_buy_value`, `side`, `avg_buy_price`, `current_mid`, `delta`, `buy_value`. Best first by `delta`.

- `delta = current_mid − avg_buy_price` for the side they bought, as a probability difference (0.05 = 5 cents). It records where the cohort was early; it is not a forecast.
- `side` is `YES` (the first outcome) or `NO` (the second), not literally Yes/No: on a two-team or Over/Under market take the names from the market.

## Mode C — feed

```bash
vike-data pm smart-money --mode feed --from-ms 1796083200000 --min-trade-usd 1000 --json
```

The cohort's trades in `[from_ms, to_ms)`, newest first: `{trades, has_more, next_cursor}`. `--to-ms` defaults to `--from-ms` + 7 days, and a window is at most 7 days; without `--from-ms` it is the `--hours` before now. `--side BUY|SELL` (default both), `--min-trade-usd` (default 0), `--min-pnl` (the cohort's minimum realized P&L, default 1000), `--limit` (default 50, max 500). Page with `--cursor <next_cursor>` and the same filters while `has_more` is true. A Free account reads the last 30 days: an earlier `--from-ms` is a 403.

## Mode D — unusual

```bash
vike-data pm smart-money --mode unusual --json                       # open positions that looked unusual when placed
vike-data pm smart-money --mode unusual --block accuracy --json      # how often each score band won against its prices
```

One block of the stored hourly board (`asof` is the run, UTC). **A flag is a reason to look, not evidence of insider trading or of any wrongdoing**: who is behind a wallet and what they knew is not visible, and the `accuracy` block shows whether high scores won more often than their prices implied. Say so whenever you report a row.

- `open` (default): `rows`, one position each: `wallet`, `condition_id`, `question`, `outcome`, `usd` staked, `avg_price`, `wallet_age_days` at entry (`null` = first seen before February 2026), `markets_at_entry`, `share_of_buying_pct`, `first_buy`, `sold_pct`, `score` and `signals` (`[label, points]` pairs that add up to it), and its record on resolved markets (`luck_p`, `bets_won` / `bets_resolved`, `wins_implied`, `longshots_won`); plus `last_price` and `buying_24h` per market. The table shows `wallet`, `condition_id`, `question`, `outcome`, `usd`, `avg_price`, `score`; `--json` has every key.
- `resolved`: `markets` resolved on chain in the last 7 days, each with its winning `outcome`, `resolved_at`, `flagged` positions, `flagged_usd`, `top_score`, `rows` and a price `series`.
- `groups`: new wallets that bought one outcome within days (`same_week`) or in the same minute (`same_minute`), with their `wallets`.
- `accuracy`: per score `band`, `positions`, `won_pct`, `implied_pct`, `return_pct`; takes no `--wallet` or `--condition-id`.
- `--wallet` / `--condition-id` keep only those rows; `total` and `flagged` still count the whole block. An empty object means no board was written in 3 days.

## Market overview (3 parallel calls)

For "give me a Polymarket overview" / "what's happening in prediction markets today":

```bash
vike-data polymarket markets --category all --limit 10 --json &
vike-data polymarket smart-money --mode flows --hours 24 --json &
vike-data polymarket smart-money --mode mispricings --hours 24 --json &
wait
```

> **Polymarket snapshot (last 24h)**
>
> **Top 5 trending markets by volume**
> - `<question>` — Yes mid `<m>` (from `outcomes[]`), `volume_24h` `$X` — ends `<end_date>`
>
> **Top 5 smart-money inflows**
> - `<title>` (`<slug>`) — `<smart_wallets>` cohort wallets, `net_inflow` `$X`, `yes_mid` `<m>`
>
> **Top 5 mispricings**
> - `<title>` (`<side>`) — cohort `avg_buy_price` `<p>`, `current_mid` `<m>`, `delta` `<d>`, `buy_value` `$X`

Trim aggressively if the user asked a narrower question. About 5 credits for the three calls.

## Reading

- **Flows**: high net inflow + low `smart_wallets` count = concentrated bet (few wallets, big size). Higher conviction signal than diffuse inflow across 50 wallets.
- **Mispricings**: a large `delta` is interesting only when paired with a cohort that has a history in that category. Cross-check with `vike-polymarket-trader` on the top wallets.
- **Short-dated markets dominate.** Five-minute "up or down" markets resolve fast and show huge deltas: pass `--category` (or skip those slugs) when you want slower markets. Very short `--hours` windows (an hour or two) are noisy for the mispricing read.
- The category also scopes the cohort. An unknown category spelling returns an empty list, not an error.

## Live

```bash
vike-data stream polymarket --channel pm.positions --filter market=<condition_id> --filter min_usd=1000   # who opens, adds to, reduces or closes in a flagged market
```

`min_usd` is the size of the trade. Each event names the wallet (`subject.wallet`), `data.action`, `shares` and `avg_price`, and carries that wallet's `labels.pnl_tier` and `volume_tier` (its Polymarket tier, not membership of the cohort above). To follow chosen wallets instead, `--filter wallet=0x...` (see `vike-polymarket-trader`). Unfiltered it is 60,000 to 150,000 events an hour (measured 2026-11-02): always filter by `market` or `wallet`. Fields, timing and the one-connection rule: `vike-stream`.

## Anti-patterns

- Don't call an unusual bet insider trading, or a wallet guilty: the board flags what looked unusual, nothing more.
- Don't treat "smart-money cohort" as omniscient. They're filtered for past performance — survivorship bias applies, especially in fast-moving political markets.
- Mispricings can be slow-to-resolve. A 5% mispricing on a market resolving in 3 months might be efficient pricing for tail risk, not edge.
- Don't combine the cohort definition with strict ROI filters — the cohort is built on realized PnL, not Sharpe.
- Don't report all three overview sections if the user asked a narrower question; trending markets that closed earlier today still rank by 24h volume, so check `ended` / `end_date` before recommending a position.

## Pairs well with

- `vike-polymarket-markets` — the trending list without the cohort view
- `vike-polymarket-market-detail` — drill into a flagged market
- `vike-pm-market-diligence` — spread, depth, holders and resolution of a flagged market
- `vike-polymarket-trader` — profile the top wallets active in flagged markets
