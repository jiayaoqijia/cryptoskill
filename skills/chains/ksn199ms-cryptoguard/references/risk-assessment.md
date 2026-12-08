# Security Assessment and Risk Scoring Framework

## 1. Explainable Multi-Dimensional Model

Do not collapse cryptographic risk into an opaque single number or fabricate CVSS scores. Every finding is evaluated across **five distinct axes**:

1. **Technical Severity (`severity`):**
   - `critical`: Directly exploitable cryptographic failure exposing active keys, plaintext, or auth bypass (e.g., hardcoded production private key in public repo, `verify=False` on payment gateway, ECB/broken auth on sensitive external traffic, nonce reuse on AES-GCM).
   - `high`: Significant weakness, deprecated TLS 1.0/1.1 in active exposure, weak password hashing (unsalted MD5/SHA-1), RSA < 2048 bits, static RSA key exchange, or broken padding (`RSA-PKCS1-v1_5` decryption).
   - `medium`: Suboptimal configuration or defense-in-depth gap without direct trivial exploit (e.g., TLS 1.2 CBC cipher enabled alongside AEAD, PBKDF2 below recommended iterations, SHA-1 in non-PKI internal integrity check).
   - `low`: Minor hardening gap, legacy dependency metadata, or low-impact informational weakness.
   - `informational`: Verified modern baseline or contextual observation (e.g., classical asymmetric algorithm inventory item with short data life).
   - `needs_investigation`: Pattern detected statically whose true exposure depends on unverified runtime behavior, input reachability, or data sensitivity.

2. **Business Priority (`business_priority`):**
   - `p0_immediate` — Immediate containment/fix required (active key compromise, external auth bypass, exposed PII/financial payload).
   - `p1_urgent` — Scheduled urgent sprint fix (TLS 1.0/1.1, weak password KDF, high HNDL public endpoints).
   - `p2_planned` — Planned engineering remediation (TLS 1.2 CBC cleanup, PQC signature roadmap, crypto-agility refactoring).
   - `p3_monitor` — Track and upgrade during normal dependency/platform maintenance.
   - `informational` — Baseline tracking only.

3. **Quantum Exposure (`quantum_exposure`):**
   - `high_hndl` — Classical key establishment (`RSA`, `ECDH`, `X25519`) protecting long-lived confidential data exposed to Harvest-Now-Decrypt-Later.
   - `medium_signature_migration` — Classical digital signatures (`RSA`, `ECDSA`, `Ed25519`) needing migration planning before CRQC arrival (especially long-lived roots/firmware).
   - `low_symmetric_halving` — 128-bit symmetric encryption where 256-bit increases quantum brute-force margin.
   - `none` — Already PQC-aligned (`ML-KEM`, `ML-DSA`, `SLH-DSA`, `AES-256`, `SHA-384`/`512`) or non-quantum factor.
   - `unknown` — Data lifetime or algorithm parameters not yet determined.

4. **Detection Confidence (`confidence`):**
   - `high` — Unambiguous syntax, runtime handshake evidence, or verified key/parameter configuration.
   - `medium` — Static pattern strongly indicates usage, but control flow/reachability or effective OS overrides remain unconfirmed.
   - `low` — Heuristic string match or partial indicator; must default to `needs_investigation` unless manually verified.

5. **Remediation Complexity (`remediation_complexity`):**
   - `low` — Localized config toggle or drop-in library/parameter update (e.g., `hashlib.md5` -> `sha256` on internal token, enabling `X25519MLKEM768` in TLS 1.3 server config).
   - `medium` — Requires backward-compatible migration logic (e.g., dual-mode password rehashing on login, envelope key versioning).
   - `high` — Coordinated client/server/protocol rollout or HSM/dependency upgrade.
   - `architectural` — Broad crypto-agility redesign, PKI re-anchoring, or cross-organization protocol migration.

## 2. CVSS Usage Policy

- **Never invent or estimate CVSS scores** for generic code-quality findings or theoretical cryptographic weaknesses.
- **Only include `cvss`** when a finding corresponds to a published CVE or well-scoped vulnerability with a fully justified, evidenced CVSS vector string and version.

## 3. Verified vs. Suspected Separation

Every risk register and report MUST preserve `verification_status`:
- `verified`: Confirmed by live handshake, unit test reproduction, or unambiguous code execution path.
- `suspected` / `needs_investigation`: Static/heuristic match awaiting contextual confirmation.
- Never promote a `suspected` pattern to a `verified_vulnerability` without confirmed reachability and parameter proof.
