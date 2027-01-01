---
name: point-in-time-audit
description: Audit a backtest or research dataset for look-ahead bias by checking that every input, label and fitted step was knowable at each decision time, and that train/test splits are purged and embargoed. Use before trusting a backtest result, when adding a new data source, or when results look too good.
---

# Point-in-time audit

**Question this answers:** could the strategy have known everything it used, at the moment it decided?

Use it for backtests, feature pipelines and ML labelling. Don't use it for code-style review or for general data cleaning that has nothing to do with timing.

## 1. Pin down the claim and the clocks

1. Write down the exact claim being tested, the decision cadence (e.g. "rebalance at every 00:00 UTC") and the data sources.
2. For every input, record up to four clocks:
   - **event time**: the period the value describes, or when the bar *closes*. A 4h candle opened at 08:00 is not known until 12:00.
   - **publication time**: when the source made it public. Fundamentals, analyst estimates, index constituents, macro data, funding rates and alternative data are often published late or revised.
   - **ingestion time**: when your system stored it. Live trading can only use data once it's ingested.
   - **decision time**: when the order is generated.
3. Any clock you cannot evidence is **unknown**. Do not assume it equals the event time.

## 2. Check availability mechanically

Run the helper with one JSON object on stdin. Timestamps must carry an explicit UTC offset, or be integer epochs with a unit. Naive timestamps are rejected on purpose.

```bash
python3 -I scripts/pit_check.py < availability.json
```

Statuses: `available`, `late` (known only after the decision), `tie` (known exactly at the decision; state the ordering rule), `unverified` (no clock is late, but publication or ingestion is not evidenced), and `unknown`. Treat `unverified` as a gap to close, not as a pass.

## 3. Walk the full decision timeline

For each fitted or chosen element, confirm it uses only information up to its own decision time:

- **Universe membership.** Was the asset listed, liquid and tradable then? Delisted assets must stay in history (no survivorship bias).
- **Normalisation and scaling.** Are z-scores, ranks, volatility scalers and regime thresholds computed on past data only? Look for full-sample means and standard deviations.
- **Parameter and model choices.** Hyper-parameters, feature selection, thresholds, direction (long/short) and exit rules must be fitted inside the training window.
- **Execution.** If the signal uses the close of bar t, the fill can't be at that same close. Model latency, the next tradable price and orders that don't fill.
- **Labels.** A label over [t, t+h] uses prices up to t+h. Include execution lag in h.
- **Revisions.** For revised series, use the vintage that existed at decision time, or record that only final values are available.

## 4. Purge and embargo overlapping labels

When labels span time, cross-validation leaks through overlapping windows (López de Prado, 2018, ch. 7). Use the helper's `purge` section to list the training samples whose label window overlaps the test window (purge), and those starting within the embargo period after it (embargo). This checks one test window; to build whole k-fold, walk-forward or CPCV splits, or audit existing ones, use `purged-cross-validation`.

```json
{"purge": {"test_start": "...", "test_end": "...", "embargo_seconds": 86400,
           "samples": [{"id": "s1", "label_start": "...", "label_end": "..."}]}}
```

Choose the embargo before looking at results, at least as long as the serial correlation of the features.

## 5. Test the code path, not just the data

- **Truncation test.** Run the signal on history ending at T, then on the full history, and compare the outputs up to T. They must be identical. Any difference means future data reaches the past.
- **Perturbation test.** Change values after T and confirm nothing at or before T changes.

## 6. Report

Return three lists: **passed** (with the evidence), **failed** (with the leaking input and by how much), and **unresolved** (missing clocks). If anything is unresolved, narrow the claim. For example: "valid if the earnings data was published before the next session open".

## References

- M. López de Prado (2018), *Advances in Financial Machine Learning*, Wiley, ch. 7 (purged k-fold CV, embargo).
- E. Chan (2013), *Algorithmic Trading: Winning Strategies and Their Rationale*, Wiley, ch. 1 (look-ahead and survivorship bias).
