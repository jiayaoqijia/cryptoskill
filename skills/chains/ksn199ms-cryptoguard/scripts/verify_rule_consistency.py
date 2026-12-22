#!/usr/bin/env python3
"""Verify rule, policy, and schema consistency across CryptoGuard (L-2).

Checks:
1. Built-in rule IDs in scripts/scanner_rules.py are unique and have complete metadata.
2. Semgrep YAML rule IDs under rules/**/*.yaml are unique and have required fields/metadata.
3. Semgrep severity (ERROR/WARNING/INFO) matches metadata.crypto_severity.
4. Every entry in schemas/rule-policy.json maps to valid existing built-in and Semgrep rules,
   with matching CWE and consistent severity levels.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, load_yaml_or_json
import scanner_rules


_VALID_SEVERITIES = {"critical", "high", "medium", "low", "needs_investigation", "informational"}
_VALID_CONFIDENCE = {"high", "medium", "low"}
_VALID_CLASSIFICATIONS = {
    "verified_vulnerability",
    "misconfiguration",
    "deprecation",
    "suspected_pattern",
    "quantum_exposure",
    "informational",
}
_REQUIRED_SEMGREP_META = {
    "short_title",
    "classification",
    "crypto_severity",
    "confidence",
    "cwe",
    "algorithm",
    "recommended_fix",
    "safer_example",
}
_SEMGREP_LEVEL_BY_CRYPTO_SEV = {
    "critical": {"ERROR"},
    "high": {"ERROR"},
    "medium": {"WARNING"},
    "low": {"INFO", "WARNING"},
    "informational": {"INFO"},
    "needs_investigation": {"WARNING", "INFO"},
}


def check_rule_consistency(
    *,
    rules_dir: Path | None = None,
    policy_path: Path | None = None,
    builtin_rules: tuple[scanner_rules.RuleSpec, ...] | None = None,
    policy_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate built-in rules, Semgrep YAML rules, and shared rule-policy mappings."""
    rdir = rules_dir or (REPO_ROOT / "rules")
    ppath = policy_path or (REPO_ROOT / "schemas" / "rule-policy.json")
    builtin_list = builtin_rules if builtin_rules is not None else scanner_rules.build_rule_registry()
    errors: list[str] = []

    builtin_by_id: dict[str, scanner_rules.RuleSpec] = {}
    for spec in builtin_list:
        if spec.rule_id in builtin_by_id:
            errors.append(f"Duplicate built-in rule_id: {spec.rule_id}")
            continue
        builtin_by_id[spec.rule_id] = spec
        if spec.severity not in _VALID_SEVERITIES:
            errors.append(f"Built-in rule {spec.rule_id} has invalid severity {spec.severity!r}")
        if spec.confidence not in _VALID_CONFIDENCE:
            errors.append(f"Built-in rule {spec.rule_id} has invalid confidence {spec.confidence!r}")
        if spec.classification not in _VALID_CLASSIFICATIONS:
            errors.append(f"Built-in rule {spec.rule_id} has invalid classification {spec.classification!r}")
        if not spec.languages:
            errors.append(f"Built-in rule {spec.rule_id} has empty languages tuple")
        if not spec.title.strip() or not spec.why_it_matters.strip() or not spec.recommended_fix.strip():
            errors.append(f"Built-in rule {spec.rule_id} is missing required explanation/remediation text")
        if not spec.cwe_ids:
            errors.append(f"Built-in rule {spec.rule_id} is missing CWE identifiers")

    semgrep_by_id: dict[str, tuple[Path, dict[str, Any]]] = {}
    yaml_files = sorted(rdir.rglob("*.yaml"))
    if not yaml_files:
        errors.append(f"No Semgrep YAML rule files found under {rdir}")

    for ypath in yaml_files:
        try:
            doc = load_yaml_or_json(ypath)
        except Exception as exc:
            errors.append(f"Failed to parse rule YAML {ypath}: {exc}")
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("rules"), list) or not doc["rules"]:
            errors.append(f"Rule file {ypath} must define a non-empty top-level 'rules' list")
            continue

        for idx, rule in enumerate(doc["rules"]):
            if not isinstance(rule, dict):
                errors.append(f"Rule entry #{idx} in {ypath} must be a mapping")
                continue
            rid = str(rule.get("id") or "").strip()
            if not rid:
                errors.append(f"Rule entry #{idx} in {ypath} is missing 'id'")
                continue
            if rid in semgrep_by_id:
                prev_path, _ = semgrep_by_id[rid]
                errors.append(f"Duplicate Semgrep rule id {rid!r} in {ypath} (already defined in {prev_path})")
                continue
            semgrep_by_id[rid] = (ypath, rule)

            if not rule.get("languages") or not isinstance(rule.get("languages"), list):
                errors.append(f"Semgrep rule {rid} ({ypath}) is missing 'languages' list")
            if not str(rule.get("message") or "").strip():
                errors.append(f"Semgrep rule {rid} ({ypath}) is missing 'message'")
            if not any(
                k in rule for k in ("pattern", "patterns", "pattern-either", "pattern-regex")
            ):
                errors.append(f"Semgrep rule {rid} ({ypath}) has no pattern matcher")

            meta = rule.get("metadata")
            if not isinstance(meta, dict):
                errors.append(f"Semgrep rule {rid} ({ypath}) is missing 'metadata' mapping")
                continue
            missing_meta = sorted(_REQUIRED_SEMGREP_META - set(meta.keys()))
            if missing_meta:
                errors.append(f"Semgrep rule {rid} ({ypath}) missing metadata fields: {missing_meta}")

            csev = str(meta.get("crypto_severity") or "").lower()
            ssev = str(rule.get("severity") or "").upper()
            if csev not in _VALID_SEVERITIES:
                errors.append(f"Semgrep rule {rid} has invalid metadata.crypto_severity {csev!r}")
            elif ssev not in _SEMGREP_LEVEL_BY_CRYPTO_SEV.get(csev, set()):
                errors.append(
                    f"Semgrep rule {rid} severity {ssev!r} diverges from metadata.crypto_severity {csev!r}"
                )
            if str(meta.get("confidence") or "").lower() not in _VALID_CONFIDENCE:
                errors.append(f"Semgrep rule {rid} has invalid metadata.confidence {meta.get('confidence')!r}")
            if str(meta.get("classification") or "").lower() not in _VALID_CLASSIFICATIONS:
                errors.append(
                    f"Semgrep rule {rid} has invalid metadata.classification {meta.get('classification')!r}"
                )
            if not re.match(r"^CWE-\d+$", str(meta.get("cwe") or "")):
                errors.append(f"Semgrep rule {rid} has invalid metadata.cwe {meta.get('cwe')!r}")

    policy = policy_override if policy_override is not None else load_json(ppath)
    families = policy.get("rule_families") if isinstance(policy, dict) else None
    if not isinstance(families, list) or not families:
        errors.append(f"Policy file {ppath} missing non-empty 'rule_families' list")
        families = []

    seen_families: set[str] = set()
    for fam in families:
        if not isinstance(fam, dict):
            errors.append("Invalid non-object entry in rule_families")
            continue
        fname = str(fam.get("family") or "").strip()
        bid = str(fam.get("builtin_id") or "").strip()
        sid = str(fam.get("semgrep_id") or "").strip()
        psev = str(fam.get("severity") or "").lower()
        pcwe = str(fam.get("cwe") or "")
        if not fname:
            errors.append("Policy rule_families entry missing 'family'")
            continue
        if fname in seen_families:
            errors.append(f"Duplicate policy family name: {fname!r}")
        seen_families.add(fname)

        bspec = builtin_by_id.get(bid)
        expected_builtin_sev = str(fam.get("builtin_severity") or psev).lower()
        expected_semgrep_sev = str(fam.get("semgrep_severity") or psev).lower()
        if "builtin_severity" in fam and expected_builtin_sev != psev and not str(fam.get("severity_rationale") or "").strip():
            errors.append(
                f"Policy family {fname!r} defines builtin_severity={expected_builtin_sev!r} != {psev!r} without severity_rationale"
            )
        if bspec is None:
            errors.append(f"Policy family {fname!r} references missing built-in rule {bid!r}")
        else:
            if bspec.severity != expected_builtin_sev:
                errors.append(
                    f"Policy family {fname!r} expected built-in severity {expected_builtin_sev!r} diverges from rule {bid!r} ({bspec.severity!r})"
                )
            if pcwe and pcwe not in bspec.cwe_ids:
                errors.append(
                    f"Policy family {fname!r} CWE {pcwe!r} not in built-in rule {bid!r} CWEs {bspec.cwe_ids!r}"
                )

        sentry = semgrep_by_id.get(sid)
        if sentry is None:
            errors.append(f"Policy family {fname!r} references missing Semgrep rule {sid!r}")
        else:
            _, srule = sentry
            smeta = srule.get("metadata") or {}
            scsev = str(smeta.get("crypto_severity") or "").lower()
            if scsev != expected_semgrep_sev:
                errors.append(
                    f"Policy family {fname!r} expected Semgrep severity {expected_semgrep_sev!r} diverges from rule {sid!r} ({scsev!r})"
                )
            scwe = str(smeta.get("cwe") or "")
            if pcwe and scwe != pcwe:
                errors.append(
                    f"Policy family {fname!r} CWE {pcwe!r} diverges from Semgrep rule {sid!r} CWE {scwe!r}"
                )

    return {
        "ok": len(errors) == 0,
        "builtin_count": len(builtin_by_id),
        "semgrep_count": len(semgrep_by_id),
        "policy_family_count": len(seen_families),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify built-in, Semgrep, and policy rule consistency.")
    parser.add_argument("--rules-dir", type=Path, default=REPO_ROOT / "rules")
    parser.add_argument("--policy", type=Path, default=REPO_ROOT / "schemas" / "rule-policy.json")
    args = parser.parse_args(argv)

    result = check_rule_consistency(rules_dir=args.rules_dir, policy_path=args.policy)
    if result["ok"]:
        print(
            "RULE CONSISTENCY PASSED: "
            f"builtin={result['builtin_count']} semgrep={result['semgrep_count']} "
            f"policy_families={result['policy_family_count']}"
        )
        return 0

    print("RULE CONSISTENCY FAILED:", file=sys.stderr)
    for err in result["errors"]:
        print(f"  - {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
