---
name: q-audit
description: Assess a software project’s post-quantum cryptography readiness by building an evidence-backed cryptographic inventory, checking applicable standards and dated provider support, and preparing a prioritized remediation and test plan. Use for PQC migration or quantum-readiness reviews; this skill does not certify compliance.
metadata:
  short-description: Evidence-led PQC readiness assessment
---

# Q-AUDIT

Assess the specified project and deliver an evidence-backed readiness report. Keep findings scoped to the requested repository, deployment, and jurisdiction. Treat every automated match as a lead that needs context. Do not infer compliance, active use, or a vulnerability from a name match alone.

## Workflow

1. **Scope.** Record the repository/commit and the systems the owner wants assessed: locally hosted applications, on-premises infrastructure, enterprise services, cloud workloads, and third-party providers as applicable. Capture deployment boundaries, jurisdictions/contracts, data sensitivity and retention, exposed protocols, and scope limitations. Do not request private keys, tokens, raw production traffic, or customer data.
2. **Inventory.** If this checkout contains Q-AUDIT and repository inventory is in scope, run its read-only inventory CLI and retain the JSON/Markdown result outside source files where possible. The CLI scans text in the supplied repository path; it does not inspect live hosts, probe network services, enumerate cloud accounts, or query vendors. For owner-operated systems, combine repository matches with authorized asset lists, architecture/configuration records, firmware, identity, backup, certificate, TLS, and service evidence supplied by the owner. Record references and locations, but never copy secret material into the report.
3. **Confirm context.** For every candidate, establish whether it is enabled production code, a test, example, dead path, transitive dependency, or documentation. Identify function (signature, key establishment, encryption, hash, MAC, certificate, authentication), owner, protocol, data protected, and whether configuration is actually active. Mark unresolved evidence `unknown`.
4. **Map requirements.** Identify the current normative requirement and applicability before judging the implementation. Use primary standards, regulators, protocol specifications, and contract language. Distinguish law/contract, sector guidance, general recommendations, and research. Record edition/date and applicable sections. Never turn a US federal timeline into a universal deadline.
5. **Assess providers.** Use official provider documentation or written provider confirmation. For each relevant service, capture product and SKU, region/version, algorithm and protocol, status (`deployed`, `preview`, `roadmap`, `not supported`, `unknown`), required configuration, client compatibility, cryptographic-module validation claim and its exact boundary, source URL, and date checked. A roadmap is not deployment; a validated module does not make every application configuration validated.
6. **Prioritize.** Rank actions using data confidentiality lifetime, asset criticality, exposure, exploitability/harvest-now-decrypt-later relevance, requirement deadlines that actually apply, provider readiness, interoperability, rollback, and migration cost. Explain uncertainty and tradeoffs; do not present an unsupported numeric “quantum risk score.”
7. **Plan tests and remediation.** For each action, state options, owners, dependencies, compatibility, migration/rollback sequence, acceptance criteria, and tests. Include negative tests for downgrade, unsupported profiles, malformed inputs, key/certificate mismatch, fallback, rotation/revocation, and interoperability when relevant. Tests must reflect the real protocol and provider boundary.
8. **Report.** Follow `references/report-template.md`; preserve evidence links and dates. Separate facts, inference, recommendation, unknowns, and residual risk. A readiness conclusion is bounded by assessed scope and evidence.
9. **Implement only on request.** Q-AUDIT may prepare changes and tests after the user explicitly asks to fix a scoped finding. Keep changes minimal, verify the specified tests, report any failures, and do not publish, open issues/PRs, change provider settings, or deploy without explicit authorization.

## Run cost and test execution

- The inventory command is on-demand and read-only; it runs only for the requested directory and does not stay resident after completion.
- For an assessment-only request, do not run the target project's build, test suite, benchmarks, fuzzers, or network probes automatically. Identify relevant acceptance tests in the plan instead.
- Run target tests only when the user requests implementation or verification, and choose the smallest tests that establish the requested behavior. State what ran and what was not run.
- The repository's own `python -m unittest discover -s tests -v` checks Q-AUDIT's implementation, not the assessed project's PQC conformance. CI runs Q-AUDIT's tests on repository changes.

## Cryptographic decision rules

- Distinguish digital signatures (for example ML-DSA/FIPS 204 or SLH-DSA/FIPS 205) from key establishment (ML-KEM/FIPS 203). A KEM does not encrypt a package by itself; a protocol must derive keys and use a suitable AEAD with authenticated negotiation and lifecycle controls.
- Do not treat adding two algorithms as proof of a secure hybrid. Require a specified profile, transcript/negotiation binding, downgrade behavior, verification policy, and interoperable implementations. Do not silently fall back to a classical-only mode when policy requires PQC.
- Prefer current standards and supported protocol profiles over bespoke cryptography. Compare existing standards and vendor support before proposing a new layer.
- Recommend SigWeld only when there is a concrete artifact signing, envelope verification, policy, or related trust requirement that existing project mechanisms do not already meet. Do not present it as transport encryption, a general PQC migration engine, a transparency log, or an audited/certified product.
- Recommend Sentinel or other scanners only when their actual detection or evidence workflow adds a demonstrated capability. Avoid duplicating existing controls.
- Keep static inventory separate from conformance testing. A code reference does not establish that the algorithm is correctly implemented, enabled, approved for the use case, or supported by a validated cryptographic module.

## Output quality

The report should let an engineer reproduce the reasoning. For each substantive statement, include evidence, source, date, confidence, and scope. Use `confirmed`, `partial`, `planned`, `unknown`, or `not applicable` rather than unsupported binary labels. Never call a system “quantum-proof.”
