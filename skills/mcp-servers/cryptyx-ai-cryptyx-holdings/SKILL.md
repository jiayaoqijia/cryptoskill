---
name: cryptyx-holdings
description: The CRYPTYX asset study for the crypto assets a user holds or watches - where each stands on its shorter and longer horizons, the historical outcomes of prior instances of similar readings, and what changed since last time. Use when the user asks for a CRYPTYX read of their crypto holdings or watchlist, e.g. "run a CRYPTYX check on my BTC, ETH and SOL".
---

# CRYPTYX: the asset study on your holdings

Follow the [CRYPTYX router](../cryptyx/SKILL.md).

## Each asset: the study

`get_coin_study` for one asset *(free, daily limit)* returns:

- **tactical** (7-14 days) and **structural** (60-180 days) lenses. Each has a `state` (for example stretched, neutral, washed out) and `readings`. Every reading has its z-score (σ: z-score on a trailing 365-day window, per asset), a tag that follows from the z-score (Beyond −2σ to Beyond +2σ), and where it sits against the market (`pctl_market`). Readings marked `positioning` are funding or open-interest readings.
- **Historical outcomes** (`what_followed`) on each reading at least ±1σ from normal: the asset's prior instances at least as far from normal, with forward returns at 7, 30 and 90 days against the asset's base rate. With few prior instances, they are listed one by one (`recent`) instead of averaged; say how many there were.
- **standing** and **risk**: where today's return ranks among all prior returns on record, volatility and drawdowns.
- **history.label**: how much history the read covers. Quote it verbatim.
- `fit_line`: one line on how the two lenses fit.

For several assets, call it once per asset and keep the comparison to one short table.

How to present it:

1. Open with the `fit_line` and each lens's state in one or two sentences.
2. Name the two or three readings furthest from normal, in plain words, with their z-score and tag.
3. If a reading has history, give it as history: "In the 5 prior instances of SOL's 90-day return this far from normal, 90-day forward returns ranged from −44% to +550%." Always include the number of prior instances, the base rate and the history window. Never call it a forecast.
4. For the historical outcomes of moves like this, go on to `get_episode_study` ([investigate](../cryptyx-investigate/SKILL.md)).
5. Offer one next step.

## Recurring checks: lead with what changed

When the user checks the same assets on a schedule run by their own agent, open with what moved since the last check ("Since last week: …"). If nothing changed, say so in one line.

## Register

Concise and quantitative. Name readings by their `label` or `_display`, verbatim; never show a raw metric, signal or preset ID in prose. Describe what the engine shows. The user decides what to do.
