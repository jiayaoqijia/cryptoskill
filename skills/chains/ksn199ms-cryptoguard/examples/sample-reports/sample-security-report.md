# CryptoGuard Security Assessment Report

## 1. Project and Scan Information
- **Report ID:** `report-sample-checkout-api-001`
- **Assessment ID:** `sample-checkout-api-001`
- **Target:** `supplied-artifacts`
- **Generated At:** `2026-12-17T07:23:07Z`
- **Audience:** `combined`
- **Files Scanned / Skipped:** `unknown` / `unknown`

## 2. Scan Status
- **Overall Scan Status:** `completed_with_findings`

## 3. Scan Scope
- **Environment / Mode:** `local-offline`

## 4. Permission Validation Status
- **Authorization Status:** `approved` (`approved=True`)

## 5. Review Step Execution Tracking
| Review Step | Status | Details |
|---|---|---|
| Permission & Scope Validation | `completed` | Approved scope manifest validated (host, port, protocol, expiry). |
| Source Code & Config Crypto Audit | `completed` | Static scan finished with status=completed_with_findings. |
| Cryptographic Usage Inventory | `completed` | Recorded 4 cryptographic usage item(s). |
| Authorized TLS / Server Verification | `not_tested` | No authorized live TLS endpoint scan was executed. |
| Post-Remediation Verification | `not_tested` | Post-remediation verification was not executed. |

## 6. Executive Summary
Assessment sample-checkout-api-001 completed (status=completed_with_findings) with 2 finding(s): 1 critical, 1 high, 0 medium, 0 low, and 0 needing review. 0 finding(s) are confirmed/verified and 2 require manual review.

## 7. Finding Counts by Severity
- **Total:** 2 (Critical=1, High=1, Medium=0, Low=0, Needs Review=0, Informational=0)

## 8. Cryptographic Usage Inventory
- **Total Inventoried Usages:** 4
- **Schema Note:** Structured internal inventory; validate against official CycloneDX bom-1.6.schema.json before claiming full CycloneDX conformance.

| File | Line | Language | Algorithm | Library/API | Status |
|---|---:|---|---|---|---|
| `examples/sample-vulnerable-code/vulnerable_app.py` | 12 | python | AES-128-ECB | pycryptodome | `weak` |
| `examples/sample-secure-code/secure_app.py` | 24 | python | AES-256-GCM | cryptography | `compliant` |
| `examples/sample-secure-code/secure_pqc_tls.go` | 22 | go | ML-KEM-768 | stdlib crypto/mlkem | `compliant` |
| `examples/sample-secure-code/nginx-secure-pqc-tls.conf` | 7 | nginx | TLS 1.3 + X25519MLKEM768 | nginx-openssl | `needs_investigation` |

## 9. Detailed Findings and Source-Code Evidence
### CRYPTO-SEMGREP-001: Insecure ECB Cipher Mode (Python)
- **Rule ID:** `cses.python.ecb-mode`
- **Classification / Verification Status:** `misconfiguration` (`needs_investigation`)
- **File & Line:** `examples/sample-vulnerable-code/vulnerable_app.py:12`
- **Severity / Confidence / Priority:** `high` / `high` / `p1_urgent`
- **Quantum Exposure:** `none`
- **Description & Technical Explanation:** AES ECB mode leaks plaintext block patterns and provides no authentication.
- **Source-Code Evidence (Redacted):**
```text
cipher = AES.new(SYNTHETIC_AES_KEY, AES.MODE_ECB)
```
- **Recommended Remediation:** Migrate to AES-256-GCM (AESGCM) with unique 96-bit CSPRNG nonces.
- **Verification Method:** Re-run rule scan and unit/integration crypto tests after remediation.

### CRYPTO-SEMGREP-002: TLS Certificate Verification Disabled (Python)
- **Rule ID:** `cses.python.tls-verify-disabled`
- **Classification / Verification Status:** `verified_vulnerability` (`needs_investigation`)
- **File & Line:** `examples/sample-vulnerable-code/vulnerable_app.py:25`
- **Severity / Confidence / Priority:** `critical` / `high` / `p0_immediate`
- **Quantum Exposure:** `none`
- **Description & Technical Explanation:** TLS certificate verification is disabled via verify=False.
- **Source-Code Evidence (Redacted):**
```text
return requests.get(url, verify=False, timeout=5)
```
- **Recommended Remediation:** Remove verify=False and trust explicit CA bundle if internal.
- **Verification Method:** Re-run rule scan and unit/integration crypto tests after remediation.

## 10. Prioritized Risk Register
| Rank | ID | Title | Severity | Status | Quantum | Complexity |
|---:|---|---|---|---|---|---|
| 1 | CRYPTO-SEMGREP-002 | TLS Certificate Verification Disabled (Python) | critical | needs_investigation | none | medium |
| 2 | CRYPTO-SEMGREP-001 | Insecure ECB Cipher Mode (Python) | high | needs_investigation | none | medium |

## 11. Post-Quantum Cryptography (PQC) Readiness Assessment
- **Assessment:** Standardized PQC / hybrid algorithms detected (e.g., FIPS 203 ML-KEM / RFC 10024); continue migrating remaining classical asymmetric key exchanges, certificates, and signatures for full organizational readiness.
- **Standardized PQC / Hybrid Observed:** Go ML-KEM-768 Key Encapsulation, Edge Ingress TLS Protocol Profile
- **Exposed Key Establishment:** None observed in inventory
- **Exposed Digital Signatures:** None observed in inventory

## 12. Rules Executed and Rules Skipped
- **Rules Executed (0):** N/A (imported findings)
- **Rules Skipped (0):** 0 rule(s) skipped due to unmatched file languages

## 13. Verification Results, Limitations, Errors, and References
| Check ID | Status | Command / Procedure | Notes |
|---|---|---|---|
| CRYPTO-SEMGREP-001 | **NOT TESTED** | `Re-run rule scan and unit/integration crypto tests after remediation.` | No post-remediation verification artifact supplied. |
| CRYPTO-SEMGREP-002 | **NOT TESTED** | `Re-run rule scan and unit/integration crypto tests after remediation.` | No post-remediation verification artifact supplied. |

### Errors & Inaccessible Files
- None recorded.

### Scan Limitations
- Static local repository inspection only; live TLS endpoints NOT TESTED without active network authorization.
- No Kotlin or Swift files present; Python, Go, and NGINX configs inspected.
- Offline assessment only; live TLS handshakes and remote endpoints were NOT TESTED.

### References
- NIST FIPS 203 (ML-KEM, Aug 2024)
- NIST FIPS 204 (ML-DSA, Aug 2024)
- NIST FIPS 205 (SLH-DSA, Aug 2024)
- NIST SP 800-227 & NIST IR 8547
- IETF RFC 8446, RFC 8996, RFC 9325, RFC 9954, RFC 10024
