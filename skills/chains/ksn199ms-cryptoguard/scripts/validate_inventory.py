#!/usr/bin/env python3
"""Validate canonical cryptographic inventories against inventory.schema.json."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, validate_against_schema
from redact_sensitive_output import redact_object


def validate_inventory_data(inventory: Any, schema: dict[str, Any]) -> list[str]:
    """Validate structure, uniqueness of component IDs, and secret redaction."""
    errors = validate_against_schema(inventory, schema)
    if errors or not isinstance(inventory, dict):
        return errors or ["Inventory must be a JSON object."]

    seen_ids: set[str] = set()
    for idx, comp in enumerate(inventory.get("components", [])):
        cid = comp.get("component_id")
        if cid in seen_ids:
            errors.append(f"$.components[{idx}].component_id: duplicate component_id {cid!r}")
        if isinstance(cid, str):
            seen_ids.add(cid)

    _, secret_hits = redact_object(inventory)
    if secret_hits > 0:
        errors.append(f"Inventory contains {secret_hits} unredacted secret/key pattern(s); run redact_sensitive_output.py first.")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a canonical cryptographic inventory JSON file.")
    parser.add_argument("--inventory", required=True, type=Path, help="Path to inventory JSON.")
    parser.add_argument(
        "--schema",
        type=Path,
        default=REPO_ROOT / "schemas" / "inventory.schema.json",
        help="Path to inventory JSON schema.",
    )
    args = parser.parse_args(argv)

    try:
        inventory = load_json(args.inventory)
        schema = load_json(args.schema)
    except Exception as exc:
        print(f"FAIL: could not load inventory or schema: {exc}", file=sys.stderr)
        return 2

    errors = validate_inventory_data(inventory, schema)
    if errors:
        print("INVENTORY VALIDATION FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    count = len(inventory.get("components", []))
    print(f"INVENTORY VALIDATION PASSED: {count} component(s) verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
