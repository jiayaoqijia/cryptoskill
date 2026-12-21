# Tokens, certificates and signing

## Contents
- Principles
- JWT / JOSE / OIDC
- X.509, internal PKI, mTLS
- Code, release, container and firmware signing
- SSH keys
- PGP / GPG, SAML, WebAuthn
- Rotation steps template

## Principles

- **Signatures aren't retroactively broken.** A forged signature needs a quantum computer at the time it's checked. Priority goes to what must stay verifiable for years (roots, firmware, archives, audit logs) and to systems slow to update (devices, mobile apps).
- **Verify both, sign new.** Roll out verifiers that accept the new algorithm first; switch signers after. Remove the old algorithm from verifiers last.
- **Each key has one algorithm and one purpose.** Rotation = new key ID with a new algorithm, published alongside the old.
- **Never touch real signing keys.** Generate new key pairs only in test fixtures; for production, write the generation and rollout steps.

## JWT / JOSE / OIDC

| Current `alg` | Quantum status | Action |
|---|---|---|
| `HS256`/`HS384`/`HS512` | Safe with a ≥256-bit random secret | Keep. Check the secret length (don't print it). |
| `RS*`, `PS*`, `ES*`, `EdDSA` | Vulnerable (forgery once a CRQC exists) | Make agile now; ML-DSA when library and all verifiers support it |
| `none` | Broken | Remove, critical |
| JWE `RSA-OAEP*`, `RSA1_5`, `ECDH-ES*` | Vulnerable confidentiality (harvest-now) | High priority if JWE payloads are sensitive; move to a hybrid KEM-based scheme when supported, or avoid encrypting long-lived secrets in tokens |

Standards: **RFC 9964** registers JOSE/COSE algorithms `ML-DSA-44`, `ML-DSA-65`, `ML-DSA-87` with key type `AKP` (Algorithm Key Pair). Composite (ML-DSA + ECDSA) JOSE signatures are still a draft. JOSE/COSE ML-KEM encryption is still being standardized.

Steps for tokens **your service issues and verifies**:
1. Ensure every token has a `kid`, and verifiers select the key and algorithm from a trusted key set by `kid` with an explicit **algorithm allow-list per key** (never trust the token's `alg` header by itself; that's the classic `alg` confusion bug).
2. Publish keys via JWKS or config that can hold several algorithms at once.
3. If the JOSE library supports `ML-DSA-65`: add the new key to verifiers → deploy → switch the signer → keep the old key until all old tokens have expired (max token lifetime + clock skew) → remove it.
4. If not supported: `TODO(pqc)` at the signer and verifier, and a line in the report naming the library and the version/issue to watch. Don't write a custom JWS implementation.
5. **Size:** an ML-DSA-65 signature is 3,309 bytes (~4.4 KB base64url). Check cookie limits (~4 KB per cookie), header limits (nginx default `large_client_header_buffers 4 8k`, Node `--max-http-header-size` 16 KB, ALB/CDN limits), and logging that captures headers. Consider opaque session tokens (random ID + server-side lookup) for browser sessions; they're quantum-safe and small.

Tokens from **external identity providers** (Auth0, Okta, Entra ID, Cognito, Google, Keycloak, Firebase): the provider controls the algorithm. Document what they use, ensure your verifier reads `kid`/JWKS dynamically (so a future provider switch to ML-DSA doesn't need a code change beyond a library upgrade), and list it under "outside the repo".

## X.509, internal PKI, mTLS

- **Public WebPKI server certs:** keep RSA/ECDSA. Browsers and public CAs don't issue/accept PQ certs for the web yet. Hybrid key exchange already protects the traffic's confidentiality. `TODO(pqc)` + note in report.
- **Internal CA / mTLS / service mesh** (cert-manager, Vault PKI, step-ca, SPIRE, Istio/Linkerd): if both ends are yours and the stack supports ML-DSA certificates (OpenSSL 3.5+, Go 1.27+ `crypto/x509` + TLS 1.3 ML-DSA schemes, BoringSSL/AWS-LC, JDK where supported), plan: new ML-DSA (or SLH-DSA for the root) hierarchy issued **in parallel**, trust bundles containing both roots, roll leaf certs, then retire the old root. Root and intermediates are long-lived → do them first among signatures. If the mesh/ingress can't verify ML-DSA chains yet, `TODO(pqc)`.
- Certificate chains with ML-DSA are several KB larger; check TLS record/handshake size limits in embedded clients and any proxies that buffer handshakes.
- Never commit generated CA private keys. Never replace production trust stores in the repo without the user's explicit request.

## Code, release, container and firmware signing

- **Firmware / boot / long-lived update keys:** highest signature priority (devices live 10+ years and can't easily change trust anchors). Options: SLH-DSA, or LMS/XMSS (stateful hash-based, CNSA 2.0 approved for firmware) only with an HSM that manages state; never manage LMS/XMSS state in application code or files that can be restored from backup (state reuse = total break). Consider shipping a PQ public key in devices now, even if you sign with classical keys today, so you can switch later.
- **Release artifacts / packages / containers (GPG, minisign, cosign/Sigstore, Authenticode, Apple/Android signing):** platform-controlled; document current algorithms and the platform's PQ roadmap. Don't change signing infra without being asked.
- **App-level signatures you control** (license keys, signed webhooks you send, signed documents, audit-log chains): move to ML-DSA-65 via the crypto module with dual verification during transition. Audit logs and archives that must verify for years: consider re-signing or timestamping old entries with ML-DSA/SLH-DSA after migration.

## SSH keys

- Key exchange is the urgent part and is handled by `mlkem768x25519-sha256` (OpenSSH 10.0+ default). See `infrastructure.md`.
- Host and user keys: OpenSSH 10.6+ (Oct 2026) enables the hybrid PQ signature key type `ssh-mldsa44-ed25519` (ML-DSA-44 + Ed25519; spec: draft-miller-sshm-mldsa44-ed25519-composite-sigs). 10.4–10.5 had an experimental `@openssh.com`-suffixed version; keys made with it must be regenerated. Both ends need 10.6+, and other SSH implementations (GitHub/GitLab, Go x/crypto/ssh, Paramiko, libssh, network gear) may not accept it yet, so new keys are **added alongside** existing ones, never replacing them. In repos: allow the new type in `PubkeyAcceptedAlgorithms`/`HostKeyAlgorithms` only where the deployed sshd is 10.6+, and write the key-generation/rollout steps (`ssh-keygen -t mldsa44-ed25519`) in the report. Don't generate or rotate anyone's real SSH keys.
- Flag `ssh-rsa` (SHA-1) and `ssh-dss` as critical (broken today).

## PGP / GPG, SAML, WebAuthn

- **PGP encryption** of stored/archived data is harvest-now exposed. RFC 9580 (OpenPGP v6) and the PQC OpenPGP spec add ML-KEM + X25519 composite encryption; check your OpenPGP implementation (GnuPG, Sequoia, OpenPGP.js, GopenPGP) for support before relying on it.
- **SAML:** XML-DSig with RSA; IdP-controlled. Document.
- **WebAuthn/passkeys:** authenticator-controlled (ES256/EdDSA/RS256); COSE ML-DSA IDs exist but authenticator support is the gate. Ensure your WebAuthn library accepts a configurable algorithm list. Document.

## Rotation steps template

For every real key the migration affects, write steps like this in `QUANTUM_SAFE.md`; don't perform them:

```
### Rotate <key name> (<purpose>) from <old alg> to <new alg>
Owner: <team/person>   Where the key lives: <KMS ARN / Vault path / secret name — not the value>
1. Generate the new key in <KMS/HSM/tool> with spec <ML_DSA_65 / ...>; record its key ID.
2. Publish the new public key to verifiers (<JWKS / trust bundle / config>) alongside the old one. Deploy.
3. Confirm all verifiers accept the new key (<test command or metric>).
4. Switch the signer/encryptor to the new key ID via <config key>. Deploy.
5. Wait <max lifetime of artifacts signed/encrypted with the old key> (+ backup retention for encryption keys).
6. Remove the old public key from verifiers; disable (don't delete) the old private key.
7. After <retention period>, schedule deletion per policy.
Rollback: switch <config key> back to the old key ID (old key stays enabled until step 6).
```
