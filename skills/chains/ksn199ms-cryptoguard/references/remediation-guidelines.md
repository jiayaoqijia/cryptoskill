# Cryptographic Remediation Engineering Guidelines

## 1. Mandatory Pre-Change Checklist

Before proposing or applying any cryptographic remediation:
1. **Explain the root cause:** Clarify whether the defect is a broken primitive, unsafe mode/padding, missing authentication, CSPRNG misuse, broken cert verification, or PQC HNDL exposure.
2. **Identify all affected paths:** Trace key generation, serialization, transport, storage, legacy decryption backward-compatibility, and client/server interoperability.
3. **Check library & runtime compatibility:** Confirm target OS, language runtime, OpenSSL/BoringSSL version, and dependency support before selecting an algorithm (e.g., `AesGcm` tag/nonce constraints on .NET/macOS, OpenSSL 3.5+ for native ML-KEM, Go 1.24+ for `crypto/mlkem`).
4. **Never invent custom crypto:** Never implement custom ciphers, PRNGs, padding, or hybrid combiners.
5. **Assess performance & operational trade-offs:** Note CPU/AES-NI acceleration, memory cost of Argon2id (DoS limits), and larger key/handshake sizes for PQC (`ML-KEM`/`ML-DSA`).
6. **Check migration dependencies:** Data already encrypted at rest or signed in databases/cookies requires **envelope versioning + key rotation / dual-read migration**, NOT simply swapping the cipher in place (which breaks decryption of existing records!).
7. **Require human approval:** Present minimal diffs and rollback instructions to a human maintainer before applying changes to security-critical code or configurations. Never deploy directly to production.

## 2. Standard Remediation Patterns

### Code Remediations
- **ECB / unauthenticated CBC -> AEAD:** Migrate to `AES-256-GCM` or `ChaCha20-Poly1305` with fresh 96-bit CSPRNG nonces and explicit `version || nonce || ciphertext || tag` format + AAD context binding.
- **Weak RNG -> CSPRNG:** Replace `random`/`Math.random()`/`rand()` with `secrets`/`crypto.randomBytes`/`OsRng`/`RAND_bytes`.
- **Weak password hashing -> Argon2id:** Migrate `MD5`/`SHA-1`/`SHA-256`/low-iteration `PBKDF2` to `Argon2id` with lazy re-hashing on successful user login.
- **Disabled TLS verification -> Strict validation:** Remove `verify=False` / `InsecureSkipVerify: true` / `VERIFY_NONE`; inject private CA bundle paths explicitly for internal/test CAs instead of turning off validation globally.

### Infrastructure & TLS Config Remediations
- **Disable SSLv3, TLS 1.0, TLS 1.1; enable TLS 1.2 (AEAD + ECDHE only) and TLS 1.3.**
- **Enable PQ/T hybrid key exchange (`X25519MLKEM768`)** on TLS 1.3 endpoints where runtime supports RFC 10024 and middlebox compatibility has been verified.
- **Always define rollback procedures:** Keep previous config backups, canary deployment stages, dual-read cipher version flags, and verification commands ready to restore service safely if legacy clients break.
