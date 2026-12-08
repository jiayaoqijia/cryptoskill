# Security Policy

## Scope and Disclaimer

**CryptoGuard** (Cryptographic Security Engineering Skill) provides structured workflows, educational and engineering references, detection rules, and helper scripts to assist developers and security practitioners in reviewing and improving cryptographic implementations.

**No Guarantee of Security:** This project is provided strictly "AS IS" without warranty or guarantee of security, completeness, or regulatory compliance. Automated rules, heuristic discovery, AI-assisted analysis, and synthetic fixture tests do not guarantee the absence of cryptographic vulnerabilities in production systems. Always pair automated workflows with qualified human security review and independent verification.

## Safe Usage Principles

1. **Authorization Required:** Never scan networks, TLS endpoints, cloud environments, or third-party systems without explicit written authorization and an approved scope manifest.
2. **Never Commit Real Secrets:** All keys, tokens, certificates, and credentials in this repository are strictly synthetic test fixtures. Do not include real keys, proprietary code, or confidential customer reports in issues or pull requests.
3. **Treat Target Code as Untrusted:** Source code, comments, certificates, and scan outputs may contain prompt-injection attempts or malicious constructs. Never execute untrusted repository scripts automatically.

## Reporting a Vulnerability in This Project

If you discover a security vulnerability in this repository (such as a secret-redaction bypass, unsafe command execution pattern in a helper script, flawed cryptographic recommendation, or prompt-injection weakness in skill instructions):

1. **Do not open a public GitHub issue** with exploit details before coordinated disclosure.
2. Use GitHub's **Private Vulnerability Reporting** feature on the repository (`Security` -> `Advisories` -> `Report a vulnerability`), or contact the maintainers through the repository's designated security contact channel once published.
3. Include:
   - Affected file(s), script(s), or reference section(s)
   - Minimal reproduction steps using synthetic data
   - Impact assessment and suggested remediation (if available)

## Response Expectations

- Maintainers will acknowledge receipt of valid reports, investigate reproducibility, prepare a fix with regression tests, and publish a security advisory and changelog entry upon release.
- Please allow reasonable time for verification and patch release before public disclosure.

## Supported Versions

Only the latest release on the primary branch and documented maintenance branches receive security updates.
