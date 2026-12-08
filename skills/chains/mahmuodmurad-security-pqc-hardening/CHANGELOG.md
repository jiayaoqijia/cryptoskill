# Changelog

All notable changes to this skill are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/):
- **MAJOR**: workflow or status-vocabulary changes, or rule IDs retired in bulk
- **MINOR**: new rules or layers, new PQC guidance
- **PATCH**: wording fixes, source and date refreshes, version bumps in the PQC tables

## [Unreleased]

## [1.2.0] — 2026-12-08

### Added
- 16 rules (427 → 443):
  - PQC: `PQC-INV-04` (don't migrate what isn't a quantum problem), `PQC-INV-05` (`TODO(pqc)` markers tied to BLOCKED rows), `PQC-INV-06` (scanner-first inventory; 112-bit-strength algorithms first), `PQC-AGI-05` (separate write algorithm and read allow-list, readers before writers, authenticated envelope headers), `PQC-AGI-06` (startup capability check, no silent downgrade), `PQC-HYB-04` (retire pre-standard Kyber/Dilithium and hobby implementations), `PQC-SSH-02` (hybrid `ssh-mldsa44-ed25519` keys alongside existing keys), `PQC-VPN-01` (IPsec RFC 9370 + ML-KEM, WireGuard PSK), `PQC-APP-04` (harvest-now confidentiality outside TLS: JWE, PGP, sealed boxes, asymmetric KMS encryption), `PQC-APP-05` (standard key encodings and seeds), `PQC-SIG-05` (one key one purpose, ML-DSA context strings, "verify both, sign new"), `PQC-TEST-03` (baseline, backward-compatibility, tamper and fail-closed tests), `PQC-MON-03` (lock in the baseline: agent rules block + CI scan).
  - `XC-SDLC-08` (persist the project's security rules in `CLAUDE.md` / `AGENTS.md`), `SRV-K8S-09` (no retired ingress controllers), `VER-CRYPTO-01` (crypto scan in CI).
- `scripts/pqc_scan.py`: read-only crypto inventory scanner (Python 3.9+, standard library only). Markdown/JSON/text output, `--fail-on` CI gate, `.pqcignore` with reasons, secret redaction, key files reported by label only, dependency checks for npm, Python, Go, Rust, Java, PHP, Ruby, and Dart, and every finding mapped to this skill's rule IDs.
- `scripts/check_pq_tls.sh`: proves an endpoint accepts `X25519MLKEM768` **and** still serves classical clients (`--cnsa` adds `SecP384r1MLKEM1024`), with CI-friendly exit codes.
- `scripts/build_checklist.py` in the repo (was maintainer-local), with a `--check` mode for CI and undefined-ID checks across `.md`, `.py`, `.sh`, `.yml`, and `.json` files.
- `templates/project-rules-block.md`: security and quantum-safe rules to add to a project's `CLAUDE.md` / `AGENTS.md`.
- `references/07-pqc.md` §7a (sizes, TLS/SSH/JOSE identifiers, names to retire) and §7b (grep hints per language and what text search can't see); standards rows for RFC 9964, RFC 9370, the EU coordinated PQC roadmap, and the Dec 2026 NSA advisory (press-sourced, flagged to confirm on nsa.gov).
- Final report: "Not claimed" statement, "Still classical, and why", "Outside the repo", and key-rotation / data-migration step templates. Intake: VPN and ingress-controller questions. CI example: `pqc-scan` job.
- Claude Code plugin and marketplace manifests (`.claude-plugin/`), validated with `claude plugin validate`.
- Tests (`tests/`) and a CI workflow for this repository: scanner regression tests, repository integrity checks, checklist sync, the skill's own crypto scan, and ShellCheck, on Linux, macOS, and Windows.

### Changed
- Clarified existing rules (IDs unchanged): `PQC-INV-03` (rank by strength and exposure), `PQC-APP-03` (idempotent, resumable, dry-run re-encryption job run by the owner), `PQC-TLS-03` (per-language list of overrides to remove), `PQC-TLS-05` (check classical fallback too; `check_pq_tls.sh`), `PQC-SSH-01` (prefer deleting a pinned `KexAlgorithms`), `PQC-SIG-02` (RFC 9964; HS256 already quantum-resistant; external IdPs), `PQC-BE-02` (Python 3.15 `set_groups`), `PQC-BE-03` (`go.mod` `go` line controls TLS defaults), `PQC-BE-05` (ASP.NET Core Data Protection key ring protected by RSA), `PQC-BE-06` (rustls needs the aws-lc-rs provider; `ring` has no ML-KEM).
- `SKILL.md`: operating rule 11 (never touch real keys or break existing data), scanner in Phase 3, `check_pq_tls.sh` in Phase 6, rules block in Phase 8, routing for the new files, and relevance shortcuts for the new rules.
- README: plugin install, scripts, CI badge, repository layout, updated PQC table, acknowledgements. CONTRIBUTING: generator-based self-audit, scanner tests, and the deprecation policy (never delete or renumber).

### Fixed
- `PQC-BE-02` and README: pyca/cryptography supports ML-KEM and ML-DSA with OpenSSL ≥ 3.5 from **48.0.0** (not 49.0.0), and the official wheels expose them (changelog checked 2026-12-08).
- `PQC-SIG-02`: ML-DSA for JOSE/COSE is RFC 9964, no longer only `draft-ietf-cose-dilithium`.
- CONTRIBUTING no longer tells contributors to remove rows from the master checklist.

### Deprecated
- Nothing.

## [1.1.0] — 2026-12-07

### Added
- 54 rules (373 → 427), all in the existing ID format and structure:
  - Cross-cutting: `XC-ARCH-01` (defense in depth, no layer trusts another), `XC-SDLC-05..07` (config as code for every layer; deployment order, rollback, and lockout-safe changes; single-concern commits and deploy approval), `XC-SUP-10..11` (unused dependencies; risk acceptance for unfixable advisories), `XC-ACCT-01..02` (MFA on every provider account; scoped provider API tokens), `XC-DATA-04` (data-subject rights and consent).
  - Mobile: `MOB-LEAK-05` (crash and telemetry scrubbing), `MOB-PUSH-01` (push notifications on the client), `MOB-RN-06` (native hardening through config plugins with generated native folders).
  - Frontend: `FE-AUTH-04` (UI gating is not authorization), `FE-BUILD-04..07` (SPA cache headers, safe SPA fallback and document root, client env-var inventory for all bundlers, no dev tooling in production).
  - Backend: `API-AUTHN-11..12` (TOTP replay protection; account recovery), `API-OTP-01..02` (one-time codes; SMS pumping and send-budget limits), `API-ADMIN-01..02` (staff plane separation and review), `API-FILE-06..07` (presigned uploads and downloads), `API-LOGIC-04` (unauthenticated endpoints that store data), `API-PAY-01..02` (server-side payment and purchase verification; card data out of scope), `API-PUSH-01` (push notifications on the server), `API-CFG-06` (metrics, health, and API docs not public), `API-LLM-01..06` (OWASP Top 10 for LLM Applications 2025).
  - Servers: `SRV-DNS-01..05` (registrar lock, DNSSEC, dangling records, SPF/DKIM/DMARC/MTA-STS, origin-IP secrecy), `SRV-FW-04..06` (subnet tiers and network ACLs, default security groups, persistent IPv6-aware host firewall), `SRV-PROXY-07..09` (loopback-only app, catch-all default server, method allow-list), `SRV-BAN-01..02` (automated IP banning; real client IP), `SRV-CTR-09` (container runtimes bypassing the host firewall), `SRV-CLOUD-09` (object storage), `SRV-CDN-01` (no caching of private responses, web cache deception).
  - Databases: `DB-RET-04` (remove test data and accounts before launch).
  - Verification: `VER-EXT-01` (external exposure checks).
- Intake questions for OTP, push, AI/LLM, admin plane, unauthenticated data-storing endpoints, presigned uploads, custom domain and email, CDN, object storage, shell access, and provider accounts.
- Final-report sections: deployment order and rollback, manual actions for the owner, residual and accepted risks, not verified, checked and fine.
- CI example job `exposure`: sensitive and scanner paths, docs and metrics, unknown Host, security headers, TRACE, direct origin access, open ports, and DNS checks (CAA, DNSSEC, SPF, DMARC).

### Changed
- Clarified existing rules (IDs unchanged): `XC-SEC-06` (secrets pasted into chats or AI sessions count as leaked), `XC-RATE-01` (per-account keys for authenticated traffic), `MOB-NET-02` (explicit `usesCleartextTraffic="false"`), `MOB-PLAT-01` (no tokens in deep links), `MOB-PRIV-01` (merged-manifest and library permissions), `MOB-RES-03` (release smoke test after shrinking), `MOB-RES-05` (never ship debug-signed builds), `FE-HDR-01` (automated header test), `FE-CSP-04` (E2E against the production build), `FE-BUILD-01` (more bundlers, proxy `.map` 404), `API-SESS-05` (hashed refresh tokens, family lifetime), `API-CFG-03` (hop count must match the real proxy count), `API-INV-02` (URL-API construction, redirects, response cap), `SRV-OS-05` (SYN cookies, ICMP limits), `SRV-PROXY-06` (scanner paths and `.map`), `SRV-WAF-02` (secret header or mTLS when IPs can't be restricted).
- `SKILL.md`: lockout-safe step guidance, relevance shortcuts for the new areas, and the new report sections.
- `MOB-LEAK-03`, `MOB-PLAT-05`, `FE-DOM-03`: concrete grep-based verify steps instead of "code review".

### Fixed
- HSTS `preload` is no longer in the default header value: `FE-HDR-01` and `SRV-TLS-03` now add it only when the preload readiness conditions are met (the two rules were inconsistent).
- PQC: hybrid ECDHE-MLKEM for TLS is now cited as RFC 10024 (it was a draft); Go `crypto/mldsa` confirmed in Go 1.27; Windows Schannel, Azure Front Door, Azure App Service, and Android platform TLS status updated from "unverified" with sources dated 2026-12-07 (`PQC-TLS-01`, `PQC-TLS-04`, `PQC-HYB-01`, `PQC-SRV-02`, `PQC-MOB-02`, `PQC-BE-03`, `PQC-BE-05`); testssl.sh command corrected (`VER-TLS-01`).
- README Codex badge now points to the current Codex skills docs.

### Deprecated
- Nothing.

## [1.0.0] — 2026-12-07

### Added
- `SKILL.md` with frontmatter for Claude Code and Codex: an 8-phase workflow (intake → set up tracking → audit → plan → step-by-step fix → verify → completeness gate → report), operating rules, change tags, and the reference-file routing table.
- 373 rules with unique IDs across 8 reference files:
  - `01-cross-cutting.md` (52): threat modeling, SSDF, secrets, supply chain (SBOM/SLSA/Sigstore), logging, errors, rate limits, headers, validation, least privilege, crypto baseline, data protection and compliance mapping, incident response, backups.
  - `02-mobile.md` (48): MASVS v2.1 storage, network and pinning, auth and biometrics, platform/IPC, WebView, leakage, resilience, privacy, plus Flutter- and React Native-specific rules.
  - `03-web-frontend.md` (45): XSS and Trusted Types, strict CSP, CSRF, clickjacking, CORS, SRI, cookies, token storage, DOM issues, third-party scripts, redirects, headers, Next.js/SSR, build hygiene.
  - `04-backend-api.md` (68): authentication (Argon2id, MFA, passkeys), sessions, authorization (BOLA/BFLA/BOPLA, tenancy), JWT, injection, SSRF, deserialization, uploads, mass assignment, business logic, GraphQL, WebSockets, webhooks, idempotency, inventory, framework config, app-level crypto.
  - `05-servers-infra.md` (61): CIS OS hardening, SSH (with PQ KEX), firewall, TLS, reverse proxies, containers, Kubernetes, cloud IAM, WAF/DDoS, patching.
  - `06-databases.md` (36): isolation, TLS, encryption at rest and field-level, privileges, RLS (Postgres/Supabase), Firebase rules, Redis, MongoDB, MySQL, backups, audit, retention.
  - `07-pqc.md` (48): threat model (HNDL vs. forgery), standards status (FIPS 203/204/205, FIPS 206 draft, HQC, NIST IR 8547, CNSA 2.0), principles, a 9-step migration playbook, per-layer guidance, config and code snippets with minimum versions, verification methods, sources.
  - `08-verification-ci.md` (15): tool matrix, SAST/SCA/secrets/DAST/mobile/containers/IaC/TLS/SBOM/signing, required checks, security tests, definition of done, coverage gate, severity rubric.
- `00-master-checklist.md` generated 1:1 from the layer files (self-audit passed in both directions).
- Templates: intake questionnaire (groups A–D), coverage matrix (all 373 IDs), final report.
- `examples/github-actions-security.yml`: gitleaks, Semgrep, CodeQL, OSV-Scanner + ecosystem audits, Trivy, Checkov, mobsfscan, Syft SBOM, ZAP baseline (staging), testssl.sh + hybrid PQ TLS check, ssh-audit + PQ KEX check.
- README, AGENTS.md (Codex pointer), LICENSE (MIT), SECURITY.md, CONTRIBUTING.md.

### Verified
- PQC platform support verified from official sources on 2026-12-07 (see `references/07-pqc.md` §8).
