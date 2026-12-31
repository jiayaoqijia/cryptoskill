---
name: pqc-crypto-transition
description: Audits Linux hosts, containers, and codebases against the December 30, 2026 USG Follow-Up Joint Statement on Post-Quantum Cryptography, NIST Cryptographic Algorithm Transitions (SP 800-131A Rev. 3), and NSA CSA Immediate Actions to Push Toward Post-Quantum, and safely executes staged PQC / CNSA 2.0 / interim P-384 updates with backup and rollback.
---

# Post-Quantum Cryptography (PQC) System Check & Staged Update Skill

Use this skill whenever asked to check, audit, inventory, harden, or migrate Linux VMs, containers, configs, keys, certificates, or application dependencies for the accelerated December 30, 2026 USG/NIST/NSA post-quantum transition.

## Core Standards & Deadlines
- **USG Follow-Up Joint Statement (Dec 30, 2026):** Immediate mitigation required for `DSA`, deprecated DH groups (FIPS 186 small-subgroup DH, incl. IKEv2 Groups 22–24 / X9.42), and elliptic-curve pairing-based cryptography. Accelerated migration off prime-field/Edwards/Montgomery curves `< 384` bits (`P-256`, `Ed25519`, standalone `X25519`).
- **NIST `crypto-transitions` (Dec 30, 2026, SP 800-131A Rev. 3):** Supersedes SP 800-131A Rev. 2 and NIST IR 8547. Curves `< 384` bits are **Deprecated NOW** and **Disallowed after Dec 31, 2027**. Other quantum-vulnerable public-key algorithms (`RSA >= 2048`, `P-384`, `P-521`, `Ed448`, safe-prime `DH >= 2048`) are **Deprecated after Dec 31, 2028** and **Disallowed after Dec 31, 2032**.
- **NSA CSA `PP-26-4956` (Dec 2026):** 6 ordered actions (Inventory -> TLS 1.3 w/ RFC 10024 hybrid -> PQC CAs/roots -> Replace PKI/signing -> Upgrade software & remove non-PQC defaults -> Triage/POA&M & live detection).
- **WebPKI:** Chrome and Edge distrust public certs chaining through ECDSA `P-256` CAs starting **March 15, 2027**.

## Standard Agent Workflow

Always execute in this order:

1. **Sync NIST machine-readable catalog** (uses `curl` to avoid CSRC HTTP 403 on default `Python-urllib`):
   ```bash
   python3 scripts/pqc_agent.py --sync-nist
   ```
2. **Read-only audit & CBOM** (never mutate before inspecting):
   ```bash
   python3 scripts/pqc_agent.py --check --profile commercial --scan-dir <workspace> --json-out cbom.json --poam-out poam.md
   ```
   Switch to `--profile cnsa2` for National Security Systems / high-assurance hosts (`ML-KEM-1024`, `ML-DSA-87`, `AES-256`, `SHA-384/512`, interim `P-384`/`RSA >= 3072`). Add `--probe-tls host:443` to inspect live TLS endpoints.
3. **Review staged plan**:
   ```bash
   python3 scripts/pqc_agent.py --plan --profile commercial
   ```
4. **Apply safe staged hardening (backup + syntax check + auto-rollback)**:
   ```bash
   python3 scripts/pqc_agent.py --apply --profile commercial
   ```
   - Add `--apply-packages` only when non-interactive OS crypto package upgrades are desired and authorized (root or passwordless `sudo`).
   - Add `--allow-legacy-ssh-fallback` if outbound SSH must keep connecting to unupgraded legacy Git remotes.
   - Use `--root /path/to/mounted/fs` to audit or harden container rootfs mounts safely without altering the host.
5. **Rollback if any issue arises**:
   ```bash
   python3 scripts/pqc_agent.py --list-backups
   python3 scripts/pqc_agent.py --rollback latest
   ```

## Mandatory Safety Rules
- **Never delete active SSH `authorized_keys` or existing private keys automatically.** Generate `id_ecdsa_p384` (and `id_mldsa*` on OpenSSH 10.6+) alongside old keys, verify registration on remotes, then retire legacy keys.
- **Always distinguish hybrid PQC from standalone weak curves.** Per SP 800-131A Rev. 3 & RFC 10024, `X25519MLKEM768`, `SecP256r1MLKEM768`, `mlkem768x25519-sha256`, and `ssh-mldsa44-ed25519` are **approved** even though standalone `X25519`/`P-256`/`Ed25519` are deprecated.
- **Check for hardcoded overrides.** Pre-2025 `ssl_ecdh_curve`, `Groups`, or `KexAlgorithms` lines silently disable OpenSSL 3.5+ and OpenSSH 10.0+ PQC defaults.
- **Inspect heterogeneous runtimes separately.** A host on OpenSSL 3.0.x may simultaneously run Node.js 22.23+ (bundled OpenSSL 3.5.x) and Go 1.24+ (native `crypto/mlkem`).
- **Always produce a POA&M (`--poam-out`)** for non-upgradable OS packages, appliances, or vendor binaries lacking PQC support.

## Bundled References
- [AGENT_MIGRATION_PLAN.md](references/AGENT_MIGRATION_PLAN.md) — 6-phase operational runbook and live weak-crypto detection commands.
- [ALGORITHM_TRANSITION_MATRIX.md](references/ALGORITHM_TRANSITION_MATRIX.md) — Complete algorithm/protocol matrix (`Commercial` vs `CNSA 2.0`) and SP 800-131A Rev. 3 hybrid carve-outs.
