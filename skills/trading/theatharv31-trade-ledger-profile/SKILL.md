---
name: trade-ledger-profile
description: Profile a closed-trade ledger for holding-period distribution, overlapping positions, peak concurrency, slot-capacity limits, exit-reason mix and dependence on the best trade or day. Use when checking that a backtest trades the horizon it claims, before sizing or capacity estimates, or when a result might rest on a few outliers.
---

# Trade-ledger profile

**Question this answers:** does the ledger show the strategy you think you tested?

Summary statistics hide structural problems. A "24h strategy" may exit most trades at a 2h stop. A "diversified" book may be one trade stacked five times. A great year may be one day.

Use it on any closed-trade ledger with entry and exit times. Don't use it for mark-to-market return series without trade boundaries.

## 1. Run the profile

```bash
python3 -I scripts/ledger_profile.py < ledger.json
```

Set `horizon_edges_hours` to buckets that matter for the strategy, and `stated_horizon_hours` to the horizon the strategy claims.

## 2. Read it in this order

1. **Horizon.**
   - Compare the median and the buckets with the claim. If many trades sit outside `stated_horizon_hours`, the result measures a different horizon than the one described.
   - Look at P&L per bucket. Often the short-duration bucket is all stop-losses and the long one carries the profit.
2. **Exit reasons.**
   - Count and P&L by reason (stop, target, time, signal).
   - If stops dominate the count while time exits carry the P&L, the stop level is a key parameter and needs its own robustness test.
3. **Overlaps.**
   - Overlapping trades on the same (strategy, asset, side) mean pyramiding or duplicate signals. Check whether the backtest's sizing and capital assumptions allow it.
   - Overlapping trades also make returns serially dependent, so count them before computing t-stats.
4. **Peak concurrency and capacity.**
   - The maximum number of open trades decides capital and margin needs. A per-trade return with no capital model can't be turned into a portfolio return.
   - Add `"capacity": {"max_per_asset_side": N, "max_total": M}` to replay the ledger under slot limits. It shows which trades could not have been taken and the P&L that remains. Trades are admitted in entry order (ties by id), and a slot frees at the trade's exit.
   - If the skipped trades carry much of the P&L, the backtest needs capital it did not model.
5. **Concentration.**
   - Compare `total_without_best_trade` and `total_without_best_day` with the total.
   - If removing one trade or one day flips the sign, the evidence is one event, not a strategy.
6. **Sides.** Compare count, P&L and win rate for long versus short.

## 3. Follow-ups

- Concentrated P&L: test sub-periods and leave-one-asset-out.
- Horizon mismatch: re-run with the exit rule matching the claim, or restate the claim.
- Overlap: decide whether to allow, cap or merge signals, and re-run with that rule fixed in advance.

## 4. Report

Give the trade count, horizon summary, share outside the stated horizon, exit-reason table, overlap count, peak concurrency, capacity result (if used) and the two concentration stresses. Say plainly whether the ledger matches the described strategy.
