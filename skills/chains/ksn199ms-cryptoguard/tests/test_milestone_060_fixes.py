"""Milestone 0.6.0 regression tests: H1 (inventory discovery), H2 (CycloneDX 1.6 CBOM), M2 & M3 (classifier)."""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import crypto_classifier  # noqa: E402
import generate_cbom  # noqa: E402
import scanner_engine  # noqa: E402


class TestMilestone060Fixes(unittest.TestCase):
    def test_h1_broadened_crypto_inventory_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "crypto_mix.py").write_text(
                "\n".join(
                    [
                        "from cryptography.hazmat.primitives.asymmetric import ec, ed25519, ed448, x25519, x448, dsa, dh",
                        "from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC",
                        "import hashlib, hmac, bcrypt",
                        "priv_ec = ec.generate_private_key(ec.SECP256R1())",
                        "sig_ed = ed25519.Ed25519PrivateKey.generate()",
                        "sig_ed448 = ed448.Ed448PrivateKey.generate()",
                        "kx_x = x25519.X25519PrivateKey.generate()",
                        "kx_x448 = x448.X448PrivateKey.generate()",
                        "dh_p = dh.generate_parameters(generator=2, key_size=2048)",
                        "dsa_k = dsa.generate_private_key(key_size=2048)",
                        "h_mac = hmac.new(key_var, b'msg', hashlib.sha256).digest()",
                        "h_512 = hashlib.sha512(b'data').hexdigest()",
                        "h_md5 = hashlib.md5(b'legacy').hexdigest()",
                        "b_hash = bcrypt.hashpw(b'pw', bcrypt.gensalt(12))",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (root / "cbc_mode.js").write_text(
                "const crypto = require('crypto');\n"
                "const c = crypto.createCipheriv('aes-256-cbc', kVar, iv);\n",
                encoding="utf-8",
            )
            res = scanner_engine.scan_target(root, assessment_id="h1-inv")
            algos = {c["algorithm"] for c in res["inventory"]["components"]}
            for expected in (
                "ECDSA",
                "Ed25519",
                "Ed448",
                "X25519",
                "X448",
                "DH",
                "DSA",
                "HMAC-SHA256",
                "SHA-512",
                "MD5",
                "bcrypt",
                "AES-256-CBC",
            ):
                self.assertIn(expected, algos, f"Missing inventory item for {expected}: got {sorted(algos)}")

    def test_h2_cbom_conforms_strictly_to_cyclonedx_16_rules(self) -> None:
        sample_inv = _common.load_json(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json")
        # Include ChaCha20-Poly1305 & protocol & cert components to test edge mode normalization
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            src.mkdir()
            (src / "aead.py").write_text(
                "from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305\n"
                "def f(k, n, d): return ChaCha20Poly1305(k).encrypt(n, d, None)\n",
                encoding="utf-8",
            )
            scan_res = scanner_engine.scan_target(src, assessment_id="h2-scan")
            cbom_schema = _common.load_json(REPO_ROOT / "schemas" / "cbom.schema.json")

            for inv_doc in (sample_inv, scan_res["inventory"]):
                cbom = generate_cbom.build_cbom_from_inventory(inv_doc, timestamp="2026-12-24T12:00:00Z")
                errors = _common.validate_against_schema(cbom, cbom_schema)
                self.assertEqual(errors, [], f"CBOM failed strict schema validation: {errors}")
                for comp in cbom["components"]:
                    cp = comp.get("cryptoProperties") or {}
                    alg = cp.get("algorithmProperties") or {}
                    self.assertNotIn("algorithmFamily", alg, "Invalid CycloneDX 1.6 field algorithmFamily present")
                    if comp["type"] == "cryptographic-asset" and cp.get("assetType") == "algorithm":
                        prop_names = {p["name"] for p in comp.get("properties", [])}
                        self.assertIn("cses:algorithm_family", prop_names)

            csv_path = Path(tmp) / "cbom.csv"
            generate_cbom.write_cbom_csv(generate_cbom.build_cbom_from_inventory(sample_inv), csv_path)
            with csv_path.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertTrue(any(r["algorithm_family"] for r in rows))

    def test_m2_new_algorithm_families_dh_dsa_ed448_x448(self) -> None:
        ed448 = crypto_classifier.classify_algorithm("Ed448", purpose="digital-signature")
        self.assertEqual(ed448.family, "ECC")
        self.assertEqual(ed448.classical_security_bits, 224)
        self.assertTrue(ed448.quantum_vulnerable)
        self.assertEqual(ed448.quantum_exposure, "medium_signature_migration")

        x448 = crypto_classifier.classify_algorithm("X448", purpose="key-exchange")
        self.assertEqual(x448.family, "ECC")
        self.assertEqual(x448.classical_security_bits, 224)
        self.assertEqual(x448.quantum_exposure, "high_hndl")

        dsa_1024 = crypto_classifier.classify_algorithm("DSA-1024", key_size_bits=1024)
        self.assertEqual(dsa_1024.family, "DSA")
        self.assertEqual(dsa_1024.status, "broken")

        dsa_2048 = crypto_classifier.classify_algorithm("DSA-2048", key_size_bits=2048)
        self.assertEqual(dsa_2048.family, "DSA")
        self.assertEqual(dsa_2048.status, "deprecated")

        dh_1024 = crypto_classifier.classify_algorithm("DH-1024", key_size_bits=1024)
        self.assertEqual(dh_1024.family, "DH")
        self.assertEqual(dh_1024.status, "broken")
        self.assertEqual(dh_1024.quantum_exposure, "high_hndl")

        dh_2048 = crypto_classifier.classify_algorithm("Diffie-Hellman-2048", key_size_bits=2048)
        self.assertEqual(dh_2048.family, "DH")
        self.assertEqual(dh_2048.status, "legacy")

    def test_m3_compound_algorithms_parsed_before_sha_substrings(self) -> None:
        pbkdf2_sha1 = crypto_classifier.classify_algorithm("PBKDF2-HMAC-SHA1")
        self.assertEqual(pbkdf2_sha1.family, "PBKDF2")
        self.assertEqual(pbkdf2_sha1.primitive_type, "kdf")
        self.assertEqual(pbkdf2_sha1.status, "legacy")

        hmac_sha256 = crypto_classifier.classify_algorithm("HMAC-SHA256")
        self.assertEqual(hmac_sha256.family, "HMAC")
        self.assertEqual(hmac_sha256.primitive_type, "mac")
        self.assertEqual(hmac_sha256.status, "recommended")

        sha512_256 = crypto_classifier.classify_algorithm("SHA-512/256")
        self.assertEqual(sha512_256.family, "SHA-2/SHA-3")
        self.assertEqual(sha512_256.classical_security_bits, 128)
        self.assertEqual(sha512_256.status, "recommended")

        sha512_224 = crypto_classifier.classify_algorithm("SHA-512/224")
        self.assertEqual(sha512_224.family, "SHA-2/SHA-3")
        self.assertEqual(sha512_224.classical_security_bits, 112)


if __name__ == "__main__":
    unittest.main()
