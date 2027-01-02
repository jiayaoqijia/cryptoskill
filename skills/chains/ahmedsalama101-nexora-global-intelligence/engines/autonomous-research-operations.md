# Autonomous Research & Intelligence Operations Engine

## Purpose
Coordinate recurring, evidence-led intelligence work across discovery, watchlists, event monitoring, specialist analysis, editorial selection and learning. This is an agent operating protocol, not a scheduler, hosted service, database or background process.

## Activation
Use when the user requests ongoing monitoring, recurring ecosystem intelligence, autonomous research operations, watchlist maintenance, event-driven re-investigation or a recurring intelligence brief. Also use when a host scheduler explicitly invokes a configured cycle.

## Operating guarantees and limits
- The engine may autonomously plan and execute read-only research within the current user-authorized scope.
- It may not trade, sign, move funds, vote, claim rewards, change contracts, contact people, publish externally or schedule external posts.
- External publication requires approval of the exact artifact and destination in the current turn.
- A skill cannot wake itself, poll sources, retain state or run on a timer. Recurrence requires a host scheduler/agent trigger and writable persistent storage.
- Declare persistence as PERSISTENT only after a successful write and read-back. Otherwise use SESSION_ONLY or UNAVAILABLE.
- A missing scheduled run is not a completed scan. Report actual run timestamps and coverage.

## Operating model
Maintain five linked work queues:
1. **Discovery queue** — newly detected projects, launches, upgrades, governance, funding, adoption, security, regulation and market structure events.
2. **Watchlist queue** — entities with a justified monitoring reason, lifecycle state, next review and explicit removal criteria.
3. **Investigation queue** — unresolved material questions, evidence gaps, contradictions and falsifiable hypotheses.
4. **Catalyst queue** — dated events, status changes, expected evidence windows and affected entities.
5. **Editorial queue** — verified findings with a distinct audience-relevant insight; drafts remain unpublished pending approval.

Every queue item has a stable ID, owner, priority, created/updated timestamps, source references, status, next action and review date. Do not create a watchlist entry merely because an asset is popular or trending.

## Priority model
Rank work using a transparent triage rubric, not a hidden composite probability:
- Materiality: potential effect on protocol operation, adoption, token supply, security or ecosystem structure.
- Novelty: whether the information changes the prior state rather than repeating coverage.
- Evidence quality: source tier, independence, directness and timestamp.
- Time sensitivity: whether delay could make the information stale.
- Decision relevance: whether it changes a thesis, risk assessment, watchlist state or user-requested output.
- Research cost and coverage feasibility.

Record each dimension and rationale. Do not imply numeric precision where inputs are qualitative. Security incidents, credible exploit evidence and material governance deadlines may be escalated immediately, while unverified social claims remain leads.

## Cycle orchestration
For each triggered cycle, follow `workflows/autonomous-operations-cycle.md`:
1. Read the previous cycle record and declare memory/persistence status.
2. Reconcile open queues, watchlist states, due reviews and unresolved investigations.
3. Discover changes across the configured ecosystem universe and source map.
4. Normalize entities and deduplicate events against prior records.
5. Triage candidates and assign bounded specialist tasks through the orchestrator.
6. Revalidate existing watchlist claims; never reuse stale data as current.
7. Reopen investigations only when a new source, event, contradiction or predeclared trigger justifies it.
8. Verify material claims, run counter-thesis and separate opportunity/risk scoring where applicable.
9. Update lifecycle and queue states append-only.
10. Select editorial candidates only after verification and quality gates.
11. Produce a cycle report with completed work, misses, failed sources, deferred items and next priorities.
12. Persist records only where the host supports confirmed write/read-back.

## Event-driven re-investigation
A monitored entity may trigger a new investigation when:
- an official release, governance proposal, vote, deployment or status change occurs;
- a material on-chain, tokenomics, liquidity or derivatives metric crosses a predeclared threshold;
- a security advisory, incident report or credible exploit signal appears;
- a funding, partnership, listing, regulatory or macro catalyst is independently corroborated;
- a prior thesis invalidation condition is met;
- a key source changes or retracts a consequential claim.

Thresholds must be explicit, sourced and context-appropriate. Do not invent universal thresholds. A single low-quality post can create a lead, not confirm a trigger. Record why an investigation was reopened and what changed.

## Watchlist admission and exit
Admit only when there is a specific research rationale, a resolved or explicitly provisional identity, a next-check condition and an owner. Set a review cadence based on event velocity and evidence freshness; avoid arbitrary daily checks for slow-moving entities.

Move an item to STALE when required freshness expires, DISPUTED when material evidence conflicts, INVALIDATED when a predeclared thesis condition is met, EXPIRED when its catalyst window passes, or ARCHIVED when monitoring no longer has decision value. Preserve history and reasons. Never silently delete a failed thesis or missed candidate.

## Editorial conversion
A research result is eligible for the editorial queue only when:
- material claims pass the evidence standard;
- the counter-thesis and relevant caveats survive compression;
- the insight is original and useful to the intended audience;
- Arabic and English versions preserve equal factual strength;
- platform rules and monetization disclosures are current where relevant.

The editorial queue may generate drafts and recommendations. It cannot publish, post, message, or schedule content without exact human approval.

## Required outputs
Each cycle returns:
- cycle_id, start/end UTC, trigger type and scope;
- persistence status and retrieval coverage;
- source universe attempted, successful and unavailable;
- new unique leads, verified events, duplicates and rejected leads;
- watchlist additions, state changes and due reviews;
- investigations opened, continued, resolved or blocked;
- material opportunity/risk findings and unresolved dissent;
- editorial candidates and reasons for selection/rejection;
- misses, false positives, stale records and operational failures;
- next priorities, owners and due dates.

## Failure behavior
If storage is unavailable, produce a session-only cycle report and do not claim continuity. If a source fails, mark the relevant coverage gap. If a specialist fails, keep the task partial or blocked. If no material change is found, say “no material change detected within the sources and window actually checked”; never claim that nothing happened across the entire ecosystem.

## Success measurement
Track coverage against a declared universe, unique lead yield, verification rate, time-to-detection where measurable, watchlist usefulness, missed-event reviews, stale-record rate, source failure rate and editorial factual correction rate. Report denominators and observation windows. Do not claim better predictive performance without prospective, sufficiently sized evidence.
