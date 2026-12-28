#!/usr/bin/env python3
"""Validate cryptographic assessment scope manifests and enforce authorization rules.

Fails closed whenever authorization metadata is missing, unapproved, expired,
incomplete, or omits exact target host, port, protocol, or operation approval.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import ipaddress
import re
import socket
import sys
from pathlib import Path
from typing import Any, Callable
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
_NETWORK_OPERATIONS = {"tls-handshake-check", "certificate-inspect", "cloud-posture-read"}
_VALID_PROTOCOLS = {"tls", "https", "ssh", "quic", "smtps", "ldaps"}
_HOSTNAME_RE = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _is_placeholder(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    if lowered in _EXACT_PLACEHOLDERS:
        return True
    return any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def _normalize_host(raw_host: str, *, allow_wildcard: bool = False) -> str:
    """Normalize a hostname, IPv4, or IPv6 literal canonically; fail closed on malformed hosts."""
    if not isinstance(raw_host, str):
        raise ValueError("Host must be a string.")
    host = raw_host.strip()
    if not host or any(ch.isspace() or ord(ch) < 32 for ch in host):
        raise ValueError(f"Malformed target host {raw_host!r}")
    if "@" in host or "/" in host or "\\" in host:
        raise ValueError(f"Ambiguous or malformed target host {raw_host!r}")

    if host.startswith("[") or host.endswith("]"):
        if not (host.startswith("[") and host.endswith("]")):
            raise ValueError(f"Unbalanced IPv6 brackets in target host {raw_host!r}")
        inner = host[1:-1]
        if not inner:
            raise ValueError(f"Empty IPv6 host literal {raw_host!r}")
        host = inner

    # Strip optional IPv6 zone identifier only after validating address body
    addr_candidate = host.split("%", 1)[0] if "%" in host else host
    if ":" in addr_candidate:
        try:
            ip_obj = ipaddress.ip_address(addr_candidate)
            return ip_obj.compressed.lower()
        except ValueError as exc:
            raise ValueError(f"Invalid IPv6 host {raw_host!r}: {exc}") from exc

    # IPv4 check
    try:
        ip_obj = ipaddress.ip_address(host)
        return ip_obj.compressed.lower()
    except ValueError:
        pass

    lowered = host.rstrip(".").lower()
    if allow_wildcard and lowered.startswith("*."):
        suffix = lowered[2:]
        if not suffix or "*" in suffix or "." not in suffix or not _HOSTNAME_RE.fullmatch(suffix):
            raise ValueError(f"Invalid wildcard exclusion host {raw_host!r}")
        return f"*.{suffix}"

    if "*" in lowered or not _HOSTNAME_RE.fullmatch(lowered):
        raise ValueError(f"Invalid target hostname {raw_host!r}")
    return lowered


def _validate_port_value(port: int) -> int:
    if isinstance(port, bool) or not isinstance(port, int) or port < 1 or port > 65535:
        raise ValueError(f"Invalid port {port!r}; expected integer 1..65535.")
    return port


def parse_target_spec(
    target: str,
    default_protocol: str | None = None,
    *,
    allow_wildcard: bool = False,
) -> tuple[str, int | None, str | None]:
    """Parse `host`, `host:port`, `[ipv6]:port`, bare `ipv6`, or `scheme://host[:port]` into (host, port, protocol)."""
    if not isinstance(target, str) or not target.strip():
        raise ValueError(f"Invalid empty target specification {target!r}")
    raw = target.strip()
    if any(ord(ch) < 32 or ch.isspace() for ch in raw):
        raise ValueError(f"Malformed target specification {target!r}")

    eff_default_proto = default_protocol.strip().lower() if isinstance(default_protocol, str) and default_protocol.strip() else None

    if "://" in raw:
        parsed = urlparse(raw)
        if not parsed.scheme or parsed.username is not None or parsed.password is not None:
            raise ValueError(f"Malformed or credential-bearing URL target {target!r}")
        proto = parsed.scheme.lower()
        if proto not in _VALID_PROTOCOLS:
            raise ValueError(f"Unsupported or invalid target protocol {proto!r} in {target!r}")
        if not parsed.netloc or not parsed.hostname:
            raise ValueError(f"Missing host in URL target {target!r}")
        try:
            port_val = parsed.port
        except ValueError as exc:
            raise ValueError(f"Invalid port in URL target {target!r}: {exc}") from exc
        if port_val is not None:
            _validate_port_value(port_val)
        else:
            port_val = _DEFAULT_PORTS.get(proto)
        norm_host = _normalize_host(parsed.hostname, allow_wildcard=allow_wildcard)
        return norm_host, port_val, proto

    # Bracketed IPv6 (`[::1]` or `[::1]:443`)
    if raw.startswith("["):
        close_idx = raw.find("]")
        if close_idx == -1:
            raise ValueError(f"Unclosed IPv6 bracket in target {target!r}")
        host_body = raw[: close_idx + 1]
        remainder = raw[close_idx + 1 :]
        port_val = None
        if remainder:
            if not remainder.startswith(":") or not remainder[1:].isdigit():
                raise ValueError(f"Malformed port suffix in IPv6 target {target!r}")
            port_val = _validate_port_value(int(remainder[1:]))
        return _normalize_host(host_body, allow_wildcard=allow_wildcard), port_val, eff_default_proto

    # Bare IPv6 address (contains multiple colons)
    if raw.count(":") >= 2:
        norm_v6 = _normalize_host(raw, allow_wildcard=allow_wildcard)
        return norm_v6, None, eff_default_proto

    # Host:port (single colon)
    if ":" in raw:
        host_part, port_part = raw.split(":", 1)
        if not host_part or not port_part.isdigit():
            raise ValueError(f"Invalid host:port target {target!r}")
        port_val = _validate_port_value(int(port_part))
        return _normalize_host(host_part, allow_wildcard=allow_wildcard), port_val, eff_default_proto

    return _normalize_host(raw, allow_wildcard=allow_wildcard), None, eff_default_proto


def _parse_cidr_exclusion(raw_entry: str) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, int | None] | None:
    """Parse an IPv4/IPv6 CIDR network exclusion (optional `[cidr]:port` or `cidr`) or raise ValueError if malformed."""
    entry = raw_entry.strip()
    if "/" not in entry or "://" in entry:
        return None
    port_val: int | None = None
    cidr_body = entry
    if entry.startswith("["):
        close_idx = entry.find("]")
        if close_idx == -1:
            raise ValueError(f"Unbalanced brackets in CIDR exclusion {raw_entry!r}")
        cidr_body = entry[1:close_idx]
        remainder = entry[close_idx + 1 :]
        if remainder:
            if not remainder.startswith(":") or not remainder[1:].isdigit():
                raise ValueError(f"Malformed port suffix in CIDR exclusion {raw_entry!r}")
            port_val = _validate_port_value(int(remainder[1:]))
    net = ipaddress.ip_network(cidr_body, strict=False)
    return net, port_val


def _validate_exclusion_entries(exclusion_entries: list[Any], *, field_name: str = "exclusions.hosts") -> list[str]:
    """Validate exclusion entries fail-closed so empty or malformed CIDRs/hosts/paths are rejected (M1 + Finding 5)."""
    errs: list[str] = []
    for entry in exclusion_entries:
        if not isinstance(entry, str) or not entry.strip():
            errs.append(f"Invalid empty or non-string {field_name} entry {entry!r}.")
            continue
        raw_entry = entry.strip()
        if field_name != "exclusions.hosts":
            continue
        try:
            cidr_res = _parse_cidr_exclusion(raw_entry)
            if cidr_res is None:
                parse_target_spec(raw_entry, allow_wildcard=True)
        except ValueError as exc:
            errs.append(f"Invalid {field_name} entry {raw_entry!r}: {exc}")
    return errs


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.split("%", 1)[0])
        return True
    except ValueError:
        return False


def _has_cidr_exclusions(exclusion_entries: list[Any]) -> bool:
    for entry in exclusion_entries:
        if not isinstance(entry, str):
            continue
        try:
            if _parse_cidr_exclusion(entry.strip()) is not None:
                return True
        except ValueError:
            continue
    return False


def resolve_host_ips(
    host: str,
    port: int | None = None,
    *,
    resolver: Callable[..., list[Any]] | None = None,
) -> list[str]:
    """Resolve a host to normalized IPv4/IPv6 strings; raise ValueError on resolution failure."""
    stripped = host.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        stripped = stripped[1:-1]
    base_ip = stripped.split("%", 1)[0]
    try:
        return [ipaddress.ip_address(base_ip).compressed.lower()]
    except ValueError:
        pass

    fn = resolver or socket.getaddrinfo
    try:
        infos = fn(stripped, port or 443, type=socket.SOCK_STREAM)
    except TypeError:
        infos = fn(stripped, port or 443)
    except OSError as exc:
        raise ValueError(f"DNS resolution failed for {stripped!r}: {safe_exception_message(exc)}") from exc

    ips: list[str] = []
    seen: set[str] = set()
    for item in infos or ():
        if isinstance(item, str):
            cand = item
        elif isinstance(item, (tuple, list)) and len(item) >= 5 and isinstance(item[4], (tuple, list)) and item[4]:
            cand = str(item[4][0])
        else:
            continue
        cand_clean = cand.split("%", 1)[0]
        try:
            norm_ip = ipaddress.ip_address(cand_clean).compressed.lower()
        except ValueError:
            continue
        if norm_ip not in seen:
            seen.add(norm_ip)
            ips.append(norm_ip)
    if not ips:
        raise ValueError(f"DNS resolution returned zero IP addresses for {stripped!r}.")
    return ips


def check_resolved_ips_against_exclusions(
    norm_host: str,
    eff_port: int | None,
    resolved_ips: list[str],
    exclusion_entries: list[Any],
) -> tuple[bool, str | None, str | None]:
    """Check every resolved IP against exclusions.hosts; returns (excluded, offending_ip, matched_rule)."""
    for ip_str in resolved_ips:
        excluded, matched_rule = _is_host_excluded(ip_str, eff_port, exclusion_entries)
        if excluded:
            return True, ip_str, matched_rule
    return False, None, None


def _is_host_excluded(norm_host: str, eff_port: int | None, exclusion_entries: list[Any]) -> tuple[bool, str | None]:
    """Check normalized exact, CIDR (IPv4/IPv6), port-specific, or narrow `*.domain` wildcard host exclusions (M1)."""
    host_ip: ipaddress.IPv4Address | ipaddress.IPv6Address | None = None
    try:
        host_ip = ipaddress.ip_address(norm_host)
    except ValueError:
        host_ip = None

    for entry in exclusion_entries:
        raw_entry = str(entry).strip()
        if not raw_entry:
            continue
        try:
            cidr_res = _parse_cidr_exclusion(raw_entry)
        except ValueError:
            if raw_entry.lower() == norm_host:
                return True, raw_entry
            continue
        if cidr_res is not None:
            net_obj, ex_port = cidr_res
            if ex_port is not None and eff_port != ex_port:
                continue
            if host_ip is not None and host_ip.version == net_obj.version and host_ip in net_obj:
                return True, raw_entry
            continue
        try:
            ex_host, ex_port, _ = parse_target_spec(raw_entry, allow_wildcard=True)
        except ValueError:
            if raw_entry.lower() == norm_host:
                return True, raw_entry
            continue
        if ex_port is not None and eff_port != ex_port:
            continue
        if ex_host.startswith("*."):
            suffix = ex_host[1:]  # `.example.test`
            if norm_host.endswith(suffix) and norm_host != ex_host[2:]:
                return True, raw_entry
        elif norm_host == ex_host:
            return True, raw_entry
    return False, None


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
    resolved_ips: list[str] | None = None,
    resolve_dns: bool | None = None,
    dns_resolver: Callable[..., list[Any]] | None = None,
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

    ex_hosts_top: list[Any] = []
    if isinstance(exclusions, dict):
        for ex_field in ("hosts", "paths", "checks"):
            raw_ex = exclusions.get(ex_field)
            if raw_ex is not None and not isinstance(raw_ex, list):
                errors.append(f"Invalid exclusions.{ex_field}: expected list.")
                status = "invalid"
            elif isinstance(raw_ex, list) and raw_ex:
                ex_errs = _validate_exclusion_entries(raw_ex, field_name=f"exclusions.{ex_field}")
                if ex_errs:
                    errors.extend(ex_errs)
                    status = "invalid"
        if isinstance(exclusions.get("hosts"), list):
            ex_hosts_top = exclusions["hosts"]

    validated_resolved_ips: list[str] = []

    allowed_ops = auth.get("allowed_operations")
    has_target_arg = bool(target_host or target_port is not None or target_protocol)
    needs_op_auth = bool(required_operation or require_network or has_target_arg)
    if needs_op_auth:
        if not isinstance(allowed_ops, list) or not allowed_ops:
            errors.append(
                "Authorization denied: authorization.allowed_operations must be a non-empty list for requested operation or network scan."
            )
            if status == "approved":
                status = "rejected"
        elif required_operation:
            if required_operation not in allowed_ops:
                errors.append(f"Operation {required_operation!r} is not permitted by authorization.allowed_operations.")
                if status == "approved":
                    status = "rejected"
        elif require_network and not any(op in _NETWORK_OPERATIONS for op in allowed_ops):
            errors.append(
                "Authorization denied: authorization.allowed_operations does not authorize any network scanning operation."
            )
            if status == "approved":
                status = "rejected"

    scan_mode = auth.get("scan_mode")
    if require_network or has_target_arg:
        if constraints.get("allow_network_scanning") is not True:
            errors.append("Network scan denied: constraints.allow_network_scanning is not true.")
            if status == "approved":
                status = "rejected"
        if scan_mode not in ("active-tls-authorized", "cloud-read-only"):
            errors.append(f"Network scan denied: authorization.scan_mode {scan_mode!r} does not allow active scanning.")
            if status == "approved":
                status = "rejected"

        endpoints = targets.get("endpoints", []) if isinstance(targets, dict) else []
        if not isinstance(endpoints, list) or not endpoints:
            errors.append("Network scan denied: targets.endpoints must contain at least one approved endpoint.")
            if status == "approved":
                status = "incomplete"

        # Reject port-only / protocol-only calls where host is missing
        if (target_port is not None or target_protocol) and not (target_host and str(target_host).strip()):
            errors.append("Target authorization denied: target_host is required when specifying target_port or target_protocol.")
            if status == "approved":
                status = "invalid"

        if target_host is not None:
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

            eff_port: int | None = None
            if target_port is not None:
                try:
                    eff_port = _validate_port_value(target_port)
                except ValueError as exc:
                    errors.append(str(exc))
                    return {
                        "status": "invalid",
                        "approved": False,
                        "assessment_id": scope.get("assessment_id"),
                        "scan_mode": scan_mode,
                        "errors": errors,
                    }
                if parsed_port is not None and parsed_port != eff_port:
                    errors.append(
                        f"Ambiguous target port: target_host port {parsed_port} conflicts with target_port {eff_port}."
                    )
                    if status == "approved":
                        status = "invalid"
            else:
                eff_port = parsed_port

            eff_proto = (target_protocol or parsed_proto or "").strip().lower() or None
            if target_protocol and parsed_proto and target_protocol.strip().lower() != parsed_proto:
                errors.append(
                    f"Ambiguous target protocol: target_host scheme {parsed_proto!r} conflicts with target_protocol {target_protocol!r}."
                )
                if status == "approved":
                    status = "invalid"

            # Never allow host-only or protocol-omitted targets to bypass port/protocol verification
            if eff_port is None:
                errors.append(
                    f"Target authorization denied: port must be explicitly specified for host {parsed_host!r}."
                )
                if status == "approved":
                    status = "rejected"
            if eff_proto is None:
                errors.append(
                    f"Target authorization denied: protocol must be explicitly specified for host {parsed_host!r}."
                )
                if status == "approved":
                    status = "rejected"

            ex_hosts = ex_hosts_top
            has_cidr_ex = _has_cidr_exclusions(ex_hosts)
            if isinstance(ex_hosts, list) and ex_hosts:
                excluded, matched_rule = _is_host_excluded(parsed_host, eff_port, ex_hosts)
                if excluded:
                    errors.append(
                        f"Target {target_host!r} is explicitly listed in exclusions.hosts ({matched_rule!r})."
                    )
                    if status == "approved":
                        status = "rejected"

                # Enforce hostname-to-IP exclusion checking when CIDR rules exist or DNS verification is requested (Finding 5).
                should_check_dns = (
                    resolved_ips is not None
                    or resolve_dns is True
                    or (resolve_dns is None and has_cidr_ex and not _is_ip_literal(parsed_host))
                )
                if should_check_dns:
                    try:
                        ips_to_check = (
                            [ipaddress.ip_address(str(ip).split("%", 1)[0]).compressed.lower() for ip in resolved_ips]
                            if resolved_ips is not None
                            else resolve_host_ips(parsed_host, eff_port, resolver=dns_resolver)
                        )
                        if not ips_to_check:
                            raise ValueError(f"No resolved IPs available for {parsed_host!r}.")
                        validated_resolved_ips = ips_to_check
                        ip_excl, bad_ip, ip_rule = check_resolved_ips_against_exclusions(
                            parsed_host, eff_port, ips_to_check, ex_hosts
                        )
                        if ip_excl:
                            errors.append(
                                f"Target {target_host!r} resolved to excluded IP {bad_ip!r} matching exclusions.hosts ({ip_rule!r})."
                            )
                            if status == "approved":
                                status = "rejected"
                    except ValueError as exc:
                        errors.append(
                            f"Target authorization denied: could not verify resolved IPs for {parsed_host!r} against exclusions ({exc})."
                        )
                        if status == "approved":
                            status = "rejected"

            normalized_endpoints: list[tuple[str, Any, str]] = []
            for ep in endpoints if isinstance(endpoints, list) else []:
                if not isinstance(ep, dict):
                    continue
                try:
                    ep_host = _normalize_host(str(ep.get("host", "")))
                except ValueError:
                    continue
                normalized_endpoints.append((ep_host, ep.get("port"), str(ep.get("protocol", "")).strip().lower()))

            matched_host_eps = [ep for ep in normalized_endpoints if ep[0] == parsed_host]
            if not matched_host_eps:
                errors.append(f"Target host {parsed_host!r} is NOT in authorized targets.endpoints.")
                if status == "approved":
                    status = "rejected"
            elif eff_port is not None:
                port_matched = [ep for ep in matched_host_eps if ep[1] == eff_port]
                if not port_matched:
                    allowed_ports = [str(ep[1]) for ep in matched_host_eps]
                    errors.append(
                        f"Target port {eff_port} on {parsed_host!r} is NOT authorized "
                        f"(authorized ports: {', '.join(allowed_ports)})."
                    )
                    if status == "approved":
                        status = "rejected"
                elif eff_proto is not None:
                    proto_matched = [ep for ep in port_matched if ep[2] == eff_proto]
                    if not proto_matched:
                        errors.append(f"Protocol {eff_proto!r} is NOT authorized for {parsed_host}:{eff_port}.")
                        if status == "approved":
                            status = "rejected"
        else:
            # Manifest-only validation (`target_host is None`): enforce exclusions consistently on every declared endpoint (Finding 5).
            has_cidr_ex = _has_cidr_exclusions(ex_hosts_top)
            for ep in endpoints if isinstance(endpoints, list) else []:
                if not isinstance(ep, dict):
                    errors.append("Malformed endpoint entry in targets.endpoints (expected object).")
                    if status == "approved":
                        status = "invalid"
                    continue
                try:
                    ep_host = _normalize_host(str(ep.get("host", "")))
                    ep_port = _validate_port_value(ep.get("port"))
                except ValueError as exc:
                    errors.append(f"Invalid declared endpoint in targets.endpoints: {exc}")
                    if status == "approved":
                        status = "invalid"
                    continue
                excluded, matched_rule = _is_host_excluded(ep_host, ep_port, ex_hosts_top)
                if excluded:
                    errors.append(
                        f"Declared endpoint {ep_host}:{ep_port} is excluded by exclusions.hosts ({matched_rule!r})."
                    )
                    if status == "approved":
                        status = "rejected"
                    continue
                if resolve_dns is True or (resolve_dns is None and has_cidr_ex and not _is_ip_literal(ep_host)):
                    try:
                        ep_ips = resolve_host_ips(ep_host, ep_port, resolver=dns_resolver)
                        ip_excl, bad_ip, ip_rule = check_resolved_ips_against_exclusions(
                            ep_host, ep_port, ep_ips, ex_hosts_top
                        )
                        if ip_excl:
                            errors.append(
                                f"Declared endpoint {ep_host}:{ep_port} resolves to excluded IP {bad_ip!r} ({ip_rule!r})."
                            )
                            if status == "approved":
                                status = "rejected"
                    except ValueError as exc:
                        errors.append(
                            f"Declared endpoint {ep_host}:{ep_port} failed DNS verification against CIDR exclusions ({exc})."
                        )
                        if status == "approved":
                            status = "rejected"

    return {
        "status": "approved" if not errors else status,
        "approved": len(errors) == 0,
        "assessment_id": scope.get("assessment_id"),
        "scan_mode": scan_mode,
        "resolved_ips": validated_resolved_ips,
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
    parser.add_argument("--resolve-dns", action="store_true", help="Resolve hostnames and enforce exclusions against resolved IPs.")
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
        resolve_dns=True if args.resolve_dns else None,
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
