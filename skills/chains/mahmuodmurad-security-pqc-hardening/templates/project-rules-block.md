# Project rules block (for `CLAUDE.md` / `AGENTS.md`)

Copy the block below into the project's agent instruction file at the end of a run (XC-SDLC-08, PQC-MON-03). Use whichever file the repo already has; if both exist, put it in the one the other imports, or in both. Replace every `<...>` with the project's real paths and libraries, and delete lines for layers the project doesn't have. If a previous run already added the block, update it in place; don't add a second copy.

```markdown
## Security rules (from security-pqc-hardening)

Status, open items, and accepted risks: `security/final-report.md` and `security/coverage-matrix.md`.

### Always
- No secrets in code, config, logs, or prompts. Runtime secrets come from <secret manager>. A secret pasted anywhere outside it counts as leaked: rotate it.
- Every endpoint authenticates, authorizes per object (no BOLA), and validates input with an allowlist schema. UI checks are never authorization.
- Tokens: <cookie / BFF model>. Never store tokens in localStorage, URLs, or logs. Mobile tokens live only in Keychain / Keystore-backed storage.
- Infrastructure changes are reviewed files in <infra path>, never one-off console or server changes. Changes that can lock people out follow the lockout-safe steps in `security/final-report.md`.
- New dependencies need a reason; CI runs secret scanning, SCA, SAST, and the crypto scan.

### Cryptography (quantum-safe)
- Never implement cryptographic primitives or combiners. App-level crypto goes only through <crypto module path>, which wraps <vetted libraries, e.g. Go crypto/*, pyca/cryptography >= 48>.
- Key exchange: hybrid ML-KEM (`X25519MLKEM768` in TLS, `mlkem768x25519-sha256` in SSH). Never add or pin a classical-only TLS group list, curve list, or SSH `KexAlgorithms`. Keep a classical fallback.
- Signatures: ML-DSA-65 (SLH-DSA for long-lived roots) where supported; otherwise classical behind an algorithm ID and `kid`, marked `TODO(pqc)`.
- Symmetric: AES-256-GCM or ChaCha20-Poly1305. New security hashes: SHA-384+ (SHA-256 only where a protocol requires it). Passwords: Argon2id. Randomness: OS CSPRNG only.
- Never use MD5/SHA-1 for security, DES/3DES, RC4, ECB, TLS < 1.2, or new RSA/ECDH/ECDSA/EdDSA without a recorded reason.
- Every ciphertext, signature, wrapped key, and stored public key carries a format version, algorithm ID, and key ID, authenticated as AEAD associated data. Readers use an allow-list; writers use the one configured algorithm; unknown IDs fail closed.
- Deploy readers before writers. Never remove an algorithm from a reader or verifier in the same change that stops writing it.
- Never read, print, commit, rotate, or delete real keys. Write rotation steps in `security/final-report.md`.
- If something can't be post-quantum yet: `TODO(pqc): <what> — blocked on <library/version>` at that line, plus a BLOCKED row in the coverage matrix.
- After every crypto change: round-trip, backward-compatibility, tamper, wrong-key, and fail-closed tests. `python3 <tools path>/pqc_scan.py . --fail-on high` must pass.
```
