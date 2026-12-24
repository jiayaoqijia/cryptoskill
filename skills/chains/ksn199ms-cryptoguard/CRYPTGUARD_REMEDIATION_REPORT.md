# CryptoGuard Engineering Remediation Report

**Repository:** `https://github.com/ksn199ms/CryptoGuard`  
**Status:** Historical audit baseline superseded by [CHANGELOG.md](CHANGELOG.md), [README.md](README.md), and automated CI checks.

---

## Architecture & Security Controls Summary

CryptoGuard implements evidence-based cryptographic auditing across 14 source languages and infrastructure configuration formats with:

1. **Fail-Closed Authorization (`scripts/validate_scope.py`):** Explicit `allowed_operations`, expiry window, host/port/protocol target verification, normalized IPv4/IPv6, and CIDR/wildcard/exact host exclusions.
2. **Deny-by-Default Evidence Protection (`scripts/evidence_masker.py`, `scripts/redact_sensitive_output.py`):** Centralized masking across source/config snippets, comments, byte arrays, PEM blocks, multi-`@` URIs, external scanner findings, CBOM exports, CSVs, and HTML/Markdown/JSON reports, with safe non-destructive CLI defaults (`--input` alone rejected unless `--output`, `--in-place`, or `--check` is specified).
3. **Static Cryptographic & Dataflow Detection (`scripts/scanner_rules.py`, `scripts/ast_analyzer.py`, `scripts/scanner_engine.py`):** Multi-language cipher/KDF/JWT/TLS/IV/RSA/PBKDF2/key rules, constant-key flow tracking, JS/TS/JSX lexical comment stripping, UTF-16 BOM/BOM-less decoding, ReDoS-bounded regexes + line length safeguards, and honest coverage state (`partial`, `inaccessible_files`, `nothing_scanned`) that never collapses incomplete scans into `completed_clean`.
4. **CycloneDX 1.6 CBOM & Standards Classification (`scripts/generate_cbom.py`, `scripts/crypto_classifier.py`):** Standards-aligned classical/PQC classification (`ML-KEM`, `ML-DSA`, `SLH-DSA`, `RSA`, `ECDSA`, `ECDH`, `DH`, `DSA`, `Ed25519`, `Ed448`, `X25519`, `X448`), broadened inventory patterns, and CycloneDX 1.6 schema conformance.
5. **Authorized TLS & Normalization (`scripts/tls_scanner.py`, `scripts/normalize_findings.py`):** Protocol/cipher inspection (`tls-check` exit codes `0`/`1`/`2`), X.509 validation & near-expiry checks, and strict source-root containment for external SARIF/Semgrep/SSLyze outputs.

## Local Verification Commands

```bash
python scripts/validate_skill.py --root .
python scripts/verify_rule_consistency.py
python scripts/run_benchmark.py --json
python -m compileall -q scripts tests
python -m unittest discover -s tests -q
```

See [CHANGELOG.md](CHANGELOG.md) and `.github/workflows/test.yml` for current test coverage and release history.
