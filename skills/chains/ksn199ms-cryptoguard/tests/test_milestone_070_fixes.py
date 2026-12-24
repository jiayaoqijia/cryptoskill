"""Milestone 0.7.0 regression tests: H5, H7 (ReDoS/performance), M1 (CIDR), M4 (randomFillSync), and L1."""

from __future__ import annotations

import datetime as _dt
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import evidence_masker  # noqa: E402
import redact_sensitive_output  # noqa: E402
import scanner_engine  # noqa: E402
import validate_scope  # noqa: E402


class TestMilestone070Fixes(unittest.TestCase):
    def test_h5_expanded_crypto_misuse_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "misuse.py").write_text(
                "\n".join(
                    [
                        "import hashlib, ssl",
                        "from cryptography.hazmat.primitives.asymmetric import rsa, padding",
                        "from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC",
                        "from cryptography.hazmat.primitives import hashes",
                        "from cryptography.hazmat.primitives.ciphers.aead import AESGCM",
                        "nonce = bytes(12)",
                        "AESGCM(k_ext).encrypt(nonce, b'msg', None)",
                        "rsa.generate_private_key(65537, 1024)",
                        "ITERS = 1000",
                        "PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b's'*16, iterations=ITERS)",
                        'h = hashlib.new("md5", password).hexdigest()',
                        "ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLSv1)",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "Misuse.java").write_text(
                "\n".join(
                    [
                        "import javax.crypto.Cipher;",
                        "import javax.crypto.spec.IvParameterSpec;",
                        "import javax.net.ssl.SSLContext;",
                        "public class Misuse {",
                        "  void f() throws Exception {",
                        '    Cipher r = Cipher.getInstance("RSA/ECB/PKCS1Padding");',
                        '    Cipher c = Cipher.getInstance("AES/CBC/PKCS5Padding");',
                        "    IvParameterSpec iv = new IvParameterSpec(new byte[16]);",
                        '    SSLContext ctx = SSLContext.getInstance("TLSv1");',
                        "  }",
                        "}",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "misuse.go").write_text(
                "\n".join(
                    [
                        "package main",
                        'import ("crypto/sha256"; "golang.org/x/crypto/pbkdf2")',
                        "func f(pw, s []byte) {",
                        "    iv := make([]byte, 12)",
                        "    _ = pbkdf2.Key(pw, s, 5000, 32, sha256.New)",
                        "    _ = iv",
                        "}",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "misuse.cs").write_text(
                "var r = new RSACryptoServiceProvider(1024);\n",
                encoding="utf-8",
            )
            (root / "misuse.c").write_text(
                "RSA_generate_key_ex(rsa, 1024, e, NULL);\n"
                "int pad = RSA_PKCS1_PADDING;\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(root, assessment_id="h5-check")
            hits = {(f["file"], f["line"], f["rule_id"]) for f in res["findings"]}
            self.assertIn(("misuse.py", 6, "cses.crypto.fixed-iv-or-nonce"), hits)
            self.assertIn(("misuse.py", 8, "cses.crypto.short-rsa-key"), hits)
            self.assertIn(("misuse.py", 10, "cses.crypto.weak-pbkdf2-iterations"), hits)
            self.assertIn(("misuse.py", 11, "cses.hash.legacy-md5-sha1"), hits)
            self.assertIn(("misuse.py", 12, "cses.common.tls-deprecated-protocol"), hits)
            self.assertIn(("Misuse.java", 6, "cses.crypto.weak-padding-or-unauth-cbc"), hits)
            self.assertIn(("Misuse.java", 7, "cses.crypto.weak-padding-or-unauth-cbc"), hits)
            self.assertIn(("Misuse.java", 8, "cses.crypto.fixed-iv-or-nonce"), hits)
            self.assertIn(("Misuse.java", 9, "cses.common.tls-deprecated-protocol"), hits)
            self.assertIn(("misuse.go", 4, "cses.crypto.fixed-iv-or-nonce"), hits)
            self.assertIn(("misuse.go", 5, "cses.crypto.weak-pbkdf2-iterations"), hits)
            self.assertIn(("misuse.cs", 1, "cses.crypto.short-rsa-key"), hits)
            self.assertIn(("misuse.c", 1, "cses.crypto.short-rsa-key"), hits)
            self.assertIn(("misuse.c", 2, "cses.crypto.weak-padding-or-unauth-cbc"), hits)

    def test_m4_buffer_alloc_random_fill_sync_and_go_rand_read_are_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "safe_iv.js").write_text(
                "const crypto = require('crypto');\n"
                "function enc(key, pt) {\n"
                "  const iv = Buffer.alloc(12);\n"
                "  crypto.randomFillSync(iv);\n"
                "  const c = crypto.createCipheriv('aes-256-gcm', key, iv);\n"
                "  return c.update(pt);\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "safe_iv.go").write_text(
                'package main\nimport "crypto/rand"\nfunc mk() []byte {\n  iv := make([]byte, 12)\n  _, _ = rand.Read(iv)\n  return iv\n}\n',
                encoding="utf-8",
            )
            (root / "SafeIv.java").write_text(
                "import java.security.SecureRandom;\n"
                "public class SafeIv {\n"
                "  byte[] mk() {\n"
                "    byte[] iv = new byte[12];\n"
                "    new SecureRandom().nextBytes(iv);\n"
                "    return iv;\n"
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="m4-safe-iv")
            iv_hits = [f for f in res["findings"] if f["rule_id"] == "cses.crypto.fixed-iv-or-nonce"]
            self.assertEqual(iv_hits, [], f"False positive on CSPRNG-filled buffer: {iv_hits}")

    def test_m1_cidr_exclusions_valid_and_invalid_and_precedence(self) -> None:
        schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)
        base_scope = _common.load_yaml_or_json(REPO_ROOT / "tests" / "fixtures" / "scope-valid-network.yaml")
        base_scope["targets"]["endpoints"] = [
            {"host": "10.20.30.40", "port": 443, "protocol": "https"},
            {"host": "fd00::1", "port": 443, "protocol": "https"},
            {"host": "203.0.113.5", "port": 443, "protocol": "https"},
        ]
        base_scope["exclusions"] = {"paths": [], "hosts": ["10.0.0.0/8", "fd00::/16"]}

        # IPv4 inside excluded CIDR -> rejected even though in targets.endpoints!
        r_v4 = validate_scope.assess_scope_data(
            base_scope, schema, require_network=True, target_host="10.20.30.40:443", target_protocol="https", reference_time=ref_time
        )
        self.assertFalse(r_v4["approved"])
        self.assertEqual(r_v4["status"], "rejected")

        # IPv6 inside excluded CIDR -> rejected
        r_v6 = validate_scope.assess_scope_data(
            base_scope, schema, require_network=True, target_host="[fd00::1]:443", target_protocol="https", reference_time=ref_time
        )
        self.assertFalse(r_v6["approved"])
        self.assertEqual(r_v6["status"], "rejected")

        # Outside CIDR -> approved
        r_ok = validate_scope.assess_scope_data(
            base_scope, schema, require_network=True, target_host="203.0.113.5:443", target_protocol="https", reference_time=ref_time
        )
        self.assertTrue(r_ok["approved"])
        self.assertEqual(r_ok["status"], "approved")

        # Invalid CIDR exclusion MUST explicitly fail validation (`invalid`)
        bad_scope = json.loads(json.dumps(base_scope))
        bad_scope["exclusions"]["hosts"] = ["10.0.0.999/8"]
        r_bad = validate_scope.assess_scope_data(
            bad_scope, schema, require_network=True, target_host="203.0.113.5:443", target_protocol="https", reference_time=ref_time
        )
        self.assertFalse(r_bad["approved"])
        self.assertEqual(r_bad["status"], "invalid")

    def test_h7_redos_resistance_and_large_input_scaling(self) -> None:
        # Coverage instrumentation (CTracer / sys.monitoring) adds ~10-20x tracing overhead on 170k-line loops.
        coverage_active = (
            (sys.gettrace() is not None)
            or ("coverage" in sys.modules)
            or (hasattr(sys, "monitoring") and sys.monitoring.get_tool(sys.monitoring.COVERAGE_ID) is not None)
        )
        torture_budget = 15.0 if coverage_active else 1.5
        scan_budget = 180.0 if coverage_active else 15.0

        # 1. Adversarial backtracking torture inputs (escaped PEM, multi-@ URL, long session() call)
        torture_lines = [
            "-----BEGIN RSA PRIVATE KEY-----" + ("\\n" * 4000) + "unterminated",
            "https://user:" + ("a@" * 2000) + "invalid",
            "session(" + ("a" * 32000) + ");",
            "const k = '" + ("\\a" * 10000) + "';",
        ]
        t0 = time.monotonic()
        for sample in torture_lines:
            redact_sensitive_output.redact_text(sample)
            evidence_masker.mask_source_evidence(sample)
        elapsed_torture = time.monotonic() - t0
        self.assertLess(elapsed_torture, torture_budget, f"Regex redaction/masking too slow on torture input: {elapsed_torture:.2f}s")

        # 2. Multi-size source file benchmark (32KB -> 512KB -> 1MB single-line + multiline) completes quickly
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bundle_32k.js").write_text("const x = 1; " * 2500 + "\n", encoding="utf-8")
            (root / "bundle_512k.js").write_text("const y = 2; " * 40000 + "\n", encoding="utf-8")
            (root / "multiline_1m.py").write_text(("x = 1\n" * 170000), encoding="utf-8")

            t1 = time.monotonic()
            res = scanner_engine.scan_target(root, assessment_id="h7-perf")
            elapsed_scan = time.monotonic() - t1
            self.assertLess(elapsed_scan, scan_budget, f"Large-input scan exceeded linear performance budget: {elapsed_scan:.2f}s")
            # Truncated minified line must never claim completed_clean
            self.assertEqual(res["scan_status"], "partial")
            self.assertTrue(res["parser_warnings"])

    def test_l1_remediation_report_has_no_stale_machine_claims(self) -> None:
        text = (REPO_ROOT / "CRYPTGUARD_REMEDIATION_REPORT.md").read_text(encoding="utf-8")
        self.assertNotIn("D:\\CryptoGuard", text)
        self.assertNotIn("uncommitted and unpushed", text)
        self.assertNotIn("Windows Developer Mode", text)


if __name__ == "__main__":
    unittest.main()
