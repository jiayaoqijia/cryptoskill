#!/usr/bin/env python3
"""Deny-by-default central evidence protection layer for CryptoGuard (C1).

Masks string literals, byte literals/arrays, multiline strings, heredocs,
template literals, comments, configuration values, long hex/base64 tokens,
and multi-@ URI passwords across all source-code snippets, inventory items,
external scanner findings, CBOMs, and reports, preserving ONLY explicitly
allowlisted structural cryptography identifiers and safe env references.
"""

from __future__ import annotations

import re
from typing import Any


REDACTED = "[REDACTED]"
REDACTED_BYTES = "[REDACTED_BYTES]"
REDACTED_HEX = "[REDACTED_HEX]"
REDACTED_TOKEN = "[REDACTED_TOKEN]"

# Explicit allowlist of non-secret structural tokens safe to preserve in evidence.
# Everything else is masked deny-by-default.
ALLOWED_STRUCTURAL_LITERALS: frozenset[str] = frozenset(
    {
        # Block/stream/AEAD ciphers and modes
        "aes",
        "aes-128",
        "aes-192",
        "aes-256",
        "aes-ecb",
        "aes-cbc",
        "aes-ctr",
        "aes-cfb",
        "aes-ofb",
        "aes-gcm",
        "aes-ccm",
        "aes-xts",
        "aes-128-ecb",
        "aes-192-ecb",
        "aes-256-ecb",
        "aes-128-cbc",
        "aes-192-cbc",
        "aes-256-cbc",
        "aes-128-ctr",
        "aes-192-ctr",
        "aes-256-ctr",
        "aes-128-gcm",
        "aes-192-gcm",
        "aes-256-gcm",
        "aes/ecb/pkcs5padding",
        "aes/ecb/pkcs7padding",
        "aes/ecb/nopadding",
        "aes/cbc/pkcs5padding",
        "aes/cbc/pkcs7padding",
        "aes/cbc/nopadding",
        "aes/gcm/nopadding",
        "des",
        "des-cbc",
        "des-ecb",
        "des/ecb/pkcs5padding",
        "3des",
        "desede",
        "des-ede3",
        "des-ede3-cbc",
        "rc2",
        "rc4",
        "arc4",
        "blowfish",
        "bf-cbc",
        "chacha20",
        "chacha20-poly1305",
        # Asymmetric / ECC / PQC
        "rsa",
        "rsa/ecb/pkcs1padding",
        "rsa/none/pkcs1padding",
        "rsa/ecb/oaepwithsha-256andmgf1padding",
        "rsa_pkcs1_padding",
        "rsa_pkcs1_oaep_padding",
        "dsa",
        "dh",
        "ec",
        "ecdh",
        "ecdhe",
        "ecdsa",
        "ed25519",
        "ed448",
        "x25519",
        "x448",
        "secp192r1",
        "secp224r1",
        "secp256r1",
        "secp256k1",
        "secp384r1",
        "secp521r1",
        "prime192v1",
        "prime256v1",
        "p-256",
        "p-384",
        "p-521",
        "ml-kem",
        "ml-kem-512",
        "ml-kem-768",
        "ml-kem-1024",
        "x25519mlkem768",
        "secp256r1mlkem768",
        "secp384r1mlkem1024",
        "ml-dsa",
        "ml-dsa-44",
        "ml-dsa-65",
        "ml-dsa-87",
        "slh-dsa",
        # Hashes, MACs, KDFs
        "md4",
        "md5",
        "sha1",
        "sha-1",
        "sha224",
        "sha-224",
        "sha256",
        "sha-256",
        "sha384",
        "sha-384",
        "sha512",
        "sha-512",
        "sha-512/256",
        "sha512/256",
        "sha3-224",
        "sha3-256",
        "sha3-384",
        "sha3-512",
        "hmac",
        "hmac-sha1",
        "hmac-sha256",
        "hmac-sha384",
        "hmac-sha512",
        "hmacsha256",
        "hmacsha512",
        "pbkdf2",
        "pbkdf2-hmac-sha1",
        "pbkdf2-hmac-sha256",
        "pbkdf2-hmac-sha512",
        "pbkdf2withhmacsha1",
        "pbkdf2withhmacsha256",
        "pbkdf2withhmacsha512",
        "hkdf",
        "scrypt",
        "bcrypt",
        "argon2",
        "argon2id",
        # Protocols, JWT algorithms, encodings
        "ssl",
        "sslv2",
        "sslv3",
        "tls",
        "tlsv1",
        "tlsv1.0",
        "tlsv1.1",
        "tlsv1.2",
        "tlsv1.3",
        "tls 1.0",
        "tls 1.1",
        "tls 1.2",
        "tls 1.3",
        "hs256",
        "hs384",
        "hs512",
        "rs256",
        "rs384",
        "rs512",
        "es256",
        "es384",
        "es512",
        "ps256",
        "ps384",
        "ps512",
        "eddsa",
        "none",
        "utf-8",
        "utf8",
        "utf-16",
        "ascii",
        "latin-1",
        "hex",
        "base64",
        "pkcs5padding",
        "pkcs7padding",
        "pkcs1padding",
        "nopadding",
        "true",
        "false",
        "null",
    }
)

_SAFE_VAR_REF_RE = re.compile(
    r"^(?:\[REDACTED[^\]]*\]|\$\{[A-Za-z_][A-Za-z0-9_]*\}|process\.env\.[A-Za-z0-9_]+|"
    r"os\.(?:environ|getenv)\b.*|ENV\[[^\]]+\])$",
    re.IGNORECASE,
)

# Multi-@ safe URI credential matcher: linear over authority without crossing `/`, quotes, or brackets.
_MULTI_AT_URI_RE = re.compile(
    r"(?i)\b([a-z][a-z0-9+.-]{1,20}://)([^:/@\s'\"`/;)\]><]*:)([^\s'\"`/;)\]><]{1,})(@[A-Za-z0-9._~:\[\]-]+[^\s'\"`,;)\]><]*)"
)

_PEM_BLOCK_RE = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]{0,48}?)PRIVATE KEY(?: BLOCK)?-----[\s\S]{0,65536}?"
    r"(?:-----END (?:[A-Z0-9 ]{0,48}?)PRIVATE KEY(?: BLOCK)?-----|\Z)"
)
_B64_PEM_RE = re.compile(r"\bLS0tLS1CRUdJTi[A-Za-z0-9+/=]{16,}")

# Byte arrays / slices / hex byte lists across Python, Go, Java, C/C++, C#, JS, Rust
_BYTE_ARRAY_INIT_RE = re.compile(
    r"(?i)(?:new\s+byte\s*(?:\[\d*\])?\s*\{[^}\r\n]{1,400}\}|"
    r"\[\]\s*byte\s*\{[^}\r\n]{1,400}\}|"
    r"(?:bytearray|bytes|Buffer\.from)\s*\(\s*\[[^\]\r\n]{1,400}\]\s*\)|"
    r"(?:vec!)\s*\[(?:\s*0x[0-9a-f]{1,2}\s*,){3,}\s*0x[0-9a-f]{1,2}\s*\]|"
    r"\{(?:\s*(?:0x[0-9a-f]{1,2}|\(byte\)\s*0x[0-9a-f]{1,2}|\d{1,3})\s*,){3,}\s*(?:0x[0-9a-f]{1,2}|\(byte\)\s*0x[0-9a-f]{1,2}|\d{1,3})\s*\})"
)

# Long hex / hex escape sequences / 0x literals
_LONG_HEX_RE = re.compile(r"(?:\b0x[0-9a-fA-F]{8,}\b|(?:\\x[0-9a-fA-F]{2}){4,}|\b[0-9a-fA-F]{16,}\b)")

# High-confidence token prefixes & base64-like tokens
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
    r"|eyJ[A-Za-z0-9_-]{6,}\.eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}"
    r")\b"
)
_BASE64_CRED_RE = re.compile(r"(?<![A-Za-z0-9_+/=-])(?:[A-Za-z0-9+/]{20,}={1,2}|[A-Za-z0-9_-]{24,})(?![A-Za-z0-9_+/=-])")

# Heredoc blocks in shell/PHP/Ruby scripts: <<EOF ... EOF
_HEREDOC_RE = re.compile(r"(<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?[ \t]*\n)([\s\S]*?)(\n[ \t]*\2\b)")

# Multiline triple-quoted strings (Python / Kotlin / Dart / Groovy)
_TRIPLE_QUOTE_RE = re.compile(r"""(?i)(?<![A-Za-z0-9_])([bfru]{0,2})('''|\"\"\")([\s\S]*?)(?:\2|\Z)""")

# XML comments (including unclosed fail-closed) and CDATA sections
_XML_COMMENT_RE = re.compile(r"<!--([\s\S]*?)(?:-->|\Z)")
_XML_CDATA_RE = re.compile(r"<!\[CDATA\[([\s\S]*?)(?:\]\]>|\Z)")

# Config-style key=val or key: val in .env / YAML / TOML / INI snippets (unquoted right-hand values, linear non-backtracking)
_CONFIG_UNQUOTED_KV_RE = re.compile(
    r"""(?m)^([ \t]*(?:\d+:[ \t]+)?(?:-[ \t]+|export[ \t]+|ENV[ \t]+)?[A-Za-z_][A-Za-z0-9_.-]*\s*[:=]\s*)([^\s'\"`#{\[<][^\r\n#]*?)([ \t]*(?:#.*)?)$"""
)
# Docker space-separated ENV syntax: `ENV DB_PASSWORD my-secret`
_DOCKER_SPACE_ENV_RE = re.compile(
    r"""(?m)^([ \t]*(?:\d+:[ \t]+)?ENV[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+)([^\s'\"`#=][^\r\n#]*?)([ \t]*(?:#.*)?)$"""
)
_XML_VALUE_RE = re.compile(r"(<([A-Za-z0-9_:-]+)(?:\s[^>]*)?>)([^<]+)(</\2>)")
_YAML_BLOCK_HEADER_RE = re.compile(
    r"""^([ \t]*(?:(\d+:[ \t]+))?(?:-[ \t]+)?)([A-Za-z0-9_."'-]+)\s*:\s*([|>](?:[+-]?\d*|\d*[+-]?))([ \t]*(?:#.*)?)$"""
)
_STRICT_CODE_CALL_RE = re.compile(
    r"^(?:new[ \t]+)?[A-Za-z_$][A-Za-z0-9_$.]*\s*\([^()\r\n]*\)\s*;?$"
)
_SENSITIVE_KEY_NAME_RE = re.compile(
    r"(?i)(?:pass(?:word|wd|phrase)?|pwd|secret|token|key|cred(?:ential)?|auth|private|cert|pem|dsn|salt|seed|pin)"
)


def is_allowed_structural_token(value: str) -> bool:
    """Return True ONLY for explicitly approved algorithm, mode, curve, KDF, or protocol tokens."""
    stripped = value.strip()
    if not stripped:
        return True
    low = stripped.lower()
    if low in ALLOWED_STRUCTURAL_LITERALS:
        return True
    if _SAFE_VAR_REF_RE.match(stripped):
        return True
    # Allow standardized TLS cipher suite names like TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256
    if re.match(r"^TLS_[A-Z0-9_]{8,}$", stripped):
        return True
    return False


def _mask_string_literals_fail_closed(text: str) -> str:
    """Statefully mask single-line, template, and escaped string/byte literals, failing closed on unterminated quotes."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        # Preserve optional Python/JS string prefix immediately preceding quote (`b'...'`, `r"..."`, `f'...'`, `u"..."`)
        prefix = ""
        quote_idx = i
        if ch in ("b", "B", "r", "R", "u", "U", "f", "F") and i + 1 < n:
            if text[i + 1] in ("'", '"') and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
                prefix = ch
                quote_idx = i + 1
            elif (
                i + 2 < n
                and text[i + 1] in ("r", "R", "b", "B", "f", "F")
                and text[i + 2] in ("'", '"')
                and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_"))
            ):
                prefix = text[i : i + 2]
                quote_idx = i + 2

        qch = text[quote_idx]
        if qch in ("'", '"', "`"):
            j = quote_idx + 1
            esc = False
            closed = False
            while j < n:
                cj = text[j]
                if cj == "\n" and qch != "`":
                    # Single/double-quoted string left open at EOL -> fail closed on this line
                    break
                if esc:
                    esc = False
                    j += 1
                    continue
                if cj == "\\":
                    esc = True
                    j += 1
                    continue
                if cj == qch:
                    closed = True
                    break
                j += 1

            if not closed:
                # Fail closed: hide rest of line (or rest of unterminated template literal)
                eol = text.find("\n", quote_idx)
                stop = n if (eol == -1 or qch == "`") else eol
                out.append(f"{prefix}{qch}{REDACTED}{qch}")
                i = stop
                continue

            inner = text[quote_idx + 1 : j]
            if not inner or inner.startswith("[REDACTED"):
                out.append(text[i : j + 1])
            elif is_allowed_structural_token(inner):
                out.append(text[i : j + 1])
            elif _MULTI_AT_URI_RE.search(inner):
                masked_uri = _MULTI_AT_URI_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}{m.group(4)}", inner)
                # Also mask any remaining string if URI had no credential match? Wait: here URI matched and masked password.
                out.append(f"{prefix}{qch}{masked_uri}{qch}")
            else:
                out.append(f"{prefix}{qch}{REDACTED}{qch}")
            i = j + 1
            continue

        out.append(ch)
        i += 1
    return "".join(out)


def _looks_like_base64_secret(token: str) -> bool:
    if len(token) < 20 or token.startswith("[REDACTED"):
        return False
    if token.lower() in ALLOWED_STRUCTURAL_LITERALS or "_" in token and token.upper() == token:
        return False
    has_upper = any("A" <= c <= "Z" for c in token)
    has_lower = any("a" <= c <= "z" for c in token)
    has_digit = any("0" <= c <= "9" for c in token)
    return (has_upper + has_lower + has_digit) >= 3 or (token.endswith("=") and (has_upper or has_digit))


def _mask_comments(text: str) -> str:
    """Statefully mask single-line (#, //) and block (/* ... */) comments outside string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_sq = in_dq = in_bt = esc = False
    while i < n:
        ch = text[i]
        if esc:
            out.append(ch)
            esc = False
            i += 1
            continue
        if ch == "\\" and (in_sq or in_dq or in_bt):
            out.append(ch)
            esc = True
            i += 1
            continue
        if ch == "'" and not in_dq and not in_bt:
            in_sq = not in_sq
            out.append(ch)
            i += 1
            continue
        if ch == '"' and not in_sq and not in_bt:
            in_dq = not in_dq
            out.append(ch)
            i += 1
            continue
        if ch == "`" and not in_sq and not in_dq:
            in_bt = not in_bt
            out.append(ch)
            i += 1
            continue

        if not in_sq and not in_dq and not in_bt:
            if ch == "/" and i + 1 < n and text[i + 1] == "*":
                end_blk = text.find("*/", i + 2)
                out.append("/* [REDACTED_COMMENT] */")
                if end_blk == -1:
                    return "".join(out)
                i = end_blk + 2
                continue
            if ch == "/" and i + 1 < n and text[i + 1] == "/" and (i == 0 or text[i - 1] != ":"):
                eol = text.find("\n", i + 2)
                out.append("// [REDACTED_COMMENT]")
                if eol == -1:
                    return "".join(out)
                i = eol
                continue
            if ch == "#":
                prev = text[i - 1] if i > 0 else "\n"
                is_comment_pos = prev in (" ", "\t", "\n", "\r") or (i >= 2 and text[i - 2 : i] == ": ")
                if is_comment_pos:
                    eol = text.find("\n", i + 1)
                    line_tail = text[i : (n if eol == -1 else eol)]
                    if re.match(r"^#(?:include|ifdef|ifndef|endif|pragma)\b", line_tail) and not re.search(
                        r"(?i)(?:pass|secret|token|key|cred|auth)", line_tail
                    ):
                        out.append(line_tail)
                    else:
                        out.append("# [REDACTED_COMMENT]")
                    if eol == -1:
                        return "".join(out)
                    i = eol
                    continue

        out.append(ch)
        i += 1
    return "".join(out)


def _mask_multiline_preserving_lines(body: str, marker: str = REDACTED) -> str:
    """Replace multiline text with marker(s) while preserving exact line count (1:1 newline correspondence)."""
    nl_count = body.count("\n")
    if nl_count == 0:
        return marker
    return "\n".join([marker] * (nl_count + 1))


def _mask_yaml_block_scalars(text: str, *, mask_all_keys: bool) -> str:
    """Mask YAML block scalar bodies (`key: |` / `key: >`), preserving 1:1 line count."""
    lines = text.splitlines()
    if not lines:
        return text
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        m = _YAML_BLOCK_HEADER_RE.match(ln)
        if not m:
            out.append(ln)
            i += 1
            continue
        prefix_all, line_num_prefix, raw_key = m.group(1), m.group(2) or "", m.group(3).strip("'\"")
        should_mask_block = mask_all_keys or bool(_SENSITIVE_KEY_NAME_RE.search(raw_key))
        out.append(ln)
        if not should_mask_block:
            i += 1
            continue
        # Measure YAML indentation after any `123: ` line-number prefix
        no_num = ln[len(line_num_prefix) :] if line_num_prefix and ln.startswith(line_num_prefix) else ln
        header_indent = len(no_num) - len(no_num.lstrip(" \t"))
        block_indent: int | None = None
        j = i + 1
        while j < n:
            nxt = lines[j]
            nxt_num_m = re.match(r"^(\d+:[ \t]+)", nxt)
            nxt_prefix = nxt_num_m.group(1) if nxt_num_m else ""
            nxt_body = nxt[len(nxt_prefix) :] if nxt_prefix else nxt
            if not nxt_body.strip():
                out.append(nxt)
                j += 1
                continue
            cur_indent = len(nxt_body) - len(nxt_body.lstrip(" \t"))
            if block_indent is None:
                if cur_indent <= header_indent:
                    break
                block_indent = cur_indent
            elif cur_indent < block_indent and cur_indent <= header_indent:
                break
            elif cur_indent <= header_indent:
                break
            ws = nxt_body[:cur_indent]
            out.append(f"{nxt_prefix}{ws}{REDACTED}")
            j += 1
        i = j
    result = "\n".join(out)
    if text.endswith("\n"):
        result += "\n"
    return result


def mask_source_evidence(text: str, *, language: str | None = None) -> str:
    """Apply centralized deny-by-default masking to source, config, or external scanner evidence (C1)."""
    if text is None:
        return ""
    raw = str(text)
    if not raw.strip():
        return raw

    # 1. PEM blocks, base64 PEMs, XML comments, CDATA sections, and multi-@ URI credentials first
    masked = _PEM_BLOCK_RE.sub(
        lambda m: _mask_multiline_preserving_lines(m.group(0), "[REDACTED_PRIVATE_KEY_BLOCK]"),
        raw,
    )
    masked = _B64_PEM_RE.sub("[REDACTED_PRIVATE_KEY_BLOCK]", masked)
    masked = _XML_COMMENT_RE.sub(
        lambda m: f"<!-- {_mask_multiline_preserving_lines(m.group(1), '[REDACTED_COMMENT]')} -->" if m.group(0).endswith("-->") else f"<!-- {_mask_multiline_preserving_lines(m.group(1), '[REDACTED_COMMENT]')}",
        masked,
    )
    masked = _XML_CDATA_RE.sub(
        lambda m: (
            m.group(0)
            if is_allowed_structural_token(m.group(1))
            else f"<![CDATA[{_mask_multiline_preserving_lines(m.group(1), REDACTED)}]]>"
        ),
        masked,
    )
    masked = _MULTI_AT_URI_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}{m.group(4)}", masked)
    masked = _KNOWN_TOKEN_RE.sub(REDACTED_TOKEN, masked)

    # 2. Byte arrays & initializers (`new byte[]{...}`, `[]byte{...}`, `bytes([...])`)
    masked = _BYTE_ARRAY_INIT_RE.sub(REDACTED_BYTES, masked)

    # 3. Heredocs and multiline triple-quoted strings (preserving 1:1 line count)
    def _mask_heredoc(m: re.Match[str]) -> str:
        body = m.group(3)
        if not body.strip():
            return m.group(0)
        return f"{m.group(1)}{_mask_multiline_preserving_lines(body, REDACTED)}{m.group(4)}"

    def _mask_triple(m: re.Match[str]) -> str:
        prefix, quote, body = m.group(1), m.group(2), m.group(3)
        if is_allowed_structural_token(body):
            return m.group(0)
        return f"{prefix}{quote}{_mask_multiline_preserving_lines(body, REDACTED)}{quote}"

    masked = _HEREDOC_RE.sub(_mask_heredoc, masked)
    masked = _TRIPLE_QUOTE_RE.sub(_mask_triple, masked)

    # 3b. YAML block scalars (`password: | \n  secret-body`) before single-line/config passes
    if language in (None, "yaml", "config"):
        masked = _mask_yaml_block_scalars(masked, mask_all_keys=(language == "yaml"))

    # 4. Stateful single/double/backtick literal masking (covers code, JSON, YAML, comments, multiline escapes)
    masked = _mask_string_literals_fail_closed(masked)

    # 4b. Mask comments (#, //, /* ... */) outside strings so credentials in comments never leak
    masked = _mask_comments(masked)

    # 5. Unquoted configuration values (.env, YAML, INI, TOML, Dockerfile, XML)
    explicit_cfg_lang = language in ("env", "yaml", "config", "toml", "dockerfile", "xml", "gradle", "terraform")
    if language is None or explicit_cfg_lang:
        def _mask_unquoted_kv(m: re.Match[str]) -> str:
            head, val, tail = m.group(1), m.group(2).strip(), m.group(3)
            # Only mask config-like lines when not looking like normal code calls/blocks (`if`, `def`, `return`, etc.)
            key_part = head.strip().split()[-1].rstrip(":=").strip().lower()
            if key_part in ("return", "def", "class", "if", "elif", "else", "for", "while", "import", "from", "const", "let", "var"):
                return m.group(0)
            if not val or is_allowed_structural_token(val):
                return m.group(0)
            # Preserve YAML block scalar indicator header (`|` / `>` handled by _mask_yaml_block_scalars above)
            if language in (None, "yaml", "config") and re.fullmatch(r"[|>](?:[+-]?\d*|\d*[+-]?)", val):
                return m.group(0)
            # In generic unknown-language snippets, preserve genuine function/constructor calls (`foo = bar(1);`)
            # ONLY if the key is not a sensitive credential name and the value matches strict call syntax.
            if not explicit_cfg_lang and _STRICT_CODE_CALL_RE.match(val) and not _SENSITIVE_KEY_NAME_RE.search(key_part):
                return m.group(0)
            if not explicit_cfg_lang and any(ch in val for ch in ("(", ")", ";", "{", "}")) and not _SENSITIVE_KEY_NAME_RE.search(key_part):
                # Still check strict non-call unquoted strings like `x=a(b)c`? Wait: if it's code statement like `x = a + b;`,
                # preserve ONLY if it has spaces or ends with `;` without sensitive key; wait: fail closed if key is sensitive!
                if _STRICT_CODE_CALL_RE.match(val) or val.endswith(";"):
                    return m.group(0)
            # Preserve pure small integers (e.g. port/version) only in non-config; in explicit config/env snippets mask unless structural
            if val.isdigit() and language is None and not _SENSITIVE_KEY_NAME_RE.search(key_part):
                return m.group(0)
            return f"{head}{REDACTED}{tail}"

        masked = _CONFIG_UNQUOTED_KV_RE.sub(_mask_unquoted_kv, masked)
        if language in (None, "dockerfile"):
            masked = _DOCKER_SPACE_ENV_RE.sub(
                lambda m: m.group(0) if is_allowed_structural_token(m.group(2)) else f"{m.group(1)}{REDACTED}{m.group(3)}",
                masked,
            )
        masked = _XML_VALUE_RE.sub(
            lambda m: (
                m.group(0)
                if is_allowed_structural_token(m.group(3))
                else f"{m.group(1)}{_mask_multiline_preserving_lines(m.group(3), REDACTED)}{m.group(4)}"
            ),
            masked,
        )

    # 6. Long hex literals, raw hex sequences, and base64-like tokens
    masked = _LONG_HEX_RE.sub(REDACTED_HEX, masked)
    masked = _BASE64_CRED_RE.sub(lambda m: REDACTED_TOKEN if _looks_like_base64_secret(m.group(0)) else m.group(0), masked)

    return masked
