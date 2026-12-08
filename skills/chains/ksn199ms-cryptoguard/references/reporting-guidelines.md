# Security Reporting and Authoritative Citation Guidelines

## 1. Dual-Audience Reporting

- **Executive Summary (`--audience executive` or combined):** Focus on business exposure, HNDL data-lifetime impact, compliance/standards gaps, prioritized remediation waves, residual risks, and explicit coverage limits—avoiding unexplained cryptographic jargon.
- **Engineering Report (`--audience engineering` or combined):** Include file paths, line numbers, symbols, exact algorithm parameters, redacted code evidence, compatibility checks, configuration diffs, rollback procedures, commands, tool versions, and verification matrices.

## 2. Required Report Sections (Module 10)

Every full assessment report (`scripts/generate_risk_report.py` & `templates/security-report-template.md`) includes:
1. Executive summary
2. Assessment scope (authorized targets, environment, exclusions)
3. Methodology
4. Tools and versions (observed locally or explicitly noted as unavailable)
5. Cryptographic inventory summary (plus CycloneDX validation status note)
6. Security findings (verified vs suspected separated; redacted)
7. Risk prioritization (prioritized risk register)
8. Post-quantum cryptography (PQC) readiness assessment (6-domain separation)
9. Remediation recommendations (compatibility, trade-offs, diffs, rollback)
10. Verification results (`NOT TESTED` for any unexecuted check)
11. Coverage limitations (unscanned paths, unsupported languages, offline constraints)
12. Residual risks
13. References

## 3. Evidence and Accuracy Rules

- **No coverage exaggeration:** Never imply a whole enterprise or application is audited when only a subset of files, services, or endpoints was inspected.
- **No fabricated metrics:** Only report precision/recall numbers measured against a documented dataset; never invent detection percentages or CVSS scores.
- **Honest verification:** Mark every unexecuted test `NOT TESTED`. Only mark `VERIFIED` when post-change execution output confirms the fix.

## 4. Authoritative Reference Table (Verified Metadata)

| Document Title | Official URL | Publication / Revision Date | Access Date | Applicable Version / Notes |
|---|---|---|---|---|
| NIST FIPS 197 — *Advanced Encryption Standard (AES)* | https://csrc.nist.gov/pubs/fips/197/upd1/final | May 9, 2023 (Update 1) | 2026-12-08 | Current final AES specification |
| NIST FIPS 180-4 — *Secure Hash Standard (SHS)* | https://csrc.nist.gov/pubs/fips/180-4/final | August 2015 | 2026-12-08 | SHA-1, SHA-224/256/384/512; pair with SP 800-131A for SHA-1 deprecation |
| NIST FIPS 186-5 — *Digital Signature Standard (DSS)* | https://csrc.nist.gov/pubs/fips/186-5/final | February 3, 2023 | 2026-12-08 | RSA, ECDSA, EdDSA (Ed25519/Ed448); retired DSA |
| NIST FIPS 202 — *SHA-3 Standard* | https://csrc.nist.gov/pubs/fips/202/final | August 2015 | 2026-12-08 | SHA3-224/256/384/512, SHAKE128/256 |
| NIST FIPS 203 — *ML-KEM Standard* | https://csrc.nist.gov/pubs/fips/203/final | August 13, 2024 | 2026-12-08 | Final PQC KEM; monitor CSRC errata `.xlsx` |
| NIST FIPS 204 — *ML-DSA Standard* | https://csrc.nist.gov/pubs/fips/204/final | August 13, 2024 | 2026-12-08 | Final PQC Signature; monitor CSRC errata `.xlsx` & external $\mu$ FAQs |
| NIST FIPS 205 — *SLH-DSA Standard* | https://csrc.nist.gov/pubs/fips/205/final | August 13, 2024 | 2026-12-08 | Final Stateless Hash-Based Signature; monitor CSRC errata `.xlsx` |
| NIST SP 800-38D — *GCM and GMAC* | https://csrc.nist.gov/pubs/sp/800/38/d/final | November 2007 | 2026-12-08 | Nonce uniqueness & invocation limits (§8.3) |
| NIST SP 800-52 Rev. 2 — *TLS Guidelines* | https://csrc.nist.gov/pubs/sp/800/52/r2/final | August 2019 | 2026-12-08 | Active final; planned Rev. 3 announced by NIST |
| NIST SP 800-57 Part 1 Rev. 5 / Rev. 6 Draft | https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final | May 2020 (Rev. 6 Draft Dec 2025) | 2026-12-08 | Key management & strength equivalents |
| NIST SP 800-131A Rev. 2 / Rev. 3 Draft | https://csrc.nist.gov/pubs/sp/800/131/a/r2/final | March 2019 (Rev. 3 Draft Oct 2024) | 2026-12-08 | 128-bit transition & SHA-1/ECB/112-bit retirement paths |
| NIST SP 800-227 — *Recommendations for KEMs* | https://csrc.nist.gov/pubs/sp/800/227/final | Final NIST Publication | 2026-12-08 | Operationalizing ML-KEM & IND-CCA2 security |
| NIST IR 8547 — *Transition to PQC Standards* | https://csrc.nist.gov/pubs/ir/8547/final | Final Report | 2026-12-08 | Post-2030 deprecation; 2035 disallowance of classical asymmetric |
| IETF RFC 8446 — *TLS 1.3* | https://www.rfc-editor.org/info/rfc8446 | August 2018 | 2026-12-08 | Baseline transport protocol |
| IETF RFC 8996 — *Deprecating TLS 1.0 and 1.1* | https://www.rfc-editor.org/info/rfc8996 | March 2021 | 2026-12-08 | Mandatory TLS 1.0/1.1 deprecation |
| IETF RFC 9325 — *Recommendations for TLS/DTLS (BCP 195)* | https://www.rfc-editor.org/info/rfc9325 | November 2022 | 2026-12-08 | Best current practices for TLS 1.2/1.3 |
| IETF RFC 9954 — *Hybrid Key Exchange in TLS 1.3* | https://www.rfc-editor.org/info/rfc9954 | July 2026 | 2026-12-08 | PQ/T hybrid TLS 1.3 framework; check RFC Editor errata |
| IETF RFC 10024 — *PQ/T Hybrid Key Agreement for TLS 1.3* | https://www.rfc-editor.org/info/rfc10024 | August 2026 | 2026-12-08 | Registers `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` |
| IETF RFC 9106 — *Argon2* | https://www.rfc-editor.org/info/rfc9106 | September 2021 | 2026-12-08 | Argon2id password hashing specification |
| CycloneDX v1.6 Specification (CBOM) | http://cyclonedx.org/schema/bom-1.6.schema.json | 2024 (v1.7 subsequent) | 2026-12-08 | `cryptoProperties` schema |
| Agent Skills Open Standard | https://agentskills.io | Current Open Spec | 2026-12-08 | `SKILL.md` frontmatter and directory conventions |
