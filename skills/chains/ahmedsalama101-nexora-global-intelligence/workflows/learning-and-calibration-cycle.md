# Learning and Calibration Cycle

## Trigger
Run after a material forecast resolves, a project thesis changes state, a major event is missed, or on a scheduled review where the host has persisted records.

## Procedure
1. Declare memory availability: PERSISTENT, SESSION_ONLY or UNAVAILABLE.
2. Retrieve relevant entity, event, claim, hypothesis and prediction records; show last verification dates.
3. Revalidate stale or decision-critical claims against current sources.
4. Resolve eligible predictions only under their predeclared rules.
5. Compute only metrics supported by the registered forecast type and sample.
6. Compare against a disclosed base rate and prior version; disclose sample size and uncertainty.
7. Classify misses: discovery gap, source failure, entity-resolution error, analytical error, timing error, execution-independent market noise, or unresolved.
8. Update hypotheses through append-only state transitions; never rewrite history.
9. Convene cross-agent deliberation if a material unresolved disagreement remains.
10. Produce a learning note with process changes, owner, evidence and next review. Do not claim improvement until sufficient prospective observations support it.

## Outputs
Memory retrieval report; prediction resolution report; calibration summary or INSUFFICIENT_SAMPLE; miss/false-positive analysis; proposed protocol change; next review date.

## Failure behavior
If storage is unavailable, do not pretend continuity. If resolution data is missing, leave forecasts unresolved. If sample size is insufficient, report the limitation and retain the existing model/process without performance claims.
