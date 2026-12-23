---
name: keel-portfolio-review
description: 'Use when the person asks how their running strategies are doing together: "how are my books?", "anything need me today?", "is my paper book still running?", "which one is the weakest?", "is it the same bet as what I already run?", "broken, or a bad stretch?", or about several running strategies at once. Covers reading the running books in one overview: what needs attention, each book''s age, return and gap to the backtest it rests on, and how a new strategy would sit beside them. Not for one backtest (backtest-and-analyze).'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **One read first.** `keel_find(question="overview")` holds every book at
  once: each paper and live run with its return, its gap to the backtest it
  rests on, what needs attention, idle strategies and free slots. What needs
  attention comes first; a book with nothing flagged takes one line.
  `keel_live_monitor(deployment_id=...)` reads one book in depth.
- **A young book.** Under about 60 trading days a result says little about an
  edge: give its age beside its numbers. Its gap to its backtest is the
  same-days comparison; the backtest's whole-window result is a fact for when
  the person asks.
- **Broken, or a bad stretch.** A book is broken when it does something its
  rules do not (no orders when they trade, an error, a stale bar); a bad
  stretch is a book trading as built while the market goes against it.
  `keel_live_monitor` carries its status and last evaluation; the backtest's
  own worst stretch is the comparison.
- **What a book made**, when the person asks, is realized and unrealized
  apart.
- **"Is it the same bet?"** A new strategy beside the running books is
  `keel_backtest_compare(members=[...])`: its backtest with the backtests the
  books rest on (the overview's `rests_on`), read together on one window;
  `paper` or `live` as a member once the books share 30 days. The Compare
  study (`keel_research_plan(template="compare", ...)`) measures more on the
  plans that include it. The worst week of the whole set comes from the same
  members.
- **Changing a book.** A slower rebalance is a new version of its strategy,
  backtested beside the last one. On paper, `keel_paper_deploy` starts a
  version and `keel_paper_control` updates, pauses or stops a run.

## Output

What needs attention, then each book in one line: its age, return and gap to
its backtest.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `capability_boundaries` — bar-close semantics and per-series freshness: what a recorded view can state
- Any step — `research_recipes` — the Compare for the same bet, and the Check's correlation with what runs
- Any step — `trading_domain` — why a short sample is noise; leverage caps
