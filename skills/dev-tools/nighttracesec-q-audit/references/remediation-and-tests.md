# Remediation and test planning

Each proposed action should state the finding/evidence, requirement and applicability, options considered, recommended smallest viable change, dependencies, owner, migration sequence, rollback, test plan, residual risks, and what would change the recommendation.

Test categories to select as applicable:

- **Conformance:** official test vectors for the exact parameter set, mode, API, and implementation version; record what vectors do and do not establish.
- **Protocol:** negotiation transcript binding, downgrade rejection, algorithm/profile policy enforcement, context binding, and invalid/unknown profile rejection.
- **Interoperability:** independently implemented clients and servers; key, certificate, signature, and encapsulation formats; version/region matrix.
- **Lifecycle:** key generation/import, rotation, revocation, backup, restore, compromise response, and decommissioning.
- **Operational:** latency, CPU, memory, bandwidth, certificate/message size, limits, timeouts, availability, monitoring, and rollback.
- **Negative/adversarial:** classical fallback when prohibited, removed or substituted PQC component, malformed encoding, duplicate identifiers, invalid signatures, cross-protocol/context reuse, and failure behavior.
- **Provider boundary:** validate against the documented service/API configuration and version; do not substitute a local test for a managed service claim.

Do not report tests as passed unless they were run; include exact command, environment, version, output/artifact link, and date. Keep NIST algorithm vectors, protocol tests, integration tests, formal analysis, and module validation as separate evidence categories.
