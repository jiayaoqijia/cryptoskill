---
name: race-condition
description: >
  Find, diagnose or disprove a race condition in JavaScript/TypeScript. Use on any diff that
  adds or alters a retry, cancellation, supersession, debounce or throttle, lock, queue, async
  state machine, listener registration or unawaited promise, whatever the task is about; and
  for a suspected or reported race, an ordering guarantee to prove, or a concurrency test that
  may not exercise the race. Also on /mms-race-condition.
maturity: experimental
---

# /race-condition

One skill for race conditions in JavaScript/TypeScript. Classify the task, then open **only**
the matching reference.

## When To Use

- A diff adds or alters a retry, cancellation, supersession, debounce or throttle, lock, queue,
  async state machine, listener registration or unawaited promise, whatever the task is about
- A race is suspected or reported, including a flaky end-to-end test
- An ordering guarantee is to be proven rather than asserted
- A concurrency test may pass without exercising the race

## Workflow

### 1. Classify the task

| If the work is… | Open |
| --- | --- |
| Auditing a diff: name the ordering assumption each race-prone primitive makes and check it from the code alone | [`references/static-review.md`](references/static-review.md) |
| Diagnosing a reported race: find the second actor, reproduce the window, bisect | [`references/investigation.md`](references/investigation.md) |
| Proving an ordering guarantee: force the interleaving in a test and show it happened | [`references/runtime-repro.md`](references/runtime-repro.md) |

A diff gets the static review first. It hands the runtime proof any primitive it cannot settle.
