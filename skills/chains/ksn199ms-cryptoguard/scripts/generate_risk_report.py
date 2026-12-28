#!/usr/bin/env python3
"""Generate prioritized risk registers and evidence-backed security reports.

Produces consistent Markdown (security-report.md), HTML (security-report.html),
JSON (security-report.json, risk-register.json), and formula-safe CSV exports
(risk-register.csv, findings.csv). Centrally redacts all outputs and tracks
explicit scan status, permission validation status, and review-step states.
"""

from __future__ import annotations

import argparse
import csv
import html
import sys
from pathlib import Path
import re
from typing import Any
from urllib.parse import unquote

from _common import CRYPTOGUARD_VERSION, REPO_ROOT, load_json, load_yaml_or_json, save_json, utc_now_iso, validate_against_schema
from crypto_classifier import classify_algorithm
from generate_cbom import sanitize_csv_cell
from redact_sensitive_output import redact_object, redact_text
from validate_inventory import validate_inventory_data
from validate_scope import assess_scope_data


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

def _md_fence(content: str, lang: str = "text") -> str:
    """Wrap untrusted text in a dynamically sized backtick fence to prevent fence breakout (H-3)."""
    text = "" if content is None else str(content)
    max_run = max((len(m.group(0)) for m in re.finditer(r"`+", text)), default=0)
    fence = "`" * max(3, max_run + 1)
    return f"{fence}{lang}\n{text}\n{fence}"


def _md_code_span(value: Any) -> str:
    """Wrap inline untrusted text in a safely sized inline backtick span (H-3)."""
    cleaned = re.sub(r"[\r\n]+", " ", "" if value is None else str(value)).strip()
    max_run = max((len(m.group(0)) for m in re.finditer(r"`+", cleaned)), default=0)
    ticks = "`" * max(1, max_run + 1)
    if cleaned.startswith("`") or cleaned.endswith("`"):
        return f"{ticks} {cleaned} {ticks}"
    return f"{ticks}{cleaned}{ticks}"


def _is_unsafe_markdown_uri(dest: str) -> bool:
    """Return True if a Markdown link/image destination uses a dangerous or obfuscated URI scheme (V4-H5)."""
    raw = "" if dest is None else str(dest).strip()
    if raw.startswith("<") and raw.endswith(">"):
        raw = raw[1:-1].strip()
    # Iteratively HTML-unescape and percent-decode, stripping ASCII control/whitespace bypass chars
    candidate = raw
    for _ in range(3):
        candidate = html.unescape(candidate)
        candidate = unquote(candidate)
    compact = re.sub(r"[\x00-\x20\x7f]+", "", candidate)
    if not compact:
        return False
    m = re.match(r"^([a-z][a-z0-9+.-]*):", compact, re.IGNORECASE)
    if m:
        return m.group(1).lower() not in ("http", "https")
    return False


def _neutralize_unsafe_markdown_links(text: str) -> str:
    """Neutralize dangerous Markdown link/image destinations (including nested parentheses) and ref defs (V4-H5)."""
    if not text:
        return text

    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        # Check for `![label](...)` or `[label](...)`
        is_img = text.startswith("![", i)
        if is_img or text[i] == "[":
            bracket_start = i + (2 if is_img else 1)
            close_b = text.find("]", bracket_start)
            if close_b != -1 and close_b + 1 < n and text[close_b + 1] == "(":
                # Walk balanced parentheses starting at close_b + 1
                depth = 1
                j = close_b + 2
                while j < n and depth > 0:
                    if text[j] == "\\":
                        j += 2
                        continue
                    if text[j] == "(":
                        depth += 1
                    elif text[j] == ")":
                        depth -= 1
                    j += 1
                if depth == 0:
                    label = text[bracket_start:close_b]
                    inner = text[close_b + 2 : j - 1].strip()
                    if inner.startswith("<") and ">" in inner:
                        dest_token = inner[1 : inner.find(">")]
                    else:
                        # Strip optional Markdown link title suffix (`"title"` / `'title'`) WITHOUT splitting on embedded tabs inside `java\tscript:`
                        title_m = re.match(r"""^(.+?)(?:\s+(?:"[^"]*"|'[^']*'))\s*$""", inner, re.DOTALL)
                        dest_token = title_m.group(1) if title_m else inner
                    if _is_unsafe_markdown_uri(dest_token):
                        prefix = "!" if is_img else ""
                        safe_lbl = _neutralize_unsafe_markdown_links(label)
                        out.append(f"{prefix}\\[{safe_lbl}\\]\\([blocked-unsafe-uri]\\)")
                        i = j
                        continue
        out.append(text[i])
        i += 1

    cleaned = "".join(out)
    # Neutralize reference-style link definitions `[ref]: javascript:...`
    cleaned = re.sub(
        r"(?im)^(\s*\[[^\]]+\]:\s*)(\S+)",
        lambda m: f"{m.group(1)}[blocked-unsafe-uri]" if _is_unsafe_markdown_uri(m.group(2)) else m.group(0),
        cleaned,
    )
    return cleaned


def _sanitize_md_html(text: str) -> str:
    """Escape raw HTML/XML/autolink tags and active markup in untrusted Markdown prose/tables (V4-H5)."""
    # Escape any `<` starting an HTML tag, closing tag, comment, declaration, or autolink (`<script`, `<div`, `<video`, `<input`, `<base`, `<javascript:...>`),
    # while keeping numeric comparisons like `RSA < 2048` readable.
    return re.sub(r"<(?=\s*[A-Za-z/?!])", "&lt;", text)


def _md_inline(value: Any) -> str:
    """Sanitize untrusted inline Markdown prose against heading/list/HTML/URI injection (V4-H5)."""
    text = re.sub(r"[\r\n]+", " ", "" if value is None else str(value)).strip()
    text = _neutralize_unsafe_markdown_links(text)
    return _sanitize_md_html(text)


def _md_table_cell(value: Any) -> str:
    """Sanitize untrusted text inside Markdown table cells (V4-H5)."""
    text = re.sub(r"[\r\n]+", " ", "" if value is None else str(value)).strip()
    text = _neutralize_unsafe_markdown_links(text)
    text = text.replace("\\", "\\\\").replace("|", "\\|")
    return _sanitize_md_html(text)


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
            _SEVERITY_WEIGHT.get(f.get("severity", "needs_investigation"), 9),
            _PRIORITY_WEIGHT.get(f.get("business_priority", "p2_planned"), 9),
            _VERIFICATION_WEIGHT.get(f.get("verification_status", "needs_investigation"), 9),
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
    ke_vulnerable: list[str] = []
    sig_vulnerable: list[str] = []
    pqc_present: list[str] = []

    for c in components:
        algo = c.get("algorithm", "")
        purpose = c.get("cryptographic_purpose", "")
        cls = classify_algorithm(algo, purpose=purpose)
        if cls.family in ("ML-KEM", "ML-DSA", "SLH-DSA") or "MLKEM" in algo.upper():
            pqc_present.append(c["component_name"])
        elif (purpose in ("key-exchange", "key-encapsulation") or cls.quantum_exposure == "high_hndl") and cls.quantum_vulnerable is True:
            ke_vulnerable.append(c["component_name"])
        elif (purpose in ("digital-signature", "signature", "signing") or cls.primitive_type == "signature") and cls.quantum_vulnerable is True:
            sig_vulnerable.append(c["component_name"])

    hndl_findings = [f["finding_id"] for f in findings if f.get("quantum_exposure") == "high_hndl"]

    return {
        "key_establishment_exposed": ke_vulnerable,
        "digital_signatures_exposed": sig_vulnerable,
        "pqc_or_hybrid_detected": pqc_present,
        "high_hndl_finding_ids": hndl_findings,
        "overall_statement": (
            "Standardized PQC / hybrid algorithms detected (e.g., FIPS 203 ML-KEM / RFC 10024); continue migrating remaining classical asymmetric key exchanges, certificates, and signatures for full organizational readiness."
            if pqc_present
            else "No standardized PQC algorithms observed in supplied inventory; prioritize hybrid key exchange (RFC 10024 X25519MLKEM768) for long-lived confidential transit."
        ),
    }


def _default_review_steps(
    *,
    scan_status: str,
    perm_result: dict[str, Any],
    findings_doc: dict[str, Any],
    inventory: dict[str, Any] | None,
    inventory_valid: bool = True,
    verification_doc: dict[str, Any] | None,
    tls_performed: bool = False,
) -> list[dict[str, str]]:
    """Compute evidence-driven execution statuses rather than hard-coding completion (H-5)."""
    del findings_doc
    perm_status = perm_result.get("status", "not provided")
    if perm_status in ("expired", "rejected", "missing", "invalid", "incomplete"):
        perm_step_state = "failed"
        perm_reason = "; ".join(perm_result.get("errors", [])) or f"Scope status: {perm_status}"
    elif perm_status == "approved":
        perm_step_state = "completed"
        perm_reason = "Approved scope manifest validated (host, port, protocol, expiry)."
    else:
        perm_step_state = "not_applicable"
        perm_reason = "Authorization scope manifest not provided; local offline code scan only."

    if scan_status in ("failed", "inaccessible_files"):
        code_step_state = "failed"
        code_reason = f"Static scan failed or encountered inaccessible targets (status={scan_status})."
    elif scan_status == "blocked":
        code_step_state = "blocked"
        code_reason = "Scan blocked by scope/authorization policy."
    elif scan_status == "nothing_scanned":
        code_step_state = "skipped"
        code_reason = "No eligible source files were scanned (status=nothing_scanned)."
    elif scan_status in ("partial", "partial_with_errors"):
        code_step_state = "partial"
        code_reason = f"Scan completed only partially ({scan_status}); full coverage cannot be assumed."
    elif scan_status in ("completed_clean", "completed_with_findings"):
        code_step_state = "completed"
        code_reason = f"Static scan finished with status={scan_status}."
    else:
        code_step_state = "not_tested"
        code_reason = f"Scan status={scan_status}."

    if inventory is None:
        inv_state = "skipped"
        inv_reason = "No inventory supplied or generated."
    elif not inventory_valid:
        inv_state = "failed"
        inv_reason = "Supplied inventory failed schema or redaction validation."
    elif scan_status in ("failed", "blocked", "inaccessible_files", "nothing_scanned"):
        inv_state = "skipped"
        inv_reason = f"Inventory incomplete or empty because scan_status={scan_status}."
    elif scan_status in ("partial", "partial_with_errors"):
        inv_state = "partial"
        inv_reason = f"Recorded {len(inventory.get('components', []))} item(s) across partial scan coverage."
    else:
        inv_state = "completed"
        inv_reason = f"Recorded {len(inventory.get('components', []))} cryptographic usage item(s)."

    if perm_status in ("expired", "rejected", "invalid", "incomplete"):
        tls_state = "blocked"
        tls_reason = f"Live TLS check blocked by permission validation ({perm_status})."
    elif tls_performed:
        tls_state = "completed"
        tls_reason = "Authorized live/mock TLS handshake probe executed."
    else:
        tls_state = "not_tested"
        tls_reason = "No authorized live TLS endpoint scan was executed."

    ver_state = "completed" if verification_doc is not None else "not_tested"
    ver_reason = (
        f"Executed {len(verification_doc.get('checks', []))} post-remediation check(s)."
        if verification_doc is not None
        else "Post-remediation verification was not executed."
    )

    return [
        {"step": "Permission & Scope Validation", "status": perm_step_state, "reason": perm_reason},
        {"step": "Source Code & Config Crypto Audit", "status": code_step_state, "reason": code_reason},
        {"step": "Cryptographic Usage Inventory", "status": inv_state, "reason": inv_reason},
        {"step": "Authorized TLS / Server Verification", "status": tls_state, "reason": tls_reason},
        {"step": "Post-Remediation Verification", "status": ver_state, "reason": ver_reason},
    ]


def build_report_data(
    *,
    findings_doc: dict[str, Any],
    register: dict[str, Any],
    inventory: dict[str, Any] | None = None,
    scope: dict[str, Any] | None = None,
    verification_doc: dict[str, Any] | None = None,
    audience: str = "combined",
    timestamp: str | None = None,
    scan_metadata: dict[str, Any] | None = None,
    permission_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble structured evidence-backed report conforming to report.schema.json."""
    ts = timestamp or utc_now_iso()
    findings = findings_doc.get("findings", [])
    counts = register["summary_counts"]
    meta = scan_metadata or {}
    scan_status = meta.get("scan_status") or findings_doc.get("scan_status") or ("completed_with_findings" if findings else "completed_clean")
    inv_errors: list[str] = []
    inventory_valid = True
    if inventory is not None:
        inv_schema = load_json(REPO_ROOT / "schemas" / "inventory.schema.json")
        inv_errors = validate_inventory_data(inventory, inv_schema)
        if inv_errors:
            inventory_valid = False
            if scan_status == "completed_clean":
                scan_status = "partial"
    if permission_result is not None:
        perm_res = permission_result
    elif scope is not None:
        scope_schema = load_json(REPO_ROOT / "schemas" / "scope.schema.json")
        perm_res = assess_scope_data(scope, scope_schema, require_network=bool(meta.get("require_network")))
    else:
        perm_res = {
            "status": "not provided",
            "approved": False,
            "errors": ["No authorization scope manifest was provided."],
        }
    if perm_res.get("status") in ("expired", "rejected", "invalid", "incomplete") and meta.get("require_network"):
        scan_status = "blocked"

    verified_count = sum(1 for f in findings if f.get("verification_status") == "verified")
    review_count = sum(1 for f in findings if f.get("verification_status") in ("suspected", "needs_investigation"))

    if scan_status in ("failed", "blocked", "inaccessible_files", "nothing_scanned"):
        exec_summary = (
            f"Assessment {findings_doc.get('assessment_id')} did NOT complete normally (scan_status={scan_status}). "
            f"Recorded {counts['total']} finding(s); zero findings does NOT prove security when scan_status={scan_status}."
        )
    elif scan_status in ("partial", "partial_with_errors"):
        exec_summary = (
            f"Assessment {findings_doc.get('assessment_id')} finished with incomplete coverage (status={scan_status}) and {counts['total']} finding(s): "
            f"{counts['critical']} critical, {counts['high']} high, {counts['medium']} medium, {counts['low']} low, "
            f"and {counts['needs_investigation']} needing review. Unscanned or partially decoded artifacts prevent a clean compliance assertion."
        )
    else:
        exec_summary = (
            f"Assessment {findings_doc.get('assessment_id')} completed (status={scan_status}) with {counts['total']} finding(s): "
            f"{counts['critical']} critical, {counts['high']} high, {counts['medium']} medium, {counts['low']} low, "
            f"and {counts['needs_investigation']} needing review. "
            f"{verified_count} finding(s) are confirmed/verified and {review_count} require manual review."
        )

    limitations = list(inventory.get("coverage_limitations", [])) if inventory else []
    if not scope:
        limitations.append("No remote network scope manifest supplied; live TLS checks were NOT TESTED.")
    elif perm_res.get("status") in ("expired", "rejected", "invalid", "incomplete"):
        limitations.append(f"Permission validation status={perm_res['status']}; active server scans blocked.")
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

    review_steps = meta.get("review_steps") or _default_review_steps(
        scan_status=scan_status,
        perm_result=perm_res,
        findings_doc=findings_doc,
        inventory=inventory,
        inventory_valid=inventory_valid,
        verification_doc=verification_doc,
        tls_performed=bool(meta.get("tls_performed")),
    )

    report = {
        "schema_version": "1.0.0",
        "report_id": f"report-{findings_doc.get('assessment_id', 'crypto')}",
        "generated_at": ts,
        "audience": audience,
        "scan_status": scan_status,
        "scan_metadata": {
            "assessment_id": findings_doc.get("assessment_id", "crypto-assessment"),
            "target": meta.get("target", "supplied-artifacts"),
            "files_discovered": meta.get("files_discovered", meta.get("files_scanned", "unknown")),
            "files_scanned": meta.get("files_scanned", "unknown"),
            "files_skipped": meta.get("files_skipped", "unknown"),
            "skipped_files_breakdown": meta.get("skipped_files_breakdown", {}),
            "excluded_skill_dirs": meta.get("excluded_skill_dirs", []),
            "unsupported_files": meta.get("unsupported_files", []),
            "inaccessible_files": meta.get("inaccessible_files", []),
            "languages_detected": meta.get("languages_detected", []),
            "protocol_support": meta.get("protocol_support", {}),
        },
        "permission_validation": perm_res,
        "review_steps": review_steps,
        "rules_executed": meta.get("rules_executed", []),
        "rules_skipped": meta.get("rules_skipped", []),
        "errors": list(meta.get("errors", [])) + [f"Inventory validation error: {e}" for e in inv_errors],
        "executive_summary": exec_summary,
        "assessment_scope": scope or {"mode": "offline-local", "notes": "No external scope manifest provided."},
        "methodology": [f"{s['step']}: {s['status']} ({s['reason']})" for s in review_steps],
        "tools_and_versions": findings_doc.get("tool_versions", {"cryptoguard": CRYPTOGUARD_VERSION}),
        "cryptographic_inventory_summary": {
            "total_components": len(inventory.get("components", [])) if inventory else 0,
            "components": inventory.get("components", []) if inventory else [],
            "cbom_validation_note": "Structured internal inventory; validate against official CycloneDX bom-1.6.schema.json before claiming full CycloneDX conformance.",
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
            "Manual-review findings require contextual reachability confirmation.",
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


def _derive_overall_posture(report: dict[str, Any]) -> str:
    scan_status = report.get("scan_status", "unknown")
    counts = report["risk_prioritization"]["summary_counts"]
    if scan_status in ("failed", "blocked", "inaccessible_files", "nothing_scanned"):
        return f"Incomplete / Unverified ({scan_status})"
    if scan_status in ("partial", "partial_with_errors"):
        if counts["critical"] > 0:
            return f"Critical Risk — Partial Coverage ({scan_status})"
        if counts["high"] > 0:
            return f"Elevated Risk — Partial Coverage ({scan_status})"
        return f"Incomplete / Partial Coverage — Verification Required ({scan_status})"
    if counts["critical"] > 0:
        return "Critical Risk — Immediate Action Required"
    if counts["high"] > 0:
        return "Elevated Risk — Remediation Prioritized"
    if counts["medium"] > 0 or counts["needs_investigation"] > 0:
        return "Moderate Risk — Targeted Review Recommended"
    if counts["low"] > 0:
        return "Low Risk — Routine Hardening"
    return "Compliant Across Scanned Scope"


def _format_skip_breakdown(meta: dict[str, Any]) -> str:
    bd = meta.get("skipped_files_breakdown") or {}
    if not isinstance(bd, dict) or not any(bd.values()):
        return "None recorded"
    parts = [f"{k}={v}" for k, v in sorted(bd.items()) if v]
    return ", ".join(parts) if parts else "None recorded"


def _render_executive_markdown(report: dict[str, Any]) -> str:
    report, _ = redact_object(report)
    counts = report["risk_prioritization"]["summary_counts"]
    meta = report.get("scan_metadata", {})
    perm = report.get("permission_validation", {})
    pqc = report["pqc_readiness_assessment"]
    posture = _derive_overall_posture(report)
    top_risks = report["risk_prioritization"]["prioritized_risks"][:10]

    lines = [
        "# CryptoGuard Executive Risk Posture Report",
        "",
        "## 1. Overall Security & Risk Posture",
        f"- **Risk Posture:** {_md_code_span(posture)}",
        f"- **Report ID:** {_md_code_span(report['report_id'])}",
        f"- **Generated At:** {_md_code_span(report['generated_at'])}",
        f"- **Authorization & Scope Status:** {_md_code_span(perm.get('status', 'unknown'))} (`approved={perm.get('approved', False)}`, environment={_md_code_span(report['assessment_scope'].get('environment', report['assessment_scope'].get('mode', 'unspecified')))})",
        "",
        "## 2. Executive Summary",
        _md_inline(report["executive_summary"]),
        "",
        "## 3. Assessment Coverage Integrity",
        f"- **Scan Completion Status:** {_md_code_span(report.get('scan_status', 'unknown'))}",
        f"- **Files Discovered / Scanned / Skipped:** `{meta.get('files_discovered', 'unknown')}` / `{meta.get('files_scanned', 'unknown')}` / `{meta.get('files_skipped', 'unknown')}`",
        f"- **Skip Reasons Breakdown:** {_md_inline(_format_skip_breakdown(meta))}",
        "",
        "## 4. Business Impact & Severity Breakdown",
        "| Severity Tier | Finding Count | Recommended SLA / Business Priority |",
        "|---|---:|---|",
        f"| Critical | {counts['critical']} | Immediate emergency rotation / patch (`p0_immediate`) |",
        f"| High | {counts['high']} | Urgent sprint remediation (`p1_urgent`) |",
        f"| Medium | {counts['medium']} | Planned hardening (`p2_planned`) |",
        f"| Low | {counts['low']} | Routine maintenance (`p3_monitor`) |",
        f"| Manual Review Required | {counts['needs_investigation']} | Engineering triage required (`p2_planned`) |",
        "",
        "## 5. Key Organizational Risks (Executive View)",
    ]
    if not top_risks:
        lines.append("_No prioritized security risks recorded in this assessment._")
    else:
        lines.extend([
            "| Priority | Category / Weakness | Severity | Business Priority | High-Level Action |",
            "|---:|---|---|---|---|",
            *[
                f"| {r['priority_rank']} | {_md_table_cell(r['title'])} | {_md_table_cell(r['severity'])} | {_md_table_cell(r['business_priority'])} | {_md_table_cell(r['recommended_action'])} |"
                for r in top_risks
            ],
        ])

    lines.extend([
        "",
        "## 6. Post-Quantum Cryptography (PQC) Readiness Posture",
        f"- **Summary:** {_md_inline(pqc['overall_statement'])}",
        f"- **Observed PQC / Hybrid Controls:** {_md_inline(', '.join(pqc['pqc_or_hybrid_detected']) or 'None observed')}",
        f"- **Harvest-Now-Decrypt-Later (HNDL) Key Exchange Assets Exposed:** {len(pqc['key_establishment_exposed'])} asset(s)",
        f"- **Digital Signature Migration Queue:** {len(pqc['digital_signatures_exposed'])} asset(s)",
        "",
        "## 7. Governance & Assessment Limitations",
        *[f"- {_md_inline(lim)}" for lim in report["coverage_limitations"]],
        "",
    ])
    redacted_md, _ = redact_text("\n".join(lines))
    return redacted_md


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render structured report JSON to Markdown with redaction and injection safety (H-3)."""
    report, _ = redact_object(report)
    audience = report.get("audience", "combined")
    if audience == "executive":
        return _render_executive_markdown(report)

    counts = report["risk_prioritization"]["summary_counts"]
    meta = report.get("scan_metadata", {})
    perm = report.get("permission_validation", {})
    inv_summary = report["cryptographic_inventory_summary"]
    is_eng = audience == "engineering"
    heading = "# CryptoGuard Engineering Security Audit Report" if is_eng else "# CryptoGuard Security Assessment Report"

    lines = [
        heading,
        "",
        "## 1. Project and Scan Information",
        f"- **Report ID:** {_md_code_span(report['report_id'])}",
        f"- **Assessment ID:** {_md_code_span(meta.get('assessment_id', 'unknown'))}",
        f"- **Target:** {_md_code_span(meta.get('target', 'supplied-artifacts'))}",
        f"- **Generated At:** {_md_code_span(report['generated_at'])}",
        f"- **Audience:** {_md_code_span(audience)}",
        f"- **Tools & Versions:** {_md_code_span(meta_tools)}" if (meta_tools := ", ".join(f"{k}={v}" for k, v in (report.get("tools_and_versions") or {}).items())) else "- **Tools & Versions:** `unknown`",
        f"- **Files Discovered / Scanned / Skipped:** `{meta.get('files_discovered', 'unknown')}` / `{meta.get('files_scanned', 'unknown')}` / `{meta.get('files_skipped', 'unknown')}`",
        f"- **Skip Reasons Breakdown:** {_md_inline(_format_skip_breakdown(meta))}",
        f"- **Languages Detected:** {_md_inline(', '.join(meta.get('languages_detected') or []) or 'None')}",
        "",
        "## 2. Scan Status",
        f"- **Overall Scan Status:** {_md_code_span(report.get('scan_status', 'unknown'))}",
        "",
        "## 3. Scan Scope",
        f"- **Environment / Mode:** {_md_code_span(report['assessment_scope'].get('environment', report['assessment_scope'].get('mode', 'unspecified')))}",
        "",
        "## 4. Permission Validation Status",
        f"- **Authorization Status:** {_md_code_span(perm.get('status', 'unknown'))} (`approved={perm.get('approved', False)}`)",
    ]
    for perr in perm.get("errors", []):
        lines.append(f"  - Validation note: {_md_inline(perr)}")

    proto_support = meta.get("protocol_support") or {}
    if proto_support:
        lines.extend([
            "",
            "### TLS Protocol Probe Results",
            "| Protocol | Status | Observed Details |",
            "|---|---|---|",
            *[
                f"| {_md_table_cell(proto)} | {_md_code_span(info.get('status', 'not_tested'))} | {_md_table_cell(info.get('details', ''))} |"
                for proto, info in proto_support.items()
            ],
        ])

    lines.extend([
        "",
        "## 5. Review Step Execution Tracking",
        "| Review Step | Status | Details |",
        "|---|---|---|",
        *[
            f"| {_md_table_cell(s['step'])} | {_md_code_span(s['status'])} | {_md_table_cell(s['reason'])} |"
            for s in report.get("review_steps", [])
        ],
        "",
        "## 6. Executive Summary",
        _md_inline(report["executive_summary"]),
        "",
        "## 7. Finding Counts by Severity",
        f"- **Total:** {counts['total']} (Critical={counts['critical']}, High={counts['high']}, Medium={counts['medium']}, Low={counts['low']}, Needs Review={counts['needs_investigation']}, Informational={counts['informational']})",
        "",
        "## 8. Cryptographic Usage Inventory",
        f"- **Total Inventoried Usages:** {inv_summary['total_components']}",
        f"- **Schema Note:** {_md_inline(inv_summary['cbom_validation_note'])}",
    ])
    inv_items = inv_summary.get("components", [])
    if inv_items:
        lines.extend([
            "",
            "| File | Line | Language | Algorithm | Library/API | Status |",
            "|---|---:|---|---|---|---|",
            *[
                f"| {_md_code_span(_md_table_cell(c['source_file']))} | {c.get('location', {}).get('line', 0)} | {_md_table_cell(c['programming_language'])} | {_md_table_cell(c['algorithm'])} | {_md_table_cell(c['implementation_library'])} | {_md_code_span(c['assessment_status'])} |"
                for c in inv_items[:100]
            ],
        ])

    lines.extend(["", "## 9. Detailed Findings and Source-Code Evidence"])
    if not report["security_findings"]:
        if report.get("scan_status") in ("failed", "blocked", "inaccessible_files", "nothing_scanned"):
            lines.append(f"_Scan did not complete cleanly (`{report['scan_status']}`); 0 findings does NOT mean no issues exist._")
        else:
            lines.append("_No findings detected in scanned files._")
    else:
        for f in report["security_findings"]:
            cwes = _md_inline(", ".join(f.get("cwe_ids") or []) or "None")
            stds = _md_inline(", ".join(f.get("standards_references") or []) or "See references")
            lines.extend([
                f"### {_md_inline(f['finding_id'])}: {_md_inline(f['title'])}",
                f"- **Rule ID:** {_md_code_span(f.get('rule_id', 'manual'))} | **Detection Method:** {_md_code_span(f.get('source_tool', 'cryptoguard'))}",
                f"- **Classification / Verification Status:** {_md_code_span(f['classification'])} ({_md_code_span(f['verification_status'])})",
                f"- **File & Line:** {_md_code_span(f['file'])}:{f['line']}",
                f"- **Severity / Confidence / Priority:** {_md_code_span(f['severity'])} / {_md_code_span(f['confidence'])} / {_md_code_span(f['business_priority'])}",
                f"- **CWE / Standards:** {cwes} | {stds}",
                f"- **Quantum Exposure:** {_md_code_span(f['quantum_exposure'])}",
                f"- **Description & Technical Explanation:** {_md_inline(f['why_it_matters'])}",
                f"- **Detection Rationale:** {_md_inline(f.get('assessment_rationale', ''))}",
                "- **Source-Code Evidence (Redacted):**",
                _md_fence(str(f["evidence"]), "text"),
                f"- **Recommended Remediation:** {_md_inline(f['recommended_fix'])}",
                f"- **Safer Pattern Example:** {_md_code_span(f.get('safer_example', ''))}",
                f"- **Verification Method:** {_md_inline(f['verification_method'])}",
                "",
            ])

    lines.extend([
        "## 10. Prioritized Risk Register",
        "| Rank | ID | Title | Severity | Status | Quantum | Complexity |",
        "|---:|---|---|---|---|---|---|",
        *[
            f"| {r['priority_rank']} | {_md_table_cell(r['finding_id'])} | {_md_table_cell(r['title'])} | {_md_table_cell(r['severity'])} | {_md_table_cell(r['verification_status'])} | {_md_table_cell(r['quantum_exposure'])} | {_md_table_cell(r['remediation_complexity'])} |"
            for r in report["risk_prioritization"]["prioritized_risks"]
        ],
        "",
        "## 11. Post-Quantum Cryptography (PQC) Readiness Assessment",
        f"- **Assessment:** {_md_inline(report['pqc_readiness_assessment']['overall_statement'])}",
        f"- **Standardized PQC / Hybrid Observed:** {_md_inline(', '.join(report['pqc_readiness_assessment']['pqc_or_hybrid_detected']) or 'None observed')}",
        f"- **Exposed Key Establishment:** {_md_inline(', '.join(report['pqc_readiness_assessment']['key_establishment_exposed']) or 'None observed in inventory')}",
        f"- **Exposed Digital Signatures:** {_md_inline(', '.join(report['pqc_readiness_assessment']['digital_signatures_exposed']) or 'None observed in inventory')}",
        "",
        "## 12. Rules Executed and Rules Skipped",
        f"- **Rules Executed ({len(report.get('rules_executed', []))}):** {_md_inline(', '.join(report.get('rules_executed', [])) or 'N/A (imported findings)')}",
        f"- **Rules Skipped ({len(report.get('rules_skipped', []))}):** {len(report.get('rules_skipped', []))} rule(s) skipped due to unmatched file languages",
        "",
        "## 13. Verification Results, Limitations, Errors, and References",
        "| Check ID | Status | Command / Procedure | Notes |",
        "|---|---|---|---|",
        *[
            f"| {_md_table_cell(v.get('check_id'))} | **{_md_table_cell(v.get('status', 'NOT TESTED'))}** | {_md_code_span(v.get('command', ''))} | {_md_table_cell(v.get('notes', ''))} |"
            for v in report["verification_results"]
        ],
        "",
        "### Errors & Inaccessible Files",
        *([f"- {_md_inline(err)}" for err in report.get("errors", [])] or ["- None recorded."]),
        "",
        "### Unsupported / Skipped Files Sample",
        *([f"- {_md_code_span(uf)}" for uf in (meta.get("unsupported_files") or [])[:25]] or ["- None recorded."]),
        "",
        "### Scan Limitations",
        *[f"- {_md_inline(lim)}" for lim in report["coverage_limitations"]],
        "",
        "### References",
        *[f"- {_md_inline(ref)}" for ref in report["references"]],
        "",
    ])
    md_text = "\n".join(lines)
    redacted_md, _ = redact_text(md_text)
    return redacted_md


def _render_executive_html(report: dict[str, Any]) -> str:
    report, _ = redact_object(report)
    esc = lambda val: html.escape("" if val is None else str(val), quote=True)
    counts = report["risk_prioritization"]["summary_counts"]
    meta = report.get("scan_metadata", {})
    perm = report.get("permission_validation", {})
    pqc = report["pqc_readiness_assessment"]
    posture = _derive_overall_posture(report)
    risk_rows = "".join(
        "<tr>"
        f"<td>{r['priority_rank']}</td>"
        f"<td>{esc(r['title'])}</td>"
        f"<td>{esc(r['severity'])}</td>"
        f"<td>{esc(r['business_priority'])}</td>"
        f"<td>{esc(r['recommended_action'])}</td>"
        "</tr>"
        for r in report["risk_prioritization"]["prioritized_risks"][:15]
    )
    step_rows = "".join(
        f"<tr><td>{esc(s['step'])}</td><td><code>{esc(s['status'])}</code></td><td>{esc(s['reason'])}</td></tr>"
        for s in report.get("review_steps", [])
    )
    empty_risk_row = '<tr><td colspan="5">No elevated business risks recorded.</td></tr>'
    html_doc = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        f"<title>{esc(report['report_id'])} — Executive Summary</title>\n"
        "<style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:980px;margin:2rem auto;padding:0 1.2rem;color:#111827;line-height:1.5}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;margin:1rem 0}"
        ".kpi{border:1px solid #d1d5db;border-radius:8px;padding:.9rem;background:#f9fafb}"
        ".kpi strong{display:block;font-size:1.25rem;margin-top:.2rem}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.92rem}th,td{border:1px solid #d1d5db;padding:.55rem;text-align:left}"
        "th{background:#f3f4f6}h1,h2{border-bottom:1px solid #e5e7eb;padding-bottom:.35rem}"
        "</style>\n</head>\n<body>\n"
        "<h1>CryptoGuard Executive Risk Posture Report</h1>\n"
        f"<p><strong>Report ID:</strong> <code>{esc(report['report_id'])}</code> | "
        f"<strong>Generated:</strong> <code>{esc(report['generated_at'])}</code></p>\n"
        "<div class=\"grid\">"
        f"<div class=\"kpi\">Overall Posture<strong>{esc(posture)}</strong></div>"
        f"<div class=\"kpi\">Critical / High<strong>{counts['critical']} / {counts['high']}</strong></div>"
        f"<div class=\"kpi\">Coverage (Scanned / Discovered)<strong>{esc(str(meta.get('files_scanned', 'unknown')))} / {esc(str(meta.get('files_discovered', 'unknown')))}</strong></div>"
        f"<div class=\"kpi\">Authorization Status<strong>{esc(str(perm.get('status', 'unknown')))}</strong></div>"
        "</div>\n"
        f"<h2>Executive Overview</h2><p>{esc(report['executive_summary'])}</p>\n"
        "<h2>Top Business Priorities</h2>\n"
        "<table><thead><tr><th>Rank</th><th>Weakness Category</th><th>Severity</th><th>Business Priority</th><th>Strategic Action</th></tr></thead>"
        f"<tbody>{risk_rows or empty_risk_row}</tbody></table>\n"
        f"<h2>Post-Quantum Readiness</h2><p>{esc(pqc['overall_statement'])}</p>\n"
        "<h2>Assessment Governance &amp; Review Steps</h2>\n"
        f"<table><thead><tr><th>Workflow Stage</th><th>Status</th><th>Details</th></tr></thead><tbody>{step_rows}</tbody></table>\n"
        "<h2>Scope &amp; Coverage Limitations</h2><ul>"
        + "".join(f"<li>{esc(x)}</li>" for x in (report["coverage_limitations"] + report.get("errors", [])))
        + "</ul>\n</body>\n</html>\n"
    )
    redacted_html, _ = redact_text(html_doc)
    return redacted_html


def render_html_report(report: dict[str, Any]) -> str:
    """Render structured, redacted, escaped, responsive HTML report tailored by audience (H-3)."""
    report, _ = redact_object(report)
    audience = report.get("audience", "combined")
    if audience == "executive":
        return _render_executive_html(report)

    esc = lambda val: html.escape("" if val is None else str(val), quote=True)
    counts = report["risk_prioritization"]["summary_counts"]
    meta = report.get("scan_metadata", {})
    perm = report.get("permission_validation", {})
    is_eng = audience == "engineering"
    heading = "CryptoGuard Engineering Security Audit Report" if is_eng else "CryptoGuard Security Assessment Report"

    verified_findings = [
        f for f in report["security_findings"]
        if f.get("verification_status") not in ("suspected", "needs_investigation")
    ]
    review_findings = [
        f for f in report["security_findings"]
        if f.get("verification_status") in ("suspected", "needs_investigation")
    ]

    def _render_cards(items: list[dict[str, Any]], empty_msg: str) -> str:
        if not items:
            return f"<p class=\"muted\">{esc(empty_msg)}</p>"
        cards = []
        for f in items:
            sev = esc(f["severity"])
            cwes = ", ".join(f.get("cwe_ids") or []) or "None"
            cards.append(
                f"<article class=\"card sev-{sev}\">"
                f"<div class=\"card-hdr\"><strong>{esc(f['finding_id'])}: {esc(f['title'])}</strong>"
                f"<span class=\"badge sev-{sev}\">{sev.upper()}</span>"
                f"<span class=\"badge\">conf: {esc(f['confidence'])}</span>"
                f"<span class=\"badge\">status: {esc(f['verification_status'])}</span></div>"
                f"<p class=\"loc\"><strong>File:</strong> <code>{esc(f['file'])}</code> | "
                f"<strong>Line:</strong> <code>{f['line']}</code> | "
                f"<strong>Rule:</strong> <code>{esc(f.get('rule_id', 'manual'))}</code> | "
                f"<strong>CWE:</strong> <code>{esc(cwes)}</code> | "
                f"<strong>Tool:</strong> <code>{esc(f.get('source_tool', 'cryptoguard'))}</code></p>"
                f"<p>{esc(f['why_it_matters'])}</p>"
                f"<p class=\"loc\"><strong>Rationale:</strong> {esc(f.get('assessment_rationale', ''))}</p>"
                f"<pre><code>{esc(f['evidence'])}</code></pre>"
                f"<p><strong>Remediation:</strong> {esc(f['recommended_fix'])}</p>"
                f"<p class=\"loc\"><strong>Safer Example:</strong> <code>{esc(f.get('safer_example', ''))}</code> | "
                f"<strong>Verify:</strong> {esc(f.get('verification_method', ''))}</p>"
                "</article>"
            )
        return "".join(cards)

    step_rows = "".join(
        f"<tr><td>{esc(s['step'])}</td><td><code>{esc(s['status'])}</code></td><td>{esc(s['reason'])}</td></tr>"
        for s in report.get("review_steps", [])
    )
    risk_rows = "".join(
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
    inv_rows = "".join(
        "<tr>"
        f"<td><code>{esc(c['source_file'])}</code></td>"
        f"<td>{c.get('location', {}).get('line', 0)}</td>"
        f"<td>{esc(c['programming_language'])}</td>"
        f"<td>{esc(c['algorithm'])}</td>"
        f"<td>{esc(c['implementation_library'])}</td>"
        f"<td><code>{esc(c['assessment_status'])}</code></td>"
        "</tr>"
        for c in report["cryptographic_inventory_summary"].get("components", [])[:100]
    )
    empty_inv_row = '<tr><td colspan="6">No inventory items recorded.</td></tr>'
    proto_support = meta.get("protocol_support") or {}
    proto_section = ""
    if proto_support:
        p_rows = "".join(
            f"<tr><td>{esc(p)}</td><td><code>{esc(str(info.get('status', 'not_tested')))}</code></td><td>{esc(str(info.get('details', '')))}</td></tr>"
            for p, info in proto_support.items()
        )
        proto_section = (
            "<h2>TLS Protocol Probe Matrix</h2>"
            f"<table><thead><tr><th>Protocol</th><th>Status</th><th>Details</th></tr></thead><tbody>{p_rows}</tbody></table>\n"
        )

    html_doc = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        f"<title>{esc(report['report_id'])} — CryptoGuard Report</title>\n"
        "<style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1.2rem;color:#111827;line-height:1.5}"
        "h1,h2{border-bottom:1px solid #e5e7eb;padding-bottom:.35rem}pre{background:#111827;color:#f9fafb;padding:.8rem;border-radius:6px;overflow-x:auto}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.92rem}th,td{border:1px solid #d1d5db;padding:.5rem;text-align:left}"
        "th{background:#f3f4f6}.meta{color:#4b5563}.muted{color:#6b7280}.card{border:1px solid #d1d5db;border-left:5px solid #6b7280;border-radius:6px;padding:1rem;margin:1rem 0;background:#fff}"
        ".card.sev-critical{border-left-color:#b91c1c}.card.sev-high{border-left-color:#d97706}.card.sev-medium{border-left-color:#2563eb}"
        ".card-hdr{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin-bottom:.4rem}"
        ".badge{background:#e5e7eb;color:#111827;padding:.15rem .45rem;border-radius:4px;font-size:.8rem;font-weight:600}"
        ".badge.sev-critical{background:#fee2e2;color:#991b1b}.badge.sev-high{background:#fef3c7;color:#92400e}"
        ".loc{margin:.25rem 0;font-size:.9rem;color:#374151}"
        "</style>\n</head>\n<body>\n"
        f"<h1>{esc(heading)}</h1>\n"
        f"<p class=\"meta\">Report ID: <code>{esc(report['report_id'])}</code> | "
        f"Target: <code>{esc(str(meta.get('target', 'supplied-artifacts')))}</code> | "
        f"Scan Status: <code>{esc(report.get('scan_status', 'unknown'))}</code> | "
        f"Coverage: <code>scanned={esc(str(meta.get('files_scanned', 'unknown')))} / discovered={esc(str(meta.get('files_discovered', 'unknown')))} / skipped={esc(str(meta.get('files_skipped', 'unknown')))}</code> | "
        f"Permission Status: <code>{esc(str(perm.get('status', 'unknown')))}</code> | "
        f"Generated: <code>{esc(report['generated_at'])}</code></p>\n"
        f"<p class=\"meta\"><strong>Skip Breakdown:</strong> {esc(_format_skip_breakdown(meta))}</p>\n"
        f"<h2>Executive Summary</h2><p>{esc(report['executive_summary'])}</p>\n"
        f"<p><strong>Counts:</strong> Critical={counts['critical']}, High={counts['high']}, Medium={counts['medium']}, Low={counts['low']}, Needs Review={counts['needs_investigation']}</p>\n"
        f"{proto_section}"
        "<h2>Review Step Execution Status</h2>\n"
        f"<table><thead><tr><th>Step</th><th>Status</th><th>Details</th></tr></thead><tbody>{step_rows}</tbody></table>\n"
        "<h2>Confirmed / Verified Findings</h2>\n"
        f"{_render_cards(verified_findings, 'No verified findings in this category.')}\n"
        "<h2>Manual Review Recommendations (Needs Investigation)</h2>\n"
        f"{_render_cards(review_findings, 'No items queued for manual review.')}\n"
        "<h2>Prioritized Risk Register</h2>\n"
        "<table><thead><tr><th>Rank</th><th>ID</th><th>Title</th><th>Severity</th><th>Status</th><th>Quantum</th><th>Recommended Action</th></tr></thead>"
        f"<tbody>{risk_rows}</tbody></table>\n"
        "<h2>Cryptographic Usage Inventory</h2>\n"
        "<table><thead><tr><th>File</th><th>Line</th><th>Language</th><th>Algorithm</th><th>Library/API</th><th>Status</th></tr></thead>"
        f"<tbody>{inv_rows or empty_inv_row}</tbody></table>\n"
        f"<h2>PQC Readiness</h2><p>{esc(report['pqc_readiness_assessment']['overall_statement'])}</p>\n"
        "<h2>Coverage Limitations &amp; Errors</h2><ul>"
        + "".join(f"<li>{esc(x)}</li>" for x in (report["coverage_limitations"] + report.get("errors", [])))
        + "</ul>\n</body>\n</html>\n"
    )
    redacted_html, _ = redact_text(html_doc)
    return redacted_html


def write_risk_register_csv(register: dict[str, Any], csv_path: Path) -> None:
    """Write prioritized risk register CSV with formula-injection protection."""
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
            writer.writerow({k: sanitize_csv_cell(row.get(k)) for k in fieldnames})


def write_findings_csv(findings_doc: dict[str, Any], csv_path: Path) -> None:
    """Write detailed findings CSV (file, line, snippet, severity, remediation) with CSV-injection protection."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "finding_id",
        "rule_id",
        "severity",
        "confidence",
        "verification_status",
        "file",
        "line",
        "title",
        "detected_implementation",
        "evidence",
        "recommended_fix",
    ]
    redacted_doc, _ = redact_object(findings_doc)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for f in redacted_doc.get("findings", []):
            writer.writerow({k: sanitize_csv_cell(f.get(k)) for k in fieldnames})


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

    if inventory is not None:
        inv_schema = load_json(REPO_ROOT / "schemas" / "inventory.schema.json")
        inv_errs = validate_inventory_data(inventory, inv_schema)
        if inv_errs:
            print("FAIL: invalid inventory input:\n  " + "\n  ".join(inv_errs), file=sys.stderr)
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
    write_findings_csv(findings_doc, args.output_dir / "findings.csv")
    save_json(args.output_dir / "security-report.json", report)
    (args.output_dir / "security-report.md").write_text(render_markdown_report(report), encoding="utf-8")
    (args.output_dir / "security-report.html").write_text(render_html_report(report), encoding="utf-8")

    print(f"Generated risk register and MD/HTML/CSV/JSON reports in {args.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
