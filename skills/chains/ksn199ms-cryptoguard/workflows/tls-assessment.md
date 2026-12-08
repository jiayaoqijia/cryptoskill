# Workflow: TLS, SSL, and Handshake Assessment (Module 3)

**Load references:** [references/tls-security.md](../references/tls-security.md), [references/tool-integrations.md](../references/tool-integrations.md), [references/privacy-and-data-handling.md](../references/privacy-and-data-handling.md).

## 1. Mandatory Authorization Gate
1. **Do NOT probe any remote host** without an approved scope manifest validated by:
   ```bash
   python scripts/validate_scope.py --scope <scope.yaml> --require-network
   ```
2. If network scanning is unauthorized, inspect only local configuration files and explicitly mark live handshake verification as `NOT TESTED — authorization absent`.

## 2. Static Configuration Review
Inspect reverse proxy, load balancer, and application TLS configs:
- Minimum/maximum protocol versions (`SSLv3`, `TLSv1`, `TLSv1.1`, `TLSv1.2`, `TLSv1.3`)
- Cipher suite ordering and disallowed ciphers (`RC4`, `3DES`, `CBC`, static `RSA`, `EXPORT`, `NULL`)
- Key exchange groups (classical ECDHE `X25519`/`P-256`/`P-384` vs PQ/T hybrid `X25519MLKEM768`)
- Downgrade protections, HSTS, OCSP stapling, session ticket rotation

## 3. Independent Live Handshake Verification (Authorized Targets Only)
Never assume config files match live behavior. Verify independently:
- **SSLyze (if installed):**
  `sslyze --json_out=sslyze-results.json <authorized_host>:<port>`
- **OpenSSL CLI (if installed):**
  `openssl s_client -connect <authorized_host>:<port> -tls1_3 -brief`
  `openssl s_client -connect <authorized_host>:<port> -tls1_2`
  Check negotiated `Protocol`, `Cipher`, `Server Temp Key` / PQ hybrid group, and certificate chain.
- **testssl.sh (if installed):**
  `testssl.sh --jsonfile testssl-results.json <authorized_host>:<port>`

## 4. Normalization & Reporting
1. Normalize SSLyze JSON: `python scripts/normalize_findings.py --format sslyze --input sslyze-results.json --output tls-findings.json`.
2. Distinguish clearly between static config observations and observed wire handshakes.
3. Produce configuration diffs + client compatibility notes + rollback steps before applying TLS hardening.
