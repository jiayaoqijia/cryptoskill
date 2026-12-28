#!/usr/bin/env python3
"""Generate CycloneDX 1.6-structured CBOM JSON and CSV exports from validated inventory."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from _common import CRYPTOGUARD_VERSION, REPO_ROOT, load_json, save_json, utc_now_iso, validate_against_schema
from crypto_classifier import classify_algorithm
from redact_sensitive_output import redact_object, redact_text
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

_FORMULA_PREFIXES = ("=", "+", "-", "@")


def sanitize_csv_cell(value: Any) -> str:
    """Redact secrets and neutralize spreadsheet formula-injection payloads (H-6)."""
    raw = "" if value is None else str(value)
    redacted, _ = redact_text(raw)
    if not redacted:
        return ""
    stripped = redacted.lstrip(" \t\r\n\x00\x0b\x0c")
    first_ord = ord(redacted[0])
    if first_ord < 0x20 or stripped.startswith(_FORMULA_PREFIXES):
        return "'" + redacted
    return redacted


def _resolve_algorithm_family(algorithm: str, cls: Any) -> str:
    """Resolve standardized CBOM algorithm family without breaking composite signatures or PQC names (Finding 2)."""
    upper = (algorithm or "").upper()
    if "ML-KEM" in upper or "MLKEM" in upper:
        return "ML-KEM"
    if "ML-DSA" in upper or "MLDSA" in upper:
        return "ML-DSA"
    if "SLH-DSA" in upper or "SLHDSA" in upper:
        return "SLH-DSA"
    # Composite signatures, asymmetric primitives, KDFs, MACs, and 3DES keep their true family BEFORE hash substring matches.
    if cls.family and cls.family not in ("unknown", "SHA-2/SHA-3"):
        return cls.family
    if "SHA3-" in upper or "SHA-3" in upper:
        return "SHA-3"
    if any(tok in upper for tok in ("SHA-224", "SHA224", "SHA-256", "SHA256", "SHA-384", "SHA384", "SHA-512", "SHA512")):
        return "SHA-2"
    if "CHACHA20" in upper and "POLY1305" in upper:
        return "ChaCha20-Poly1305"
    if "CHACHA20" in upper:
        return "ChaCha20"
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
    if cls.family == "AES":
        eff_bits = key_bits or cls.classical_security_bits
        if eff_bits and eff_bits >= 256:
            return 5
        if eff_bits == 192:
            return 3
        if eff_bits == 128:
            return 1
        return None
    if cls.family in ("ChaCha20-Poly1305", "ChaCha20"):
        return 5
    if "SHA-512" in upper or "SHA512" in upper or "SHA3-512" in upper:
        return 5
    if "SHA-384" in upper or "SHA384" in upper or "SHA3-384" in upper:
        return 4
    if "SHA-256" in upper or "SHA256" in upper or "SHA3-256" in upper:
        return 2
    if "SHA-224" in upper or "SHA224" in upper or "SHA3-224" in upper:
        return 1
    return None


def _infer_classical_level(algorithm: str, key_bits: int | None, mode: str | None = None) -> int | None:
    cls = classify_algorithm(algorithm, key_size_bits=key_bits, mode=mode)
    return cls.classical_security_bits


_DETECTOR_HINT_NAMES = {
    "aead",
    "blockcipher",
    "hash",
    "pqc-kem",
    "pqc-sig",
    "os-csprng",
    "asymmetric",
    "argon2id",
    "hkdf",
    "scrypt",
    "cryptography/aead",
    "hmac",
}
_UNSPECIFIED_LIBRARY_VERSIONS = {"", "unknown", "detected-in-source", "unspecified", "n/a", "none"}


def _is_verified_library_component(lib_name: str, lib_ver: str) -> bool:
    """Return True only when implementation_library is a real library/package with a meaningful version (V4-M3)."""
    name_low = lib_name.strip().lower()
    ver_low = lib_ver.strip().lower()
    if not name_low or name_low in _DETECTOR_HINT_NAMES or name_low.startswith(("heuristic:", "detector:")):
        return False
    if ver_low in _UNSPECIFIED_LIBRARY_VERSIONS:
        return False
    return True


_CYCLONEDX_VALID_MODES = {"cbc", "ecb", "ccm", "gcm", "cfb", "ofb", "ctr", "other", "unknown"}


def validate_against_official_cyclonedx_schema(cbom: dict[str, Any], schema_path: Path | None = None) -> list[str]:
    """Validate CBOM JSON against official CycloneDX 1.6 schema when `jsonschema` and the schema file exist."""
    if schema_path is None or not schema_path.is_file():
        return []
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return []
    official_schema = load_json(schema_path)
    validator = jsonschema.Draft7Validator(official_schema)
    return [f"{list(err.path)}: {err.message}" for err in sorted(validator.iter_errors(cbom), key=lambda e: list(e.path))]


def build_cbom_from_inventory(inventory: dict[str, Any], *, timestamp: str | None = None) -> dict[str, Any]:
    """Convert validated canonical inventory into a CycloneDX 1.6-compliant CBOM strictly from redacted data."""
    redacted_inventory, _ = redact_object(inventory)
    ts = timestamp or utc_now_iso()
    assessment_id = redacted_inventory.get("assessment_id", "unknown")
    cbom_components: list[dict[str, Any]] = []
    lib_refs: dict[str, tuple[str, list[str]]] = {}

    for item in redacted_inventory.get("components", []):
        cid = item["component_id"]
        purpose = item["cryptographic_purpose"]
        algo = item["algorithm"]
        params = item.get("parameters", {})
        config = item.get("configuration", {})
        key_bits = params.get("key_size_bits")

        extra_alg_props: list[dict[str, str]] = []
        if purpose == "certificate":
            crypto_props: dict[str, Any] = {
                "assetType": "certificate",
                "certificateProperties": {
                    "subjectName": str(config.get("subject_name", item["component_name"])),
                    "issuerName": str(config.get("issuer_name", "unknown")),
                },
            }
        elif purpose == "transport-protocol":
            raw_proto = str(config.get("protocol_type", "tls")).lower()
            proto_type = raw_proto if raw_proto in ("tls", "ssh", "ipsec", "ike", "sstp", "wpa", "other", "unknown") else "other"
            crypto_props = {
                "assetType": "protocol",
                "protocolProperties": {
                    "type": proto_type,
                    "version": str(params.get("protocol_version") or config.get("version") or "unknown"),
                },
            }
        elif purpose == "key-material":
            raw_mtype = str(config.get("material_type", "secret-key")).lower()
            valid_mtypes = {
                "private-key", "public-key", "secret-key", "key", "ciphertext", "signature", "digest",
                "initialization-vector", "nonce", "seed", "salt", "shared-secret", "tag",
                "additional-data", "password", "credential", "token", "other", "unknown",
            }
            raw_state = str(config.get("state", "active")).lower()
            valid_states = {"pre-activation", "active", "suspended", "deactivated", "compromised", "destroyed"}
            mat_props: dict[str, Any] = {
                "type": raw_mtype if raw_mtype in valid_mtypes else "other",
                "state": raw_state if raw_state in valid_states else "active",
            }
            if isinstance(key_bits, int) and key_bits > 0:
                mat_props["size"] = key_bits
            crypto_props = {
                "assetType": "related-crypto-material",
                "relatedCryptoMaterialProperties": mat_props,
            }
        else:
            primitive, functions = _PURPOSE_TO_PRIMITIVE.get(purpose, ("other", ["other"]))
            cls_info = classify_algorithm(algo, key_size_bits=key_bits, mode=params.get("mode"), purpose=purpose)
            alg_family = _resolve_algorithm_family(algo, cls_info)
            extra_alg_props.append({"name": "cses:algorithm_family", "value": alg_family})
            alg_props: dict[str, Any] = {
                "primitive": primitive,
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
                raw_mode = str(params["mode"]).strip().lower()
                if raw_mode in _CYCLONEDX_VALID_MODES:
                    alg_props["mode"] = raw_mode
                else:
                    alg_props["mode"] = "other"
                    extra_alg_props.append({"name": "cses:mode", "value": raw_mode})
            classical_lvl = _infer_classical_level(algo, key_bits, params.get("mode"))
            if classical_lvl is not None:
                alg_props["classicalSecurityLevel"] = classical_lvl
            crypto_props = {
                "assetType": "algorithm",
                "algorithmProperties": alg_props,
            }

        hint_val = str(config.get("detector_hint") or item.get("implementation_library") or "").strip()
        bom_ref = f"crypto-{cid}"
        props_list = [
            {"name": "cses:algorithm", "value": algo},
            {"name": "cses:purpose", "value": purpose},
            {"name": "cses:language", "value": item["programming_language"]},
            {"name": "cses:associated_asset", "value": item["associated_asset"]},
            {"name": "cses:discovery_method", "value": item["discovery_method"]},
            {"name": "cses:confidence", "value": item["confidence"]},
            {"name": "cses:assessment_status", "value": item["assessment_status"]},
            *extra_alg_props,
        ]
        if hint_val:
            props_list.append({"name": "cses:implementation_hint", "value": hint_val})

        line_num = item.get("location", {}).get("line", 0)
        occ_entry: dict[str, Any] = {
            "location": f"{item['source_file']}:{line_num}",
            "additionalContext": item["evidence"].get("snippet_redacted", ""),
        }
        if isinstance(line_num, int) and line_num >= 1:
            occ_entry["line"] = line_num

        comp_entry: dict[str, Any] = {
            "type": "cryptographic-asset",
            "bom-ref": bom_ref,
            "name": item["component_name"],
            "cryptoProperties": crypto_props,
            "evidence": {
                "occurrences": [occ_entry],
            },
            "properties": props_list,
        }
        cbom_components.append(comp_entry)

        lib_name = str(item.get("implementation_library") or "").strip()
        lib_ver = str(item.get("library_version") or "").strip()
        if _is_verified_library_component(lib_name, lib_ver):
            lib_key = f"{lib_name}@{lib_ver}"
            if lib_key not in lib_refs:
                lib_ref_id = f"lib-{len(lib_refs) + 1:03d}"
                lib_refs[lib_key] = (lib_ref_id, [])
                # Ordinary library entries must NOT fabricate cryptoProperties
                cbom_components.append(
                    {
                        "type": "library",
                        "bom-ref": lib_ref_id,
                        "name": lib_name,
                        "version": lib_ver,
                    }
                )
            lib_refs[lib_key][1].append(bom_ref)

    dependencies = [
        {"ref": lib_ref_id, "provides": provided_refs}
        for _, (lib_ref_id, provided_refs) in sorted(lib_refs.items())
    ]

    # Redact components and dependencies BEFORE computing digest & serialNumber (V4-M7)
    redacted_components, _ = redact_object(cbom_components)
    redacted_dependencies, _ = redact_object(dependencies)

    # Deterministic content-derived UUIDv5 over canonical redacted CBOM payload
    canonical_digest = hashlib.sha256(
        json.dumps(
            {
                "assessment_id": assessment_id,
                "components": redacted_components,
                "dependencies": redacted_dependencies,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    serial_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"cryptoguard:cbom:{canonical_digest}"))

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
                {"name": "cses:content_sha256", "value": canonical_digest},
                {
                    "name": "cbom:validation_status",
                    "value": "locally-structured-not-yet-validated-against-official-cyclonedx-schema",
                },
            ],
        },
        "components": redacted_components,
        "dependencies": redacted_dependencies,
    }
    return cbom


def write_inventory_csv(inventory: dict[str, Any], csv_path: Path) -> None:
    """Export canonical inventory components to CSV with formula-injection protection (H-6)."""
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
                "component_id": sanitize_csv_cell(item["component_id"]),
                "component_name": sanitize_csv_cell(item["component_name"]),
                "algorithm": sanitize_csv_cell(item["algorithm"]),
                "cryptographic_purpose": sanitize_csv_cell(item["cryptographic_purpose"]),
                "implementation_library": sanitize_csv_cell(item["implementation_library"]),
                "library_version": sanitize_csv_cell(item["library_version"]),
                "programming_language": sanitize_csv_cell(item["programming_language"]),
                "source_file": sanitize_csv_cell(item["source_file"]),
                "location": sanitize_csv_cell(json.dumps(item["location"], separators=(",", ":"))),
                "configuration": sanitize_csv_cell(json.dumps(item["configuration"], separators=(",", ":"))),
                "parameters": sanitize_csv_cell(json.dumps(item["parameters"], separators=(",", ":"))),
                "associated_asset": sanitize_csv_cell(item["associated_asset"]),
                "evidence": sanitize_csv_cell(json.dumps(item["evidence"], separators=(",", ":"))),
                "discovery_method": sanitize_csv_cell(item["discovery_method"]),
                "confidence": sanitize_csv_cell(item["confidence"]),
                "assessment_status": sanitize_csv_cell(item["assessment_status"]),
                "timestamp": sanitize_csv_cell(item["timestamp"]),
            }
            writer.writerow(row)


def write_cbom_csv(cbom: dict[str, Any], csv_path: Path) -> None:
    """Export genuine CycloneDX-structured CBOM components to formula-safe CSV (H-6)."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "bom_ref",
        "component_type",
        "name",
        "version",
        "asset_type",
        "primitive",
        "algorithm_family",
        "parameter_set",
        "mode",
        "classical_security_level",
        "nist_quantum_security_level",
        "location",
        "validation_status",
        "serial_number",
    ]
    redacted_cbom, _ = redact_object(cbom)
    serial = redacted_cbom.get("serialNumber", "")
    meta_props = {
        p.get("name"): p.get("value")
        for p in ((redacted_cbom.get("metadata") or {}).get("properties") or [])
        if isinstance(p, dict)
    }
    val_status = meta_props.get("cbom:validation_status", "unvalidated")
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for comp in redacted_cbom.get("components", []):
            cp = comp.get("cryptoProperties") or {}
            alg = cp.get("algorithmProperties") or {}
            comp_props = {
                p.get("name"): p.get("value")
                for p in (comp.get("properties") or [])
                if isinstance(p, dict)
            }
            alg_family = alg.get("algorithmFamily") or comp_props.get("cses:algorithm_family", "")
            occs = (comp.get("evidence") or {}).get("occurrences") or []
            loc = occs[0].get("location", "") if occs else ""
            row = {
                "bom_ref": sanitize_csv_cell(comp.get("bom-ref", "")),
                "component_type": sanitize_csv_cell(comp.get("type", "")),
                "name": sanitize_csv_cell(comp.get("name", "")),
                "version": sanitize_csv_cell(comp.get("version", "")),
                "asset_type": sanitize_csv_cell(cp.get("assetType", "")),
                "primitive": sanitize_csv_cell(alg.get("primitive", "")),
                "algorithm_family": sanitize_csv_cell(alg_family),
                "parameter_set": sanitize_csv_cell(alg.get("parameterSetIdentifier", "")),
                "mode": sanitize_csv_cell(alg.get("mode", "")),
                "classical_security_level": sanitize_csv_cell(alg.get("classicalSecurityLevel", "")),
                "nist_quantum_security_level": sanitize_csv_cell(alg.get("nistQuantumSecurityLevel", "")),
                "location": sanitize_csv_cell(loc),
                "validation_status": sanitize_csv_cell(val_status),
                "serial_number": sanitize_csv_cell(serial),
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
    cbom = build_cbom_from_inventory(inventory)
    cbom_errors = validate_against_schema(cbom, cbom_schema)
    if cbom_errors:
        print("FAIL: generated CBOM failed local schema check:")
        for err in cbom_errors:
            print(f"  - {err}")
        return 1

    if args.format in ("json", "both"):
        out_json = args.output_dir / "cbom.json"
        save_json(out_json, cbom)
        print(f"Generated CBOM JSON (local structural subset validated): {out_json}")

    if args.format in ("csv", "both"):
        out_csv = args.output_dir / "cbom.csv"
        write_cbom_csv(cbom, out_csv)
        print(f"Generated CBOM CSV export: {out_csv}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
