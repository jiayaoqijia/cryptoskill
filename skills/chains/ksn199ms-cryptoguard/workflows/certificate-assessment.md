# Workflow: Certificate and PKI Security Assessment (Module 3)

**Load references:** [references/certificate-security.md](../references/certificate-security.md), [references/privacy-and-data-handling.md](../references/privacy-and-data-handling.md).

## 1. Safety Boundary
- Inspect **public certificates only** (`.crt`, `.cer`, `.pem` public certs, or authorized TLS handshake peer chains).
- **Never** dump, copy, or display `.key`, `.p12`, `.pfx`, or private key blocks.

## 2. Evaluation Checklist
For each certificate chain (local file or authorized endpoint via `openssl s_client -showcerts`):
1. **Chain integrity:** Verify leaf -> intermediate(s) -> trusted root resolution (`openssl verify -CAfile ...`).
2. **Validity window:** Check `notBefore`/`notAfter`, expired certificates, certs expiring within 30 days, and renewal automation.
3. **Signature algorithms:** Confirm `SHA-256`/`384`/`512` or `Ed25519`; flag `SHA-1` or `MD5` in leaf/intermediate certs.
4. **Public key parameters:** Confirm RSA `>= 2048` bits (prefer `3072+`), ECDSA `P-256`/`P-384`, or Ed25519.
5. **Extensions:** Verify `subjectAltName` matches target domains, `Basic Constraints` (`CA:FALSE` on leaf), `Key Usage`, and `Extended Key Usage`.
6. **Revocation:** Check CRL Distribution Points, OCSP AIA URLs, and OCSP stapling status.
7. **Application validation:** Cross-check client code in [source-code-audit.md](source-code-audit.md) to verify chain + hostname verification are enforced.
8. **PQC PKI readiness:** Record classical signature dependency, CA vendor agility, and size implications (`ML-DSA-65`/`87`) for future PKI migration.

## 3. Output
Record certificates in the canonical inventory (`cryptographic_purpose: "certificate"`) and generate findings for expired, weak-signed, mis-scoped, or improperly validated certificates.
