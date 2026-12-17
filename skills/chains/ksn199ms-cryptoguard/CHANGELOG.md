# Changelog

All notable changes to **CryptoGuard** (Cryptographic Security Engineering Skill) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Built-in modular scanning engine (`scripts/scanner_engine.py`, `scripts/scanner_rules.py`) and unified CLI (`scripts/cryptoguard.py` with `scan`, `ci`, `tls-check`, `classify`, and `validate`).
- Authoritative NIST-aligned cryptographic & PQC classification engine (`scripts/crypto_classifier.py`) separating ML-KEM-512/768/1024 NIST categories from classical key sizes and marking unknown algorithms for `manual_review`.
- Authorized TLS scanner (`scripts/tls_scanner.py`) with safe socket error handling and strict port/protocol/expiry validation (`scripts/validate_scope.py`).
- Support for Kotlin, Swift, and Dart analyzers plus JWT, fixed IV/nonce, short key, and Java `AES/ECB/PKCS5Padding` / `NoPadding` / `PKCS7Padding` detection rules.
- Automated cryptographic usage inventory across safe and unsafe primitives, CSV formula-injection neutralization (`sanitize_csv_cell`), and evidence-rich `security-report.md` & HTML reports.
- Real-scanner E2E, integration, secret-leakage, CSV-injection, and accuracy benchmark tests (`tests/`).

### Fixed
- Centralized secret redaction across DB URIs, `.env` unquoted variables, multiline/truncated PEM keys, cloud credentials, JWTs, and all report formats (`scripts/redact_sensitive_output.py`).
- Eliminated false verified `"TLS 1.3 not supported"` reporting on untested/errored SSLyze results (`scripts/normalize_findings.py`).
- Fixed permission check port bypass in `scripts/validate_scope.py` and hard-coded review-step completion in `scripts/generate_risk_report.py`.

## [0.1.0] - 2026-12-08

### Added
- Initial architecture and canonical `SKILL.md` adhering to the open Agent Skills specification (`name` and `description` frontmatter) with `agents/openai.yaml` sidecar metadata.
- Ten functional modules across 11 modular workflows in `workflows/` and 14 authoritative reference documents in `references/`.
- Algorithm intelligence covering symmetric, asymmetric, hashing, key derivation, and post-quantum cryptography (NIST FIPS 203, FIPS 204, FIPS 205; NIST SP 800-227; NIST IR 8547; IETF RFC 9954 and RFC 10024).
- Deterministic Python standard-library utilities in `scripts/` for skill validation, scope/authorization enforcement, finding normalization, inventory validation, CBOM generation (JSON/CSV), risk report generation (Markdown/HTML/JSON/CSV), and secret redaction.
- JSON Schemas in `schemas/` and reusable templates in `templates/`.
- Original Apache-2.0 Semgrep CE-compatible rule sets and language detection guides across 11 languages (`rules/`).
- Platform integration guides for Claude Code, Cursor, OpenAI Codex, GitHub Actions, and generic Agent Skills (`integrations/`).
- Synthetic vulnerable/secure fixtures, labeled precision/recall test dataset, and automated test suite (`tests/` and `examples/`).
- GitHub Actions CI workflow separating mandatory skill validation from optional security tool scans.
