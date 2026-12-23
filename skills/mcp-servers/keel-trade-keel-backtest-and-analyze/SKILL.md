---
name: keel-backtest-and-analyze
description: 'Use when the person asks how a strategy performs or what it would have done: "how does it perform?", "what''s the Sharpe or drawdown?", "what do you get?", "my own backtest says it does very well, what do you get?", "with and without", "against just holding BTC", or to run or test it on a period or coins it has not seen. Covers running a Keel backtest and reading it: the window, return, drawdown and costs, the result by coin and month by month, funding apart from price, and the mechanism behind it. Not for writing or changing the strategy (strategy-creation) or for whether the result is real (overfit-check).'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **Read before you run.** A stored run of the version and window asked about
  is read with `keel_backtest_summarize(backtest_id=...)`; run a backtest when
  none matches or the person asks. With no dates a run takes the strategy
  clock's default window. Several runs are read with one
  `keel_backtest_compare`. One ask is one run: a grid, another window or a
  variant is named in one line rather than run.
- **The window, always.** Name the dates; results over different windows do not
  compare. When a new period is read, set it beside the period the strategy was
  built on.
- **By coin and month by month.** `keel_backtest_summarize` with
  `series="totals"` splits the P&L by coin and by source (price, funding, fees,
  slippage), and with `periods="monthly"` adds each month's return and
  drawdown; `keel_backtest_positions` lists each position from entry to exit.
  Say whether one coin or one month carries the result or it is spread across
  many.
- **Costs** are the answer's `fee_share`: the share of the gross profit fees
  took.
- **The mechanism, not the outcome.** Say why it made or lost money ("two-thirds
  of the gain comes from being out of the market more", "it rests on one
  rally"), not only when. A warning is reported as the answer words it, never
  turned into an edit on its own.
- **"Is it real?", "are costs eating it?", "does it hold on other coins?"** The
  `research_recipes` topic names the study for each; planning one spends
  nothing.

## Output

One sentence with the version, the window, the return, the max drawdown and
the Sharpe; then the by-coin and month-by-month read, costs and funding, and
why, as a mechanism.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `platform_operations` — the backtest window rule: the default window per clock, warm-up and the data floor
- Any step — `backtest_costs` — the fee and slippage model every run applies
- Any step — `research_recipes` — which study answers is it real, are costs eating it, split it by X, is it getting weaker
- Any step — `trading_domain` — trend against mean-reversion behaviour, too few trades on a short bar
