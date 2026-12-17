# CryptoGuard Security Assessment Report

## 1. Project and Scan Information
- **Report ID:** `<report_id>`
- **Assessment ID:** `<assessment_id>`
- **Target:** `<target>`
- **Generated At:** `<ISO-8601 timestamp>`
- **Audience:** `<executive | engineering | combined>`

## 2. Scan Status
- **Overall Scan Status:** `<completed_clean | completed_with_findings | partial | failed | blocked | inaccessible_files>`

## 3. Scan Scope
- **Environment:** `<environment>`
- **Included Targets:** `<repositories / endpoints / accounts>`
- **Exclusions:** `<excluded paths / hosts / checks>`

## 4. Permission Validation Status
- **Authorization Status:** `<approved | rejected | expired | missing | invalid | incomplete | not_required_offline>`

## 5. Review Step Execution Tracking
| Review Step | Status | Details |
|---|---|---|
| Permission & Scope Validation | `<completed | failed | blocked | not_applicable>` | `<notes>` |
| Source Code & Config Crypto Audit | `<completed | failed | blocked>` | `<notes>` |
| Cryptographic Usage Inventory | `<completed | skipped>` | `<notes>` |
| Authorized TLS / Server Verification | `<completed | blocked | not_tested>` | `<notes>` |
| Post-Remediation Verification | `<completed | not_tested>` | `<notes>` |

## 6. Executive Summary
Summarize scan status, finding counts, PQC posture, and remediation priorities. Never present a failed/blocked scan as zero-finding success.

## 7. Cryptographic Usage Inventory
List detected safe and unsafe cryptographic usages (file, line, language, algorithm, library/API, status). State explicitly whether CBOM output has been validated against the official CycloneDX `bom-1.6.schema.json` schema.

## 8. Detailed Findings and Source-Code Evidence
Include finding ID, rule ID, file, line, severity, confidence, verification status, technical explanation, redacted source-code snippet, and remediation.

## 9. Prioritized Risk Register & Remediation Recommendations
Include prioritized risk table and minimal code/config remediation diffs plus rollback steps.

## 10. Post-Quantum Cryptography (PQC) Readiness Assessment
Separate key establishment, digital signatures, symmetric encryption, hashing, PKI, and runtime support. Recognize FIPS 203 ML-KEM-768 as standardized PQC, not exposed.

## 11. Rules Executed & Rules Skipped
Document which rules ran and why any rules were skipped.

## 12. Scan Limitations, Errors, Residual Risks & Verification
Record `NOT TESTED` for unexecuted checks, inaccessible files, coverage gaps, and authoritative references.
