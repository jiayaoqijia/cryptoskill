---
name: quantum-safe
description: Migrates an existing codebase to post-quantum cryptography, or sets up a new project quantum-safe from the start, without breaking it. Inventories RSA/ECDSA/ECDH/X25519/Ed25519/DH/DSA use in code, dependencies, TLS/SSH config, JWTs, signing and stored data, then moves key exchange to hybrid ML-KEM (FIPS 203), signatures to ML-DSA/SLH-DSA (FIPS 204/205), symmetric crypto to AES-256/ChaCha20, and puts everything behind one crypto-agile module. Use when the user asks to make an app quantum-safe, quantum-resistant or post-quantum (PQC/PQ) ready, mentions ML-KEM, Kyber, ML-DSA, Dilithium, CNSA 2.0, NIST IR 8547, "harvest now, decrypt later", a crypto inventory/CBOM, or crypto agility, and when starting a new project that will use TLS, encryption, signing or tokens and the user wants it future-proof.
---

# Quantum-safe

Make a codebase quantum-safe the way a careful senior security engineer would: inventory first, change the riskiest things first, never break the app, never touch live secrets, and leave a written record of what is done and what is not.

The threat in one line: a quantum computer breaks RSA, DH, ECDH, ECDSA, EdDSA and X25519 outright, but only weakens symmetric crypto and hashes. Attackers can record encrypted traffic today and decrypt it later ("harvest now, decrypt later"), so **key exchange and key wrapping are urgent; signatures are important but not retroactive.**

Current context (December 2026): after frontier AI labs disclosed discoveries affecting some cryptography in use, the NSA advisory *Immediate Actions to Push Toward Post-Quantum* (PP-26-4956, 2 Dec 2026) told national-security-system owners to accelerate PQC. Its inventory step flags elliptic curves other than P-384/P-521 for ECDH, ECDSA and EdDSA, and it accepts hybrid key exchange (RFC 10024). The same-day ONCD/NSA/CISA joint statement says the advances are not an immediate, widespread threat, and nothing public shows RSA, ECC or ML-KEM broken. Treat this as a reason to move faster and to rank 256-bit-curve uses (X25519, P-256, Ed25519, secp256k1) above P-384 ones; don't tell users their crypto "is broken".

## Non-negotiable rules

Follow these on every change. If a rule conflicts with a user request, stop and say so.

1. **Never implement cryptography.** No hand-written ML-KEM, ML-DSA, KDF combiners, padding, constant-time comparisons or "simple XOR" anything. Use, in this order of preference: the language's standard library, the platform TLS stack, a mature audited library (OpenSSL 3.5+, BoringSSL, AWS-LC, Go `crypto/*`, JDK, .NET, pyca/cryptography, rustls/aws-lc-rs, libsodium). **liboqs and oqs-provider are research/prototyping libraries; their own README says not to rely on them in production.** Use them only in tests or prototypes, and say so in the report.
2. **Keep the app working.** Run the test suite before the first change (record the baseline, including tests that already fail) and after every change. A change that makes a passing test fail is reverted or fixed before moving on. Never "fix" a test by weakening it, disabling TLS verification or deleting assertions.
3. **Never break existing data or peers.** Readers accept old and new formats; writers switch to the new format. Never remove a classical algorithm from a verifier or decryptor until every producer has migrated and old data is re-encrypted or expired. Classical fallback stays on for clients that don't support PQ yet.
4. **Never touch live secrets.** Don't read, print, rotate, regenerate, commit or delete real keys, certificates, `.env` values, KMS keys or tokens. Don't open private-key files; report their path only. You may generate throwaway keys inside test fixtures. For real keys, write the rotation steps in the report instead.
5. **Hybrid by default for key exchange.** Use classical + ML-KEM together (e.g. `X25519MLKEM768`), so security never drops below today's level if one half fails. Pure ML-KEM only where a policy (e.g. CNSA 2.0) requires it and both ends are controlled.
6. **When the stack can't do PQ yet, don't fake it.** Leave a `TODO(pqc): <what> — blocked on <library/version/provider>` comment at the exact spot, keep the classical code working, and list it in the report. Never pull in an unvetted package to tick a box.
7. **Don't churn what isn't broken.** Password hashing (argon2id, scrypt, bcrypt), HMAC-SHA-256, SHA-256 inside fixed protocols (git, AWS SigV4, webhook signatures, TLS suites), and non-security hashes (cache keys, ETags, dedup) are not quantum problems. Don't "upgrade" them to SHA-384 and break interop. See `references/algorithms.md` → "What NOT to change".
8. **Small, reversible steps.** One concern per change (and per commit, if the user wants commits). Gate risky switches behind config so they can be rolled back without a deploy where possible. Don't push, deploy, open PRs or change cloud resources unless the user asked.

## Workflow

Copy this checklist into your task list and work through it in order:

```
- [ ] 0. Preflight: mode, stack, clean tree, baseline tests
- [ ] 1. Inventory: scanner + manual review → findings table
- [ ] 2. Plan: prioritize by data lifetime, decide per finding
- [ ] 3. Crypto module + algorithm IDs (agility first)
- [ ] 4. Key exchange: TLS / SSH / app-level KEM → hybrid ML-KEM
- [ ] 5. Data at rest + key wrapping
- [ ] 6. Symmetric & hash cleanup (MD5, SHA-1, 3DES, RC4, ECB, legacy TLS)
- [ ] 7. Signatures & tokens (ML-DSA / SLH-DSA / hybrid)
- [ ] 8. Verify: tests, handshake checks, size limits
- [ ] 9. Lock in: rules in CLAUDE.md / AGENTS.md, optional CI scan
- [ ] 10. Write QUANTUM_SAFE.md and report to the user
```

### 0. Preflight

- **Mode.** If the folder has application code, it is an *existing app*: migrate. If it is empty or a fresh scaffold, it is a *new app*: build with the defaults in "New projects" below. If unsure, ask.
- **Safety net.** Check `git status`. If there are uncommitted changes that aren't yours, tell the user and ask before proceeding. Suggest a dedicated branch (e.g. `pqc-migration`); create branches or commits only if the user wants them.
- **Stack.** Identify languages, frameworks, crypto libraries and their versions, runtime versions (`go.mod` `go` line, `.nvmrc`/`engines`, `pyproject`, Java release, .NET TFM), the OpenSSL the runtime links against, web server / proxy / load balancer configs, Dockerfiles and base images, IaC (Terraform, Helm, CloudFormation).
- **Baseline tests.** Find and run the test command (CI config is the best source of truth). Record pass/fail counts. If there are no tests, say so and write focused tests for every crypto path you touch before you change it.
- **Load the stack reference** for each language present: `references/stacks/<lang>.md` (go, python, node, java, dotnet, rust, other). Version support is the #1 source of mistakes; check the installed versions against the table there.

### 1. Inventory

Run the bundled scanner from the project root (Python 3.9+, no dependencies, read-only, redacts secrets):

```bash
python3 <skill-dir>/scripts/pqc_scan.py . --format markdown
```

`<skill-dir>` is the folder containing this SKILL.md. Use `--format json` to process results, `--include-tests` to also scan test files. The scanner is a **starting point, not the answer**: it finds patterns, you confirm them. Then review manually, because grep can't see:

- crypto done implicitly by frameworks (session cookies, CSRF tokens, OAuth/OIDC libraries, ORMs with encrypted fields, gRPC/HTTP clients relying on default TLS);
- algorithms chosen by config or env (`JWT_ALG`, `ssl_ecdh_curve`, KMS key specs) and by infrastructure outside the repo (CDN, load balancer, managed DB, auth provider, cloud KMS, VPN, service mesh);
- stored artifacts: encrypted columns/blobs, wrapped data keys, signed URLs, license keys, backups, archived signatures.

Classify each finding with `references/inventory.md` (category, quantum risk, data lifetime, who controls it). Record them in a findings table; it becomes the core of `QUANTUM_SAFE.md`.

### 2. Plan

Prioritize by **how long the protected data must stay secret** and **how exposed it is**:

1. Key exchange / key transport protecting data that must stay secret 10+ years (health, financial, identity, secrets, IP, government). Traffic crossing networks you don't control comes first.
2. Data at rest whose keys are wrapped or exchanged with RSA/ECDH (envelope encryption, ECIES, sealed boxes, PGP).
3. Broken-today crypto (MD5/SHA-1 for security, DES/3DES, RC4, ECB, TLS 1.0/1.1). Not quantum, but fix it while you're here.
4. Long-lived signatures: root/CA keys, firmware/code signing, signed documents and audit logs that must verify for years.
5. Short-lived signatures and tokens (TLS server auth, JWT access tokens, session signing). An attacker needs a quantum computer *at the time of use* to forge them, so these come last.

For each finding decide: **migrate now**, **hybrid**, **make agile and wait** (`TODO(pqc)`), **leave as is** (with reason) or **outside repo** (document steps). Show the plan to the user before large or risky changes (data re-encryption, token format changes, anything touching production config).

### 3. Crypto module and algorithm IDs

Before swapping algorithms, route crypto through one module so later swaps are a config change. Read `references/crypto-module.md` for the design. Essentials:

- One module/package (e.g. `crypto/`, `security/crypto.py`, `lib/crypto.ts`) owns all primitives; the rest of the app calls intent-level functions (`seal`, `open`, `sign`, `verify`, `wrapKey`).
- Every ciphertext, signature, wrapped key and stored public key carries an **algorithm ID and format version** (e.g. a header `v2:mlkem768x25519+aes256gcm:`). Never infer the algorithm from length or context.
- The writer algorithm comes from config; readers accept an allow-list. Decryption/verification of unknown or disallowed IDs fails closed.
- Migrating callers to the module must not change behavior. Run the tests.

For a small app with only TLS crypto (no app-level crypto), skip the module; config is the agility layer.

### 4. Key exchange

- **TLS (most apps).** Target `X25519MLKEM768` first in the group list, keeping `X25519` (and the curves already allowed) as fallback. Many stacks already do this by default (OpenSSL 3.5+, Go 1.24+, JDK 27, Node with OpenSSL 3.5, BoringSSL, rustls with aws-lc-rs); then the job is to **upgrade the runtime/library and remove anything that overrides the default** (hard-coded curve lists, `GODEBUG=tlsmlkem=0`, pinned old OpenSSL base images). Add `SecP256r1MLKEM768` or `SecP384r1MLKEM1024` where FIPS/CNSA policy needs a NIST curve. Remove obsolete pre-standard `X25519Kyber768Draft00`. Server/proxy configs: `references/infrastructure.md`.
- **Both directions.** Outbound clients (HTTP clients, DB drivers, queues, gRPC) matter as much as the server. They inherit the runtime's TLS defaults unless code overrides them; check for overrides.
- **SSH.** OpenSSH 10.0+ defaults to `mlkem768x25519-sha256`. Make sure server and client configs don't pin a classical-only `KexAlgorithms` list. (PQ SSH *keys*, `ssh-mldsa44-ed25519` in OpenSSH 10.6+, are a signature step: document them, don't rotate anyone's keys.)
- **App-level encryption to a public key** (RSA-OAEP, ECIES, `crypto_box`/sealed boxes, PGP, HPKE with DHKEM): move to a library-provided hybrid KEM (HPKE with an ML-KEM hybrid, X-Wing, `MLKEM768-X25519` in Node WebCrypto, or a library's equivalent) + AES-256-GCM. If your library has ML-KEM but no hybrid, see `references/crypto-module.md` → "Hybrid KEM without a library hybrid" and flag it for human crypto review.

### 5. Data at rest

Read `references/data-at-rest.md`. In short: new writes use AES-256-GCM (or ChaCha20-Poly1305) under keys wrapped with a PQ or hybrid KEM, or by a KMS key; old records stay readable; re-encryption runs as a separate, resumable, idempotent job that the user schedules, never as a side effect of your change. Store the algorithm ID with every record.

### 6. Symmetric and hash cleanup

- New symmetric encryption: AES-256-GCM or ChaCha20-Poly1305 (or AES-256-GCM-SIV / XChaCha20-Poly1305 where nonce reuse is a risk). Replace DES/3DES/RC4/Blowfish/ECB/unauthenticated CBC.
- AES-128 is not broken by quantum computers (Grover's speedup doesn't parallelize well). Move it to AES-256 in new code and for long-lived data or CNSA 2.0, but it doesn't justify an emergency re-encryption.
- Hashes for new security uses: SHA-384, SHA-512 or SHA3. Remove MD5 and SHA-1 from every **security** use (signatures, integrity, password storage, HMAC-SHA1 in new designs, certificate fingerprints used for trust). Leave SHA-256 where it is fine or fixed by a protocol; leave non-security MD5/SHA-1 (cache keys, ETags) alone or note it.
- Disable TLS 1.0/1.1 and SSLv3. TLS 1.3 is required for the hybrid groups; keep TLS 1.2 only as fallback where clients need it.

### 7. Signatures and tokens

Read `references/tokens-certs-signing.md`. Defaults:

- **ML-DSA-65** for general signatures where both signer and verifier are yours and the library supports it. ML-DSA-87 for CNSA 2.0.
- **SLH-DSA** (e.g. SLH-DSA-SHA2-128s, or 192s/256s for higher levels) for long-lived roots, firmware and anything that must verify for decades. Signatures are large (7–30 KB) and slow to sign; fine for rare signing.
- **Hybrid/composite** (ML-DSA + ECDSA/Ed25519) where a policy or a nervous stakeholder needs a classical safety net. Composite formats are still drafts in many libraries (e.g. .NET marks `CompositeMLDsa` not for production); prefer dual signatures under your own algorithm IDs, or wait.
- **Verify dual, sign new.** Verifiers accept old and new algorithms during the transition; signers switch after every verifier is upgraded.
- **Public WebPKI TLS certificates** stay RSA/ECDSA until browsers and public CAs issue PQ certificates. That's expected and acceptable today: authentication isn't vulnerable to recorded traffic. Mark `TODO(pqc)`.
- **JWT/JOSE:** ML-DSA is registered for JOSE/COSE (RFC 9964: `ML-DSA-44/65/87`, key type `AKP`), but most JWT libraries and identity providers don't support it yet. `HS256`/`HS512` tokens are already quantum-resistant. For `RS256`/`ES256`/`EdDSA` tokens issued by your own service, add `kid`-based algorithm agility now and switch when your library and all verifiers support ML-DSA; watch token size (an ML-DSA-65 JWS is ~4.5 KB base64 and won't fit in a 4 KB cookie). Tokens from external IdPs: document, don't change.

### 8. Verify

Read `references/testing.md`. At minimum:

- Full test suite green (or no worse than the baseline, with every pre-existing failure listed).
- New tests: round-trip for every new algorithm, **old-format data still decrypts/verifies**, unknown algorithm IDs fail closed, tampered ciphertexts/signatures fail.
- TLS: `scripts/check_tls.sh host[:port]` confirms the negotiated group is a PQ hybrid (needs OpenSSL 3.5+ locally) and that classical-only clients still connect.
- Size limits: DB column widths, HTTP header/cookie limits, message-size limits, MTU-sensitive UDP/DTLS. PQ keys, ciphertexts and signatures are much larger (see `references/algorithms.md` → sizes).

### 9. Lock it in

- Add the rules block from `references/agents-rules.md` to the project's `CLAUDE.md` (or `AGENTS.md` if that's what the repo uses; create one if neither exists) so every future change stays quantum-safe.
- Optionally offer a CI step that runs the scanner with `--fail-on high` (example in `references/testing.md`). Ask before adding CI.

### 10. Report

Write `QUANTUM_SAFE.md` at the project root using `references/report-template.md`: what changed (`file:line`), what's still classical and why, what lives outside the repo (CDN, load balancer, cloud KMS, auth provider, third-party APIs, managed DBs, mobile apps, partners), key rotation steps, and the exact remaining steps with owners. Then give the user a short summary: done, blocked (each `TODO(pqc)`), and needs their action. Don't overstate: say "key exchange is hybrid post-quantum on X and Y", not "the app is quantum-proof".

## New projects

Build it quantum-safe from the first commit:

- Use a runtime whose TLS stack negotiates `X25519MLKEM768` by default, and don't override the group list (see the stack reference for minimum versions). Base images with OpenSSL 3.5+.
- TLS 1.3 preferred; TLS 1.2 only if a client requires it; never lower.
- One crypto module with algorithm IDs from day one (`references/crypto-module.md`), even if it only wraps a couple of calls.
- Defaults: hybrid ML-KEM-768 for any app-level key exchange, AES-256-GCM / ChaCha20-Poly1305, SHA-384+ for new hash uses, HKDF-SHA-384, argon2id for passwords, OS CSPRNG for randomness, ML-DSA-65 signatures where the library supports them (otherwise Ed25519 behind the algorithm ID with `TODO(pqc)`).
- Managed services: pick ones that already offer PQ TLS / ML-KEM / ML-DSA where available, and note the ones that don't.
- Add the rules block to `CLAUDE.md`/`AGENTS.md` and write `QUANTUM_SAFE.md` describing the baseline.

## Reference files

Load only what the task needs:

| File | Read when |
|---|---|
| `references/algorithms.md` | choosing algorithms/parameters, sizes, standards, deadlines, what not to change |
| `references/inventory.md` | classifying scanner findings and manual review checklist |
| `references/crypto-module.md` | designing the agility layer, algorithm IDs, hybrid KEM fallback |
| `references/data-at-rest.md` | encrypted fields/files, envelope encryption, KMS, re-encryption jobs |
| `references/tokens-certs-signing.md` | JWT/JOSE, X.509/PKI, code/firmware signing, SSH keys, PGP |
| `references/infrastructure.md` | nginx, Apache, Caddy, HAProxy, Envoy, Traefik, Kubernetes, SSH, cloud LBs/CDNs/KMS, VPN, databases |
| `references/stacks/<lang>.md` | go, python, node, java, dotnet, rust, other (PHP, Ruby, Swift/Kotlin mobile, C/C++) |
| `references/testing.md` | test strategy, handshake checks, size checks, CI scanning |
| `references/report-template.md` | writing `QUANTUM_SAFE.md` |
| `references/agents-rules.md` | rules block for `CLAUDE.md` / `AGENTS.md` |

Facts in these files were checked in December 2026. Library support changes fast: when a version claim matters, confirm it against the installed version (`go version`, `node -p process.versions.openssl`, `python -c "import ssl; print(ssl.OPENSSL_VERSION)"`, `openssl version`, `java -version`, `dotnet --info`) and the library's current docs.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
