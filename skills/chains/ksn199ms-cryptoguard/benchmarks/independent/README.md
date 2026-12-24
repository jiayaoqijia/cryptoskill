# Independent Cryptographic Detection Benchmark

Separated evaluation corpus (distinct from `tests/fixtures/` and `examples/`) measuring built-in CryptoGuard precision and recall across fresh JavaScript, Python, Java, Terraform, SSH/TLS config, and localization controls.

## Methodology & Ground Truth

- **Ground Truth:** Defined in [manifest.json](manifest.json) with explicit `(file, line, rule_id, severity)` entries for planted vulnerabilities and exact `(file, line)` entries for negative/safe controls.
- **Metrics:** Published per rule and overall via [`scripts/run_benchmark.py`](../../scripts/run_benchmark.py):
  - `TP`: expected `(file, line, rule_id)` present in scanner output.
  - `FN`: expected `(file, line, rule_id)` omitted by scanner output.
  - `FP`: finding emitted on any documented safe control line or unintended finding in a safe file.
  - `TN`: safe control line producing zero findings.
  - `Precision = TP / (TP + FP)`, `Recall = TP / (TP + FN)`.

## Known Limitations

- Synthetic offline corpus only; does not benchmark third-party runtime reachability, compiled binaries, or live network TLS handshakes.
- Built to evaluate N1–N12, v0.4.0 remediation, and v0.7.0 hardening behaviors (JS regex/JSX parsing, constant-key variable-to-sink dataflow, disabled TLS checks, `Buffer.alloc` + `randomFillSync`, `PBKDF2HMAC` constant resolution, SSH KEX, Terraform encryption flags, and localization files).
