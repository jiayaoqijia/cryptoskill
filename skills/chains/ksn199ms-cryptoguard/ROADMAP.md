# Project Roadmap

This roadmap outlines planned phases and community priorities for **CryptoGuard** (Cryptographic Security Engineering Skill). Feature status distinguishes between implemented, experimental, and planned work.

## Phase 1: Foundation (v0.1.0 — Implemented)

- Canonical `SKILL.md` (< 500 lines) with progressive disclosure and `agents/openai.yaml` sidecar.
- Core knowledge base (`references/`) with NIST FIPS 203/204/205, SP 800-227, IR 8547, and IETF RFC 9954/10024 coverage.
- 11 structured security workflows (`workflows/`).
- Deterministic Python stdlib scripts (`scripts/`) and JSON schemas (`schemas/`).
- Original Semgrep CE-compatible rules (`rules/`) and fixtures across 11 programming languages.
- Synthetic test fixtures, labeled evaluation dataset, and unit test suite (`tests/`).

## Phase 2: Tool Adapter Expansion & Schema Hardening (v0.2.0 — Planned)

- Add verified normalization adapters for `cbomkit-theia` native JSON, `testssl.sh` JSON, `prowler` JSON-OCSF, and `osv-scanner` JSON outputs.
- Support optional offline validation against cached official CycloneDX `bom-1.6.schema.json` / `bom-1.7.schema.json` schemas when user-provided.
- Expand language rule coverage for C#, PHP, Ruby, and Infrastructure-as-Code (Terraform, Kubernetes TLS manifests, NGINX, Envoy, Apache HTTP Server).

## Phase 3: PQC & PKI Ecosystem Tracking (v0.3.0 — Planned)

- Incorporate finalized NIST SP 800-131A Rev. 3, NIST SP 800-57 Part 1 Rev. 6, and NIST SP 800-52 Rev. 3 updates once published in final form.
- Add guidance and fixtures for NIST FIPS 206 (FN-DSA) and HQC KEM standardization milestones when finalized.
- Add hybrid/PQC X.509 certificate verification fixtures using OpenSSL 3.5+ CLI workflows.

## Phase 4: Community Ecosystem & IDE Integrations (v0.4.0 — Planned)

- Publish community-tested CI reusable workflows and pre-commit hook examples.
- Expand verified compatibility matrix across emerging Agent Skills runtimes.
- Add localized/executive reporting templates and multi-repository CBOM aggregation utilities.
