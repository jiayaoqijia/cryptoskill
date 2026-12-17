"""Tests for NIST-aligned cryptographic and PQC classification engine."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import crypto_classifier  # noqa: E402
import generate_risk_report  # noqa: E402


class TestCryptoClassifier(unittest.TestCase):
    def test_ml_kem_parameter_sets_classified_as_recommended_pqc(self) -> None:
        c512 = crypto_classifier.classify_algorithm("ML-KEM-512")
        self.assertEqual(c512.status, "recommended")
        self.assertEqual(c512.nist_quantum_category, 1)
        self.assertFalse(c512.quantum_vulnerable)
        self.assertEqual(c512.quantum_exposure, "none")

        c768 = crypto_classifier.classify_algorithm("ML-KEM-768")
        self.assertEqual(c768.status, "recommended")
        self.assertEqual(c768.nist_quantum_category, 3)
        self.assertFalse(c768.quantum_vulnerable)
        self.assertEqual(c768.quantum_exposure, "none")

        c1024 = crypto_classifier.classify_algorithm("ML-KEM-1024")
        self.assertEqual(c1024.status, "recommended")
        self.assertEqual(c1024.nist_quantum_category, 5)
        self.assertFalse(c1024.quantum_vulnerable)
        self.assertEqual(c1024.quantum_exposure, "none")

    def test_ml_kem_768_not_classified_as_exposed_in_pqc_readiness(self) -> None:
        inv = {
            "components": [
                {
                    "component_name": "KEM Key Exchange",
                    "algorithm": "ML-KEM-768",
                    "cryptographic_purpose": "key-exchange",
                },
                {
                    "component_name": "Classical ECDHE",
                    "algorithm": "X25519",
                    "cryptographic_purpose": "key-exchange",
                },
            ]
        }
        pqc = generate_risk_report._summarize_pqc_readiness(inv, [])
        self.assertIn("KEM Key Exchange", pqc["pqc_or_hybrid_detected"])
        self.assertNotIn("KEM Key Exchange", pqc["key_establishment_exposed"])
        self.assertIn("Classical ECDHE", pqc["key_establishment_exposed"])

    def test_symmetric_aes_gcm_and_ecb_distinguished_from_pqc_categories(self) -> None:
        gcm = crypto_classifier.classify_algorithm("AES-256-GCM", key_size_bits=256, mode="GCM")
        self.assertEqual(gcm.status, "recommended")
        self.assertEqual(gcm.classical_security_bits, 256)
        self.assertIsNone(gcm.nist_quantum_category)  # Do not conflate key size with PQC category

        ecb = crypto_classifier.classify_algorithm("AES-128-ECB", key_size_bits=128, mode="ECB")
        self.assertEqual(ecb.status, "misconfigured_mode")
        self.assertEqual(ecb.quantum_exposure, "none")

    def test_rsa_ecc_deprecated_and_unknown_algorithms(self) -> None:
        rsa1024 = crypto_classifier.classify_algorithm("RSA-1024", key_size_bits=1024, purpose="digital-signature")
        self.assertEqual(rsa1024.status, "broken")
        self.assertTrue(rsa1024.quantum_vulnerable)

        ecc256 = crypto_classifier.classify_algorithm("ECDSA P-256", purpose="digital-signature")
        self.assertEqual(ecc256.classical_security_bits, 128)
        self.assertTrue(ecc256.quantum_vulnerable)
        self.assertEqual(ecc256.quantum_exposure, "medium_signature_migration")

        des = crypto_classifier.classify_algorithm("DES")
        self.assertEqual(des.status, "broken")

        unknown = crypto_classifier.classify_algorithm("ProprietaryVaultCipherV9")
        self.assertEqual(unknown.status, "manual_review")
        self.assertIsNone(unknown.classical_security_bits)
        self.assertIsNone(unknown.nist_quantum_category)
        self.assertEqual(unknown.quantum_exposure, "unknown")


if __name__ == "__main__":
    unittest.main()
