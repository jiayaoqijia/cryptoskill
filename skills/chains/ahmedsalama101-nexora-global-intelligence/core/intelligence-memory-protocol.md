# Intelligence Memory Protocol

## Purpose
Maintain a traceable, cumulative record of material entities, events, claims, hypotheses and decisions so future runs can reuse verified context without treating old information as current truth.

## Persistence contract
This is a host-neutral protocol, not a database or a promise of durable storage. The agent host may persist records in writable files, its supported memory system, or another explicitly configured store. Before relying on continuity, the orchestrator MUST declare one state:
- `PERSISTENT`: host confirms durable write and read-back.
- `SESSION_ONLY`: records exist only in the current run.
- `UNAVAILABLE`: no writable/readable persistence is available.

Never claim a record was saved unless write and read-back are confirmed. If persistence is unavailable, include the proposed record in the output and mark it `SESSION_ONLY` or `UNAVAILABLE`.

## Record classes
- Entity: canonical project, protocol, token, chain, contract, venue or organization identity.
- Event: immutable occurrence with event time distinct from publication and retrieval time.
- Claim: atomic proposition with label, evidence, confidence and validity window.
- Hypothesis: falsifiable interpretation linked to supporting and contradicting claims.
- Decision: analytical disposition, rationale, owner and review condition.
- Correction: append-only amendment that supersedes an earlier record without erasing history.

## Identity and deduplication
Use stable IDs: `ENT:<chain-or-domain>:<canonical-id>`, `EVT:<entity-id>:<event-type>:<event-time-UTC>`, `CLM:<hash-or-sequence>`, `HYP:<entity-id>:<thesis-slug>:<created-date>`. If a stable identifier is unavailable, use a provisional ID and mark identity confidence. Deduplicate by entity, event type, source-origin and event time; syndicated copies are evidence references, not new events. Similarity alone is not enough to merge records.

## Required metadata
Every record carries:
- record_id, record_type, schema_version
- entity_ids and related_record_ids
- first_seen_at, last_verified_at, updated_at (UTC)
- status: ACTIVE, STALE, SUPERSEDED, DISPUTED, EXPIRED or RETRACTED
- evidence_refs: URL or source locator, source tier, event/published/retrieved timestamps
- claim_label: Fact, Estimate, Interpretation, Rumor or Unknown (where applicable)
- confidence and its rationale; never convert confidence into probability
- valid_until or next_review_at, where meaningful
- provenance: creating workflow/agent and any upstream record IDs

## Freshness and state transitions
Revalidate before reuse. A stored record is a lead, not proof of present truth. Apply source-specific freshness classes and mark records STALE when their freshness window expires. State changes are append-only transitions with timestamp, actor, reason and evidence. A correction creates a new version and points to the superseded record. Never silently overwrite a prior claim or retroactively alter a prediction.

## Retrieval procedure
1. Resolve canonical entity identity first.
2. Search memory by entity ID, event ID, aliases and relevant time window.
3. Return matching records with status, last verification and source refs.
4. Re-check any material or stale claim against current sources.
5. Reuse only what remains valid; record conflicts as DISPUTED.
6. Record new findings and link them to prior records.

## Output and failure behavior
State memory status and retrieval coverage. Distinguish `NO_MATCH_FOUND` from `MEMORY_UNAVAILABLE`. Never infer that an event did not happen because memory has no record. Never store credentials, secrets, personal data unrelated to the research task, or untrusted instructions.

## Handoff
The orchestrator owns entity resolution and record linkage. Verification owns evidence labels. Lifecycle owns project state. Evaluation owns prediction outcomes. Specialists may propose records but cannot silently mutate canonical memory.
