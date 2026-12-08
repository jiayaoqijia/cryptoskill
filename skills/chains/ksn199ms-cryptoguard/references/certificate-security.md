# X.509 Certificate and PKI Security Reference

## 1. Authoritative Standards

- **IETF RFC 5280** — *Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile*
- **IETF RFC 6960** — *X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP)*
- **CA/Browser Forum Baseline Requirements** — Governing public WebPKI certificate validity lifetimes, SAN requirements, key sizes, and signature algorithms.
- **NIST SP 800-57 Part 1 Rev. 5 / Rev. 6 Draft** — Key lifetimes and cryptographic strength recommendations.

## 2. Core Certificate Audit Checklist

1. **Chain completeness & trust anchor:** Verify the server sends leaf + intermediate CA certificates without missing intermediates and without shipping unnecessary self-signed root certificates in the TLS handshake chain.
2. **Validity & expiration:** Check `notBefore` and `notAfter`, flag expired or near-expiry certificates (< 30 days), and verify automated renewal (ACME / cert-manager) exists—especially as WebPKI maximum certificate lifetimes shorten toward 47-day industry schedules.
3. **Signature algorithm:** Require `SHA-256`, `SHA-384`, or `SHA-512` (`sha256WithRSAEncryption`, `ecdsa-with-SHA256`, `Ed25519`) across leaf and intermediate CAs. Flag `SHA-1` or `MD5` in any non-root signature (root CA self-signatures rely on trust-store pinning rather than collision resistance, though modern roots use SHA-256+).
4. **Subject key strength:** Minimum RSA 2048 bits (3072+ for long-term/post-2030 targets) or ECDSA P-256 / P-384 / Ed25519. Flag RSA < 2048 bits or weak/unrecognized curves.
5. **Extensions & Constraints:**
   - **SAN (`subjectAltName`):** Must match requested hostnames/wildcards; `CN` alone is deprecated in modern TLS clients.
   - **Basic Constraints:** `CA:TRUE` strictly restricted to CA certificates; `CA:FALSE` on leaf certs.
   - **Key Usage & Extended Key Usage (`EKU`):** Leaf TLS server certs need `digitalSignature` (and `keyEncipherment` only if static RSA) + `serverAuth` EKU; avoid dual-purpose `serverAuth` + `codeSigning` or over-broad privileges.
6. **Hostname & chain verification in code:** Confirm applications validate full path, expiry, trust anchor, and hostname (RFC 6125 / RFC 9525) rather than bypassing verification during development and leaking into production.
7. **Revocation strategy:** Check CRL distribution points, OCSP responder availability, OCSP stapling (`status_request`), or short-lived automated certificates. Note that many browsers rely on CRLite/CRLSets rather than live OCSP fetches.

## 3. Post-Quantum PKI & Certificate Readiness

- **Current reality:** While **RFC 9954** and **RFC 10024** bring `ML-KEM` hybrid key exchange to TLS 1.3 today, **WebPKI public-trust TLS certificates still predominantly use classical RSA/ECDSA signatures** because browser/root-program adoption of `ML-DSA` / `SLH-DSA` certificates and composite/PQ certificate profiles is on a longer migration path.
- **Size impact:** An `ML-DSA-65` public key (1,952 B) and signature (3,309 B) multiply X.509 certificate chain sizes by 5x–15x compared to ECDSA P-256, impacting TLS handshake flight sizes, TCP initial congestion windows, and constrained IoT/embedded verifiers.
- **Private PKI readiness:** Organizations operating internal/service-mesh/mTLS CAs should inventory CA hierarchy agility, HSM firmware/PKCS#11 `ML-DSA` support, and certificate automation (`cert-manager`, Vault, EJBCA, OpenSSL 3.5+) before migrating internal PKI.
