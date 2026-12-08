#!/usr/bin/env python3
"""Conservative secret and private-key redaction utility.

Scrubs private key blocks, bearer/API tokens, JWTs, and sensitive credential
assignments from text or JSON structures without printing raw secret values.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


REDACTED = "[REDACTED]"

_PEM_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.MULTILINE,
)
_OPENSSH_OR_PGP_RE = re.compile(
    r"-----BEGIN (?:OPENSSH|RSA|EC|DSA|PGP) PRIVATE KEY(?: BLOCK)?-----[\s\S]*?-----END (?:OPENSSH|RSA|EC|DSA|PGP) PRIVATE KEY(?: BLOCK)?-----",
    re.MULTILINE,
)
_KNOWN_TOKEN_RE = re.compile(
    r"\b(?:"
    r"AKIA[0-9A-Z]{16}"
    r"|ASIA[0-9A-Z]{16}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|sk-(?:live|test|proj)?[A-Za-z0-9_-]{16,}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r")\b"
)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_AUTH_HEADER_RE = re.compile(
    r"(?i)(authorization\s*[:=]\s*['\"]?(?:bearer|basic|token)\s+)([A-Za-z0-9._~+/=-]{8,})"
)
_SENSITIVE_ASSIGN_RE = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|secret|client_secret|api_key|apikey|private_key|"
    r"signing_key|encryption_key|aes_key|hmac_key|master_key|auth_token|access_token)\b"
    r"\s*(?:[:=]|=>)\s*)"
    r"(['\"`])([^'\"`\r\n]{4,})\2"
)
_HEX_KEY_ASSIGN_RE = re.compile(
    r"(?i)(\b(?:key|secret|iv|salt|seed|token)\b\s*[:=]\s*b?['\"])([0-9a-fA-F]{32,}|\\x[0-9a-fA-F]{2}(?:\\x[0-9a-fA-F]{2}){15,})(['\"])"
)

_SENSITIVE_JSON_KEYS = {
    "password",
    "passwd",
    "secret",
    "client_secret",
    "api_key",
    "apikey",
    "private_key",
    "signing_key",
    "encryption_key",
    "master_key",
    "access_token",
    "auth_token",
    "raw_key",
}


def redact_text(text: str) -> tuple[str, int]:
    """Return (redacted_text, replacement_count) using conservative secret patterns."""
    count = 0

    def _replace_with_count(pattern: re.Pattern[str], repl: Any, current: str) -> str:
        nonlocal count
        updated, hits = pattern.subn(repl, current)
        count += hits
        return updated

    result = _replace_with_count(_PEM_PRIVATE_KEY_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", text)
    result = _replace_with_count(_OPENSSH_OR_PGP_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)
    result = _replace_with_count(_KNOWN_TOKEN_RE, "[REDACTED_TOKEN]", result)
    result = _replace_with_count(_JWT_RE, "[REDACTED_JWT]", result)
    result = _replace_with_count(_AUTH_HEADER_RE, r"\1[REDACTED_CREDENTIAL]", result)

    def _mask_assign(match: re.Match[str]) -> str:
        nonlocal count
        prefix, quote, val = match.group(1), match.group(2), match.group(3)
        if val.startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{prefix}{quote}{REDACTED}{quote}"

    result = _SENSITIVE_ASSIGN_RE.sub(_mask_assign, result)

    def _mask_hex(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return f"{match.group(1)}{REDACTED}{match.group(3)}"

    result = _HEX_KEY_ASSIGN_RE.sub(_mask_hex, result)
    return result, count


def contains_sensitive_material(text: str) -> bool:
    """Detect whether text contains unredacted secret patterns without returning matched values."""
    _, hits = redact_text(text)
    return hits > 0


def redact_object(value: Any, parent_key: str | None = None) -> tuple[Any, int]:
    """Recursively redact sensitive keys and secret patterns in JSON-compatible structures."""
    if isinstance(value, dict):
        total = 0
        out: dict[str, Any] = {}
        for k, v in value.items():
            redacted_v, hits = redact_object(v, parent_key=str(k).lower())
            out[k] = redacted_v
            total += hits
        return out, total
    if isinstance(value, list):
        total = 0
        out_list = []
        for item in value:
            redacted_item, hits = redact_object(item, parent_key=parent_key)
            out_list.append(redacted_item)
            total += hits
        return out_list, total
    if isinstance(value, str):
        if parent_key in _SENSITIVE_JSON_KEYS and value and not value.startswith("[REDACTED"):
            return REDACTED, 1
        return redact_text(value)
    return value, 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Redact sensitive keys and credentials from outputs.")
    parser.add_argument("--input", required=True, type=Path, help="Input text or JSON file.")
    parser.add_argument("--output", type=Path, help="Output file path (required unless --check).")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether input contains unredacted secrets and exit 1 if detected (prints counts only).",
    )
    args = parser.parse_args(argv)

    raw_text = args.input.read_text(encoding="utf-8")
    is_json = args.input.suffix.lower() == ".json"

    if is_json:
        parsed = json.loads(raw_text)
        redacted_obj, count = redact_object(parsed)
        if args.check:
            if count > 0:
                print(f"FAIL: detected {count} sensitive pattern(s) in {args.input} (values suppressed).")
                return 1
            print(f"OK: no sensitive patterns detected in {args.input}.")
            return 0
        out_path = args.output or args.input
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(redacted_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Redacted JSON written to {out_path} ({count} item(s) scrubbed).")
        return 0

    redacted_text, count = redact_text(raw_text)
    if args.check:
        if count > 0:
            print(f"FAIL: detected {count} sensitive pattern(s) in {args.input} (values suppressed).")
            return 1
        print(f"OK: no sensitive patterns detected in {args.input}.")
        return 0
    out_path = args.output or args.input
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(redacted_text, encoding="utf-8")
    print(f"Redacted output written to {out_path} ({count} item(s) scrubbed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
