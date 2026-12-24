"""Milestone 0.4.2 regression tests: C1 (deny-by-default evidence masking) & H8 (safe CLI overwriting)."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import cryptoguard  # noqa: E402
import normalize_findings  # noqa: E402
import redact_sensitive_output  # noqa: E402


class TestMilestone042EvidenceLeakAndCliSafety(unittest.TestCase):
    def test_c1_e2e_no_canary_leaks_across_all_11_artifacts_and_console(self) -> None:
        canaries = [
            "CanaryGcmSecretKey0123456789abcd",
            "CanaryEcbKeyValue0123456789abcdef",
            "CanaryHex64DeadBeef00112233445566778899aabbccddeeff001122334455",
            "CanaryNodeCipherKey9876543210xyzw",
            "CanaryJavaSecretSpecKey0123456789",
            "CanaryByteArrMarker",
            "CanaryEnvSecretValue42",
            "CanaryYamlSecretValue77",
            "CanaryTomlSecretValue88",
            "CanaryJsonSecretValue99",
            "CanaryXmlSecretValue55",
            "CanaryMultiAt@Pass@Word44",
            "CanaryAdjacentLineSecret33",
            "CanaryCommentCredential22",
            "CanaryMultilineSecret11LineA",
            "CanaryMultilineSecret11LineB",
            "CanaryExternalSemgrepSecret66",
            "CanaryExternalSarifSecret78",
        ]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            src.mkdir()
            out_dir = root / "artifacts"

            (src / "safe_crypto.py").write_text(
                "\n".join(
                    [
                        "from cryptography.hazmat.primitives.ciphers.aead import AESGCM",
                        "# Credential in comment: token=CanaryCommentCredential22",
                        "def encrypt_safe(nonce, aad):",
                        "    # Using AES-256-GCM safely",
                        f"    raw_k = b'{canaries[0]}'",
                        "    return AESGCM(raw_k).encrypt(nonce, b'payload', aad)",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (src / "unsafe_py.py").write_text(
                "\n".join(
                    [
                        "from Crypto.Cipher import AES",
                        f"key_hex = bytes.fromhex('{canaries[2]}')",
                        f"adj = '{canaries[12]}'",
                        f"c = AES.new(b'{canaries[1]}', AES.MODE_ECB)",
                        f'doc = """',
                        f"multiline {canaries[14]}",
                        f"next {canaries[15]}",
                        '"""',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (src / "unsafe_node.js").write_text(
                "\n".join(
                    [
                        "const crypto = require('crypto');",
                        f"const c = crypto.createCipheriv('aes-128-ecb', '{canaries[3]}', null);",
                        "const arr = [0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48];",
                        f"// CanaryByteArrMarker: {canaries[5]}",
                        f"const db = 'postgres://admin:{canaries[11]}@db.internal:5432/prod?email=user@example.com';",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (src / "UnsafeJava.java").write_text(
                "\n".join(
                    [
                        "import javax.crypto.Cipher;",
                        "import javax.crypto.spec.SecretKeySpec;",
                        "public class UnsafeJava {",
                        "  public byte[] enc(byte[] in) throws Exception {",
                        f'    SecretKeySpec spec = new SecretKeySpec("{canaries[4]}".getBytes(), "AES");',
                        '    Cipher c = Cipher.getInstance("AES/ECB/PKCS5Padding");',
                        "    return c.doFinal(in);",
                        "  }",
                        "}",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (src / ".env").write_text(f"APP_SECRET={canaries[6]}\n", encoding="utf-8")
            (src / "config.yaml").write_text(f"service:\n  secret: {canaries[7]}\n", encoding="utf-8")
            (src / "config.toml").write_text(f'token = "{canaries[8]}"\n', encoding="utf-8")
            (src / "secrets.json").write_text(json.dumps({"apiKey": canaries[9]}) + "\n", encoding="utf-8")
            (src / "settings.xml").write_text(f"<config><password>{canaries[10]}</password></config>\n", encoding="utf-8")

            stdout_buf, stderr_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = cryptoguard.main(
                    ["scan", str(src), "--output-dir", str(out_dir), "--assessment-id", "c1-e2e"]
                )
            self.assertIn(rc, (0, 2))  # scan itself runs cleanly

            expected_files = [
                "findings.json",
                "findings.csv",
                "inventory.json",
                "inventory.csv",
                "cbom.json",
                "cbom.csv",
                "risk-register.json",
                "risk-register.csv",
                "security-report.json",
                "security-report.md",
                "security-report.html",
            ]
            for name in expected_files:
                fpath = out_dir / name
                self.assertTrue(fpath.is_file(), f"Missing generated artifact: {name}")

            combined_outputs = [stdout_buf.getvalue(), stderr_buf.getvalue()]
            for fpath in out_dir.rglob("*"):
                if fpath.is_file():
                    combined_outputs.append(fpath.read_text(encoding="utf-8"))

            joined = "\n".join(combined_outputs)
            for canary in canaries[:-2]:
                self.assertNotIn(canary, joined, f"Canary secret leaked into output: {canary}")

            # Verify structural algorithm names remain intact in CBOM/findings/reports
            cbom_txt = (out_dir / "cbom.json").read_text(encoding="utf-8")
            self.assertIn("AES", cbom_txt)

            # Verify external scanner adapters also mask embedded secrets cleanly
            schema = json.loads((REPO_ROOT / "schemas" / "finding.schema.json").read_text(encoding="utf-8"))
            semgrep_raw = {
                "version": "1.90.0",
                "results": [
                    {
                        "check_id": "custom.rule.ecb",
                        "path": "src/unsafe_ext.py",
                        "start": {"line": 2},
                        "end": {"line": 2},
                        "extra": {
                            "severity": "ERROR",
                            "lines": f"cipher = AES.new('{canaries[16]}', AES.MODE_ECB)",
                            "message": "ECB cipher mode used.",
                            "metadata": {"algorithm": "AES-128-ECB"},
                        },
                    }
                ],
                "errors": [],
            }
            norm_semgrep = normalize_findings.normalize_findings_data(
                semgrep_raw, "semgrep", schema, assessment_id="c1-semgrep"
            )
            self.assertNotIn(canaries[16], json.dumps(norm_semgrep))

            sarif_raw = {
                "version": "2.1.0",
                "runs": [
                    {
                        "tool": {"driver": {"name": "ext", "version": "1.0", "rules": []}},
                        "results": [
                            {
                                "ruleId": "ext.weak.cipher",
                                "level": "warning",
                                "message": {"text": "Weak cipher configuration."},
                                "locations": [
                                    {
                                        "physicalLocation": {
                                            "artifactLocation": {"uri": "src/ext.js"},
                                            "region": {
                                                "startLine": 1,
                                                "snippet": {
                                                    "text": f"crypto.createCipheriv('aes-128-ecb', '{canaries[17]}', null)"
                                                },
                                            },
                                        }
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
            norm_sarif = normalize_findings.normalize_findings_data(
                sarif_raw, "sarif", schema, assessment_id="c1-sarif"
            )
            self.assertNotIn(canaries[17], json.dumps(norm_sarif))

    def test_c1_multi_at_uri_redaction_preserves_host_and_masks_full_password(self) -> None:
        raw = 'DATABASE_URL="mongodb://svc_user:p@ss@w0rd@99@db.example.internal:27017/app?email=ops@example.com"'
        redacted, hits = redact_sensitive_output.redact_text(raw)
        self.assertGreaterEqual(hits, 1)
        self.assertNotIn("p@ss", redacted)
        self.assertNotIn("w0rd", redacted)
        self.assertNotIn("99", redacted)
        self.assertIn("mongodb://svc_user:[REDACTED]@db.example.internal:27017/app?email=ops@example.com", redacted)

    def test_h8_redact_cli_never_overwrites_accidentally(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inp = root / "secrets.txt"
            original = 'JWT_SECRET="CanaryCliOverwriteGuard99"\n'
            inp.write_text(original, encoding="utf-8")

            # 1. --input alone MUST fail and leave input untouched
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc_alone = redact_sensitive_output.main(["--input", str(inp)])
            self.assertEqual(rc_alone, 2)
            self.assertEqual(inp.read_text(encoding="utf-8"), original)

            # 2. Same path via relative traversal MUST fail unless --in-place
            sub_dir = root / "sub"
            sub_dir.mkdir(exist_ok=True)
            same_alias = sub_dir / ".." / "secrets.txt"
            with redirect_stderr(io.StringIO()):
                rc_same = redact_sensitive_output.main(["--input", str(inp), "--output", str(same_alias)])
            self.assertEqual(rc_same, 2)
            self.assertEqual(inp.read_text(encoding="utf-8"), original)

            ghost_alias = root / "nonexistent_sub" / ".." / "secrets.txt"
            with redirect_stderr(io.StringIO()):
                rc_ghost = redact_sensitive_output.main(["--input", str(inp), "--output", str(ghost_alias)])
            self.assertEqual(rc_ghost, 2)
            self.assertEqual(inp.read_text(encoding="utf-8"), original)

            # 3. --in-place combined with different --output MUST fail cleanly
            other = root / "other.txt"
            with redirect_stderr(io.StringIO()):
                rc_conflict = redact_sensitive_output.main(
                    ["--input", str(inp), "--output", str(other), "--in-place"]
                )
            self.assertEqual(rc_conflict, 2)
            self.assertFalse(other.exists())
            self.assertEqual(inp.read_text(encoding="utf-8"), original)

            # 4. --check MUST be non-destructive and exit 1 on secret detection
            with redirect_stdout(io.StringIO()):
                rc_check = redact_sensitive_output.main(["--input", str(inp), "--check"])
            self.assertEqual(rc_check, 1)
            self.assertEqual(inp.read_text(encoding="utf-8"), original)

            # 5. Distinct --output MUST write redacted output and leave input intact
            out = root / "redacted.txt"
            with redirect_stdout(io.StringIO()):
                rc_out = redact_sensitive_output.main(["--input", str(inp), "--output", str(out)])
            self.assertEqual(rc_out, 0)
            self.assertEqual(inp.read_text(encoding="utf-8"), original)
            self.assertNotIn("CanaryCliOverwriteGuard99", out.read_text(encoding="utf-8"))

            # 6. --in-place MUST explicitly authorize overwriting input
            with redirect_stdout(io.StringIO()):
                rc_in_place = redact_sensitive_output.main(["--input", str(inp), "--in-place"])
            self.assertEqual(rc_in_place, 0)
            self.assertNotIn("CanaryCliOverwriteGuard99", inp.read_text(encoding="utf-8"))

            # 7. Clean file --check MUST exit 0
            with redirect_stdout(io.StringIO()):
                rc_clean = redact_sensitive_output.main(["--input", str(inp), "--check"])
            self.assertEqual(rc_clean, 0)


if __name__ == "__main__":
    unittest.main()
