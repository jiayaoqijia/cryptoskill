# Cryptographic Detection Rules (`rules/`)

All YAML rules in this directory are **original Apache-2.0 Semgrep CE-compatible rules** authored specifically for **CryptoGuard**. They do **not** copy proprietary third-party rulesets.

## Supported Languages (14)

| Directory | Language | Primary Focus |
|---|---|---|
| `common/` | Infra / Config / Generic | Deprecated TLS 1.0/1.1, SSLv3, weak cipher strings, JWT bypasses, URI credentials |
| `python/` | Python | `random` vs `secrets`, ECB mode, MD5/SHA-1, `verify=False`, legacy DES |
| `javascript/` | JavaScript | `Math.random()`, `createCipher`, ECB mode, `rejectUnauthorized: false`, MD5/SHA-1 |
| `typescript/` | TypeScript | Node/Web Crypto pitfalls, deprecated `createCipher`, `rejectUnauthorized: false` |
| `java/` | Java | `Cipher.getInstance("AES")` and `"AES/ECB/..."` (PKCS5/PKCS7/NoPadding), DES/RC4, `java.util.Random` |
| `go/` | Go | `math/rand`, `InsecureSkipVerify: true`, `MinVersion: tls.VersionTLS10/11`, `crypto/md5`/`des`/`rc4` |
| `rust/` | Rust | `danger_accept_invalid_certs(true)`, `Md5`/`Sha1`, ECB/DES crates |
| `c/` | C | `rand()`, `EVP_aes_*_ecb()`, `EVP_des_*`, `EVP_md5()`, `SSL_VERIFY_NONE` |
| `cpp/` | C++ | `std::rand()`, OpenSSL ECB/DES, `SSL_VERIFY_NONE` |
| `csharp/` | C# (.NET) | `CipherMode.ECB`, `MD5.Create()`, `SHA1.Create()`, `System.Random`, cert validation bypass |
| `php/` | PHP | `md5()`/`sha1()`, `rand()`/`mt_rand()`, ECB mode, `CURLOPT_SSL_VERIFYPEER => false` |
| `ruby/` | Ruby | `OpenSSL::Cipher` ECB, `Digest::MD5`/`SHA1`, `Random.rand`, `VERIFY_NONE` |
| `kotlin/` | Kotlin / Android | JCA AES/ECB, fixed `IvParameterSpec`, weak RSA keys, `.parseClaimsJwt()` |
| `swift/` | Swift / Apple | CommonCrypto `kCCOptionECBMode`/DES, CryptoKit `Insecure.MD5`/`SHA1`, TLS trust bypass |
| `dart/` | Dart / Flutter | `AESMode.ecb`, `ECBBlockCipher`, zero/fixed `IV.fromLength`/`IV.fromUtf8`, `badCertificateCallback`, `JWT.decode` |

## Usage

Run CryptoGuard's built-in scanner directly (zero external binaries required):

```bash
python scripts/cryptoguard.py scan <target-dir> --output-dir reports/
```

Or run optional Semgrep CE with `rules/`:

```bash
semgrep scan --config rules/ --json --json-output semgrep-raw.json <target-dir>
python scripts/normalize_findings.py --format semgrep --input semgrep-raw.json --output findings.json
```

## Important Limitations

1. **Context classification:** Ambiguous matches (e.g., `MD5`/`SHA-1`, `random`/`Math.random()`, `jwt.decode` without explicit claims options) are classified as `needs_investigation` unless security-sensitive context is confirmed.
2. **Unsupported languages:** Languages outside the 14 above (e.g., Elixir, Scala, Solidity) lack automated rule packs here and must be reviewed manually with explicit `coverage_limitations` disclosure.
