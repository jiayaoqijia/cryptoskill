---
name: claim-to-test
description: Turn a trading idea from a paper, book, post or colleague into one falsifiable, pre-registered test on your own data, recording what was actually read and how the source's setting differs from yours. Use before implementing an idea from an external source, or when deciding which of several ideas to test first.
---

# From claim to test

**Question this answers:** what exactly would have to be true here for this idea to work, and what result would kill it?

Each untested idea taken from a source is one more trial in your search (see `selection-bias-check`). Converting ideas one at a time into explicit, pre-registered tests keeps the count honest and makes the failures informative.

## 1. Record what you actually read

- **Citation and version.** Include the preprint version or journal year, and check for later corrections.
- **Extent read.** Full text, specific sections, abstract only, or a summary by someone else. Only claim what you read.
- **The source's exact setting:**
  - assets, instrument type (cash, futures, perpetuals, options) and venues;
  - sample period and data frequency;
  - costs assumed;
  - holding horizon;
  - how the universe was formed.

## 2. State the claim narrowly

Write one sentence in the form *"In [setting], [signal] predicts [outcome] over [horizon], with [effect size] after [costs]."* If the source supports only a weaker statement (correlation, in-sample, before costs), write that weaker one.

## 3. Map the differences to your setting

Make a table with columns **source**, **yours** and **likely effect**, covering:
- venue and market structure;
- period and regime;
- horizon;
- costs and financing (borrow fees, futures roll, funding);
- universe.

Each difference is a reason the result may not transfer. Decide which ones the test must address.

## 4. Pre-register the test

Fix all of this before looking at your data:

- **Hypothesis and the competing explanations.** For example: market direction (`edge-attribution`), a known factor, or a data artifact.
- **The setup:**
  - data, universe and period, including a holdout untouched so far;
  - the primary metric and its denominator;
  - the benchmark;
  - costs and financing (see `cost-and-turnover`; `perp-pnl-ledger` for perpetual funding).
- **The pass/fail criterion.** For example: "clustered excess t > 2 on the holdout and the same sign in both halves".
- **The kill criterion.** What result means you stop working on this idea.
- **The count.** How many variants you will allow yourself, so it can be added to the trial family.

Store this as a dated note in your research log before running anything. `references/test-card.md` is a template.

## 5. After the test

Record the result next to the pre-registration, including failures. A failed idea with its conditions written down is useful later. An unrecorded one gets re-tried and inflates the search.

## Notes

- Disagreement between sources is useful: turn it into two competing, testable hypotheses rather than picking one.
- Treat social-media posts and marketing material as hypotheses only, regardless of their confidence.
