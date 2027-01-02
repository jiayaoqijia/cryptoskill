# Discovery Engine

> Operational specification. Version is tracked in [CHANGELOG.md](../CHANGELOG.md), not in this file.
> Companion: [engines/global-discovery.md](global-discovery.md) covers the cross-ecosystem sweep; this file covers candidate discovery.
> Scope: global, multi-source crypto discovery across new and established projects.

## 1. Purpose

The Discovery Engine is NEXORA's intake and curation layer. It runs parallel, repeatable sweeps across chains, ecosystems, sectors and event classes to surface candidate projects and catalysts, then normalises, deduplicates, verifies and packages them as evidence-tagged Discovery Records for downstream engines.

It is a coverage and curation engine. It does not rank, predict price, or give investment advice. It exists to make the candidate set complete enough, fresh enough and clean enough that scoring and research are trustworthy.

Design goals:

- Global: no single-chain or single-ecosystem bias; explicit sector and geography coverage.
- Multi-source: primary, specialist and community sources, each tier-tagged.
- New + established: onboarding of net-new projects alongside monitoring of known entities.
- Reproducible: every run emits a record that a reviewer can re-execute and audit.
- Honest about gaps: coverage shortfalls are logged, never hidden.

The engine never claims complete market coverage. Absence of a signal is not evidence of absence.

## 2. Sector Scope

Discovery sweeps MUST cover, at minimum, the following sectors (and sub-taxonomy where configured):

| Sector | Examples of in-scope entities |
| --- | --- |
| L1 / L2 | New chains, rollups, app-chains, scaling roads |
| DeFi | DEXs, lending, perps, yield, RWA-fi, intents |
| AI | Compute markets, agents, data/networks, inference |
| DePIN | Wireless, energy, storage, sensing, mapping |
| RWA | Tokenised treasuries, credit, real estate, commodities |
| Stablecoins | Fiat-backed, crypto-backed, LST/CDP, payments chains |
| Payments | Remittance, merchant acquiring, settlement rails |
| Infrastructure | RPC/indexing, oracle, DA, bridges, middleware |
| Privacy | Confidential compute, mixing, ZK privacy apps |
| Gaming | On-chain games, studios, infra, economies |
| NFTs | Marketplaces, IP/royalty, RWA-NFT, memberships |
| Security | Auditors, monitoring, insurance, threat intel |
| Governance | DAO tooling, delegation, governance markets |

Sector tags are controlled vocabulary; new sectors require an explicit taxonomy change, not ad-hoc labels.

## 3. Inputs

### 3.1 Source tiers

Each source is registered with a tier that maps to the evidence hierarchy in core/evidence-standard.md.

- Tier 1 - Primary / authoritative. On-chain data, contract state, official docs, repositories, releases, governance forums, status pages, regulatory filings, incident/post-mortem reports. (Evidence hierarchy levels 1-2.)
- Tier 2 - Independent specialist. Analytics/indexing platforms, auditors, reputable research houses, established trade press. (Level 3.)
- Tier 3 - Community / social. Social posts, community leads, unattributed claims. Discovery leads only - never final proof. (Levels 4-5.)

Source registry fields: source_id, url, tier, publisher, language, sectors, chains, reliability_score, last_successful_fetch, rate_limit, access_method.

### 3.2 Configuration inputs

- Sector and chain watchlists (extensible, versioned).
- Project/entity registry and known-address book (from prior runs).
- Discovery signal filters and thresholds.
- Freshness window and run cadence.
- Deduplication keys and entity-resolution rules.

### 3.3 Discovery signals

Signals are atomic and typed. Minimum signal classes:

- Launch / deployment: new token, mainnet launch, testnet, contract deployment.
- Funding / grants: rounds, grants, airdrop programs, treasury changes.
- Governance: proposals, votes, timelock actions, parameter changes.
- Listings / integrations: exchange listings, wallet/oracle/bridge integrations.
- Code / release: notable commits, releases, audits published.
- Security: exploits, advisories, incidents, recoveries.
- Regulatory: enforcement, approvals, consultations, bans.
- On-chain anomaly: unusual TVL/liquidity/volume/holder-concentration moves.
- Catalyst: upcoming unlocks, upgrades, events with dated horizons.

## 4. Freshness

Time is handled per core/evidence-standard.md: published_at, event_at, observed_at and updated_at are distinct fields.

- A recent repost of an old event does not reset its age; event_at governs.
- Each signal carries a freshness_state: FRESH, AGING, STALE.
- Freshness windows are sector-configurable (e.g., governance votes age faster than funding rounds).
- Stale signals are retained for trend analysis but excluded from new-opportunity promotion unless re-confirmed.

## 5. Deduplication

Deduplication runs before verification and uses a composite key:

    dedupe_key = hash(entity, signal_type, canonical_terms, event_at_bucket)

Rules:

- Syndicated/copied reports collapse to one record; the highest-tier source is kept as canonical and others are stored as corroborating_sources.
- Reposts do not create new events (see Freshness).
- Near-duplicates (same event, different wording) are merged via entity resolution + term normalisation.
- Merge/suppress actions are logged with the retained canonical source and the discarded duplicates.
- Conflicting duplicates are not silently merged; they are flagged DISPUTED and recorded.

## 6. Verification

Every candidate signal is verified against core/evidence-standard.md before it can be promoted:

1. Atomise compound claims into atomic claims.
2. Resolve contract addresses / entity identities before linking market data.
3. Cite the source beside each claim (inline, not footnoted away).
4. Record contradictions rather than discarding them.
5. Never infer causation from correlation.
6. Assign a verification_state: VERIFIED, PARTIALLY_VERIFIED, UNVERIFIED, DISPUTED, FALSE, STALE.
7. Assign confidence: High / Medium / Low (evidence quality, not probability of price movement).

Minimum bar (from evidence standard): exploit impact, funding, supply, unlock, partnership, listing, governance and launch claims require primary evidence or an explicit caveat.

## 7. Coverage Gaps

The engine MUST publish a coverage report each run:

- Sources attempted vs. sources successfully fetched.
- Inaccessible sources and failed queries (with reason: rate-limit, auth, geo-block, parse error).
- Sector x chain x language coverage matrix, highlighting blind spots.
- Net-new projects discovered vs. watchlist misses (known entity not seen this run).
- Explicit statement: coverage is partial; completeness is never asserted.

Gaps feed the scoring model's evidence-gaps and unknown-never-zero rules (see Scoring Interfaces).

## 8. Workflow

1. Ingest - pull from registered sources per cadence; record fetch status.
2. Normalise - parse into atomic signals; tag sector, chain, signal type, language.
3. Entity-resolve - map to the entity registry; create provisional entities for net-new projects.
4. Deduplicate - collapse syndication/near-dupes (Section 5).
5. Verify - apply evidence standard (Section 6); set verification_state + confidence.
6. Enrich - attach source tiers, timestamps, corroborating sources, contradictions.
7. Gap-check - update coverage matrix and blind spots (Section 7).
8. Package - emit Discovery Records + coverage report (Section 9).
9. Route - hand scored-ready candidates to downstream engines; flag evidence gaps.
10. Log - persist run metadata for reproducibility and audit.

## 9. Outputs

### 9.1 Discovery Record (reproducible)

One record per candidate, machine-readable and human-auditable:

    discovery_id: disc-YYYYMMDD-####
    entity:
      name: ...
      registry_id: ...            # or PROVISIONAL for net-new
      sectors: [ ... ]
      chains: [ ... ]
    signal:
      type: launch|funding|governance|listing|code|security|regulatory|anomaly|catalyst
      atomic_claims: [ ... ]
      event_at: ...
      published_at: ...
      observed_at: ...
      updated_at: ...
      freshness_state: FRESH|AGING|STALE
    sources:
      canonical: { source_id, tier, url }
      corroborating: [ { source_id, tier, url } ]
    verification:
      state: VERIFIED|PARTIALLY_VERIFIED|UNVERIFIED|DISPUTED|FALSE|STALE
      confidence: High|Medium|Low
      contradictions: [ ... ]
    dedupe:
      key: ...
      merged_duplicates: [ ... ]
    coverage:
      run_id: ...
      gap_flags: [ ... ]
    routing:
      downstream_engines: [ onchain, tokenomics, catalyst, macro, security ]
      scoring_ready: true|false
      insufficient_evidence: true|false

### 9.2 Coverage Report

Sector x chain x language matrix, source health, failed queries, blind spots, and the partial-coverage statement.

### 9.3 Run Log

Cadence, sources attempted/succeeded, dedupe/merge actions, entity creations, and reproducibility hash of inputs.

## 10. Scoring Interfaces

Discovery does not compute Opportunity or Risk scores. It prepares inputs for core/scoring-model.md:

- Emits candidates with scoring_ready and insufficient_evidence flags.
- Passes evidence quality/freshness so scoring can apply its missing-data-is-unknown-never-zero rule.
- Flags evidence gaps that map to the scoring model's risk dimension of the same name.
- Never awards points for hype, follower counts or unverified partnerships - those are Tier 3 leads at most.
- Handoff contract: a candidate is scoring_ready only if identity and core claims are at least PARTIALLY_VERIFIED; otherwise it is routed back for verification or marked Insufficient Evidence.

## 11. Failure Modes

| Failure mode | Symptom | Mitigation |
| --- | --- | --- |
| Source outage / rate limit | Empty or partial fetch | Log failed query; degrade gracefully; retry next cadence; never backfill silently |
| Syndication flood | Many copies of one event | Dedupe to canonical Tier-1/2 source; store others as corroborating |
| Mis-attributed entity | Wrong project tagged | Entity-resolution check before linking market data; provisional entities flagged |
| Stale signal promoted | Old event treated as new | event_at governs freshness; reposts do not reset age |
| Over-claiming coverage | Complete coverage asserted | Coverage report + partial-coverage statement mandatory |
| Tier-3 lead treated as fact | Social post promoted to verified | Tier gating; community sources are leads only |
| Dedupe collision | Two distinct events merged | Composite key + DISPUTED flag on conflict; never silent merge |
| Net-new project unverified | Early hype captured as truth | Provisional entities + UNVERIFIED state until corroboration |

## 12. Verification Rules (engine invariants)

- Every claim cites a source beside it.
- Every record carries distinct published_at / event_at / observed_at / updated_at.
- No market data is linked before contract/entity resolution.
- Contradictions are recorded, not deleted.
- Correlation is never reported as causation.
- Community/social sources never satisfy the minimum evidence bar alone.
- Coverage is always reported as partial; completeness is never claimed.
- Runs are reproducible: identical inputs + cadence yields an auditable record set.

## 13. Related Specifications

- Evidence and confidence standard: core/evidence-standard.md
- Opportunity and risk scoring: core/scoring-model.md
- On-chain intelligence: engines/onchain-intelligence.md
- Tokenomics intelligence: engines/tokenomics-intelligence.md
- Security and threat intelligence: engines/security-threat-intelligence.md
- Catalyst and scenario engine: engines/catalyst-scenario.md
- Macro and regulatory engine: engines/macro-regulatory.md
