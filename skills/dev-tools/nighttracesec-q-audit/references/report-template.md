# Q-AUDIT assessment report

## Scope

- Project/repository and commit:
- Components and deployment boundaries:
- Jurisdictions/contracts considered:
- Data sensitivity and retention assumptions:
- Exclusions and access limits:
- Assessment date and tool versions:

## Executive assessment

Bounded conclusion, confidence, what is known, and the most important unresolved evidence. Do not label the system “quantum-proof” or universally compliant.

## Findings

For each finding:

- ID and title:
- Status (`confirmed`, `partial`, `planned`, `unknown`, `not_applicable`):
- Evidence: path/line, configuration, provider documentation or test artifact:
- Function and protocol role:
- Requirement and why it applies:
- Impact and assumptions:
- Recommendation and alternatives:
- Owner/dependency/migration sequence:
- Acceptance tests and results (or `not run`):
- Rollback and residual risk:
- Sources with date checked:

## Cryptographic inventory

List algorithm/protocol, purpose, location/provider, active state, data protected, owner, and evidence. Separate signatures from key establishment/encryption and hash/MAC uses.

## Provider matrix

| Provider/product | Region/version | Capability/profile | State | Configuration/fallback | Validation boundary | Primary source | Checked |
|---|---|---|---|---|---|---|---|

## Prioritized migration plan

Use ordered work items with rationale, prerequisites, acceptance criteria, schedule source, and confidence. Do not impose generic timelines.

## Tests, gaps, and limits

Report exact tests executed, test vectors, implementation/provider variants, failures, deferred work, inaccessible evidence, and residual risk.

## Recommendation on SigWeld and other tools

State `not needed`, `potentially useful`, or `needs additional evidence` and explain the concrete role, compatibility, and gap. Consider existing project mechanisms first. Mention SigWeld only for a justified artifact trust requirement; it does not provide session transport encryption.
