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
    confidence_override: str | None = None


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
    """Identify local parameters, nested defs, and assignments inside func_node without descending into nested funcs."""
    shadowed: set[str] = set()
    args = func_node.args
    for arg in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
        shadowed.add(arg.arg)
    if args.vararg:
        shadowed.add(args.vararg.arg)
    if args.kwarg:
        shadowed.add(args.kwarg.arg)
    stack: list[ast.AST] = list(func_node.body)
    while stack:
        child = stack.pop()
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            shadowed.add(child.name)
            continue
        if isinstance(child, ast.Assign):
            for tgt in child.targets:
                if isinstance(tgt, ast.Name):
                    shadowed.add(tgt.id)
                elif isinstance(tgt, (ast.Tuple, ast.List)):
                    for elt in tgt.elts:
                        if isinstance(elt, ast.Name):
                            shadowed.add(elt.id)
        elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
            shadowed.add(child.target.id)
        elif isinstance(child, (ast.For, ast.AsyncFor)) and isinstance(child.target, ast.Name):
            shadowed.add(child.target.id)
        elif isinstance(child, (ast.Import, ast.ImportFrom)):
            for al in child.names:
                shadowed.add(al.asname or al.name.split(".")[0])
        stack.extend(ast.iter_child_nodes(child))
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


def _constant_key_literal_len(node: ast.AST) -> int | None:
    """Return literal byte/char length if a Python AST expression is a constant key/secret literal, else None."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, bytes)) and len(node.value) >= 1:
            return len(node.value)
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        if isinstance(node.left, ast.Constant) and isinstance(node.left.value, (str, bytes)) and isinstance(node.right, ast.Constant) and isinstance(node.right.value, int):
            return len(node.left.value) * max(0, node.right.value)
        if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (str, bytes)) and isinstance(node.left, ast.Constant) and isinstance(node.left.value, int):
            return len(node.right.value) * max(0, node.left.value)
    if isinstance(node, ast.Call):
        try:
            call_txt = ast.unparse(node)
        except Exception:
            call_txt = ""
        m_hex = re.match(r"^(?:bytes|bytearray)\.fromhex\s*\(\s*['\"]([0-9a-fA-F]{8,})['\"]\s*\)$", call_txt)
        if m_hex:
            return len(m_hex.group(1)) // 2
        if re.match(r"^(?:bytes|bytearray)\s*\(\s*\[[0-9a-fA-FxX,\s]{4,}\]\s*\)$", call_txt):
            return max(4, call_txt.count(",") + 1)
        m_b64 = re.match(r"^base64\.(?:b64decode|urlsafe_b64decode)\s*\(\s*b?['\"]([A-Za-z0-9+/=_-]{8,})['\"]\s*\)$", call_txt)
        if m_b64:
            return (len(m_b64.group(1)) * 3) // 4
        if isinstance(node.func, ast.Attribute) and node.func.attr == "encode":
            if isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str) and len(node.func.value.value) >= 1:
                return len(node.func.value.value)
    return None


def _is_constant_key_expr(node: ast.AST) -> bool:
    """Return True if a Python AST expression evaluates to a hardcoded key/secret byte/string literal."""
    lit_len = _constant_key_literal_len(node)
    return lit_len is not None and lit_len >= 4


def _eval_python_key_state(
    node: ast.AST,
    key_env: dict[str, tuple[str, int | None]],
    helpers: dict[str, tuple[str, int | None]],
) -> tuple[str, int | None] | None:
    """Evaluate certainty ('const' | 'maybe') and optional literal length of a Python expression."""
    lit_len = _constant_key_literal_len(node)
    if lit_len is not None:
        return ("const", lit_len)
    if isinstance(node, ast.Name):
        return key_env.get(node.id)
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id in helpers:
            return helpers[node.func.id]
        if isinstance(node.func, ast.Attribute) and node.func.attr == "encode":
            inner = _eval_python_key_state(node.func.value, key_env, helpers)
            if inner is not None:
                return inner
        if isinstance(node.func, ast.Name) and node.func.id in ("bytes", "bytearray") and node.args:
            inner = _eval_python_key_state(node.args[0], key_env, helpers)
            if inner is not None:
                return inner
    if isinstance(node, ast.IfExp):
        s_body = _eval_python_key_state(node.body, key_env, helpers)
        s_else = _eval_python_key_state(node.orelse, key_env, helpers)
        if s_body and s_else:
            cert = "const" if (s_body[0] == "const" and s_else[0] == "const") else "maybe"
            ln = s_body[1] if s_body[1] == s_else[1] else None
            return (cert, ln)
        if s_body or s_else:
            chosen = s_body or s_else
            assert chosen is not None
            return ("maybe", chosen[1])
    return None


def _eval_python_int_expr(node: ast.AST, int_env: dict[str, int]) -> int | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        return int_env.get(node.id)
    return None


def _join_key_envs(
    then_env: dict[str, tuple[str, int | None]],
    else_env: dict[str, tuple[str, int | None]],
) -> dict[str, tuple[str, int | None]]:
    merged: dict[str, tuple[str, int | None]] = {}
    for k in set(then_env) | set(else_env):
        v1 = then_env.get(k)
        v2 = else_env.get(k)
        if v1 is not None and v2 is not None:
            cert = "const" if (v1[0] == "const" and v2[0] == "const") else "maybe"
            ln = v1[1] if v1[1] == v2[1] else (min(v1[1], v2[1]) if (v1[1] is not None and v2[1] is not None and max(v1[1], v2[1]) < 16) else None)
            merged[k] = (cert, ln)
        elif v1 is not None:
            merged[k] = ("maybe", v1[1])
        elif v2 is not None:
            merged[k] = ("maybe", v2[1])
    return merged


def _summarize_python_const_helper(
    func_node: ast.FunctionDef | ast.AsyncFunctionDef,
    outer_helpers: dict[str, tuple[str, int | None]],
) -> tuple[str, int | None] | None:
    """Summarize whether a simple helper function returns a hardcoded key expression."""
    local_env: dict[str, tuple[str, int | None]] = {}
    shadowed = _collect_local_shadowed_names(func_node)
    local_helpers = {k: v for k, v in outer_helpers.items() if k not in shadowed}
    return_states: list[tuple[str, int | None] | None] = []

    def _walk_returns(stmts: list[ast.stmt], env: dict[str, tuple[str, int | None]]) -> None:
        for st in stmts:
            if isinstance(st, ast.Assign):
                val_st = _eval_python_key_state(st.value, env, local_helpers)
                for tgt in st.targets:
                    if isinstance(tgt, ast.Name):
                        if val_st is not None:
                            env[tgt.id] = val_st
                        else:
                            env.pop(tgt.id, None)
            elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                val_st = _eval_python_key_state(st.value, env, local_helpers) if st.value is not None else None
                if val_st is not None:
                    env[st.target.id] = val_st
                else:
                    env.pop(st.target.id, None)
            elif isinstance(st, ast.Return):
                return_states.append(_eval_python_key_state(st.value, env, local_helpers) if st.value is not None else None)
            elif isinstance(st, ast.If):
                e1 = dict(env)
                e2 = dict(env)
                _walk_returns(st.body, e1)
                _walk_returns(st.orelse, e2)
                env.clear()
                env.update(_join_key_envs(e1, e2))

    _walk_returns(func_node.body, local_env)
    if not return_states:
        return None
    non_null = [r for r in return_states if r is not None]
    if not non_null:
        return None
    if len(non_null) == len(return_states) and all(r[0] == "const" for r in non_null):
        lengths = {r[1] for r in non_null}
        return ("const", next(iter(lengths)) if len(lengths) == 1 else None)
    return ("maybe", non_null[0][1] if len({r[1] for r in non_null}) == 1 else None)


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
    seen_spans: set[tuple[int, int, int, int, str, str | None]] = set()

    def _emit_stmt(
        start: int,
        end: int,
        text: str,
        *,
        via_alias: bool,
        col_s: int = 0,
        col_e: int = 0,
        confidence_override: str | None = None,
    ) -> None:
        key = (start, col_s, end, col_e, text, confidence_override)
        if key not in seen_spans:
            seen_spans.add(key)
            statements.append(
                LogicalStatement(
                    start_line=start,
                    end_line=end,
                    normalized_text=text,
                    via_alias=via_alias,
                    start_col=col_s,
                    end_col=col_e,
                    confidence_override=confidence_override,
                )
            )

    def _inspect_expr_calls(
        expr: ast.AST,
        active_aliases: dict[str, str],
        key_env: dict[str, tuple[str, int | None]],
        int_env: dict[str, int],
        helpers: dict[str, tuple[str, int | None]],
    ) -> None:
        for child in ast.walk(expr):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(child, ast.Call):
                start = getattr(child, "lineno", None)
                end = getattr(child, "end_lineno", start)
                col_s = getattr(child, "col_offset", 0)
                col_e = getattr(child, "end_col_offset", 0) or 0
                if start and end and (start != end or active_aliases):
                    try:
                        unparsed = ast.unparse(child)
                    except Exception:
                        unparsed = ""
                    if unparsed:
                        collapsed = re.sub(r"\s+", " ", unparsed).strip()
                        rewritten, used_alias = _apply_alias_map(collapsed, active_aliases)
                        if start != end or used_alias:
                            _emit_stmt(start, end, rewritten, via_alias=used_alias, col_s=col_s, col_e=col_e)

                # Zero-nonce generated via variable length expression: `bytes(n)`, `bytearray(n)` where n resolves to 12/16
                if isinstance(child.func, ast.Name) and child.func.id in ("bytes", "bytearray") and len(child.args) == 1:
                    if not isinstance(child.args[0], ast.Constant):
                        n_val = _eval_python_int_expr(child.args[0], int_env)
                        if n_val in (12, 16) and start and end:
                            _emit_stmt(start, end, f"nonce = bytes({n_val})", via_alias=True, col_s=col_s, col_e=col_e)

                canon_fn = _canonical_call_name(child, active_aliases)
                if canon_fn in _PYTHON_KEY_SINKS and start and end:
                    key_arg_node: ast.AST | None = child.args[0] if child.args else None
                    for kw in child.keywords:
                        if kw.arg == "key":
                            key_arg_node = kw.value
                            break
                    if key_arg_node is not None and not isinstance(key_arg_node, ast.Constant):
                        k_state = _eval_python_key_state(key_arg_node, key_env, helpers)
                        if k_state is not None:
                            cert, lit_len = k_state
                            conf_ov = "needs_investigation" if cert == "maybe" else None
                            if lit_len is None or lit_len >= 4:
                                _emit_stmt(
                                    start,
                                    end,
                                    f"{canon_fn}(CRYPTOGUARD_LITERAL_KEY)",
                                    via_alias=True,
                                    col_s=col_s,
                                    col_e=col_e,
                                    confidence_override=conf_ov,
                                )
                            if canon_fn == "hmac.new" and lit_len is not None and 0 < lit_len < 16:
                                _emit_stmt(
                                    start,
                                    end,
                                    "hmac.new('SHORTKEY', msg, sha256)",
                                    via_alias=True,
                                    col_s=col_s,
                                    col_e=col_e,
                                    confidence_override=conf_ov,
                                )

    def _collect_suite_helpers(
        stmts: list[ast.stmt],
        outer_helpers: dict[str, tuple[str, int | None]],
    ) -> dict[str, tuple[str, int | None]]:
        local_helpers = dict(outer_helpers)
        for st in stmts:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                summary = _summarize_python_const_helper(st, local_helpers)
                if summary is not None:
                    local_helpers[st.name] = summary
                else:
                    local_helpers.pop(st.name, None)
        return local_helpers

    def _analyze_stmts(
        stmts: list[ast.stmt],
        active_aliases: dict[str, str],
        key_env: dict[str, tuple[str, int | None]],
        int_env: dict[str, int],
        helpers: dict[str, tuple[str, int | None]],
    ) -> None:
        suite_helpers = _collect_suite_helpers(stmts, helpers)
        for st in stmts:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                shadowed = _collect_local_shadowed_names(st)
                next_aliases = active_aliases
                if active_aliases:
                    local_reimports: set[str] = set()
                    for child in st.body:
                        if isinstance(child, (ast.Import, ast.ImportFrom)):
                            for al in child.names:
                                local_reimports.add(al.asname or al.name.split(".")[0])
                    effective_shadowed = shadowed - local_reimports
                    if effective_shadowed:
                        next_aliases = {k: v for k, v in active_aliases.items() if k not in effective_shadowed}
                func_key_env = {k: v for k, v in key_env.items() if k not in shadowed}
                func_int_env = {k: v for k, v in int_env.items() if k not in shadowed}
                func_helpers = {k: v for k, v in suite_helpers.items() if k not in shadowed}
                _analyze_stmts(st.body, next_aliases, func_key_env, func_int_env, func_helpers)
                continue

            if isinstance(st, ast.ClassDef):
                _analyze_stmts(st.body, active_aliases, dict(key_env), dict(int_env), dict(suite_helpers))
                continue

            if isinstance(st, ast.If):
                _inspect_expr_calls(st.test, active_aliases, key_env, int_env, suite_helpers)
                then_key_env = dict(key_env)
                else_key_env = dict(key_env)
                then_int_env = dict(int_env)
                else_int_env = dict(int_env)
                _analyze_stmts(st.body, active_aliases, then_key_env, then_int_env, suite_helpers)
                _analyze_stmts(st.orelse, active_aliases, else_key_env, else_int_env, suite_helpers)
                key_env.clear()
                key_env.update(_join_key_envs(then_key_env, else_key_env))
                # Preserve only ints agreed by both branches
                common_ints = {k: v for k, v in then_int_env.items() if else_int_env.get(k) == v}
                int_env.clear()
                int_env.update(common_ints)
                continue

            if isinstance(st, (ast.For, ast.AsyncFor, ast.While)):
                if isinstance(st, ast.While):
                    _inspect_expr_calls(st.test, active_aliases, key_env, int_env, suite_helpers)
                else:
                    _inspect_expr_calls(st.iter, active_aliases, key_env, int_env, suite_helpers)
                loop_key_env = dict(key_env)
                loop_int_env = dict(int_env)
                if isinstance(st, (ast.For, ast.AsyncFor)) and isinstance(st.target, ast.Name):
                    loop_key_env.pop(st.target.id, None)
                    loop_int_env.pop(st.target.id, None)
                _analyze_stmts(st.body, active_aliases, loop_key_env, loop_int_env, suite_helpers)
                _analyze_stmts(st.orelse, active_aliases, dict(loop_key_env), dict(loop_int_env), suite_helpers)
                # Loop may execute 0 or more times: variables assigned constant inside loop become 'maybe' unless constant before
                merged_loop = _join_key_envs(key_env, loop_key_env)
                key_env.clear()
                key_env.update(merged_loop)
                continue

            if isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, ast.TryStar)):
                try_env = dict(key_env)
                _analyze_stmts(st.body, active_aliases, try_env, dict(int_env), suite_helpers)
                for h in st.handlers:
                    h_env = dict(key_env)
                    _analyze_stmts(h.body, active_aliases, h_env, dict(int_env), suite_helpers)
                    try_env = _join_key_envs(try_env, h_env)
                _analyze_stmts(st.orelse, active_aliases, try_env, dict(int_env), suite_helpers)
                _analyze_stmts(st.finalbody, active_aliases, try_env, dict(int_env), suite_helpers)
                key_env.clear()
                key_env.update(try_env)
                continue

            if isinstance(st, (ast.With, ast.AsyncWith)):
                for item in st.items:
                    _inspect_expr_calls(item.context_expr, active_aliases, key_env, int_env, suite_helpers)
                _analyze_stmts(st.body, active_aliases, key_env, int_env, suite_helpers)
                continue

            if hasattr(ast, "Match") and isinstance(st, ast.Match):
                _inspect_expr_calls(st.subject, active_aliases, key_env, int_env, suite_helpers)
                case_envs: list[dict[str, tuple[str, int | None]]] = []
                for mc in st.cases:
                    c_env = dict(key_env)
                    _analyze_stmts(mc.body, active_aliases, c_env, dict(int_env), suite_helpers)
                    case_envs.append(c_env)
                if case_envs:
                    acc = case_envs[0]
                    for nxt_e in case_envs[1:]:
                        acc = _join_key_envs(acc, nxt_e)
                    key_env.clear()
                    key_env.update(acc)
                continue

            # Ignore standalone docstring expressions
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue

            start = getattr(st, "lineno", None)
            end = getattr(st, "end_lineno", start)
            col_s = getattr(st, "col_offset", 0)
            col_e = getattr(st, "end_col_offset", 0) or 0

            if isinstance(st, ast.Assign):
                _inspect_expr_calls(st.value, active_aliases, key_env, int_env, suite_helpers)
                # Fast path: only unparse multiline or aliased assignments
                if start and end and (start != end or active_aliases):
                    try:
                        unparsed = ast.unparse(st)
                    except Exception:
                        unparsed = ""
                    if unparsed:
                        collapsed = re.sub(r"\s+", " ", unparsed).strip()
                        rewritten, used_alias = _apply_alias_map(collapsed, active_aliases)
                        if start != end or used_alias:
                            _emit_stmt(start, end, rewritten, via_alias=used_alias, col_s=col_s, col_e=col_e)

                # Zero-nonce literal multiplication expression assigned (`nonce = b"\x00" * n`)
                if (
                    isinstance(st.value, ast.BinOp)
                    and isinstance(st.value.op, ast.Mult)
                    and isinstance(st.value.left, ast.Constant)
                    and st.value.left.value in (b"\x00", "\x00")
                    and not isinstance(st.value.right, ast.Constant)
                ):
                    n_val = _eval_python_int_expr(st.value.right, int_env)
                    if n_val in (12, 16) and start and end:
                        _emit_stmt(start, end, f"nonce = bytes({n_val})", via_alias=True, col_s=col_s, col_e=col_e)

                val_state = _eval_python_key_state(st.value, key_env, suite_helpers)
                int_val = _eval_python_int_expr(st.value, int_env)
                for tgt in st.targets:
                    if isinstance(tgt, ast.Name):
                        if val_state is not None:
                            key_env[tgt.id] = val_state
                        else:
                            key_env.pop(tgt.id, None)
                        if int_val is not None:
                            int_env[tgt.id] = int_val
                        else:
                            int_env.pop(tgt.id, None)
                continue

            if isinstance(st, ast.AnnAssign):
                if st.value is not None:
                    _inspect_expr_calls(st.value, active_aliases, key_env, int_env, suite_helpers)
                if start and end and (start != end or active_aliases):
                    try:
                        unparsed = ast.unparse(st)
                    except Exception:
                        unparsed = ""
                    if unparsed:
                        collapsed = re.sub(r"\s+", " ", unparsed).strip()
                        rewritten, used_alias = _apply_alias_map(collapsed, active_aliases)
                        if start != end or used_alias:
                            _emit_stmt(start, end, rewritten, via_alias=used_alias, col_s=col_s, col_e=col_e)
                if isinstance(st.target, ast.Name):
                    val_state = _eval_python_key_state(st.value, key_env, suite_helpers) if st.value is not None else None
                    if val_state is not None:
                        key_env[st.target.id] = val_state
                    else:
                        key_env.pop(st.target.id, None)
                    int_val = _eval_python_int_expr(st.value, int_env) if st.value is not None else None
                    if int_val is not None:
                        int_env[st.target.id] = int_val
                    else:
                        int_env.pop(st.target.id, None)
                continue

            _inspect_expr_calls(st, active_aliases, key_env, int_env, suite_helpers)

    _analyze_stmts(tree.body, alias_map, {}, {}, {})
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
    """Scope-aware constant-key, helper-return, branch-conservative, and variable-nonce tracker (C2 + Findings 6/7)."""
    hits: list[LogicalStatement] = []
    seen_emit: set[tuple[int, str, str | None]] = set()

    sink_call_re = re.compile(
        r"""(?i)(?:(crypto\.create(?:Cipher|Decipher)iv)\s*\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*(?:\s*\(\s*\))?)\s*,|(create(?:Cipher|Decipher)iv)\s*\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*(?:\s*\(\s*\))?)\s*,|(new\s+SecretKeySpec)\s*\(\s*([A-Za-z_$][A-Za-z0-9_$]*(?:\s*\(\s*\))?)\s*,|((?:aes|des)\.New(?:Cipher|TripleDESCipher))\s*\(\s*([A-Za-z_][A-Za-z0-9_]*(?:\s*\(\s*\))?)\s*\)|((?:new_from_slice|new_varkey))\s*\(\s*&?([A-Za-z_][A-Za-z0-9_]*(?:\s*\(\s*\))?)\s*\)|(openssl_(?:encrypt|decrypt))\s*\([^,\n]+,[^,\n]+,\s*(\$[A-Za-z_][A-Za-z0-9_]*(?:\s*\(\s*\))?)|((?:crypto\.)?createHmac)\s*\([^,\n]+,\s*([A-Za-z_$][A-Za-z0-9_$]*(?:\s*\(\s*\))?)\s*\)|(hmac\.New)\s*\([^,\n]+,\s*([A-Za-z_][A-Za-z0-9_]*(?:\s*\(\s*\))?)\s*\))"""
    )
    hmac_sinks = {"createhmac", "crypto.createhmac", "hmac.new"}

    def _eval_rhs_const_len(rhs_raw: str) -> int | None:
        s = rhs_raw.strip()
        m_str = re.match(r"""^b?(['"`])([^'"`\r\n]{1,})\1(?:\.getBytes\s*\([^)]*\))?$""", s)
        if m_str:
            return len(m_str.group(2))
        m_buf = re.match(
            r"""^Buffer\.from\s*\(\s*(?:(['"`])([^'"`\r\n]{1,})\1|\[([^\]]{4,})\])(?:\s*,\s*['"][^'"]+['"])?\s*\)$""",
            s,
        )
        if m_buf:
            return len(m_buf.group(2)) if m_buf.group(2) is not None else max(4, m_buf.group(3).count(",") + 1)
        m_go = re.match(r"""^\[\]byte\s*(?:\(\s*(['"`])([^'"`\r\n]{1,})\1\s*\)|\{([^}]{4,})\})$""", s)
        if m_go:
            return len(m_go.group(2)) if m_go.group(2) is not None else max(4, m_go.group(3).count(",") + 1)
        m_java = re.match(r"""^new\s+byte\s*\[\s*\]\s*\{([^}]{4,})\}$""", s)
        if m_java:
            return max(4, m_java.group(1).count(",") + 1)
        m_hex = re.match(r"""^hex::decode\s*\(\s*['"]([0-9a-fA-F]{4,})['"]\s*\)$""", s)
        if m_hex:
            return len(m_hex.group(1)) // 2
        return None

    # 1. Pre-summarize simple zero-arg helper functions returning constant keys
    helpers: dict[str, tuple[str, int | None]] = {}
    joined_lines = "\n".join(code_lines)
    # Arrow expression helpers: `const getKey = () => Buffer.from('...')`
    for am in re.finditer(r"(?m)^\s*(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s+)?\(\s*\)\s*=>\s*([^\r\n;{]+?);?\s*$", joined_lines):
        fn_name, body_expr = am.group(1), am.group(2).strip()
        ln_val = _eval_rhs_const_len(body_expr)
        if ln_val is not None:
            helpers[fn_name] = ("const", ln_val)
    # Braced helper functions (`function f() { ... return ...; }`, `func f() []byte { return ... }`, `byte[] f() { return ...; }`)
    for fm in re.finditer(
        r"(?m)(?:function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\([^)]*\)|func\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)[^{;\n]{0,60}|(?:static|public|private|protected|\s)+[A-Za-z0-9_<>\[\]]+\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\([^)]*\))\s*\{([^{}]{1,600})\}",
        joined_lines,
    ):
        fn_name = fm.group(1) or fm.group(2) or fm.group(3)
        body = fm.group(4)
        ret_vals = re.findall(r"(?m)\breturn\s+([^;\r\n}]+)", body)
        if not fn_name or not ret_vals:
            continue
        states: list[tuple[str, int | None] | None] = []
        # Support a single local const inside helper (`const k = ...; return k;`)
        local_helper_vars: dict[str, int] = {}
        for lm in re.finditer(r"(?m)(?:const|let|var|byte\[\]|String|final\s+[^=]+)?\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*:?=\s*([^\r\n;]+)", body):
            ll = _eval_rhs_const_len(lm.group(2).strip())
            if ll is not None:
                local_helper_vars[lm.group(1)] = ll
        for rv in ret_vals:
            rv_s = rv.strip()
            ll = _eval_rhs_const_len(rv_s)
            if ll is not None:
                states.append(("const", ll))
            elif rv_s in local_helper_vars:
                states.append(("const", local_helper_vars[rv_s]))
            else:
                states.append(None)
        non_null = [s for s in states if s is not None]
        if non_null and len(non_null) == len(states):
            lens = {s[1] for s in non_null}
            helpers[fn_name] = ("const", next(iter(lens)) if len(lens) == 1 else None)
        elif non_null:
            helpers[fn_name] = ("maybe", non_null[0][1] if len({s[1] for s in non_null}) == 1 else None)

    # 2. Scope stack & brace tracking
    scopes: list[dict[str, tuple[str, int | None] | None]] = [{}]
    int_scopes: list[dict[str, int]] = [{}]
    frame_kinds: list[str] = ["module"]  # module | function | branch | loop | block
    pending_frame_kind: str | None = None
    pending_params: set[str] = set()

    def _lookup_var(name: str) -> tuple[str, int | None] | None:
        for frame in reversed(scopes):
            if name in frame:
                return frame[name]
        return None

    def _lookup_int(name: str) -> int | None:
        for frame in reversed(int_scopes):
            if name in frame:
                return frame[name]
        return None

    def _set_var(name: str, state: tuple[str, int | None] | None, *, is_decl: bool) -> None:
        # If declared explicitly with const/let/var/type, bind cleanly in innermost scope
        if is_decl:
            scopes[-1][name] = state
            return
        # Reassignment inside branch/loop to an outer variable must be conservative ('maybe')
        target_idx = len(scopes) - 1
        for i in range(len(scopes) - 1, -1, -1):
            if name in scopes[i]:
                target_idx = i
                break
        if any(fk in ("branch", "loop") for fk in frame_kinds[target_idx + 1 :]):
            prev = scopes[target_idx].get(name)
            if state is not None:
                scopes[target_idx][name] = ("maybe", state[1])
            elif prev is not None:
                scopes[target_idx][name] = ("maybe", prev[1])
        else:
            scopes[target_idx][name] = state

    def _brace_delta_outside_strings(ln: str) -> tuple[int, int]:
        opens = closes = 0
        in_sq = in_dq = in_bt = esc = False
        for ch in ln:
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
                if ch == "{":
                    opens += 1
                elif ch == "}":
                    closes += 1
        return opens, closes

    fn_header_re = re.compile(
        r"""^\s*(?:export\s+)?(?:async\s+)?(?:(?:function|func|fn)\s+[A-Za-z_$][A-Za-z0-9_$]*|(?:const|let|var)\s+[A-Za-z_$][A-Za-z0-9_$]*\s*=\s*(?:async\s+)?|(?:public|private|protected|static|final|override|\s)+[A-Za-z0-9_<>\[\]]+\s+[A-Za-z_$][A-Za-z0-9_$]*)\s*\(([^)]*)\)\s*(?:=>)?[^{;]*\{?\s*$"""
    )
    branch_header_re = re.compile(r"^\s*(?:\}?\s*else\b|if\s*\()")
    loop_header_re = re.compile(r"^\s*(?:for|while)\s*\(")
    assign_stmt_re = re.compile(
        r"""^\s*(const|let|var|val|final|private|public|protected|static|byte\[\]|String)?\s*(?:(?:byte\[\]|String|int|const|let|var)\s+)?(.+?);?\s*$"""
    )
    var_alloc_nonce_re = re.compile(
        r"(?i)(Buffer\.alloc|make\s*\(\s*\[\]byte|new\s+byte\s*\[)\s*\(?\s*([A-Za-z_$][A-Za-z0-9_$]*)(?:\s*,\s*0)?\s*(?:\)|\])"
    )

    def _emit_hit(ln: int, raw_len: int, text: str, conf_ov: str | None) -> None:
        ekey = (ln, text, conf_ov)
        if ekey not in seen_emit:
            seen_emit.add(ekey)
            hits.append(
                LogicalStatement(
                    start_line=ln,
                    end_line=ln,
                    normalized_text=text,
                    via_alias=False,
                    start_col=0,
                    end_col=raw_len,
                    confidence_override=conf_ov,
                )
            )

    for idx, line_str in enumerate(code_lines):
        rewritten, _ = _apply_alias_map(line_str.strip(), alias_map)
        opens, closes = _brace_delta_outside_strings(rewritten)

        # Pop closing braces BEFORE checking new headers (handles `} else {`)
        leading_closes = len(rewritten) - len(rewritten.lstrip("}"))
        for _ in range(min(leading_closes, len(scopes) - 1)):
            scopes.pop()
            int_scopes.pop()
            frame_kinds.pop()
        closes = max(0, closes - leading_closes)

        fn_m = fn_header_re.match(rewritten)
        if fn_m:
            raw_params = fn_m.group(1) or ""
            pnames: set[str] = set()
            for part in raw_params.split(","):
                toks = re.findall(r"[A-Za-z_$][A-Za-z0-9_$]*", part.split("=")[0].split(":")[0])
                if toks:
                    pnames.add(toks[-1])
            pending_frame_kind = "function"
            pending_params = pnames
        elif loop_header_re.match(rewritten):
            pending_frame_kind = "loop"
            pending_params = set()
        elif branch_header_re.match(rewritten):
            pending_frame_kind = "branch"
            pending_params = set()

        if opens > 0:
            for op_i in range(opens):
                fk = pending_frame_kind if (op_i == 0 and pending_frame_kind) else "block"
                new_scope: dict[str, tuple[str, int | None] | None] = {}
                if op_i == 0 and pending_params:
                    for pn in pending_params:
                        new_scope[pn] = None  # Explicit parameter shadowing
                scopes.append(new_scope)
                int_scopes.append({})
                frame_kinds.append(fk)
            pending_frame_kind = None
            pending_params = set()

        # Track assignments (including chained assignments `a = b = expr` and variable copies `k2 = k1`)
        if not fn_m and "=" in rewritten and not rewritten.lstrip().startswith(("if ", "if(", "for ", "for(", "while ", "while(", "return ")):
            am = assign_stmt_re.match(rewritten)
            if am:
                decl_kw = am.group(1)
                body_expr = am.group(2).strip()
                # Split top-level `lhs1 = lhs2 = rhs` outside quotes/brackets/==/!=
                segments: list[str] = []
                cur: list[str] = []
                in_sq = in_dq = in_bt = esc = False
                pd = bd = brd = 0
                ci = 0
                bn = len(body_expr)
                while ci < bn:
                    c = body_expr[ci]
                    nxt_c = body_expr[ci + 1] if ci + 1 < bn else ""
                    prev_c = body_expr[ci - 1] if ci > 0 else ""
                    if esc:
                        cur.append(c)
                        esc = False
                        ci += 1
                        continue
                    if c == "\\" and (in_sq or in_dq or in_bt):
                        cur.append(c)
                        esc = True
                        ci += 1
                        continue
                    if c == "'" and not in_dq and not in_bt:
                        in_sq = not in_sq
                    elif c == '"' and not in_sq and not in_bt:
                        in_dq = not in_dq
                    elif c == "`" and not in_sq and not in_dq:
                        in_bt = not in_bt
                    elif not in_sq and not in_dq and not in_bt:
                        if c == "(":
                            pd += 1
                        elif c == ")":
                            pd = max(0, pd - 1)
                        elif c == "[":
                            brd += 1
                        elif c == "]":
                            brd = max(0, brd - 1)
                        elif c == "{":
                            bd += 1
                        elif c == "}":
                            bd = max(0, bd - 1)
                        elif c == "=" and pd == 0 and brd == 0 and bd == 0 and nxt_c not in ("=", ">") and prev_c not in ("=", "!", "<", ">", ":"):
                            segments.append("".join(cur).strip())
                            cur = []
                            ci += 1
                            continue
                        elif c == ":" and nxt_c == "=" and pd == 0 and brd == 0 and bd == 0:
                            segments.append("".join(cur).strip())
                            cur = []
                            ci += 2
                            continue
                    cur.append(c)
                    ci += 1
                segments.append("".join(cur).strip())

                if len(segments) >= 2:
                    rhs = segments[-1]
                    lhs_names: list[str] = []
                    for seg in segments[:-1]:
                        toks = re.findall(r"(\$?[A-Za-z_][A-Za-z0-9_$]*)$", seg.strip())
                        if toks:
                            lhs_names.append(toks[-1])

                    if lhs_names:
                        # Evaluate RHS
                        new_state: tuple[str, int | None] | None = None
                        new_int: int | None = None
                        lit_len = _eval_rhs_const_len(rhs)
                        if lit_len is not None:
                            new_state = ("const", lit_len)
                        elif re.fullmatch(r"\d+", rhs):
                            new_int = int(rhs)
                        elif re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", rhs):
                            new_state = _lookup_var(rhs)
                            new_int = _lookup_int(rhs)
                        else:
                            hcall = re.fullmatch(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*\(\s*\)", rhs)
                            if hcall and hcall.group(1) in helpers:
                                new_state = helpers[hcall.group(1)]

                        for idx_l, vname in enumerate(lhs_names):
                            is_decl = bool(decl_kw and idx_l == 0)
                            _set_var(vname, new_state, is_decl=is_decl)
                            if new_int is not None:
                                int_scopes[-1][vname] = new_int
                            elif vname in int_scopes[-1]:
                                int_scopes[-1].pop(vname, None)

        # Variable-length zero-buffer allocation for IV/nonce (`const len = 12; const iv = Buffer.alloc(len, 0)`)
        for nm in var_alloc_nonce_re.finditer(rewritten):
            api_head, len_var = nm.group(1), nm.group(2)
            resolved_len = _lookup_int(len_var)
            if resolved_len in (12, 16) and re.search(r"(?i)(?:iv|nonce|createCipheriv|Buffer\.alloc|make|new\s+byte)", rewritten):
                if "buffer.alloc" in api_head.lower():
                    _emit_hit(idx + 1, len(line_str), f"iv = Buffer.alloc({resolved_len}, 0)", None)
                else:
                    _emit_hit(idx + 1, len(line_str), f"nonce = make([]byte, {resolved_len})", None)

        # Inspect crypto sinks on current line
        for sm in sink_call_re.finditer(rewritten):
            groups = [g for g in sm.groups() if g is not None]
            if len(groups) < 2:
                continue
            fn_name, arg_expr = groups[0], groups[1].strip()
            call_m = re.fullmatch(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*\(\s*\)", arg_expr)
            if call_m:
                state = helpers.get(call_m.group(1))
            else:
                state = _lookup_var(arg_expr)
            if state is None:
                continue
            cert, lit_len = state
            conf_ov = "needs_investigation" if cert == "maybe" else None
            if fn_name.lower() in hmac_sinks:
                if lit_len is not None and 0 < lit_len < 16:
                    _emit_hit(idx + 1, len(line_str), "createHmac('sha256', 'SHORTKEY')", conf_ov)
            elif lit_len is None or lit_len >= 4:
                _emit_hit(idx + 1, len(line_str), f"{fn_name}(CRYPTOGUARD_LITERAL_KEY)", conf_ov)

        for _ in range(min(closes, len(scopes) - 1)):
            scopes.pop()
            int_scopes.pop()
            frame_kinds.pop()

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
