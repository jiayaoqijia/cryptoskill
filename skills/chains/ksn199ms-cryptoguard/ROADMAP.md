# Project Roadmap

This roadmap tracks implemented milestones and planned future priorities for **CryptoGuard** (Cryptographic Security Engineering Skill). Status distinguishes strictly between implemented/verified features and planned future work.

## Phase 1: Foundation (v0.1.0 — Implemented)

- Canonical `SKILL.md` (< 500 lines) with progressive disclosure and `agents/openai.yaml` sidecar.
- Core knowledge base (`references/`) with NIST FIPS 203/204/205, SP 800-227, IR 8547, and IETF RFC 9954/10024 coverage.
- 11 structured security workflows (`workflows/`).
- Deterministic Python stdlib scripts (`scripts/`) and JSON schemas (`schemas/`).
- Original Semgrep CE-compatible rules (`rules/`) and fixtures across supported languages.

## Phase 2: Scanner Hardening, Parser Upgrades, and CI Enforcement (v0.2.0 – v0.3.1 — Implemented)

- Unified zero-dependency CLI (`scripts/cryptoguard.py`) with `scan`, `ci`, `tls-check`, `classify`, and `validate`.
- Modular scanning engine covering 14 code languages (Python, JS/JSX, TS, Java, Go, Rust, C, C++, C#, PHP, Ruby, Kotlin, Swift, Dart) plus `.env`, YAML, JSON, TOML, Terraform, XML, Gradle, Dockerfile, and `.key`/`.pem` files with size/binary safety and non-UTF-8 `partial` scan enforcement (`--allow-partial` override).
- Syntax-aware analysis (`scripts/ast_analyzer.py`): Python `ast` import resolution, JS/TS/JSX regex- and tag-aware lexing, Go/Java/Kotlin import alias normalization, and balanced multi-line call reconstruction.
- Context-line secret redaction across inline calls, empty-username URIs, session objects, normalized JSON keys, XML tags, and PEM blocks across all report formats (`scripts/redact_sensitive_output.py`).
- Shared rule policy (`schemas/rule-policy.json`), enforced pinned `semgrep==1.99.0` CLI validation in `.github/workflows/test.yml`, separated independent benchmark (`benchmarks/independent/` + `scripts/run_benchmark.py`), fail-closed authorization (`scripts/validate_scope.py`), and `not_testable_here` legacy TLS status reporting (`scripts/tls_scanner.py`).

## Phase 3: Security Remediation, Drift Enforcement, and Trust Boundaries (v0.4.0 – v0.4.1 — Implemented)

- Strict authorization scope enforcement (`allowed_operations`, canonical IPv4/IPv6/URL/host:port normalization), balanced JWT call analysis, signature-aware PBKDF2 checks, and SHA-256 content-derived CBOM serials.
- SSLyze completeness tracking, canonical `--source-root` path containment, dynamic Markdown/HTML escaping with pre-render redaction, `TLS_CAPABILITY_MATRIX` + leaf cert expiry/SAN inspection, and `tokenize`/AST comment stripping.
- Automated built-in/Semgrep/policy drift checker (`scripts/verify_rule_consistency.py`), `cryptoguard-independent-v3` benchmark, 32 remediation regression tests, and SHA-pinned GitHub Actions with Python 3.11 + `ruff`/`coverage`.

## Phase 4: Full-Grammar Language Parsers & Tool Adapter Expansion (v0.5.0 – v0.7.0 Partial Implementation)

### Implemented in v0.5.0 – v0.7.0
- Intra-procedural constant-key variable-to-sink dataflow resolution (`ast_analyzer.py`), deny-by-default evidence masking (`evidence_masker.py`), safe redaction CLI flags (`--in-place` / `--output` collision rejection), and ReDoS-bounded scanning (`8192`-char line guard).
- CycloneDX 1.6 strict schema alignment (`cses:algorithm_family` property, enum-clamped modes, strict `schemas/cbom.schema.json`), broadened inventory patterns (`H1`), and compound-first classifier parsing (`M2`/`M3`).
- UTF-16 BOM/BOM-less decoding, coverage-gap `partial` enforcement, negotiated TLS cipher suite checks (`tls-check` `0`/`1`/`2` exit codes), and IPv4/IPv6 CIDR scope exclusions (`validate_scope.py`).

### Planned Next
- Expand from lexical/structural helpers toward full tree/AST grammars for JavaScript, TypeScript, Java, and Go across cross-function boundaries.
- Add verified normalization adapters for `cbomkit-theia` native JSON, `testssl.sh` JSON, `prowler` JSON-OCSF, and `osv-scanner` JSON outputs.
- Track finalized NIST SP 800-131A Rev. 3, NIST FIPS 206 (FN-DSA), and HQC milestones.

## Phase 5: Community Ecosystem & IDE Integrations (Future — Planned)

- Publish community-tested reusable GitHub Actions workflows and pre-commit hook examples.
- Expand verified compatibility matrix across emerging Agent Skills runtimes.
- Add multi-repository CBOM aggregation utilities.
