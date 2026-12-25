---
name: return-robustness
description: Test whether a strategy's return series is robust - serial correlation (Newey-West t-stat and Lo's autocorrelation-adjusted Sharpe ratio), performance by calendar year and by market regime, and rebalance-timing luck across start times. Use before reporting an annualised Sharpe ratio or t-stat, when one period may carry the result, or when a backtest was run at a single rebalance hour.
---

# Return robustness

**Question this answers:** does the result hold up when you stop assuming independent returns, remove the best period, or move the rebalance clock?

Three common ways a good-looking return series misleads:

1. **Serial correlation.** Smoothed or overlapping returns make `mean / sd × √(periods per year)` and the iid t-stat too large. Set `periods_per_year` for your market: about 252 for daily bars on weekday-only trading, 365 for markets that trade every day, 52 for weekly.
2. **One period carries everything.** A three-year Sharpe of 2 can be one great year and two flat ones.
3. **Timing luck.** A daily strategy rebalanced at 08:00 UTC is one draw. The same rule at 00:00 or 16:00 can give a very different Sharpe, and the reported hour is often the best one.

Use it on a per-period return series (daily is typical). Don't use it to compare many different strategies (use `selection-bias-check`), or for trade-level checks (use `trade-ledger-profile`).

## 1. Prepare the inputs

- **Returns:** per-period strategy returns, net of costs, with timestamps in strictly increasing order.
- **Regime labels (optional)** must come from information known at the time, e.g. "market index trailing 30-day return > 0". Never label a regime from the strategy's own results or from the future.
- **Offsets (optional):** the same rule rerun at several rebalance times, aligned on the same periods. Include every offset you ran, not just the reported one, and name the reported one in `reported_offset`.

## 2. Run it

```bash
python3 -I scripts/robustness.py < returns.json
```

## 3. Read it

- **`serial_correlation`:**
  - `acf`: autocorrelations up to `max_lag`.
  - `t_newey_west` against `overall.t_iid`.
  - `sharpe_annual_lo` against `sharpe_annual_naive`.

  Positive autocorrelation lowers both, and the corrected values are the ones to report (Lo, 2002; Newey & West, 1987). With overlapping holding periods, set `max_lag` to at least the overlap.
- **`by_year`, `by_regime`:**
  - Sharpe, t and `sum_r` per bucket.
  - `best_bucket_share_of_sum`.
  - `without_best_bucket`.

  If the result loses significance without its best year, the honest claim is "it worked in that year", not "it works".
- **`offsets`:**
  - The spread of Sharpe ratios across rebalance times.
  - The rank of the reported offset.
  - The `tranched` series, which is the equal-weight average of all offsets.

  Report the median or tranched figure, not the best offset. A rank of 1 out of N for the reported offset is a selection effect until shown otherwise.

## 4. Report

Give the corrected Sharpe and t-stat, the year and regime table, the result without the best year, and the offset median, spread and rank. For example: "Sharpe 2.19 (Lo-adjusted 1.97, NW t 3.41). 79% of returns came in 2024, and without 2024 the t-stat is 0.97. The reported 08h is the best of 6 offsets (median 0.72, tranched 0.57)."

## References

- A. Lo (2002), "The Statistics of Sharpe Ratios", *Financial Analysts Journal* 58(4).
- W. Newey, K. West (1987), "A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix", *Econometrica* 55(3).
- C. Hoffstein (2018), "Quantifying Timing Luck", Newfound Research blog. In its monthly-rebalance example, rebalance-day variants returned 9.6% to 11.1% per year. https://blog.thinknewfound.com/2018/01/quantifying-timing-luck/
- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley: ch. 11 on the dangers of backtesting.
