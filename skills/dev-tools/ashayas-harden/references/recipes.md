# Migration recipes

Load only the section you need. Every recipe keeps classical peers working.

## Minimum versions with hybrid TLS by default

| Runtime | Hybrid X25519MLKEM768 by default from | Notes |
|---|---|---|
| OpenSSL | 3.5 | Default keyshares are X25519MLKEM768 + X25519. nginx, HAProxy, Node, Python `ssl` and Ruby inherit this when linked to 3.5+ |
| Go `crypto/tls` | 1.24 | Used only when `CurvePreferences` is nil or contains `tls.X25519MLKEM768`. `GODEBUG=tlsmlkem=0` turns it off |
| rustls | 0.23.27 (aws-lc-rs provider) | The *ring* provider has no ML-KEM, and `crypto::ring::default_provider()` is deprecated from 0.23.48 |
| Node.js | 22.20.0 and 24.5.0 (bundled OpenSSL 3.5) | Earlier 22.x/24.x lines use OpenSSL 3.0 and stay classical |
| Java | JDK 27 (JEP 527) | JDK 24 added ML-KEM/ML-DSA APIs (JEP 496/497) but not hybrid TLS |
| OpenSSH | 10.0 (`mlkem768x25519-sha256`) | Available since 9.9. 10.1 warns when the KEX is classical |
| Caddy | any build on Go 1.24+ | Curve name `x25519mlkem768` |
| Cloudflare edge | on by default for visitors | Origin connections are configured separately |

PQ primitives for application code: Go `crypto/mlkem` (1.24); pyca/cryptography 48+ (ML-KEM,
ML-DSA on OpenSSL 3.5+) and 49+ (ML-DSA X.509); .NET 10 (`MLKem`, `MLDsa`, `SlhDsa`); JDK 24+
(`KEM`, `KeyPairGenerator("ML-DSA")`); Node `crypto` / WebCrypto with OpenSSL 3.5; AWS KMS and
Google Cloud KMS (ML-DSA and ML-KEM key specs).

## TLS key exchange (auto)

The safe change is to **unpin**: remove a classical-only group list so the library default,
which is hybrid on current versions and unchanged on older ones, applies. `pqapply.py` does this.

- nginx: `ssl_ecdh_curve auto;` (or `X25519MLKEM768:X25519:prime256v1` once you've confirmed OpenSSL 3.5+;
  older OpenSSL builds fail to start on unknown names). Verify by logging `$ssl_curve`.
- Go: add `tls.X25519MLKEM768` to `CurvePreferences`, or delete the field (Go ≥ 1.24).
- Node: `ecdhCurve: 'auto'`, or drop the option.
- OpenSSL config / HAProxy / Caddy: remove the `Groups` / `curves` line.
- JDK: remove the `jdk.tls.namedGroups` override (JDK 27+), or list `X25519MLKEM768` first.
- Python `ssl`: remove `set_ecdh_curve(...)`. It accepts only one curve, which blocks the hybrid.
- Pins that list only P-384/P-521 usually mean CNSA intent. Ask, then use `SecP384r1MLKEM1024`.
- Capped at TLS 1.2: raise the max to 1.3. Hybrid groups exist only in 1.3.

Check a live endpoint with `openssl s_client -groups X25519MLKEM768 -connect host:443` (OpenSSL 3.5+).
The output shows `Negotiated TLS1.3 group: X25519MLKEM768`.

## rustls / Rust (needs approval: build dependency)

- `pqapply.py --approve <id>` does the axum-server switch. Verified on a real axum-server 0.9 / rustls 0.23.46
  app: after the switch, an OpenSSL 3.6 client negotiates X25519MLKEM768, and an X25519-only client still connects.
  Cargo regenerates Cargo.lock on the next build or test (adds aws-lc-rs and aws-lc-sys).
- Cargo features: `axum-server` `tls-rustls-ring` → `tls-rustls`; `reqwest`/`hyper-rustls`/`tokio-rustls`
  → their aws-lc-rs feature. `rustls` `features=["ring"]` → default features.
- Code: replace `rustls::crypto::ring::default_provider()` with `rustls::crypto::aws_lc_rs::default_provider()`.
- `cargo update -p rustls` to at least 0.23.27. aws-lc-rs needs a C compiler and CMake at build time.
  Check that CI images and cross-compile targets have them.

## SSH (auto for pinned configs)

- Comment out a classical-only `KexAlgorithms` line, or prepend `mlkem768x25519-sha256,`. OpenSSH
  rejects unknown names, so prepend only on 9.9+. Validate with `sshd -t`.
- Keep Ed25519 host and user keys. `ssh-keygen -t mldsa44-ed25519` needs OpenSSH ≥ 10.6 on every peer.

## App-level encryption (needs approval: data migration)

1. Add a versioned envelope: `{v:2, kem:"X25519MLKEM768", enc, ct}`, and keep decrypting v1.
2. Encrypt new data with a hybrid KEM and an AEAD from a vetted library:
   - Go: `crypto/mlkem` plus `crypto/ecdh` X25519, combined with HKDF-SHA256 over both shared
     secrets and both ciphertexts, then AES-256-GCM. Prefer a library's X-Wing or HPKE-PQ implementation
     if you already depend on one.
   - Python: `cryptography` ≥ 48 `MLKEM768PrivateKey` plus `X25519PrivateKey`, HKDF, then `AESGCM`.
   - Swift (iOS/macOS 26+): CryptoKit `HPKE` with ciphersuite `.XWingMLKEM768X25519_SHA256_AES_GCM_256`, or `XWingMLKEM768X25519` directly. Keep the Curve25519 path for peers on older OS versions and negotiate per peer.
   - Java 24+: `KEM.getInstance("ML-KEM")` plus `KeyAgreement("X25519")`. .NET 10: `MLKem` plus `ECDiffieHellman`.
   - Or move to a cloud KMS envelope: data keys under a KMS symmetric key, so no public-key crypto sits in the data path.
3. Re-encrypt old records in a background job, then remove the v1 write path. Keep v1 decrypt until
   the backfill is verified.

Never write your own combiner from scratch when a library offers one. If none does, the HKDF
construction above is the minimum: bind both ciphertexts and public keys into the KDF input.

## Signatures and tokens (mostly report-only)

- JWT: keep ES256/EdDSA while tokens are short-lived. If issuer and verifier are the same service,
  HS256 with a 256-bit secret is already quantum-safe. Introducing it needs dual-verify during the
  switch (accept old and new until the old tokens expire).
- ML-DSA JOSE (RFC 9964): adopt only when both your signer and every verifier library support it.
  Publish both keys in the JWKS, sign new tokens with ML-DSA, and verify both.
- Private PKI: issue ML-DSA-65 or composite certificates only after confirming every client can
  verify them (OpenSSL 3.5+, rustls 0.23.44+ with aws-lc-rs, pyca 49+). Browsers can't yet.
- KMS: create a new key with `ML_DSA_65` (AWS) or an ML-DSA algorithm (Google Cloud). Dual-sign or
  dual-verify through the rollover. Never delete the old key until every stored signature has been
  re-signed or has expired.

## Classical fixes (needs approval when data is persisted)

- Passwords: verify with the old hash, then rehash with Argon2id on successful login. Never bulk-convert.
- MD5/SHA-1 as an identifier or cache key: may stay (say so), or change to SHA-256 when nothing persisted depends on it.
- 3DES/RC4/ECB at rest: decrypt with the old cipher, re-encrypt with AES-256-GCM; version the format.
- Disabled certificate verification: supply the private CA (`ca=` / `sslrootcert`, `verify-full`).
