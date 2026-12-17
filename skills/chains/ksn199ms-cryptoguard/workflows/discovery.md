# Workflow: Cryptographic Asset Discovery (Module 1)

**Load references:** [references/architecture.md](../references/architecture.md), [references/secure-implementation.md](../references/secure-implementation.md), and relevant `rules/<language>/`.

## 1. Pre-Check & Authorization
1. Confirm whether inspection is local/offline or includes remote endpoints.
2. If any remote/cloud targets are included, validate scope via `python scripts/validate_scope.py --scope <manifest.yaml>`.
3. Record all repository directories excluded (e.g., `node_modules`, `.venv`, vendored binaries).

## 2. Source Code Inspection (14 Supported Languages)
Inspect files for:
- Encryption & decryption calls, cipher modes, padding, and AEAD tags
- Cryptographic library imports (`cryptography`, `node:crypto`, `javax.crypto`, `crypto/*`, `ring`, `openssl`, `sodium_*`, `System.Security.Cryptography`, `CryptoKit`, `CommonCrypto`, `PointyCastle`, `encrypt`)
- Hashing (`SHA-*`, `MD5`, `BLAKE*`) and MACs (`HMAC`, `Poly1305`)
- Key generation, key exchange (`ECDH`, `X25519`, `ML-KEM`), and key derivation (`HKDF`, `PBKDF2`, `scrypt`, `Argon2id`)
- Digital signatures (`ECDSA`, `Ed25519`, `RSA-PSS`, `ML-DSA`, `SLH-DSA`) and JWT verification
- Random number generators (`secrets`, `os.urandom`, `crypto.randomBytes`, `SecureRandom`, `crypto/rand`, `OsRng`, `RAND_bytes`, `RandomNumberGenerator`, `random_bytes`, `Random.secure`) vs insecure PRNGs
- Certificate loading, trust stores, and TLS client/server setup

**Supported languages:** Python, JavaScript, TypeScript, Java, Go, Rust, C, C++, C#, PHP, Ruby, Kotlin, Swift, and Dart (plus `.env`, `.conf`, `.yaml` configs).  
**Unsupported languages:** Flag any files in languages outside this list (e.g., Elixir, Scala, Solidity, Haskell) under `coverage_limitations` and inspect manually without claiming automated rule coverage.

## 3. Infrastructure & Configuration Inspection
Locate and inspect (redacting all secret material):
- Web server / proxy TLS configs (`nginx.conf`, Apache `ssl.conf`, Envoy, HAProxy, Caddy)
- SSH daemon/client configurations (`sshd_config`, `ssh_config`)
- X.509 certificates (`.pem`, `.crt`, `.cer`, `.der`) — metadata only, **never print private keys**
- Dependency manifests (`requirements.txt`, `pyproject.toml`, `package-lock.json`, `pom.xml`, `go.mod`, `Cargo.lock`, `*.csproj`, `composer.json`, `Gemfile.lock`)
- KMS / database encryption / cloud encryption IaC (`Terraform`, `Kubernetes`, `CloudFormation`)

## 4. Optional Tool Execution
- Run Semgrep CE with Apache-2.0 rules if available:
  `semgrep scan --config rules/ --json --json-output semgrep-raw.json <target>`
- Run CBOMkit-theia for directory/container enrichment if available:
  `cbomkit-theia dir <target> > cbomkit-raw.json`

## 5. Output Generation
1. Populate canonical inventory conforming to [schemas/inventory.schema.json](../schemas/inventory.schema.json).
2. Validate structure: `python scripts/validate_inventory.py --inventory inventory.json`.
3. Redact outputs: `python scripts/redact_sensitive_output.py --input inventory.json --output inventory.redacted.json`.
