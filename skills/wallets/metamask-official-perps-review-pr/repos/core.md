---
repo: core
parent: perps-review-pr
---
## Core criteria

Required for changes to the controller package or its public contract, in addition to the Perps families above.

- [ ] Bound and close every trace
  Prevents: A flood of traces, or traces that never end. See references/shared.md#sentry-tracing
- [ ] Public Controller Contracts Must Be Versioned and Migration-Aware
  A change to controller state shape, method signatures, event names or payloads, or package exports ships with a client migration plan and package-level consumer-style tests. See references/core.md#public-controller-contracts-must-be-versioned-and-migration-aware
- [ ] Package Release Metadata Must Match Contract Impact
  The changelog entry and the semver bump match the contract impact, and a bump PR names the package version and the consumers it was checked against. See references/core.md#package-release-metadata-must-match-contract-impact
- [ ] HyperLiquid Multi-Sig Account Handling in HyperLiquidProvider
  Every user-scoped exchange write in `HyperLiquidProvider` needs both a proactive info probe placed right before the write and a message classifier in its `catch`; HyperLiquid rejects every… See references/core.md#hyperliquid-multi-sig-account-handling-in-hyperliquidprovider
- [ ] `#ensureUnifiedAccountEnabled` — Retry vs Permanent-Failure Cache Semantics
  An attempted unified-account setup that fails either sets the retry flag (`#unifiedAccountSetupNeedsRetry`, transient) or caches `{ attempted: true, enabled: false }` in `TradingReadinessCache`… See references/core.md#ensureunifiedaccountenabled-retry-vs-permanent-failure-cache-semantics
- [ ] Metered Benefits Need a Strict Improvement
  A winning fee source and an actual reduction in the charged fee are separate conditions. See references/core.md#metered-benefits-need-a-strict-improvement
- [ ] Read-only Account Guards Cover Every Write
  Inventory exchange calls, transfers, cancellation, withdrawals and registered venue-key paths before claiming an account is read-only. See references/core.md#read-only-account-guards-cover-every-write
- [ ] One Formatter Surface in the Controller
  Display formatting lives in `src/utils/perpsFormatters.ts` as a few reusable formatters configured by an options object, not one exported function per screen or value. See references/core.md#one-formatter-surface-in-the-controller
- [ ] Provider Rejections Have Two Shapes
  A venue call fails either by throwing or by returning a non-`ok` status result that the caller wraps. See references/core.md#provider-rejections-have-two-shapes
- [ ] Evidence Expected Before Core Perps Review
  The PR carries a contract impact matrix (state, methods, events, exports, constants), a Mobile, Extension and Terminal compatibility note or paired PR links, provider abstraction and fallback tests,… See references/core.md#evidence-expected-before-core-perps-review

## Verdict and handoff

- [ ] Reconcile outcomes, then choose the verdict
  Prevents: An unchecked rule reported as passed, or a verdict that does not match the findings.
  Reconcile the changed-file/acceptance-criteria inventory with the rule outcomes before choosing a verdict. Every applicable rule needs evidence or an explicit gap: a gap the author owes is a finding, a reviewer-side gap is listed as not verified.
  Choose APPROVE, COMMENT or REQUEST_CHANGES using the policy in references/report-template.md. A confirmed Perps anti-pattern remains blocking. Keep the exact recommendation in the host JSON. For a binary pass/issues host, only APPROVE maps to pass; COMMENT and REQUEST_CHANGES map to issues. On pass, keep issues empty and retain non-blocking nits in line-comments.json. Never report an unchecked claim as passed.
  Concrete Production Trigger Gate: every `Major` / `Blocker` / `must_fix` finding MUST include a concrete `Trigger:` stating the exact realistic user action or valid protocol/API sequence that reproduces the bug in production. If no realistic production trigger exists (e.g., synthetic corrupted primitive types from a trusted exchange's own typed API, impossible microtask injection, or invisible writes to a GC'd object), classify it as `Minor` / `Nit` (`suggestion` / `nitpick`) and NEVER `REQUEST_CHANGES`.
  Severity calibration — keep a high bar for `Major` / `REQUEST_CHANGES`: confirmed domain anti-patterns, real concurrency races, wrong leverage or order dispatch, broken TP/SL linkage, user-visible memory leaks, contract/API breaks, security or auth bypasses, and broken tests or CI.
  Classify as `Minor` / `Nit` (`COMMENT`, NOT `REQUEST_CHANGES`): (1) speculative malformed-upstream-schema fuzzing where an exchange's or upstream service's own typed WebSocket/REST API would have to send corrupted primitive types (e.g., a numeric `orderType` on a valid order object), unless the PR explicitly claims to harden untrusted third-party parsing; (2) unreachable dev/preview-only edge cases with zero user-visible impact (e.g., writing to a garbage-collected `WeakMap` for an already-disposed provider, or an idempotent cache invalidation when no view is mounted); (3) pure style preferences, comment phrasing, or minor test-helper refactors when behavior and regression coverage are already solid.
  Docs and suppression bookkeeping stay non-blocking (`suggestion` / `nitpick`, `COMMENT` or `APPROVE`; never `must_fix` / `REQUEST_CHANGES`): (4) a docs-only wording gap (README, `docs/`, changelog or JSDoc prose) when the runtime diff is correct and the doc still describes the behavior and contract accurately but omits or loosely words a detail, such as an unstated rollout floor or default. The architecture-docs rules block only when a doc now states behavior the code does not have, or a changed public contract or documented pattern has no doc update at all. (5) lint-suppression bookkeeping (`oxlint-suppressions.json`, `eslint-suppressions.json` or a similar baseline) that moves, splits, renames or re-keys existing entries across files. Before flagging, compare removed and added entries per rule and file move: zero net new suppressions is bookkeeping, not a finding; only a net increase for a rule is checked like any new suppression.
  Follow-up / re-review convergence — **Round 2+ Scope Lock**: check only prior findings and concrete regressions in `inputs/since-last.diff`; do not re-audit untouched lines to invent new speculative blockers. **Round 3+ Convergence Gate**: reserve `REQUEST_CHANGES` strictly for unresolved prior blocking defects or concrete production regressions introduced by the fix delta — `finish` refuses `REQUEST_CHANGES` without a concrete blocking (`must_fix`/`major`/`blocker`) finding, and refuses `REQUEST_CHANGES` on any round when all line comments are advisory-only (`suggestion`/`nitpick`/`minor`/`nit`).
  See references/shared.md#blocking-review-checks
- [ ] Write the review report
  Prevents: A posted review nobody can scan.
  Write artifacts/review.md from references/report-template.md; full ledger to artifacts/review-ledger.md. Copy this template, replace its content and keep its order and marks. Follow the host's verdict/header fields. Keep findings concise, with only one collapsed Details for agents section; preserve full evidence and prior-round history in the ledger.
- [ ] Write line comments and learnings
  Prevents: Findings with no line to act on.
  Write artifacts/line-comments.json using the host contract, or {"pr_number": <number>, "recommendation": "APPROVE|REQUEST_CHANGES|COMMENT", "summary": "...", "comments": [{"path": "...", "line": 1, "body": "...", "severity": "must_fix|suggestion|nitpick"}]} for a PR task. Every actionable in-diff finding belongs in a line comment with its full problem, evidence and concrete ask; the review body is only its short index. Keep unanchored findings in Details for agents rather than inventing a line. Write artifacts/learnings.md. For a branch-only review, use an empty comments array without inventing a PR number when the terminal contract requires that file.
  Mark this row and run the finish command that start printed. The caller owns publication, retained sessions and cleanup.
