# Agent Post-Quantum Cryptography (PQC) Migration Plan & Runbook

This 6-phase operational runbook enables autonomous Linux coding/ops agents to audit, prioritize, update, and verify systems against:
1. **USG Follow-Up Joint Statement on Post-Quantum Cryptography** (Dec 30, 2026) — Immediate mitigation tier (`DSA`, deprecated DH incl. IKEv2 Groups 22–24, pairing-based ECC) and accelerated ECC migration (`P-256`, `Ed25519`, curves `< 384` bits).
2. **NIST Cryptographic Algorithm Transitions** (`https://csrc.nist.gov/projects/crypto-transitions`, updated Dec 30, 2026) & **SP 800-131A Rev. 3** — Superseding SP 800-131A Rev. 2 & NIST IR 8547 (`< 384`-bit ECC disallowed after Dec 31, 2027; other QV public-key deprecated after Dec 31, 2028, disallowed after Dec 31, 2032).
3. **NSA Cybersecurity Advisory PP-26-4956** (*Immediate Actions to Push Toward Post-Quantum*, Dec 2026 Ver 1.0) — 6 ordered actions for rapid risk reduction.

---

## Phase 0 — Sync Live NIST Catalog

Because NIST updates `crypto-status.json` as new cryptanalytic results are assessed, always start by checking for updates:

```bash
python3 scripts/pqc_agent.py --sync-nist
```

- Uses `curl -fsSL` first (NIST CSRC blocks bare `Python-urllib` User-Agents with HTTP 403).
- Falls back to `~/.cache/pqc-agent/crypto-status.json` if the toolkit directory is read-only.
- Prints `dataset.version`, record count, and any newly deprecated or disallowed transitions.

---

## Phase 1 — Full-Stack Cryptographic Discovery & CBOM (NSA CSA Action 1)

Run a read-only audit capturing OS libraries, heterogeneous language runtimes, SSH, TLS proxies, X.509 certificates, VPN configs, and application codebases:

```bash
python3 scripts/pqc_agent.py --check \
  --profile commercial \
  --scan-dir /path/to/repo \
  --probe-tls api.example.com:443 \
  --json-out cbom-report.json \
  --poam-out poam.md
```

Use `--profile cnsa2` for National Security Systems / high-assurance environments requiring `ML-KEM-1024`, `ML-DSA-87`, `AES-256`, `SHA-384/512`, and `P-384`/`RSA >= 3072` interim bridges.

**Prioritization Factors (USG Joint Statement):**
1. **Algorithm brittleness:** `CRITICAL` tier (`DSA`, FIPS 186 / IKEv2 Groups 22–24, pairing ECC) first, then `< 384`-bit ECC (`HIGH`).
2. **Asset value (HVAs):** Prioritize crown-jewel credentials, signing keys, and trust roots.
3. **Long-term confidentiality ("harvest now, decrypt later"):** Key exchange (TLS 1.3 / SSH / IPsec) before short-lived session authentication.
4. **Exposure:** Internet-facing endpoints before air-gapped internal tools.
5. **Transition lead time:** Root CAs, firmware signing, and pinned appliances early.

---

## Phase 2 — Immediate Mitigation of Critical Brittle Algorithms

Remediate every `CRITICAL` finding before any routine upgrade:
- **DSA:** Remove `ssh-dss` from `sshd_config`, `ssh_config`, and `authorized_keys`; reissue DSA X.509 certs; replace `DSA.generate` in application code.
- **Deprecated DH / IKEv2 Groups 22, 23, 24 & X9.42 DH:** Strip `modp1024s160`, `modp2048s224`, `modp2048s256`, `dh22`–`dh24`, `modp768`/`1024`/`1536`, and X9.42 DH parameter blocks. Filter `/etc/ssh/moduli` to primes `>= 3072` bits.
- **Pairing-based ECC:** Immediately isolate network exposure of services relying on `blst`, `py_ecc`, `ark-bls12-381`, `ark-bn254`, `halo2curves`, `gnark-crypto`, `libpbc`, `mcl`, `miracl`, or `relic`, add compensating transport/auth layers (e.g., mTLS with `X25519MLKEM768` / `ML-DSA`), and plan migration to hash-based / STARK / lattice primitives.
- **Legacy Protocols & Hashes:** Disable `TLS 1.0/1.1`, `SSLv3`, `3DES`, and `SHA-1` signatures.

---

## Phase 3 — Upgrade Core Crypto Engines & Runtimes (NSA CSA Action 5)

A single Linux host frequently mixes classical system libraries with PQC-native runtimes—audit **each** independently:

| Component | Target PQC-Native Version | OS / Upgrade Notes |
|---|---|---|
| **OpenSSL** | `>= 3.5.0` (LTS to Apr 2030) | Ships native `ML-KEM`, `ML-DSA`, `SLH-DSA`, and default TLS 1.3 `X25519MLKEM768`. Debian 13, Ubuntu 26.04 LTS, RHEL 10.1 ship it. Ubuntu 24.04 LTS uses 3.0.x by default (Canonical preview backport opened Dec 2026). |
| **OpenSSH** | `>= 10.0` (`>= 10.6` for ML-DSA keys) | `9.9` adds `mlkem768x25519-sha256`; `10.0` makes it default; `10.6` adds hybrid `ssh-mldsa44-ed25519` / ML-DSA keys. `9.0–9.8` only have interim `sntrup761x25519-sha512@openssh.com`. |
| **RHEL / Fedora Policy** | `DEFAULT:PQ` | `sudo update-crypto-policies --set DEFAULT:PQ` (RHEL 9.7+/10.1+ default). |
| **Python** | Linked to OpenSSL `>= 3.5.0` | Verify with `python3 -c "import ssl; print(ssl.OPENSSL_VERSION)"`. |
| **Node.js** | `>= 22.23.x` / `24.x` (OpenSSL `>= 3.5.0`) | Bundles OpenSSL independently of host `/usr/lib`. |
| **Go** | `>= 1.24.0` | Native `crypto/mlkem` and `X25519MLKEM768` default in `crypto/tls`. Ensure `GODEBUG` does NOT contain `tlsmlkem=0`. |
| **Java** | `JDK >= 24` (or `25 LTS`) | JEP 496 (`ML-KEM`) and JEP 497 (`ML-DSA`). Older JDKs require BouncyCastle `>= 1.79`. |
| **Rust** | `rustls` with `aws-lc-rs` | Avoid default `ring` backend for TLS 1.3 if `X25519MLKEM768` is required. |

To run safe staged config hardening (plus optional `--apply-packages` when running as root or passwordless `sudo`):

```bash
python3 scripts/pqc_agent.py --plan --profile commercial
python3 scripts/pqc_agent.py --apply --profile commercial            # config + keys + snippets + backup
python3 scripts/pqc_agent.py --apply --profile commercial --apply-packages   # also upgrade OS crypto packages
```

If any check fails, restore instantaneously:

```bash
python3 scripts/pqc_agent.py --list-backups
python3 scripts/pqc_agent.py --rollback latest
```

---

## Phase 4 — Reconfigure TLS 1.3 & SSH and Remove Hardcoded Overrides (NSA CSA Actions 2 & 5)

**Critical Pitfall:** Pre-2025 hardening guides pinned classical curves (`ssl_ecdh_curve prime256v1:X25519;`, `Groups = P-256:X25519`, `KexAlgorithms curve25519-sha256`). Those overrides **silently disable** OpenSSL 3.5+ and OpenSSH 10.0+ PQC defaults!

- **TLS 1.3 (OpenSSL >= 3.5.0, RFC 10024):**
  - Commercial: `X25519MLKEM768:SecP384r1MLKEM1024:secp384r1:secp521r1`
  - CNSA 2.0: `SecP384r1MLKEM1024:secp384r1:secp521r1`
  - Note: Test internal middleboxes/TLS-inspecting proxies for larger `ClientHello` packets.
- **TLS 1.3/1.2 (OpenSSL < 3.5.0 interim bridge):**
  - `secp384r1:secp521r1` with `ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384`.
- **OpenSSH:**
  - Prefer `mlkem768x25519-sha256`, then `sntrup761x25519-sha512@openssh.com` (commercial interim), then `ecdh-sha2-nistp384`, `ecdh-sha2-nistp521`, `diffie-hellman-group16-sha512`, `diffie-hellman-group18-sha512`.
  - Use `--allow-legacy-ssh-fallback` only when outbound agent SSH must reach unupgraded third-party Git hosts (appends `curve25519-sha256` at the tail while still preferring PQ KEX first).
- **WireGuard:** Add a 256-bit `PresharedKey` (`wg genpsk`) or automate rotation with **Rosenpass**.

---

## Phase 5 — Rotate PKI, X.509, SSH Keys & Code Signing (NSA CSA Actions 3 & 4)

1. **Public WebPKI Deadline (Mar 15, 2027):** Verify certificate chains do **not** root through ECDSA `P-256` CAs (Chrome and Edge distrust them starting March 15, 2027). Adopt Merkle Tree Certificates as CAs roll them out.
2. **Private PKI & Roots of Trust:** Ensure base classical roots are at least **`RSA-3072`** or **`ECDSA P-384`**, and stand up `ML-DSA-65` (commercial) or `ML-DSA-87` (CNSA 2.0) issuing CAs.
3. **SSH Keys (Non-Destructive Rollout):**
   - `pqc_agent.py --apply` generates `~/.ssh/id_ecdsa_p384` (and `id_mldsa65` / `id_mldsa44_ed25519` on OpenSSH 10.6+) **alongside** existing keys so agents never lock themselves out.
   - Register the new `.pub` key on all remotes/Git hosts, verify authentication, then remove deprecated `id_ed25519` / `id_ecdsa` (P-256) keys from `authorized_keys`.
4. **Code & Firmware Signing:** Re-sign packages with `ML-DSA` (FIPS 204), `SLH-DSA` (FIPS 205), or `LMS`/`XMSS` (SP 800-208); scrub legacy trust anchors.
5. **JWT/JOSE/COSE:** Migrate `"ES256"` / `"EdDSA"` (Ed25519) signing services to `"ML-DSA-65"` / `"ML-DSA-87"` (or interim `"ES384"` / `"PS384"`).

---

## Phase 6 — Triage Non-Upgradable Systems & Live Weak-Crypto Detection (NSA CSA Action 6)

For systems that cannot yet upgrade (e.g., frozen Ubuntu 24.04 container base, vendor appliance without OpenSSL 3.5+):
1. Record every residual item in the generated POA&M (`--poam-out poam.md`) with owner, asset value, exposure, compensating control, and upgrade target.
2. Segment/isolate legacy endpoints behind a PQC-terminating reverse proxy/load balancer or VPN tunnel.
3. Monitor live traffic continuously:
   ```bash
   # Verify TLS 1.3 negotiated group
   openssl s_client -connect host:443 -tls1_3 </dev/null 2>&1 | grep -E 'Protocol|Temp Key|Negotiated|Peer signature'

   # Inspect SSH negotiated KEX
   ssh -vv -o BatchMode=yes user@host true 2>&1 | grep 'kex: algorithm:'

   # Detect non-PQ TLS ServerHello groups on the wire (requires tshark)
   tshark -i any -f 'tcp port 443' -Y 'tls.handshake.type == 2' -T fields -e ip.src -e tls.handshake.extensions_supported_group
   ```
4. Re-run `pqc_agent.py --check --strict-exit` in CI/cron after upgrades and NIST catalog syncs.
