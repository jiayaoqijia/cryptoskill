# Open-Source Security Tool Integrations

All external tools below are **optional**. The skill works purely through local AI review + deterministic Python helpers (`scripts/`) when external binaries are absent. Never fabricate tool CLI flags or claim outputs from unexecuted commands.

| Tool | Official Repository | License | Maintenance Status (Verified) | Intended Use | Supported Formats | Key Limitations & Notes |
|---|---|---|---|---|---|---|
| **SSLyze** | https://github.com/nabla-c0d3/sslyze | **AGPL-3.0** | Active / Mature | Authorized TLS/SSL & X.509 live probing | `--json_out=file.json` (`-` for stdout) | Python CLI; tests live network endpoints (requires explicit scope authorization); AGPL-3.0 license applies if redistributing modifications. |
| **OpenSSL** | https://github.com/openssl/openssl | **Apache-2.0** | Active | Crypto inspection, `s_client` handshake verification, X.509 parsing, PQC testing | Text / PEM / ASN.1 | **OpenSSL 3.5.0+** (released Apr 8, 2025) introduced native built-in `ML-KEM`, `ML-DSA`, and `SLH-DSA`. Check `openssl version` before assuming PQC support. |
| **testssl.sh** | https://github.com/drwetter/testssl.sh | **GPL-2.0** | Active | Deep TLS/SSL cipher, vulnerability, and PQC/KEM endpoint checks | ANSI text, CSV, HTML, `--jsonfile results.json` | Bash script (Linux/macOS/WSL); requires live network access (authorized scope mandatory). |
| **Semgrep CE** | https://github.com/semgrep/semgrep | **LGPL-2.1** (CE Engine) | Very Active | Multi-language static pattern detection | `--json --json-output=file.json`, `--sarif --sarif-output=file.sarif` | Semgrep-maintained official rules use proprietary *Semgrep Rules License v1.0*; this repository ships **original Apache-2.0 rules** in `rules/`. |
| **sonar-cryptography** | https://github.com/cbomkit/sonar-cryptography | **Apache-2.0** (wrapper) | Active | Deep AST cryptographic asset discovery & CBOM | CycloneDX CBOM JSON | SonarQube plugin; underlying analyzer dependencies include Sonar Source-Available licenses; check language support before relying on full coverage. |
| **CBOMkit / cbomkit-theia** | https://github.com/cbomkit/cbomkit / https://github.com/cbomkit/cbomkit-theia | **Apache-2.0** | Active (PQCA ecosystem) | Filesystem & container image CBOM discovery | CycloneDX v1.6 JSON to `stdout` (`cbomkit-theia dir <path>`, `cbomkit-theia image <img > cbom.json>`) | `cbomkit-theia` inspects containers, certs, keys, Java security, OpenSSL configs — **not** deep source AST scanning. |
| **Prowler** | https://github.com/prowler-cloud/prowler | **Apache-2.0** | Extremely Active | Authorized cloud KMS/TLS/encryption posture (AWS, Azure, GCP, K8s) | `-M csv json-ocsf html` (`json-asff` AWS only; `sarif` IaC only) | Requires cloud credentials and explicit read-only scope authorization. |
| **OSV-Scanner** | https://github.com/google/osv-scanner | **Apache-2.0** | Active | Open-source dependency CVE & license checks | `osv-scanner scan source <dir> --format json --output-file results.json` | Checks known CVEs in dependencies; does not find insecure usage of non-CVE algorithms inside app code. |
| **Syft** | https://github.com/anchore/syft | **Apache-2.0** | Active | SBOM generation to identify crypto libraries/versions | `syft scan dir:<path> -o cyclonedx-json=sbom.json` / `syft-json` / `spdx-json` | Inventories packages/libraries, not individual cipher calls inside source files. |

## Adapter Coverage in `scripts/normalize_findings.py`

- **Tested adapters implemented now:**
  - `semgrep` (`--format semgrep`): Semgrep CE JSON (`results[]`)
  - `sarif` (`--format sarif`): SARIF 2.1.0 (`runs[].results[]`)
  - `sslyze` (`--format sslyze`): SSLyze JSON (`server_scan_results[]`)
  - `canonical` (`--format canonical`): Native `finding.schema.json` validation & normalization
- **Experimental / Planned adapters (not yet implemented in `normalize_findings.py`):** `cbomkit-theia`, `testssl.sh`, `prowler` JSON-OCSF, `osv-scanner` JSON. Load raw outputs carefully or export via SARIF/canonical JSON until dedicated tested adapters land.
