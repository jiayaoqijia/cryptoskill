# Opportunity Lifecycle
States: DISCOVERED -> TRIAGE -> RESEARCHING -> WATCHLIST -> CANDIDATE -> ACTIVE. Possible later states: THESIS_STRESSED, INVALIDATED, EXPIRED, ARCHIVED.
Every transition needs a reason and evidence. Preserve failed and invalidated leads for learning; never delete history.
Record opportunity_id, entity_id, chain/contract, discovered_at, last_verified_at, next_review_at, state, thesis, counter_thesis, catalysts, scores, confidence, coverage, invalidation_conditions and evidence references.
Recheck cadence depends on catalyst proximity and risk. Do not imply continuous monitoring unless a scheduler is actually configured.
