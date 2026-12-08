#!/usr/bin/env python3
"""Validate cryptographic assessment scope manifests and enforce authorization rules.

Fails closed whenever authorization metadata is missing, unapproved, expired,
or omits target approval for requested network/cloud scans.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, load_yaml_or_json, parse_iso_datetime, validate_against_schema


_PLACEHOLDER_PREFIXES = ("replace_with", "tbd", "todo", "example", "placeholder", "n/a")


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    return any(lowered.startswith(prefix) or lowered == prefix for prefix in _PLACEHOLDER_PREFIXES)


def validate_scope_data(
    scope: Any,
    schema: dict[str, Any],
    *,
    require_network: bool = False,
    target_host: str | None = None,
    reference_time: _dt.datetime | None = None,
) -> list[str]:
    """Validate a loaded scope manifest and return a list of policy/schema errors."""
    errors = validate_against_schema(scope, schema)
    if errors or not isinstance(scope, dict):
        return errors or ["Scope document must be a JSON/YAML object."]

    auth = scope.get("authorization", {})
    constraints = scope.get("constraints", {})
    targets = scope.get("targets", {})
    exclusions = scope.get("exclusions", {})

    if auth.get("approved") is not True:
        errors.append("Authorization denied: authorization.approved must be explicitly true.")

    for field in ("authorized_by", "authorization_reference"):
        val = str(auth.get(field, ""))
        if _is_placeholder(val):
            errors.append(f"Authorization denied: authorization.{field} contains placeholder or empty value.")

    now = reference_time or _dt.datetime.now(tz=_dt.timezone.utc)
    try:
        valid_from = parse_iso_datetime(str(auth["valid_from"]))
        valid_until = parse_iso_datetime(str(auth["valid_until"]))
        if valid_until <= valid_from:
            errors.append("Authorization window invalid: valid_until must be after valid_from.")
        elif now < valid_from or now > valid_until:
            errors.append(f"Authorization expired or not yet active at {now.isoformat()}.")
    except (KeyError, ValueError) as exc:
        errors.append(f"Invalid authorization validity timestamps: {exc}")

    if constraints.get("external_transmission_allowed") is True and auth.get("approved") is not True:
        errors.append("Policy violation: external transmission requires explicit authorization.")

    scan_mode = auth.get("scan_mode")
    if require_network or target_host:
        if constraints.get("allow_network_scanning") is not True:
            errors.append("Network scan denied: constraints.allow_network_scanning is not true.")
        if scan_mode not in ("active-tls-authorized", "cloud-read-only"):
            errors.append(f"Network scan denied: authorization.scan_mode {scan_mode!r} does not allow active scanning.")
        endpoints = targets.get("endpoints", [])
        if not endpoints:
            errors.append("Network scan denied: targets.endpoints must contain at least one approved endpoint.")
        if target_host:
            host_only = target_host.split(":")[0].lower()
            excluded_hosts = {str(h).lower() for h in exclusions.get("hosts", [])}
            if host_only in excluded_hosts:
                errors.append(f"Target {target_host!r} is explicitly listed in exclusions.hosts.")
            allowed_hosts = {str(ep.get("host", "")).lower() for ep in endpoints}
            if host_only not in allowed_hosts:
                errors.append(f"Target {target_host!r} is NOT in authorized targets.endpoints.")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate scope manifest and authorization policy.")
    parser.add_argument("--scope", required=True, type=Path, help="Path to scope YAML or JSON manifest.")
    parser.add_argument(
        "--schema",
        type=Path,
        default=REPO_ROOT / "schemas" / "scope.schema.json",
        help="Path to scope JSON schema.",
    )
    parser.add_argument("--require-network", action="store_true", help="Require active network scanning authorization.")
    parser.add_argument("--target-host", help="Verify a specific host[:port] is authorized and not excluded.")
    parser.add_argument("--reference-time", help="Override current UTC ISO-8601 time for deterministic checks.")
    args = parser.parse_args(argv)

    try:
        scope_data = load_yaml_or_json(args.scope)
        schema = load_json(args.schema)
        ref_dt = parse_iso_datetime(args.reference_time) if args.reference_time else None
    except Exception as exc:
        print(f"FAIL: could not parse scope or schema: {exc}", file=sys.stderr)
        return 2

    errors = validate_scope_data(
        scope_data,
        schema,
        require_network=args.require_network,
        target_host=args.target_host,
        reference_time=ref_dt,
    )
    if errors:
        print("SCOPE VALIDATION FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"SCOPE VALIDATION PASSED: assessment_id={scope_data['assessment_id']} mode={scope_data['authorization']['scan_mode']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
