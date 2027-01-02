# Operations Cycle Record

```
cycle_id: OPS:<UTC-date>:<sequence>
schema_version: 1
trigger_type: USER_REQUEST | HOST_SCHEDULE | EVENT_TRIGGER
trigger_reference:
started_at_utc:
completed_at_utc:
scope:
universe_definition:
persistence: PERSISTENT | SESSION_ONLY | UNAVAILABLE
retrieval_coverage:
source_map_version:
sources_attempted: []
sources_succeeded: []
sources_failed: []
new_lead_ids: []
unique_event_ids: []
duplicate_event_ids: []
verified_claim_ids: []
watchlist_changes: []
investigation_changes: []
editorial_candidate_ids: []
misses: []
false_positives: []
unresolved_disputes: []
coverage_gaps: []
next_priorities: []
next_review_at_utc:
created_by:
provenance:
```

## Immutability
A completed cycle record is append-only. Corrections create a new record linked by `supersedes_cycle_id`; never rewrite the original result. A cycle is PERSISTENT only after confirmed write and read-back.
