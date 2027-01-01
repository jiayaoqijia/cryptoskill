---
name: selection-bias-check
description: Decide whether a backtested strategy or signal survives the number of variants that were tried, using multiple-testing corrections (Holm, Benjamini-Hochberg, Bonferroni), the Probabilistic and Deflated Sharpe Ratios, Minimum Track Record Length, the Probability of Backtest Overfitting (CSCV), and White's Reality Check with Romano-Wolf step-down p-values. Use when a "best" strategy was picked from many, before reporting a Sharpe ratio or a p-value as significant.
---

# Selection-bias check

**Question this answers:** after accounting for everything that was tried, is the winner still distinguishable from luck?

Use it whenever a result came out of a search: parameter sweeps, feature mining, rule generation, or repeated tweaks after looking at the test data. Don't use it for a single test that was fully pre-specified (just report it), or for questions about bugs or leakage (use `point-in-time-audit`).

## 1. Reconstruct the trial family first

The correction is only as honest as the family it is given.

- **List every variant evaluated:** parameters, features, universes, directions, exits, cost assumptions, and rules that were "just checked" and dropped. Include the failures.
- **Include earlier rounds.** If the test period was looked at and the strategy changed afterwards, that period is now development data.
- **Note dependence.** Variants that differ only slightly are strongly correlated. Bonferroni and Holm stay valid but become conservative. Say so.
- **If the full history of trials is lost, say so.** A table of winners only can't support a claim about the whole search.
- **A log of every backtest** (`backtest-pitfalls`, `trials` section) gives N and V and writes the `sharpe` input for section 3.

## 2. Fixed family with p-values: adjust them

```bash
echo '{"pvalues": {"alpha": 0.05, "values": {"rule_a": 0.003, "rule_b": 0.04}}}' \
  | python3 -I scripts/selection.py
```

- **Holm** controls the family-wise error rate and is never less powerful than Bonferroni (Holm, 1979). Use it when you need "no false positives".
- **Benjamini–Hochberg** controls the false discovery rate under independence or positive dependence (Benjamini & Hochberg, 1995). Use it when you screen many candidates and can accept some false positives.
- Adjusting only the survivors of an earlier screen is wrong. Adjust the full family.

## 3. Sharpe ratio after a search: deflate it

All Sharpe ratios here are **per period, not annualised**, and `n_obs` counts the same periods.

```bash
echo '{"sharpe": {"returns": [...], "n_trials": 200, "sr_variance": 0.0009}}' \
  | python3 -I scripts/selection.py
```

- **PSR** is the probability that the true Sharpe exceeds a benchmark, given the sample length, skewness and kurtosis (Bailey & López de Prado, 2012). Negative skew and fat tails lower it.
- **DSR** is the PSR measured against the Sharpe ratio you would expect from the *best of N unskilled trials* (Bailey & López de Prado, 2014). `sr_variance` is the variance of the per-period Sharpe ratios across all N trials, and must be computed from those trials, not guessed.
- If N is unknown, report DSR for a range of plausible N and say which one you believe.
- **Minimum Track Record Length** (`min_trl`) is the number of observations needed for PSR to reach the confidence level (default 0.95, `min_trl_confidence`). `min_trl_vs_sr0` uses the deflated hurdle instead of SR*. If the track record you have is shorter, the honest answer is "not enough data yet", not "no edge".

## 4. Full matrix of variants: probability of backtest overfitting

When you still have the return series of **every** configuration tried, test the search itself:

```bash
echo '{"pbo": {"n_blocks": 16, "returns": {"cfg_a": [...], "cfg_b": [...]}}}' \
  | python3 -I scripts/selection.py
```

- **How it works.** The rows are cut into `n_blocks` contiguous blocks. For each of the C(S, S/2) ways to use half the blocks as in-sample, the in-sample best configuration is ranked out-of-sample. **PBO** is the share of splits where it lands at or below the out-of-sample median (Bailey, Borwein, López de Prado & Zhu, 2017). It involves no randomness.
- **Read with it:**
  - `prob_oos_loss`: how often the in-sample winner loses money out of sample.
  - `degradation_slope`: a negative slope means a better in-sample score predicts a worse out-of-sample one.
  - `most_selected`: whether one configuration wins consistently or the winner changes every split.
- **A single PBO is noisy.** On pure noise its median is about 0.5, but individual samples vary widely. In this repo's check over 20 noise samples it ranged from 0.19 to 0.80. A low PBO is not proof of an edge: one lucky variant can win in every split. Use PBO together with DSR, never alone.
- **Inputs matter.** It needs every configuration, aligned on the same dates. With fewer than about 10 configurations it's coarse, and the helper warns. `n_blocks` must divide the number of rows. Trim the oldest rows and say so.

## 5. Many strategies against a benchmark: Reality Check and Romano-Wolf

When you have the return series of every variant and a benchmark, test **which** variants beat the benchmark while controlling the family-wise error rate, keeping their correlation intact:

```bash
echo '{"reality_check": {"strategies": {...}, "benchmark": [...], "n_boot": 2000, "mean_block": 10, "seed": 1}}' \
  | python3 -I scripts/selection.py
```

- **`reality_check_p`** (White, 2000) tests whether the *best* variant beats the benchmark after accounting for the search.
- **`romano_wolf`** (Romano & Wolf, 2005) gives a step-down adjusted p-value for every variant, so it identifies *all* variants that beat the benchmark, not only the best.
- **Resampling.** It uses the stationary bootstrap (Politis & Romano, 1994) with geometric blocks of mean length `mean_block`. Choose a block length longer than the serial dependence in the returns.
- **Randomness is explicit.** The seed, `n_boot` and `reality_check_mc_se` are reported. A p-value of 0 means below 1/`n_boot`. Rerun with another seed when a result is near α.
- **Limits.** The statistics are not studentized, and the Reality Check becomes conservative when many clearly bad variants are included (Hansen, 2005). Don't pad the family, and don't drop variants after seeing them.

## 6. Robustness that corrections cannot give

- **Chronological holdout.** Freeze the rule before seeing new data, with a timestamped spec.
- **Stability across sub-periods, assets and sides.** An edge that lives in one month, one asset or one regime is fragile.

## 7. Report

State the family size and how it was counted, the correction used, the adjusted p-values or DSR, the MinTRL against the hurdle you care about, PBO if the full matrix exists, and what's left uncertain, e.g. "N between 150 and 400; DSR ranges from 0.71 to 0.86".

## References

- S. Holm (1979), "A Simple Sequentially Rejective Multiple Test Procedure", *Scandinavian Journal of Statistics* 6(2).
- Y. Benjamini, Y. Hochberg (1995), "Controlling the False Discovery Rate", *JRSS B* 57(1).
- D. Bailey, M. López de Prado (2012), "The Sharpe Ratio Efficient Frontier", *Journal of Risk* 15(2).
- D. Bailey, M. López de Prado (2014), "The Deflated Sharpe Ratio", *Journal of Portfolio Management* 40(5).
- D. Bailey, J. Borwein, M. López de Prado, Q. Zhu (2017), "The Probability of Backtest Overfitting", *Journal of Computational Finance* 20(4).
- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley: ch. 11–14 on backtesting and backtest statistics.
- H. White (2000), "A Reality Check for Data Snooping", *Econometrica* 68(5).
- J. Romano, M. Wolf (2005), "Stepwise Multiple Testing as Formalized Data Snooping", *Econometrica* 73(4).
- J. Romano, M. Wolf (2016), "Efficient Computation of Adjusted p-Values for Resampling-Based Stepdown Multiple Testing", *Statistics & Probability Letters* 113.
- D. Politis, J. Romano (1994), "The Stationary Bootstrap", *Journal of the American Statistical Association* 89(428).
- P. R. Hansen (2005), "A Test for Superior Predictive Ability", *Journal of Business & Economic Statistics* 23(4).
- C. Harvey, Y. Liu, H. Zhu (2016), "... and the Cross-Section of Expected Returns", *Review of Financial Studies* 29(1).
