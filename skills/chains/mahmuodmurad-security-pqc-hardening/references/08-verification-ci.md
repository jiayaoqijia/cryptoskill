# 08 — Verification, CI, and definition of done

> Open this file in the **Verify** phase of every run, and whenever you add or modify CI.
> The ready-to-adapt workflow is `examples/github-actions-security.yml`. Equivalent jobs work in GitLab CI, Azure Pipelines, Bitbucket, Jenkins, or CircleCI. Translate the jobs to the CI tool named in the intake.
> Tool versions change; pin them (XC-SUP-06) and check each tool's current install docs before you add it.

---

## Tool matrix (by layer)

| Layer | SAST | SCA | Secrets | DAST / runtime | Config / IaC | Other |
|---|---|---|---|---|---|---|
| Cross-cutting | Semgrep (`p/default`, `p/owasp-top-ten`, `p/secrets`), CodeQL | OSV-Scanner, Dependabot/Renovate | gitleaks, trufflehog | — | — | Syft (SBOM), cosign, OpenSSF Scorecard |
| Mobile | Semgrep (mobile rules), MobSF static, Android Lint | Gradle dependency-check / OSV, `flutter pub outdated`, `npm audit` (RN) | gitleaks on repo **and** on the extracted APK/IPA | MobSF dynamic, Frida-based MASTG tests | — | `apkanalyzer`, `codesign -d --entitlements` |
| Web frontend | Semgrep (JS/TS, React, Angular), CodeQL JS, ESLint security plugins | `npm audit` / `pnpm audit` / OSV | gitleaks on `dist/` / `.next/` | OWASP ZAP baseline / full scan | — | CSP Evaluator, securityheaders checks |
| Backend / API | Semgrep, CodeQL (JS/TS, Python, Go, Java/Kotlin, C#, Ruby), gosec, Bandit, SpotBugs+FindSecBugs, Psalm/PHPStan security | `npm audit`, `pip-audit`, `govulncheck`, `dotnet list package --vulnerable`, `composer audit`, OWASP Dependency-Check | gitleaks | OWASP ZAP API scan (OpenAPI), Schemathesis | — | authorization-matrix tests |
| Servers / infra | — | Trivy image | Trivy secret scanner | testssl.sh, ssh-audit, nmap | Trivy config, Checkov, kube-bench, kubescape, Lynis/OpenSCAP | Prowler / ScoutSuite (cloud) |
| Databases | Semgrep SQL-injection rules | — | gitleaks (connection strings) | pgTAP RLS tests, Firebase emulator rules tests | Checkov (RDS/Cloud SQL IaC), Supabase Security Advisor | restore tests |
| PQC | Semgrep custom rules for algorithm literals outside the crypto module | — | — | `openssl s_client -groups`, `ssh -v`, Wireshark | — | ACVP / CCTV KAT tests, CBOM generation |

---

## Rules

### VER-SAST

#### VER-SAST-01 · MUST
**Rule:** Run SAST (Semgrep and/or CodeQL, plus the language-specific tools in the matrix) on every PR. Block merges on new High or Critical findings. Triage existing findings with documented suppressions (reason + expiry).
**Why:** It catches injection, XSS, weak crypto, and dangerous APIs before merge.
**Verify:** CI job present; latest run green; the suppression file has reasons.
**Ref:** NIST SSDF PW.7.2; ASVS 5.0 V15

#### VER-SAST-02 · SHOULD
**Rule:** Add project-specific Semgrep rules for this skill's high-value checks: raw HTML sinks without sanitizer (FE-XSS-01), raw SQL APIs (API-INJ-01), TLS-verification disable flags (SRV-TLS-10, MOB-NET-04), algorithm literals outside the crypto module (PQC-AGI-01), and `service_role` in client code (DB-RLS-02).
**Why:** Generic rules miss project conventions.
**Verify:** `.semgrep/` folder with rules and tests (`semgrep --test`).
**Ref:** NIST SSDF PW.7

### VER-SCA

#### VER-SCA-01 · MUST
**Rule:** Run SCA on every PR and on a daily schedule for every ecosystem in the repo (XC-SUP-02). Fail on fixable Critical or High findings.
**Why:** It catches known-vulnerable dependencies.
**Verify:** CI job; Dependabot or Renovate config.
**Ref:** OWASP Top 10 2021 A06; NIST SSDF RV.1

### VER-SECRET

#### VER-SECRET-01 · MUST
**Rule:** Run secret scanning in CI over the full history on the default branch and the diff on PRs (gitleaks), plus trufflehog verified-only scans on a schedule. Scan build artifacts too (FE-BUILD-02, MOB-STORE-02).
**Why:** It catches secrets that bypassed pre-commit.
**Verify:** CI job; 0 unresolved findings.
**Ref:** XC-SEC-01, XC-SEC-04; CWE-798

### VER-CRYPTO

#### VER-CRYPTO-01 · SHOULD
**Rule:** Run the cryptographic inventory scan in CI on every push and pull request: `python3 tools/pqc_scan.py . --fail-on high` (the skill's `scripts/pqc_scan.py`, copied into the repo; standard library only, read-only). Accepted exceptions live in `.pqcignore` with a `# reason` each and are reviewed with the risk register (XC-SUP-11).
**Why:** It stops new quantum-vulnerable or broken crypto, and new PQ-blocking group pins, from merging unnoticed.
**Verify:** CI log shows the scan step passing; job `pqc-scan` in `examples/github-actions-security.yml`.
**Ref:** NIST SSDF PW.7, PW.8; NIST IR 8547

### VER-DAST

#### VER-DAST-01 · SHOULD
**Rule:** Run the OWASP ZAP baseline scan (passive) against staging on every deploy, and a full or API scan (`zap-api-scan.py` with the OpenAPI spec) weekly or before release. **Never** point active scans at production without written approval.
**Why:** It finds runtime issues such as headers, cookies, injection, and misconfiguration.
**Verify:** ZAP reports archived; High alerts triaged.
**Ref:** ASVS 5.0 (verification); NIST SSDF PW.8

### VER-MOB

#### VER-MOB-01 · MUST · mobile
**Rule:** Run a MobSF static scan on every release build (APK/AAB/IPA), and a MASTG-based dynamic test pass (storage, network, platform, resilience) before major releases.
**Why:** It checks the shipped binary, not just the source.
**Verify:** MobSF report archived per release; no High findings open without a decision.
**Ref:** OWASP MASVS v2.1; OWASP MASTG

### VER-CTR

#### VER-CTR-01 · MUST · containers
**Rule:** Run `trivy image` on every built image (vulnerabilities + secrets + misconfiguration), fail on fixable Critical or High findings, and rescan registry images daily.
**Why:** It catches vulnerable or misconfigured images.
**Verify:** CI job; registry scanning enabled.
**Ref:** SRV-CTR-05; NIST SP 800-190

### VER-IAC

#### VER-IAC-01 · MUST · IaC
**Rule:** Run Checkov and/or `trivy config` on Terraform, CloudFormation, Kubernetes manifests, Helm charts, and Dockerfiles on every PR. Run kube-bench or kubescape against clusters on a schedule.
**Why:** It catches misconfigurations before they reach the cloud.
**Verify:** CI job; findings triaged.
**Ref:** SRV-CLOUD-07; CIS Benchmarks

### VER-TLS

#### VER-TLS-01 · MUST · servers
**Rule:** Run `testssl.sh` (and `ssh-audit` for SSH) against every public endpoint after TLS or SSH changes and on a weekly schedule, and run the PQ negotiation check (`openssl s_client -groups X25519MLKEM768`) from an OpenSSL ≥ 3.5 container.
**Why:** It proves the TLS posture and PQ negotiation in production.
**Verify:** Reports archived; PQ check output saved as evidence (PQC-TLS-05).
**Ref:** SRV-TLS-*; PQC-TLS-01

### VER-EXT

#### VER-EXT-01 · MUST
**Rule:** After every infrastructure or proxy change, and on a schedule, verify exposure **from outside** your network: a full TCP port scan over IPv4 and IPv6 (only intended ports open); unknown `Host` or SNI gets no content (SRV-PROXY-08); `/.env`, `/.git/config`, `*.map`, scanner paths, API docs, and metrics return 404 or 401; security headers are present on pages, assets, and errors; TLS and PQ group checks pass (VER-TLS-01); DNS checks pass (CAA, DNSSEC, SPF/DMARC); and a direct request to the origin IP that bypasses the CDN is refused.
**Why:** Configs that look right from inside the network often leak something from outside.
**Verify:** The script or CI job output (job `exposure` in `examples/github-actions-security.yml`) is archived with the change.
**Ref:** NIST SP 800-115; OWASP WSTG-CONF; CIS Controls v8 18

### VER-SBOM

#### VER-SBOM-01 · MUST
**Rule:** Generate an SBOM (Syft, CycloneDX) for each release artifact, attach it to the release, and keep the CBOM (PQC-INV-01) up to date in the same pipeline where possible.
**Why:** It gives fast impact analysis and tracks crypto assets.
**Verify:** SBOM attached to the latest release.
**Ref:** XC-SUP-03; PQC-INV-01

### VER-SIGN

#### VER-SIGN-01 · SHOULD
**Rule:** Sign release artifacts and images and generate provenance attestations in CI (cosign keyless, `actions/attest-build-provenance`), and verify them in deploy.
**Why:** It proves artifact integrity and origin.
**Verify:** `cosign verify` / `gh attestation verify` succeed.
**Ref:** XC-SUP-04, XC-SUP-05; SLSA v1.0

### VER-GATE

#### VER-GATE-01 · MUST
**Rule:** Make the security jobs **required status checks** on the protected default branch (XC-SDLC-03).
**Why:** Optional checks get ignored.
**Verify:** Branch ruleset lists the required checks.
**Ref:** NIST SSDF PS.1

### VER-TEST

#### VER-TEST-01 · MUST
**Rule:** Keep security unit and integration tests in CI: authorization matrix (API-AUTHZ-07), RLS and Firebase rules tests (DB-RLS-03, DB-FB-02), webhook signature tests (API-HOOK-01), JWT negative tests (API-JWT-01/02), input validation fuzz cases, and PQC KATs (PQC-TEST-01).
**Why:** It stops regressions of the controls you just added.
**Verify:** Test files are referenced in the coverage matrix as evidence.
**Ref:** NIST SSDF PW.8; ASVS 5.0

### VER-DOD

#### VER-DOD-01 · MUST
**Rule:** Every step the agent performs meets the **Definition of Done** below before it is marked DONE in the coverage matrix.
**Why:** It gives uniform, evidence-backed completion.
**Verify:** Each DONE row cites evidence that satisfies the DoD.
**Ref:** SKILL.md workflow

### VER-COV

#### VER-COV-01 · MUST
**Rule:** Before the final report, re-read `references/00-master-checklist.md` in full, confirm **every relevant rule ID** is in the project's coverage matrix with exactly one final status (no empty or TODO statuses), and compute the coverage numbers.
**Why:** Nothing gets skipped silently.
**Verify:** The final report's "Completeness gate" section is filled in with counts that match the matrix.
**Ref:** SKILL.md §Completeness

---

## Definition of done (per step)

A change step is **DONE** only when **all** of these are true:

1. **Explained:** the user was told what will change, why (rule IDs), and the risk or rollback.
2. **Implemented:** minimal diff; no unrelated refactors; no security control weakened; no secrets added.
3. **Ran:** the app builds and starts; for configs, a syntax check passes (`nginx -t`, `sshd -t`, `haproxy -c -f`, `caddy validate`, `terraform validate`, `kubectl apply --dry-run=server`).
4. **Tested:** existing tests pass; new or updated tests cover the rule (positive **and** negative case); the relevant scanner (from the tool matrix) is clean for this change.
5. **Reviewed:** self-review of the diff against the rule's **Verify** line; the evidence (command output, test name, file:line, commit SHA) is recorded in the coverage matrix.
6. **Confirmed:** the user confirmed before the next step (unless they explicitly approved batching).

An audit-only finding is **recorded** when it has: rule ID, severity, location (file:line or endpoint), evidence, and a recommended fix.

---

## Severity rubric (for findings)

| Severity | Typical examples |
|---|---|
| **Critical** | RCE, auth bypass, SQL injection on reachable endpoint, exposed secrets with prod access, public DB or bucket with PII, Firebase/Supabase open rules, TLS verification disabled in prod clients |
| **High** | BOLA/BFLA, stored XSS, SSRF to metadata, missing MFA for admins, weak password hashing, JWT `alg` confusion possible, no rate limit on login, vulnerable dependency with known exploit (CISA KEV) |
| **Medium** | Missing CSP or HSTS, reflected XSS needing interaction, verbose errors, missing security logging, no restore tests, classical-only TLS for long-lived sensitive data (HNDL) where PQ is available |
| **Low** | Version banners, missing `Permissions-Policy`, minor hardening gaps, missing CBOM fields |
