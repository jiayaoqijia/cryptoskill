# Project Roadmap

This roadmap tracks implemented milestones and planned future priorities for **CryptoGuard** (Cryptographic Security Engineering Skill). Status distinguishes strictly between implemented/verified features and planned future work.

## Phase 1: Foundation (v0.1.0 — Implemented)

- Canonical `SKILL.md` (< 500 lines) with progressive disclosure and `agents/openai.yaml` sidecar.
- Core knowledge base (`references/`) with NIST FIPS 203/204/205, SP 800-227, IR 8547, and IETF RFC 9954/10024 coverage.
- 11 structured security workflows (`workflows/`).
- Deterministic Python stdlib scripts (`scripts/`) and JSON schemas (`schemas/`).
- Original Semgrep CE-compatible rules (`rules/`) and fixtures across supported languages.

## Phase 2: Built-In Scanner, TLS Verifier, and Remediation Hardening (v0.2.0 / v0.3.0 — Implemented)

- Unified zero-dependency CLI (`scripts/cryptoguard.py`) with `scan`, `ci`, `tls-check`, `classify`, and `validate`.
- Modular built-in scanning engine covering 14 languages (including `.jsx`, Kotlin, Swift, Dart) plus `.env`, YAML, config, and JSON secrets.
- Syntax-aware Python AST alias resolution + balanced multi-line statement analyzer (`scripts/ast_analyzer.py`).
- Centralized secret redaction across inline arguments, env fallbacks, camelCase/kebab-case JSON keys, URIs, and PEM private keys across all report formats (`scripts/redact_sensitive_output.py`).
- Strict fail-closed authorization & expiry enforcement (`scripts/validate_scope.py`), explicit `nothing_scanned` / `blocked` states, CSV formula injection protection, SSLv3–TLS 1.3 protocol probing, distinct Executive/Engineering reports, CycloneDX CBOM quantum metadata (`nistQuantumSecurityLevel`), and independent held-out detection benchmarks.

## Phase 3: External Tool Adapter Expansion & Ecosystem Tracking (v0.4.0 — Planned)

- Add verified normalization adapters for `cbomkit-theia` native JSON, `testssl.sh` JSON, `prowler` JSON-OCSF, and `osv-scanner` JSON outputs.
- Support optional offline validation against cached official CycloneDX `bom-1.6.schema.json` / `bom-1.7.schema.json` schemas when user-provided.
- Expand Infrastructure-as-Code rules (Terraform, Kubernetes TLS manifests, Envoy) and incorporate finalized NIST SP 800-131A Rev. 3, NIST FIPS 206 (FN-DSA), and HQC milestones upon final publication.

## Phase 4: Community Ecosystem & IDE Integrations (Future — Planned)

- Publish community-tested reusable GitHub Actions workflows and pre-commit hook examples.
- Expand verified compatibility matrix across emerging Agent Skills runtimes.
- Add multi-repository CBOM aggregation utilities.
