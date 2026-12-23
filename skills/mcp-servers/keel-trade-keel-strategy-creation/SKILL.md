---
name: keel-strategy-creation
description: 'Use when the person describes a trading idea and wants it built: to build, make, write or code a strategy, a trading system, a set of rules or a signal ("rank the coins on momentum, long the top two, short the bottom two, only trade when BTC is trending up", "put momentum on one scale at a few speeds", "long when price dips under yesterday''s low and comes back"), to rebuild rules from another platform in Keel, or to change the rules of a strategy they saved. Covers writing it in Keel''s DSL: finding the parts, reading their contracts, composing a rule no single component does, a clean dry run and the save. Not for a ranking of coins now (screen-creation) or for reading a backtest (backtest-and-analyze).'
license: "MIT"
compatibility: "Needs Keel's MCP server, connected in Claude with sign-in in the browser."
metadata:
  author: "Keel"
  homepage: "https://usekeel.io"
  repository: "https://github.com/keel-trade/keel-trade"
---

# Method

## Gotchas

- **A signal is not a strategy.** When the person asks for a signal, a score or
  a measure ("put momentum on one scale at a few speeds"), write a signal file:
  `Outputs(slots=["momentum"], roles={"momentum": "signal"})` in place of
  `Execution(...)`, each output ending in `Store("name")`, with no sizer and no
  weights. Its values now are a screen (step 7). `Execution` and a sizer come
  only when they ask for something that trades.
- **Compose before you settle.** When no single component does a rule, build it
  from parts: arithmetic on series, ranks, masks, branches and stored slots. The
  `composition_patterns` topic has worked ones: a rolling or running low, a
  market regime gating a ranked book, hold until out of the top N, two signals
  on one scale. Only when it cannot be composed, build the nearest and name the
  gap and why: each nearest in `composition_patterns` is a whole strategy that
  compiles as written. A concept with no match is said out loud, never approximated silently.
- **Rank-and-select** is `TopNAssetSelector` → `EqualWeightSizer` →
  `WeightCadence(duration=...)` → `FillNaN(fill_value=0.0)`
  (`rank_select_patterns`). `WeightCadence` holds the final weights, so it holds
  every gate before it too: a daily BTC gate under a 7-day cadence acts weekly.
  A gate that acts daily over a longer hold is the position-layer pattern in
  `composition_patterns`: its `TradeManager` rules (a `MaxHold`, an exit on the
  gate) hold each trade until a rule closes it, which is one choice. A literal
  rank-and-select re-picks every bar, so a coin leaves when it drops out of the
  top N. The person's words decide which; say which one the strategy does.
- **Branches** are a dict step with string keys, not a `Parallel(...)` call,
  followed by a composer or `Extract("name")`. After
  `PriceDataLoader(), Store("ohlcv")`:
  `{"fast": [Load("ohlcv"), ROC(period=10), ForecastScaler()], "slow": [Load("ohlcv"), ROC(period=40), ForecastScaler()]}, ForecastCombiner(weights={"fast": 0.5, "slow": 0.5})`.
  Each branch ends in what the composer's contract takes.
- **The clock** lives only in `Globals(target_timeframe=...)`, `1d` unless
  named. Leave `bar_offset` out unless asked: it moves every bar, and every
  result with it. Say the clock plainly ("daily bars closing at 00:00 UTC").
- **Execution:** `buffered` with a `buffer_threshold` for continuous weights,
  `on_change` for entries and exits and for rank-and-select, `every_bar` only
  for a constant basket. Set nothing the person did not ask for, and say how it
  trades ("orders only when the picks change").
- **Universe** is required: coins they named are `mode="manual"`, a scope they
  described is a criteria universe (`top_volume`, `category`); with no coins and
  no size named it is the 40 most traded (`top_n=40`), and "top N perps" is
  `top_n=N`; never write `resolved=`.

## The steps

1. Read the ask: a signal or a strategy; for a strategy, its path (a continuous
   forecast, entries and exits, rank-and-select, a direct allocation), coins,
   clock and polarity (trend-following unless they say fade, reversal or mean
   reversion). The architecture is the request's, its only source; a minor
   choice takes the default, said.
2. Find the parts: the pattern that fits (`composition_patterns`,
   `entry_exit_patterns`, `rank_select_patterns`, `strategy_patterns`,
   `data_loading`), then `keel_components_search(query=<concept>)` for each part
   it does not name. Search the concept, not only an indicator's name.
3. Read every contract in one `keel_components_get_many(names=[...])`, standard
   parts included. Check each arrow: the output type against the next input,
   the required settings, every slot read after its `Store`.
4. Write the declarations and one `Pipeline`, as below.
5. `keel_strategy_compose(dry_run=True, source=...)` until no error remains.
   Each issue's `suggestion` is the fix and its code a `rule:<CODE>` topic;
   warnings are fixed or explained.
6. Save with a name and the person's words as the description. A change to a
   saved strategy takes the same steps with its `strategy_id` and saves as its
   next version. A backtest of the saved version is one run of the plan's
   backtest allowance; one ask is one backtest, and a variant or another
   window is offered in one line, not run unasked. "Try it with X" asks for numbers: the change saved and
   read back, and a backtest beside the last one when their words ask how it
   does.
7. A signal file: after the save, `keel_screener_run` on it gives its values
   now. Read back the values, their range, how many coins have one, and the
   unit.

## The shape

```python
Globals(target_timeframe="1d")
Universe(mode="top_volume", top_n=40, market="perp")
Execution(rebalance="buffered", buffer_threshold=0.2)
Pipeline([
    PriceDataLoader(),
    ROC(period=20),
    ForecastScaler(avg_abs_target=10.0),
    ForecastCapper(limit=20.0),
    ForecastWeightNormalizer(target_leverage=1.0),
], name="momentum_top40")
```

Read it back in plain words: the rules as built, the clock, the coins, how it
trades, and anything approximated.

# References

Reference topics this workflow cites (keel_help topics):

- Step 1 — `strategy_paths` — the four paths and the chain each one takes
- Step 2 — `composition_patterns` — worked compositions for rules no single component does, and what cannot be composed
- Step 2 — `entry_exit_patterns` — the position layer: entries, exits, stops, targets, scale-outs and gates
- Step 2 — `rank_select_patterns` — rank-and-select with its hold and its dense terminal weights
- Step 2 — `strategy_patterns` — pattern snippets: pairs, beta hedge, DCA, regime
- Step 2 — `data_loading` — every loader and clock shape: carry, own-clock smoothing, two price clocks
- Step 4 — `dsl_syntax` — the declarations, branches, Store / Load and factory syntax
- Step 4 — `composition_mechanics` — branch isolation, the two mask systems, slot-reading components
- Step 4 — `universe_selection` — Universe modes, criteria and groups
- Step 5 — `rule:<CODE>` — the lesson behind a validation issue code the dry run returns
- Step 5 — `mistakes` — structural mistakes no validator code catches yet
