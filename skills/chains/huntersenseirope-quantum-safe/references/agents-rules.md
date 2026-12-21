# Rules block for CLAUDE.md / AGENTS.md

Append this to the project's `CLAUDE.md` (or `AGENTS.md`, whichever the repo uses; if both exist, add it to the one the other imports or to both). Adjust the paths in angle brackets to the project. Don't duplicate it if a previous run already added it; update it instead.

```markdown
## Cryptography (quantum-safe)

This project is migrating to / built with post-quantum cryptography. Status and open items: `QUANTUM_SAFE.md`.

- Never implement cryptographic primitives. Use only <crypto module path> for app-level crypto; it wraps vetted libraries (<list: e.g. Go stdlib crypto/*, pyca/cryptography>=48>).
- Don't import crypto libraries outside <crypto module path>.
- Key exchange: hybrid ML-KEM (`X25519MLKEM768` in TLS, `mlkem768x25519-sha256` in SSH). Never add or pin a classical-only TLS group list, curve list or SSH `KexAlgorithms`. Keep classical fallback for compatibility.
- Signatures: ML-DSA-65 (SLH-DSA for long-lived roots) where supported; otherwise classical behind an algorithm ID with `TODO(pqc)`.
- Symmetric: AES-256-GCM or ChaCha20-Poly1305. Hashes: SHA-384+ for new security uses (SHA-256 only where a protocol requires it). Passwords: argon2id. Randomness: OS CSPRNG only.
- Never use MD5, SHA-1, DES/3DES, RC4, ECB mode, TLS < 1.2, or RSA/ECDH/ECDSA/EdDSA in new code without a recorded reason.
- Every ciphertext, signature, wrapped key and stored public key carries a format version, algorithm ID and key ID. Readers accept an allow-list; writers use the configured algorithm. Unknown IDs fail closed.
- Readers accept old formats until data is migrated; never remove an algorithm from a reader/verifier in the same change that stops writing it.
- Never read, print, commit, rotate or delete real keys or secrets. Write rotation steps in `QUANTUM_SAFE.md` instead.
- If something can't be post-quantum yet, leave `TODO(pqc): <what> — blocked on <library/version>` and add it to `QUANTUM_SAFE.md`.
- Run the tests after every crypto change; add round-trip, backward-compatibility, tamper and fail-closed tests for new crypto code.
```
