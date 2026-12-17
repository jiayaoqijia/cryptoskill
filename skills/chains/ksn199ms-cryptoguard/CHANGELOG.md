# Changelog

All notable changes to **CryptoGuard** (Cryptographic Security Engineering Skill) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-17

### Added
- Syntax-aware analysis module (`scripts/ast_analyzer.py`) using Python stdlib `ast` for import-alias resolution (`import hashlib as h`, `from Crypto.Cipher import AES as ...`) and comment-safe balanced parenthesis multi-line statement reconstruction across all code languages (`Cipher.getInstance(\n "AES/ECB/PKCS5Padding"\n)`).
- `.jsx` scanning support alongside JSON config credential scanning (`cses.secret.json-hardcoded-credential`) and lockfile/unsupported-extension skip visibility (`files_discovered`, `skipped_files_breakdown`, `excluded_skill_dirs`).
- Legacy TLS protocol probing (`SSLv3`, `TLSv1.0`, `TLSv1.1`) in `scripts/tls_scanner.py` with explicit `enabled` / `disabled` / `unsupported` / `not_tested` per-protocol status reporting.
- Separate Executive Risk Posture vs Engineering Security Audit Markdown and HTML report layouts (`audience=executive|engineering|combined`) in `scripts/generate_risk_report.py`.
- Expanded Semgrep CE rule pack (`rules/`) for parity with built-in JavaScript, TypeScript, JWT, static IV/nonce, short RSA key, weak KDF, hardcoded secret, and safe Nginx/Apache config exclusion handling.
- Independent held-out detection benchmark suite (`tests/fixtures/independent-benchmark/`) and comprehensive Phase 1–4 regression tests.

### Fixed
- Centralized secret redaction (`scripts/redact_sensitive_output.py`) to scrub inline function secret literals (`jwt.sign`, `hmac.new`, `createHmac`), environment fallback defaults, and case/separator-normalized JSON keys (`dbPassword`, `db-password`, `jwtSecret`, `accessToken`, `token`, `credential`) across all outputs including CBOM CSV/JSON.
- Fixed skip-directory checks to inspect paths relative to the scan root rather than parent directories named `build`, `dist`, or `venv`, and replaced substring path exclusions (`tests/**` skipping `contests.py`) with glob/path-segment matching.
- Excluded nested CryptoGuard skill installations during host-application scans while preserving explicit scans of CryptoGuard itself.
- Fixed `build_report_data` to evaluate scope manifests through `assess_scope_data` (reporting `not provided` or `expired` accurately instead of trusting raw `approved` flags) and added `nothing_scanned` status + CI failure on empty/unscanned targets.
- Removed `--reference-time` clock-override flag from production CLIs so expired authorization manifests cannot be bypassed at runtime.
- Fixed `normalize_findings.py` to reconstruct actual source snippets from disk (rejecting `"requires login"` placeholders as unverified evidence), reject mismatched SARIF/Semgrep formats, capture Semgrep `errors[]`, and handle SSLyze `"scan_result": null` as `not_tested` without crashing.
- Fixed CBOM `algorithmFamily` (`ML-KEM`, `ML-DSA`, `SLH-DSA`) and populated CycloneDX 1.6 `nistQuantumSecurityLevel` for AES, SHA-2/SHA-3, and PQC assets; fixed approver name validation to permit names starting with `Example` while rejecting actual placeholders.
- Replaced deprecated `returntocorp/semgrep-action` in `.github/workflows/optional-security-scan.yml` with explicit Semgrep CLI execution and error handling.

## [0.2.0] - 2026-12-08

### Added
- Built-in modular scanning engine (`scripts/scanner_engine.py`, `scripts/scanner_rules.py`) and unified CLI (`scripts/cryptoguard.py` with `scan`, `ci`, `tls-check`, `classify`, and `validate`).
- Authoritative NIST-aligned cryptographic & PQC classification engine (`scripts/crypto_classifier.py`) separating ML-KEM-512/768/1024 NIST categories from classical key sizes and marking unknown algorithms for `manual_review`.
- Authorized TLS scanner (`scripts/tls_scanner.py`) with safe socket error handling and strict port/protocol/expiry validation (`scripts/validate_scope.py`).
- Support for Kotlin, Swift, and Dart analyzers plus JWT, fixed IV/nonce, short key, and Java `AES/ECB/PKCS5Padding` / `NoPadding` / `PKCS7Padding` detection rules.
- Automated cryptographic usage inventory across safe and unsafe primitives, CSV formula-injection neutralization (`sanitize_csv_cell`), and evidence-rich `security-report.md` & HTML reports.
- Real-scanner E2E, integration, secret-leakage, CSV-injection, and accuracy benchmark tests (`tests/`).

### Fixed
- Initial secret redaction across DB URIs, `.env` unquoted variables, multiline/truncated PEM keys, cloud credentials, JWTs, and report formats (`scripts/redact_sensitive_output.py`).
- Eliminated false verified `"TLS 1.3 not supported"` reporting on untested/errored SSLyze results (`scripts/normalize_findings.py`).
- Fixed permission check port bypass in `scripts/validate_scope.py` and hard-coded review-step completion in `scripts/generate_risk_report.py`.

## [0.1.0] - 2026-12-08

### Added
- Initial architecture and canonical `SKILL.md` adhering to the open Agent Skills specification (`name` and `description` frontmatter) with `agents/openai.yaml` sidecar metadata.
- Ten functional modules across 11 modular workflows in `workflows/` and 14 authoritative reference documents in `references/`.
- Deterministic Python standard-library utilities in `scripts/` for skill validation, scope/authorization enforcement, finding normalization, inventory validation, CBOM generation (JSON/CSV), risk report generation (Markdown/HTML/JSON/CSV), and secret redaction.
- JSON Schemas in `schemas/` and reusable templates in `templates/`.
- Original Apache-2.0 Semgrep CE-compatible rule sets and language detection guides across 11 languages (`rules/`).
- Platform integration guides for Claude Code, Cursor, OpenAI Codex, GitHub Actions, and generic Agent Skills (`integrations/`).
- Synthetic vulnerable/secure fixtures, labeled precision/recall test dataset, and automated test suite (`tests/` and `examples/`).
- GitHub Actions CI workflow separating mandatory skill validation from optional security tool scans.
