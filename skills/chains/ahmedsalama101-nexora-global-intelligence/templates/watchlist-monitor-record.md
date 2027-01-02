# Watchlist Monitor Record

```
watch_id:
schema_version: 1
entity_id:
canonical_name:
ticker:
chain:
contract_or_domain:
identity_status: VERIFIED | PROVISIONAL | AMBIGUOUS
admission_rationale:
research_question:
lifecycle_state:
priority_dimensions:
  materiality:
  novelty:
  evidence_quality:
  time_sensitivity:
  decision_relevance:
owner_role:
created_at_utc:
updated_at_utc:
last_verified_at_utc:
next_review_at_utc:
trigger_conditions: []
required_sources: []
supporting_record_ids: []
contradicting_record_ids: []
open_questions: []
exit_criteria: []
status: ACTIVE | STALE | DISPUTED | INVALIDATED | EXPIRED | ARCHIVED
status_reason:
provenance:
```

## Rules
- One record per canonical entity and research question; avoid duplicate watch entries.
- No admission without a rationale, owner, next review/trigger and identity status.
- Revalidate before reuse. A watchlist entry is not evidence that its thesis remains true.
- Trigger conditions must be observable and sourced. Do not invent universal numeric thresholds.
- Preserve all state transitions and reasons. Archive rather than delete.
