"""Regression tests for Java AES/ECB, JWT, fixed IVs, weak keys, comments, Kotlin, Swift, and Dart."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import scanner_engine  # noqa: E402


class TestJavaAndExpandedRules(unittest.TestCase):
    def _scan_snippet(self, filename: str, code: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / filename
            fpath.write_text(code, encoding="utf-8")
            return scanner_engine.scan_target(Path(tmp), assessment_id="unit-rule-test")

    def test_java_aes_ecb_variants_detected_and_gcm_not_flagged(self) -> None:
        java_bad = """
        import javax.crypto.Cipher;
        public class Bad {
            void run() throws Exception {
                Cipher c1 = Cipher.getInstance("AES/ECB/PKCS5Padding");
                Cipher c2 = Cipher.getInstance("AES/ECB/NoPadding");
                Cipher c3 = Cipher.getInstance("AES/ECB/PKCS7Padding");
                Cipher c4 = Cipher.getInstance( "aes/ecb/pkcs5padding" );
                Cipher c5 = Cipher.getInstance("AES");
            }
        }
        """
        res = self._scan_snippet("Bad.java", java_bad)
        ecb_findings = [f for f in res["findings"] if f["rule_id"] == "cses.java.aes-ecb-mode"]
        self.assertEqual(len(ecb_findings), 5)
        self.assertTrue(all(f["file"] == "Bad.java" and f["line"] > 0 for f in ecb_findings))
        self.assertIn("AES/ECB/PKCS5Padding", ecb_findings[0]["evidence"])

        java_good = """
        import javax.crypto.Cipher;
        public class Good {
            void run() throws Exception {
                // Comment mentioning Cipher.getInstance("AES/ECB/PKCS5Padding") must be ignored
                Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            }
        }
        """
        res_good = self._scan_snippet("Good.java", java_good)
        self.assertEqual(res_good["findings"], [])
        self.assertTrue(any(c["algorithm"] == "AES-256-GCM" and c["assessment_status"] == "compliant" for c in res_good["inventory"]["components"]))

    def test_jwt_fixed_iv_and_weak_keys_detected(self) -> None:
        py_code = """
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import rsa

def bad(tok, key, data):
    jwt.decode(tok, key, algorithms=["none"])
    jwt.encode({"u": 1}, "short-secret", algorithm="HS256")
    AESGCM(key).encrypt(b"000000000000", data, None)
    rsa.generate_private_key(public_exponent=65537, key_size=1024)
"""
        res = self._scan_snippet("jwt_iv_key.py", py_code)
        rule_ids = {f["rule_id"] for f in res["findings"]}
        self.assertIn("cses.jwt.alg-none-or-disabled-verify", rule_ids)
        self.assertIn("cses.jwt.weak-hmac-secret-literal", rule_ids)
        self.assertIn("cses.crypto.fixed-iv-or-nonce", rule_ids)
        self.assertIn("cses.crypto.short-rsa-key", rule_ids)

    def test_kotlin_swift_and_dart_analyzers_positive_and_negative(self) -> None:
        res_kt_bad = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-vulnerable-code" / "vulnerable_kotlin.kt")
        self.assertGreaterEqual(len(res_kt_bad["findings"]), 4)
        res_kt_good = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-secure-code" / "secure_kotlin.kt")
        self.assertEqual(res_kt_good["findings"], [])

        res_sw_bad = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-vulnerable-code" / "vulnerable_swift.swift")
        self.assertGreaterEqual(len(res_sw_bad["findings"]), 4)
        res_sw_good = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-secure-code" / "secure_swift.swift")
        self.assertEqual(res_sw_good["findings"], [])

        res_dt_bad = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-vulnerable-code" / "vulnerable_dart.dart")
        self.assertGreaterEqual(len(res_dt_bad["findings"]), 5)
        res_dt_good = scanner_engine.scan_target(REPO_ROOT / "examples" / "sample-secure-code" / "secure_dart.dart")
        self.assertEqual(res_dt_good["findings"], [])


if __name__ == "__main__":
    unittest.main()
