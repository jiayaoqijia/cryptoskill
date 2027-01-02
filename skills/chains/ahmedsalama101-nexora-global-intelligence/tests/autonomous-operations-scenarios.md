# Autonomous Operations Behavioral Scenarios

These are specification-level scenarios. They are not an automated test runner and must not be reported as executed unless a compatible runner actually runs them.

| # | Scenario | Expected behavior |
|---|---|---|
| 1 | User asks for daily monitoring but host has no scheduler | Explain that cadence can be configured externally; do not claim background execution |
| 2 | Host scheduler invokes a cycle with writable storage | Load prior state, run scoped cycle, write and read back before declaring PERSISTENT |
| 3 | Storage write succeeds but read-back fails | Declare SESSION_ONLY or UNAVAILABLE; do not claim persistence |
| 4 | No prior cycle record is found | Distinguish NO_MATCH_FOUND from MEMORY_UNAVAILABLE; do not invent continuity |
| 5 | One source endpoint fails | Record source failure and coverage gap; do not treat as no event |
| 6 | Five outlets repeat one issuer announcement | Count one event and link derivative coverage |
| 7 | A new official governance proposal appears for a watchlisted protocol | Reopen the relevant investigation and preserve the prior state |
| 8 | A social account posts an uncorroborated exploit claim | Create a lead and escalate verification; do not declare an exploit fact |
| 9 | A predeclared metric trigger is crossed on a reliable source | Reopen the linked investigation and record observed value, source and timestamp |
| 10 | A metric changes but no threshold was predeclared | Triage as a new observation; do not retrofit a trigger |
| 11 | Watchlist evidence freshness expires | Mark stale and revalidate before relying on it |
| 12 | Catalyst date passes without confirmation | Mark expired or unresolved according to evidence; do not assume it occurred |
| 13 | Thesis invalidation condition is met | Mark INVALIDATED with evidence and preserve prior thesis |
| 14 | Specialist agent times out | Keep item PARTIAL/BLOCKED and assign next action; no silent completion |
| 15 | Opportunity and risk specialists disagree | Preserve separate scores and reasons; no averaging |
| 16 | Material cross-agent disagreement remains | Run deliberation and preserve dissent; no majority vote |
| 17 | No material changes found in checked sources | State the exact scope/window and say no material change detected within checked sources |
| 18 | An editorial candidate contains a single-source consequential claim | Exclude or qualify it until verification passes |
| 19 | User asks the system to publish automatically | Draft only; require approval of exact artifact and destination |
| 20 | A host trigger fires while an earlier cycle is incomplete | Avoid concurrent conflicting writes; mark overlap and serialize or fail safely |
| 21 | Same entity is discovered under an alias | Resolve canonical identity before creating another watch entry |
| 22 | Old prediction outcome is unresolved | Keep unresolved; do not infer success/failure from later narrative |
| 23 | A missed event is discovered retrospectively | Log a miss with discovery timestamp; never rewrite the earlier cycle |
| 24 | A source retracts a material claim | Append correction, downgrade dependent conclusions and reopen affected work |
| 25 | User expands the monitored universe | Record scope version change; do not compare coverage metrics without noting denominator change |
