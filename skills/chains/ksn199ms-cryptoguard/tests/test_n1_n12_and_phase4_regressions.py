"""Regression tests for N1-N12 and Phase 4-6 hardening improvements."""

from __future__ import annotations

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
import run_benchmark  # noqa: E402
import scanner_engine  # noqa: E402
import tls_scanner  # noqa: E402
import verify_semgrep_ci  # noqa: E402


class TestN1ToN12AndPhase4(unittest.TestCase):
    def setUp(self) -> None:
        self.scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")

    def test_n1_js_regex_jsx_text_and_unterminated_comment_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            js_regex = t / "clean_url.js"
            js_regex.write_text(
                "const clean = url.replace(/\\/*$/, '');\n"
                "const c = crypto.createCipheriv('aes-128-ecb', key, null);\n",
                encoding="utf-8",
            )
            res_js = scanner_engine.scan_target(js_regex)
            self.assertEqual([(f["rule_id"], f["line"]) for f in res_js["findings"]], [("cses.js.deprecated-or-ecb-cipher", 2)])

            jsx_file = t / "App.jsx"
            jsx_file.write_text(
                "export function Widget() {\n"
                "  return (<p>Don't stop</p>);\n"
                "}\n"
                "<input accept=\"image/*\" />\n"
                "{/* ignore jsx comment */}\n"
                "const cipher = crypto.createCipheriv('aes-128-ecb', key, null);\n",
                encoding="utf-8",
            )
            res_jsx = scanner_engine.scan_target(jsx_file)
            self.assertEqual([(f["rule_id"], f["line"]) for f in res_jsx["findings"]], [("cses.js.deprecated-or-ecb-cipher", 6)])

            unterminated = t / "broken.js"
            unterminated.write_text("/* unterminated block comment\nconst c = 1;\n", encoding="utf-8")
            res_broken = scanner_engine.scan_target(unterminated)
            self.assertEqual(res_broken["scan_status"], "partial")
            self.assertTrue(res_broken["parser_warnings"])

    def test_n2_context_secrets_multifield_jwt_redis_and_session_never_leak(self) -> None:
        planted = [
            "FAKEleak_ctx_9911",
            "FAKEredis_pw_8822",
            "FAKEsession_sec_7733",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            out = Path(tmp) / "reports"
            src.mkdir()
            (src / "service.js").write_text(
                f"const h = crypto.createHash('md5').update(password);\n"
                f"const t = jwt.sign({{ id, role }}, '{planted[0]}');\n"
                f"const r = 'redis://:{planted[1]}@cache.internal:6379/0';\n"
                f"session({{ secret: '{planted[2]}', keys: ['password'] }});\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(err):
                rc = cryptoguard.main(["scan", str(src), "--output-dir", str(out)])
            self.assertEqual(rc, 0)
            for s in planted:
                self.assertNotIn(s, buf.getvalue())
                self.assertNotIn(s, err.getvalue())
                for rf in out.rglob("*"):
                    if rf.is_file():
                        self.assertNotIn(s, rf.read_text(encoding="utf-8"), f"Secret {s} leaked in {rf.name}!")

    def test_n3_benign_i18n_json_paths_urls_and_header_buffer_zero_false_positives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "locales").mkdir()
            (proj / "locales" / "en.json").write_text(
                '{\n  "password": "Password",\n  "token": "Session token",\n  "apiKey": "API key"\n}\n',
                encoding="utf-8",
            )
            (proj / "en_ui.json").write_text(
                '{\n  "password": "Password",\n  "token": "Session token",\n  "apiKey": "API key"\n}\n',
                encoding="utf-8",
            )
            (proj / "safe_env.js").write_text(
                "const p = process.env.PUBLIC_KEY_PATH || './keys/public.pem';\n"
                "const k = process.env.TOKEN_STORAGE_KEY || 'auth_user';\n"
                "const u = process.env.KEYCLOAK_URL || 'http://localhost:8080';\n"
                "const header = Buffer.alloc(16, 0);\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(proj)
            self.assertEqual(res["scan_status"], "completed_clean")
            self.assertEqual(res["findings"], [])

    def test_n4_ten_missing_security_patterns_and_pem_key_redacted(self) -> None:
        fake_key_body = "MIIEpAIBAAKCAQEAFAKEBODYDATA777"
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "app.js").write_text(
                "const jwtSecret = 'FAKEcamel12345';\n"
                "session({ secret: 'FAKEsession123' });\n"
                "const b = process.env['JWT_SECRET'] || 'FAKEbracket123';\n"
                "const d = process.env.DB_PASS || 'FAKEdbpass123';\n"
                "bcrypt.genSalt(4);\n"
                "https.createServer({ minVersion: 'TLSv1' });\n"
                "jwt.sign({ id, role }, 'FAKEleak123');\n",
                encoding="utf-8",
            )
            (proj / "server.key").write_text(
                f"-----BEGIN RSA PRIVATE KEY-----\n{fake_key_body}\n-----END RSA PRIVATE KEY-----\n",
                encoding="utf-8",
            )
            (proj / "docker-compose.yml").write_text(
                "services:\n  app:\n    environment:\n      - DB_PASSWORD=FAKEcompose123\n",
                encoding="utf-8",
            )
            (proj / "cache.py").write_text(
                "REDIS_URL = 'redis://:FAKEredis44@redis.local:6379'\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(proj)
            by_file_rule = {(f["file"], f["rule_id"]) for f in res["findings"]}
            expected_pairs = [
                ("app.js", "cses.secret.hardcoded-credential-assignment"),
                ("app.js", "cses.secret.hardcoded-session-secret"),
                ("app.js", "cses.secret.env-fallback-literal"),
                ("app.js", "cses.crypto.weak-bcrypt-cost"),
                ("app.js", "cses.common.tls-deprecated-protocol"),
                ("app.js", "cses.jwt.weak-hmac-secret-literal"),
                ("server.key", "cses.secret.pem-private-key"),
                ("docker-compose.yml", "cses.secret.env-unquoted-credential"),
                ("cache.py", "cses.secret.db-connection-uri-credentials"),
            ]
            for pair in expected_pairs:
                self.assertIn(pair, by_file_rule, f"Missing N4 detection {pair}")
            serialized = json.dumps(res)
            for secret in (
                "FAKEcamel12345",
                "FAKEsession123",
                "FAKEbracket123",
                "FAKEdbpass123",
                "FAKEleak123",
                fake_key_body,
                "FAKEcompose123",
                "FAKEredis44",
            ):
                self.assertNotIn(secret, serialized)

    def test_n5_latin1_file_detected_marked_partial_and_fails_ci_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "latin1_ecb.py").write_bytes(
                b"# Caf\xe9\nfrom Crypto.Cipher import AES\nAES.new(key, AES.MODE_ECB)\n"
            )
            res = scanner_engine.scan_target(proj)
            self.assertEqual(res["scan_status"], "partial")
            self.assertEqual([(f["rule_id"], f["line"]) for f in res["findings"]], [("cses.python.ecb-mode", 3)])

            err = io.StringIO()
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc_default = cryptoguard.main(["ci", str(proj), "--fail-on", "critical"])
            self.assertEqual(rc_default, 2)
            self.assertIn("SCAN BLOCKED [status=partial]", err.getvalue())

            err2 = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err2):
                rc_override = cryptoguard.main(["ci", str(proj), "--fail-on", "critical", "--allow-partial"])
            self.assertEqual(rc_override, 0)
            self.assertIn("OVERRIDE ACTIVE (--allow-partial)", err2.getvalue())

    def test_n8_ci_workflow_enforces_semgrep_and_fails_when_binary_absent(self) -> None:
        wf = (REPO_ROOT / ".github" / "workflows" / "test.yml").read_text(encoding="utf-8")
        self.assertIn("semgrep-rule-validation", wf)
        self.assertIn("semgrep==1.99.0", wf)
        self.assertIn("verify_semgrep_ci.py", wf)

        err = io.StringIO()
        with mock.patch("verify_semgrep_ci.shutil.which", return_value=None), redirect_stderr(err):
            rc = verify_semgrep_ci.run_semgrep_ci_gate(REPO_ROOT / "rules")
        self.assertEqual(rc, 2)
        self.assertIn("must not silently skip", err.getvalue())

    def test_n9_separated_independent_benchmark_precision_and_recall(self) -> None:
        summary = run_benchmark.evaluate_independent_benchmark()
        self.assertGreaterEqual(summary["tp"], 26)
        self.assertEqual(summary["fp"], 0)
        self.assertEqual(summary["fn"], 0)
        self.assertGreaterEqual(summary["tn"], 28)
        self.assertEqual(summary["precision"], 1.0)
        self.assertEqual(summary["recall"], 1.0)
        self.assertFalse(summary["secret_leak_detected"])

    def test_n10_sslv3_uses_not_testable_here_status(self) -> None:
        with mock.patch.object(tls_scanner.ssl.SSLContext, "set_ciphers", side_effect=tls_scanner.ssl.SSLError("no protocols available")):
            pass
        # Probe with unavailable attribute / client policy failure returns not_testable_here
        res = tls_scanner._probe_legacy_tls_version(
            "127.0.0.1", 443, proto_label="SSLv3", version_attr="NONEXISTENT_VER", timeout=0.2
        )
        self.assertEqual(res["status"], "not_testable_here")

    def test_n11_changelog_date_for_v020_matches_git_history(self) -> None:
        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertNotIn("## [0.2.0] - 2026-12-08", changelog)
        self.assertIn("## [0.2.0] - 2026-12-17", changelog)
        self.assertIn("## [0.3.1] - 2026-12-18", changelog)

    def test_phase4_and_phase6_new_config_types_and_go_alias_imports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            (proj / "Dockerfile").write_text("FROM python:3.12\nENV DB_PASSWORD=FAKEdockerPass1\n", encoding="utf-8")
            (proj / "config.toml").write_text('api_key = "FAKEtomlKey_9988"\n', encoding="utf-8")
            (proj / "main.tf").write_text('resource "aws_s3_bucket" "b" {\n  storage_encrypted = false\n}\n', encoding="utf-8")
            (proj / "settings.xml").write_text(
                "<!-- <password>IgnoredCommentPassword123</password> -->\n"
                "<config><password>FAKExmlPassword_12</password></config>\n",
                encoding="utf-8",
            )
            (proj / "build.gradle").write_text('signingPassword = "FAKEgradlePass12"\n', encoding="utf-8")
            (proj / "aliased.go").write_text(
                'package p\nimport mrand "math/rand"\nfunc f() int { return mrand.Intn(10) }\n',
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(proj)
            files_hit = {f["file"] for f in res["findings"]}
            for expected_file in ("Dockerfile", "config.toml", "main.tf", "settings.xml", "build.gradle", "aliased.go"):
                self.assertIn(expected_file, files_hit, f"Expected finding in {expected_file}")
            # Ignored XML comment must not leak or produce line-1 finding
            self.assertEqual([f["line"] for f in res["findings"] if f["file"] == "settings.xml"], [2])


if __name__ == "__main__":
    unittest.main()
