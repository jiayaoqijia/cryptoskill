# Autonomous Research & Intelligence Operations Cycle

## Trigger contract
A cycle starts only when invoked by a user request or an explicitly configured host scheduler/agent trigger. The skill does not self-start, poll continuously or guarantee background execution. Record trigger source and actual start time in UTC.

## Inputs
- Declared ecosystem, chains, sectors, venues and jurisdictions.
- Existing watchlist and open queues, if readable.
- Prior cycle record, if available.
- Source/tool inventory and rate limits.
- User-defined priorities, cadence and output format.
- Host persistence and scheduling capabilities.

## Procedure
1. **Declare operating state.** Record scope, trigger, time window, available tools, memory state (PERSISTENT / SESSION_ONLY / UNAVAILABLE) and retrieval coverage.
2. **Load prior state.** Retrieve the latest cycle, watchlist, queue items, lifecycle records and unresolved investigations. If unavailable, mark continuity unavailable; do not reconstruct from guesswork.
3. **Reconcile work.** Identify overdue reviews, expired catalysts, stale claims, unresolved disputes, blocked tasks and previously deferred priorities.
4. **Discover.** Run the discovery and global-discovery engines across the declared universe. Record attempted sources, successful sources, failures and unswept areas.
5. **Normalize and deduplicate.** Resolve entity identity and event origin/time. Link syndicated copies to the original event; do not count them as independent discoveries.
6. **Triage.** Rank leads using materiality, novelty, evidence quality, time sensitivity, decision relevance and research cost. Preserve rationale; do not use an opaque score.
7. **Dispatch specialists.** Route bounded tasks using the specialist charter and orchestrator message contract. Independent work may run in parallel; verification follows evidence collection; adversarial review precedes scoring.
8. **Revalidate watchlist.** Refresh claims whose freshness window expired or whose review trigger fired. Update lifecycle state append-only.
9. **Reopen investigations.** Require a new evidence item, event, contradiction or predeclared trigger. State the changed premise and question being reopened.
10. **Resolve or defer.** Close only when acceptance criteria are met. Otherwise retain OPEN, PARTIAL, BLOCKED or DISPUTED with an owner and next action.
11. **Editorial selection.** Send only verified, material, audience-relevant findings through editorial and distribution gates. Draft only; no external publication.
12. **Evaluate.** Log missed events, false positives, source failures, stale items, forecast outcomes eligible for resolution and process deviations. Never rewrite historical records.
13. **Persist.** Write cycle, queue and watchlist changes only through host-supported storage. Confirm read-back before declaring PERSISTENT.
14. **Report.** Produce the cycle report and next-cycle priorities.

## Queue state machine
- NEW → TRIAGED → ASSIGNED → IN_RESEARCH → VERIFIED → ACTIONABLE
- Any active state may move to PARTIAL, BLOCKED or DISPUTED with a reason.
- ACTIONABLE may move to WATCHLIST, EDITORIAL_CANDIDATE, RESOLVED or ARCHIVED.
- Reopen RESOLVED only with a new event, material correction or predeclared trigger; preserve the previous resolution.
- CLOSED/ARCHIVED records are immutable; corrections create linked successor records.

## Review cadence
Choose cadence by volatility, event calendar and source freshness. Each watchlist record must state its next review date or trigger. A host scheduler may invoke the workflow at that cadence; absent such a trigger, the next review is a recommendation, not an executed task.

## Cycle report schema
```
cycle_id:
trigger:
started_at_utc:
completed_at_utc:
scope:
persistence: PERSISTENT | SESSION_ONLY | UNAVAILABLE
retrieval_coverage:
sources_attempted:
sources_succeeded:
sources_failed:
new_leads:
unique_events:
duplicates:
verified_findings:
watchlist_changes:
investigations_opened:
investigations_resolved:
blocked_or_deferred:
editorial_candidates:
misses_and_false_positives:
unresolved_disputes:
next_priorities:
next_review:
limitations:
```

## Stop conditions
Stop or degrade when the declared time/tool budget is exhausted, identity is unresolved, required evidence is unavailable, a safety boundary is reached or the counter-thesis cannot be completed. Never silently mark incomplete work complete.
