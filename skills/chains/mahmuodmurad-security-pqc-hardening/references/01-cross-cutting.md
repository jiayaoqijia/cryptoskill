# 01 — Cross-cutting rules (apply to every project)

> Open this file for **every** run. These rules apply to all layers.
> Rule format: `ID · LEVEL [· scope]`, then **Rule**, **Why**, **Verify**, **Ref**.
> Keywords MUST / SHOULD / MAY follow RFC 2119 / RFC 8174.

---

## XC-ARCH — Architecture principles

#### XC-ARCH-01 · MUST
**Rule:** Apply defense in depth: every layer (DNS and edge, network ACLs, cloud firewall, host firewall, reverse proxy, application, database) enforces its own controls with default deny, and no layer assumes a previous layer already filtered the request. The application authenticates, authorizes, and validates every request itself, even behind a WAF, VPN, API gateway, or private network. Never weaken or skip a control because another layer "already covers it". Assume any newly exposed host, domain, or port is scanned within minutes.
**Why:** Outer layers get bypassed (origin IP leaks, internal SSRF, misrouting, misconfiguration), so a single layer is a single point of failure.
**Verify:** For each critical path, test with the outer layer bypassed: request the origin directly instead of through the CDN, call the API without the UI, call internal services from another internal host. The inner layer still rejects unauthenticated, unauthorized, or invalid requests. The threat model (XC-TM-01) lists the controls per layer.
**Ref:** NIST SP 800-207 (Zero Trust); NIST SP 800-53 SC-7, SA-8; ASVS 5.0 V15; CWE-693

---

## XC-TM — Threat modeling

#### XC-TM-01 · MUST
**Rule:** Produce a STRIDE threat model per system: data-flow diagram, trust boundaries, assets, and threats per element (Spoofing, Tampering, Repudiation, Information disclosure, Denial of service, Elevation of privilege). Each threat gets a mitigation and links to rule IDs.
**Why:** Controls with no threat behind them get misplaced, and real threats get missed.
**Verify:** `security/threat-model.md` (or equivalent) exists, lists trust boundaries, and every High threat maps to at least one rule ID in the coverage matrix.
**Ref:** NIST SSDF PW.1.1; ASVS 5.0 V15 (Secure Coding and Architecture); OWASP Threat Modeling Cheat Sheet

#### XC-TM-02 · SHOULD
**Rule:** Update the threat model whenever a new trust boundary, data store, external integration, or auth flow is added.
**Why:** A threat model that is out of date gives false assurance.
**Verify:** The threat model's change history matches the architecture changes in the PRs or commits.
**Ref:** NIST SSDF PW.1.2

#### XC-TM-03 · SHOULD
**Rule:** Write abuse cases (misuse stories) for every business-critical flow: payments, signup, password reset, invites, coupons, exports.
**Why:** Business-logic attacks don't show up in a list of technical threats.
**Verify:** Every critical flow has at least one abuse case with a test or control linked to it.
**Ref:** OWASP API Top 10 2023 API6; CWE-840

---

## XC-SDLC — Secure development lifecycle

#### XC-SDLC-01 · MUST
**Rule:** Adopt the NIST SSDF practice groups: Prepare the Organization (PO), Protect the Software (PS), Produce Well-Secured Software (PW), and Respond to Vulnerabilities (RV). Record the owner of each one.
**Why:** Security has to be part of the process, not a one-off event.
**Verify:** `SECURITY.md` or `security/sdlc.md` names an owner and the tooling for PO/PS/PW/RV.
**Ref:** NIST SP 800-218 (SSDF v1.1)

#### XC-SDLC-02 · MUST
**Rule:** Pick and record a target ASVS level: L1 for every app, L2 for apps that handle PII, payments, or health data, L3 for critical or government systems. For mobile, also record the MASVS profile (L1, L2, or R).
**Why:** The level decides how deep each rule must go, and gives you something to measure against.
**Verify:** The level appears in the coverage-matrix header and the final report.
**Ref:** ASVS 5.0 "Using the ASVS"; MASVS v2.1

#### XC-SDLC-03 · MUST
**Rule:** Protect the default branch: require PR review (at least 1, and 2 for security-sensitive paths), required status checks (Section 08), no force-push, and signed commits or verified authorship where possible.
**Why:** It stops unreviewed or malicious changes from reaching production.
**Verify:** Branch protection or ruleset settings are exported or screenshotted; a test PR with no review is blocked.
**Ref:** NIST SSDF PS.1.1; SLSA v1.0 Source track; CIS Software Supply Chain Security Guide 1.x

#### XC-SDLC-04 · SHOULD
**Rule:** Add `CODEOWNERS` entries that require a security-aware reviewer for auth, crypto, infra, and CI files.
**Why:** The riskiest files get an expert reviewer.
**Verify:** `CODEOWNERS` covers `**/auth/**`, `**/crypto/**`, `.github/workflows/**`, IaC folders, and DB migrations.
**Ref:** NIST SSDF PW.7.1

#### XC-SDLC-05 · MUST
**Rule:** Keep every security-relevant configuration as code in version control: application config, reverse proxy, host firewall, IP-ban rules, SSH config, DNS records, cloud and network resources, container and Kubernetes manifests, CI pipelines, and mobile build and signing configuration (without the secrets). Changes go through review. No manual one-off changes in consoles or on servers. Where a provider only offers a console, document the exact settings in the repo and re-check them on a schedule.
**Why:** Manual changes drift, can't be reviewed or rolled back, and are lost when hosts are rebuilt.
**Verify:** Each layer in scope maps to a file in the repo (cite it as evidence in the coverage matrix); drift detection (`terraform plan` shows no changes, config management in check mode, or a scheduled comparison) is clean.
**Ref:** NIST SSDF PO.3, PS.1; CIS Controls v8 4.1; NIST SP 800-53 CM-2, CM-3

#### XC-SDLC-06 · MUST
**Rule:** Every security change has a written deployment order and a tested rollback step. Changes that can lock you out (host firewall default deny, SSH config, cloud firewall or security-group rules, MFA or SSO enforcement, certificate pinning, HSTS preload, DNSSEC, WAF blocking mode) also follow a lockout-safe procedure: keep a second admin session open, add and test the allow rule before the deny rule, validate syntax first (`sshd -t`, `nginx -t`, `nft -c -f <file>`), schedule an automatic revert where possible (for example an `at` job that restores the previous rules unless cancelled), and apply to a non-production host first.
**Why:** Hardening changes that lock out administrators or users cause outages and pressure to remove the control.
**Verify:** The change record or PR lists the order, the rollback command, and the lockout safeguards; the rollback was exercised in staging.
**Ref:** NIST SP 800-53 CM-3, CM-4; NIST SSDF PW.9

#### XC-SDLC-07 · SHOULD
**Rule:** Ship security fixes as small, single-concern commits or PRs (one finding or rule ID each), and require explicit approval for production deploys (a protected deployment environment with required reviewers, or the platform's manual-approval setting).
**Why:** Single-concern changes are easy to review, bisect, and revert, and deploy approval stops unreviewed changes from reaching production.
**Verify:** Commit history shows one finding or rule ID per commit; the production environment shows required reviewers or manual approval.
**Ref:** NIST SSDF PS.1, PW.7; OWASP Top 10 CI/CD Security Risks CICD-SEC-1

#### XC-SDLC-08 · SHOULD
**Rule:** After hardening, persist the project's security rules for future work: add the relevant parts of `templates/project-rules-block.md` (secrets, auth, validation, crypto and PQ baseline) to the agent instruction file the repo uses (`CLAUDE.md`, `AGENTS.md`, or both), adapted to the project's paths. Update the block on later runs instead of duplicating it.
**Why:** Coding agents and new contributors repeat old mistakes unless the rules travel with the repo.
**Verify:** The instruction file contains the block once, with project-specific paths, and links to `security/final-report.md`.
**Ref:** NIST SSDF PO.1, PO.2; OWASP SAMM Governance

---

## XC-SEC — Secrets management

#### XC-SEC-01 · MUST
**Rule:** No secrets (API keys, passwords, private keys, tokens, connection strings) in source code, Git history, container images, mobile or web bundles, CI logs, or tickets.
**Why:** Anything committed can be cloned, cached, and leaked forever.
**Verify:** `gitleaks detect --source . --log-opts="--all"` and `trufflehog git file://. --only-verified` both report 0 findings.
**Ref:** ASVS 5.0 V13.3; CWE-798; CWE-312; MASVS-STORAGE-1

#### XC-SEC-02 · MUST
**Rule:** Load runtime secrets from a secret manager (AWS Secrets Manager or SSM, GCP Secret Manager, Azure Key Vault, HashiCorp Vault, Doppler, 1Password Secrets Automation, or Kubernetes External Secrets). Never commit `.env` files. Commit only `.env.example`, with fake values.
**Why:** It centralizes access control, audit, and rotation.
**Verify:** `.gitignore` contains `.env*` except `.env.example`; config code reads secrets from the manager or injected env vars; no secret literals in IaC.
**Ref:** ASVS 5.0 V13.3.1; CIS Controls v8 3.11

#### XC-SEC-03 · MUST
**Rule:** Every secret has an owner, a documented rotation period (90 days or less for static credentials, or use dynamic or short-lived credentials), and a tested rotation procedure that needs no code change.
**Why:** Leaked long-lived secrets give long-lived access.
**Verify:** The secret inventory lists the owner, rotation period, and last rotation date; a rotation dry-run succeeded.
**Ref:** NIST SP 800-57 Pt1 Rev5 §5.3; ASVS 5.0 V13.3

#### XC-SEC-04 · MUST
**Rule:** Run secret scanning on pre-commit (gitleaks or trufflehog hook) and in CI on every push. Enable platform push protection (for example, GitHub secret scanning push protection).
**Why:** Leaks are caught before they reach the remote.
**Verify:** `.pre-commit-config.yaml` or an equivalent hook exists; a CI job runs gitleaks; push protection is enabled.
**Ref:** NIST SSDF PS.1.1; CWE-798

#### XC-SEC-05 · MUST
**Rule:** Use separate secrets per environment (dev, staging, prod) and per service. Prod secrets are never available to dev machines or to CI for pull requests from forks.
**Why:** A compromise stays contained in one environment.
**Verify:** The secret manager paths or namespaces differ per environment; CI uses environment-scoped secrets with required reviewers for prod.
**Ref:** ASVS 5.0 V13.3; CIS Controls v8 3.3

#### XC-SEC-06 · MUST
**Rule:** When a secret leaks (including any secret disclosed outside the secret manager: pasted into a chat or AI assistant session, a ticket, a screenshot, a log, or a shared document), revoke and rotate it first, then remove it from history (git-filter-repo or BFG), then investigate access logs.
**Why:** Rewriting history doesn't invalidate a credential that is already leaked.
**Verify:** The incident runbook has a "leaked secret" playbook in this order.
**Ref:** NIST SP 800-61 Rev3; CWE-798

---

## XC-SUP — Dependencies and supply chain

#### XC-SUP-01 · MUST
**Rule:** Commit lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `poetry.lock` or `uv.lock`, `go.sum`, `Gemfile.lock`, `composer.lock`, `pubspec.lock`, `Podfile.lock`, `gradle.lockfile` or version catalogs). CI installs in frozen mode (`npm ci`, `pnpm i --frozen-lockfile`, `pip install --require-hashes`, `uv sync --locked`, `flutter pub get --enforce-lockfile`).
**Why:** Builds are reproducible, and dependencies can't drift silently.
**Verify:** Lockfiles are present and CI logs show the frozen install command.
**Ref:** SLSA v1.0 Build track; NIST SSDF PS.3; CWE-1357

#### XC-SUP-02 · MUST
**Rule:** Run SCA on every PR and on a daily schedule (OSV-Scanner plus the ecosystem tool: `npm audit`, `pip-audit`, `govulncheck`, `dotnet list package --vulnerable`, `composer audit`, OWASP Dependency-Check or Gradle plugins). Fail the build on Critical or High findings that have a fix available.
**Why:** Known-vulnerable components are among the most exploited weaknesses.
**Verify:** A CI job exists (see `examples/github-actions-security.yml`); the latest run passes or has documented exceptions.
**Ref:** OWASP Top 10 2021 A06; ASVS 5.0 V15.2; CWE-1395

#### XC-SUP-03 · MUST
**Rule:** Generate an SBOM (CycloneDX or SPDX) for every release artifact (app, container image, mobile build) and store it with the release.
**Why:** When the next zero-day lands, you can answer "are we affected?" in minutes.
**Verify:** `syft <artifact> -o cyclonedx-json` output is attached to the release, or the image has an SBOM attestation.
**Ref:** NIST SSDF PS.3.2; US EO 14028 §4(e); NTIA SBOM Minimum Elements

#### XC-SUP-04 · SHOULD
**Rule:** Produce SLSA build provenance (Build L2 or higher) for release artifacts, for example `actions/attest-build-provenance` or the SLSA GitHub generator.
**Why:** It proves an artifact came from your source and your builder.
**Verify:** `gh attestation verify <artifact> --repo <org>/<repo>` succeeds.
**Ref:** SLSA v1.0 Build L2/L3

#### XC-SUP-05 · SHOULD
**Rule:** Sign release artifacts and container images (Sigstore cosign keyless, or a KMS-backed key), and verify the signature at deploy time.
**Why:** It stops tampered or unauthorized artifacts from being deployed.
**Verify:** `cosign verify <image> --certificate-identity ... --certificate-oidc-issuer ...` passes in the deploy pipeline or admission controller.
**Ref:** SLSA v1.0; NIST SSDF PS.2.1; Sigstore docs

#### XC-SUP-06 · MUST
**Rule:** Pin third-party CI actions and reusable workflows to a full commit SHA. Set the workflow `permissions:` to least privilege (default `contents: read`). Never use `pull_request_target` with a checkout of untrusted code.
**Why:** CI is a high-value target (tag hijacking, poisoned pipelines).
**Verify:** `grep -R "uses:" .github/workflows` shows `@<40-hex>` for third-party actions; every workflow declares `permissions:`.
**Ref:** OWASP Top 10 CI/CD Security Risks CICD-SEC-4, CICD-SEC-8; CWE-829

#### XC-SUP-07 · MUST
**Rule:** Vet every new dependency before adding it: maintenance activity, number of maintainers, downloads, license, typosquatting check, install scripts, and the OpenSSF Scorecard.
**Why:** Malicious and abandoned packages are the main supply-chain entry point.
**Verify:** The PR description for a new dependency includes a vetting note; `npm config get ignore-scripts` is true in CI where possible.
**Ref:** OpenSSF Scorecard; NIST SSDF PW.4.1; CWE-1104

#### XC-SUP-08 · MUST
**Rule:** Prevent dependency confusion: scope internal packages (for example `@org/`), set the registry explicitly per scope (`.npmrc`, `pip.conf` index settings with no unconditional `--extra-index-url`), and reserve internal names on public registries.
**Why:** Attackers publish public packages with the same names as your internal ones.
**Verify:** The registry config files map internal scopes to the private registry only.
**Ref:** CWE-427; OWASP CICD-SEC-3

#### XC-SUP-09 · SHOULD
**Rule:** Enable automated dependency update PRs (Dependabot or Renovate) for app dependencies, base images, and CI actions, with grouping and auto-merge only for patch updates whose tests pass.
**Why:** Patch latency is the window for exploitation.
**Verify:** `.github/dependabot.yml` or `renovate.json` covers every ecosystem in the repo.
**Ref:** NIST SSDF RV.2; CIS Controls v8 7.4

#### XC-SUP-10 · SHOULD
**Rule:** Remove unused dependencies, build plugins, and packages on a schedule (`knip` or `depcheck`, `deptry`, `go mod tidy`, `composer unused`, Gradle dependency analysis, a review of `dotnet list package`), and prefer the platform's standard library over small single-purpose packages.
**Why:** Every unused package is attack surface and alert noise with no benefit.
**Verify:** The unused-dependency tool reports no findings, or each remaining one is justified in the PR.
**Ref:** NIST SSDF PW.4; OpenSSF Concise Guide for Evaluating Open Source Software; CWE-1104

#### XC-SUP-11 · MUST
**Rule:** When a known vulnerability can't be fixed yet (no patched version, or the fix needs a major upgrade), record a risk acceptance: advisory ID, affected package and dependency path, reachability analysis (is the vulnerable code reachable at runtime, or build-time only?), compensating controls, owner, and a revisit date or trigger (for example "next framework SDK upgrade"). Configure scanners to ignore only that advisory ID, with an expiry.
**Why:** Silent ignores hide real risk, while documented, expiring exceptions keep it visible.
**Verify:** `security/risk-acceptances.md` (or the scanner's ignore file) has one entry per ignored advisory, each with reason, owner, and expiry; there are no blanket severity ignores.
**Ref:** NIST SSDF RV.2.2; NIST SP 800-40 Rev4; PCI DSS 4.0 Req 6.3.1

---

## XC-LOG — Logging and monitoring

#### XC-LOG-01 · MUST
**Rule:** Log security events: authentication success and failure, MFA changes, password or credential changes, authorization failures, admin actions, input validation failures at trust boundaries, rate-limit triggers, key or secret access, and config changes. Each entry includes UTC timestamp, actor, source IP, action, target, outcome, and a correlation ID.
**Why:** You can't detect or investigate what you didn't record.
**Verify:** Trigger each event in staging and confirm a structured log entry appears with every field.
**Ref:** ASVS 5.0 V16 (Security Logging and Error Handling); OWASP Top 10 2021 A09; CWE-778

#### XC-LOG-02 · MUST
**Rule:** Never log passwords, session IDs, tokens, API keys, private keys, full card numbers (PAN), CVV, health data, or national IDs. Mask or hash identifiers where correlation is needed.
**Why:** Logs are widely readable and kept for a long time, and they are a common breach source.
**Verify:** Grep the log config and code for logging of request bodies and headers (`Authorization`, `Cookie`); a redaction filter or allowlist serializer is in place; a sample of staging logs is clean.
**Ref:** ASVS 5.0 V16.2; CWE-532; PCI DSS 4.0 Req 3.3, 10.x

#### XC-LOG-03 · MUST
**Rule:** Use structured logging (JSON) and encode or strip CR/LF and control characters from user-controlled values.
**Why:** It prevents log injection and forged log entries.
**Verify:** A test that logs `"foo\r\nINFO fake"` produces a single escaped entry.
**Ref:** CWE-117; ASVS 5.0 V16.4

#### XC-LOG-04 · MUST
**Rule:** Ship logs off-host to a central store with access control, tamper resistance (append-only or WORM bucket), and retention that meets compliance (for example PCI DSS: 12 months, with 3 months immediately available).
**Why:** Attackers delete local logs.
**Verify:** The log pipeline config and the retention policy on the sink.
**Ref:** PCI DSS 4.0 Req 10.5; CIS Controls v8 8.9, 8.10

#### XC-LOG-05 · MUST
**Rule:** Alert on high-signal events: brute-force patterns, impossible travel, privilege escalation, spikes in 401/403/5xx, WAF blocks, secret-scanner hits, and fallback to non-PQ key exchange where PQ is required.
**Why:** Detection only helps if someone is told.
**Verify:** Alert rules exist and a test alert reached the on-call channel.
**Ref:** NIST CSF 2.0 DE.CM, DE.AE; ASVS 5.0 V16

#### XC-LOG-06 · SHOULD
**Rule:** Synchronize all hosts to trusted NTP (chrony with an authenticated source or the cloud time service) and log in UTC.
**Why:** Correlation across systems needs consistent time.
**Verify:** `chronyc tracking` offset is under 100 ms; log timestamps end in `Z`.
**Ref:** CIS Benchmarks (time synchronization); PCI DSS 4.0 Req 10.6

---

## XC-ERR — Error handling

#### XC-ERR-01 · MUST
**Rule:** Return generic error messages to clients (with an error ID). Never return stack traces, SQL errors, framework versions, file paths, or internal hostnames.
**Why:** Detailed errors give attackers a map of your system.
**Verify:** Force a 500 in staging; the response body has no stack trace or internal details; debug mode is off in prod config.
**Ref:** ASVS 5.0 V16.5; CWE-209; OWASP Top 10 2021 A05

#### XC-ERR-02 · MUST
**Rule:** Fail closed. If an authorization check, signature verification, decryption, or policy lookup throws an error, deny the request.
**Why:** Fail-open paths are a common way to bypass auth.
**Verify:** A unit test mocks the policy engine to throw and asserts deny (HTTP 403 or 500, never 200).
**Ref:** CWE-636; ASVS 5.0 V8 (Authorization)

#### XC-ERR-03 · MUST
**Rule:** Install a global exception handler for every runtime (HTTP framework, background workers, mobile app) that logs per XC-LOG-02 and returns per XC-ERR-01.
**Why:** Unhandled exceptions leak data and crash services.
**Verify:** A code reference to the handler exists, and so does a test.
**Ref:** CWE-755; ASVS 5.0 V16.5

---

## XC-RATE — Rate limiting and resource limits

#### XC-RATE-01 · MUST
**Rule:** Rate-limit by IP and by account on authentication, OTP, password reset, signup, search, export, and any expensive or enumerable endpoint. Return 429 with `Retry-After`. For authenticated traffic, key the limits by account and not only by IP, because many users can share one IP (carrier NAT, offices, proxies). Stricter limits apply to login, OTP, and password reset (API-OTP-02).
**Why:** It stops brute force, credential stuffing, enumeration, and cost blow-ups.
**Verify:** A load test (for example 50 requests in 10 s on login) receives 429 responses; the limiter config is in the repo.
**Ref:** OWASP API Top 10 2023 API4, API6; ASVS 5.0 V6.3; CWE-307, CWE-770

#### XC-RATE-02 · MUST
**Rule:** Enforce resource limits: maximum request body size, maximum JSON depth and array length, pagination caps (for example `limit` ≤ 100), query timeouts, upload size limits, and outbound call timeouts.
**Why:** It prevents resource exhaustion and DoS.
**Verify:** Send a 50 MB body and `?limit=100000`; both are rejected or capped.
**Ref:** OWASP API Top 10 2023 API4; CWE-400; CWE-770

---

## XC-HDR — Security header policy

#### XC-HDR-01 · MUST
**Rule:** Define security response headers in one place (edge, reverse proxy, or framework middleware), not ad hoc per route. The details are in FE-HDR-01, FE-CSP-*, and SRV-PROXY-04.
**Why:** Scattered headers drift and leave gaps.
**Verify:** One config file owns the headers; `curl -sI https://<host>/<random-route>` shows the full set on every route, including errors.
**Ref:** OWASP Secure Headers Project; ASVS 5.0 V3.4

---

## XC-VAL — Input validation and output encoding

#### XC-VAL-01 · MUST
**Rule:** Validate every input on the server at the trust boundary against an allowlist schema: type, length, range, format, and enum. Client-side validation is only for UX.
**Why:** Client checks can be bypassed trivially.
**Verify:** Each endpoint has a schema (zod, Joi, class-validator, Pydantic, Bean Validation, FluentValidation, Laravel FormRequest); fuzzing with invalid types returns 400.
**Ref:** ASVS 5.0 V2 (Validation and Business Logic); CWE-20

#### XC-VAL-02 · MUST
**Rule:** Encode output for the destination context: HTML body, HTML attribute, JavaScript, CSS, URL, SQL (parameters), shell (argument arrays), LDAP, and XML.
**Why:** Injection happens where data meets an interpreter.
**Verify:** Code review of sink usage; SAST rules for XSS and injection are clean.
**Ref:** ASVS 5.0 V1 (Encoding and Sanitization); CWE-79; CWE-74

#### XC-VAL-03 · MUST
**Rule:** Canonicalize (Unicode NFC or NFKC where appropriate, decode once, resolve paths) before validation. Reject double-encoded input.
**Why:** Encoding tricks bypass validators.
**Verify:** Test payloads `%252e%252e%252f` and Unicode homoglyphs are rejected.
**Ref:** CWE-180; CWE-22

#### XC-VAL-04 · SHOULD
**Rule:** Generate request and response schemas from one source (OpenAPI, JSON Schema, protobuf) and enforce them at runtime.
**Why:** Single-sourced contracts stop validation drift.
**Verify:** Runtime validation middleware is wired to the spec.
**Ref:** OWASP API Top 10 2023 API9; ASVS 5.0 V4 (API and Web Service)

---

## XC-PRIV — Least privilege

#### XC-PRIV-01 · MUST
**Rule:** Every human, service account, CI job, DB role, cloud role, and mobile permission gets the minimum privilege it needs. Avoid wildcards (`*`) in IAM actions or resources.
**Why:** It limits the blast radius of any compromise.
**Verify:** IAM policy review (IAM Access Analyzer, GCP Recommender, Azure Advisor); no `"Action": "*"` statements.
**Ref:** CIS Controls v8 5.4, 6.8; NIST SP 800-53 AC-6; CWE-250

#### XC-PRIV-02 · MUST
**Rule:** Separate environments (separate cloud accounts or projects for prod), and separate duties (people who deploy to prod ≠ unrestricted admins; break-glass accounts are audited).
**Why:** It prevents lateral movement and insider abuse.
**Verify:** The account or project structure; the break-glass procedure.
**Ref:** NIST SP 800-53 AC-5; ISO 27001:2022 A.5.3

---

## XC-ACCT — Provider and administrative accounts

#### XC-ACCT-01 · MUST
**Rule:** Enforce MFA (phishing-resistant passkeys or security keys where offered) on every account that can change the system or its data: code hosting (with organization-wide enforcement), CI/CD, cloud and PaaS consoles, domain registrar and DNS provider, CDN/WAF, email provider and the mailbox used for account recovery, object storage, monitoring, payment provider dashboards, and app-store developer consoles. Keep an inventory of these accounts with owner and MFA status. Use organization or team accounts instead of one person's private account where the provider allows it.
**Why:** Taking over one provider account (DNS, registrar, code host) bypasses every technical control.
**Verify:** The account inventory lists every provider with MFA = on; organization-level MFA enforcement is enabled where available (for example the code host's "require two-factor authentication" setting).
**Ref:** CIS Controls v8 6.3, 6.5; NIST SP 800-63B-4 (AAL2/AAL3); ASVS 5.0 V6

#### XC-ACCT-02 · MUST
**Rule:** Scope third-party provider API tokens (DNS, CDN, object storage, email, payment, monitoring, CI) to the minimum: one zone, one bucket, or one project, read-only where possible, and with an expiry. Never use account-wide or "global" API keys in automation. Record each token's owner, scope, and expiry in the secret inventory (XC-SEC-03).
**Why:** A leaked global token gives full control of the provider account, for example rewriting DNS to take over the domain.
**Verify:** The token inventory shows scoped tokens only; the provider console shows no global keys in use.
**Ref:** CIS Controls v8 5.4, 6.8; NIST SP 800-53 AC-6

---

## XC-CRY — Cryptography baseline

#### XC-CRY-01 · MUST
**Rule:** Never implement cryptographic primitives, protocols, or combiners yourself. Use audited, maintained libraries (OpenSSL 3.5+, BoringSSL, AWS-LC, Go stdlib, JCA/JDK, .NET, libsodium, Tink, CryptoKit, pyca/cryptography).
**Why:** Home-made crypto fails in subtle ways (timing, nonce reuse, padding oracles).
**Verify:** No custom implementations of AES, RSA, KEMs, HKDF, or similar in the codebase; crypto calls go through the central module (XC-CRY-02).
**Ref:** ASVS 5.0 V11 (Cryptography); CWE-327

#### XC-CRY-02 · MUST
**Rule:** Centralize crypto in one module or config that declares the approved algorithms, key sizes, and parameters, with algorithm identifiers (crypto-agility). Application code calls intent-level APIs (`encryptForStorage`, `signToken`), never raw primitives.
**Why:** You can swap algorithms (PQC) without touching every call site.
**Verify:** A single crypto config file; grep shows no direct primitive use outside it.
**Ref:** ASVS 5.0 V11.2 (crypto inventory and agility); NIST CSWP 39 (Crypto Agility)

#### XC-CRY-03 · MUST
**Rule:** Use only a CSPRNG for keys, tokens, IDs used as secrets, nonces, and salts (`crypto.randomBytes` or `crypto.getRandomValues`, `secrets`, `crypto/rand`, `SecureRandom`, `RandomNumberGenerator`, `random_bytes`).
**Why:** Predictable randomness breaks every control that depends on it.
**Verify:** Grep for `Math.random`, `random.random`, `math/rand`, `java.util.Random`, `rand()`, and `mt_rand` in security contexts; there should be 0 hits.
**Ref:** CWE-338; ASVS 5.0 V11.5

#### XC-CRY-04 · MUST
**Rule:** Don't use deprecated algorithms: MD5, SHA-1 (for signatures or integrity), DES/3DES, RC4, Blowfish, ECB mode, RSA keys under 2048 bits, RSA PKCS#1 v1.5 encryption (use OAEP), static IVs, TLS 1.0/1.1, or SSLv3. Plan to retire all quantum-vulnerable public-key crypto (RSA, ECDH, ECDSA, EdDSA) per NIST IR 8547 (deprecated after 2030, disallowed after 2035).
**Why:** These are broken or have a known retirement date.
**Verify:** SAST crypto rules (Semgrep `p/crypto`-style rulesets, CodeQL weak-crypto queries) are clean; `testssl.sh` shows no TLS 1.0/1.1.
**Ref:** NIST SP 800-131A Rev2; NIST IR 8547; CWE-327; CWE-328

#### XC-CRY-05 · MUST
**Rule:** Manage keys in a KMS or HSM (or the platform keystore on mobile) with key hierarchy (KEK → DEK envelope), rotation, access policies, and audit logs. Never keep raw long-term keys in app config.
**Why:** Key compromise is total compromise.
**Verify:** KMS key policies; the rotation setting is enabled; the app holds only wrapped DEKs.
**Ref:** NIST SP 800-57 Pt1 Rev5; ASVS 5.0 V11.1; PCI DSS 4.0 Req 3.6, 3.7

---

## XC-DATA — Data protection, privacy and compliance

#### XC-DATA-01 · MUST
**Rule:** Classify data (Public, Internal, Confidential, Restricted) and record, per data type, its sensitivity, legal basis, owner, storage location, and **confidentiality lifetime in years** (this feeds the PQC priority, PQC-INV-02).
**Why:** Protection and PQC urgency depend on what the data is and how long it must stay secret.
**Verify:** `security/data-inventory.md` exists with these columns.
**Ref:** ASVS 5.0 V14 (Data Protection); GDPR Art. 30; ISO 27001:2022 A.5.12

#### XC-DATA-02 · MUST
**Rule:** Minimize collection, and define and enforce retention periods for each data type.
**Why:** Data you don't hold can't leak.
**Verify:** The retention table exists, and deletion jobs exist (see DB-RET-01).
**Ref:** GDPR Art. 5(1)(c),(e); Egypt PDPL Law 151/2020; ASVS 5.0 V14

#### XC-DATA-03 · MUST
**Rule:** Map compliance targets from the intake to concrete controls: GDPR (DPA, DPIA, data subject rights, 72 h breach notice), PCI DSS 4.0 (CDE scope, Req 3/4/6/8/10/11), HIPAA (Security Rule safeguards, BAAs), SOC 2 (CC6–CC8), ISO 27001:2022 Annex A, Egypt PDPL 151/2020 (licensing or registration with the Data Protection Center, cross-border transfer conditions, breach notification). Record each mapping in the coverage matrix "Compliance" column.
**Why:** Compliance gaps are legal risks, not only technical ones.
**Verify:** The compliance mapping table is in the final report; any legal question is marked NEEDS-USER-DECISION (the agent is not a lawyer).
**Ref:** GDPR; PCI DSS v4.0.1; HIPAA 45 CFR 164 Subpart C; AICPA TSC 2017; ISO/IEC 27001:2022; Egypt Law 151/2020

#### XC-DATA-04 · MUST
**Rule:** Implement data-subject rights end to end: access and export in a portable format, rectification, erasure (DB-RET-02), restriction and objection, and consent withdrawal. Verify the requester's identity before acting. Record consent (what, when, which version of the notice). Load non-essential cookies, analytics, and advertising SDKs only after consent where the law requires it. Track every request against its legal deadline (for example one month under GDPR).
**Why:** These are legal obligations, and ad hoc handling sends data to the wrong person or misses deadlines.
**Verify:** Run a test request for a synthetic user: the export covers every store in the data inventory (XC-DATA-01); the identity check is enforced; consent records exist; with consent declined, no analytics requests leave the browser or app (network capture).
**Ref:** GDPR Art. 7, 12–22; ePrivacy Directive Art. 5(3); Egypt PDPL Law 151/2020; ASVS 5.0 V14; MASVS-PRIVACY-4

---

## XC-IR — Incident response

#### XC-IR-01 · MUST
**Rule:** Keep an incident response plan with roles, contacts, severity levels, and playbooks (leaked secret, account takeover, data breach, ransomware, dependency compromise), plus legal and regulatory notification timelines.
**Why:** Improvising during an incident makes the damage worse.
**Verify:** `security/incident-response.md` exists and the date of the last tabletop exercise is recorded.
**Ref:** NIST SP 800-61 Rev3; NIST CSF 2.0 RS; ISO 27001:2022 A.5.24–5.28

#### XC-IR-02 · MUST
**Rule:** Publish a vulnerability disclosure channel: `SECURITY.md` in each repo and `/.well-known/security.txt` (RFC 9116) on web properties, with `Expires`.
**Why:** Researchers need a safe way to report what they find.
**Verify:** `curl https://<host>/.well-known/security.txt` returns a valid file that hasn't expired.
**Ref:** RFC 9116; NIST SSDF RV.1.3; ISO/IEC 29147

---

## XC-BAK — Backups

#### XC-BAK-01 · MUST
**Rule:** Back up following 3-2-1 (3 copies, 2 media, 1 off-site), with backups encrypted, stored in a separate account or project, and immutable or object-locked against ransomware.
**Why:** Backups are your last line against destruction and ransomware.
**Verify:** The backup policy, encryption settings, and object-lock or immutability config.
**Ref:** CIS Controls v8 11.x; NIST SP 800-34; ISO 27001:2022 A.8.13

#### XC-BAK-02 · MUST
**Rule:** Run a restore test at least quarterly (and after major schema changes), with a measured RTO/RPO compared against targets.
**Why:** A backup that has never been restored isn't a backup.
**Verify:** A restore-test record with its date, duration, and data checks.
**Ref:** CIS Controls v8 11.5; ISO 27001:2022 A.8.13
