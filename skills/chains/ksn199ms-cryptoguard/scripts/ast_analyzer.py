#!/usr/bin/env python3
"""Syntax-aware multi-line statement and import-alias analyzer for CryptoGuard.

Uses Python's stdlib `ast` module for `.py` files and string-safe balanced
parenthesis statement reconstruction + import-alias mapping for C-family,
JVM, JS/TS, Go, Rust, PHP, Ruby, Swift, and Dart source files.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from dataclasses import dataclass


@dataclass(frozen=True)
class LogicalStatement:
    start_line: int  # 1-based inclusive
    end_line: int    # 1-based inclusive
    normalized_text: str
    via_alias: bool = False
    start_col: int = 0
    end_col: int = 0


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

# Canonical module.member map for explicit `from <module> import <symbol> [as <alias>]`
_CRYPTO_FROM_MEMBERS: dict[str, dict[str, str]] = {
    "jwt": {
        "encode": "jwt.encode",
        "decode": "jwt.decode",
    },
    "hmac": {
        "new": "hmac.new",
    },
    "hashlib": {
        "md5": "hashlib.md5",
        "sha1": "hashlib.sha1",
        "sha224": "hashlib.sha224",
        "sha256": "hashlib.sha256",
        "sha384": "hashlib.sha384",
        "sha512": "hashlib.sha512",
        "pbkdf2_hmac": "hashlib.pbkdf2_hmac",
        "scrypt": "hashlib.scrypt",
        "new": "hashlib.new",
    },
    "ssl": {
        "_create_unverified_context": "ssl._create_unverified_context",
        "create_default_context": "ssl.create_default_context",
    },
    "random": {
        "random": "random.random",
        "randint": "random.randint",
        "choice": "random.choice",
        "randrange": "random.randrange",
        "getrandbits": "random.getrandbits",
        "randbytes": "random.randbytes",
    },
    "bcrypt": {
        "hashpw": "bcrypt.hashpw",
        "gensalt": "bcrypt.gensalt",
    },
}

# Short leaf names commonly imported as `from pkg import X [as alias]`
_KNOWN_FROM_ALIASES: dict[str, tuple[str, str]] = {
    "AES": ("AES", "AES"),
    "DES": ("DES", "DES"),
    "DES3": ("DES3", "DES3"),
    "ARC4": ("ARC4", "ARC4"),
    "Blowfish": ("Blowfish", "Blowfish"),
    "AESGCM": ("AESGCM", "AESGCM"),
    "ChaCha20Poly1305": ("ChaCha20Poly1305", "ChaCha20Poly1305"),
    "PBKDF2HMAC": ("PBKDF2HMAC", "PBKDF2HMAC"),
    "modes": ("modes", "modes"),
    "algorithms": ("algorithms", "algorithms"),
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
    """Collect module and symbol import mappings across aliased and unaliased Python imports (V4-M2)."""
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
            top = mod.split(".")[0] if mod else ""
            for al in node.names:
                orig = al.name
                if orig == "*":
                    continue
                bound = al.asname or orig
                member_map = _CRYPTO_FROM_MEMBERS.get(mod) or _CRYPTO_FROM_MEMBERS.get(top)
                if member_map and orig in member_map and (
                    mod == top or mod.startswith(_CRYPTO_MODULE_PREFIXES)
                ):
                    alias_map[bound] = member_map[orig]
                    continue
                if not al.asname and mod in ("hashlib", "hmac", "ssl", "jwt", "Crypto.Cipher", "Cryptodome.Cipher", "cryptography.hazmat.primitives.ciphers"):
                    if orig in _KNOWN_FROM_ALIASES:
                        alias_map[bound] = _KNOWN_FROM_ALIASES[orig][0]
                    continue
                if al.asname:
                    if orig in _KNOWN_FROM_ALIASES and mod.startswith(_CRYPTO_MODULE_PREFIXES):
                        alias_map[bound] = _KNOWN_FROM_ALIASES[orig][0]
                    elif mod.startswith(_CRYPTO_MODULE_PREFIXES):
                        alias_map[bound] = orig
    return alias_map


def _collect_local_shadowed_names(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    """Identify local parameters, nested defs, and assignments that shadow module-level imports."""
    shadowed: set[str] = set()
    args = func_node.args
    for arg in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
        shadowed.add(arg.arg)
    if args.vararg:
        shadowed.add(args.vararg.arg)
    if args.kwarg:
        shadowed.add(args.kwarg.arg)
    for child in ast.walk(func_node):
        if child is func_node:
            continue
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            shadowed.add(child.name)
        elif isinstance(child, ast.Assign):
            for tgt in child.targets:
                if isinstance(tgt, ast.Name):
                    shadowed.add(tgt.id)
        elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
            shadowed.add(child.target.id)
    return shadowed


_PYTHON_KEY_SINKS = {
    "AES.new",
    "DES.new",
    "DES3.new",
    "Blowfish.new",
    "ARC4.new",
    "AESGCM",
    "ChaCha20Poly1305",
    "Fernet",
    "algorithms.AES",
    "algorithms.TripleDES",
    "algorithms.Blowfish",
    "algorithms.CAST5",
    "hmac.new",
}


def _is_constant_key_expr(node: ast.AST) -> bool:
    """Return True if a Python AST expression evaluates to a hardcoded key/secret byte/string literal."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, bytes)) and len(node.value) >= 4:
            return True
        return False
    if isinstance(node, ast.Call):
        try:
            call_txt = ast.unparse(node)
        except Exception:
            call_txt = ""
        if re.match(r"^(?:bytes|bytearray)\.fromhex\s*\(\s*['\"][0-9a-fA-F]{8,}['\"]\s*\)$", call_txt):
            return True
        if re.match(r"^(?:bytes|bytearray)\s*\(\s*\[[0-9a-fA-FxX,\s]{4,}\]\s*\)$", call_txt):
            return True
        if re.match(r"^base64\.(?:b64decode|urlsafe_b64decode)\s*\(\s*b?['\"][A-Za-z0-9+/=_-]{8,}['\"]\s*\)$", call_txt):
            return True
        if isinstance(node.func, ast.Attribute) and node.func.attr == "encode":
            if isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str) and len(node.func.value.value) >= 4:
                return True
    return False


def _canonical_call_name(call_node: ast.Call, active_aliases: dict[str, str]) -> str:
    try:
        raw_fn = ast.unparse(call_node.func)
    except Exception:
        return ""
    rewritten, _ = _apply_alias_map(f"{raw_fn}(", active_aliases)
    return rewritten[:-1].strip()


def extract_python_logical_statements_with_diagnostics(
    source: str,
) -> tuple[list[LogicalStatement], list[str], bool]:
    """Parse Python source via `ast`, preserving scope-aware aliases, constant-key flow, and reporting SyntaxError."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        msg = f"Python SyntaxError at line {exc.lineno or '?'}, column {exc.offset or '?'}: {exc.msg}"
        return [], [msg], True

    alias_map = _collect_python_aliases(tree)
    statements: list[LogicalStatement] = []
    seen_spans: set[tuple[int, int, int, int, str]] = set()

    def _visit(node: ast.AST, active_aliases: dict[str, str], scope_vars: set[str]) -> None:
        next_aliases = active_aliases
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scope_vars = set(scope_vars)
            shadowed = _collect_local_shadowed_names(node)
            if active_aliases:
                # Keep imports overridden ONLY inside nested Import/ImportFrom if none shadowed, else exclude shadowed bindings
                local_reimports: set[str] = set()
                for child in node.body:
                    if isinstance(child, (ast.Import, ast.ImportFrom)):
                        for al in child.names:
                            local_reimports.add(al.asname or al.name.split(".")[0])
                effective_shadowed = shadowed - local_reimports
                if effective_shadowed:
                    next_aliases = {k: v for k, v in active_aliases.items() if k not in effective_shadowed}
            scope_vars -= shadowed
        elif isinstance(node, ast.ClassDef):
            scope_vars = set(scope_vars)

        if isinstance(node, ast.Assign):
            is_const = _is_constant_key_expr(node.value)
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    if is_const:
                        scope_vars.add(tgt.id)
                    else:
                        scope_vars.discard(tgt.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.value is not None and _is_constant_key_expr(node.value):
                scope_vars.add(node.target.id)
            else:
                scope_vars.discard(node.target.id)

        if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
            if isinstance(node, (ast.Call, ast.Assign, ast.AnnAssign)):
                start = getattr(node, "lineno", None)
                end = getattr(node, "end_lineno", start)
                col_s = getattr(node, "col_offset", 0)
                col_e = getattr(node, "end_col_offset", 0) or 0
                if start and end and (start != end or next_aliases):
                    try:
                        unparsed = ast.unparse(node)
                    except Exception:
                        unparsed = ""
                    if unparsed:
                        collapsed = re.sub(r"\s+", " ", unparsed).strip()
                        rewritten, used_alias = _apply_alias_map(collapsed, next_aliases)
                        if start != end or used_alias:
                            span_key = (start, col_s, end, col_e, rewritten)
                            if span_key not in seen_spans:
                                seen_spans.add(span_key)
                                statements.append(
                                    LogicalStatement(
                                        start_line=start,
                                        end_line=end,
                                        normalized_text=rewritten,
                                        via_alias=used_alias,
                                        start_col=col_s,
                                        end_col=col_e,
                                    )
                                )
            if isinstance(node, ast.Call):
                canon_fn = _canonical_call_name(node, next_aliases)
                if canon_fn in _PYTHON_KEY_SINKS and scope_vars:
                    key_arg_node: ast.AST | None = node.args[0] if node.args else None
                    for kw in node.keywords:
                        if kw.arg == "key":
                            key_arg_node = kw.value
                            break
                    if isinstance(key_arg_node, ast.Name) and key_arg_node.id in scope_vars:
                        start = getattr(node, "lineno", None)
                        end = getattr(node, "end_lineno", start)
                        col_s = getattr(node, "col_offset", 0)
                        col_e = getattr(node, "end_col_offset", 0) or 0
                        if start and end:
                            syn = f"{canon_fn}(CRYPTOGUARD_LITERAL_KEY)"
                            span_key = (start, col_s, end, col_e, syn)
                            if span_key not in seen_spans:
                                seen_spans.add(span_key)
                                statements.append(
                                    LogicalStatement(
                                        start_line=start,
                                        end_line=end,
                                        normalized_text=syn,
                                        via_alias=True,
                                        start_col=col_s,
                                        end_col=col_e,
                                    )
                                )

        for child in ast.iter_child_nodes(node):
            _visit(child, next_aliases, scope_vars)

    _visit(tree, alias_map, set())
    # Sort narrowest source occurrences first so inner Calls precede enclosing Assign/Calls (V4-H1)
    statements.sort(key=lambda s: (s.end_line - s.start_line, s.end_col - s.start_col if s.end_line == s.start_line else 10**6, s.start_line, s.start_col))
    return statements, [], False


def extract_python_logical_statements(source: str) -> list[LogicalStatement]:
    """Parse Python source via `ast` and extract normalized call/assignment statements."""
    statements, _, _ = extract_python_logical_statements_with_diagnostics(source)
    return statements


_REGEX_PRECEDING_KEYWORDS = {
    "return",
    "throw",
    "case",
    "delete",
    "void",
    "typeof",
    "await",
    "yield",
    "in",
    "instanceof",
    "new",
    "else",
    "do",
    "of",
}

_JSX_NAME_START_RE = re.compile(r"[A-Za-z_$/>]")


def strip_js_ts_jsx_comments(source: str, *, allow_jsx: bool = True) -> tuple[str, list[str], bool]:
    """Lex JS/TS/JSX source preserving line numbers while distinguishing regex literals & JSX text from comments.

    Returns (stripped_source, warnings, has_malformed_construct).
    """
    n = len(source)
    out = list(source)
    warnings: list[str] = []
    malformed = False
    i = 0
    regex_allowed = True

    # Stack entries track JSX / template-expr context:
    # ("jsx_text", tag_stack_depth) or ("js_expr", brace_depth_inside_jsx) or ("tmpl_expr", brace_depth)
    mode_stack: list[tuple[str, int]] = []

    def _in_jsx_text() -> bool:
        return bool(mode_stack and mode_stack[-1][0] == "jsx_text")

    def _skip_ws_idx(pos: int) -> int:
        while pos < n and source[pos] in " \t\r\n":
            pos += 1
        return pos

    def _read_tag_end(start_pos: int) -> tuple[int, bool, bool]:
        """Advance from `<` in a JSX tag to its matching `>`; returns (end_pos_inclusive, is_closing, is_self_closing)."""
        pos = start_pos + 1
        is_closing = pos < n and source[pos] == "/"
        brace_depth = 0
        self_closing = False
        last_non_ws = ""
        in_sq = in_dq = False
        while pos < n:
            c = source[pos]
            if in_sq or in_dq:
                if c == "\\":
                    pos += 2
                    continue
                if (in_sq and c == "'") or (in_dq and c == '"'):
                    in_sq = in_dq = False
                elif c == "\n":
                    in_sq = in_dq = False
                pos += 1
                continue
            if c == "'":
                in_sq = True
                last_non_ws = c
                pos += 1
                continue
            if c == '"':
                in_dq = True
                last_non_ws = c
                pos += 1
                continue
            if c == "/" and pos + 1 < n and source[pos + 1] == "/":
                while pos < n and out[pos] != "\n":
                    out[pos] = " "
                    pos += 1
                continue
            if c == "/" and pos + 1 < n and source[pos + 1] == "*":
                out[pos] = " "
                out[pos + 1] = " "
                pos += 2
                closed_bc = False
                while pos < n:
                    if source[pos] == "*" and pos + 1 < n and source[pos + 1] == "/":
                        out[pos] = " "
                        out[pos + 1] = " "
                        pos += 2
                        closed_bc = True
                        break
                    if out[pos] != "\n":
                        out[pos] = " "
                    pos += 1
                if not closed_bc:
                    return n - 1, is_closing, True
                continue
            if c == "{":
                brace_depth += 1
                last_non_ws = c
            elif c == "}":
                brace_depth = max(0, brace_depth - 1)
                last_non_ws = c
            elif c == ">" and brace_depth == 0:
                self_closing = last_non_ws == "/"
                return pos, is_closing, self_closing
            elif not c.isspace():
                last_non_ws = c
            pos += 1
        return pos, is_closing, True

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if _in_jsx_text():
            if ch == "<":
                if nxt and _JSX_NAME_START_RE.match(nxt):
                    tag_end, is_closing, self_closing = _read_tag_end(i)
                    tag_depth = mode_stack[-1][1]
                    if is_closing:
                        if tag_depth <= 1:
                            mode_stack.pop()
                            regex_allowed = False
                        else:
                            mode_stack[-1] = ("jsx_text", tag_depth - 1)
                    elif not self_closing:
                        mode_stack[-1] = ("jsx_text", tag_depth + 1)
                    i = tag_end + 1
                    continue
                i += 1
                continue
            if ch == "{":
                mode_stack.append(("js_expr", 1))
                regex_allowed = True
                i += 1
                continue
            # Inside JSX text (<p>Don't stop</p>), quotes and slashes are plain text, NOT strings or comments
            i += 1
            continue

        # Normal JS / TS code or expression mode
        if ch == "\n":
            regex_allowed = True
            i += 1
            continue
        if ch.isspace():
            i += 1
            continue

        # Comments
        if ch == "/" and nxt == "/":
            while i < n and out[i] != "\n":
                out[i] = " "
                i += 1
            continue
        if ch == "/" and nxt == "*":
            out[i] = " "
            out[i + 1] = " "
            i += 2
            closed = False
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out[i] = " "
                    out[i + 1] = " "
                    i += 2
                    closed = True
                    break
                if out[i] != "\n":
                    out[i] = " "
                i += 1
            if not closed:
                malformed = True
                warnings.append("Unterminated block comment (/*) encountered during preprocessing.")
            continue

        # Single/Double quoted strings (single-line in JS unless escaped \)
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n:
                sc = source[i]
                if sc == "\\":
                    i += 2
                    continue
                if sc == quote:
                    i += 1
                    break
                if sc == "\n":
                    break
                i += 1
            regex_allowed = False
            continue

        # Template literals `...${expr}...`
        if ch == "`":
            i += 1
            while i < n:
                tc = source[i]
                if tc == "\\":
                    i += 2
                    continue
                if tc == "`":
                    i += 1
                    break
                if tc == "$" and i + 1 < n and source[i + 1] == "{":
                    mode_stack.append(("tmpl_expr", 1))
                    regex_allowed = True
                    i += 2
                    break
                i += 1
            else:
                regex_allowed = False
            if not (mode_stack and mode_stack[-1][0] == "tmpl_expr"):
                regex_allowed = False
            continue

        # Regex literal `/pattern/flags` when `/` appears in expression-start position
        if ch == "/" and regex_allowed:
            pos = i + 1
            in_char_class = False
            closed_regex = False
            while pos < n:
                rc = source[pos]
                if rc == "\\":
                    pos += 2
                    continue
                if rc == "\n":
                    break
                if rc == "[" and not in_char_class:
                    in_char_class = True
                elif rc == "]" and in_char_class:
                    in_char_class = False
                elif rc == "/" and not in_char_class:
                    pos += 1
                    while pos < n and source[pos].isalpha():
                        pos += 1
                    closed_regex = True
                    break
                pos += 1
            if closed_regex:
                i = pos
                regex_allowed = False
                continue
            # Fallback: not a valid single-line regex literal (treat `/` as division operator)
            regex_allowed = True
            i += 1
            continue

        # JSX element entry (<p>, <Component>, <>, <input ... />) when tag syntax appears in expression position
        if allow_jsx and ch == "<" and regex_allowed:
            after_lt = _skip_ws_idx(i + 1)
            if after_lt < n and (source[after_lt].isalpha() or source[after_lt] in ("_", "$", ">")):
                tag_end, is_closing, self_closing = _read_tag_end(i)
                if not is_closing and not self_closing and tag_end < n:
                    mode_stack.append(("jsx_text", 1))
                else:
                    regex_allowed = False
                i = tag_end + 1
                continue

        # Brace / template interpolation tracking
        if ch == "}":
            if mode_stack and mode_stack[-1][0] in ("js_expr", "tmpl_expr"):
                m_kind, b_depth = mode_stack[-1]
                if b_depth <= 1:
                    mode_stack.pop()
                    if m_kind == "tmpl_expr":
                        # Resume consuming template literal body after ${...}
                        i += 1
                        while i < n:
                            tc = source[i]
                            if tc == "\\":
                                i += 2
                                continue
                            if tc == "`":
                                i += 1
                                break
                            if tc == "$" and i + 1 < n and source[i + 1] == "{":
                                mode_stack.append(("tmpl_expr", 1))
                                regex_allowed = True
                                i += 2
                                break
                            i += 1
                        if not (mode_stack and mode_stack[-1][0] == "tmpl_expr"):
                            regex_allowed = False
                        continue
                    regex_allowed = False
                    i += 1
                    continue
                mode_stack[-1] = (m_kind, b_depth - 1)
            regex_allowed = False
            i += 1
            continue

        if ch == "{":
            if mode_stack and mode_stack[-1][0] in ("js_expr", "tmpl_expr"):
                m_kind, b_depth = mode_stack[-1]
                mode_stack[-1] = (m_kind, b_depth + 1)
            regex_allowed = True
            i += 1
            continue

        # Identifiers / keywords
        if ch.isalpha() or ch in ("_", "$"):
            end_id = i + 1
            while end_id < n and (source[end_id].isalnum() or source[end_id] in ("_", "$")):
                end_id += 1
            word = source[i:end_id]
            regex_allowed = word in _REGEX_PRECEDING_KEYWORDS
            i = end_id
            continue

        # Numeric literals
        if ch.isdigit():
            end_num = i + 1
            while end_num < n and (source[end_num].isalnum() or source[end_num] in (".", "_")):
                end_num += 1
            regex_allowed = False
            i = end_num
            continue

        # Arrow function `=>` allows regex on RHS; `++` / `--` do not
        if ch == "=" and nxt == ">":
            regex_allowed = True
            i += 2
            continue
        if (ch == "+" and nxt == "+") or (ch == "-" and nxt == "-"):
            regex_allowed = False
            i += 2
            continue
        if ch in (")", "]"):
            regex_allowed = False
            i += 1
            continue

        regex_allowed = True
        i += 1

    stripped_text = "".join(out)
    # Defensive sanity check: flag excessive blanking that did not come from explicit line comments
    orig_lines = [ln for ln in source.splitlines() if ln.strip()]
    kept_lines = [ln for ln in stripped_text.splitlines() if ln.strip()]
    if len(orig_lines) >= 5 and len(kept_lines) / len(orig_lines) < 0.15:
        explicit_comment_lines = sum(
            1 for ln in orig_lines if ln.lstrip().startswith(("//", "/*", "*", "{/*"))
        )
        if explicit_comment_lines < len(orig_lines) * 0.6 and not malformed:
            malformed = True
            warnings.append(
                f"Suspicious comment preprocessing stripped {len(orig_lines) - len(kept_lines)} of {len(orig_lines)} non-empty lines."
            )
    return stripped_text, warnings, malformed


def strip_comments_with_diagnostics(source: str, language: str) -> tuple[str, list[str], bool]:
    """Strip language comments while preserving 1:1 line count and surfacing malformed/unterminated blocks."""
    if language in ("env", "yaml", "key", "json"):
        if language == "yaml":
            return "\n".join(re.sub(r"(?<!\S)#.*$", "", ln) for ln in source.splitlines()), [], False
        return source, [], False

    if language in ("config", "toml", "dockerfile"):
        return "\n".join(re.sub(r"#.*$", "", ln) for ln in source.splitlines()), [], False

    if language == "xml":
        # Preserve exact newline count while blanking <!-- ... --> comments
        chars = list(source)
        n = len(chars)
        i = 0
        malformed = False
        warnings: list[str] = []
        while i < n:
            if source.startswith("<!--", i):
                end_pos = source.find("-->", i + 4)
                stop = n if end_pos == -1 else end_pos + 3
                if end_pos == -1:
                    malformed = True
                    warnings.append("Unterminated XML comment (<!--) encountered.")
                for k in range(i, stop):
                    if chars[k] != "\n":
                        chars[k] = " "
                i = stop
                continue
            i += 1
        return "".join(chars), warnings, malformed

    if language == "python":
        # Use stdlib tokenize + AST docstring spans so `#` inside triple-quoted strings stays intact while real comments/docstrings are cleanly handled (M-5)
        lines_buf = [list(ln) for ln in source.splitlines()]
        warnings: list[str] = []
        malformed = False
        try:
            for tok in tokenize.generate_tokens(io.StringIO(source).readline):
                if tok.type == tokenize.COMMENT:
                    r_s, c_s = tok.start
                    if 1 <= r_s <= len(lines_buf):
                        for ci in range(c_s, len(lines_buf[r_s - 1])):
                            lines_buf[r_s - 1][ci] = " "
        except (tokenize.TokenError, IndentationError) as exc:
            malformed = True
            warnings.append(f"Python tokenization warning during comment preprocessing: {exc}")
            # Safe per-line fallback for partially valid fragments
            fallback_lines: list[str] = []
            for ln in source.splitlines():
                in_sq = in_dq = esc = False
                cut = len(ln)
                for idx_c, ch in enumerate(ln):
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
                        cut = idx_c
                        break
                fallback_lines.append(ln[:cut])
            return "\n".join(fallback_lines), warnings, malformed

        try:
            py_tree = ast.parse(source)
            # Standalone docstrings/string-Expr nodes only live in statement suites, never inside expressions.
            suite_stack: list[list[ast.stmt]] = [list(getattr(py_tree, "body", ()) or ())]
            while suite_stack:
                stmts = suite_stack.pop()
                for node in stmts:
                    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        s_ln = getattr(node, "lineno", 0)
                        e_ln = getattr(node, "end_lineno", 0)
                        for r in range(max(1, s_ln), min(len(lines_buf), e_ln) + 1):
                            lines_buf[r - 1] = [" " for _ in lines_buf[r - 1]]
                        continue
                    for attr in ("body", "orelse", "finalbody"):
                        sub = getattr(node, attr, None)
                        if sub:
                            suite_stack.append(sub)
                    for h in getattr(node, "handlers", None) or ():
                        h_body = getattr(h, "body", None)
                        if h_body:
                            suite_stack.append(h_body)
                    for mc in getattr(node, "cases", None) or ():
                        mc_body = getattr(mc, "body", None)
                        if mc_body:
                            suite_stack.append(mc_body)
        except SyntaxError as exc:
            malformed = True
            warnings.append(
                f"Python SyntaxError at line {exc.lineno or '?'}, column {exc.offset or '?'}: {exc.msg}"
            )

        return "\n".join("".join(chars).rstrip() for chars in lines_buf), warnings, malformed

    if language == "ruby":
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
        return "\n".join(out_lines), [], False

    if language in ("javascript", "typescript"):
        return strip_js_ts_jsx_comments(source, allow_jsx=True)

    # C-family, Java, Kotlin, Go, Rust, C#, PHP, Swift, Dart, Gradle, Terraform
    chars = list(source)
    n = len(chars)
    i = 0
    in_sq = in_dq = in_bt = False
    malformed = False
    warnings: list[str] = []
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
                closed = False
                while i < n:
                    if chars[i] == "*" and i + 1 < n and chars[i + 1] == "/":
                        chars[i] = " "
                        chars[i + 1] = " "
                        i += 2
                        closed = True
                        break
                    if chars[i] != "\n":
                        chars[i] = " "
                    i += 1
                if not closed:
                    malformed = True
                    warnings.append("Unterminated block comment (/*) encountered during preprocessing.")
                continue
            if language in ("php", "terraform") and ch == "#":
                while i < n and chars[i] != "\n":
                    chars[i] = " "
                    i += 1
                continue
        i += 1
    return "".join(chars), warnings, malformed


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
        # Session / bcrypt aliases (Phase 6 JS/TS)
        for m in re.finditer(r"(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*require\s*\(\s*['\"]express-session['\"]\s*\)", code_text):
            alias_map[m.group(1)] = "session"
        for m in re.finditer(r"import\s+([A-Za-z_$][A-Za-z0-9_$]*)\s+from\s+['\"]express-session['\"]", code_text):
            alias_map[m.group(1)] = "session"
    elif language in ("kotlin", "java"):
        alias_map["javax.crypto.Cipher"] = "Cipher"
        alias_map["java.security.MessageDigest"] = "MessageDigest"
        alias_map["javax.crypto.spec.IvParameterSpec"] = "IvParameterSpec"
        if language == "kotlin":
            for m in re.finditer(r"import\s+javax\.crypto\.Cipher\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
                alias_map[m.group(1)] = "Cipher"
            for m in re.finditer(r"import\s+java\.security\.MessageDigest\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
                alias_map[m.group(1)] = "MessageDigest"
            for m in re.finditer(r"import\s+javax\.crypto\.spec\.IvParameterSpec\s+as\s+([A-Za-z_][A-Za-z0-9_]*)", code_text):
                alias_map[m.group(1)] = "IvParameterSpec"
    elif language == "go":
        # Go aliased package imports (e.g., import mymd5 "crypto/md5", import mrand "math/rand")
        for m in re.finditer(r'\b([A-Za-z_][A-Za-z0-9_]*)\s+"(?:crypto/(md5|sha1|des|rc4|tls|rsa)|math/(rand))"', code_text):
            alias_name = m.group(1)
            pkg_leaf = m.group(2) or m.group(3)
            if alias_name != pkg_leaf and alias_name not in ("_", "."):
                alias_map[alias_name] = pkg_leaf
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


def extract_logical_statements_with_diagnostics(
    raw_source: str,
    code_lines: list[str],
    language: str,
) -> tuple[list[LogicalStatement], list[str], bool]:
    """Extract logical statements alongside parser warnings/malformed flags (V4-H2)."""
    if language in ("env", "config", "yaml", "json", "toml", "terraform", "xml", "gradle", "dockerfile", "key"):
        return [], [], False
    if language == "python":
        return extract_python_logical_statements_with_diagnostics(raw_source)

    stmts = extract_logical_statements(raw_source, code_lines, language)
    return stmts, [], False


def _extract_non_python_tainted_key_calls(
    code_lines: list[str],
    alias_map: dict[str, str],
) -> list[LogicalStatement]:
    """Track constant literal/byte/Buffer/getBytes key variables flowing into crypto sinks (C2)."""
    const_vars: set[str] = set()
    hits: list[LogicalStatement] = []
    assign_const_re = re.compile(
        r"""^\s*(?:const|let|var|val|final|private|public|protected|static|byte\[\]|String|\$)?\s*(?:byte\[\]\s+|String\s+)?([A-Za-z_$][A-Za-z0-9_$]*)\s*:?=\s*(.+?);?\s*$"""
    )
    const_rhs_re = re.compile(
        r"""^(?:b?['"`][^'"`\r\n]{4,}['"`](?:\.getBytes\s*\([^)]*\))?|Buffer\.from\s*\(\s*(?:['"`][^'"`\r\n]{4,}['"`]|\[[^\]]{8,}\])(?:\s*,\s*['"][^'"]+['"])?\s*\)|\[\]byte\s*(?:\(\s*['"`][^'"`\r\n]{4,}['"`]\s*\)|\{[^}]{8,}\})|new\s+byte\s*\[\s*\]\s*\{[^}]{8,}\}|hex::decode\s*\(\s*['"][0-9a-fA-F]{8,}['"]\s*\))"""
    )
    sink_call_re = re.compile(
        r"""(?i)(?:(crypto\.create(?:Cipher|Decipher)iv)\s*\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*,|(create(?:Cipher|Decipher)iv)\s*\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*,|(new\s+SecretKeySpec)\s*\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*,|((?:aes|des)\.New(?:Cipher|TripleDESCipher))\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)|((?:new_from_slice|new_varkey))\s*\(\s*&?([A-Za-z_][A-Za-z0-9_]*)\s*\)|(openssl_(?:encrypt|decrypt))\s*\([^,\n]+,[^,\n]+,\s*(\$[A-Za-z_][A-Za-z0-9_]*))"""
    )
    for idx, line_str in enumerate(code_lines):
        rewritten, _ = _apply_alias_map(line_str.strip(), alias_map)
        am = assign_const_re.match(rewritten)
        if am:
            vname, rhs = am.group(1), am.group(2).strip()
            if const_rhs_re.match(rhs):
                const_vars.add(vname)
            elif not re.match(r"^(?:createCipher|createDecipher|SecretKeySpec|NewCipher)", rhs):
                const_vars.discard(vname)
        if not const_vars:
            continue
        for sm in sink_call_re.finditer(rewritten):
            groups = [g for g in sm.groups() if g is not None]
            if len(groups) >= 2:
                fn_name, arg_var = groups[0], groups[1]
                if arg_var in const_vars:
                    ln = idx + 1
                    hits.append(
                        LogicalStatement(
                            start_line=ln,
                            end_line=ln,
                            normalized_text=f"{fn_name}(CRYPTOGUARD_LITERAL_KEY)",
                            via_alias=False,
                            start_col=0,
                            end_col=len(line_str),
                        )
                    )
    return hits


def extract_logical_statements(
    raw_source: str,
    code_lines: list[str],
    language: str,
) -> list[LogicalStatement]:
    """Extract multi-line and alias-normalized logical statements for any code language."""
    if language in ("env", "config", "yaml", "json", "toml", "terraform", "xml", "gradle", "dockerfile", "key"):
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
                    statements.append(LogicalStatement(ln, ln, rewritten, via_alias=True, start_col=0, end_col=len(line_str)))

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
            while j < n and depth > 0 and (j - i) < 200:
                nxt = code_lines[j]
                buf.append(nxt.strip())
                depth += _paren_delta_outside_strings(nxt)
                j += 1
            end_ln = j
            if end_ln > start_ln and depth <= 0:
                joined = re.sub(r"\s+", " ", " ".join(part for part in buf if part)).strip()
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
                            start_col=0,
                            end_col=len(code_lines[end_ln - 1]),
                        )
                    )
                i = j
                continue
        i += 1

    stmts_tainted = _extract_non_python_tainted_key_calls(code_lines, alias_map)
    for st in stmts_tainted:
        key = (st.start_line, st.end_line, st.normalized_text)
        if key not in seen:
            seen.add(key)
            statements.append(st)

    statements.sort(key=lambda s: (s.start_line, s.end_line))
    return statements
