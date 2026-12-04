# Quantum-readiness report: fixture

**Verdict:** 24 crypto usage sites, 16 quantum-vulnerable. 4 can be fixed automatically now, 7 need sign-off, 5 are blocked by the ecosystem (report only). 5 classical weaknesses, 0 secrets in the repo.

Scanned 16 files. Generated 2026-12-03 by pqscan 0.1.0. Read-only: nothing in the repo was changed.

## 1. Fix now (safe to auto-apply)
Run `pqapply.py` on a branch, then the repo's tests.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `7fcbfb32` | `deploy/nginx.conf:7` | nginx pins classical-only key exchange groups (unpinning restores OpenSSL's default, hybrid since 3.5; harmless on older versions): `ssl_ecdh_curve prime256v1:secp384r1;` | X25519MLKEM768 first, X25519 kept as fallback (SecP384r1MLKEM1024 for CNSA) | +1.1 KB ClientHello, +1.1 KB ServerHello; CPU about the same as X25519 |
| `07b356a7` | `deploy/sshd_config:3` | SSH KexAlgorithms pins classical-only key exchange (removing the pin restores OpenSSH's default, hybrid since 10.0): `KexAlgorithms curve25519-sha256,ecdh-sha2-nistp256` | mlkem768x25519-sha256 (sntrup761x25519-sha512 fallback) | about +2 KB once per connection |
| `7fe2387f` | `go/server.go:17` | Go tls.Config pins classical-only key exchange groups: `CurvePreferences: []tls.CurveID{tls.CurveP256, tls.X25519}` | X25519MLKEM768 first, X25519 kept as fallback (SecP384r1MLKEM1024 for CNSA) | +1.1 KB ClientHello, +1.1 KB ServerHello; CPU about the same as X25519 |
| `4e82b274` | `node/server.js:5` | Node TLS ecdhCurve pins classical-only groups (set to 'auto': OpenSSL default, hybrid on Node 22.20+/24.5+, unchanged behaviour before): `ecdhCurve: 'prime256v1:secp384r1'` | X25519MLKEM768 first, X25519 kept as fallback (SecP384r1MLKEM1024 for CNSA) | +1.1 KB ClientHello, +1.1 KB ServerHello; CPU about the same as X25519 |

## 2. Needs your sign-off
Real PQ gains, but they touch stored data, keys, runtimes or peers. Approve by ID.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `ec41fc7c` | `go/server.go:26` | RSA public-key encryption of data (harvest-now-decrypt-later exposure): `rsa.EncryptOAEP` | Hybrid KEM: X25519 + ML-KEM-768 -> HKDF -> AES-256-GCM (HPKE-PQ / X-Wing once final) | +1.1 KB per message vs 32 B (X25519) or 256 B (RSA-2048) |
| `a0c70644` | `rust/Cargo.toml:7` | rustls built with the *ring* feature: no ML-KEM hybrid available: `rustls = { version = "0.23", default-features = false, features = ["ring", "std"]` | rustls >= 0.23.27 with the aws-lc-rs provider | +1.1 KB per direction; aws-lc-rs needs a C toolchain at build time |
| `50507030` | `rust/Cargo.toml:9` | Crate feature selects rustls with *ring* (no ML-KEM); the aws-lc-rs variant gets hybrid key exchange by default: `axum-server = { version = "0.9", features = ["tls-rustls-ring"` | rustls >= 0.23.27 with the aws-lc-rs provider | +1.1 KB per direction; aws-lc-rs needs a C toolchain at build time |
| `fe9efddc` | `rust/src/main.rs:2` | rustls uses the *ring* provider, which has no ML-KEM (no hybrid key exchange possible): `rustls::crypto::ring::default_provider` | rustls >= 0.23.27 with the aws-lc-rs provider | +1.1 KB per direction; aws-lc-rs needs a C toolchain at build time |
| `e6b2663a` | `py/app.py:21` | TLS capped below 1.3: `maximum_version = ssl.TLSVersion.TLSv1_2` | Allow TLS 1.3 | none (TLS 1.3 saves a round trip) |
| `9f0e7cae` | `deploy/kms.tf:3` | Cloud KMS asymmetric key with a classical spec: `customer_master_key_spec = "ECC_NIST_P256` | New ML-DSA / ML-KEM KMS key (AWS KMS, Google Cloud KMS support both) | ML-DSA-65 signature 3,309 B |
| `9929ec4a` | `rust/src/main.rs:3` | Code issues X.509 certificates (classical signature unless configured): `rcgen::` | Private PKI: ML-DSA-44/65 certificates (RFC 9881) where every verifier supports them; public web PKI: keep ECDSA | about +5-7 KB per handshake chain with ML-DSA-44/65 |

## 3. Blocked by the ecosystem (report only)
Quantum-vulnerable, with no deployable PQ replacement for this context yet. Track these; do not force them.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `a93c6bc3` | `deploy/Dockerfile:2` | SSH key generation with a classical signature algorithm: `ssh-keygen -t rsa` | Keep Ed25519 now; mldsa44-ed25519 once every peer runs OpenSSH >= 10.6 | signature 64 B -> about 2.5 KB |
| `722106ba` | `deploy/nginx.conf:8` | Certificate or public-key pinning (will break when the peer rotates to a PQ certificate): `Public-Key-Pins` | Pin to a CA or a set of keys and include the planned PQ key | none |
| `19633252` | `java/Crypto.java:9` | ECDSA key generation: `KeyPairGenerator.getInstance("EC"` | ML-DSA-65 (or composite ML-DSA + ECDSA, RFC 10073) for keys you control; keep classical where peers can't verify PQ | sig 3,309 B, pk 1,952 B; verify is cheap, signing about 12x Ed25519 |
| `bb7a140e` | `node/server.js:14` | JWT/JWS signed with RSA/ECDSA/EdDSA: `algorithm: 'RS256` | Keep ES256/EdDSA; plan ML-DSA-44 (RFC 9964) when your JWT library supports it; HS256 where issuer and verifier are the same service | 64 B -> 2,420 B signature; signing about 7x Ed25519 CPU |
| `2ad14fdd` | `py/app.py:16` | RSA key generation: `rsa.generate_private_key` | ML-DSA-65 (or composite ML-DSA + ECDSA, RFC 10073) for keys you control; keep classical where peers can't verify PQ | sig 3,309 B, pk 1,952 B; verify is cheap, signing about 12x Ed25519 |

## 4. Classical weaknesses (fix regardless of quantum)

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `51a214f7` | `go/server.go:22` | MD5 (classically broken): `md5.Sum(` | SHA-256 (or SHA-3/BLAKE2) | none |
| `1209d837` | `java/Crypto.java:6` | SHA-1 (classically broken for collisions): `getInstance("SHA-1"` | SHA-256 (or SHA-3/BLAKE2) | none |
| `5b8925e7` | `java/Crypto.java:7` | ECB mode (leaks plaintext structure): `AES/ECB` | AES-256-GCM or ChaCha20-Poly1305 | none |
| `0a4fe22a` | `node/server.js:10` | Broken or legacy cipher: `des-ede3` | AES-256-GCM or ChaCha20-Poly1305 | none |
| `9ebb47b0` | `py/app.py:12` | MD5 used for password hashing: `hashlib.md5` | Argon2id with rehash-on-login | none |

## 5b. In test code (not counted above)
Usually deliberate; listed so nothing is hidden.

- `9b6bb311` `go/server_test.go:29` TLS certificate verification disabled (classical: active MITM possible today): `InsecureSkipVerify: true`
- `8f6005fd` `go/server_test.go:19` Code issues X.509 certificates (classical signature unless configured): `x509.CreateCertificate(`
- `63b25dc0` `go/server_test.go:16` ECDSA key generation: `ecdsa.GenerateKey(`

## 6. Already fine (no PQ change needed)

- **AES/ChaCha20**: 1 site(s), e.g. `java/Crypto.java:8`. Modern symmetric encryption (no PQ change needed).
- **CSPRNG**: 1 site(s), e.g. `go/server.go:5`. Cryptographic random number generator.
- **SHA-2/SHA-3**: 1 site(s), e.g. `go/server.go:26`. Modern hash (no PQ change needed).

## 7. Coverage and limits

- Full rules: go (2 files), java (1 files), javascript (2 files), python (2 files), rust (1 files)
- **Not covered (generic patterns only):** elixir (1 files). Crypto in these files may be missed; review by hand or run a language-specific scanner.
- Config scanned: nginx, HAProxy, Caddy, Envoy, OpenSSL, sshd/ssh, Java security properties, Dockerfiles, Terraform, manifests.
- Not inspected: binaries, vendored/third-party dirs, git-ignored files, runtime configuration outside the repo (load balancers, CDN, cloud consoles), and the crypto inside dependencies.
- Runtime facts detected: go 1.24, node 22.20
- Pattern-based scan: expect some false positives; every finding has a file:line to confirm.
