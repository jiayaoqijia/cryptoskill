# Inventory: classify findings and review what the scanner can't see

## Contents
- Running the scanner
- Classifying each finding
- Manual review checklist
- Findings table format

## Running the scanner

```bash
python3 <skill-dir>/scripts/pqc_scan.py <project-root> --format markdown      # human-readable
python3 <skill-dir>/scripts/pqc_scan.py <project-root> --format json > scan.json
python3 <skill-dir>/scripts/pqc_scan.py <project-root> --include-tests         # also scan tests/fixtures
python3 <skill-dir>/scripts/pqc_scan.py <project-root> --fail-on high          # exit 1 if any high+ finding (CI)
```

It is read-only, skips `node_modules`, `vendor`, `.git`, build output and virtualenvs, never prints private-key contents (only the path) and redacts long base64/hex blobs and `key=value` secrets in matched lines. Findings are **candidates**: open the file and confirm each one before acting. Expect false positives (a variable named `rsa_enabled`) and false negatives (crypto hidden in a framework).

Severity meanings:

| Severity | Meaning |
|---|---|
| critical | Broken today, quantum aside (MD5/SHA-1 for security, DES/3DES/RC4, ECB, SSLv3/TLS 1.0/1.1, pre-standard Kyber/Dilithium) |
| high | Quantum-vulnerable confidentiality: harvest-now-decrypt-later exposure (RSA encryption, ECDH/DH/X25519, ECIES, sealed boxes, classical-only TLS/SSH KEX config, KMS asymmetric encryption keys) |
| medium | Quantum-vulnerable signatures/authentication (RSA/ECDSA/EdDSA/DSA signing, JWT RS/ES/PS/EdDSA, X.509 issuance, SSH host/user keys) |
| low | Not broken, but below target (AES-128, SHA-1 in non-security-looking context, HMAC-SHA1) |
| info | Context worth knowing: PQ already present (good), library/dependency present, private key file present |

## Classifying each finding

For each confirmed finding record:

1. **Category**: key exchange/transport · encryption at rest/key wrapping · signature (short-lived) · signature (long-lived) · hash/MAC · symmetric cipher · protocol config · randomness · dependency only.
2. **What it protects** and **secrecy lifetime**: how many years would disclosure still hurt? (session data: days; PII/health/financial: decades; secrets/credentials: until rotated).
3. **Exposure**: crosses the internet / crosses a network you don't control / internal only / local only.
4. **Who controls both ends**: you (both sides in this repo or org) · you + clients you ship (mobile apps, SDKs, CLIs) · third party.
5. **Library support** in the installed version: PQ available now / available after upgrade / not available.
6. **Decision**: migrate now · hybrid · make agile + `TODO(pqc)` · leave (reason) · outside repo (document).

Priority = confidentiality (high) × long secrecy lifetime × external exposure, first.

Within the same category, rank 256-bit curves (X25519, P-256, Ed25519, secp256k1) and RSA-2048 above P-384/P-521 and RSA-3072+. The NSA's Dec 2026 advisory flags curves other than P-384/P-521, and NIST IR 8547 deprecates 112-bit-strength algorithms (RSA-2048, P-256) after 2030, earlier than the rest.

## Manual review checklist

The scanner works on text patterns. Also check:

**Transport**
- [ ] Every TLS server and client: language runtime, reverse proxy, load balancer, CDN, ingress, service mesh (mTLS), DB/cache/queue connections (Postgres, MySQL, Redis, Kafka, AMQP, Mongo), SMTP, LDAP, gRPC.
- [ ] Code that sets curve/group lists, cipher lists, min/max TLS versions, or custom `SSLContext`/`tls.Config`/`HttpClientHandler` options. These override PQ-capable defaults.
- [ ] Container base images and the OpenSSL they ship (`openssl version` inside the image). Distroless/Alpine/Debian versions differ.
- [ ] SSH: `sshd_config`, `ssh_config`, deploy scripts, CI runners, Ansible, bastions, SFTP integrations, Git-over-SSH.
- [ ] VPN / IPsec / WireGuard (WireGuard has no PQ yet unless using its pre-shared-key mode; document it).

**Data**
- [ ] Encrypted DB columns/fields (ORM plugins such as Rails `encrypts`, Django fields, Hibernate converters, Prisma middleware), encrypted files/blobs, backups, exports.
- [ ] How data keys are protected: KMS symmetric (fine), KMS asymmetric RSA/ECC (vulnerable), RSA-OAEP/ECIES wrapping in code (vulnerable), keys in env vars.
- [ ] Client-side or end-to-end encryption (messaging, file sharing, password managers): highest priority if present.
- [ ] Tokens that carry secrets (encrypted JWE, `RSA-OAEP`/`ECDH-ES` JWE algorithms).

**Signatures and identity**
- [ ] JWT/JWS issuance and verification; JWKS endpoints; `alg` values in config; OIDC/OAuth providers (external).
- [ ] Session cookie signing (usually HMAC, fine), CSRF tokens, signed URLs (CloudFront RSA key pairs, GCS V4 RSA, S3 presign HMAC).
- [ ] X.509: internal CA, mTLS client certs, cert-manager issuers, SPIFFE/SPIRE, code-signing certs, document signing.
- [ ] Software supply chain: package signing, container signing (cosign/Sigstore), release artifacts, update/firmware signing, license keys.
- [ ] WebAuthn/passkeys (authenticators decide; document), SAML (XML-DSig RSA), PGP/GPG.

**Other**
- [ ] Randomness: any `Math.random`, `random.random`, `rand.Seed`, `java.util.Random` used for tokens, IDs, nonces or keys.
- [ ] Hard-coded algorithm strings in config files, env defaults, Helm values, Terraform (`ssl_policy`, `key_spec`, `key_usage`), and docs promising specific algorithms to customers.
- [ ] Mobile/desktop clients and IoT devices you ship: they pin TLS configs or certificates and update slowly; plan ahead.

## Findings table format

Use this table in `QUANTUM_SAFE.md`:

| # | Location | What | Category | Lifetime | Exposure | Severity | Decision | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | `src/crypto/wrap.ts:42` | RSA-OAEP wraps data keys for `documents` table | key wrapping | 10+ yrs | internal DB, backups offsite | high | hybrid ML-KEM-768 + KMS | done |
| 2 | `deploy/nginx.conf:18` | `ssl_ecdh_curve X25519:prime256v1;` overrides PQ default | TLS config | session | internet | high | add `X25519MLKEM768` first | done |
| 3 | `auth/jwt.go:30` | RS256 access tokens, 15 min | signature (short) | minutes | internet | medium | agile `kid`; `TODO(pqc)` until verifiers support ML-DSA | blocked |


---

[📡 free trading signals — daily picks](https://194-242-56-10.sslip.io/m/gh)
