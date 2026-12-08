# GitHub Actions CI/CD Integration Guide

## Separation of Mandatory vs. Optional Checks

This repository separates **mandatory skill validation** from **optional external security tooling**:

1. **Mandatory (`test.yml`):** Zero third-party tools required—runs on standard `ubuntu-latest` Python:
   - `python scripts/validate_skill.py --root .`
   - `python -m unittest discover -s tests -v`
   - Secret-leakage check across `examples/` and `scripts/` using `scripts/redact_sensitive_output.py --check`
   - Rule YAML validity checks

2. **Optional (`optional-security-scan.yml`):** Manually triggered or non-blocking optional integrations for users who wish to run third-party tools in CI:
   - **Semgrep CE** scanning against `rules/` (`semgrep scan --config rules/ --sarif --sarif-output crypto.sarif`)
   - **OSV-Scanner** lockfile dependency check (`osv-scanner scan source . --format json`)

## Policy Guardrails

- **Never auto-merge or auto-deploy:** CI workflows produce SARIF/CBOM/report artifacts and fail PR gates when regressions are found; human review approves every cryptographic fix.
- **Never scan external production URLs from CI** unless explicitly scoped and authorized via an approved scope manifest.
- **Example workflow files:** See [.github/workflows/test.yml](../.github/workflows/test.yml) and [.github/workflows/optional-security-scan.yml](../.github/workflows/optional-security-scan.yml).
