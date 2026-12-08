# Workflow: Independent Verification (Module 9)

**Load references:** [references/reporting-guidelines.md](../references/reporting-guidelines.md), [references/tls-security.md](../references/tls-security.md).

## 1. Verification Objectives
Confirm independently—never by assumption—that:
1. Intended code/configuration diffs are actually applied on disk or on authorized hosts.
2. Secure algorithms, modes, nonces, and key sizes are active at runtime.
3. TLS protocols, cipher suites, and hybrid groups negotiate as expected (config != wire!).
4. Supported clients remain compatible and core application tests pass.
5. No new cryptographic weaknesses or secret leaks were introduced.
6. Rollback procedures work as documented.

## 2. Execution & Evidence Discipline
- Run relevant tests, rule checks, and authorized TLS probes (`sslyze`, `openssl s_client`, `semgrep`).
- Capture **before-and-after** comparisons, exact CLI commands, tool versions, and redacted outputs.
- **Strict Honesty Rule:** Any check that could not be executed (missing runtime, unauthorized live host, unavailable client matrix) MUST be recorded verbatim as **`NOT TESTED`** with the reason.
- Never describe a proposed or unexecuted patch as a *verified fix*.

## 3. Update Findings & Regenerate Report
Update `verification_status` (`resolved` only when independently confirmed; otherwise `not_tested` or `needs_investigation`) and regenerate final artifacts with `scripts/generate_risk_report.py` and `scripts/redact_sensitive_output.py`.
