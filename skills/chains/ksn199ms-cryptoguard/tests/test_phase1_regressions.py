"""Phase 1 regression tests reproducing H1-H5 and M2 before/after fixes."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import cryptoguard  # noqa: E402
import generate_risk_report  # noqa: E402
import redact_sensitive_output  # noqa: E402
import scanner_engine  # noqa: E402


class TestPhase1Regressions(unittest.TestCase):
    def test_h1_jsx_files_are_scanned_and_ecb_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            jsx_path = Path(tmp) / "App.jsx"
            jsx_path.write_text(
                "import crypto from 'crypto';\n"
                "export function EncryptBox({ key, buf }) {\n"
                "  return crypto.createCipheriv('aes-128-ecb', key, null).update(buf);\n"
                "}\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(Path(tmp))
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(res["scan_status"], "completed_with_findings")
            self.assertTrue(any("aes-128-ecb" in f["evidence"] for f in res["findings"]))

    def test_h2_projects_inside_build_dist_venv_parent_dirs_are_scanned(self) -> None:
        for parent_name in ("build", "dist", "venv"):
            with tempfile.TemporaryDirectory() as tmp:
                proj = Path(tmp) / parent_name / "my_service"
                proj.mkdir(parents=True)
                (proj / "app.py").write_text(
                    "import requests\nrequests.get('https://example.test', verify=False)\n",
                    encoding="utf-8",
                )
                res = scanner_engine.scan_target(proj)
                self.assertEqual(res["files_scanned"], 1, f"Skipped project under parent {parent_name}")
                self.assertGreaterEqual(len(res["findings"]), 1)

        # Also verify an internal dist/ directory INSIDE scan root IS still excluded
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "app"
            (proj / "dist").mkdir(parents=True)
            (proj / "dist" / "bundle.js").write_text("crypto.createCipher('aes-128-cbc', 'abc');\n", encoding="utf-8")
            (proj / "index.js").write_text("console.log('ok');\n", encoding="utf-8")
            res = scanner_engine.scan_target(proj)
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual(res["findings"], [])

    def test_h3_inline_secrets_and_camel_case_json_keys_never_leak(self) -> None:
        # Structured JSON key normalization test
        obj = {
            "dbPassword": "FakeCamelPassword123",
            "db-password": "FakeKebabPassword456",
            "jwtSecret": "FakeCamelJwtSecret789",
            "token": "FakeGenericToken000",
            "credential": "FakeCredentialABC",
            "nested": {"accessToken": "FakeNestedAccessTokenXYZ"},
            "algorithm": "AES-256-GCM",
        }
        redacted_obj, _ = redact_sensitive_output.redact_object(obj)
        for secret in (
            "FakeCamelPassword123",
            "FakeKebabPassword456",
            "FakeCamelJwtSecret789",
            "FakeGenericToken000",
            "FakeCredentialABC",
            "FakeNestedAccessTokenXYZ",
        ):
            self.assertNotIn(secret, json.dumps(redacted_obj))
        self.assertEqual(redacted_obj["algorithm"], "AES-256-GCM")

        # Full scan + report leakage test for inline function args & fallback defaults
        planted = [
            "InlineJwtSignSecret_9911",
            "EnvFallbackJwtSecret_8822",
            "InlineHmacLiteral_7733",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "src"
            out = Path(tmp) / "reports"
            proj.mkdir()
            (proj / "auth.js").write_text(
                f"const JWT_SECRET = process.env.JWT_SECRET || '{planted[1]}';\n"
                f"const tok = jwt.sign({{ sub: 1 }}, '{planted[0]}');\n",
                encoding="utf-8",
            )
            (proj / "mac.py").write_text(
                f"import hmac, hashlib\nhmac.new(b'{planted[2]}', b'msg', hashlib.sha256)\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cryptoguard.main(["scan", str(proj), "--output-dir", str(out)])
            self.assertEqual(rc, 0)
            for p_secret in planted:
                self.assertNotIn(p_secret, buf.getvalue())
                for rf in out.iterdir():
                    self.assertNotIn(
                        p_secret,
                        rf.read_text(encoding="utf-8"),
                        f"Secret {p_secret} leaked in {rf.name}!",
                    )

    def test_h4_expired_and_missing_scope_never_reported_as_approved(self) -> None:
        empty_findings = {
            "schema_version": "1.0.0",
            "generated_at": "2026-12-17T12:00:00Z",
            "assessment_id": "h4-test",
            "findings": [],
        }
        reg = generate_risk_report.build_risk_register(empty_findings, timestamp="2026-12-17T12:00:00Z")
        expired_scope = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-expired.yaml")

        rep_exp = generate_risk_report.build_report_data(
            findings_doc=empty_findings,
            register=reg,
            scope=expired_scope,
            timestamp="2026-12-17T12:00:00Z",
        )
        self.assertEqual(rep_exp["permission_validation"]["status"], "expired")
        self.assertFalse(rep_exp["permission_validation"]["approved"])

        rep_missing = generate_risk_report.build_report_data(
            findings_doc=empty_findings,
            register=reg,
            scope=None,
            timestamp="2026-12-17T12:00:00Z",
        )
        self.assertEqual(rep_missing["permission_validation"]["status"], "not provided")
        self.assertFalse(rep_missing["permission_validation"]["approved"])

    def test_h5_six_javascript_security_mistakes_detected_and_safe_clean(self) -> None:
        js_bad = (
            "const JWT_SECRET = process.env.JWT_SECRET || 'FAKEfallback123';\n"
            "process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';\n"
            "const iv = Buffer.alloc(16, 0);\n"
            "jwt.verify(token, key, { algorithms: ['none'] });\n"
            "bcrypt.hashSync(password, 4);\n"
            "crypto.createCipheriv('des-ede3-cbc', key, iv);\n"
        )
        js_safe = (
            "const JWT_SECRET = process.env.JWT_SECRET;\n"
            "const iv = crypto.randomBytes(12);\n"
            "jwt.verify(token, publicKey, { algorithms: ['RS256'] });\n"
            "bcrypt.hashSync(password, 12);\n"
            "crypto.createCipheriv('aes-256-gcm', key32, iv);\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "bad.js"
            safe_file = Path(tmp) / "safe.js"
            bad_file.write_text(js_bad, encoding="utf-8")
            safe_file.write_text(js_safe, encoding="utf-8")

            res_bad = scanner_engine.scan_target(bad_file)
            self.assertEqual(len(res_bad["findings"]), 6, f"Got {len(res_bad['findings'])}: {[f['rule_id'] for f in res_bad['findings']]}")

            res_safe = scanner_engine.scan_target(safe_file)
            self.assertEqual(res_safe["findings"], [], f"False positives on safe JS: {res_safe['findings']}")

    def test_m2_empty_and_unsupported_only_dirs_never_report_completed_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_dir = Path(tmp) / "empty"
            empty_dir.mkdir()
            res_empty = scanner_engine.scan_target(empty_dir)
            self.assertEqual(res_empty["scan_status"], "nothing_scanned")

            err = io.StringIO()
            with redirect_stdout(err), redirect_stderr(err):
                rc = cryptoguard.main(["ci", str(empty_dir), "--fail-on", "high"])
            self.assertNotEqual(rc, 0)

            unsupported_dir = Path(tmp) / "unsupported"
            unsupported_dir.mkdir()
            (unsupported_dir / "Main.scala").write_text("object Main extends App {}", encoding="utf-8")
            res_unsup = scanner_engine.scan_target(unsupported_dir)
            self.assertEqual(res_unsup["scan_status"], "nothing_scanned")
            self.assertIn("Main.scala", res_unsup["unsupported_files"])


if __name__ == "__main__":
    unittest.main()
