#!/usr/bin/env python3
"""CryptoGuard unified CLI for scanning, authorized TLS checking, CI gating, and CBOM/report export.

Exit codes:
  0: Completed cleanly (or findings below configured CI policy threshold).
  1: Policy failure (CI severity threshold exceeded or validation failed).
  2: Execution / input / authorization error (blocked, invalid scope, failed scan, missing target).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from _common import CRYPTOGUARD_VERSION, REPO_ROOT, load_json, load_yaml_or_json, save_json, utc_now_iso
from crypto_classifier import classify_algorithm
from generate_cbom import build_cbom_from_inventory, write_cbom_csv, write_inventory_csv
from generate_risk_report import (
    build_report_data,
    build_risk_register,
    render_html_report,
    render_markdown_report,
    write_findings_csv,
    write_risk_register_csv,
)
from redact_sensitive_output import redact_object, safe_exception_message
from scanner_engine import scan_target
from tls_scanner import check_tls_endpoint
from validate_scope import assess_scope_data
from validate_skill import validate_skill_repo


def _evaluate_ci_policy(
    findings: list[dict[str, Any]],
    *,
    fail_on: str,
    allow_needs_review: bool | None = None,
) -> tuple[bool, list[str]]:
    """Return (should_fail, matching_finding_ids) under configured CI policy (H-2)."""
    if fail_on == "none":
        return False, []

    if fail_on == "any":
        if allow_needs_review is True:
            raise ValueError("Contradictory CI policy: --fail-on any cannot be combined with --allow-needs-review.")
        # `any` evaluates ALL findings regardless of severity or verification status
        failing_ids = [f["finding_id"] for f in findings]
        return len(failing_ids) > 0, failing_ids

    if fail_on == "confirmed" and allow_needs_review is False:
        raise ValueError("Contradictory CI policy: --fail-on confirmed cannot be combined with --strict-review.")

    eff_allow_review = True if allow_needs_review is None else allow_needs_review

    sev_triggers = {
        "critical": {"critical"},
        "high": {"critical", "high"},
        "medium": {"critical", "high", "medium"},
        "low": {"critical", "high", "medium", "low"},
        "confirmed": {"critical", "high", "medium", "low"},
    }[fail_on]

    failing_ids: list[str] = []
    for f in findings:
        ver_status = f.get("verification_status", "needs_investigation")
        sev = f.get("severity", "needs_investigation")
        if eff_allow_review and ver_status in ("suspected", "needs_investigation"):
            continue
        if fail_on == "confirmed" and ver_status != "verified":
            continue
        if sev in sev_triggers or (not eff_allow_review and sev == "needs_investigation" and fail_on == "low"):
            failing_ids.append(f["finding_id"])

    return len(failing_ids) > 0, failing_ids


def _write_all_outputs(
    *,
    out_dir: Path,
    assessment_id: str,
    findings_doc: dict[str, Any],
    inventory_doc: dict[str, Any],
    scope_data: dict[str, Any] | None,
    scan_metadata: dict[str, Any],
    permission_result: dict[str, Any],
    audience: str = "combined",
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    redacted_findings, _ = redact_object(findings_doc)
    redacted_inventory, _ = redact_object(inventory_doc)
    redacted_meta, _ = redact_object(scan_metadata)

    save_json(out_dir / "findings.json", redacted_findings)
    save_json(out_dir / "inventory.json", redacted_inventory)
    write_inventory_csv(redacted_inventory, out_dir / "inventory.csv")

    cbom = build_cbom_from_inventory(redacted_inventory, timestamp=findings_doc["generated_at"])
    save_json(out_dir / "cbom.json", cbom)
    write_cbom_csv(cbom, out_dir / "cbom.csv")

    register = build_risk_register(redacted_findings, timestamp=findings_doc["generated_at"])
    save_json(out_dir / "risk-register.json", register)
    write_risk_register_csv(register, out_dir / "risk-register.csv")
    write_findings_csv(redacted_findings, out_dir / "findings.csv")

    report = build_report_data(
        findings_doc=redacted_findings,
        register=register,
        inventory=redacted_inventory,
        scope=scope_data,
        audience=audience,
        timestamp=findings_doc["generated_at"],
        scan_metadata=redacted_meta,
        permission_result=permission_result,
    )
    save_json(out_dir / "security-report.json", report)
    (out_dir / "security-report.md").write_text(render_markdown_report(report), encoding="utf-8")
    (out_dir / "security-report.html").write_text(render_html_report(report), encoding="utf-8")
    return report


def _run_scan_command(args: argparse.Namespace, *, ci_mode: bool = False) -> int:
    target = Path(args.target)
    if not target.exists():
        print(f"ERROR [status=failed]: Target path does not exist: {target}", file=sys.stderr)
        return 2

    scope_data: dict[str, Any] | None = None
    perm_result: dict[str, Any] = {
        "status": "not provided",
        "approved": False,
        "errors": ["No authorization scope manifest was provided."],
    }
    exclusions: list[str] = []

    if args.scope:
        scope_path = Path(args.scope)
        if not scope_path.is_file():
            print(f"BLOCKED [status=missing]: Scope manifest not found: {scope_path}", file=sys.stderr)
            return 2
        try:
            scope_data = load_yaml_or_json(scope_path)
            scope_schema = load_json(REPO_ROOT / "schemas" / "scope.schema.json")
            perm_result = assess_scope_data(scope_data, scope_schema, require_network=False)
        except Exception as exc:
            print(f"ERROR [status=invalid]: Failed to validate scope ({safe_exception_message(exc)})", file=sys.stderr)
            return 2

        if not perm_result["approved"]:
            print(f"BLOCKED [status={perm_result['status']}]: Scope authorization failed:", file=sys.stderr)
            for err in perm_result["errors"]:
                print(f"  - {err}", file=sys.stderr)
            if args.output_dir:
                ts = utc_now_iso()
                empty_findings = {"schema_version": "1.0.0", "generated_at": ts, "assessment_id": args.assessment_id, "tool_versions": {"cryptoguard": CRYPTOGUARD_VERSION}, "findings": []}
                empty_inv = {"schema_version": "1.0.0", "generated_at": ts, "assessment_id": args.assessment_id, "coverage_limitations": perm_result["errors"], "components": []}
                _write_all_outputs(
                    out_dir=Path(args.output_dir),
                    assessment_id=args.assessment_id,
                    findings_doc=empty_findings,
                    inventory_doc=empty_inv,
                    scope_data=scope_data,
                    scan_metadata={"scan_status": "blocked", "target": str(target), "files_scanned": 0, "files_skipped": 0, "errors": perm_result["errors"]},
                    permission_result=perm_result,
                )
            return 2
        exclusions = list((scope_data.get("exclusions") or {}).get("paths", []))

    scan_res = scan_target(target, assessment_id=args.assessment_id, exclusions=exclusions)
    findings_doc = {
        "schema_version": "1.0.0",
        "generated_at": scan_res["generated_at"],
        "assessment_id": args.assessment_id,
        "tool_versions": {"cryptoguard": CRYPTOGUARD_VERSION},
        "findings": scan_res["findings"],
    }

    report: dict[str, Any] | None = None
    if args.output_dir:
        report = _write_all_outputs(
            out_dir=Path(args.output_dir),
            assessment_id=args.assessment_id,
            findings_doc=findings_doc,
            inventory_doc=scan_res["inventory"],
            scope_data=scope_data,
            scan_metadata=scan_res | {"target": str(target)},
            permission_result=perm_result,
            audience=args.audience,
        )

    counts = (report["risk_prioritization"]["summary_counts"] if report else {
        "total": len(scan_res["findings"]),
        "critical": sum(1 for f in scan_res["findings"] if f["severity"] == "critical"),
        "high": sum(1 for f in scan_res["findings"] if f["severity"] == "high"),
        "medium": sum(1 for f in scan_res["findings"] if f["severity"] == "medium"),
        "low": sum(1 for f in scan_res["findings"] if f["severity"] == "low"),
        "needs_investigation": sum(1 for f in scan_res["findings"] if f["severity"] == "needs_investigation"),
    })

    print(
        f"CryptoGuard scan finished: status={scan_res['scan_status']} "
        f"files_scanned={scan_res['files_scanned']} "
        f"files_skipped={scan_res.get('files_skipped', 0)} "
        f"findings={counts['total']} (critical={counts['critical']}, high={counts['high']}, "
        f"medium={counts['medium']}, low={counts['low']}, needs_review={counts['needs_investigation']}) "
        f"inventory_items={len(scan_res['inventory']['components'])}"
    )
    breakdown = scan_res.get("skipped_files_breakdown") or {}
    non_zero_skips = {k: v for k, v in breakdown.items() if v}
    if non_zero_skips:
        skip_str = ", ".join(f"{k}={v}" for k, v in sorted(non_zero_skips.items()))
        print(f"Skipped coverage summary: {skip_str}")
    if args.output_dir:
        print(f"Primary Markdown report: {Path(args.output_dir) / 'security-report.md'}")

    if scan_res["scan_status"] in ("failed", "blocked", "inaccessible_files", "nothing_scanned"):
        if scan_res["scan_status"] == "nothing_scanned":
            print(
                f"ERROR [status=nothing_scanned]: No eligible source files were scanned under {target}.",
                file=sys.stderr,
            )
            if not ci_mode and getattr(args, "allow_nothing_scanned", False):
                print("OVERRIDE ACTIVE (--allow-nothing-scanned): exiting 0 despite empty scan.", file=sys.stderr)
                return 0
            return 2
        return 2

    if scan_res["scan_status"] == "partial":
        print(
            f"WARNING [status=partial]: Incomplete coverage ({len(scan_res.get('inaccessible_files', []))} inaccessible, "
            f"{len(scan_res.get('partially_decoded_files', []))} partially decoded, "
            f"{len(scan_res.get('parser_warnings', []))} parser warnings).",
            file=sys.stderr,
        )
        if not getattr(args, "allow_partial", False):
            print(
                "SCAN BLOCKED [status=partial]: Incomplete coverage fails by default (pass --allow-partial to override explicitly).",
                file=sys.stderr,
            )
            return 2
        print("OVERRIDE ACTIVE (--allow-partial): proceeding with incomplete scan coverage caveat.", file=sys.stderr)

    if ci_mode:
        try:
            should_fail, failing_ids = _evaluate_ci_policy(
                scan_res["findings"],
                fail_on=args.fail_on,
                allow_needs_review=args.allow_needs_review,
            )
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
        if should_fail:
            print(f"CI POLICY FAILED (--fail-on={args.fail_on}): {len(failing_ids)} blocking finding(s): {', '.join(failing_ids[:10])}")
            return 1
        print(f"CI POLICY PASSED (--fail-on={args.fail_on}).")

    return 0


def _run_tls_check_command(args: argparse.Namespace) -> int:
    scope_path = Path(args.scope)
    if not scope_path.is_file():
        print(f"BLOCKED [status=missing]: Scope manifest not found: {scope_path}", file=sys.stderr)
        return 2

    try:
        scope_data = load_yaml_or_json(scope_path)
        scope_schema = load_json(REPO_ROOT / "schemas" / "scope.schema.json")
    except Exception as exc:
        print(f"ERROR [status=invalid]: Could not load scope ({safe_exception_message(exc)})", file=sys.stderr)
        return 2

    res = check_tls_endpoint(
        args.host,
        args.port,
        scope_data=scope_data,
        scope_schema=scope_schema,
        timeout=args.timeout,
        cafile=args.cafile,
    )

    if args.output_dir:
        out_dir = Path(args.output_dir)
        findings_doc = {
            "schema_version": "1.0.0",
            "generated_at": res["timestamp"],
            "assessment_id": scope_data.get("assessment_id", "tls-check"),
            "tool_versions": {"cryptoguard-tls": CRYPTOGUARD_VERSION},
            "findings": res["findings"],
        }
        inv_doc = {
            "schema_version": "1.0.0",
            "generated_at": res["timestamp"],
            "assessment_id": scope_data.get("assessment_id", "tls-check"),
            "coverage_limitations": [res["note"], *list(res.get("untested_checks") or [])],
            "components": [],
        }
        _write_all_outputs(
            out_dir=out_dir,
            assessment_id=scope_data.get("assessment_id", "tls-check"),
            findings_doc=findings_doc,
            inventory_doc=inv_doc,
            scope_data=scope_data,
            scan_metadata={
                "scan_status": res["scan_status"],
                "target": res["endpoint"],
                "files_scanned": 0,
                "files_skipped": 0,
                "errors": res["errors"],
                "tls_performed": res["scan_status"] not in ("blocked", "failed"),
                "protocol_support": res.get("protocol_support", {}),
                "require_network": True,
            },
            permission_result=res["permission_result"],
        )

    proto_summary = ", ".join(
        f"{p}={v['status']}" for p, v in (res.get("protocol_support") or {}).items()
    )
    print(
        f"TLS Check [{res['endpoint']}]: status={res['scan_status']} "
        f"negotiated={res['negotiated_protocol']} protocols=[{proto_summary}] "
        f"findings={len(res['findings'])}"
    )
    if res["scan_status"] in ("blocked", "failed"):
        for err in res["errors"]:
            print(f"  - {err}", file=sys.stderr)
        return 2
    if res["scan_status"] == "partial" and not getattr(args, "allow_partial", False):
        print(
            "TLS CHECK BLOCKED [status=partial]: Incomplete protocol probe coverage fails by default (pass --allow-partial to override).",
            file=sys.stderr,
        )
        return 2

    fail_on = getattr(args, "fail_on", "high")
    if fail_on != "none":
        should_fail, failing_ids = _evaluate_ci_policy(
            res["findings"],
            fail_on=fail_on,
            allow_needs_review=False,
        )
        if should_fail:
            print(
                f"TLS POLICY FAILED (--fail-on={fail_on}): {len(failing_ids)} blocking finding(s): {', '.join(failing_ids[:10])}",
                file=sys.stderr,
            )
            return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cryptoguard",
        description="CryptoGuard — Evidence-based cryptographic security scanner, inventory builder, and CI gate.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def _add_common_scan_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("target", help="Local file or repository directory to scan.")
        p.add_argument("--scope", help="Optional scope manifest YAML/JSON for exclusions & authorization tracking.")
        p.add_argument("--output-dir", "-o", help="Directory to write findings, inventory, CBOM, CSV, Markdown, and HTML reports.")
        p.add_argument("--assessment-id", default="cryptoguard-assessment", help="Assessment identifier.")
        p.add_argument("--audience", choices=["executive", "engineering", "combined"], default="combined")
        p.add_argument("--allow-partial", action="store_true", help="Allow partial scans to proceed instead of failing with exit code 2.")

    p_scan = sub.add_parser("scan", help="Scan a repository or file and generate inventory & reports.")
    _add_common_scan_args(p_scan)
    p_scan.add_argument(
        "--allow-nothing-scanned",
        action="store_true",
        help="Explicit opt-in allowing non-CI `scan` to exit 0 when no eligible files were scanned.",
    )

    p_ci = sub.add_parser("ci", help="Run CryptoGuard scan in CI mode with configurable failure thresholds.")
    _add_common_scan_args(p_ci)
    p_ci.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low", "confirmed", "any", "none"],
        default="high",
        help="Severity/policy level that fails the build (default: high; `any` blocks all findings including needs_review).",
    )
    p_ci.add_argument(
        "--allow-needs-review",
        action="store_true",
        default=None,
        help="Allow manual-review findings without failing CI (default when --fail-on is not `any`; invalid with `--fail-on any`).",
    )
    p_ci.add_argument(
        "--strict-review",
        action="store_false",
        dest="allow_needs_review",
        help="Treat manual-review findings as eligible to fail CI when matched by --fail-on.",
    )

    p_tls = sub.add_parser("tls-check", help="Run an authorized TLS protocol/certificate check against an approved host:port.")
    p_tls.add_argument("--host", required=True, help="Approved target hostname or IP.")
    p_tls.add_argument("--port", required=True, type=int, help="Approved target TCP port.")
    p_tls.add_argument("--scope", required=True, help="Approved scope manifest YAML/JSON.")
    p_tls.add_argument("--output-dir", "-o", help="Directory to write TLS findings & reports.")
    p_tls.add_argument("--timeout", type=float, default=5.0, help="Socket timeout in seconds.")
    p_tls.add_argument("--cafile", help="Optional trusted CA PEM bundle path (for local test servers).")
    p_tls.add_argument(
        "--fail-on",
        choices=["critical", "high", "medium", "low", "confirmed", "any", "none"],
        default="high",
        help="Severity/policy level that returns exit code 1 (default: high; use none to ignore findings).",
    )
    p_tls.add_argument(
        "--allow-partial",
        action="store_true",
        help="Allow partial TLS probe coverage instead of failing with exit code 2.",
    )

    p_cls = sub.add_parser("classify", help="Classify a cryptographic algorithm using NIST/IETF standards.")
    p_cls.add_argument("algorithm", help="Algorithm name (e.g., ML-KEM-768, AES-256-GCM, AES-ECB, RSA-2048).")
    p_cls.add_argument("--key-bits", type=int, help="Optional key size in bits.")
    p_cls.add_argument("--mode", help="Optional block cipher mode (e.g., ECB, CBC, GCM).")
    p_cls.add_argument("--purpose", help="Optional cryptographic purpose.")

    p_val = sub.add_parser("validate", help="Validate CryptoGuard skill structure, schemas, and links.")
    p_val.add_argument("--root", type=Path, default=REPO_ROOT, help="Repository root.")

    args = parser.parse_args(argv)
    if args.command == "scan":
        return _run_scan_command(args, ci_mode=False)
    if args.command == "ci":
        return _run_scan_command(args, ci_mode=True)
    if args.command == "tls-check":
        return _run_tls_check_command(args)
    if args.command == "classify":
        res = classify_algorithm(args.algorithm, key_size_bits=args.key_bits, mode=args.mode, purpose=args.purpose)
        print(json.dumps(res.to_dict(), indent=2))
        return 0
    if args.command == "validate":
        errs = validate_skill_repo(args.root.resolve())
        if errs:
            print("SKILL VALIDATION FAILED:")
            for e in errs:
                print(f"  - {e}")
            return 1
        print("SKILL VALIDATION PASSED.")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
