# Cryptographic Detection Rules (`rules/`)

All YAML rules in this directory are **original Apache-2.0 Semgrep CE-compatible rules** authored specifically for this project. They do **not** copy proprietary third-party rulesets.

## Supported Languages (11)

| Directory | Language | Primary Focus |
|---|---|---|
| `common/` | Infra / Config (YAML, Nginx, generic) | Deprecated TLS 1.0/1.1, SSLv3, weak cipher strings |
| `python/` | Python | `random` vs `secrets`, ECB mode, MD5/SHA-1, `verify=False`, legacy DES |
| `javascript/` | JavaScript | `Math.random()`, `createCipher`, ECB mode, `rejectUnauthorized: false`, MD5/SHA-1 |
| `typescript/` | TypeScript | Same Node/Web Crypto pitfalls with TS syntax patterns |
| `java/` | Java | Bare `Cipher.getInstance("AES")` (defaults to ECB), DES/RC4, `java.util.Random`, `TrustManager` bypass |
| `go/` | Go | `math/rand`, `InsecureSkipVerify: true`, `MinVersion: tls.VersionTLS10/11`, `crypto/md5`/`des`/`rc4` |
| `rust/` | Rust | `danger_accept_invalid_certs(true)`, `Md5`/`Sha1`, ECB/DES crates |
| `c/` | C | `rand()`, `EVP_aes_*_ecb()`, `EVP_des_*`, `EVP_md5()`, `SSL_VERIFY_NONE` |
| `cpp/` | C++ | `std::rand()`, OpenSSL ECB/DES, `SSL_VERIFY_NONE` |
| `csharp/` | C# (.NET) | `CipherMode.ECB`, `MD5.Create()`, `SHA1.Create()`, `System.Random`, cert validation bypass |
| `php/` | PHP | `md5()`/`sha1()`, `rand()`/`mt_rand()`, ECB mode, `CURLOPT_SSL_VERIFYPEER => false` |
| `ruby/` | Ruby | `OpenSSL::Cipher` ECB, `Digest::MD5`/`SHA1`, `Random.rand`, `VERIFY_NONE` |

## Usage with Semgrep CE (Optional)

```bash
semgrep scan --config rules/ --json --json-output semgrep-raw.json <target-dir>
python scripts/normalize_findings.py --format semgrep --input semgrep-raw.json --output findings.json
```

## Important Limitations

1. **Static pattern matching requires contextual verification:** Every match is classified as `suspected_pattern` until code-review context confirms data sensitivity, reachability, and security boundary impact.
2. **Unsupported languages:** Languages outside the 11 above (e.g., Kotlin, Swift, Dart, Elixir, Solidity) lack automated rule packs here and must be reviewed manually with explicit `coverage_limitations` disclosure.
