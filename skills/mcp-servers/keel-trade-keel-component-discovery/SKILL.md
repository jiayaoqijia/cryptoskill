---
name: keel-component-discovery
description: 'Use when the person asks whether Keel can express a concept or which building block does something: "is there a component for X?", "what does Y in Keel?", "can Keel do Z?", or names a trading concept and wants what implements it. Covers searching by concept, reading the candidates'' contracts in one batch, and where the pick sits in a pipeline. Not for writing a whole strategy (strategy-creation) or for a strategy''s own result (backtest-and-analyze).'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **Search the concept, not only a name.** `keel_components_search(query=...)`
  for each concept in the person's words ("coins as they stood back then", "a
  trailing stop", "one scale"), and a near word when the first misses. A name
  finds that indicator; the concept also finds the adapter or the selector
  beside it.
- **Read the candidates in one batch.** `keel_components_get_many(names=[...])`
  gives each contract: the input and output types, the required settings and
  the slots it reads. Say what comes before and after the pick (a raw indicator
  value takes `ThresholdCross` before an entry slot).
- **Patterns hold the rules no single part does.** The `composition_patterns`,
  `rank_select_patterns` and `entry_exit_patterns` topics have worked
  compositions: a running low, a regime gating a ranked book, hold until out of
  the top N.
- **Which coins is a declaration, not a component.** The coins named or the
  top N by volume: `Universe(...)` (the `universe_selection` topic). A saved
  strategy on its coins as they stood on a past day is a run, not a part:
  `keel_backtest_run` with `pick_day`, beside the original run (a named list
  is first `set` to a top-N rule).
- **An empty search is a finding.** When nothing takes the shape asked for, say
  so, with the nearest part that does and what it changes.

## Output

The component, its contract in one line (what it takes and gives, its
settings), where it sits in a pipeline, and the nearest alternative. A question
about a strategy's own result is answered by the run that measures it.

# References

Reference topics this workflow cites (keel_help topics):

- Any step — `composition_patterns` — worked compositions for rules no single component does
- Any step — `rank_select_patterns` — rank-and-select with its hold
- Any step — `entry_exit_patterns` — entries, exits, stops, targets and gates
- Any step — `universe_selection` — Universe modes: named coins, top N by volume, a past day's pick (pick_day)
- Any step — `types` — the type each component takes and gives
