---
repo: va-mmcx-terminal
parent: perps-review-pr
---
## Terminal criteria

Required for Terminal changes, in addition to the Perps families above.

- [ ] Cover every way in and out of a screen
  Prevents: A back button that works from one entry and not another. See references/shared.md#navigation-entry-and-exit-parity
- [ ] Provider-Agnostic Perps Code
  Hyperliquid-specific logic stays behind the `@metamask/perps-controller` provider interface, never in UI or feature code. See references/terminal.md#provider-agnostic-perps-code
- [ ] Mobile Parity
  Before implementation, MetaMask Mobile's matching flow, validation, copy and controller use are checked and matched unless the ticket explicitly requires a difference, which the PR explains. See references/terminal.md#mobile-parity
- [ ] Reuse and Types
  Controller and shared utilities, and Mobile's controller selectors, actions and state shape, are reused with no parallel state or copied logic. See references/terminal.md#reuse-and-types
- [ ] Legacy Local Formatters
  Terminal's `formatFee`, `formatPercentage`, `formatSize`, `formatTablePrice` and `formatUsd` (`src/features/perpetuals/utils/`) are legacy copies: a PR that uses, extends or calls one migrates that… See references/terminal.md#legacy-local-formatters
- [ ] Forced Testnet
  `config.hyperliquid.forceTestnet` (`src/features/perpetuals/config/hyperliquid.config.ts`) is authoritative: code that reads network state respects it (for example `client-factory.ts`,… See references/terminal.md#forced-testnet

## Verdict and handoff

- [ ] Reconcile outcomes, then choose the verdict
  Prevents: An unchecked rule reported as passed, or a verdict that does not match the findings.
  Reconcile the changed-file/acceptance-criteria inventory with the rule outcomes before choosing a verdict. Every applicable rule needs evidence or an explicit gap: a gap the author owes is a finding, a reviewer-side gap is listed as not verified.
  Choose APPROVE, COMMENT or REQUEST_CHANGES using the policy in references/report-template.md. A confirmed Perps anti-pattern remains blocking. Keep the exact recommendation in the host JSON. For a binary pass/issues host, only APPROVE maps to pass; COMMENT and REQUEST_CHANGES map to issues. On pass, keep issues empty and retain non-blocking nits in line-comments.json. Never report an unchecked claim as passed.
  Concrete Production Trigger Gate: every `Major` / `Blocker` / `must_fix` finding MUST include a concrete `Trigger:` stating the exact realistic user action or valid protocol/API sequence that reproduces the bug in production. If no realistic production trigger exists (e.g., synthetic corrupted primitive types from a trusted exchange's own typed API, impossible microtask injection, or invisible writes to a GC'd object), classify it as `Minor` / `Nit` (`suggestion` / `nitpick`) and NEVER `REQUEST_CHANGES`.
  Severity calibration — keep a high bar for `Major` / `REQUEST_CHANGES`: confirmed domain anti-patterns, real concurrency races, wrong leverage or order dispatch, broken TP/SL linkage, user-visible memory leaks, contract/API breaks, security or auth bypasses, and broken tests or CI.
  Classify as `Minor` / `Nit` (`COMMENT`, NOT `REQUEST_CHANGES`): (1) speculative malformed-upstream-schema fuzzing where an exchange's or upstream service's own typed WebSocket/REST API would have to send corrupted primitive types (e.g., a numeric `orderType` on a valid order object), unless the PR explicitly claims to harden untrusted third-party parsing; (2) unreachable dev/preview-only edge cases with zero user-visible impact (e.g., writing to a garbage-collected `WeakMap` for an already-disposed provider, or an idempotent cache invalidation when no view is mounted); (3) pure style preferences, comment phrasing, or minor test-helper refactors when behavior and regression coverage are already solid.
  Follow-up / re-review convergence — **Round 2+ Scope Lock**: check only prior findings and concrete regressions in `inputs/since-last.diff`; do not re-audit untouched lines to invent new speculative blockers. **Round 3+ Convergence Gate**: reserve `REQUEST_CHANGES` strictly for unresolved prior blocking defects or concrete production regressions introduced by the fix delta — `finish` refuses `REQUEST_CHANGES` without a concrete blocking (`must_fix`/`major`/`blocker`) finding, and refuses `REQUEST_CHANGES` on any round when all line comments are advisory-only (`suggestion`/`nitpick`/`minor`/`nit`).
  See references/shared.md#blocking-review-checks
- [ ] Write the review report
  Prevents: A posted review nobody can scan.
  Write artifacts/review.md from references/report-template.md; full ledger to artifacts/review-ledger.md. Copy this template, replace its content and keep its order and marks. Follow the host's verdict/header fields. Keep findings concise, with only one collapsed Details for agents section; preserve full evidence and prior-round history in the ledger.
- [ ] Write line comments and learnings
  Prevents: Findings with no line to act on.
  Write artifacts/line-comments.json using the host contract, or {"pr_number": <number>, "recommendation": "APPROVE|REQUEST_CHANGES|COMMENT", "summary": "...", "comments": [{"path": "...", "line": 1, "body": "...", "severity": "must_fix|suggestion|nitpick"}]} for a PR task. Every actionable in-diff finding belongs in a line comment with its full problem, evidence and concrete ask; the review body is only its short index. Keep unanchored findings in Details for agents rather than inventing a line. Write artifacts/learnings.md. For a branch-only review, use an empty comments array without inventing a PR number when the terminal contract requires that file.
  Mark this row and run the finish command that start printed. The caller owns publication, retained sessions and cleanup.
