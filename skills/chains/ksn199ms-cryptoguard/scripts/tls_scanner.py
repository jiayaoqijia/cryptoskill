#!/usr/bin/env python3
"""Authorized TLS/SSL verification module with safe socket error handling.

Requires validated scope permission (host, port, protocol, approval, non-expiry)
before opening network connections. Distinguishes genuinely disabled protocols
from generic handshake failures and unreachable checks, inspects X.509 expiry &
SAN metadata when available, and publishes an honest built-in vs external-tool
capability matrix.
"""

from __future__ import annotations

import contextvars
import datetime as _dt
import socket
import ssl
import warnings
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, utc_now_iso
from redact_sensitive_output import safe_exception_message
from validate_scope import (
    _has_cidr_exclusions,
    _is_host_excluded,
    _is_ip_literal,
    assess_scope_data,
    check_resolved_ips_against_exclusions,
    resolve_host_ips,
)


class ScopeBlockedError(PermissionError):
    """Raised at connection time when target IP validation or DNS-rebinding protection blocks a socket."""


_ACTIVE_CONN_POLICY: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar(
    "cryptoguard_tls_conn_policy",
    default=None,
)


def _open_authorized_connection(host: str, port: int, *, timeout: float) -> socket.socket:
    """Resolve and validate destination IP right before connecting, then pin the validated IP (Finding 5)."""
    policy = _ACTIVE_CONN_POLICY.get() or {}
    ex_hosts = list(policy.get("exclusions") or [])
    pinned_ips: list[str] | None = policy.get("pinned_ips")

    if _is_ip_literal(host):
        norm_ip = resolve_host_ips(host, port)[0]
        if ex_hosts:
            excl, rule = _is_host_excluded(norm_ip, port, ex_hosts)
            if excl:
                raise ScopeBlockedError(f"Connection blocked: target IP {norm_ip!r} matches exclusions.hosts ({rule!r}).")
        return socket.create_connection((host, port), timeout=timeout)

    try:
        cur_ips = resolve_host_ips(host, port)
    except ValueError as exc:
        if ex_hosts and _has_cidr_exclusions(ex_hosts):
            raise ScopeBlockedError(f"Connection blocked: DNS verification failed for {host!r} ({exc}).") from exc
        raise socket.gaierror(str(exc)) from exc

    if ex_hosts:
        excl, bad_ip, rule = check_resolved_ips_against_exclusions(host, port, cur_ips, ex_hosts)
        if excl:
            raise ScopeBlockedError(
                f"Connection blocked: {host}:{port} resolved to excluded IP {bad_ip!r} ({rule!r})."
            )

    if pinned_ips is not None and set(cur_ips) != set(pinned_ips):
        raise ScopeBlockedError(
            f"Connection blocked: DNS answer for {host!r} changed between validation ({pinned_ips}) and connect ({cur_ips}); possible DNS rebinding."
        )
    if policy is not None and "pinned_ips" in policy and pinned_ips is None:
        policy["pinned_ips"] = list(cur_ips)

    return socket.create_connection((cur_ips[0], port), timeout=timeout)


TLS_CAPABILITY_MATRIX: dict[str, list[str]] = {
    "builtin_supported": [
        "TLS 1.2 and TLS 1.3 handshake negotiation check",
        "Negotiated protocol version & active cipher suite capture",
        "Trust-store & hostname X.509 verification check",
        "Peer certificate expiry (`notAfter`), near-expiry (<30d), and SAN list extraction when certificate is presented",
        "TLS 1.0 / TLS 1.1 legacy probes (subject to host OpenSSL security level / build policy)",
    ],
    "external_tool_required": [
        "SSLv2 / SSLv3 / disabled-in-OpenSSL protocol probing (use `sslyze`)",
        "Exhaustive accepted cipher-suite enumeration per protocol version (use `sslyze`)",
        "Named key-exchange / PQC hybrid group (`X25519MLKEM768`) inspection (use `openssl s_client` 3.5+ or `sslyze`)",
        "Certificate signature algorithm OID & leaf/intermediate key-size inspection (use `openssl x509` or `sslyze`)",
        "OCSP stapling / CRL revocation validation (use `sslyze` or `openssl s_client -status`)",
    ],
    "unsupported_in_tls_scanner": [
        "HTTP Strict-Transport-Security (HSTS) and HTTP header policies (requires HTTP client audit)",
    ],
}


def _extract_cert_metadata(cert: dict[str, Any] | None, *, verified: bool) -> dict[str, Any] | None:
    """Extract expiry and SAN metadata safely from stdlib ssl getpeercert() dict."""
    if not cert:
        return None
    not_after_raw = cert.get("notAfter")
    not_before_raw = cert.get("notBefore")
    days_remaining: int | None = None
    expired = False
    if isinstance(not_after_raw, str) and not_after_raw.strip():
        try:
            exp_epoch = ssl.cert_time_to_seconds(not_after_raw)
            exp_dt = _dt.datetime.fromtimestamp(exp_epoch, tz=_dt.timezone.utc)
            days_remaining = int((exp_dt - _dt.datetime.now(tz=_dt.timezone.utc)).total_seconds() // 86400)
            expired = days_remaining < 0
        except (ValueError, OSError):
            days_remaining = None
    sans = [f"{kind}:{val}" for (kind, val) in (cert.get("subjectAltName") or ()) if isinstance(val, str)]
    return {
        "verified_by_trust_store": verified,
        "subject": str(cert.get("subject", "")),
        "issuer": str(cert.get("issuer", "")),
        "not_before": not_before_raw,
        "not_after": not_after_raw,
        "days_to_expiry": days_remaining,
        "expired": expired,
        "san_count": len(sans),
        "san_entries_sample": sans[:10],
    }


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
        with _open_authorized_connection(host, port, timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as tls_sock:
                cert = tls_sock.getpeercert()
                cipher = tls_sock.cipher()
                cert_meta = _extract_cert_metadata(cert, verified=verify_cert)
                return {
                    "connected": True,
                    "negotiated_version": tls_sock.version(),
                    "cipher_name": cipher[0] if cipher else None,
                    "cipher_protocol": cipher[1] if cipher else None,
                    "cipher_bits": cipher[2] if cipher else None,
                    "cert_subject": str(cert.get("subject", "")) if cert else None,
                    "cert_issuer": str(cert.get("issuer", "")) if cert else None,
                    "cert_not_after": cert.get("notAfter") if cert else None,
                    "cert_metadata": cert_meta,
                    "error_type": None,
                    "error_message": None,
                }
    except ScopeBlockedError:
        raise
    except ssl.SSLCertVerificationError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "certificate_validation_error",
            "error_message": safe_exception_message(exc),
        }
    except ssl.SSLEOFError as exc:
        return {
            "connected": False,
            "negotiated_version": None,
            "error_type": "tls_handshake_eof",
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
    """Probe legacy protocol (SSLv3 / TLSv1.0 / TLSv1.1) and distinguish disabled vs handshake failure (H-9)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            ver = getattr(ssl.TLSVersion, version_attr, None)
        if ver is None:
            return {
                "protocol": proto_label,
                "status": "not_testable_here",
                "connected": False,
                "negotiated_version": None,
                "error_type": "not_testable_here",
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
            "status": "not_testable_here",
            "connected": False,
            "negotiated_version": None,
            "error_type": "not_testable_here",
            "error_message": f"Client OpenSSL build does not allow {proto_label}: {safe_exception_message(exc)}",
        }

    try:
        with _open_authorized_connection(host, port, timeout=timeout) as sock:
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
    except ScopeBlockedError:
        raise
    except ssl.SSLEOFError as exc:
        return {
            "protocol": proto_label,
            "status": "handshake_failed",
            "connected": False,
            "negotiated_version": None,
            "error_type": "tls_handshake_eof",
            "error_message": safe_exception_message(exc),
        }
    except ssl.SSLError as exc:
        msg = safe_exception_message(exc)
        lowered = msg.lower()
        # Local client OpenSSL rejection -> cannot test here
        if any(tok in lowered for tok in ("no protocols available", "version too low", "seclevel")):
            return {
                "protocol": proto_label,
                "status": "not_testable_here",
                "connected": False,
                "negotiated_version": None,
                "error_type": "not_testable_here",
                "error_message": msg,
            }
        # Server explicitly rejected protocol via unambiguous TLS protocol-version alert (V4-H3)
        if not any(
            ambig in lowered
            for ambig in ("handshake failure", "no ciphers available", "no shared cipher", "internal error", "wrong version number", "certificate")
        ) and any(
            tok in lowered
            for tok in (
                "unsupported protocol",
                "alert protocol version",
                "tlsv1 alert protocol version",
                "protocol version",
            )
        ):
            return {
                "protocol": proto_label,
                "status": "disabled",
                "connected": False,
                "negotiated_version": None,
                "error_type": "tls_protocol_rejected",
                "error_message": msg,
            }
        # Other unrecognized SSLError -> report handshake_failed rather than asserting protocol is disabled (H-9)
        return {
            "protocol": proto_label,
            "status": "handshake_failed",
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


def _is_protocol_rejection(probe: dict[str, Any]) -> bool:
    if probe.get("error_type") != "tls_handshake_error":
        return False
    msg = (probe.get("error_message") or "").lower()
    if not msg:
        return False
    # Inconclusive TLS negotiation failures (cipher mismatch, generic handshake failure,
    # cert error, internal alert, malformed framing) must NEVER be treated as definitive protocol rejection (V4-H3).
    if any(
        ambig in msg
        for ambig in (
            "handshake failure",
            "no ciphers available",
            "no shared cipher",
            "internal error",
            "wrong version number",
            "no protocols available",
            "certificate",
            "unknown ca",
            "eof",
        )
    ):
        return False
    return any(
        tok in msg
        for tok in (
            "unsupported protocol",
            "alert protocol version",
            "protocol version",
        )
    )


def _inspect_negotiated_cipher(
    endpoint: str,
    proto_label: str,
    cipher_name: str | None,
    ts: str,
) -> dict[str, Any] | None:
    """Detect weak, broken, CBC, SHA-1, or non-PFS cipher suites observed during TLS handshakes (H6)."""
    if not cipher_name:
        return None
    upper = cipher_name.upper()
    if any(tok in upper for tok in ("RC4", "DES", "3DES", "RC2", "NULL", "EXP", "ANON", "MD5")):
        return {
            "finding_id": f"CRYPTO-TLS-CIPHER-{proto_label.replace('.', '').upper()}",
            "title": f"Weak or broken TLS cipher suite negotiated ({cipher_name})",
            "classification": "verified_vulnerability",
            "verification_status": "verified",
            "file": endpoint,
            "line": 0,
            "symbol": cipher_name,
            "detected_implementation": f"{proto_label} ({cipher_name})",
            "algorithm": cipher_name,
            "why_it_matters": "Broken ciphers (RC4, 3DES, DES, NULL, EXPORT, MD5) enable plaintext recovery or downgrade attacks.",
            "evidence": f"{endpoint} negotiated weak cipher suite {cipher_name} over {proto_label}.",
            "severity": "critical" if ("NULL" in upper or "EXP" in upper or "ANON" in upper) else "high",
            "business_priority": "p0_immediate" if ("NULL" in upper or "EXP" in upper) else "p1_urgent",
            "quantum_exposure": "none",
            "confidence": "high",
            "remediation_complexity": "low",
            "assessment_rationale": f"Verified via live/mocked TLS handshake negotiating {cipher_name} on {proto_label}.",
            "cwe_ids": ["CWE-327"],
            "standards_references": ["RFC 9325", "RFC 7465"],
            "recommended_fix": "Disable RC4/3DES/DES/NULL/EXPORT suites and prefer ECDHE-AEAD or TLS 1.3 cipher suites.",
            "safer_example": "TLS_AES_256_GCM_SHA384 / ECDHE-ECDSA-AES128-GCM-SHA256",
            "verification_method": f"Re-run authorized CryptoGuard TLS check against {endpoint}.",
            "source_tool": "cryptoguard-tls",
            "rule_id": "cses.tls.weak-cipher-negotiated",
            "timestamp": ts,
        }

    is_tls13_suite = upper.startswith("TLS_AES_") or upper.startswith("TLS_CHACHA20_")
    has_pfs = is_tls13_suite or "ECDHE" in upper or "DHE" in upper
    is_cbc_or_sha1 = (
        "CBC" in upper
        or upper.endswith("-SHA")
        or upper.endswith("_SHA")
    )
    if (not is_tls13_suite) and (not has_pfs or is_cbc_or_sha1):
        return {
            "finding_id": f"CRYPTO-TLS-CIPHER-{proto_label.replace('.', '').upper()}",
            "title": f"Non-PFS, CBC, or SHA-1 TLS cipher suite negotiated ({cipher_name})",
            "classification": "misconfiguration",
            "verification_status": "verified",
            "file": endpoint,
            "line": 0,
            "symbol": cipher_name,
            "detected_implementation": f"{proto_label} ({cipher_name})",
            "algorithm": cipher_name,
            "why_it_matters": "Static RSA key exchange lacks forward secrecy, and CBC/SHA-1 TLS 1.2 suites carry padding-oracle and collision exposure (RFC 9325).",
            "evidence": f"{endpoint} negotiated non-AEAD or non-PFS cipher suite {cipher_name} over {proto_label}.",
            "severity": "medium",
            "business_priority": "p2_planned",
            "quantum_exposure": "high_hndl" if not has_pfs else "none",
            "confidence": "high",
            "remediation_complexity": "low",
            "assessment_rationale": f"Verified via TLS handshake negotiating {cipher_name} on {proto_label}.",
            "cwe_ids": ["CWE-326"],
            "standards_references": ["RFC 9325", "RFC 8446"],
            "recommended_fix": "Restrict TLS 1.2 to ECDHE+AEAD suites (AES-GCM / ChaCha20-Poly1305) and prefer TLS 1.3.",
            "safer_example": "ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES128-GCM-SHA256",
            "verification_method": f"Re-run authorized CryptoGuard TLS check against {endpoint}.",
            "source_tool": "cryptoguard-tls",
            "rule_id": "cses.tls.weak-or-non-pfs-cipher",
            "timestamp": ts,
        }
    return None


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
    ex_hosts = list((scope_data or {}).get("exclusions", {}).get("hosts", [])) if isinstance(scope_data, dict) and isinstance((scope_data or {}).get("exclusions"), dict) else []
    need_dns_check = True if (ex_hosts and _has_cidr_exclusions(ex_hosts) and not _is_ip_literal(host)) else None
    scope_res = assess_scope_data(
        scope_data,
        schema,
        require_network=True,
        target_host=host,
        target_port=port,
        target_protocol="tls",
        required_operation="tls-handshake-check",
        reference_time=reference_time,
        resolve_dns=need_dns_check,
    )
    if not scope_res["approved"]:
        scope_https = assess_scope_data(
            scope_data,
            schema,
            require_network=True,
            target_host=host,
            target_port=port,
            target_protocol="https",
            required_operation="tls-handshake-check",
            reference_time=reference_time,
            resolve_dns=need_dns_check,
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
            "cert_metadata": None,
            "capability_matrix": TLS_CAPABILITY_MATRIX,
            "findings": [],
            "errors": scope_res["errors"],
            "note": "TLS scan blocked by permission policy; no network packets sent.",
        }

    policy_token = _ACTIVE_CONN_POLICY.set(
        {
            "exclusions": ex_hosts,
            "pinned_ips": list(scope_res.get("resolved_ips") or []) or None,
        }
    )
    try:
        return _execute_authorized_tls_probes(
            host=host,
            port=port,
            endpoint=endpoint,
            ts=ts,
            scope_res=scope_res,
            timeout=timeout,
            cafile=cafile,
        )
    except ScopeBlockedError as exc:
        err_msg = safe_exception_message(exc)
        return {
            "endpoint": endpoint,
            "timestamp": ts,
            "scan_status": "blocked",
            "coverage_complete": False,
            "unresolved_protocols": ["SSLv3", "TLSv1.0", "TLSv1.1", "TLSv1.2", "TLSv1.3"],
            "permission_result": {**scope_res, "approved": False, "status": "rejected", "errors": [*scope_res.get("errors", []), err_msg]},
            "tls13_supported": None,
            "tls12_supported": None,
            "negotiated_protocol": None,
            "protocol_support": _not_tested_protocol_map(err_msg),
            "cert_metadata": None,
            "capability_matrix": TLS_CAPABILITY_MATRIX,
            "findings": [],
            "errors": [err_msg],
            "note": f"TLS scan aborted at connection-time trust boundary: {err_msg}",
        }
    finally:
        _ACTIVE_CONN_POLICY.reset(policy_token)


def _execute_authorized_tls_probes(
    *,
    host: str,
    port: int,
    endpoint: str,
    ts: str,
    scope_res: dict[str, Any],
    timeout: float,
    cafile: str | None,
) -> dict[str, Any]:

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
            "cert_metadata": None,
            "capability_matrix": TLS_CAPABILITY_MATRIX,
            "findings": [],
            "errors": errors,
            "note": "Server unreachable; TLS protocol support could NOT be tested.",
        }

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
        p13_proto = _probe_tls_version(
            host, port, min_version=ssl.TLSVersion.TLSv1_3, max_version=ssl.TLSVersion.TLSv1_3, timeout=timeout, verify_cert=False
        )
        p12_proto = _probe_tls_version(
            host, port, min_version=ssl.TLSVersion.TLSv1_2, max_version=ssl.TLSVersion.TLSv1_2, timeout=timeout, verify_cert=False
        )
    else:
        p13_proto = p13
        p12_proto = p12

    cert_meta = p13.get("cert_metadata") or p12.get("cert_metadata")
    if isinstance(cert_meta, dict) and cert_meta.get("days_to_expiry") is not None:
        days_left = cert_meta["days_to_expiry"]
        if 0 <= days_left < 30:
            findings.append(
                {
                    "finding_id": "CRYPTO-TLS-CERT-EXPIRY",
                    "title": f"TLS certificate expiring soon ({days_left} day(s) remaining)",
                    "classification": "misconfiguration",
                    "verification_status": "verified",
                    "file": endpoint,
                    "line": 0,
                    "symbol": "notAfter",
                    "detected_implementation": "X.509 certificate validity window",
                    "algorithm": "PKI",
                    "why_it_matters": "Certificates nearing expiration risk service outages if automated rotation fails.",
                    "evidence": f"{endpoint} certificate notAfter={cert_meta.get('not_after')} ({days_left} day(s) left)",
                    "severity": "low",
                    "business_priority": "p3_monitor",
                    "quantum_exposure": "none",
                    "confidence": "high",
                    "remediation_complexity": "low",
                    "assessment_rationale": "Verified peer certificate notAfter timestamp during TLS handshake.",
                    "cwe_ids": ["CWE-298"],
                    "standards_references": ["RFC 5280"],
                    "recommended_fix": "Renew certificate via ACME / automated PKI issuance before expiry.",
                    "safer_example": "Automated certificate renewal at <= 30 days remaining.",
                    "verification_method": f"Inspect renewed certificate expiry on {endpoint}.",
                    "source_tool": "cryptoguard-tls",
                    "rule_id": "cses.tls.certificate-near-expiry",
                    "timestamp": ts,
                }
            )

    for proto_label, probe in (("TLSv1.3", p13_proto), ("TLSv1.2", p12_proto)):
        if probe.get("connected") and probe.get("cipher_name"):
            c_finding = _inspect_negotiated_cipher(endpoint, proto_label, str(probe["cipher_name"]), ts)
            if c_finding is not None:
                findings.append(c_finding)

    tls13_supported: bool | None = (
        True if p13_proto["connected"] else (False if _is_protocol_rejection(p13_proto) else None)
    )
    tls12_supported: bool | None = (
        True if p12_proto["connected"] else (False if _is_protocol_rejection(p12_proto) else None)
    )
    negotiated = p13_proto["negotiated_version"] or p12_proto["negotiated_version"]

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

    def _modern_status(sup: bool | None, probe: dict[str, Any]) -> str:
        if sup is True:
            return "enabled"
        if sup is False:
            return "disabled"
        if probe.get("error_type") in ("tls_handshake_eof", "tls_handshake_error"):
            return "handshake_failed"
        return "not_tested"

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
            "status": _modern_status(tls12_supported, p12_proto),
            "details": p12_proto.get("cipher_name") or p12_proto.get("error_message") or "not_tested",
        },
        "TLSv1.3": {
            "status": _modern_status(tls13_supported, p13_proto),
            "details": p13_proto.get("cipher_name") or p13_proto.get("error_message") or "not_tested",
        },
    }

    untested_checks: list[str] = []
    modern_unresolved: list[str] = []
    for proto_label, sup, probe in (("TLSv1.3", tls13_supported, p13_proto), ("TLSv1.2", tls12_supported, p12_proto)):
        if sup is None:
            st = _modern_status(sup, probe)
            detail = probe.get("error_message") or probe.get("error_type") or st
            msg = f"{proto_label} probe unresolved on {endpoint} ({st}: {detail})."
            modern_unresolved.append(proto_label)
            untested_checks.append(msg)
            errors.append(msg)

    legacy_unresolved: list[str] = []
    for lp_name, lp_info in legacy_probes.items():
        if lp_info["status"] in ("handshake_failed", "not_tested", "not_testable_here"):
            legacy_unresolved.append(lp_name)
            detail = lp_info.get("error_message") or lp_info["status"]
            untested_checks.append(f"{lp_name} NOT TESTED ({lp_info['status']}: {detail})")
    all_unresolved = modern_unresolved + legacy_unresolved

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
    elif tls13_supported is False and tls12_supported is False:
        findings.append(
            {
                "finding_id": "CRYPTO-TLS-PROTO-002",
                "title": "Neither TLS 1.3 nor TLS 1.2 accepted on endpoint",
                "classification": "verified_vulnerability",
                "verification_status": "verified",
                "file": endpoint,
                "line": 0,
                "symbol": "tls_modern",
                "detected_implementation": "Modern TLS probes rejected",
                "algorithm": "TLS",
                "why_it_matters": "Rejecting both TLS 1.2 and TLS 1.3 forces clients onto deprecated legacy protocols or prevents secure transport.",
                "evidence": f"{endpoint} rejected TLS 1.3 ({p13_proto.get('error_message')}) and TLS 1.2 ({p12_proto.get('error_message')}).",
                "severity": "high",
                "business_priority": "p1_urgent",
                "quantum_exposure": "high_hndl",
                "confidence": "high",
                "remediation_complexity": "medium",
                "assessment_rationale": "Confirmed by explicit protocol rejection on both TLS 1.3 and TLS 1.2 handshake probes.",
                "cwe_ids": ["CWE-326"],
                "standards_references": ["RFC 8446", "RFC 8996"],
                "recommended_fix": "Enable TLS 1.3 and TLS 1.2 (AEAD + ECDHE) and disable SSLv3/TLS 1.0/TLS 1.1.",
                "safer_example": "ssl_protocols TLSv1.2 TLSv1.3;",
                "verification_method": f"Re-run TLS 1.2/1.3 probes against {endpoint}.",
                "source_tool": "cryptoguard-tls",
                "rule_id": "cses.tls.no-modern-tls-supported",
                "timestamp": ts,
            }
        )

    any_legacy_enabled = any(lp["status"] == "enabled" for lp in legacy_probes.values())
    if tls13_supported is None and tls12_supported is None and not any_legacy_enabled:
        errors.append(f"Handshake failed across TLS/SSL probes on {endpoint}.")
        scan_status = "failed"
    elif all_unresolved:
        scan_status = "partial"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    if scan_status == "partial":
        note_text = (
            f"Partial TLS assessment: unresolved protocol probe(s) ({', '.join(all_unresolved)}); "
            "incomplete probe coverage prevents completed_clean."
        )
    elif negotiated or any_legacy_enabled:
        note_text = "Negotiated protocol observed directly via TLS handshake."
    else:
        note_text = "TLS negotiation did not succeed."

    return {
        "endpoint": endpoint,
        "timestamp": ts,
        "scan_status": scan_status,
        "coverage_complete": len(all_unresolved) == 0,
        "unresolved_protocols": all_unresolved,
        "permission_result": scope_res,
        "tls13_supported": tls13_supported,
        "tls12_supported": tls12_supported,
        "tls10_supported": True if legacy_probes["TLSv1.0"]["status"] == "enabled" else (False if legacy_probes["TLSv1.0"]["status"] == "disabled" else None),
        "tls11_supported": True if legacy_probes["TLSv1.1"]["status"] == "enabled" else (False if legacy_probes["TLSv1.1"]["status"] == "disabled" else None),
        "negotiated_protocol": negotiated or next((lp["negotiated_version"] for lp in legacy_probes.values() if lp.get("negotiated_version")), None),
        "protocol_support": protocol_support,
        "cert_metadata": cert_meta,
        "capability_matrix": TLS_CAPABILITY_MATRIX,
        "tls13_probe": p13_proto,
        "tls12_probe": p12_proto,
        "legacy_probes": legacy_probes,
        "untested_checks": untested_checks,
        "findings": findings,
        "errors": errors,
        "note": note_text,
    }
