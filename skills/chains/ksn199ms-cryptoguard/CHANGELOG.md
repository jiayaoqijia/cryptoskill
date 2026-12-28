# Changelog

All notable changes to **CryptoGuard** (Cryptographic Security Engineering Skill) will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Security & Accuracy Remediation (Hardening Audit)
- **Fail-Closed Evidence Masking & Nested Context Redaction (`Finding 1`, `Finding 4`):**
  - Removed unsafe punctuation exemptions (`(`, `)`, `;`, `{`, `}`) on unquoted config assignments in `scripts/evidence_masker.py` and `scripts/redact_sensitive_output.py`, tightened config-key boundaries so line-number prefixes (`2:`) are never confused with config keys, added 1:1 line-preserving YAML block-scalar (`|` / `>`), XML comment (`<!-- ... -->`), XML CDATA (`<![CDATA[...]]>`), and Docker space-separated `ENV` masking, and switched `scanner_engine.py` and `normalize_findings.py` to full-file pre-masking prior to context-window extraction.
  - Preserved inherited `in_sensitive_context` inside `redact_object()` in `scripts/redact_sensitive_output.py` so safe-looking child keys (`public_key`, `algorithm`, `token_endpoint`) inside sensitive parent objects (`secrets`, `apiKeys`) are redacted unless proven genuine safe metadata (e.g., an allowlisted algorithm token like `Argon2id` or a credential-free `https://` endpoint URL).
- **Composite Digital Signatures, OIDs & 3DES Classification (`Finding 2`):**
  - Updated `scripts/crypto_classifier.py`, `scripts/generate_cbom.py`, `scripts/scanner_engine.py`, and `scripts/generate_risk_report.py` to classify composite signatures (`SHA256withRSA`, `sha256WithRSAEncryption`, `SHA256withECDSA`, `SHA256withDSA`, `MD5withRSA`, `SHA1withRSA`, `ecdsa-with-SHA256`, `RSASSA-PSS`) and PKCS#1/X9.62/FIPS OIDs by their true asymmetric signature family (`RSA`, `ECC`, `DSA`) and quantum-vulnerable `medium_signature_migration` exposure rather than raw digest hash families, and normalized 3DES aliases (`DES-EDE3-CBC`, `DES3`, `3DES`, `DESede`, `TripleDES`, `1.2.840.113549.3.7`) to 112-bit deprecated `3DES`.
- **TLS Probe Completeness (`Finding 3`):**
  - Updated `scripts/tls_scanner.py` so unresolved legacy protocol outcomes (`handshake_failed`, `not_tested`, `not_testable_here`) prevent `completed_clean` and report explicit `scan_status="partial"`, `coverage_complete=False`, and `unresolved_protocols`, causing `cryptoguard.py tls-check` to fail closed with exit code `2` unless `--allow-partial` is supplied.
- **Scope Exclusions & Connection-Time DNS Pinning (`Finding 5`):**
  - Updated `scripts/validate_scope.py` to reject empty/non-string exclusion entries, enforce `exclusions.hosts` across declared `targets.endpoints` during manifest-only validation, and resolve hostnames to check IPv4/IPv6/CIDR exclusions fail-closed; updated `scripts/tls_scanner.py` with `_open_authorized_connection()` to validate and pin resolved IPs at socket connect time against DNS rebinding.
- **Scoped Dataflow & Expanded Secret/Misuse Detection (`Finding 6`, `Finding 7`):**
  - Upgraded `scripts/ast_analyzer.py` with function-scoped lattice variable tracking (`const` vs `maybe`), chained assignments, intra-file helper-return propagation, branch-conservative `needs_investigation` classification, dynamic reassignment clearing, variable-expression zero nonces (`bytes(n)`, `Buffer.alloc(len, 0)`), and local-variable short HMAC key propagation.
  - Expanded `scripts/scanner_rules.py` for Docker space-separated `ENV`, YAML/config `.properties` camelCase and dotted keys, multi-word JSON passphrases (while retaining i18n UI label suppression), XML `<dbPassword>` / CDATA credentials, and variable-length zero nonces.

## [0.7.0] - 2026-12-24

### Security & Detection Enhancements
- **Expanded Cryptographic Misuse Detection (`H5`, `M4`):** Added detection in `scripts/scanner_rules.py` for zero-filled IV/nonce allocations (`bytes(12)`, `make([]byte, 12)`, `new byte[16]`), weak RSA padding & unauthenticated CBC (`RSA/ECB/PKCS1Padding`, `RSA_PKCS1_PADDING`, unprotected `AES/CBC`), positional & `.NET`/`OpenSSL` weak RSA key sizes (`rsa.generate_private_key(65537, 1024)`, `RSACryptoServiceProvider(1024)`, `RSA_generate_key_ex`), Python `PBKDF2HMAC` & Go `pbkdf2.Key` with constant-variable iteration resolution, `hashlib.new("md5", ...)`, and Java/Python `SSLContext` / `ssl.PROTOCOL_TLSv1*` deprecated protocols, while exempting buffers immediately filled via `randomFillSync`, `rand.Read`, or `SecureRandom.nextBytes`.
- **ReDoS & Long-Line Protection (`H7`):** Eliminated catastrophic backtracking in `_SENSITIVE_VAR_PATTERN`, `_ESCAPED_PEM_RE`, `_BYTE_ARRAY_INIT_RE`, and rule patterns; added prefiltering on cryptographic inventory scans and an explicit `8192`-character line length guard (`partial` status warning) in `scripts/scanner_engine.py`.
- **CIDR Scope Exclusions (`M1`):** Added IPv4/IPv6 CIDR matching and fail-closed validation of malformed `exclusions.hosts` entries in `scripts/validate_scope.py`.
- **Documentation & Report Cleanup (`L1`):** Cleaned stale baseline claims from `CRYPTGUARD_REMEDIATION_REPORT.md` and expanded the independent benchmark to `cryptoguard-independent-v5`.

## [0.6.0] - 2026-12-24

### Inventory, CBOM & Classifier Improvements
- **Broadened Crypto Inventory (`H1`):** Expanded `_INVENTORY_PATTERNS` in `scripts/scanner_engine.py` across `ECDH`, `ECDSA`, `Ed25519`, `Ed448`, `X25519`, `X448`, `DH`, `DSA`, `RSA`, `AES-CBC`, `MD5`, `SHA-1`, `SHA-384`, `SHA-512`, `HMAC-SHA256`, `PBKDF2`, and `bcrypt`.
- **CycloneDX 1.6 Schema Conformance (`H2`):** Moved `algorithmFamily` out of `algorithmProperties` into `properties[]` (`cses:algorithm_family`), normalized `mode` values to CycloneDX 1.6 enums, tightened `schemas/cbom.schema.json` with `additionalProperties: false`, updated `templates/cbom-template.json`, and added CI official CycloneDX 1.6 schema validation.
- **Algorithm Classification (`M2`, `M3`):** Added `DH`, `DSA`, `Ed448`, `X448`, and `bcrypt` classifications in `scripts/crypto_classifier.py` and prioritized compound KDF/MAC/truncated-hash matching (`PBKDF2-HMAC-SHA1`, `HMAC-SHA256`, `SHA-512/256`, `SHA-512/224`) ahead of raw substring checks.

## [0.5.0] - 2026-12-24

### Detection, Coverage & TLS Integrity
- **TLS Disablement & Encryption Key Dataflow (`C2`):** Added detection for Python `check_hostname = False` / `ssl.CERT_NONE`, Go `InsecureSkipVerify = true`, Java empty `X509TrustManager` / `TrustAllStrategy` / `NoopHostnameVerifier`, bracketed Node `NODE_TLS_REJECT_UNAUTHORIZED`, and constant-key variable-to-crypto-API dataflow (`ast_analyzer.py` + `cses.crypto.hardcoded-encryption-key`).
- **UTF-16 & Coverage Accounting (`H3`):** Added UTF-16 BOM / BOM-less decoding in `scripts/scanner_engine.py` and ensured skipped unrecognized/binary/oversized files report `partial` instead of `completed_clean`.
- **Strict Context Suppression (`H4`):** Removed `etag`, `cache_key`, `non_security`, and `checksum_only` variable-name suppressions and restricted `public_key` exemptions to left-hand keys (`scripts/scanner_rules.py`).
- **TLS Cipher Inspection & Exit Codes (`H6`):** Added negotiated weak/non-PFS/CBC/SHA-1 cipher inspection in `scripts/tls_scanner.py` and enforced `tls-check` exit codes (`0` pass, `1` policy failure, `2` blocked/failed/partial without `--allow-partial`) in `scripts/cryptoguard.py`.

## [0.4.2] - 2026-12-24

### Critical Secret Protection & CLI Safety
- **Deny-by-Default Evidence Masker (`C1`):** Introduced centralized `scripts/evidence_masker.py` masking string/byte literals, byte arrays, comments, multiline strings/heredocs, long hex/base64 tokens, multi-`@` URI passwords, and config values while preserving explicitly allowlisted algorithm identifiers across built-in scans, external adapters (`normalize_findings.py`), CBOMs, CSVs, HTML/Markdown reports, and console outputs.
- **Safe Redaction CLI (`H8`):** Updated `scripts/redact_sensitive_output.py` to reject bare `--input` and colliding `--input`/`--output` paths unless `--in-place` is explicitly selected, while keeping `--check` strictly non-destructive.

## [0.4.1] - 2026-12-22

### Security & Reliability Fixes
- **Occurrence-Based Deduplication (`V4-H1`):** Replaced broad line/statement overlap checks in `scripts/scanner_engine.py` and `scripts/ast_analyzer.py` with exact source-occurrence and 1-for-1 multiset containment so multiple vulnerable calls on one line or inside tuples/multiline expressions are preserved without losing cross-pass deduplication.
- **Explicit Python `SyntaxError` Diagnostics (`V4-H2`):** Stopped silently ignoring `SyntaxError` in `ast_analyzer.py`; invalid Python syntax now records filename, line, column, and parser message in `parser_warnings` and marks `scan_status="partial"` while keeping recoverable line scanning active.
- **TLS Handshake & Completeness Integrity (`V4-H3`, `V4-H4`):** Restricted definitive TLS protocol rejection in `scripts/tls_scanner.py` to explicit protocol-version alerts (leaving `handshake failure`, cipher mismatches, internal errors, EOFs, and cert errors as `handshake_failed` / unresolved) and ensured unresolved modern TLS probes report `partial` or `failed` instead of `completed_clean`.
- **Markdown Sanitization (`V4-H5`):** Upgraded `scripts/generate_risk_report.py` to escape HTML-like tags and neutralize unsafe/obfuscated Markdown link and image URI schemes (`javascript:`, `data:`, `vbscript:`, control-char/entity bypasses) across inline prose and tables.
- **Recursive Secret Redaction (`V4-H6`):** Updated `scripts/redact_sensitive_output.py` to handle pluralized keys (`secrets`, `tokens`, `passwords`, `apiKeys`), propagate sensitive parent context through nested dicts/lists/tuples, and redact numeric/scalar secret values while preserving safe metadata/placeholders.
- **CI Policy Alignment (`V4-M1`):** Aligned `_evaluate_ci_policy` in `scripts/cryptoguard.py` with CLI help so `--strict-review` makes review findings eligible to fail CI when matched by `--fail-on` rather than bypassing the configured severity threshold.
- **Python Import Canonicalization (`V4-M2`):** Expanded `_collect_python_aliases` with scope-aware resolution for unaliased and aliased imports (`from jwt import encode, decode`, `from hmac import new`, `hashlib`, `ssl`, `random`, `bcrypt`) while ignoring shadowed local definitions.
- **CBOM Library Accuracy & Redacted Identity (`V4-M3`, `V4-M7`):** Separated heuristic/detector hints (`cses:implementation_hint`) from verified package library components (`scripts/scanner_engine.py`, `scripts/generate_cbom.py`) and computed SHA-256 digests and UUIDv5 serials strictly over the redacted CBOM payload.
- **External Adapters & Consistency Checker (`V4-M4`, `V4-M5`, `V4-L1`, `V4-L2`):** Normalized Semgrep error states to canonical `partial` (validating against `schemas/report.schema.json`), added full Heartbleed check-completeness tracking to `adapt_sslyze`, treated empty/malformed SARIF `runs` as `failed`/`partial`, and replaced hard-coded PRNG drift exemptions in `scripts/verify_rule_consistency.py` with explicit documented `severity_rationale` policy metadata in `schemas/rule-policy.json`.
- **HMAC & bcrypt Rule Coverage (`V4-M6`):** Added balanced-argument validation in `scripts/scanner_rules.py` covering Python `hmac.new`, Node.js `crypto.createHmac`, Go `hmac.New`, and sync/async/callback/keyword bcrypt APIs across all advertised languages.

## [0.4.0] - 2026-12-21

### Added
- Automated rule, Semgrep YAML, and shared rule-policy drift checker (`scripts/verify_rule_consistency.py`) enforcing unique IDs, complete metadata, and severity/CWE alignment across `40` built-in rules, `62` Semgrep rules, and `17` policy families (`L-2`).
- Comprehensive 32-test remediation regression suite (`tests/test_remediation_regressions.py`) and expanded independent benchmark `cryptoguard-independent-v3` (`benchmarks/independent/manifest.json` + `auth_edge_cases.py`, `node_kdf_and_jwt.js`, `config_secrets.json`) covering `C-1`–`C-4`, `H-1`–`H-9`, `M-1`–`M-5`, and `L-2` (`M-6`).
- Dedicated `write_cbom_csv` export (`scripts/generate_cbom.py`), URL query-parameter token & base64 PEM redaction with `audit_redaction_completeness` best-effort disclaimers (`scripts/redact_sensitive_output.py`), and `TLS_CAPABILITY_MATRIX` + leaf certificate expiry (`days_to_expiry`) and SAN metadata inspection (`scripts/tls_scanner.py`) (`H-6`, `H-7`, `H-9`).
- SHA-pinned third-party GitHub Actions, Python `3.11` test matrix support, `compileall`, `verify_rule_consistency.py`, `run_benchmark.py`, and Python `3.12` `ruff` + `coverage` checks in `.github/workflows/test.yml`, plus tightened least-privilege permissions in `optional-security-scan.yml` (`L-1`).

### Changed
- Enforced explicit `allowed_operations` for network scope requests and canonical IPv4/IPv6/URL/host:port/wildcard exclusion normalization in `scripts/validate_scope.py` (`C-1`, `M-2`).
- Hardened CI policy semantics in `scripts/cryptoguard.py`: `--fail-on any` blocks all findings, `--strict-review` makes review findings eligible to fail CI when matched by the configured `--fail-on` threshold, contradictory flag combinations exit `2`, and `nothing_scanned` exits `2` consistently unless `--allow-nothing-scanned` is supplied to `scan` (`H-2`, `V4-M1`).
- Replaced counter-based CBOM UUIDv5 serials with canonical SHA-256 content-digest serials, omitted fabricated `cryptoProperties` on `library` entries in `schemas/cbom.schema.json`, and updated `crypto_classifier.py` to distinguish unauthenticated `ChaCha20` from `ChaCha20-Poly1305` and add `SHA-224`/`SHA3-224` (`H-6`, `M-3`).
- Aligned `README.md` and `SKILL.md` capability counts (`14 languages + common`), scope requirements, TLS boundaries, exit codes, and best-effort redaction disclaimers (`M-7`).

### Fixed
- Reworked JWT argument analysis (`_parse_jwt_call_details`, `_validate_jwt_critical`, `_is_unverified_jwt_decode_or_weak`) so safe verified `RS256`/`HS256` decodes with `audience`+`issuer` are not falsely flagged critical while missing allowlists, `alg:none`, `verify_signature=False`, and algorithm confusion are accurately detected (`C-2`).
- Fixed lowercase, JSON, `.env`/INI/YAML credential suffix (`_PASS`, `_SECRET`, `_TOKEN`, `_API_KEY`), and high-entropy secret detection while rejecting empty/UUID/placeholder values (`C-3`).
- Made PBKDF2 iteration parsing signature-aware across Python, Node.js, .NET, and Java (`'sha-256'` and key-length args no longer trigger false positives) and removed broad `"build"`, `"guide"`, and `"ui"` substring suppressions (`C-4`).
- Prevented SSLyze `ERROR_NO_CONNECTIVITY`, null results, and missing protocol checks from reporting `completed_clean`, enforced resolved `source_root` containment against absolute/relative/symlink escapes, and hardened SARIF/Semgrep/SSLyze adapter normalization (`H-1`, `H-4`, `M-1`).
- Secured Markdown and HTML report generation with pre-render `redact_object`, dynamic backtick fences, table/inline escaping, `html.escape`, severity-first ranking, `partial` non-compliance status, and `inventory` schema validation (`H-3`, `H-5`).
- Hardened directory walking (`followlinks=False`, symlink/size safety bounds, `finditer` multi-match deduplication), UTF-8 YAML escape decoding (`_unescape_yaml_double_quoted`), strict JSON Schema keyword/`format: uri`/`maxLength` checks, Python `tokenize` + AST docstring comment stripping, and >20-line call extraction (`H-8`, `M-4`, `M-5`).

## [0.3.1] - 2026-12-18

### Added
- Lexical JS/TS/JSX comment preprocessor (`strip_js_ts_jsx_comments` in `scripts/ast_analyzer.py`) distinguishing regex literals (`/pattern/flags`), template literals, JSX text, and unterminated/excessively-blanked blocks with parser warnings and `partial` scan flags (N1).
- Context-line secret redaction helper `redact_context_snippet` and balanced multi-field call argument masking (`jwt.sign({ ... }, '...')`, `redis://:password@host`, `session({ secret })`) across all serialized report formats (N2).
- Expanded detections across camelCase credential names, session secrets, bracket-notation env fallbacks (`process.env['JWT_SECRET']`), `DB_PASS`, `bcrypt.genSalt(4)`, Node TLS `minVersion: 'TLSv1'`, `.key`/`.pem` private-key files, Docker Compose `- DB_PASSWORD=...` YAML entries, empty-username Redis URLs, fast SHA-256 password hashing, `random.random()`, Go `math/rand`, and weak SSH `KexAlgorithms` (N4, N6).
- Support for `.toml`, `.tf`/`.tfvars`, `.xml`, `.gradle`, `Dockerfile`, `.key`, and `.pem` files with format-aware comment stripping, size/binary safety guards, and non-UTF-8 replacement decoding (`partial` fails CI by default unless `--allow-partial` is explicitly passed) (N5, Phase 4, Phase 5).
- Shared canonical rule policy (`schemas/rule-policy.json`) aligning built-in and Semgrep YAML rule families, plus Go aliased import and Java FQN normalization in `scripts/ast_analyzer.py` (N12, Phase 6).
- Separated independent detection benchmark under `benchmarks/independent/` with per-rule TP/FP/TN/FN/Precision/Recall metrics (`scripts/run_benchmark.py`) and enforced pinned `semgrep==1.99.0` CLI validation (`scripts/verify_semgrep_ci.py`) in `.github/workflows/test.yml` (N8, N9).

### Fixed
- Eliminated false positives on localization JSON strings (`"password": "Password"` / `locales/`), `PUBLIC_KEY_PATH`, `TOKEN_STORAGE_KEY`, `KEYCLOAK_URL`, non-IV `Buffer.alloc(16, 0)`, `hashlib.md5(..., usedforsecurity=False)`, retry jitter `Math.random()`, custom `rand()` methods, and TLS comments (N3, N7).
- Changed TLS probe status from `unsupported` to `not_testable_here` when the local client runtime cannot execute legacy probes such as SSLv3 (N10).
- Corrected `[0.2.0]` changelog release date from `2026-12-08` to `2026-12-17` to match Git commit history (`6f06dbf`) (N11).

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

## [0.2.0] - 2026-12-17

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
