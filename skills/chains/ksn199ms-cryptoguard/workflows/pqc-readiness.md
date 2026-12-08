# Workflow: Post-Quantum Cryptography Readiness (Module 4)

**Load references:** [references/post-quantum-cryptography.md](../references/post-quantum-cryptography.md), [references/pqc-migration.md](../references/pqc-migration.md), [references/algorithm-reference.md](../references/algorithm-reference.md).

## 1. Verify Current Standards & Errata First
Reference authoritative baselines (checking CSRC errata and RFC Editor updates when finalizing compliance decisions):
- **NIST FIPS 203** (`ML-KEM`), **FIPS 204** (`ML-DSA`), **FIPS 205** (`SLH-DSA`)
- **NIST SP 800-227** (KEM engineering guidelines) and **NIST IR 8547** (post-2030 deprecation / 2035 disallowance)
- **IETF RFC 9954** & **RFC 10024** (`X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`)

## 2. Six-Domain Assessment Procedure
Evaluate every system across all six independent domains:
1. **Quantum-vulnerable key establishment (HNDL priority):** Identify `RSA` key transport, `ECDHE`, `X25519`, `FFDH` protecting confidential transit or wrapped long-lived keys.
2. **Digital signatures:** Inventory `ECDSA`, `Ed25519`, `RSA-PSS`/`PKCS1-v1_5` in TLS certs, code signing, firmware, and tokens. Separate root/code-signing longevity from short-lived session auth.
3. **Symmetric encryption:** Check `AES-128` vs `AES-256` and `ChaCha20-Poly1305` (Grover margin check).
4. **Hashing:** Verify `>= 256`-bit digests (`SHA-256`, `SHA-384`, `SHA-512`, `SHA-3`).
5. **Certificates & PKI:** Assess CA hierarchy agility, HSM support, and handshake/payload size budgets for larger PQC certs.
6. **Actual PQC library/protocol support:** Check exact versions (e.g., `OpenSSL >= 3.5.0`, Go `1.24+`, ingress/CDN support) rather than assuming readiness.

## 3. Data Sensitivity & HNDL Exposure Scoring
For each discovered asset, combine:
- Data classification (PII, health, financial, IP, ephemeral telemetry)
- Required confidentiality shelf-life ($X$ years) + estimated migration time ($Y$ years)
- Assign `quantum_exposure` (`high_hndl`, `medium_signature_migration`, `low_symmetric_halving`, `none`)

## 4. Report Generation & Non-Overclaiming Check
Produce a structured PQC Readiness Report containing:
- Asset inventory & quantum exposure matrix
- Target architecture (`X25519MLKEM768` hybrid TLS 1.3 first, followed by crypto-agile `ML-DSA`/`SLH-DSA` migration)
- Compatibility dependencies (proxies, middleboxes, HSMs, legacy clients)
- Phased roadmap aligned with NIST IR 8547 milestones
- Explicit residual risks — **never declare the system "quantum safe" from partial TLS hybrid adoption.**
