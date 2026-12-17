"""Tests for centralized secret detection, redaction, and E2E report leakage prevention."""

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

import cryptoguard  # noqa: E402
import redact_sensitive_output  # noqa: E402


class TestSecretRedaction(unittest.TestCase):
    def test_text_redaction_matches_expected_output(self) -> None:
        raw = (REPO_ROOT / "tests" / "fixtures" / "secret-redaction-input.txt").read_text(encoding="utf-8")
        expected = (REPO_ROOT / "tests" / "expected" / "expected-redacted-output.txt").read_text(encoding="utf-8")
        redacted, count = redact_sensitive_output.redact_text(raw)
        self.assertEqual(redacted, expected)
        self.assertGreaterEqual(count, 6)
        self.assertNotIn("SYNTHETIC_FIXTURE_LINE_1", redacted)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", redacted)
        self.assertNotIn("SyntheticTestPassword123!", redacted)
        self.assertIn('algorithm = "AES-256-GCM"', redacted)

    def test_all_required_secret_formats_and_uri_credentials(self) -> None:
        sample = "\n".join(
            [
                'DB_PASSWORD="SuperFakePassword123"',
                'DATABASE_PASSWORD = "FakeDbPassword456"',
                'JWT_SECRET="fake-jwt-secret-value"',
                'SECRET_KEY=\'fake-app-secret-key\'',
                'API_KEY: "fake-api-key-99999"',
                'ACCESS_TOKEN="fake-access-token-value"',
                'REFRESH_TOKEN="fake-refresh-token-value"',
                'AUTH_TOKEN="fake-auth-token-value"',
                'CLIENT_SECRET="fake-client-secret-value"',
                'PRIVATE_KEY="fake-inline-private-key"',
                'AWS_ACCESS_KEY_ID="AKIAIOSFODNN7EXAMPLE"',
                'AWS_SECRET_ACCESS_KEY="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"',
                'DATABASE_URL="mongodb://admin:fakePassword@localhost:27017/demo"',
                'POSTGRES_URL="postgres://pguser:fakePgPass99@db.internal:5432/app"',
                'MYSQL_URL="mysql://root:fakeMysqlPass@mysql.internal:3306/prod"',
                "Authorization: Bearer fake_bearer_token_abcdef12345",
                "DB_PASSWORD=UnquotedEnvPassword789",
                "-----BEGIN EC PRIVATE KEY-----",
                "MHcCAQEEIFakeMultilineKeyMaterialLine1",
                "-----END EC PRIVATE KEY-----",
                'algorithm = "AES-256-GCM"',
                "key_size_bits = 256",
            ]
        )
        redacted, hits = redact_sensitive_output.redact_text(sample)
        self.assertGreaterEqual(hits, 17)
        for leaked in (
            "SuperFakePassword123",
            "FakeDbPassword456",
            "fake-jwt-secret-value",
            "fake-app-secret-key",
            "fake-api-key-99999",
            "fake-access-token-value",
            "fake-refresh-token-value",
            "fake-auth-token-value",
            "fake-client-secret-value",
            "fake-inline-private-key",
            "AKIAIOSFODNN7EXAMPLE",
            "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
            "fakePassword",
            "fakePgPass99",
            "fakeMysqlPass",
            "fake_bearer_token_abcdef12345",
            "UnquotedEnvPassword789",
            "MHcCAQEEIFakeMultilineKeyMaterialLine1",
        ):
            self.assertNotIn(leaked, redacted, f"Secret leaked after redaction: {leaked}")

        # Verify URI structure preserved while password masked
        self.assertIn('DATABASE_URL="mongodb://admin:[REDACTED]@localhost:27017/demo"', redacted)
        self.assertIn('POSTGRES_URL="postgres://pguser:[REDACTED]@db.internal:5432/app"', redacted)
        # Verify benign identifiers preserved
        self.assertIn('algorithm = "AES-256-GCM"', redacted)
        self.assertIn("key_size_bits = 256", redacted)

    def test_json_redaction_masks_sensitive_keys_without_touching_metadata(self) -> None:
        raw_obj = json.loads((REPO_ROOT / "tests" / "fixtures" / "secret-redaction-input.json").read_text(encoding="utf-8"))
        redacted, count = redact_sensitive_output.redact_object(raw_obj)
        self.assertGreaterEqual(count, 3)
        self.assertEqual(redacted["private_key"], "[REDACTED]")
        self.assertEqual(redacted["password"], "[REDACTED]")
        self.assertIn("[REDACTED_CREDENTIAL]", redacted["evidence"])
        self.assertEqual(redacted["safe_metadata"]["algorithm"], "AES-256-GCM")

    def test_check_flag_never_prints_secret_value(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = redact_sensitive_output.main(
                ["--check", "--input", str(REPO_ROOT / "tests" / "fixtures" / "secret-redaction-input.txt")]
            )
        self.assertEqual(rc, 1)
        out = buf.getvalue()
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", out)
        self.assertNotIn("SyntheticTestPassword123!", out)

    def test_mandatory_e2e_pipeline_never_leaks_planted_secrets(self) -> None:
        """Plant synthetic secrets in a real project, run complete scan + all reports, and verify zero leakage."""
        secrets = [
            "SyntheticDbPwd_9981",
            "SyntheticJwtSec_7721",
            "SyntheticApiKey_5544",
            "SyntheticMongoPwd_3311",
            "SyntheticAwsSec_8899",
            "SyntheticRefreshTok_6622",
            "SYNTHETIC_PEM_BODY_LINE_XYZ123",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "project"
            out_dir = Path(tmp) / "reports"
            proj.mkdir()

            (proj / ".env").write_text(
                f"DB_PASSWORD={secrets[0]}\n"
                f'JWT_SECRET="{secrets[1]}"\n'
                f'DATABASE_URL="mongodb://admin:{secrets[3]}@localhost:27017/demo"\n',
                encoding="utf-8",
            )
            (proj / "app.py").write_text(
                f'API_KEY = "{secrets[2]}"\n'
                f'AWS_SECRET_ACCESS_KEY = "{secrets[4]}"\n'
                f'REFRESH_TOKEN = "{secrets[5]}"\n'
                'PEM = """-----BEGIN RSA PRIVATE KEY-----\n'
                f"{secrets[6]}\n"
                "SYNTHETIC_PEM_LINE_2_MIDDLE\n"
                "SYNTHETIC_PEM_LINE_3_END\n"
                '-----END RSA PRIVATE KEY-----"""\n',
                encoding="utf-8",
            )

            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = cryptoguard.main(["scan", str(proj), "--output-dir", str(out_dir)])
            self.assertEqual(rc, 0)

            captured = stdout_buf.getvalue() + stderr_buf.getvalue()
            for sec in secrets:
                self.assertNotIn(sec, captured, f"Planted secret {sec} leaked to stdout/stderr!")

            generated_files = list(out_dir.iterdir())
            self.assertGreaterEqual(len(generated_files), 8)
            for gen_file in generated_files:
                content = gen_file.read_text(encoding="utf-8")
                for sec in secrets:
                    self.assertNotIn(sec, content, f"Planted secret {sec} leaked into {gen_file.name}!")


if __name__ == "__main__":
    unittest.main()
