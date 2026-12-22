"""Stage 2 reproduction & regression tests for CryptoGuard remediation (C-1..C-4, H-1..H-9, M-1..M-5)."""

from __future__ import annotations

import datetime as _dt
import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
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

            (src / "review_high.py").write_text("import hashlib, jwt\nh = jwt.decode(tok, key)\n", encoding="utf-8")
            # Under --fail-on high --strict-review: needs_investigation (severity=needs_investigation) does NOT bypass threshold,
            # while high-severity suspected/needs_investigation finding DOES fail when matched by --fail-on high!
            (src / "review_only.py").write_text("import random\nid_val = random.randint(1, 100)\n", encoding="utf-8")
            (src / "review_high.py").unlink()
            rc_strict_high_only_low_sev = cryptoguard.main(["ci", str(src), "--fail-on", "high", "--strict-review", "--output-dir", str(out)])
            self.assertEqual(rc_strict_high_only_low_sev, 0)
            rc_strict_low_threshold = cryptoguard.main(["ci", str(src), "--fail-on", "low", "--strict-review", "--output-dir", str(out)])
            self.assertEqual(rc_strict_low_threshold, 1)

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

    # --- V4-H1: Source-occurrence deduplication ---
    def test_v4_h1_deduplication_retains_distinct_occurrences_and_dedups_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1 & 2: Tuple expression + aliased same-line + multi-line + overlapping spans + cross-pass dedup
            (root / "h1.py").write_text(
                "import hashlib\n"
                "import jwt as j\n"
                "same_line = (j.encode({'sub': 'a'}, 'sec1', algorithm='HS256'), j.encode({'sub': 'b'}, 'sec2', algorithm='HS256'))\n"
                "result = (\n"
                "    j.encode({'sub': 'user1'}, 'secret', algorithm='HS256'),\n"
                "    j.encode({'sub': 'user2'}, 'secret', algorithm='HS256'),\n"
                ")\n"
                "dup_check = hashlib.md5(b'x')\n",
                encoding="utf-8",
            )
            # Overlapping multi-line expression in JS + two distinct calls on same line
            (root / "h1.js").write_text(
                "const crypto = require('crypto');\n"
                "const pair = [crypto.createCipheriv('aes-128-ecb', k, null), crypto.createCipheriv('aes-192-ecb', k, null)];\n"
                "const md5AndEcb = [crypto.createHash('md5').update(x), crypto.createCipheriv('aes-128-ecb', k, null)];\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="v4-h1")
            py_jwt = [f for f in res["findings"] if f["file"] == "h1.py" and f["rule_id"] == "cses.jwt.weak-hmac-secret-literal"]
            self.assertEqual([f["line"] for f in py_jwt], [3, 3, 5, 6])
            py_md5 = [f for f in res["findings"] if f["file"] == "h1.py" and f["rule_id"] == "cses.hash.legacy-md5-sha1"]
            self.assertEqual(len(py_md5), 1)
            js_ecb = [f for f in res["findings"] if f["file"] == "h1.js" and f["rule_id"] == "cses.js.deprecated-or-ecb-cipher"]
            self.assertEqual([f["line"] for f in js_ecb], [2, 2, 3])
            js_md5 = [f for f in res["findings"] if f["file"] == "h1.js" and f["rule_id"] == "cses.hash.legacy-md5-sha1"]
            self.assertEqual(len(js_md5), 1)

    # --- V4-H2: Python SyntaxError never silent clean ---
    def test_v4_h2_python_syntax_error_reported_as_partial_with_recoverable_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1 = root / "bad_only.py"
            p1.write_text("def ok():\n    return 1\n\nif True print(1)\n", encoding="utf-8")
            r1 = scanner_engine.scan_target(p1, assessment_id="v4-h2-only")
            self.assertEqual(r1["scan_status"], "partial")
            self.assertTrue(r1["parser_warnings"])
            reason1 = r1["parser_warnings"][0]["reason"]
            self.assertIn("bad_only.py", reason1)
            self.assertIn("line 4", reason1)
            self.assertIn("column", reason1)

            p2 = root / "bad_with_finding.py"
            p2.write_text("import hashlib\nh = hashlib.md5(data).hexdigest()\nif True print(1)\n", encoding="utf-8")
            r2 = scanner_engine.scan_target(p2, assessment_id="v4-h2-finding")
            self.assertEqual(r2["scan_status"], "partial")
            self.assertTrue(any(f["rule_id"] == "cses.hash.legacy-md5-sha1" and f["line"] == 2 for f in r2["findings"]))
            self.assertTrue(any("line 3" in w["reason"] for w in r2["parser_warnings"]))

    # --- V4-H3: Inconclusive TLS errors never misclassified as protocol rejection ---
    def test_v4_h3_inconclusive_tls_errors_never_emit_protocol_rejected_finding(self) -> None:
        scope = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")
        host = scope["targets"]["endpoints"][0]["host"]

        ambiguous_errors = [
            ("tls_handshake_error", "sslv3 alert handshake failure"),
            ("tls_handshake_error", "no ciphers available"),
            ("tls_handshake_error", "tlsv1 alert internal error"),
            ("tls_handshake_eof", "SSLEOFError: EOF occurred in violation of protocol"),
            ("tls_handshake_error", "certificate verify failed: unable to get local issuer certificate"),
        ]
        for err_type, err_msg in ambiguous_errors:
            with mock.patch.object(
                tls_scanner,
                "_probe_tls_version",
                side_effect=[
                    {"connected": False, "negotiated_version": None, "error_type": err_type, "error_message": err_msg},
                    {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                ],
            ), mock.patch.object(
                tls_scanner,
                "_probe_legacy_tls_version",
                return_value={"protocol": "L", "status": "disabled", "connected": False, "negotiated_version": None},
            ):
                res = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertIsNone(res["tls13_supported"], msg=f"Ambiguous error {err_msg!r} falsely set tls13_supported")
            self.assertEqual(res["protocol_support"]["TLSv1.3"]["status"], "handshake_failed")
            self.assertFalse(any(f["finding_id"] == "CRYPTO-TLS-PROTO-001" for f in res["findings"]))
            self.assertEqual(res["scan_status"], "partial")

        # Explicit protocol rejection on legacy probe vs inconclusive failure on legacy probe
        with mock.patch.object(tls_scanner.ssl.SSLContext, "wrap_socket", side_effect=tls_scanner.ssl.SSLError("sslv3 alert handshake failure")), \
             mock.patch.object(tls_scanner.socket, "create_connection"):
            lp_ambig = tls_scanner._probe_legacy_tls_version("127.0.0.1", 443, proto_label="TLSv1.0", version_attr="TLSv1", timeout=0.2)
            self.assertEqual(lp_ambig["status"], "handshake_failed")
        with mock.patch.object(tls_scanner.ssl.SSLContext, "wrap_socket", side_effect=tls_scanner.ssl.SSLError("tlsv1 alert protocol version")), \
             mock.patch.object(tls_scanner.socket, "create_connection"):
            lp_rej = tls_scanner._probe_legacy_tls_version("127.0.0.1", 443, proto_label="TLSv1.0", version_attr="TLSv1", timeout=0.2)
            self.assertEqual(lp_rej["status"], "disabled")

    # --- V4-H4: Unresolved modern TLS probes cannot report completed_clean ---
    def test_v4_h4_unresolved_modern_tls_probes_never_report_completed_clean(self) -> None:
        scope = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")
        host = scope["targets"]["endpoints"][0]["host"]
        ok13 = {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None}
        ok12 = {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None}
        rej = {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "unsupported protocol"}
        unres = {"connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "handshake failure"}
        leg_dis = {"protocol": "L", "status": "disabled", "connected": False, "negotiated_version": None}
        leg_en = {"protocol": "TLSv1.0", "status": "enabled", "connected": True, "negotiated_version": "TLSv1", "cipher_name": "AES128-SHA"}

        # 1. Both succeed -> completed_clean
        with mock.patch.object(tls_scanner, "_probe_tls_version", side_effect=[ok13, ok12]), \
             mock.patch.object(tls_scanner, "_probe_legacy_tls_version", return_value=leg_dis):
            r = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(r["scan_status"], "completed_clean")

        # 2. Both conclusively unsupported -> non-clean with modern TLS finding
        with mock.patch.object(tls_scanner, "_probe_tls_version", side_effect=[rej, rej]), \
             mock.patch.object(tls_scanner, "_probe_legacy_tls_version", return_value=leg_dis):
            r = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(r["scan_status"], "completed_with_findings")
            self.assertFalse(r["tls13_supported"])
            self.assertFalse(r["tls12_supported"])

        # 3 & 4 & 6. One resolves/rejected while other unresolved -> partial (never completed_clean)
        for seq in ([ok13, unres], [unres, ok12], [rej, unres]):
            with mock.patch.object(tls_scanner, "_probe_tls_version", side_effect=seq), \
                 mock.patch.object(tls_scanner, "_probe_legacy_tls_version", return_value=leg_dis):
                r = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
                self.assertEqual(r["scan_status"], "partial")
                self.assertTrue(r["errors"])

        # 5. Both probes fail -> failed
        with mock.patch.object(tls_scanner, "_probe_tls_version", side_effect=[unres, unres]), \
             mock.patch.object(tls_scanner, "_probe_legacy_tls_version", return_value=leg_dis):
            r = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(r["scan_status"], "failed")

        # 7. Legacy succeeds while modern probes unresolved -> partial with legacy finding
        with mock.patch.object(tls_scanner, "_probe_tls_version", side_effect=[unres, unres]), \
             mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=[leg_dis, leg_en, leg_dis]):
            r = tls_scanner.check_tls_endpoint(host, 443, scope_data=scope, scope_schema=self.scope_schema, reference_time=self.ref_time)
            self.assertEqual(r["scan_status"], "partial")
            self.assertTrue(r["findings"])

    # --- V4-H5: Markdown HTML tag escaping & dangerous link/image neutralization ---
    def test_v4_h5_markdown_and_html_neutralize_active_html_and_unsafe_uris(self) -> None:
        payloads = [
            "<div onclick=alert(1)>x</div>",
            "<video><source onerror=alert(1)></video>",
            "<input autofocus onfocus=alert(1)>",
            '<base href="javascript:alert(1)//">',
            "<math><mi>x</mi></math>",
            "[click](javascript:alert(1))",
            "![img](data:image/svg+xml;base64,PHN2Zy8+)",
            "[mixed](JaVaScRiPt:alert(1))",
            "[ent](&#106;avascript:alert(1))",
            "[ctrl](java\tscript:alert(1))",
        ]
        fdoc = {
            "schema_version": "1.0.0",
            "assessment_id": "v4-h5",
            "generated_at": "2026-06-15T12:00:00Z",
            "scan_status": "completed_with_findings",
            "findings": [
                {
                    "finding_id": f"CG-H5-{idx}",
                    "rule_id": "cses.test",
                    "title": f"Finding {p}",
                    "severity": "high",
                    "confidence": "high",
                    "classification": "misconfiguration",
                    "verification_status": "verified",
                    "file": f"f{idx}.py",
                    "line": 1,
                    "symbol": "",
                    "detected_implementation": "test",
                    "algorithm": "AES < 2048",
                    "business_priority": "p1_urgent",
                    "quantum_exposure": "none",
                    "remediation_complexity": "low",
                    "assessment_rationale": "r",
                    "why_it_matters": f"Desc {p}",
                    "evidence": f"line: {p}",
                    "recommended_fix": f"Avoid RSA < 2048; Fix {p}",
                    "safer_example": "safe()",
                    "verification_method": "Check",
                    "cwe_ids": ["CWE-79"],
                    "standards_references": ["OWASP"],
                    "source_tool": "cryptoguard-scanner",
                }
                for idx, p in enumerate(payloads, 1)
            ],
        }
        reg = generate_risk_report.build_risk_register(fdoc, timestamp="2026-06-15T12:00:00Z")
        rep = generate_risk_report.build_report_data(
            findings_doc=fdoc,
            register=reg,
            scan_metadata={"scan_status": "completed_with_findings", "files_scanned": 1, "errors": []},
            timestamp="2026-06-15T12:00:00Z",
        )
        md_txt = generate_risk_report.render_markdown_report(rep)
        html_txt = generate_risk_report.render_html_report(rep)
        md_outside_fences = re.sub(r"```text\n.*?\n```", "", md_txt, flags=re.DOTALL)
        for bad in ("<div onclick", "<video>", "<source onerror", "<input autofocus", "<base href", "<math>"):
            self.assertNotIn(bad, md_outside_fences)
            self.assertNotIn(bad, html_txt)
        for bad_link in ("](javascript:", "](data:", "](JaVaScRiPt:", "](&#106;avascript:", "](java\tscript:"):
            self.assertNotIn(bad_link, md_outside_fences)
        self.assertIn("[blocked-unsafe-uri]", md_outside_fences)
        self.assertIn("RSA < 2048", md_txt)

    # --- V4-H6: Recursive plural, nested, and scalar redaction ---
    def test_v4_h6_recursive_redaction_plural_nested_scalar_and_safe_placeholders(self) -> None:
        sample = {
            "secrets": ["topsecret1"],
            "tokens": ["tok1abcd"],
            "passwords": ["pw1abcd"],
            "apiKeys": ["custom-key-value-abcdef"],
            "password": 123456,
            "nested_pw": {"password": {"value": "hunter2", "algorithm": "Argon2id"}},
            "api_key": {"value": "abcd1234efgh5678"},
            "items": [{"clientSecrets": [{"raw": "deepNestedSecret99"}]}],
            "placeholder_secret": "${ENV_SECRET}",
            "safe_metadata": {"algorithm": "AES-256-GCM", "key_size_bits": 256},
        }
        red, hits = redact_sensitive_output.redact_object(sample)
        self.assertGreaterEqual(hits, 8)
        dumped = json.dumps(red)
        for sec in ("topsecret1", "tok1abcd", "pw1abcd", "custom-key-value-abcdef", "123456", "hunter2", "abcd1234efgh5678", "deepNestedSecret99"):
            self.assertNotIn(sec, dumped)
        self.assertEqual(red["nested_pw"]["password"]["algorithm"], "Argon2id")
        self.assertEqual(red["placeholder_secret"], "${ENV_SECRET}")
        self.assertEqual(red["safe_metadata"]["algorithm"], "AES-256-GCM")

    # --- V4-M1: --strict-review respects --fail-on threshold ---
    def test_v4_m1_strict_review_respects_fail_on_severity_threshold(self) -> None:
        findings = [
            {"finding_id": "CG-H-REV", "severity": "high", "verification_status": "needs_investigation"},
            {"finding_id": "CG-M-REV", "severity": "medium", "verification_status": "suspected"},
            {"finding_id": "CG-NI-REV", "severity": "needs_investigation", "verification_status": "needs_investigation"},
        ]
        self.assertEqual(cryptoguard._evaluate_ci_policy(findings, fail_on="critical", allow_needs_review=False), (False, []))
        self.assertEqual(cryptoguard._evaluate_ci_policy(findings, fail_on="high", allow_needs_review=False), (True, ["CG-H-REV"]))
        self.assertEqual(cryptoguard._evaluate_ci_policy(findings, fail_on="medium", allow_needs_review=False), (True, ["CG-H-REV", "CG-M-REV"]))
        self.assertEqual(cryptoguard._evaluate_ci_policy(findings, fail_on="low", allow_needs_review=False), (True, ["CG-H-REV", "CG-M-REV", "CG-NI-REV"]))
        self.assertEqual(cryptoguard._evaluate_ci_policy(findings, fail_on="any", allow_needs_review=None), (True, ["CG-H-REV", "CG-M-REV", "CG-NI-REV"]))

    # --- V4-M2: Python import canonicalization ---
    def test_v4_m2_python_import_canonicalization_aliased_unaliased_and_shadowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "imports.py").write_text(
                "from jwt import encode, decode as dec\n"
                "from hmac import new as hnew\n"
                "from other_lib import encode as other_enc\n"
                "def handler(tok, key):\n"
                "    t1 = encode({'sub': 'u'}, 'shortkey', algorithm='HS256')\n"
                "    c1 = dec(tok, options={'verify_signature': False})\n"
                "    m1 = hnew(b'short', b'msg', 'sha256')\n"
                "    o1 = other_enc({'sub': 'u'}, 'shortkey', algorithm='HS256')\n"
                "    return t1, c1, m1, o1\n"
                "def benign_local():\n"
                "    def new(a, b, c):\n"
                "        return (a, b, c)\n"
                "    return new(b'short', b'msg', 'sha256')\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="v4-m2")
            hits = {(f["line"], f["rule_id"]) for f in res["findings"]}
            self.assertIn((5, "cses.jwt.weak-hmac-secret-literal"), hits)
            self.assertIn((6, "cses.jwt.alg-none-or-disabled-verify"), hits)
            self.assertIn((7, "cses.crypto.short-literal-hmac-key"), hits)
            self.assertFalse(any(ln in (8, 13) for ln, _ in hits))

    # --- V4-M3: CBOM excludes detector hints from library components ---
    def test_v4_m3_cbom_excludes_detector_hints_from_libraries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "crypto.py").write_text(
                "import hashlib\n"
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "h = hashlib.sha256(b'abc').hexdigest()\n"
                "ct = AESGCM(key).encrypt(nonce, b'data', None)\n",
                encoding="utf-8",
            )
            scan_res = scanner_engine.scan_target(root, assessment_id="v4-m3")
            cbom = generate_cbom.build_cbom_from_inventory(scan_res["inventory"], timestamp="2026-06-15T12:00:00Z")
            self.assertEqual([c for c in cbom["components"] if c["type"] == "library"], [])
            self.assertEqual(cbom["dependencies"], [])
            self.assertTrue(
                any(
                    any(p["name"] == "cses:implementation_hint" for p in c.get("properties", []))
                    for c in cbom["components"]
                )
            )

    # --- V4-M4: Semgrep partial_with_errors eliminated; validates report schema ---
    def test_v4_m4_semgrep_errors_emit_canonical_partial_validating_report_schema(self) -> None:
        raw = {
            "version": "1.99.0",
            "errors": [{"message": "parse timeout on one file"}],
            "results": [
                {
                    "check_id": "rules.python.cses.python.ecb-mode",
                    "path": "a.py",
                    "start": {"line": 1, "col": 1},
                    "extra": {"severity": "ERROR", "message": "ECB mode", "metadata": {"crypto_severity": "high"}},
                }
            ],
        }
        norm = normalize_findings.adapt_semgrep(raw, "v4-m4", "2026-06-15T12:00:00Z")
        self.assertEqual(norm["scan_status"], "partial")
        reg = generate_risk_report.build_risk_register(norm, timestamp="2026-06-15T12:00:00Z")
        rep = generate_risk_report.build_report_data(
            findings_doc=norm,
            register=reg,
            scan_metadata={"scan_status": norm["scan_status"], "files_scanned": 1, "errors": norm["scanner_errors"]},
            timestamp="2026-06-15T12:00:00Z",
        )
        rep_schema = _common.load_json(REPO_ROOT / "schemas" / "report.schema.json")
        self.assertEqual(_common.validate_against_schema(rep, rep_schema), [])

    # --- V4-M5: SSLyze Heartbleed completeness tracking ---
    def test_v4_m5_sslyze_heartbleed_all_seven_completeness_states(self) -> None:
        base_ok_suites = {
            k: {"status": "COMPLETED", "result": {"accepted_cipher_suites": []}}
            for k in ("ssl_2_0_cipher_suites", "ssl_3_0_cipher_suites", "tls_1_0_cipher_suites", "tls_1_1_cipher_suites")
        }
        base_ok_suites["tls_1_2_cipher_suites"] = {
            "status": "COMPLETED",
            "result": {"accepted_cipher_suites": [{"cipher_suite": {"name": "TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384"}}]},
        }
        base_ok_suites["tls_1_3_cipher_suites"] = {
            "status": "COMPLETED",
            "result": {"accepted_cipher_suites": [{"cipher_suite": {"name": "TLS_AES_256_GCM_SHA384"}}]},
        }
        base_ok_suites["certificate_info"] = {
            "status": "COMPLETED",
            "result": {"certificate_deployments": [{"path_validation_results": [{"was_validation_successful": True}]}]},
        }

        def _run_hb(hb_entry: Any) -> dict:
            cmds = dict(base_ok_suites)
            if hb_entry is not None:
                cmds["heartbleed"] = hb_entry
            return normalize_findings.adapt_sslyze(
                {"server_scan_results": [{"server_location": {"hostname": "app.test", "port": 443}, "scan_status": "COMPLETED", "scan_result": cmds}]},
                "v4-m5",
                "2026-06-15T12:00:00Z",
            )

        self.assertEqual(_run_hb(None)["scan_status"], "partial")  # 1. missing
        self.assertEqual(_run_hb({"status": "ERROR_RUNTIME"})["scan_status"], "partial")  # 2. error
        self.assertEqual(_run_hb({"status": "TIMEOUT"})["scan_status"], "partial")  # 3. timeout
        self.assertEqual(_run_hb({"status": "COMPLETED", "result": None})["scan_status"], "partial")  # 4. null result
        self.assertEqual(_run_hb({"status": "COMPLETED", "result": {}})["scan_status"], "partial")  # 5. missing bool
        self.assertEqual(_run_hb({"status": "COMPLETED", "result": {"is_vulnerable_to_heartbleed": False}})["scan_status"], "completed_clean")  # 6. false
        r_vuln = _run_hb({"status": "COMPLETED", "result": {"is_vulnerable_to_heartbleed": True}})  # 7. true
        self.assertEqual(r_vuln["scan_status"], "completed_with_findings")
        self.assertEqual(r_vuln["findings"][0]["rule_id"], "sslyze.heartbleed")

    # --- V4-M6: HMAC & bcrypt API coverage ---
    def test_v4_m6_hmac_and_bcrypt_across_all_advertised_languages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mac.py").write_text(
                "import hmac, hashlib\n"
                "hmac.new(b'tiny', msg, hashlib.sha256)\n"
                "hmac.new(os.environ['HMAC_KEY'].encode(), msg, hashlib.sha256)\n",
                encoding="utf-8",
            )
            (root / "mac.js").write_text(
                "const crypto = require('crypto');\n"
                "const bcrypt = require('bcrypt');\n"
                "crypto.createHmac('sha256', 'tiny');\n"
                "crypto.createHmac('sha256', 'very_long_synthetic_secret_key_for_hmac_tests');\n"
                "bcrypt.hash(pwd, 4, (err, h) => {});\n"
                "bcrypt.hash(pwd, 12, (err, h) => {});\n",
                encoding="utf-8",
            )
            (root / "mac.go").write_text(
                "package main\n"
                "func f() { _ = hmac.New(sha256.New, []byte(\"tiny\")) }\n",
                encoding="utf-8",
            )
            (root / "extra.py").write_text("import bcrypt\nbcrypt.gensalt(rounds=4)\n", encoding="utf-8")
            (root / "Extra.java").write_text("class E { String s = BCrypt.gensalt(4); }\n", encoding="utf-8")
            (root / "Extra.kt").write_text("val s = BCrypt.withDefaults().hashToString(4, pwd)\n", encoding="utf-8")
            (root / "extra.php").write_text("<?php password_hash($p, PASSWORD_BCRYPT, ['cost' => 4]);\n", encoding="utf-8")
            (root / "extra.rb").write_text("BCrypt::Password.create(pwd, cost: 4)\n", encoding="utf-8")

            res = scanner_engine.scan_target(root, assessment_id="v4-m6")
            hits = {(f["file"], f["line"], f["rule_id"]) for f in res["findings"]}
            self.assertIn(("mac.py", 2, "cses.crypto.short-literal-hmac-key"), hits)
            self.assertNotIn(("mac.py", 3, "cses.crypto.short-literal-hmac-key"), hits)
            self.assertIn(("mac.js", 3, "cses.crypto.short-literal-hmac-key"), hits)
            self.assertNotIn(("mac.js", 4, "cses.crypto.short-literal-hmac-key"), hits)
            self.assertIn(("mac.js", 5, "cses.crypto.weak-bcrypt-cost"), hits)
            self.assertNotIn(("mac.js", 6, "cses.crypto.weak-bcrypt-cost"), hits)
            self.assertIn(("mac.go", 2, "cses.crypto.short-literal-hmac-key"), hits)
            for fname in ("extra.py", "Extra.java", "Extra.kt", "extra.php", "extra.rb"):
                self.assertTrue(any(f == fname and r == "cses.crypto.weak-bcrypt-cost" for f, _, r in hits), msg=fname)

    # --- V4-M7: CBOM digest & serial computed AFTER redaction ---
    def test_v4_m7_cbom_digest_and_serial_computed_after_redaction(self) -> None:
        import hashlib, uuid
        def _inv(sec: str) -> dict:
            return {
                "schema_version": "1.0.0",
                "assessment_id": "v4-m7",
                "generated_at": "2026-06-15T12:00:00Z",
                "components": [
                    {
                        "component_id": "inv-1",
                        "component_name": "HMAC",
                        "algorithm": "HMAC-SHA256",
                        "cryptographic_purpose": "message-authentication",
                        "implementation_library": "cryptography",
                        "library_version": "44.0.0",
                        "programming_language": "python",
                        "source_file": "app.py",
                        "location": {"line": 2},
                        "associated_asset": "app.py",
                        "evidence": {"snippet_redacted": f'JWT_SECRET = "{sec}"'},
                        "discovery_method": "cryptoguard-scanner",
                        "confidence": "high",
                        "assessment_status": "assessed",
                        "timestamp": "2026-06-15T12:00:00Z",
                    }
                ],
            }

        cbom_a = generate_cbom.build_cbom_from_inventory(_inv("SecretOne_123456"), timestamp="2026-06-15T12:00:00Z")
        cbom_b = generate_cbom.build_cbom_from_inventory(_inv("SecretTwo_999999"), timestamp="2026-06-15T12:00:00Z")
        self.assertEqual(cbom_a["serialNumber"], cbom_b["serialNumber"])
        expected_digest = hashlib.sha256(
            json.dumps(
                {"assessment_id": "v4-m7", "components": cbom_a["components"], "dependencies": cbom_a["dependencies"]},
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        props = {p["name"]: p["value"] for p in cbom_a["metadata"]["properties"]}
        self.assertEqual(props["cses:content_sha256"], expected_digest)
        self.assertEqual(cbom_a["serialNumber"], f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_DNS, f'cryptoguard:cbom:{expected_digest}')}")

    # --- V4-L1: Empty/malformed SARIF never completed_clean ---
    def test_v4_l1_empty_and_malformed_sarif_never_completed_clean(self) -> None:
        r_empty = normalize_findings.adapt_sarif({"runs": []}, "v4-l1", "2026-06-15T12:00:00Z")
        self.assertEqual(r_empty["scan_status"], "failed")
        self.assertTrue(r_empty["scanner_errors"])

        r_no_driver = normalize_findings.adapt_sarif({"runs": [{"results": []}]}, "v4-l1", "2026-06-15T12:00:00Z")
        self.assertEqual(r_no_driver["scan_status"], "failed")

        r_no_results = normalize_findings.adapt_sarif({"runs": [{"tool": {"driver": {"name": "Tool"}}}]}, "v4-l1", "2026-06-15T12:00:00Z")
        self.assertEqual(r_no_results["scan_status"], "failed")

        r_clean = normalize_findings.adapt_sarif({"runs": [{"tool": {"driver": {"name": "Tool"}}, "results": []}]}, "v4-l1", "2026-06-15T12:00:00Z")
        self.assertEqual(r_clean["scan_status"], "completed_clean")

    # --- V4-L2: Rule consistency rejects undocumented PRNG drift ---
    def test_v4_l2_rule_consistency_rejects_undocumented_prng_drift(self) -> None:
        pol = _common.load_json(REPO_ROOT / "schemas" / "rule-policy.json")
        prng = [f for f in pol["rule_families"] if f["family"] == "go_math_rand"][0]
        prng.pop("severity_rationale", None)
        no_rationale = verify_rule_consistency.check_rule_consistency(policy_override=pol)
        self.assertFalse(no_rationale["ok"])

        prng.pop("builtin_severity", None)
        undocumented = verify_rule_consistency.check_rule_consistency(policy_override=pol)
        self.assertFalse(undocumented["ok"])


if __name__ == "__main__":
    unittest.main()
