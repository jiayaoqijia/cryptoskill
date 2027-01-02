# Prediction Ledger Schema

## Purpose
Measure forecast quality over time without confusing a forecast with a scenario, recommendation, score or trading instruction.

## Eligible records
A prediction is an explicit, falsifiable statement about an outcome not yet known at registration time. A scenario is conditional ("if X, Y may follow") and is not scored unless converted into a separately registered, testable forecast. A LONG/SHORT recommendation is not itself a prediction. Opportunity/Risk scores and confidence labels are not probabilities.

## Immutable registration
Register before the outcome is observable. Preserve the original text and registration timestamp. Corrections are append-only and cannot change the original forecast. If the forecast was registered after the outcome became knowable, mark it `INELIGIBLE_POST_HOC`.

## Required fields
- prediction_id, schema_version, created_at_utc, created_by
- entity_id / market_id and exact outcome variable
- forecast_statement and direction/class
- horizon: start, end, timezone, expiry rule
- probability: numeric 0..1 only when explicitly supplied and calibrated as a probability; otherwise null
- confidence_label: optional low/medium/high, never treated as probability
- baseline/base_rate and source, if available
- resolution_source and deterministic resolution rule
- evidence_refs available at registration; no future evidence
- status: OPEN, RESOLVED, EXPIRED, CANCELLED_WITH_REASON, DISPUTED, INELIGIBLE_POST_HOC
- outcome, resolved_at_utc, resolver and resolution_evidence
- score fields only when eligible and mathematically applicable

## Resolution rules
Define the target, observation source, sampling convention and threshold before the horizon starts. Resolve only from the declared source or a documented equivalent. If the source fails, target is ambiguous, or outcome is not observable, mark DISPUTED/UNRESOLVED; do not force a score. Expiry without a resolvable outcome is not automatically a miss.

## Scoring
- Binary probability forecasts: Brier score = (p - o)^2; lower is better.
- Binary probability forecasts may also use log loss with explicit clipping policy fixed before evaluation.
- Categorical forecasts: use an appropriate proper scoring rule only if the full probability distribution was registered.
- Directional or point forecasts: use a predeclared error metric and baseline; do not retrofit the metric after observing outcomes.
- Non-probabilistic forecasts: report hit/miss or directional accuracy only when the resolution rule is objective; do not report Brier/log score.
- Never score a confidence label, heuristic score or conditional scenario as if it were a probability.

## Evaluation discipline
Report sample size, eligible denominator, unresolved count, horizon, domain, baseline and confidence interval where supportable. Segment calibration by domain and horizon only when sample sizes are disclosed. Avoid conclusions from tiny samples. Track false positives, false negatives, misses, near misses and abstentions. Compare against simple base rates. Preserve all forecast vintages.

## Anti-gaming rules
No retroactive edits, selective deletion, denominator changes, cherry-picked windows or silent relabeling. Include every eligible registered forecast in the relevant report. Document exclusions and cancellation reasons. Separate model/process changes by version so performance is not blended across materially different systems.

## Output
Each review states: registered, resolved, unresolved, eligible, score/metric, baseline, sample size, limitations, drift signals and next review. If there are too few observations, say `INSUFFICIENT_SAMPLE`; do not claim calibration or predictive improvement.
