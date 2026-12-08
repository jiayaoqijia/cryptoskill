# Cryptographic Security Assessment Report

**Report ID:** `report-sample-checkout-api-001`  
**Generated At:** `2026-12-08T15:04:33Z`  
**Audience:** `combined`

## 1. Executive Summary
Assessment sample-checkout-api-001 recorded 2 cryptographic finding(s): 1 critical, 1 high, 0 medium, 0 low, and 0 needing investigation. 0 finding(s) are verified and 2 remain suspected/unconfirmed patterns.

- **Severity Counts:** Critical=1, High=1, Medium=0, Low=0, Needs Investigation=0

## 2. Assessment Scope
- **Environment / Mode:** `local-offline`

## 3. Methodology
- Scope & authorization verification
- Cryptographic asset discovery and inventory modeling
- Contextual code/TLS/PKI security analysis
- Multi-axis risk scoring without fabricated CVSS values
- Post-quantum cryptography (PQC) six-domain readiness review

## 4. Tools and Versions
- `semgrep`: `1.99.0-synthetic`

## 5. Cryptographic Inventory Summary
- **Total Inventoried Components:** 4
- **Schema Note:** Structured internal inventory; verify against official CycloneDX bom-1.6.schema.json before claiming formal CycloneDX conformance.

## 6. Security Findings
### CRYPTO-SEMGREP-001: Insecure ECB Cipher Mode (Python)
- **Classification / Status:** `misconfiguration` (`needs_investigation`)
- **Location:** `examples/sample-vulnerable-code/vulnerable_app.py:12`
- **Severity / Priority / Confidence:** `high` / `p1_urgent` / `high`
- **Quantum Exposure:** `none`
- **Why It Matters:** AES ECB mode leaks plaintext block patterns and provides no authentication.
- **Evidence (Redacted):** `cipher = AES.new(SYNTHETIC_AES_KEY, AES.MODE_ECB)`
- **Recommended Fix:** Migrate to AES-256-GCM (AESGCM) with unique 96-bit CSPRNG nonces.
- **Verification Method:** Re-run rule scan and unit/integration crypto tests after remediation.

### CRYPTO-SEMGREP-002: TLS Certificate Verification Disabled (Python)
- **Classification / Status:** `verified_vulnerability` (`needs_investigation`)
- **Location:** `examples/sample-vulnerable-code/vulnerable_app.py:25`
- **Severity / Priority / Confidence:** `critical` / `p0_immediate` / `high`
- **Quantum Exposure:** `none`
- **Why It Matters:** TLS certificate verification is disabled via verify=False.
- **Evidence (Redacted):** `return requests.get(url, verify=False, timeout=5)`
- **Recommended Fix:** Remove verify=False and trust explicit CA bundle if internal.
- **Verification Method:** Re-run rule scan and unit/integration crypto tests after remediation.

## 7. Prioritized Risk Register
| Rank | ID | Title | Severity | Status | Quantum | Complexity |
|---:|---|---|---|---|---|---|
| 1 | CRYPTO-SEMGREP-002 | TLS Certificate Verification Disabled (Python) | critical | needs_investigation | none | medium |
| 2 | CRYPTO-SEMGREP-001 | Insecure ECB Cipher Mode (Python) | high | needs_investigation | none | medium |

## 8. Post-Quantum Cryptography (PQC) Readiness Assessment
- **Assessment:** Partial hybrid/PQC support detected; full organizational quantum-safety requires upgrading remaining key establishment, certificates, signatures, and dependencies.
- **Exposed Key Establishment:** None observed in inventory
- **Exposed Digital Signatures:** None observed in inventory

## 9. Remediation Recommendations
1. **CRYPTO-SEMGREP-002** (medium): Remove verify=False and trust explicit CA bundle if internal.
2. **CRYPTO-SEMGREP-001** (medium): Migrate to AES-256-GCM (AESGCM) with unique 96-bit CSPRNG nonces.

## 10. Verification Results
| Check ID | Status | Command / Procedure | Notes |
|---|---|---|---|
| CRYPTO-SEMGREP-001 | **NOT TESTED** | `Re-run rule scan and unit/integration crypto tests after remediation.` | No post-remediation verification artifact supplied. |
| CRYPTO-SEMGREP-002 | **NOT TESTED** | `Re-run rule scan and unit/integration crypto tests after remediation.` | No post-remediation verification artifact supplied. |

## 11. Coverage Limitations
- Static local repository inspection only; live TLS endpoints NOT TESTED without active network authorization.
- No Kotlin or Swift files present; Python, Go, and NGINX configs inspected.
- Offline assessment only; live TLS handshakes and remote endpoints were NOT TESTED.

## 12. Residual Risks
- Suspected static findings require contextual reachability confirmation.
- Classical asymmetric primitives remain vulnerable to future CRQC capabilities until migrated per NIST IR 8547.

## 13. References
- NIST FIPS 203 (ML-KEM, Aug 2024)
- NIST FIPS 204 (ML-DSA, Aug 2024)
- NIST FIPS 205 (SLH-DSA, Aug 2024)
- NIST SP 800-227 & NIST IR 8547
- IETF RFC 8446, RFC 8996, RFC 9325, RFC 9954, RFC 10024
