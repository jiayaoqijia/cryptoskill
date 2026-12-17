#!/usr/bin/env python3
"""Centralized secret detection and redaction utility for CryptoGuard.

Scrubs private key blocks, database/URI credentials, cloud keys, JWTs, bearer
tokens, environment variables, and sensitive assignments across text, JSON,
Markdown, HTML, CSV, and log/exception outputs without printing raw secret values.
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
    r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----[\s\S]*?"
    r"-----END (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----"
)
_TRUNCATED_PEM_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----[\s\S]*\Z"
)
_ESCAPED_PEM_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----(?:\\n|[^\r\n\"'])*?"
    r"-----END (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----"
)
_URI_CRED_RE = re.compile(
    r"(?i)\b([a-z][a-z0-9+.-]{1,20}://)([^:/@\s'\"`]+:)([^@\s'\"`]{1,})(@[^\s'\"`,;)\]>]+)"
)
_KNOWN_TOKEN_RE = re.compile(
    r"\b(?:"
    r"(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"
    r"|sk-(?:live|test|proj)?[A-Za-z0-9_-]{16,}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
    r")\b"
)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{6,}\.eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\b")
_AUTH_HEADER_RE = re.compile(
    r"(?i)(authorization\s*[:=]\s*['\"]?(?:bearer|basic|token)\s+)([A-Za-z0-9._~+/=-]{6,})"
)
_BEARER_INLINE_RE = re.compile(r"(?i)\b(bearer\s+)([A-Za-z0-9._~+/=-]{12,})\b")

_SENSITIVE_VAR_PATTERN = (
    r"(?:"
    r"db_password|database_password|jwt_secret|jwt_key|secret_key|api_key|apikey|"
    r"access_token|refresh_token|auth_token|bearer_token|client_secret|private_key|"
    r"private_key_pem|aws_access_key_id|aws_secret_access_key|aws_session_token|"
    r"password|passwd|pwd|secret|signing_key|encryption_key|aes_key|hmac_key|"
    r"master_key|session_secret|cookie_secret|webhook_secret|stripe_secret|"
    r"slack_token|github_token|gcp_api_key|azure_client_secret|"
    r"[a-z0-9_]+_(?:password|passwd|secret|api_key|apikey|access_token|"
    r"refresh_token|auth_token|client_secret|private_key|signing_key|"
    r"encryption_key|master_key|secret_key|session_key|aes_key|hmac_key)"
    r")"
)

# Quoted assignments: KEY="val", KEY = 'val', "KEY": "val", KEY := `val`, b"val"
_QUOTED_ASSIGN_RE = re.compile(
    rf"(?i)([\"']?{_SENSITIVE_VAR_PATTERN}[\"']?\s*(?::=|[:=]|=>)\s*b?)"
    r"(['\"`])([^'\"`\r\n]{4,})\2"
)

# Unquoted .env / YAML assignments (also matches line-numbered snippet excerpts like `1: DB_PASSWORD=...`)
_UNQUOTED_ENV_ASSIGN_RE = re.compile(
    rf"(?im)^([ \t]*(?:[0-9]+:[ \t]+)?(?:export[ \t]+)?{_SENSITIVE_VAR_PATTERN}\s*[:=]\s*)"
    r"([^\s'\"`#{\[<][^\r\n#]*?)(?:[ \t]*(?:#.*)?)$"
)

_HEX_KEY_ASSIGN_RE = re.compile(
    r"(?i)(\b(?:key|secret|iv|salt|seed|token)\b\s*[:=]\s*b?['\"])"
    r"([0-9a-fA-F]{32,}|\\x[0-9a-fA-F]{2}(?:\\x[0-9a-fA-F]{2}){15,})(['\"])"
)

_SENSITIVE_JSON_KEYS = {
    "password",
    "passwd",
    "pwd",
    "db_password",
    "database_password",
    "secret",
    "secret_key",
    "jwt_secret",
    "jwt_key",
    "client_secret",
    "api_key",
    "apikey",
    "private_key",
    "private_key_pem",
    "signing_key",
    "encryption_key",
    "aes_key",
    "hmac_key",
    "master_key",
    "access_token",
    "refresh_token",
    "auth_token",
    "bearer_token",
    "aws_access_key_id",
    "aws_secret_access_key",
    "aws_session_token",
    "session_secret",
    "raw_key",
}

_NON_SECRET_LITERAL_PREFIXES = (
    "[REDACTED",
    "os.environ",
    "os.getenv",
    "process.env",
    "System.getenv",
    "ENV[",
    "${",
    "<",
)
_NON_SECRET_LITERALS = {"none", "null", "true", "false", "undefined", "empty", "change-me-in-env"}


def _looks_like_non_secret_expr(val: str) -> bool:
    stripped = val.strip()
    if stripped.startswith(_NON_SECRET_LITERAL_PREFIXES):
        return True
    if stripped.lower() in _NON_SECRET_LITERALS:
        return True
    return False


def redact_text(text: str) -> tuple[str, int]:
    """Return (redacted_text, replacement_count) across all supported secret formats."""
    if not text:
        return text, 0
    count = 0

    def _subn(pattern: re.Pattern[str], repl: Any, current: str) -> str:
        nonlocal count
        updated, hits = pattern.subn(repl, current)
        count += hits
        return updated

    # 1. Multiline, escaped, and truncated PEM private keys
    result = _subn(_ESCAPED_PEM_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", text)
    result = _subn(_PEM_PRIVATE_KEY_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)
    result = _subn(_TRUNCATED_PEM_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)

    # 2. Database & URI connection-string passwords (preserve scheme, user, host, path)
    def _mask_uri(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(3).startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{match.group(2)}{REDACTED}{match.group(4)}"

    result = _URI_CRED_RE.sub(_mask_uri, result)

    # 3. Known cloud/service token prefixes & JWTs & auth headers
    result = _subn(_KNOWN_TOKEN_RE, "[REDACTED_TOKEN]", result)
    result = _subn(_JWT_RE, "[REDACTED_JWT]", result)
    result = _subn(_AUTH_HEADER_RE, r"\1[REDACTED_CREDENTIAL]", result)

    def _mask_bearer(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(2).startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{match.group(1)}[REDACTED_CREDENTIAL]"

    result = _BEARER_INLINE_RE.sub(_mask_bearer, result)

    # 4. Quoted sensitive variable/config/JSON assignments
    def _mask_quoted(match: re.Match[str]) -> str:
        nonlocal count
        prefix, quote, val = match.group(1), match.group(2), match.group(3)
        if _looks_like_non_secret_expr(val):
            return match.group(0)
        count += 1
        return f"{prefix}{quote}{REDACTED}{quote}"

    result = _QUOTED_ASSIGN_RE.sub(_mask_quoted, result)

    # 5. Unquoted .env / YAML key=val assignments
    def _mask_unquoted(match: re.Match[str]) -> str:
        nonlocal count
        prefix, val = match.group(1), match.group(2).strip()
        if not val or _looks_like_non_secret_expr(val):
            return match.group(0)
        # Skip language keyword/type annotations like `String password = getPassword()`
        if any(ch in val for ch in ("(", ")", ";", "{", "}")):
            return match.group(0)
        count += 1
        return f"{prefix}{REDACTED}"

    result = _UNQUOTED_ENV_ASSIGN_RE.sub(_mask_unquoted, result)

    # 6. Long hex or raw-byte key assignments
    def _mask_hex(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(2).startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{REDACTED}{match.group(3)}"

    result = _HEX_KEY_ASSIGN_RE.sub(_mask_hex, result)
    return result, count


def contains_sensitive_material(text: str) -> bool:
    """Detect whether text contains unredacted secret patterns without returning matched values."""
    _, hits = redact_text(text)
    return hits > 0


def safe_exception_message(exc: BaseException) -> str:
    """Return an exception message scrubbed of any embedded secrets."""
    redacted, _ = redact_text(f"{type(exc).__name__}: {exc}")
    return redacted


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
