---
name: single-product-bars
description: Structure the raw trades of one product into bars - time, tick, volume and dollar bars, and information-driven tick, volume and dollar imbalance and runs bars (López de Prado, 2018, ch. 2) - with trade signing by the tick rule, session breaks, point-in-time bar timestamps, and diagnostics that compare the bar types (weekly bar counts, serial correlation, Jarque-Bera normality, variance stability). Use as the first step of building a strategy from tick or trade data, when choosing a sampling clock, or before trusting returns computed from time bars.
---

# Single-product bars

**Question this answers:** which clock should you sample this product's trades on, and do the resulting bars behave better than time bars?

Time bars sample the market at fixed clock intervals, but information arrives with trading activity, not with the clock. A 30-minute bar at the open can hold ten times the trading of one at lunch. Returns per time bar are then a mixture of very different amounts of activity, which gives fat tails and unstable variance (Clark, 1973; Ané & Geman, 2000). Sampling by activity (trades, volume or traded value), or by signs of informed trading, often gives returns closer to iid normal, but whether it does on *your* data has to be measured, not assumed.

Use it on trade-level data for one product: stock, future, currency pair or crypto asset. For a basket, spread, index or rolled future, build one series first with `multi-product-series`. To choose which bars to model, continue with `bar-sampling-methods`.

## 1. Prepare the trades

- **Columns:** time, price, size, and optionally the aggressor side (buy or sell). Trades must be in time order. Small inputs can be JSON; large files are read line by line from CSV (`trades_csv`), so memory stays flat.
- **Trade sign.** If the venue gives the aggressor side, use it. Otherwise the helper applies the **tick rule**: the sign of the price change, or the previous sign when the price is unchanged (Lee & Ready, 1991, discuss its accuracy). Trades before the first price change stay unsigned and are counted.
- **Value.** Dollar value = price × size × `multiplier` (contract size, or a conversion into one currency). It works for any currency.
- **Sessions.** For a market that trades in sessions, pass the session ends as `breaks` so that no bar spans a close. A bar cut by a break is flagged `closed_by_break`.

## 2. Choose bar types

| Family | `type` | Closes when |
|---|---|---|
| Standard | `time` | the clock interval ends |
| | `tick`, `volume`, `dollar` | trades, volume or traded value reach a fixed threshold |
| Imbalance | `tick_imbalance`, `volume_imbalance`, `dollar_imbalance` | signed flow \|Σ b·x\| exceeds E[T]·\|E[b·x]\| |
| Runs | `tick_runs`, `volume_runs`, `dollar_runs` | the larger of total buys and total sells exceeds E[T]·max(P[buy]·E[x\|buy], P[sell]·E[x\|sell]) |

- **Standard thresholds.** Pick them for a target number of bars per day, from data before the test period. Trades are never split, so a bar can overshoot its threshold.
- **Information-driven bars** sample more often when order flow is one-sided, which is when informed traders are likely active (Easley, López de Prado & O'Hara, 2012). Runs count all buys and sells in the bar, not uninterrupted sequences, as in the book.
- **Expected values.** The book estimates them as EWMAs of prior bars but gives no window. Here they start from a warm-up of trades that are not put into bars, and update after each bar with `ewma_span`. You must give `initial_expected_ticks`.
- **Watch E[T].** Updating E[T] from bars the rule itself cut short can make it shrink bar after bar until bars are a few trades long. For runs bars this is built in: max(buys, sells) is at least half the trades, while the threshold is about E[T]/2. The output shows the path of E[T] and how often it hit `expected_ticks_bounds`. If it collapses, use `"expected_ticks": "fixed"`, which keeps E[T] at its initial value and updates only the imbalance or run expectations.

## 3. Run it

```bash
python3 -I scripts/bars.py < bars.json
```

## 4. Read the diagnostics

For each bar type, the helper reports the quantities the book's chapter 2 exercises ask for, computed on close-to-close log returns:

- **`bars_per_week`** (mean and coefficient of variation, full weeks only): how stable the sampling frequency is.
- **`lag1_autocorrelation`**: serial correlation left in the returns.
- **`jarque_bera`** with its p-value, plus skewness and excess kurtosis: how far returns are from normal (Jarque & Bera, 1987).
- **`subperiod_variance_cv`**: how much the return variance changes between months (or weeks). The book compares the variance of the variances; a coefficient of variation is used so that bar types of different sizes can be compared.

How to read them:

- **Pick a bar type for the model's needs, not by habit.** For models that assume iid or normal returns, prefer the bar type with the lowest Jarque-Bera, autocorrelation and variance instability. For detecting informed flow, information-driven bars are designed to cluster when flow is one-sided, so they will look less normal.
- **Every bar is labelled with its last trade's time**, the moment it is first known. Features and labels built on bars must use this time (see `point-in-time-audit`).
- **Compare like with like.** Set thresholds so that each bar type produces a similar number of bars, otherwise a test statistic partly measures sample size.

## 5. Report

State the data (product, period, trades, how trades were signed), each bar type's settings and bar count, the diagnostic table, any E[T] collapse, and the bar type chosen and why. For example: "Dollar bars of 70k: JB 0.1 against 22.6 for 30-minute bars; chosen for the return model. Dollar imbalance bars with fixed E[T] sample 1.7× more often during one-sided flow; kept as an event source."

## References

- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, ch. 2 (sections 2.3 Bars and the chapter exercises).
- P. Clark (1973), "A Subordinated Stochastic Process Model with Finite Variance for Speculative Prices", *Econometrica* 41(1).
- B. Mandelbrot, H. Taylor (1967), "On the Distribution of Stock Price Differences", *Operations Research* 15(6).
- T. Ané, H. Geman (2000), "Order Flow, Transaction Clock, and Normality of Asset Returns", *Journal of Finance* 55(5).
- D. Easley, M. López de Prado, M. O'Hara (2012), "The Volume Clock: Insights into the High-Frequency Paradigm", *Journal of Portfolio Management* 39(1).
- C. Lee, M. Ready (1991), "Inferring Trade Direction from Intraday Data", *Journal of Finance* 46(2).
- C. Jarque, A. Bera (1987), "A Test for Normality of Observations and Regression Residuals", *International Statistical Review* 55(2).
