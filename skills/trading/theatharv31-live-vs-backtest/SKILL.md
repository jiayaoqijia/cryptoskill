---
name: live-vs-backtest
description: Reconcile live or paper fills against the backtest's decisions - match by decision id, measure slippage in basis points, delay and fill ratio, find missed, unmatched and mismatched fills, and show whether costs and misses concentrate in the strongest signals. Use when live results lag the backtest, before scaling a strategy, or when asked where the backtest-to-live gap comes from.
---

# Live vs backtest

**Question this answers:** where does live performance lose money compared with the backtest?

The gap between backtest and live is rarely one big error. It's usually four small things:

- **Slippage:** fills worse than the price the backtest assumed.
- **Delay:** the market moves between the decision and the fill.
- **Missed and partial fills:** the backtest assumed every order filled in full.
- **Selection:** the strongest signals move fastest, so they suffer most from all three.

Averages hide the last one. A 5 bp average slippage can be 2 bp on weak signals and 14 bp on the strong signals that carry the P&L.

Use it when you have a log of the decisions the strategy made, with an id, the backtest's assumed price and quantity, and optionally signal strength and backtest P&L, plus the venue's fills tagged with the same id. Don't use it to measure the cost model's assumptions on their own (use `cost-and-turnover`).

## 1. Prepare the inputs

- **Decisions** come from the **same** code path that produced the backtest, run in shadow mode next to live trading, so each decision has an id and the price the backtest would have used.
- **Fills** come from the venue and are tagged with the decision id (client order id). Several partial fills per decision are fine.
- **Signal** (optional) is the strength the strategy ranked on. Give it on every decision or on none.

## 2. Run it

```bash
python3 -I scripts/reconcile.py < reconcile.json
```

## 3. Read it

- **`slippage_bps`** (mean, median, p90, max) and the notional-weighted mean. Positive is a cost on both buys and sells. Compare it with the cost assumed in the backtest.
- **`delay_seconds`:** time from the decision to the first fill. A long tail means orders are reaching the market late.
- **`fill_ratio`** and **`missed`:** `backtest_pnl_of_missed` is P&L the backtest counted and live never had the chance to earn.
- **`by_signal_bucket`:** bucket 1 holds the weakest signals and the last bucket the strongest. If slippage, misses or partial fills rise with signal strength, the backtest overstates exactly the trades that matter. Fix the execution, for example with passive orders, smaller size or faster routing, or model the cost by bucket.
- **`unmatched_fills`, `mismatched_fills`:** fills that don't belong to a decision (manual trades, other strategies, bugs) or that disagree on asset or side. Every one needs an explanation.

## 4. Report

State the number of decisions, fills, misses and unmatched fills, the slippage distribution against the assumed cost, the P&L lost to misses, and the bucket table. For example: "103 of 120 filled. Slippage 5.5 bp mean against 2 bp assumed. It rises from 2.3 bp in the weakest bucket to 13.6 bp in the strongest, where 8 of 24 decisions missed. Missed decisions carried 25% of backtest P&L."

## References

- A. Perold (1988), "The Implementation Shortfall: Paper versus Reality", *Journal of Portfolio Management* 14(3).
- L. Harris (2003), *Trading and Exchanges*, Oxford University Press: trading costs and order types.
- M. Isichenko (2021), *Quantitative Portfolio Management*, Wiley, ch. 5 (trading costs and market elasticity).
