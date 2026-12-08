# Contributing to CryptoGuard

Thank you for helping improve **CryptoGuard**, an open-source cryptographic security engineering Agent Skill!

## Core Principles

1. **Authoritative Standards Only**: Recommendations must reference verifiable authoritative sources (NIST FIPS/SP/IR, IETF RFCs, OWASP, CWE, official library documentation, or upstream tool repositories). Record document title, URL, publication/revision date, and access date.
2. **License Hygiene**: This project is licensed under **Apache-2.0**. Do NOT copy proprietary rules (e.g., proprietary commercial Semgrep rulesets or restricted third-party code) into this repository. All contributed rules, scripts, and documentation must be original or explicitly Apache-2.0 compatible.
3. **Synthetic Fixtures Only**: Never commit real keys, certificates, passwords, tokens, or proprietary customer data. Label synthetic secrets unmistakably (e.g., `SYNTHETIC_TEST_KEY_DO_NOT_USE`).
4. **No Inflated Claims**: Do not claim universal language support, unmeasured detection accuracy, CycloneDX conformance without schema verification, or "quantum safety" from partial upgrades.
5. **Portability**: Keep `SKILL.md` canonical, concise (< 500 lines), and strictly compliant with the Agent Skills specification (`agentskills.io`). Place detailed content in `references/` and `workflows/`.

## Development Setup

Requirements:
- Python 3.10+ (standard library only for core scripts; PyYAML is optional)
- Git

Run the full validation and unit test suite locally:

```bash
python scripts/validate_skill.py --root .
python -m unittest discover -s tests -v
```

## Contribution Workflow

1. Fork the repository and create a topic branch from `main`.
2. Make focused changes:
   - Adding/updating rules? Include both positive (vulnerable) and negative (secure) fixtures and update `tests/fixtures/labeled-dataset.json`.
   - Updating helper scripts? Keep zero mandatory third-party dependencies, preserve clean docstrings, and add unit tests in `tests/`.
   - Updating standards or algorithm guidance? Add publication dates, URLs, revision numbers, and errata notes in `references/`.
3. Verify all checks pass locally (`validate_skill.py` and `unittest`).
4. Submit a pull request using `.github/PULL_REQUEST_TEMPLATE.md`.

## Release and Versioning Guidance

This project follows [Semantic Versioning 2.0.0](https://semver.org/):
- **MAJOR**: Breaking changes to canonical JSON schemas (`schemas/`), `SKILL.md` workflow structure, or CLI script interfaces.
- **MINOR**: New workflows, language rules, tool adapters, algorithm updates, or backward-compatible schema additions.
- **PATCH**: Bug fixes, documentation clarifications, standards errata updates, and test improvements.

Update `CHANGELOG.md` under `[Unreleased]` for all notable changes prior to release tagging.
