"""Comprehensive regression tests for Phase 2 (M1-M13), Phase 3 (L1-L6), and Phase 4 improvements."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import cryptoguard  # noqa: E402
import generate_cbom  # noqa: E402
import generate_risk_report  # noqa: E402
import normalize_findings  # noqa: E402
import scanner_engine  # noqa: E402
import tls_scanner  # noqa: E402
import validate_scope  # noqa: E402


class TestPhase2And3Regressions(unittest.TestCase):
    def setUp(self) -> None:
        self.finding_schema = _common.load_json(REPO_ROOT / "schemas" / "finding.schema.json")
        self.scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")

    def test_m3_json_config_secret_detected_and_skips_tracked(self) -> None:
        secret_val = "JsonCfgPassword_7391"
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "config.json").write_text(
                json.dumps({"app": "demo", "dbPassword": secret_val, "mode": "ML-KEM-768"}),
                encoding="utf-8",
            )
            (proj / "package.json").write_text('{"name": "demo", "version": "1.0.0"}', encoding="utf-8")
            (proj / "package-lock.json").write_text('{"lockfileVersion": 3}', encoding="utf-8")
            (proj / "notes.xyz").write_text("unsupported extension", encoding="utf-8")

            res = scanner_engine.scan_target(proj, assessment_id="m3-test")
            rule_ids = [f["rule_id"] for f in res["findings"]]
            self.assertIn("cses.secret.json-hardcoded-credential", rule_ids)
            self.assertNotIn(secret_val, json.dumps(res))
            self.assertGreaterEqual(res["files_scanned"], 2)
            self.assertEqual(res["skipped_files_breakdown"]["lockfiles"], 1)
            self.assertEqual(res["skipped_files_breakdown"]["unsupported_extensions"], 1)
            self.assertTrue(any("package-lock.json" in u for u in res["unsupported_files"]))
            self.assertTrue(any("notes.xyz" in u for u in res["unsupported_files"]))

    def test_m4_nested_installed_skill_directory_is_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            (app / "main.py").write_text(
                "import secrets\nfrom cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "def ok(k, d):\n    return AESGCM(k).encrypt(secrets.token_bytes(12), d, None)\n",
                encoding="utf-8",
            )
            # Simulate CryptoGuard skill installed inside `.claude/skills/CryptoGuard`
            installed = app / ".claude" / "skills" / "CryptoGuard"
            (installed / "scripts").mkdir(parents=True)
            (installed / "examples").mkdir(parents=True)
            (installed / "SKILL.md").write_text("---\nname: cryptographic-security-engineering\ndescription: x\n---\n", encoding="utf-8")
            (installed / "scripts" / "cryptoguard.py").write_text("# cli marker\n", encoding="utf-8")
            (installed / "examples" / "bad.py").write_text(
                "from Crypto.Cipher import AES\nAES.new(b'SYNTHETIC_KEY_32_BYTES_00000000', AES.MODE_ECB)\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(app, assessment_id="m4-test")
            self.assertEqual(res["scan_status"], "completed_clean")
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(res["findings"], [])
            self.assertEqual(res["skipped_files_breakdown"]["excluded_skill_dirs"], 3)
            self.assertIn(".claude/skills/CryptoGuard", res["excluded_skill_dirs"])

    def test_m5_multiline_java_js_and_python_calls_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "MultiEcb.java").write_text(
                "import javax.crypto.Cipher;\n"
                "public class MultiEcb {\n"
                "    public Cipher build() throws Exception {\n"
                "        return Cipher.getInstance(\n"
                '            "AES/ECB/PKCS5Padding"\n'
                "        );\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (proj / "multi_rsa.py").write_text(
                "from cryptography.hazmat.primitives.asymmetric import rsa\n"
                "k = rsa.generate_private_key(\n"
                "    public_exponent=65537,\n"
                "    key_size=1024,\n"
                ")\n",
                encoding="utf-8",
            )
            (proj / "multi_jwt.js").write_text(
                "const jwt = require('jsonwebtoken');\n"
                "jwt.verify(\n"
                "  tok,\n"
                "  pub,\n"
                "  { algorithms: ['none'] }\n"
                ");\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(proj, assessment_id="m5-test")
            by_file_rule = {(f["file"], f["rule_id"]): f for f in res["findings"]}
            self.assertIn(("MultiEcb.java", "cses.java.aes-ecb-mode"), by_file_rule)
            self.assertEqual(by_file_rule[("MultiEcb.java", "cses.java.aes-ecb-mode")]["line"], 4)
            self.assertIn(("multi_rsa.py", "cses.crypto.short-rsa-key"), by_file_rule)
            self.assertIn(("multi_jwt.js", "cses.jwt.alg-none-or-disabled-verify"), by_file_rule)

    def test_m6_safe_apache_nginx_and_comments_have_zero_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "tls_safe.conf"
            conf.write_text(
                "# ssl_protocols SSLv3 TLSv1.0 TLSv1.1;\n"
                "# ssl_ciphers RC4:3DES;\n"
                "SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1\n"
                "SSLCipherSuite ECDHE-ECDSA-AES256-GCM-SHA384:HIGH:!aNULL:!MD5:!RC4:!3DES\n"
                "ssl_protocols TLSv1.2 TLSv1.3;\n"
                "ssl_ciphers ECDHE-RSA-AES256-GCM-SHA384:!RC4:!3DES:!NULL;\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(conf, assessment_id="m6-test")
            self.assertEqual(res["findings"], [])
            self.assertEqual(res["scan_status"], "completed_clean")

    def test_m7_semgrep_normalization_reconstructs_real_source_replacing_requires_login(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "repo"
            proj.mkdir()
            (proj / "app.py").write_text(
                "import requests\n"
                "def call():\n"
                "    return requests.get('https://internal.example.test', verify=False)\n",
                encoding="utf-8",
            )
            raw_semgrep = {
                "version": "1.95.0",
                "errors": [],
                "results": [
                    {
                        "check_id": "cses.python.tls-verify-disabled",
                        "path": "app.py",
                        "start": {"line": 3, "col": 12},
                        "end": {"line": 3, "col": 70},
                        "extra": {
                            "severity": "ERROR",
                            "message": "TLS verify disabled",
                            "lines": "requires login",
                            "metadata": {"algorithm": "TLS", "crypto_severity": "critical", "confidence": "HIGH"},
                        },
                    }
                ],
            }
            norm = normalize_findings.normalize_findings_data(
                raw_semgrep, "semgrep", self.finding_schema, source_root=proj
            )
            ev = norm["findings"][0]["evidence"]
            self.assertNotIn("requires login", ev.lower())
            self.assertIn("verify=False", ev)

            # When file does not exist and Semgrep gave 'requires login', never present placeholder as evidence
            norm_missing = normalize_findings.normalize_findings_data(
                raw_semgrep, "semgrep", self.finding_schema, source_root=Path(tmp) / "missing_root"
            )
            ev_missing = norm_missing["findings"][0]["evidence"]
            self.assertIn("source snippet unavailable", ev_missing)
            self.assertEqual(norm_missing["findings"][0]["verification_status"], "needs_investigation")

    def test_m8_format_mismatch_and_semgrep_errors_fail_cleanly(self) -> None:
        sarif_raw = _common.load_json(REPO_ROOT / "examples" / "sample-findings" / "sarif-sample.sarif")
        with self.assertRaises(ValueError) as ctx:
            normalize_findings.normalize_findings_data(sarif_raw, "semgrep", self.finding_schema)
        self.assertIn("SARIF", str(ctx.exception))

        semgrep_err_raw = {
            "version": "1.95.0",
            "results": [],
            "errors": [{"type": "SemgrepError", "message": "Syntax failure parsing rule config"}],
        }
        norm = normalize_findings.normalize_findings_data(semgrep_err_raw, "semgrep", self.finding_schema)
        self.assertEqual(norm["scan_status"], "failed")
        self.assertTrue(len(norm["scanner_errors"]) >= 1)

        with tempfile.TemporaryDirectory() as tmp:
            in_p = Path(tmp) / "err.json"
            out_p = Path(tmp) / "out.json"
            in_p.write_text(json.dumps(semgrep_err_raw), encoding="utf-8")
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc = normalize_findings.main(["--format", "semgrep", "--input", str(in_p), "--output", str(out_p)])
            self.assertEqual(rc, 2)
            self.assertIn("Syntax failure", err_buf.getvalue())

    def test_m9_sslyze_null_scan_result_handled_without_crash(self) -> None:
        raw_null = {
            "sslyze_version": "6.0.0",
            "server_scan_results": [
                {
                    "server_location": {"hostname": "down.example.test", "port": 443},
                    "scan_status": "ERROR_NO_CONNECTIVITY",
                    "connectivity_status": "ERROR_UNREACHABLE",
                    "connectivity_error_trace": "Connection timed out",
                    "scan_result": None,
                }
            ],
        }
        norm = normalize_findings.normalize_findings_data(raw_null, "sslyze", self.finding_schema)
        self.assertEqual(norm["scan_status"], "failed")
        self.assertEqual(len(norm["findings"]), 1)
        self.assertEqual(norm["findings"][0]["verification_status"], "not_tested")
        self.assertIn("NOT TESTED", norm["untested_checks"][0])

    def test_m10_tls_scanner_reports_explicit_protocol_states_including_tls10_11(self) -> None:
        scope = {
            "schema_version": "1.0.0",
            "assessment_id": "m10-tls",
            "environment": "lab",
            "authorization": {
                "approved": True,
                "authorized_by": "Security Lead",
                "authorization_reference": "M10-001",
                "scan_mode": "active-tls-authorized",
                "allowed_operations": ["tls-handshake-check"],
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_until": "2027-12-31T23:59:59Z",
            },
            "targets": {"repositories": [], "endpoints": [{"host": "127.0.0.1", "port": 8443, "protocol": "tls"}]},
            "constraints": {
                "allow_network_scanning": True,
                "allow_active_remediation": False,
                "require_human_approval": True,
                "external_transmission_allowed": False,
            },
        }
        with mock.patch.object(
            tls_scanner,
            "_probe_tls_version",
            side_effect=[
                {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
            ],
        ), mock.patch.object(
            tls_scanner,
            "_probe_legacy_tls_version",
            side_effect=[
                {"protocol": "SSLv3", "status": "not_testable_here", "connected": False, "negotiated_version": None, "error_type": "not_testable_here", "error_message": "disabled in client"},
                {"protocol": "TLSv1.0", "status": "enabled", "connected": True, "negotiated_version": "TLSv1", "cipher_name": "ECDHE-RSA-AES128-SHA", "error_type": None, "error_message": None},
                {"protocol": "TLSv1.1", "status": "disabled", "connected": False, "negotiated_version": None, "error_type": "tls_handshake_error", "error_message": "alert protocol version"},
            ],
        ):
            res = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=self.scope_schema, timeout=0.5)
        self.assertEqual(res["scan_status"], "partial")
        self.assertIn("SSLv3", res["unresolved_protocols"])
        self.assertTrue(res["tls10_supported"])
        self.assertFalse(res["tls11_supported"])
        self.assertEqual(res["protocol_support"]["SSLv3"]["status"], "not_testable_here")
        self.assertEqual(res["protocol_support"]["TLSv1.0"]["status"], "enabled")
        self.assertEqual(res["protocol_support"]["TLSv1.1"]["status"], "disabled")
        self.assertEqual(res["protocol_support"]["TLSv1.2"]["status"], "enabled")
        self.assertEqual(res["protocol_support"]["TLSv1.3"]["status"], "enabled")
        self.assertTrue(any(f["rule_id"] == "cses.tls.deprecated-protocol-enabled" and f["algorithm"] == "TLSv1.0" for f in res["findings"]))

    def test_m11_reference_time_removed_from_production_clis(self) -> None:
        exp_scope = str(REPO_ROOT / "tests" / "fixtures" / "scope-expired.yaml")
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            with self.assertRaises(SystemExit) as cm1:
                cryptoguard.main([
                    "scan",
                    str(REPO_ROOT / "examples" / "sample-secure-code"),
                    "--scope",
                    exp_scope,
                    "--reference-time",
                    "2024-06-01T00:00:00Z",
                ])
        self.assertNotEqual(cm1.exception.code, 0)
        with redirect_stderr(err_buf):
            with self.assertRaises(SystemExit) as cm2:
                validate_scope.main(["--scope", exp_scope, "--reference-time", "2024-06-01T00:00:00Z"])
        self.assertNotEqual(cm2.exception.code, 0)

        # Without clock override, expired scope fails in real current time
        with redirect_stderr(err_buf):
            rc = validate_scope.main(["--scope", exp_scope])
        self.assertEqual(rc, 1)

    def test_m12_tests_exclusion_does_not_skip_contests_py(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "tests").mkdir()
            (proj / "tests" / "test_ignored.py").write_text("import hashlib\nhashlib.md5(b'a')\n", encoding="utf-8")
            (proj / "contests.py").write_text("import requests\nrequests.get('https://x.test', verify=False)\n", encoding="utf-8")

            res = scanner_engine.scan_target(proj, assessment_id="m12-test", exclusions=["tests/**", "tests/*"])
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(len(res["findings"]), 1)
            self.assertEqual(res["findings"][0]["file"], "contests.py")

    def test_l1_executive_and_engineering_reports_are_distinct(self) -> None:
        res = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-vulnerable-code" / "vulnerable_app.py")
        findings_doc = {"schema_version": "1.0.0", "generated_at": "2026-12-17T12:00:00Z", "assessment_id": "l1-test", "findings": res["findings"]}
        reg = generate_risk_report.build_risk_register(findings_doc, timestamp="2026-12-17T12:00:00Z")
        exec_rep = generate_risk_report.build_report_data(findings_doc=findings_doc, register=reg, inventory=res["inventory"], audience="executive", scan_metadata=res, timestamp="2026-12-17T12:00:00Z")
        eng_rep = generate_risk_report.build_report_data(findings_doc=findings_doc, register=reg, inventory=res["inventory"], audience="engineering", scan_metadata=res, timestamp="2026-12-17T12:00:00Z")

        exec_md = generate_risk_report.render_markdown_report(exec_rep)
        eng_md = generate_risk_report.render_markdown_report(eng_rep)
        exec_html = generate_risk_report.render_html_report(exec_rep)
        eng_html = generate_risk_report.render_html_report(eng_rep)

        self.assertIn("Executive Risk Posture Report", exec_md)
        self.assertNotIn("```text", exec_md)
        self.assertIn("Engineering Security Audit Report", eng_md)
        self.assertIn("```text", eng_md)
        self.assertIn("Skip Reasons Breakdown", eng_md)
        self.assertIn("Overall Posture", exec_html)
        self.assertNotIn("<pre><code>", exec_html)
        self.assertIn("<pre><code>", eng_html)

    def test_l2_cbom_ml_kem_family_and_aes_sha_quantum_levels(self) -> None:
        inv = {
            "schema_version": "1.0.0",
            "generated_at": "2026-12-17T12:00:00Z",
            "assessment_id": "l2-cbom",
            "components": [
                {
                    "component_id": "c1",
                    "component_name": "ML-KEM-768",
                    "algorithm": "ML-KEM-768",
                    "cryptographic_purpose": "key-encapsulation",
                    "implementation_library": "stdlib",
                    "library_version": "1.0",
                    "programming_language": "go",
                    "source_file": "pqc.go",
                    "location": {"line": 10},
                    "configuration": {},
                    "parameters": {"parameter_set": "ML-KEM-768"},
                    "associated_asset": "pqc.go",
                    "evidence": {"snippet_redacted": "mlkem.GenerateKey768()"},
                    "discovery_method": "manual-review",
                    "confidence": "high",
                    "assessment_status": "compliant",
                    "timestamp": "2026-12-17T12:00:00Z",
                },
                {
                    "component_id": "c2",
                    "component_name": "AES-256-GCM",
                    "algorithm": "AES-256-GCM",
                    "cryptographic_purpose": "authenticated-encryption",
                    "implementation_library": "cryptography",
                    "library_version": "43.0",
                    "programming_language": "python",
                    "source_file": "aead.py",
                    "location": {"line": 5},
                    "configuration": {},
                    "parameters": {"key_size_bits": 256, "mode": "gcm"},
                    "associated_asset": "aead.py",
                    "evidence": {"snippet_redacted": "AESGCM(key)"},
                    "discovery_method": "manual-review",
                    "confidence": "high",
                    "assessment_status": "compliant",
                    "timestamp": "2026-12-17T12:00:00Z",
                },
                {
                    "component_id": "c3",
                    "component_name": "SHA-256",
                    "algorithm": "SHA-256",
                    "cryptographic_purpose": "hashing",
                    "implementation_library": "hashlib",
                    "library_version": "stdlib",
                    "programming_language": "python",
                    "source_file": "aead.py",
                    "location": {"line": 8},
                    "configuration": {},
                    "parameters": {},
                    "associated_asset": "aead.py",
                    "evidence": {"snippet_redacted": "hashlib.sha256(x)"},
                    "discovery_method": "manual-review",
                    "confidence": "high",
                    "assessment_status": "compliant",
                    "timestamp": "2026-12-17T12:00:00Z",
                },
            ],
        }
        cbom = generate_cbom.build_cbom_from_inventory(inv, timestamp="2026-12-17T12:00:00Z")
        by_name = {c["name"]: c["cryptoProperties"]["algorithmProperties"] for c in cbom["components"] if c["type"] == "cryptographic-asset"}
        props_by_name = {
            c["name"]: {p["name"]: p["value"] for p in c.get("properties", [])}
            for c in cbom["components"]
            if c["type"] == "cryptographic-asset"
        }
        self.assertNotIn("algorithmFamily", by_name["ML-KEM-768"])
        self.assertEqual(props_by_name["ML-KEM-768"]["cses:algorithm_family"], "ML-KEM")
        self.assertEqual(by_name["ML-KEM-768"]["nistQuantumSecurityLevel"], 3)
        self.assertEqual(props_by_name["AES-256-GCM"]["cses:algorithm_family"], "AES")
        self.assertEqual(by_name["AES-256-GCM"]["nistQuantumSecurityLevel"], 5)
        self.assertEqual(props_by_name["SHA-256"]["cses:algorithm_family"], "SHA-2")
        self.assertEqual(by_name["SHA-256"]["nistQuantumSecurityLevel"], 2)

    def test_l3_example_prefix_approver_name_accepted_exact_placeholders_rejected(self) -> None:
        base_scope = {
            "schema_version": "1.0.0",
            "assessment_id": "l3-test",
            "environment": "staging",
            "authorization": {
                "approved": True,
                "authorized_by": "Example Security Officer",
                "authorization_reference": "CHG-2026-99",
                "scan_mode": "offline-only",
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_until": "2027-12-31T23:59:59Z",
            },
            "targets": {"repositories": ["https://github.com/example/app"], "endpoints": []},
            "constraints": {
                "allow_network_scanning": False,
                "allow_active_remediation": False,
                "require_human_approval": True,
                "external_transmission_allowed": False,
            },
        }
        ok = validate_scope.assess_scope_data(base_scope, self.scope_schema)
        self.assertTrue(ok["approved"], ok["errors"])

        for bad_name in ("example", "Example User", "TBD", "REPLACE_WITH_APPROVER", ""):
            bad = json.loads(json.dumps(base_scope))
            bad["authorization"]["authorized_by"] = bad_name
            res = validate_scope.assess_scope_data(bad, self.scope_schema)
            self.assertFalse(res["approved"])
            self.assertIn(res["status"], ("incomplete", "invalid"))
            if bad_name:
                self.assertEqual(res["status"], "incomplete")

    def test_l5_and_l6_version_sync_and_no_deprecated_semgrep_action(self) -> None:
        self.assertEqual(_common.CRYPTOGUARD_VERSION, "0.7.0")
        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        roadmap = (REPO_ROOT / "ROADMAP.md").read_text(encoding="utf-8")
        self.assertIn("## [0.7.0] - 2026-12-24", changelog)
        self.assertIn("## [0.6.0] - 2026-12-24", changelog)
        self.assertIn("## [0.5.0] - 2026-12-24", changelog)
        self.assertIn("## [0.4.2] - 2026-12-24", changelog)
        self.assertIn("## [0.4.1] - 2026-12-22", changelog)
        self.assertIn("## [0.4.0] - 2026-12-21", changelog)
        self.assertIn("## [0.3.1] - 2026-12-18", changelog)
        self.assertIn("## [0.2.0] - 2026-12-17", changelog)
        self.assertIn("Implemented", roadmap)

        workflow = (REPO_ROOT / ".github" / "workflows" / "optional-security-scan.yml").read_text(encoding="utf-8")
        self.assertNotIn("returntocorp/semgrep-action", workflow)
        self.assertIn("semgrep scan", workflow)


if __name__ == "__main__":
    unittest.main()
