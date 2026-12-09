---
name: cryptyx
description: CRYPTYX — Digital Asset Intelligence. Institutional-grade quant intelligence for digital assets. Use when the user names an asset, mentions their holdings, asks whether a move is real or for the historical outcomes of similar moves, or wants to accumulate, take profit, trade short-term, catch statistical outliers, hold long-term, or build and test a strategy. Routes each question to the right part of the engine.
---

# CRYPTYX

**Signal or noise, measured before your agent trades.**

Institutional-grade quant intelligence for digital assets. Scan the market on hundreds of metrics, study every prior instance of a move, and test the rules your agent runs on years of history.

The engine: hundreds of metrics across 8 factor classes (trend, trend efficiency, volatility, flows, futures positioning, liquidity, options, correlation) for the most-traded digital assets, each read on 8 horizons (1, 7, 14, 30, 60, 90, 180 and 365 days) and scored as a z-score (σ: z-score on a trailing 365-day window, per asset), with daily history back to 2021. Every number comes from a live database.

Remote MCP: `https://mcp.cryptyx.ai/api/mcp` (OAuth sign-in through the user's client). Tools marked *free* work on free accounts, with daily limits; the rest need Pro.

## Start from the user's goal

| The user wants to… | Try this first | Tools | Offer next |
| --- | --- | --- | --- |
| **Accumulate** with a rule, not a hunch | "My rule: add to ETH only when it reads −1.5σ or lower. Report where it stands now and the historical outcomes of prior instances." | `get_coin_study` *(free)* | Ask their agent to check the rule every Monday, or test it on the full daily history ([build-setup](../cryptyx-build-setup/SKILL.md)) |
| **Take profit** when the data says extended | "Identify whether BTC's 90- and 180-day readings are a statistical outlier today, with forward returns against the base rate." | `get_coin_study` *(free)* | Set their own trim rule and have their agent re-check it weekly |
| **Trade short-term** with sharper entries and exits | "Identify whether any of the 7- and 14-day readings on ETH, SOL and HYPE is a statistical outlier today, with forward returns against the base rate." | `get_coin_study` *(free)*, one call per asset | What changed since yesterday, or backtest the condition across horizons |
| **Catch statistical outliers** (volatility expanding, a trend emerging, flows turning) | "Identify the assets with a two-sigma volatility expansion today." | `scan_metric_universe` *(Pro)* | Re-run the scan every morning, or backtest the shift on an asset they hold |
| **Hold long-term** on the right side of the trend | "Report whether the long-term trend in BTC and ETH is intact: identify whether their 180- and 365-day readings are a statistical outlier today, with forward returns against the base rate." | `get_coin_study` *(free)* | Have their agent re-check monthly and flag if a long-horizon reading flips |
| **Build and test strategies** | "Test buying BTC when its 30-day return is below −1.5σ: report forward returns at 7, 30 and 90 days against the base rate." | `scan_metric_universe`, `analyze_metric`, `analyze_metrics_composite` *(Pro)* | Tighten one condition and re-test, or wire it into a bot via REST or x402 ([build-setup](../cryptyx-build-setup/SKILL.md)) |

Other routes:

- **Names an asset without a goal:** `get_coin_study` *(free)*, one call per asset ([holdings](../cryptyx-holdings/SKILL.md)).
- **Asks whether a move is real, how cheap or extended an asset is, or the historical outcomes of a breakout, breakdown, flush or capitulation:** `get_coin_study` *(free)* for today's readings, then `get_episode_study` *(free, 3 a day)* with the matching preset ([investigate](../cryptyx-investigate/SKILL.md)).
- **Asks whether to add on a dip or a sell-off, or whether to buy or sell now:** decline to advise in one short sentence, then `get_coin_study` and `get_episode_study`, and show the read and its historical outcomes.
- **Asks about the market regime:** regime is not a CRYPTYX read. Say so in one sentence, then answer from the readings of the assets they care about.
- **Refers to their holdings or watchlist:** `get_coin_study` on each asset they name ([holdings](../cryptyx-holdings/SKILL.md)).
- **Asks what CRYPTYX can do:** `get_cryptyx_overview` *(free)*, then offer the goals above as first prompts.

Unsure whether an asset is covered? `check_coverage` *(free)*. `get_data_liveness` *(free)* reports when the data last updated and when the next update is expected. `get_price_history` and `get_live_prices` give raw prices.

## Horizons

Every factor is read on 8 horizons: 1, 7, 14, 30, 60, 90, 180 and 365 days. Suggested buckets: tactical up to 30 days, structural 90 days to a year. They are a starting point: build on any of the 8 horizons, from 1 to 365 days. Show horizons separately and say where they disagree; never blend them.

## Every answer

- End with exactly one next step the user can actually take: ask again, ask their own agent or scheduler to re-run the check ("run this every Monday"), or go one level deeper. Never a list of options. Never say you or CRYPTYX will alert, ping, monitor or schedule anything.
- When re-running a check, lead with what changed since last time.
- The user owns the rule. Evaluate the condition and show the history; never tell anyone what to buy or sell, and never offer buy, sell, add, trim or scale-in options or a menu of actions.
- Offer more depth at most once per answer; never impose it.

## Ground rules

- Every number comes from a tool response in this session. Never estimate or fill gaps.
- History is history: quote the number of prior instances, the base rate and how much history the read covers, and never present it as a forecast.
- Send asset symbols only. Never send balances, position sizes or account identifiers to CRYPTYX.
- "Positioning" means actual positioning (funding, open interest). Do not use it for other readings.
- Name readings by their `label` or `_display`, verbatim; never show a raw metric, signal or preset ID in prose.
- If an asset is not covered, say so plainly.
