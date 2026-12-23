---
name: keel-screen-creation
description: 'Use when the person asks which coins are highest or lowest on something right now ("which coins are paying the most funding, and is that unusual for them?", "top movers this week", "who is paying for the losing side"), wants a list of coins to look at again tomorrow, or asks to filter, sort, label or retitle a screen. Covers building a Keel screen: a table of coins ranked now on a measure (funding, returns, open interest, an indicator), the values it stores and the view that shows them. Not for a strategy that trades (strategy-creation) or for what a saved strategy holds today.'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **Outputs, then the view.** A screen stores one to three values per coin,
  each ending in `Store("name")`, with no sizer and no weights. A threshold,
  filter, sort, colour, title or top-N over a stored value is the view, never a
  second output: "coins with negative X" is one output, X, and
  `Rule(Raw("x") < 0.0)`.
- **Clock and coins.** The person's clock, else `1h` for flow data (funding,
  open interest) and `1d` for price signals. A new screen covers
  `Universe(mode="top_volume", top_n=40, market="perp")`; coins they named are
  `mode="manual"`; "top N" is `top_n=N`; all or every perp only when they say so.
  Say the defaults taken.
- **Readable values.** `ROC(period=7)` is a % change. Funding is a rate per
  hour, so `Scale(by=8760, unit="rate_per_year")` makes it a rate a year. A rank
  across coins replaces each coin's value with its place among the others;
  `CrossSectionalZScore` is a rank-normal score
  (about ±1.97 at 40 coins) whose label names the value then the scale,
  `Column("Funding · rank across coins (σ scale)", unit="score")`. Rank a change
  or a ratio, never raw open interest or volume.
- **"Unusual for them"** sets each coin against its own past (now against its
  N-day mean), not against the other coins: `screen_recipes` has "Funding right
  now vs its 7-day average".
- **A signal** is the same file with every output's role declared,
  `Outputs(slots=["carry"], roles={"carry": "signal"})`, and no view saved;
  `keel_screener_run` shows its values now.
- **A recipe is a start.** Its top-and-bottom filter shows the extremes and
  hides the rest; keep it only when the extremes are what was asked.
- **Run before the view.** A saved screen has no values until
  `keel_screener_run` runs it. A re-sort, or a rank by another output, is
  `keel_screener_view` with `run_id`, `ranked_by` and `order`, which runs
  nothing. A run with no dates covers 120 days plus warm-up; read its data
  notes.
- **Label it.** A kept screen gets `Page(title=..., about=...)` and one
  `Column("Label", unit=...)` per output through `keel_screener_view_set`,
  starting from `keel_screener_view(include_view_source=true)`; an unlabelled
  output shows its slot name. Viewers get a threshold control on the value a
  filter reads:
  `Rule(Raw("x") < Control("below", 0.0, range=(-1, 0.5), label="Below"))`.

A saved screen is a snapshot until its refresh is switched on in the Keel app;
never say it updates by itself.

## The steps

Build it as a strategy is built: find the parts, read every contract in one
`keel_components_get_many`, dry-run with `keel_strategy_compose`, fix, then
save it, or run it unsaved with `keel_screener_run(source=...)`.
`Outputs(slots=[...])` stands in place of `Execution(...)`. Quote the result's
unit sentences.

## Output

The card where the host draws it; one sentence on what it ranks, over which
coins, on which clock; the top values with their units and the as-of bar.
Never "top picks", "buy" or a forecast.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `screener` — what a screen is, roles and units, refreshing a saved screen, the plan limits
- Any step — `screen_recipes` — request to outputs, pipeline and view, for every shipped template and preset
- Any step — `view_language` — Columns, Page, Lines / River / Scatter / Table, Rule, TopN and controls
- Any step — `composition_patterns` — a percentage change before a rank, a flat N-day mean, other compositions
- Any step — `data_loading` — loader and clock shapes: carry, own-clock smoothing, two clocks
- Any step — `rule:<CODE>` — the lesson behind a validation issue code the dry run returns
