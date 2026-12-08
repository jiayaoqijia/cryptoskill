# Cryptographic Bill of Materials (CBOM) Specification Reference

## 1. Standards Basis

- **CycloneDX Specification v1.6 & v1.7 (ECMA-424):** Native Cryptographic Bill of Materials (`cryptoProperties`) support.
  - Official Schema URLs: `http://cyclonedx.org/schema/bom-1.6.schema.json` and `http://cyclonedx.org/schema/bom-1.7.schema.json`
  - Official Repository: `https://github.com/CycloneDX/specification`
- **Canonical Internal Data Model:** Defined in `schemas/inventory.schema.json`, capturing source/config provenance that CycloneDX alone may normalize at a higher abstraction level.

> **Conformance Rule:** Generating JSON with `"bomFormat": "CycloneDX"` and `"specVersion": "1.6"` produces a *CycloneDX-structured* CBOM. **Do not claim full CycloneDX standard conformance** unless the generated JSON has been validated against the official CycloneDX JSON schema (`bom-1.6.schema.json` or `bom-1.7.schema.json`). Local validation with `schemas/cbom.schema.json` checks only our structural subset.

## 2. Canonical Internal Model vs. CycloneDX `cryptoProperties`

| Canonical Inventory Field (`inventory.schema.json`) | CycloneDX 1.6 CBOM Mapping | Notes |
|---|---|---|
| `component_id` | `components[].bom-ref` | Unique deterministic reference ID |
| `component_name` | `components[].name` | Human-readable component/algorithm name |
| `algorithm` + `parameters` | `cryptoProperties.algorithmProperties` | `primitive`, `algorithmFamily`, `parameterSetIdentifier`, `mode`, `classicalSecurityLevel`, `nistQuantumSecurityLevel` |
| `cryptographic_purpose` | `algorithmProperties.primitive` + `cryptoFunctions` | Maps `authenticated-encryption` -> `ae`, `hashing` -> `hash`, `key-encapsulation` -> `kem`, etc. |
| `implementation_library` + `library_version` | Linked `library` component + `dependencies[].provides` | Shows which library supplies the algorithm |
| `source_file` + `location` + `evidence` | `components[].evidence` + `properties[]` | Preserves file path, line number, redacted match |
| `configuration` (TLS/protocol) | `cryptoProperties.protocolProperties` | `assetType: "protocol"`, `type: "tls"`, `version`, `cipherSuites` |
| X.509 Certificate metadata | `cryptoProperties.certificateProperties` | `assetType: "certificate"`, `subjectName`, `issuerName`, validity, refs |
| Keys / Secrets / Nonces | `cryptoProperties.relatedCryptoMaterialProperties` | `assetType: "related-crypto-material"`, `type`, `size`, `state` (never store raw secret material!) |
| `discovery_method`, `confidence`, `assessment_status`, `timestamp` | `components[].properties[]` (`cses:*`) | Preserves audit provenance cleanly |

## 3. Required CBOM Output Formats

1. **JSON (`scripts/generate_cbom.py --format json`):** CycloneDX 1.6-structured JSON conforming to `schemas/cbom.schema.json`, recording validation status (`cbom:validation_status`) transparently in `metadata.properties`.
2. **CSV (`scripts/generate_cbom.py --format csv`):** Flat engineering inventory table preserving all 17 canonical fields for spreadsheet triage, compliance teams, and diff tracking.
3. **Combined (`--format both`):** Generates both `.json` and `.csv` atomically from one validated canonical inventory.
