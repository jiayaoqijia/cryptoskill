# Algorithms, parameters, sizes and deadlines

## Contents
- What quantum computers break
- Recommended choices
- Parameter sets and sizes
- TLS and SSH identifiers
- What NOT to change
- Standards and deadlines
- Obsolete / pre-standard names to remove

## What quantum computers break

| Primitive | Quantum impact | Action |
|---|---|---|
| RSA (any size), DH, DSA, ECDH, ECDSA, EdDSA (Ed25519/Ed448), X25519/X448, ECIES | **Broken** by Shor's algorithm. Bigger keys don't help. | Replace or hybridize |
| AES-128 | Weakened in theory (Grover), still considered secure in practice; NIST does not deprecate it | AES-256 for new code, long-lived data, CNSA 2.0 |
| AES-192/256, ChaCha20 | Secure | Keep |
| SHA-256, SHA-384, SHA-512, SHA-3 | Secure (collision/preimage margins remain adequate) | Keep; prefer SHA-384+ for new designs |
| HMAC-SHA-256/384/512 | Secure | Keep |
| MD5, SHA-1, DES, 3DES, RC4 | Already broken classically | Remove from security uses |
| argon2id, scrypt, bcrypt, PBKDF2 (adequate iterations) | Fine | Keep |

"Harvest now, decrypt later" applies to **confidentiality** (key exchange, key transport, encryption to a public key). Signatures can only be forged once a quantum computer exists, so they don't leak recorded data, but long-lived signatures (roots, firmware, archives) must be migrated well before then.

## Recommended choices

| Use | Default | High assurance / CNSA 2.0 | Notes |
|---|---|---|---|
| TLS key exchange | `X25519MLKEM768` (hybrid) | `SecP384r1MLKEM1024` | Keep `X25519` fallback. ML-KEM carries the PQ security in either hybrid; choose the P-384 hybrid where NSA/CNSA guidance applies (the Dec 2026 advisory flags curves other than P-384/P-521) |
| SSH key exchange | `mlkem768x25519-sha256` | same | `sntrup761x25519-sha512` acceptable too |
| App-level KEM | ML-KEM-768 hybrid with X25519 (HPKE PQ hybrid, X-Wing, library hybrid) | ML-KEM-1024 (optionally + P-384) | Never ML-KEM-512 for new work |
| Signatures | ML-DSA-65 | ML-DSA-87 | Hedged (randomized) signing, the library default |
| Long-lived roots, firmware | SLH-DSA-SHA2-128s | SLH-DSA-SHA2-192s/256s, or LMS/XMSS in an HSM | Stateful LMS/XMSS only with hardware-managed state |
| Symmetric encryption | AES-256-GCM, ChaCha20-Poly1305 | AES-256-GCM | GCM-SIV / XChaCha20 for random-nonce-heavy uses |
| Hash | SHA-384 / SHA-512 / SHA3-256+ | SHA-384 / SHA-512 | SHA-256 acceptable where already used |
| MAC | HMAC-SHA-256 | HMAC-SHA-384 | |
| KDF | HKDF-SHA-256/384 | HKDF-SHA-384 | |
| Passwords | argon2id | argon2id / PBKDF2-HMAC-SHA-512 (FIPS) | Not a quantum issue |
| Randomness | OS CSPRNG (`crypto/rand`, `secrets`, `crypto.randomBytes`, `SecureRandom`, `RandomNumberGenerator`) | same | Never `Math.random`, `random`, `rand()` |

FN-DSA (Falcon, FIPS 206) is not final as of December 2026; don't adopt it yet. HQC was selected in 2025 as a backup KEM; no standard yet; don't adopt it yet.

## Parameter sets and sizes (bytes)

**ML-KEM (FIPS 203)**

| Set | Security category | Encapsulation (public) key | Decapsulation (private) key | Ciphertext | Shared secret |
|---|---|---|---|---|---|
| ML-KEM-512 | 1 | 800 | 1632 | 768 | 32 |
| ML-KEM-768 | 3 | 1184 | 2400 | 1088 | 32 |
| ML-KEM-1024 | 5 | 1568 | 3168 | 1568 | 32 |

Store ML-KEM private keys as the 64-byte seed `(d, z)` when the library allows it (Go `dk.Bytes()`, `raw-seed` in WebCrypto). It is smaller and avoids expanded-key format mismatches.

**ML-DSA (FIPS 204)**

| Set | Category | Public key | Private key (expanded) | Signature |
|---|---|---|---|---|
| ML-DSA-44 | 2 | 1312 | 2560 | 2420 |
| ML-DSA-65 | 3 | 1952 | 4032 | 3309 |
| ML-DSA-87 | 5 | 2592 | 4896 | 4627 |

Private keys can also be stored as a 32-byte seed. ML-DSA supports a context string (up to 255 bytes); use one per purpose (e.g. `"myapp/license/v1"`) to prevent cross-protocol signature reuse, and keep it fixed forever for that purpose.

**SLH-DSA (FIPS 205)** — public key 32/48/64 bytes; signatures:

| Set | Signature | Notes |
|---|---|---|
| SLH-DSA-SHA2-128s / SHAKE-128s | 7,856 | small, slow signing |
| SLH-DSA-SHA2-128f / SHAKE-128f | 17,088 | fast signing, large |
| SLH-DSA-SHA2-192s | 16,224 | |
| SLH-DSA-SHA2-256s | 29,792 | |

**Comparison:** Ed25519 signature 64, public key 32. ECDSA P-256 signature ~72, public key 65. RSA-2048 signature 256. X25519 share 32. Expect 10–100x growth in signatures and public keys.

**Hybrid TLS key shares:** `X25519MLKEM768` client share 1,216 bytes, server share 1,120 bytes. The ClientHello grows past one typical packet; some old middleboxes and badly written servers fail on that (see `testing.md`).

## TLS and SSH identifiers

| Name | Codepoint / name | Spec |
|---|---|---|
| X25519MLKEM768 | TLS group `0x11EC` | RFC 10024 (ECDHE-MLKEM hybrids) |
| SecP256r1MLKEM768 | `0x11EB` | same |
| SecP384r1MLKEM1024 | `0x11ED` | same |
| X25519Kyber768Draft00 | `0x6399` | **obsolete pre-standard Kyber; remove** |
| mlkem768x25519-sha256 | SSH KEX | OpenSSH 9.9+, default since 10.0 |
| sntrup761x25519-sha512 (also `@openssh.com`) | SSH KEX | OpenSSH 8.5+, default 9.0–9.9 |

| ssh-mldsa44-ed25519 | SSH signature / key type | OpenSSH 10.4 (experimental, `@openssh.com` suffix), enabled in 10.6 without the suffix |

OpenSSH 10.1+ warns when a connection uses a non-PQ key exchange (`WarnWeakCrypto`); 10.6 also logs it server-side.

## What NOT to change

These look like "crypto to migrate" but changing them adds risk without quantum benefit:

- **Password hashing** (argon2id, scrypt, bcrypt, PBKDF2). Never replace with a plain hash.
- **SHA-256 inside fixed protocols:** git object IDs, AWS SigV4, OAuth PKCE `S256`, Stripe/GitHub/Slack webhook HMACs, TLS cipher suites, Subresource Integrity, Docker digests, package lockfile integrity hashes, blockchain formats. The other side expects SHA-256.
- **Non-security hashes:** cache keys, ETags, content dedup, sharding, checksums for corruption detection. MD5/SHA-1 here is not a vulnerability. Note it; don't break it (a cache key change can invalidate a production cache or change URLs).
- **HMAC-SHA-256 / HS256 JWTs.** Symmetric; already quantum-resistant if the key is ≥ 256 bits.
- **Third-party protocols you don't control** (a payment provider's RSA-signed callbacks, a partner's SFTP keys). Document; don't change unilaterally.
- **Public WebPKI certificates.** No PQ certs from public CAs for browsers yet. Keep RSA/ECDSA; `TODO(pqc)`.
- **Test vectors and fixtures** that intentionally use classical algorithms to test legacy paths.

## Standards and deadlines

- **FIPS 203** (ML-KEM), **FIPS 204** (ML-DSA), **FIPS 205** (SLH-DSA): final, August 2024. **FIPS 206** (FN-DSA/Falcon): draft. **SP 800-227**: KEM guidance.
- **NIST IR 8547** (final, October 2026): quantum-vulnerable public-key algorithms at 112-bit strength (RSA-2048, P-256 and similar) are **deprecated after 2030**; all quantum-vulnerable public-key algorithms are **disallowed after 2035**.
- **NSA CNSA 2.0** (US national security systems): ML-KEM-1024, ML-DSA-87, LMS/XMSS for firmware, AES-256, SHA-384/512. Support and prefer CNSA 2.0 algorithms now; exclusive use is required between 2030 and 2033 depending on the product category (software/firmware signing and networking equipment earliest), and across national security systems by 2035. Check the current NSA CNSA 2.0 FAQ for the per-category table.
- **NSA advisory PP-26-4956, "Immediate Actions to Push Toward Post-Quantum" (2 Dec 2026):** six actions in order: inventory (flag RSA, DH, and elliptic curves other than P-384/P-521 for ECDH/ECDSA/EdDSA across TLS, IPsec, SSH, PKI, code signing, Wi-Fi, identity); TLS 1.3 with hybrid PQ key exchange (RFC 10024 accepted); PQ CAs and roots of trust; reissue certificates and re-sign software/firmware; apply vendor PQ updates; triage and isolate what can't be upgraded. Classical roots: RSA-3072+ or P-384. No new deadline. Issued alongside an ONCD/NSA/CISA joint statement (no immediate, widespread threat) and an industry statement backing NIST PQC adoption "as soon as possible". Read the advisory itself for exact wording.
- **EU coordinated roadmap (2025):** start transition by end of 2026, high-risk use cases by 2030, as much as feasible by 2035.
- **JOSE/COSE:** RFC 9964 registers `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` and key type `AKP`. Composite JOSE signatures: draft.
- **X.509:** ML-KEM and ML-DSA in X.509 have published IETF specs (LAMPS). Composite ML-DSA: draft; formats changed between drafts and are not interoperable across them.

## Obsolete / pre-standard names to remove

`Kyber`, `Kyber512/768/1024`, `X25519Kyber768Draft00`, `Dilithium2/3/5`, `SPHINCS+` (`sphincs`), `Falcon` (pre-FIPS 206). Pre-standard Kyber/Dilithium are **not interoperable** with final ML-KEM/ML-DSA (different encodings and domain separation). Replace with the FIPS names. Data signed or encrypted with draft versions needs a dual-read period and re-encryption/re-signing.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
