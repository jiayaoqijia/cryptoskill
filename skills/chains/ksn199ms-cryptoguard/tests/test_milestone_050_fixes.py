"""Milestone 0.5.0 regression tests: C2, H3, H4, and H6."""

from __future__ import annotations

import datetime as _dt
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
import scanner_engine  # noqa: E402
import tls_scanner  # noqa: E402


class TestMilestone050Fixes(unittest.TestCase):
    def test_c2_disabled_tls_cert_validation_across_languages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tls_bad.py").write_text(
                "import ssl\n"
                "ctx = ssl.create_default_context()\n"
                "ctx.check_hostname = False\n"
                "ctx.verify_mode = ssl.CERT_NONE\n",
                encoding="utf-8",
            )
            (root / "tls_bad.go").write_text(
                "package main\n"
                'import "crypto/tls"\n'
                "func f() {\n"
                "    var cfg tls.Config\n"
                "    cfg.InsecureSkipVerify = true\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "TrustBad.java").write_text(
                "import javax.net.ssl.X509TrustManager;\n"
                "import org.apache.http.conn.ssl.NoopHostnameVerifier;\n"
                "import org.apache.http.conn.ssl.TrustAllStrategy;\n"
                "public class TrustBad {\n"
                "    X509TrustManager tm = new X509TrustManager() {\n"
                "        public void checkServerTrusted(java.security.cert.X509Certificate[] c, String a) {}\n"
                "    };\n"
                "    Object s = TrustAllStrategy.INSTANCE;\n"
                "    Object v = NoopHostnameVerifier.INSTANCE;\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "TrustGood.java").write_text(
                "import javax.net.ssl.X509TrustManager;\n"
                "public class TrustGood {\n"
                "    X509TrustManager tm = new X509TrustManager() {\n"
                "        public void checkServerTrusted(java.security.cert.X509Certificate[] c, String a) throws java.security.cert.CertificateException {\n"
                "            defaultTm.checkServerTrusted(c, a);\n"
                "        }\n"
                "    };\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "tls_bad.js").write_text(
                "process.env['NODE_TLS_REJECT_UNAUTHORIZED'] = '0';\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(root, assessment_id="c2-tls")
            hits = [(f["file"], f["line"], f["rule_id"]) for f in res["findings"]]
            self.assertIn(("tls_bad.py", 3, "cses.tls.verification-disabled"), hits)
            self.assertIn(("tls_bad.py", 4, "cses.tls.verification-disabled"), hits)
            self.assertIn(("tls_bad.go", 5, "cses.tls.verification-disabled"), hits)
            self.assertIn(("TrustBad.java", 5, "cses.tls.verification-disabled"), hits)
            self.assertIn(("TrustBad.java", 8, "cses.tls.verification-disabled"), hits)
            self.assertIn(("TrustBad.java", 9, "cses.tls.verification-disabled"), hits)
            self.assertIn(("tls_bad.js", 1, "cses.tls.verification-disabled"), hits)
            self.assertFalse(any(f["file"] == "TrustGood.java" for f in res["findings"]))

    def test_c2_hardcoded_encryption_keys_direct_and_dataflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keys_flow.py").write_text(
                "import os\n"
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM\n"
                "from Crypto.Cipher import AES\n"
                "k = b'DirectVarKey012345'\n"
                "c1 = AES.new(k, AES.MODE_GCM)\n"
                "raw = bytes.fromhex('00112233445566778899aabbccddeeff')\n"
                "c2 = AESGCM(raw)\n"
                "safe = AESGCM(os.urandom(32))\n"
                "safe2 = AESGCM(AESGCM.generate_key(bit_length=256))\n",
                encoding="utf-8",
            )
            (root / "keys_flow.js").write_text(
                "const crypto = require('crypto');\n"
                "const buf = Buffer.from('NodeVarKey012345');\n"
                "const iv = crypto.randomBytes(12);\n"
                "crypto.createCipheriv('aes-128-gcm', buf, iv);\n",
                encoding="utf-8",
            )
            (root / "KeysFlow.java").write_text(
                "import javax.crypto.spec.SecretKeySpec;\n"
                "public class KeysFlow {\n"
                "  void run() {\n"
                '    byte[] rawBytes = "JavaVarKey012345".getBytes();\n'
                '    SecretKeySpec s = new SecretKeySpec(rawBytes, "AES");\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "keys_flow.go").write_text(
                "package main\n"
                'import "crypto/aes"\n'
                "func enc() {\n"
                '    mat := []byte("GoVarKey01234567")\n'
                "    _, _ = aes.NewCipher(mat)\n"
                "}\n",
                encoding="utf-8",
            )

            res = scanner_engine.scan_target(root, assessment_id="c2-keys")
            enc_hits = [(f["file"], f["line"]) for f in res["findings"] if f["rule_id"] == "cses.crypto.hardcoded-encryption-key"]
            self.assertIn(("keys_flow.py", 5), enc_hits)
            self.assertIn(("keys_flow.py", 7), enc_hits)
            self.assertNotIn(("keys_flow.py", 8), enc_hits)
            self.assertNotIn(("keys_flow.py", 9), enc_hits)
            self.assertIn(("keys_flow.js", 4), enc_hits)
            self.assertIn(("KeysFlow.java", 5), enc_hits)
            self.assertIn(("keys_flow.go", 5), enc_hits)
            dumped = json.dumps(res)
            self.assertNotIn("DirectVarKey012345", dumped)
            self.assertNotIn("00112233445566778899aabbccddeeff", dumped)
            self.assertNotIn("NodeVarKey012345", dumped)
            self.assertNotIn("JavaVarKey012345", dumped)
            self.assertNotIn("GoVarKey01234567", dumped)

    def test_h3_utf16_bom_and_bomless_scanned_and_skipped_never_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. UTF-16LE BOM file with hardcoded secret + MD5
            utf16_bom_dir = root / "utf16"
            utf16_bom_dir.mkdir()
            (utf16_bom_dir / "app.py").write_bytes(
                "import hashlib\nJWT_SECRET = 'CanaryUtf16BomSecret99'\n".encode("utf-16")
            )
            (utf16_bom_dir / "cfg.py").write_bytes(
                "import hashlib\nhashlib.md5(b'token').hexdigest()\n".encode("utf-16-le")
            )
            res_u16 = scanner_engine.scan_target(utf16_bom_dir, assessment_id="h3-u16")
            self.assertEqual(res_u16["files_scanned"], 2)
            rids = {f["rule_id"] for f in res_u16["findings"]}
            self.assertIn("cses.secret.hardcoded-credential-assignment", rids)
            self.assertIn("cses.hash.legacy-md5-sha1", rids)
            self.assertNotIn("CanaryUtf16BomSecret99", json.dumps(res_u16))

            # 2. Clean python + unrecognized / binary file MUST be partial, NEVER completed_clean
            mixed_dir = root / "mixed"
            mixed_dir.mkdir()
            (mixed_dir / "clean.py").write_text("print('ok')\n", encoding="utf-8")
            (mixed_dir / "mystery.customlang").write_text("custom_cipher(key='x')\n", encoding="utf-8")
            (mixed_dir / "blob.py").write_bytes(b"\x00\xff\x01\x02\x00\xfe\x80\x90")
            res_mix = scanner_engine.scan_target(mixed_dir, assessment_id="h3-mixed")
            self.assertEqual(res_mix["scan_status"], "partial")
            self.assertNotEqual(res_mix["scan_status"], "completed_clean")
            self.assertEqual(res_mix["skipped_files_breakdown"]["unsupported_extensions"], 1)
            self.assertEqual(res_mix["skipped_files_breakdown"]["binary_or_oversized"], 1)

    def test_h4_benign_variable_names_cannot_suppress_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "h4.py").write_text(
                "import hashlib, random\n"
                "non_security = hashlib.md5(user_pwd)\n"
                "etag = hashlib.md5(session_blob)\n"
                "cache_key = hashlib.sha1(b'x').hexdigest()\n"
                "checksum_only = hashlib.md5(b'y').hexdigest()\n"
                "session_id = 'ok'\n"
                "confetti = random.randint(1, 999999)\n"
                'JWT_SECRET = "my_public_key_alias_literal_secret"\n',
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="h4")
            lines_hit = {(f["line"], f["rule_id"]) for f in res["findings"]}
            self.assertIn((2, "cses.hash.legacy-md5-sha1"), lines_hit)
            self.assertIn((3, "cses.hash.legacy-md5-sha1"), lines_hit)
            self.assertIn((4, "cses.hash.legacy-md5-sha1"), lines_hit)
            self.assertIn((5, "cses.hash.legacy-md5-sha1"), lines_hit)
            self.assertIn((7, "cses.prng.non-crypto-random"), lines_hit)
            self.assertIn((8, "cses.secret.hardcoded-credential-assignment"), lines_hit)

    def test_h6_tls_cipher_inspection_and_cli_exit_codes(self) -> None:
        scope_schema = _common.load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        ref_time = _dt.datetime(2026, 6, 15, 12, 0, tzinfo=_dt.timezone.utc)
        scope = {
            "schema_version": "1.0.0",
            "assessment_id": "h6-tls",
            "environment": "lab",
            "authorization": {
                "approved": True,
                "authorized_by": "SecOps",
                "authorization_reference": "TLS-H6",
                "scan_mode": "active-tls-authorized",
                "allowed_operations": ["tls-handshake-check"],
                "valid_from": "2026-01-01T00:00:00Z",
                "valid_until": "2026-12-31T23:59:59Z",
            },
            "targets": {
                "repositories": [],
                "endpoints": [{"host": "127.0.0.1", "port": 8443, "protocol": "tls"}],
            },
            "constraints": {
                "allow_network_scanning": True,
                "allow_active_remediation": False,
                "require_human_approval": True,
                "external_transmission_allowed": False,
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            scope_path = Path(tmp) / "scope.json"
            scope_path.write_text(json.dumps(scope), encoding="utf-8")

            def _fake_legacy_disabled(host: str, port: int, *, proto_label: str, **_kwargs: object) -> dict:
                return {
                    "protocol": proto_label,
                    "status": "disabled",
                    "connected": False,
                    "negotiated_version": None,
                    "error_type": "tls_protocol_rejected",
                    "error_message": "alert protocol version",
                }

            def _fake_legacy_probe(host: str, port: int, *, proto_label: str, **_kwargs: object) -> dict:
                return {
                    "protocol": proto_label,
                    "status": "not_tested",
                    "connected": False,
                    "negotiated_version": None,
                    "error_type": "network_error",
                    "error_message": "ConnectionRefusedError: synthetic closed test port",
                }

            with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_fake_legacy_disabled):
                # 1. Weak negotiated cipher -> finding + CLI exit 1
                with mock.patch.object(
                    tls_scanner,
                    "_probe_tls_version",
                    side_effect=[
                        {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "RC4-MD5", "error_type": None, "error_message": None},
                    ],
                ):
                    with mock.patch.object(tls_scanner, "assess_scope_data", return_value={"approved": True, "status": "approved", "errors": []}):
                        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                            rc_weak = cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(scope_path)])
                self.assertEqual(rc_weak, 1)

                # 2. Non-PFS / CBC TLS 1.2 cipher detected directly
                with mock.patch.object(
                    tls_scanner,
                    "_probe_tls_version",
                    side_effect=[
                        {"connected": True, "negotiated_version": "TLSv1.3", "cipher_name": "TLS_AES_256_GCM_SHA384", "error_type": None, "error_message": None},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "TLS_RSA_WITH_AES_128_CBC_SHA", "error_type": None, "error_message": None},
                    ],
                ):
                    res_pfs = tls_scanner.check_tls_endpoint("127.0.0.1", 8443, scope_data=scope, scope_schema=scope_schema, reference_time=ref_time)
                self.assertTrue(any(f["rule_id"] == "cses.tls.weak-or-non-pfs-cipher" for f in res_pfs["findings"]))

            with mock.patch.object(tls_scanner, "_probe_legacy_tls_version", side_effect=_fake_legacy_probe):

                # 3. Partial TLS check MUST exit 2 by default and 0 only with --allow-partial
                with mock.patch.object(
                    tls_scanner,
                    "_probe_tls_version",
                    side_effect=[
                        {"connected": False, "negotiated_version": None, "cipher_name": None, "error_type": "tls_handshake_eof", "error_message": "EOF"},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                        {"connected": False, "negotiated_version": None, "cipher_name": None, "error_type": "tls_handshake_eof", "error_message": "EOF"},
                        {"connected": True, "negotiated_version": "TLSv1.2", "cipher_name": "ECDHE-RSA-AES256-GCM-SHA384", "error_type": None, "error_message": None},
                    ],
                ):
                    with mock.patch.object(tls_scanner, "assess_scope_data", return_value={"approved": True, "status": "approved", "errors": []}):
                        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                            rc_part = cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(scope_path)])
                            rc_allow = cryptoguard.main(["tls-check", "--host", "127.0.0.1", "--port", "8443", "--scope", str(scope_path), "--allow-partial"])
                self.assertEqual(rc_part, 2)
                self.assertEqual(rc_allow, 0)


if __name__ == "__main__":
    unittest.main()
