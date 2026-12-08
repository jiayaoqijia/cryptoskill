#!/usr/bin/env python3
"""Generate prioritized risk registers and evidence-backed security reports.

Reads validated findings, optional inventory, optional scope manifest, and
optional verification results. Never invents findings or unverified CVSS scores.
"""

from __future__ import annotations

import argparse
import csv
import html
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, load_yaml_or_json, save_json, utc_now_iso, validate_against_schema
from redact_sensitive_output import redact_object


_SEVERITY_WEIGHT = {
    "critical": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
    "needs_investigation": 4,
    "informational": 5,
}
_VERIFICATION_WEIGHT = {
    "verified": 0,
    "suspected": 1,
    "needs_investigation": 2,
    "not_tested": 3,
    "resolved": 4,
}
_PRIORITY_WEIGHT = {
    "p0_immediate": 0,
    "p1_urgent": 1,
    "p2_planned": 2,
    "p3_monitor": 3,
    "informational": 4,
}


def build_risk_register(findings_doc: dict[str, Any], *, timestamp: str | None = None) -> dict[str, Any]:
    """Build deterministic prioritized risk register from normalized findings."""
    ts = timestamp or utc_now_iso()
    findings = list(findings_doc.get("findings", []))
    counts = {
        "total": len(findings),
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "informational": 0,
        "needs_investigation": 0,
    }
    for f in findings:
        sev = f.get("severity", "needs_investigation")
        if sev in counts:
            counts[sev] += 1

    sorted_findings = sorted(
        findings,
        key=lambda f: (
            _VERIFICATION_WEIGHT.get(f.get("verification_status", "needs_investigation"), 9),
            _SEVERITY_WEIGHT.get(f.get("severity", "needs_investigation"), 9),
            _PRIORITY_WEIGHT.get(f.get("business_priority", "p2_planned"), 9),
            f.get("finding_id", ""),
        ),
    )

    prioritized = []
    for rank, f in enumerate(sorted_findings, start=1):
        prioritized.append(
            {
                "priority_rank": rank,
                "finding_id": f["finding_id"],
                "title": f["title"],
                "severity": f["severity"],
                "business_priority": f["business_priority"],
                "quantum_exposure": f["quantum_exposure"],
                "confidence": f["confidence"],
                "remediation_complexity": f["remediation_complexity"],
                "verification_status": f["verification_status"],
                "rationale": f["assessment_rationale"],
                "recommended_action": f["recommended_fix"],
            }
        )

    register = {
        "schema_version": "1.0.0",
        "generated_at": ts,
        "assessment_id": findings_doc.get("assessment_id", "crypto-assessment"),
        "summary_counts": counts,
        "prioritized_risks": prioritized,
    }
    redacted, _ = redact_object(register)
    return redacted


def _summarize_pqc_readiness(inventory: dict[str, Any] | None, findings: list[dict[str, Any]]) -> dict[str, Any]:
    components = inventory.get("components", []) if inventory else []
    ke_vulnerable = [c["component_name"] for c in components if c.get("cryptographic_purpose") == "key-exchange" and "MLKEM" not in c.get("algorithm", "").upper()]
    sig_vulnerable = [c["component_name"] for c in components if c.get("cryptographic_purpose") == "digital-signature" and "ML-DSA" not in c.get("algorithm", "").upper() and "SLH-DSA" not in c.get("algorithm", "").upper()]
    pqc_present = [c["component_name"] for c in components if any(k in c.get("algorithm", "").upper() for k in ("ML-KEM", "MLKEM", "ML-DSA", "SLH-DSA"))]
    hndl_findings = [f["finding_id"] for f in findings if f.get("quantum_exposure") == "high_hndl"]

    return {
        "key_establishment_exposed": ke_vulnerable,
        "digital_signatures_exposed": sig_vulnerable,
        "pqc_or_hybrid_detected": pqc_present,
        "high_hndl_finding_ids": hndl_findings,
        "overall_statement": (
            "Partial hybrid/PQC support detected; full organizational quantum-safety requires upgrading remaining key establishment, certificates, signatures, and dependencies."
            if pqc_present
            else "No standardized PQC algorithms observed in supplied inventory; prioritize hybrid key exchange (RFC 10024 X25519MLKEM768) for long-lived confidential transit."
        ),
    }


def build_report_data(
    *,
    findings_doc: dict[str, Any],
    register: dict[str, Any],
    inventory: dict[str, Any] | None = None,
    scope: dict[str, Any] | None = None,
    verification_doc: dict[str, Any] | None = None,
    audience: str = "combined",
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Assemble structured evidence-backed report conforming to report.schema.json."""
    ts = timestamp or utc_now_iso()
    findings = findings_doc.get("findings", [])
    counts = register["summary_counts"]
    verified_count = sum(1 for f in findings if f.get("verification_status") == "verified")
    suspected_count = sum(1 for f in findings if f.get("verification_status") in ("suspected", "needs_investigation"))

    exec_summary = (
        f"Assessment {findings_doc.get('assessment_id')} recorded {counts['total']} cryptographic finding(s): "
        f"{counts['critical']} critical, {counts['high']} high, {counts['medium']} medium, {counts['low']} low, "
        f"and {counts['needs_investigation']} needing investigation. "
        f"{verified_count} finding(s) are verified and {suspected_count} remain suspected/unconfirmed patterns."
    )

    limitations = list(inventory.get("coverage_limitations", [])) if inventory else []
    if not scope:
        limitations.append("No scope manifest supplied; coverage restricted to supplied static artifacts.")
    elif not scope.get("constraints", {}).get("allow_network_scanning", False):
        limitations.append("Offline assessment only; live TLS handshakes and remote endpoints were NOT TESTED.")

    verification_results = verification_doc.get("checks", []) if verification_doc else [
        {
            "check_id": f["finding_id"],
            "command": f.get("verification_method", "manual verification"),
            "status": "NOT TESTED",
            "notes": "No post-remediation verification artifact supplied.",
        }
        for f in findings
    ]

    report = {
        "schema_version": "1.0.0",
        "report_id": f"report-{findings_doc.get('assessment_id', 'crypto')}",
        "generated_at": ts,
        "audience": audience,
        "executive_summary": exec_summary,
        "assessment_scope": scope or {"mode": "artifact-only", "notes": "No external scope manifest provided."},
        "methodology": [
            "Scope & authorization verification",
            "Cryptographic asset discovery and inventory modeling",
            "Contextual code/TLS/PKI security analysis",
            "Multi-axis risk scoring without fabricated CVSS values",
            "Post-quantum cryptography (PQC) six-domain readiness review",
        ],
        "tools_and_versions": findings_doc.get("tool_versions", {"skill_scripts": "0.1.0"}),
        "cryptographic_inventory_summary": {
            "total_components": len(inventory.get("components", [])) if inventory else 0,
            "cbom_validation_note": "Structured internal inventory; verify against official CycloneDX bom-1.6.schema.json before claiming formal CycloneDX conformance.",
        },
        "security_findings": findings,
        "risk_prioritization": register,
        "pqc_readiness_assessment": _summarize_pqc_readiness(inventory, findings),
        "remediation_recommendations": [
            {
                "finding_id": r["finding_id"],
                "priority_rank": r["priority_rank"],
                "recommended_action": r["recommended_action"],
                "complexity": r["remediation_complexity"],
            }
            for r in register.get("prioritized_risks", [])
        ],
        "verification_results": verification_results,
        "coverage_limitations": limitations or ["None explicitly recorded; verify language and runtime boundaries."],
        "residual_risks": [
            "Suspected static findings require contextual reachability confirmation.",
            "Classical asymmetric primitives remain vulnerable to future CRQC capabilities until migrated per NIST IR 8547.",
        ],
        "references": [
            "NIST FIPS 203 (ML-KEM, Aug 2024)",
            "NIST FIPS 204 (ML-DSA, Aug 2024)",
            "NIST FIPS 205 (SLH-DSA, Aug 2024)",
            "NIST SP 800-227 & NIST IR 8547",
            "IETF RFC 8446, RFC 8996, RFC 9325, RFC 9954, RFC 10024",
        ],
    }
    redacted, _ = redact_object(report)
    return redacted


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render structured report JSON to clean Markdown."""
    counts = report["risk_prioritization"]["summary_counts"]
    lines = [
        "# Cryptographic Security Assessment Report",
        "",
        f"**Report ID:** `{report['report_id']}`  ",
        f"**Generated At:** `{report['generated_at']}`  ",
        f"**Audience:** `{report['audience']}`",
        "",
        "## 1. Executive Summary",
        report["executive_summary"],
        "",
        f"- **Severity Counts:** Critical={counts['critical']}, High={counts['high']}, Medium={counts['medium']}, Low={counts['low']}, Needs Investigation={counts['needs_investigation']}",
        "",
        "## 2. Assessment Scope",
        f"- **Environment / Mode:** `{report['assessment_scope'].get('environment', report['assessment_scope'].get('mode', 'unspecified'))}`",
        "",
        "## 3. Methodology",
        *[f"- {step}" for step in report["methodology"]],
        "",
        "## 4. Tools and Versions",
        *[f"- `{tool}`: `{ver}`" for tool, ver in report["tools_and_versions"].items()],
        "",
        "## 5. Cryptographic Inventory Summary",
        f"- **Total Inventoried Components:** {report['cryptographic_inventory_summary']['total_components']}",
        f"- **Schema Note:** {report['cryptographic_inventory_summary']['cbom_validation_note']}",
        "",
        "## 6. Security Findings",
    ]

    if not report["security_findings"]:
        lines.append("_No findings recorded in supplied dataset._")
    else:
        for f in report["security_findings"]:
            lines.extend([
                f"### {f['finding_id']}: {f['title']}",
                f"- **Classification / Status:** `{f['classification']}` (`{f['verification_status']}`)",
                f"- **Location:** `{f['file']}:{f['line']}`",
                f"- **Severity / Priority / Confidence:** `{f['severity']}` / `{f['business_priority']}` / `{f['confidence']}`",
                f"- **Quantum Exposure:** `{f['quantum_exposure']}`",
                f"- **Why It Matters:** {f['why_it_matters']}",
                f"- **Evidence (Redacted):** `{f['evidence']}`",
                f"- **Recommended Fix:** {f['recommended_fix']}",
                f"- **Verification Method:** {f['verification_method']}",
                "",
            ])

    lines.extend([
        "## 7. Prioritized Risk Register",
        "| Rank | ID | Title | Severity | Status | Quantum | Complexity |",
        "|---:|---|---|---|---|---|---|",
        *[
            f"| {r['priority_rank']} | {r['finding_id']} | {r['title']} | {r['severity']} | {r['verification_status']} | {r['quantum_exposure']} | {r['remediation_complexity']} |"
            for r in report["risk_prioritization"]["prioritized_risks"]
        ],
        "",
        "## 8. Post-Quantum Cryptography (PQC) Readiness Assessment",
        f"- **Assessment:** {report['pqc_readiness_assessment']['overall_statement']}",
        f"- **Exposed Key Establishment:** {', '.join(report['pqc_readiness_assessment']['key_establishment_exposed']) or 'None observed in inventory'}",
        f"- **Exposed Digital Signatures:** {', '.join(report['pqc_readiness_assessment']['digital_signatures_exposed']) or 'None observed in inventory'}",
        "",
        "## 9. Remediation Recommendations",
        *[
            f"{rec['priority_rank']}. **{rec['finding_id']}** ({rec['complexity']}): {rec['recommended_action']}"
            for rec in report["remediation_recommendations"]
        ],
        "",
        "## 10. Verification Results",
        "| Check ID | Status | Command / Procedure | Notes |",
        "|---|---|---|---|",
        *[
            f"| {v.get('check_id')} | **{v.get('status', 'NOT TESTED')}** | `{v.get('command', '')}` | {v.get('notes', '')} |"
            for v in report["verification_results"]
        ],
        "",
        "## 11. Coverage Limitations",
        *[f"- {lim}" for lim in report["coverage_limitations"]],
        "",
        "## 12. Residual Risks",
        *[f"- {rr}" for rr in report["residual_risks"]],
        "",
        "## 13. References",
        *[f"- {ref}" for ref in report["references"]],
        "",
    ])
    return "\n".join(lines)


def render_html_report(report: dict[str, Any]) -> str:
    """Render clean self-contained HTML report with escaped dynamic fields."""
    esc = html.escape
    counts = report["risk_prioritization"]["summary_counts"]
    rows = "".join(
        "<tr>"
        f"<td>{r['priority_rank']}</td>"
        f"<td>{esc(r['finding_id'])}</td>"
        f"<td>{esc(r['title'])}</td>"
        f"<td>{esc(r['severity'])}</td>"
        f"<td>{esc(r['verification_status'])}</td>"
        f"<td>{esc(r['quantum_exposure'])}</td>"
        f"<td>{esc(r['recommended_action'])}</td>"
        "</tr>"
        for r in report["risk_prioritization"]["prioritized_risks"]
    )
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{esc(report['report_id'])}</title>\n"
        "<style>body{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#111}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #ccc;padding:.5rem;text-align:left}"
        "th{background:#f3f4f6}.meta{color:#444}</style>\n</head>\n<body>\n"
        f"<h1>Cryptographic Security Assessment Report</h1>\n"
        f"<p class=\"meta\">Report ID: <code>{esc(report['report_id'])}</code> | Generated: <code>{esc(report['generated_at'])}</code></p>\n"
        f"<h2>Executive Summary</h2><p>{esc(report['executive_summary'])}</p>\n"
        f"<p><strong>Counts:</strong> Critical={counts['critical']}, High={counts['high']}, Medium={counts['medium']}, Low={counts['low']}, Needs Investigation={counts['needs_investigation']}</p>\n"
        "<h2>Prioritized Risk Register</h2>\n"
        "<table><thead><tr><th>Rank</th><th>ID</th><th>Title</th><th>Severity</th><th>Status</th><th>Quantum</th><th>Recommended Action</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>\n"
        f"<h2>PQC Readiness</h2><p>{esc(report['pqc_readiness_assessment']['overall_statement'])}</p>\n"
        "<h2>Coverage Limitations</h2><ul>"
        + "".join(f"<li>{esc(x)}</li>" for x in report["coverage_limitations"])
        + "</ul>\n</body>\n</html>\n"
    )


def write_risk_register_csv(register: dict[str, Any], csv_path: Path) -> None:
    """Write prioritized risk register CSV."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "priority_rank",
        "finding_id",
        "title",
        "severity",
        "business_priority",
        "quantum_exposure",
        "confidence",
        "remediation_complexity",
        "verification_status",
        "rationale",
        "recommended_action",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in register.get("prioritized_risks", []):
            writer.writerow({k: row[k] for k in fieldnames})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate prioritized risk register and security reports.")
    parser.add_argument("--findings", required=True, type=Path, help="Canonical normalized findings JSON.")
    parser.add_argument("--inventory", type=Path, help="Optional canonical inventory JSON.")
    parser.add_argument("--scope", type=Path, help="Optional scope manifest YAML/JSON.")
    parser.add_argument("--verification", type=Path, help="Optional verification checks JSON.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Directory for generated outputs.")
    parser.add_argument("--audience", choices=["executive", "engineering", "combined"], default="combined")
    parser.add_argument("--finding-schema", type=Path, default=REPO_ROOT / "schemas" / "finding.schema.json")
    parser.add_argument("--register-schema", type=Path, default=REPO_ROOT / "schemas" / "risk-register.schema.json")
    parser.add_argument("--report-schema", type=Path, default=REPO_ROOT / "schemas" / "report.schema.json")
    args = parser.parse_args(argv)

    try:
        findings_doc = load_json(args.findings)
        finding_schema = load_json(args.finding_schema)
        register_schema = load_json(args.register_schema)
        report_schema = load_json(args.report_schema)
        inventory = load_json(args.inventory) if args.inventory else None
        scope = load_yaml_or_json(args.scope) if args.scope else None
        verification_doc = load_json(args.verification) if args.verification else None
    except Exception as exc:
        print(f"FAIL: could not load report inputs: {exc}", file=sys.stderr)
        return 2

    f_errors = validate_against_schema(findings_doc, finding_schema)
    if f_errors:
        print("FAIL: invalid findings input:\n  " + "\n  ".join(f_errors), file=sys.stderr)
        return 1

    register = build_risk_register(findings_doc)
    r_errors = validate_against_schema(register, register_schema)
    if r_errors:
        print("FAIL: generated risk register invalid:\n  " + "\n  ".join(r_errors), file=sys.stderr)
        return 1

    report = build_report_data(
        findings_doc=findings_doc,
        register=register,
        inventory=inventory,
        scope=scope,
        verification_doc=verification_doc,
        audience=args.audience,
    )
    rep_errors = validate_against_schema(report, report_schema)
    if rep_errors:
        print("FAIL: generated report invalid:\n  " + "\n  ".join(rep_errors), file=sys.stderr)
        return 1

    args.output_dir.mkdir(parents=True, exist_ok=True)
    save_json(args.output_dir / "risk-register.json", register)
    write_risk_register_csv(register, args.output_dir / "risk-register.csv")
    save_json(args.output_dir / "security-report.json", report)
    (args.output_dir / "security-report.md").write_text(render_markdown_report(report), encoding="utf-8")
    (args.output_dir / "security-report.html").write_text(render_html_report(report), encoding="utf-8")

    print(f"Generated risk register and MD/HTML/JSON reports in {args.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
