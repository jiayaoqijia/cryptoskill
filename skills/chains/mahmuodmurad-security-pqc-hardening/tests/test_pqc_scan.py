# pqc-scan: ignore-file
"""Regression tests for scripts/pqc_scan.py. Run: python -m unittest discover -s tests -v"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import pqc_scan  # noqa: E402

# Built by concatenation so secret scanners don't flag this test file.
PEM_PRIV = "-----BEGIN " + "PRIVATE KEY-----\nMIIBVAIBADANBgkqhkiG9w0BAQEFAASCAT4wggE6AgEAAkEA\n-----END " + "PRIVATE KEY-----\n"

# Not a real key: built from parts so secret scanners (GitHub push protection) do not flag the fixture.
FAKE_TOKEN = "sk" + "_live_" + "abcdefghijklmnopqrstuvwxyz0123456789ABCD"

FIXTURES = {
    "app/crypto.py": (
        "from cryptography.hazmat.primitives.asymmetric import rsa, padding\n"
        "key = rsa.generate_private_key(public_exponent=65537, key_size=2048)\n"
        "ct = key.public_key().encrypt(data, padding.OAEP(mgf, algo, None))\n"
        "token_sig = hashlib.md5(secret).hexdigest()\n"
        "etag = hashlib.md5(body).hexdigest()\n"
        "session_token = random.random()\n"
        "from cryptography.hazmat.primitives.asymmetric import mlkem\n"
    ),
    "server.js": (
        "const ecdh = crypto.createECDH('prime256v1');\n"
        "https.createServer({ ecdhCurve: 'prime256v1', minVersion: 'TLSv1' });\n"
        "jwt.verify(t, key, { algorithms: ['none'] });\n"
        "const x = require('crystals-kyber');\n"
    ),
    "deploy/nginx.conf": (
        "ssl_protocols TLSv1.2 TLSv1.3;\n"
        "ssl_ecdh_curve X25519:prime256v1;\n"
        "ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;\n"
    ),
    "deploy/nginx-pq.conf": "ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1;\n",
    "deploy/sshd_config": "KexAlgorithms curve25519-sha256,diffie-hellman-group14-sha256\n",
    "deploy/sshd_pq_config": "KexAlgorithms mlkem768x25519-sha256,curve25519-sha256\n",
    "main.go": "//go:debug tlsmlkem=0\npackage main\n",
    "config.yml": "api_key: " + FAKE_TOKEN + " # aes-128-cbc\n",
    "keys/server.key": PEM_PRIV,
    ".env": "DB_PASSWORD=hunter2\n",
    ".env.example": "DB_PASSWORD=\n",
    "package.json": '{ "dependencies": { "node-rsa": "^1.1.1", "express": "^5.0.0" } }\n',
    "Cargo.toml": '[package]\ndescription = "a ring buffer"\n[dependencies]\nx25519-dalek = "2"\n',
    "requirements.txt": "cryptography>=48\nrequests==2.32\n",
    "Services/Crypto.cs": "var sessionToken = new Random().Next();\n",
    "tests/test_x.py": "from Crypto.Cipher import DES3\n",
    "vendor/lib/rsa_util.py": "RSA.Create()\n",
    "docs/README.md": "We used Kyber768 in 2023.\n",
    "app/ignored.py": "rc4 = ARC4.new(key)\n",
}


class ScannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.tmp.name
        for rel, content in FIXTURES.items():
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(content)
        with open(os.path.join(root, ".pqcignore"), "w", encoding="utf-8") as fh:
            fh.write("app/ignored.py  # legacy decrypt-only path, accepted until 2027-06\n")
        cls.root = root
        cls.findings, cls.stats = pqc_scan.scan(root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rules_at(self, path):
        return {f.rule for f in self.findings if f.path == path}

    def find(self, rule, path):
        return [f for f in self.findings if f.rule == rule and f.path == path]

    def test_rsa_and_pq_detected(self):
        r = self.rules_at("app/crypto.py")
        self.assertIn("rsa-encryption", r)
        self.assertIn("rsa-signatures", r)
        self.assertIn("pq-present", r)

    def test_md5_escalates_only_in_security_context(self):
        sev = {f.line: f.severity for f in self.find("md5", "app/crypto.py")}
        self.assertEqual(sev[4], "critical")
        self.assertEqual(sev[5], "low")

    def test_insecure_random_needs_context(self):
        self.assertEqual([f.line for f in self.find("insecure-random", "app/crypto.py")], [6])

    def test_node_findings(self):
        r = self.rules_at("server.js")
        for rule in ("ecdh-dh", "tls-groups-pinned", "legacy-tls", "jwt-alg-none", "prestandard-pq"):
            self.assertIn(rule, r)

    def test_tls_group_pin_suppressed_when_pq_present(self):
        self.assertTrue(self.find("tls-groups-pinned", "deploy/nginx.conf"))
        self.assertFalse(self.find("tls-groups-pinned", "deploy/nginx-pq.conf"))

    def test_cipher_suite_lines_are_not_key_usage(self):
        lines = {f.line for f in self.findings if f.path == "deploy/nginx.conf" and f.rule in ("ec-signatures", "ecdh-dh", "rsa-signatures")}
        self.assertNotIn(3, lines)

    def test_tls12_13_line_not_flagged_as_legacy(self):
        self.assertFalse(self.find("legacy-tls", "deploy/nginx.conf"))

    def test_ssh_kex(self):
        self.assertTrue(self.find("ssh-kex-pinned", "deploy/sshd_config"))
        self.assertFalse(self.find("ssh-kex-pinned", "deploy/sshd_pq_config"))

    def test_go_godebug(self):
        self.assertTrue(self.find("go-pq-disabled", "main.go"))

    def test_secrets_redacted(self):
        text = json.dumps([f.snippet for f in self.findings])
        self.assertNotIn(FAKE_TOKEN[:20], text)
        self.assertNotIn("hunter2", text)
        self.assertNotIn("MIIBVAIBADANBgkqhkiG9w0BAQEFAASCAT4", text)

    def test_key_and_env_files_reported_without_content(self):
        key = [f for f in self.findings if f.path == "keys/server.key"]
        self.assertEqual(key[0].rule, "key-file")
        self.assertEqual(key[0].severity, "high")
        self.assertEqual(self.rules_at(".env"), {"env-file"})
        self.assertFalse(self.rules_at(".env.example"))

    def test_dependencies(self):
        deps = [f for f in self.findings if f.rule == "dependency"]
        self.assertTrue(any("node-rsa" in f.title for f in deps))
        self.assertFalse(any("express" in f.title for f in deps))

    def test_tests_vendor_docs_skipped_by_default(self):
        paths = {f.path for f in self.findings}
        self.assertFalse(any(p.startswith(("tests/", "vendor/", "docs/")) for p in paths))
        more, _ = pqc_scan.scan(self.root, include_tests=True, include_vendor=True, include_docs=True)
        more_paths = {f.path for f in more}
        self.assertIn("tests/test_x.py", more_paths)
        self.assertIn("vendor/lib/rsa_util.py", more_paths)
        self.assertIn("docs/README.md", more_paths)

    def test_dependency_matching_is_anchored(self):
        cargo = [f.title for f in self.findings if f.path == "Cargo.toml"]
        self.assertIn("Dependency 'x25519-dalek'", cargo)
        self.assertNotIn("Dependency 'ring'", cargo)
        reqs = [f.title for f in self.findings if f.path == "requirements.txt"]
        self.assertIn("Dependency 'cryptography'", reqs)

    def test_pins_reported_once(self):
        self.assertFalse(self.find("ec-signatures", "deploy/nginx.conf"))
        self.assertFalse(self.find("ecdh-dh", "deploy/nginx.conf"))
        self.assertFalse(self.find("ecdh-dh", "deploy/sshd_config"))
        server_js_line2 = {f.rule for f in self.findings if f.path == "server.js" and f.line == 2}
        self.assertEqual(server_js_line2, {"tls-groups-pinned", "legacy-tls"})

    def test_redaction_keeps_code_readable(self):
        snippet = self.find("insecure-random", "Services/Crypto.cs")[0].snippet
        self.assertIn("new Random()", snippet)
        self.assertEqual(pqc_scan.redact('password = "hunter2"'), "password = <redacted>")

    def test_pqcignore(self):
        self.assertFalse(self.rules_at("app/ignored.py"))

    def test_every_finding_maps_to_skill_rules(self):
        for f in self.findings:
            self.assertTrue(f.skill_rules, f.rule)

    def test_cli_formats_and_exit_codes(self):
        for fmt in ("markdown", "json", "text"):
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = pqc_scan.main([self.root, "--format", fmt])
            self.assertEqual(code, 0)
            self.assertTrue(buf.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(pqc_scan.main([self.root, "--fail-on", "critical"]), 1)
        with tempfile.TemporaryDirectory() as empty, redirect_stdout(io.StringIO()):
            self.assertEqual(pqc_scan.main([empty, "--fail-on", "low"]), 0)
        with self.assertRaises(SystemExit) as cm, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            pqc_scan.main([os.path.join(self.root, "nope")])
        self.assertEqual(cm.exception.code, 2)

    def test_json_is_valid(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            pqc_scan.main([self.root, "--format", "json"])
        doc = json.loads(buf.getvalue())
        self.assertEqual(doc["stats"]["files_scanned"], self.stats["files_scanned"])


if __name__ == "__main__":
    unittest.main()
