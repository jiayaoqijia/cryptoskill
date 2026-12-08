# TLS and Transport Security Reference

## 1. Authoritative Standards

- **IETF RFC 8446** — *The Transport Layer Security (TLS) Protocol Version 1.3* (August 2018)
- **IETF RFC 8996** — *Deprecating TLS 1.0 and TLS 1.1* (March 2021)
- **IETF RFC 9325 (BCP 195)** — *Recommendations for Secure Use of Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS)* (November 2022)
- **IETF RFC 9954** — *Hybrid Key Exchange in TLS 1.3* (July 2026)
- **IETF RFC 10024** — *Post-Quantum Traditional (PQ/T) Hybrid Key Agreement Mechanisms for TLS 1.3* (August 2026)
- **NIST SP 800-52 Rev. 2** — *Guidelines for the Selection, Configuration, and Use of Transport Layer Security (TLS) Implementations* (August 2019; **Revision 3** announced/planned to treat TLS 1.2 as "may" support, align with TLS 1.3, retire SHA-1/DSA/static RSA, enforce >= 128-bit strength, and incorporate PQC).

## 2. Protocol Version Assessment

| Protocol | Status | Engineering Verdict |
|---|---|---|
| SSL 2.0 / SSL 3.0 | Broken / Obsolete | **Critical** — POODLE, DROWN, weak ciphers; disable immediately. |
| TLS 1.0 / TLS 1.1 | Deprecated (RFC 8996) | **High** — Lacks AEAD/modern KDF, BEAST/CBC exposure, non-compliant with PCI DSS / modern browsers. |
| TLS 1.2 | Supported (with strict cipher hygiene) | **Acceptable only** with AEAD + ephemeral ECDHE/DHE; disable CBC, static RSA, SHA-1, and 3DES. |
| **TLS 1.3** | **Recommended Baseline** | Removes static RSA, CBC, RC4, SHA-1, compression, and renegotiation; enforces forward secrecy and AEAD. |

## 3. Cipher Suites and Key Exchange Evaluation

### Recommended TLS 1.3 Cipher Suites
- `TLS_AES_256_GCM_SHA384`
- `TLS_CHACHA20_POLY1305_SHA256`
- `TLS_AES_128_GCM_SHA256`

### TLS 1.3 Key Exchange Groups (Including Post-Quantum Hybrid)
- **PQ/T Hybrid Groups (RFC 10024 / RFC 9954):**
  - `X25519MLKEM768` (`0x11EC`, IETF Recommended = `Y`) — preferred default hybrid group.
  - `SecP256r1MLKEM768` (`0x11EB`, `N` — compliance/NIST-curve profiles).
  - `SecP384r1MLKEM1024` (`0x11ED`, `N` — high-security NIST-curve profiles).
- **Classical Groups:** `X25519`, `secp256r1` (`P-256`), `secp384r1` (`P-384`), `ffdhe2048`/`ffdhe3072` (minimum `2048`-bit).

### Strictly Weak / Disallowed TLS 1.2 Features
- Static `RSA` key exchange (`TLS_RSA_WITH_*`) — no forward secrecy, exposed to Bleichenbacher/ROBOT oracles.
- `RC4`, `DES`, `3DES` (Sweet32), `NULL`, `EXPORT`, `ANON` (`ADH`/`AECDH`).
- `CBC`-mode cipher suites (`TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA`) — Lucky13/Golden Doodle timing padding-oracle surface; prefer `GCM` or `CHACHA20_POLY1305` exclusively.
- TLS compression (`CRIME`) and insecure client-initiated renegotiation.

## 4. Config-vs-Handshake Verification Rule

**Never assume a configuration file (`nginx.conf`, `httpd.conf`, Envoy YAML, Spring `application.yml`, HAProxy config) accurately reflects what a server negotiates on the wire.** Common real-world discrepancies include:
- Load balancers, CDNs, or reverse proxies terminating TLS in front of the application.
- OS crypto-policies (RHEL/Ubuntu `DEFAULT`, OpenSSL `SECLEVEL`) overriding application cipher strings.
- Outdated OpenSSL/GnuTLS libraries silently ignoring TLS 1.3 or PQ hybrid group directives.
- Fallback hosts / SNI default virtual hosts serving weak legacy certificates or TLS 1.0/1.1.

Always validate authorized endpoints independently with `sslyze --json_out` or `openssl s_client` (and record exact tool versions and observed handshake parameters).

## 5. Client-Side TLS Pitfalls

In source code reviews, check client TLS configurations carefully:
- Disabled certificate verification (`verify=False`, `InsecureSkipVerify: true`, `rejectUnauthorized: false`, custom no-op `TrustManager` / `HostnameVerifier`).
- Unpinned or overly permissive custom CA trust stores.
- Hardcoded minimum/maximum versions forcing TLS 1.0/1.1 or disabling TLS 1.3.
- Missing ALPN or downgrade protection checks where custom protocols wrap TLS.
