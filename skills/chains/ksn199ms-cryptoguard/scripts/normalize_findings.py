#!/usr/bin/env python3
"""Normalize supported security tool outputs into the canonical finding schema.

Implements individual adapters for tested formats:
  - semgrep: Semgrep CE JSON output
  - sarif: SARIF 2.1.0 output
  - sslyze: SSLyze JSON output
  - canonical: Native finding.schema.json format

All findings are automatically scrubbed with redact_sensitive_output before
writing and validated against schemas/finding.schema.json.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, save_json, utc_now_iso, validate_against_schema
from crypto_classifier import classify_algorithm
from redact_sensitive_output import redact_object


_SEVERITY_MAP = {
    "error": "high",
    "critical": "critical",
    "high": "high",
    "warning": "medium",
    "medium": "medium",
    "note": "low",
    "info": "informational",
    "informational": "informational",
    "low": "low",
}

_BUSINESS_PRIORITY_FOR_SEVERITY = {
    "critical": "p0_immediate",
    "high": "p1_urgent",
    "medium": "p2_planned",
    "low": "p3_monitor",
    "informational": "informational",
    "needs_investigation": "p2_planned",
}


def _infer_quantum_exposure(text: str) -> str:
    cls = classify_algorithm(text)
    if cls.family != "unknown":
        return cls.quantum_exposure
    lowered = text.lower()
    if any(k in lowered for k in ("key exchange", "key-exchange", "diffie-hellman")):
        return "high_hndl"
    if "signature" in lowered:
        return "medium_signature_migration"
    return "none"


def _make_finding(
    *,
    finding_id: str,
    title: str,
    classification: str,
    verification_status: str,
    file_path: str,
    line: int,
    symbol: str,
    detected_implementation: str,
    algorithm: str,
    why_it_matters: str,
    evidence: str,
    severity: str,
    confidence: str,
    remediation_complexity: str,
    assessment_rationale: str,
    recommended_fix: str,
    safer_example: str,
    verification_method: str,
    source_tool: str,
    rule_id: str,
    timestamp: str,
    cwe_ids: list[str] | None = None,
    standards_references: list[str] | None = None,
    quantum_exposure: str | None = None,
) -> dict[str, Any]:
    sev = severity if severity in _BUSINESS_PRIORITY_FOR_SEVERITY else "needs_investigation"
    return {
        "finding_id": finding_id,
        "title": title,
        "classification": classification,
        "verification_status": verification_status,
        "file": file_path or "unknown",
        "line": max(0, int(line)),
        "symbol": symbol,
        "detected_implementation": detected_implementation or "unknown",
        "algorithm": algorithm or "unknown",
        "why_it_matters": why_it_matters,
        "evidence": evidence or "(no snippet recorded)",
        "severity": sev,
        "business_priority": _BUSINESS_PRIORITY_FOR_SEVERITY[sev],
        "quantum_exposure": quantum_exposure or _infer_quantum_exposure(f"{title} {algorithm} {detected_implementation}"),
        "confidence": confidence if confidence in ("high", "medium", "low") else "medium",
        "remediation_complexity": remediation_complexity,
        "assessment_rationale": assessment_rationale,
        "cwe_ids": cwe_ids or [],
        "standards_references": standards_references or [],
        "recommended_fix": recommended_fix,
        "safer_example": safer_example,
        "verification_method": verification_method,
        "source_tool": source_tool,
        "rule_id": rule_id,
        "timestamp": timestamp,
    }


def adapt_semgrep(raw: dict[str, Any], assessment_id: str, timestamp: str) -> dict[str, Any]:
    """Adapter for Semgrep CE JSON output (`results[]`)."""
    findings: list[dict[str, Any]] = []
    for idx, res in enumerate(raw.get("results", []), start=1):
        extra = res.get("extra", {})
        meta = extra.get("metadata", {})
        raw_sev = str(extra.get("severity", "WARNING")).lower()
        sev = _SEVERITY_MAP.get(raw_sev, "medium")
        if meta.get("crypto_severity") in _BUSINESS_PRIORITY_FOR_SEVERITY:
            sev = meta["crypto_severity"]
        conf = str(meta.get("confidence", "MEDIUM")).lower()
        if conf not in ("high", "medium", "low"):
            conf = "medium"
        rule_id = str(res.get("check_id", f"semgrep-rule-{idx}"))
        file_path = str(res.get("path", "unknown"))
        line = int(res.get("start", {}).get("line", 0))
        snippet = str(extra.get("lines", "")).strip() or "(line not captured)"
        cwe_raw = meta.get("cwe", [])
        cwe_list = [str(cwe_raw)] if isinstance(cwe_raw, str) else [str(c) for c in cwe_raw]
        refs_raw = meta.get("references", [])
        refs = [str(r) for r in refs_raw] if isinstance(refs_raw, list) else []
        classification = meta.get("classification", "suspected_pattern")
        if classification not in (
            "verified_vulnerability",
            "misconfiguration",
            "deprecation",
            "suspected_pattern",
            "quantum_exposure",
            "informational",
        ):
            classification = "suspected_pattern"

        findings.append(
            _make_finding(
                finding_id=f"CRYPTO-SEMGREP-{idx:03d}",
                title=meta.get("short_title") or rule_id.split(".")[-1].replace("-", " ").title(),
                classification=classification,
                verification_status="suspected" if classification == "suspected_pattern" else "needs_investigation",
                file_path=file_path,
                line=line,
                symbol=str(meta.get("symbol", "")),
                detected_implementation=str(meta.get("detected_implementation") or rule_id),
                algorithm=str(meta.get("algorithm", "unknown")),
                why_it_matters=str(extra.get("message", "Potential cryptographic issue detected by static rule.")),
                evidence=snippet,
                severity=sev,
                confidence=conf,
                remediation_complexity=str(meta.get("remediation_complexity", "medium")),
                assessment_rationale=f"Detected statically by Semgrep rule {rule_id}; requires context review to confirm reachability.",
                recommended_fix=str(meta.get("recommended_fix", "Replace with modern standardized AEAD, CSPRNG, or memory-hard KDF.")),
                safer_example=str(meta.get("safer_example", "Use AES-256-GCM / ChaCha20-Poly1305 / Argon2id / OS CSPRNG.")),
                verification_method=str(meta.get("verification_method", "Re-run rule scan and unit/integration crypto tests after remediation.")),
                source_tool="semgrep-ce",
                rule_id=rule_id,
                timestamp=timestamp,
                cwe_ids=cwe_list,
                standards_references=refs,
            )
        )

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "tool_versions": {"semgrep": str(raw.get("version", "unknown"))},
        "findings": findings,
    }


def adapt_sarif(raw: dict[str, Any], assessment_id: str, timestamp: str) -> dict[str, Any]:
    """Adapter for SARIF 2.1.0 output (`runs[].results[]`)."""
    findings: list[dict[str, Any]] = []
    tool_versions: dict[str, str] = {}
    counter = 0

    for run in raw.get("runs", []):
        driver = run.get("tool", {}).get("driver", {})
        tool_name = str(driver.get("name", "sarif-tool"))
        tool_versions[tool_name] = str(driver.get("semanticVersion") or driver.get("version") or "unknown")
        rules_by_id = {str(r.get("id")): r for r in driver.get("rules", []) if r.get("id")}

        for res in run.get("results", []):
            counter += 1
            rule_id = str(res.get("ruleId", f"sarif-rule-{counter}"))
            rule_meta = rules_by_id.get(rule_id, {})
            level = str(res.get("level", "warning")).lower()
            sev = _SEVERITY_MAP.get(level, "medium")
            loc = (res.get("locations") or [{}])[0].get("physicalLocation", {})
            file_path = str(loc.get("artifactLocation", {}).get("uri", "unknown"))
            region = loc.get("region", {})
            line = int(region.get("startLine", 0))
            snippet = str(region.get("snippet", {}).get("text", "")).strip() or "(no SARIF snippet)"
            msg = str(res.get("message", {}).get("text", "Cryptographic finding reported in SARIF."))
            title = str(rule_meta.get("shortDescription", {}).get("text") or rule_id)
            props = res.get("properties", {})

            findings.append(
                _make_finding(
                    finding_id=f"CRYPTO-SARIF-{counter:03d}",
                    title=title,
                    classification=str(props.get("classification", "suspected_pattern")),
                    verification_status="needs_investigation",
                    file_path=file_path,
                    line=line,
                    symbol=str(props.get("symbol", "")),
                    detected_implementation=rule_id,
                    algorithm=str(props.get("algorithm", "unknown")),
                    why_it_matters=msg,
                    evidence=snippet,
                    severity=sev,
                    confidence=str(props.get("confidence", "medium")),
                    remediation_complexity="medium",
                    assessment_rationale=f"Imported from SARIF 2.1.0 ({tool_name}, rule {rule_id}); confirm context and exploitability.",
                    recommended_fix=str(rule_meta.get("help", {}).get("text") or "Remediate according to references/algorithm-reference.md."),
                    safer_example="Use vetted AEAD, SHA-256+, Argon2id, or verified TLS validation.",
                    verification_method="Re-run SARIF analyzer and regression test suite.",
                    source_tool=tool_name,
                    rule_id=rule_id,
                    timestamp=timestamp,
                    cwe_ids=[str(t) for t in rule_meta.get("properties", {}).get("tags", []) if str(t).startswith("CWE-")],
                )
            )

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "tool_versions": tool_versions,
        "findings": findings,
    }


def adapt_sslyze(raw: dict[str, Any], assessment_id: str, timestamp: str) -> dict[str, Any]:
    """Adapter for SSLyze JSON output (`server_scan_results[]`)."""
    findings: list[dict[str, Any]] = []
    counter = 0

    def _add_tls_finding(**kwargs: Any) -> None:
        nonlocal counter
        counter += 1
        findings.append(_make_finding(finding_id=f"CRYPTO-TLS-{counter:03d}", timestamp=timestamp, **kwargs))

    for srv in raw.get("server_scan_results", []):
        loc = srv.get("server_location", {})
        host = str(loc.get("hostname", "unknown"))
        port = loc.get("port", 443)
        endpoint = f"{host}:{port}"
        scan = srv.get("scan_result", {})

        deprecated_checks = [
            ("ssl_2_0_cipher_suites", "SSL 2.0", "critical", "CWE-327"),
            ("ssl_3_0_cipher_suites", "SSL 3.0", "critical", "CWE-327"),
            ("tls_1_0_cipher_suites", "TLS 1.0", "high", "CWE-326"),
            ("tls_1_1_cipher_suites", "TLS 1.1", "high", "CWE-326"),
        ]
        for key, proto_name, sev, cwe in deprecated_checks:
            res = scan.get(key, {}).get("result", {})
            accepted = res.get("accepted_cipher_suites", [])
            if accepted:
                suite_names = [c.get("cipher_suite", {}).get("name", "unknown") for c in accepted[:5]]
                _add_tls_finding(
                    title=f"Deprecated protocol {proto_name} accepted",
                    classification="verified_vulnerability" if "SSL" in proto_name else "deprecation",
                    verification_status="verified",
                    file_path=endpoint,
                    line=0,
                    symbol=proto_name,
                    detected_implementation=proto_name,
                    algorithm=proto_name,
                    why_it_matters=f"{proto_name} is broken/deprecated (RFC 8996) and exposes handshakes to downgrade and padding-oracle attacks.",
                    evidence=f"{endpoint} accepted {len(accepted)} {proto_name} suite(s): {', '.join(suite_names)}",
                    severity=sev,
                    confidence="high",
                    remediation_complexity="low",
                    assessment_rationale=f"Live SSLyze handshake probe confirmed {proto_name} negotiation on {endpoint}.",
                    recommended_fix=f"Disable {proto_name}; allow TLS 1.2 (AEAD + ECDHE) and TLS 1.3 only.",
                    safer_example="ssl_protocols TLSv1.2 TLSv1.3;",
                    verification_method=f"Re-run sslyze --json_out and openssl s_client -connect {endpoint} -{proto_name.lower().replace(' ', '').replace('.', '_')}",
                    source_tool="sslyze",
                    rule_id=f"sslyze.{key}",
                    cwe_ids=[cwe],
                    standards_references=["RFC 8996", "RFC 9325"],
                    quantum_exposure="none",
                )

        tls12 = scan.get("tls_1_2_cipher_suites", {}).get("result", {}).get("accepted_cipher_suites", [])
        weak_suites = []
        for entry in tls12:
            name = str(entry.get("cipher_suite", {}).get("name", ""))
            if any(marker in name for marker in ("_RC4_", "_3DES_", "_DES_", "_CBC_", "TLS_RSA_WITH_", "_EXPORT_", "_NULL_")):
                weak_suites.append(name)
        if weak_suites:
            _add_tls_finding(
                title="Weak or non-forward-secret TLS 1.2 cipher suites accepted",
                classification="misconfiguration",
                verification_status="verified",
                file_path=endpoint,
                line=0,
                symbol="tls_1_2_cipher_suites",
                detected_implementation="TLS 1.2 legacy ciphers",
                algorithm=",".join(weak_suites[:4]),
                why_it_matters="Static RSA lacks forward secrecy and enables Bleichenbacher/ROBOT risks; CBC/3DES/RC4 introduce known transport weaknesses.",
                evidence=f"{endpoint} accepted weak TLS 1.2 suite(s): {', '.join(weak_suites[:5])}",
                severity="high" if any(("RC4" in s or "3DES" in s or "NULL" in s or "TLS_RSA_WITH_" in s) for s in weak_suites) else "medium",
                confidence="high",
                remediation_complexity="low",
                assessment_rationale="Confirmed via SSLyze cipher suite enumeration on live endpoint.",
                recommended_fix="Restrict TLS 1.2 ciphers exclusively to ECDHE-ECDSA/RSA with AES-GCM or ChaCha20-Poly1305.",
                safer_example="ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305",
                verification_method=f"Re-run sslyze --json_out against {endpoint}",
                source_tool="sslyze",
                rule_id="sslyze.tls_1_2_weak_ciphers",
                cwe_ids=["CWE-326", "CWE-327"],
                standards_references=["RFC 9325", "NIST SP 800-52 Rev. 2"],
                quantum_exposure="high_hndl",
            )

        tls13_entry = scan.get("tls_1_3_cipher_suites", {})
        tls13_status = tls13_entry.get("status")
        tls13_result = tls13_entry.get("result")
        # Only report TLS 1.3 not supported when a real TLS 1.3 scan completed cleanly without error
        if isinstance(tls13_result, dict) and "accepted_cipher_suites" in tls13_result and tls13_status in (None, "COMPLETED"):
            tls13 = tls13_result.get("accepted_cipher_suites", [])
            if not tls13:
                _add_tls_finding(
                    title="TLS 1.3 not supported on endpoint",
                    classification="deprecation",
                    verification_status="verified",
                    file_path=endpoint,
                    line=0,
                    symbol="tls_1_3_cipher_suites",
                    detected_implementation="TLS 1.3 absent",
                    algorithm="TLS 1.2",
                    why_it_matters="TLS 1.3 eliminates legacy handshake pitfalls and is required for standardized PQ/T hybrid key exchange (RFC 9954 / RFC 10024).",
                    evidence=f"{endpoint} accepted 0 TLS 1.3 cipher suites.",
                    severity="medium",
                    confidence="high",
                    remediation_complexity="medium",
                    assessment_rationale="Verified TLS 1.3 failure during completed SSLyze enumeration.",
                    recommended_fix="Enable TLS 1.3 and configure PQ/T hybrid key exchange (X25519MLKEM768) where runtime allows.",
                    safer_example="ssl_protocols TLSv1.2 TLSv1.3; ssl_ecdh_curve X25519MLKEM768:X25519:prime256v1;",
                    verification_method=f"openssl s_client -connect {endpoint} -tls1_3",
                    source_tool="sslyze",
                    rule_id="sslyze.tls_1_3_missing",
                    cwe_ids=["CWE-326"],
                    standards_references=["RFC 8446", "RFC 10024"],
                    quantum_exposure="high_hndl",
                )

        certinfo = scan.get("certificate_info", {}).get("result", {})
        for dep in certinfo.get("certificate_deployments", []):
            for path_val in dep.get("path_validation_results", []):
                if not path_val.get("was_validation_successful", True):
                    store = path_val.get("trust_store", {}).get("name", "unknown")
                    err = path_val.get("openssl_error_string", "chain validation failed")
                    _add_tls_finding(
                        title=f"X.509 certificate path validation failed ({store})",
                        classification="verified_vulnerability",
                        verification_status="verified",
                        file_path=endpoint,
                        line=0,
                        symbol="certificate_info",
                        detected_implementation="X.509 certificate chain",
                        algorithm="PKI",
                        why_it_matters="Untrusted, expired, or incomplete certificate chains expose users to MitM impersonation.",
                        evidence=f"{endpoint} trust store {store}: {err}",
                        severity="high",
                        confidence="high",
                        remediation_complexity="low",
                        assessment_rationale="SSLyze path validation failed against standard trust store.",
                        recommended_fix="Install valid non-expired leaf and full intermediate certificate chain.",
                        safer_example="Serve fullchain.pem matching requested SAN hostnames.",
                        verification_method=f"openssl s_client -connect {endpoint} -verify_return_error",
                        source_tool="sslyze",
                        rule_id="sslyze.certificate_validation",
                        cwe_ids=["CWE-295"],
                        standards_references=["RFC 5280"],
                        quantum_exposure="medium_signature_migration",
                    )

        heartbleed = scan.get("heartbleed", {}).get("result", {})
        if heartbleed.get("is_vulnerable_to_heartbleed") is True:
            _add_tls_finding(
                title="OpenSSL Heartbleed memory disclosure (CVE-2014-0160)",
                classification="verified_vulnerability",
                verification_status="verified",
                file_path=endpoint,
                line=0,
                symbol="heartbleed",
                detected_implementation="OpenSSL TLS heartbeat",
                algorithm="TLS",
                why_it_matters="Allows unauthenticated remote disclosure of server memory including private keys and credentials.",
                evidence=f"{endpoint} reported is_vulnerable_to_heartbleed=true",
                severity="critical",
                confidence="high",
                remediation_complexity="medium",
                assessment_rationale="Verified Heartbleed response from live target.",
                recommended_fix="Upgrade OpenSSL immediately, revoke and reissue all keys/certificates, rotate session secrets.",
                safer_example="OpenSSL 3.x+ supported release",
                verification_method=f"Re-run sslyze --heartbleed {endpoint}",
                source_tool="sslyze",
                rule_id="sslyze.heartbleed",
                cwe_ids=["CWE-125"],
                standards_references=["CVE-2014-0160"],
                quantum_exposure="none",
            )

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "tool_versions": {"sslyze": str(raw.get("sslyze_version", "unknown"))},
        "findings": findings,
    }


def adapt_canonical(raw: dict[str, Any], assessment_id: str, timestamp: str) -> dict[str, Any]:
    """Validate and normalize an existing canonical findings payload."""
    out = dict(raw)
    out.setdefault("schema_version", "1.0.0")
    out.setdefault("generated_at", timestamp)
    out.setdefault("assessment_id", assessment_id)
    return out


_ADAPTERS = {
    "semgrep": adapt_semgrep,
    "sarif": adapt_sarif,
    "sslyze": adapt_sslyze,
    "canonical": adapt_canonical,
}


def normalize_findings_data(
    raw: dict[str, Any],
    fmt: str,
    schema: dict[str, Any],
    *,
    assessment_id: str = "crypto-assessment",
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Normalize supported tool output, redact secrets, and validate schema."""
    if fmt not in _ADAPTERS:
        raise ValueError(f"Unsupported format {fmt!r}; expected one of {sorted(_ADAPTERS)}")
    ts = timestamp or utc_now_iso()
    normalized = _ADAPTERS[fmt](raw, assessment_id, ts)
    redacted, _ = redact_object(normalized)
    errors = validate_against_schema(redacted, schema)
    if errors:
        raise ValueError("Normalized findings failed schema validation:\n  " + "\n  ".join(errors))
    return redacted


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize scanner outputs into finding.schema.json.")
    parser.add_argument("--format", required=True, choices=sorted(_ADAPTERS), help="Input tool format.")
    parser.add_argument("--input", required=True, type=Path, help="Input scanner JSON file.")
    parser.add_argument("--output", required=True, type=Path, help="Normalized findings JSON output.")
    parser.add_argument("--assessment-id", default="crypto-assessment", help="Assessment identifier.")
    parser.add_argument(
        "--schema",
        type=Path,
        default=REPO_ROOT / "schemas" / "finding.schema.json",
        help="Path to canonical finding JSON schema.",
    )
    args = parser.parse_args(argv)

    try:
        raw = load_json(args.input)
        schema = load_json(args.schema)
        result = normalize_findings_data(raw, args.format, schema, assessment_id=args.assessment_id)
        save_json(args.output, result)
    except Exception as exc:
        print(f"FAIL: normalization failed: {exc}", file=sys.stderr)
        return 1

    print(f"Normalized {len(result['findings'])} finding(s) from {args.format} into {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
