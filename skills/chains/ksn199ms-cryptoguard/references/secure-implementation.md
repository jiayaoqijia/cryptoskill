# Secure Cryptographic Implementation Patterns (11 Languages)

## 1. Cross-Language Rules

- **Authenticated encryption:** Prefer `AES-256-GCM` or `ChaCha20-Poly1305` with fresh CSPRNG 96-bit nonces (or counter-based nonces / `XChaCha20-Poly1305` / `AES-GCM-SIV`).
- **CSPRNG:** Use OS-backed CSPRNG APIs exclusively.
- **Password hashing:** Prefer `Argon2id` (`m >= 19 MiB, t >= 2, p >= 1`), fallback `scrypt` or `PBKDF2-HMAC-SHA256` (`>= 600,000` iterations).
- **Certificate verification:** Never disable hostname checks or chain validation in production HTTP/TLS clients.
- **Timing safety:** Always use constant-time equality checks for MACs, HMACs, and signature digests.

## 2. Language-Specific Guidance and Boundaries

| Language | Recommended Standard/Vetted Libraries | Secure Randomness | Common Anti-Patterns to Flag |
|---|---|---|---|
| **Python** | `cryptography` (pyca), `argon2-cffi`, `PyNaCl` | `secrets.token_bytes()` / `os.urandom()` | `random.*` for secrets; `AES.MODE_ECB`; `hashlib.md5`/`sha1` for passwords/auth; `requests(..., verify=False)`; `ssl._create_unverified_context` |
| **JavaScript / TypeScript** | Built-in `node:crypto` / Web Crypto API (`crypto.subtle`), `argon2` | `crypto.randomBytes()` / `crypto.getRandomValues()` | `Math.random()` for tokens/keys; `crypto.createCipher` (deprecated/weak KDF); `aes-128-ecb`; `NODE_TLS_REJECT_UNAUTHORIZED=0` / `rejectUnauthorized: false` |
| **Java** | Standard JCA (`SunJCE` / BouncyCastle LTS), Tink | `SecureRandom.getInstanceStrong()` / default `new SecureRandom()` | `Cipher.getInstance("AES")` (defaults to ECB in SunJCE!); `"DES"`, `"DESede"`, `"RC4"`; `java.util.Random`; permissive `X509TrustManager` / `HostnameVerifier` returning `true` |
| **Go** | `crypto/*`, `golang.org/x/crypto`, `crypto/mlkem` (Go 1.24+) | `crypto/rand.Read()` | `math/rand` for keys/nonces; `InsecureSkipVerify: true`; `MinVersion: tls.VersionTLS10`; `crypto/md5` or `crypto/des` |
| **Rust** | `ring`, `RustCrypto` (`aes-gcm`, `chacha20poly1305`, `sha2`, `argon2`, `ml-kem`), `rustls` | `rand::rngs::OsRng` / `getrandom` | Custom `unsafe` crypto; `rand::thread_rng` vs explicit `OsRng` for keys (verify); `danger_accept_invalid_certs(true)`; weak `ecb` crates |
| **C** | OpenSSL 3.x+ (`EVP_*`), libsodium (`crypto_aead_*`), mbedTLS | `RAND_bytes()` (OpenSSL), `randombytes_buf()` (libsodium), `getrandom()` | `rand()`/`srand()`; deprecated OpenSSL `AES_encrypt()` / `DES_*`; `EVP_aes_128_ecb()`; `SSL_CTX_set_verify(SSL_VERIFY_NONE)`; `memcmp` on MACs (`CRYPTO_memcmp`) |
| **C++** | OpenSSL 3.x+, libsodium, Botan 3.x, Crypto++ (carefully vetted) | Same as C / Botan `AutoSeeded_RNG` | `std::rand()`, `mt19937` for keys/IVs; raw C pointers leaking key buffers without `OPENSSL_cleanse` / `sodium_memzero` |
| **C# (.NET)** | `System.Security.Cryptography` (`AesGcm`, `ChaCha20Poly1305`, `RandomNumberGenerator`, `Rfc2898DeriveBytes` with SHA256+) | `RandomNumberGenerator.Fill()` | `System.Random` for tokens; `Aes.Create()` with `CipherMode.ECB`; `MD5.Create()` / `SHA1.Create()` for security; `ServerCertificateCustomValidationCallback = (_, _, _, _) => true` |
| **PHP** | `sodium_*` (libsodium built-in since PHP 7.2), `password_hash(..., PASSWORD_ARGON2ID)`, `openssl_*` (carefully parameterized) | `random_bytes()` / `random_int()` | `rand()`/`mt_rand()`/`uniqid()`; `md5()`/`sha1()` for passwords; `openssl_encrypt(..., 'aes-128-ecb')`; `CURLOPT_SSL_VERIFYPEER => false` |
| **Ruby** | `OpenSSL::Cipher` (GCM mode), `RbNaCl`, `BCrypt` / `Argon2` | `SecureRandom.random_bytes()` | `Random.rand` for secrets; `OpenSSL::Cipher.new('AES-128-ECB')`; `Digest::MD5`/`SHA1` for auth; `OpenSSL::SSL::VERIFY_NONE` |

## 3. Unsupported Languages and Limitations

Languages outside the 11 above (for example: **Kotlin, Swift, Scala, Elixir/Erlang, Haskell, Dart, Solidity/Move, Assembly, COBOL, Terraform/Bicep HCL beyond basic TLS settings**) currently have **no automated rule packs in `rules/`**. When auditing unsupported languages:
- Explicitly disclose the gap in `coverage_limitations` in inventories and reports.
- Perform cautious manual inspection using universal cryptographic principles (`cryptography-fundamentals.md`) or recommend language-native analyzers without claiming automated rule coverage.
