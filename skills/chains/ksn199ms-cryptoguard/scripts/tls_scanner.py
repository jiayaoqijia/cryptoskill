#!/usr/bin/env python3
"""Authorized TLS/SSL verification module with safe socket error handling.

Requires validated scope permission (host, port, protocol, approval, non-expiry)
before opening network connections. Distinguishes verified negotiation failures
from unexecuted/unreachable checks so untested TLS claims are never misreported.
"""

from __future__ import annotations

import datetime as _dt
import socket
import ssl
import warnings
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, load_yaml_or_json, utc_now_iso
from redact_sensitive_output import safe_exception_message
from validate_scope import assess_scope_data


def _probe_tls_version(
    host: str,
    port: int,
    *,
    min_version: ssl.TLSVersion,
    max_version: ssl.TLSVersion,
    timeout: float,
    cafile: str | None = None,
    verify_cert: bool = True,
) -> dict[str, Any]:
    """Attempt a single bounded TLS handshake and return observed status."""
    ctx = ssl.create_default_context(cafile=cafile) if verify_cert else ssl._create_unverified_context()
    if verify_cert:
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = min_version
    ctx.maximum_version = max_version

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls_sock:
                cert = tls_sock.getpeercert()
                cipher = tls_sock.cipher()
                return {
                    "connected": True,
                    "negotiated_version": tls_sock.version(),
                    "cipher_name": cipher[0] if cipher else None,
                    "cipher_protocol": cipher[1] if cipher else None,
                    "cipher_bits": cipher[2] if cipher else None,
                    "cert_subject": str(cert.get("subject", "")) if cert else None,
                    "cert_issuer": str(cert.get("issuer", "")) if cert else None,
                    "cert_not_after": cert.get("notAfter") if cert else None,
                    "error_type": None,
                    "error_message": None,
                }
    except ssl.SSLCertVerificationError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "certificate_validation_error",
            "error_message": safe_exception_message(exc),
        }
    except ssl.SSLError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "tls_handshake_error",
            "error_message": safe_exception_message(exc),
        }
    except socket.gaierror as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "dns_resolution_failed",
            "error_message": safe_exception_message(exc),
        }
    except TimeoutError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "connection_timeout",
            "error_message": safe_exception_message(exc),
        }
    except ConnectionRefusedError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "connection_refused",
            "error_message": safe_exception_message(exc),
        }
    except OSError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "network_unreachable",
            "error_message": safe_exception_message(exc),
        }


def _probe_legacy_tls_version(
    host: str,
    port: int,
    *,
    proto_label: str,
    version_attr: str,
    timeout: float,
    cafile: str | None = None,
) -> dict[str, Any]:
    """Probe legacy protocol (SSLv3 / TLSv1.0 / TLSv1.1) and classify enabled/disabled/unsupported/not_tested."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            ver = getattr(ssl.TLSVersion, version_attr, None)
        if ver is None:
            return {
                "protocol": proto_label,
                "status": "unsupported",
                "connected": False,
                "negotiated_version": None,
                "error_type": "unsupported_client_protocol",
                "error_message": f"Python ssl.TLSVersion.{version_attr} unavailable in this runtime.",
            }
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        if cafile:
            ctx.load_verify_locations(cafile=cafile)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            ctx.minimum_version = ver
            ctx.maximum_version = ver
        try:
            ctx.set_ciphers("ALL:@SECLEVEL=0")
        except ssl.SSLError:
            pass
    except (ValueError, NotImplementedError, ssl.SSLError) as exc:
        return {
            "protocol": proto_label,
            "status": "unsupported",
            "connected": False,
            "negotiated_version": None,
            "error_type": "unsupported_client_protocol",
            "error_message": f"Client OpenSSL build does not allow {proto_label}: {safe_exception_message(exc)}",
        }

    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls_sock:
                cipher = tls_sock.cipher()
                return {
                    "protocol": proto_label,
                    "status": "enabled",
                    "connected": True,
                    "negotiated_version": tls_sock.version() or proto_label,
                    "cipher_name": cipher[0] if cipher else None,
                    "error_type": None,
                    "error_message": None,
                }
    except ssl.SSLError as exc:
        msg = safe_exception_message(exc)
        lowered = msg.lower()
        if any(tok in lowered for tok in ("no protocols available", "unsupported protocol", "version too low", "internal error", "seclevel")):
            # If server returned handshake/alert unsupported_protocol, OpenSSL alert string usually includes "tlsv1" / "sslv3" / "alert"
            if "alert" in lowered or "wrong version number" in lowered or "handshake failure" in lowered:
                return {
                    "protocol": proto_label,
                    "status": "disabled",
                    "connected": False,
                    "negotiated_version": None,
                    "error_type": "tls_handshake_error",
                    "error_message": msg,
                }
            return {
                "protocol": proto_label,
                "status": "unsupported",
                "connected": False,
                "negotiated_version": None,
                "error_type": "unsupported_client_protocol",
                "error_message": msg,
            }
        return {
            "protocol": proto_label,
            "status": "disabled",
            "connected": False,
            "negotiated_version": None,
            "error_type": "tls_handshake_error",
            "error_message": msg,
        }
    except (socket.gaierror, TimeoutError, ConnectionRefusedError, OSError) as exc:
        return {
            "protocol": proto_label,
            "status": "not_tested",
            "connected": False,
            "negotiated_version": None,
            "error_type": "network_error",
            "error_message": safe_exception_message(exc),
        }


def _not_tested_protocol_map(reason: str) -> dict[str, dict[str, Any]]:
    return {
        p: {"status": "not_tested", "details": reason}
        for p in ("SSLv3", "TLSv1.0", "TLSv1.1", "TLSv1.2", "TLSv1.3")
    }


def check_tls_endpoint(
    host: str,
    port: int,
    *,
    scope_data: dict[str, Any] | None = None,
    scope_schema: dict[str, Any] | None = None,
    timeout: float = 5.0,
    cafile: str | None = None,
    reference_time: _dt.datetime | None = None,
) -> dict[str, Any]:
    """Perform an authorized TLS assessment with strict permission & failure handling."""
    ts = utc_now_iso()
    endpoint = f"{host}:{port}"

    schema = scope_schema or load_json(REPO_ROOT / "schemas" / "scope.schema.json")
    scope_res = assess_scope_data(
        scope_data,
        schema,
        require_network=True,
        target_host=host,
        target_port=port,
        target_protocol="tls",
        required_operation="tls-handshake-check",
        reference_time=reference_time,
    )
    if not scope_res["approved"]:
        # Also allow `https` endpoints in scope manifest for TLS checks
        scope_https = assess_scope_data(
            scope_data,
            schema,
            require_network=True,
            target_host=host,
            target_port=port,
            target_protocol="https",
            required_operation="tls-handshake-check",
            reference_time=reference_time,
        )
        if scope_https["approved"]:
            scope_res = scope_https

    if not scope_res["approved"]:
        return {
            "endpoint": endpoint,
            "timestamp": ts,
            "scan_status": "blocked",
            "permission_result": scope_res,
            "tls13_supported": None,
            "tls12_supported": None,
            "negotiated_protocol": None,
            "protocol_support": _not_tested_protocol_map("Blocked by permission policy."),
            "findings": [],
            "errors": scope_res["errors"],
            "note": "TLS scan blocked by permission policy; no network packets sent.",
        }

    # Probe TLS 1.3 and TLS 1.2 independently with verified certificates first
    p13 = _probe_tls_version(
        host,
        port,
        min_version=ssl.TLSVersion.TLSv1_3,
        max_version=ssl.TLSVersion.TLSv1_3,
        timeout=timeout,
        cafile=cafile,
        verify_cert=True,
    )
    p12 = _probe_tls_version(
        host,
        port,
        min_version=ssl.TLSVersion.TLSv1_2,
        max_version=ssl.TLSVersion.TLSv1_2,
        timeout=timeout,
        cafile=cafile,
        verify_cert=True,
    )

    findings: list[dict[str, Any]] = []
    errors: list[str] = []

    network_fail_types = {"dns_resolution_failed", "connection_timeout", "connection_refused", "network_unreachable"}
    if p13["error_type"] in network_fail_types and p12["error_type"] in network_fail_types:
        errors.append(f"{endpoint} unreachable ({p13['error_type']}): {p13['error_message']}")
        return {
            "endpoint": endpoint,
            "timestamp": ts,
            "scan_status": "failed",
            "permission_result": scope_res,
            "tls13_supported": None,
            "tls12_supported": None,
            "negotiated_protocol": None,
            "protocol_support": _not_tested_protocol_map(f"Endpoint unreachable ({p13['error_type']})."),
            "findings": [],
            "errors": errors,
            "note": "Server unreachable; TLS protocol support could NOT be tested.",
        }

    # Handle cert error without falsely claiming TLS 1.3 unsupported
    if p13["error_type"] == "certificate_validation_error" or p12["error_type"] == "certificate_validation_error":
        cert_err = p13["error_message"] or p12["error_message"]
        findings.append(
            {
                "finding_id": "CRYPTO-TLS-CERT-001",
                "title": "TLS certificate validation failed during handshake",
                "classification": "verified_vulnerability",
                "verification_status": "verified",
                "file": endpoint,
                "line": 0,
                "symbol": "x509_chain",
                "detected_implementation": "X.509 certificate verification",
                "algorithm": "PKI",
                "why_it_matters": "Untrusted, self-signed, expired, or hostname-mismatched certificates prevent clients from authenticating the server.",
                "evidence": f"{endpoint}: {cert_err}",
                "severity": "high",
                "business_priority": "p1_urgent",
                "quantum_exposure": "medium_signature_migration",
                "confidence": "high",
                "remediation_complexity": "low",
                "assessment_rationale": "Verified certificate rejection during standard Python ssl trust verification.",
                "cwe_ids": ["CWE-295"],
                "standards_references": ["RFC 5280", "RFC 9525"],
                "recommended_fix": "Deploy a valid non-expired leaf + intermediate chain signed by a trusted CA matching the server hostname.",
                "safer_example": "Configure fullchain.pem matching requested SAN DNS entries.",
                "verification_method": f"Re-run authorized TLS check against {endpoint} using trusted CA store.",
                "source_tool": "cryptoguard-tls",
                "rule_id": "cses.tls.certificate-validation",
                "timestamp": ts,
            }
        )
        # Re-probe protocol negotiation without cert validation ONLY to determine protocol versions factually
        p13_proto = _probe_tls_version(
            host, port, min_version=ssl.TLSVersion.TLSv1_3, max_version=ssl.TLSVersion.TLSv1_3, timeout=timeout, verify_cert=False
        )
        p12_proto = _probe_tls_version(
            host, port, min_version=ssl.TLSVersion.TLSv1_2, max_version=ssl.TLSVersion.TLSv1_2, timeout=timeout, verify_cert=False
        )
    else:
        p13_proto = p13
        p12_proto = p12

    tls13_supported: bool | None = True if p13_proto["connected"] else (False if p13_proto["error_type"] == "tls_handshake_error" and p12_proto["connected"] else None)
    tls12_supported: bool | None = True if p12_proto["connected"] else (False if p12_proto["error_type"] == "tls_handshake_error" else None)
    negotiated = p13_proto["negotiated_version"] or p12_proto["negotiated_version"]

    # Probe deprecated legacy protocols (SSLv3, TLSv1.0, TLSv1.1) independently
    legacy_probes: dict[str, dict[str, Any]] = {}
    for proto_label, version_attr, sev, cwe in (
        ("SSLv3", "SSLv3", "critical", "CWE-327"),
        ("TLSv1.0", "TLSv1", "high", "CWE-326"),
        ("TLSv1.1", "TLSv1_1", "high", "CWE-326"),
    ):
        lp = _probe_legacy_tls_version(
            host,
            port,
            proto_label=proto_label,
            version_attr=version_attr,
            timeout=timeout,
            cafile=cafile,
        )
        legacy_probes[proto_label] = lp
        if lp["status"] == "enabled":
            findings.append(
                {
                    "finding_id": f"CRYPTO-TLS-{version_attr.upper()}-001",
                    "title": f"Deprecated protocol {proto_label} enabled on endpoint",
                    "classification": "verified_vulnerability" if proto_label == "SSLv3" else "deprecation",
                    "verification_status": "verified",
                    "file": endpoint,
                    "line": 0,
                    "symbol": proto_label,
                    "detected_implementation": f"Negotiated {lp.get('negotiated_version') or proto_label} ({lp.get('cipher_name')})",
                    "algorithm": proto_label,
                    "why_it_matters": f"{proto_label} is broken/deprecated per RFC 8996 and exposes sessions to downgrade and padding-oracle attacks.",
                    "evidence": f"{endpoint} completed handshake using {proto_label} (cipher={lp.get('cipher_name')}).",
                    "severity": sev,
                    "business_priority": "p0_immediate" if sev == "critical" else "p1_urgent",
                    "quantum_exposure": "none",
                    "confidence": "high",
                    "remediation_complexity": "low",
                    "assessment_rationale": f"Verified via direct {proto_label} client handshake probe against {endpoint}.",
                    "cwe_ids": [cwe],
                    "standards_references": ["RFC 8996", "RFC 7568"],
                    "recommended_fix": f"Disable {proto_label}; restrict server configuration to TLSv1.2 (AEAD + ECDHE) and TLSv1.3.",
                    "safer_example": "ssl_protocols TLSv1.2 TLSv1.3;",
                    "verification_method": f"Re-run authorized CryptoGuard TLS check against {endpoint}.",
                    "source_tool": "cryptoguard-tls",
                    "rule_id": "cses.tls.deprecated-protocol-enabled",
                    "timestamp": ts,
                }
            )

    protocol_support: dict[str, dict[str, Any]] = {
        "SSLv3": {
            "status": legacy_probes["SSLv3"]["status"],
            "details": legacy_probes["SSLv3"].get("cipher_name") or legacy_probes["SSLv3"].get("error_message") or legacy_probes["SSLv3"]["status"],
        },
        "TLSv1.0": {
            "status": legacy_probes["TLSv1.0"]["status"],
            "details": legacy_probes["TLSv1.0"].get("cipher_name") or legacy_probes["TLSv1.0"].get("error_message") or legacy_probes["TLSv1.0"]["status"],
        },
        "TLSv1.1": {
            "status": legacy_probes["TLSv1.1"]["status"],
            "details": legacy_probes["TLSv1.1"].get("cipher_name") or legacy_probes["TLSv1.1"].get("error_message") or legacy_probes["TLSv1.1"]["status"],
        },
        "TLSv1.2": {
            "status": "enabled" if tls12_supported is True else ("disabled" if tls12_supported is False else "not_tested"),
            "details": p12_proto.get("cipher_name") or p12_proto.get("error_message") or "not_tested",
        },
        "TLSv1.3": {
            "status": "enabled" if tls13_supported is True else ("disabled" if tls13_supported is False else "not_tested"),
            "details": p13_proto.get("cipher_name") or p13_proto.get("error_message") or "not_tested",
        },
    }

    # Only report TLS 1.3 not supported when we observed TLS 1.3 handshake rejection while TLS 1.2 actually connected
    if tls13_supported is False and tls12_supported is True:
        findings.append(
            {
                "finding_id": "CRYPTO-TLS-PROTO-001",
                "title": "TLS 1.3 not supported on endpoint (TLS 1.2 only observed)",
                "classification": "deprecation",
                "verification_status": "verified",
                "file": endpoint,
                "line": 0,
                "symbol": "tls_1_3",
                "detected_implementation": f"Negotiated {p12_proto['negotiated_version']} ({p12_proto.get('cipher_name')})",
                "algorithm": "TLS 1.2",
                "why_it_matters": "TLS 1.3 removes legacy handshake vulnerabilities and enables standardized PQ/T hybrid key exchange (RFC 9954 / RFC 10024).",
                "evidence": f"{endpoint} accepted TLS 1.2 ({p12_proto.get('cipher_name')}) and rejected TLS 1.3 ({p13_proto.get('error_message')}).",
                "severity": "medium",
                "business_priority": "p2_planned",
                "quantum_exposure": "high_hndl",
                "confidence": "high",
                "remediation_complexity": "medium",
                "assessment_rationale": "Confirmed by independent TLS 1.3 vs TLS 1.2 handshake probes.",
                "cwe_ids": ["CWE-326"],
                "standards_references": ["RFC 8446", "RFC 10024"],
                "recommended_fix": "Enable TLS 1.3 alongside TLS 1.2 AEAD cipher suites and RFC 10024 hybrid groups where supported.",
                "safer_example": "ssl_protocols TLSv1.2 TLSv1.3;",
                "verification_method": f"Re-run TLS 1.3 probe against {endpoint}.",
                "source_tool": "cryptoguard-tls",
                "rule_id": "cses.tls.tls13-not-supported",
                "timestamp": ts,
            }
        )

    if tls13_supported is None and tls12_supported is None and not any(
        lp["status"] == "enabled" for lp in legacy_probes.values()
    ):
        errors.append(f"Handshake failed across TLS/SSL probes on {endpoint}.")
        scan_status = "failed"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    return {
        "endpoint": endpoint,
        "timestamp": ts,
        "scan_status": scan_status,
        "permission_result": scope_res,
        "tls13_supported": tls13_supported,
        "tls12_supported": tls12_supported,
        "tls10_supported": True if legacy_probes["TLSv1.0"]["status"] == "enabled" else (False if legacy_probes["TLSv1.0"]["status"] == "disabled" else None),
        "tls11_supported": True if legacy_probes["TLSv1.1"]["status"] == "enabled" else (False if legacy_probes["TLSv1.1"]["status"] == "disabled" else None),
        "negotiated_protocol": negotiated or next((lp["negotiated_version"] for lp in legacy_probes.values() if lp.get("negotiated_version")), None),
        "protocol_support": protocol_support,
        "tls13_probe": p13_proto,
        "tls12_probe": p12_proto,
        "legacy_probes": legacy_probes,
        "findings": findings,
        "errors": errors,
        "note": "Negotiated protocol observed directly via TLS handshake." if (negotiated or any(lp["status"] == "enabled" for lp in legacy_probes.values())) else "TLS negotiation did not succeed.",
    }
