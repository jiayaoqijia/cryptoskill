# Cryptographic Algorithm Intelligence Reference

> **Contextual Assessment Rule:** Never automatically classify every occurrence of RSA, ECC, SHA-1, or MD5 as an exploitable vulnerability. Always inspect **purpose, parameterization, protocol context, implementation correctness, and standards status**, distinguishing **deprecation**, **weakness**, **misuse**, and **future quantum exposure**.

---

## 1. Symmetric Cryptography

### 1.1 AES (Block Cipher — CBC, CTR, ECB, GCM, CCM)
1. **Purpose:** Symmetric block encryption (128-bit block size) using 128-, 192-, or 256-bit keys.
2. **Security characteristics:** AES permutation remains unbroken against practical classical attacks; security depends entirely on mode of operation, IV/nonce handling, and authentication.
3. **Supported parameters:** Key sizes 128, 192, 256 bits. Modes: `GCM`, `CCM`, `GCM-SIV` (AEAD); `CBC`/`CTR` (unauthenticated; require Encrypt-then-MAC); `ECB` (deterministic, insecure for multi-block data).
4. **Relevant standards:** NIST FIPS 197 (Update May 2023), NIST SP 800-38A (CBC/CTR/ECB), NIST SP 800-38D (GCM).
5. **Known limitations:** 128-bit block size creates birthday-bound collisions after ~$2^{64}$ blocks; ECB leaks plaintext structure; CBC with unauthenticated PKCS#7 padding invites padding-oracle attacks.
6. **Suitable usage:** AES-256 or AES-128 inside AEAD modes (`AES-GCM`, `AES-CCM`) or disk encryption (`XTS-AES` per SP 800-38E).
7. **Unsuitable usage:** `AES-ECB` for any confidential structured data or keys > 1 block; unauthenticated `AES-CBC` or `AES-CTR` over untrusted networks; static IVs.
8. **Migration considerations:** Migrate `AES-ECB` and unauthenticated `AES-CBC` to `AES-256-GCM` or `ChaCha20-Poly1305` (or `AES-GCM-SIV` where nonce-misuse resistance is needed). Prefer 256-bit keys for long-lived confidentiality.
9. **Verification requirements:** Verify key size (`>= 128`, prefer `256`), AEAD mode, unique 96-bit nonce per encryption, and tag length (128-bit).

### 1.2 AES-GCM
1. **Purpose:** Authenticated Encryption with Associated Data (AEAD) providing confidentiality, integrity, and authenticity.
2. **Security characteristics:** 128-bit or 256-bit key strength when nonces never repeat under the same key; hardware-accelerated on modern x86-64 (AES-NI/PCLMULQDQ) and ARMv8 crypto extensions.
3. **Supported parameters:** 128/192/256-bit keys; standard 96-bit (12-byte) nonce; 128-bit (16-byte) authentication tag.
4. **Relevant standards:** NIST SP 800-38D (Nov 2007); RFC 5116; TLS 1.3 (RFC 8446).
5. **Known limitations:** Catastrophic nonce-reuse failure (exposes plaintext XOR and GHASH authentication key $H$); random 96-bit nonces under a single key hit the $2^{-32}$ collision boundary around $2^{32}$ messages (SP 800-38D §8.3).
6. **Suitable usage:** TLS 1.3 record encryption, envelope encryption, API payload protection with deterministic/counter nonces or bounded key rotation.
7. **Unsuitable usage:** Environments with random nonces over $>2^{32}$ messages per key, truncated tags (<96 bits without narrow justification), or stateless nonce reuse.
8. **Migration considerations:** Enforce strict key rotation / HKDF per-message subkeys or adopt `AES-GCM-SIV` (RFC 8452) or `XChaCha20-Poly1305` when nonce uniqueness cannot be guaranteed.
9. **Verification requirements:** Inspect nonce generation strategy (monotonic counter or per-message derived key vs random), tag length, and Associated Authenticated Data (AAD) binding.

### 1.3 ChaCha20-Poly1305
1. **Purpose:** High-speed software AEAD cipher pairing the ChaCha20 stream cipher with the Poly1305 authenticator.
2. **Security characteristics:** 256-bit key security, constant-time in pure software (resistant to cache-timing attacks on CPUs lacking AES hardware acceleration).
3. **Supported parameters:** 256-bit key; 96-bit nonce (IETF RFC 8439 variant) or 192-bit nonce (`XChaCha20-Poly1305` draft/libsodium); 128-bit Poly1305 tag.
4. **Relevant standards:** IETF RFC 8439 (June 2018); RFC 8446 (TLS 1.3).
5. **Known limitations:** Like AES-GCM, nonce reuse under a single key breaks both confidentiality and Poly1305 forgery resistance. Standard 96-bit nonce shares the $2^{32}$ random-nonce limit.
6. **Suitable usage:** Mobile/embedded/ARM devices without AES hardware acceleration, TLS 1.3 (`TLS_CHACHA20_POLY1305_SHA256`), WireGuard/SSH/messaging.
7. **Unsuitable usage:** Reusing nonces across messages; using legacy 64-bit nonce DJB ChaCha20 where large message counts occur without rekeying.
8. **Migration considerations:** Use `XChaCha20-Poly1305` (192-bit nonce) when generating random nonces without shared counter state.
9. **Verification requirements:** Confirm 256-bit key, unique nonce per `(key, message)`, and full 16-byte tag verification.

### 1.4 AES-GCM-SIV and Legacy Symmetric Ciphers (3DES, RC4, Blowfish, DES)
1. **Purpose:** `AES-GCM-SIV` (RFC 8452) provides nonce-misuse-resistant AEAD; `DES`, `3DES`, `RC4`, and `Blowfish` are legacy ciphers retained only for historical compatibility analysis.
2. **Security characteristics:** `AES-GCM-SIV` degrades gracefully on nonce reuse (revealing only message equality). `DES` (56-bit) is trivially brute-forced; `3DES` (Sweet32 64-bit block collision) and `RC4` (biases) are broken/disallowed.
3. **Supported parameters:** `AES-GCM-SIV`: 128/256-bit key, 96-bit nonce. `DES`/`3DES`/`RC4`: disallowed for new use.
4. **Relevant standards:** RFC 8452 (AES-GCM-SIV); NIST SP 800-131A Rev. 2/3 (3DES disallowed after Dec 31, 2023); RFC 7465 (Prohibiting RC4).
5. **Known limitations:** `AES-GCM-SIV` requires two passes over plaintext (not streaming). Legacy 64-bit block ciphers leak data via Sweet32.
6. **Suitable usage:** `AES-GCM-SIV` for stateless systems encrypting with potentially colliding nonces.
7. **Unsuitable usage:** Any use of `DES`, `3DES`, or `RC4` in active transport, authentication, or data-at-rest protection.
8. **Migration considerations:** Replace `DES`/`3DES`/`RC4`/`Blowfish` immediately with `AES-256-GCM` or `ChaCha20-Poly1305`.
9. **Verification requirements:** Confirm legacy ciphers are disabled in server cipher suites and absent from source encryption paths.

---

## 2. Asymmetric Cryptography (Classical — Quantum Vulnerable via Shor's Algorithm)

### 2.1 RSA (Encryption/KEM & Digital Signatures)
1. **Purpose:** Classical public-key encryption/key transport (`RSA-OAEP`) and digital signatures (`RSA-PSS`, `RSASSA-PKCS1-v1_5`).
2. **Security characteristics:** Classical security ~112 bits at 2048-bit modulus, ~128 bits at 3072-bit. Completely broken by Shor's algorithm on a CRQC.
3. **Supported parameters:** Minimum 2048-bit modulus classically today; 3072-bit+ for 128-bit classical security (NIST IR 8547 / SP 800-131A Rev. 3 Draft target post-2030). Padding: `OAEP` (SHA-256+) for encryption, `PSS` (preferred) or `PKCS1-v1_5` (signatures only).
4. **Relevant standards:** RFC 8017 (PKCS #1 v2.2); NIST FIPS 186-5 (Feb 2023); NIST SP 800-56B Rev. 2.
5. **Known limitations:** `RSA-PKCS1-v1_5` **encryption** is vulnerable to Bleichenbacher adaptive chosen-ciphertext padding-oracle attacks (ROBOT). Static RSA key exchange in TLS lacks forward secrecy. Large keys are slower than ECC. Quantum-vulnerable.
6. **Suitable usage:** Legacy interoperability signatures (2048–4096 bits with `RSA-PSS` or validated PKCS#1 v1.5 signatures) and short-lived authentication where PQC migration is tracked.
7. **Unsuitable usage:** RSA < 2048 bits; `PKCS1-v1_5` **decryption/encryption**; raw/unpadded textbook RSA; static RSA key exchange in TLS; long-term confidential key transport exposed to HNDL.
8. **Migration considerations:** Eliminate `RSA-PKCS1-v1_5` encryption and `< 2048`-bit keys immediately; migrate TLS key exchange away from static RSA to ECDHE + hybrid `ML-KEM`; plan signature migration to `ML-DSA` / `SLH-DSA`.
9. **Verification requirements:** Check modulus >= 2048 (prefer 3072+), verify padding (`OAEP` vs `PSS` vs forbidden `PKCS1-v1_5` decryption), and separate encryption/HNDL exposure from signature usage.

### 2.2 ECC Overview, ECDH, and ECDSA (NIST P-256 / P-384 / P-521)
1. **Purpose:** Elliptic Curve Diffie-Hellman (`ECDH`/`ECDHE`) for key agreement and `ECDSA` for digital signatures.
2. **Security characteristics:** Classical security equals roughly half the curve bit size (`P-256` = 128-bit, `P-384` = 192-bit, `P-521` = 256-bit). Vulnerable to Shor's algorithm on a CRQC.
3. **Supported parameters:** Standardized NIST curves `P-256` (`secp256r1`), `P-384` (`secp384r1`), `P-521` (`secp521r1`); also `secp256k1` in blockchain ecosystems.
4. **Relevant standards:** NIST FIPS 186-5 (ECDSA, Feb 2023); NIST SP 800-56A Rev. 3 (ECDH); SEC 2.
5. **Known limitations:** ECDSA nonces (`k`) MUST be unique and unpredictable—nonce reuse or bias leaks the private key (mitigated via deterministic RFC 6979). Static ECDH without ephemeral keys lacks forward secrecy; NIST curves require point-on-curve validation against invalid-curve attacks.
6. **Suitable usage:** Ephemeral `ECDHE` (paired with `ML-KEM` in hybrid TLS 1.3) and `ECDSA` with `P-256`/`P-384` and strong/deterministic nonces during PQC transition.
7. **Unsuitable usage:** Curves < 224 bits (e.g., `secp192r1`), weak random `k` in ECDSA, missing point validation in custom implementations, or un-hybridized ECDH protecting long-lived secrets against HNDL.
8. **Migration considerations:** Pair `P-256`/`P-384` ECDHE with `ML-KEM` (`SecP256r1MLKEM768` / `SecP384r1MLKEM1024` per RFC 10024 where compliance mandates NIST curves) and plan signature migration to `ML-DSA`.
9. **Verification requirements:** Confirm curve >= 256 bits, ephemeral key generation for key exchange, RFC 6979 or CSPRNG for ECDSA nonces, and HKDF over raw ECDH shared secret.

### 2.3 X25519 and Ed25519
1. **Purpose:** Modern Curve25519-based key agreement (`X25519`) and Edwards-curve digital signatures (`Ed25519`).
2. **Security characteristics:** ~128-bit classical security with cleaner constant-time implementation ergonomics, deterministic signatures (Ed25519), and immunity to many invalid-curve footguns. Vulnerable to Shor's algorithm on a CRQC.
3. **Supported parameters:** `X25519` (32-byte keys), `Ed25519` (32-byte public key, 64-byte signature); `X448`/`Ed448` for ~224-bit classical strength.
4. **Relevant standards:** IETF RFC 7748 (X25519/X448); IETF RFC 8032 (EdDSA/Ed25519); NIST FIPS 186-5 (adopted Ed25519/Ed448).
5. **Known limitations:** Subtle validation edge cases (cofactor/small-order elements, Ed25519 signature malleability `S >= L` or ZIP-215 semantics) if libraries diverge. Quantum-vulnerable via Shor's algorithm.
6. **Suitable usage:** Modern classical authentication, SSH keys, code signing during transition, and classical component of `X25519MLKEM768` hybrid TLS 1.3.
7. **Unsuitable usage:** Standalone `X25519` protecting decades-long confidential data against HNDL; relying on non-standard signature malleability assumptions.
8. **Migration considerations:** Upgrade `X25519` key exchange to `X25519MLKEM768` (RFC 10024); plan `Ed25519` signature migration to `ML-DSA` or composite/hybrid profiles as standards mature.
9. **Verification requirements:** Verify library handles small-subgroup/canonical encoding checks and derives symmetric keys from `X25519` output via HKDF rather than using raw shared secrets.

---

## 3. Cryptographic Hashing

### 3.1 SHA-256, SHA-384, SHA-512, and SHA-3 (SHA3-256 / SHA3-512)
1. **Purpose:** Collision-resistant and preimage-resistant cryptographic digests, HMAC, digital signature hashing, and KDF building blocks.
2. **Security characteristics:** 128-bit (`SHA-256`, `SHA3-256`), 192-bit (`SHA-384`, `SHA3-384`), and 256-bit (`SHA-512`, `SHA3-512`) classical collision resistance. Quantum collision attacks are constrained compared to naive Grover expectations; NIST IR 8547 / SP 800-57 treat SHA-256/SHA-384/SHA-512/SHA-3 as PQC-resilient, recommending `>= 256`-bit output (often SHA-384/SHA-512 for higher margins).
3. **Supported parameters:** Output sizes 256, 384, 512 bits; SHA-2 (`SHA-512/256` avoids length-extension attacks) and SHA-3 (sponge construction, naturally immune to length-extension).
4. **Relevant standards:** NIST FIPS 180-4 (Aug 2015); NIST FIPS 202 (SHA-3, Aug 2015).
5. **Known limitations:** Merkle-Damgard `SHA-256` and `SHA-512` allow length-extension attacks if misused directly as `H(key || msg)` instead of `HMAC`. Fast hashes are **not** suitable directly for password storage.
6. **Suitable usage:** Integrity verification, `HMAC-SHA256`/`HMAC-SHA512`, HKDF, digital signatures, and Merkle structures.
7. **Unsuitable usage:** Bare `SHA-256(password)` or `SHA-256(key + message)` for MAC/authentication.
8. **Migration considerations:** Prefer `SHA-256` or `SHA-384`/`SHA-512` (or `SHA-3`) for long-term post-quantum alignment; keep `HMAC` or `KMAC` for message authentication.
9. **Verification requirements:** Check that raw digests are not used for passwords or custom keyed MAC constructions.

### 3.2 SHA-1
1. **Purpose:** Legacy 160-bit cryptographic hash function.
2. **Security characteristics:** Collision resistance is **practically broken** (SHAttered 2017; chosen-prefix collisions demonstrated in 2020 at ~$45k cost). Preimage resistance has not been broken practically, and HMAC-SHA1 has not been broken via collisions, though legacy deprecation applies.
3. **Supported parameters:** 160-bit digest.
4. **Relevant standards:** NIST FIPS 180-4; NIST SP 800-131A Rev. 2/3 Draft (disallowed for digital signatures; scheduled full retirement).
5. **Known limitations:** Practical collision and chosen-prefix collision attacks make SHA-1 unsafe for certificates, software signing, Git object integrity, or collision-sensitive checks.
6. **Suitable usage:** Legacy interoperability only when strictly non-security-critical (e.g., non-adversarial cache keys) or legacy `HMAC-SHA1` / `PBKDF2-HMAC-SHA1` while an upgrade path is scheduled (context-dependent, NOT an instant RCE/decrypt bug!).
7. **Unsuitable usage:** X.509 certificate signatures, code signing, TLS handshake signatures, token/integrity verification over untrusted inputs.
8. **Migration considerations:** Migrate to `SHA-256`, `SHA-384`, or `SHA3-256`; evaluate whether existing `HMAC-SHA1` relies on collision resistance (often lower urgency than SHA-1 signatures).
9. **Verification requirements:** Identify exact context: signature/certificate/integrity (High/Critical) vs legacy HMAC/KDF/non-security checksum (Low/Deprecation/Informational).

### 3.3 MD5
1. **Purpose:** Obsolete 128-bit hash function.
2. **Security characteristics:** Severely broken for collision and chosen-prefix collision resistance (collisions computed in seconds on commodity hardware).
3. **Supported parameters:** 128-bit digest.
4. **Relevant standards:** RFC 1321 (historical); RFC 6151 (Security Considerations for MD5 and HMAC-MD5); NIST disallowed.
5. **Known limitations:** Trivial to forge colliding certificates, files, or payloads.
6. **Suitable usage:** Non-security checksums (e.g., accidental corruption detection, content ETag) ONLY when explicitly documented that an adversary cannot influence or substitute inputs.
7. **Unsuitable usage:** Passwords (even salted), digital signatures, TLS/PKI, authentication tokens, file integrity against tampering.
8. **Migration considerations:** Replace immediately with `SHA-256` (integrity), `HMAC-SHA256` (MAC), or `Argon2id` (passwords).
9. **Verification requirements:** Inspect call site to determine if MD5 guards security boundaries vs benign non-cryptographic deduplication/ETag usage (avoid false positives on benign ETags while flagging clearly).

---

## 4. Key Derivation Functions (KDFs)

### 4.1 HKDF (HMAC-based Extract-and-Expand KDF)
1. **Purpose:** Deriving cryptographically strong keys from high-entropy input keying material (IKM) such as ECDH/ML-KEM shared secrets or master keys.
2. **Security characteristics:** Proven security under standard PRF assumptions when IKM has sufficient entropy.
3. **Supported parameters:** `HKDF-SHA256`, `HKDF-SHA384`, `HKDF-SHA512`; optional `salt`, context-binding `info` string, and target output length `L`.
4. **Relevant standards:** IETF RFC 5869 (May 2010); NIST SP 800-56C Rev. 2 (Aug 2020).
5. **Known limitations:** NOT designed for low-entropy secrets (passwords)—provides zero brute-force slowdown.
6. **Suitable usage:** Key separation, TLS 1.3 key schedule, deriving subkeys from KEM/ECDH shared secrets with domain-separated `info` labels.
7. **Unsuitable usage:** Password hashing or deriving keys directly from user PINs/passphrases.
8. **Migration considerations:** Ensure domain-specific `info` and explicit `salt` parameters are present when upgrading ad-hoc `SHA256(secret)` derivations.
9. **Verification requirements:** Confirm input keying material is high-entropy and `info` binds context/purpose.

### 4.2 PBKDF2
1. **Purpose:** Standardized password-based key derivation function using iterated HMAC.
2. **Security characteristics:** CPU-hard only (not memory-hard), making it substantially cheaper to brute-force on GPUs/ASICs than `scrypt` or `Argon2id`.
3. **Supported parameters:** `HMAC-SHA256` (600,000+ iterations per OWASP 2023+ guidance) or `HMAC-SHA512` (210,000+ iterations), >= 128-bit random salt.
4. **Relevant standards:** RFC 8018 (PKCS #5 v2.1); NIST SP 800-132 (Dec 2010); OWASP Password Storage Cheat Sheet.
5. **Known limitations:** Vulnerable to GPU/ASIC parallel brute-force compared to memory-hard KDFs; low iteration counts (e.g., 1,000 or 10,000) are critically weak.
6. **Suitable usage:** Environments strictly mandated to use FIPS 140-3 validated algorithms where Argon2id/scrypt is unavailable, using high iteration counts (`>= 600,000` for SHA-256).
7. **Unsuitable usage:** Low iteration counts (`< 100,000`), static/missing salt, or greenfield password storage when `Argon2id` is supported.
8. **Migration considerations:** Migrate password verification transparently on login (re-hash to Argon2id) or wrap legacy hashes (`Argon2id(PBKDF2(...))`).
9. **Verification requirements:** Verify PRF (`SHA-256`/`SHA-512`), random per-user salt >= 16 bytes, and iteration count meets current OWASP/compliance minimums.

### 4.3 scrypt
1. **Purpose:** Memory-hard password-based KDF.
2. **Security characteristics:** Increases cost of custom ASIC/GPU cracking via configurable memory-bandwidth hardness (`N`, `r`, `p`).
3. **Supported parameters:** OWASP baseline recommendations such as `N=2^17` (128 MiB at `r=8, p=1`) or `N=2^16` / higher `p` tuned to budget, with >= 16-byte random salt.
4. **Relevant standards:** IETF RFC 7914 (Aug 2016); OWASP Password Storage Cheat Sheet.
5. **Known limitations:** No built-in resistance to cache-timing attacks in naive implementations (though Argon2id improves side-channel trade-offs); weak `N` (e.g. `<= 2^14`) significantly weakens protection.
6. **Suitable usage:** Password hashing and encrypted keystores where `scrypt` is natively supported (`hashlib.scrypt`, Go `golang.org/x/crypto/scrypt`, Node `crypto.scrypt`) and `Argon2id` is unavailable.
7. **Unsuitable usage:** High-throughput request auth without tuning memory exhaustion/DoS limits; low `N`/`r` parameters.
8. **Migration considerations:** Consider `Argon2id` for new applications for optimal GPU + side-channel resistance.
9. **Verification requirements:** Inspect `N`, `r`, `p`, salt randomness, and derived key length; ensure server memory limits protect against DoS.

### 4.4 Argon2id
1. **Purpose:** Modern hybrid memory-hard password hashing and key derivation function combining data-independent (`Argon2i`) and data-dependent (`Argon2d`) passes.
2. **Security characteristics:** Best-in-class defense against GPU/ASIC cracking and side-channel timing trade-offs.
3. **Supported parameters:** OWASP minimum baselines: e.g., `m=19456` (19 MiB), `t=2`, `p=1` (or `m=47104` / `t=1` / `p=1`, scaling up per server latency budget), >= 16-byte random salt, 32-byte tag.
4. **Relevant standards:** IETF RFC 9106 (Sept 2021); Password Hashing Competition winner (2015); OWASP Password Storage Cheat Sheet.
5. **Known limitations:** Not yet FIPS-approved (if strict FIPS 140-3 compliance is mandated, fallback to high-iteration `PBKDF2-HMAC-SHA256/512` is required). Memory parameter misconfiguration can enable DoS.
6. **Suitable usage:** Primary recommended password hashing and passphrase-based key derivation algorithm.
7. **Unsuitable usage:** `Argon2i` or `Argon2d` alone when `Argon2id` is available; deriving keys from already high-entropy secrets (use `HKDF` instead).
8. **Migration considerations:** Support rehashing on login from `bcrypt`/`PBKDF2`/`SHA-256` to `Argon2id`.
9. **Verification requirements:** Verify variant is `Argon2id` (not `Argon2i`/`Argon2d`), random >= 16-byte salt, memory >= 19 MiB, and iterations >= 2 (or equivalent OWASP profile).

---

## 5. Post-Quantum Cryptography (Standardized and Progressing)

### 5.1 ML-KEM (Module-Lattice-Based Key-Encapsulation Mechanism)
1. **Purpose:** Post-quantum key establishment (KEM) replacing classical key transport/agreement (`RSA-OAEP`, `ECDH`).
2. **Security characteristics:** Based on Module Learning With Errors (MLWE). Resistant to known classical and Shor quantum attacks. Supports IND-CCA2 security via Fujisaki-Okamoto transform.
3. **Supported parameters:**
   - `ML-KEM-512` (NIST Category 1)
   - `ML-KEM-768` (NIST Category 3 — primary default recommendation)
   - `ML-KEM-1024` (NIST Category 5)
4. **Relevant standards:** **NIST FIPS 203** (Published Aug 13, 2024); **NIST SP 800-227** (KEM implementation guidance); **IETF RFC 9954** & **RFC 10024** (`X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`).
5. **Known limitations:** Larger public keys (800–1,568 bytes) and ciphertexts (768–1,568 bytes) than ECDH. Requires strict validation of decapsulation inputs and key-reuse rules (NIST SP 800-227). Not a signature algorithm.
6. **Suitable usage:** Hybrid TLS 1.3 key exchange (`X25519MLKEM768`), encrypted messaging, VPN/IPsec key establishment, envelope key wrapping against HNDL.
7. **Unsuitable usage:** Using non-standard legacy Kyber round-3 parameter sets where FIPS 203 `ML-KEM` is required; deploying pure `ML-KEM` without hybrid fallback in environments where classical defense-in-depth or regulatory hybrid continuity is required.
8. **Migration considerations:** Prioritize `ML-KEM-768` inside hybrid PQ/T schemes first for systems handling long-lived confidential data; verify OpenSSL 3.5+ / Go 1.24+ / browser/CDN interoperability and MTU fragmentation behavior.
9. **Verification requirements:** Confirm exact FIPS 203 parameter set (`ML-KEM-768`/`1024`, not unstandardized draft Kyber), proper HKDF combination in hybrid mode, and live TLS group negotiation.

### 5.2 ML-DSA (Module-Lattice-Based Digital Signature Algorithm)
1. **Purpose:** Primary post-quantum general-purpose digital signature standard replacing `RSA` and `ECDSA`/`Ed25519` signatures.
2. **Security characteristics:** Based on MLWE and Module Short Integer Solution (MSIS). Fast verification and signing, deterministic or hedged signing modes.
3. **Supported parameters:**
   - `ML-DSA-44` (NIST Category 2 — public key 1,312 B, sig 2,420 B)
   - `ML-DSA-65` (NIST Category 3 — public key 1,952 B, sig 3,309 B)
   - `ML-DSA-87` (NIST Category 5 — public key 2,592 B, sig 4,627 B)
4. **Relevant standards:** **NIST FIPS 204** (Published Aug 13, 2024).
5. **Known limitations:** Much larger public keys and signatures than ECDSA (64 bytes) — impacts X.509 certificate chains, TLS handshake sizes, DNSSEC/JWT token sizes, and embedded flash limits. Check FIPS 204 errata/FAQs regarding external $\mu$ interfaces and context strings.
6. **Suitable usage:** Code signing, document signing, internal PKI/mTLS migration pilots, firmware/software update roots where PQ signature resistance is needed.
7. **Unsuitable usage:** Pre-standard Dilithium drafts labeled as FIPS 204; constrained protocols where 2.4–4.6 KB signatures break packet/MTU limits without profiling.
8. **Migration considerations:** Assess PKI, HSM, smartcard, and certificate chain support before migrating public TLS leaf/intermediate certs; note that signature migration follows a separate timeline from `ML-KEM` key exchange.
9. **Verification requirements:** Verify FIPS 204 OIDs/parameter sets (`ML-DSA-65`/`87`), hedged/deterministic signing configuration, and full chain validation support across clients.

### 5.3 SLH-DSA (Stateless Hash-Based Digital Signature Algorithm)
1. **Purpose:** Conservative stateless hash-based post-quantum signature standard relying solely on cryptographic hash assumptions (`SHA-2` or `SHAKE`).
2. **Security characteristics:** Security reduces purely to hash-function preimage/second-preimage properties — offers vital algorithmic diversity if lattice assumptions (`ML-DSA`) ever weaken.
3. **Supported parameters:** 12 parameter sets across Categories 1, 3, and 5 (`SLH-DSA-SHA2-128s/f`, `192s/f`, `256s/f` and `SHAKE` equivalents), trading tiny public keys (32–64 B) for large signatures (~7.8 KB to ~49.8 KB) and slower signing.
4. **Relevant standards:** **NIST FIPS 205** (Published Aug 13, 2024).
5. **Known limitations:** Large signature sizes (7.8 KB – 49.8 KB) and relatively slow signing throughput (`s` small-sig variants are slower to sign; `f` fast variants produce larger signatures).
6. **Suitable usage:** Long-lived root CAs, firmware signing, software supply chain root-of-trust, and high-assurance backup signing where signature size/latency are acceptable.
7. **Unsuitable usage:** High-frequency TLS handshakes or latency-sensitive per-request API token signing.
8. **Migration considerations:** Ideal conservative anchor alongside `ML-DSA` for long-lived roots and code signing; also compare stateful hash-based `LMS`/`XMSS` (NIST SP 800-208) strictly where state management is hardware-enforced.
9. **Verification requirements:** Verify exact FIPS 205 parameter set (`s` vs `f`, `SHA2` vs `SHAKE`) and confirm transport/storage buffers accommodate signature size.

### 5.4 Progressing and Complementary PQC Algorithms (Label Status Explicitly)
- **FN-DSA (Falcon — Draft FIPS 206, Expected/In Progress):** Lattice-based signatures over NTRU lattices offering compact public keys + signatures (~666 B at Category 1), at the cost of floating-point arithmetic complexity during signing (side-channel sensitivity). *Do not deploy as finalized FIPS until FIPS 206 is formally issued.*
- **HQC (Hamming Quasi-Cyclic — NIST Selected Backup KEM, 2025):** Code-based KEM selected by NIST as a non-lattice backup to ML-KEM; undergoing standardization. Useful for diversity tracking in PQC roadmaps, not yet a drop-in FIPS replacement for ML-KEM in TLS 1.3.
- **LMS / HSS and XMSS / XMSS^MT (NIST SP 800-208, Oct 2020):** Stateful hash-based signatures standardized for firmware/code signing where strict monotonic state tracking prevents key/index reuse (catastrophic if state repeats!).
