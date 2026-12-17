# Secure Cryptographic Implementation Patterns (14 Languages)

## 1. Cross-Language Rules

- **Authenticated encryption:** Prefer `AES-256-GCM` or `ChaCha20-Poly1305` with fresh CSPRNG 96-bit nonces (or counter-based nonces / `XChaCha20-Poly1305` / `AES-GCM-SIV`).
- **CSPRNG:** Use OS-backed CSPRNG APIs exclusively.
- **Password hashing:** Prefer `Argon2id` (`m >= 19 MiB, t >= 2, p >= 1`), fallback `scrypt` or `PBKDF2-HMAC-SHA256` (`>= 600,000` iterations).
- **Certificate verification:** Never disable hostname checks or chain validation in production HTTP/TLS clients.
- **Timing safety:** Always use constant-time equality checks for MACs, HMACs, and signature digests.

## 2. Language-Specific Guidance and Boundaries

| Language | Recommended Standard/Vetted Libraries | Secure Randomness | Common Anti-Patterns to Flag |
|---|---|---|---|
| **Python** | `cryptography` (pyca), `argon2-cffi`, `PyNaCl` | `secrets.token_bytes()` / `os.urandom()` | `random.*` for secrets; `AES.MODE_ECB`; `hashlib.md5`/`sha1` for passwords/auth; `requests(..., verify=False)`; `ssl._create_unverified_context`; `verify_signature=False` JWTs |
| **JavaScript / TypeScript** | Built-in `node:crypto` / Web Crypto API (`crypto.subtle`), `argon2` | `crypto.randomBytes()` / `crypto.getRandomValues()` | `Math.random()` for tokens/keys; `crypto.createCipher` (deprecated/weak KDF); `aes-128-ecb`; `rejectUnauthorized: false` |
| **Java** | Standard JCA (`SunJCE` / BouncyCastle LTS), Tink | `new SecureRandom()` | `Cipher.getInstance("AES")` (defaults to ECB!) or `"AES/ECB/..."`; `"DES"`, `"DESede"`, `"RC4"`; `java.util.Random`; static `IvParameterSpec`; `RSA < 2048` |
| **Kotlin** | JCA (`AES/GCM/NoPadding`), Jetpack `EncryptedSharedPreferences`, Tink | `SecureRandom()` | `Cipher.getInstance("AES/ECB/...")`; static `IvParameterSpec(byteArrayOf(...))`; `parseClaimsJwt()`; hardcoded secrets |
| **Swift** | Apple `CryptoKit` (`AES.GCM`, `ChaChaPoly`, `SHA256`) | `SecRandomCopyBytes` / `SymmetricKey(size: .bits256)` | CommonCrypto `kCCOptionECBMode` / `kCCAlgorithmDES`; `Insecure.MD5`/`SHA1`; fixed `AES.GCM.Nonce`; unconditional `URLCredential(trust: ...)` |
| **Dart / Flutter** | `cryptography` package (`AesGcm`), PointyCastle `GCMBlockCipher`, `encrypt` (`AESMode.gcm`) | `Random.secure()`, `IV.fromSecureRandom(12)` | `AESMode.ecb`, `ECBBlockCipher`, `IV.fromLength(16)` (all-zero IV!), `IV.fromUtf8(...)`, `JWT.decode(...)`, `badCertificateCallback => true` |
| **Go** | `crypto/*`, `golang.org/x/crypto`, `crypto/mlkem` (Go 1.24+) | `crypto/rand.Read()` | `math/rand` for keys/nonces; `InsecureSkipVerify: true`; `MinVersion: tls.VersionTLS10`; `crypto/md5` or `crypto/des` |
| **Rust** | `ring`, `RustCrypto` (`aes-gcm`, `chacha20poly1305`, `sha2`, `argon2`, `ml-kem`), `rustls` | `rand::rngs::OsRng` / `getrandom` | Custom `unsafe` crypto; `danger_accept_invalid_certs(true)`; weak `ecb`/`des` crates |
| **C / C++** | OpenSSL 3.x+ (`EVP_*`), libsodium (`crypto_aead_*`), Botan 3.x | `RAND_bytes()`, `randombytes_buf()` | `rand()`/`std::rand()`; `EVP_aes_*_ecb()`; `EVP_des_*`; `SSL_CTX_set_verify(SSL_VERIFY_NONE)` |
| **C# (.NET)** | `System.Security.Cryptography` (`AesGcm`, `ChaCha20Poly1305`) | `RandomNumberGenerator.Fill()` | `System.Random`; `CipherMode.ECB`; `MD5.Create()` / `SHA1.Create()`; `ServerCertificateCustomValidationCallback = ... => true` |
| **PHP** | `sodium_*`, `password_hash(..., PASSWORD_ARGON2ID)` | `random_bytes()` / `random_int()` | `rand()`/`mt_rand()`; `md5()`/`sha1()` for passwords; `aes-128-ecb`; `CURLOPT_SSL_VERIFYPEER => false` |
| **Ruby** | `OpenSSL::Cipher` (GCM mode), `RbNaCl`, `Argon2` | `SecureRandom.random_bytes()` | `Random.rand`; `OpenSSL::Cipher.new('aes-128-ecb')`; `Digest::MD5`/`SHA1`; `OpenSSL::SSL::VERIFY_NONE` |

## 3. Unsupported Languages and Limitations

Languages outside the 14 above (for example: **Scala, Elixir/Erlang, Haskell, Solidity/Move, Assembly, COBOL**) currently have **no automated rule packs in `rules/`**. When auditing unsupported languages:
- Explicitly disclose the gap in `coverage_limitations` in inventories and reports.
- Perform cautious manual inspection using universal cryptographic principles (`cryptography-fundamentals.md`) without claiming automated rule coverage.
