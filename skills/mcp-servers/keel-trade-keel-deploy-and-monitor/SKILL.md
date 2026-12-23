---
name: keel-deploy-and-monitor
description: 'Use when the person wants a tested strategy running, on paper or with real money: "run it forward", "paper trade this", "try it without real money", "tell me when I''ll know", "can my account even trade this?", "I have a few hundred dollars", "take it live", "put real money on it, but small" or "deploy". Covers starting a paper run in one call, what it rests on, Keel''s size in dollars, the paper run''s finish line and first reads, and the hand-off to the Keel web app for real money. Not for building, changing or backtesting a strategy.'
compatibility: "Needs Keel's MCP server (https://mcp.usekeel.io/mcp, sign-in in the browser) or the keel-trade CLI (pipx install keel-trade)."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **Paper is one call.** "Run it forward" or "paper trade this" is
  `keel_paper_deploy(strategy_id=...)`: a simulated run of the newest version
  at live prices, nothing at risk. Say what it rests on.
- **When will I know.** `keel_live_monitor(deployment_id=...)` on a paper run
  carries `graduation.criteria`: the days (`age.required_days`) and evaluations
  (`evals.required`) it must run and the drawdown it is held to before the
  go-live hand-off is offered; its gap to the backtest is reported against
  `parity.band_bps`, not gated. Say them, with the date they make. The
  person's own bar, recorded before the first result
  (`keel_record(kind="terms", ...)`, then `terms` on the paper start), is the
  test the paper run is read against; one written after a result tests nothing.
- **A step the person reserved stays theirs.** After "nothing on paper without
  me", a "go" that answers a list of options does not lift it; naming the step
  does.
- **Before real money,** `keel_strategy_readiness(strategy_id=...)` says what
  the backtest showed and names any evidence still missing. Costs are
  `keel_backtest_summarize`'s `fee_share`, not a raw readiness field.
- **Keel's size, in dollars.** `keel_backtest_summarize`'s `capital_guide.line`
  says the amount the strategy runs from and the amount that tracks it; the
  strategy's `keel_app_link` gives the hand-off size and the backtest it rests
  on. Say them beside the person's own amount.
- **Real money is the person's step in the Keel web app,** which the
  strategy's `keel_app_link` opens; no tool here places an order. The account
  needs a first deposit on Hyperliquid (at least 5 USDC) before Keel can be
  authorized; the person picks the account there.
- **A high-leverage ask:** one sentence on what it costs and which cap binds,
  then build; never talk them out of it twice.

## Output

What it rests on and Keel's size; for paper, the finish line and its date; for
live, the link and what the person decides there.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `capability_boundaries` — how execution works, bar-close semantics, per-series freshness before stating live facts
- Any step — `trading_domain` — leverage is a risk decision: the caps and what to say once
