"""Tests for sensitive secret and private key redaction."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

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


if __name__ == "__main__":
    unittest.main()
