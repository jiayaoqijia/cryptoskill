#!/usr/bin/env python3
"""Generate CycloneDX 1.6-structured CBOM JSON and CSV exports from validated inventory."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from _common import CRYPTOGUARD_VERSION, REPO_ROOT, load_json, save_json, utc_now_iso, validate_against_schema
from crypto_classifier import classify_algorithm
from redact_sensitive_output import redact_object
from validate_inventory import validate_inventory_data


_PURPOSE_TO_PRIMITIVE = {
    "authenticated-encryption": ("ae", ["encrypt", "decrypt"]),
    "encryption": ("block-cipher", ["encrypt", "decrypt"]),
    "hashing": ("hash", ["digest"]),
    "digital-signature": ("signature", ["sign", "verify"]),
    "key-exchange": ("key-agree", ["keygen"]),
    "key-encapsulation": ("kem", ["encapsulate", "decapsulate"]),
    "key-derivation": ("kdf", ["keyderive"]),
    "random-generation": ("drbg", ["generate"]),
    "message-authentication": ("mac", ["tag", "verify"]),
}


def _resolve_algorithm_family(algorithm: str, cls: Any) -> str:
    """Resolve standardized CBOM algorithm family without breaking hyphenated PQC names."""
    upper = (algorithm or "").upper()
    if "ML-KEM" in upper or "MLKEM" in upper:
        return "ML-KEM"
    if "ML-DSA" in upper or "MLDSA" in upper:
        return "ML-DSA"
    if "SLH-DSA" in upper or "SLHDSA" in upper:
        return "SLH-DSA"
    if "SHA3-" in upper or "SHA-3" in upper:
        return "SHA-3"
    if "SHA-256" in upper or "SHA256" in upper or "SHA-384" in upper or "SHA384" in upper or "SHA-512" in upper or "SHA512" in upper:
        return "SHA-2"
    if "CHACHA20" in upper:
        return "ChaCha20-Poly1305"
    if cls.family and cls.family != "unknown":
        return cls.family
    return algorithm or "unknown"


def _infer_nist_quantum_level(algorithm: str, key_bits: int | None, mode: str | None = None) -> int | None:
    """Infer CycloneDX 1.6 nistQuantumSecurityLevel (0..5) per NIST PQC / IR 8547 baselines."""
    cls = classify_algorithm(algorithm, key_size_bits=key_bits, mode=mode)
    if cls.nist_quantum_category is not None:
        return cls.nist_quantum_category
    if cls.status in ("broken", "deprecated", "misconfigured_mode") or cls.quantum_vulnerable is True:
        return 0
    upper = (algorithm or "").upper()
    # Symmetric AEAD / AES classical equivalents under NIST PQC Security Categories 1/3/5
    if cls.family == "AES":
        eff_bits = key_bits or cls.classical_security_bits
        if eff_bits and eff_bits >= 256:
            return 5
        if eff_bits == 192:
            return 3
        if eff_bits == 128:
            return 1
        return None
    if cls.family == "ChaCha20-Poly1305":
        return 5
    # Collision-resistant hash benchmarks under NIST PQC Categories 2/4/5
    if "SHA-512" in upper or "SHA512" in upper or "SHA3-512" in upper:
        return 5
    if "SHA-384" in upper or "SHA384" in upper or "SHA3-384" in upper:
        return 4
    if "SHA-256" in upper or "SHA256" in upper or "SHA3-256" in upper:
        return 2
    return None


def _infer_classical_level(algorithm: str, key_bits: int | None, mode: str | None = None) -> int | None:
    cls = classify_algorithm(algorithm, key_size_bits=key_bits, mode=mode)
    return cls.classical_security_bits


def build_cbom_from_inventory(inventory: dict[str, Any], *, timestamp: str | None = None) -> dict[str, Any]:
    """Convert validated canonical inventory into a CycloneDX 1.6-structured CBOM object."""
    ts = timestamp or utc_now_iso()
    assessment_id = inventory.get("assessment_id", "unknown")
    cbom_components: list[dict[str, Any]] = []
    lib_refs: dict[str, tuple[str, list[str]]] = {}

    for item in inventory.get("components", []):
        cid = item["component_id"]
        purpose = item["cryptographic_purpose"]
        algo = item["algorithm"]
        params = item.get("parameters", {})
        config = item.get("configuration", {})
        key_bits = params.get("key_size_bits")

        if purpose == "certificate":
            crypto_props: dict[str, Any] = {
                "assetType": "certificate",
                "certificateProperties": {
                    "subjectName": str(config.get("subject_name", item["component_name"])),
                    "issuerName": str(config.get("issuer_name", "unknown")),
                },
            }
        elif purpose == "transport-protocol":
            crypto_props = {
                "assetType": "protocol",
                "protocolProperties": {
                    "type": str(config.get("protocol_type", "tls")),
                    "version": str(params.get("protocol_version") or config.get("version") or "unknown"),
                },
            }
        elif purpose == "key-material":
            crypto_props = {
                "assetType": "related-crypto-material",
                "relatedCryptoMaterialProperties": {
                    "type": str(config.get("material_type", "secret-key")),
                    "size": int(key_bits) if isinstance(key_bits, int) else 0,
                    "state": str(config.get("state", "active")),
                },
            }
        else:
            primitive, functions = _PURPOSE_TO_PRIMITIVE.get(purpose, ("other", ["other"]))
            cls_info = classify_algorithm(algo, key_size_bits=key_bits, mode=params.get("mode"), purpose=purpose)
            alg_props: dict[str, Any] = {
                "primitive": primitive,
                "algorithmFamily": _resolve_algorithm_family(algo, cls_info),
                "cryptoFunctions": functions,
            }
            q_lvl = _infer_nist_quantum_level(algo, key_bits, params.get("mode"))
            if q_lvl is not None:
                alg_props["nistQuantumSecurityLevel"] = q_lvl
            if key_bits:
                alg_props["parameterSetIdentifier"] = str(key_bits)
            elif params.get("parameter_set"):
                alg_props["parameterSetIdentifier"] = str(params["parameter_set"])
            if params.get("mode"):
                alg_props["mode"] = str(params["mode"])
            classical_lvl = _infer_classical_level(algo, key_bits, params.get("mode"))
            if classical_lvl is not None:
                alg_props["classicalSecurityLevel"] = classical_lvl
            crypto_props = {
                "assetType": "algorithm",
                "algorithmProperties": alg_props,
            }

        bom_ref = f"crypto-{cid}"
        comp_entry: dict[str, Any] = {
            "type": "cryptographic-asset",
            "bom-ref": bom_ref,
            "name": item["component_name"],
            "cryptoProperties": crypto_props,
            "evidence": {
                "occurrences": [
                    {
                        "location": f"{item['source_file']}:{item.get('location', {}).get('line', 0)}",
                        "additionalContext": item["evidence"].get("snippet_redacted", ""),
                    }
                ]
            },
            "properties": [
                {"name": "cses:algorithm", "value": algo},
                {"name": "cses:purpose", "value": purpose},
                {"name": "cses:language", "value": item["programming_language"]},
                {"name": "cses:associated_asset", "value": item["associated_asset"]},
                {"name": "cses:discovery_method", "value": item["discovery_method"]},
                {"name": "cses:confidence", "value": item["confidence"]},
                {"name": "cses:assessment_status", "value": item["assessment_status"]},
            ],
        }
        cbom_components.append(comp_entry)

        lib_name = item["implementation_library"]
        lib_ver = item.get("library_version") or "unknown"
        lib_key = f"{lib_name}@{lib_ver}"
        if lib_key not in lib_refs:
            lib_ref_id = f"lib-{len(lib_refs) + 1:03d}"
            lib_refs[lib_key] = (lib_ref_id, [])
            cbom_components.append(
                {
                    "type": "library",
                    "bom-ref": lib_ref_id,
                    "name": lib_name,
                    "version": lib_ver,
                    "cryptoProperties": {
                        "assetType": "related-crypto-material",
                        "relatedCryptoMaterialProperties": {"type": "other"},
                    },
                }
            )
        lib_refs[lib_key][1].append(bom_ref)

    dependencies = [
        {"ref": lib_ref_id, "provides": provided_refs}
        for _, (lib_ref_id, provided_refs) in sorted(lib_refs.items())
    ]

    serial_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"cses:{assessment_id}:{len(cbom_components)}"))
    cbom = {
        "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{serial_uuid}",
        "version": 1,
        "metadata": {
            "timestamp": ts,
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "name": "cryptoguard",
                        "version": CRYPTOGUARD_VERSION,
                    }
                ]
            },
            "properties": [
                {"name": "cses:assessment_id", "value": assessment_id},
                {
                    "name": "cbom:validation_status",
                    "value": "locally-structured-not-yet-validated-against-official-cyclonedx-schema",
                },
            ],
        },
        "components": cbom_components,
        "dependencies": dependencies,
    }
    redacted_cbom, _ = redact_object(cbom)
    return redacted_cbom


def write_inventory_csv(inventory: dict[str, Any], csv_path: Path) -> None:
    """Export canonical inventory components to CSV preserving all core fields."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "component_id",
        "component_name",
        "algorithm",
        "cryptographic_purpose",
        "implementation_library",
        "library_version",
        "programming_language",
        "source_file",
        "location",
        "configuration",
        "parameters",
        "associated_asset",
        "evidence",
        "discovery_method",
        "confidence",
        "assessment_status",
        "timestamp",
    ]
    redacted_inv, _ = redact_object(inventory)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for item in redacted_inv.get("components", []):
            row = {
                "component_id": item["component_id"],
                "component_name": item["component_name"],
                "algorithm": item["algorithm"],
                "cryptographic_purpose": item["cryptographic_purpose"],
                "implementation_library": item["implementation_library"],
                "library_version": item["library_version"],
                "programming_language": item["programming_language"],
                "source_file": item["source_file"],
                "location": json.dumps(item["location"], separators=(",", ":")),
                "configuration": json.dumps(item["configuration"], separators=(",", ":")),
                "parameters": json.dumps(item["parameters"], separators=(",", ":")),
                "associated_asset": item["associated_asset"],
                "evidence": json.dumps(item["evidence"], separators=(",", ":")),
                "discovery_method": item["discovery_method"],
                "confidence": item["confidence"],
                "assessment_status": item["assessment_status"],
                "timestamp": item["timestamp"],
            }
            writer.writerow(row)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate CBOM JSON and CSV from validated inventory.")
    parser.add_argument("--inventory", required=True, type=Path, help="Validated canonical inventory JSON.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output directory for cbom.json / cbom.csv.")
    parser.add_argument("--format", choices=["json", "csv", "both"], default="both", help="Output format.")
    parser.add_argument(
        "--inventory-schema",
        type=Path,
        default=REPO_ROOT / "schemas" / "inventory.schema.json",
    )
    parser.add_argument(
        "--cbom-schema",
        type=Path,
        default=REPO_ROOT / "schemas" / "cbom.schema.json",
    )
    args = parser.parse_args(argv)

    try:
        inventory = load_json(args.inventory)
        inv_schema = load_json(args.inventory_schema)
        cbom_schema = load_json(args.cbom_schema)
    except Exception as exc:
        print(f"FAIL: could not load input files: {exc}", file=sys.stderr)
        return 2

    inv_errors = validate_inventory_data(inventory, inv_schema)
    if inv_errors:
        print("FAIL: input inventory is invalid:")
        for err in inv_errors:
            print(f"  - {err}")
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.format in ("json", "both"):
        cbom = build_cbom_from_inventory(inventory)
        cbom_errors = validate_against_schema(cbom, cbom_schema)
        if cbom_errors:
            print("FAIL: generated CBOM failed local schema check:")
            for err in cbom_errors:
                print(f"  - {err}")
            return 1
        out_json = args.output_dir / "cbom.json"
        save_json(out_json, cbom)
        print(f"Generated CBOM JSON (local structural subset validated): {out_json}")

    if args.format in ("csv", "both"):
        out_csv = args.output_dir / "cbom.csv"
        write_inventory_csv(inventory, out_csv)
        print(f"Generated CBOM CSV inventory: {out_csv}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
