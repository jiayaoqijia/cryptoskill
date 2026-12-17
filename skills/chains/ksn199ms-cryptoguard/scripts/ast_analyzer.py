#!/usr/bin/env python3
"""Syntax-aware multi-line statement and import-alias analyzer for CryptoGuard.

Uses Python's stdlib `ast` module for `.py` files and string-safe balanced
parenthesis statement reconstruction + import-alias mapping for C-family,
JVM, JS/TS, Go, Rust, PHP, Ruby, Swift, and Dart source files.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class LogicalStatement:
    start_line: int  # 1-based inclusive
    end_line: int    # 1-based inclusive
    normalized_text: str
    via_alias: bool = False


_CRYPTO_MODULE_PREFIXES = (
    "hashlib",
    "hmac",
    "ssl",
    "secrets",
    "random",
    "jwt",
    "bcrypt",
    "Crypto.",
    "Cryptodome.",
    "cryptography.",
    "nacl.",
    "requests",
    "urllib",
)

# Short leaf names commonly imported as `from pkg import X as alias`
_KNOWN_FROM_ALIASES: dict[str, tuple[str, str]] = {
    "AES": ("AES", "AES"),
    "DES": ("DES", "DES"),
    "DES3": ("DES3", "DES3"),
    "ARC4": ("ARC4", "ARC4"),
    "Blowfish": ("Blowfish", "Blowfish"),
    "AESGCM": ("AESGCM", "AESGCM"),
    "ChaCha20Poly1305": ("ChaCha20Poly1305", "ChaCha20Poly1305"),
    "modes": ("modes", "modes"),
    "Cipher": ("Cipher", "Cipher"),
    "rsa": ("rsa", "rsa"),
    "ec": ("ec", "ec"),
    "md5": ("hashlib.md5", "hashlib.md5"),
    "sha1": ("hashlib.sha1", "hashlib.sha1"),
    "sha256": ("hashlib.sha256", "hashlib.sha256"),
    "pbkdf2_hmac": ("hashlib.pbkdf2_hmac", "hashlib.pbkdf2_hmac"),
    "Algorithm": ("Algorithm", "Algorithm"),
    "_create_unverified_context": ("ssl._create_unverified_context", "ssl._create_unverified_context"),
}


def _apply_alias_map(expr: str, alias_map: dict[str, str]) -> tuple[str, bool]:
    """Rewrite aliased module/symbol identifiers cleanly at identifier boundaries."""
    if not alias_map:
        return expr, False
    changed = False
    out = expr
    # Longest alias first to avoid partial shadowing
    for alias in sorted(alias_map, key=len, reverse=True):
        target = alias_map[alias]
        if alias == target:
            continue
        pat = re.compile(rf"(?<![A-Za-z0-9_.]){re.escape(alias)}(?=\s*(?:\.|[(]))")
        new_out, hits = pat.subn(target, out)
        if hits:
            out = new_out
            changed = True
    return out, changed


def _collect_python_aliases(tree: ast.AST) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                bound = al.asname or al.name.split(".")[0]
                canonical = al.name.split(".")[0] if al.name.startswith(("hashlib", "hmac", "ssl", "secrets", "random", "jwt", "bcrypt", "requests")) else al.name
                if al.asname and (
                    al.name.startswith(_CRYPTO_MODULE_PREFIXES) or canonical in _KNOWN_FROM_ALIASES
                ):
                    alias_map[bound] = canonical
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            for al in node.names:
                orig = al.name
                bound = al.asname or orig
                if not al.asname and mod in ("hashlib", "ssl", "jwt", "Crypto.Cipher", "Cryptodome.Cipher", "cryptography.hazmat.primitives.ciphers"):
                    # Unaliased `from hashlib import md5` -> rewrite `md5(...)` -> `hashlib.md5(...)`
                    if orig in _KNOWN_FROM_ALIASES:
                        alias_map[bound] = _KNOWN_FROM_ALIASES[orig][0]
                    continue
                if al.asname:
                    if orig in _KNOWN_FROM_ALIASES:
                        alias_map[bound] = _KNOWN_FROM_ALIASES[orig][0]
                    elif mod.startswith(_CRYPTO_MODULE_PREFIXES):
                        top = mod.split(".")[0]
                        if orig in ("decode", "encode") and top == "jwt":
                            alias_map[bound] = f"jwt.{orig}"
                        elif orig in ("md5", "sha1", "sha256", "pbkdf2_hmac") and top == "hashlib":
                            alias_map[bound] = f"hashlib.{orig}"
                        else:
                            alias_map[bound] = orig
    return alias_map


def extract_python_logical_statements(source: str) -> list[LogicalStatement]:
    """Parse Python source via `ast` and extract normalized call/assignment statements."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    alias_map = _collect_python_aliases(tree)
    statements: list[LogicalStatement] = []
    seen: set[tuple[int, int, str]] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue  # Skip docstrings
        if not isinstance(node, (ast.Call, ast.Assign, ast.AnnAssign)):
            continue
        start = getattr(node, "lineno", None)
        end = getattr(node, "end_lineno", start)
        if not start or not end:
            continue
        # Only emit if statement spans multiple lines OR file contains relevant aliases
        if start == end and not alias_map:
            continue
        try:
            unparsed = ast.unparse(node)
        except Exception:
            continue
        collapsed = re.sub(r"\s+", " ", unparsed).strip()
        rewritten, used_alias = _apply_alias_map(collapsed, alias_map)
        if start == end and not used_alias:
            continue
        key = (start, end, rewritten)
        if key not in seen:
            seen.add(key)
            statements.append(
                LogicalStatement(
                    start_line=start,
                    end_line=end,
                    normalized_text=rewritten,
                    via_alias=used_alias,
                )
            )
    statements.sort(key=lambda s: (s.start_line, s.end_line))
    return statements


def _collect_non_python_aliases(code_text: str, language: str) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    if language in ("javascript", "typescript"):
        # const c = require('crypto') / require('node:crypto')
        for m in re.finditer(r"(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*require\s*\(\s*['\"](?:node:)?crypto['\"]\s*\)", code_text):
            alias_map[m.group(1)] = "crypto"
        # import * as c from 'crypto'
        for m in re.finditer(r"import\s+\*\s+as\s+([A-Za-z_$][A-Za-z0-9_$]*)\s+from\s+['\"](?:node:)?crypto['\"]", code_text):
            alias_map[m.group(1)] = "crypto"
        # import c from 'crypto'
        for m in re.finditer(r"import\s+([A-Za-z_$][A-Za-z0-9_$]*)\s+from\s+['\"](?:node:)?crypto['\"]", code_text):
            alias_map[m.group(1)] = "crypto"
        # import { createCipheriv as mkCipher, createHash as mkHash } from 'crypto'
        for m in re.finditer(r"import\s*\{([^}]+)\}\s*from\s*['\"](?:node:)?crypto['\"]", code_text):
            for spec in m.group(1).split(","):
                parts = spec.strip().split()
                if len(parts) == 1 and parts[0]:
                    alias_map[parts[0]] = f"crypto.{parts[0]}"
                elif len(parts) == 3 and parts[1] == "as":
                    alias_map[parts[2]] = f"crypto.{parts[0]}"
        # const { createCipheriv, createHash: h } = require('crypto')
        for m in re.finditer(r"(?:const|let|var)\s*\{([^}]+)\}\s*=\s*require\s*\(\s*['\"](?:node:)?crypto['\"]\s*\)", code_text):
            for spec in m.group(1).split(","):
                if ":" in spec:
                    orig, alias = [p.strip() for p in spec.split(":", 1)]
                    if orig and alias:
                        alias_map[alias] = f"crypto.{orig}"
                elif spec.strip():
                    orig = spec.strip()
                    alias_map[orig] = f"crypto.{orig}"
        # JWT aliases
        for m in re.finditer(r"(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*require\s*\(\s*['\"]jsonwebtoken['\"]\s*\)", code_text):
            alias_map[m.group(1)] = "jwt"
        for m in re.finditer(r"import\s+(?:\*\s+as\s+)?([A-Za-z_$][A-Za-z0-9_$]*)\s+from\s+['\"]jsonwebtoken['\"]", code_text):
            alias_map[m.group(1)] = "jwt"
    elif language == "kotlin":
        for m in re.finditer(r"import\s+javax\.crypto\.Cipher\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
            alias_map[m.group(1)] = "Cipher"
        for m in re.finditer(r"import\s+java\.security\.MessageDigest\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
            alias_map[m.group(1)] = "MessageDigest"
        for m in re.finditer(r"import\s+javax\.crypto\.spec\.IvParameterSpec\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
            alias_map[m.group(1)] = "IvParameterSpec"
    return alias_map


def _paren_delta_outside_strings(line: str) -> int:
    """Count net `(` - `)` outside single/double/backtick string literals."""
    delta = 0
    in_sq = in_dq = in_bt = esc = False
    for ch in line:
        if esc:
            esc = False
            continue
        if ch == "\\" and (in_sq or in_dq):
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
                delta += 1
            elif ch == ")":
                delta -= 1
    return delta


def extract_logical_statements(
    raw_source: str,
    code_lines: list[str],
    language: str,
) -> list[LogicalStatement]:
    """Extract multi-line and alias-normalized logical statements for any code language."""
    if language in ("env", "config", "yaml", "json"):
        return []
    if language == "python":
        return extract_python_logical_statements(raw_source)

    alias_map = _collect_non_python_aliases("\n".join(code_lines), language)
    statements: list[LogicalStatement] = []
    seen: set[tuple[int, int, str]] = set()

    # 1. Alias-normalized single lines (fast path for aliased imports on 1 line)
    if alias_map:
        for idx, line_str in enumerate(code_lines):
            stripped = line_str.strip()
            if not stripped:
                continue
            rewritten, used_alias = _apply_alias_map(stripped, alias_map)
            if used_alias:
                ln = idx + 1
                key = (ln, ln, rewritten)
                if key not in seen:
                    seen.add(key)
                    statements.append(LogicalStatement(ln, ln, rewritten, via_alias=True))

    # 2. Multi-line parenthesis continuation statements (e.g., Cipher.getInstance(\n "AES/ECB/PKCS5Padding"\n))
    n = len(code_lines)
    i = 0
    while i < n:
        line_str = code_lines[i]
        delta = _paren_delta_outside_strings(line_str)
        if delta > 0:
            start_ln = i + 1
            buf = [line_str.strip()]
            depth = delta
            j = i + 1
            while j < n and depth > 0 and (j - i) < 20:
                nxt = code_lines[j]
                buf.append(nxt.strip())
                depth += _paren_delta_outside_strings(nxt)
                j += 1
            end_ln = j
            if end_ln > start_ln and depth <= 0:
                joined = re.sub(r"\s+", " ", " ".join(part for part in buf if part)).strip()
                # Also normalize space directly inside empty parens / around dots/commas if helpful
                rewritten, used_alias = _apply_alias_map(joined, alias_map)
                key = (start_ln, end_ln, rewritten)
                if key not in seen:
                    seen.add(key)
                    statements.append(
                        LogicalStatement(
                            start_line=start_ln,
                            end_line=end_ln,
                            normalized_text=rewritten,
                            via_alias=used_alias,
                        )
                    )
                i = j
                continue
        i += 1

    statements.sort(key=lambda s: (s.start_line, s.end_line))
    return statements
