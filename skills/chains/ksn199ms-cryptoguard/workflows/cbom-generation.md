# Workflow: CBOM Generation and Validation (Module 5)

**Load references:** [references/cbom-specification.md](../references/cbom-specification.md).

## 1. Prerequisites
Ensure discovery outputs are assembled into a canonical inventory conforming to [schemas/inventory.schema.json](../schemas/inventory.schema.json) with all secret values redacted.

## 2. Deterministic Execution Steps
1. **Validate the canonical inventory:**
   ```bash
   python scripts/validate_inventory.py --inventory inventory.json
   ```
2. **Generate CBOM outputs (JSON + CSV):**
   ```bash
   python scripts/generate_cbom.py --inventory inventory.json --findings findings.json --format both --output-dir out/
   ```
3. **Validate local CBOM structure:**
   Verify `out/cbom.json` passes [schemas/cbom.schema.json](../schemas/cbom.schema.json) (integrated in `validate_skill.py` and unit tests).

## 3. Conformance & Transparency Rule
- Record `coverage_limitations` accurately in both canonical inventory and CBOM metadata.
- **Do NOT claim full official CycloneDX conformance** unless `out/cbom.json` is additionally validated against the official CycloneDX JSON schema (`http://cyclonedx.org/schema/bom-1.6.schema.json` or `bom-1.7.schema.json`). Without external official schema verification, describe the output accurately as *"CycloneDX 1.6-structured CBOM validated against local subset schema"*.
