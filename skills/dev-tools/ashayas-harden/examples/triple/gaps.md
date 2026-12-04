# Quantum-readiness report: triple

**Verdict:** 3 crypto usage sites, 3 quantum-vulnerable. 0 can be fixed automatically now, 2 need sign-off, 1 are blocked by the ecosystem (report only). 0 classical weaknesses, 0 secrets in the repo.

Scanned 12 files. Generated 2026-12-03 by pqscan 0.1.0. Read-only: nothing in the repo was changed.

## 1. Fix now (safe to auto-apply)
Run `pqapply.py` on a branch, then the repo's tests.

_None._

## 2. Needs your sign-off
Real PQ gains, but they touch stored data, keys, runtimes or peers. Approve by ID.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `22420719` | `Cargo.toml:14` | Crate feature selects rustls with *ring* (no ML-KEM); the aws-lc-rs variant gets hybrid key exchange by default: `axum-server = { version = "0.9", features = ["tls-rustls-ring"` | rustls >= 0.23.27 with the aws-lc-rs provider | +1.1 KB per direction; aws-lc-rs needs a C toolchain at build time |
| `174ff562` | `src/certs.rs:44` (+5 more in file) | Code issues X.509 certificates (classical signature unless configured): `rcgen::` | Private PKI: ML-DSA-44/65 certificates (RFC 9881) where every verifier supports them; public web PKI: keep ECDSA | about +5-7 KB per handshake chain with ML-DSA-44/65 |

## 3. Blocked by the ecosystem (report only)
Quantum-vulnerable, with no deployable PQ replacement for this context yet. Track these; do not force them.

| ID | Where | Finding | Recommended | Overhead |
|---|---|---|---|---|
| `4d213f4a` | `web/app.js:785` | WebRTC/DTLS transport: no deployable PQ key exchange in browsers' DTLS yet: `RTCPeerConnection` | Report only | n/a |

## 4. Classical weaknesses (fix regardless of quantum)

_None._

## 6. Already fine (no PQ change needed)

_None._

## 7. Coverage and limits

- Full rules: javascript (1 files), rust (9 files)
- Config scanned: nginx, HAProxy, Caddy, Envoy, OpenSSL, sshd/ssh, Java security properties, Dockerfiles, Terraform, manifests.
- Not inspected: binaries, vendored/third-party dirs, git-ignored files, runtime configuration outside the repo (load balancers, CDN, cloud consoles), and the crypto inside dependencies.
- Runtime facts detected: ring 0.17.14, rustls 0.23.46
- Pattern-based scan: expect some false positives; every finding has a file:line to confirm.
