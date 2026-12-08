# security-pqc-hardening

**An Agent Skill that makes coding agents audit and harden your mobile, web, backend, server, and database code, then add hybrid post-quantum cryptography, tracking all 443 rules in a coverage matrix.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Works with Claude Code](https://img.shields.io/badge/works%20with-Claude%20Code-D97757)](https://code.claude.com/docs/en/skills)
[![Works with Codex](https://img.shields.io/badge/works%20with-OpenAI%20Codex-412991)](https://learn.chatgpt.com/docs/build-skills)
[![CI](https://github.com/MahmuodMurad/security-pqc-hardening/actions/workflows/ci.yml/badge.svg)](https://github.com/MahmuodMurad/security-pqc-hardening/actions/workflows/ci.yml)
[![PQC last verified](https://img.shields.io/badge/PQC%20support%20last%20verified-2026--12--08-2ea44f)](references/07-pqc.md)
[![Scanner: stdlib only](https://img.shields.io/badge/scanner-Python%20stdlib%20only-94a3b8)](scripts/pqc_scan.py)

---

## What it does

- **Asks about your stack first.** A structured intake covers project type, frameworks per layer, auth model, data sensitivity, compliance (GDPR, PCI DSS 4.0, HIPAA, SOC 2, ISO 27001, Egypt PDPL 151/2020), data lifetime, and PQC ambition. It never assumes.
- **Audits every relevant layer** against 443 concrete, checkable rules with unique IDs, each mapped to OWASP ASVS 5.0, MASVS v2.1, API Top 10 2023, CWE, CIS, or NIST.
- **Fixes step by step.** Explain → implement → run → test → review → wait for your OK. It never weakens a control, disables TLS verification, commits secrets, or invents its own crypto.
- **Adds hybrid post-quantum cryptography where it makes sense:** `X25519MLKEM768` TLS, `mlkem768x25519-sha256` SSH, X-Wing/HPKE envelopes for long-lived data, and a signature roadmap, all built on crypto-agility.
- **Builds a cryptographic inventory (CBOM)** and a PQC roadmap prioritized by "harvest now, decrypt later" exposure, starting from a bundled, read-only **crypto scanner** that maps every finding to rule IDs.
- **Migrates without breaking data:** versioned envelopes, readers deployed before writers, backward-compatibility and tamper tests, `TODO(pqc)` markers for anything blocked, and rotation steps written down instead of touching real keys.
- **Tracks every rule in a coverage matrix.** Each row ends as DONE, ALREADY-OK, N/A, NEEDS-USER-DECISION, or BLOCKED, with evidence. Nothing is skipped silently.
- **Verifies with real tools:** Semgrep/CodeQL, OSV-Scanner, gitleaks, ZAP, MobSF, Trivy, Checkov, testssl.sh, ssh-audit, and PQ negotiation checks. A ready-to-adapt GitHub Actions workflow is included.
- **Writes a final report** with findings by severity, coverage numbers, PQC status per layer, what is still classical and why, and next steps, then adds a security rules block to your `CLAUDE.md` / `AGENTS.md` so future changes stay hardened.

## Supported stacks

| Layer | Covered |
|---|---|
| **Mobile** | Flutter, React Native (bare / Expo), native iOS (Swift/SwiftUI), native Android (Kotlin/Java) |
| **Web frontend** | React, Next.js, Vue/Nuxt, Angular, Svelte/SvelteKit, Remix, server-rendered templates |
| **Backend / API** | Node.js (Express, NestJS, Fastify), Python (FastAPI, Django, Flask), Go, Java/Kotlin (Spring Boot), .NET (ASP.NET Core), PHP (Laravel), serverless; REST, GraphQL, WebSockets, webhooks |
| **Servers / infra** | Linux (CIS), SSH, Nginx, Apache, Caddy, Traefik, HAProxy, Docker, Kubernetes, AWS, GCP, Azure, Cloudflare, VPS, serverless |
| **Databases** | PostgreSQL, MySQL/MariaDB, MongoDB, Redis/Valkey, Firebase (Firestore/RTDB/Storage), Supabase |
| **PQC** | TLS edge, CDN, and LB; service-to-service; SSH; DB TLS; KMS/HSM; app-level encryption; code, token, and document signing; mobile (iOS/Android/Flutter/RN); browsers |

## How it works

```mermaid
flowchart LR
    A[Intake<br/>stack, data, compliance,<br/>data lifetime, PQC ambition] --> B[Audit<br/>read-only checks<br/>+ CBOM]
    B --> C[Plan<br/>prioritized steps<br/>user confirms]
    C --> D[Fix step by step<br/>explain → implement → run<br/>→ test → review → confirm]
    D -->|next step| D
    D --> E[Verify<br/>SAST · SCA · secrets · DAST<br/>containers/IaC · TLS · PQ checks]
    E --> F[Coverage matrix<br/>every rule ID has 1 status<br/>completeness gate]
    F --> G[Final report<br/>severity · coverage numbers<br/>PQC per layer · next steps]
```

## Repository layout

```
security-pqc-hardening/
├── SKILL.md                  # entry point: workflow, operating rules, when to open each reference
├── AGENTS.md                 # Codex pointer
├── references/               # all rules (00 = master checklist, 01–08 = layers, PQC, verification)
├── templates/                # intake questions, coverage matrix, final report, project rules block
├── scripts/
│   ├── pqc_scan.py           # read-only crypto inventory scanner (Python 3.9+, stdlib only)
│   ├── check_pq_tls.sh       # proves hybrid PQ TLS + classical fallback on an endpoint
│   └── build_checklist.py    # regenerates and audits the master checklist (maintainers)
├── examples/                 # GitHub Actions security workflow for your project
├── tests/                    # scanner regression tests + repository integrity checks
├── .claude-plugin/           # Claude Code plugin + marketplace manifests
├── .github/workflows/ci.yml  # CI for this repo (tests, checklist sync, ShellCheck)
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md
```

## Installation

> Paths were checked against the official docs on **2026-12-07**: [Claude Code skills](https://code.claude.com/docs/en/skills), [Codex skills](https://developers.openai.com/codex/skills) (now served at [learn.chatgpt.com/docs/build-skills](https://learn.chatgpt.com/docs/build-skills)), and [Using skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude). If a path changes, follow the docs.

### Claude Code: plugin (recommended)
Inside Claude Code (2.1.275 or later):
```
/plugin install security-pqc-hardening --marketplace MahmuodMurad/security-pqc-hardening
```
Or from your shell, in two steps:
```bash
claude plugin marketplace add MahmuodMurad/security-pqc-hardening
claude plugin install security-pqc-hardening@security-pqc-hardening
```
As a plugin, the skill is namespaced: invoke it with `/security-pqc-hardening:security-pqc-hardening`. Update it with `claude plugin marketplace update security-pqc-hardening`. ([Plugin docs](https://code.claude.com/docs/en/plugin-marketplaces), checked 2026-12-08.)

### Claude Code: per user, as a plain skill (all your projects)
```bash
git clone https://github.com/MahmuodMurad/security-pqc-hardening ~/.claude/skills/security-pqc-hardening
```

### Claude Code: per project (shared with your team through the repo)
```bash
git clone https://github.com/MahmuodMurad/security-pqc-hardening .claude/skills/security-pqc-hardening
# or as a submodule:
git submodule add https://github.com/MahmuodMurad/security-pqc-hardening .claude/skills/security-pqc-hardening
```

### Codex: per user
Current Codex docs list the user skills folder as `~/.agents/skills`. Older Codex guides use `~/.codex/skills`. Use the one your Codex version reads, or both:
```bash
git clone https://github.com/MahmuodMurad/security-pqc-hardening ~/.agents/skills/security-pqc-hardening
# older Codex versions:
# git clone https://github.com/MahmuodMurad/security-pqc-hardening ~/.codex/skills/security-pqc-hardening
```

### Codex: per repository
```bash
git clone https://github.com/MahmuodMurad/security-pqc-hardening .agents/skills/security-pqc-hardening
```
Then add this line to your project's root `AGENTS.md` (create it if missing):
```markdown
Use the skill in .agents/skills/security-pqc-hardening/SKILL.md for any security or crypto work.
```

### Windows (PowerShell)
```powershell
git clone https://github.com/MahmuodMurad/security-pqc-hardening "$HOME\.claude\skills\security-pqc-hardening"   # Claude Code
git clone https://github.com/MahmuodMurad/security-pqc-hardening "$HOME\.agents\skills\security-pqc-hardening"   # Codex
```

### Claude.ai / Claude desktop app
1. Make sure **code execution** is enabled (Settings → Capabilities), which skills require.
2. Zip the folder so that the ZIP contains the `security-pqc-hardening/` folder with `SKILL.md` inside it. The folder name must match the skill `name`:
   ```bash
   git clone https://github.com/MahmuodMurad/security-pqc-hardening && zip -r security-pqc-hardening.zip security-pqc-hardening -x "*.git*"
   ```
3. Go to **Customize → Skills**, click **+** → **Create skill** → **Upload a skill**, and choose the ZIP.
4. Toggle the skill on.

### Update
```bash
cd ~/.claude/skills/security-pqc-hardening && git pull     # same for .claude/, ~/.agents/, .agents/ locations
```
On Claude.ai, re-zip and re-upload.

### Check that it loaded
- **Claude Code:** run `/skills` (or ask *"What skills are available?"*). New or edited skills in watched folders are picked up during the session. If it doesn't appear, run `/reload-skills` or restart Claude Code. You can also invoke it directly with `/security-pqc-hardening`.
- **Codex:** run `/skills`, or type `$` and look for `security-pqc-hardening`. If it's missing, restart Codex.
- **Claude.ai:** the skill appears under Customize → Skills and is toggled on.

## Scripts you can run on their own

**Crypto inventory scanner** (read-only, Python 3.9+, standard library only; never prints private keys or secret values):
```bash
python3 scripts/pqc_scan.py /path/to/project                    # Markdown report
python3 scripts/pqc_scan.py . --format json > pqc-scan.json      # machine-readable
python3 scripts/pqc_scan.py . --fail-on high                     # CI gate: exit 1 on high or critical
python3 scripts/pqc_scan.py . --include-tests --include-docs     # also scan tests and docs
```
It flags quantum-vulnerable key exchange and encryption (RSA-OAEP, ECDH/X25519, sealed boxes, JWE RSA/ECDH-ES, PGP), classical signatures, crypto broken today (MD5/SHA-1 in security contexts, DES, RC4, ECB, TLS 1.0/1.1, `alg: none`), TLS group and SSH `KexAlgorithms` pins that block hybrid ML-KEM, pre-standard Kyber/Dilithium, prototype-only liboqs, risky dependencies, committed keys and `.env` files, and PQ algorithms already in use. Each finding names its rule IDs. Accepted exceptions go in `.pqcignore` (`path`, `glob`, or `path:line`, each with `# reason`).

**PQ TLS check** (needs OpenSSL 3.5+ locally):
```bash
bash scripts/check_pq_tls.sh example.com            # port 443
bash scripts/check_pq_tls.sh 203.0.113.10:8443 --sni example.com --cnsa
```
It reports the group negotiated by default, with a hybrid-only offer, and with a classical-only offer. Exit 0 means hybrid PQ is accepted **and** classical clients still connect.

## Usage

Talk to your agent normally. The skill triggers on security and crypto work, or you can name it explicitly.

| Prompt | What you'll see |
|---|---|
| **"Audit my Flutter + NestJS + Postgres app."** | The intake questions (grouped, multiple choice), then a confirmation summary. Then a read-only audit against `XC-*`, `MOB-*` (including `MOB-FLT-*`), `API-*`, `DB-*`, and `PQC-*`, a CBOM, `security/coverage-matrix.md`, and a findings list by severity. No code changes (audit scope). |
| **"Enable hybrid PQ TLS on my Nginx."** | Short intake (hosting, OpenSSL version, clients). A check of `nginx -V` for OpenSSL ≥ 3.5, a step plan, the `ssl_ecdh_curve X25519MLKEM768:X25519:...` change with `nginx -t`, then proof via `openssl s_client -groups X25519MLKEM768` (`Negotiated TLS1.3 group: X25519MLKEM768`), and the matrix rows `SRV-TLS-07` / `PQC-TLS-01` set to DONE with evidence. If OpenSSL is too old: `BLOCKED` plus the upgrade path. |
| **"Harden my Supabase RLS."** | Intake, then checks of `DB-RLS-02` (RLS on every exposed table, `service_role` never in client code, `security_invoker` views), `DB-RLS-03` (policy tests), `API-AUTHZ-02/06`. It proposes policy SQL one table at a time, adds pgTAP tests, and waits for your OK after each step. |
| **"Set up a secure greenfield Next.js + FastAPI + Postgres on AWS, CNSA 2.0 level."** | Intake with PQC ambition (d), then a step-by-step setup: strict CSP, BFF auth, Argon2id, ALB PQ policy, RDS with TLS verify-full, KMS, CI pipeline from `examples/`, CNSA parameter sets (`PQC-CNSA-01`), and a PQC roadmap with NIST IR 8547 and CNSA dates. |
| **"Review this PR for security issues and PQC readiness."** | Intake (short if the stack is already known), then findings with rule IDs, file:line, and suggested fixes. Crypto touched by the diff is checked against `PQC-AGI-*` (versioned envelopes, no hard-coded algorithms). The matrix is updated for the affected rules only, with N/A reasons for the rest of the scope. |

## PQC support status

Verified from official sources on **2026-12-07**. PQC support changes quickly: **the skill tells the agent to re-verify before relying on any row.** Full details, code, and configs are in [`references/07-pqc.md`](references/07-pqc.md).

| Platform | What works today | Minimum version | Source | Verified |
|---|---|---|---|---|
| Standards | FIPS 203 ML-KEM, FIPS 204 ML-DSA, FIPS 205 SLH-DSA final. FIPS 206 FN-DSA **draft**. HQC selected, no draft FIPS yet. NIST IR 8547 final: quantum-vulnerable algorithms deprecated after 2030, disallowed after 2035 | — | [NIST PQC](https://csrc.nist.gov/projects/post-quantum-cryptography), [IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) | 2026-12-07 |
| OpenSSL | ML-KEM, ML-DSA, SLH-DSA; default TLS keyshares `X25519MLKEM768` + `X25519` | 3.5 (LTS) | [3.5 notes](https://openssl-library.org/news/openssl-3.5-notes) | 2026-12-07 |
| OpenSSH | `mlkem768x25519-sha256` (default since 10.0); `sntrup761x25519-sha512` since 9.0; hybrid `ssh-mldsa44-ed25519` keys enabled in 10.6 | 9.9 / 10.0 / 10.6 | [release 10.0](https://www.openssh.com/txt/release-10.0) · [10.6](https://www.openwall.com/lists/oss-security/2026/10/06/2) | 2026-12-08 |
| JOSE / COSE | ML-DSA-44/65/87 and key type `AKP` standardized; most JWT libraries don't support them yet | RFC 9964 | [RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html) | 2026-12-08 |
| IPsec VPN | ML-KEM as an additional IKEv2 key exchange (RFC 9370) | strongSwan 6.0 | [strongSwan 6.0](https://strongswan.org/blog/2024/12/03/strongswan-6.0.0-released.html) | 2026-12-08 |
| Browsers | Hybrid `X25519MLKEM768` by default: Chrome/Edge 131+, Firefox 132+ (desktop), Safari 26+ | see left | [Cloudflare PQC support](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/) | 2026-12-07 |
| WebCrypto (browsers) | ML-KEM / ML-DSA: WICG draft, experimental | — | [WICG](https://wicg.github.io/webcrypto-modern-algos/) | 2026-12-07 |
| iOS / macOS | URLSession & Network framework hybrid PQ TLS **on by default**; CryptoKit ML-KEM 768/1024, ML-DSA 65/87, HPKE X-Wing | iOS/macOS 26 | [Apple Platform Security](https://support.apple.com/guide/security/secc7c82e533/web) | 2026-12-07 |
| Android | Keystore ML-DSA-65/87; Play ML-DSA app signing (rolling out). Platform TLS (Conscrypt/OkHttp): no hybrid PQ documented; Chrome/WebView: yes | Android 17 | [Google Security Blog](https://blog.google/security/security-for-the-quantum-era-implementing-post-quantum-cryptography-in-android/) | 2026-12-07 |
| Go | `crypto/tls` hybrid default + `crypto/mlkem` (1.24); `crypto/hpke` with `MLKEM768X25519` (1.26); `crypto/mldsa` (1.27) | 1.24 | [Go 1.24](https://go.dev/doc/go1.24), [crypto/hpke](https://pkg.go.dev/crypto/hpke) | 2026-12-07 |
| Java | ML-KEM (JEP 496), ML-DSA (JEP 497) in 24; hybrid TLS default (JEP 527) in 27 | JDK 24 / 27 | [JEP 527](https://openjdk.org/jeps/527) | 2026-12-07 |
| .NET | `MLKem`; `MLDsa`, `SlhDsa`, `CompositeMLDsa` **experimental**; needs OpenSSL 3.5 (Linux) or PQC-capable Windows CNG | .NET 10 | [What's new in .NET 10](https://learn.microsoft.com/dotnet/core/whats-new/dotnet-10/libraries) | 2026-12-07 |
| Node.js | WebCrypto ML-KEM / ML-DSA; TLS hybrid via bundled OpenSSL 3.5 | 24.7.0 | [Node WebCrypto](https://nodejs.org/api/webcrypto.html) | 2026-12-07 |
| Python | pyca/cryptography ML-KEM / ML-DSA (official wheels, or built against OpenSSL ≥ 3.5); `ssl` hybrid via linked OpenSSL 3.5; `SSLContext.set_groups()` in Python 3.15 | cryptography 48.0.0 | [changelog](https://cryptography.io/en/latest/changelog/) | 2026-12-07 |
| Bouncy Castle (Java) | ML-KEM, ML-DSA, SLH-DSA; BCJSSE hybrid ML-KEM TLS | 1.79 / 1.81 | [BC 1.81](https://www.bouncycastle.org/resources/bouncy-castle-releases-java-1-81-and-c-net-2-6-1/) | 2026-12-07 |
| Nginx / Apache | Hybrid groups when linked against OpenSSL ≥ 3.5 | OpenSSL 3.5 | [NGINX PQC](https://blog.nginx.org/blog/pqc-nginx) | 2026-12-07 |
| HAProxy | Hybrid groups (AWS-LC builds, or OpenSSL ≥ 3.5) | Community 3.3 / Enterprise 3.2 | [HAProxy PQC](https://www.haproxy.com/blog/how-to-enable-post-quantum-cryptography-and-tls-termination-with-haproxy) | 2026-12-07 |
| Caddy | Hybrid by default | 2.10 | [Caddy tls](https://caddyserver.com/docs/caddyfile/directives/tls) | 2026-12-07 |
| PostgreSQL | `ssl_groups` accepts `X25519MLKEM768` (server and client on OpenSSL ≥ 3.5) | 18 | [PG 18 docs](https://www.postgresql.org/docs/18/runtime-config-connection.html) | 2026-12-07 |
| Cloudflare | Hybrid PQ to visitors by default; automatic PQ to capable origins | — | [Cloudflare origins](https://blog.cloudflare.com/automatic-key-exchange-for-origins/) | 2026-12-07 |
| AWS | CloudFront PQ by default; ALB/NLB **opt-in** PQ policies; KMS ML-DSA keys; KMS/ACM/Secrets Manager endpoints hybrid TLS | — | [ALB/NLB PQ](https://aws.amazon.com/about-aws/whats-new/2025/11/network-load-balancers-post-quantum-key-exchange-tls), [KMS ML-DSA](https://docs.aws.amazon.com/kms/latest/developerguide/mldsa.html) | 2026-12-07 |
| Google Cloud | App/proxy LBs hybrid PQ (default from Oct 2026, deferral possible); Cloud KMS PQ keys | — | [GCP PQ TLS](https://docs.cloud.google.com/load-balancing/docs/post-quantum-tls) | 2026-12-07 |
| Azure | Front Door: hybrid TLS key-exchange policy (client → edge, GA Nov 2026); App Service/Functions: `X25519MLKEM768` phased rollout. Application Gateway: **unverified** | — | [Front Door](https://learn.microsoft.com/azure/frontdoor/tls-key-exchange-policy) · [App Service](https://azure.github.io/AppService/2026/11/09/post-quantum-tls-app-service-azure-functions.html) | 2026-12-07 |
| Windows (Schannel) | Hybrid ML-KEM TLS 1.3 groups, **off by default** (enable in TLS supported groups) | Windows 11 24H2 / Server 2025 + July 2026 updates | [Microsoft Learn](https://learn.microsoft.com/windows/win32/secauthn/tls-supported-groups-in-windows-11-24h2-and-later) | 2026-12-07 |
| Open Quantum Safe | Prototyping and testing only (not production) | — | [OQS](https://openquantumsafe.org/about/) | 2026-12-07 |

## Standards covered

OWASP **ASVS 5.0** · OWASP **MASVS v2.1** / MASTG · OWASP **API Security Top 10 2023** · OWASP **Top 10 2021** · **CWE** (Top 25 and beyond) · **NIST SSDF** SP 800-218 · **CIS** Benchmarks and Controls v8 · NIST SP 800-52r2 / 800-57 / 800-63B-4 / 800-131A / 800-207 · **FIPS 203 / 204 / 205** (+ FIPS 206 draft, HQC) · NIST **IR 8547** · NSA **CNSA 2.0** · IETF RFCs and drafts (TLS 1.3, hybrid ECDHE-MLKEM RFC 10024, ML-DSA for JOSE/COSE RFC 9964, IKEv2 RFC 9370, HPKE PQ, JWT BCP, OAuth security BCP) · EU coordinated PQC roadmap · PCI DSS 4.0, HIPAA, GDPR, SOC 2, ISO 27001:2022, Egypt PDPL 151/2020 (mapping only).

## Limitations and disclaimer

- This skill **doesn't replace** a professional penetration test, a security audit, or legal or compliance advice.
- **PQC support changes fast.** The tables carry a "last verified" date, and the skill tells agents to re-check official sources before relying on them. Rows marked *unverified* must be checked.
- The scanner works on text patterns: it finds candidates, not verdicts, and can't see crypto done by frameworks or by systems outside the repo. The skill tells the agent to confirm each finding and review those areas by hand.
- Agents make mistakes. **You stay responsible for every production change.** Review the diffs, run the tests, and roll out gradually.
- Rules are deliberately broad. Some won't fit your context; the skill records those as N/A with a reason instead of skipping them.

## Contributing, security, license, changelog

- [Contributing](CONTRIBUTING.md): how to add or update rules. PQC claims need an official source and a date.
- [Security policy](SECURITY.md): how to report a vulnerability in this skill.
- [License](LICENSE): MIT.
- [Changelog](CHANGELOG.md).
- Development: `python -m unittest discover -s tests -v` and `python scripts/build_checklist.py --check` (both run in CI).

## Acknowledgements

Several PQC migration practices added in 1.2.0 (the crypto inventory scanner idea, "don't churn what isn't broken", reader-before-writer rollouts, `TODO(pqc)` markers, and the project rules block) were inspired by [quantum-safe](https://github.com/DrCintas/quantum-safe) by Alvaro Cintas (MIT). The scripts and rules here are an independent implementation mapped to this skill's rule IDs.

## Sources

Main official sources used (the full list is in [`references/07-pqc.md` §8](references/07-pqc.md#8-sources-checked-2026-12-07)):
- NIST: [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) · [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final) · [PQC project](https://csrc.nist.gov/projects/post-quantum-cryptography) · [IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) · [SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) · [SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html)
- NSA: [CNSA 2.0](https://media.defense.gov/2022/Sep/07/2003071834/-1/-1/0/CSA_CNSA_2.0_ALGORITHMS_.PDF)
- OWASP: [ASVS](https://owasp.org/www-project-application-security-verification-standard/) · [MAS (MASVS/MASTG)](https://mas.owasp.org/) · [API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) · [Top 10](https://owasp.org/Top10/) · [Cheat Sheet Series](https://cheatsheetseries.owasp.org/)
- MITRE: [CWE Top 25](https://cwe.mitre.org/top25/)
- CIS: [Benchmarks](https://www.cisecurity.org/cis-benchmarks) · [Controls v8](https://www.cisecurity.org/controls)
- IETF: [RFC 10024 (hybrid ECDHE-MLKEM for TLS 1.3)](https://www.rfc-editor.org/rfc/rfc10024.html) · [draft-ietf-hpke-pq](https://datatracker.ietf.org/doc/draft-ietf-hpke-pq/) · [RFC 8446 (TLS 1.3)](https://www.rfc-editor.org/rfc/rfc8446) · [RFC 8725 (JWT BCP)](https://www.rfc-editor.org/rfc/rfc8725) · [RFC 9700 (OAuth 2.0 Security BCP)](https://www.rfc-editor.org/rfc/rfc9700) · [RFC 9116 (security.txt)](https://www.rfc-editor.org/rfc/rfc9116)
- Vendors: [OpenSSL 3.5](https://openssl-library.org/news/openssl-3.5-notes) · [OpenSSH PQ](https://www.openssh.com/pq.html) · [Go](https://go.dev/doc/go1.24) · [OpenJDK JEP 527](https://openjdk.org/jeps/527) · [.NET 10](https://learn.microsoft.com/dotnet/core/whats-new/dotnet-10/libraries) · [Node.js WebCrypto](https://nodejs.org/api/webcrypto.html) · [pyca/cryptography](https://cryptography.io/en/latest/changelog/) · [Apple](https://support.apple.com/guide/security/secc7c82e533/web) · [Android](https://blog.google/security/security-for-the-quantum-era-implementing-post-quantum-cryptography-in-android/) · [Cloudflare](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/) · [AWS](https://aws.amazon.com/security/post-quantum-cryptography/) · [Google Cloud](https://docs.cloud.google.com/load-balancing/docs/post-quantum-tls)
- Agent skills: [Claude Code skills](https://code.claude.com/docs/en/skills) · [Claude Code plugins](https://code.claude.com/docs/en/plugins-reference) · [Codex skills](https://developers.openai.com/codex/skills) · [Using skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude)
