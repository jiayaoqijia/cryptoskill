#!/usr/bin/env python3
"""Centralized secret detection and redaction utility for CryptoGuard.

Scrubs private key blocks, database/URI credentials, cloud keys, JWTs, bearer
tokens, environment fallbacks, inline secret arguments, normalized JSON keys,
and unquoted/quoted credential assignments across text, JSON, Markdown, HTML,
CSV, and log/exception outputs without printing raw secret values.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any


from _common import REPO_ROOT  # noqa: F401
from evidence_masker import (
    _XML_CDATA_RE,
    _XML_COMMENT_RE,
    _mask_multiline_preserving_lines,
    _mask_yaml_block_scalars,
    is_allowed_structural_token,
    mask_source_evidence,
)


REDACTED = "[REDACTED]"

_PEM_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----[\s\S]*?"
    r"-----END (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----"
)
_TRUNCATED_PEM_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]{0,48}?)PRIVATE KEY(?: BLOCK)?-----[\s\S]{0,65536}?\Z"
)
_ESCAPED_PEM_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]{0,48}?)PRIVATE KEY(?: BLOCK)?-----[^\r\n\"']{0,8192}?"
    r"-----END (?:[A-Z0-9 ]{0,48}?)PRIVATE KEY(?: BLOCK)?-----"
)
_URI_CRED_RE = re.compile(
    r"(?i)\b([a-z][a-z0-9+.-]{1,20}://)([^:/@\s'\"`/;)\]><]*:)([^\s'\"`/;)\]><]{1,})(@[A-Za-z0-9._~:\[\]-]+[^\s'\"`,;)\]><]*)"
)
_QUERY_TOKEN_RE = re.compile(
    r"(?i)([?&](?:token|access_token|refresh_token|auth_token|api_key|apikey|secret|client_secret|password|passwd|sig|signature|key)=)([^&\s'\"`#<>]+)"
)
_B64_PEM_RE = re.compile(r"\bLS0tLS1CRUdJTi[A-Za-z0-9+/=]{16,}")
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

_ENV_CRED_SUFFIX_RE = (
    r"(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|"
    r"BEARER_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)"
)

# Env fallback defaults: process.env.JWT_SECRET || 'fallback', process.env['DB_PASS'] || '...', os.getenv('SECRET', 'fallback')
_ENV_FALLBACK_RE = re.compile(
    rf"(?i)((?:process\.env(?:\.[A-Z0-9_]*{_ENV_CRED_SUFFIX_RE}|\s*\[\s*['\"][A-Z0-9_]*{_ENV_CRED_SUFFIX_RE}['\"]\s*\])|"
    rf"os\.getenv\s*\(\s*['\"][^'\"]*{_ENV_CRED_SUFFIX_RE}['\"]\s*,|"
    rf"os\.environ\.get\s*\(\s*['\"][^'\"]*{_ENV_CRED_SUFFIX_RE}['\"]\s*,|"
    rf"System\.getenv\s*\(\s*['\"][^'\"]*{_ENV_CRED_SUFFIX_RE}['\"]\s*\)\s*\?:?)"
    r"\s*(?:\|\||\?\?|\?:|,)?\s*b?)"
    r"(['\"`])([^'\"`\r\n]{2,})\2"
)

# Inline secret literals passed into hmac / jwt / crypto / keyword args
_INLINE_CALL_SECRET_RE = re.compile(
    r"(?i)\b(?:jwt\.(?:sign|encode|verify)|(?:crypto\.)?createHmac|hmac\.new|HMAC\.new|crypto\.hmac|HMAC)\s*\("
)
_KEYWORD_SECRET_ARG_RE = re.compile(
    r"(?i)(\b(?:secret|signing_key|hmac_key|private_key|api_key|password|passwd|pwd|access_token|refresh_token|auth_token|client_secret)\s*=\s*b?)"
    r"(['\"`])([^'\"`\r\n]{2,})\2"
)

_SENSITIVE_VAR_PATTERN = (
    r"(?:"
    r"db_password|db_pass|database_password|database_pass|jwt_secret|jwt_key|secret_key|api_key|apikey|"
    r"access_token|refresh_token|auth_token|bearer_token|client_secret|private_key|"
    r"private_key_pem|aws_access_key_id|aws_secret_access_key|aws_session_token|"
    r"password|passwd|passphrase|pwd|secret|signing_key|encryption_key|aes_key|hmac_key|"
    r"master_key|session_secret|cookie_secret|webhook_secret|stripe_secret|"
    r"slack_token|github_token|gcp_api_key|azure_client_secret|"
    r"jwtsecret|dbpassword|dbpass|databasepassword|secretkey|apikey|accesstoken|refreshtoken|"
    r"authtoken|clientsecret|privatekey|signingkey|encryptionkey|masterkey|sessionsecret|"
    r"[a-z0-9][a-z0-9_.-]{0,80}(?:[._-](?:password|passwd|pass|passphrase|secret|api_?key|apikey|access_token|"
    r"refresh_token|auth_token|bearer_token|client_secret|private_key|signing_key|"
    r"encryption_key|master_key|secret_key|session_key|aes_key|hmac_key|token|credential)|"
    r"(?:Password|Passwd|Passphrase|Secret|ApiKey|SecretKey|JwtSecret|SigningKey|"
    r"AccessToken|RefreshToken|AuthToken|ClientSecret|PrivateKey|MasterKey|SessionSecret|EncryptionKey|Token))"
    r")"
)

_QUOTED_ASSIGN_RE = re.compile(
    rf"(?i)([\"']?(?<![A-Za-z0-9_]){_SENSITIVE_VAR_PATTERN}[\"']?\s*(?::=|[:=]|=>)\s*b?)"
    r"(['\"`])([^'\"`\r\n]{4,})\2"
)

_UNQUOTED_ENV_ASSIGN_RE = re.compile(
    rf"(?im)^([ \t]*(?:[0-9]+:[ \t]+)?(?:-[ \t]+|export[ \t]+|ENV[ \t]+)?{_SENSITIVE_VAR_PATTERN}\s*[:=]\s*)"
    r"([^\s'\"`#{\[<][^\r\n#]*?)(?:[ \t]*(?:#.*)?)$"
)
_DOCKER_SPACE_ENV_RE = re.compile(
    rf"(?im)^([ \t]*(?:[0-9]+:[ \t]+)?ENV[ \t]+{_SENSITIVE_VAR_PATTERN}[ \t]+)"
    r"([^\s'\"`#=][^\r\n#]*?)([ \t]*(?:#.*)?)$"
)

_XML_SECRET_TAG_RE = re.compile(
    r"(?is)(<([A-Za-z0-9_:-]*(?:password|passwd|passphrase|secret|secretKey|apiKey|api_key|accessToken|access_token|authToken|auth_token|refreshToken|refresh_token|clientSecret|privateKey|signingKey|encryptionKey|masterKey|credential)(?:[A-Za-z0-9_:-]*))(?:\s[^>]*)?>)"
    r"([^<]{2,})(</\2>)"
)

_HEX_KEY_ASSIGN_RE = re.compile(
    r"(?i)(\b(?:key|secret|iv|salt|seed|token)\b\s*[:=]\s*b?['\"])"
    r"([0-9a-fA-F]{32,}|\\x[0-9a-fA-F]{2}(?:\\x[0-9a-fA-F]{2}){15,})(['\"])"
)

_STRING_LITERAL_RE = re.compile(r"(b?)(['\"`])((?:\\.|(?!\2)[^\\\r\n]){0,8192})\2")

# Normalized JSON keys (lowercase, strip underscores/hyphens/spaces)
_SENSITIVE_NORMALIZED_KEYS = {
    "password",
    "passwords",
    "passwd",
    "passwds",
    "passphrase",
    "passphrases",
    "pwd",
    "dbpassword",
    "databasepassword",
    "secret",
    "secrets",
    "secretkey",
    "secretkeys",
    "jwtsecret",
    "jwtsecrets",
    "jwtkey",
    "jwtkeys",
    "clientsecret",
    "clientsecrets",
    "apikey",
    "apikeys",
    "privatekey",
    "privatekeys",
    "privatekeypem",
    "signingkey",
    "signingkeys",
    "encryptionkey",
    "encryptionkeys",
    "aeskey",
    "aeskeys",
    "hmackey",
    "hmackeys",
    "masterkey",
    "masterkeys",
    "token",
    "tokens",
    "accesstoken",
    "accesstokens",
    "refreshtoken",
    "refreshtokens",
    "authtoken",
    "authtokens",
    "bearertoken",
    "bearertokens",
    "credential",
    "credentials",
    "awsaccesskeyid",
    "awssecretaccesskey",
    "awssessiontoken",
    "sessionsecret",
    "sessionsecrets",
    "rawkey",
    "rawkeys",
}
_SENSITIVE_NORMALIZED_SUFFIXES = (
    "password",
    "passwords",
    "passwd",
    "passwds",
    "passphrase",
    "passphrases",
    "secret",
    "secrets",
    "token",
    "tokens",
    "credential",
    "credentials",
    "apikey",
    "apikeys",
    "privatekey",
    "privatekeys",
    "signingkey",
    "signingkeys",
    "encryptionkey",
    "encryptionkeys",
    "masterkey",
    "masterkeys",
    "sessionkey",
    "sessionkeys",
    "aeskey",
    "aeskeys",
    "hmackey",
    "hmackeys",
)
_SAFE_METADATA_NORMALIZED_KEYS = {
    "passwordpolicy",
    "passwordkdf",
    "tokenendpoint",
    "secretpath",
    "secretenvvar",
    "apikeyheader",
    "publickey",
    "publickeyid",
    "keysizebits",
    "keylength",
    "verificationstatus",
    "verificationmethod",
    "algorithm",
    "ciphermode",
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
    if stripped.startswith(("./", "../", "/")) and "://" not in stripped:
        return True
    if re.match(r"^https?://[^:@/\s]+(?::\d+)?(?:/.*)?$", stripped, re.IGNORECASE):
        return True
    return False


def _redact_balanced_call_secrets(text: str) -> tuple[str, int]:
    """Mask inline literal secrets in hmac.new(1st arg) & jwt.sign/encode/verify/createHmac(2nd arg) even across nested payloads."""
    if not any(tok in text.lower() for tok in ("jwt.", "hmac.", "createhmac", "hmac(")):
        return text, 0
    hits = 0
    out_parts: list[str] = []
    pos = 0
    n = len(text)
    for m in _INLINE_CALL_SECRET_RE.finditer(text):
        call_start = m.start()
        if call_start < pos:
            continue
        open_paren = m.end() - 1
        call_name = m.group(0).lower()
        target_arg_idx = 0 if ("hmac.new" in call_name or call_name.startswith("hmac(") or "crypto.hmac" in call_name) else 1

        # Scan top-level arguments inside (...)
        arg_spans: list[tuple[int, int]] = []
        i = open_paren + 1
        arg_start = i
        paren_d = 1
        brace_d = 0
        bracket_d = 0
        in_sq = in_dq = in_bt = esc = False
        close_paren = -1
        while i < n and paren_d > 0:
            ch = text[i]
            if esc:
                esc = False
                i += 1
                continue
            if ch == "\\" and (in_sq or in_dq or in_bt):
                esc = True
                i += 1
                continue
            if ch == "'" and not in_dq and not in_bt:
                in_sq = not in_sq
            elif ch == '"' and not in_sq and not in_bt:
                in_dq = not in_dq
            elif ch == "`" and not in_sq and not in_dq:
                in_bt = not in_bt
            elif not in_sq and not in_dq and not in_bt:
                if ch == "(":
                    paren_d += 1
                elif ch == ")":
                    paren_d -= 1
                    if paren_d == 0:
                        arg_spans.append((arg_start, i))
                        close_paren = i
                        break
                elif ch == "{":
                    brace_d += 1
                elif ch == "}":
                    brace_d = max(0, brace_d - 1)
                elif ch == "[":
                    bracket_d += 1
                elif ch == "]":
                    bracket_d = max(0, bracket_d - 1)
                elif ch == "," and paren_d == 1 and brace_d == 0 and bracket_d == 0:
                    arg_spans.append((arg_start, i))
                    arg_start = i + 1
            i += 1

        if close_paren != -1 and target_arg_idx < len(arg_spans):
            s_idx, e_idx = arg_spans[target_arg_idx]
            arg_raw = text[s_idx:e_idx]
            lit_m = re.match(r"^([ \t]*b?)(['\"`])((?:\\.|(?!\2)[^\\\r\n])*)\2([ \t]*)$", arg_raw)
            if lit_m and lit_m.group(3) and not _looks_like_non_secret_expr(lit_m.group(3)):
                masked_arg = f"{lit_m.group(1)}{lit_m.group(2)}{REDACTED}{lit_m.group(2)}{lit_m.group(4)}"
                out_parts.append(text[pos:s_idx])
                out_parts.append(masked_arg)
                pos = e_idx
                hits += 1

    if hits == 0:
        return text, 0
    out_parts.append(text[pos:])
    return "".join(out_parts), hits


_SENSITIVE_CONTEXT_LINE_RE = re.compile(
    r"(?i)(?:db_?password|db_?pass|jwt_?secret|jwtsecret|secret_?key|api_?key|apikey|"
    r"access_?token|refresh_?token|auth_?token|bearer_?token|client_?secret|private_?key|signing_?key|"
    r"session\s*\(|\b(?:secret|password|passwd|passphrase|token)\b\s*(?::=|[:=]|=>)|jwt\.(?:sign|encode|verify)|"
    r"hmac\.new|createHmac|SecretKeySpec|SymmetricSecurityKey)"
)


def redact_context_snippet(snippet: str) -> str:
    """Scrub secrets across flagged AND neighboring context lines in extracted evidence snippets."""
    if not snippet:
        return snippet
    pre_masked = mask_source_evidence(snippet)
    safe_lines: list[str] = []
    for ln in pre_masked.splitlines():
        if _SENSITIVE_CONTEXT_LINE_RE.search(ln):
            safe_lines.append(redact_secret_line_literals(ln))
        else:
            safe_lines.append(ln)
    redacted, _ = redact_text("\n".join(safe_lines))
    return redacted


def _is_safe_metadata_key(key: str | None) -> bool:
    if not key:
        return False
    norm = re.sub(r"[-_\s]+", "", key.strip().lower())
    return norm in _SAFE_METADATA_NORMALIZED_KEYS


def _is_sensitive_json_key(key: str | None) -> bool:
    if not key:
        return False
    norm = re.sub(r"[-_\s]+", "", key.strip().lower())
    if not norm or norm in _SAFE_METADATA_NORMALIZED_KEYS:
        return False
    if re.match(r"^(?:is|has|allow|enable|require|supports?)", norm):
        return False
    if norm in _SENSITIVE_NORMALIZED_KEYS or norm.endswith(_SENSITIVE_NORMALIZED_SUFFIXES):
        return True
    if norm.endswith("s") and not norm.endswith("ss"):
        singular = norm[:-1]
        if singular in _SENSITIVE_NORMALIZED_KEYS or singular.endswith(_SENSITIVE_NORMALIZED_SUFFIXES):
            return True
    return False


def redact_secret_line_literals(line: str) -> str:
    """Mask every string literal on a secret/key/token-flagged line, safe by default."""
    line_redacted, _ = redact_text(line)

    def _mask_lit(match: re.Match[str]) -> str:
        prefix, quote, inner = match.group(1), match.group(2), match.group(3)
        if not inner or inner.startswith("[REDACTED") or "://[REDACTED]" in inner or ":[REDACTED]@" in inner:
            return match.group(0)
        if inner.upper() in ("HS256", "HS384", "HS512", "RS256", "RS384", "RS512", "ES256", "ES384", "EDDSA", "SHA256", "SHA-256", "SHA1", "SHA512", "MD5", "AES", "UTF-8", "UTF8"):
            return match.group(0)
        return f"{prefix}{quote}{REDACTED}{quote}"

    return _STRING_LITERAL_RE.sub(_mask_lit, line_redacted)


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

    # 1. Multiline, escaped, base64-encoded, and truncated PEM private keys, XML comments, CDATA, and YAML block scalars
    result = _subn(_ESCAPED_PEM_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", text)
    result = _subn(_PEM_PRIVATE_KEY_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)
    result = _subn(_TRUNCATED_PEM_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)
    result = _subn(_B64_PEM_RE, "[REDACTED_PRIVATE_KEY_BLOCK]", result)

    def _mask_xml_comment(match: re.Match[str]) -> str:
        nonlocal count
        if "[REDACTED_COMMENT]" in match.group(1):
            return match.group(0)
        count += 1
        end_tok = " -->" if match.group(0).endswith("-->") else ""
        return f"<!-- {_mask_multiline_preserving_lines(match.group(1), '[REDACTED_COMMENT]')}{end_tok}"

    def _mask_cdata(match: re.Match[str]) -> str:
        nonlocal count
        inner = match.group(1)
        if inner.startswith("[REDACTED") or is_allowed_structural_token(inner):
            return match.group(0)
        count += 1
        return f"<![CDATA[{_mask_multiline_preserving_lines(inner, REDACTED)}]]>"

    result = _XML_COMMENT_RE.sub(_mask_xml_comment, result)
    result = _XML_CDATA_RE.sub(_mask_cdata, result)
    yaml_masked = _mask_yaml_block_scalars(result, mask_all_keys=False)
    if yaml_masked != result:
        count += yaml_masked.count(REDACTED) - result.count(REDACTED)
        result = yaml_masked

    # 2. Database & URI connection-string passwords + query-string secret params
    def _mask_uri(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(3).startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{match.group(2)}{REDACTED}{match.group(4)}"

    def _mask_query_param(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(2).startswith("[REDACTED") or (match.group(2).startswith("${") and match.group(2).endswith("}")):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{REDACTED}"

    result = _URI_CRED_RE.sub(_mask_uri, result)
    result = _QUERY_TOKEN_RE.sub(_mask_query_param, result)

    # 3. Known cloud/service token prefixes, JWTs & auth headers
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

    # 4. Balanced call secret arguments, env fallbacks & keyword args
    def _mask_prefixed_lit(match: re.Match[str]) -> str:
        nonlocal count
        prefix, quote, val = match.group(1), match.group(2), match.group(3)
        if _looks_like_non_secret_expr(val):
            return match.group(0)
        count += 1
        return f"{prefix}{quote}{REDACTED}{quote}"

    def _mask_xml_secret(match: re.Match[str]) -> str:
        nonlocal count
        val = match.group(3).strip()
        if not val or _looks_like_non_secret_expr(val) or is_allowed_structural_token(val):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{_mask_multiline_preserving_lines(match.group(3), REDACTED)}{match.group(4)}"

    result, call_hits = _redact_balanced_call_secrets(result)
    count += call_hits
    result = _ENV_FALLBACK_RE.sub(_mask_prefixed_lit, result)
    result = _KEYWORD_SECRET_ARG_RE.sub(_mask_prefixed_lit, result)

    # 5. Quoted sensitive variable/config/JSON/XML assignments
    result = _QUOTED_ASSIGN_RE.sub(_mask_prefixed_lit, result)
    result = _XML_SECRET_TAG_RE.sub(_mask_xml_secret, result)

    # 6. Unquoted .env / YAML / Docker ENV assignments (including punctuation-containing values like my(secret)pass & foo;bar)
    def _mask_unquoted(match: re.Match[str]) -> str:
        nonlocal count
        prefix, val = match.group(1), match.group(2).strip()
        if not val or _looks_like_non_secret_expr(val):
            return match.group(0)
        if re.fullmatch(r"[|>](?:[+-]?\d*|\d*[+-]?)", val):
            return match.group(0)
        if re.match(r"^(?:new\s+)?[A-Za-z_$][A-Za-z0-9_$.]*\s*\([^()\r\n]*\)\s*;?$", val):
            return match.group(0)
        count += 1
        return f"{prefix}{REDACTED}"

    def _mask_docker_space(match: re.Match[str]) -> str:
        nonlocal count
        val = match.group(2).strip()
        if not val or _looks_like_non_secret_expr(val) or is_allowed_structural_token(val):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{REDACTED}{match.group(3)}"

    result = _UNQUOTED_ENV_ASSIGN_RE.sub(_mask_unquoted, result)
    result = _DOCKER_SPACE_ENV_RE.sub(_mask_docker_space, result)

    # 7. Long hex or raw-byte key assignments
    def _mask_hex(match: re.Match[str]) -> str:
        nonlocal count
        if match.group(2).startswith("[REDACTED"):
            return match.group(0)
        count += 1
        return f"{match.group(1)}{REDACTED}{match.group(3)}"

    result = _HEX_KEY_ASSIGN_RE.sub(_mask_hex, result)
    return result, count


def contains_sensitive_material(text: str) -> bool:
    """Best-effort detection of known secret patterns; does NOT guarantee absence of novel/unrecognized secrets."""
    _, hits = redact_text(text)
    return hits > 0


def audit_redaction_completeness(text: str) -> dict[str, Any]:
    """Run best-effort redaction check and return structured result with explicit guarantee caveat (H-7)."""
    _, hits = redact_text(text)
    return {
        "sensitive_patterns_detected": hits > 0,
        "matched_pattern_count": hits,
        "guarantee": "best_effort",
        "warning": (
            "Pattern-based redaction checks recognizable secret formats only; absence of matches does NOT "
            "guarantee zero novel/unstructured secrets remain."
        ),
    }


def safe_exception_message(exc: BaseException) -> str:
    """Return an exception message scrubbed of any embedded secrets."""
    redacted, _ = redact_text(f"{type(exc).__name__}: {exc}")
    return redacted


def _is_safe_placeholder_value(val: str) -> bool:
    """Return True if a string under a sensitive key is an already-redacted or explicit non-secret placeholder."""
    stripped = val.strip()
    if not stripped:
        return True
    if stripped.startswith("[REDACTED"):
        return True
    if stripped.startswith(("${", "os.environ", "os.getenv", "process.env", "System.getenv", "ENV[")):
        return True
    if re.match(r"^(?:REPLACE_WITH_|CHANGE_?ME(?:_|$)|<[^>]+>$)", stripped, re.IGNORECASE):
        return True
    return stripped.lower() in {"change-me-in-env", "placeholder"}


def _is_genuine_metadata_value(key: str | None, value: Any) -> bool:
    """Distinguish genuinely safe metadata values from credentials hidden under allowlisted metadata keys (Finding 4)."""
    if not key:
        return False
    norm = re.sub(r"[-_\s]+", "", key.strip().lower())
    if norm not in _SAFE_METADATA_NORMALIZED_KEYS:
        return False
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped.startswith("[REDACTED"):
            return True
        if norm in ("algorithm", "ciphermode", "passwordkdf"):
            return is_allowed_structural_token(stripped) and not stripped.startswith(("process.env", "os."))
        if norm in ("tokenendpoint",):
            return bool(re.match(r"^https?://[^:@/\s]+(?::\d+)?(?:/[^\s]*)?$", stripped, re.IGNORECASE))
        if norm == "secretpath":
            return stripped.startswith(("./", "../", "/")) or bool(re.fullmatch(r"[A-Za-z0-9_./-]+", stripped))
        if norm == "secretenvvar":
            return bool(re.fullmatch(r"[A-Z][A-Z0-9_]{1,64}", stripped))
        if norm == "apikeyheader":
            return bool(re.fullmatch(r"[Xx]-[A-Za-z0-9-]+|Authorization", stripped))
        if norm in ("publickey",):
            return stripped.startswith(("-----BEGIN PUBLIC KEY-----", "ssh-ed25519 ", "ssh-rsa ", "ecdsa-sha2-")) or bool(
                re.search(r"\.(?:pub|crt|cer)$", stripped, re.IGNORECASE)
            )
        if norm == "publickeyid":
            return bool(re.fullmatch(r"[A-Za-z0-9._:-]{1,64}", stripped)) and len(stripped) <= 36
        if norm in ("verificationstatus", "verificationmethod"):
            return stripped.lower() in {"verified", "suspected", "needs_investigation", "not_tested", "resolved", "tls", "x509"}
        if norm in ("keysizebits", "keylength"):
            return stripped.isdigit()
        return False
    if isinstance(value, int) and not isinstance(value, bool) and norm in ("keysizebits", "keylength"):
        return 0 < value <= 16384
    return False


def redact_object(
    value: Any,
    parent_key: str | None = None,
    *,
    in_sensitive_context: bool = False,
) -> tuple[Any, int]:
    """Recursively redact plural/nested/scalar secrets while preserving safe metadata & placeholders (V4-H6 + Finding 4)."""
    if isinstance(value, dict):
        total = 0
        out: dict[str, Any] = {}
        for k, v in value.items():
            k_str = str(k)
            if in_sensitive_context:
                # Inside a sensitive container, keep sensitivity inherited unless a scalar leaf proves genuine metadata.
                if not isinstance(v, (dict, list, tuple)) and _is_genuine_metadata_value(k_str, v):
                    out[k] = v
                    continue
                child_sensitive = True
            elif _is_safe_metadata_key(k_str):
                child_sensitive = False
            else:
                child_sensitive = _is_sensitive_json_key(k_str)
            redacted_v, hits = redact_object(v, parent_key=k_str, in_sensitive_context=child_sensitive)
            out[k] = redacted_v
            total += hits
        return out, total
    if isinstance(value, (list, tuple)):
        total = 0
        out_items = []
        for item in value:
            redacted_item, hits = redact_object(
                item,
                parent_key=parent_key,
                in_sensitive_context=in_sensitive_context,
            )
            out_items.append(redacted_item)
            total += hits
        return (tuple(out_items) if isinstance(value, tuple) else out_items), total
    if isinstance(value, str):
        if in_sensitive_context and not _is_safe_placeholder_value(value):
            return REDACTED, 1
        return redact_text(value)
    if isinstance(value, bool):
        if in_sensitive_context:
            return REDACTED, 1
        return value, 0
    if isinstance(value, (int, float)):
        if in_sensitive_context:
            return REDACTED, 1
        return value, 0
    return value, 0


def _paths_refer_to_same_file(path_a: Path, path_b: Path) -> bool:
    """Return True if path_a and path_b resolve to the same filesystem location."""
    try:
        if path_a.exists() and path_b.exists() and os.path.samefile(path_a, path_b):
            return True
    except OSError:
        pass
    try:
        norm_a = os.path.normcase(str(path_a.resolve()))
        norm_b = os.path.normcase(str(path_b.resolve()))
        return norm_a == norm_b
    except OSError:
        return os.path.normcase(os.path.abspath(str(path_a))) == os.path.normcase(os.path.abspath(str(path_b)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Redact sensitive keys and credentials from outputs.")
    parser.add_argument("--input", required=True, type=Path, help="Input text or JSON file.")
    parser.add_argument("--output", type=Path, help="Output file path (required unless --in-place or --check).")
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Explicitly allow overwriting --input in place (required if no separate --output is supplied).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check whether input contains unredacted secrets and exit 1 if detected (prints counts only).",
    )
    args = parser.parse_args(argv)

    if not args.check:
        if args.output is None and not args.in_place:
            print(
                "ERROR: Refusing to overwrite input file accidentally; specify --output <path>, --in-place, or --check.",
                file=sys.stderr,
            )
            return 2
        if args.output is not None:
            same_file = _paths_refer_to_same_file(args.input, args.output)
            if same_file and not args.in_place:
                print(
                    "ERROR: --output refers to the same path as --input; pass --in-place to overwrite explicitly or use a distinct --output path.",
                    file=sys.stderr,
                )
                return 2
            if not same_file and args.in_place:
                print(
                    "ERROR: Cannot combine --in-place with a different --output path.",
                    file=sys.stderr,
                )
                return 2

    if not args.input.is_file():
        print(f"ERROR: Input file does not exist: {args.input}", file=sys.stderr)
        return 2

    raw_text = args.input.read_text(encoding="utf-8")
    is_json = args.input.suffix.lower() == ".json"

    if is_json:
        parsed = json.loads(raw_text)
        redacted_obj, count = redact_object(parsed)
        if args.check:
            if count > 0:
                print(f"FAIL: detected {count} sensitive pattern(s) in {args.input} (values suppressed).")
                return 1
            print(
                f"OK (best-effort pattern check): no known sensitive patterns detected in {args.input}. "
                "Verify arbitrary high-entropy secrets independently."
            )
            return 0
        out_path = args.input if args.in_place and args.output is None else args.output
        assert out_path is not None
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(redacted_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Redacted JSON written to {out_path} ({count} item(s) scrubbed).")
        return 0

    redacted_text, count = redact_text(raw_text)
    if args.check:
        if count > 0:
            print(f"FAIL: detected {count} sensitive pattern(s) in {args.input} (values suppressed).")
            return 1
        print(
            f"OK (best-effort pattern check): no known sensitive patterns detected in {args.input}. "
            "Verify arbitrary high-entropy secrets independently."
        )
        return 0
    out_path = args.input if args.in_place and args.output is None else args.output
    assert out_path is not None
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(redacted_text, encoding="utf-8")
    print(f"Redacted output written to {out_path} ({count} item(s) scrubbed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
