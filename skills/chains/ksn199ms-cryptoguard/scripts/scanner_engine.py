#!/usr/bin/env python3
"""Real local static cryptographic & secret scanning engine for CryptoGuard.

Executes modular rules across 14 languages plus config/env files, strips
comments cleanly while preserving line numbers, builds an automated
cryptographic usage inventory (both safe and unsafe usages), scrubs all
evidence via redact_sensitive_output, and tracks honest execution states.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from _common import utc_now_iso
from crypto_classifier import classify_algorithm
from redact_sensitive_output import redact_text, safe_exception_message
from scanner_rules import RuleSpec, build_rule_registry


_EXT_TO_LANG = {
    ".py": "python",
    ".js": "javascript",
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
    ".conf": "config",
    ".cfg": "config",
    ".ini": "config",
    ".properties": "config",
    ".env": "env",
    ".yaml": "yaml",
    ".yml": "yaml",
}

_DEFAULT_SKIP_DIRS = {
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    ".pytest_cache",
    "dist",
    "build",
    ".mypy_cache",
    ".ruff_cache",
}

_PRIORITY_FOR_SEV = {
    "critical": "p0_immediate",
    "high": "p1_urgent",
    "medium": "p2_planned",
    "low": "p3_monitor",
    "informational": "informational",
    "needs_investigation": "p2_planned",
}

# Safe & general cryptographic usage inventory detectors (records BOTH safe and unsafe crypto)
_INVENTORY_PATTERNS: tuple[tuple[str, str, str, str, str | None, re.Pattern[str]], ...] = (
    ("AES-256-GCM", "authenticated-encryption", "cryptography/AEAD", "gcm", "256", re.compile(r"\bAESGCM\b|aes-256-gcm|AES/GCM/NoPadding|Aes256Gcm|EVP_aes_256_gcm|AES\.GCM|AESMode\.gcm|GCMBlockCipher|new\s+AesGcm")),
    ("AES-128-GCM", "authenticated-encryption", "AEAD", "gcm", "128", re.compile(r"aes-128-gcm|EVP_aes_128_gcm")),
    ("AES-128-ECB", "encryption", "BlockCipher", "ecb", "128", re.compile(r"(?i)aes-128-ecb|AES\.MODE_ECB|Cipher\.getInstance\s*\(\s*\"AES(?:/ECB/[^\"]*)?\"|CipherMode\.ECB|AESMode\.ecb|ECBBlockCipher|kCCOptionECBMode|EVP_aes_128_ecb")),
    ("AES-256-ECB", "encryption", "BlockCipher", "ecb", "256", re.compile(r"(?i)aes-256-ecb|EVP_aes_256_ecb")),
    ("ChaCha20-Poly1305", "authenticated-encryption", "AEAD", "chacha20-poly1305", "256", re.compile(r"(?i)ChaCha20Poly1305|ChaChaPoly|EVP_chacha20_poly1305|chacha20-poly1305")),
    ("ML-KEM-768", "key-encapsulation", "PQC-KEM", None, "ML-KEM-768", re.compile(r"(?i)mlkem\.GenerateKey768|X25519MLKEM768|ML-KEM-768")),
    ("ML-KEM-512", "key-encapsulation", "PQC-KEM", None, "ML-KEM-512", re.compile(r"(?i)ML-KEM-512")),
    ("ML-KEM-1024", "key-encapsulation", "PQC-KEM", None, "ML-KEM-1024", re.compile(r"(?i)ML-KEM-1024|SecP384r1MLKEM1024")),
    ("ML-DSA-65", "digital-signature", "PQC-Sig", None, "ML-DSA-65", re.compile(r"(?i)ML-DSA-65")),
    ("Argon2id", "key-derivation", "Argon2id", None, None, re.compile(r"(?i)PASSWORD_ARGON2ID|Argon2id|argon2\.PasswordHasher")),
    ("HKDF-SHA256", "key-derivation", "HKDF", None, None, re.compile(r"(?i)\bHKDF\s*\(|hkdf\.New")),
    ("scrypt", "key-derivation", "scrypt", None, None, re.compile(r"(?i)\b(?:hashlib\.scrypt|crypto\.scrypt|scrypt\.Key)\b")),
    ("SHA-256", "hashing", "Hash", None, None, re.compile(r"(?i)(?:hashlib\.sha256|SHA256\.HashData|MessageDigest\.getInstance\s*\(\s*\"SHA-256\"|SHA256\.hash|sha2::Sha256|crypto\.createHash\s*\(\s*['\"]sha256['\"])")),
    ("CSPRNG", "random-generation", "OS-CSPRNG", None, None, re.compile(r"\b(?:secrets\.token_bytes|os\.urandom|crypto\.randomBytes|SecureRandom|rand\.Read|OsRng|RAND_bytes|RandomNumberGenerator\.Fill|random_bytes|IV\.fromSecureRandom|Random\.secure)\b")),
    ("RSA", "digital-signature", "Asymmetric", None, None, re.compile(r"\b(?:rsa\.generate_private_key|rsa\.GenerateKey|RSA\.Create|RSAKeyPairGenerator)\b")),
)


def _detect_language(path: Path) -> str | None:
    name = path.name.lower()
    if name == ".env" or name.startswith(".env."):
        if name == ".env.example":
            return None
        return "env"
    return _EXT_TO_LANG.get(path.suffix.lower())


def _strip_comments_preserve_lines(source: str, language: str) -> str:
    """Strip single-line and block comments while keeping line indices 1:1."""
    if language in ("env", "config", "yaml"):
        if language == "config":
            return "\n".join(re.sub(r"#.*$", "", ln) for ln in source.splitlines())
        return source

    if language in ("python", "ruby"):
        out_lines: list[str] = []
        for ln in source.splitlines():
            in_sq = in_dq = esc = False
            cut = len(ln)
            for i, ch in enumerate(ln):
                if esc:
                    esc = False
                    continue
                if ch == "\\":
                    esc = True
                    continue
                if ch == "'" and not in_dq:
                    in_sq = not in_sq
                elif ch == '"' and not in_sq:
                    in_dq = not in_dq
                elif ch == "#" and not in_sq and not in_dq:
                    cut = i
                    break
            out_lines.append(ln[:cut])
        return "\n".join(out_lines)

    # C-style comments (`//` and `/* ... */`) preserving exact newline count
    chars = list(source)
    n = len(chars)
    i = 0
    in_sq = in_dq = in_bt = False
    while i < n:
        ch = chars[i]
        nxt = chars[i + 1] if i + 1 < n else ""
        if ch == "\\" and (in_sq or in_dq):
            i += 2
            continue
        if ch == "'" and not in_dq and not in_bt:
            in_sq = not in_sq
        elif ch == '"' and not in_sq and not in_bt:
            in_dq = not in_dq
        elif ch == "`" and not in_sq and not in_dq:
            in_bt = not in_bt
        elif not in_sq and not in_dq and not in_bt:
            if ch == "/" and nxt == "/":
                while i < n and chars[i] != "\n":
                    chars[i] = " "
                    i += 1
                continue
            if ch == "/" and nxt == "*":
                chars[i] = " "
                chars[i + 1] = " "
                i += 2
                while i < n:
                    if chars[i] == "*" and i + 1 < n and chars[i + 1] == "/":
                        chars[i] = " "
                        chars[i + 1] = " "
                        i += 2
                        break
                    if chars[i] != "\n":
                        chars[i] = " "
                    i += 1
                continue
            if language == "php" and ch == "#":
                while i < n and chars[i] != "\n":
                    chars[i] = " "
                    i += 1
                continue
        i += 1
    return "".join(chars)


def _mask_pem_lines_preserve_count(raw_lines: list[str]) -> list[str]:
    """Mask multiline PEM private key bodies line-by-line so partial snippets never leak key lines."""
    out: list[str] = []
    in_pem = False
    for ln in raw_lines:
        if re.search(r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----", ln):
            in_pem = True
            out.append("[REDACTED_PRIVATE_KEY_BLOCK]")
            if "-----END " in ln:
                in_pem = False
        elif in_pem:
            out.append("[REDACTED_PRIVATE_KEY_BLOCK]")
            if re.search(r"-----END (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----", ln):
                in_pem = False
        else:
            out.append(ln)
    return out


def _extract_snippet(raw_lines: list[str], line_no: int, context: int = 1) -> str:
    """Extract and immediately redact 1-based line snippet with bounded surrounding context."""
    safe_lines = _mask_pem_lines_preserve_count(raw_lines)
    idx = line_no - 1
    start = max(0, idx - context)
    end = min(len(safe_lines), idx + context + 1)
    excerpt = "\n".join(f"{ln + 1}: {safe_lines[ln]}" for ln in range(start, end))
    redacted, _ = redact_text(excerpt)
    return redacted


def _collect_inventory_items(
    *,
    rel_path: str,
    language: str,
    raw_lines: list[str],
    code_lines: list[str],
    timestamp: str,
    start_idx: int,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, int, str]] = set()
    for ln_idx, code_line in enumerate(code_lines):
        line_no = ln_idx + 1
        for algo_name, purpose, lib_hint, mode, param_set, pat in _INVENTORY_PATTERNS:
            if pat.search(code_line):
                key = (rel_path, line_no, algo_name)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                bits = int(param_set) if (param_set and param_set.isdigit()) else None
                cls = classify_algorithm(algo_name, key_size_bits=bits, mode=mode, purpose=purpose)
                if cls.status == "recommended":
                    status = "compliant"
                elif cls.status in ("broken", "misconfigured_mode"):
                    status = "weak"
                elif cls.status == "deprecated":
                    status = "deprecated"
                elif cls.quantum_vulnerable:
                    status = "quantum_vulnerable"
                else:
                    status = "needs_investigation"

                raw_snippet = raw_lines[ln_idx].strip() if ln_idx < len(raw_lines) else ""
                redacted_snippet, _ = redact_text(raw_snippet)

                params: dict[str, Any] = {}
                if bits:
                    params["key_size_bits"] = bits
                elif param_set:
                    params["parameter_set"] = param_set
                if mode:
                    params["mode"] = mode

                items.append(
                    {
                        "component_id": f"inv-{start_idx + len(items) + 1:04d}",
                        "component_name": f"{algo_name} ({language})",
                        "algorithm": algo_name,
                        "cryptographic_purpose": purpose,
                        "implementation_library": lib_hint,
                        "library_version": "detected-in-source",
                        "programming_language": language,
                        "source_file": rel_path,
                        "location": {"line": line_no, "column": 1, "symbol": ""},
                        "configuration": {
                            "classifier_status": cls.status,
                            "nist_quantum_category": cls.nist_quantum_category,
                        },
                        "parameters": params,
                        "associated_asset": rel_path,
                        "evidence": {
                            "snippet_redacted": redacted_snippet or "(matched in file)",
                            "matched_pattern": f"inventory.{algo_name.lower()}",
                        },
                        "discovery_method": "manual-review",
                        "confidence": "high" if cls.status != "manual_review" else "medium",
                        "assessment_status": status,
                        "timestamp": timestamp,
                    }
                )
    return items


def scan_target(
    target_path: Path,
    *,
    assessment_id: str = "cryptoguard-scan",
    exclusions: list[str] | None = None,
    rules: tuple[RuleSpec, ...] | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Scan a file or directory using modular rules and collect evidence + inventory."""
    ts = timestamp or utc_now_iso()
    active_rules = rules or build_rule_registry()
    exclusion_list = exclusions or []

    if not target_path.exists():
        return {
            "assessment_id": assessment_id,
            "generated_at": ts,
            "scan_status": "failed",
            "files_scanned": 0,
            "files_skipped": 0,
            "inaccessible_files": [],
            "unsupported_files": [],
            "rules_executed": [],
            "rules_skipped": [],
            "findings": [],
            "inventory": {
                "schema_version": "1.0.0",
                "generated_at": ts,
                "assessment_id": assessment_id,
                "coverage_limitations": [f"Target path does not exist: {target_path}"],
                "components": [],
            },
            "errors": [f"Target path not found: {target_path}"],
        }

    root_base = target_path if target_path.is_dir() else target_path.parent
    candidate_files = [target_path] if target_path.is_file() else sorted(p for p in target_path.rglob("*") if p.is_file())

    findings: list[dict[str, Any]] = []
    inventory_components: list[dict[str, Any]] = []
    inaccessible_files: list[dict[str, str]] = []
    unsupported_files: list[str] = []
    languages_seen: set[str] = set()
    rules_executed_ids: set[str] = set()
    files_scanned = 0
    files_skipped = 0
    errors: list[str] = []
    seen_finding_keys: set[tuple[str, str, int]] = set()

    for fpath in candidate_files:
        if any(part in _DEFAULT_SKIP_DIRS for part in fpath.parts):
            files_skipped += 1
            continue
        rel = fpath.name if target_path.is_file() else fpath.relative_to(root_base).as_posix()
        if any(ex.strip("/*") and ex.strip("/*") in rel for ex in exclusion_list):
            files_skipped += 1
            continue

        lang = _detect_language(fpath)
        if lang is None:
            if fpath.suffix.lower() not in (".md", ".txt", ".json", ".csv", ".html", ".lock", ".png", ".jpg", ".svg"):
                unsupported_files.append(rel)
            files_skipped += 1
            continue

        try:
            raw_text = fpath.read_text(encoding="utf-8")
        except (PermissionError, OSError, UnicodeDecodeError) as exc:
            msg = safe_exception_message(exc)
            inaccessible_files.append({"file": rel, "reason": msg})
            errors.append(f"Inaccessible file {rel}: {msg}")
            continue

        files_scanned += 1
        languages_seen.add(lang)
        raw_lines = raw_text.splitlines()
        stripped_text = _strip_comments_preserve_lines(raw_text, lang)
        code_lines = stripped_text.splitlines()
        # Pad line count parity if trailing newline differs
        while len(code_lines) < len(raw_lines):
            code_lines.append("")

        # Build crypto usage inventory across safe & unsafe APIs
        inventory_components.extend(
            _collect_inventory_items(
                rel_path=rel,
                language=lang,
                raw_lines=raw_lines,
                code_lines=code_lines,
                timestamp=ts,
                start_idx=len(inventory_components),
            )
        )

        # Evaluate modular rules applicable to this language
        for rule in active_rules:
            if "*" not in rule.languages and lang not in rule.languages:
                continue
            rules_executed_ids.add(rule.rule_id)
            search_lines = raw_lines if rule.scan_comments else code_lines
            for idx, line_text in enumerate(search_lines):
                match = rule.pattern.search(line_text)
                if not match:
                    continue

                eff_sev = rule.severity
                eff_ver = rule.verification_status
                eff_cls = rule.classification
                if rule.context_validator is not None:
                    keep, override = rule.context_validator(line_text, search_lines, idx, match)
                    if not keep:
                        continue
                    if override == "needs_investigation":
                        eff_sev = "needs_investigation"
                        eff_ver = "needs_investigation"
                        eff_cls = "suspected_pattern"
                    elif override == "high" and rule.category in ("hash", "prng"):
                        eff_sev = "high"
                        eff_ver = "verified"
                        eff_cls = "verified_vulnerability"

                line_no = idx + 1
                dedup_key = (rule.rule_id, rel, line_no)
                if dedup_key in seen_finding_keys:
                    continue
                seen_finding_keys.add(dedup_key)

                snippet = _extract_snippet(raw_lines, line_no, context=1)
                cls_info = classify_algorithm(rule.algorithm)
                safer_redacted, _ = redact_text(rule.safer_example)

                findings.append(
                    {
                        "finding_id": f"CG-{len(findings) + 1:04d}",
                        "title": rule.title,
                        "classification": eff_cls,
                        "verification_status": eff_ver,
                        "file": rel,
                        "line": line_no,
                        "symbol": "",
                        "detected_implementation": f"{lang}: {rule.algorithm}",
                        "algorithm": rule.algorithm,
                        "why_it_matters": rule.why_it_matters,
                        "evidence": snippet,
                        "severity": eff_sev,
                        "business_priority": _PRIORITY_FOR_SEV.get(eff_sev, "p2_planned"),
                        "quantum_exposure": cls_info.quantum_exposure,
                        "confidence": rule.confidence,
                        "remediation_complexity": "low" if rule.category in ("secret", "tls_client", "iv_nonce") else "medium",
                        "assessment_rationale": f"Matched rule {rule.rule_id} in {rel} at line {line_no} ({lang}).",
                        "cwe_ids": list(rule.cwe_ids),
                        "standards_references": list(rule.standards_references),
                        "recommended_fix": rule.recommended_fix,
                        "safer_example": safer_redacted,
                        "verification_method": rule.verification_method,
                        "source_tool": "cryptoguard-scanner",
                        "rule_id": rule.rule_id,
                        "timestamp": ts,
                    }
                )

    rules_skipped = [
        {
            "rule_id": r.rule_id,
            "reason": f"No files matched target languages ({', '.join(r.languages)})",
        }
        for r in active_rules
        if r.rule_id not in rules_executed_ids
    ]

    if files_scanned == 0 and inaccessible_files:
        scan_status = "inaccessible_files"
    elif inaccessible_files:
        scan_status = "partial"
    elif findings:
        scan_status = "completed_with_findings"
    else:
        scan_status = "completed_clean"

    limitations: list[str] = []
    if unsupported_files:
        limitations.append(f"Unsupported or unconfigured file extensions skipped: {', '.join(unsupported_files[:10])}")
    if inaccessible_files:
        limitations.append(f"{len(inaccessible_files)} file(s) could not be read due to permissions or encoding errors.")
    limitations.append("Static repository scan only; live TLS endpoints require separate authorized tls-check.")

    return {
        "assessment_id": assessment_id,
        "generated_at": ts,
        "scan_status": scan_status,
        "files_scanned": files_scanned,
        "files_skipped": files_skipped,
        "languages_detected": sorted(languages_seen),
        "inaccessible_files": inaccessible_files,
        "unsupported_files": unsupported_files,
        "rules_executed": sorted(rules_executed_ids),
        "rules_skipped": rules_skipped,
        "findings": findings,
        "inventory": {
            "schema_version": "1.0.0",
            "generated_at": ts,
            "assessment_id": assessment_id,
            "coverage_limitations": limitations,
            "components": inventory_components,
        },
        "errors": errors,
    }
