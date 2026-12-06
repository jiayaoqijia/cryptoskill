# Stack recipes: PQC support matrix & change patterns (checked 2026-12-05)

Use this to write `diffs` and library/runtime targets. Snippets show the *shape* of the change. Always diff against the file's real content, and mark anything tagged **(verify)** as needing a docs check before you present it as exact.

## Contents
1. Support matrix (first versions)
2. TLS servers & proxies: nginx, Apache, HAProxy, Envoy, OpenSSL config
3. Go · 4. Java/Kotlin · 5. Python · 6. Node/TypeScript · 7. Rust · 8. .NET · 9. C/C++ (OpenSSL)
10. SSH · 11. Cloud & IaC (AWS, GCP, Azure, K8s) · 12. Broken-crypto replacements

## 1. Support matrix

| Platform | PQC available from | Hybrid TLS default? | Notes |
|---|---|---|---|
| OpenSSL | **3.5.0** (LTS, 2025-04): ML-KEM, ML-DSA, SLH-DSA, hybrid groups | Yes: default keyshares X25519MLKEM768 + X25519 | 3.6 adds LMS verify; 4.x current. Distro version decides everything |
| BoringSSL | rolling (late 2024) | Yes (Chrome, Envoy, Cloudflare) | |
| AWS-LC | ML-KEM incl. **FIPS 3.0 module (#5314)** | X25519MLKEM768 supported | basis of aws-lc-rs, s2n-tls |
| Go | **1.24** crypto/mlkem | Yes (X25519MLKEM768). 1.26 adds SecP256r1MLKEM768/SecP384r1MLKEM1024 by default; **1.27** `crypto/mldsa` + ML-DSA in TLS/x509 | explicit `CurvePreferences` overrides defaults |
| Java (OpenJDK) | **JDK 24** ML-KEM (JEP 496), ML-DSA (JEP 497) | **JDK 27** (JEP 527), X25519MLKEM768 preferred; **JDK 25 LTS parity via Oct-2026 CPU**; JDK 26 none | `jdk.tls.namedGroups` |
| Bouncy Castle Java | **1.79** ML-KEM/ML-DSA/SLH-DSA | bctls hybrid (verify) | 1.81 final PKCS#8 formats |
| Bouncy Castle C# | 2.5.x (verify exact) | – | Portable.BouncyCastle is dead |
| Python `cryptography` | **49.0** with OpenSSL ≥ 3.5 (47.0 with AWS-LC/BoringSSL builds) | n/a (ssl module uses linked OpenSSL) | ML-DSA X.509 in 49; no SLH-DSA |
| Node.js | **24.7** WebCrypto + node:crypto ML-KEM/ML-DSA (needs OpenSSL 3.5) | follows bundled OpenSSL | check `process.versions.openssl` |
| rustls | **0.23.27** `prefer-post-quantum` default with aws-lc-rs | Yes with aws-lc-rs | **ring provider: no PQ** |
| .NET | **.NET 10**: MLKem (GA), MLDsa/SlhDsa/CompositeMLDsa (experimental) | Linux: OpenSSL ≥ 3.5; Windows Schannel hybrid **opt-in** | **no macOS** |
| Windows CNG/Schannel | CNG ML-KEM/ML-DSA GA Nov 2025 (Win 11 / Server 2025) | **opt-in**: `Enable-TlsEccCurve -Name "X25519_MLKEM768" -Position 0` or GPO | |
| OpenSSH | 9.9 adds mlkem768x25519-sha256 | **10.0 default**; 10.1 warns on non-PQ kex | 10.4+ experimental mldsa44-ed25519 host keys |
| Browsers | Chrome 131+, Firefox 132+ (desktop), Safari/iOS 26 | Yes (X25519MLKEM768 only on Apple) | |
| AWS | KMS ML-DSA GA; ALB/NLB PQ TLS policies; CloudFront PQ default; Private CA ML-DSA | per policy | CLI/CFN ALB default still `ELBSecurityPolicy-2016-08` |
| GCP | Cloud KMS ML-DSA-44/65/87, SLH-DSA, ML-KEM-768/1024, X-Wing | – | names (verify) |
| Azure | Front Door client-side hybrid; App Service inbound X25519MLKEM768 rolling out | – | Key Vault PQC: none found |
| liboqs / oqs-provider | research-grade, non-FIPS | – | flag as experimental, not production target |

Libraries with **no PQC path** (replace or wrap): ring, node-forge, jsrsasign, node-rsa, elliptic, tweetnacl, crypto-js, PyCryptodome, python-rsa, python-ecdsa, M2Crypto, Portable.BouncyCastle, libsodium (classical only), PyNaCl.

## 2. TLS servers & proxies
They have no PQ code of their own and inherit from the TLS library. Upgrade the library or base image first.

**nginx** (OpenSSL ≥ 3.5; nginx refuses to start if the group is unknown, so roll out with the library):
```diff
-    ssl_protocols TLSv1 TLSv1.1 TLSv1.2;
-    ssl_ecdh_curve prime256v1;
+    ssl_protocols TLSv1.2 TLSv1.3;
+    ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1;
```
**Apache httpd:** `SSLProtocol -all +TLSv1.2 +TLSv1.3` and `SSLOpenSSLConfCmd Groups X25519MLKEM768:X25519:prime256v1`.
**HAProxy:** `ssl-default-bind-curves X25519MLKEM768:X25519:P-256` and `ssl-min-ver TLSv1.2` (needs an OpenSSL 3.5 / AWS-LC build; verify the group name with `haproxy -vv`).
**Envoy** (BoringSSL): `tls_params: { tls_minimum_protocol_version: TLSv1_2, ecdh_curves: ["X25519MLKEM768", "X25519", "P-256"] }` (verify the first Envoy version).
**Caddy** (Go TLS; checked in source and with live handshakes at commit 23ef0d17, Dec 2026): Caddy 2.10+ built with Go 1.24+ offers `x25519mlkem768` first by default. Three traps:
- any `curves` line *replaces* the defaults, so a "hardening" snippet such as `curves x25519 secp384r1` silently turns PQ off. Omit it, or keep `x25519mlkem768` first;
- TLS 1.2 stays enabled by default and can never be hybrid. Measure it in the logs, then `protocols tls1.3`;
- the NIST hybrids (`secp256r1mlkem768`, `secp384r1mlkem1024`) are not accepted by the Caddyfile parser, which matters for FIPS/CNSA profiles. Certificates from ACME stay ECDSA P-256; the internal CA root is ECDSA P-256 with ~10-year life.
```
tls {
    protocols tls1.3            # after TLS 1.2 traffic is measured as negligible
    # curves: leave unset, or: curves x25519mlkem768 x25519 secp256r1
}
```
The access log does not record the negotiated group, so PQ coverage can't be measured without a patch or an edge in front that logs it.

**System OpenSSL config** (`openssl.cnf`, affects every linked service):
```ini
[system_default_sect]
MinProtocol = TLSv1.2
Groups = X25519MLKEM768:X25519:secp256r1
```
CNSA scope: groups `MLKEM1024` (pure, interim `SecP384r1MLKEM1024`), ciphers `TLS_AES_256_GCM_SHA384`.

## 3. Go
Upgrade the toolchain to **≥ 1.24** (1.27 for ML-DSA), then *remove* the overrides:
```diff
 	return &tls.Config{
 		MinVersion:       tls.VersionTLS12,
-		MaxVersion:       tls.VersionTLS12,
-		CurvePreferences: []tls.CurveID{tls.CurveP256},
 	}
```
If a list must stay (policy), put hybrids first: `[]tls.CurveID{tls.X25519MLKEM768, tls.X25519, tls.CurveP256}`. **Raise the `go` line in go.mod to 1.24 or higher. A newer toolchain is not enough:** the `go` directive sets GODEBUG compatibility defaults, so a module still declaring `go 1.21` keeps `tlsmlkem=0` and negotiates classical groups even when built with Go 1.26 (confirmed by live handshake). Check `go version -m <binary>` for the DefaultGODEBUG line. Direct KEM use: `dk, _ := mlkem.GenerateKey768(); ss, ct := dk.EncapsulationKey().Encapsulate(); ss2, _ := dk.Decapsulate(ct)`. Signatures (1.27+): `crypto/mldsa` (verify API names). FIPS: Go's native FIPS 140-3 module (`GODEBUG=fips140=on`); check its validation scope for ML-KEM.

## 4. Java / Kotlin
- **Hybrid TLS:** JDK 27 (or JDK 25 with the Oct-2026 CPU) does it by default. If `jdk.tls.namedGroups` is set, prepend: `-Djdk.tls.namedGroups=X25519MLKEM768,x25519,secp256r1`.
- **ML-KEM (JDK 24+):**
```java
KeyPairGenerator g = KeyPairGenerator.getInstance("ML-KEM-768");
KeyPair kp = g.generateKeyPair();
KEM.Encapsulated enc = KEM.getInstance("ML-KEM").newEncapsulator(kp.getPublic()).encapsulate();
SecretKey shared = enc.key(); byte[] ct = enc.encapsulation();
```
- **ML-DSA (JDK 24+):** `KeyPairGenerator.getInstance("ML-DSA-65")`, `Signature.getInstance("ML-DSA")`.
- **Bouncy Castle:** move to `bcprov-jdk18on` ≥ 1.79 (1.81 for final PKCS#8 encodings); use the `ML-KEM`/`ML-DSA` names, not `Kyber`/`Dilithium`.
- **JCE `Cipher.getInstance("AES")`** means ECB: replace with `"AES/GCM/NoPadding"`, a 12-byte random IV and a 128-bit tag.
- **Spring Boot:** `server.ssl.enabled-protocols=TLSv1.3,TLSv1.2`; groups come from the JDK.

## 5. Python
- TLS (`ssl`): hybrid comes from the linked OpenSSL ≥ 3.5 (Python from python.org / distro builds; check `ssl.OPENSSL_VERSION`). Don't call `set_ecdh_curve()` (single classical curve). Set `ctx.minimum_version = ssl.TLSVersion.TLSv1_2` and remove `maximum_version` caps.
- `cryptography` ≥ 49: ML-KEM/ML-DSA primitives and ML-DSA X.509 (check the docs for class names (verify)). Requirements: `cryptography>=49`.
- Replace `pycryptodome` asymmetric use with `cryptography`. Replace `hashlib.md5/sha1` used for security with `sha256` (or `sha384` under CNSA/ASD). Keep non-security uses but annotate them, e.g. `hashlib.md5(..., usedforsecurity=False)`.
- PyJWT: keep RS256/ES256 short-lived; JWKS rotation; plan ML-DSA JOSE later.

## 6. Node / TypeScript
- Runtime **Node ≥ 24.7** (check that `process.versions.openssl` is ≥ 3.5). TLS servers: don't pin `ecdhCurve`; if required, use `ecdhCurve: 'X25519MLKEM768:X25519:P-256'`. Use `minVersion: 'TLSv1.2'` and never cap `maxVersion`.
- PQ primitives: `crypto.generateKeyPairSync('ml-dsa-65')` + `crypto.sign(null, data, key)`; ML-KEM via `crypto.encapsulate`/`decapsulate` or WebCrypto (verify the exact API per Node version). Pure-JS fallback: `@noble/post-quantum` (not FIPS).
- Replace `createCipheriv('aes-128-cbc')` (unauthenticated) with `aes-256-gcm` + `getAuthTag()`. Remove `node-forge`, `crypto-js` and `node-rsa`.

## 7. Rust
```diff
-rustls = "0.21.10"
-ring = "0.17"
+rustls = "0.23.27"   # default features: aws_lc_rs + prefer-post-quantum
```
```diff
-    let provider = Arc::new(rustls::crypto::ring::default_provider());
+    let provider = Arc::new(rustls::crypto::aws_lc_rs::default_provider()); // X25519MLKEM768 preferred
```
rustls 0.21 → 0.23 is a breaking API change (ClientConfig/ServerConfig builders), so size it **M**, not S. FIPS: aws-lc-rs `fips` feature. Pure-Rust `ml-kem`/`ml-dsa` crates are fine for experiments but not validated.

## 8. .NET
- Target **net10.0**. `if (MLKem.IsSupported) { using MLKem k = MLKem.GenerateKey(MLKemAlgorithm.MLKem768); ... }`; `MLDsa.GenerateKey(MLDsaAlgorithm.MLDsa65)` (experimental attribute, verify the API surface). Check `IsSupported`: there is no PQC on macOS.
- TLS: stop pinning `SslProtocols` (use `SslProtocols.None`, i.e. the OS default) so TLS 1.3 negotiates. On Windows, enable Schannel hybrid with `Enable-TlsEccCurve -Name "X25519_MLKEM768" -Position 0` (or GPO). On Linux, ship OpenSSL ≥ 3.5.
- Replace `SHA1.Create()` used for security, `TripleDES`, and `CipherMode.ECB`. Migrate `Portable.BouncyCastle` → `BouncyCastle.Cryptography`.

## 9. C / C++ (OpenSSL ≥ 3.5)
```c
SSL_CTX_set_min_proto_version(ctx, TLS1_2_VERSION);
SSL_CTX_set1_groups_list(ctx, "X25519MLKEM768:X25519:P-256");
EVP_PKEY *kem = EVP_PKEY_Q_keygen(NULL, NULL, "ML-KEM-768");   /* EVP_PKEY_encapsulate_init/encapsulate */
EVP_PKEY *sig = EVP_PKEY_Q_keygen(NULL, NULL, "ML-DSA-65");    /* EVP_DigestSign with NULL md */
```
Replace `EVP_des_ede3_cbc()` → `EVP_aes_256_gcm()`. Replace `RSA_*`/`EC_KEY_*` (deprecated since 3.0) with EVP APIs so the algorithm becomes a string parameter: that is the crypto-agility win. wolfSSL: build with ML-KEM/ML-DSA enabled (verify flags).

**Disk encryption (dm-crypt / LUKS / cryptsetup):** data at rest under AES-256-XTS is quantum-resistant: Grover halves the security to ~128 bits, and CNSA 2.0 accepts it. XTS splits the key, so a 512-bit XTS key is AES-256 and a 256-bit one is only AES-128 (cryptsetup's plain mode default). What to check: key size per mode; header/verity hash (SHA-256 → SHA-384/512 for CNSA); KDF (Argon2id is not FIPS/CNSA-approved, PBKDF2-HMAC-SHA-512 is); network unlock paths (SSH tokens, Clevis/Tang, TPM/FIDO2 plugins) and dm-verity/Secure Boot signatures, which are the parts Shor actually breaks.

**libssh:** `ssh_options_set(s, SSH_OPTIONS_KEY_EXCHANGE, "mlkem768x25519-sha256,curve25519-sha256")` (CNSA: `mlkem1024nistp384-sha384`), libssh ≥ 0.12.1. Without the option you get the library default, so pin the version. libssh2 has no PQ KEX (verify).

## 10. SSH (OpenSSH)
```diff
-KexAlgorithms curve25519-sha256,diffie-hellman-group14-sha1
-MACs hmac-sha1,hmac-sha2-256
+KexAlgorithms mlkem768x25519-sha256,sntrup761x25519-sha512,curve25519-sha256
+MACs hmac-sha2-256-etm@openssh.com,hmac-sha2-512-etm@openssh.com
```
Requires OpenSSH ≥ 9.9 on both ends (10.0 default). CNSA/ASD: `mlkem1024nistp384-sha384`. Host keys: move RSA → Ed25519 now (classical hygiene), and to ML-DSA composite when OpenSSH support is GA.

## 11. Cloud & IaC
**AWS:**
```diff
-  ssl_policy = "ELBSecurityPolicy-2016-08"
+  ssl_policy = "ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09"
```
KMS signing keys are immutable, so migration is a *new* key: `customer_master_key_spec = "ML_DSA_65"` (`ML_DSA_44/65/87`, `key_usage = "SIGN_VERIFY"`), then dual-publish the verification keys and cut over. ACM public certs: no ML-DSA yet (vendor ask). CloudFront: PQ on by default (viewer side). API Gateway / other endpoints: check the TLS policy per service.
**GCP:** Cloud KMS ML-DSA / ML-KEM key algorithms (exact enum names: verify). SSL policies: `min_tls_version = "TLS_1_2"`, `profile = "MODERN"` or `"RESTRICTED"`.
**Azure:** Front Door has hybrid PQ on the client leg; Key Vault has no PQC keys yet (vendor ask). `min_tls_version = "1.2"` everywhere.
**Kubernetes:** cert-manager `privateKey.algorithm` supports RSA/ECDSA/Ed25519 only (ML-DSA: verify/vendor ask). Prefer short durations plus automation. Ingress-nginx: `ssl-ecdh-curve: "X25519MLKEM768:X25519:prime256v1"` in the ConfigMap once the controller image ships OpenSSL ≥ 3.5.
**Terraform `tls_private_key`:** classical only; use it for bootstrap/test, not long-lived trust.

## 12. Broken-crypto replacements (Phase 0)
| Found | Replace with |
|---|---|
| AES-ECB, bare JCE "AES" | AES-256-GCM (12-byte random nonce, store nonce + tag) |
| AES-CBC without MAC | AES-GCM or ChaCha20-Poly1305 |
| 3DES / DES / RC4 / Blowfish | AES-256-GCM |
| MD5 / SHA-1 (security use) | SHA-256 (SHA-384 for CNSA/ASD); HMAC-SHA-256 for MACs |
| RSA-1024, DSA | ML-DSA (or ECDSA-P256 as a stop-gap) |
| SHA-1/MD5-signed certs | re-issue (and plan ML-DSA/composite for private PKI) |
| TLS 1.0/1.1, SSLv3 | TLS 1.2 minimum, 1.3 preferred |
| Committed private keys | rotate, purge history (git filter-repo), move to a secret manager/KMS; add secret scanning |
