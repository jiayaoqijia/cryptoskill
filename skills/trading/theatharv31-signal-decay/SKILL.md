---
name: signal-decay
description: Measure how fast a cross-sectional signal's predictive power decays - rank information coefficient (IC) by execution delay, ICIR, iid and Newey-West t-stats, share of the edge retained after a delay, and an alpha half-life. Use when choosing rebalance frequency or execution speed, when a signal may be too fast to trade, or before assuming a backtest's same-bar execution.
---

# Signal decay

**Question this answers:** how much of the signal is left by the time you can actually trade it?

A backtest that trades at the bar the signal is computed on assumes zero delay. If most of the information is gone one period later, the live strategy is trading noise. The **information coefficient (IC)** by delay shows the decay directly.

Use it on a panel of signal values and per-period asset returns. Don't use it for a single-asset timing signal (the cross-sectional rank IC needs several assets per period), or to judge P&L after costs (use `cost-and-turnover`).

## 1. Align the data

- `signal` at time t must be known **at** t, from data published before t (see `point-in-time-audit`).
- `returns` at time t is the return over the period **starting** at t. Delay d then pairs the signal at t with the return of period t + d: d = 0 is trading immediately and d = 1 is trading one period later.
- Periods must be consecutive with none missing. The helper can't check this, so fill or mark gaps first.

## 2. Run it

```bash
python3 -I scripts/decay.py < panel.json
```

## 3. Read it

- **`by_delay`:**
  - the mean rank IC (Spearman, average ranks for ties);
  - the ICIR (mean / sd);
  - the iid and Newey-West t of the mean IC;
  - the share of periods with a positive IC;
  - `retained_vs_delay0`.
- **The decision number** is the IC at the delay you can really achieve. A typical daily cross-sectional IC is a few percent, so even small losses to delay matter.
- **`half_life_periods`** comes from a log-linear fit over the leading delays with a positive IC. It assumes exponential decay and is noisy, so read it together with the table. A half-life below one period means the signal needs faster execution than the backtest's period.
- **Fundamental law.** Grinold's approximation, IR ≈ IC × √breadth, shows why a small IC across many independent bets can still be valuable, and why losing a third of the IC to delay costs a third of the expected information ratio.

## 4. Report

Give the IC with its NW t at delay 0 and at your realistic delay, the share retained, and the half-life with its caveat. For example: "IC 0.090 (NW t 6.7) at d = 0, 0.072 at d = 1 (79% retained), and 0.035 at d = 3. Half-life ≈ 1.7 periods."

## References

- R. Grinold (1989), "The Fundamental Law of Active Management", *Journal of Portfolio Management* 15(3).
- R. Grinold, R. Kahn (2000), *Active Portfolio Management*, 2nd ed., McGraw-Hill.
- W. Newey, K. West (1987), "A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix", *Econometrica* 55(3).
- M. Isichenko (2021), *Quantitative Portfolio Management*, Wiley, ch. 2 (forecasting).
