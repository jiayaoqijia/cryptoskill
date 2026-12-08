# Security policy

This repository holds instructions that coding agents follow. A flaw here can cause agents to apply insecure code or configurations at scale, so we treat the following as **security vulnerabilities in this skill**:

- A rule, snippet, or config that is **insecure or deprecated** (for example a weak cipher, TLS verification turned off, a broken crypto construction, or a JWT validation gap).
- A **wrong PQC claim** that could lead to false assurance (for example "X is quantum-safe by default" when it isn't).
- Workflow text that could make an agent **weaken a control**, **leak secrets**, **touch production without approval**, or **skip rules silently**.
- **Prompt-injection risks**: wording that an attacker-controlled repository could exploit to redirect an agent that uses this skill.
- Unsafe defaults in `examples/github-actions-security.yml` (for example over-broad `permissions`, or unsafe triggers).

Ordinary typos, outdated version numbers with no security impact, and feature requests are **not** vulnerabilities. Open a normal issue or PR for those.

## Supported versions

Only the latest release on the default branch is supported. Fixes are not backported.

## How to report

1. **Don't open a public issue.**
2. Use **GitHub private vulnerability reporting**: on this repo, open the *Security* tab, then *Report a vulnerability*. If it's disabled, contact the maintainer listed on the GitHub profile `MahmuodMurad` and ask for a private channel.
3. Include:
   - the file and rule ID (for example `references/07-pqc.md`, `PQC-TLS-01`), or the line,
   - why it's insecure, and what an agent would do because of it,
   - a suggested fix, with an **official source** (NIST, IETF, OWASP, CIS, or vendor docs),
   - the date you checked the source.

## What to expect

| Step | Target |
|---|---|
| Acknowledgement | within 5 business days |
| Triage and severity assessment | within 10 business days |
| Fix released (Critical/High) | within 30 days, or sooner when possible |
| Public advisory | after the fix, crediting the reporter unless they prefer to stay anonymous |

## Safe harbor

We won't pursue or support legal action for good-faith research that follows this policy, avoids privacy violations and service disruption, and gives us reasonable time to fix before disclosure.
