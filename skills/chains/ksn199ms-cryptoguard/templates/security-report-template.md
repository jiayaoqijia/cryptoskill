# Cryptographic Security Assessment Report

**Report ID:** `<report_id>`  
**Generated At:** `<ISO-8601 timestamp>`  
**Audience:** `<executive | engineering | combined>`  
**Assessment Scope Status:** `<authorized-offline | authorized-active>`

---

## 1. Executive Summary
Summarize business risk posture, critical findings, post-quantum exposure, and high-level remediation priorities. Clearly distinguish verified vulnerabilities from suspected patterns and unassessed areas.

## 2. Assessment Scope
- **Environment:** `<environment>`
- **Authorization Reference:** `<authorization_reference>`
- **Included Targets:** `<repositories / endpoints / accounts>`
- **Exclusions:** `<excluded paths / hosts / checks>`

## 3. Methodology
Document discovery, static/config review, optional TLS probing, CBOM modeling, risk prioritization, remediation planning, and verification steps executed.

## 4. Tools and Versions
| Tool | Version | Mode / Purpose | Availability |
|---|---|---|---|
| Python helper scripts | 0.1.0 | Normalization, CBOM, reporting, redaction | Local |

## 5. Cryptographic Inventory (CBOM Summary)
Summarize discovered algorithms, primitives, libraries, certificates, and protocols. State explicitly whether CBOM output has been validated against the official CycloneDX `bom-1.6.schema.json` schema.

## 6. Security Findings
Provide redacted findings with ID, location, classification (`verified_vulnerability`, `misconfiguration`, `deprecation`, `suspected_pattern`, `quantum_exposure`), verification status, severity, confidence, evidence, recommended fix, safer example, and verification method.

## 7. Risk Prioritization
Include the prioritized risk register table detailing severity, business priority, quantum exposure, confidence, remediation complexity, and rationale.

## 8. Post-Quantum Cryptography (PQC) Readiness Assessment
Separate:
1. Key establishment exposure (HNDL / Shor)
2. Digital signature exposure
3. Symmetric encryption (Grover halving)
4. Hashing (collision/preimage impact)
5. Certificate & PKI bottlenecks
6. Actual library/protocol support (FIPS 203/204/205, RFC 9954, RFC 10024)

## 9. Remediation Recommendations
Detail affected components, library compatibility, configuration/code diffs, performance trade-offs, migration dependencies, and rollback procedures.

## 10. Verification Results
| Check / Finding ID | Command / Procedure | Version | Before State | After State | Status |
|---|---|---|---|---|---|
| `<id>` | `<command>` | `<version>` | `<before>` | `<after>` | `NOT TESTED` or `VERIFIED` |

## 11. Coverage Limitations
Explicitly list inspected vs uninspected files, unsupported languages, unavailable tools, and offline-only boundaries.

## 12. Residual Risks
Document remaining risks after proposed/applied mitigations, long-tail dependencies, and pending standards transitions.

## 13. References
Cite authoritative standards with document title, URL, publication/revision date, applicable version, section, and errata notes.
