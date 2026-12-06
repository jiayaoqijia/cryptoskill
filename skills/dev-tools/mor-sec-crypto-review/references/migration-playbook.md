# PQC migration playbook

How to turn findings into a roadmap people will actually execute. Read before writing `roadmap`, `prerequisites` and `diffs`.

## Contents
1. Ordering principles
2. Phase template
3. Prerequisites checklist
4. Hybrid key exchange rollout
5. Signatures, certificates & PKI (staged by exposure)
6. FIPS 140-3 paths
7. Deployment pitfalls (put these in interop-risk notes)
8. Verification commands
9. Effort sizing & blocker types

## 1. Ordering principles
1. **Broken now beats vulnerable later.** Committed keys, ECB, 3DES/RC4, MD5/SHA-1 signatures, RSA-1024 and TLS < 1.2 go in Phase 0.
2. **Confidentiality before authentication** (HNDL), except long-lived trust: root/intermediate CAs, firmware/code signing, document/archive signatures.
3. **Edge first.** Internet-facing TLS terminators (LB, CDN, ingress, API gateway) protect the most harvestable traffic and are usually one config or policy change.
4. **Cheapest wins first.** Runtime/library/base-image upgrades plus deleting pinned group lists often give hybrid TLS with no code change.
5. **Shared things before leaf things.** Common libraries, base images and platform configs fix many repos at once (portfolio view).
6. **Crypto-agility as you go.** Every touched call site should move algorithm choice into config/provider/KMS, not swap one hard-coded algorithm for another.

## 2. Phase template (adapt windows to the strictest deadline, with margin)

| Phase | Typical window | Content | Exit criteria |
|---|---|---|---|
| 0 Discover & stop the bleeding | 0–3 months | CBOM baseline in CI (gate mode), rotate committed keys, kill broken crypto, name owners, crypto policy (DORA Art. 6) | Gate green on main; no Critical findings |
| 1 Foundations | 3–9 months | TLS 1.3 everywhere; runtimes (Go ≥1.24, JDK 27 / 25-CPU-Oct-2026, Node ≥24.7, .NET 10, OpenSSL ≥3.5 base images); replace libraries with no PQC path (ring → aws-lc-rs, node-forge, PyCryptodome, Portable.BouncyCastle); remove group pins; ACME/short-lived certs; inventory of HSM/KMS/CA capabilities | All endpoints negotiate TLS 1.3; no library flagged `pqc_ready=false` on critical paths |
| 2 Hybrid key exchange | 6–18 months | X25519MLKEM768 (or the regime equivalent) at the edge, then service mesh/mTLS, internal APIs, DB/queue TLS, SSH (`mlkem768x25519-sha256`), VPN (IKEv2 RFC 9370), WireGuard PSK | Live scans show hybrid groups negotiated; HNDL-exposed count → 0 |
| 3 PQ signatures & private PKI | 12–36 months | Private CA issuing ML-DSA (or composite, RFC 10073) for mTLS/internal; code & firmware signing (LMS/XMSS for CNSA, ML-DSA otherwise); KMS ML-DSA keys for app signing; JWT strategy | Long-lived roots re-issued; signing pipelines PQ |
| 4 Public WebPKI & retirement | 2027+ (ecosystem-gated) | Adopt MTC / PQ public certs when CAs and browsers ship; retire classical-only algorithms; pure ML-KEM where policy requires (CNSA) | No quantum-vulnerable algorithm remaining past the deadline |

## 3. Prerequisites checklist
`emit.py` auto-detects the first five; add the rest from conversation and IaC.
- [ ] TLS 1.3 enabled on every endpoint (hybrid groups are TLS 1.3-only)
- [ ] No explicit group/curve lists excluding hybrids (Go `CurvePreferences`, nginx `ssl_ecdh_curve`, OpenSSL `Groups`, `jdk.tls.namedGroups`, Node `ecdhCurve`)
- [ ] Crypto libraries with a PQC path (see `stack-recipes.md` matrix)
- [ ] Base images / OS with OpenSSL ≥ 3.5 (Debian 13, Ubuntu 25.10+/26.04, Alpine 3.22+, RHEL 10)
- [ ] Runtimes at PQC-capable versions
- [ ] Middleboxes / WAFs / IDS tolerate ~1.6–1.8 KB ClientHellos (test, see §7)
- [ ] HSM firmware and cloud KMS support ML-DSA / ML-KEM (AWS KMS ML-DSA GA; GCP KMS ML-DSA/ML-KEM; Azure Key Vault: none found; verify)
- [ ] CA software supports ML-DSA / composite profiles (EJBCA, Vault PKI, AWS Private CA ML-DSA, step-ca: verify per product)
- [ ] Certificate lifecycle automation (ACME, cert-manager) and short lifetimes
- [ ] Crypto policy & ownership (who approves algorithm changes, and the CBOM refresh cadence)
- [ ] Partner/client compatibility matrix for mTLS & APIs (which peers can't do TLS 1.3/hybrid)

## 4. Hybrid key exchange rollout
- **Server side first, preference order** `X25519MLKEM768:X25519:P-256` (default profile). Clients without PQ fall back silently, with no HRR if they send x25519.
- **Clients** (outbound calls from services): upgrading the runtime usually makes them offer hybrid automatically. Check they also send a classical key share, to avoid HRR round trips.
- **FIPS-only curves:** `SecP256r1MLKEM768` (or `SecP384r1MLKEM1024`) where X25519 isn't allowed. X25519MLKEM768 is also FIPS-validatable because ML-KEM is approved; confirm with your module's security policy.
- **CNSA:** target pure `MLKEM1024` (0x0202, RFC pending). Plan `SecP384r1MLKEM1024` as an interim step and record that it is not the compliant end state.
- **ASD:** `SecP384r1MLKEM1024` or ML-KEM-1024 after 2030.
- **SSH:** OpenSSH ≥ 10.0 defaults to `mlkem768x25519-sha256`; ≥ 9.9 supports it. Remove pinned `KexAlgorithms` or put the PQ kex first. CNSA/ASD: `mlkem1024nistp384-sha384` (RFC 10042).
- **IPsec/IKEv2:** RFC 9370 additional key exchanges with ML-KEM (vendor-dependent: put it in vendor asks).
- **WireGuard:** no PQ handshake; use a PQ-derived PSK (Rosenpass) for HNDL protection.
- **Kill switch:** keep a documented rollback (re-add the classical-only group list) and know the client policies (`PostQuantumKeyAgreementEnabled` in Chrome/Edge/Firefox, Apple `AllowPQTLSFallback`).

## 5. Signatures, certificates & PKI (staged by exposure)
- **Now:** inventory certificates (the CBOM does this); shorten lifetimes; automate renewal; find long-lived roots and code-signing keys; check that PKI/HSM can hold ML-DSA keys.
- **Private PKI / mTLS:** issue ML-DSA (RFC 9881) or **composite ML-DSA** (RFC 10073, 18 combinations, e.g. ML-DSA-65 + ECDSA-P256) while verifiers are mixed. Composite lets old verifiers fail closed only where you choose.
- **Code & firmware signing:** CNSA requires LMS/XMSS (single-tree, SP 800-208); otherwise ML-DSA-65/87 or SLH-DSA for very long-lived artefacts. Mind the state management of stateful schemes.
- **Public WebPKI:** no CA/B Forum ML-DSA ballot has passed (2026-12). Chrome plans an MTC-only quantum-resistant root store (CAs onboarding ~Q3 2027); Let's Encrypt targets MTC production in 2027. Recommend "prepare, don't migrate": automation, short lifetimes, hybrid KEX now.
- **JWT/JOSE:** ML-DSA for JOSE/COSE is still emerging in libraries. Keep tokens short-lived (minutes), centralise signing (KMS/one service) and publish keys via JWKS so the algorithm switch becomes a key-rotation event later. Long-lived signed tokens (refresh tokens, licences) deserve priority.
- **S/MIME:** CA/B Forum SMC013 already allows pure PQC S/MIME certificates.

## 6. FIPS 140-3 paths
- Validated with ML-KEM today: **AWS-LC FIPS 3.0** (CMVP #5314); used by aws-lc-rs, s2n-tls and AWS SDKs. AWS-LC FIPS 4.0 is in progress.
- OpenSSL 3.5 FIPS provider with PQC: certificate status **unverified**. BC-FIPS: PQC in BC-FJA 2.2.0, CMVP coverage **unverified**. wolfCrypt: CAVP for ML-KEM/ML-DSA, module certificate pending.
- Windows CNG/SymCrypt ML-KEM/ML-DSA GA (Win 11/Server 2025); check the SymCrypt module certificate for PQC.
- When FIPS is required and no validated PQC module exists for a stack, say so plainly. The interim is hybrid in which the *classical* part is the validated one (allowed by IR 8547), plus vendor asks for validation timelines.

## 7. Deployment pitfalls (use in `interop_risk`)
- **Bigger ClientHello** (X25519MLKEM768 share ≈ 1.2 KB, so the ClientHello is ≈ 1.5–1.8 KB across 2 TCP segments). Middleboxes, older load balancers and IDS that assume a single-packet ClientHello can drop or reset it (see tldr.fail). Canary first.
- **HRR round trip** when client and server prefer different groups, or the client sends only a PQ share.
- **ML-DSA sizes:** signature 2.4/3.3/4.6 KB (44/65/87), public key 1.3/2.0/2.6 KB. Chains can exceed the initial congestion window, which affects constrained links, IoT and DTLS.
- **Library linkage traps:** the same nginx binary is PQ-capable on Debian 13 and not on Debian 12. Python `cryptography` < 49 has no PQ with OpenSSL. .NET PQC doesn't work on macOS. Windows Schannel hybrid is opt-in. The rustls `ring` provider has no PQ.
- **Pinned configs** (curve lists, cipher strings, `MaxVersion`) silently disable defaults after upgrades. Always grep for them.
- **Interop with partners:** mTLS peers stuck on TLS 1.2 force classical. Keep a peer matrix.

## 8. Verification commands (acceptance tests)
```bash
# server negotiates hybrid (needs a client with OpenSSL >= 3.5)
openssl s_client -connect host:443 -groups X25519MLKEM768 -brief </dev/null 2>&1 | grep -i 'group\|Negotiated'
# list groups a server accepts (try each)
for g in X25519MLKEM768 SecP256r1MLKEM768 SecP384r1MLKEM1024 X25519; do echo -n "$g: "; openssl s_client -connect host:443 -groups $g </dev/null >/dev/null 2>&1 && echo ok || echo no; done
# SSH key exchange actually used
ssh -vv host 2>&1 | grep 'kex: algorithm'
# certificate algorithms in a chain
openssl s_client -connect host:443 -showcerts </dev/null 2>/dev/null | openssl x509 -noout -text | grep -E 'Signature Algorithm|Public Key Algorithm'
# re-run the gate after the change
python3 <skill-dir>/scripts/scan.py . --diff-base origin/main
```
Public hosts: Cloudflare Radar's PQ check / API shows whether an origin negotiates X25519MLKEM768.

## 9. Effort sizing & blocker types
| Effort | Meaning |
|---|---|
| S | config flip or dependency bump, < 1 week, one team |
| M | code change at a few call sites + tests, ≤ 1 quarter |
| L | cross-team, protocol or PKI change, multiple releases |
| XL | ecosystem-gated, hardware/HSM replacement, partner coordination, multi-year |

Blocker types: `library-upgrade`, `runtime-upgrade`, `config`, `code-change`, `protocol-change`, `pki-rollout`, `hsm-kms`, `vendor-dependency`, `partner-interop`, `standards-pending`, `fips-validation`.
