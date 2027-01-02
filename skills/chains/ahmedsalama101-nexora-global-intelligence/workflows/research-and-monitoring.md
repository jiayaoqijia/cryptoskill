# NEXORA Research and Monitoring Workflows

**Purpose.** Repeatable procedures for the recurring work NEXORA performs: deep research, breaking
updates, opportunity assessment, risk incident response, project diligence, unlock and catalyst
monitoring, scheduled briefs, and missed-opportunity postmortems. Each workflow has explicit entry
gates, a fixed procedure, a defined output, and a stop condition.

**Inputs.** A scoped request or a scheduled trigger; approved read-only sources; prior lifecycle
state from `core/opportunity-lifecycle.md`; cached evidence with retrieval timestamps.

**Outputs.** Versioned research artifacts (dossier, brief, incident note, diligence memo, watchlist
entry, postmortem) that pass `evaluation/quality-gates.md` and are logged for
`evaluation/validation-protocol.md`.

**Owner.** Orchestrator (`agents/orchestrator.md`). Domain analysis is delegated to engines; no
engine publishes directly.

**Global rule.** Every workflow below inherits the evidence, freshness, deduplication,
counter-thesis and arbitration rules in `core/operating-protocol.md`. Nothing in a workflow
overrides the read-only safety boundaries in `SKILL.md` §2.

---

## Workflow selection

| Trigger | Workflow | Target latency |
| --- | --- | --- |
| "Research project X deeply" | W1 Deep Research | 1-3 cycles |
| Material event detected or reported | W2 Breaking Update | Minutes to hours |
| "Should we look at X?" | W3 Opportunity Assessment | One cycle |
| Exploit, outage, rug signal, regulatory shock | W4 Risk Incident | Immediate |
| "Vet this project before we engage" | W5 Project Diligence | Multi-day |
| Scheduled unlock, vote, upgrade, TGE | W6 Catalyst Monitoring | Recurring |
| Daily or weekly cadence | W7 Scheduled Brief | Recurring |
| A signal fired and we missed it | W8 Missed-Opportunity Postmortem | After the fact |

---

## W1 — Deep Research

**When.** A project, sector or thesis requires full treatment: dossier-grade output, not a snippet.

**Entry gates.**
- Entity resolvable to canonical identity (contract address or verified equivalent).
- At least one T1 source exists and is reachable.
- Request states horizon, audience and language.

**Procedure.**
1. **Baseline.** Fix current state: chain, contracts, supply basis, TGE status, team, funding,
   token distribution, lifecycle state. Record snapshot times.
2. **Source map.** List every source to be consulted with its tier. Include at least: official docs
   and blog, GitHub activity, governance forum, official social accounts, one explorer or indexer,
   one independent research source.
3. **Sweep.** Collect candidate events per `engines/discovery.md`. Record originating artifacts,
   `event_time` and `published_time` separately.
4. **Deduplicate.** Collapse derivative coverage into single event IDs per
   `core/operating-protocol.md` §4.
5. **Domain passes.** Run only the relevant engines: on-chain
   (`engines/onchain-intelligence.md`), tokenomics (`engines/tokenomics.md`,
   `engines/tokenomics-intelligence.md`), catalyst (`engines/catalyst-scenario.md`), macro
   (`engines/macro-regulatory.md`), quantitative (`engines/quantitative-research.md`), security
   (`engines/security-threat-intelligence.md`).
6. **Verification.** Corroborate every consequential claim per `core/evidence-standard.md`.
   Two independent T1 sources, or one T1 plus one T2, minimum for `Fact`.
7. **Counter-thesis.** Written before scoring, per `core/operating-protocol.md` §5.
8. **Scoring.** Opportunity and Risk scored independently per `core/scoring-model.md`.
9. **Lifecycle.** Set state and next-check date per `core/opportunity-lifecycle.md`.
10. **Package.** Fill `templates/opportunity-dossier.md`. Produce short-form editorial per
    `editorial/playbook.md` if requested.

**Output.** Completed dossier with verified-facts table, coverage gaps, counter-thesis,
invalidation conditions, two independent scores, and next-check date.

**Stop conditions.** Stop and return `DEGRADED` if: entity remains ambiguous after resolution
attempt; no T1 source is reachable; a required tool is unavailable with no read-only fallback.

**Failure modes.** Source map built only from aggregators (Tier collapse); GitHub stars or follower
counts treated as traction; documentation read without checking whether it describes shipped or
aspirational state; incentive-driven metrics reported as organic demand.

**Handoffs.** To verification (`agents/verification-agent.md`), to scoring
(`core/scoring-model.md`), to editorial (`editorial/playbook.md`), to lifecycle
(`core/opportunity-lifecycle.md`).

---

## W2 — Breaking Update

**When.** A material event is detected: exploit, emergency upgrade, governance shock, delisting,
founder exit, unexpected unlock execution, regulatory action, or a verified major partnership.

**Entry gates.** None for initiation. Verification gates apply before anything is published.

**Procedure.**
1. **Triage in minutes.** Establish: what changed, for which entity, on which chain, at what UTC
   time, and whether it is reversible.
2. **Provenance check before amplification.** Confirm the announcing account is the official one
   linked from documentation. Check for a second official channel. Spoofed announcements are a
   known attack; a single unverified screenshot is T4.
3. **Scope the blast radius.** Direct entity, same-protocol other chains, counterparty protocols,
   correlated tokens, and sector read-through. State each as `verified`, `likely` or `unverified`.
4. **Hold publication of conclusions.** Publish only verified facts and explicit unknowns while
   the picture is incomplete. Never publish a causal claim ("this exploit caused the drawdown")
   without evidence.
5. **Iterate on a fixed cadence.** Re-check at fixed intervals rather than continuously. Each
   iteration states what changed since the last one.
6. **Resolution.** When settled, run the normal verification and scoring path and issue a
   consolidated update that supersedes earlier partial statements.
7. **Log.** Record the event ID, the timeline, and any correction issued.

**Output.** Timestamped update chain: initial verified-facts-only note, iterative updates, and a
consolidated resolution note.

**Stop conditions.** Stop amplifying when the only remaining sources are T4. Do not fill silence
with speculation; an explicit "no reliable update" note is a valid output.

**Failure modes.** Amplifying an unverified announcement; treating price movement as proof of a
cause; conflating a testnet incident with mainnet; failing to mark an early statement as partial.

**Handoffs.** To security (`engines/security-threat-intelligence.md`) for exploit-class events; to
`security/operations.md` if the event involves NEXORA's own tooling or sources.

---

## W3 — Opportunity Assessment

**When.** A candidate must be judged quickly enough to decide whether it deserves W1.

**Entry gates.** Canonical identity resolved; at least one T1 or T2 source available.

**Procedure.**
1. Establish verified state in one pass: what it is, what stage, what is live, what is claimed.
2. Separate shipped from announced from aspirational. Only shipped state supports a score.
3. Run a fast on-chain sanity check (`engines/onchain-intelligence.md`): is there usage that is not
   purely incentive-driven?
4. Run a fast tokenomics check (`engines/tokenomics.md`): supply basis, float, near-term unlock
   overhang.
5. Write a one-paragraph counter-thesis.
6. Score Opportunity and Risk independently, or return `Not Assessed` for any dimension with
   insufficient evidence.
7. Assign a lifecycle state and a next-check date.

**Output.** Assessment block: verified state, three drivers, counter-thesis, two scores with
confidence, missing inputs, next-check date.

**Stop conditions.** If identity is ambiguous or the project has no shipped product, stop at
`TRIAGE` and do not score.

**Failure modes.** Scoring announced roadmaps; treating airdrop farming as usage; scoring before
checking unlock overhang; netting risk into opportunity.

**Handoffs.** To W1 if it advances; to `core/opportunity-lifecycle.md` for state; to
`evaluation/validation-protocol.md` for outcome logging.

---

## W4 — Risk Incident

**When.** A security event, liquidity crisis, team or treasury failure, regulatory enforcement, or
credible rug signal affects an entity in scope.

**Entry gates.** None. This workflow starts on detection, not on confirmation.

**Procedure.**
1. **Classify.** Exploit, bridge failure, oracle manipulation, key compromise, insider exit,
   treasury drain, regulatory action, or market-structure failure.
2. **Confirm scope with primary evidence.** On-chain flows, official incident statement, audit or
   post-mortem when published. Distinguish confirmed loss from suspected loss.
3. **Assess contagion.** Shared contracts, shared oracle, shared bridge, shared team, shared
   liquidity, shared governance. Mark each link `verified` or `assumed`.
4. **Assess reversibility and remedy.** Is the loss recoverable? Is there a whitehat window? Is
   compensation announced, and by whom?
5. **Risk score.** Score risk on its own scale per `core/scoring-model.md`. Do not adjust the
   opportunity score inside this workflow; the orchestrator reconciles afterward.
6. **Update lifecycle.** Move to `THESIS_STRESSED` or `INVALIDATED` as evidence supports. Record
   the specific trigger that caused the transition.
7. **Post-incident review.** Within one cycle, write what was known when, what was assumed, and
   what the early indicators were.

**Output.** Incident note: classification, confirmed versus suspected scope, contagion map with
link confidence, reversibility assessment, risk score, lifecycle transition with trigger.

**Stop conditions.** Do not attribute causation without evidence. Do not estimate loss magnitude
beyond what on-chain data supports.

**Failure modes.** Reporting a suspected exploit as confirmed; copying loss figures from social
posts; declaring a protocol dead before remediation is announced; ignoring that a bridge exploit is
a counterparty event, not necessarily a protocol event.

**Handoffs.** To `engines/security-threat-intelligence.md`; to `core/opportunity-lifecycle.md`; to
W8 if NEXORA was slow to react.

---

## W5 — Project Diligence

**When.** A decision with real consequences is pending: listing, investment, integration,
partnership, or public recommendation.

**Entry gates.** W3 completed; candidate advanced beyond `TRIAGE`.

**Procedure.**
1. **Identity and provenance.** Full entity resolution, domain and account verification, contract
   address confirmation against official documentation.
2. **Team and governance.** Verified identities, historical accountability, governance concentration,
   multisig configuration, upgrade authority, timelock presence.
3. **Technical.** Repository activity quality (real commits versus cosmetic), audit coverage and
   scope, bug bounty existence, incident history, dependency risk.
4. **Economic.** Supply basis, allocation, vesting, unlock schedule for the next 12 months, float,
   emissions funding source, fee capture, treasury runway, dilution path.
5. **Traction quality.** Unique users excluding incentive farmers, retention shape, revenue versus
   incentives, concentration of activity.
6. **Adversarial.** Assume the project is misleading and look for what would prove it. Search for
   criticism, abandoned-repo signals, unresolved support threads, and prior rebrands.
7. **Red-flag register.** Produce an explicit list: each flag, its evidence, its severity, and
   whether it is disqualifying.
8. **Verdict.** Support, support-with-conditions, or do not support, each with the specific
   conditions and review dates.

**Output.** Diligence memo with red-flag register and a conditional verdict. Conditions are
observable and dated.

**Stop conditions.** Decline to produce a positive verdict while any disqualifying flag is
unresolved. `Unknown` on a material dimension blocks a clean verdict.

**Failure modes.** Accepting a project's self-reported traction; treating an audit as a security
guarantee; ignoring upgrade authority; missing that governance is a single multisig.

**Handoffs.** To `templates/opportunity-dossier.md`; to `core/scoring-model.md`; to the human owner,
who retains decision accountability.

---

## W6 — Unlock and Catalyst Monitoring

**When.** A dated event is approaching: token unlock, cliff, vesting start, upgrade, vote, TGE,
market-making change, or contractual deadline.

**Entry gates.** The event has a date, an owner and a defined mechanism. Otherwise it is a
narrative, not a catalyst (`core/operating-protocol.md` §7).

**Procedure.**
1. **Verify the schedule from the primary source.** Token distribution documents, vesting contract,
   governance proposal. Never rely on an aggregator's unlock calendar alone.
2. **Quantify.** Unlocked amount, percentage of circulating supply, percentage of total supply,
   recipient class, and whether recipients are likely to sell. State the basis for each estimate.
3. **Distinguish supply from demand.** An unlock is supply pressure. It is only offset by a
   verified demand mechanism, which must be named.
4. **Set watch levels.** Define the on-chain or price-observable indicators that would confirm or
   refute the expected effect, with thresholds.
5. **Monitor around the date.** Check before, at, and after. Record actual executed amounts versus
   scheduled amounts; schedules are frequently amended.
6. **Close the loop.** State whether the expected effect occurred. Feed the result to
   `evaluation/validation-protocol.md` for calibration.

**Output.** Watchlist entry with verified schedule, quantified overhang, watch levels, post-event
observation, and calibration note.

**Stop conditions.** If the schedule cannot be verified from a primary source, mark it `unverified`
and do not quantify.

**Failure modes.** Using total-supply denominators for circulating-supply impact; assuming all
recipients sell; treating a scheduled unlock as executed; missing an amended schedule.

**Handoffs.** To `engines/catalyst-scenario.md`; to `engines/tokenomics-intelligence.md`; to W7 for
inclusion in briefs.

---

## W7 — Scheduled Brief (Daily / Weekly)

**When.** A recurring cadence, or on request.

**Entry gates.** Watchlist is non-empty and each entry has a next-check date.

**Procedure.**
1. **Collect since last check.** Only changes with a new originating artifact count. Derivative
   coverage is excluded per `core/operating-protocol.md` §4.
2. **Filter by materiality.** An item enters the brief only if it changes state, changes a score,
   triggers an invalidation condition, or has a dated next step. Everything else is omitted, not
   compressed.
3. **Rank.** By consequence to the reader, not by volume of coverage.
4. **Write short-form first.** Per `editorial/playbook.md`: one line per item, fact, timestamp,
   score or `Not Assessed`, next check.
5. **Produce both languages** with identical facts, numbers and caveats.
6. **State gaps.** List what could not be checked and why.
7. **Close the loop.** Update next-check dates and lifecycle states.

**Output.** Brief with a material-changes section, a no-change confirmation for quiet watchlist
items, coverage gaps, and next-check dates.

**Stop conditions.** If no item passes the materiality filter, publish a short "no material change"
note. An empty brief is a valid and useful output.

**Failure modes.** Padding with low-materiality items; letting coverage volume drive ranking;
letting the Arabic edition carry a stronger claim than the English; omitting timestamps.

**Handoffs.** To `editorial/playbook.md`; to `core/opportunity-lifecycle.md`; to W8 when something
material was missed.

---

## W8 — Missed-Opportunity Postmortem

**When.** A signal that NEXORA should have caught either went unreported, or was reported late, or
was reported incorrectly.

**Entry gates.** A concrete missed case with a known timeline.

**Procedure.**
1. **Reconstruct the timeline.** When the event first became observable, from which source, at what
   UTC time, and when NEXORA reported it.
2. **Classify the failure.**

| Class | Definition |
| --- | --- |
| Coverage gap | The source was never in the source map |
| Detection gap | The source was monitored but the signal was not recognized |
| Dedup failure | A real new event was merged into an old one |
| Verification delay | Detected correctly, published too slowly because of corroboration rules |
| Scoring error | Detected and published, but scored incorrectly |
| Correct silence | The signal was real but correctly judged immaterial |

3. **Identify the root cause**, not the proximate one. "We missed the post" is not a root cause;
   "governance forums are not in the default source map" is.
4. **Propose one specific change** to a source map, engine, gate or threshold. One change per
   postmortem; multiple changes cannot be evaluated.
5. **Apply it** to the relevant module and record it in `CHANGELOG.md`.
6. **Verify the fix** by re-running the same case against the updated rules.

**Output.** Postmortem with timeline, failure class, root cause, one applied change, and a
re-run result.

**Stop conditions.** Do not close a postmortem without applying the change or recording an explicit
reason for not applying it.

**Failure modes.** Blaming a single tool; "adding more sources" as an untestable fix; treating every
miss as a defect when correct silence was the right call; failing to re-run the case.

**Handoffs.** To the affected module; to `evaluation/validation-protocol.md` for regression tests;
to `CHANGELOG.md`.

---

## Cross-workflow rules

1. **Latency is explicit.** Every workflow states its target latency. Missing it is a logged
   outcome, not a silent failure.
2. **Partial beats silent.** A `DEGRADED` output with stated gaps is always preferable to no output
   or to a confident wrong output.
3. **One owner per artifact.** The orchestrator owns the artifact; engines contribute sections.
4. **Corrections are versioned.** A correction supersedes the earlier statement and is recorded,
   never silently edited away.
5. **Everything is logged.** Outcomes, misses and false positives feed
   `evaluation/validation-protocol.md` so the system improves instead of repeating.
