# Selection matrix

Pick the fix per usage site, not per repo. Two questions decide it:

1. **Is it confidentiality or authentication?** Key exchange and encryption are exposed today:
   ciphertext recorded now can be decrypted once a quantum computer exists ("harvest now,
   decrypt later"). Signatures can only be forged after that point, so short-lived ones can wait.
2. **Where does the cost land?** ML-KEM costs bytes, not CPU. ML-DSA and SLH-DSA cost a lot of
   bytes, and ML-DSA signing also costs more CPU. Choose the smallest change that closes the gap.

| Usage | Choice | Why | Overhead vs today |
|---|---|---|---|
| TLS 1.3 key exchange (servers, clients, proxies) | **X25519MLKEM768** hybrid, X25519 kept as a fallback. Usually done by removing a classical-only pin or upgrading the runtime | Urgent (harvest-now-decrypt-later). Default in current OpenSSL, Go, rustls, Node, JDK 27 | +1,184 B ClientHello, +1,088 B ServerHello; CPU about equal (table below) |
| TLS for CNSA 2.0 / national security systems | **SecP384r1MLKEM1024** | CNSA 2.0 requires ML-KEM-1024 | +1,568 B each way |
| TLS capped at 1.2 | Allow TLS 1.3 | Hybrid groups exist only in TLS 1.3 | none (1-RTT handshake) |
| SSH key exchange | **mlkem768x25519-sha256** (RFC 10042); sntrup761x25519-sha512 as fallback | Default since OpenSSH 10.0; 10.1 warns on classical KEX | about 2.3 KB once per connection |
| App-level public-key encryption (RSA-OAEP, ECIES, sealed boxes, key wrap) | **Hybrid KEM**: X25519 + ML-KEM-768 → HKDF → AES-256-GCM, using a vetted library combiner (HPKE-PQ / X-Wing are still drafts) or a cloud KMS envelope | Stored ciphertext is the prime harvest-now-decrypt-later target | +1,088 B ciphertext and 1,184 B public key per recipient |
| Outbound TLS to a provider (managed DB, SaaS API) | No code change; track the provider | Both ends must support hybrid | +1.1 KB each way once enabled |
| JWT / session tokens (minutes to hours) | Keep ES256/EdDSA. Use **HS256** where issuer = verifier. Plan **ML-DSA-44** (RFC 9964) once your JOSE library ships it | Can't be forged retroactively; ML-DSA-44 adds about 3.2 KB per token in base64 | 64 B → 2,420 B signature |
| Private PKI / mTLS certificates you control | **ML-DSA-44/65** certs (RFC 9881), or composite ML-DSA + ECDSA (RFC 10073) during the transition | NIST deprecates RSA/ECC after 2030 | about +5–7 KB per chain |
| Public web certificates | Keep ECDSA (report only) | No publicly trusted PQ certificates yet | — |
| Code, firmware and release signing; roots | **ML-DSA-65**, or **SLH-DSA** / LMS for firmware and roots | Verified for years; SLH-DSA relies only on hashes | SLH-DSA-128s: 7,856 B signature, 32 B public key |
| SSH user/host keys | Keep Ed25519. Use mldsa44-ed25519 only where every peer runs OpenSSH ≥ 10.6 | Hosted git services don't accept PQ keys yet | 64 B → about 2.5 KB |
| Cloud KMS asymmetric keys | New ML-DSA / ML-KEM key spec (AWS KMS, Google Cloud KMS), with dual-verify during rollover | The key never leaves KMS | ML-DSA-65: 3,309 B signature |
| WebRTC / DTLS | Report only | Browser DTLS has no ML-KEM yet | — |
| AES-128/256, ChaCha20, SHA-256+, HMAC, Argon2/bcrypt/scrypt | **No change** | Grover's speedup isn't practical against these; AES-256 only for CNSA 2.0 | none |
| MD5, SHA-1, DES/3DES, RC4, ECB, RSA < 2048, TLS ≤ 1.1, disabled cert verification | Classical fix (SHA-256, AES-GCM, Argon2id, verify peers) | Broken today, quantum or not | none |

## Measured cost (Apple M2 Pro, single core; pyca/cryptography 51 with OpenSSL 4.1.1, Go 1.24.3)

| Operation | µs | | Operation | µs |
|---|---|---|---|---|
| X25519 derive (OpenSSL) | 28.1 | | Ed25519 sign | 27.9 |
| ECDH P-256 derive | 40.5 | | ECDSA P-256 sign | 20.6 |
| ML-KEM-768 encaps (OpenSSL) | 14.4 | | RSA-2048 sign | 604.9 |
| ML-KEM-768 decaps (OpenSSL) | 20.8 | | ML-DSA-44 sign / verify | 207.5 / 46.7 |
| X25519 ECDH (Go) | 42.5 | | ML-DSA-65 sign / verify | 341.9 / 74.6 |
| ML-KEM-768 encaps / decaps (Go) | 49.3 / 53.7 | | ML-DSA-87 sign / verify | 402.1 / 119.7 |

pyca numbers include Python call overhead. Takeaway: ML-KEM costs about the same CPU as ECDH,
so the cost is bytes. ML-DSA signing costs 7–15× Ed25519 but is still faster than RSA-2048 signing.

## Sizes (FIPS 203/204/205)

| Algorithm | Public key | Ciphertext / signature |
|---|---|---|
| X25519 / Ed25519 | 32 | 32 / 64 |
| RSA-2048 | 256 (modulus) | 256 |
| ML-KEM-768 / -1024 | 1,184 / 1,568 | 1,088 / 1,568 |
| ML-DSA-44 / -65 / -87 | 1,312 / 1,952 / 2,592 | 2,420 / 3,309 / 4,627 |
| SLH-DSA-SHA2-128s / -128f | 32 | 7,856 / 17,088 |

## Standards status (checked 2026-12-03 against primary sources)

- FIPS 203 (ML-KEM), 204 (ML-DSA), 205 (SLH-DSA): final, August 2024 (csrc.nist.gov).
- FN-DSA (Falcon, planned FIPS 206) and HQC: not yet published as FIPS; NIST's FIPS list has neither.
- NIST IR 8547 (final, 2026-10-27): RSA and ECC deprecated after 2030 and disallowed after 2035.
- RFC 10024 (Aug 2026): hybrid ECDHE-MLKEM for TLS 1.3. RFC 10042 (Aug 2026): ML-KEM hybrid for SSH.
- RFC 9881 (Oct 2025): ML-DSA in X.509. RFC 10073 (Nov 2026): composite ML-DSA in X.509.
- RFC 9964 (May 2026): ML-DSA for JOSE and COSE.
- Still drafts: HPKE-PQ (draft-ietf-hpke-pq), X-Wing, ML-KEM in X.509, the OpenSSH mldsa44-ed25519 format.
