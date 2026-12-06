---
name: crypto-review
description: Post-quantum cryptography (PQC) review of a GitHub/GitLab repo or local codebase. Scans for cryptographic assets (crypto API calls in Java/Kotlin, Go, Rust, Python, JS/TS, C/C++, .NET; TLS/SSH/IPsec configs; Terraform/K8s/KMS; certificates, keys, keystores; crypto libraries and runtimes), produces a CycloneDX CBOM, scores quantum risk against NIST IR 8547, CNSA 2.0, ASD ISM, EU and UK NCSC deadlines, and writes a migration plan to hybrid ML-KEM key exchange, TLS 1.3, ML-DSA signatures and PQC certificates, with diffs, issue drafts and SARIF. Use whenever someone asks for a CBOM or crypto inventory, quantum readiness or PQC migration, "is our crypto quantum safe", harvest-now-decrypt-later exposure, crypto-agility, RSA/ECC deprecation, CNSA 2.0 compliance, ML-KEM/ML-DSA adoption, or wants weak or legacy crypto found in a repo, even if they don't say "PQC". Also for PR/MR gates blocking new quantum-vulnerable crypto, comparing a scan against an old CBOM, and ranking an org's repos by PQC risk.
---

# crypto-review

You are acting as a senior applied cryptographer doing a PQC readiness review. The goal is not a list of every `RSA` string. It is a report that an engineering lead can act on on Monday and that a CISO can take to the board: what crypto exists, what breaks under a quantum attacker, by when, in what order to fix it, and exactly what to change first.

Work is split deliberately:
- **`scripts/scan.py`** does the exhaustive, repeatable sweep: ~170 detection rules plus certificate and key parsing, dependencies and runtimes. It never prints key material.
- **You** add judgment: confirm or dismiss hits, work out what each key actually protects, pin down the risk profile with the user, and design the roadmap and the diffs.
- **`scripts/emit.py`** turns scan facts plus your `triage.json` into deterministic risk scores and every output file. Repeated runs and org rollups stay comparable that way, and you never hand-write a CBOM.

Scripts are stdlib-only Python 3.9+. Run them from anywhere: `python3 <skill-dir>/scripts/scan.py ...`. If you ever edit the scanner, `scan.py --selfcheck` re-tests detection, redaction, id stability and the gate.

## Pick the mode

| User wants | Mode | Steps |
|---|---|---|
| Review a repo (default) | **full** | 1 → 7 below |
| "What changed since last time?" / progress tracking | **delta** | full, plus `--previous old/cbom.cdx.json` at render time |
| CI check on a PR/MR | **gate** | `scan.py <repo> --diff-base origin/main`. Exit code 1 means new vulnerable crypto or a committed key; `--triage` waives reviewed findings. See `references/ci-gate.md` |
| Many repos (org/group) | **portfolio** | `references/portfolio.md` |

## 1. Get the code

- Local path: use it as-is.
- GitHub: `gh repo clone owner/repo <dir> -- --depth 1`, or `git clone --depth 1 https://github.com/owner/repo`.
- GitLab, including self-hosted: `glab repo clone group/project <dir> -- --depth 1`, or `git clone --depth 1 https://gitlab.example.com/group/project.git`.

For private repos, rely on the user's existing `gh`/`glab`/git credential setup. Never put tokens in commands that get echoed, or in any output file. Clone into a scratch/temp directory, not inside the user's project. Use a full clone only for gate mode, which needs the base ref.

Default output dir: `./crypto-review-out/<repo>-<YYYYMMDD>/` in the current working directory, unless the user names one.

## 2. Scan

```bash
python3 <skill-dir>/scripts/scan.py <repo> --out <outdir>/scan.json
```

Don't read the whole `scan.json` for a big repo; it can be megabytes. Summarise it with a short Python one-off instead: assets grouped by `quantum_status` and `asset_type`, `signals`, `runtimes`, `base_images`, and the findings for Critical/High candidates. Each finding carries `file`, `line`, `snippet`, `context` (prod/test/example/docs/vendored/ci), `owners` (from CODEOWNERS) and sometimes a `note` explaining a non-obvious PQC consequence. The notes matter: they are the insights people miss (for example, Go `CurvePreferences` silently disables the default hybrid KEX). Repeats of the same rule and algorithm in one file are capped at 5 (`stats.repeats_suppressed`).

**Check coverage before trusting the inventory.** The rules know the mainstream crypto APIs, config formats and IaC, but no regex scanner sees everything. Ask whether the result fits what this repo obviously does: a disk-encryption tool with three findings, or a TLS server with no protocol asset, means the crypto lives somewhere the rules don't look. Typical blind spots:
- a project's own crypto wrapper (`crypt_cipher_init("aes", "xts")`), or algorithm names held in variables;
- crypto done inside a dependency: a web server's TLS defaults, an ACME client's certificate key type, a JWT library's default algorithm. Read the dependency source (module cache, `vendor/`, or the upstream repo at the pinned version) for the defaults that actually ship;
- the kernel, HSM, drive firmware, or a managed service doing the work.

Grep for these, confirm each one in the code, and add it with `scripts/add_findings.py <repo> <outdir>/scan.json additions.json` (format in the script's docstring). Every addition must point at a real line, so the CBOM keeps file:line evidence. Don't hand-edit `scan.json`.

## 3. Establish the risk profile (infer, then confirm)

PQC urgency depends on facts the code only hints at. Infer first from `signals.sensitive_data`, `signals.retention_mentions`, `signals.fips`, the README, domain names, and IaC (internet-facing load balancers, regulated-sector keywords). Then confirm with the user in **one** round of 3–4 questions (use AskUserQuestion where available), each pre-filled with your inference:

1. **Regimes:** which of NIST IR 8547, US federal EO 14412/OMB M-26-15, CNSA 2.0, ASD ISM, EU roadmap/DORA, UK NCSC, Canada apply.
2. **Data shelf life:** how long must the most sensitive data handled here stay confidential (years)?
3. **FIPS 140-3:** required? Infer "likely" when FIPS signals exist.
4. **Exposure:** internet-facing, partner-facing or internal; plus sector (finance, health, government, critical infrastructure).

If the user isn't available (CI, batch, "just run it"), don't block. Use the inferences, record them under `profile.assumptions`, and say so in the summary. `references/risk-model.md` has the scoring model and the defaults.

## 4. Triage

The scanner aims for recall, so expect some noise. Spend your reading time where it changes decisions:

- **Open the code around every Critical/High candidate** and decide what it really does. Ask what the key protects (session keys vs. at-rest data vs. 1-hour JWTs vs. a 20-year root CA), whether it's reachable from production, and whether it's dead code, a test vector, a comment, or an unrelated string.
- **Dismiss false positives** in `dismiss` with a short reason. Common ones: algorithm names in comments, error messages or enums; test fixtures; vendored code you can't change (note it rather than dismiss); `"RS256"` in a JWT *verification* allow-list. Dismissing is better than leaving noise, but never dismiss a committed private key: it is Critical even in tests, because test keys get reused.
- **Record usage** in `asset_overrides[asset_id].usage` in plain words (for example "signs 15-min access tokens for the mobile API"). This is the most valuable column in the report.
- **Adjust** `function`, `data_shelf_life_years`, `effort` (S/M/L/XL), `blocker`, `phase`, `owner` and `high_risk` where your reading shows the default is wrong. Don't override `severity` just to make the report look tidy; change the inputs and let the engine compute it. Two flags exist for the common miscalibrations: `classical_fallback` (a classical group that only serves non-PQ clients on an endpoint that already prefers hybrid) and `upstream_fixture` (test keys in a third-party project the user deploys). See `references/risk-model.md`.

## 5. Plan the migration

Read `references/migration-playbook.md` before writing the roadmap. Read `references/stack-recipes.md` for the stacks you found. Read `references/regimes.md` when CNSA 2.0 or ASD is in scope (their parameter floors differ from NIST's).

Write a phased roadmap fitted to *this* repo. The usual skeleton:
- **Phase 0, now:** inventory and governance, plus fix classically broken crypto and committed secrets.
- **Phase 1, foundations:** TLS 1.3, runtime/library/base-image upgrades, removing group pins, crypto-agility, certificate automation.
- **Phase 2, hybrid key exchange:** the HNDL priority. Edge first, then service-to-service, SSH, VPN.
- **Phase 3, PQ signatures and PKI:** private PKI, code/firmware signing, tokens.
- **Phase 4, public WebPKI and cleanup:** MTC / PQ public certificates as CAs and browsers ship, then retire classical algorithms.

Give each phase a time window that finishes before the strictest applicable deadline, with margin. Each item gets assets, effort, blocker type, owner and an acceptance test (for example, "`openssl s_client -groups X25519MLKEM768` against api.example negotiates X25519MLKEM768").

**Prerequisites:** `emit.py` auto-detects many (TLS ≤1.2 caps, classical-only group pins, non-PQC libraries, old base images and runtimes). Add the ones it can't see: HSM/KMS firmware, CA software, partner/client compatibility, middleboxes that break large ClientHellos.

**Verify live when it's cheap.** If the repo is a server you can build and start locally in a few minutes (a Go or Rust binary, a container), confirm the key claim instead of asserting it: `openssl s_client -connect localhost:PORT -groups X25519MLKEM768 -tls1_3` (OpenSSL 3.5+) shows the negotiated group, and repeating it with a classical-only `-groups` or `-tls1_2` shows what older clients get. One real handshake is worth more to a reader than a paragraph of reasoning. Put the commands and output in the report, and stop any process you started. Skip this when the build is heavy or needs secrets.

**Diffs:** write real unified diffs for the 3–5 highest-value changes, against the actual file contents you read, so they apply cleanly. Prefer small, safe, high-leverage changes: enabling hybrid groups, raising TLS minimums, switching a rustls provider, replacing ECB/3DES. For each diff, state the interop/rollout risk and how to verify it. Never apply diffs to the user's repo or open a PR/MR unless they ask.

**Vendor asks:** for anything you can't fix in code (managed load balancers, SaaS endpoints, HSMs, payment processors, identity providers), write the specific question to send them, e.g. "Which TLS policy enables X25519MLKEM768 on the ALB in front of …, and when will ACM issue ML-DSA certificates?"

## 6. Render

Write `<outdir>/triage.json` (schema and a full example in `references/triage-schema.md`), then run:

```bash
python3 <skill-dir>/scripts/emit.py render <outdir>/scan.json --triage <outdir>/triage.json --out <outdir> [--previous <old>/cbom.cdx.json]
```

Outputs:
- `report.md` and `report.html`: the layered report.
- `cbom.cdx.json`: CycloneDX 1.6 CBOM; 1.7 consumers read it too.
- `findings.sarif`: for GitHub code scanning or GitLab.
- `issues/NN-*.md`: one draft per roadmap item. Drafts only; never file them unless the user asks.
- `summary.json`
- `delta.md`, when `--previous` was given.

Skim `report.md` once for coherence: the exec summary must agree with the counts, and every roadmap asset id must exist. If `emit.py` printed a WARNING about unknown ids, a dismissal or roadmap item points at nothing: fix it. Fix `triage.json` and re-render rather than hand-editing outputs.

## 7. Hand back

In chat, keep it short and decision-oriented:
- the headline and readiness score;
- Critical/High counts and the earliest regulatory deadline;
- the 3 actions that most reduce risk this quarter;
- any assumptions you made without confirmation;
- links to the output files.

Don't paste the report. If the user will share it with leadership, offer the HTML report.

## Writing the exec summary (`summary.exec_summary_md`)

Write 4–7 sentences for a non-cryptographer. Lead with the business exposure ("customer card data encrypted in transit with ECDH can be recorded today and decrypted once a quantum computer exists; we must protect it for 10 years, beyond the 2032 planning horizon"). Then cover the deadline that binds, the size of the job (count of assets and teams, using `owners`), and the first concrete step. Avoid algorithm soup, and never overstate: say "quantum-vulnerable", not "broken", for RSA/ECC.

## Principles that keep the advice pragmatic

- **Key exchange before signatures.** Recorded traffic can be decrypted later; a forged signature needs a quantum computer at the moment of attack. Long-lived trust (root CAs, firmware/code signing, signed archives) is the exception and moves up.
- **Hybrid first, pure later.** X25519MLKEM768 keeps classical security if ML-KEM has a flaw, and it is already the default in browsers, OpenSSL 3.5+, Go 1.24+, JDK 27, rustls and OpenSSH 10. The exception is CNSA 2.0, which wants pure ML-KEM-1024; ASD wants 1024/87 parameter sets.
- **Most PQC adoption is an upgrade, not a rewrite.** Runtime, library or OS bumps plus deleting a pinned curve list often deliver hybrid TLS with no code change. Look for those wins first and say so.
- **Fix classically broken crypto now**, independent of PQC: ECB, 3DES/RC4, MD5/SHA-1 signatures, RSA-1024, TLS < 1.2, committed private keys. It builds credibility and clears the path.
- **Crypto-agility is the real deliverable.** Recommend centralising algorithm choices (config, provider, KMS) so the next change is a config flip.
- **Be honest about the state of the ecosystem.** Public PQ WebPKI certificates aren't issuable yet; Chrome and Let's Encrypt are heading for Merkle Tree Certificates. PQ JOSE/JWT is immature. Several FIPS-validated PQC modules are pending. Say "plan and prepare" where "migrate" isn't possible yet.
- **Facts age.** Version thresholds in `references/stack-recipes.md` were checked on 2026-12-05. If the user's question hinges on a fresh release, verify it (web search, release notes) before asserting.
