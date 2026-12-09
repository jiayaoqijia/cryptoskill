---
name: analytics
description: >-
  Product analytics and event tracking (Segment events). Use when adding or
  modifying a Segment event, migrating or reviewing tracked events, or writing
  tests for analytics call sites.
maturity: stable
base: true
---

# Analytics

Use this skill for product event tracking.

## When to use

- Adding or migrating event tracking in UI or non-UI code
- Writing or updating tests for analytics call sites
- Reviewing a PR that introduces or changes tracked events
- Deciding where an error is reported (Sentry or Segment), or adding a `captureException` or similar call in a `catch` block

## Workflow

1. Register this interaction in the repo's event catalog. Reuse an existing catalog name only when this control is another instance of that same interaction (same dashboard event, same owners).
2. Attach properties on the event builder.
3. Send the built event through the tracking entry point.
4. In UI tests, mock `useAnalytics` as the repo overlay specifies (including files that already mock the hook). In non-React tests, assert the builder and the tracking helper.

## Error Reporting: Sentry vs Segment

Sentry is for **unexpected** errors only. An **expected** error is a failure the app anticipates and already handles, such as a user's device being out of disk space (surfaced to the user with a toast). Reporting those to Sentry buries actionable errors in noise, so track them as an analytics error in Segment instead.

### Decision

```mermaid
flowchart TD
  start([Error caught]) --> env{"Caused by the user's environment (device, storage, connectivity)?"}
  env -- Yes --> handled
  env -- No --> ext{"Caused by a known external condition (third-party outage, rate limit)?"}
  ext -- No --> sentry["Unexpected: keep it in Sentry"]
  ext -- Yes --> handled{"Already handled gracefully (toast, retry, fallback)?"}
  handled -- No --> sentry
  handled -- Yes --> act{"Would an engineer act on a single occurrence?"}
  act -- Yes --> sentry
  act -- No --> expected["Expected: track it with trackErrorAsAnalytics, not Sentry"]
  expected -.-> payoff["Pays off most when it is a large share of an existing Sentry issue group, with one dominant cause hiding actionable ones (for example, about 95% of Chrome persistence write errors were FILE_ERROR_NO_SPACE)"]
```

### Moving an expected error from Sentry to Segment

1. **Classify by a stable marker** (error message substring or error type) and keep the constant and the classifier helper in one shared module, so every call site and the UI use the same check.
2. **Skip only the Sentry report.** Keep the user-facing behavior (toast, callback, state flag) unchanged.
3. **Skip the follow-up telemetry too.** If a "recovered" or "retry succeeded" event is sent to Sentry after the failure, suppress it for the expected case as well.
4. **Track it with the repo's `trackErrorAsAnalytics`** (the repo overlay lists its entry points, payload and volume limits). Pass the caught error, or a stable marker constant, and a `source` unique to this failure case, not one shared by a whole file or package. Call it where analytics is reachable (a controller or a UI analytics hook), not inside low-level shared libs that have no access to it. For a very high-volume error, lower its sampling rate instead of letting it use up the shared per-session budget.
5. **Keep other failures in Sentry.** Narrow the exclusion to the exact marker, and add tests for both sides: the expected error is not captured and still notifies the UI, and a different error is still captured.
6. **Verify:** no Sentry event for the expected error, and the repo's error analytics event (named in the repo overlay, `Error Occurred` in the extension) with the expected `source` and error message.

Reference implementation: metamask-extension#48523 (`FILE_ERROR_NO_SPACE` write failures in `PersistenceManager`).

## Common Pitfalls

| Mistake | Correct Approach |
|---------|-----------------|
| Report an expected, already-handled error (disk full, offline, user-cancelled) to Sentry | Track it with `trackErrorAsAnalytics` instead, and keep Sentry for unexpected errors |
| Drop the Sentry report for an expected error but also drop the user-facing handling | Only the Sentry call goes. Toasts, callbacks and state flags stay |
| Match an expected error with a broad check that also swallows unexpected ones | Match the exact marker and test that a different error is still captured |
