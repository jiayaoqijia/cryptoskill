# GitHub Actions CI/CD Integration Guide

## Running CryptoGuard in Project CI

Projects can integrate CryptoGuard directly into GitHub Actions using only Python 3.10+ (zero external binary dependencies):

```yaml
name: CryptoGuard Security Gate

on: [pull_request, push]

jobs:
  cryptoguard-ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run CryptoGuard CI Gate
        run: |
          python path/to/cryptoguard/scripts/cryptoguard.py ci src/ \
            --fail-on high \
            --output-dir reports/
      - name: Upload CryptoGuard Reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: cryptoguard-reports
          path: reports/
```

### CI Policy Flags
- `--fail-on critical` — Fail build only on critical findings.
- `--fail-on high` — Fail build on critical and high findings (default).
- `--fail-on confirmed` — Fail on any confirmed/verified vulnerability.
- `--allow-needs-review` (default) / `--strict-review` — Control whether ambiguous `needs_investigation` items fail CI.
- **Exit codes:** `0` = passed, `1` = findings exceeded threshold, `2` = scan failed, blocked by permissions, or inaccessible files.

## Separation of Mandatory vs. Optional Checks in This Repository

1. **Mandatory ([test.yml](../.github/workflows/test.yml)):** Runs `validate_skill.py`, unit/integration/E2E/accuracy tests, CI self-check on safe samples, and secret-leakage verification.
2. **Optional ([optional-security-scan.yml](../.github/workflows/optional-security-scan.yml)):** Manually dispatched Semgrep CE check against `rules/`.

## Policy Guardrails
- CI workflows fail PR checks and publish artifacts rather than auto-merging security edits or scanning unauthorized external URLs.
