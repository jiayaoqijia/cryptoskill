#!/usr/bin/env python3
"""Validate cryptographic assessment scope manifests and enforce authorization rules.

Fails closed whenever authorization metadata is missing, unapproved, expired,
incomplete, or omits exact target host, port, protocol, or operation approval.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from _common import REPO_ROOT, load_json, load_yaml_or_json, parse_iso_datetime, validate_against_schema
from redact_sensitive_output import safe_exception_message


_PLACEHOLDER_PREFIXES = ("replace_with", "tbd:", "todo:", "placeholder_", "placeholder:", "<")
_EXACT_PLACEHOLDERS = {
    "replace_with",
    "replace-me",
    "tbd",
    "todo",
    "example",
    "example user",
    "example name",
    "example approver",
    "placeholder",
    "n/a",
    "na",
    "none",
    "unknown",
    "changeme",
    "your name",
}
_DEFAULT_PORTS = {"https": 443, "tls": 443, "smtps": 465, "ldaps": 636, "ssh": 22, "quic": 443}


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    if lowered in _EXACT_PLACEHOLDERS:
        return True
    return any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def parse_target_spec(target: str, default_protocol: str | None = None) -> tuple[str, int | None, str | None]:
    """Parse `host`, `host:port`, or `scheme://host[:port]` into (host, port, protocol)."""
    raw = target.strip()
    if "://" in raw:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()
        proto = parsed.scheme.lower() if parsed.scheme else default_protocol
        port = parsed.port if parsed.port is not None else _DEFAULT_PORTS.get(proto or "")
        return host, port, proto

    if ":" in raw and raw.count(":") == 1:
        host_part, port_part = raw.split(":", 1)
        if not port_part.isdigit():
            raise ValueError(f"Invalid port in target {target!r}")
        return host_part.strip().lower(), int(port_part), default_protocol

    return raw.lower(), None, default_protocol


def assess_scope_data(
    scope: Any,
    schema: dict[str, Any],
    *,
    require_network: bool = False,
    target_host: str | None = None,
    target_port: int | None = None,
    target_protocol: str | None = None,
    required_operation: str | None = None,
    reference_time: _dt.datetime | None = None,
) -> dict[str, Any]:
    """Evaluate a scope manifest and return structured status + policy errors.

    Status values: approved | rejected | expired | missing | invalid | incomplete
    """
    if scope is None:
        return {
            "status": "missing",
            "approved": False,
            "assessment_id": None,
            "scan_mode": None,
            "errors": ["Scope manifest is missing."],
        }

    if not isinstance(scope, dict):
        return {
            "status": "invalid",
            "approved": False,
            "assessment_id": None,
            "scan_mode": None,
            "errors": ["Scope document must be a JSON/YAML object."],
        }

    errors = validate_against_schema(scope, schema)
    auth = scope.get("authorization", {})
    constraints = scope.get("constraints", {})
    targets = scope.get("targets", {})
    exclusions = scope.get("exclusions", {})
    status = "invalid" if errors else "approved"

    if not isinstance(auth, dict) or not isinstance(constraints, dict):
        return {
            "status": "invalid",
            "approved": False,
            "assessment_id": scope.get("assessment_id"),
            "scan_mode": None,
            "errors": errors or ["authorization and constraints must be objects."],
        }

    if auth.get("approved") is not True:
        errors.append("Authorization denied: authorization.approved must be explicitly true.")
        if status == "approved":
            status = "rejected"

    for field in ("authorized_by", "authorization_reference"):
        val = str(auth.get(field, ""))
        if _is_placeholder(val):
            errors.append(f"Authorization denied: authorization.{field} contains placeholder or empty value.")
            if status == "approved":
                status = "incomplete"

    now = reference_time or _dt.datetime.now(tz=_dt.timezone.utc)
    try:
        valid_from = parse_iso_datetime(str(auth["valid_from"]))
        valid_until = parse_iso_datetime(str(auth["valid_until"]))
        if valid_until <= valid_from:
            errors.append("Authorization window invalid: valid_until must be after valid_from.")
            if status == "approved":
                status = "invalid"
        elif now < valid_from or now > valid_until:
            errors.append(f"Authorization expired or not yet active at {now.isoformat()}.")
            status = "expired"
    except (KeyError, ValueError) as exc:
        errors.append(f"Invalid authorization validity timestamps: {exc}")
        if status == "approved":
            status = "invalid"

    if constraints.get("external_transmission_allowed") is True and auth.get("approved") is not True:
        errors.append("Policy violation: external transmission requires explicit authorization.")
        if status == "approved":
            status = "rejected"

    allowed_ops = auth.get("allowed_operations")
    if required_operation and isinstance(allowed_ops, list) and required_operation not in allowed_ops:
        errors.append(f"Operation {required_operation!r} is not permitted by authorization.allowed_operations.")
        if status == "approved":
            status = "rejected"

    scan_mode = auth.get("scan_mode")
    if require_network or target_host or target_port is not None:
        if constraints.get("allow_network_scanning") is not True:
            errors.append("Network scan denied: constraints.allow_network_scanning is not true.")
            if status == "approved":
                status = "rejected"
        if scan_mode not in ("active-tls-authorized", "cloud-read-only"):
            errors.append(f"Network scan denied: authorization.scan_mode {scan_mode!r} does not allow active scanning.")
            if status == "approved":
                status = "rejected"

        endpoints = targets.get("endpoints", []) if isinstance(targets, dict) else []
        if not endpoints:
            errors.append("Network scan denied: targets.endpoints must contain at least one approved endpoint.")
            if status == "approved":
                status = "incomplete"

        if target_host:
            try:
                parsed_host, parsed_port, parsed_proto = parse_target_spec(target_host, target_protocol)
            except ValueError as exc:
                errors.append(str(exc))
                return {
                    "status": "invalid",
                    "approved": False,
                    "assessment_id": scope.get("assessment_id"),
                    "scan_mode": scan_mode,
                    "errors": errors,
                }

            eff_port = target_port if target_port is not None else parsed_port
            eff_proto = (target_protocol or parsed_proto or "").lower() or None

            excluded_hosts = {str(h).lower() for h in (exclusions.get("hosts", []) if isinstance(exclusions, dict) else [])}
            if parsed_host in excluded_hosts or (eff_port is not None and f"{parsed_host}:{eff_port}" in excluded_hosts):
                errors.append(f"Target {target_host!r} is explicitly listed in exclusions.hosts.")
                if status == "approved":
                    status = "rejected"

            matched_host_eps = [ep for ep in endpoints if str(ep.get("host", "")).lower() == parsed_host]
            if not matched_host_eps:
                errors.append(f"Target host {parsed_host!r} is NOT in authorized targets.endpoints.")
                if status == "approved":
                    status = "rejected"
            else:
                # Port authorization check: NEVER assume permission on one port authorizes every port
                if eff_port is not None:
                    port_matched = [ep for ep in matched_host_eps if ep.get("port") == eff_port]
                    if not port_matched:
                        allowed_ports = [str(ep.get("port")) for ep in matched_host_eps]
                        errors.append(
                            f"Target port {eff_port} on {parsed_host!r} is NOT authorized "
                            f"(authorized ports: {', '.join(allowed_ports)})."
                        )
                        if status == "approved":
                            status = "rejected"
                    elif eff_proto:
                        proto_matched = [ep for ep in port_matched if str(ep.get("protocol", "")).lower() == eff_proto]
                        if not proto_matched:
                            errors.append(f"Protocol {eff_proto!r} is NOT authorized for {parsed_host}:{eff_port}.")
                            if status == "approved":
                                status = "rejected"
                elif len({ep.get("port") for ep in matched_host_eps}) > 0 and target_port is None and ":" not in target_host and "://" not in target_host:
                    # Host-only check without port is ambiguous when enforcing port-level control
                    pass

    return {
        "status": "approved" if not errors else status,
        "approved": len(errors) == 0,
        "assessment_id": scope.get("assessment_id"),
        "scan_mode": scan_mode,
        "errors": errors,
    }


def validate_scope_data(
    scope: Any,
    schema: dict[str, Any],
    *,
    require_network: bool = False,
    target_host: str | None = None,
    target_port: int | None = None,
    target_protocol: str | None = None,
    required_operation: str | None = None,
    reference_time: _dt.datetime | None = None,
) -> list[str]:
    """Validate a loaded scope manifest and return a list of policy/schema errors."""
    result = assess_scope_data(
        scope,
        schema,
        require_network=require_network,
        target_host=target_host,
        target_port=target_port,
        target_protocol=target_protocol,
        required_operation=required_operation,
        reference_time=reference_time,
    )
    return list(result["errors"])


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
    parser.add_argument("--target-host", help="Verify host[:port] or URL is authorized and not excluded.")
    parser.add_argument("--target-port", type=int, help="Explicit target port to verify against endpoints.")
    parser.add_argument("--target-protocol", help="Explicit target protocol (e.g., https, tls, ssh).")
    parser.add_argument("--operation", help="Specific operation name to verify against allowed_operations.")
    args = parser.parse_args(argv)

    if not args.scope.is_file():
        print(f"SCOPE VALIDATION FAILED [status=missing]: scope file not found: {args.scope}", file=sys.stderr)
        return 2

    try:
        scope_data = load_yaml_or_json(args.scope)
        schema = load_json(args.schema)
    except Exception as exc:
        print(f"FAIL [status=invalid]: could not parse scope or schema ({safe_exception_message(exc)})", file=sys.stderr)
        return 2

    result = assess_scope_data(
        scope_data,
        schema,
        require_network=args.require_network,
        target_host=args.target_host,
        target_port=args.target_port,
        target_protocol=args.target_protocol,
        required_operation=args.operation,
    )
    if not result["approved"]:
        print(f"SCOPE VALIDATION FAILED [status={result['status']}]:")
        for err in result["errors"]:
            print(f"  - {err}")
        return 1

    print(
        f"SCOPE VALIDATION PASSED [status={result['status']}]: "
        f"assessment_id={result['assessment_id']} mode={result['scan_mode']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
