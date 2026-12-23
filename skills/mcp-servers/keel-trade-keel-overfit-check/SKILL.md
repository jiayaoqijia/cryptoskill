---
name: keel-overfit-check
description: 'Use when the person asks whether a result is real: "is it real?", "is this overfit?", "does this actually work?", "did I get lucky?", "is it fragile?", "what if costs double?", "out-of-sample" or "walk-forward", or wants a robustness check of a strategy. Covers Keel''s Check study: costs, delay, chance, its best coins left out and the stretch after its split, each read against the person''s own bar. Not for a first read of a backtest (backtest-and-analyze) or for writing the strategy (strategy-creation).'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **"Is it real?" is the Check.** `keel_research_plan(template="check",
subjects=[<strategy id>])` plans it on one strategy version: the backtest,
  `CostStress` (fees and slippage up to six times), `DelayStress` (orders 1 to 3
  days late), `DeflatedSharpe` (the Sharpe lowered for the versions tried),
  `WithoutBestCoins`, `ResampledPaths` and the return before and after its split
  day. The plan answer says what each step spends and what the account's plan
  includes; planning spends nothing. `keel_research_run` runs that plan and
  `keel_research_get` reads the result.
- **An idea with no strategy yet** ("long when price dips under yesterday's low
  and comes back") is built and saved first (the `strategy-creation` method),
  then checked.
- **A rule that loses before costs** is answered by that: costs, delay and
  chance can only make it smaller. The idea is tested with a control: the
  same exits after entries on other days.
- **Windows.** With no dates the Check reads the last 365 days and splits them
  two thirds of the way through. A stretch the person names is first
  one backtest on it beside the stretch the strategy was built on, on the same
  coins and costs: the built-on result first, then the new one. The Check on
  that stretch (`days={"start": ..., "end": ...}`, `split="YYYY-MM-DD"`) is the
  next option. Date every number.
- **"Did I get lucky with 20?"** is the map of that setting (`template="map"`,
  one to three `SettingAxis` calls): `Neighbours` sets the chosen value beside
  the ones a step away. A result that holds only at one value rests on that
  value.
- **"Would anything have done that?"** compares the result with chance: the
  Check's `DeflatedSharpe` and `ResampledPaths`, and on plans with the entries
  study, its `EventReturns` against random dates.
- **Read every row**, not an average: one window that lost, or one coin that
  carries the result, is the finding. A result that holds describes the history
  it was measured on.
- **The bar is the person's.** Keel measures; each number is read against the
  bar they stated ("a Sharpe above 1 in every window"). Without one the numbers
  stand on their own: what held and what moved, with no grade.

## Output

One sentence: what held and what moved, with the version and the dates,
beside the result on the period it was built on. Then the rows behind it,
costs and delay first, and what the result rests on.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `research_recipes` — which study answers is it real, are costs eating it, how the settings behave, and what each plan includes
- Any step — `research` — the plan and run forms, subjects, days and the split
- Any step — `trading_domain` — the complexity ladder, and which settings are the sensitive ones
