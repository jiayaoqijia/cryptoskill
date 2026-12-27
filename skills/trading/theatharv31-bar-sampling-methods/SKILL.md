---
name: bar-sampling-methods
description: Choose which structured bars a model or test should learn from - downsampling baselines (linspace and seeded uniform sampling) and event-based sampling with the symmetric CUSUM filter, with a fixed or volatility-scaled threshold, event counts, spacing and threshold sensitivity (López de Prado, 2018, section 2.5). Use after building bars and before labelling or fitting, when there are too many bars to model, or when a strategy should only act after a significant move.
---

# Bar sampling methods

**Question this answers:** which bars should a model or a test actually use?

Bars from `single-product-bars` or `multi-product-series` are usually too many, and most of them carry nothing a strategy would act on. Fitting on all of them dilutes the signal and makes overlapping observations look like independent evidence. Reducing the sample *evenly* keeps that dilution. Sampling at *events* keeps the observations where something happened, which is when a strategy would place a bet.

Use it on any series of bars or prices with timestamps. The event times it returns are the starting points for labelling (for example the triple-barrier method, López de Prado, 2018, ch. 3) and for event-driven tests.

## 1. Pick the input and its units

Give `bars` (with the `field` to use, usually `close`) or a plain `series`, and the `transform`: `log` for prices, so the threshold is a log return, or `none` for a series that is already a spread or a signal. The helper refuses to guess this, because the CUSUM threshold is in the transformed units.

## 2. Methods

**Downsampling (book section 2.5.1), as a baseline**

- `linspace`: every `step`-th bar. Simple, but the step is arbitrary and the result depends on which bar you start from.
- `uniform`: `n` bars drawn at random with an explicit `seed`. This removes the starting-bar dependence.
- Neither chooses bars by what happened in the market, so neither keeps the informative ones.

**Symmetric CUSUM filter (book section 2.5.2)**

- It accumulates changes upward and downward separately, S⁺ = max(0, S⁺ + Δx) and S⁻ = min(0, S⁻ + Δx), and fires an event when one side passes ±h. Only that side resets.
- It detects a move of size h away from the last reset level, however long the move takes, and ignores noise that goes back and forth. The CUSUM statistic is due to Page (1954). The book cites Lam & Yam (1997) for its use in trading.
- `threshold`: a fixed h, in transformed units (for example 0.015 for 1.5% with `log`). Comparisons are strict, as in the book's code.
- `threshold_vol_multiple` with `vol_span`: h_t = k × the EWMA root mean square of *past* changes. This is our extension, not the book's: it keeps the event rate steadier when volatility changes. The first `vol_span` changes only warm up the estimate.
- `cusum_grid`: event counts for several fixed thresholds, to show how sensitive the sample is to h.

## 3. Run it

```bash
python3 -I scripts/sampling.py < sampling.json
```

## 4. Read it

- **`count`, `up`, `down`, `share_of_changes`:** how much the sample shrinks, and whether it is balanced between up and down events.
- **`observations_between_events`:** very short gaps mean events overlap. Labels built on them will share information, which matters for cross-validation (see `point-in-time-audit` on purging).
- **`cusum_grid`:** choose h before looking at strategy results, from the event rate you need. If a result only holds for one h, count every h you tried as a trial (`selection-bias-check`).
- **Compare with a downsampling baseline of the same size.** If a model trained on CUSUM events is no better than one trained on a uniform sample, the events add nothing.

## 5. Report

State the input and transform, the method and threshold (with how it was chosen), the number of events against the number of bars, the up/down split, the spacing, and the grid of counts.

## References

- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, ch. 2 (section 2.5: sampling for reduction, event-based sampling) and ch. 3 (labelling).
- E. S. Page (1954), "Continuous Inspection Schemes", *Biometrika* 41(1–2).
- K. Lam, H. Yam (1997), "CUSUM Techniques for Technical Trading in Financial Markets", *Financial Engineering and the Japanese Markets* 4.
