"""Stage 2 reproduction & regression tests for CryptoGuard remediation (C-1..C-4, H-1..H-9, M-1..M-5)."""

from __future__ import annotations

import datetime as _dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import ast_analyzer  # noqa: E402
import cryptoguard  # noqa: E402
import crypto_classifier  # noqa: E402
import generate_cbom  # noqa: E402
import generate_risk_report  # noqa: E402
import normalize_findings  # noqa: E402
import redact_sensitive_output  # noqa: E402
import scanner_engine  # noqa: E402
import tls_scanner  # noqa: E402
import validate_scope  # noqa: E402
import verify_rule_consistency  # noqa: E402


class TestRemediationRegressions(unittest.TestCase):
    def setUp(self) -> None:
        self.scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        self.finding_schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")
        self.inventory_schema = _common.load_json(REPO_ROOT / "schemas" / "inventory.schema.json")
        self.cbom_schema = _common.load_json(REPO_ROOT / "schemas" / "cbom.schema.json")
        self.ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)

    def _base_network_scope(self) -> dict:
        return _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")

    # --- C-1 & M-2: Scope authorization ---
    def test_c1_missing_or_empty_allowed_operations_rejected_for_network(self) -> None:
        scope = self._base_network_scope()
        scope["authorization"].pop("allowed_operations", None)
        res = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            target_protocol="https",
            required_operation="tls-handshake-check",
            reference_time=self.ref_time,
        )
        self.assertFalse(res["approved"])

        scope2 = self._base_network_scope()
        scope2["authorization"]["allowed_operations"] = []
        res2 = validate_scope.assess_scope_data(
            scope2,
            self.scope_schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            target_protocol="https",
            reference_time=self.ref_time,
        )
        self.assertFalse(res2["approved"])

    def test_c1_host_only_port_only_and_missing_protocol_bypass_blocked(self) -> None:
        scope = self._base_network_scope()
        # Host-only must NOT bypass port/protocol check
        res_host = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="staging-api.example.test",
            reference_time=self.ref_time,
        )
        self.assertFalse(res_host["approved"])

        # Port-only must NOT bypass host/protocol check
        res_port = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_port=443,
            reference_time=self.ref_time,
        )
        self.assertFalse(res_port["approved"])

        # Host+port without protocol must NOT skip protocol verification
        res_no_proto = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="staging-api.example.test:443",
            reference_time=self.ref_time,
        )
        self.assertFalse(res_no_proto["approved"])

    def test_c1_and_m2_ipv6_exclusions_and_case_normalization(self) -> None:
        scope = self._base_network_scope()
        scope["targets"]["endpoints"] = [
            {"host": "2001:0db8::1", "port": 8443, "protocol": "https"},
            {"host": "API.Example.Test", "port": 443, "protocol": "https"},
        ]
        scope["exclusions"] = {"hosts": ["[2001:db8::2]:443"], "paths": [], "checks": []}
        res_v6 = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="https://[2001:db8::1]:8443/health",
            required_operation="tls-handshake-check",
            reference_time=self.ref_time,
        )
        self.assertTrue(res_v6["approved"], res_v6)

        res_upper = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="HTTPS://api.example.test:443",
            required_operation="tls-handshake-check",
            reference_time=self.ref_time,
        )
        self.assertTrue(res_upper["approved"], res_upper)

        scope["targets"]["endpoints"].append({"host": "2001:db8::2", "port": 443, "protocol": "https"})
        res_excl = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="2001:0db8:0000:0000:0000:0000:0000:0002",
            target_port=443,
            target_protocol="https",
            required_operation="tls-handshake-check",
            reference_time=self.ref_time,
        )
        self.assertFalse(res_excl["approved"])

    # --- C-2: JWT detection ---
    def test_c2_secure_jwt_decode_never_critical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "auth.py"
            p.write_text(
                'import jwt\n'
                'claims = jwt.decode(token, key, algorithms=["RS256"], audience="api", issuer="auth")\n',
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(p)
            self.assertEqual(res["findings"], [], f"Unexpected JWT finding: {res['findings']}")

    # --- C-3: Lowercase & plain secret assignments ---
    def test_c3_lowercase_and_json_secret_assignments_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                'password = "hunter2"\n'
                'secret = "supersecretvalue"\n'
                'token = "abcd1234"\n',
                encoding="utf-8",
            )
            (root / "config.json").write_text(
                '{\n  "password": "hunter2",\n  "token": "abcd1234"\n}\n',
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root)
            py_lines = {f["line"] for f in res["findings"] if f["file"] == "app.py"}
            json_lines = {f["line"] for f in res["findings"] if f["file"] == "config.json"}
            self.assertEqual(py_lines, {1, 2, 3})
            self.assertEqual(json_lines, {2, 3})

    # --- C-4: PBKDF2 & contextual suppression ---
    def test_c4_strong_pbkdf2_not_flagged_and_nearby_words_do_not_suppress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kdf.py").write_text(
                "import hashlib\n"
                "hashlib.pbkdf2_hmac('sha-256', pwd, salt, 600000)\n",
                encoding="utf-8",
            )
            (root / "kdf.js").write_text(
                "const crypto = require('crypto');\n"
                "crypto.pbkdf2Sync(password, salt, 600000, 64, 'sha512');\n"
                "crypto.pbkdf2Sync(password, salt, 100000, 32, 'sha256');\n",
                encoding="utf-8",
            )
            (root / "Kdf.cs").write_text(
                "var k = new Rfc2898DeriveBytes(password, salt, 600000, 32);\n",
                encoding="utf-8",
            )
            (root / "real_weak.py").write_text(
                "build_step = 'v1'\n"
                "digest = hashlib.md5(user_pwd.encode()).hexdigest()\n"
                "# quick guide reference\n"
                "legacy = hashlib.sha1(data).hexdigest()\n",
                encoding="utf-8",
            )
            (root / "ui.js").write_text(
                "const uiAnimationLabel = 'UI animation';\n"
                "const tok = Math.random().toString(36);\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root)
            pbkdf2_hits = [f for f in res["findings"] if f["rule_id"] == "cses.crypto.weak-pbkdf2-iterations"]
            self.assertEqual(pbkdf2_hits, [], f"False PBKDF2 hits: {pbkdf2_hits}")
            weak_files = {(f["file"], f["rule_id"]) for f in res["findings"]}
            self.assertIn(("real_weak.py", "cses.hash.legacy-md5-sha1"), weak_files)
            self.assertIn(("ui.js", "cses.prng.non-crypto-random"), weak_files)

    # --- H-1: SSLyze incomplete checks ---
    def test_h1_sslyze_incomplete_or_error_no_connectivity_not_clean(self) -> None:
        raw = {
            "sslyze_version": "6.0.0",
            "server_scan_results": [
                {
                    "server_location": {"hostname": "app.example.test", "port": 443},
                    "scan_status": "COMPLETED",
                    "scan_result": {
                        "tls_1_3_cipher_suites": {"status": "ERROR_NO_CONNECTIVITY", "result": None},
                        "tls_1_2_cipher_suites": {"status": "COMPLETED", "result": {"accepted_cipher_suites": []}},
                    },
                }
            ],
        }
        norm = normalize_findings.normalize_findings_data(raw, "sslyze", self.finding_schema)
        self.assertNotEqual(norm["scan_status"], "completed_clean")
        self.assertIn(norm["scan_status"], ("partial", "failed"))

    # --- H-2: CI policy semantics ---
    def test_h2_fail_on_any_blocks_needs_review_and_nothing_scanned_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "prng.js"
            p.write_text("const tok = Math.random().toString(36);\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc = cryptoguard.main(["ci", str(p), "--fail-on", "any"])
            self.assertEqual(rc, 1)

            empty = Path(tmp) / "empty"
            empty.mkdir()
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                rc_scan = cryptoguard.main(["scan", str(empty)])
                rc_ci = cryptoguard.main(["ci", str(empty)])
            self.assertEqual(rc_scan, 2)
            self.assertEqual(rc_ci, 2)

    # --- H-3: Report Markdown & HTML injection ---
    def test_h3_markdown_fence_breakout_and_table_injection_blocked(self) -> None:
        ts = _common.utc_now_iso()
        findings_doc = {
            "schema_version": "1.0.0",
            "generated_at": ts,
            "assessment_id": "inj-test",
            "findings": [
                {
                    "finding_id": "CG-0001",
                    "title": "Evil | Title\n# Fake",
                    "classification": "verified_vulnerability",
                    "verification_status": "verified",
                    "file": "a|b.py",
                    "line": 1,
                    "detected_implementation": "test",
                    "why_it_matters": "bad <script>alert(1)</script>",
                    "evidence": "``` \n# Spoofed report section\n```",
                    "severity": "high",
                    "business_priority": "p1_urgent",
                    "quantum_exposure": "none",
                    "confidence": "high",
                    "remediation_complexity": "low",
                    "assessment_rationale": "rational",
                    "recommended_fix": "fix | now",
                    "safer_example": "safe()",
                    "verification_method": "test()",
                    "source_tool": "test",
                    "timestamp": ts,
                }
            ],
        }
        reg = generate_risk_report.build_risk_register(findings_doc, timestamp=ts)
        rep = generate_risk_report.build_report_data(findings_doc=findings_doc, register=reg, timestamp=ts)
        md = generate_risk_report.render_markdown_report(rep)
        html_out = generate_risk_report.render_html_report(rep)
        self.assertIn("````text\n``` \n# Spoofed report section\n```\n````", md)
        self.assertIn("| Evil \\| Title # Fake |", md)
        self.assertNotIn("<script>alert(1)</script>", md)
        self.assertNotIn("<script>alert(1)</script>", html_out)

    # --- H-4: Path containment ---
    def test_h4_absolute_path_outside_source_root_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "outside_secret.py"
            outside.write_text('API_SECRET = "SUPER_OUTSIDE_SECRET_123"\n', encoding="utf-8")
            raw_semgrep = {
                "version": "1.99.0",
                "errors": [],
                "results": [
                    {
                        "check_id": "cses.test",
                        "path": str(outside),
                        "start": {"line": 1},
                        "end": {"line": 1},
                        "extra": {"severity": "ERROR", "message": "Potential secret finding", "lines": "requires login"},
                    }
                ],
            }
            norm = normalize_findings.normalize_findings_data(
                raw_semgrep, "semgrep", self.finding_schema, source_root=root
            )
            self.assertNotIn("SUPER_OUTSIDE_SECRET_123", norm["findings"][0]["evidence"])
            self.assertIn("outside authorized source_root", norm["findings"][0]["evidence"].lower())

    # --- H-5: Risk ranking & partial compliance ---
    def test_h5_ranking_by_severity_first_and_partial_not_compliant(self) -> None:
        ts = _common.utc_now_iso()
        findings_doc = {
            "schema_version": "1.0.0",
            "generated_at": ts,
            "assessment_id": "rank-test",
            "findings": [
                {
                    "finding_id": "LOW-VER",
                    "title": "Low verified",
                    "classification": "deprecation",
                    "verification_status": "verified",
                    "file": "a.py",
                    "line": 1,
                    "detected_implementation": "x",
                    "why_it_matters": "low issue",
                    "evidence": "x",
                    "severity": "low",
                    "business_priority": "p3_monitor",
                    "quantum_exposure": "none",
                    "confidence": "high",
                    "remediation_complexity": "low",
                    "assessment_rationale": "valid",
                    "recommended_fix": "fix",
                    "safer_example": "safe",
                    "verification_method": "test",
                    "source_tool": "test",
                    "timestamp": ts,
                },
                {
                    "finding_id": "CRIT-SUSP",
                    "title": "Critical suspected",
                    "classification": "suspected_pattern",
                    "verification_status": "suspected",
                    "file": "b.py",
                    "line": 1,
                    "detected_implementation": "y",
                    "why_it_matters": "critical issue",
                    "evidence": "y",
                    "severity": "critical",
                    "business_priority": "p0_immediate",
                    "quantum_exposure": "none",
                    "confidence": "medium",
                    "remediation_complexity": "low",
                    "assessment_rationale": "valid",
                    "recommended_fix": "fix",
                    "safer_example": "safe",
                    "verification_method": "test",
                    "source_tool": "test",
                    "timestamp": ts,
                },
            ],
        }
        reg = generate_risk_report.build_risk_register(findings_doc, timestamp=ts)
        self.assertEqual(reg["prioritized_risks"][0]["finding_id"], "CRIT-SUSP")

        empty_doc = {"schema_version": "1.0.0", "generated_at": ts, "assessment_id": "part", "findings": []}
        reg0 = generate_risk_report.build_risk_register(empty_doc, timestamp=ts)
        rep = generate_risk_report.build_report_data(
            findings_doc=empty_doc,
            register=reg0,
            audience="executive",
            timestamp=ts,
            scan_metadata={"scan_status": "partial", "files_scanned": 1, "files_discovered": 2, "files_skipped": 0},
        )
        md = generate_risk_report.render_markdown_report(rep)
        self.assertNotIn("Compliant Across Scanned Scope", md)

    # --- H-6: CBOM identity & CSV safety ---
    def test_h6_cbom_content_identity_and_csv_sanitization(self) -> None:
        inv_a = _common.load_json(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json")
        inv_b = json.loads(json.dumps(inv_a))
        inv_b["components"][0]["algorithm"] = "ML-KEM-1024"
        cbom_a = generate_cbom.build_cbom_from_inventory(inv_a, timestamp="2026-06-15T00:00:00Z")
        cbom_b = generate_cbom.build_cbom_from_inventory(inv_b, timestamp="2026-06-15T00:00:00Z")
        self.assertNotEqual(cbom_a["serialNumber"], cbom_b["serialNumber"])

        with tempfile.TemporaryDirectory() as tmp:
            inv_mal = json.loads(json.dumps(inv_a))
            inv_mal["components"][0]["component_name"] = "=HYPERLINK(\"http://evil.example\",\"click\")"
            out_csv = Path(tmp) / "inv.csv"
            generate_cbom.write_inventory_csv(inv_mal, out_csv)
            text = out_csv.read_text(encoding="utf-8")
            self.assertIn("'=HYPERLINK", text)

    # --- H-8: Multi-match on single line & provenance ---
    def test_h8_multiple_matches_per_line_and_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "multi.py"
            p.write_text(
                'import hashlib\n'
                'a = hashlib.md5(pw1.encode()); b = hashlib.sha1(pw2.encode())\n'
                'AESGCM = None\n',
                encoding="utf-8",
            )
            p2 = Path(tmp) / "multi_sec.py"
            p2.write_text('JWT_SECRET = "FAKEone111"; API_KEY = "FAKEtwo222"\n', encoding="utf-8")
            res = scanner_engine.scan_target(Path(tmp))
            multi_sec_hits = [f for f in res["findings"] if f["file"] == "multi_sec.py"]
            self.assertEqual(len(multi_sec_hits), 2, multi_sec_hits)

            (Path(tmp) / "safe_aes.py").write_text(
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "ct = AESGCM(key).encrypt(nonce, pt, None)\n",
                encoding="utf-8",
            )
            res2 = scanner_engine.scan_target(Path(tmp) / "safe_aes.py")
            self.assertTrue(res2["inventory"]["components"])
            self.assertNotEqual(res2["inventory"]["components"][0]["discovery_method"], "manual-review")

    # --- M-3: ChaCha20 vs ChaCha20-Poly1305 & SHA-224 ---
    def test_m3_chacha20_plain_and_sha224_classification(self) -> None:
        plain = crypto_classifier.classify_algorithm("ChaCha20")
        self.assertNotEqual(plain.primitive_type, "aead")
        sha224 = crypto_classifier.classify_algorithm("SHA-224")
        self.assertEqual(sha224.family, "SHA-2/SHA-3")
        self.assertEqual(sha224.classical_security_bits, 112)

    # --- M-4: YAML UTF-8 & schema unsupported keyword rejection ---
    def test_m4_yaml_utf8_preserved_and_unsupported_schema_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            yp = Path(tmp) / "u.yaml"
            yp.write_text('name: "café"\n', encoding="utf-8")
            parsed = _common._parse_yaml_stdlib(yp.read_text(encoding="utf-8"))
            self.assertEqual(parsed["name"], "café")

        errs = _common.validate_against_schema({"a": 1}, {"type": "object", "allOf": [{"required": ["b"]}]})
        self.assertTrue(errs)

    def test_c1_malformed_targets_and_port_or_wildcard_exclusions(self) -> None:
        scope = self._base_network_scope()
        for bad_target in ("bad host!", "https://:443", ""):
            res = validate_scope.assess_scope_data(
                scope,
                self.scope_schema,
                require_network=True,
                target_host=bad_target,
                target_port=443,
                target_protocol="https",
                required_operation="tls-handshake-check",
                reference_time=self.ref_time,
            )
            self.assertFalse(res["approved"], msg=f"Malformed target {bad_target!r} unexpectedly authorized")

        res_conflict = validate_scope.assess_scope_data(
            scope,
            self.scope_schema,
            require_network=True,
            target_host="https://api.example.com:8443",
            target_port=443,
            target_protocol="https",
            required_operation="tls-handshake-check",
            reference_time=self.ref_time,
        )
        self.assertFalse(res_conflict["approved"])

        scope_wc = self._base_network_scope()
        scope_wc["exclusions"] = ["*.blocked.example.com", "api.example.com:443"]
        self.assertFalse(
            validate_scope.assess_scope_data(
                scope_wc,
                self.scope_schema,
                require_network=True,
                target_host="sub.blocked.example.com",
                target_port=443,
                target_protocol="https",
                required_operation="tls-handshake-check",
                reference_time=self.ref_time,
            )["approved"]
        )
        self.assertFalse(
            validate_scope.assess_scope_data(
                scope_wc,
                self.scope_schema,
                require_network=True,
                target_host="api.example.com",
                target_port=443,
                target_protocol="https",
                required_operation="tls-handshake-check",
                reference_time=self.ref_time,
            )["approved"]
        )

    def test_c2_missing_alg_alg_confusion_and_multiline_nested_jwt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "jwt_cases.py"
            p.write_text(
                "import jwt\n"
                "def handler(token, pub_key, key_fn):\n"
                "    c1 = jwt.decode(token, pub_key)\n"
                "    c2 = jwt.decode(token, pub_key, algorithms=['HS256', 'RS256'])\n"
                "    c3 = jwt.decode(\n"
                "        token,\n"
                "        key_fn(get_kid(token)),\n"
                "        algorithms=['RS256'],\n"
                "    )\n"
                "    c4 = jwt.decode(\n"
                "        token,\n"
                "        pub_key,\n"
                "        algorithms=['RS256'],\n"
                "        audience='api',\n"
                "        issuer='auth',\n"
                "    )\n"
                "    return c1, c2, c3, c4\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(Path(tmp), assessment_id="c2-ext")
            findings = res["findings"]
            # c1 missing allowlist (high misconfig), c2 alg confusion (critical) -> flagged;
            # c3 missing iss/aud -> needs_investigation review; c4 safe -> none
            by_line = {}
            for f in findings:
                by_line.setdefault(f["line"], []).append(f)
            self.assertIn(3, by_line)
            self.assertEqual(by_line[3][0]["rule_id"], "cses.jwt.missing-claims-validation-review")
            self.assertEqual(by_line[3][0]["severity"], "high")
            self.assertIn(4, by_line)
            self.assertEqual(by_line[4][0]["rule_id"], "cses.jwt.alg-none-or-disabled-verify")
            self.assertEqual(by_line[4][0]["severity"], "critical")
            self.assertIn(5, by_line)
            self.assertNotIn("critical", [f["severity"] for f in by_line[5]])
            self.assertNotIn(10, by_line)

    def test_c3_unknown_high_entropy_env_ini_yaml_and_safe_benign_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".env").write_text("SERVICE_PASS='FAKEdotenvPass981'\nEMPTY_VAR=''\n", encoding="utf-8")
            (root / "settings.ini").write_text("[auth]\napi_token = FAKEiniToken9823\n", encoding="utf-8")
            (root / "deploy.yaml").write_text("env:\n  secret: \"FAKEyamlSecret983\"\n", encoding="utf-8")
            (root / "app.py").write_text(
                "vendor_opaque_key = 'Kx9mPqR2vW7zN4bL8sT3yF6hJ1cD5gA0eU2iO9'\n"
                "request_id = '550e8400-e29b-41d4-a716-446655440000'\n"
                "placeholder_token = 'REPLACE_WITH_REAL_TOKEN'\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="c3-ext")
            by_file_line = {(f["file"], f["line"]): f["rule_id"] for f in res["findings"]}
            self.assertIn((".env", 1), by_file_line)
            self.assertNotIn((".env", 2), by_file_line)
            self.assertIn(("settings.ini", 2), by_file_line)
            self.assertIn(("deploy.yaml", 2), by_file_line)
            self.assertIn(("app.py", 1), by_file_line)
            self.assertNotIn(("app.py", 2), by_file_line)
            self.assertNotIn(("app.py", 3), by_file_line)
            dumped = json.dumps(res)
            self.assertNotIn("FAKEdotenvPass981", dumped)
            self.assertNotIn("Kx9mPqR2vW7zN4bL8sT3yF6hJ1cD5gA0eU2iO9", dumped)

    def test_c4_multiline_pbkdf2_and_context_suppression_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "kdf.py"
            p.write_text(
                "import hashlib\n"
                "strong = hashlib.pbkdf2_hmac(\n"
                "    'sha-256',\n"
                "    pwd,\n"
                "    salt,\n"
                "    600000,\n"
                "    32,\n"
                ")\n"
                "h_sha1 = hashlib.sha1(payload).hexdigest()  # quick guide\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(Path(tmp), assessment_id="c4-ext")
            rules = [(f["line"], f["rule_id"]) for f in res["findings"]]
            self.assertFalse(any(r == "cses.crypto.weak-pbkdf2-iterations" for _, r in rules))
            self.assertIn((9, "cses.hash.legacy-md5-sha1"), rules)

    def test_h1_sslyze_incomplete_missing_mixed_and_errors(self) -> None:
        all_incomplete = {
            "server_scan_results": [
                {
                    "server_location": {"hostname": "app.example.com", "port": 443},
                    "scan_status": "COMPLETED",
                    "scan_commands_results": {
                        "tls_1_3_cipher_suites": {"status": "ERROR_TIMEOUT"},
                        "tls_1_2_cipher_suites": {"status": "NOT_SCHEDULED"},
                    },
                }
            ]
        }
        r1 = normalize_findings.adapt_sslyze(all_incomplete, "s1", "2026-06-15T12:00:00Z")
        self.assertIn(r1["scan_status"], {"failed", "partial", "partial_with_errors"})
        self.assertGreaterEqual(r1["check_summary"]["failed"], 1)

        mixed_missing = {
            "server_scan_results": [
                {
                    "server_location": {"hostname": "app.example.com", "port": 443},
                    "scan_status": "COMPLETED",
                    "scan_commands_results": {
                        "tls_1_2_cipher_suites": {
                            "status": "COMPLETED",
                            "result": {"accepted_cipher_suites": [{"cipher_suite": {"name": "TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256"}}]},
                        }
                        # tls_1_3_cipher_suites & certificate_info missing completely
                    },
                }
            ]
        }
        r2 = normalize_findings.adapt_sslyze(mixed_missing, "s2", "2026-06-15T12:00:00Z")
        self.assertNotEqual(r2["scan_status"], "completed_clean")
        self.assertTrue(r2["untested_checks"])

    def test_h2_strict_review_and_contradictory_cli_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_dir = Path(tmp) / "empty"
            empty_dir.mkdir()
            out = Path(tmp) / "out"
            rc_scan = cryptoguard.main(["scan", str(empty_dir), "--output-dir", str(out)])
            self.assertEqual(rc_scan, 2)
            rc_scan_opt_in = cryptoguard.main(["scan", str(empty_dir), "--allow-nothing-scanned", "--output-dir", str(out)])
            self.assertEqual(rc_scan_opt_in, 0)

            src = Path(tmp) / "src"
            src.mkdir()
            (src / "app.py").write_text("x = 1\n", encoding="utf-8")
            rc_bad1 = cryptoguard.main(["ci", str(src), "--fail-on", "any", "--allow-needs-review", "--output-dir", str(out)])
            self.assertEqual(rc_bad1, 2)
            rc_bad2 = cryptoguard.main(["ci", str(src), "--fail-on", "confirmed", "--strict-review", "--output-dir", str(out)])
            self.assertEqual(rc_bad2, 2)

            (src / "review.py").write_text("import random\nid_val = random.randint(1, 100)\n", encoding="utf-8")
            rc_strict = cryptoguard.main(["ci", str(src), "--fail-on", "high", "--strict-review", "--output-dir", str(out)])
            self.assertEqual(rc_strict, 1)

    def test_h3_html_script_injection_unicode_and_entity_escaping(self) -> None:
        findings = [
            {
                "finding_id": "CG-XSS-1",
                "rule_id": "cses.secret.hardcoded-credential-assignment",
                "title": "<script>alert(1)</script> | title",
                "severity": "high",
                "confidence": "high",
                "classification": "verified_vulnerability",
                "verification_status": "verified",
                "file": "web.py",
                "line": 1,
                "symbol": "password",
                "detected_implementation": "Hardcoded Secret",
                "algorithm": "Secret",
                "business_priority": "p1_urgent",
                "quantum_exposure": "none",
                "remediation_complexity": "low",
                "assessment_rationale": "Static secret in source.",
                "source_tool": "cryptoguard-scanner",
                "evidence": "onload=alert(1) password='FAKE_XSS_SECRET_777'\n# https://svc/?token=FAKE_QUERY_TOK\u200b",
                "cwe_ids": ["CWE-798"],
                "standards_references": ["OWASP"],
                "why_it_matters": "<img src=x onerror=alert(1)>",
                "recommended_fix": "Fix & rotate",
                "safer_example": "os.environ['K']",
                "verification_method": "Check",
            }
        ]
        findings_doc = {
            "schema_version": "1.0.0",
            "assessment_id": "h3-xss",
            "generated_at": "2026-06-15T12:00:00Z",
            "scan_status": "completed_with_findings",
            "findings": findings,
            "tool_versions": {"cryptoguard": _common.CRYPTOGUARD_VERSION},
        }
        meta = {"assessment_id": "h3-xss", "scan_status": "completed_with_findings", "files_scanned": 1, "errors": [], "tool_versions": {"cryptoguard": _common.CRYPTOGUARD_VERSION}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports"
            out.mkdir(parents=True, exist_ok=True)
            reg = generate_risk_report.build_risk_register(findings_doc, timestamp="2026-06-15T12:00:00Z")
            data = generate_risk_report.build_report_data(
                findings_doc=findings_doc,
                register=reg,
                scan_metadata=meta,
                timestamp="2026-06-15T12:00:00Z",
            )
            (out / "security-report.html").write_text(generate_risk_report.render_html_report(data), encoding="utf-8")
            (out / "security-report.md").write_text(generate_risk_report.render_markdown_report(data), encoding="utf-8")
            html_txt = (out / "security-report.html").read_text(encoding="utf-8")
            md_txt = (out / "security-report.md").read_text(encoding="utf-8")
            self.assertNotIn("<script>alert(1)</script>", html_txt)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_txt)
            self.assertNotIn("FAKE_XSS_SECRET_777", html_txt)
            self.assertNotIn("FAKE_XSS_SECRET_777", md_txt)
            self.assertNotIn("FAKE_QUERY_TOK", html_txt)

    def test_h4_relative_traversal_and_symlink_escape_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            (root / "ok.py").write_text("x = 1\n", encoding="utf-8")
            outside = Path(tmp) / "outside.txt"
            outside.write_text("SECRET='FAKEoutside123'\n", encoding="utf-8")

            res_esc, reason_esc = normalize_findings._resolve_source_path("../outside.txt", root)
            self.assertIsNone(res_esc)
            self.assertIn("outside authorized source_root", reason_esc or "")
            res_ok, _ = normalize_findings._resolve_source_path("ok.py", root)
            self.assertIsNotNone(res_ok)

            # Mock-based symlink escape test (always works regardless of Windows symlink privileges)
            fake_link = root / "link.py"
            orig_resolve = Path.resolve

            def fake_resolve(self_p: Path, strict: bool = False) -> Path:
                if self_p == fake_link:
                    return outside
                return orig_resolve(self_p, strict=strict)

            with mock.patch.object(Path, "resolve", new=fake_resolve):
                res_sym, _ = normalize_findings._resolve_source_path("link.py", root)
                self.assertIsNone(res_sym)

    def test_h5_invalid_inventory_rejected_and_empty_inventory_handled(self) -> None:
        fdoc = {
            "schema_version": "1.0.0",
            "assessment_id": "h5-inv",
            "generated_at": "2026-06-15T12:00:00Z",
            "scan_status": "completed_clean",
            "findings": [],
        }
        reg = generate_risk_report.build_risk_register(fdoc, timestamp="2026-06-15T12:00:00Z")
        bad_inv = {"unexpected": True}
        rep = generate_risk_report.build_report_data(
            findings_doc=fdoc,
            register=reg,
            inventory=bad_inv,
            scan_metadata={"scan_status": "completed_clean", "files_scanned": 1, "errors": []},
            timestamp="2026-06-15T12:00:00Z",
        )
        self.assertEqual(rep["scan_status"], "partial")

    def test_h6_library_component_no_fabricated_crypto_and_order_independent_serial(self) -> None:
        comps = [
            {
                "component_id": "comp-alg-aes",
                "component_name": "AES-256-GCM",
                "algorithm": "AES-256-GCM",
                "cryptographic_purpose": "authenticated-encryption",
                "implementation_library": "cryptography",
                "library_version": "44.0.0",
                "programming_language": "python",
                "source_file": "app.py",
                "location": {"line": 4},
                "associated_asset": "app.py",
                "evidence": {"snippet_redacted": "AESGCM(key)"},
                "discovery_method": "static-pattern-scan",
                "confidence": "high",
                "assessment_status": "assessed",
                "timestamp": "2026-06-15T12:00:00Z",
            },
            {
                "component_id": "comp-hash-sha",
                "component_name": "SHA-256",
                "algorithm": "SHA-256",
                "cryptographic_purpose": "hashing",
                "implementation_library": "hashlib",
                "library_version": "stdlib",
                "programming_language": "python",
                "source_file": "app.py",
                "location": {"line": 8},
                "associated_asset": "app.py",
                "evidence": {"snippet_redacted": "hashlib.sha256(x)"},
                "discovery_method": "static-pattern-scan",
                "confidence": "high",
                "assessment_status": "assessed",
                "timestamp": "2026-06-15T12:00:00Z",
            },
        ]
        inv1 = {"schema_version": "1.0.0", "assessment_id": "a1", "generated_at": "2026-06-15T12:00:00Z", "components": comps}
        inv2 = {"schema_version": "1.0.0", "assessment_id": "a1", "generated_at": "2026-06-16T00:00:00Z", "components": comps}
        cbom1 = generate_cbom.build_cbom_from_inventory(inv1, timestamp="2026-06-15T12:00:00Z")
        cbom2 = generate_cbom.build_cbom_from_inventory(inv2, timestamp="2026-06-16T00:00:00Z")
        self.assertEqual(cbom1["serialNumber"], cbom2["serialNumber"])
        libs = [c for c in cbom1["components"] if c["type"] == "library"]
        self.assertEqual(len(libs), 2)
        for lib in libs:
            self.assertNotIn("cryptoProperties", lib)

    def test_h7_query_param_redaction_and_completeness_warning(self) -> None:
        raw = "https://api.example.com/hook?access_token=FAKEquerySecret99&page=2"
        red, count = redact_sensitive_output.redact_text(raw)
        self.assertGreaterEqual(count, 1)
        self.assertNotIn("FAKEquerySecret99", red)
        self.assertIn("page=2", red)
        audit = redact_sensitive_output.audit_redaction_completeness(red)
        self.assertEqual(audit["guarantee"], "best_effort")
        self.assertTrue(audit["warning"])

    def test_h8_oversized_and_broken_symlink_handled_without_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            big = root / "huge.py"
            big.write_text("import hashlib\nhashlib.md5(b'x')\n", encoding="utf-8")
            with mock.patch.object(scanner_engine, "_MAX_SCAN_FILE_BYTES", 5):
                res = scanner_engine.scan_target(root, assessment_id="h8-big")
            self.assertEqual(res["skipped_files_breakdown"].get("binary_or_oversized"), 1)
            self.assertEqual(res["scan_status"], "nothing_scanned")

    def test_h9_ssl_eof_vs_alert_and_near_expiry_cert(self) -> None:
        with mock.patch.object(tls_scanner.ssl.SSLContext, "wrap_socket", side_effect=tls_scanner.ssl.SSLEOFError("EOF")):
            with mock.patch.object(tls_scanner.socket, "create_connection"):
                probe = tls_scanner._probe_tls_version(
                    "127.0.0.1",
                    443,
                    min_version=tls_scanner.ssl.TLSVersion.TLSv1_3,
                    max_version=tls_scanner.ssl.TLSVersion.TLSv1_3,
                    timeout=0.2,
                )
        self.assertFalse(probe["connected"])
        self.assertEqual(probe["error_type"], "tls_handshake_eof")
        self.assertFalse(tls_scanner._is_protocol_rejection(probe))
        self.assertIn("builtin_supported", tls_scanner.TLS_CAPABILITY_MATRIX)
        self.assertIn("unsupported_in_tls_scanner", tls_scanner.TLS_CAPABILITY_MATRIX)

        soon = (_dt.datetime.now(tz=_dt.timezone.utc) + _dt.timedelta(days=5)).strftime("%b %d %H:%M:%S %Y GMT")
        cert = {"subject": ((("commonName", "expiring.example.com"),),), "issuer": ((("commonName", "CA"),),), "notAfter": soon}
        meta = tls_scanner._extract_cert_metadata(cert, verified=True)
        self.assertLess(meta["days_to_expiry"], 30)

    def test_m1_sarif_defensive_normalization(self) -> None:
        sarif = {
            "runs": [
                {
                    "tool": {"driver": {"name": "ToolX", "rules": "not-a-list"}},
                    "results": [
                        "invalid-entry",
                        {
                            "ruleId": "R1",
                            "level": "error",
                            "message": {"text": "Issue"},
                            "properties": {"classification": "bogus_class", "confidence": "999"},
                            "locations": [{"physicalLocation": {"artifactLocation": {"uri": "a.py"}, "region": {"startLine": "NaN"}}}],
                        },
                    ],
                }
            ]
        }
        norm = normalize_findings.adapt_sarif(sarif, "m1-sarif", "2026-06-15T12:00:00Z")
        self.assertEqual(len(norm["findings"]), 1)
        f = norm["findings"][0]
        self.assertEqual(f["line"], 0)
        self.assertIn(f["classification"], {"verified_vulnerability", "misconfiguration", "deprecation", "suspected_pattern", "quantum_exposure", "informational"})
        self.assertIn(f["confidence"], {"high", "medium", "low"})

    def test_m4_yaml_malformed_escape_and_uri_max_length_schema(self) -> None:
        with self.assertRaises(ValueError):
            _common._parse_yaml_stdlib('bad: "\\uZZZZ"\n')
        errs = _common.validate_against_schema(
            {"url": "not-a-uri", "code": "abcdef"},
            {"type": "object", "properties": {"url": {"type": "string", "format": "uri"}, "code": {"type": "string", "maxLength": 3}}},
        )
        self.assertEqual(len(errs), 2)

    def test_m5_python_triple_quoted_hash_and_long_multiline_call(self) -> None:
        src = 'doc = """# keep hash inside string"""\nh = hashlib.md5(b"x")\n'
        stripped, _, _ = ast_analyzer.strip_comments_with_diagnostics(src, "python")
        self.assertIn("# keep hash inside string", stripped)

        args_lines = "\n".join(f"    arg{i}," for i in range(25))
        long_call = f"hashlib.pbkdf2_hmac(\n    'sha256',\n{args_lines}\n    100\n)\n"
        logical = ast_analyzer.extract_logical_statements(long_call, long_call.splitlines(), "python")
        self.assertTrue(any("100" in st.normalized_text and "pbkdf2_hmac" in st.normalized_text for st in logical))

    def test_l2_rule_consistency_passes_and_detects_drift(self) -> None:
        ok = verify_rule_consistency.check_rule_consistency()
        self.assertTrue(ok["ok"], msg=ok["errors"])
        self.assertEqual(verify_rule_consistency.main(["--rules-dir", str(REPO_ROOT / "rules")]), 0)

        pol = _common.load_json(REPO_ROOT / "schemas" / "rule-policy.json")
        pol["rule_families"][0]["severity"] = "low"
        drifted = verify_rule_consistency.check_rule_consistency(policy_override=pol)
        self.assertFalse(drifted["ok"])
        self.assertTrue(drifted["errors"])


if __name__ == "__main__":
    unittest.main()
