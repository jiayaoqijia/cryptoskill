# Cryptography Fundamentals

## 1. Security Strength and Bit Equivalence

Cryptographic strength measures computational effort (in base-2 operations) required for the best-known attack:

| Classical Security Strength | Symmetric Primitives | Hash Collision Resistance | RSA / FFDH Modulus | ECC Curve Size | NIST Post-Quantum Category |
|---|---|---|---|---|---|
| 112-bit *(Legacy / Retiring)* | 3TDEA (deprecated/disallowed) | SHA-224 *(legacy)* | 2048-bit | 224-bit | N/A (Shor-vulnerable) |
| **128-bit *(Current Minimum)*** | AES-128, ChaCha20 | SHA-256, SHA3-256 | 3072-bit | 256-bit (P-256, X25519) | Category 1 (AES-128 key search) |
| **192-bit** | AES-192 | SHA-384, SHA3-384 | 7680-bit | 384-bit (P-384) | Category 3 (AES-192 key search) |
| **256-bit** | AES-256 | SHA-512, SHA3-512 | 15360-bit | 521-bit (P-521) | Category 5 (AES-256 key search) |

*Sources: NIST SP 800-57 Part 1 Rev. 5 (May 2020) and Rev. 6 Initial Public Draft (Dec 2025); NIST SP 800-131A Rev. 2 (Mar 2019) and Rev. 3 Draft (Oct 2024).*

## 2. Core Engineering Principles

1. **Never roll your own cryptography:** Use vetted, actively maintained cryptographic libraries (`cryptography`, libsodium, BoringSSL/OpenSSL 3.x+, Go `crypto/*`, RustCrypto).
2. **Authenticated Encryption (AEAD) by default:** Confidentiality without integrity permits padding oracle and ciphertext-malleability attacks. Always prefer AEAD (`AES-GCM`, `ChaCha20-Poly1305`, `AES-GCM-SIV`) over unauthenticated modes (`ECB`, raw `CBC`, raw `CTR`).
3. **Cryptographically Secure Random Number Generation (CSPRNG):** Non-crypto PRNGs (`random` in Python, `Math.random()` in JS, `rand()` in C, `math/rand` in Go) MUST NEVER generate keys, nonces, salts, tokens, or session IDs.
4. **Nonce and IV uniqueness:** Reusing a nonce with the same key in `AES-GCM` or `ChaCha20-Poly1305` catastrophically breaks confidentiality and authentication key security.
5. **Key separation and KDFs:** Never pass raw Diffie-Hellman/KEM shared secrets or user passwords directly into block ciphers. Derive symmetric keys via HKDF (for high-entropy secrets) or memory-hard KDFs like Argon2id (for passwords).
6. **Constant-time operations:** Secret-dependent branches, table lookups, or non-constant-time HMAC/MAC comparisons (`==` instead of `hmac.compare_digest` / `crypto.timingSafeEqual`) introduce timing side channels.
7. **Forward Secrecy (PFS):** Ephemeral key exchange (`ECDHE`, `X25519`, or PQ/T hybrid KEMs) ensures compromise of a server's long-term identity key does not decrypt past recorded sessions (against classical attackers).

## 3. Quantum Threat Distinction

- **Shor's Algorithm:** Breaks integer factorization (`RSA`), finite-field discrete logarithm (`DH`, `DSA`), and elliptic-curve discrete logarithm (`ECDH`, `ECDSA`, `Ed25519`, `X25519`) in polynomial time on a Cryptographically Relevant Quantum Computer (CRQC).
- **Grover's Algorithm:** Provides at best a quadratic speedup against unstructured search, halving effective brute-force bit security of symmetric ciphers and preimage search (e.g., AES-128 falls to ~64 quantum bit security; AES-256 remains ~128-bit secure). Note that NIST Category 1 benchmarks against AES-128 exhaustive search under realistic quantum circuit depth limits (MAXDEPTH), making AES-256 the preferred long-term defense-in-depth symmetric key size.
