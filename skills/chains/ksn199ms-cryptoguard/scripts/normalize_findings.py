#!/usr/bin/env python3
"""Normalize supported security tool outputs into the canonical finding schema.

Implements individual adapters for tested formats:
  - semgrep: Semgrep CE JSON output
  - sarif: SARIF 2.1.0 output
  - sslyze: SSLyze JSON output
  - canonical: Native finding.schema.json format

All findings enforce source_root path containment, validate enums defensively,
preserve failed/untested checks, redact secrets before returning, and validate
against schemas/finding.schema.json.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json, save_json, utc_now_iso, validate_against_schema
from crypto_classifier import classify_algorithm
from evidence_masker import mask_source_evidence
from redact_sensitive_output import redact_context_snippet, redact_object, redact_secret_line_literals, redact_text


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

_ALLOWED_CLASSIFICATIONS = {
    "verified_vulnerability",
    "misconfiguration",
    "deprecation",
    "suspected_pattern",
    "quantum_exposure",
    "informational",
}

_ALLOWED_CONFIDENCES = {"high", "medium", "low"}


def _safe_int(value: Any, default: int = 0) -> int:
    """Convert line/port values defensively without raising TypeError/ValueError."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        return max(0, int(value))
    except (ValueError, TypeError):
        return default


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
    eff_cls = classification if classification in _ALLOWED_CLASSIFICATIONS else "suspected_pattern"
    eff_conf = confidence if confidence in _ALLOWED_CONFIDENCES else "medium"
    eff_complex = remediation_complexity if remediation_complexity in ("low", "medium", "high", "architectural") else "medium"
    why_clean = (why_it_matters or "").strip()
    if len(why_clean) < 5:
        why_clean = "Potential cryptographic weakness detected; inspect context."
    safe_evidence = evidence or "(no snippet recorded)"
    if not (
        safe_evidence.startswith("(source snippet ")
        or safe_evidence in ("(no snippet recorded)", "(no SARIF snippet)", "(line not captured)")
    ):
        safe_evidence = mask_source_evidence(safe_evidence)
    return {
        "finding_id": finding_id,
        "title": title if len(title.strip()) >= 3 else f"Finding {finding_id}",
        "classification": eff_cls,
        "verification_status": verification_status,
        "file": file_path or "unknown",
        "line": _safe_int(line, 0),
        "symbol": symbol,
        "detected_implementation": detected_implementation or "unknown",
        "algorithm": algorithm or "unknown",
        "why_it_matters": why_clean,
        "evidence": safe_evidence,
        "severity": sev,
        "business_priority": _BUSINESS_PRIORITY_FOR_SEVERITY[sev],
        "quantum_exposure": quantum_exposure or _infer_quantum_exposure(f"{title} {algorithm} {detected_implementation}"),
        "confidence": eff_conf,
        "remediation_complexity": eff_complex,
        "assessment_rationale": assessment_rationale if len(assessment_rationale.strip()) >= 5 else "Normalized scanner finding.",
        "cwe_ids": cwe_ids or [],
        "standards_references": standards_references or [],
        "recommended_fix": recommended_fix if len(recommended_fix.strip()) >= 3 else "Review and remediate per algorithm guidelines.",
        "safer_example": safer_example if len(safer_example.strip()) >= 3 else "Use standardized AEAD / CSPRNG / Argon2id.",
        "verification_method": verification_method if len(verification_method.strip()) >= 3 else "Re-run scanner after fix.",
        "source_tool": source_tool or "unknown",
        "rule_id": rule_id,
        "timestamp": timestamp,
    }


def _resolve_source_path(file_path: str, source_root: Path | None = None) -> tuple[Path | None, str | None]:
    """Resolve candidate source path strictly within authorized root (H-4).

    Returns (resolved_file_path, rejection_reason).
    """
    if not file_path or "\x00" in file_path or file_path in ("unknown", "stdin", "<stdin>"):
        return None, None
    try:
        raw_p = Path(file_path)
    except (OSError, ValueError):
        return None, "malformed source path"

    # Reject Windows drive-relative paths or suspicious UNC / external schemes
    if file_path.startswith("file://"):
        file_path = file_path[7:]
        raw_p = Path(file_path)

    allowed_roots = [source_root.resolve()] if source_root is not None else [Path.cwd().resolve(), REPO_ROOT.resolve()]

    if raw_p.is_absolute():
        try:
            cand = raw_p.resolve()
        except (OSError, ValueError):
            return None, "unresolvable absolute path"
        for root_res in allowed_roots:
            try:
                cand.relative_to(root_res)
                if cand.is_file():
                    return cand, None
                return None, None
            except ValueError:
                continue
        return None, "path is outside authorized source_root"

    for root_res in allowed_roots:
        try:
            joined = root_res / raw_p
            cand = joined.resolve()
            cand.relative_to(root_res)
        except (OSError, ValueError):
            continue
        if cand.is_file():
            return cand, None

    # Check if relative path explicitly escaped via `..` or symlink outside root
    for root_res in allowed_roots:
        try:
            cand = (root_res / raw_p).resolve()
            cand.relative_to(root_res)
        except ValueError:
            return None, "path traversal or symlink escape outside authorized source_root"
        except OSError:
            continue
    return None, None


def _infer_language_for_path(file_path: str) -> str | None:
    p = Path(file_path)
    name = p.name.lower()
    if name == "dockerfile" or name.startswith("dockerfile."):
        return "dockerfile"
    if name == ".env" or name.startswith(".env."):
        return "env"
    ext_map = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".java": "java",
        ".go": "go",
        ".rs": "rust",
        ".c": "c",
        ".h": "c",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".hpp": "cpp",
        ".cs": "csharp",
        ".php": "php",
        ".rb": "ruby",
        ".kt": "kotlin",
        ".kts": "kotlin",
        ".swift": "swift",
        ".dart": "dart",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".xml": "xml",
        ".json": "json",
        ".env": "env",
        ".properties": "config",
        ".ini": "config",
        ".conf": "config",
        ".cfg": "config",
        ".toml": "toml",
        ".tf": "terraform",
        ".tfvars": "terraform",
        ".gradle": "gradle",
    }
    return ext_map.get(p.suffix.lower())


def _reconstruct_snippet_from_disk(
    *,
    file_path: str,
    start_line: int,
    end_line: int | None,
    tool_lines: str,
    rule_id: str,
    source_root: Path | None = None,
) -> tuple[str, bool]:
    """Read actual source code around start_line..end_line strictly inside source_root.

    Returns (redacted_snippet, reconstructed_from_disk).
    """
    is_secret_rule = any(
        tok in rule_id.lower() for tok in ("secret", "password", "token", "key", "credential", "jwt", "hmac")
    )
    inferred_lang = _infer_language_for_path(file_path)
    resolved, rejection_reason = _resolve_source_path(file_path, source_root=source_root)
    if rejection_reason:
        return f"(source snippet blocked: {rejection_reason})", False

    if resolved is not None and start_line >= 1:
        try:
            raw_text = resolved.read_text(encoding="utf-8", errors="replace")
            raw_lines = raw_text.splitlines()
            if start_line <= len(raw_lines):
                s_idx = max(0, start_line - 2)
                e_idx = min(len(raw_lines), (end_line or start_line) + 1)
                if len(raw_text) <= 250_000:
                    masked_lines = mask_source_evidence(raw_text, language=inferred_lang).splitlines()
                    rel_s = s_idx
                else:
                    ctx_start = max(0, s_idx - 20)
                    masked_lines = mask_source_evidence(
                        "\n".join(raw_lines[ctx_start:e_idx]),
                        language=inferred_lang,
                    ).splitlines()
                    rel_s = s_idx - ctx_start
                rendered: list[str] = []
                for offset, idx in enumerate(range(s_idx, e_idx)):
                    ln_str = masked_lines[rel_s + offset] if (rel_s + offset) < len(masked_lines) else raw_lines[idx]
                    if is_secret_rule and (start_line - 1) <= idx <= ((end_line or start_line) - 1):
                        ln_str = redact_secret_line_literals(ln_str)
                    rendered.append(f"{idx + 1}: {ln_str}")
                redacted = redact_context_snippet("\n".join(rendered))
                return redacted, True
        except OSError:
            pass

    cleaned = tool_lines.strip()
    if cleaned.lower() == "requires login":
        return (
            "(source snippet unavailable: scanner emitted 'requires login' placeholder and file was not accessible on disk)",
            False,
        )
    if not cleaned:
        return "(line not captured)", False
    cleaned = mask_source_evidence(cleaned, language=inferred_lang)
    if is_secret_rule:
        cleaned = redact_secret_line_literals(cleaned)
    redacted, _ = redact_text(cleaned)
    return redacted, False


def _format_tool_error(err: Any) -> str:
    if isinstance(err, dict):
        msg = err.get("message") or err.get("short_msg") or err.get("long_msg") or str(err)
        err_type = err.get("type") or err.get("level") or "error"
        return f"{err_type}: {msg}"
    return str(err)


def adapt_semgrep(
    raw: dict[str, Any],
    assessment_id: str,
    timestamp: str,
    *,
    source_root: Path | None = None,
) -> dict[str, Any]:
    """Adapter for Semgrep CE JSON output (`results[]` / `errors[]`)."""
    if not isinstance(raw, dict):
        raise ValueError("Invalid Semgrep JSON: root must be a JSON object.")
    if "runs" in raw and "results" not in raw:
        raise ValueError("Input appears to be SARIF format (`runs`), not Semgrep JSON (use `--format sarif`).")
    if "server_scan_results" in raw and "results" not in raw:
        raise ValueError("Input appears to be SSLyze format (`server_scan_results`), not Semgrep JSON (use `--format sslyze`).")
    if "results" not in raw and "errors" not in raw:
        raise ValueError("Invalid Semgrep JSON: missing expected `results` / `errors` keys.")
    if "results" in raw and not isinstance(raw.get("results"), list):
        raise ValueError("Invalid Semgrep JSON: `results` must be a list.")

    raw_errors = raw.get("errors") or []
    if not isinstance(raw_errors, list):
        raise ValueError("Invalid Semgrep JSON: `errors` must be a list.")
    scanner_errors = [_format_tool_error(e) for e in raw_errors]

    findings: list[dict[str, Any]] = []
    for idx, res in enumerate(raw.get("results") or [], start=1):
        if not isinstance(res, dict):
            scanner_errors.append(f"Malformed Semgrep result entry at index {idx - 1}.")
            continue
        extra = res.get("extra") if isinstance(res.get("extra"), dict) else {}
        meta = extra.get("metadata") if isinstance(extra.get("metadata"), dict) else {}
        raw_sev = str(extra.get("severity", "WARNING")).lower()
        sev = _SEVERITY_MAP.get(raw_sev, "medium")
        if meta.get("crypto_severity") in _BUSINESS_PRIORITY_FOR_SEVERITY:
            sev = meta["crypto_severity"]
        conf = str(meta.get("confidence", "medium")).lower()
        if conf not in _ALLOWED_CONFIDENCES:
            conf = "medium"
        rule_id = str(res.get("check_id", f"semgrep-rule-{idx}"))
        file_path = str(res.get("path", "unknown"))
        start_obj = res.get("start") if isinstance(res.get("start"), dict) else {}
        end_obj = res.get("end") if isinstance(res.get("end"), dict) else {}
        line = _safe_int(start_obj.get("line", 0), 0)
        end_line = _safe_int(end_obj.get("line", line), line)
        tool_lines = str(extra.get("lines") or "")
        snippet, from_disk = _reconstruct_snippet_from_disk(
            file_path=file_path,
            start_line=line,
            end_line=end_line,
            tool_lines=tool_lines,
            rule_id=rule_id,
            source_root=source_root,
        )
        cwe_raw = meta.get("cwe", [])
        if isinstance(cwe_raw, str):
            cwe_list = [cwe_raw]
        elif isinstance(cwe_raw, list):
            cwe_list = [str(c) for c in cwe_raw]
        else:
            cwe_list = []
        refs_raw = meta.get("references", [])
        refs = [str(r) for r in refs_raw] if isinstance(refs_raw, list) else []
        raw_cls = str(meta.get("classification", "suspected_pattern"))
        classification = raw_cls if raw_cls in _ALLOWED_CLASSIFICATIONS else "suspected_pattern"

        if ("unavailable" in snippet or "blocked" in snippet) and not from_disk:
            ver_status = "needs_investigation"
        else:
            ver_status = "suspected" if classification == "suspected_pattern" else "needs_investigation"

        findings.append(
            _make_finding(
                finding_id=f"CRYPTO-SEMGREP-{idx:03d}",
                title=str(meta.get("short_title") or rule_id.split(".")[-1].replace("-", " ").title()),
                classification=classification,
                verification_status=ver_status,
                file_path=file_path,
                line=line,
                symbol=str(meta.get("symbol", "")),
                detected_implementation=str(meta.get("detected_implementation") or rule_id),
                algorithm=str(meta.get("algorithm", "unknown")),
                why_it_matters=str(extra.get("message") or "Potential cryptographic issue detected by static rule."),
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

    if scanner_errors:
        scan_status = "failed" if not findings else "partial"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "scan_status": scan_status,
        "scanner_errors": scanner_errors,
        "tool_versions": {"semgrep": str(raw.get("version", "unknown"))},
        "findings": findings,
    }


def adapt_sarif(
    raw: dict[str, Any],
    assessment_id: str,
    timestamp: str,
    *,
    source_root: Path | None = None,
) -> dict[str, Any]:
    """Adapter for SARIF 2.1.0 output (`runs[].results[]`)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("runs"), list):
        if isinstance(raw, dict) and "results" in raw:
            raise ValueError("Input appears to be Semgrep JSON (`results`), not SARIF 2.1.0 (`runs`).")
        raise ValueError("Invalid SARIF input: missing top-level `runs` list.")
    findings: list[dict[str, Any]] = []
    scanner_errors: list[str] = []
    tool_versions: dict[str, str] = {}
    counter = 0

    raw_runs = raw.get("runs", [])
    if not raw_runs:
        scanner_errors.append("SARIF payload contains empty 'runs' array; no tool execution data recorded.")

    for run in raw_runs:
        if not isinstance(run, dict):
            scanner_errors.append("Malformed SARIF run entry (expected object).")
            continue
        tool_obj = run.get("tool")
        driver = tool_obj.get("driver") if isinstance(tool_obj, dict) else None
        if not isinstance(tool_obj, dict) or not isinstance(driver, dict):
            scanner_errors.append("SARIF run entry missing valid 'tool.driver' metadata.")
            driver = {}
        tool_name = str(driver.get("name") or "sarif-tool")
        tool_versions[tool_name] = str(driver.get("semanticVersion") or driver.get("version") or "unknown")
        raw_rules = driver.get("rules") if isinstance(driver.get("rules"), list) else []
        rules_by_id = {str(r.get("id")): r for r in raw_rules if isinstance(r, dict) and r.get("id")}

        for inv in run.get("invocations") if isinstance(run.get("invocations"), list) else []:
            if isinstance(inv, dict) and inv.get("executionSuccessful") is False:
                scanner_errors.append(f"SARIF invocation reported executionSuccessful=false for {tool_name}.")

        if "results" not in run or run.get("results") is None:
            scanner_errors.append(f"SARIF run missing 'results' list for {tool_name}.")
            continue
        results_list = run.get("results")
        if not isinstance(results_list, list):
            scanner_errors.append(f"Malformed SARIF results list for {tool_name}.")
            continue

        for res in results_list or []:
            if not isinstance(res, dict):
                scanner_errors.append(f"Malformed SARIF result entry for {tool_name}.")
                continue
            counter += 1
            rule_id = str(res.get("ruleId") or f"sarif-rule-{counter}")
            rule_meta = rules_by_id.get(rule_id) if isinstance(rules_by_id.get(rule_id), dict) else {}
            level = str(res.get("level", "warning")).lower()
            sev = _SEVERITY_MAP.get(level, "medium")

            locs = res.get("locations") if isinstance(res.get("locations"), list) else []
            first_loc = locs[0] if locs and isinstance(locs[0], dict) else {}
            phys = first_loc.get("physicalLocation") if isinstance(first_loc.get("physicalLocation"), dict) else {}
            art = phys.get("artifactLocation") if isinstance(phys.get("artifactLocation"), dict) else {}
            file_path = str(art.get("uri") or "unknown")
            region = phys.get("region") if isinstance(phys.get("region"), dict) else {}
            line = _safe_int(region.get("startLine", 0), 0)
            end_line = _safe_int(region.get("endLine", line), line)
            snip_obj = region.get("snippet") if isinstance(region.get("snippet"), dict) else {}
            tool_lines = str(snip_obj.get("text") or "")
            snippet, _ = _reconstruct_snippet_from_disk(
                file_path=file_path,
                start_line=line,
                end_line=end_line,
                tool_lines=tool_lines,
                rule_id=rule_id,
                source_root=source_root,
            )
            if snippet == "(line not captured)" and not tool_lines:
                snippet = "(no SARIF snippet)"
            msg_obj = res.get("message") if isinstance(res.get("message"), dict) else {}
            msg = str(msg_obj.get("text") or "Cryptographic finding reported in SARIF.")
            short_desc = rule_meta.get("shortDescription") if isinstance(rule_meta.get("shortDescription"), dict) else {}
            title = str(short_desc.get("text") or rule_id)
            props = res.get("properties") if isinstance(res.get("properties"), dict) else {}

            raw_cls = str(props.get("classification", "suspected_pattern"))
            classification = raw_cls if raw_cls in _ALLOWED_CLASSIFICATIONS else "suspected_pattern"
            raw_conf = str(props.get("confidence", "medium")).lower()
            confidence = raw_conf if raw_conf in _ALLOWED_CONFIDENCES else "medium"
            help_obj = rule_meta.get("help") if isinstance(rule_meta.get("help"), dict) else {}
            rm_props = rule_meta.get("properties") if isinstance(rule_meta.get("properties"), dict) else {}
            tags = rm_props.get("tags") if isinstance(rm_props.get("tags"), list) else []

            findings.append(
                _make_finding(
                    finding_id=f"CRYPTO-SARIF-{counter:03d}",
                    title=title,
                    classification=classification,
                    verification_status="needs_investigation",
                    file_path=file_path,
                    line=line,
                    symbol=str(props.get("symbol", "")),
                    detected_implementation=rule_id,
                    algorithm=str(props.get("algorithm", "unknown")),
                    why_it_matters=msg,
                    evidence=snippet,
                    severity=sev,
                    confidence=confidence,
                    remediation_complexity="medium",
                    assessment_rationale=f"Imported from SARIF 2.1.0 ({tool_name}, rule {rule_id}); confirm context and exploitability.",
                    recommended_fix=str(help_obj.get("text") or "Remediate according to references/algorithm-reference.md."),
                    safer_example="Use vetted AEAD, SHA-256+, Argon2id, or verified TLS validation.",
                    verification_method="Re-run SARIF analyzer and regression test suite.",
                    source_tool=tool_name,
                    rule_id=rule_id,
                    timestamp=timestamp,
                    cwe_ids=[str(t) for t in tags if str(t).startswith("CWE-")],
                )
            )

    if scanner_errors:
        scan_status = "failed" if not findings else "partial"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "scan_status": scan_status,
        "scanner_errors": scanner_errors,
        "tool_versions": tool_versions,
        "findings": findings,
    }


def adapt_sslyze(
    raw: dict[str, Any],
    assessment_id: str,
    timestamp: str,
    *,
    source_root: Path | None = None,
) -> dict[str, Any]:
    """Adapter for SSLyze JSON output (`server_scan_results[]`) with strict completeness tracking (H-1)."""
    del source_root
    if not isinstance(raw, dict) or not isinstance(raw.get("server_scan_results"), list):
        if isinstance(raw, dict) and "results" in raw:
            raise ValueError("Input appears to be Semgrep JSON (`results`), not SSLyze JSON (`server_scan_results`).")
        if isinstance(raw, dict) and "runs" in raw:
            raise ValueError("Input appears to be SARIF (`runs`), not SSLyze JSON (`server_scan_results`).")
        raise ValueError("Invalid SSLyze JSON: missing top-level `server_scan_results` list.")

    findings: list[dict[str, Any]] = []
    scanner_errors: list[str] = []
    untested_checks: list[str] = []
    completed_checks = 0
    failed_checks = 0
    counter = 0

    def _add_tls_finding(**kwargs: Any) -> None:
        nonlocal counter
        counter += 1
        findings.append(_make_finding(finding_id=f"CRYPTO-TLS-{counter:03d}", timestamp=timestamp, **kwargs))

    srv_list = raw.get("server_scan_results", [])
    if not srv_list:
        scanner_errors.append("SSLyze output contains zero server_scan_results.")

    for srv in srv_list:
        if not isinstance(srv, dict):
            scanner_errors.append("Malformed SSLyze server_scan_results entry (expected object).")
            failed_checks += 1
            continue
        loc = srv.get("server_location") if isinstance(srv.get("server_location"), dict) else {}
        host = str(loc.get("hostname", "unknown"))
        port = _safe_int(loc.get("port", 443), 443) or 443
        endpoint = f"{host}:{port}"
        sslyze_status = str(srv.get("scan_status") or "")
        conn_status = str(srv.get("connectivity_status") or "")
        conn_err = str(srv.get("connectivity_error_trace") or "").strip()
        scan = srv.get("scan_result")

        if not isinstance(scan, dict):
            reason = conn_err or sslyze_status or conn_status or "scan_result was null"
            scanner_errors.append(f"{endpoint}: TLS scan failed / incomplete ({reason})")
            untested_checks.append(f"{endpoint}: all TLS & certificate checks NOT TESTED ({reason})")
            failed_checks += 1
            _add_tls_finding(
                title=f"TLS scan not tested / incomplete for {endpoint}",
                classification="informational",
                verification_status="not_tested",
                file_path=endpoint,
                line=0,
                symbol="scan_result",
                detected_implementation="SSLyze scan incomplete",
                algorithm="TLS",
                why_it_matters="A null or failed SSLyze scan_result means TLS protocol and cipher posture could NOT be determined and must NOT be assumed secure.",
                evidence=f"{endpoint} SSLyze scan_result is null (scan_status={sslyze_status or 'unknown'}, connectivity_status={conn_status or 'unknown'}): {reason}",
                severity="needs_investigation",
                confidence="low",
                remediation_complexity="low",
                assessment_rationale=f"SSLyze returned scan_result=null for {endpoint}; marked not_tested rather than crashing or reporting clean.",
                recommended_fix=f"Verify DNS/network reachability and authorization scope for {endpoint}, then re-run sslyze.",
                safer_example="Confirm connectivity before asserting TLS compliance.",
                verification_method=f"sslyze --json_out=- {endpoint}",
                source_tool="sslyze",
                rule_id="sslyze.scan_not_tested",
                cwe_ids=[],
                standards_references=[],
                quantum_exposure="none",
            )
            continue

        if sslyze_status and sslyze_status != "COMPLETED":
            scanner_errors.append(f"{endpoint}: top-level scan_status={sslyze_status}")
            failed_checks += 1

        deprecated_checks = [
            ("ssl_2_0_cipher_suites", "SSL 2.0", "critical", "CWE-327"),
            ("ssl_3_0_cipher_suites", "SSL 3.0", "critical", "CWE-327"),
            ("tls_1_0_cipher_suites", "TLS 1.0", "high", "CWE-326"),
            ("tls_1_1_cipher_suites", "TLS 1.1", "high", "CWE-326"),
        ]
        for key, proto_name, sev, cwe in deprecated_checks:
            cmd_entry = scan.get(key)
            if not isinstance(cmd_entry, dict):
                untested_checks.append(f"{endpoint}: {proto_name} NOT TESTED (missing from scan_result)")
                continue
            cmd_status = cmd_entry.get("status")
            res = cmd_entry.get("result")
            if cmd_status not in (None, "COMPLETED") or not isinstance(res, dict):
                msg = f"{endpoint}: {proto_name} failed or incomplete (status={cmd_status or 'missing'})"
                if isinstance(cmd_status, str) and cmd_status.startswith("ERROR"):
                    scanner_errors.append(msg)
                    failed_checks += 1
                untested_checks.append(f"{endpoint}: {proto_name} NOT TESTED (status={cmd_status or 'missing'})")
                continue
            completed_checks += 1
            accepted = res.get("accepted_cipher_suites") or []
            if accepted:
                suite_names = [((c or {}).get("cipher_suite") or {}).get("name", "unknown") for c in accepted[:5] if isinstance(c, dict)]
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

        tls12_entry = scan.get("tls_1_2_cipher_suites")
        if isinstance(tls12_entry, dict) and isinstance(tls12_entry.get("result"), dict) and tls12_entry.get("status") in (None, "COMPLETED"):
            completed_checks += 1
            tls12_res = tls12_entry["result"]
            tls12 = tls12_res.get("accepted_cipher_suites") or []
        else:
            tls12 = []
            t12_status = tls12_entry.get("status") if isinstance(tls12_entry, dict) else "missing"
            if isinstance(t12_status, str) and t12_status.startswith("ERROR"):
                scanner_errors.append(f"{endpoint}: TLS 1.2 failed (status={t12_status})")
                failed_checks += 1
            untested_checks.append(f"{endpoint}: TLS 1.2 NOT TESTED (status={t12_status})")

        weak_suites = []
        for entry in tls12:
            if not isinstance(entry, dict):
                continue
            name = str(((entry or {}).get("cipher_suite") or {}).get("name", ""))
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

        tls13_entry = scan.get("tls_1_3_cipher_suites")
        tls13_status = tls13_entry.get("status") if isinstance(tls13_entry, dict) else "missing"
        tls13_result = tls13_entry.get("result") if isinstance(tls13_entry, dict) else None
        if isinstance(tls13_result, dict) and "accepted_cipher_suites" in tls13_result and tls13_status in (None, "COMPLETED"):
            completed_checks += 1
            tls13 = tls13_result.get("accepted_cipher_suites") or []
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
        else:
            if isinstance(tls13_status, str) and tls13_status.startswith("ERROR"):
                scanner_errors.append(f"{endpoint}: TLS 1.3 probe failed (status={tls13_status})")
                failed_checks += 1
            untested_checks.append(f"{endpoint}: TLS 1.3 NOT TESTED (status={tls13_status or 'missing'})")

        cert_entry = scan.get("certificate_info")
        cert_status = cert_entry.get("status") if isinstance(cert_entry, dict) else "missing"
        certinfo = cert_entry.get("result") if (isinstance(cert_entry, dict) and cert_status in (None, "COMPLETED")) else None
        if not isinstance(certinfo, dict):
            if isinstance(cert_status, str) and cert_status.startswith("ERROR"):
                scanner_errors.append(f"{endpoint}: certificate_info failed (status={cert_status})")
                failed_checks += 1
            untested_checks.append(f"{endpoint}: X.509 certificate_info NOT TESTED (status={cert_status or 'missing'})")
            certinfo = {}
        else:
            completed_checks += 1

        for dep in certinfo.get("certificate_deployments") or []:
            if not isinstance(dep, dict):
                continue
            for path_val in dep.get("path_validation_results") or []:
                if not isinstance(path_val, dict):
                    continue
                if not path_val.get("was_validation_successful", True):
                    store = (path_val.get("trust_store") or {}).get("name", "unknown")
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

        heartbleed_entry = scan.get("heartbleed")
        if not isinstance(heartbleed_entry, dict):
            untested_checks.append(f"{endpoint}: Heartbleed NOT TESTED (missing from scan_result)")
        else:
            hb_status = heartbleed_entry.get("status")
            hb_res = heartbleed_entry.get("result")
            if hb_status not in (None, "COMPLETED"):
                msg = f"{endpoint}: Heartbleed failed or incomplete (status={hb_status})"
                if isinstance(hb_status, str) and (hb_status.startswith("ERROR") or "TIMEOUT" in hb_status.upper()):
                    scanner_errors.append(msg)
                    failed_checks += 1
                untested_checks.append(f"{endpoint}: Heartbleed NOT TESTED (status={hb_status})")
            elif not isinstance(hb_res, dict) or not isinstance(hb_res.get("is_vulnerable_to_heartbleed"), bool):
                msg = f"{endpoint}: Heartbleed result missing boolean is_vulnerable_to_heartbleed"
                scanner_errors.append(msg)
                untested_checks.append(f"{endpoint}: Heartbleed NOT TESTED (missing result field)")
            else:
                completed_checks += 1
                if hb_res["is_vulnerable_to_heartbleed"] is True:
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

    # Deterministic scan completeness state (H-1): NEVER return completed_clean when any check failed or went untested
    if (failed_checks > 0 or scanner_errors) and completed_checks == 0:
        scan_status = "failed"
    elif failed_checks > 0 or scanner_errors or untested_checks:
        scan_status = "partial"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    return {
        "schema_version": "1.0.0",
        "generated_at": timestamp,
        "assessment_id": assessment_id,
        "scan_status": scan_status,
        "scanner_errors": scanner_errors,
        "untested_checks": untested_checks,
        "check_summary": {
            "completed": completed_checks,
            "failed": failed_checks,
            "untested": len(untested_checks),
        },
        "tool_versions": {"sslyze": str(raw.get("sslyze_version", "unknown"))},
        "findings": findings,
    }


def adapt_canonical(
    raw: dict[str, Any],
    assessment_id: str,
    timestamp: str,
    *,
    source_root: Path | None = None,
) -> dict[str, Any]:
    """Validate and normalize an existing canonical findings payload."""
    del source_root
    if not isinstance(raw, dict) or not isinstance(raw.get("findings"), list):
        raise ValueError("Invalid canonical findings input: missing top-level `findings` list.")
    out = dict(raw)
    masked_findings: list[Any] = []
    for item in raw.get("findings") or []:
        if isinstance(item, dict) and isinstance(item.get("evidence"), str):
            ev = item["evidence"]
            if not (
                ev.startswith("(source snippet ")
                or ev in ("(no snippet recorded)", "(no SARIF snippet)", "(line not captured)")
            ):
                inferred_lang = _infer_language_for_path(str(item.get("file", "")))
                ev_masked = mask_source_evidence(ev, language=inferred_lang)
                ev_masked = redact_context_snippet(ev_masked)
                item = {**item, "evidence": ev_masked}
        masked_findings.append(item)
    out["findings"] = masked_findings
    out.setdefault("schema_version", "1.0.0")
    out.setdefault("generated_at", timestamp)
    out.setdefault("assessment_id", assessment_id)
    if "scan_status" not in out:
        if out.get("scanner_errors"):
            out["scan_status"] = "failed" if not out["findings"] else "partial"
        elif out["findings"]:
            out["scan_status"] = "completed_with_findings"
        else:
            out["scan_status"] = "completed_clean"
    redacted_out, _ = redact_object(out)
    return redacted_out


_ADAPTERS = {
    "semgrep": adapt_semgrep,
    "sarif": adapt_sarif,
    "sslyze": adapt_sslyze,
    "canonical": adapt_canonical,
}


def run_semgrep_scan(
    target: Path,
    rules_path: Path,
    schema: dict[str, Any],
    *,
    assessment_id: str = "semgrep-scan",
    semgrep_bin: str = "semgrep",
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute Semgrep CLI directly, check exit status & errors, and normalize results.

    Semgrep exit codes: 0=clean, 1=findings (with --error), >=2=execution failure.
    """
    cmd = [semgrep_bin, "--config", str(rules_path), "--json", "--quiet", str(target)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except OSError as exc:
        raise RuntimeError(f"Failed to execute Semgrep CLI ({semgrep_bin}): {exc}") from exc

    if proc.returncode not in (0, 1):
        err_detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RuntimeError(f"Semgrep execution failed (exit={proc.returncode}): {err_detail}")

    try:
        raw = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Semgrep produced invalid JSON output: {exc}") from exc

    result = normalize_findings_data(
        raw,
        "semgrep",
        schema,
        assessment_id=assessment_id,
        source_root=target,
    )
    if result.get("scanner_errors"):
        raise RuntimeError("Semgrep reported execution errors: " + "; ".join(result["scanner_errors"]))
    return result


def normalize_findings_data(
    raw: dict[str, Any],
    fmt: str,
    schema: dict[str, Any],
    *,
    assessment_id: str = "crypto-assessment",
    timestamp: str | None = None,
    source_root: Path | None = None,
) -> dict[str, Any]:
    """Normalize supported tool output, redact secrets, and validate schema."""
    if fmt not in _ADAPTERS:
        raise ValueError(f"Unsupported format {fmt!r}; expected one of {sorted(_ADAPTERS)}")
    ts = timestamp or utc_now_iso()
    normalized = _ADAPTERS[fmt](raw, assessment_id, ts, source_root=source_root)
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
        "--source-root",
        type=Path,
        default=None,
        help="Optional local source root used to reconstruct actual source snippets cleanly.",
    )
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
        result = normalize_findings_data(
            raw,
            args.format,
            schema,
            assessment_id=args.assessment_id,
            source_root=args.source_root,
        )
        save_json(args.output, result)
    except Exception as exc:
        print(f"FAIL: normalization failed: {exc}", file=sys.stderr)
        return 1

    scanner_errors = result.get("scanner_errors") or []
    if scanner_errors:
        print(
            f"FAIL: source scanner reported {len(scanner_errors)} error(s) (scan_status={result.get('scan_status')}): "
            + "; ".join(scanner_errors),
            file=sys.stderr,
        )
        return 2

    print(f"Normalized {len(result['findings'])} finding(s) from {args.format} into {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
