---
name: vike-hl-liquidation-radar
description: Where Hyperliquid liquidations are likely - which liquid symbols have the most open interest near liquidation, where one symbol's liquidation clusters sit around the mark now and how they moved step by step (5 minutes to 4 hours, by holder and leverage), what a BTC move would liquidate across cross-margin accounts with everything else they hold, which liquidations just happened, the cascades and a minute-by-minute replay of one, the positions closest to their liquidation price, liquidations per cohort, how well the map matched what was liquidated, and a live feed of positions entering the liquidation zone, of liquidations as they print and of leveraged position changes. Use when the user asks "which coins are closest to a liquidation cascade" / "where are ETH liquidations clustered" / "liquidation heatmap" / "how did the BTC liquidation levels move today" / "what would a 10% BTC drop liquidate" / "who just got liquidated on Hyperliquid" / "biggest liquidation cascades this week" / "which whales are near liquidation on BTC" / "were whales or small wallets liquidated" / "does the liquidation map work" / "alert me to big liquidations".
allowed-tools: Bash(vike-data:*)
---

# vike-hl-liquidation-radar

Four reads of the same idea and a live feed, 1 request per call. Risk and the heatmap come from 5-minute position snapshots, so they are inferred; the liquidation events are read from the liquidated accounts' own fills since 2026-08-03 (inferred from snapshots before).

## Chain

```bash
vike-data hl liquidations --view risk --min-value-usd 50000000 --json       # symbols with $50M+ open, ranked by percent_risk
vike-data hl liquidations --view heatmap --symbol ETH --bins 20 --json      # liquidation value per price bin
vike-data hl liquidations --view heatmap --symbol BTC --interval 1h --start 2026-12-04T00:00:00Z --json   # the map hour by hour
vike-data hl cross-margin --move -10 --json                                 # what a 10% BTC drop liquidates through cross margin
vike-data hl liquidations --view fills --symbol ETH --direction long --limit 50 --json   # recent long liquidations
vike-data candles hl ETH --interval 1h --limit 48 --json                    # distance from the mark to the clusters
vike-data hl liquidations --view cascades --min-usd 5000000 --json          # cascades of $5M+ over the last 7 days, newest first
vike-data hl liquidations --view replay --symbol BTC --start <first_ts> --end <last_ts> --json   # one cascade, minute by minute
vike-data hl liquidations --view near_liquidation --symbol BTC --cohort whales --within-pct 5 --json   # open positions within 5% of liquidation
vike-data hl liquidations --view by_cohort --axis size --json               # the last 24 hours' liquidations per size cohort
vike-data hl liquidations --view accuracy --symbol BTC --json               # crossed levels against USD liquidated, per day
```

The same over MCP: `hl_liquidations` with `view` `fills`, `risk`, `heatmap` (the history parameters `start`, `end`, `at`, `interval`, `cohort`, `leverage_band`, `step_pct`), `cross_margin` (`at`, `move`), `cascades` (`symbol`, `start`, `end`, `min_usd`, `gap_s`), `replay` (`symbol`, `start`, `end`), `near_liquidation` (`symbol`, `cohort`, `leverage_band`, `within_pct`, `at`), `by_cohort` (`symbol`, `start`, `end`, `axis`) or `accuracy` (`symbol`, `start`, `end`, `interval`). REST: `/v1/hyperliquid/liquidations/cascades`, `/liquidations/replay`, `/liquidations/by-cohort`, `/liquidations/map-accuracy`, `/symbols/{symbol}/near-liquidation`. Over curl (`X-API-KEY: $TOKEN`, the credential as `vike-core` says): `https://data.vike.io/v1/hyperliquid/symbols/BTC/liquidation-heatmap?interval=1h&start=2026-12-04T00:00:00Z`, `https://data.vike.io/v1/hyperliquid/liquidations/cross-margin?move=-10`.

## Reading

- **`risk`**: rows `symbol`, `total_value_usd`, `risk_value_usd`, `percent_risk` (a **fraction**, 0.234 = 23.4%), `positions_count`, `at_risk_count`. A position is at risk when it sits within half of its liquidation buffer. The ranking is by `percent_risk`, so without `--min-value-usd` thin HIP-3 and micro-cap markets lead. Add `--axis size|pnl|pnl_abs --cohort <label>` to ask the same of one cohort.
- **`heatmap`** (`--symbol` required, `--bins` 5-500): bins are equal-width over +-50% of `mark_price`, each with `liquidation_value_usd`, `positions_count`, `long_value_usd`, `short_value_usd`, `most_impacted_cohort`. **Long liquidations sit below the mark** (price falling), shorts above. `coverage` says what the map leaves out (positions beyond +-50% and those with no liquidation price), so a cluster is a floor.
- **`heatmap` over time**: any of `--start`, `--end`, `--at`, `--interval`, `--cohort`, `--leverage-band`, `--step-pct` turns the map into `levels`, one per step (`ts`, `snapshot_ts`, `mark_price`), each with `bins` of `--step-pct` width (`0.1`, `0.2`, `0.5` default, `1.0` percent) holding `long_usd` (longs liquidated if the price falls to the bin) and `short_usd` (shorts, if it rises to it), for positions within 12% of their mark. `--interval` `5m` or `15m` covers the last 30 days, `1h` (default) or `4h` from 2026-01-01; at most 500 steps a call (page by moving `--start`); `--at` gives the one step at or before an instant. `--cohort` here is who holds the level: `all`, `whales` (by account size), `smart` (by realized-PnL rank), `others`, `hlp` (Hyperliquid's own vault and its child vaults); `--leverage-band` `up_to_5x`, `5_to_10x`, `10_to_20x`, `over_20x`. A step is the open levels at one snapshot, not a sum. The table prints one row per step and non-empty bin. **A Free account reads the last 30 days of this history** (an older `--start` is refused with a message saying so).
- **`cross-margin`**: every account with a cross BTC position is one margin pool; BTC moves, every other price is held still, and an account whose equity falls below maintenance is liquidated whole, its other cross positions with it. Per BTC move from -40% to +20% in 1% steps (`--move -10` for one): `move_pct`, `btc_price`, `accounts`, `btc_long_usd`, `btc_short_usd`, `other_long_usd`, `other_short_usd` (the other coins closed), `median_leverage`; `--json` adds `coins` (the 25 largest other coins closed) and `top_accounts`. The envelope says the `hour`, `accounts` and `already_below_maintenance`; portfolio-margin accounts are not modelled. Hourly from 2026-08-11; the latest hour is open to every account, `--at` a past hour (Free plan: the last 30 days, a 403 before that). Not modelled: partial liquidation, margin top-ups, margin tiers.
- **`fills`**: `--direction` is the side of the position that was CLOSED (`long` = longs liquidated = price falling). `--wallet <addr>` asks whether one wallet was liquidated; `--min-usd` drops the small rows. `--include closed_pnl,hlp` adds each row's realized PnL (null on an inferred row) and whether the wallet is HLP; `--totals true` puts the count and USD of the whole filter on the first page; `--interval 5m|15m|1h|4h|1d` answers `buckets` instead (per bucket `long_usd`, `short_usd`, their counts, USD-weighted prices and largest liquidation).
- **`risk --by cohort --symbol BTC`**: one row per cohort of `--axis` for that symbol, ladder order; `--totals true` answers `{rows, totals}` over every symbol whatever `--min-value-usd` and `--limit` keep.
- **`cascades`**: one symbol's liquidations no more than `--gap-s` apart (default 60 s) that together reach `--min-usd` (default $1,000,000), newest first, default the last 7 days (at most 31 a call): `symbol`, `first_ts`, `last_ts` (milliseconds), `count`, `wallets`, `usd`, `long_usd`, `short_usd`, `price_first`, `price_last`. A cascade is what the window holds of it.
- **`replay`** (`--symbol`, `--start` = a cascade's `first_ts`, `--end` = its `last_ts`, at most 6 hours apart): 30 minutes either side, the 1-minute `candles`, every `liquidations` row (with its `wallet`), and `steps`: the open liquidation levels at each 5-minute snapshot. Those levels are kept 30 days: an older cascade has no steps, and a `notes` line says so.
- **`near_liquidation`** (`--symbol` required): open positions within `--within-pct` (default 12, max 25) of their own liquidation price, largest first: `wallet`, `side`, `size_usd`, `leverage`, `margin_usd`, `liquidation_price`, `mark_price`, `distance_pct`, `margin_mode`, `size_cohort`, `pnl_cohort`, `hlp`; the first page's `summary` has the 50 largest a side and the last 24 hours' liquidations against volume (`squeeze`). `--cohort all|whales|smart|others|hlp`, `--leverage-band`, `--at` (from 2026-05-08).
- **`by_cohort`** (default the last 24 hours, at most 31 days): `count`, `value_usd`, `long_usd`, `short_usd` per cohort of `--axis size|pnl`. Each liquidation counts under the cohort its wallet had in the hour BEFORE it, never a later one; a wallet with no label that hour is `unknown`.
- **`accuracy`** (from 2026-01-01, default the last 7 days per `1d`, at most 90 days): per bucket `crossed_usd` (levels inside the hour's closes), `crossed_with_wicks_usd`, `liquidated_usd`, `share` = liquidated / crossed (null when nothing was crossed), plus `totals`. A ratio of two sums: levels and liquidations are not matched position by position.
- `cascades`, `replay`, `near_liquidation --at`, `by_cohort` and `accuracy`: a Free account reads the last 30 days (a 403 says so).
- Liquidation prices move with margin, price and funding; a cluster is a snapshot, not a level that will be hit.

## Live

```bash
vike-data stream hl --channel hl.liq_risk hl.liquidations --filter coin=BTC,ETH,HYPE --filter min_usd=1000000
```

- **`hl.liq_risk`**: a position of $100,000 or more announced once as its `liq_ratio` reaches 0.80 (0 = at entry, 1 = at the liquidation price), not again until it drops below 0.70 or closes. It comes with each position capture, about every 12 minutes. The first capture after the channel starts sends every position already in the zone with `prev: null` (about 300 on 2026-11-02); after that `prev: "out"` = just entered. `data` has `direction`, `liq_ratio`, `mark_price`, `entry_price`, `liquidation_price`, `size_usd`, `leverage`.
- **`hl.liquidations`**: each liquidation from the account's own fill, typically within a minute or two, `data.direction` the closed side, `size_usd`, `mark_price`; no size floor of its own.
- `min_usd` is the position size on `hl.liq_risk` and the liquidation size on `hl.liquidations`. A stored rule for one wallet: `vike-data alerts create --type hl_liq_proximity --wallet 0x... ...` (see `vike-alerts-setup`).
- **`hl.positions`**: the fills that change a big position (a wallet of $250,000 or more, or a position that size before or after the fill), each with `data.leverage` and `data.liquidation_px` of the wallet's position BEFORE the fill (the last capture, up to about 25 minutes old; `null` for an `open`; a `liquidation_px` of 0 means none) and `labels.tags`. `min_leverage=20` keeps the fills of positions at 20x or more (a `null` never matches); `tag` filters the wallet's trader tags; `min_usd` is the FILL's size (a floor of $1,000 you cannot lower). `hl.liq_risk` and `hl.liquidations` refuse `min_leverage` and `tag`, so it cannot share the command above:

```bash
# instead of the line above (one connection per key and path: a second `stream hl` replaces the first with 4410), or under its own key
vike-data stream hl --channel hl.positions --filter coin=BTC,ETH,HYPE --filter min_leverage=20
```

## Answer template

> Closest to a cascade among symbols with at least $50M open: `<symbol>` `<percent_risk>` (`$risk` of `$total`). `<ETH>`: `$V` of long notional liquidates between `<p1>` and `<p2>` (`<x%>` below the mark), `$W` of shorts above `<p3>`; the map covers `<c>` of open notional. Last hour: `<n>` long liquidations, largest `$M`. A 10% BTC drop would liquidate `<accounts>` cross accounts: `$B` of BTC longs and `$O` of other coins they hold.

## Anti-patterns

- Don't rank micro-cap or HIP-3 markets next to BTC without the notional floor.
- Don't write `percent_risk` as a percent without multiplying, or treat the heatmap as complete.
- Don't predict a cascade: say where open interest is exposed.
- Don't sum the heatmap's history steps: each step is the levels open at one snapshot.
- Don't read a high `accuracy` `share` as a forecast: it says how much of the crossed levels were liquidated in that past window.

## Pairs well with

- `vike-hl-asset-briefing`, `vike-hl-cohort-positioning` (who holds the exposed side), `vike-hl-oi-flow` (liquidations in the open-interest flow), `vike-candles`, `vike-stream`
- `vike-hl-archive`: the hourly liquidation levels as daily files (`liq_levels_hourly`)
