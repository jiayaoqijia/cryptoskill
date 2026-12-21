# Other stacks: PHP, Ruby, C/C++, mobile, serverless/edge

The pattern is the same everywhere: **TLS PQ comes from the TLS library (usually OpenSSL 3.5+)**, so upgrade the runtime/image and remove group overrides; **app-level PQ** needs a language binding to a vetted library, and if none exists yet, use agility + `TODO(pqc)`.

## PHP

- TLS: PHP streams and cURL use the linked OpenSSL/libcurl; the base image decides. Check `php -i | grep -i "openssl\|curl"`. Remove `ecdh_curve` stream-context options that pin a classical curve.
- App crypto: `openssl_*` functions (OpenSSL), `sodium_*` (libsodium; no ML-KEM/ML-DSA in core as of Dec 2026). Check whether your PHP version exposes PQ algorithms through `openssl_*` before relying on it; otherwise `TODO(pqc)`.
- Symmetric: `sodium_crypto_aead_xchacha20poly1305_ietf_*` or `openssl_encrypt('aes-256-gcm', ...)`. Passwords: `password_hash(..., PASSWORD_ARGON2ID)`. Remove `mcrypt`, `md5()`/`sha1()` for security, `openssl_public_encrypt` for new designs.
- JWT: `firebase/php-jwt`, `lcobucci/jwt`, `web-token/jwt-framework`: check ML-DSA support.
- Grep: `openssl_public_encrypt`, `openssl_sign(... OPENSSL_ALGO_SHA256)`, `openssl_pkey_new(['private_key_type' => OPENSSL_KEYTYPE_RSA`, `sodium_crypto_box`, `phpseclib\Crypt\RSA`, `'RS256'`, `md5(`, `sha1(`, `MCRYPT_`.

## Ruby

- TLS: `OpenSSL::SSL::SSLContext` uses the linked OpenSSL. Remove `ecdh_curves =` / `ecdh_curve=` overrides or put `X25519MLKEM768` first (`ctx.groups =` / `ecdh_curves=` depending on the `openssl` gem version).
- App crypto: the `openssl` gem exposes what OpenSSL provides; PQ key types via `OpenSSL::PKey` depend on gem + OpenSSL version. Check before relying; otherwise `TODO(pqc)`.
- Rails: `ActiveRecord::Encryption` (AES-256-GCM, keys from credentials; symmetric, fine), `MessageVerifier`/`MessageEncryptor` (HMAC / AES-GCM; fine). Check `config.active_record.encryption` key derivation and where `master.key` lives (report, don't print).
- Grep: `OpenSSL::PKey::RSA`, `OpenSSL::PKey::EC`, `public_encrypt`, `OpenSSL::Digest::MD5`, `Digest::SHA1`, `JWT.encode(..., 'RS256')`, `RbNaCl::Box`.

## C / C++

- Use OpenSSL 3.5+ EVP APIs (`EVP_PKEY_encapsulate`/`EVP_PKEY_decapsulate` with `"ML-KEM-768"`, `EVP_DigestSign` with `"ML-DSA-65"` or `"SLH-DSA-SHA2-128s"`), BoringSSL, or AWS-LC. Never call low-level/deprecated APIs (`RSA_public_encrypt`, `ECDH_compute_key`).
- TLS: `SSL_CTX_set1_groups_list(ctx, "X25519MLKEM768:X25519:P-256")` or leave defaults. Remove `SSL_CTX_set1_curves_list` calls that pin classical curves.
- OpenSSL 3.0–3.4 + oqs-provider: prototype only (oqs-provider/liboqs aren't for production). Upgrade to 3.5+ instead.
- Embedded (mbedTLS, wolfSSL): wolfSSL has native ML-KEM/ML-DSA; mbedTLS: check current release. Constrained devices: check RAM/flash for PQ key and signature sizes.
- Grep: `RSA_`, `EVP_PKEY_RSA`, `EVP_PKEY_EC`, `EVP_PKEY_X25519`, `ECDH_`, `DH_`, `DSA_`, `SSL_CTX_set1_curves`, `SSL_CTX_set_tmp_ecdh`, `MD5(`, `SHA1(`, `DES_`, `EVP_des_`, `EVP_rc4`, `EVP_aes_128_ecb`.

## Mobile

- **iOS/macOS (Swift):** URLSession TLS hybrid PQ support depends on the OS version (Apple added hybrid ML-KEM to TLS in its 2025 OS releases; check current docs). CryptoKit added ML-KEM and ML-DSA (and X-Wing) APIs in its 2025 OS releases; gate with `if #available(...)` and keep the classical path for older OS versions + `TODO(pqc)`. Check the current CryptoKit documentation for names.
- **Android (Kotlin/Java):** TLS via Conscrypt/BoringSSL in the OS (Android-version dependent). App-level PQ via Bouncy Castle or Tink (check Tink's PQ status). Older devices won't get PQ TLS from the OS; consider that when estimating coverage.
- **Certificate/public-key pinning** in apps: pinning ties you to specific keys; a future PQ cert rollout will need app updates. Note it in the report.
- **Flutter/React Native:** TLS from the platform; app crypto via platform channels to CryptoKit/Conscrypt or vetted native libs.

## Serverless and edge

- AWS Lambda / Cloud Functions / Azure Functions: TLS library comes from the managed runtime (Node/Python/Java versions); upgrade runtime versions and check their OpenSSL.
- Cloudflare Workers / Deno / Bun / Vercel Edge: outbound `fetch` TLS is run by the platform (Cloudflare uses PQ hybrid by default); WebCrypto PQ availability varies by runtime; feature-detect.


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
