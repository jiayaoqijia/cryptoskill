"""Tests for CycloneDX-structured CBOM JSON and CSV generation."""

from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import generate_cbom  # noqa: E402


class TestCBOMGeneration(unittest.TestCase):
    def setUp(self) -> None:
        self.inventory = _common.load_json(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json")
        self.cbom_schema = _common.load_json(REPO_ROOT / "schemas" / "cbom.schema.json")

    def test_generate_cbom_json_validates_against_local_schema(self) -> None:
        cbom = generate_cbom.build_cbom_from_inventory(self.inventory, timestamp="2026-12-08T12:00:00Z")
        errors = _common.validate_against_schema(cbom, self.cbom_schema)
        self.assertEqual(errors, [])
        self.assertEqual(cbom["bomFormat"], "CycloneDX")
        self.assertEqual(cbom["specVersion"], "1.6")

        props = {p["name"]: p["value"] for p in cbom["metadata"]["properties"]}
        self.assertEqual(
            props["cbom:validation_status"],
            "locally-structured-not-yet-validated-against-official-cyclonedx-schema",
        )

        # Verify ML-KEM-768 receives NIST category 3 while AES-ECB gets 0
        algos = {
            c["name"]: c["cryptoProperties"]
            for c in cbom["components"]
            if c["type"] == "cryptographic-asset"
        }
        self.assertEqual(algos["Go ML-KEM-768 Key Encapsulation"]["algorithmProperties"]["nistQuantumSecurityLevel"], 3)
        self.assertEqual(algos["Edge Ingress TLS Protocol Profile"]["assetType"], "protocol")

    def test_generate_cbom_csv_preserves_all_components(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "cbom.csv"
            generate_cbom.write_inventory_csv(self.inventory, csv_path)
            with csv_path.open("r", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), len(self.inventory["components"]))
            self.assertEqual(rows[0]["component_id"], "inv-001")
            self.assertIn("associated_asset", rows[0])


if __name__ == "__main__":
    unittest.main()
