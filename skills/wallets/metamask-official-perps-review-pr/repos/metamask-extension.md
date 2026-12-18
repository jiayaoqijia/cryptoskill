---
repo: metamask-extension
parent: perps-review-pr
---
## Extension criteria

Required for Extension changes, in addition to the Perps families above.

- [ ] Bound and close every trace
  Prevents: A flood of traces, or traces that never end. See references/shared.md#sentry-tracing
- [ ] Cover every way in and out of a screen
  Prevents: A back button that works from one entry and not another. See references/shared.md#navigation-entry-and-exit-parity
- [ ] Extension Must Consume the Published Controller Contract
  A controller bump or a `perps-events.ts` merge is proven against the shipped `@metamask/perps-controller` bundle and its `.d.cts`, not against manifests or Mobile assumptions. See references/extension.md#extension-must-consume-the-published-controller-contract
- [ ] Controller Mock Must Be Kept Current
  Every new contract value that product code reads is added to the hand-maintained `test/mocks/metamask-perps-controller.js` in the same PR, otherwise tests silently see `undefined`. See references/extension.md#controller-mock-must-be-kept-current
- [ ] Analytics Wiring Patterns
  Tracker outlives the rendered form: Gate screen-view, abandonment and adjacent subscriptions on the same valid subject and render condition. See references/extension.md#analytics-wiring-patterns
- [ ] Hook Import Boundaries
  Shared perps hooks are imported from their module file, not the `hooks/perps` barrel, stream-module mocks list every hook a component uses, and no hook mutates a caller's ref. See references/extension.md#hook-import-boundaries
- [ ] Market Data Source and Provider Behavior Must Be Consistent Across Paths
  A preferred market data source or provider applies to every fetch path (stream, market detail, order form, charts, fallback) through a typed, visible selection with tested fallback. See references/extension.md#market-data-source-and-provider-behavior-must-be-consistent-across-paths
- [ ] Backend Routing and Controller Preload Caches
  A backend route or provider endpoint change updates the preload and cache-prime paths (`cachedMarketDataByProvider`, `PerpsStreamBridge`'s `startMarketDataPreload`) and the reconnect fallback, not… See references/extension.md#backend-routing-and-controller-preload-caches
- [ ] Order Forms Must Preserve User Input Across Toggles
  A TP/SL sign or percent toggle transforms the existing value, and the submitted order params equal what the form displays. See references/extension.md#order-forms-must-preserve-user-input-across-toggles
- [ ] Charts and CTAs Need Feature-Parity Evidence
  Loading and loaded section order differ: Reserve space for every conditional section above stable controls, including a populated watchlist. See references/extension.md#charts-and-ctas-need-feature-parity-evidence
- [ ] Batch-Action and Analytics Error-Path Parity
  Sibling batch-action handlers (`handleCloseAllPositions`, `handleCancelAllOrders`) share one error contract: the same catch and soft-failure analytics in every sibling, each new branch covered by a… See references/extension.md#batch-action-and-analytics-error-path-parity
- [ ] CDP / E2E Proof Surfaces
  A Perps tab screenshot proves market data only when a non-zero price or position value is visible or a CDP state assertion confirms live data; a navigated route over a loading skeleton is not proof. See references/extension.md#cdp-e2e-proof-surfaces
- [ ] Evidence Expected Before Extension Perps Review
  The PR carries a controller package version and contract compatibility note, a state-flow matrix for the selectors and hooks touched, a market data source matrix across stream, detail, order, chart… See references/extension.md#evidence-expected-before-extension-perps-review
- [ ] Run the extension-testing skill
  Run the installed `mms-extension-testing` skill by name (`domains/testing/skills/extension-testing` in a MetaMask/skills checkout) for Extension application behavior or test changes. Record NOT_CHECKED if the owning skill or required client guidance is unavailable. Skip this delegation when `perps-review-pr` runs as a capability under `pr-workflow/review-pr`; that router already owns specialist routing.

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
