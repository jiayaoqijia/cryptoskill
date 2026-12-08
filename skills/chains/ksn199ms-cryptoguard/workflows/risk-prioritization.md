# Workflow: Risk Assessment and Prioritization (Module 6)

**Load references:** [references/risk-assessment.md](../references/risk-assessment.md), [references/reporting-guidelines.md](../references/reporting-guidelines.md).

## 1. Normalize All Evidence Inputs
Convert scanner outputs (`semgrep`, `sarif`, `sslyze`, or manual canonical JSON) into the unified finding model:
```bash
python scripts/normalize_findings.py --format <semgrep|sarif|sslyze|canonical> --input raw.json --output findings.json
```

## 2. Score Across Five Independent Axes
Verify every finding specifies:
- `severity`: `critical` | `high` | `medium` | `low` | `informational` | `needs_investigation`
- `business_priority`: `p0_immediate` | `p1_urgent` | `p2_planned` | `p3_monitor` | `informational`
- `quantum_exposure`: `high_hndl` | `medium_signature_migration` | `low_symmetric_halving` | `none` | `unknown`
- `confidence`: `high` | `medium` | `low`
- `remediation_complexity`: `low` | `medium` | `high` | `architectural`
- `verification_status`: `verified` | `suspected` | `needs_investigation` | `resolved` | `not_tested`
- `assessment_rationale`: Clear explanation of exploitability, exposure, business impact, and data lifetime.

**CVSS Guardrail:** Do NOT generate synthetic CVSS scores. Include CVSS only when an evidenced CVE/vulnerability vector actually applies.

## 3. Generate Prioritized Risk Register & Report
```bash
python scripts/generate_risk_report.py \
  --findings findings.json \
  --inventory inventory.json \
  --scope scope.yaml \
  --output-dir reports/ \
  --audience combined
```
Review `reports/risk-register.csv` and `reports/security-report.md` to confirm `verified` vulnerabilities rank separately from `suspected` patterns awaiting confirmation.
