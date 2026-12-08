---
name: memory-leak
description: >
  Find or disprove a memory leak in JavaScript/TypeScript. Use on any diff that adds an event
  listener, timer, subscription, pending-request registry, module singleton or growing
  collection, whatever the task is about; and for a suspected or reported leak, a claim that
  retained heap grows, a no-leak verdict to demonstrate, or a retention primitive that cannot
  be paired with its release. Also on /mms-memory-leak.
maturity: experimental
---

# /memory-leak

One skill for memory leaks in JavaScript/TypeScript. Classify the task, then open **only**
the matching reference.

## When To Use

- A diff adds an event listener, timer, subscription, pending-request registry, module
  singleton or growing collection, whatever the task is about
- A leak is suspected or reported, or a claim says retained heap grows across N cycles
- A no-leak verdict is to be demonstrated rather than asserted
- A retention primitive cannot be paired with its release

## Workflow

### 1. Classify the task

| If the work is… | Open |
| --- | --- |
| Reviewing a diff: pair every retention primitive it introduces with its release site, from the code alone | [`references/static-review.md`](references/static-review.md) |
| Proving or refuting a leak at runtime: a lifecycle test, heap snapshots over N cycles beside a positive control, the retainer graph | [`references/runtime-repro.md`](references/runtime-repro.md) |

A diff gets the static review first. It hands the runtime proof any primitive it cannot pair.
