#!/usr/bin/env python3
"""Modular rule registry for CryptoGuard static cryptographic & secret scanning.

Covers 14 programming languages (Python, JS, TS, Java, Go, Rust, C, C++, C#,
PHP, Ruby, Kotlin, Swift, Dart) plus config/env files across:
  - Hard-coded secrets & credentials
  - Unsafe cipher modes (including Java AES/ECB variants) & legacy ciphers
  - Disabled TLS verification
  - Weak hashes & non-crypto PRNGs (context-classified)
  - JWT security mistakes
  - Fixed / hardcoded IVs and nonces
  - Short / weak cryptographic keys & low KDF iterations
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class RuleSpec:
    rule_id: str
    title: str
    languages: tuple[str, ...]  # ("*",) matches all supported source/config files
    severity: str               # critical | high | medium | low | needs_investigation
    confidence: str             # high | medium | low
    classification: str         # verified_vulnerability | misconfiguration | deprecation | suspected_pattern | quantum_exposure | informational
    verification_status: str    # verified | suspected | needs_investigation
    category: str               # secret | cipher | tls_client | hash | prng | jwt | iv_nonce | key_strength
    algorithm: str
    cwe_ids: tuple[str, ...]
    standards_references: tuple[str, ...]
    why_it_matters: str
    recommended_fix: str
    safer_example: str
    verification_method: str
    pattern: re.Pattern[str]
    scan_comments: bool = False
    context_validator: Callable[[str, list[str], int, re.Match[str]], tuple[bool, str | None]] | None = None


def _split_call_args(arg_str: str) -> list[str]:
    """Split a call's argument substring at top-level commas, respecting quotes and nested delimiters."""
    args: list[str] = []
    cur: list[str] = []
    paren_d = bracket_d = brace_d = 0
    in_sq = in_dq = in_bt = esc = False
    for ch in arg_str:
        if esc:
            cur.append(ch)
            esc = False
            continue
        if ch == "\\" and (in_sq or in_dq or in_bt):
            cur.append(ch)
            esc = True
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
                paren_d = max(0, paren_d - 1)
            elif ch == "[":
                bracket_d += 1
            elif ch == "]":
                bracket_d = max(0, bracket_d - 1)
            elif ch == "{":
                brace_d += 1
            elif ch == "}":
                brace_d = max(0, brace_d - 1)
            elif ch == "," and paren_d == 0 and bracket_d == 0 and brace_d == 0:
                args.append("".join(cur).strip())
                cur = []
                continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        args.append(tail)
    return args


def _extract_balanced_call_from_context(line: str, lines: list[str], idx: int, start_pos: int) -> str | None:
    """Extract a complete call `name(...)` starting at or after start_pos across lines if multi-line."""
    joined = line[start_pos:] if idx >= len(lines) else "\n".join(lines[idx : min(len(lines), idx + 30)])
    if idx < len(lines):
        # Find the matched call offset in lines[idx]
        joined = line[start_pos:]
        if idx + 1 < len(lines):
            joined = joined + "\n" + "\n".join(lines[idx + 1 : min(len(lines), idx + 30)])
    open_idx = joined.find("(")
    if open_idx == -1:
        return None
    paren_d = 0
    in_sq = in_dq = in_bt = esc = False
    for i in range(open_idx, len(joined)):
        ch = joined[i]
        if esc:
            esc = False
            continue
        if ch == "\\" and (in_sq or in_dq or in_bt):
            esc = True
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
                    return joined[: i + 1]
    return None


def _not_benign_non_security_context(line: str, lines: list[str], idx: int, _match: re.Match[str]) -> tuple[bool, str | None]:
    """Use strict API/context scoping without allowing arbitrary variable names to suppress real findings (C-4, H4)."""
    lowered_line = line.lower()
    if "usedforsecurity" in lowered_line and re.search(r"usedforsecurity\s*=\s*false", lowered_line):
        return False, None
    matched_tok = _match.group(0).strip()
    if matched_tok.startswith("rand("):
        # Ignore user-defined functions/methods named `rand()` or object/member calls (`obj.rand()`, `{ rand() {} }`)
        if re.search(r"(?:def\s+|function\s+|\.|->|\{\s*)rand\s*\(|\brand\s*\(\s*\)\s*(?:\{|=>)", line):
            return False, None
    if "rand.Read" in line or "rand." in matched_tok:
        full_text = "\n".join(lines)
        if '"crypto/rand"' in full_text and '"math/rand"' not in full_text:
            return False, None

    # Security markers anywhere on the call line or immediate surrounding context forbid suppression
    sec_re = re.compile(
        r"(?i)(?:password|passwd|pwd|token|secret|auth|session|sign|cert|key|hmac|salt|nonce|cookie|csrf|otp|pin|credential)"
    )
    window = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)]).lower()
    window_clean = re.sub(r"\b(?:public_key_path|token_storage_key|keycloak_url)\b", "", window)

    is_prng_match = any(
        tok in matched_tok.lower() for tok in ("random", "rand(", "rand.", "mt_rand")
    )
    ui_timing_benign = re.search(
        r"(?i)(?<![A-Za-z0-9_])(?:confetti|shuffle|jitter|jitterms|backoff|retry_?delay)(?![A-Za-z0-9_])",
        line,
    )
    near_window = re.sub(
        r"\b(?:public_key_path|token_storage_key|keycloak_url)\b",
        "",
        " ".join(lines[max(0, idx - 1) : min(len(lines), idx + 2)]).lower(),
    )
    if is_prng_match and ui_timing_benign and not sec_re.search(line) and not sec_re.search(near_window):
        return False, None

    if sec_re.search(line) or sec_re.search(window_clean):
        return True, "high"
    return True, "needs_investigation"


_PLACEHOLDER_EXACT_VALUES = {
    "",
    "none",
    "null",
    "true",
    "false",
    "undefined",
    "changeme",
    "changeme-placeholder",
    "replace_me",
    "replace-me",
    "your-secret-here",
    "your_secret_here",
    "your_api_key",
    "your-api-key",
    "example",
    "example-password",
    "example-secret",
    "sample",
    "dummy",
    "placeholder",
    "todo",
    "tbd",
    "n/a",
    "redacted",
    "not-a-secret",
    "test-only-placeholder",
}


def _is_not_placeholder_secret(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Avoid flagging env lookups, file paths, plain URLs, public keys, empty values, or placeholders as hardcoded secrets."""
    val = match.group(match.lastindex or 0) if match.lastindex else match.group(0)
    stripped = val.strip()
    lowered = stripped.lower()
    if not stripped:
        return False, None
    # YAML block scalar header (`|` / `>`): inspect indented block body on following line(s)
    if re.fullmatch(r"[|>](?:[+-]?\d*|\d*[+-]?)", stripped):
        header_indent = len(line) - len(line.lstrip(" \t"))
        for nxt in lines[idx + 1 : min(len(lines), idx + 6)]:
            if not nxt.strip():
                continue
            nxt_indent = len(nxt) - len(nxt.lstrip(" \t"))
            if nxt_indent <= header_indent:
                return False, None
            body_low = nxt.strip().lower()
            if body_low in _PLACEHOLDER_EXACT_VALUES or body_low.startswith(("${", "{{", "[redacted")):
                return False, None
            return True, None
        return False, None
    if lowered.startswith(("[redacted", "os.environ", "os.getenv", "process.env", "system.getenv", "env[", "${", "{{", "<", "vault:", "arn:")):
        return False, None
    if lowered in _PLACEHOLDER_EXACT_VALUES or re.fullmatch(r"[*xX._-]{4,}", stripped):
        return False, None
    if any(tok in lowered for tok in ("placeholder", "replace_with", "replace-with", "your_", "your-")):
        return False, None
    # Skip documentation placeholder examples like "<insert-token>" or "example-api-key"
    if lowered.startswith("example-") or lowered.endswith("-placeholder"):
        return False, None
    # File paths and public-key refs are not credentials
    if stripped.startswith(("./", "../", "/", "~/")) and "://" not in stripped:
        return False, None
    if re.search(r"\.(?:pem|crt|cer|pub|json|ya?ml|txt)$", lowered) and "private" not in line.lower():
        return False, None
    # Plain HTTP/HTTPS URLs without user:pass@ credentials are endpoints, not secrets
    if re.match(r"^https?://[^:@/\s]+(?::\d+)?(?:/.*)?$", stripped, re.IGNORECASE):
        return False, None
    # Exclude public-key identifiers on the LHS assignment/key only (never ignore when RHS merely mentions 'public_key')
    lhs_match = re.match(
        r"^\s*(?:export\s+|const\s+|let\s+|var\s+|val\s+|ENV\s+)?(?:process\.env(?:\.|\[['\"]))?(['\"]?[A-Za-z0-9_.-]+['\"]?)",
        line,
    )
    if lhs_match and re.search(r"(?i)public_?key", lhs_match.group(1)) and "private" not in line.lower():
        return False, None
    # Avoid flagging type/field metadata like `field_name = "password"` or `"type": "password"`
    key_match = re.match(r'^\s*["\']?([A-Za-z0-9_.-]+)["\']?\s*(?::=|[:=]|=>)', line)
    if key_match:
        kname = key_match.group(1).lower()
        if kname in ("type", "field", "input_type", "label", "placeholder", "name", "key_name"):
            return False, None
    return True, None


_I18N_GENERIC_VALUES = {
    "password",
    "pass",
    "passwd",
    "passphrase",
    "token",
    "secret",
    "api key",
    "apikey",
    "access token",
    "refresh token",
    "auth token",
    "session token",
    "client secret",
    "private key",
    "secret key",
    "enter password",
    "username",
    "label",
    "title",
    "placeholder",
}
_UI_LABEL_PHRASE_RE = re.compile(
    r"(?i)(?:^(?:enter |confirm |invalid |please |your |forgot |re-?enter |type |missing |required |new |current |old |verify )"
    r"|\b(?:is required|is invalid|mismatch|too short|field label)$)"
)


def _is_valid_json_secret(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Distinguish real JSON credentials (including multi-word passphrases) from UI translation labels, paths, and endpoints."""
    keep, override = _is_not_placeholder_secret(line, lines, idx, match)
    if not keep:
        return False, None
    val = (match.group(match.lastindex or 0) if match.lastindex else "").strip()
    lowered = val.lower()
    if lowered in _I18N_GENERIC_VALUES:
        return False, None
    if " " in val and not val.startswith("-----BEGIN") and not lowered.startswith("bearer "):
        if _UI_LABEL_PHRASE_RE.search(val):
            return False, None
        words = val.split()
        is_passphrase_key = bool(re.search(r'(?i)"[^"]*passphrase[^"]*"\s*:', line))
        has_secret_entropy_markers = any(ch.isdigit() for ch in val) or any(ch in "!@#$%^&*_-+=/" for ch in val)
        # Allow short 2-word UI noun labels like "API key" / "Session token" to stay ignored unless passphrase/high-entropy
        if not is_passphrase_key and not has_secret_entropy_markers and len(words) <= 2 and len(val) < 16:
            return False, None
    return True, override


def _check_fixed_iv_context(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Verify fixed/zero IVs in context and exempt buffers populated immediately by CSPRNG fill APIs (N3/M4/H5)."""
    matched = match.group(0).lower()
    assign_m = re.match(
        r"^\s*(?:const|let|var|val|byte\[\]|final\s+byte\[\])?\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*:?=",
        line,
    )
    var_name = assign_m.group(1) if assign_m else None

    # Exempt zero-allocated buffers/slices/arrays immediately filled via CSPRNG before cipher use (M4)
    if (
        var_name
        and any(tok in matched for tok in ("buffer.alloc", "make(", "new byte[", "bytearray", "new uint8array"))
        and ", 0" not in matched
    ):
        fwd_window = "\n".join(lines[idx : min(len(lines), idx + 6)])
        v_esc = re.escape(var_name)
        if re.search(
            rf"(?:randomFillSync|randomFill|getRandomValues|nextBytes|rand\.Read|\.Read)\s*\(\s*{v_esc}\b",
            fwd_window,
        ) or re.search(r"(?:SecureRandom|Random\.secure)\s*\([^)]*\).*?\.(?:nextBytes|fill)\s*\(\s*it\b", line):
            return False, None

    if "buffer.alloc" in matched or "bytearray" in matched or "uint8array" in matched or re.match(r"^(?:iv|nonce)\s*(?::?=)", line.strip(), re.IGNORECASE):
        window = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 4)]).lower()
        has_iv_context = any(
            tok in window
            for tok in ("iv", "nonce", "createcipheriv", "createdecipheriv", "aes", "gcm", "cbc", "ctr", "chacha", "encrypt", "seal")
        )
        if not has_iv_context:
            return False, None
        if var_name and "iv" not in var_name.lower() and "nonce" not in var_name.lower():
            if "createcipheriv" not in window and "encrypt" not in window and "seal" not in window:
                return False, None
    return True, None


def _check_weak_padding_or_cbc(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Flag Bleichenbacher RSA PKCS1 padding directly; flag CBC modes only when no HMAC/MAC protection is nearby (H5)."""
    matched_low = match.group(0).lower()
    if "pkcs1" in matched_low or "pkcs1v15" in matched_low:
        return True, None
    # Unauthenticated AES-CBC check: scan nearby lines for HMAC / Encrypt-then-MAC authentication
    window = "\n".join(lines[max(0, idx - 12) : min(len(lines), idx + 15)]).lower()
    if any(tok in window for tok in ("hmac", "createhmac", "mac.getinstance", "hmacsha", "hmac-sha", "constant_time", "timing_safe")):
        return False, None
    return True, "needs_investigation"


def _parse_jwt_call_details(call_text: str) -> dict[str, Any]:
    """Parse structured JWT decode/verify arguments across positional, keyword, and JS options objects."""
    open_p = call_text.find("(")
    close_p = call_text.rfind(")")
    inner = call_text[open_p + 1 : close_p] if (open_p != -1 and close_p > open_p) else call_text
    args = _split_call_args(inner)

    algs: list[str] = []
    has_alg_param = False
    has_audience = False
    has_issuer = False
    has_verify_false = False
    ignore_exp = False
    key_arg = args[1] if len(args) > 1 else ""

    # Collect named kwargs or top-level dict keys inside options/{...}
    kv_sources = list(args)
    for arg in args:
        stripped = arg.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            kv_sources.extend(_split_call_args(stripped[1:-1]))
        elif re.match(r"^(?:options)\s*=\s*\{", stripped):
            b_start = stripped.find("{")
            b_end = stripped.rfind("}")
            if b_start != -1 and b_end > b_start:
                kv_sources.extend(_split_call_args(stripped[b_start + 1 : b_end]))

    for item in kv_sources:
        m = re.match(r"""^\s*['"]?([A-Za-z_][A-Za-z0-9_]*)['"]?\s*(?:=|:)\s*(.+)$""", item, re.DOTALL)
        if not m:
            continue
        k = m.group(1).lower()
        v = m.group(2).strip()
        v_low = v.lower()
        if k in ("algorithms", "algorithm"):
            has_alg_param = True
            algs.extend(re.findall(r"""['"]([A-Za-z0-9_-]+)['"]""", v))
        elif k in ("key", "secret", "publickey", "secretorpublickey"):
            key_arg = v
        elif k in ("audience", "aud"):
            has_audience = True
        elif k in ("issuer", "iss"):
            has_issuer = True
        elif k in ("verify_signature", "verify") and v_low in ("false", "0"):
            has_verify_false = True
        elif k == "ignoresignature" and v_low == "true":
            has_verify_false = True
        elif k in ("verify_exp", "require") and v_low == "false":
            ignore_exp = True
        elif k == "ignoreexpiration" and v_low == "true":
            ignore_exp = True

    algs_upper = [a.upper() for a in algs]
    has_none = "NONE" in algs_upper
    has_sym = any(a.startswith("HS") for a in algs_upper)
    has_asym = any(a.startswith(("RS", "ES", "PS", "ED")) for a in algs_upper)
    key_looks_public = bool(re.search(r"(?i)(?:public_?key|pub_?key|pubkey|BEGIN PUBLIC KEY|\.pub\b|x509|cert)", key_arg))
    alg_confusion = (has_sym and has_asym) or (has_sym and key_looks_public)

    return {
        "call_complete": open_p != -1 and close_p > open_p,
        "has_alg_param": has_alg_param,
        "algorithms": algs_upper,
        "has_none": has_none,
        "has_verify_false": has_verify_false,
        "alg_confusion": alg_confusion,
        "has_audience": has_audience,
        "has_issuer": has_issuer,
        "ignore_exp": ignore_exp,
    }


def _validate_jwt_critical(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Verify JWT critical rule fires ONLY on verified unsafe signatures/alg=none/alg-confusion (once per call)."""
    matched = match.group(0)
    if any(tok in matched for tok in ("Algorithm.none", ".parseClaimsJwt", "JWT.decode")):
        return True, None
    # If sub-token (`algorithms: ['none']`, `verify_signature: False`, etc.) appears inside a jwt.decode/verify call on the same line,
    # avoid double-counting since `\bjwt.(?:decode|verify)(` on the same line evaluates the full call.
    if not re.match(r"(?i)jwt\.(?:decode|verify)\s*\(", matched) and re.search(r"(?i)\bjwt\.(?:decode|verify)\s*\(", line[: match.start()]):
        return False, None
    call_text = _extract_balanced_call_from_context(line, lines, idx, match.start()) or line
    details = _parse_jwt_call_details(call_text)
    if details["has_verify_false"] or details["has_none"] or details["alg_confusion"]:
        return True, None
    if re.search(r"""(?i)(?:verify_signature['"]?\s*:\s*False|['"]alg['"]\s*:\s*['"]none['"]|ignoreSignature\s*:\s*true|algorithms\s*[:=]\s*\[[^\]\n]*['"]none['"])""", line):
        return True, None
    return False, None


def _is_unverified_jwt_decode_or_weak(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Inspect actual JWT decode/verify arguments; avoid flagging verified safe calls or duplicating critical findings."""
    call_text = _extract_balanced_call_from_context(line, lines, idx, match.start())
    if call_text is None:
        # If multi-line statement hasn't balanced yet on single-line pass, defer to multiline-statement pass
        return False, None
    details = _parse_jwt_call_details(call_text)
    if details["has_verify_false"] or details["has_none"] or details["alg_confusion"]:
        return False, None  # Covered by cses.jwt.alg-none-or-disabled-verify (critical)
    if not details["has_alg_param"]:
        return True, "high"  # Missing explicit algorithms allowlist is a confirmed misconfiguration
    if details["ignore_exp"]:
        return True, "high"
    # If algorithms are constrained safely:
    # - With both audience & issuer validated -> clean (0 findings)
    # - With jwt.verify (jsonwebtoken) and no ignoreExpiration -> clean unless claims review needed; jwt.decode without iss/aud -> needs_investigation
    if details["has_audience"] and details["has_issuer"]:
        return False, None
    if "jwt.verify" in call_text and not details["ignore_exp"]:
        return False, None
    return True, "needs_investigation"


def _check_pbkdf2_iterations(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Parse PBKDF2 call signatures accurately across Python, Node.js, .NET, and Java (C-4)."""
    call_text = _extract_balanced_call_from_context(line, lines, idx, match.start())
    if call_text is None:
        return False, None  # Defer unclosed multi-line call to multiline-statement pass
    open_p = call_text.find("(")
    close_p = call_text.rfind(")")
    args = _split_call_args(call_text[open_p + 1 : close_p])
    if not args:
        return False, None

    # 1. Explicit keyword argument `iterations=...` (integer or constant identifier)
    iters_val: int | None = None
    raw_iter_expr: str | None = None
    for a in args:
        kw_m = re.match(r"^\s*iterations\s*=\s*([A-Za-z0-9_]+)\s*$", a, re.IGNORECASE)
        if kw_m:
            raw_iter_expr = kw_m.group(1)
            break

    # 2. Positional parameter per API signature (plus Python cryptography PBKDF2HMAC & Go pbkdf2.Key)
    if iters_val is None and raw_iter_expr is None:
        lower_call = call_text[:open_p].lower()
        pos_idx: int | None = None
        if "pbkdf2_hmac" in lower_call or "derive_key" in lower_call:
            pos_idx = 3  # hashlib.pbkdf2_hmac(hash_name, password, salt, iterations[, dklen])
        elif "pbkdf2hmac" in lower_call:
            pos_idx = 3  # PBKDF2HMAC(algorithm, length, salt, iterations) positional fallback
        elif "pbkdf2.key" in lower_call or "pbkdf2sync" in lower_call or lower_call.endswith(".pbkdf2"):
            pos_idx = 2  # crypto.pbkdf2Sync(pwd, salt, iters, ...) / Go pbkdf2.Key(pwd, salt, iters, keyLen, h)
        elif "rfc2898derivebytes" in lower_call or "pbekeyspec" in lower_call:
            if len(args) == 2:
                return True, None  # Legacy 2-arg Rfc2898DeriveBytes defaults to 1000 iterations
            pos_idx = 2  # Rfc2898DeriveBytes(password, salt, iterations[, ...]) / PBEKeySpec(pwd, salt, iters, len)
        elif "pbkdf2withhmac" in lower_call:
            for candidate in args:
                if re.fullmatch(r"\d+", candidate.strip()):
                    iters_val = int(candidate.strip())
                    break

        if pos_idx is not None and pos_idx < len(args):
            cand = args[pos_idx].strip()
            if "=" in cand:
                cand = cand.split("=", 1)[1].strip()
            raw_iter_expr = cand

    if iters_val is None and raw_iter_expr is not None:
        if re.fullmatch(r"\d+", raw_iter_expr):
            iters_val = int(raw_iter_expr)
        elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", raw_iter_expr):
            c_pat = re.compile(
                rf"^\s*(?:const\s+|let\s+|var\s+|final\s+int\s+|static\s+final\s+int\s+)?{re.escape(raw_iter_expr)}\s*(?::\s*[A-Za-z0-9_]+\s*)?=\s*(\d+)\b"
            )
            for prev_ln in reversed(lines[: idx + 1]):
                cm = c_pat.match(prev_ln)
                if cm:
                    iters_val = int(cm.group(1))
                    break

    if iters_val is None:
        return False, None
    return (iters_val < 100000), None


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    from collections import Counter
    import math
    counts = Counter(text)
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


_KNOWN_CRED_NAME_RE = re.compile(
    r"(?i)^(?:DB_PASSWORD|DB_PASS|DATABASE_PASSWORD|DATABASE_PASS|JWT_SECRET|JWT_KEY|SECRET_KEY|API_KEY|APIKEY|"
    r"ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|BEARER_TOKEN|CLIENT_SECRET|PRIVATE_KEY|AWS_SECRET_ACCESS_KEY|"
    r"AWS_ACCESS_KEY_ID|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|SESSION_SECRET|COOKIE_SECRET|SYNTHETIC_AES_KEY|SYNTHETIC_SECRET|"
    r"password|passwd|passphrase|secret|token|"
    r"[A-Za-z][A-Za-z0-9]*(?:Password|Passwd|Secret|ApiKey|SecretKey|JwtSecret|SigningKey|"
    r"AccessToken|RefreshToken|AuthToken|ClientSecret|PrivateKey|MasterKey|SessionSecret|Token))$"
)
_NON_SECRET_VAR_RE = re.compile(
    r"(?i)(?:^|_)(?:uuid|guid|trace_?id|request_?id|correlation_?id|span_?id|session_?id|user_?id|tenant_?id|"
    r"hash|digest|checksum|sha256|sha512|etag|version|commit|fixture_?id|sample_?id|example|nonce_?len|public_?key|"
    r"label|title|url|path|description|message|rationale|origin|rule_?id|finding_?id|benchmark_?name|id|name|file)$"
)
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)


def _check_high_entropy_unknown_secret(line: str, _lines: list[str], _idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Flag high-entropy unknown assignments conservatively as needs_investigation without noisy FPs."""
    var_name = match.group(1)
    val = match.group(3)
    if _KNOWN_CRED_NAME_RE.match(var_name) or _NON_SECRET_VAR_RE.search(var_name):
        return False, None
    keep, _ = _is_not_placeholder_secret(line, _lines, _idx, match)
    if not keep:
        return False, None
    if len(val) < 20 or " " in val or "." in val or ":" in val or _UUID_RE.fullmatch(val):
        return False, None
    # Skip plain hex checksums/digests (32/40/64/128 chars) on unknown variables
    if re.fullmatch(r"[0-9a-fA-F]{32,128}", val):
        return False, None
    # Require mixed classes (digits + upper + lower, or URL-safe base64 token characters with digits & letters)
    has_digit = any(c.isdigit() for c in val)
    has_upper = any(c.isupper() for c in val)
    has_lower = any(c.islower() for c in val)
    if not (has_digit and has_lower and (has_upper or any(c in "-_+=" for c in val))):
        return False, None
    if _shannon_entropy(val) < 3.5:
        return False, None
    return True, "needs_investigation"


def _check_short_hmac_literal(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Validate short hardcoded HMAC key literals by API argument position (Python arg0, JS/TS/Go arg1) (V4-M6)."""
    call_text = _extract_balanced_call_from_context(line, lines, idx, match.start())
    if call_text is None:
        return False, None
    open_p = call_text.find("(")
    close_p = call_text.rfind(")")
    if open_p == -1 or close_p <= open_p:
        return False, None
    args = _split_call_args(call_text[open_p + 1 : close_p])
    if not args:
        return False, None

    head = call_text[:open_p].strip().lower()
    if "createhmac" in head or head.endswith(".new") and "hmac.new" == head:
        pass
    key_expr = ""
    if "createhmac" in head or (head == "hmac.new" and len(args) >= 2 and re.search(r"\.new\b", args[0], re.IGNORECASE)):
        # Node.js crypto.createHmac(algorithm, key) or Go hmac.New(sha256.New, key)
        if len(args) < 2:
            return False, None
        key_expr = args[1].strip()
    else:
        # Python hmac.new(key, msg, digestmod) or keyword key=...
        key_expr = args[0].strip()
        for a in args:
            km = re.match(r"^\s*key\s*=\s*(.+)$", a, re.DOTALL)
            if km:
                key_expr = km.group(1).strip()
                break

    # Extract direct string/bytes literal (`'sec'`, `b'sec'`, `[]byte("sec")`, `Buffer.from('sec')`)
    lit_m = re.match(r"""^(?:b|u)?(['"`])([^'"`\r\n]*)\1$""", key_expr)
    if not lit_m:
        buf_m = re.match(r"""^(?:\[\]byte|bytes|Buffer\.from)\s*\(\s*b?(['"`])([^'"`\r\n]*)\1""", key_expr)
        val = buf_m.group(2) if buf_m else ""
    else:
        val = lit_m.group(2)

    if not val or val.startswith("[REDACTED"):
        return False, None
    return (len(val) < 16), None


def _check_weak_bcrypt_cost(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Validate bcrypt cost factor < 10 across sync, async, callback, and language-specific signatures (V4-M6)."""
    matched_text = match.group(0)
    # Ruby `cost: 4` / `BCrypt::Engine.cost = 4`, PHP `['cost' => 4]`
    kv_m = re.search(r"""(?i)(?:['"]cost['"]\s*=>|\bcost\s*[:=])\s*(\d+)\b""", matched_text)
    if kv_m:
        cost = int(kv_m.group(1))
        return (1 <= cost < 10), None

    call_text = _extract_balanced_call_from_context(line, lines, idx, match.start())
    if call_text is None:
        return False, None
    open_p = call_text.find("(")
    close_p = call_text.rfind(")")
    if open_p == -1 or close_p <= open_p:
        return False, None
    args = _split_call_args(call_text[open_p + 1 : close_p])
    if not args:
        return False, None

    head = call_text[:open_p].strip().lower()
    cost_str: str | None = None
    if "hashtostring" in head:
        # Kotlin/Java at.favre.lib.crypto.BCrypt: hashToString(cost, password)
        cost_str = args[0].strip()
    elif "gensalt" in head:
        # bcrypt.genSalt(4), bcrypt.genSalt(4, cb), bcrypt.gensalt(rounds=4), BCrypt.gensalt(4)
        for a in args:
            rm = re.match(r"^\s*rounds\s*=\s*(\d+)\s*$", a)
            if rm:
                cost_str = rm.group(1)
                break
        if cost_str is None:
            cost_str = args[0].strip()
    elif "hash" in head:
        # bcrypt.hashSync(password, 4) or bcrypt.hash(password, 4, (err, hash) => {})
        if len(args) >= 2:
            cost_str = args[1].strip()

    if cost_str and cost_str.isdigit():
        cost = int(cost_str)
        return (1 <= cost < 10), None
    return False, None


def _check_tls_verification_disabled(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Validate Java X509TrustManager implementations actually omit verification rather than flagging secure ones (C2)."""
    matched = match.group(0)
    if "X509TrustManager" not in matched:
        return True, None
    window = " ".join(lines[idx : min(len(lines), idx + 25)])
    if re.search(r"check(?:Server|Client)Trusted\s*\([^)]*\)\s*(?:throws\s+[A-Za-z0-9_.,\s]+)?\{\s*\}", window):
        return True, None
    if re.search(r"check(?:Server|Client)Trusted\s*\([^)]*\)\s*(?:throws\s+[A-Za-z0-9_.,\s]+)?\{\s*//", window):
        return True, None
    return False, None


def _check_hardcoded_enc_key_placeholder(line: str, lines: list[str], idx: int, match: re.Match[str]) -> tuple[bool, str | None]:
    """Allow resolved AST literals and real direct hardcoded encryption keys while filtering obvious test placeholders."""
    matched = match.group(0)
    if "CRYPTOGUARD_LITERAL_KEY" in matched:
        return True, None
    return _is_not_placeholder_secret(line, lines, idx, match)


def build_rule_registry() -> tuple[RuleSpec, ...]:
    """Return the complete ordered tuple of modular scanning rules."""
    return (
        # --- A. Hard-coded Secrets ---
        RuleSpec(
            rule_id="cses.secret.pem-private-key",
            title="Hard-coded PEM private key material",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Asymmetric Private Key",
            cwe_ids=("CWE-798", "CWE-321"),
            standards_references=("OWASP Secrets Management", "NIST SP 800-57"),
            why_it_matters="Embedded private keys allow anyone with repository or artifact access to impersonate services or decrypt traffic.",
            recommended_fix="Revoke and rotate the exposed keypair immediately; inject keys via KMS, HSM, or secret manager at runtime.",
            safer_example="Load key reference from KMS/Vault or runtime secret volume mount.",
            verification_method="Confirm private key block is removed from repository history and rotated in target environment.",
            pattern=re.compile(r"-----BEGIN (?:[A-Z0-9 ]*?)PRIVATE KEY(?: BLOCK)?-----"),
            scan_comments=True,
        ),
        RuleSpec(
            rule_id="cses.secret.db-connection-uri-credentials",
            title="Hard-coded database connection URI with embedded credentials",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Database Credentials",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Embedded usernames and passwords in MongoDB/PostgreSQL/MySQL/Redis URLs expose direct database access.",
            recommended_fix="Move connection strings into environment variables or secret manager and rotate the database password.",
            safer_example='DATABASE_URL = os.environ["DATABASE_URL"]',
            verification_method="Verify credentials are fetched from runtime configuration and rotated.",
            pattern=re.compile(r"(?i)\b(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|mariadb|rediss?|amqps?|mssql)://[^:/@\s'\"`]*:([^@\s'\"`]{3,})@[^\s'\"`]+"),
            scan_comments=True,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.cloud-or-api-token",
            title="Hard-coded cloud credential or service API token",
            languages=("*",),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="API / Cloud Credential",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Hard-coded cloud keys (AWS/GitHub/Slack/Google/Stripe) enable unauthorized API and infrastructure access.",
            recommended_fix="Revoke the exposed token immediately and replace with short-lived IAM/OIDC roles or secret manager injection.",
            safer_example="Use workload identity / OIDC federation instead of static keys.",
            verification_method="Confirm token revocation and zero literal tokens remaining in source.",
            pattern=re.compile(r"\b(?:(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{35})\b"),
            scan_comments=True,
        ),
        RuleSpec(
            rule_id="cses.secret.hardcoded-credential-assignment",
            title="Hard-coded password, JWT secret, API key, or auth token",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Credential / Symmetric Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Static credentials and signing secrets in source or committed config files allow token forgery and unauthorized access.",
            recommended_fix="Load secrets exclusively from a secrets manager or runtime environment variable and rotate compromised secrets.",
            safer_example='JWT_SECRET = os.environ["JWT_SECRET"]',
            verification_method="Inspect environment injection and confirm old secret values are rotated.",
            pattern=re.compile(
                r"(?i)\b(?:"
                r"DB_PASSWORD|DB_PASS|DATABASE_PASSWORD|DATABASE_PASS|JWT_SECRET|JWT_KEY|SECRET_KEY|API_KEY|APIKEY|"
                r"ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|BEARER_TOKEN|CLIENT_SECRET|PRIVATE_KEY|AWS_SECRET_ACCESS_KEY|"
                r"AWS_ACCESS_KEY_ID|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|SESSION_SECRET|COOKIE_SECRET|SYNTHETIC_AES_KEY|SYNTHETIC_SECRET|"
                r"password|passwd|passphrase|secret|token|"
                r"[A-Za-z][A-Za-z0-9_]{0,64}_(?:PASSWORD|PASSWD|PASS|PASSPHRASE|SECRET|TOKEN|API_?KEY|PRIVATE_KEY|SIGNING_KEY|MASTER_KEY)|"
                r"[A-Za-z][A-Za-z0-9]{0,48}(?:Password|Passwd|Secret|ApiKey|SecretKey|JwtSecret|SigningKey|"
                r"AccessToken|RefreshToken|AuthToken|ClientSecret|PrivateKey|MasterKey|SessionSecret|Token)"
                r")\s*(?::=|[:=]|=>)\s*b?(['\"`])([^'\"`\r\n]{4,})\1"
            ),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.hardcoded-session-secret",
            title="Hard-coded session signing secret",
            languages=("javascript", "typescript", "python", "ruby", "php", "go", "java", "kotlin"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Session Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Session Management Cheat Sheet",),
            why_it_matters="Hard-coded Express/web session secrets allow attackers with repository access to forge signed session cookies.",
            recommended_fix="Load session secret from a secure runtime secret manager with high-entropy random bytes.",
            safer_example="session({ secret: process.env.SESSION_SECRET })",
            verification_method="Confirm session middleware secret comes from runtime secrets.",
            pattern=re.compile(r"(?i)\bsession\s*\([^;\n]{0,300}?\bsecret\s*[:=]\s*(['\"`])([^'\"`\r\n]{4,})\1"),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.json-hardcoded-credential",
            title="Hard-coded password, token, API key, or secret in JSON configuration",
            languages=("json",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="JSON Config Secret",
            cwe_ids=("CWE-798", "CWE-259"),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Committed JSON configuration files containing plaintext passwords, API keys, or signing secrets expose credentials across build artifacts and source control.",
            recommended_fix="Remove literal credentials from JSON config files and inject them at runtime from a secret manager or environment variables.",
            safer_example='{"dbPassword": "${DB_PASSWORD}"}',
            verification_method="Confirm credential keys in committed JSON config reference secret injection rather than literal values.",
            pattern=re.compile(
                r'(?i)"(?:[A-Za-z0-9_.-]{1,64}[._-])?(?:db[_-]?password|db[_-]?pass|database[_-]?password|password|passwd|passphrase|secret|token|jwt[_-]?secret|jwt[_-]?key|'
                r'secret[_-]?key|api[_-]?key|apikey|access[_-]?token|refresh[_-]?token|auth[_-]?token|bearer[_-]?token|'
                r'client[_-]?secret|private[_-]?key|signing[_-]?key|encryption[_-]?key|master[_-]?key|'
                r'aws[_-]?secret[_-]?access[_-]?key|credentials?)"'
                r'\s*:\s*"([^"\r\n]{4,})"'
            ),
            scan_comments=False,
            context_validator=_is_valid_json_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.env-fallback-literal",
            title="Hard-coded fallback secret literal on environment variable lookup",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Fallback Secret Literal",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Defaulting an unset environment variable to a literal secret allows attackers to forge tokens or decrypt data whenever env configuration is omitted.",
            recommended_fix="Fail fast if the required environment secret is unset instead of supplying a hardcoded fallback.",
            safer_example="const JWT_SECRET = process.env.JWT_SECRET; if (!JWT_SECRET) throw new Error('JWT_SECRET required');",
            verification_method="Confirm application rejects startup when secret env var is absent.",
            pattern=re.compile(
                r"(?i)(?:process\.env(?:\.[A-Z0-9_]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)|\s*\[\s*['\"][A-Z0-9_]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)['\"]\s*\])|"
                r"os\.(?:getenv|environ\.get)\s*\(\s*['\"][^'\"]*?(?:PASSWORD|PASSWD|PASS|SECRET|API_?KEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_KEY)['\"]\s*,)"
                r"\s*(?:\|\||\?\?)?\s*b?(['\"`])([^'\"`\r\n]{4,})\1"
            ),
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.env-unquoted-credential",
            title="Unquoted, dotted, camelCase, YAML-list, or Docker ENV secret assignment",
            languages=("env", "yaml", "config", "dockerfile", "toml", "gradle", "terraform"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Credential / Symmetric Secret",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Plaintext credentials in configuration, .properties, Dockerfile ENV directives, Docker Compose YAML, or .env files expose secrets in source control.",
            recommended_fix="Exclude .env files via .gitignore and inject secrets via deployment secrets store or runtime secret mounts.",
            safer_example="DB_PASSWORD= # Injected by runtime secret manager",
            verification_method="Confirm file is excluded from VCS and secrets rotated.",
            pattern=re.compile(
                r"(?im)^[ \t]*(?:"
                r"ENV[ \t]+(?:[A-Za-z0-9_.-]{1,64}(?:PASSWORD|PASSWD|PASS|PASSPHRASE|SECRET|API_?KEY|APIKEY|ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|BEARER_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|ENCRYPTION_KEY|MASTER_KEY|JWT_SECRET|JWT_KEY|SESSION_SECRET|TOKEN))[ \t]+(?:['\"]([^'\"\r\n]{4,})['\"]|([^\s'\"`#<{\[][^\r\n#]*?))"
                r"|(?:-[ \t]+|export[ \t]+|ENV[ \t]+)?(?:[A-Za-z0-9_-]{1,64}\.){0,8}"
                r"(?:DB_PASSWORD|DB_PASS|DATABASE_PASSWORD|JWT_SECRET|JWT_KEY|SECRET_KEY|API_KEY|APIKEY|"
                r"ACCESS_TOKEN|REFRESH_TOKEN|AUTH_TOKEN|BEARER_TOKEN|CLIENT_SECRET|PRIVATE_KEY|SIGNING_KEY|"
                r"ENCRYPTION_KEY|MASTER_KEY|SESSION_SECRET|AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|"
                r"[A-Za-z0-9_]{1,64}_(?:PASSWORD|PASSWD|PASS|PASSPHRASE|SECRET|TOKEN|API_?KEY|PRIVATE_KEY|SIGNING_KEY|MASTER_KEY)|"
                r"[A-Za-z][A-Za-z0-9]{0,48}(?:Password|Passwd|Passphrase|Secret|ApiKey|SecretKey|JwtSecret|SigningKey|AccessToken|RefreshToken|AuthToken|ClientSecret|PrivateKey|MasterKey|SessionSecret|EncryptionKey|Token)|"
                r"password|passwd|passphrase|secret|token)"
                r"\s*[:=]\s*['\"]?([^\s'\"`#<{\[][^\r\n#]*?)['\"]?"
                r")[ \t]*$"
            ),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.secret.high-entropy-literal",
            title="High-entropy credential-like literal assigned to generic identifier (manual review)",
            languages=("python", "javascript", "typescript", "go", "java", "kotlin", "php", "ruby", "yaml", "json", "env", "toml"),
            severity="needs_investigation",
            confidence="low",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="secret",
            algorithm="High-Entropy Secret Candidate",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="High-entropy opaque string literals in source or config files may represent API keys or signing secrets even under non-standard variable names.",
            recommended_fix="Verify whether this literal is a real secret; if so, rotate it and inject via environment or secret manager.",
            safer_example='VALUE = os.environ["APP_CREDENTIAL"]',
            verification_method="Confirm whether literal is non-sensitive configuration or sensitive secret.",
            pattern=re.compile(r"""^\s*(?:const|let|var|val|export)?\s*["']?([A-Za-z_][A-Za-z0-9_.-]{1,64})["']?\s*(?::=|[:=])\s*b?(['"`])([^\s'"`\r\n]{20,})\2"""),
            scan_comments=False,
            context_validator=_check_high_entropy_unknown_secret,
        ),
        RuleSpec(
            rule_id="cses.xml.hardcoded-credential",
            title="Hard-coded password or secret in XML configuration (including CDATA)",
            languages=("xml",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="XML Config Secret",
            cwe_ids=("CWE-798",),
            standards_references=("OWASP Secrets Management",),
            why_it_matters="Plaintext passwords or secrets stored inside XML config elements or CDATA sections expose credentials across build repositories.",
            recommended_fix="Reference environment or vault placeholders (e.g., ${env:DB_PASSWORD}) instead of literal credentials.",
            safer_example="<password>${DB_PASSWORD}</password>",
            verification_method="Confirm XML elements contain injection placeholders only.",
            pattern=re.compile(
                r"(?i)<([A-Za-z0-9_.:-]*(?:password|passwd|passphrase|secret|secretKey|apiKey|api_key|accessToken|access_token|authToken|auth_token|refreshToken|refresh_token|clientSecret|privateKey|signingKey|encryptionKey|masterKey|credential)(?:[A-Za-z0-9_.:-]*))(?:\s[^>\r\n]*)?>"
                r"(?:<!\[CDATA\[([^\]\r\n]{4,})\]\]>|([^<\r\n]{4,}))</\1>"
            ),
            scan_comments=False,
            context_validator=_is_not_placeholder_secret,
        ),

        # --- B. Java & Kotlin JCA AES-ECB + Legacy Ciphers ---
        RuleSpec(
            rule_id="cses.java.aes-ecb-mode",
            title="Insecure AES ECB cipher transformation (Java/Kotlin)",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A", "OWASP Cryptographic Failures"),
            why_it_matters="ECB encrypts identical plaintext blocks into identical ciphertext blocks and lacks authentication, leaking data structure and allowing tampering.",
            recommended_fix='Specify "AES/GCM/NoPadding" with a 12-byte SecureRandom IV and 128-bit GCMParameterSpec authentication tag.',
            safer_example='Cipher.getInstance("AES/GCM/NoPadding")',
            verification_method="Confirm transformation uses AES/GCM/NoPadding and test authenticated decryption.",
            pattern=re.compile(r'(?i)Cipher\.getInstance\s*\(\s*"AES(?:/ECB/(?:PKCS5Padding|PKCS7Padding|NoPadding|[A-Za-z0-9_-]+))?"\s*\)'),
        ),
        RuleSpec(
            rule_id="cses.java.aes-ecb-string-var",
            title="AES/ECB transformation literal assigned to variable",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="Constructing an AES/ECB transformation string leads to deterministic unauthenticated encryption.",
            recommended_fix='Replace AES/ECB transformation string with "AES/GCM/NoPadding".',
            safer_example='String transformation = "AES/GCM/NoPadding";',
            verification_method="Confirm Cipher.getInstance receives AES/GCM/NoPadding.",
            pattern=re.compile(r'(?i)"AES/ECB/(?:PKCS5Padding|PKCS7Padding|NoPadding|[A-Za-z0-9_-]*)"'),
        ),
        RuleSpec(
            rule_id="cses.java.legacy-des-rc4",
            title="Obsolete symmetric cipher (DES, 3DES, or RC4) in Java/Kotlin",
            languages=("java", "kotlin"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="DES/3DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-131A Rev. 2", "RFC 7465"),
            why_it_matters="DES (56-bit), 3DES (Sweet32 64-bit block collisions), and RC4 (stream biases) are broken/disallowed.",
            recommended_fix='Replace with "AES/GCM/NoPadding" using 256-bit keys.',
            safer_example='Cipher.getInstance("AES/GCM/NoPadding")',
            verification_method="Verify legacy cipher usage is removed and tests pass with AES-GCM.",
            pattern=re.compile(r'(?i)Cipher\.getInstance\s*\(\s*"(?:DES|DESede|RC4|Blowfish)(?:/[^"]*)?"\s*\)'),
        ),

        # --- C. Python / JS / TS / Go / Rust / C / C++ / C# / PHP / Ruby / Swift / Dart Ciphers ---
        RuleSpec(
            rule_id="cses.python.ecb-mode",
            title="Insecure AES-ECB cipher mode (Python)",
            languages=("python",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB is deterministic and unauthenticated, leaking plaintext patterns across blocks.",
            recommended_fix="Migrate to cryptography.hazmat.primitives.ciphers.aead.AESGCM with unique 96-bit secrets.token_bytes(12) nonces.",
            safer_example="AESGCM(key).encrypt(secrets.token_bytes(12), plaintext, aad)",
            verification_method="Verify AESGCM encryption and tag validation via unit tests.",
            pattern=re.compile(r"(?:AES\.MODE_ECB|modes\.ECB\s*\(\s*\))"),
        ),
        RuleSpec(
            rule_id="cses.js.deprecated-or-ecb-cipher",
            title="Deprecated createCipher(), ECB mode, or legacy DES/3DES/RC4 cipher (JS/TS)",
            languages=("javascript", "typescript"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB / 3DES / RC4 / Legacy Cipher",
            cwe_ids=("CWE-327",),
            standards_references=("Node.js Crypto Security Docs", "NIST SP 800-38D", "NIST SP 800-131A"),
            why_it_matters="crypto.createCipher() derives keys weakly without salt/IV, ECB leaks plaintext patterns, and 3DES/DES/RC4 are deprecated/broken.",
            recommended_fix="Use crypto.createCipheriv('aes-256-gcm', key32, crypto.randomBytes(12)) with getAuthTag().",
            safer_example="crypto.createCipheriv('aes-256-gcm', key32, crypto.randomBytes(12))",
            verification_method="Verify AEAD encryption/decryption and auth-tag enforcement.",
            pattern=re.compile(r"(?i)(?:crypto\.createCipher\s*\(|createCipher(?:iv)?\s*\(\s*['\"](?:aes-(?:128|192|256)-ecb|des-ede3(?:-cbc|-ecb)?|des(?:x)?(?:-cbc|-ecb)?|rc4|bf-cbc)['\"])"),
        ),
        RuleSpec(
            rule_id="cses.go.legacy-cipher",
            title="Legacy DES or RC4 cipher usage (Go)",
            languages=("go",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="cipher",
            algorithm="DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-131A", "RFC 7465"),
            why_it_matters="crypto/des and crypto/rc4 provide broken classical security.",
            recommended_fix="Use crypto/aes with cipher.NewGCM or golang.org/x/crypto/chacha20poly1305.",
            safer_example="aead, err := cipher.NewGCM(block)",
            verification_method="Run go test on updated AEAD implementation.",
            pattern=re.compile(r"\b(?:des\.NewCipher|des\.NewTripleDESCipher|rc4\.NewCipher)\s*\("),
        ),
        RuleSpec(
            rule_id="cses.rust.ecb-or-des",
            title="Insecure ECB or DES cipher crate usage (Rust)",
            languages=("rust",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="ECB/DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="ECB mode and DES/3DES fail modern confidentiality and authenticity guarantees.",
            recommended_fix="Use aes_gcm::Aes256Gcm or chacha20poly1305::ChaCha20Poly1305 with OsRng.",
            safer_example="Aes256Gcm::new(&key)",
            verification_method="Run cargo test verifying AEAD round-trip and tamper rejection.",
            pattern=re.compile(r"\b(?:ecb::Encryptor|ecb::Decryptor|des::Des|des::TdesEde3)\b"),
        ),
        RuleSpec(
            rule_id="cses.c.openssl-ecb-or-des",
            title="Insecure OpenSSL ECB or legacy DES/RC4 cipher (C/C++)",
            languages=("c", "cpp"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/RC4",
            cwe_ids=("CWE-327",),
            standards_references=("OpenSSL EVP Docs", "NIST SP 800-38D"),
            why_it_matters="OpenSSL ECB/DES/3DES/RC4 lack AEAD authentication or use broken primitives.",
            recommended_fix="Use EVP_aes_256_gcm() or EVP_chacha20_poly1305() with RAND_bytes() 96-bit IVs.",
            safer_example="EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, key, iv);",
            verification_method="Verify EVP_CTRL_GCM_GET_TAG and tag check on decrypt.",
            pattern=re.compile(r"\b(?:EVP_aes_(?:128|192|256)_ecb|EVP_des_(?:ecb|cbc|ede3_cbc)|EVP_rc4)\s*\("),
        ),
        RuleSpec(
            rule_id="cses.csharp.ecb-or-des",
            title="Insecure ECB mode or legacy DES/3DES (.NET C#)",
            languages=("csharp",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/3DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="CipherMode.ECB, EncryptEcb, DES, and TripleDES fail modern AEAD confidentiality and integrity guarantees.",
            recommended_fix="Use System.Security.Cryptography.AesGcm or ChaCha20Poly1305.",
            safer_example="using var aes = new AesGcm(key, AesGcm.TagByteSizes.MaxSize);",
            verification_method="Verify AesGcm encryption/decryption tests pass.",
            pattern=re.compile(r"(?:\bCipherMode\.ECB\b|\.EncryptEcb\s*\(|\b(?:DES|TripleDES|RC2)\.Create\s*\()"),
        ),
        RuleSpec(
            rule_id="cses.php.ecb-mode",
            title="Insecure AES-ECB mode in openssl_encrypt/decrypt (PHP)",
            languages=("php",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB leaks plaintext block patterns and omits integrity protection.",
            recommended_fix="Use sodium_crypto_aead_xchacha20poly1305_ietf_encrypt() or aes-256-gcm with random_bytes(12).",
            safer_example="sodium_crypto_aead_xchacha20poly1305_ietf_encrypt($msg, $aad, $nonce, $key);",
            verification_method="Confirm AEAD round-trip and tag verification.",
            pattern=re.compile(r"(?i)openssl_(?:encrypt|decrypt)\s*\([^,\n]{1,120},\s*['\"]aes-(?:128|192|256)-ecb['\"]"),
        ),
        RuleSpec(
            rule_id="cses.ruby.ecb-cipher",
            title="Insecure AES-ECB OpenSSL::Cipher mode (Ruby)",
            languages=("ruby",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AES-ECB is deterministic and unauthenticated.",
            recommended_fix="Use OpenSSL::Cipher.new('aes-256-gcm') with random 12-byte IV and auth_tag.",
            safer_example="cipher = OpenSSL::Cipher.new('aes-256-gcm')",
            verification_method="Verify GCM auth_tag verification in unit tests.",
            pattern=re.compile(r"(?i)OpenSSL::Cipher\.new\s*\(\s*['\"]aes-(?:128|192|256)-ecb['\"]\s*\)"),
        ),
        RuleSpec(
            rule_id="cses.swift.commoncrypto-ecb-or-des",
            title="Insecure CommonCrypto ECB mode or DES/3DES (Swift)",
            languages=("swift",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES/3DES",
            cwe_ids=("CWE-327",),
            standards_references=("Apple CryptoKit Docs", "NIST SP 800-38A"),
            why_it_matters="kCCOptionECBMode and kCCAlgorithmDES/3DES expose plaintext structure or weak key sizes without authentication.",
            recommended_fix="Use Apple CryptoKit AES.GCM.seal(_:using:) or ChaChaPoly.seal(_:using:).",
            safer_example="let sealed = try AES.GCM.seal(plaintext, using: symmetricKey)",
            verification_method="Verify CryptoKit AES.GCM sealing and opening unit tests.",
            pattern=re.compile(r"\b(?:kCCOptionECBMode|kCCAlgorithmDES|kCCAlgorithm3DES|kCCAlgorithmRC4)\b"),
        ),
        RuleSpec(
            rule_id="cses.dart.ecb-mode",
            title="Insecure AES-ECB or DES mode (Dart / Flutter)",
            languages=("dart",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="AES-ECB/DES",
            cwe_ids=("CWE-327",),
            standards_references=("NIST SP 800-38A",),
            why_it_matters="AESMode.ecb, ECBBlockCipher, and DESEngine provide unauthenticated/broken encryption.",
            recommended_fix="Use AESMode.gcm (with random 12-byte IV) or PointyCastle GCMBlockCipher / cryptography AesGcm.",
            safer_example="Encrypter(AES(key, mode: AESMode.gcm))",
            verification_method="Run dart test confirming GCM authenticated decryption.",
            pattern=re.compile(r"(?i)(?:AESMode\.ecb|\bECBBlockCipher\b|BlockCipher\s*\(\s*['\"]AES/ECB['\"]\s*\)|\bDESEngine\b)"),
        ),

        # --- D. Disabled TLS Verification & Deprecated Configs ---
        RuleSpec(
            rule_id="cses.tls.verification-disabled",
            title="TLS certificate or hostname verification disabled in client code",
            languages=("python", "javascript", "typescript", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "java", "kotlin", "swift", "dart"),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="tls_client",
            algorithm="TLS X.509 Validation",
            cwe_ids=("CWE-295",),
            standards_references=("RFC 5280", "RFC 9525", "OWASP TLS Cheat Sheet"),
            why_it_matters="Disabling TLS certificate/hostname verification allows trivial active MitM interception and credential theft.",
            recommended_fix="Enable strict peer & hostname verification; pass an explicit private CA trust store for internal endpoints.",
            safer_example="Keep default TLS verification enabled and configure explicit RootCAs / CA bundle.",
            verification_method="Confirm invalid/self-signed certificates are rejected by integration tests.",
            pattern=re.compile(
                r"(?:verify\s*=\s*False|check_hostname\s*=\s*False|verify_mode\s*=\s*ssl\.CERT_NONE|"
                r"ssl\._create_unverified_context|rejectUnauthorized\s*:\s*false|"
                r"InsecureSkipVerify\s*(?::|=)\s*true|danger_accept_invalid_certs\s*\(\s*true\s*\)|"
                r"SSL_VERIFY_NONE|ServerCertificateCustomValidationCallback\s*=\s*[^;\n]{0,120}=>\s*true|"
                r"CURLOPT_SSL_VERIFYPEER\s*(?:=>|,)\s*(?:false|0)|OpenSSL::SSL::VERIFY_NONE|"
                r"badCertificateCallback\s*=\s*[^;\n]{0,120}=>\s*true|"
                r"HostnameVerifier\s*\{[^}]{0,200}return\s+true|"
                r"TrustAllStrategy|TrustSelfSignedStrategy|NoopHostnameVerifier|AllowAllHostnameVerifier|"
                r"(?:implements|new)\s+(?:javax\.net\.ssl\.)?X509TrustManager\b|"
                r"(?:process\.env\s*\[\s*['\"])?NODE_TLS_REJECT_UNAUTHORIZED(?:['\"]\s*\])?\s*[:=]\s*['\"]?0['\"]?|"
                r"URLCredential\s*\(\s*trust\s*:\s*challenge\.protectionSpace\.serverTrust)"
            ),
            context_validator=_check_tls_verification_disabled,
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-padding-or-unauth-cbc",
            title="Weak RSA PKCS#1 v1.5 padding or unauthenticated CBC cipher mode",
            languages=("python", "javascript", "typescript", "java", "kotlin", "c", "cpp", "csharp", "php", "go"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="cipher",
            algorithm="RSA-PKCS1 / Unauthenticated CBC",
            cwe_ids=("CWE-327", "CWE-780"),
            standards_references=("RFC 8017 (OAEP)", "NIST SP 800-38D"),
            why_it_matters="RSA PKCS#1 v1.5 encryption padding permits Bleichenbacher chosen-ciphertext attacks, and CBC decryption without HMAC enables padding-oracle tampering.",
            recommended_fix="Use RSA-OAEP with SHA-256 (`RSA/ECB/OAEPWithSHA-256AndMGF1Padding`) and AES-256-GCM AEAD.",
            safer_example='Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding")',
            verification_method="Confirm OAEP padding for RSA encryption and AEAD (AES-GCM / ChaCha20-Poly1305) for symmetric data.",
            pattern=re.compile(
                r"(?i)(?:"
                r'Cipher\.getInstance\s*\(\s*"RSA(?:/(?:ECB|NONE))?/PKCS1Padding"\s*\)'
                r"|\bRSA_PKCS1_PADDING\b"
                r"|\.decrypt\s*\([^;\n]{0,180}padding\.PKCS1v15\s*\(\s*\)"
                r'|\bCipher\.getInstance\s*\(\s*"AES/CBC/(?:PKCS5Padding|PKCS7Padding)"\s*\)'
                r"|\bAES\.MODE_CBC\b"
                r"|\bcreate(?:Cipher|Decipher)iv\s*\(\s*['\"]aes-(?:128|192|256)-cbc['\"]"
                r")"
            ),
            context_validator=_check_weak_padding_or_cbc,
        ),
        RuleSpec(
            rule_id="cses.common.tls-deprecated-protocol",
            title="Deprecated SSL/TLS protocol (SSLv2/SSLv3/TLS 1.0/TLS 1.1) configured",
            languages=("config", "yaml", "go", "javascript", "typescript", "terraform", "java", "kotlin", "python"),
            severity="high",
            confidence="high",
            classification="deprecation",
            verification_status="verified",
            category="tls_client",
            algorithm="TLS 1.0/1.1",
            cwe_ids=("CWE-326",),
            standards_references=("IETF RFC 8996", "IETF RFC 9325"),
            why_it_matters="SSLv3 and TLS 1.0/1.1 are deprecated (RFC 8996) and vulnerable to padding/downgrade attacks.",
            recommended_fix="Enforce TLS 1.2 (AEAD + ECDHE) and TLS 1.3 minimum.",
            safer_example="minVersion: 'TLSv1.2'  // or ssl_protocols TLSv1.2 TLSv1.3;",
            verification_method="Verify live endpoint rejects TLS 1.0/1.1 via authorized TLS probe.",
            pattern=re.compile(
                r"(?i)(?:(?:ssl_protocols|min_tls_version|minVersion|TLSVersion|SSLProtocol)\s*[:=]?\s*[^\r\n;#]{0,300}?(?<![-!])\b(?:SSLv2|SSLv3|TLSv1\.0|TLSv1\.1|TLS1_0|TLS1_1|TLSv1(?![.][23_]))\b|secureProtocol\s*:\s*['\"](?:SSLv[23]|TLSv1(?:_1)?)[A-Za-z_]*['\"]|tls\.VersionTLS1[01]\b|SSLContext\.getInstance\s*\(\s*['\"](?:SSLv[23]|TLSv1(?:\.[01])?)['\"]\s*\)|ssl\.PROTOCOL_(?:SSLv2|SSLv3|TLSv1_1|TLSv1)\b)"
            ),
        ),
        RuleSpec(
            rule_id="cses.ssh.weak-kex-or-cipher",
            title="Weak SSH key exchange, cipher, or MAC algorithm configured",
            languages=("config", "yaml"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="SSH KEX / Cipher",
            cwe_ids=("CWE-327", "CWE-326"),
            standards_references=("IETF RFC 9142", "Mozilla OpenSSH Guidelines"),
            why_it_matters="Legacy SHA-1 SSH key exchange (diffie-hellman-group1-sha1, diffie-hellman-group14-sha1), CBC/3DES ciphers, and SHA-1 MACs weaken SSH transport security.",
            recommended_fix="Use curve25519-sha256, sntrup761x25519-sha512, chacha20-poly1305@openssh.com, and aes256-gcm@openssh.com.",
            safer_example="KexAlgorithms sntrup761x25519-sha512@openssh.com,curve25519-sha256,diffie-hellman-group-exchange-sha256",
            verification_method="Inspect sshd_config / ssh -Q kex and verify negotiated algorithms.",
            pattern=re.compile(
                r"(?im)^[ \t]*(?:KexAlgorithms|Ciphers|MACs)\s+[^\r\n#]{0,300}?(?<![!-])\b(?:diffie-hellman-group1-sha1|diffie-hellman-group14-sha1|diffie-hellman-group-exchange-sha1|3des-cbc|arcfour(?:128|256)?|aes128-cbc|aes256-cbc|hmac-md5|hmac-sha1)\b"
            ),
        ),
        RuleSpec(
            rule_id="cses.terraform.unencrypted-or-weak-tls",
            title="Disabled encryption or weak TLS setting in Terraform configuration",
            languages=("terraform",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="Cloud Storage / Transit Encryption",
            cwe_ids=("CWE-311", "CWE-326"),
            standards_references=("NIST SP 800-111", "CIS Benchmarks"),
            why_it_matters="Disabling storage encryption or TLS enforcement in Terraform provisions unencrypted resources.",
            recommended_fix="Set encrypted = true / storage_encrypted = true and enforce TLS 1.2+.",
            safer_example='storage_encrypted = true\nmin_tls_version = "TLS1_2"',
            verification_method="Verify Terraform plan sets encryption and TLS 1.2+ flags to true.",
            pattern=re.compile(r"(?i)\b(?:storage_encrypted|encrypted|ssl_enforcement_enabled|https_only)\s*=\s*false\b"),
        ),
        RuleSpec(
            rule_id="cses.common.tls-weak-cipher-string",
            title="Weak TLS cipher suite (RC4/3DES/EXPORT/NULL) configured",
            languages=("config", "yaml"),
            severity="high",
            confidence="medium",
            classification="misconfiguration",
            verification_status="verified",
            category="tls_client",
            algorithm="Legacy TLS Cipher",
            cwe_ids=("CWE-327",),
            standards_references=("IETF RFC 9325", "NIST SP 800-52 Rev. 2"),
            why_it_matters="RC4, 3DES, EXPORT, and NULL ciphers degrade transport confidentiality.",
            recommended_fix="Restrict cipher string exclusively to ECDHE AEAD suites.",
            safer_example="ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;",
            verification_method="Verify server rejects weak suites via authorized TLS probe.",
            pattern=re.compile(r"(?i)(?:ssl_ciphers|SSLCipherSuite|cipher_suites|ciphers)\s*[:=]?\s*[^\r\n;#]{0,300}?(?<![!-])\b(?:RC4|3DES|DES-CBC3|EXPORT|NULL)\b"),
        ),

        # --- E. JWT Security Mistakes ---
        RuleSpec(
            rule_id="cses.jwt.alg-none-or-disabled-verify",
            title="JWT accepts 'alg: none', algorithm confusion, or disables signature verification",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "csharp", "php", "ruby", "swift", "dart"),
            severity="critical",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="jwt",
            algorithm="JWT",
            cwe_ids=("CWE-347",),
            standards_references=("RFC 8725 (JWT Best Current Practices)",),
            why_it_matters="Accepting alg=none, algorithm confusion (HS256 with public key), unsigned parseClaimsJwt(), or verify_signature=False allows attackers to forge arbitrary JWT claims without knowing any private signing key.",
            recommended_fix="Require explicit asymmetric/HMAC algorithm allowlists (e.g. RS256, ES256, EdDSA, HS256), never mix asymmetric+symmetric algorithms, and enforce signature verification.",
            safer_example='jwt.decode(token, key, algorithms=["RS256"], audience="api", issuer="auth")',
            verification_method="Unit-test forged unsigned, alg=none, and HS256-on-public-key tokens and confirm rejection.",
            pattern=re.compile(
                r"(?i)(?:verify_signature['\"]?\s*[:=]\s*False|verify\s*=\s*False\b.{0,120}?jwt|"
                r"algorithms\s*[:=]\s*\[[^\]\n]{0,160}['\"]none['\"][^\]\n]{0,160}\]|"
                r"Algorithm\.none\s*\(\s*\)|\.parseClaimsJwt\s*\(|(?-i:JWT\.decode\s*\()|"
                r"['\"]alg['\"]\s*:\s*['\"]none['\"]|ignoreSignature\s*:\s*true|\bjwt\.(?:decode|verify)\s*\()"
            ),
            context_validator=_validate_jwt_critical,
        ),
        RuleSpec(
            rule_id="cses.jwt.weak-hmac-secret-literal",
            title="JWT signed/verified with short or weak literal HMAC secret",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "dart", "swift"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="jwt",
            algorithm="HMAC-JWT",
            cwe_ids=("CWE-798", "CWE-326"),
            standards_references=("RFC 7518 §3.2", "RFC 8725"),
            why_it_matters="Short literal HMAC JWT secrets can be brute-forced offline and expose forging capability in source code.",
            recommended_fix="Use an asymmetric algorithm (ES256/EdDSA) or a >= 256-bit CSPRNG secret injected at runtime.",
            safer_example="jwt.encode(claims, os.environ['JWT_SIGNING_KEY'], algorithm='HS256')",
            verification_method="Verify key length >= 32 bytes and secret is loaded from secret store.",
            pattern=re.compile(r"(?i)jwt\.(?:encode|sign)\s*\(\s*(?:\{[^{}\n]{0,300}\}|[^,\n]{1,200})\s*,\s*['\"]([^'\"]{1,64})['\"]"),
            context_validator=_is_not_placeholder_secret,
        ),
        RuleSpec(
            rule_id="cses.jwt.missing-claims-validation-review",
            title="JWT decode/verify missing algorithm allowlist or exp/iss/aud options",
            languages=("python", "javascript", "typescript"),
            severity="needs_investigation",
            confidence="medium",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="jwt",
            algorithm="JWT",
            cwe_ids=("CWE-613", "CWE-287", "CWE-347"),
            standards_references=("RFC 8725 §3.11",),
            why_it_matters="JWT verification without an explicit algorithms allowlist or issuer/audience/expiration enforcement risks algorithm confusion or cross-service token replay.",
            recommended_fix="Pass explicit algorithms=[...] allowlist and enforce exp, aud, and iss claims where applicable.",
            safer_example='jwt.decode(tok, key, algorithms=["RS256"], audience="api", issuer="auth")',
            verification_method="Inspect caller context and test wrong-alg/expired/wrong-audience token rejection.",
            pattern=re.compile(r"\bjwt\.(?:decode|verify)\s*\("),
            context_validator=_is_unverified_jwt_decode_or_weak,
        ),

        # --- F. Fixed Initialization Vectors (IVs) & Nonces ---
        RuleSpec(
            rule_id="cses.crypto.fixed-iv-or-nonce",
            title="Hard-coded or fixed initialization vector (IV) / nonce",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "csharp", "php", "ruby", "swift", "dart"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="iv_nonce",
            algorithm="IV / Nonce",
            cwe_ids=("CWE-329", "CWE-323"),
            standards_references=("NIST SP 800-38A", "NIST SP 800-38D §8"),
            why_it_matters="Fixed or zero IVs break IND-CPA security in CBC and catastrophically break confidentiality and GHASH authentication in AES-GCM.",
            recommended_fix="Generate a fresh unpredictable CSPRNG IV/nonce for every encryption call (12 bytes for GCM, 16 bytes for CBC).",
            safer_example="nonce = secrets.token_bytes(12)  # Python; SecureRandom / IV.fromSecureRandom(12) in Dart",
            verification_method="Verify two encryptions of identical plaintext produce distinct nonces/ciphertexts.",
            pattern=re.compile(
                r"(?i)(?:"
                r"IvParameterSpec\s*\(\s*(?:['\"][^'\"]{1,120}['\"]\.getBytes|new\s+byte\s*\[[^\]]{0,20}\]|byteArrayOf\s*\()"
                r"|GCMParameterSpec\s*\(\s*\d+\s*,\s*(?:['\"][^'\"]{1,120}['\"]\.getBytes|new\s+byte\s*\[[^\]]{0,20}\]|byteArrayOf\s*\()"
                r"|AESGCM\s*\([^)]{1,120}\)\.encrypt\s*\(\s*(?:b?['\"][^'\"]{4,120}['\"]|(?:bytes|bytearray)\s*\(\s*(?:12|16)\s*\)|bytes\s*\(\s*\[\s*0\s*\]\s*\*\s*(?:12|16)\s*\)|b?['\"]\\x00['\"]\s*\*\s*(?:12|16))"
                r"|AES\.new\s*\([^,\n]{1,120},\s*AES\.MODE_(?:CBC|GCM|CTR)\s*,\s*(?:iv|nonce)?\s*=?\s*(?:b?['\"][^'\"]{4,120}['\"]|(?:bytes|bytearray)\s*\(\s*(?:12|16)\s*\)|b?['\"]\\x00['\"]\s*\*\s*(?:12|16))"
                r"|createCipheriv\s*\(\s*['\"][^'\"]{1,64}['\"]\s*,\s*[^,\n]{1,120}\s*,\s*(?:['\"][^'\"]{4,120}['\"]|Buffer\.from\s*\(\s*['\"][^'\"]{4,120}['\"]|new\s+Uint8Array\s*\(\s*(?:12|16)\s*\))"
                r"|IV\.from(?:Utf8|Base64|Base16)\s*\(\s*['\"][^'\"]{1,120}['\"]\s*\)"
                r"|IV\.fromLength\s*\(\s*\d+\s*\)"
                r"|IV\.fromAllZerosOfLength\s*\("
                r"|Buffer\.alloc\s*\(\s*(?:12|16)\s*(?:,\s*0\s*)?\)"
                r"|(?:iv|nonce|static_iv|fixed_iv)\s*(?::?=)\s*(?:Buffer\.alloc\s*\(\s*(?:12|16)\s*(?:,\s*0\s*)?\)|new\s+Uint8Array\s*\(\s*(?:12|16)\s*\)|(?:bytes|bytearray)\s*\(\s*(?:12|16)\s*\)|bytes\s*\(\s*\[\s*0\s*\]\s*\*\s*(?:12|16)\s*\)|b?['\"]\\x00['\"]\s*\*\s*(?:12|16)|make\s*\(\s*\[\]byte\s*,\s*(?:12|16)\s*\)|new\s+byte\s*\[\s*(?:12|16)\s*\]|b?['\"][^'\"]{8,120}['\"])"
                r"|AES\.GCM\.Nonce\s*\(\s*data\s*:\s*Data\s*\(\s*\["
                r"|cipher\.NewCBCEncrypter\s*\([^,\n]{1,120},\s*\[\]byte\s*\(\s*['\"][^'\"]{1,120}['\"]\s*\)"
                r")"
            ),
            context_validator=_check_fixed_iv_context,
        ),

        # --- G. Short or Weak Cryptographic Keys & Weak KDF Parameters ---
        RuleSpec(
            rule_id="cses.crypto.short-rsa-key",
            title="Weak RSA key size (< 2048 bits)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "swift", "dart"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="key_strength",
            algorithm="RSA-<2048",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-131A Rev. 2", "NIST FIPS 186-5"),
            why_it_matters="RSA keys below 2048 bits (such as 512/1024-bit) can be factored with practical computational resources.",
            recommended_fix="Generate >= 2048-bit (prefer 3072-bit) RSA keys or ECDSA P-256/Ed25519 while planning FIPS 203/204 PQC migration.",
            safer_example="rsa.generate_private_key(public_exponent=65537, key_size=3072)",
            verification_method="Verify generated key modulus >= 2048 (prefer 3072) bits.",
            pattern=re.compile(
                r"(?i)(?:key_size\s*=\s*(?:512|768|1024)\b|"
                r"generate_private_key\s*\(\s*(?:65537|3|17|65535)\s*,\s*(?:512|768|1024)\b|"
                r"RSA\.generate\s*\(\s*(?:512|768|1024)\b|"
                r"rsa\.GenerateKey\s*\([^,\n]{1,120},\s*(?:512|768|1024)\b|"
                r"modulusLength\s*:\s*(?:512|768|1024)\b|"
                r"initialize\s*\(\s*(?:512|768|1024)\b|"
                r"RSA\.Create\s*\(\s*(?:512|768|1024)\b|"
                r"new\s+RSACryptoServiceProvider\s*\(\s*(?:512|768|1024)\b|"
                r"RSA_generate_key(?:_ex)?\s*\([^;\n]{0,80}\b(?:512|768|1024)\b|"
                r"RSAKeyGeneratorParameters\s*\([^,\n]{1,120},\s*[^,\n]{1,120},\s*(?:512|768|1024)\b)"
            ),
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-ecc-curve",
            title="Weak elliptic curve (< 224 bits)",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="key_strength",
            algorithm="Weak ECC",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-131A Rev. 2",),
            why_it_matters="Elliptic curves below 224 bits provide < 112-bit classical security and are disallowed.",
            recommended_fix="Use P-256 (secp256r1), P-384, or X25519/Ed25519.",
            safer_example="ec.generate_private_key(ec.SECP256R1())",
            verification_method="Inspect generated curve OID/name.",
            pattern=re.compile(r"(?i)\b(?:SECP192R1|prime192v1|SECP160R1|secp128r1|P192|P-192)\b"),
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-pbkdf2-iterations",
            title="Low PBKDF2 iteration count (< 100,000)",
            languages=("*",),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="PBKDF2",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet", "NIST SP 800-132"),
            why_it_matters="Low PBKDF2 iteration counts permit rapid offline GPU brute-force attacks against user passwords.",
            recommended_fix="Use Argon2id (RFC 9106) or increase PBKDF2-HMAC-SHA256 iterations to >= 600,000.",
            safer_example="hashlib.pbkdf2_hmac('sha256', pwd, salt, 600000)",
            verification_method="Verify iteration parameter >= 600,000 or Argon2id hash output.",
            pattern=re.compile(r"(?i)(?:hashlib\.pbkdf2_hmac|PBKDF2HMAC|crypto\.pbkdf2(?:Sync)?|pbkdf2\.Key|Rfc2898DeriveBytes|new\s+PBEKeySpec|PBKDF2WithHmac)[A-Za-z0-9_]*\s*\("),
            context_validator=_check_pbkdf2_iterations,
        ),
        RuleSpec(
            rule_id="cses.crypto.weak-bcrypt-cost",
            title="Insufficient bcrypt work factor (< 10 rounds)",
            languages=("javascript", "typescript", "python", "java", "kotlin", "php", "ruby"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="bcrypt",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet",),
            why_it_matters="Bcrypt work factors below 10 (such as 4) greatly lower offline password-cracking cost.",
            recommended_fix="Use Argon2id or increase bcrypt cost factor to >= 10 (12 recommended where latency permits).",
            safer_example="bcrypt.hashSync(password, 12)",
            verification_method="Verify bcrypt cost parameter is >= 10.",
            pattern=re.compile(
                r"(?i)(?:\b(?:bcrypt(?:js)?|BCrypt)\.(?:hashSync|hash|genSaltSync|genSalt|gensalt)\s*\(|"
                r"\bhashToString\s*\(|"
                r"\bpassword_hash\s*\([^;\n]*PASSWORD_BCRYPT[^;\n]*['\"]cost['\"]\s*=>\s*\d+|"
                r"\bBCrypt::Password\.create\s*\([^;\n]*\bcost\s*:\s*\d+|"
                r"\bBCrypt::Engine\.cost\s*=\s*\d+)"
            ),
            context_validator=_check_weak_bcrypt_cost,
        ),
        RuleSpec(
            rule_id="cses.crypto.hardcoded-encryption-key",
            title="Hard-coded symmetric encryption key in cryptographic API",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "swift", "dart"),
            severity="high",
            confidence="high",
            classification="verified_vulnerability",
            verification_status="verified",
            category="secret",
            algorithm="Hardcoded Symmetric Key",
            cwe_ids=("CWE-798", "CWE-321"),
            standards_references=("NIST SP 800-57", "OWASP Cryptographic Storage Cheat Sheet"),
            why_it_matters="Embedding static encryption keys in source code or passing hardcoded key variables compromises all encrypted data for anyone who reads the code or binary.",
            recommended_fix="Load symmetric keys exclusively from a KMS, HSM, or runtime secrets manager and enforce automated key rotation.",
            safer_example="key = os.environ['DATA_ENCRYPTION_KEY']; AESGCM(base64.b64decode(key))",
            verification_method="Verify encryption APIs receive runtime-injected or KMS-derived keys rather than literals.",
            pattern=re.compile(
                r"(?i)(?:"
                r"\b(?:AES|DES|DES3|Blowfish|ARC4)\.new\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|b?(['\"`])[^'\"`\r\n]{4,}\1|bytes\.fromhex\s*\(\s*['\"][0-9a-fA-F]{8,}['\"]\s*\)|bytes\s*\(\s*\[[^\]]{4,}\]\s*\))"
                r"|\b(?:AESGCM|ChaCha20Poly1305|Fernet|algorithms\.(?:AES|TripleDES|Blowfish|CAST5))\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|b?(['\"`])[^'\"`\r\n]{4,}\2|bytes\.fromhex\s*\(\s*['\"][0-9a-fA-F]{8,}['\"]\s*\)|bytes\s*\(\s*\[[^\]]{4,}\]\s*\))"
                r"|\bcreate(?:Cipher|Decipher)iv\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|[^,\r\n]{1,80},\s*(?:['\"`][^'\"`\r\n]{4,}['\"`]|Buffer\.from\s*\(\s*(?:['\"`][^'\"`\r\n]{4,}['\"`]|\[[^\]]{8,}\])(?:\s*,\s*['\"][^'\"]{1,16}['\"])?\s*\)))"
                r"|\bSecretKeySpec\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|['\"][^'\"\r\n]{4,}['\"]\.getBytes(?:\([^)]*\))?|new\s+byte\s*\[\s*\]\s*\{[^}]{8,}\})"
                r"|\b(?:aes|des)\.New(?:Cipher|TripleDESCipher)\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|\[\]byte\s*(?:\(\s*['\"`][^'\"`\r\n]{4,}['\"`]\s*\)|\{[^}]{8,}\}))"
                r"|\b(?:new_from_slice|new_varkey)\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|b?['\"][^'\"\r\n]{4,}['\"]|\[\s*(?:0x[0-9a-fA-F]+|\d+)(?:\s*,\s*(?:0x[0-9a-fA-F]+|\d+)){7,}\s*\])"
                r"|\bopenssl_(?:encrypt|decrypt)\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|[^,\r\n]{1,80},\s*[^,\r\n]{1,80},\s*['\"][^'\"\r\n]{4,}['\"])"
                r"|\bAES_set_(?:encrypt|decrypt)_key\s*\(\s*(?:CRYPTOGUARD_LITERAL_KEY|(?:\(const\s+unsigned\s+char\s*\*\)\s*)?['\"][^'\"\r\n]{4,}['\"])"
                r"|\.Key\s*=\s*(?:CRYPTOGUARD_LITERAL_KEY|Encoding\.[A-Za-z0-9]+\.GetBytes\s*\(\s*['\"][^'\"\r\n]{4,}['\"]\s*\)|Convert\.FromBase64String\s*\(\s*['\"][^'\"\r\n]{8,}['\"]\s*\)|new\s+byte\s*\[\s*\]\s*\{[^}]{8,}\})"
                r")"
            ),
            scan_comments=False,
            context_validator=_check_hardcoded_enc_key_placeholder,
        ),
        RuleSpec(
            rule_id="cses.crypto.short-literal-hmac-key",
            title="Short literal HMAC key (< 16 bytes)",
            languages=("python", "javascript", "typescript", "go"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="key_strength",
            algorithm="HMAC",
            cwe_ids=("CWE-326",),
            standards_references=("NIST SP 800-107",),
            why_it_matters="Short hardcoded HMAC keys weaken tag security and expose signing keys in source code.",
            recommended_fix="Inject a >= 32-byte CSPRNG key from a secrets manager.",
            safer_example="hmac.new(os.environ['HMAC_KEY'].encode(), msg, hashlib.sha256)",
            verification_method="Confirm HMAC key length >= 32 bytes loaded from runtime secrets.",
            pattern=re.compile(r"(?i)(?:\bhmac\.new|\bcrypto\.createHmac|\bcreateHmac)\s*\("),
            context_validator=_check_short_hmac_literal,
        ),

        # --- H. Context-Aware Legacy Hashing & Insecure PRNGs ---
        RuleSpec(
            rule_id="cses.hash.legacy-md5-sha1",
            title="Legacy MD5 or SHA-1 hash call (context-evaluated)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "rust", "c", "cpp", "csharp", "php", "ruby", "swift", "dart"),
            severity="medium",
            confidence="medium",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="hash",
            algorithm="MD5/SHA-1",
            cwe_ids=("CWE-328",),
            standards_references=("NIST SP 800-131A Rev. 2", "RFC 6151"),
            why_it_matters="MD5 and SHA-1 are collision-broken and unsafe for passwords, digital signatures, and security integrity checks.",
            recommended_fix="Use SHA-256/SHA-384 for integrity, HMAC-SHA256 for MACs, or Argon2id for passwords.",
            safer_example="hashlib.sha256(data).hexdigest()",
            verification_method="Verify whether the digest guards a security boundary or benign cache key.",
            pattern=re.compile(
                r"(?i)(?:hashlib\.(?:md5|sha1)\s*\(|hashlib\.new\s*\(\s*['\"](?:md5|sha-?1)['\"]\s*[,)]|crypto\.createHash\s*\(\s*['\"](?:md5|sha1)['\"]\s*\)|"
                r"MessageDigest\.getInstance\s*\(\s*['\"](?:MD5|SHA-?1)['\"]\s*\)|"
                r"\b(?:md5|sha1)\.(?:Sum|New)\s*\(|\b(?:Md5|Sha1)::new\s*\(|EVP_(?:md5|sha1)\s*\(|"
                r"\b(?:MD5|SHA1)\.Create\s*\(|\b(?:md5|sha1)\s*\(|Digest::(?:MD5|SHA1)|"
                r"Insecure\.(?:MD5|SHA1)|(?:md5|sha1)\.convert\s*\()"
            ),
            context_validator=_not_benign_non_security_context,
        ),
        RuleSpec(
            rule_id="cses.hash.fast-hash-for-password",
            title="Fast cryptographic hash (SHA-256) used on password input",
            languages=("python", "javascript", "typescript", "java", "go", "php", "ruby"),
            severity="high",
            confidence="high",
            classification="misconfiguration",
            verification_status="verified",
            category="hash",
            algorithm="SHA-256 (Password Storage)",
            cwe_ids=("CWE-916",),
            standards_references=("OWASP Password Storage Cheat Sheet", "IETF RFC 9106"),
            why_it_matters="Unsalted/fast SHA-256 digests allow billions of offline password guesses per second on GPUs; use a memory-hard password KDF.",
            recommended_fix="Use Argon2id (argon2-cffi / argon2) or scrypt/bcrypt with cost >= 10.",
            safer_example="PasswordHasher().hash(password)",
            verification_method="Confirm stored password hashes use Argon2id/scrypt/bcrypt.",
            pattern=re.compile(
                r"(?i)(?:hashlib\.sha256\s*\([^)\n]*?(?:password|passwd|pwd)|"
                r"crypto\.createHash\s*\(\s*['\"]sha256['\"]\s*\)\.update\s*\([^)\n]*?(?:password|passwd|pwd))"
            ),
        ),
        RuleSpec(
            rule_id="cses.prng.non-crypto-random",
            title="Non-cryptographic PRNG call (context-evaluated)",
            languages=("python", "javascript", "typescript", "java", "kotlin", "go", "c", "cpp", "csharp", "php", "ruby"),
            severity="needs_investigation",
            confidence="low",
            classification="suspected_pattern",
            verification_status="needs_investigation",
            category="prng",
            algorithm="Non-Crypto PRNG",
            cwe_ids=("CWE-338",),
            standards_references=("NIST SP 800-90A",),
            why_it_matters="Predictable PRNGs (random, Math.random, java.util.Random, math/rand, rand()) must not generate keys, tokens, IVs, or salts.",
            recommended_fix="Use OS CSPRNG APIs (secrets, crypto.randomBytes, SecureRandom, crypto/rand, OsRng, RAND_bytes, Random.secure).",
            safer_example="secrets.token_bytes(32)",
            verification_method="Verify PRNG is not used for security-sensitive values.",
            pattern=re.compile(
                r"(?:\brandom\.(?:randint|choice|randbytes|getrandbits|random|randrange)\s*\(|Math\.random\s*\(|"
                r"new\s+(?:java\.util\.)?Random\s*\(|\brand\.(?:Int|Intn|Int63|Float64|Read)\s*\(|"
                r"\b(?:std::)?rand\s*\(\s*\)|\bnew\s+Random\s*\(\s*\)|\bmt_rand\s*\(\s*\)|Random\.rand)"
            ),
            context_validator=_not_benign_non_security_context,
        ),
    )
