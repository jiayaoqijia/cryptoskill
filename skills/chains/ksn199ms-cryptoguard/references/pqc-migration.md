# Post-Quantum Cryptography Migration Reference

## 1. Prioritization Model (Data Lifetime & HNDL Exposure)

Apply **Mosca's Theorem**: if $X + Y > Z$ (where $X$ = data confidentiality shelf-life in years, $Y$ = migration duration in years, and $Z$ = estimated time until CRQC capability), the asset is **already at risk today** from Harvest-Now-Decrypt-Later (HNDL).

| Priority Tier | Asset Characteristics | Typical Systems | Recommended Migration Target |
|---|---|---|---|
| **Tier 1 (Immediate HNDL)** | Long-lived confidential data ($X \ge 5\text{–}10+$ yrs) + external/untrusted network transit | Public TLS/VPNs, cross-DC replication, encrypted backups, healthcare/financial/IP data | Enable TLS 1.3 PQ/T Hybrid KEX (`X25519MLKEM768` per RFC 10024); wrap archived keys with `ML-KEM-768`/`1024` hybrid |
| **Tier 2 (High-Value Roots & Supply Chain)** | Long-lived trust anchors ($> 5$ yrs), firmware/software signing, offline root CAs | Code-signing roots, HSM-backed root CAs, immutable bootloaders | Plan `ML-DSA-65`/`87` (FIPS 204), `SLH-DSA` (FIPS 205), or hardware-enforced `LMS`/`XMSS` (SP 800-208) |
| **Tier 3 (Medium / Short-Lived Auth)** | Ephemeral tokens/sessions (minutes to days), internal classical auth | OIDC/JWT signing, internal mTLS leaf certs (automated rotation) | Build crypto-agility; upgrade libraries to OpenSSL 3.5+/modern runtimes; migrate as ecosystem standards stabilize |
| **Tier 4 (Low / Symmetric Baseline)** | Symmetric ciphers and SHA-2/SHA-3 hashing | AES-128-GCM, SHA-256 | Standardize on AES-256-GCM / ChaCha20-Poly1305 and SHA-256/384/512 during normal refresh cycles |

## 2. Hybrid Cryptography Strategy

Use **PQ/T hybrid key exchange** (e.g., `X25519MLKEM768`) during transition because:
1. If classical ECDH fails due to quantum computing, `ML-KEM-768` protects confidentiality.
2. If an unforeseen mathematical flaw or side-channel bug affects `ML-KEM`, classical `X25519` preserves existing classical security.
3. Combine shared secrets strictly via standardized combiners (RFC 9954 / RFC 10024 / NIST SP 800-56C / SP 800-227) rather than ad-hoc XORing.

## 3. Cryptographic Agility Engineering

Design systems so cryptographic algorithms can be upgraded without re-architecting business logic:
- **Externalize algorithm selection:** Read TLS groups, KDFs, and cipher choices from validated configuration rather than hardcoding OIDs/primitives across services.
- **Avoid hardcoded fixed-size buffers:** Public keys (~1.2–2.6 KB), KEM ciphertexts (~1.1–1.6 KB), and signatures (~2.4–49 KB) break fixed 512-byte database columns, HTTP header limits, UDP/DTLS MTU sizes, and embedded ring buffers.
- **Version cryptographic envelopes:** Include an explicit `alg_id` / `key_version` header inside encrypted blobs and signed artifacts so decryption/verification supports clean key rotation and algorithm migration.
- **Maintain a live CBOM:** Track every library, dependency, protocol, and certificate across deployments so transitive classical dependencies are not forgotten.

## 4. Common Migration Dependencies and Bottlenecks

- **Terminating middleboxes & proxies:** Firewalls, WAFs, CDNs, and ingress controllers that inspect ClientHello extensions may drop large PQ ClientHello packets or fail TLS fragmentation (`ClientHello` > 1400 bytes). Test end-to-end across real network middleboxes.
- **HSM & KMS readiness:** Hardware Security Modules and cloud KMS providers require firmware/API updates for `ML-KEM` and `ML-DSA`. Do not plan production PKI cutovers before verifying HSM vendor FIPS validation and PKCS#11 support.
- **Runtime/SDK lag:** Even when OpenSSL 3.5+ supports ML-KEM natively, language wrappers (Python, Node, JVM, .NET) or legacy client devices may not expose hybrid groups until specific runtime versions.
