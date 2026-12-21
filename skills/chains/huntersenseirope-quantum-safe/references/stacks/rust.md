# Rust

Check: `cargo tree -e features -i rustls`, `cargo tree | grep -E 'ring|aws-lc|openssl|rustls|native-tls'` to see which TLS/crypto backends are actually compiled in. Many crates pull `ring` by default; `ring` has no ML-KEM.

| Feature | Where |
|---|---|
| TLS `X25519MLKEM768` | rustls 0.23.x with the **aws-lc-rs** provider. In recent 0.23 releases the group is available by default with aws-lc-rs; the `prefer-post-quantum` feature puts it first. Check `docs.rs/rustls` → `manual::defaults` for your version |
| ML-KEM primitives | `aws-lc-rs` (`kem` module, FIPS-validated in AWS-LC FIPS 3.0) |
| ML-DSA | `aws-lc-rs` (check the `unstable` / `signature` modules for your version) |
| OpenSSL-backed | `openssl` crate linked to OpenSSL 3.5+ (TLS defaults include the hybrid group) |
| RustCrypto `ml-kem`, `ml-dsa`, `slh-dsa` crates | pure Rust; check audit status and version maturity before production use |

## TLS

- With rustls: make sure the crypto provider is aws-lc-rs (`rustls = { version = "0.23", features = ["aws-lc-rs", "prefer-post-quantum"] }` where the feature exists), and that you don't build a `ClientConfig`/`ServerConfig` with an explicit `kx_groups` list that excludes `X25519MLKEM768`. `reqwest`, `hyper-rustls`, `tokio-rustls`, `tonic` pick up the provider selected by features; check `default-features` settings so `ring` doesn't win.
- With `native-tls`/`openssl`: the system OpenSSL version decides; Linux images need OpenSSL 3.5+.
- Verify with `scripts/check_tls.sh`, and in tests via `ServerConnection::negotiated_key_exchange_group()` (name may vary by version).

## ML-KEM / ML-DSA (aws-lc-rs)

Use `aws_lc_rs::kem::{DecapsulationKey, EncapsulationKey, ML_KEM_768}`: `DecapsulationKey::generate(&ML_KEM_768)`, `.encapsulation_key()`, `.encapsulate()` → `(ciphertext, shared_secret)`, `.decapsulate(ciphertext)`. Check the docs.rs page for your aws-lc-rs version for exact names and for ML-DSA's location. Gate PQ code behind a cargo feature if some build targets (e.g. wasm, some embedded) can't compile aws-lc-rs, and keep a classical path + `TODO(pqc)` there.

## Symmetric, hashes, randomness

`aws_lc_rs::aead::AES_256_GCM` / `CHACHA20_POLY1305`, or RustCrypto `aes-gcm` / `chacha20poly1305`. `sha2::Sha384`, `sha3`. `rand::rngs::OsRng` / `getrandom`. Passwords: `argon2` crate. Avoid `md5`, `sha1`, `des`, `rc4` crates in security uses.

## Grep hints

`RsaPrivateKey`, `Oaep::new`, `Pkcs1v15Encrypt`, `p256::ecdh`, `x25519_dalek`, `ed25519_dalek`, `ring::agreement`, `ring::signature::RSA_`, `ECDSA_P256`, `jsonwebtoken::Algorithm::RS256`, `kx_groups`, `crypto_box`.


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
