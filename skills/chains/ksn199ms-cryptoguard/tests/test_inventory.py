"""Tests for canonical cryptographic inventory validation."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import _common  # noqa: E402
import validate_inventory  # noqa: E402


class TestInventoryValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = _common.load_json(REPO_ROOT / "schemas" / "inventory.schema.json")
        self.sample = _common.load_json(REPO_ROOT / "examples" / "sample-inventory" / "sample-inventory.json")

    def test_sample_inventory_passes(self) -> None:
        errors = validate_inventory.validate_inventory_data(self.sample, self.schema)
        self.assertEqual(errors, [])

    def test_duplicate_component_id_fails(self) -> None:
        broken = copy.deepcopy(self.sample)
        broken["components"][1]["component_id"] = broken["components"][0]["component_id"]
        errors = validate_inventory.validate_inventory_data(broken, self.schema)
        self.assertTrue(any("duplicate component_id" in e for e in errors))

    def test_unredacted_secret_in_inventory_fails(self) -> None:
        broken = copy.deepcopy(self.sample)
        broken["components"][0]["evidence"]["snippet_redacted"] = 'api_key = "synthetic_exposed_secret_value"'
        errors = validate_inventory.validate_inventory_data(broken, self.schema)
        self.assertTrue(any("unredacted secret" in e for e in errors))

    def test_missing_required_field_fails(self) -> None:
        broken = copy.deepcopy(self.sample)
        del broken["components"][0]["algorithm"]
        errors = validate_inventory.validate_inventory_data(broken, self.schema)
        self.assertTrue(any("algorithm" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
