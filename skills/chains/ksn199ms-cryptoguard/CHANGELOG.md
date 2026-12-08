# Changelog

All notable changes to **CryptoGuard** (Cryptographic Security Engineering Skill) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
