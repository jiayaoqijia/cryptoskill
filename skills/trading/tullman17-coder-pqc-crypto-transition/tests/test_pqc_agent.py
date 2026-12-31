#!/usr/bin/env python3
"""Unit and sandboxed --root integration tests for pqc_agent.py."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = KIT_DIR / "scripts" / "pqc_agent.py"
SNAPSHOT = KIT_DIR / "data" / "nist-crypto-status-snapshot.json"

sys.path.insert(0, str(KIT_DIR / "scripts"))
import pqc_agent  # noqa: E402


class TestNistCatalog(unittest.TestCase):
    def test_snapshot_loads_78_records_and_key_ids(self):
        self.assertTrue(SNAPSHOT.is_file(), f"Missing snapshot: {SNAPSHOT}")
        cat = pqc_agent.NistCatalog.load(SNAPSHOT)
        self.assertEqual(cat.schema_version, "0.3.0")
        self.assertEqual(len(cat.records), 78)
        for rid in ("dsa", "ecdh", "ecdsa", "eddsa", "ffdh", "ml-kem", "ml-dsa", "slh-dsa"):
            summary = cat.summarize_record(rid)
            self.assertTrue(summary["found"], f"Missing record {rid}")
            brief = cat.status_brief(rid)
            self.assertIn(f"NIST:{rid}", brief)


class TestSyntheticRootAuditAndApply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="pqc_test_")
        self.root = Path(self.tmp.name) / "rootfs"
        self.state = Path(self.tmp.name) / "state"
        self.app = Path(self.tmp.name) / "app"
        self.root.mkdir()
        self.app.mkdir()
        self._stage_vulnerable_root()

    def tearDown(self):
        self.tmp.cleanup()

    def _stage_vulnerable_root(self):
        # SSH daemon config with disallowed DSA, SHA-1 DH, and deprecated P-256
        ssh_dir = self.root / "etc" / "ssh"
        ssh_dir.mkdir(parents=True)
        (ssh_dir / "sshd_config").write_text(
            "HostKeyAlgorithms ssh-dss,ecdsa-sha2-nistp256\n"
            "KexAlgorithms diffie-hellman-group14-sha1,ecdh-sha2-nistp256\n",
            encoding="utf-8",
        )
        # SSH moduli with 1536, 2048, and 4096-bit entries
        self.orig_moduli = (
            "# mock moduli\n"
            "20260101000000 2 6 100 1536 2 AABBCC\n"
            "20260101000000 2 6 100 2048 2 DDEEFF\n"
            "20260101000000 2 6 100 4096 2 112233\n"
        )
        (ssh_dir / "moduli").write_text(self.orig_moduli, encoding="utf-8")

        # Mock SSH host/user public keys
        (ssh_dir / "ssh_host_dsa_key.pub").write_text("ssh-dss AAAAB3NzaC1kc3MAAACBAPmockdsa host-dsa\n", encoding="utf-8")
        (ssh_dir / "ssh_host_ed25519_key.pub").write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAmocked25519 host-ed\n", encoding="utf-8")
        (ssh_dir / "ssh_host_ecdsa256_key.pub").write_text("ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTY= host-p256\n", encoding="utf-8")
        (ssh_dir / "ssh_host_ecdsa384_key.pub").write_text("ecdsa-sha2-nistp384 AAAAE2VjZHNhLXNoYTItbmlzdHAzODQ= host-p384\n", encoding="utf-8")
        (ssh_dir / "ssh_host_mldsa_key.pub").write_text("ssh-mldsa44-ed25519 AAAAmockmldsa host-pq\n", encoding="utf-8")

        # Nginx with TLSv1.1, pinned prime256v1:X25519, and X9.42 DH params
        nginx_dir = self.root / "etc" / "nginx"
        nginx_dir.mkdir(parents=True)
        (nginx_dir / "dhparam_x942.pem").write_text(
            "-----" + "BEGIN X9.42 DH PARAMETERS-----\nMIIBAw==\n-----" + "END X9.42 DH PARAMETERS-----\n",
            encoding="utf-8",
        )
        (nginx_dir / "nginx.conf").write_text(
            "server {\n"
            "  ssl_protocols TLSv1.1 TLSv1.2;\n"
            "  ssl_ecdh_curve prime256v1:X25519;\n"
            "  ssl_dhparam /etc/nginx/dhparam_x942.pem;\n"
            "}\n",
            encoding="utf-8",
        )
        # Separate hybrid-good nginx config to confirm no false positive on X25519MLKEM768
        (nginx_dir / "hybrid-ok.conf").write_text(
            "server {\n"
            "  ssl_protocols TLSv1.3;\n"
            "  ssl_ecdh_curve X25519MLKEM768:secp384r1;\n"
            "}\n",
            encoding="utf-8",
        )

        # IPsec with IKEv2 Group 24 (modp2048s256)
        (self.root / "etc" / "ipsec.conf").write_text(
            "conn tunnel1\n"
            "  ike=aes256-sha256-modp2048s256!\n",
            encoding="utf-8",
        )

        # WireGuard missing PresharedKey
        wg_dir = self.root / "etc" / "wireguard"
        wg_dir.mkdir(parents=True)
        (wg_dir / "wg0.conf").write_text(
            "[Interface]\nPrivateKey = fake\n[Peer]\nPublicKey = fakepub\nEndpoint = 1.2.3.4:51820\n",
            encoding="utf-8",
        )

        # Generate real X.509 certs (P-256 and P-384) via openssl
        cert_dir = self.root / "etc" / "ssl" / "private"
        cert_dir.mkdir(parents=True)
        if shutil.which("openssl"):
            for name, curve in (("leaf_p256", "prime256v1"), ("leaf_p384", "secp384r1")):
                key_p = cert_dir / f"{name}.key"
                crt_p = cert_dir / f"{name}.crt"
                subprocess.run(
                    [
                        "openssl", "req", "-x509", "-newkey", "ec",
                        "-pkeyopt", f"ec_paramgen_curve:{curve}",
                        "-nodes", "-keyout", str(key_p), "-out", str(crt_p),
                        "-days", "30", "-subj", f"/CN={name}.test",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

        # App workspace with pairing library and deprecated ECC/JOSE usage
        (self.app / "package.json").write_text(
            json.dumps({"name": "demo", "dependencies": {"@chainsafe/blst": "^0.1.0"}}),
            encoding="utf-8",
        )
        (self.app / "auth.py").write_text(
            'ALG = "ES256"\nfrom cryptography.hazmat.primitives.asymmetric import ec\nk = ec.generate_private_key(ec.SECP256R1())\n',
            encoding="utf-8",
        )

        # Avoid real ssh_host_ecdsa384_key blocking host key creation test
        (ssh_dir / "ssh_host_ecdsa384_key.pub").unlink()
        (ssh_dir / "ssh_host_mldsa_key.pub").unlink()
        # Put P-384 and ML-DSA in user authorized_keys/id_ files so we test classification too
        user_ssh = self.root / "home" / "agent" / ".ssh"
        user_ssh.mkdir(parents=True)
        (user_ssh / "id_ecdsa_p384.pub").write_text("ecdsa-sha2-nistp384 AAAAE2VjZHNhLXNoYTItbmlzdHAzODQ= user-p384\n", encoding="utf-8")
        (user_ssh / "id_mldsa.pub").write_text("ssh-mldsa44-ed25519 AAAAmockmldsa user-pq\n", encoding="utf-8")
        (user_ssh / "authorized_keys").write_text(
            "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAmocked25519 ak-ed\n"
            "ssh-mldsa65 AAAAmockmldsa65 ak-pq\n",
            encoding="utf-8",
        )

    def test_check_detects_critical_high_medium_and_ok(self):
        json_out = Path(self.tmp.name) / "report.json"
        rc = subprocess.call(
            [
                sys.executable, str(SCRIPT), "--check",
                "--root", str(self.root),
                "--scan-dir", str(self.app),
                "--json-out", str(json_out),
            ],
            stdout=subprocess.DEVNULL,
        )
        self.assertEqual(rc, 0)
        report = json.loads(json_out.read_text(encoding="utf-8"))
        findings = report["findings"]

        def has(sev, substr):
            return any(
                f["severity"] == sev and substr.lower() in (f["title"] + " " + f["detail"] + " " + f["target"]).lower()
                for f in findings
            )

        # CRITICAL tier checks
        self.assertTrue(has("CRITICAL", "ssh-dss"))
        self.assertTrue(has("CRITICAL", "modp2048s256"))
        self.assertTrue(has("CRITICAL", "x9.42"))
        self.assertTrue(has("CRITICAL", "blst"))
        self.assertTrue(has("CRITICAL", "tlsv1.1"))
        self.assertTrue(has("CRITICAL", "moduli"))

        # HIGH tier checks
        self.assertTrue(has("HIGH", "ssh-ed25519"))
        self.assertTrue(has("HIGH", "ecdsa-sha2-nistp256"))
        self.assertTrue(has("HIGH", "prime256v1:x25519"))
        self.assertTrue(has("HIGH", "es256"))
        self.assertTrue(has("HIGH", "wireguard"))
        if shutil.which("openssl"):
            self.assertTrue(has("HIGH", "leaf_p256.crt"))

        # MEDIUM interim P-384 checks
        self.assertTrue(has("MEDIUM", "user-p384") or has("MEDIUM", "id_ecdsa_p384.pub"))
        if shutil.which("openssl"):
            self.assertTrue(has("MEDIUM", "leaf_p384.crt"))

        # OK PQ hybrid checks & no false positive on hybrid-ok.conf
        self.assertTrue(has("OK", "ml-dsa") or has("OK", "mldsa"))
        self.assertFalse(
            any(
                f["severity"] in ("CRITICAL", "HIGH") and "hybrid-ok.conf" in f["target"]
                for f in findings
            )
        )

    def test_strict_exit_returns_2_on_critical(self):
        rc = subprocess.call(
            [sys.executable, str(SCRIPT), "--check", "--strict-exit", "--root", str(self.root), "--scan-dir", str(self.app)],
            stdout=subprocess.DEVNULL,
        )
        self.assertEqual(rc, 2)

    def test_apply_and_rollback_restore_cleanly(self):
        rc_apply = subprocess.call(
            [
                sys.executable, str(SCRIPT), "--apply",
                "--root", str(self.root),
                "--state-dir", str(self.state),
            ],
            stdout=subprocess.DEVNULL,
        )
        self.assertEqual(rc_apply, 0)

        # Backup manifest exists
        manifests = list((self.state / "backups").glob("*/manifest.json"))
        self.assertEqual(len(manifests), 1)

        # Hardening drop-ins written without ssh-dss or nistp256
        sshd_dropin = self.root / "etc" / "ssh" / "sshd_config.d" / "99-pqc-hardening.conf"
        ssh_dropin = self.root / "etc" / "ssh" / "ssh_config.d" / "99-pqc-hardening.conf"
        self.assertTrue(sshd_dropin.is_file())
        self.assertTrue(ssh_dropin.is_file())
        for p in (sshd_dropin, ssh_dropin):
            body = p.read_text(encoding="utf-8")
            self.assertNotIn("ssh-dss", body)
            self.assertNotIn("nistp256", body)
            self.assertIn("mlkem768x25519-sha256", body)

        # Moduli filtered to 4096-bit only
        moduli_path = self.root / "etc" / "ssh" / "moduli"
        filtered = moduli_path.read_text(encoding="utf-8")
        self.assertNotIn("1536", filtered)
        self.assertNotIn("2048", filtered)
        self.assertIn("4096", filtered)

        # Interim P-384 host key generated
        if shutil.which("ssh-keygen"):
            self.assertTrue((self.root / "etc" / "ssh" / "ssh_host_ecdsa384_key").is_file())
            self.assertTrue((self.root / "etc" / "ssh" / "ssh_host_ecdsa384_key.pub").is_file())

        # Nginx snippet created with approved curves
        ng_snip = self.root / "etc" / "nginx" / "snippets" / "pqc-tls.conf"
        self.assertTrue(ng_snip.is_file())
        self.assertIn("secp384r1", ng_snip.read_text(encoding="utf-8"))

        # Rollback latest
        rc_rb = subprocess.call(
            [
                sys.executable, str(SCRIPT), "--rollback", "latest",
                "--root", str(self.root),
                "--state-dir", str(self.state),
            ],
            stdout=subprocess.DEVNULL,
        )
        self.assertEqual(rc_rb, 0)

        # Original moduli restored byte-for-byte; created files removed
        self.assertEqual(moduli_path.read_text(encoding="utf-8"), self.orig_moduli)
        self.assertFalse(sshd_dropin.exists())
        self.assertFalse(ssh_dropin.exists())
        self.assertFalse(ng_snip.exists())
        if shutil.which("ssh-keygen"):
            self.assertFalse((self.root / "etc" / "ssh" / "ssh_host_ecdsa384_key").exists())
            self.assertFalse((self.root / "etc" / "ssh" / "ssh_host_ecdsa384_key.pub").exists())


if __name__ == "__main__":
    unittest.main()
