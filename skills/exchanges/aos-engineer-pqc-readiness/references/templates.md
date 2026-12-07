# Output templates

Use these shapes. Drop a section that has nothing in it rather than padding it, and say in one
line that it was empty ("No IPsec or VPN configuration in this repository"). Every number
comes from `inventory.json` after triage; never count by hand.

Writing rules for all outputs: lead with what the reader has to do; cite `path:line` for every
claim about the code; name what is unknown as a question someone can answer; no deadlines the
user or a cited source did not give; mark anything you could not check as unverified.

## REPORT.md (report mode)

```markdown
# Cryptography inventory and post-quantum readiness: <repo>

Generated <date> against NSA CSA PP-26-4956, "Immediate Actions to Push Toward Post-Quantum"
(v1.0, December 2026). Profile: <general | nss>, because <one line>.
Scope: <whole repo | paths>. Static analysis<, plus a live probe of <endpoints>>.

## Bottom line

<Three to five sentences. Where cryptography protects communication in this system, the
worst exposure and why it is the worst, what is already in good shape, and the single most
useful next step.>

| | Count |
|---|---|
| Confirmed findings (product code and config) | |
| Quantum-vulnerable | |
| Fix now, independent of PQC | |
| Already post-quantum (pqc or cnsa2) | |
| Dismissed in triage | |
| Components below a PQC capability floor | |

## What to do first

<Up to seven items, ordered. Each: the action, the finding ids it closes, why it ranks here
(exposure, data lifetime, reach), and which advisory action it belongs to.>

## Inventory by surface

<One subsection per surface that exists: TLS, SSH, IPsec and VPN, certificates and PKI, code
signing, tokens and identity, application-level crypto, Wi-Fi and device links. In each, a
table, then one or two sentences on what it means.>

| Id | Where | Algorithm and parameter | Used for | Status | Priority | Owner |
|---|---|---|---|---|---|---|

## Products and versions

<From components.csv: runtimes, base images, crypto libraries, with version and whether each
meets the PQC capability floor. This is the advisory's "simple list of products (make/model/
patch level), owners".>

| Product | Version | Where | PQC capability | Owner |
|---|---|---|---|---|

## Advisory action status

| Action | Status from this repo | Evidence | Gap |
|---|---|---|---|
| 1. Inventory | | | |
| 2. TLS 1.3 with approved profiles | | | |
| 3. PQC CAs and roots of trust | | | |
| 4. Certificates, PKI, code signing | | | |
| 5. Update and upgrade to enable PQC | | | |
| 6. Triage non-upgradable, live detection | | | |

Status is one of: done, partly, not started, not visible from this repo.

## Practice areas

<From `practice_areas` in inventory.json after triage, read with practice-areas.md. One row
each, always all four. "Stands" is a plain phrase such as "3 keys in the repo, signing keys on
host files, one KMS key", not a score.>

| Area | Where the repo stands | Evidence | First step |
|---|---|---|---|
| Inventory | | | |
| Vaults and libraries: where keys live | | | |
| Vaults and libraries: who wrote the math | | | |
| Hybrid key exchange | | | |
| Crypto agility | | | |

### Hybrid coverage

<One row per channel from `hybrid.endpoints`, plus outbound clients you found by hand. Verdict
is one of: on, can turn on now, needs an upgrade first, not ours to change, unknown.>

| Channel | Where | Key exchange today | Verdict | What it takes |
|---|---|---|---|---|

### Agility blockers

<Only what would stop or slow an algorithm change: fields sized for today's keys, records with
no algorithm identifier, pins and embedded trust anchors, boot or firmware keys, an algorithm
named at many call sites. Say which planned change each one blocks.>

| Id | Where | What is fixed | Blocks | How long to change |
|---|---|---|---|---|

## Not visible from this repository

<What exists but is configured or issued elsewhere, opaque components, and the questions only
a person can answer. Each as a question with who probably knows.>

## Dismissed and accepted

<Findings triaged as false positive, out of scope, or accepted risk, each with its reason.
Short. It shows the reader what was looked at.>

## Method and limits

<Scanner version and profile, what was read by hand, what was probed live, and the standing
limit: a static scan shows what the repo says, not what is deployed.>
```

## TRANSITION-PLAN.md (plan-transition mode)

```markdown
# Post-quantum transition plan: <repo>

Based on the inventory of <date> (pqc/REPORT.md). Profile: <general | nss>.
Ordering follows NSA CSA PP-26-4956. This plan sets an order and dependencies. It sets no
dates: <the advisory gives none | dates supplied by <user/source> are marked as such>.

## Target state

<What "done" means for this system, per surface, in one short table: protocol floor, key
exchange, signature and certificate algorithms, signing. State the interim (CNSA 1.0 shape)
where the post-quantum option is not available yet, and what would unblock it.>

## Phase 0: Fix what is broken today

<fix-now items. No PQC dependency, no reason to wait. Includes every key or signing secret
held in the repo: the code change to load it from elsewhere, and the rotation as a tier C ask.>

## Phase 1: TLS to 1.3 with a post-quantum key exchange (action 2)

## Phase 2: Runtimes, libraries, and images that unlock PQC (action 5)

## Phase 3: Certificates, trust anchors, and signing (actions 3 and 4)

<Starts with the agility prerequisites as their own work items: widen the fields that store
signatures, keys, and tokens; add an algorithm identifier to records; ship the next pin to
clients. Each algorithm change lists the prerequisite it depends on.>

## Phase 4: Contain what cannot change, and watch the wire (action 6)

## Work items

<Every item in every phase uses this shape. One item per change someone can review and roll
back on its own.>

### <ID, for example T1-02>: <imperative title>

- **Closes:** <finding ids>
- **Advisory action:** <n>
- **Change:** <what, in which files or systems>
- **Tier:** <A | B | C> (see below)
- **Depends on:** <other work items, vendor releases, decisions>
- **Compatibility risk:** <who or what can break, and how you would know>
- **Verify:** <command or observation that proves it worked>
- **Roll back:** <how>
- **Owner:** <from CODEOWNERS or [OWNER NEEDED]>

## Sequencing

<The dependency order as a short list or a mermaid graph. Call out the long poles: anything
with a vendor, a counterparty, a trust anchor in customers' hands, or hardware.>

## Decisions needed

<Choices a person has to make before work can proceed, each with options and a
recommendation.>

## What the repo cannot do

<Tier C items restated as asks, each with the owner or role who can do it.>
```

Tier definitions are in remediation.md section 2. Put the tier on every work item: it tells the
reader what implement mode will do on its own, what it will ask about, and what it will never
touch.

## MITIGATION-REGISTER.md (plan-transition mode, when anything is blocked)

The advisory's "simple mitigation plan that includes the product, affected algorithm, mission
criticality, and proposed path forward". One row per system or component that cannot be
configured or upgraded now.

```markdown
# Mitigation register: <repo>

| Id | Product and version | Where | Affected algorithm | Why it cannot change now | Mission criticality | Interim measure | Isolation | Detection | Path forward | Owner | Review by |
|---|---|---|---|---|---|---|---|---|---|---|---|
```

- **Mission criticality** comes from evidence or is written as a question. Do not rate it
  yourself from the name of the service.
- **Interim measure:** the strongest setting the product does support (often CNSA 1.0
  parameters), or wrapping it in a tunnel or proxy that has what it lacks.
- **Isolation:** segment, restrict the traffic path, remove internet exposure.
- **Detection:** which log or sensor field shows this system's weak cryptography in use.
- **Path forward:** POA&M, vendor upgrade, replacement, hardware refresh, or retirement.
- **Review by:** leave blank unless the user gives a date or a contract term supplies one
  (a support contract end date in the repo is evidence; cite it).

## VENDOR-QUESTIONS.md (plan-transition mode, when third parties are in the path)

One short section per vendor or counterparty, ready to send. The advisory points to
"Post-quantum questions to ask your vendors" (ASD's ACSC, CISA, NSA) as the fuller list; use
it when the user can fetch it. A workable core set:

```markdown
## <Vendor>: <product and version in use>

Context: we use <product> for <purpose>. Our inventory shows it using <algorithm, parameter>
(<evidence>).

1. Which post-quantum algorithms and parameter sets does the product support today, in which
   version, for key establishment and for signatures?
2. Are they standardized algorithms (FIPS 203, 204, 205; SP 800-208) from a validated or
   independently reviewed implementation?
3. Is hybrid key establishment supported, and which combinations?
4. What is the roadmap and date for the capabilities it lacks? Is the upgrade software only,
   or does it need new hardware?
5. Can weak and classical-only options be disabled once post-quantum is enabled, and how do we
   confirm what is negotiated (logs, counters)?
6. How will your own update and code-signing chain move to post-quantum signatures, and what
   must we install beforehand to keep receiving updates?
7. What is the support position for the version we run if it will never receive this?
```

## CHANGES.md (implement mode)

```markdown
# Post-quantum transition changes: <repo>

Branch: <name>. Baseline inventory: <date>. Profile: <general | nss>.

## Applied

### <work item id or short title>

- **Files:** <paths>
- **Change:** <before and after, one line each>
- **Closes:** <finding ids, confirmed gone by the re-scan>
- **Verified by:** <commands run and their result: tests, config check, re-scan, probe>
- **Still needed outside the repo:** <rotate existing keys, reissue certificates, deploy,
  notify clients>
- **Roll back:** <how>

## Proposed, waiting for a decision

<Tier B changes shown with their blast radius and not applied.>

## Not attempted

<Tier C and anything blocked, each with the reason and the owner.>

## Result

| | Before | After |
|---|---|---|
| fix-now | | |
| replace | | |
| interim | | |
| pqc or cnsa2 | | |

Resolved <n>, new <n>, remaining <n> (from the baseline diff). Verification that could not
be run here: <list, or "none">.
```

## Final message to the user

Short. What was produced and where (repo-relative paths), the bottom line in two or three
sentences, the first action, what could not be seen from the repo, and, for report mode, that
`plan-transition` and `implement` exist. If the repo is public, repeat the note about not
committing `pqc/`.
